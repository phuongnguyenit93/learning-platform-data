# Giữ stdout sạch khi hàm dùng trong pipeline

## 1. Bài toán: một dòng log có thể làm sai cả pipeline

Giả sử một hàm có nhiệm vụ xuất danh sách định danh người dùng, mỗi định danh trên một dòng. Bạn muốn nối nó với `sort`, `grep` hay một công cụ xử lý dữ liệu khác:

```sh
list_user_ids() {
    printf 'Đang lấy danh sách người dùng...\n'
    printf '%s\n' 'user-003' 'user-001' 'user-002'
}

list_user_ids | sort
```

Đầu ra bị trộn:

```text
user-001
user-002
user-003
Đang lấy danh sách người dùng...
```

Dòng thông báo không phải định danh người dùng nhưng vẫn đi vào `sort`, vì **cả dữ liệu lẫn thông báo cùng được ghi ra stdout**. Nếu công cụ phía sau kỳ vọng số, CSV, JSON Lines hoặc tên tệp, một dòng log có thể làm lỗi parser hoặc nguy hiểm hơn là tạo dữ liệu sai mà không có dấu hiệu rõ ràng.

Đây là bài học trong chương **Hàm và thư viện** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Bài gắn với mục tiêu làm chủ shell, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và cấu trúc script, đồng thời phân biệt cách xử lý dữ liệu trên Bash/POSIX sh với PowerShell và CMD để tự động hóa công việc an toàn, dễ kiểm tra.

**Mục tiêu học tập:**

1. Định nghĩa hợp đồng **stdout là dữ liệu**, **stderr là chẩn đoán** cho các hàm được gọi trong pipeline.
2. Viết hàm và thư viện shell không vô tình in log, banner hay kết quả trung gian lên stdout.
3. Hiểu tương tác giữa stdout, stderr, `printf`, `return`, `$?`, command substitution và pipeline.
4. Phân biệt chuyển hướng `2>`, `2>&1`, `1>&2` và các trường hợp cố ý gộp luồng.
5. Kiểm thử riêng dữ liệu stdout, chẩn đoán stderr và exit status.
6. Áp dụng nguyên tắc tương đương cho **PowerShell success stream** và tránh nhầm với `Write-Host`, `Write-Verbose` hay pipeline CMD.

## 2. Mô hình dữ liệu và chẩn đoán

Trên POSIX sh/Bash, mỗi tiến trình thông thường có các **file descriptor**:

| Descriptor | Tên | Vai trò thường gặp |
|---|---|---|
| 0 | stdin | Nhận dữ liệu đầu vào |
| 1 | stdout | Xuất kết quả để chương trình khác tiêu thụ |
| 2 | stderr | Thông báo lỗi, cảnh báo và chẩn đoán |

Một hàm shell không nhất thiết là tiến trình độc lập, nhưng các lệnh trong hàm vẫn ghi vào descriptor của môi trường đang thực thi. Khi gọi:

```sh
produce_data | consume_data
```

shell thiết lập **stdout của vế trái thành đầu vào của pipe**, được `consume_data` nhận qua stdin. stderr của vế trái thông thường vẫn hướng tới nơi chẩn đoán ban đầu, trừ khi bạn chuyển hướng nó.

```mermaid
flowchart LR
    F["Hàm produce_data"] -->|"fd 1: stdout / DATA"| P["pipe"]
    P -->|"fd 0: stdin"| C["Hàm/tiện ích consume_data"]
    F -->|"fd 2: stderr / LOG"| E["Terminal hoặc tệp log"]
    C -->|"stdout: kết quả tiếp theo"| O["Tệp hoặc pipeline kế tiếp"]
```

**Hợp đồng đề xuất cho một hàm tạo dữ liệu:**

- **stdout:** chỉ chứa bản ghi thuộc định dạng đã công bố; không có dòng `INFO`, banner, thời gian chạy, prompt hay ký tự trang trí.
- **stderr:** chẩn đoán, cảnh báo và báo lỗi (có thể tắt/điều chỉnh theo chế độ `quiet` hoặc `verbose`).
- **exit status:** `0` khi hoàn thành theo hợp đồng; khác `0` khi không hoàn thành; một số tiện ích có trạng thái nghiệp vụ đặc biệt phải được giải thích.
- **đầu vào:** tham số có ranh giới rõ ràng, stdin nếu được thiết kế để nhận pipeline; đường dẫn được quote phù hợp.

Điểm quan trọng: **ghi log vào stderr không tự động làm hàm thành công hay thất bại**. Nội dung luồng và mã thoát là hai cơ chế độc lập.

## 3. Sửa lỗi bằng cách tách stdout và stderr

Cách viết lại ví dụ mở đầu:

```sh
list_user_ids() {
    printf '%s\n' 'Đang lấy danh sách người dùng...' >&2
    printf '%s\n' 'user-003' 'user-001' 'user-002'
}

list_user_ids | sort
```

Kết quả mà `sort` nhận:

```text
user-001
user-002
user-003
```

Thông báo `Đang lấy danh sách người dùng...` đi tới stderr, nên có thể vẫn hiện trong terminal **ngoài luồng dữ liệu**, nhưng không trở thành một bản ghi để sắp xếp.

### Cú pháp cần nhớ

```sh
# Mặc định: stdout của printf
printf '%s\n' 'DATA'

# Chỉ thông báo ra stderr
printf '%s\n' 'INFO: bắt đầu' >&2

# Ghi stdout vào tệp, để stderr ở đích cũ
list_user_ids > './ids.txt'

# Ghi stderr vào tệp, để stdout ở đích cũ
list_user_ids 2> './diagnostics.log'

# Tách cả hai luồng vào hai tệp khác nhau
list_user_ids > './ids.txt' 2> './diagnostics.log'
```

Ký hiệu `>&2` trong `printf ... >&2` nghĩa là chuyển stdout **của riêng lệnh printf này** đến descriptor 2. Điều đó **không** đổi stdout của cả hàm sang stderr và không làm các lệnh dữ liệu phía sau bị chuyển nhầm.

**Không cần tạo tệp log nếu mục tiêu chỉ là in chẩn đoán trên terminal.** Thao tác `printf ... >&2` không thêm dependency ngoài vào hàm POSIX sh.

## 4. Tạo helper log để thống nhất quy ước

Với một thư viện có nhiều hàm, nên tập trung cách ghi chẩn đoán:

```sh
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

emit_names() {
    if [ "$#" -eq 0 ]; then
        log_error 'Cần ít nhất một tên'
        return 2
    fi

    log_info 'Đang xuất danh sách'
    printf '%s\n' "$@"
}

emit_names 'Lan Anh' 'Minh' 'Hoa' | sort
```

Ở đây:

- `log_info`, `log_error` chỉ ghi vào stderr; gọi chúng **không làm bẩn dữ liệu** của `emit_names`.
- `"$*"` trong helper được dùng **để tạo một câu thông báo**, không dùng để tái tạo danh sách đối số của một chương trình; với dữ liệu, sử dụng `"$@"`.
- `printf '%s\n' "$@"` phát từng đối số thành một dòng và không diễn giải dữ liệu như chuỗi định dạng.
- `return 2` là trạng thái lỗi của hàm, **khác với** việc in văn bản `ERROR`.

Đây là ví dụ **giao thức một bản ghi trên một dòng**. Nếu mỗi giá trị có thể chứa newline, giao thức dòng không còn giữ nguyên ranh giới bản ghi. Khi đó phải chọn định dạng có escaping, JSON Lines, hoặc giao thức byte như NUL với công cụ hỗ trợ.

### 4.1. Không để một lời gọi log quyết định trạng thái hàm

Một lỗi thiết kế khác:

```sh
check_input_bad() {
    test -r "$1"
    printf 'Đã kiểm tra đầu vào\n' >&2
}
```

Hàm này thường trả **0** vì lệnh cuối là `printf` thành công, ngay cả khi `test -r` trả khác 0. Dữ liệu stdout đã sạch, nhưng **mã thoát bị che**.

Sửa bằng kiểm tra tường minh:

```sh
check_input() {
    if [ "$#" -ne 1 ] || [ ! -r "$1" ]; then
        log_error 'Thiếu đúng một tệp đọc được'
        return 2
    fi

    log_info 'Đầu vào có thể đọc theo kiểm tra hiện tại'
    return 0
}
```

Nếu việc đọc thật xảy ra sau đó, script vẫn phải xử lý lỗi mở/đọc thực tế: kết quả `test -r` chỉ là kiểm tra tại một thời điểm, không bảo đảm file không thay đổi.

## 5. Vì sao `printf` phù hợp hơn `echo` cho thư viện?

`echo` thuận tiện để in chữ cố định, nhưng cách xử lý `-n`, backslash escape và option khác có thể không nhất quán giữa shell:

```sh
value='-n'

# Có thể không in chuỗi như dự kiến tùy echo của shell
echo "$value"

# Truyền giá trị qua format cố định, nhất quán hơn
printf '%s\n' "$value"
```

Quy tắc:

1. Dùng **format cố định** `printf '%s\n' "$value"`; không dùng `printf "$value"` nếu giá trị do người dùng hoặc chương trình khác cung cấp, vì dấu `%` có ý nghĩa trong format.
2. Nếu xuất nhiều bản ghi, `printf '%s\n' "$@"` thích hợp cho từng đối số; riêng trường hợp **không có đối số**, nhiều shell vẫn có hành vi format với đối số mặc định, nên phải quyết định rõ có xuất dòng rỗng hay không (ví dụ kiểm tra `$#` trước).
3. Nếu dữ liệu là **binary**, không coi stdout của hàm văn bản/command substitution là byte buffer an toàn; cần thiết kế cách truyền byte trực tiếp qua pipe/tệp và kiểm tra chương trình tương thích.
4. Nếu dữ liệu cần giữ nguyên newline cuối, đừng gói nó vào một lệnh command substitution mà không xét phép loại bỏ newline cuối của shell.

**Không dùng `echo` hoặc `printf` để in biến bí mật trong log.** Log có thể được thu thập ở nơi khác, kể cả khi đặt trên stderr.

## 6. Command substitution làm lộ rõ hợp đồng stdout

Một hàm có thể được gọi trực tiếp trong pipeline hoặc được dùng bên trong **command substitution**:

```sh
value=$(get_value)
```

Shell thay `$(get_value)` bằng **stdout** mà hàm phát ra, không phải nội dung stderr. Do đó, một dòng log nhầm trên stdout có thể trở thành **một phần giá trị biến**.

```sh
get_config_bad() {
    printf 'Đang tải cấu hình\n'
    printf '%s\n' 'production'
}

mode=$(get_config_bad)
printf 'mode=<%s>\n' "$mode"
```

Biến `mode` thường chứa **hai dòng**: lời thông báo và giá trị `production`. Nếu sau đó dùng `case "$mode" in production) ...`, điều kiện sẽ không khớp như dự kiến.

Sửa:

```sh
get_config() {
    printf 'INFO: Đang tải cấu hình\n' >&2
    printf '%s\n' 'production'
}

mode=$(get_config)
rc=$?
if [ "$rc" -ne 0 ]; then
    printf 'Không nhận được cấu hình, mã %s\n' "$rc" >&2
    exit "$rc"
fi
printf 'mode=<%s>\n' "$mode"
```

Thông báo vẫn có thể xuất hiện trên terminal qua stderr, còn `mode` chỉ chứa giá trị. **Lưu `$?` ngay sau phép gán** nếu bạn cần biết trạng thái hàm trong command substitution.

### 6.1. Phép thay thế lệnh không giữ nguyên mọi byte

Trong POSIX sh/Bash, command substitution **bỏ các ký tự newline ở cuối** đầu ra. Nếu hàm phát:

```sh
get_line() {
    printf 'value\n\n'
}

x=$(get_line)
printf 'Đã thu: <%s>\n' "$x"
```

thì `x` thường chỉ có `value`. Các newline cuối bị loại bỏ theo quy tắc shell; đây **không phải** lỗi do chèn log.

Command substitution cũng không phải chỗ thích hợp để giữ nguyên chuỗi byte chứa NUL; Bash không thể lưu byte NUL trong biến shell. Với dữ liệu lớn hoặc nhị phân, **truyền trực tiếp qua pipeline/tệp** thay vì nhét toàn bộ vào biến.

### 6.2. Bẫy khi dùng `local` hoặc công cụ bọc

Trong Bash, hai lệnh sau không nhất thiết cho cùng kết quả về mã:

```bash
demo_bad() {
    local result=$(false)
    printf 'Trạng thái có thể bị che: %s\n' "$?" >&2
}

demo_good() {
    local result
    result=$(false)
    local rc=$?
    printf 'Trạng thái phép gán: %s\n' "$rc" >&2
    return "$rc"
}
```

`local` là builtin Bash có trạng thái riêng; lệnh khai báo `local result=$(...)` có thể che mã lỗi của command substitution. Trong `demo_good`, việc tách khai báo và phép gán giúp nhận mã từ `false`. Khi cần chính xác hơn, khai báo `local result rc` trước, rồi `result=$(...)` và `rc=$?` sau đó.

## 7. Pipeline sạch dữ liệu vẫn cần truyền đúng trạng thái lỗi

Giả sử hàm lọc dòng chỉ muốn xuất những dòng chứa `ERROR`:

```sh
filter_errors() {
    if [ "$#" -ne 1 ]; then
        printf 'ERROR: cần một đường dẫn tệp\n' >&2
        return 2
    fi

    if [ ! -r "$1" ]; then
        printf 'ERROR: không đọc được %s\n' "$1" >&2
        return 3
    fi

    grep 'ERROR' "$1"
}

filter_errors './app.log' | sort
```

Hàm chỉ phát **dữ liệu grep** lên stdout, thông báo lỗi ra stderr. Nhưng điều đó chưa bảo đảm người gọi nhìn thấy mọi trạng thái:

- `grep` thường trả 0 khi có dòng khớp, **1 khi không có**, và lớn hơn 1 cho lỗi. Không có dòng khớp có thể là kết quả hợp lệ hoặc điều kiện thất bại, tùy hợp đồng hàm.
- Trên POSIX sh và Bash mặc định, mã của pipeline là mã **lệnh cuối** (ở đây là `sort`). `filter_errors` có thể trả khác 0 nhưng `sort` vẫn trả 0.
- Một hàm log ra stderr nhưng kết thúc bằng `printf` log thành công có thể vô tình biến lỗi thành mã 0 nếu không `return` hoặc chuyển trạng thái.

### 7.1. Hai chiến lược hợp lệ nhưng khác ngữ nghĩa

Nếu “không có ERROR” là **kết quả rỗng hợp lệ**, hãy chuyển riêng mã 1 của `grep` thành thành công:

```sh
filter_errors_allow_empty() {
    if [ "$#" -ne 1 ]; then
        printf 'ERROR: cần đúng một tệp\n' >&2
        return 2
    fi

    grep 'ERROR' "$1"
    rc=$?
    case "$rc" in
        0|1) return 0 ;;
        *) printf 'ERROR: grep không xử lý được tệp\n' >&2; return "$rc" ;;
    esac
}
```

Nếu “phải có ít nhất một dòng ERROR” là điều kiện bắt buộc, để nguyên `grep` trả 1 khi không khớp; gọi hàm trong ngữ cảnh kiểm tra trạng thái và phân loại từng mã. **Không tự ý dùng `|| true`** vì sẽ nuốt cả lỗi đọc tệp.

### 7.2. Bash `pipefail` và `PIPESTATUS`

Bash cung cấp tùy chọn `pipefail`:

```bash
(
    set -o pipefail
    false | true
    printf 'Mã pipeline có pipefail: %s\n' "$?" >&2
)
```

Kết quả mã thường là `1`, thay vì `0` theo mặc định. Mã tổng khi bật pipefail là mã **lệnh thất bại ngoài cùng bên phải**, hoặc 0 nếu tất cả thành công.

Để thu riêng mã của từng phần tử:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf 'Mã nguồn: %s; mã đích: %s\n' "${codes[0]}" "${codes[1]}" >&2
```

Mảng `PIPESTATUS` chỉ tồn tại trong Bash; phải sao chép **ngay sau pipeline** vì chính một lệnh log tiếp theo cũng có thể thay đổi giá trị.

**Chú ý `SIGPIPE`:** khi một người đọc như `head -n 1` hoặc `grep -q` ngừng đọc sớm, producer có thể nhận SIGPIPE. Khi bật pipefail, toàn pipeline có thể báo khác 0 dù consumer đã lấy đủ dữ liệu theo hợp đồng. Hãy định nghĩa rõ điều kiện thành công, không coi pipefail là lời giải tự động cho mọi pipeline.

### 7.3. Không chuyển lỗi thành dữ liệu chỉ để “thấy hết”

```sh
# Không phù hợp khi lệnh sau chỉ nhận các bản ghi DATA:
filter_errors './app.log' 2>&1 | sort
```

`2>&1` gộp stderr vào **đích hiện tại của stdout** (đang là pipe), khiến cả thông báo lỗi cũng đi vào `sort`. Kỹ thuật này có ích khi **cố ý** phân tích dòng log của hai luồng, nhưng phá vỡ hợp đồng stdout sạch nếu consumer chỉ nhận dữ liệu.

Trong Bash, `|&` cũng chuyển cả stdout và stderr của vế trái sang pipe (tương đương về ý nghĩa thường gặp với `2>&1 |`). **Không áp `|&` cho POSIX sh thuần**.

## 8. Tránh “rò rỉ stdout” từ lệnh nội bộ trong hàm

Không chỉ `printf` có thể làm bẩn stdout. Nhiều chương trình in kết quả riêng của chúng:

```sh
emit_packages_bad() {
    cd './package-data' || return 1
    pwd
    printf '%s\n' 'pkg-a' 'pkg-b'
}
```

Nếu contract yêu cầu **chỉ tên package**, dòng `pwd` trở thành bản ghi ngoài ý muốn. Tương tự, `git status`, `curl`, `mkdir -v`, `tar -v`, `set -x` và các tool báo tiến độ có thể phát ra thông tin qua stdout hoặc stderr tùy option, phiên bản.

Sửa có chủ đích:

```sh
emit_packages() (
    if ! cd './package-data'; then
        printf 'ERROR: không vào được package-data\n' >&2
        exit 3
    fi

    printf 'INFO: làm việc tại %s\n' "$PWD" >&2
    printf '%s\n' 'pkg-a' 'pkg-b'
)
```

Đây là hàm có thân là **subshell** trong POSIX sh/Bash: `cd` bên trong không thay đổi thư mục làm việc của shell gọi. Thông tin đường dẫn được gửi stderr, dữ liệu tên package gửi stdout. Khi subshell thoát do `exit 3`, trạng thái của lời gọi hàm cũng báo lỗi theo cách thông thường.

Không tùy tiện bọc toàn bộ hàm trong subshell nếu có ý định cập nhật biến shell hiện tại; hãy thiết kế chức năng theo hợp đồng: **hàm tạo dữ liệu** nên trả dữ liệu bằng stdout, **hàm thay đổi trạng thái** cần công bố rõ tác dụng phụ.

### 8.1. Kiểm soát output của chương trình con

Trường hợp công cụ chỉ làm việc phụ và stdout của nó **không phải kết quả API**:

```sh
setup_environment() {
    if ! some_setup_tool --check > /dev/null; then
        printf 'ERROR: kiểm tra môi trường thất bại\n' >&2
        return 1
    fi
    return 0
}
```

`/dev/null` loại bỏ stdout phụ nhưng **không loại bỏ stderr**. Đây là cách hợp lệ khi bạn chắc chắn stdout của công cụ con chỉ là thông tin phụ và không cần giữ. Nếu chương trình con có dữ liệu cần kiểm tra, **không được loại bỏ bừa**.

Nếu công cụ gốc viết tiến độ vào stdout và dữ liệu cũng ra stdout **mà không có giao thức phân biệt**, không có cách shell tổng quát nào tự nhận diện đúng từng dòng. Các lựa chọn an toàn hơn là bật `--quiet`/`--no-progress` được tài liệu hóa, dùng option xuất dữ liệu riêng, hoặc sửa công cụ/adapter để tách hai loại thông tin.

## 9. Thư viện được `source` cũng phải giữ stdout sạch

Trong POSIX sh, dùng lệnh dấu chấm `.` để nạp nội dung một tệp vào **shell hiện tại**; Bash cũng hỗ trợ builtin `source`:

```sh
. './lib/functions.sh'
# Bash có thể viết: source './lib/functions.sh'
```

Vì mã ở mức cao nhất của thư viện được **thực thi ngay khi nạp**, một lệnh `printf` hoặc một tiện ích có stdout sẽ phát ra ngoài **ngay cả khi chưa ai gọi hàm nào**. Điều này rất dễ gây ô nhiễm khi thư viện được nạp trong một script tạo dữ liệu.

**Ví dụ thiết kế thư viện có vấn đề:**

```sh
# lib.sh
printf 'Đã nạp thư viện xử lý tên\n'

emit_names() {
    printf '%s\n' "$@"
}
```

Nếu một script thực hiện `. ./lib.sh` rồi phát JSON hoặc dòng dữ liệu lên stdout, banner của thư viện sẽ xuất hiện trước dữ liệu.

**Cách thiết kế lại:**

```sh
# lib.sh: chỉ khai báo hàm, không tự in ra stdout khi source.
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

emit_names() {
    if [ "$#" -eq 0 ]; then
        printf 'ERROR: thiếu tên\n' >&2
        return 2
    fi
    printf '%s\n' "$@"
}
```

```sh
# main.sh: minh họa bên gọi
. './lib.sh'
log_info 'Bắt đầu xuất tên'
emit_names 'Lan Anh' 'Minh' | sort
```

**Quy tắc thư viện tốt:**

1. **Không phát stdout khi nạp**, trừ khi API của thư viện nói rõ việc nạp là một thao tác tạo dữ liệu.
2. Tại top-level, chỉ làm thao tác cần thiết như định nghĩa hàm hoặc hằng số có kiểm soát; tránh tự `cd`, sửa PATH, `set -e` hay thay descriptor của shell gọi mà không có hợp đồng rõ.
3. Đối với log khởi tạo cần thiết, gửi sang stderr hoặc cho caller **chủ động gọi** một hàm `initialize` có quy tắc luồng riêng.
4. Không lạm dụng tên hàm/biến toàn cục dễ trùng với bên gọi; trong Bash có thể dùng `local` cho biến bên trong hàm, còn POSIX sh không yêu cầu `local`.
5. Lỗi khi nạp phải có mã/điều kiện báo rõ; không in câu `ERROR` rồi vô tình để lệnh cuối thành công.

### 9.1. Tìm đường dẫn thư viện đúng, không nạp nhầm

Trong script đơn giản, `. './lib.sh'` lấy đường dẫn tương đối so với **thư mục làm việc hiện tại**; thư mục này có thể khác thư mục chứa script. Vì vậy, khi triển khai thực tế cần xác định đường dẫn thư viện theo môi trường được hỗ trợ, thay vì tự giả định `pwd` luôn là thư mục code.

Trong Bash, `BASH_SOURCE` thường được dùng để xác định nơi tệp script/hàm đang nằm, nhưng nó không thuộc POSIX sh và có ngoại lệ khi script được source, symlink hoặc chạy từ môi trường đặc biệt. **Không tùy tiện `eval` nội dung path hay lấy file từ PATH do bên không tin cậy kiểm soát.**

Một thư viện nên có ranh giới chức năng rõ ràng:

| Loại hàm | Giao diện khuyến nghị | Ví dụ |
|---|---|---|
| Producer | stdout chứa dữ liệu chuẩn hóa; stderr chứa log | `emit_names` |
| Filter | stdin là dữ liệu, stdout là dữ liệu biến đổi | `normalize_lines` |
| Validator | Không cần stdout; trạng thái 0/khác 0, lỗi stderr | `validate_config` |
| Side-effect command | Trạng thái và stderr là chính; stdout chỉ khi API cần | `write_report` |
| Logger | Chỉ stderr, hoặc đích log được cấu hình riêng | `log_info` |

Không nhất thiết mọi hàm đều cần stdout. **“Sạch” có thể là không ghi gì** nếu hợp đồng của hàm chỉ xác minh hay thực hiện tác dụng phụ.

## 10. Chuyển hướng nâng cao và nguy cơ gộp luồng sai

| Cú pháp POSIX sh/Bash | Kết quả |
|---|---|
| `function_name > data.txt` | Chỉ chuyển stdout sang `data.txt` |
| `function_name 2> errors.txt` | Chỉ chuyển stderr sang `errors.txt` |
| `function_name >> data.txt` | Nối stdout vào cuối file, không cắt file cũ |
| `function_name > data.txt 2>&1` | Cả stdout và stderr vào **một tệp** |
| `function_name 2>&1 > data.txt` | stderr giữ đích stdout **ban đầu**, stdout mới vào file |
| `function_name > /dev/null` | Bỏ stdout, vẫn giữ stderr |
| `function_name 2> /dev/null` | Bỏ stderr, vẫn giữ stdout |

Nhớ rằng redirection của shell áp dụng **từ trái sang phải**; `2>&1` sao chép **điểm đến hiện tại** của fd 1 sang fd 2, không phải tạo một liên kết tự cập nhật khi fd 1 bị đổi về sau.

### 10.1. Chuyển stdout của log, không chuyển cả hàm

```sh
producer() {
    printf 'INFO: xử lý dữ liệu\n' >&2
    printf '%s\n' 'item-a' 'item-b'
}

producer | grep '^item-'
```

Sử dụng `printf 'INFO...' >&2` trong hàm tốt hơn việc gắn `1>&2` cho **toàn bộ lời gọi producer**, vì cách thứ hai có thể chuyển cả dữ liệu ra stderr.

Nếu muốn thu log ở tệp riêng:

```sh
producer 2> './producer.log' | grep '^item-'
```

Redirection `2>` chỉ tác động stderr của producer, còn dữ liệu vẫn đi qua pipe. Tuy nhiên, đường dẫn tệp log có thể bị tạo/cắt ngay khi redirection được thiết lập; phải chọn đường dẫn log an toàn, không trùng nguồn dữ liệu quan trọng.

### 10.2. Descriptor phụ là kỹ thuật nâng cao, không phải mặc định

Một số thư viện muốn dùng **kênh riêng** ngoài fd 1/2, chẳng hạn để in trạng thái máy đọc được trên fd 3. POSIX sh/Bash có thể sao chép descriptor:

```sh
# Ghi thông báo vào đích stdout ban đầu thông qua fd 3.
# Chỉ có hiệu lực trong subshell này.
(
    exec 3>&1
    producer | sort
    printf 'Thông báo sau pipeline\n' >&3
    exec 3>&-
)
```

Nhưng fd 3 không phải một kênh độc lập mặc định: lệnh `exec 3>&1` ở trên **sao chép điểm đến stdout hiện tại**; nếu stdout cha đang được thu vào file hoặc pipe, thông báo viết qua fd 3 cũng có thể nằm trong luồng thu đó. Không dùng cách này để khẳng định chắc chắn log đã tách dữ liệu. Với chẩn đoán thông thường, **stderr đơn giản và dễ kiểm soát hơn**.

Nếu thực sự thiết kế API nhiều descriptor, caller và thư viện phải thống nhất ai mở/đóng descriptor, đích của nó và hành vi khi descriptor không tồn tại. Không ghi bừa ra `>&3` khi không có hợp đồng, vì thao tác có thể lỗi.

## 11. Mã thoát, logging và quyền kiểm soát của caller

Một hàm thư viện là một API nhỏ: không chỉ dữ liệu mà cả **thất bại** phải được truyền về caller.

```sh
read_header() {
    if [ "$#" -ne 1 ]; then
        printf 'ERROR: cần đúng một đường dẫn\n' >&2
        return 2
    fi

    if [ ! -r "$1" ]; then
        printf 'ERROR: không đọc được tệp: %s\n' "$1" >&2
        return 3
    fi

    head -n 1 "$1"
    return $?
}
```

Hàm này cố gắng tuân theo ba kênh:

- **stdout:** dòng đầu của tệp, không có log.
- **stderr:** lỗi tham số hoặc mở tệp; stderr của `head` được giữ nguyên nếu tiện ích gặp lỗi.
- **return status:** 2 khi sai số tham số, 3 khi kiểm tra khả năng đọc không đạt, hoặc mã của `head` nếu đã gọi nó.

Giới hạn: `head` có thể trả 0 nhưng tệp rỗng, khiến stdout rỗng; nếu hợp đồng bắt buộc phải có dòng đầu, cần thêm hậu kiểm thích hợp. Tương tự, việc in một thông báo sau lệnh `head` không được vô tình che mã lỗi.

### 11.1. Tránh tự `exit` từ thư viện được source

```sh
# Đúng vai trò của một hàm thư viện:
check_dependency() {
    if ! command -v "$1" >/dev/null 2>&1; then
        printf 'ERROR: thiếu công cụ: %s\n' "$1" >&2
        return 4
    fi
    return 0
}
```

Ở đây `return 4` để **caller quyết định** có dừng script hay dùng giải pháp dự phòng. Dùng `exit 4` bên trong hàm được source có thể kết thúc **cả shell/script gọi** ngoài ý muốn. Ngược lại, một script top-level có thể `exit 4` khi đã quyết định kết thúc.

### 11.2. `set -e` không bảo đảm tự truyền hết lỗi

```sh
get_value_bad() {
    false
    printf 'VALUE\n'
}
```

Trong ngữ cảnh shell thông thường không bật errexit, hàm trên có thể trả 0 vì `printf` cuối thành công. Kể cả khi có `set -e`, một số vị trí trong `if`, `&&`/`||` và cách gọi hàm có ngoại lệ khiến lời gọi `false` không dừng tức thì.

Thay bằng kiểm tra tường minh:

```sh
get_value() {
    if ! some_external_command --check >/dev/null; then
        printf 'ERROR: không vượt qua kiểm tra đầu vào\n' >&2
        return 1
    fi
    printf '%s\n' 'VALUE'
}
```

`some_external_command` là placeholder. Hàm chỉ phát `VALUE` nếu bước xác minh thành công, và caller có thể quyết định xem lỗi có cần dừng quy trình hay không.

## 12. PowerShell: “stdout sạch” tương ứng với Success Stream sạch

PowerShell có pipeline đối tượng và nhiều output stream, khác với chỉ ba descriptor truyền thống của một tiến trình Unix. Với **cmdlet và PowerShell function**, dữ liệu trả cho lệnh tiếp theo thường nằm trong **Success stream (stream 1)**. Các stream khác có mục đích riêng:

| Stream | Số | Cmdlet thường dùng | Ý nghĩa |
|---|---:|---|---|
| Success | 1 | `Write-Output`, biểu thức tự xuất đối tượng | Dữ liệu cho PowerShell pipeline |
| Error | 2 | `Write-Error` | Lỗi, chẩn đoán lỗi |
| Warning | 3 | `Write-Warning` | Cảnh báo không nhất thiết làm dừng |
| Verbose | 4 | `Write-Verbose` | Thông tin chi tiết, thường chỉ hiện với `-Verbose` |
| Debug | 5 | `Write-Debug` | Nội dung gỡ lỗi, thường chỉ hiện với `-Debug` |
| Information | 6 | `Write-Information`, `Write-Host` từ PowerShell 5 trở lên | Thông tin vận hành, giao diện người dùng |
| Progress | Không đánh số để redirect | `Write-Progress` | Trạng thái tiến độ riêng của host |

Success stream gần với stdout của chương trình native, nhưng **đối tượng PowerShell không đơn thuần là các dòng văn bản**: khi đi qua `|` giữa cmdlet/function, chúng có thể giữ kiểu dữ liệu và thuộc tính. Khi chuyển qua tệp hoặc native process, cơ chế serialize/format/encoding có thể tham gia.

### 12.1. Lỗi phổ biến: biểu thức trần cũng xuất dữ liệu

Trong PowerShell, không phải chỉ `Write-Output` mới tạo kết quả; một **biểu thức không bị nhận vào biến hoặc bị bỏ qua** cũng có thể phát đối tượng lên Success stream.

```powershell
function Get-UserIdsBad {
    'Đang tải người dùng...'  # Dòng này vô tình trở thành dữ liệu.
    'user-002'
    return 'user-001'
}

Get-UserIdsBad | Sort-Object
```

Kết quả chứa cả dòng tiến độ. **PowerShell `return` không xóa các đối tượng đã xuất trước đó**; `return` làm hàm kết thúc ở vị trí đó và có thể xuất đối tượng đi kèm.

Cách đúng:

```powershell
function Get-UserIds {
    [CmdletBinding()]
    param()

    Write-Verbose 'Đang tải người dùng...'
    'user-002'
    'user-001'
}

# Chỉ các user-id được đưa vào Sort-Object.
Get-UserIds -Verbose | Sort-Object
```

Khi caller truyền `-Verbose`, chẩn đoán có thể hiển thị trên host qua **Verbose stream (4)**, nhưng **không trở thành đối tượng dữ liệu trong Success stream (1)**. Không truyền `-Verbose` thì thông báo verbose thường được ẩn theo cấu hình mặc định.

### 12.2. Lệnh có giá trị trả về ngoài ý muốn

Nhiều cmdlet hoặc phương thức .NET trả đối tượng mặc dù bạn chỉ muốn tác dụng phụ. Ví dụ:

```powershell
function Get-CodesBad {
    New-Item -ItemType Directory -Path '.\temp-demo' -Force
    'code-001'
    'code-002'
}
```

`New-Item` có thể phát một đối tượng thư mục vào Success stream; kết quả của `Get-CodesBad` có thêm **một object không phải code**. Nếu thật sự không cần output của `New-Item`, có thể chỉ bỏ Success stream của lời gọi đó:

```powershell
function Get-Codes {
    New-Item -ItemType Directory -Path '.\temp-demo' -Force -ErrorAction Stop |
        Out-Null

    'code-001'
    'code-002'
}
```

`Out-Null` loại bỏ **Success output** của lệnh nhận qua pipeline; nó không đồng nghĩa bỏ mọi lỗi và cũng không tự bảo đảm `New-Item` thành công. Dùng `-ErrorAction Stop` và `try/catch` khi đó là bước bắt buộc. Nếu thư mục không cần cho API thực tế, đừng tạo tài nguyên chỉ để minh họa output sạch trong script production.

Một cách khác khi muốn bỏ giá trị trả về của biểu thức là gán cho `$null`:

```powershell
$null = Some-Command
```

Chỉ dùng khi bạn **thực sự không cần kết quả**; không áp vào lệnh cung cấp dữ liệu cho bước sau.

### 12.3. Chọn stream đúng cho log

```powershell
function Get-ReportItems {
    [CmdletBinding()]
    param([string]$Prefix = 'item')

    Write-Verbose 'Bắt đầu lấy các phần tử'
    Write-Information 'Đang xây dựng báo cáo' -InformationAction Continue
    Write-Warning 'Dữ liệu mẫu, không phải dữ liệu thật'

    [pscustomobject]@{ Id = "$Prefix-002"; Value = 2 }
    [pscustomobject]@{ Id = "$Prefix-001"; Value = 1 }
}

Get-ReportItems -Verbose |
    Sort-Object -Property Value |
    Select-Object -ExpandProperty Id
```

Hai đối tượng được tạo ở Success stream. `Write-Verbose`, `Write-Information` và `Write-Warning` đều phục vụ chẩn đoán riêng, nên không phải các đối tượng mà `Sort-Object` đang sắp xếp. Sự hiển thị chẩn đoán phụ thuộc host và preference, nhưng không thay đổi hợp đồng dữ liệu.

**Lưu ý `Write-Host`:** từ Windows PowerShell 5.0, nó sử dụng Information stream và đồng thời có tác dụng hiển thị trên host. `Write-Host` không phải lựa chọn mặc định tốt nhất cho logger thư viện vì dễ gây hiệu ứng giao diện không mong muốn; ưu tiên `Write-Verbose` hoặc `Write-Information` để caller kiểm soát mức chi tiết.

### 12.4. PowerShell có thể cố ý gộp các stream

```powershell
# Dữ liệu Success đi vào pipeline, Verbose riêng ra tệp.
Get-UserIds -Verbose 4> '.\verbose.log' | Sort-Object

# Cố ý gộp Error vào Success: cần thiết khi đang thu log,
# nhưng không còn pipeline chỉ chứa dữ liệu ứng dụng.
Get-UserIds 2>&1 | ForEach-Object { $_ }

# Gộp tất cả stream có thể redirect: KHÔNG dành cho consumer chỉ nhận dữ liệu.
Get-UserIds -Verbose *> '.\all-streams.log'
```

PowerShell có ký hiệu `*>` để chuyển **tất cả output streams có thể redirect**; Progress stream không nằm trong nhóm redirect được. `2>&1` có thể đưa lỗi sang Success stream dưới dạng thông tin/đối tượng lỗi tùy phiên bản và nguồn; consumer cần biết rõ nó sẽ nhận kiểu dữ liệu nào. **Không dùng `2>&1` chỉ để làm “lỗi dễ thấy hơn” trong một pipeline dữ liệu đã có hợp đồng kiểu.**

### 12.5. Hàm PowerShell dùng `throw` khi không thể trả kết quả hợp lệ

```powershell
function Convert-Id {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Id
    )

    if ([string]::IsNullOrWhiteSpace($Id)) {
        throw 'Id không được rỗng'
    }

    Write-Verbose "Đang chuẩn hóa Id"
    $Id.Trim().ToLowerInvariant()
}
```

Lệnh `throw` tạo lỗi terminating khi điều kiện không đạt, thay vì xuất một dòng `ERROR: ...` lên Success stream rồi tiếp tục. Trong các tác vụ dùng cmdlet, một số lỗi là **non-terminating**; dùng `-ErrorAction Stop` cho cmdlet phù hợp và `try/catch` khi cần xử lý dừng một cách tường minh. Với chương trình native, cần kiểm tra `$LASTEXITCODE` theo hợp đồng của công cụ, không giả định mọi exit code khác 0 tự trở thành exception trên mọi phiên PowerShell.

## 13. Windows CMD và batch: stdout vẫn là đường dữ liệu

Trong CMD, `echo` thông thường ghi lên stdout. Một batch `.cmd` tự in lời chào cũng có thể làm bẩn dữ liệu khi được dùng làm nguồn cho pipeline.

**Ví dụ batch làm ô nhiễm output:**

```bat
@echo off
rem emit-ids-bad.cmd
echo Dang tai danh sach user...
echo user-002
echo user-001
exit /b 0
```

Khi chạy từ **Command Prompt**:

```bat
emit-ids-bad.cmd | sort
```

`sort` của Windows có thể nhận cả dòng thông báo không phải định danh. Sửa trong batch:

```bat
@echo off
rem emit-ids.cmd
echo INFO: dang tai danh sach user... 1>&2
echo user-002
echo user-001
exit /b 0
```

Khi chạy `emit-ids.cmd | sort`, stdout của batch chỉ chứa các dòng user-id; log đi stderr. Dấu `1>&2` ở CMD chuyển stdout của lệnh `echo` cụ thể sang stderr, giống mục đích ở shell Unix, nhưng **cú pháp điều khiển lệnh và escaping trong CMD không giống Bash**.

### 13.1. Chú ý khi viết batch dùng như thư viện

Một file `.cmd` có thể có các subroutine được gọi bằng `call :label`, và script gọi batch khác cần `call other.cmd` nếu muốn quay lại sau khi batch con kết thúc. Ví dụ:

```bat
@echo off
call :emit_data
exit /b %errorlevel%

:emit_data
echo INFO: tao du lieu 1>&2
echo code-a
echo code-b
exit /b 0
```

Subroutine chỉ phát dữ liệu trong hai lệnh `echo code-...`; dòng log đi stderr. `exit /b` truyền mã lỗi hoặc thành công theo lựa chọn của routine. Với batch phức tạp, `%ERRORLEVEL%` có thể bị mở rộng sớm trong khối ngoặc, nên cần hiểu quy tắc của CMD trước khi thiết kế xử lý lỗi.

**Không dùng `2>&1` để “tăng khả năng debug” trên đường dữ liệu:** ký hiệu này nhập stderr vào stdout và có thể làm consumer nhận log ngoài ý muốn. Nếu cần lưu hai luồng riêng, chuyển chúng vào hai tệp được đặt tên rõ.

### 13.2. Dữ liệu Unicode và encoding trên Windows

CMD và các chương trình native có thể chịu ảnh hưởng của code page/encoding. Log tiếng Việt hay dữ liệu Unicode có thể bị giải mã sai khi đưa qua console, chuyển hướng hoặc chương trình khác. Đảm bảo encoding mà producer phát ra **tương thích consumer**, nhất là khi xuất CSV/JSON. Đừng suy rằng “stdout chỉ có dữ liệu” đã đủ: **định dạng dữ liệu và encoding cũng là phần của hợp đồng pipeline**.

## 14. Kiểm thử riêng stdout, stderr và exit status

Khi kiểm thử một hàm dùng làm nguồn dữ liệu, tối thiểu cần ba phép kiểm:

1. **stdout** phải khớp chính xác với định dạng/bản ghi kỳ vọng, không có log.
2. **stderr** chỉ chứa chẩn đoán dự kiến (hoặc rỗng nếu chế độ silent).
3. **exit status** phản ánh thành công/thất bại; không bị một lệnh ghi log sau đó che mất.

### 14.1. Kiểm thử chức năng với một thư viện đã source

Giả sử bạn lưu phiên bản `lib.sh` ở mục 9 trong thư mục thử nghiệm. Script Bash sau kiểm tra việc nạp thư viện **không in stdout**, và việc gọi logger không làm bẩn dữ liệu:

```bash
#!/usr/bin/env bash
set -u

scratch=$(mktemp -d) || exit 1
trap 'rm -rf -- "$scratch"' EXIT

# Test 1: nạp thư viện phải giữ stdout rỗng.
if ! ( . './lib.sh' ) > "$scratch/source.out" 2> "$scratch/source.err"; then
    printf 'FAIL: không nạp được lib.sh\n' >&2
    exit 1
fi

if [ -s "$scratch/source.out" ]; then
    printf 'FAIL: lib.sh in dữ liệu khi source\n' >&2
    exit 1
fi

# Nạp vào shell hiện tại để dùng hàm.
. './lib.sh' || exit 1

{
    log_info 'Bắt đầu kiểm thử'
    emit_names 'user-002' 'user-001'
} > "$scratch/data.out" 2> "$scratch/log.err"
rc=$?

printf '%s\n' 'user-002' 'user-001' > "$scratch/expected.out"

if [ "$rc" -ne 0 ]; then
    printf 'FAIL: mã producer không phải 0: %s\n' "$rc" >&2
    exit 1
fi
if ! cmp -s "$scratch/expected.out" "$scratch/data.out"; then
    printf 'FAIL: stdout bị lệch; có thể chứa banner/log\n' >&2
    exit 1
fi
if ! grep -q '^INFO: ' "$scratch/log.err"; then
    printf 'FAIL: không có log INFO trên stderr\n' >&2
    exit 1
fi

printf 'PASS: stdout sạch, stderr riêng, mã thoát đúng\n'
```

Đây là ví dụ dành cho **Bash trên Unix với `mktemp`, `cmp`, `grep`, `rm`**, chỉ chạy trong thư mục kiểm thử. `rm -rf` ở trap chỉ xóa **thư mục tạm do `mktemp -d` vừa tạo và được quote**; đừng thay `scratch` bằng một đường dẫn không xác minh.

Trong kiểm thử thật, còn nên xác nhận tệp stdout có đúng **số dòng**, không có mã điều khiển ANSI hay ký tự carriage return không mong muốn, và parser của downstream đọc được toàn bộ kết quả.

### 14.2. Kiểm thử đường đi lỗi

Với `emit_names` ở thư viện mục 9, không truyền tham số phải trả lỗi và **không xuất dữ liệu**:

```bash
if emit_names > "$scratch/error.out" 2> "$scratch/error.err"; then
    printf 'FAIL: không truyền tên mà vẫn thành công\n' >&2
    exit 1
else
    rc=$?
    printf 'Đã nhận mã lỗi dự kiến: %s\n' "$rc" >&2
fi

if [ -s "$scratch/error.out" ]; then
    printf 'FAIL: hàm in dữ liệu dù đã báo lỗi\n' >&2
    exit 1
fi
```

Đoạn này giả định tiếp tục chạy **trong script ở mục 14.1**, nơi `scratch` đã được tạo và `lib.sh` đã nạp. Nếu chạy độc lập, cần tạo đúng vùng tạm, nạp hàm và dọn tệp sau đó.

Ở bài toán lớn hơn, cần quyết định liệu hàm có thể **xuất một phần dữ liệu rồi thất bại** hay không. Nếu không chấp nhận dữ liệu một phần, caller phải **ghi ra tệp tạm**, kiểm tra status và hậu điều kiện trước khi sử dụng hoặc thay thế output cuối. stdout sạch không có nghĩa quá trình đã tạo đủ dữ liệu.

### 14.3. Kiểm thử PowerShell không nhầm stream

Giả sử `Get-UserIds` đã được định nghĩa như mục 12.1:

```powershell
$items = @(Get-UserIds -Verbose 4> '.\verbose-demo.log')

if ($items.Count -ne 2) {
    throw "Số đối tượng Success không đúng: $($items.Count)"
}

$expected = @('user-002', 'user-001')
for ($i = 0; $i -lt $expected.Count; $i++) {
    if ($items[$i] -ne $expected[$i]) {
        throw "Có dữ liệu sai tại phần tử $i"
    }
}

'PASS: Success stream chỉ có hai user-id'
```

`-Verbose` cho phép thông tin verbose; `4>` chuyển stream đó vào tệp riêng. Mảng `@(...)` lấy các đối tượng từ Success stream. Nếu dùng `*>&1` hay `2>&1` trước khi thu dữ liệu, những luồng khác có thể đi vào kết quả và làm phép kiểm sai đi; đây chính là lý do cần xác nhận **đường đi dữ liệu thật**.

## 15. Trường hợp nâng cao: tiến độ, dữ liệu cấu trúc và mức log

### 15.1. Thanh tiến độ và mã màu cũng có thể làm bẩn dữ liệu

Một công cụ tương tác có thể dùng ký tự `\r` (carriage return), màu ANSI hoặc chuỗi di chuyển con trỏ để cập nhật tiến độ trên terminal. Nếu nó phát những byte đó vào **stdout**, chương trình khác nhận pipe hoặc tệp sẽ không biết đó là hiệu ứng giao diện:

```sh
emit_json_bad() {
    printf 'Progress: 50%%\r'
    printf '%s\n' '{"id":"user-001"}'
}

emit_json_bad > './records.jsonl'
```

Tệp `records.jsonl` có thể bắt đầu bằng một dòng/đoạn không thuộc JSON Lines và khiến parser phía sau thất bại. Trong lệnh `printf`, `%%` biểu thị ký tự phần trăm literal.

Hướng đúng là **không phát tiến độ vào stdout**:

```sh
emit_json() {
    if [ -t 2 ]; then
        printf 'INFO: đang tạo bản ghi...\n' >&2
    fi
    printf '%s\n' '{"id":"user-001"}'
}
```

Kiểm tra `[ -t 2 ]` giúp chỉ hiển thị tiến độ khi stderr gắn terminal; nếu stderr được redirect sang log file, có thể bỏ tiến độ tương tác. Nhưng nhiều hệ thống CI muốn log ngay cả khi stderr **không phải** terminal: vì vậy hãy phân biệt **chẩn đoán thông thường** với **hiệu ứng tương tác**, và cung cấp cờ cấu hình.

### 15.2. Dữ liệu nhiều dòng, JSON Lines, CSV và NUL

Không có chuẩn duy nhất “stdout sạch” cho mọi hàm: sạch nghĩa là **đúng hợp đồng đầu ra**. Ví dụ:

| Hợp đồng dữ liệu | Nội dung stdout hợp lệ | Nguy cơ nếu log bị trộn |
|---|---|---|
| Một giá trị một dòng | `user-001` | Log bị hiểu thành một giá trị |
| CSV | Các dòng với đúng số trường, escaping | Log không theo cấu trúc CSV |
| JSON Lines | Mỗi dòng là một JSON hợp lệ | Dòng `INFO...` làm hỏng parser |
| JSON đơn | Một tài liệu JSON hoàn chỉnh | Thông báo trước/sau làm tài liệu sai cú pháp |
| Byte stream | Byte nguyên vẹn, không chuyển mã | Prefix log làm sai checksum hoặc kích thước |
| Bản ghi ngăn NUL | Các byte record được phân cách bằng `\0` | Log văn bản không theo giao thức |

POSIX sh/Bash có thể in NUL trực tiếp bằng `printf '%s\0' "$value"` trong một số công cụ, nhưng **không** nên dùng command substitution hoặc biến Bash để giữ byte NUL. Khi cần dữ liệu nhị phân, nên cho producer và consumer trao đổi **trực tiếp qua pipe/file descriptor**.

### 15.3. Giảm ồn bằng `quiet` và `verbose`, không đổi stdout

Một hàm dữ liệu có thể cho caller chọn độ chi tiết log:

```sh
QUIET=0

log_info() {
    [ "$QUIET" -eq 1 ] && return 0
    printf 'INFO: %s\n' "$*" >&2
}

emit_records() {
    log_info 'Đang tạo dữ liệu'
    printf '%s\n' 'rec-001' 'rec-002'
}
```

Khi `QUIET=1`, chỉ thông báo bị ẩn; **stdout vẫn là hai bản ghi đó**. Đừng coi quiet mode là “không xuất dữ liệu”, vì điều đó phá hợp đồng producer.

**Lưu ý biến toàn cục:** ví dụ đơn giản dùng `QUIET` cho dễ thấy; một thư viện thực tế nên tránh thay đổi biến toàn cục của caller ngoài ý muốn. Có thể truyền cờ qua tham số hàm hoặc khai báo một biến cấu hình được tài liệu hóa.

### 15.4. Khi người dùng chủ động yêu cầu gộp stdout và stderr

Một CLI có thể cung cấp tính năng `--log-to-stdout` vì môi trường giám sát chỉ thu stdout. Điều đó là **hợp đồng khác** với chế độ machine-readable output. Không cho phép đồng thời `--json` và `--log-to-stdout` nếu consumer yêu cầu stdout chỉ chứa JSON.

Ví dụ về ranh giới chế độ:

```text
tool --format jsonl       # stdout = chỉ JSONL; stderr = diagnostic
tool --format text        # stdout = văn bản nghiệp vụ
tool --verbose            # dữ liệu stdout không đổi; log stderr nhiều hơn
tool --quiet              # dữ liệu stdout không đổi; log stderr ít hơn
tool --help               # stdout có thể chứa usage vì đây không phải chế độ dữ liệu
```

Chế độ `--help` là ví dụ **ngoại lệ có chủ ý**: khi người dùng yêu cầu hướng dẫn, stdout được dùng cho usage theo hợp đồng CLI. Không suy ra rằng mọi hàm/lệnh ở mọi chế độ phải chỉ in một định dạng duy nhất.

## 16. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Dòng `INFO: ...` bị lọc/sắp xếp như một bản ghi | Logger dùng `echo`/`printf` mặc định stdout | Chuyển **chỉ lời log** sang stderr |
| Giá trị `value=$(func)` chứa cả banner | Hàm hoặc thư viện được source phát stdout | Không in lúc nạp; chuyển log sang stderr |
| Hàm báo thành công dù lệnh giữa thất bại | Dòng cuối là log `printf` trả 0 | Lưu `$?` ngay; `return` lỗi |
| stdout sạch nhưng pipeline vẫn trả 0 khi producer lỗi | Pipeline mặc định lấy mã consumer cuối | Xác định chính sách; trong Bash cân nhắc `pipefail`/`PIPESTATUS` |
| Xuất JSON bị lỗi cú pháp | Log, màu ANSI hoặc progress vào stdout | Tách luồng, kiểm thử parser |
| Dùng `2>&1` khiến log đi vào parser | Gộp stderr vào stdout trước pipe | Không gộp trong chế độ machine-readable |
| Truyền kết quả hàm qua `local x=$(func)` nhưng không thấy lỗi | Builtin khai báo có thể che mã command substitution | Tách khai báo và phép gán |
| `return value` trên PowerShell nhưng kết quả vẫn chứa object trước đó | PowerShell phát output từ mọi biểu thức không bị thu lại | Bỏ output tác dụng phụ, dùng Verbose/Information |
| `New-Item` làm xuất thêm object | Cmdlet tạo tài nguyên trả object trên Success stream | `Out-Null` hoặc gán `$null = ...` khi không cần giá trị |
| `Write-Host` hiện ngoài màn hình dù pipeline chỉ có data | Write-Host tác động lên host/Information stream | Dùng Write-Verbose/Information theo nhu cầu caller |
| CMD batch in tiến độ vào tệp dữ liệu | `echo` mặc định stdout | `echo INFO... 1>&2` |
| Tệp log trống mặc dù producer có stdout | Chỉ redirect `2>` nhưng producer không dùng stderr | Sửa producer, không gộp hai luồng tùy tiện |
| Script in dữ liệu đúng nhưng người gọi mất bản ghi | Command substitution loại newline cuối hoặc pipeline bị cắt sớm | Dùng streaming/giao thức phù hợp; kiểm tra trạng thái |
| Log từ nhiều công việc bị chen lẫn | Nhiều producer dùng chung stderr/log | Thêm ID/timestamp, dùng logger tuần tự hoặc cơ chế logging có đồng bộ |

### Checklist trước khi xuất bản một hàm/thư viện

1. Có **mô tả chính xác** định dạng stdout hay không?
2. Khi thành công, stdout có chứa **bất kỳ thông báo** nào không thuộc dữ liệu không?
3. Khi lỗi, stderr có thông báo dễ chẩn đoán và hàm có trả **mã khác 0** không?
4. Lời gọi logger **sau một lệnh thất bại** có làm mất mã lỗi gốc không?
5. Khi source thư viện, có xuất banner, chạy `cd` hoặc đổi descriptor toàn cục không?
6. Các công cụ con có phát tiến độ trên stdout không; có option `--quiet` hoặc `--no-progress` không?
7. Khi pipeline có nhiều phần tử, caller có biết **lệnh nào quyết định exit status** không?
8. Nếu dùng PowerShell, các object tác dụng phụ đã được loại khỏi Success stream chưa?
9. Nếu đầu ra là JSON/CSV/binary, bài test có xác minh **parser/byte** chứ không chỉ số dòng không?

## 17. Bài tập thực hành có đáp án

### Bài A — Xác định dữ liệu bị lẫn

Trong POSIX sh:

```sh
get_numbers() {
    printf 'INFO: đang lấy số\n'
    printf '%s\n' 10 20 30
}

get_numbers | awk '{ sum += $1 } END { print sum }'
```

**Câu hỏi:** Vì sao một công cụ downstream có thể tính sai hoặc xử lý log như dữ liệu?

**Đáp án:** Dòng `INFO: đang lấy số` nằm trên stdout, nên `awk` cũng nhận nó. Với script `awk` minh họa, trường đầu không phải số có thể được diễn giải thành 0 theo quy tắc chuyển kiểu, khiến log bị **nuốt âm thầm** thay vì lỗi rõ ràng. Sửa `printf 'INFO: đang lấy số\n' >&2` và luôn xác minh stdout đúng định dạng số, không chỉ kiểm tra tổng.

### Bài B — Sửa hàm để dữ liệu và log đi riêng

Hàm ban đầu:

```sh
get_codes() {
    echo 'Bắt đầu'
    echo 'code-002'
    echo 'code-001'
}
```

**Yêu cầu:** Dùng `printf`, không để log đi vào `sort`.

**Đáp án:**

```sh
get_codes() {
    printf 'INFO: Bắt đầu\n' >&2
    printf '%s\n' 'code-002' 'code-001'
}

get_codes | sort
```

`sort` nhận đúng hai bản ghi. Log vẫn có thể hiện trên terminal nhưng không nằm trong stdout của hàm.

### Bài C — Logger làm mất trạng thái lỗi

```sh
read_data_bad() {
    false
    printf 'ERROR: không đọc được dữ liệu\n' >&2
}

read_data_bad
printf 'Mã nhận được: %s\n' "$?"
```

**Đáp án:** Mã thường là **0**, bởi `printf` cuối thành công. Một cách sửa:

```sh
read_data() {
    if ! false; then
        printf 'ERROR: không đọc được dữ liệu\n' >&2
        return 1
    fi
}
```

Trong code thật, thay `false` bằng thao tác đọc thực tế, kiểm tra trạng thái ngay và giữ mã lỗi cần thiết. Chỉ chuyển log sang stderr **chưa đủ** nếu logic trả mã vẫn sai.

### Bài D — Command substitution thu được gì?

```sh
get_mode() {
    printf 'INFO: chọn môi trường\n' >&2
    printf 'production\n'
}

mode=$(get_mode)
printf 'mode=<%s>\n' "$mode"
```

**Đáp án:** `mode` thường bằng chuỗi `production`, không chứa thông báo INFO. Thông báo INFO được gửi stderr. Newline cuối của `printf 'production\n'` bị command substitution bỏ đi theo quy tắc shell.

### Bài E — Tại sao `2>&1` làm hỏng pipeline?

```sh
emit_jsonl() {
    printf 'INFO: tạo record\n' >&2
    printf '%s\n' '{"id":1}' '{"id":2}'
}

emit_jsonl 2>&1 | grep 'id'
```

**Câu hỏi:** Nếu `grep` tình cờ chỉ in dòng có `id`, liệu việc gộp luồng đã an toàn chưa?

**Đáp án:** Chưa. Đầu vào của `grep` vẫn chứa cả log và dữ liệu, chỉ là bộ lọc hiện tại **vô tình loại bỏ** dòng log. Nếu log thay đổi và có chữ `id`, nó có thể đi qua. Đúng hơn là `emit_jsonl | grep 'id'` khi chỉ cần dữ liệu, hoặc tách stderr sang đích chẩn đoán riêng.

### Bài F — Khi `source` thư viện xuất banner

Giả sử tệp thư viện chứa:

```sh
printf 'Library loaded\n'
normalize() { tr '[:upper:]' '[:lower:]'; }
```

Script gọi:

```sh
. './lib.sh'
printf 'ABC\n' | normalize
```

**Đáp án:** Toàn stdout của script có thể chứa `Library loaded` **trước** dòng `abc`, vì mã top-level của thư viện chạy ngay khi nạp. Xóa banner, hoặc chuyển nó sang stderr, hoặc cho caller chủ động gọi hàm ghi log. Thư viện nên định nghĩa hàm mà không tự phát dữ liệu.

### Bài G — Trạng thái pipeline sau khi producer lỗi

```sh
false | sort
printf 'Mã pipeline mặc định: %s\n' "$?"
```

**Đáp án:** Trong POSIX sh/Bash mặc định, mã thường là **0** vì `sort` không nhận dữ liệu nhưng vẫn kết thúc thành công. Trên Bash, nếu bật `set -o pipefail` trước pipeline, mã thường thành **1**. Tuy nhiên, `pipefail` không phải tính năng POSIX sh phổ quát và không thay việc định nghĩa các mã nghiệp vụ hợp lệ.

### Bài H — PowerShell có cần gọi `Write-Output` mới phát dữ liệu?

```powershell
function Get-IdsBad {
    'INFO: bắt đầu'
    'id-001'
    return 'id-002'
}
```

**Đáp án:** Không cần `Write-Output` mới có dữ liệu. PowerShell tự xuất các biểu thức trần lên Success stream, và `return` không thu hồi output đã xuất. Hàm trên trả cả **ba chuỗi**. Đưa tiến độ qua `Write-Verbose` hoặc `Write-Information`, chỉ giữ hai id trên Success stream.

### Bài I — Kết quả của `New-Item` trong PowerShell

```powershell
function Get-ValuesBad {
    New-Item -ItemType Directory -Path '.\demo-dir' -Force
    10
    20
}
```

**Đáp án:** `New-Item` có thể phát **một đối tượng thư mục** ngoài hai số, làm `Get-ValuesBad` không còn giữ hợp đồng “chỉ xuất số”. Nếu mục tiêu chỉ cần tác dụng phụ, dùng `New-Item ... -ErrorAction Stop | Out-Null` hoặc `$null = New-Item ...`. Việc đó không loại bỏ yêu cầu xử lý lỗi của thao tác tạo thư mục.

### Bài J — Ghi diagnostic trong CMD

```bat
@echo off
echo INFO: dang lay du lieu
echo 100
echo 200
```

**Yêu cầu:** Sửa để `program.cmd | sort` chỉ nhận số.

**Đáp án:** Đổi dòng log thành `echo INFO: dang lay du lieu 1>&2`, giữ hai dòng số qua stdout. Không thêm `2>&1` trước pipe vì sẽ gộp log trở lại dữ liệu.

### Bài K — Tự kiểm thử chính sách stdout

Viết kiểm thử cho producer trả các dòng `alpha`, `beta` và gửi thông báo `INFO` trên stderr.

**Đáp án tham khảo** trong POSIX sh với tệp kiểm thử riêng:

```sh
producer() {
    printf 'INFO: generating\n' >&2
    printf '%s\n' 'alpha' 'beta'
}

producer > './actual.out' 2> './actual.err'
rc=$?
printf '%s\n' 'alpha' 'beta' > './expected.out'

if [ "$rc" -eq 0 ] &&
   cmp -s './expected.out' './actual.out' &&
   grep -q '^INFO: ' './actual.err'; then
    printf 'PASS\n'
else
    printf 'FAIL: dữ liệu/log/status không đạt hợp đồng\n' >&2
    exit 1
fi
```

Chỉ chạy trong **thư mục demo mới**; ba tệp `actual.out`, `actual.err`, `expected.out` bị tạo/ghi đè. Với bộ test thực tế, dùng `mktemp` và trap dọn như mục 14 để tránh xung đột.

## 18. Kết luận và tài liệu tham khảo

Quy tắc quan trọng nhất: **hàm tạo dữ liệu phải giữ stdout là một API ổn định**, không phải nơi “in ra mọi thứ cho tiện quan sát”. Khi thư viện/hàm được ghép vào pipeline, các lệnh sau sẽ nhận từng byte hoặc từng đối tượng từ kênh dữ liệu và không biết tự phân biệt đâu là bản ghi, đâu là lời thông báo.

Hãy nhớ các quyết định thiết kế:

- **POSIX sh/Bash:** `printf '%s\n' data` cho stdout; `printf 'INFO: ...\n' >&2` cho chẩn đoán. Giữ ranh giới đối số với `"$@"`.
- **Thư viện shell:** không in banner lúc `.`/`source`, không thay tùy tiện shell cha; hàm có stdout/exit status được tài liệu hóa.
- **Command substitution:** chỉ thu stdout, loại bỏ newline cuối; không dùng làm nơi chứa dữ liệu nhị phân.
- **Pipeline:** stdout sạch không đảm bảo lỗi producer đã được báo lên caller; cần chính sách exit status, cân nhắc `pipefail` và `PIPESTATUS` trên Bash.
- **PowerShell:** Success stream chứa dữ liệu/đối tượng; `Write-Verbose`, `Write-Information`, `Write-Warning` dùng cho chẩn đoán. `return` không xóa output đã phát trước đó.
- **CMD:** chuyển riêng lời log của `echo` sang stderr bằng `1>&2`.
- **Kiểm thử:** so sánh **stdout chính xác**, kiểm tra stderr và **mã thoát**, đồng thời thử tình huống lỗi, dữ liệu rỗng và output có cấu trúc.

Khi áp dụng đúng, cùng một hàm có thể vừa dùng trực tiếp trong terminal vừa dùng như nguồn cho `sort`, `grep`, parser JSON hoặc những pipeline phức tạp mà **không làm thay đổi ý nghĩa dữ liệu**.

### Nguồn chính thức để tìm hiểu thêm

- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html).
- [GNU Bash Manual — Shell Functions](https://www.gnu.org/software/bash/manual/html_node/Shell-Functions.html).
- [GNU Bash Manual — Redirections](https://www.gnu.org/software/bash/manual/html_node/Redirections.html).
- [POSIX Shell Command Language — Redirection, Pipelines, Functions](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — about_Output_Streams](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_output_streams).
- [Microsoft Learn — about_Redirection](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_redirection).
- [Microsoft Learn — about_Functions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions).
- [Microsoft Learn — Write-Information](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/write-information).
- [Microsoft Learn — Windows Command Prompt / CMD reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd).
