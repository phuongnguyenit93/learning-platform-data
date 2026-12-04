# Nạp thư viện bằng source hoặc lệnh chấm trong shell phù hợp

Một script bắt đầu đơn giản thường chứa tất cả câu lệnh trong cùng một tệp. Khi nhiều script cùng cần hàm ghi log, kiểm tra đường dẫn, xử lý đối số hoặc chuẩn hóa giá trị cấu hình, việc sao chép những đoạn code giống nhau sẽ tạo ra lỗi và làm khó bảo trì. Giải pháp tự nhiên là tách các hàm dùng chung thành **thư viện** rồi nạp chúng vào môi trường thực thi phù hợp.

Nhưng trong shell, “nạp thư viện” **không có nghĩa chỉ đọc dữ liệu**. Các lệnh như `source` hoặc `.` trong Bash/POSIX shell, và **dot-sourcing** trong PowerShell, có thể **thực thi toàn bộ mã trong tệp ngay tại thời điểm nạp**. Mã đó có thể định nghĩa hàm, thiết lập biến, thay đổi thư mục hiện tại, khai báo trap hoặc thậm chí kết thúc phiên đang chạy. Vì vậy cách nạp thư viện liên quan trực tiếp đến **scope, PATH, quoting, luồng vào/ra và mã thoát**.

Bài này thuộc chương **Hàm và thư viện** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh, đường dẫn, quoting, biến môi trường, pipeline, script và kiểm soát tiến trình; đồng thời biết phân biệt Bash, POSIX `sh` và PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Mục tiêu học tập**

- Phân biệt **nạp code vào phiên hiện tại** với **chạy script ở process hoặc scope riêng**.
- Nắm cú pháp `source file` và `. file` trong Bash; `. file` theo POSIX `sh`.
- Sử dụng **dot-sourcing** trong PowerShell: `. ./helpers.ps1` hoặc `. "$path"`.
- Hiểu khác biệt giữa PowerShell dot operator `.`, call operator `&` và `Import-Module`.
- Xác định đường dẫn thư viện an toàn, kể cả khi nơi gọi và nơi chứa script khác nhau.
- Kiểm soát biến, hàm, positional arguments, lỗi, status và side effect sau khi nạp.
- Thiết kế thư viện “chỉ khai báo, không tự thực thi nghiệp vụ”, có thể tái sử dụng.
- Phát hiện và khắc phục lỗi import, xung đột tên, thiếu file, trust boundary và khác biệt phiên bản.
- Thực hành kiểm thử thư viện Bash và PowerShell bằng ví dụ chỉ đọc, không thao tác phá hủy dữ liệu.

## 1. Thư viện trong shell là gì?

Trong ngữ cảnh bài học, **thư viện shell** là một tệp chứa hàm, giá trị cố định hoặc những định nghĩa có thể dùng lại bởi nhiều script.

Ví dụ cấu trúc dự án:

~~~text
project/
├── bin/
│   ├── inspect-logs.sh
│   └── inspect-logs.ps1
├── lib/
│   ├── common.sh
│   └── common.ps1
└── sample-data/
    └── app.log
~~~

Script trong `bin/` có thể cần gọi một hàm `log_info` được định nghĩa ở `lib/common.sh`, hoặc `Write-AppInfo` được định nghĩa trong `lib/common.ps1`.

Nếu **không nạp** thư viện, tên hàm thường chưa tồn tại trong phiên chạy của script. Sau khi nạp đúng cách, hàm mới có thể được gọi.

Tuy nhiên, thư viện shell khác với một package đã được biên dịch hoặc một file JSON thuần dữ liệu:

- Khi nạp, shell **phân tích và thực thi** các lệnh trong tệp theo thứ tự.
- Các lệnh định nghĩa function làm function xuất hiện trong scope phù hợp.
- Các lệnh gán biến, `cd`, thay đổi option hay ghi stdout cũng có thể xảy ra.
- Nếu có lỗi, trạng thái và luồng điều khiển phụ thuộc loại shell, chế độ và vị trí lời gọi.

**Hợp đồng tốt cho thư viện:** lúc nạp chỉ khai báo function/cấu hình cần thiết, không tự chạy tác vụ xóa, di chuyển, gửi request hoặc in dữ liệu nghiệp vụ.

## 2. Bảng đối chiếu cú pháp giữa các shell

| Môi trường | Nạp mã vào scope đang gọi | Chạy script riêng | Ghi chú |
| --- | --- | --- | --- |
| Bash | `source ./lib/common.sh` hoặc `. ./lib/common.sh` | `bash ./lib/common.sh` hoặc `./lib/common.sh` (nếu executable) | `source` là Bash builtin; `.` tương đương ở Bash trong các trường hợp thông thường |
| POSIX `sh` | `. ./lib/common.sh` | `sh ./lib/common.sh` | `source` **không được POSIX bảo đảm** |
| PowerShell | `. ./lib/common.ps1` | `& ./lib/common.ps1` hoặc `./lib/common.ps1` | Dot-sourcing nạp vào scope gọi; `&` chạy ở scope con |
| PowerShell module | `Import-Module ./lib/AppTools.psm1` | Không tương đương thực thi script `.ps1` | Module có scope và cơ chế export/import riêng |

Điểm quan trọng nhất là cùng một ký tự `.` ở Bash/POSIX `sh` và PowerShell đều có thể đại diện ý tưởng **thực thi nội dung tệp trong môi trường đang gọi**, nhưng cú pháp, cơ chế scope, tham số, đường dẫn và lỗi **không giống nhau hoàn toàn**.

Không bê lệnh này sang shell kia chỉ vì nhìn có dấu chấm:

~~~bash
# Bash / POSIX sh:
. ./lib/common.sh
~~~

~~~powershell
# PowerShell:
. ./lib/common.ps1
~~~

Đây là **hai đoạn code trong hai ngôn ngữ khác nhau**, không phải hai cách gọi một thư viện dùng chung giữa Bash và PowerShell.

## 3. Bash: source và dấu chấm (dot command)

Trong Bash, hai cú pháp sau thường tương đương:

~~~bash
source ./lib/common.sh

. ./lib/common.sh
~~~

Chúng thực thi nội dung của `common.sh` **trong shell đang chạy lệnh**. Nếu tệp có:

~~~bash
# common.sh
greet_user() {
    printf 'Hello, %s\n' "$1"
}

APP_MODE='development'
~~~

Sau khi nạp trong cùng phiên Bash:

~~~bash
source ./common.sh

greet_user 'Lan'
printf 'Mode: %s\n' "$APP_MODE"
~~~

Cả hàm `greet_user` và biến `APP_MODE` đều có thể được truy cập trong phạm vi shell hiện tại theo quy tắc Bash.

### 3.1. Nạp không tự đồng nghĩa gọi function

Định nghĩa function:

~~~bash
validate_name() {
    [[ -n "$1" ]]
}
~~~

chỉ tạo function `validate_name`. Nó **không chạy phần thân** cho tới khi có lời gọi:

~~~bash
if validate_name 'report'; then
    printf 'Valid name\n'
fi
~~~

Thiết kế thư viện nên tận dụng ranh giới này: *định nghĩa hàm lúc nạp, thực thi nghiệp vụ khi caller yêu cầu*.

### 3.2. Nạp thư viện khác chạy script bằng bash

Xét các lời gọi:

~~~bash
# Chạy tệp trong một Bash process riêng.
bash ./lib/common.sh

# Nạp nội dung vào Bash hiện tại.
source ./lib/common.sh
~~~

Cách thứ nhất khởi chạy Bash khác. Những hàm/biến shell bình thường tạo trong process con **không tự quay ngược lại process cha**. Cách thứ hai có thể làm thay đổi chính shell hiện tại.

Một trường hợp nguy hiểm:

~~~bash
# Không dùng trong thư viện dùng chung:
cd /some/other/directory
~~~

Nếu tệp chứa dòng này được `source`, **working directory của caller có thể đổi**. Đó không phải chỉ là chi tiết triển khai: đường dẫn tương đối của các lệnh chạy sau có thể thay đổi hoàn toàn.

## 4. POSIX sh: dùng dot, không dựa vào source

Theo POSIX `sh`, cú pháp chuẩn để nạp một tệp shell là:

~~~sh
. ./lib/common.sh
~~~

Không viết:

~~~sh
# Không bảo đảm chạy trên mọi POSIX sh:
# source ./lib/common.sh
~~~

Lý do: `source` phổ biến trong Bash, Zsh và một số shell khác, nhưng **không phải builtin bắt buộc của POSIX `sh`**. Chẳng hạn một shell `dash` tối giản có thể không nhận `source`.

Bản thư viện muốn chạy trên POSIX `sh` phải tránh cả cú pháp chỉ Bash mới có:

| Tính năng | Bash | POSIX `sh` tối thiểu |
| --- | --- | --- |
| Nạp thư viện | `source file` hoặc `. file` | `. file` |
| Kiểm tra điều kiện | `[[ ... ]]` hoặc `[ ... ]` | `[ ... ]` |
| Mảng chỉ số | `array=(a b)` | Không bảo đảm |
| Đọc NUL với `read -d` | Có | Không bảo đảm |
| `local` trong function | Bash hỗ trợ | Không được POSIX bảo đảm |
| `$BASH_SOURCE` | Có | Không có |
| Process substitution `<(...)` | Có | Không bảo đảm |

Một thư viện POSIX mẫu:

~~~sh
# lib/posix-common.sh
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

is_nonempty() {
    [ -n "$1" ]
}
~~~

Nạp bằng:

~~~sh
. ./lib/posix-common.sh

log_info 'Started'
if is_nonempty 'example'; then
    printf 'Accepted\n'
fi
~~~

**Chú ý:** `"$*"` trong `log_info` cố ý ghép các đối số thành **một chuỗi thông báo log**. Nó không phù hợp để chuyển tiếp danh sách pathname/argv. Khi một wrapper phải truyền nguyên đối số tới lệnh khác, dùng `"$@"`.

### 4.1. Vị trí tên thư viện và PATH

Với dot command, một pathname có dấu `/` như `./lib/common.sh` định vị tệp tương đối với working directory. Một tên **không chứa dấu `/`** như `. common.sh` có thể được tìm qua `PATH` theo quy tắc của shell.

Đừng dựa vào working directory được tìm ngầm trong `PATH`: cấu hình PATH có thể khác trên máy phát triển, CI và service. Thực hành ổn định hơn là truyền **đường dẫn rõ ràng** tới file thư viện.

## 5. Shell hiện tại, subshell và process con

Bash có nhiều kiểu phạm vi thực thi cần phân biệt:

~~~bash
# A. Nạp trực tiếp vào shell hiện tại.
source ./lib/common.sh

# B. Nạp trong một subshell được tạo bằng ngoặc tròn.
(
    source ./lib/common.sh
    greet_user 'Lan'
)

# C. Chạy file bằng một process Bash khác.
bash ./lib/common.sh
~~~

Cách B có ích khi bạn muốn dùng thư viện để thực hiện công việc nhưng **không muốn các thay đổi biến/shell option tồn tại ở shell cha**. Tuy nhiên subshell vẫn có quyền đọc/ghi file và gọi lệnh bên ngoài; nó không phải sandbox bảo mật.

Một demo không cần file ngoài:

~~~bash
VALUE='before'

(
    VALUE='inside-subshell'
    printf 'Child value: %s\n' "$VALUE"
)

printf 'Parent value: %s\n' "$VALUE"
~~~

Giá trị bên ngoài vẫn là `before`, trong khi phần code ở subshell thấy `inside-subshell`.

### 5.1. Biến environment không đi ngược từ con lên cha

~~~bash
# Ví dụ về hướng kế thừa; không cần file.
APP_LABEL='parent'
export APP_LABEL

bash -c 'APP_LABEL=child; printf "%s\n" "$APP_LABEL"'

printf '%s\n' "$APP_LABEL"
~~~

Việc process con đổi biến không khiến shell cha tự thay đổi. `source` lại dùng môi trường hiện tại nên một phép gán trong thư viện có thể tồn tại sau khi nạp.

### 5.2. Dấu chấm không phải dấu chấm thư mục

- `.` dùng như **tên lệnh dot builtin**: `. ./lib/common.sh`.
- `.` trong pathname `./lib/common.sh` chỉ **working directory hiện tại**.
- `..` trong pathname chỉ thư mục cha.
- `.` trong PowerShell còn có vai trò khác theo cú pháp ngôn ngữ.

Vì thế dấu cách giữa các thành phần rất quan trọng; `. ./lib/common.sh` là *lệnh dot* nhận *đường dẫn file*, không phải một pathname ghép liền.

## 6. Tìm thư viện theo đường dẫn nào?

Sai lầm thường gặp:

~~~bash
# Có thể chỉ chạy khi CWD là root dự án.
source ./lib/common.sh
~~~

Nếu script được gọi từ một thư mục khác:

~~~bash
cd /tmp
bash /path/to/project/bin/inspect-logs.sh
~~~

thì `./lib/common.sh` thường được giải quyết **từ `/tmp`**, không phải từ `/path/to/project/bin`. Trường hợp này dẫn đến lỗi “No such file or directory” dù thư viện tồn tại cạnh dự án.

### 6.1. Bash: định vị thư viện dựa trên chính file script

Trong một script Bash được **chạy như file**, có thể xác định thư mục chứa script:

~~~bash
#!/usr/bin/env bash

script_dir=$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || {
    printf 'Cannot resolve script directory\n' >&2
    exit 1
}

library_path="$script_dir/../lib/common.sh"

if [[ ! -f "$library_path" ]]; then
    printf 'Missing library: %s\n' "$library_path" >&2
    exit 1
fi

source "$library_path"
~~~

Giải thích:

1. `${BASH_SOURCE[0]}` thường chỉ đường dẫn file Bash đang được thực thi/source, không giống `$0` trong mọi ngữ cảnh.
2. `dirname` lấy thư mục chứa file.
3. `cd ... && pwd -P` chạy trong **command substitution/subshell**, nên không làm thay đổi CWD caller; `pwd -P` lấy thư mục vật lý theo những symlink directory có liên quan.
4. `"$library_path"` giữ đường dẫn chứa khoảng trắng thành **một đối số**.
5. `[[ -f ]]` là kiểm tra sơ bộ, không loại bỏ lỗi quyền, race hoặc file bị thay thế sau đó.

Đây là mẫu cho **entry-point script**. Đừng sao chép nguyên dòng `exit 1` vào thư viện được `source`: khi load trong shell hiện tại, nó có thể kết thúc cả phiên caller.

**Giới hạn:** `BASH_SOURCE` và `pwd -P` không tự giải quyết mọi trường hợp file script là **symlink** tới vị trí khác, hay project được mount khác nhau. Khi dự án cho phép symlink entry-point, cần chính sách riêng để xác định “thư mục script” là vị trí symlink hay file đích.

### 6.2. PowerShell: $PSScriptRoot sẽ học ở phần tương ứng

PowerShell có `$PSScriptRoot` trong ngữ cảnh script, nhưng không dùng `${BASH_SOURCE[0]}`. Cần áp dụng cú pháp và cơ chế scope của từng shell, không dịch từng ký tự Bash sang PowerShell.

## 7. Đường dẫn có khoảng trắng, wildcard và tên lạ

Thư viện có thể đặt tại đường dẫn như:

~~~text
/home/dev/My Projects/demo/lib/common.sh
C:\Users\Dev\My Projects\demo\lib\common.ps1
~~~

Trong Bash:

~~~bash
library='/home/dev/My Projects/demo/lib/common.sh'

# Truyền một pathname đã quote.
source "$library"
~~~

Không nên:

~~~bash
# Không quote: có thể tách thành nhiều word và glob.
# source $library
~~~

Trong PowerShell, cú pháp tương ứng là:

~~~powershell
$library = 'C:\Users\Dev\My Projects\demo\lib\common.ps1'

# Dot-sourcing một đường dẫn chứa khoảng trắng.
. "$library"
~~~

Lệnh `.` của PowerShell cũng nhận **đối số là đường dẫn**; đặt khoảng trắng giữa dấu chấm và biểu thức đường dẫn. Chỉ quote giá trị có dấu cách **không giúp an toàn nếu nội dung file chứa code không tin cậy**: quoting bảo toàn pathname, không xác thực nguồn code.

Khi đường dẫn thư viện không được tìm thấy, không tự thực thi một file khác có tên giống hệt từ PATH hoặc thư mục hiện tại chỉ để “tiếp tục cho xong”. Hãy coi việc chọn sai thư viện là **lỗi cấu hình**.

## 8. Thư viện không nên tự chạy main khi được nạp

Một anti-pattern:

~~~bash
# lib/common.sh
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

# KHÔNG NÊN: nạp thư viện liền gọi nghiệp vụ.
# main "$@"
~~~

Nếu caller `source` file này, phần `main "$@"` chạy ngay khi nạp, có thể sử dụng **positional arguments của caller**. Thư viện tốt chỉ nên **định nghĩa** các hàm và hằng, rồi caller chủ động gọi:

~~~bash
source "./lib/common.sh"
log_info 'Begin work'
~~~

Đối với một tệp vừa muốn **chạy trực tiếp** vừa muốn **được source**, Bash có thể dùng guard:

~~~bash
#!/usr/bin/env bash

main() {
    printf 'Run as a standalone script\n'
}

# Dòng dưới là điều kiện Bash-specific.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
~~~

Khi chạy trực tiếp bằng Bash, điều kiện thường đúng; khi source từ một script Bash khác, `$0` thường chỉ caller nên không tự gọi main. Đây không phải cách kiểm tra portable cho mọi shell và không nên xem là cơ chế security boundary; với script dùng chung quan trọng, tách **file thư viện** và **entry-point** thường rõ ràng hơn.

## 9. Kiểm tra thư viện đã nạp trước khi gọi hàm

Trong Bash:

~~~bash
source "./lib/common.sh"

if declare -F log_info >/dev/null; then
    log_info 'Library loaded'
else
    printf 'Missing log_info function\n' >&2
    exit 1
fi
~~~

`declare -F` là builtin Bash. Trong POSIX `sh`, có thể kiểm tra tên lệnh/function bằng `command -v`, nhưng nó cũng tìm **external command hoặc builtin** trùng tên; không phải phép phân loại function mạnh như `declare -F`.

~~~sh
. ./lib/posix-common.sh

if command -v log_info >/dev/null 2>&1; then
    log_info 'Library loaded'
else
    printf 'log_info is unavailable\n' >&2
    exit 1
fi
~~~

Với ứng dụng lớn, nên đặt tên function có prefix để tránh trùng với alias, builtin hoặc executable trên PATH: `app_log_info`, `app_require_file` thay vì `log`, `check`.
## 10. Tham số và positional arguments khi dùng source trong Bash

Bash cho phép truyền các đối số **sau tên file** cho builtin `source`:

~~~bash
# lib/show-arguments.sh
show_library_args() {
    printf 'argc=%s\n' "$#"
    printf 'arg=<%s>\n' "$@"
}

show_library_args "$@"
~~~

Lời gọi minh họa:

~~~bash
source ./lib/show-arguments.sh 'one two' '' 'three'
~~~

Trong Bash, khi truyền các arguments theo cách này, những positional parameters `$1`, `$2`, `"$@"` trong lúc thực thi file được nạp phản ánh **các đối số cung cấp cho source**; sau khi source hoàn thành, Bash phục hồi positional parameters của caller theo hành vi tương ứng. Chuỗi rỗng `''` vẫn là **một đối số**.

Tuy nhiên, không nên thiết kế thư viện mà **việc được load tự thực hiện một tác vụ tùy thuộc vào `"$@"`**. Điều đó làm thư viện khó kiểm thử và khiến load có side effect. Dễ hiểu hơn là:

~~~bash
source ./lib/show-arguments.sh

# Hàm được nạp rồi mới gọi với arguments rõ ràng.
show_library_args 'one two' '' 'three'
~~~

Với POSIX `sh`, việc truyền những arguments phụ sau `. file` **không phải giao diện di động được POSIX bảo đảm như Bash**. Để hỗ trợ shell khác nhau, truyền tham số cho function được nạp thay vì dựa vào arguments của lệnh dot.

### 10.1. Không sửa positional parameters của caller khi nạp

Tệp thư viện có dòng:

~~~bash
# Không nên đặt ở top-level của shared library:
# set -- one two three
~~~

có thể làm thay đổi positional parameters của shell gọi trong những ngữ cảnh không dự kiến, đặc biệt khi dot-source mà **không có bộ arguments thay thế**. Đặt logic này trong function, hoặc dùng local variables/arrays thay vì thay đổi `$@` toàn bộ.

### 10.2. Khác biệt giữa "$@" và "$*"

~~~bash
forward_arguments() {
    another_command "$@"
}

join_for_display() {
    printf 'Arguments: %s\n' "$*"
}
~~~

`"$@"` giữ **từng argument**, kể cả argument rỗng và chứa whitespace. `"$*"` ghép thành **một chuỗi**, chỉ thích hợp cho trường hợp cố ý trình bày như một thông điệp. Khi wrapper nhận pathname, nên dùng `"$@"`.

## 11. Mã thoát của source, return và exit

Mã được nạp vẫn là code đang được thực thi. Một file có thể gọi `return` để kết thúc quá trình nạp trong khi trả status cho caller:

~~~bash
# lib/validate-mode.sh, chỉ dùng để source.
if [[ -z ${APP_MODE-} ]]; then
    printf 'APP_MODE is required\n' >&2
    return 2
fi

validated_mode=$APP_MODE
return 0
~~~

Lời gọi:

~~~bash
APP_MODE='preview'

if source ./lib/validate-mode.sh; then
    printf 'Library validation succeeded\n'
else
    status=$?
    printf 'Library validation failed (code %s)\n' "$status" >&2
fi
~~~

**Lưu ý:** ví dụ `return` ở cấp file **chỉ hợp lệ khi file được source** hoặc trong function. Nếu chạy file trực tiếp, `return` ở top-level có thể là lỗi. Vì vậy cần làm rõ hợp đồng “thư viện chỉ dùng để nạp”, không lấy file này làm executable.

`source` trong Bash thông thường trả trạng thái của **lệnh cuối cùng được thực thi trong file** hoặc trạng thái do `return N` chỉ định. Nếu không tìm thấy file, có lỗi parse, hoặc lệnh trong file thất bại mà không có cơ chế xử lý, kết quả có thể khác tùy ngữ cảnh.

### 11.1. exit trong thư viện có thể kết thúc shell caller

~~~bash
# RỦI RO NGHIÊM TRỌNG: không đặt trong shared library.
# exit 1
~~~

Nếu thư viện được `source` trong shell đang tương tác hoặc trong main script, `exit` có thể **đóng chính shell đang nạp**. Đây là một lý do quan trọng để không viết function library theo kiểu script entry-point.

Nếu cần báo lỗi cho người gọi, hãy:

- Dùng `return N` từ một function, hoặc từ top-level file chỉ được source.
- Phát thông điệp lỗi ra stderr khi thích hợp.
- Để **entry-point** quyết định có `exit N` hay không.
- Nếu cần nguồn cung cấp cấu hình “tùy chọn”, caller xử lý status của source thay vì để file tự kết thúc shell.

### 11.2. Đừng làm mất status gốc

~~~bash
if source "$library_path"; then
    printf 'Loaded library\n'
else
    status=$?
    printf 'Cannot load library: code=%s\n' "$status" >&2
    exit "$status"
fi
~~~

Trong nhánh `else`, `$?` vẫn là status của `source` vừa thử, trước khi bất kỳ lệnh mới nào thay đổi nó.

Không viết:

~~~bash
# Sai nếu cần status gốc:
# if ! source "$library_path"; then
#     status=$?   # Status của phép phủ định ! thường là 0.
# fi
~~~

`!` đảo trạng thái, vì vậy muốn lưu **mã nguyên gốc** thì dùng cấu trúc `if source ...; then ... else status=$?`.

## 12. Side effect: biến, shell options, trap, IFS và working directory

Nạp thư viện vào shell hiện tại có thể làm thay đổi trạng thái thực thi ngoài ý muốn. Các thao tác sau nếu đặt **ở top-level** của một file được source có thể tác động tới caller:

| Thao tác trong file thư viện | Rủi ro đối với caller |
| --- | --- |
| `cd some-directory` | Đường dẫn tương đối sau đó được giải quyết theo CWD khác |
| `PATH=...` hoặc `export NAME=...` | Lookup command và environment của tiến trình con thay đổi |
| `set -e`, `set -u`, `set -o pipefail` | Cách phát hiện/bỏ qua lỗi của caller đổi |
| `shopt -s nullglob` | Quá trình globbing Bash đổi |
| `IFS=...` | Word splitting và `read` có thể đổi |
| `trap ... EXIT` | Cleanup của caller có thể bị thay hoặc chồng chéo |
| `umask ...` | Quyền file mới tạo có thể khác |
| `alias ...` | Phân tích command trong shell có thể thay đổi theo ngữ cảnh |
| `exit N` | Có thể đóng script hoặc phiên đang source |
| Một lệnh `printf` không cần thiết | Có thể làm nhiễm stdout của script đang tạo JSON/CSV |

**Quy tắc thiết kế:** phần top-level của thư viện chỉ khai báo định nghĩa tối thiểu. Thay đổi shell options, CWD, trap hoặc chính sách exit nên đặt ở entry-point script, nơi người gọi có thể kiểm soát.

### 12.1. "local" cũng có thể gặp bất ngờ

Trong Bash, `local` dùng trong function để giới hạn phạm vi biến, nhưng **Bash có dynamic scoping** đối với biến local: một function được gọi có thể nhìn thấy biến local của caller nếu trùng tên và không có shadowing phù hợp.

Vì vậy không nên viết thư viện phụ thuộc ngầm vào một biến tên `tmp` hoặc `result` nằm trong function ngoài. Ưu tiên nhận giá trị qua arguments và đặt tên local có ngữ nghĩa cụ thể.

Ví dụ:

~~~bash
lib_uppercase() {
    local value=$1
    printf '%s\n' "${value^^}"
}
~~~

`${value^^}` là cú pháp biến đổi chữ hoa **Bash-specific**, không phù hợp POSIX `sh`. Nếu thư viện cần chạy với `sh`, chọn công cụ/cú pháp khác.

### 12.2. Không tự thay PATH khi nạp

Một số thư viện cố “sửa PATH” ở top-level:

~~~bash
# Không nên làm âm thầm trong shared library:
# PATH="/my/tools:$PATH"
~~~

Điều này thay đổi thứ tự tìm lệnh, có thể khiến command chạy bản executable không dự định. Nếu PATH cần cấu hình, hãy để entry-point hoặc người quản lý môi trường quyết định, và kiểm tra `command -v` cùng version của tool trước khi gọi.

## 13. Tránh nạp nhiều lần, chu trình phụ thuộc và xung đột tên

Khi nhiều file library có thể source lẫn nhau, một thư viện có thể được nạp nhiều lần:

~~~text
main.sh
  ├─ source lib/logging.sh
  └─ source lib/report.sh
           └─ source lib/logging.sh
~~~

Nếu `logging.sh` chỉ khai báo functions, việc nạp lặp có thể chỉ định nghĩa lại function. Nhưng nếu có đăng ký trap, tăng counter, đổi PATH hoặc tạo temp file, việc nạp lại dễ gây side effect.

### 13.1. Include guard trong thư viện Bash

~~~bash
# lib/logging.sh (Bash-only, phải được source).

if [[ ${APP_LOGGING_LOADED-} == 1 ]]; then
    return 0
fi

app_log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

app_log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

APP_LOGGING_LOADED=1
~~~

Giải thích:

- `APP_LOGGING_LOADED` là một dấu hiệu trong **scope hiện tại**.
- Nếu đã nạp, `return 0` ngăn phần định nghĩa/khởi tạo chạy lại.
- Biến được đặt **sau** khi định nghĩa function hoàn tất để giảm rủi ro đánh dấu nạp thành công quá sớm.
- Prefix `app_` giảm xung đột tên function.
- Guard này là một quy ước của library, không tự giải quyết mọi vấn đề về version, multiple shell scopes hoặc reload code đang phát triển.

Nếu ứng dụng cần nạp lại code sau khi thay đổi, include guard có thể ngăn hành vi đó; phải có chính sách reload riêng. Đừng gỡ guard tùy tiện trong production nếu thư viện có side effect.

### 13.2. Circular dependency

Ví dụ `a.sh` source `b.sh`, còn `b.sh` lại source `a.sh`. Không có guard hoặc cấu trúc dependency rõ, chu trình có thể nạp đệ quy cho tới khi gặp lỗi/tài nguyên cạn.

Mô hình tốt hơn:

~~~text
common.sh        <- chỉ khai báo helper chung
   ^      ^
   |      |
a.sh          b.sh
   \          /
      main.sh
~~~

Đặt dependency chung ở một tầng thấp, entry-point chủ động load theo thứ tự đã định, tránh thư viện tự đi tìm và thực thi cả một cây phụ thuộc không rõ.

### 13.3. Guard không thay cho quản lý phiên bản

Giả sử một script cần `app_log_info` nhưng thư viện được nạp trước đó cung cấp implementation khác. Biến `APP_LOGGING_LOADED=1` có thể khiến script không nạp bản mong muốn.

Trong các công cụ lớn, cần quản lý version/API rõ ràng, giới hạn scope và kiểm tra function có đúng hợp đồng, hoặc chuyển sang hệ module/package của ngôn ngữ phù hợp khi độ phức tạp tăng.

## 14. Thư viện Bash: ví dụ hoàn chỉnh có caller

Mục tiêu là **đọc metadata một tệp**, không sửa dữ liệu. Tệp thư viện chỉ định nghĩa function, còn script chính xử lý arguments, điều kiện và mã thoát.

**Tệp thứ nhất — `lib/file-info.sh`**

~~~bash
# Requires Bash; intended for source only.

if [[ ${APP_FILE_INFO_LOADED-} == 1 ]]; then
    return 0
fi

app_log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

app_require_regular_file() {
    local path=$1

    if [[ ! -f "$path" ]]; then
        app_log_error "Not a regular file: $path"
        return 3
    fi
}

app_print_file_info() {
    local path=$1

    if ! app_require_regular_file "$path"; then
        return 3
    fi

    # Chỉ hiển thị tên (không đọc/nén/xóa file).
    printf 'file=%q\n' "$path"
}

APP_FILE_INFO_LOADED=1
~~~

**Tệp thứ hai — `bin/inspect-file.sh`**

~~~bash
#!/usr/bin/env bash

main() {
    if (( $# != 1 )); then
        printf 'Usage: %s FILE\n' "$0" >&2
        return 2
    fi

    local script_dir=''
    local lib=''

    script_dir=$(
        cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
        pwd -P
    ) || return 4

    lib="$script_dir/../lib/file-info.sh"

    if [[ ! -f "$lib" ]]; then
        printf 'Missing library: %s\n' "$lib" >&2
        return 4
    fi

    if source "$lib"; then
        :
    else
        local status=$?
        printf 'Library failed (code=%s)\n' "$status" >&2
        return 4
    fi

    app_print_file_info "$1"
}

main "$@"
exit $?
~~~

**Luồng thực thi:**

1. Entry-point kiểm tra số đối số.
2. Xác định đường dẫn library dựa trên file script.
3. Kiểm tra thư viện hiện diện (sơ bộ) và nạp bằng `source`.
4. Gọi function đã được nạp, truyền pathname qua `"$1"`.
5. Function kiểm tra và chỉ in kết quả trên stdout, in lỗi trên stderr.
6. `main` truyền status về entry-point, entry-point gọi `exit`.

Các ví dụ **không được thực thi chỉ bởi việc đọc bài**. Khi thực hành, tạo file trong một thư mục riêng, kiểm tra đường dẫn và nội dung trước khi chạy; chúng không yêu cầu thao tác thay đổi dữ liệu nguồn.

### 14.1. Giới hạn của ví dụ

- `-f` có thể theo symlink tới regular file; ví dụ không có chính sách chặn symlink. Với tác vụ nhạy cảm, bổ sung chính sách symlink/TOCTOU và kiểm tra tại thao tác thật.
- `printf '%q'` tạo biểu diễn Bash để debug, không phải format JSON hoặc binary để máy khác parse.
- Hàm `app_require_regular_file` trả status 0 theo trạng thái `if` khi file hợp lệ trong Bash thông thường; viết `return 0` tường minh sẽ dễ bảo trì hơn.
- Vì script hiện chỉ in metadata tên, không cần xử lý file handle. Nếu sau này mở/ghi file, phải kiểm soát lỗi và cleanup.

### 14.2. POSIX sh phiên bản tối giản

Nếu chỉ cần chia sẻ function trên `sh`, thư viện nên dùng `.` và cú pháp POSIX:

~~~sh
# lib/posix-helpers.sh
app_log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

app_is_regular_file() {
    [ -f "$1" ]
}
~~~

Caller:

~~~sh
#!/bin/sh

. ./lib/posix-helpers.sh || exit 4

if app_is_regular_file './sample.txt'; then
    printf 'File exists\n'
else
    app_log_error 'File does not exist'
    exit 3
fi
~~~

Dạng này phụ thuộc working directory cho `./lib/posix-helpers.sh`; khi dùng thực tế, cần định vị thư viện theo hợp đồng triển khai. Các khác biệt handling lỗi `.` trong POSIX non-interactive shell cần được thử trên shell đích nếu load có thể thất bại.
## 15. PowerShell: dot-sourcing thực thi code trong scope hiện tại

PowerShell dùng **dot-sourcing operator** với cú pháp có **dấu cách sau dấu chấm**:

~~~powershell
. ./lib/common.ps1
~~~

Hoặc nạp đường dẫn từ biến:

~~~powershell
$libraryPath = './lib/common.ps1'
. "$libraryPath"
~~~

Khi dot-source, nội dung file `common.ps1` được **thực thi trong scope gọi nó**. Các function và biến được tạo theo quy tắc scope PowerShell và có thể tiếp tục tồn tại trong scope đó sau khi lệnh dot-source kết thúc.

Một thư viện mẫu:

~~~powershell
# lib/common.ps1
function Get-AppGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    "Hello, $Name"
}

$AppMode = 'development'
~~~

Sau khi dot-source:

~~~powershell
. ./lib/common.ps1

Get-AppGreeting -Name 'Lan'
$AppMode
~~~

Trong scope đang gọi, `Get-AppGreeting` và `$AppMode` có thể được sử dụng như những định nghĩa vừa được nạp.

### 15.1. PowerShell dot-sourcing không phải cú pháp dot của Bash

~~~powershell
# PowerShell:
. ./lib/common.ps1
~~~

~~~bash
# Bash/POSIX sh:
. ./lib/common.sh
~~~

Cùng dấu chấm nhưng hai file sử dụng ngôn ngữ, biến, function, quy tắc scope và logic lỗi khác nhau.

- PowerShell dùng `$Name`, `function Get-AppGreeting { ... }`, `param(...)`.
- Bash dùng `"$name"`, `greet_user() { ...; }`.
- PowerShell có **pipeline đối tượng**, cmdlet và các luồng Error/Verbose/Information; Bash thường truyền byte/text qua stdout/stderr.
- PowerShell dùng `&` làm call operator; Bash dùng `&` ở cuối command để đưa job chạy nền. Đây **không phải cú pháp tương đương**.

Không cố dot-source `common.sh` trong PowerShell hoặc `common.ps1` trong Bash chỉ vì cả hai là text.

### 15.2. PowerShell dot-sourcing và property access khác nhau

Trong PowerShell:

~~~powershell
# Dot-sourcing có dấu cách sau ".":
. ./lib/common.ps1

# Truy cập thuộc tính của object, không liên quan dot-sourcing:
$process.Name
~~~

Hai dấu chấm trông giống nhau nhưng có vai trò ngữ pháp khác. Đừng đọc `$obj.Name` như lệnh nạp tệp.

## 16. PowerShell: dot-sourcing so với call operator &

Xét tệp `lib/show-mode.ps1`:

~~~powershell
# lib/show-mode.ps1
$AppMode = 'loaded'

function Get-AppMode {
    $AppMode
}
~~~

Khi gọi **dot-sourcing**:

~~~powershell
. ./lib/show-mode.ps1

# Trong scope đang gọi, hai tên được khai báo có thể truy cập.
$AppMode
Get-AppMode
~~~

Khi dùng call operator:

~~~powershell
& ./lib/show-mode.ps1

# Các khai báo bình thường trong script được thực thi
# ở script/child scope, không được nạp vào scope caller.
~~~

`&` giúp chạy script trong **child scope PowerShell** (trong cùng PowerShell process khi gọi một `.ps1` thông thường), thay vì nạp các định nghĩa thường vào scope caller. Không nên viết rằng `& ./file.ps1` luôn khởi tạo một OS process mới: chỉ những lời gọi như `pwsh -File ./file.ps1` mới yêu cầu process PowerShell mới theo cách đó.

Bảng so sánh:

| Câu lệnh | Scope thực thi file `.ps1` | Tác động chính |
| --- | --- | --- |
| `. ./lib/common.ps1` | Current scope | Định nghĩa function/biến thường có thể còn ở caller |
| `& ./lib/common.ps1` | Child/script scope | Hàm/biến bình thường không tự export sang caller |
| `./lib/common.ps1` | Gọi script | Tương tự cách chạy script, không phải dot-sourcing |
| `pwsh -File ./lib/common.ps1` | Process PowerShell mới | Trạng thái process con không tự quay về session cha |
| `Import-Module ...` | Module scope và cơ chế import/export | Dùng để công bố API của module một cách có chủ đích |

**Giới hạn của child scope:** không coi `&` là sandbox bảo mật. Code vẫn có thể ghi file, gọi network, sửa environment process, thao tác `global:` hoặc gọi lệnh có tác động. Scope chủ yếu kiểm soát **phạm vi tên/biến/function**, không cấp phát quyền bảo mật độc lập.

### 16.1. Chọn cách chạy theo ý định

- Muốn **dùng các function được khai báo** trong một file helper ở caller: cân nhắc `. ./helpers.ps1`.
- Muốn **chạy một tác vụ độc lập** và chỉ lấy kết quả: dùng `& ./job.ps1` (hoặc gọi trực tiếp) trong PowerShell.
- Muốn **API tái sử dụng có quản lý namespace/export/dependency**: dùng module `.psm1` và `Import-Module`.
- Muốn **cách ly process và mã thoát**: dùng `pwsh -File` hoặc một cơ chế tạo process phù hợp, không nhầm nó với call operator đơn thuần.

## 17. PowerShell: scope nơi đặt dot-sourcing quyết định tên nào tồn tại

Một điểm dễ bỏ sót: dot-sourcing nạp vào **scope hiện tại tại nơi lệnh được thực thi**. Nếu đặt dot-sourcing **bên trong function**, các function/biến được khai báo có thể chỉ tồn tại trong phạm vi function đó:

~~~powershell
function Invoke-UsingLibrary {
    # Dot-source trong scope của chính function.
    . ./lib/common.ps1

    # Dùng được ngay bên trong scope đang gọi dot-source.
    Get-AppGreeting -Name 'Lan'
}

Invoke-UsingLibrary
~~~

Sau khi `Invoke-UsingLibrary` kết thúc, không nên giả định `Get-AppGreeting` được đăng ký ở global scope của session. Cách chắc chắn hơn là nạp ở **script scope phù hợp** nếu mọi function trong script cần dùng, hoặc chuyển sang module với export rõ.

### 17.1. Không dùng $global: để chữa mọi lỗi scope

Có thể ép tạo tên ở global scope, nhưng:

~~~powershell
# Không nên dùng như cách sửa tổng quát:
# $global:AppMode = 'production'
~~~

Điều này gây xung đột giữa các script/module và khiến trạng thái phiên khó kiểm soát. Khi thư viện phát triển lớn, dùng module với command export rõ ràng thay vì lan truyền biến global tùy tiện.

### 17.2. Một file có param block cũng có thể dot-source

PowerShell có thể nhận tham số khi chạy script có `param(...)`. Ví dụ:

~~~powershell
# lib/describe.ps1
param(
    [string] $Label = 'default'
)

function Get-AppLabel {
    $Label
}
~~~

Nạp kèm tham số theo syntax của PowerShell:

~~~powershell
. ./lib/describe.ps1 -Label 'release'

Get-AppLabel
~~~

Tuy vậy, dot-sourcing vẫn thực thi trong scope hiện tại. Khi một file được thiết kế để **được import chỉ như thư viện**, cách dễ bảo trì hơn là đặt input vào **tham số của từng function** thay vì đặt param block top-level rồi tạo dependency lên biến `$Label` trong scope caller.

## 18. Tìm đường dẫn thư viện PowerShell bằng $PSScriptRoot

Nếu một entry-point `bin/inspect-logs.ps1` muốn nạp `lib/common.ps1`, đường dẫn tương đối `./lib/common.ps1` sẽ phụ thuộc current working directory, không nhất thiết là thư mục dự án.

Trong script PowerShell `.ps1`, `$PSScriptRoot` thường tham chiếu **thư mục chứa file script đang thực thi**. Sử dụng nó để xây đường dẫn rõ:

~~~powershell
# bin/inspect-logs.ps1
$libraryPath = Join-Path -Path $PSScriptRoot -ChildPath '../lib/common.ps1'

if (-not (Test-Path -LiteralPath $libraryPath -PathType Leaf)) {
    throw "Missing library: $libraryPath"
}

. "$libraryPath"

Get-AppGreeting -Name 'Lan'
~~~

Giải thích:

- `Join-Path` ghép đường dẫn theo provider/path syntax phù hợp thay vì nối chuỗi bằng tay.
- `$PSScriptRoot` không có nghĩa là CWD của terminal.
- `Test-Path -LiteralPath` giúp kiểm tra đúng đường dẫn, kể cả chứa `[ ]` hoặc wildcard literal.
- `. "$libraryPath"` dot-source tệp đã xác định.
- Hàm `Get-AppGreeting` sẵn trong scope phù hợp để script gọi sau đó.

Đây chỉ là **kiểm tra file có tồn tại tại thời điểm quan sát**. Nó không xác minh file đáng tin, có đúng version hoặc không bị thay đổi giữa lúc kiểm tra và lúc load.

### 18.1. Khi dùng trong PowerShell module

Trong file `.psm1`, `$PSScriptRoot` cũng thường hữu ích để xác định các file helper nằm cạnh module. Nhưng quyết định **dot-source helper trong module scope** hay `Import-Module` một module con là thiết kế dependency/export, không chỉ là phép nối đường dẫn.

### 18.2. Biến $MyInvocation không luôn là cách thay thế trực tiếp

PowerShell còn có `$MyInvocation` với thông tin lệnh gọi và script. Tuy nhiên những thuộc tính như `$MyInvocation.PSScriptRoot` hoặc `$MyInvocation.MyCommand.Path` có ngữ nghĩa phụ thuộc ngữ cảnh và có thể khác `$PSScriptRoot`. Khi bạn cần thư mục của file script đang chạy, ưu tiên API trực tiếp `$PSScriptRoot` trong ngữ cảnh nó được hỗ trợ, không sao chép ngẫu nhiên thuộc tính của caller.

## 19. PowerShell: chức năng, tham số và luồng đầu ra của library

Một file helper không nên phát log vào **Success stream** ngay khi dot-source, vì caller có thể đang xây output JSON hoặc chuỗi dữ liệu để pipeline khác xử lý.

**Tệp `lib/report-helpers.ps1`:**

~~~powershell
function Get-AppFileSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    $item = Get-Item -LiteralPath $Path -ErrorAction Stop

    if ($item.PSIsContainer) {
        throw "Expected file, got directory: $Path"
    }

    Write-Verbose "Reading metadata of $Path"

    [pscustomobject]@{
        FullName = $item.FullName
        Bytes    = $item.Length
    }
}
~~~

**Caller `bin/report.ps1`:**

~~~powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $Path
)

$helper = Join-Path $PSScriptRoot '../lib/report-helpers.ps1'

if (-not (Test-Path -LiteralPath $helper -PathType Leaf)) {
    throw "Missing helper library: $helper"
}

. "$helper"

# Chỉ phát dữ liệu từ function khi caller chủ động gọi.
Get-AppFileSummary -Path $Path -Verbose
~~~

Trong lời gọi này:

1. `report-helpers.ps1` được dot-source, chỉ **định nghĩa function**.
2. `Get-AppFileSummary` được gọi với đối số rõ ràng.
3. `Get-Item -LiteralPath` đọc metadata file đã chỉ định.
4. `-ErrorAction Stop` khiến lỗi không đọc được file đi vào terminating error phù hợp.
5. `Write-Verbose` ghi diagnostic ở luồng `4` thay vì làm nhiễu Success.
6. `[pscustomobject]` là dữ liệu trên pipeline để caller tiếp tục xử lý.

Thí dụ này **chỉ đọc metadata**, không thay đổi file đầu vào.

### 19.1. Không gọi Write-Host để trả dữ liệu cho pipeline

~~~powershell
# Không nên trong hàm dùng làm data provider:
# Write-Host "Result: $result"
~~~

Trong PowerShell hiện đại, `Write-Host` liên quan đến Information stream; nó không phải API để trả đối tượng dữ liệu cho lệnh `Where-Object` hoặc `ConvertTo-Json`. Dùng output expression hoặc `Write-Output` cho dữ liệu chính và `Write-Verbose`/`Write-Information` cho chẩn đoán.

### 19.2. Đừng vô tình phát giá trị top-level khi nạp

~~~powershell
# Anti-pattern trong library:
# "Loading library..."
# Get-Date
~~~

Các biểu thức được phát từ file dot-source có thể trở thành **Success output của chính lời gọi dot-source**, khiến output của caller xuất hiện thêm các record không mong muốn. Nếu cần thông báo nạp, dùng `Write-Verbose` theo policy hoặc logging có kiểm soát; thư viện lý tưởng không phát dữ liệu business khi được nạp.

## 20. Dot-sourcing không tương đương Import-Module

PowerShell có hệ thống **module** dùng file `.psm1` hoặc manifest `.psd1`. Đây là cơ chế được thiết kế cho chức năng tái sử dụng, với module scope, command export, dependency và metadata.

Ví dụ module `lib/AppTools.psm1`:

~~~powershell
# AppTools.psm1

function Get-AppGreeting {
    [CmdletBinding()]
    param([string] $Name = 'world')

    "Hello, $Name"
}

function Invoke-PrivateHelper {
    'internal-only'
}

Export-ModuleMember -Function Get-AppGreeting
~~~

Caller:

~~~powershell
$modulePath = Join-Path -Path $PSScriptRoot -ChildPath '../lib/AppTools.psm1'

Import-Module -Name $modulePath -ErrorAction Stop

Get-AppGreeting -Name 'Lan'
~~~

Điểm khác biệt:

- `Import-Module` là cơ chế nhập API của module, không tương đương “chép tất cả biến/function vào global scope”.
- `Export-ModuleMember` cho phép module kiểm soát command nào được export; helper không export thường không được dùng trực tiếp như API công khai.
- Module có **scope riêng**, góp phần giảm xung đột tên và side effect từ biến nội bộ.
- Module hỗ trợ metadata/version/dependency tốt hơn dot-sourcing file helper rời rạc.
- **Import không phải sandbox:** mã trong module cũng được thực thi và có quyền theo process/user, nên vẫn phải tin cậy nguồn.

### 20.1. Khi nào dùng dot-source, khi nào dùng module?

| Hoàn cảnh | Cách thường hợp lý | Lý do |
| --- | --- | --- |
| Hai script nhỏ cùng repository chia sẻ vài hàm | Dot-source `helpers.ps1` | Đơn giản, phụ thuộc rõ |
| Cần helpers trong nội bộ một `.psm1` | Dot-source helper **bên trong module** | Helpers cùng module scope |
| Thư viện dùng cho nhiều project/người dùng | `Import-Module` | Có module API, export, version |
| Script chỉ cần chạy một tác vụ và trả kết quả | `& ./job.ps1` | Không phải nạp định nghĩa vào caller |
| Cần OS process riêng và exit code độc lập | `pwsh -File ...` | Ranh giới process rõ |
| Nhận tệp từ nguồn không tin cậy | Không dot-source/import trực tiếp | Vì nạp code là thực thi code |

### 20.2. Export-ModuleMember không phải lệnh dành cho file .ps1 bất kỳ

`Export-ModuleMember` có ngữ nghĩa trong **module context**, không phải lệnh để biến mọi file dot-sourced `.ps1` thành một module chỉ bằng một dòng. Khi phát triển API lâu dài, chọn mô hình module thật với `.psm1`/manifest; khi chỉ cần vài helper nội bộ, dot-sourcing là đủ nếu quản lý scope có kỷ luật.
## 21. Kiểm tra lỗi khi nạp file PowerShell

Nạp thư viện cũng có thể thất bại: file không tồn tại, không đủ quyền, syntax error, dependency thiếu, hoặc code top-level tự ném terminating exception.

Ví dụ entry-point PowerShell:

~~~powershell
$library = Join-Path -Path $PSScriptRoot -ChildPath '../lib/common.ps1'

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) {
    throw "Required library not found: $library"
}

try {
    . "$library"
}
catch {
    throw "Cannot load library '$library': $($_.Exception.Message)"
}
~~~

`try/catch` xử lý **terminating errors** của quá trình load. Nhưng nếu code trong file được dot-source phát **non-terminating errors** bằng `Write-Error` mà vẫn tiếp tục, `catch` **không mặc nhiên chạy**. Trong thư viện dùng chung, hãy quyết định failure contract rõ:

- Với điều kiện không thể cung cấp API hợp lệ, library nên `throw`.
- Với thao tác dữ liệu không bắt buộc, cân nhắc trả kết quả/status qua function và để caller xử lý.
- Không giả định thêm `-ErrorAction Stop` sau một toán tử dot-source sẽ có đúng tác dụng của common parameter trên mọi file/cú pháp.
- Với cmdlet bên trong library, dùng `-ErrorAction Stop` ở thao tác bắt buộc khi cần biến non-terminating error thành lỗi bắt được.

### 21.1. Script bị chặn bởi Execution Policy

Ở một số máy Windows, PowerShell execution policy có thể chặn việc chạy/dot-source `.ps1`. Đây là một nguyên nhân phổ biến của lỗi load.

**Không nên tự động vô hiệu hóa execution policy** hoặc yêu cầu người học chạy thiết lập lỏng lẻo chỉ để vượt qua một lỗi. Execution policy là cơ chế hạn chế hành vi nạp script, **không phải ranh giới bảo mật tuyệt đối**; hãy kiểm tra policy hiệu lực và yêu cầu tổ chức trước khi chọn cách triển khai script đã ký, trusted source hay cơ chế module được phê duyệt.

### 21.2. Nạp library từ một path đã xác minh

`Test-Path` chỉ kiểm tra sự tồn tại tại một thời điểm. Nó không xác minh code **đáng tin** hay đảm bảo file không bị thay đổi ngay sau đó. Với thư viện được dùng trong CI/production, cần cân nhắc:

- Pin phiên bản commit/package hoặc checksum đáng tin.
- Kiểm tra quyền sở hữu và quyền ghi thư mục chứa thư viện.
- Không cho input người dùng tùy ý chọn file `.ps1` sẽ dot-source.
- Tránh PATH/library search dựa vào thư mục hiện tại ngoài ý muốn.
- Tách quyền của service account theo nguyên tắc tối thiểu cần thiết.

## 22. Bash: xử lý lỗi khi source và khác biệt với set -e

Tệp thư viện Bash có thể thất bại vì:

- Không tìm thấy file được chỉ định.
- File có lỗi cú pháp (ví dụ dấu ngoặc chưa đóng).
- Một lệnh top-level trả nonzero.
- Library gọi `return N` hoặc `exit N`.
- Shell options của caller khiến lỗi xử lý khác đi.

Mẫu kiểm tra load:

~~~bash
if [[ ! -f "$library" ]]; then
    printf 'Missing library: %s\n' "$library" >&2
    exit 4
fi

if source "$library"; then
    :
else
    status=$?
    printf 'Library load failed: code=%s\n' "$status" >&2
    exit 4
fi
~~~

Một tình huống khó: nếu file nguồn phát một lỗi ở giữa rồi dòng cuối cùng thực thi thành công, `source` có thể trả `0` theo status cuối, khiến caller tưởng load hoàn tất.

Ví dụ **phản diện** trong tệp được source:

~~~bash
# KHÔNG nên: thư viện nuốt lỗi trong quá trình khởi tạo.
# false
# printf 'Loaded\n'
~~~

Vì thế library phải **báo lỗi rõ và dừng bằng `return N`** khi một bước bắt buộc không hoàn thành. Đừng dựa vào việc có dòng báo lỗi ở stderr.

### 22.1. Vì sao set -e không thay thế thiết kế lỗi?

`set -e` chịu ảnh hưởng nhiều quy tắc ngữ cảnh như `if`, `while`, `&&`, `||`, function và pipeline. Đặc biệt nếu `source` được gọi **bên trong điều kiện `if source ...`**, hành vi của errexit đối với code được thực thi có thể khác kỳ vọng. Vì vậy:

~~~bash
# Không viết thư viện theo giả định rằng "false" tự dừng trong mọi caller.
app_initialize() {
    if required_command; then
        :
    else
        return 4
    fi
}
~~~

Đây là pattern **kiểm tra kết quả rõ**. Entry-point quyết định `exit`; library trả status từ function.

### 22.2. Lỗi thiếu file dot command trên POSIX sh

Theo POSIX `sh`, dấu chấm là một special builtin. Khi file được chỉ định không tìm thấy, hành vi shell **non-interactive** có thể nghiêm trọng hơn một lệnh external bình thường, gồm kết thúc shell trong những tình huống quy định. Đừng giả định mọi `. nonexistent` đều luôn có thể tiếp tục bằng `|| fallback` trên mọi shell.

Khi hỗ trợ nhiều triển khai `sh`, hãy xác minh file trước khi dot-source, xác định PATH tuyệt đối/rõ ràng, và thử trong môi trường đích. Với thư viện bắt buộc, quy tắc tốt là dừng công việc một cách chủ động khi file vắng mặt thay vì tiếp tục với API không đầy đủ.

## 23. Xung đột tên function, alias và module

Khi source/dot-source code vào current scope, các định nghĩa mới có thể **ghi đè tên đã tồn tại**.

Ví dụ Bash:

~~~bash
# Giả sử caller đã có function "log".
log() {
    printf 'Original log\n'
}

# Một thư viện khác cũng khai báo log() có thể ghi đè định nghĩa.
~~~

PowerShell có các loại command khác nhau:

~~~powershell
Get-Command Get-AppGreeting -All -ErrorAction SilentlyContinue
~~~

Lệnh trên giúp quan sát những định nghĩa `Get-AppGreeting` khả dụng trong session. PowerShell có quy tắc command precedence giữa alias, function, cmdlet, executable và module; không nên đặt tên helper chung chung như `get`, `ls` hoặc `write`.

**Chiến lược hạn chế xung đột:**

- Đặt prefix Bash function: `app_log_info`, `app_parse_path`.
- Đặt tên PowerShell theo dạng Verb-Noun có prefix/noun rõ: `Get-AppFileSummary`, `Test-AppConfig`.
- Dùng `Import-Module` và export API hạn chế khi code có nhiều người dùng.
- Tránh xóa các function đã có của caller khi unload thư viện, trừ khi có contract rõ về ownership.
- Cân nhắc version/API compatibility khi nhiều project dùng chung một helper file.
- Không thay đổi alias toàn session chỉ để một helper gọi được.

### 23.1. PowerShell module scope giúp tổ chức, không thay quyền thực thi

Module có thể quản lý API/export, nhưng vẫn có thể chứa code top-level và vẫn chạy với quyền của process. Không được coi việc module “ẩn” helper là ngăn truy cập dữ liệu nhạy cảm. Scope và bảo mật là hai vấn đề khác nhau.

## 24. Bảo mật khi nạp thư viện

Nạp thư viện là **thực thi code**, vì vậy phải xem file như một phần của trust boundary:

| Rủi ro | Ví dụ | Cách giảm thiểu |
| --- | --- | --- |
| Library path bị đổi | Source một file cùng tên ở CWD/PATH | Dùng đường dẫn rõ, kiểm tra ownership và version |
| File được thay thế | Người khác có quyền ghi vào thư mục `lib/` | Hạn chế quyền ghi, pin artifact đáng tin |
| Code top-level có side effect | Library đổi PATH, CWD, trap, ghi file | Kiểm tra code, giữ library chỉ khai báo |
| Tên function bị đè | `log()` hoặc `Get-Data` trùng tên | Prefix, module scope/export |
| Quá nhiều quyền | Process có quyền xóa cấu hình/secret | Dùng tài khoản đặc quyền tối thiểu |
| Đưa input vào command text | `eval "source $file"` / `Invoke-Expression` | Truyền pathname như dữ liệu đã quote |
| Log nhạy cảm | In token trong Verbose/Debug | Giới hạn và che dữ liệu log |
| Dependency không cố định | Tải library “latest” ở runtime | Pin version, kiểm tra nguồn trước khi sử dụng |

### 24.1. Quoting không phải kiểm tra độ tin cậy

~~~bash
# Đúng về ranh giới pathname:
source "$library"

# Nhưng vẫn thực thi mọi lệnh trong file đó.
~~~

~~~powershell
# Đúng về cú pháp pathname:
. "$library"

# Nhưng file vẫn là code PowerShell được thực thi.
~~~

Hai ví dụ đều **không an toàn** nếu chính file thư viện đến từ nguồn không được tin cậy. Dấu nháy chỉ ngăn shell tách/diễn giải pathname sai; nó không thẩm định nội dung code.

### 24.2. Không dùng thư viện như file .env

Không tự làm:

~~~bash
# Nguy hiểm nếu file không tin cậy:
# source ./settings.env
~~~

hoặc:

~~~powershell
# Nguy hiểm nếu file không tin cậy:
# . ./settings.ps1
~~~

chỉ để đọc dữ liệu cấu hình. Chọn định dạng cấu hình có parser an toàn và schema rõ: JSON, TOML hoặc key=value với luật dữ liệu hạn chế. Ngay cả khi đã parse, vẫn cần validation path, kiểu dữ liệu, quyền và mức độ lộ secret.

### 24.3. Không dùng eval hoặc Invoke-Expression làm trình nạp

Ví dụ anti-pattern:

~~~bash
# Sai: biến dữ liệu thành code shell mới.
# eval "source $library"
~~~

~~~powershell
# Sai: nội suy pathname vào biểu thức code.
# Invoke-Expression ". $library"
~~~

Truyền trực tiếp pathname đã quote cho builtin/operator tương ứng. Khi chương trình cần các tham số, dùng argv list hoặc PowerShell parameter binding, không tự lắp một chuỗi command rồi parse lại.

## 25. Chẩn đoán khi nạp thất bại

Một quy trình debug có thể lặp lại:

1. **Xác định đúng shell:** `bash`, POSIX `sh`, `pwsh` hay Windows PowerShell 5.1?
2. **Xác định ý định:** cần nạp function vào caller hay chạy một script độc lập?
3. **Kiểm tra pathname:** tệp thư viện có tồn tại ở đường dẫn được giải quyết thực tế không?
4. **Xác định CWD/script directory:** có đang nhầm `./lib/...` với thư mục chứa entry-point?
5. **Kiểm tra quoting:** đường dẫn có dấu cách, dấu `[`, dấu `-` hoặc wildcard không?
6. **Kiểm tra loại file:** library Bash có bị gọi trong `sh` hoặc PowerShell không?
7. **Xem status và lỗi:** `source` có trả nonzero, `catch` có bắt terminating error, stdout/stderr có ghi gì?
8. **Kiểm tra function sau load:** `declare -F`, `command -v`, `Get-Command`.
9. **Kiểm tra side effect:** PATH, CWD, shell options, trap, env, alias có bị thay đổi?
10. **Kiểm tra version và quyền:** file có đúng bản mong đợi và được phép nạp theo policy không?
11. **Kiểm tra xung đột tên:** có function/module khác đã định nghĩa cùng API không?
12. **Chỉ sau đó** mới chạy tác vụ chính hoặc lệnh có tác động lên dữ liệu.

### 25.1. Các lệnh quan sát trong Bash

~~~bash
printf 'Shell=%s\n' "$BASH_VERSION"
printf 'CWD=%s\n' "$PWD"

# Xem đường dẫn library có phải file không.
if [[ -f "$library" ]]; then
    printf 'Library exists: %q\n' "$library"
fi

# Xem tên function, không thực thi business logic.
declare -F app_log_info

# Kiểm tra một tên command trong môi trường.
command -v find
~~~

`declare -F` được dùng cho Bash; trong POSIX `sh` không có bảo đảm builtin này tồn tại. Khi cần debug lỗi load, có thể dùng `bash -n file.sh` để kiểm tra cú pháp theo Bash **mà không chạy body**, nhưng điều đó không kiểm tra side effect khi source, dependency, hoặc lỗi runtime.

Không bật `set -x` rộng rồi vô tình ghi token/password và pathname nhạy cảm vào stderr/CI log. Nếu dùng trace, giới hạn vùng và kiểm tra nội dung.

### 25.2. Các lệnh quan sát trong PowerShell

~~~powershell
$PSVersionTable.PSVersion
Get-Location

# Kiểm tra một thư viện theo đường dẫn literal.
Test-Path -LiteralPath $library -PathType Leaf

# Xem function đã tồn tại trong session chưa.
Get-Command Get-AppGreeting -ErrorAction SilentlyContinue

# Xem module đã import, nếu dùng module.
Get-Module
~~~

Để phát hiện syntax error mà không chạy script, PowerShell có parser API, nhưng điều đó không đảm bảo code chạy thành công. Khi thư viện được nạp có tác động quan trọng, cần kiểm thử bằng môi trường cô lập và quyền tối thiểu, không thực thi trực tiếp trên production để “thử xem sao”.

### 25.3. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Bash báo `source: command not found` | Đang chạy `sh` không hỗ trợ `source` | Dùng `. file` cho POSIX `sh` |
| Bash `No such file or directory` | CWD khác vị trí script | Dùng vị trí entry-point/đường dẫn rõ |
| Nạp xong vẫn không có function | Đã dùng `bash file` hoặc PowerShell `& file.ps1` | Nạp vào scope cần thiết bằng source/dot |
| Function chỉ dùng được trong một PowerShell function | Dot-source ở function scope | Nạp ở scope phù hợp hoặc dùng module |
| Nạp xong tên bị ghi đè | Helper trùng function/alias hiện có | Prefix hoặc module export rõ |
| Nạp xong CWD thay đổi | File library có `cd`/`Set-Location` top-level | Bỏ side effect khỏi library |
| Nạp xong pipeline có dòng thừa | File được load phát Success output | Chuyển log sang diagnostic, không phát business output lúc load |
| Script mất biến/tùy chọn | Chạy ở process/child scope khác mong đợi | Xác định scope và interface rõ |
| Shell đóng bất ngờ | Library gọi `exit` | Dùng `return` trong function/source file, entry-point xử lý exit |
| PowerShell báo script bị policy chặn | Execution policy hoặc restriction khác | Xem chính sách tổ chức, dùng nguồn/script được phê duyệt |
| Load không báo lỗi nhưng API thiếu | Lỗi khởi tạo bị nuốt, source trả status cuối 0 | Kiểm tra bước bắt buộc, throw/return nonzero |
| Library bị import hai lần | Không có guard/cơ chế module phù hợp | Include guard hoặc module, chính sách reload |
| Một helper phụ thuộc helper khác mà không có | Thứ tự load/dependency sai | Tạo dependency graph rõ, kiểm tra khi load |
## 26. Quy trình áp dụng vào dự án thật

Khi chuyển code từ một script dài sang thư viện dùng chung, không cần tách mọi dòng thành file ngay lập tức. Một quy trình có kiểm soát:

1. **Xác định API cần dùng lại:** ví dụ hàm `app_require_file` và `app_log_info`, không phải toàn bộ main.
2. **Chọn shell đích:** Bash, POSIX `sh` hay PowerShell; không hứa chạy đa nền tảng nếu code dùng tính năng riêng.
3. **Tách file thư viện:** giữ function definitions, tránh gọi main ở top-level.
4. **Quản lý dependency:** library nào nạp library nào, thứ tự và version ra sao.
5. **Chọn đường dẫn tin cậy:** ưu tiên dựa trên vị trí entry-point/script/module; không dựa vào CWD tình cờ.
6. **Nạp đúng cú pháp:** Bash `source`/`.`, POSIX `.`, PowerShell `. file.ps1` hoặc `Import-Module`.
7. **Xác thực load:** xử lý lỗi mở file, lỗi parse, function/API thiếu và dependency chưa thỏa.
8. **Gọi function bằng tham số rõ ràng:** không phụ thuộc biến global hoặc positional parameters ngầm.
9. **Kiểm soát output:** library phát dữ liệu khi function được gọi, không phát log business ngay lúc load.
10. **Đo side effect:** CWD, PATH, env, trap, preference, session scope trước/sau load.
11. **Thử trạng thái lỗi:** file vắng, quyền thiếu, tham số rỗng, phiên bản không đúng.
12. **Chỉ sau kiểm thử** mới dùng trong CI/job có tác động trên dữ liệu thật.

### 26.1. Ví dụ tách lớp đúng trách nhiệm

~~~text
Entry point
  - parse arguments
  - validate environment / library path
  - load trusted library
  - call required function
  - check status / catch error
  - set final exit code

Library
  - declare functions
  - validate function parameters
  - return values or errors according to contract
  - avoid changing CWD, PATH, trap, global options
  - no main invocation at import time
~~~

Bố cục này nối với những kiến thức về **quoting**, **đường dẫn**, **luồng và redirection**, **mã thoát** và **cấu trúc script**. Thư viện tốt không chỉ giảm số dòng lặp lại; nó còn khiến chương trình **dễ kiểm tra lúc nào đã chạy thật và lúc nào mới chỉ nạp định nghĩa**.

## 27. Bài tập thực hành

### Bài tập A — Bash source so với chạy process con

Tệp `settings.sh` có:

~~~bash
APP_COLOR='blue'
~~~

Dự đoán giá trị `APP_COLOR` trong shell cha sau hai trường hợp:

~~~bash
# Trường hợp 1
bash ./settings.sh
printf 'APP_COLOR=<%s>\n' "${APP_COLOR-unset}"

# Trường hợp 2
source ./settings.sh
printf 'APP_COLOR=<%s>\n' "${APP_COLOR-unset}"
~~~

**Định hướng:** chạy `bash ./settings.sh` không đẩy phép gán thường ở process con trở về cha; `source` gán trong shell hiện tại nên có thể nhìn thấy `blue`. Nếu biến cha đã được đặt trước, cần tính đến giá trị đó; bài này nên thử từ session sạch.

### Bài tập B — Vì sao source không chạy dưới sh?

Một script có shebang `#!/bin/sh` dùng:

~~~sh
source ./lib/helpers.sh
~~~

Nêu lỗi thiết kế và cách sửa.

**Đáp án:** `source` không phải POSIX `sh` builtin bắt buộc. Dùng `. ./lib/helpers.sh`, đồng thời bảo đảm nội dung thư viện không có cú pháp Bash-specific.

### Bài tập C — Đường dẫn chứa khoảng trắng

Giả sử thư viện nằm tại `./My Project/lib/common.sh`. Viết lệnh Bash và PowerShell thích hợp để nạp file có khoảng trắng.

**Đáp án:**

~~~bash
source './My Project/lib/common.sh'
~~~

~~~powershell
. './My Project/lib/common.ps1'
~~~

File `.sh` và `.ps1` là hai implementation khác nhau; không hoán đổi phần mở rộng để “dịch” code.

### Bài tập D — Nạp từ thư mục khác

Script `bin/main.sh` chạy từ CWD bất kỳ. Viết ý tưởng xác định path `lib/common.sh` của cùng project.

**Định hướng:** trong Bash dùng `${BASH_SOURCE[0]}` để lấy vị trí entry-point, giải quyết thư mục bằng subshell `cd` + `pwd` rồi xây path `../lib/common.sh`. Trong PowerShell dùng `$PSScriptRoot` và `Join-Path`. Kiểm tra symlink và trust theo hợp đồng triển khai.

### Bài tập E — return hay exit?

Tại sao thư viện Bash chỉ được source **không nên gọi `exit 1`** khi không thấy file config bắt buộc?

**Định hướng:** nó có thể đóng cả phiên shell đang nạp. Hãy trả nonzero qua function hoặc `return 1` từ file chỉ dành để source, để entry-point quyết định có kết thúc process hay không.

### Bài tập F — Nạp lại thư viện

Giả sử `main.sh` và `report.sh` đều source `logging.sh`, trong khi `report.sh` lại được nạp bởi `main.sh`. Nguy cơ gì nếu `logging.sh` tạo trap hoặc file tạm ở top-level?

**Định hướng:** tác vụ khởi tạo có thể chạy lặp, tạo nhiều tài nguyên/trap; thêm include guard cho code chỉ nguồn, chuyển side effects sang entry-point và tổ chức dependency graph không vòng.

### Bài tập G — PowerShell dot-sourcing so với &

Một file `helpers.ps1` chỉ khai báo `function Get-Answer { 42 }`. Dự đoán:

~~~powershell
& ./helpers.ps1
Get-Command Get-Answer -ErrorAction SilentlyContinue

. ./helpers.ps1
Get-Command Get-Answer -ErrorAction SilentlyContinue
~~~

**Định hướng:** `&` thực thi script trong child scope; function thông thường không được nhập vào caller. Dot-sourcing vào current scope tạo function khả dụng tại đó. Nếu trước đó function đã tồn tại từ một nguồn khác, kết quả cần phân biệt bằng session kiểm thử sạch.

### Bài tập H — Dot-source bên trong function

Tại sao một function `Initialize-Helpers` dùng `. ./helpers.ps1` có thể giúp function khác trong cùng session **không** nhìn thấy `Get-Helper` sau khi `Initialize-Helpers` trả về?

**Định hướng:** code được dot-source vào **scope hiện tại của function gọi**, không nhất thiết là global/script scope dự kiến. Chọn scope thích hợp hoặc module API.

### Bài tập I — Kiểm tra lỗi load

Bash caller cần lấy đúng status của `source "$library"`. Vì sao code sau có vấn đề?

~~~bash
if ! source "$library"; then
    status=$?
fi
~~~

**Đáp án:** `!` phủ định exit status. Ở nhánh if thành công do source thất bại, `$?` thường bằng 0; hãy dùng `if source ...; then ... else status=$? ... fi` để giữ mã gốc.

### Bài tập J — Library làm bẩn pipeline

File helper PowerShell có dòng ở top-level:

~~~powershell
Write-Output 'Library loaded'
~~~

Một script dot-source file rồi phát JSON. Tác hại là gì?

**Định hướng:** lời gọi dot-source có thể phát thêm dữ liệu Success, khiến output machine-readable chứa cả thông báo. Chỉ định nghĩa function ở top-level; dùng Verbose/Information có kiểm soát nếu thật sự cần log nạp.

### Bài tập K — .env có phải thư viện?

Một file `settings.env` do người dùng upload chứa những dòng có vẻ như `KEY=value`. Vì sao không nên tùy tiện `source` nó hoặc dot-source một bản `.ps1` được tạo từ đó?

**Định hướng:** source/dot-source là **thực thi mã**; cần parser dữ liệu an toàn, schema validation, quyền và trust boundary rõ.

### Bài tập L — Khi nào chọn Import-Module?

Một thư viện PowerShell có 20 function, cần chia sẻ cho nhiều dự án và có API công khai/riêng tư. Chọn dot-source mọi file hay module?

**Định hướng:** module `.psm1`/`.psd1` với `Import-Module`, export API và quản lý version thường hợp lý hơn. Dot-source một vài helper **bên trong module** vẫn có thể hữu ích nếu module tổ chức tốt.

### Bài tập M — Kiểm tra nguồn library

Trên một máy CI, PATH có thư mục do người dùng có quyền ghi đứng trước thư mục tin cậy. Một script dùng `source common.sh` mà không chỉ đường dẫn. Nêu rủi ro.

**Định hướng:** nguy cơ nạp sai một file cùng tên từ đường dẫn không tin cậy hoặc khác phiên bản. Dùng đường dẫn tuyệt đối/rõ ràng tới artifact đã xác minh và hạn chế quyền ghi thư mục lib.

### Bài tập N — Hợp đồng scope và side effect

Một library Bash muốn “đảm bảo các command chạy được” nên đặt:

~~~bash
# Anti-pattern:
# cd /work
# PATH="/work/tools:$PATH"
# trap 'echo cleanup' EXIT
~~~

ở top-level. Nêu ít nhất ba hậu quả.

**Định hướng:** đổi CWD/path lookup/trap của caller; làm kết quả phụ thuộc thứ tự import; có thể ghi log/cleanup sai ngữ cảnh. Chuyển phần môi trường thành thiết lập có chủ đích ở entry-point hoặc API function rõ.

## 28. Checklist trước khi nạp một thư viện shell

- [ ] Tôi biết chính xác shell đang chạy: Bash, POSIX `sh` hay PowerShell?
- [ ] Tôi thực sự muốn **nạp function** hay chỉ **chạy một tác vụ riêng**?
- [ ] Trong Bash, tôi dùng `source` hoặc `. file` đúng cú pháp?
- [ ] Trong POSIX `sh`, tôi dùng `. file` và không dựa vào `source` hay Bash array?
- [ ] Trong PowerShell, tôi phân biệt `. file.ps1` với `& file.ps1` và `Import-Module`?
- [ ] Tôi đã xác định dot-source được gọi trong **scope nào**?
- [ ] Đường dẫn library có nguồn gốc rõ, độc lập với CWD ngẫu nhiên?
- [ ] Filename có dấu cách, wildcard hoặc dấu nháy được quote đúng?
- [ ] Library path và file source có **đủ tin cậy**, version phù hợp, quyền ghi hạn chế?
- [ ] Tôi đã kiểm tra file tồn tại, đồng thời hiểu phép kiểm tra không loại bỏ TOCTOU?
- [ ] Top-level library chỉ khai báo, không tự gọi main, xóa file hoặc gửi request?
- [ ] Library có tránh `exit`, `cd`, thay PATH, `set -e`, `trap` và log Success ngoài ý muốn?
- [ ] Hàm dùng tham số tường minh và trả status/output đúng hợp đồng?
- [ ] Nếu library có dependency, thứ tự load và vòng phụ thuộc đã được xử lý?
- [ ] Nạp lặp có an toàn, hoặc có include guard/module management phù hợp?
- [ ] Tên function/module có thể xung đột với tên đã có trong caller không?
- [ ] Lỗi load/khởi tạo có được báo rõ, không bị che bởi lệnh cuối thành công?
- [ ] Khi cần dừng, entry-point quyết định exit code thay vì library tự kết thúc caller?
- [ ] Log không chứa secret/token hoặc pathname nhạy cảm không cần thiết?
- [ ] Có test cho thư viện vắng, nội dung sai, quyền thiếu, path có khoảng trắng và load lặp?
- [ ] Đã thử trên runtime/OS thực và kiểm tra function tồn tại sau khi load?

**Kết luận:** nạp thư viện shell không chỉ là “đọc một file”. Với **Bash**, `source file` và `. file` thực thi code trong shell hiện tại; với **POSIX `sh`**, dùng `. file`; với **PowerShell**, `. file.ps1` là dot-sourcing vào current scope, khác với `& file.ps1` hoặc `Import-Module`. Chọn đúng cú pháp, định vị library bằng đường dẫn tin cậy, bảo toàn quoting/argv, giữ code nạp chỉ khai báo, kiểm tra lỗi và tránh side effect top-level sẽ giúp nhiều script dùng chung function mà vẫn **an toàn, minh bạch và dễ kiểm tra**.
