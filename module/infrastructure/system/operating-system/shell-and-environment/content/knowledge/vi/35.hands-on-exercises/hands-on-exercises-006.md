# Viết script nhận tham số và có đầu ra rõ ràng

Một script tự động hóa đáng tin cậy phải trả lời được ba câu hỏi: **nhận những dữ liệu nào**, **trả những dữ liệu nào**, và **báo thành công/thất bại ra sao**. Script chỉ hoạt động khi chạy thủ công với một bộ đối số quen thuộc chưa đủ tốt để tích hợp vào CI, pipeline, cron, SSH hoặc công cụ gọi từ chương trình khác. Ví dụ `./report.sh alpha beta` có thể in đúng hai dòng, nhưng liệu nó có giữ nguyên một giá trị `"alpha beta"`, báo lỗi khi thiếu tham số, ghi thông báo đúng vào stderr và trả mã thoát ổn định không?

Trong chương **Thực hành** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, chúng ta xây dựng một chương trình dòng lệnh nhỏ có thể kiểm thử: nhận options và positional arguments, bảo toàn quoting, kiểm soát environment/PATH, tách stdout khỏi stderr và dùng mã thoát minh bạch. Bài áp dụng các kỹ năng của module: shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và kiểm thử. Phần chính sử dụng **Bash**, sau đó đối chiếu **POSIX `sh`** và **PowerShell**; không giả định có thể chạy script Bash bằng CMD hay Fish chỉ vì chúng đều hiển thị prompt.

> **An toàn khi thực hành:** Dữ liệu như `alpha`, `report final.txt`, `DEMO_VALUE` là dữ liệu giả. Ví dụ chính chỉ ghi **stdout/stderr**, không sửa hệ thống, không kết nối mạng hay thao tác tệp. Khi thực hành tạo tệp script, chỉ tạo trong thư mục riêng bạn được phép, không ghi đè script hoặc profile hiện có. Không dùng password/token thật làm đối số vì chúng có thể xuất hiện trong history, process inspection và logs.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau bài này, bạn có thể:

1. Viết **hợp đồng CLI** trước khi code: cách gọi, tên options, thứ tự, dữ liệu hợp lệ, đầu ra và mã thoát.
2. Nhận đúng các positional arguments bằng `"$@"` và `$#`; phân biệt **không truyền** với **truyền `""`**.
3. Phân tích `--prefix VALUE`, `--prefix=VALUE`, `--format lines|count`, `-h`/`--help` và dấu `--` bằng Bash.
4. Báo lỗi cú pháp vào **stderr**, cung cấp `--help` và trả mã thoát có quy ước.
5. Sử dụng `printf` với **format cố định** để tránh `echo -e`, word splitting và format-string surprises.
6. Kiểm tra input trước khi phát output, tránh xuất dữ liệu nửa chừng khi đã biết đầu vào không hợp lệ.
7. Đặt giới hạn rõ cho định dạng dòng: phát hiện control characters và đề xuất JSON/encoding khi dữ liệu cần chứa newline.
8. Kiểm thử đường thành công, đường lỗi, empty argument, option-like value, Unicode và pipeline consumer.
9. Phân biệt stdout/stderr, dữ liệu so với thông báo chẩn đoán, đồng thời hiểu pipeline status và `pipefail`.
10. Viết một phương án PowerShell idiomatic, không chuyển nguyên grammar Bash sang PowerShell.
11. Biết lúc nào chọn Bash, POSIX `sh`, PowerShell hoặc chương trình ngoài có thư viện parser.
12. Tự đánh giá tính rõ ràng, an toàn và khả năng dùng lại của một script.

**Tiêu chí đạt:** Người gọi không phải đoán cách sử dụng; script bảo toàn ranh giới đối số; mọi đường lỗi có hành vi xác định; stdout có schema ổn định; stderr dành cho chẩn đoán; có kiểm thử tự động xác nhận cả **nội dung và mã thoát**.

## 2. Đề bài xuyên suốt: CLI `args-report`

Bạn cần tạo một Bash script tên minh họa là `args-report.sh`. Nó báo cáo các chuỗi do người gọi truyền **mà không truy cập các file mang tên chuỗi đó**. Ví dụ `report final.txt` trong bài chỉ là **một argument**, không buộc tệp ấy phải tồn tại.

### 2.1. Cú pháp được yêu cầu

```text
args-report.sh [--prefix VALUE | --prefix=VALUE]
               [--format lines|count | --format=lines|count]
               [--] ITEM...
args-report.sh -h
args-report.sh --help
```

Các options xuất hiện **trước** positional arguments. Sau `--`, mọi chuỗi đều được coi là positional item, kể cả chuỗi bắt đầu bằng `-`. `ITEM...` có nghĩa là **ít nhất một** phần tử, và một chuỗi rỗng `""` vẫn là một phần tử hợp lệ. `--help` chỉ được nhận dạng khi còn ở vùng options.

| Thành phần | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `--prefix VALUE` | Chuỗi rỗng | Gắn tiền tố vào trước mỗi item ở `lines` mode |
| `--prefix=VALUE` | Chuỗi rỗng | Dạng viết kèm dấu `=` tương đương |
| `--format lines` | `lines` | Ghi số lượng và từng item ra stdout |
| `--format count` | — | Chỉ ghi `count=N` ra stdout |
| `--format=VALUE` | `lines` | Dạng viết kèm dấu `=` |
| `-h`, `--help` | — | In hướng dẫn ra stdout, exit `0` |
| `--` | — | Kết thúc vùng options |
| `ITEM...` | Bắt buộc | Ít nhất một item; giữ nguyên khoảng trắng và chuỗi rỗng |

### 2.2. Hợp đồng stdout

Với lời gọi:

```bash
bash ./args-report.sh --prefix 'demo:' 'alpha beta' ''
```

stdout phải **chính xác** là:

```text
count=2
item[1]=demo:alpha beta
item[2]=demo:
```

Với:

```bash
bash ./args-report.sh --format=count alpha beta gamma
```

stdout phải là:

```text
count=3
```

Không thêm banner, timestamp, debug log hoặc chuỗi chào mừng khi thành công. Mỗi bản ghi stdout kết thúc bằng newline. Vị trí `item[n]` bắt đầu từ **1** theo hợp đồng CLI của chúng ta, không phải vì Bash arrays bắt đầu từ 1.

### 2.3. Hợp đồng stderr và mã thoát

| Tình huống | stdout | stderr | Exit status |
| --- | --- | --- | ---: |
| Dữ liệu và options hợp lệ | Theo format đã chọn | Trống | `0` |
| `--help`/`-h` | Hướng dẫn | Trống | `0` |
| Thiếu item | Trống | Dòng lỗi | `2` |
| Option không hỗ trợ | Trống | Dòng lỗi | `2` |
| `--prefix`/`--format` thiếu value | Trống | Dòng lỗi | `2` |
| `--format` không thuộc `lines|count` | Trống | Dòng lỗi | `2` |
| Value có ký tự điều khiển không chấp nhận | Trống | Dòng lỗi | `2` |
| Lỗi ghi stdout khi consumer đóng pipe hoặc I/O hỏng | Có thể dở dang | Có thể có chẩn đoán | Nonzero; không cam kết mã giống nhau trên mọi OS |

Ta dành mã **`2` cho lỗi sử dụng CLI**, `0` cho thành công, và `1` cho lỗi in/thi hành được bắt tường minh. Tuy nhiên, tín hiệu hoặc lỗi của runtime có thể tạo các mã nonzero khác. **Không tuyên bố mọi lỗi thực thi đều trả đúng `1`**.

### 2.4. Giới hạn dữ liệu của bản thực hành

Định dạng `item[n]=VALUE` có một dòng cho mỗi item. Nó **không thể trình bày rõ** một item chứa newline, carriage return, tab hoặc các ký tự điều khiển khác. Vì vậy, script sẽ từ chối **control characters** trong `ITEM` và `--prefix` trước khi ghi stdout; chuỗi rỗng và Unicode thông thường vẫn được cho phép.

Đây là lựa chọn thiết kế có ý thức. Nếu cần nhận văn bản đa dòng, bytes tùy ý hay dữ liệu không tin cậy phức tạp, hãy dùng định dạng có schema/escaping như JSON với serializer được kiểm thử, hoặc giao thức length-prefixed/NUL-delimited được cả hai đầu hỗ trợ. **Không thể nhét byte NUL vào giữa một argv string POSIX**.

## 3. Sơ đồ thực thi và phạm vi kiểm thử

```text
                   Bash parser
  người dùng/script: command + quotes + variables
                          |
                          v
                       argc/argv
                          |
                          v
                Bash script main "$@"
                          |
                  option parsing
                          |
                   validation
                    /         \
             không hợp lệ    hợp lệ
                  |             |
             stderr + rc=2     stdout schema
                                |
                           exit status
                                |
                            CI/caller
```

Chương trình gọi có thể truyền arguments đã được shell phân tách. **Bash không tự hiểu `--prefix`**: script quyết định nó có nghĩa gì. Khi script nhận một path có spaces, việc quote ở shell gọi giúp nó vẫn là **một** argument; bên trong script phải giữ ranh giới bằng `"$@"`.

### 3.1. Lớp nào chịu trách nhiệm?

| Lớp | Trách nhiệm |
| --- | --- |
| Shell caller | Quoting và expansion trước lời gọi |
| Shell chạy script | Đọc shebang/nội dung, cung cấp positional parameters |
| Parser trong script | Nhận options, values và operands |
| Validator | Từ chối dữ liệu không phù hợp với hợp đồng |
| Formatter | Ghi output ổn định và theo đúng format |
| Caller/CI | Kiểm tra exit code **và** dữ liệu, không chỉ một trong hai |

### 3.2. Đầu vào không đồng nghĩa tệp đầu vào

Vì script chỉ in chuỗi arguments, `item` có thể là `report final.txt`, `-x`, `*` hoặc `""` mà không cần file tương ứng tồn tại. Trái lại, nếu một công cụ thật cần mở file, phải bổ sung **kiểm tra file tồn tại/quyền/loại đường dẫn và xử lý race** theo quy tắc của nghiệp vụ. Không nên thêm file I/O vào bài này vì sẽ làm nhiễu bài học về arguments và streams.

## 4. Thiết kế nhỏ trước khi viết code

Một CLI đơn giản có thể được chia làm năm trách nhiệm:

1. `usage`: **chỉ in hướng dẫn** ra stdout; bên gọi quyết định có redirect sang stderr hay không.
2. `usage_error`: in thông báo cố định `error: ...` ra stderr, trả mã `2`.
3. `main`: xử lý options theo thứ tự; không dùng `eval`.
4. Validate **toàn bộ input** trước khi xuất phần kết quả đầu tiên.
5. Dùng `printf` để phát `count=N` và `item[n]=...`, rồi trả mã tương ứng.

### 4.1. Vì sao không dùng `echo "$@"`?

`echo` có khác biệt khi chuỗi bắt đầu bằng `-n`, chứa backslash, và việc in gộp không cho biết ranh giới arguments. `"$@"` giữ từng element khi truyền cho một function/command, nhưng formatter cần **duyệt từng phần tử** và in bằng format cố định:

```bash
printf 'item[%d]=%s\n' "$index" "$value"
```

Trong CLI chính, ta sẽ in thêm prefix bằng format `item[%d]=%s%s\n` để không tự nối input vào format string.

### 4.2. Lý do không chọn `getopts` cho ví dụ chính

`getopts` là giải pháp phù hợp để phân tích **short options** kiểu POSIX, nhưng các options chính của bài gồm `--prefix`, `--format`, dạng `--key=value` và dấu `--`. Một vòng `while` + `case` nhỏ được viết/kiểm thử rõ ràng sẽ phù hợp hơn. Ở phần sau có ví dụ `getopts` cho CLI POSIX riêng; đừng cố dạy `getopts` tự xử lý long options tiêu chuẩn khi nó không làm việc đó.

## 5. Lời giải mẫu Bash đầy đủ: `args-report.sh`

Đây là **một script hoàn chỉnh**, không phụ thuộc vào file cấu hình, chương trình `jq`, network hoặc quyền administrator. Nếu muốn lưu để chạy, tạo file mới tên `args-report.sh` trong thư mục thực hành riêng, nhập **đúng khối code** dưới đây, dùng UTF-8 với newline LF khi có thể; không ghi đè file hiện có.

```bash
#!/usr/bin/env bash
# args-report.sh - report positional arguments without changing files.
# Contract: valid => stdout + status 0; usage error => stderr + status 2.

set -u

usage() {
    printf '%s\n' \
        'Usage: args-report.sh [--prefix VALUE|--prefix=VALUE]' \
        '                      [--format lines|count|--format=lines|--format=count]' \
        '                      [--] ITEM...' \
        '       args-report.sh -h|--help' \
        '' \
        'ITEM may be empty or contain spaces; control characters are rejected.' \
        'Options must precede positional ITEM arguments.' \
        'Use -- before an ITEM that begins with a hyphen.'
}

usage_error() {
    printf 'error: %s\n' "$1" >&2
    return 2
}

main() {
    local prefix=''
    local format='lines'
    local item
    local index

    while (( $# > 0 )); do
        case "$1" in
            -h|--help)
                usage
                return 0
                ;;
            --prefix)
                if (( $# < 2 )); then
                    usage_error '--prefix needs a value'
                    return 2
                fi
                prefix=$2
                shift 2
                ;;
            --prefix=*)
                prefix=${1#--prefix=}
                shift
                ;;
            --format)
                if (( $# < 2 )); then
                    usage_error '--format needs a value'
                    return 2
                fi
                format=$2
                shift 2
                ;;
            --format=*)
                format=${1#--format=}
                shift
                ;;
            --)
                shift
                break
                ;;
            -*)
                usage_error 'unknown option; use -- before a hyphen-leading ITEM'
                return 2
                ;;
            *)
                break
                ;;
        esac
    done

    if (( $# == 0 )); then
        usage_error 'at least one ITEM is required'
        return 2
    fi

    case "$format" in
        lines|count) ;;
        *)
            usage_error '--format must be lines or count'
            return 2
            ;;
    esac

    # Validate everything BEFORE the first result is printed.
    if [[ $prefix == *[[:cntrl:]]* ]]; then
        usage_error '--prefix contains a control character'
        return 2
    fi

    for item in "$@"; do
        if [[ $item == *[[:cntrl:]]* ]]; then
            usage_error 'ITEM contains a control character'
            return 2
        fi
    done

    if [[ $format == count ]]; then
        printf 'count=%d\n' "$#" || return 1
        return 0
    fi

    printf 'count=%d\n' "$#" || return 1
    index=1
    for item in "$@"; do
        printf 'item[%d]=%s%s\n' "$index" "$prefix" "$item" || return 1
        ((index += 1))
    done
    return 0
}

main "$@"
```

### 5.1. Dạng chạy khuyến nghị

```bash
# Nếu file đã được tạo ở thư mục riêng được phép:
bash ./args-report.sh --prefix 'demo:' 'alpha beta' ''
```

Lời gọi `bash ./args-report.sh` không yêu cầu file phải có executable bit trên Unix, nhưng yêu cầu có Bash và file được phép đọc. Khi chạy trực tiếp `./args-report.sh`, hệ thống Unix-like thường dựa vào **shebang** và file permission; trong Git Bash/Windows cần xét launcher và filesystem thực. Không đặt script trong thư mục dữ liệu nhạy cảm chỉ để thử wildcard.

### 5.2. `set -u` và lựa chọn không bật `set -e` trong ví dụ

`set -u` giúp phát hiện việc dùng biến chưa khai báo trong các ngữ cảnh thích hợp. Script **không bật `set -e`** để các đường lỗi có thể được trả về **tường minh** và không phụ thuộc những ngoại lệ phức tạp của `errexit`. Trong Bash, `pipefail` chỉ có ý nghĩa khi script có pipeline; ví dụ chính không cần pipeline để xử lý dữ liệu.

Khi `printf` gặp lỗi ghi, mã trả về được chuyển thành nonzero qua `|| return 1`. Nếu consumer đóng pipe sớm, signal/OS có thể khiến tiến trình thoát bằng mã khác; ứng dụng gọi cần coi **mọi nonzero không nằm trong contract sử dụng** là lỗi thực thi, không ép mọi tình huống thành `1`.

### 5.3. Không có thay đổi persistent state

Script không gọi `export`, `source`, `eval`, `cd`, `rm`, `chmod`, không mở file, không lưu history và không sửa `PATH`. `--prefix` chỉ là một giá trị trong process script, không phải environment variable của người gọi. Do đó có thể **thử với chuỗi giả** mà không cần quyền đặc biệt.

### 5.4. Vì sao không dùng chính `$*` để in mọi item?

`"$*"` nối nhiều positional arguments thành một string, làm mất ranh giới khi một item chứa spaces hoặc là chuỗi rỗng. `for item in "$@"` giữ **mỗi argument** thành một lượt lặp. Việc đếm `$#` độc lập với nội dung chuỗi, nên `"alpha beta"` vẫn là một phần tử.

## 6. Giải thích từng phần của script

### 6.1. Vòng `while` chỉ đọc options ở đầu

```bash
while (( $# > 0 )); do
    case "$1" in
        --) shift; break ;;
        *)  break ;;
    esac
done
```

Đây là hình thức rút gọn để giải thích: `shift` bỏ một positional argument khỏi tập `$1`, `$2`, ...; `break` chấm dứt parsing options. Trong script đầy đủ, `case` có nhiều nhánh options trước hai nhánh đó. **Sau positional ITEM đầu tiên**, parser không tiếp tục tìm options; giá trị `--help` xuất hiện sau đó được coi là ITEM bình thường.

### 6.2. `--prefix VALUE` phải có một argument tiếp theo

```bash
if (( $# < 2 )); then
    usage_error '--prefix needs a value'
    return 2
fi
prefix=$2
shift 2
```

Mẫu phân biệt **thiếu value** (`$# < 2`) với **value là chuỗi rỗng** (`--prefix ""`, có đủ hai arguments). Không dùng `[[ -z $2 ]]` để kết luận thiếu argument vì empty value có thể là hợp lệ theo contract.

Khi truyền option value có hình dạng của option khác, dạng `--prefix=--help` ít nhập nhằng hơn. Với dạng tách rời, script nhận ngay **argument tiếp theo** làm value, kể cả nó bắt đầu bằng `-`; đây là quy tắc được chọn trước, không phải bug.

### 6.3. `--prefix=VALUE` không cần `eval`

```bash
prefix=${1#--prefix=}
shift
```

Toán tử parameter expansion `#` với pattern ở đây loại **prefix literal `--prefix=`** ở đầu `$1`. Nó không thực thi code chứa trong value. `--prefix=` tạo giá trị rỗng hợp lệ. Không sử dụng `eval` hoặc lệnh ghép string để “phân tích” options.

### 6.4. `--` là ranh giới option/positional argument

Ví dụ:

```bash
bash ./args-report.sh -- '-weird-name' '--help' ''
```

Sau `--`, parser dừng, cả `-weird-name`, `--help` và `""` đều là items; không bật help hoặc báo unknown option. `--` là **quy ước chúng ta thực thi trong script**, không tự hoạt động như phép màu cho mọi CLI tùy ý.

### 6.5. Kiểm tra `--format` riêng khỏi output

```bash
case "$format" in
    lines|count) ;;
    *) usage_error '--format must be lines or count'; return 2 ;;
esac
```

Không ghi `count=...` trước khi phát hiện `--format` sai. Quy tắc này đặc biệt quan trọng khi caller dùng `stdout` như dữ liệu máy đọc được: nếu script vừa ghi một nửa dữ liệu vừa mới báo lỗi tham số, consumer có thể coi đầu ra dở dang là kết quả hợp lệ.

### 6.6. Vì sao từ chối ký tự điều khiển?

```bash
if [[ $item == *[[:cntrl:]]* ]]; then
    usage_error 'ITEM contains a control character'
    return 2
fi
```

Pattern Bash `[[:cntrl:]]` tìm ký tự thuộc lớp control theo locale hiện tại. Nó thường bao gồm newline, carriage return, tab và các control characters. Ví dụ chỉ đưa ra **hợp đồng line-oriented dạng con người đọc**, không chứng minh nó đã an toàn trước mọi Unicode formatting hoặc log injection. Với hệ thống audit nghiêm ngặt, dùng **structured encoding và schema validation** thay vì plain text.

### 6.7. `printf` không diễn giải input như format

```bash
printf 'item[%d]=%s%s\n' "$index" "$prefix" "$item"
```

Format string là một **hằng số do tác giả kiểm soát**. Nếu item chứa `%s`, `%n`, backslash hoặc dấu nháy, chúng vẫn là **dữ liệu** của trường `%s`; chúng không trở thành chỉ thị format trong `printf`. Trái lại, `printf "$item"` là một lỗi phổ biến vì input có thể trở thành format string.

### 6.8. Mã thoát của function được trả về từ `main`

Dòng cuối:

```bash
main "$@"
```

Trong script Bash được chạy như một process, status của command cuối thường quyết định exit status của script nếu không có `exit` tường minh khác. `main "$@"` trả status `0`, `1` hoặc `2` theo các nhánh đã thiết kế. Khi **source** script thay vì chạy như process riêng, nó sẽ **chạy `main` ngay trong shell caller** và có thể thay status/khai báo functions; không dùng `source` để thực thi CLI này.

## 7. Thực hành gọi script: các ca chạy tay

Các câu lệnh dưới đây giả định bạn đã lưu mã phần 5 trong thư mục thực hành riêng dưới tên `args-report.sh`. Tất cả chuỗi đều là dữ liệu giả; script **không đọc nội dung các tệp được đặt tên**.

### 7.1. Trường hợp đơn giản

```bash
bash ./args-report.sh alpha beta
```

Stdout:

```text
count=2
item[1]=alpha
item[2]=beta
```

Không có thông báo stderr khi thành công. Nếu chạy trong script khác, kiểm tra **status ngay sau lệnh** chứ không chỉ nhìn output.

### 7.2. Một argument có dấu cách và một argument rỗng

```bash
bash ./args-report.sh "report final.txt" ""
```

Stdout:

```text
count=2
item[1]=report final.txt
item[2]=
```

Dấu nháy `""` không nằm trong giá trị; nó giúp shell caller truyền một **empty argument**. Nếu gọi không có chuỗi rỗng, `count` chỉ là `1`.

### 7.3. `--prefix` dạng tách rời và dạng `=`

```bash
bash ./args-report.sh --prefix 'dev:' alpha
bash ./args-report.sh --prefix=dev: alpha
```

Hai lời gọi phải có stdout giống nhau:

```text
count=1
item[1]=dev:alpha
```

Một prefix chứa dấu `%`, `$` hoặc khoảng trắng là **dữ liệu**, không được dùng làm format string hoặc mã Bash. Ví dụ `--prefix='%-'` hợp lệ, còn prefix có tab hoặc newline không hợp lệ theo contract.

### 7.4. Mode `count` không in items

```bash
bash ./args-report.sh --format count 'a b' '' c
```

Stdout:

```text
count=3
```

Đừng suy script “đã bỏ qua dữ liệu” chỉ vì count mode không in item values. **Validation vẫn kiểm tra mọi item** trước khi phát số lượng.

### 7.5. Input bắt đầu bằng dấu gạch ngang

```bash
bash ./args-report.sh -- '-n' '--prefix' '--help'
```

Kỳ vọng `count=3`, các `item[n]` giữ nguyên `-n`, `--prefix`, `--help`. Không có dấu `--`, token `-n` ở đầu sẽ bị coi là **unknown option** và trả lỗi `2`.

### 7.6. Dùng `--help` không cần items

```bash
bash ./args-report.sh --help
```

In hướng dẫn ra **stdout**, exit `0`; không phát thông báo dạng `error:`. Với CLI này, `-h` cũng tương đương `--help`. Nếu `--help` xuất hiện **sau** một item hoặc sau `--`, nó được coi là positional value.

### 7.7. Thiếu item

```bash
bash ./args-report.sh --format=count
```

Không in stdout; stderr:

```text
error: at least one ITEM is required
```

Exit status là `2`. Một chương trình CI không được coi lần chạy này thành công chỉ vì stderr có thông báo dễ hiểu.

### 7.8. Thiếu option value

```bash
bash ./args-report.sh --prefix
```

Stderr:

```text
error: --prefix needs a value
```

Exit `2`. Nhưng `--prefix '' alpha` **không thiếu value**: nó cung cấp một chuỗi rỗng làm prefix. Phân biệt bằng **số arguments**, không chỉ kiểm tra chuỗi value có rỗng không.

### 7.9. Format không hợp lệ

```bash
bash ./args-report.sh --format json alpha
```

Stderr:

```text
error: --format must be lines or count
```

Exit `2`, stdout trống. Script không tự chọn `json` chỉ vì tên format nghe hợp lý; phải mở rộng spec, encoder và tests trước khi thêm tính năng.

### 7.10. Một item có newline bị từ chối trước khi xuất dữ liệu

```bash
bash ./args-report.sh alpha $'second\nline'
```

Trong Bash, `$'...'` có thể tạo một argument chứa newline. Script kiểm tra **toàn bộ** items trước khi in `count`, nên stderr báo `error: ITEM contains a control character`, exit `2` và stdout rỗng. Cú pháp `$'...'` là Bash-specific, không giả định POSIX `sh`, Fish hoặc PowerShell dùng đúng nó.

## 8. Kiểm thử CLI bằng Bash: phải đo cả output và status

Mục tiêu không phải “chạy thử thấy chữ hiện ra” mà là viết assertions có thể thực thi. Các ca dưới đây được chạy với một **script thử thuần**, nên có thể gọi lại để quan sát từng luồng. **Không tái thực thi chương trình có side effects chỉ để kiểm tra stderr**.

### 8.1. Trường hợp thành công: so sánh nguyên văn stdout

```bash
expected=$(printf 'count=2\nitem[1]=alpha beta\nitem[2]=\n')
actual=$(bash ./args-report.sh 'alpha beta' '')
rc=$?

if [[ $rc -eq 0 && $actual == "$expected" ]]; then
    printf 'PASS: valid arguments\n'
else
    printf 'FAIL: stdout or status mismatch\n' >&2
fi
```

Command substitution `$(...)` trong Bash thường loại **các newline ở cuối** của stdout. Điều này ổn cho ví dụ đơn giản vì cả `expected` lẫn `actual` được chuẩn hóa như nhau, nhưng **không phải phép so sánh byte-for-byte**. Nếu contract đòi phân biệt newline cuối, dùng một test runner so **bytes** thay vì chỉ so strings qua command substitution.

### 8.2. Lỗi sử dụng: status và stdout trống

```bash
actual=$(bash ./args-report.sh --format broken value 2>/dev/null)
rc=$?

if [[ $rc -eq 2 && -z $actual ]]; then
    printf 'PASS: invalid format rejected\n'
else
    printf 'FAIL: expected usage error and empty stdout\n' >&2
fi
```

Ở đây stderr được **chủ động bỏ qua trong một phép thử** để kiểm tra stdout riêng, không phải hướng dẫn tắt log lỗi trong production. Muốn kiểm tra nội dung stderr nữa, chạy thêm một ca riêng trên **fixture xác định** hoặc dùng test harness hỗ trợ capture hai channels trong một lần chạy.

### 8.3. Kiểm tra thông báo stderr của một lời gọi xác định

```bash
error_text=$(bash ./args-report.sh --prefix 2>&1 >/dev/null)
rc=$?

if [[ $rc -eq 2 &&
      $error_text == 'error: --prefix needs a value' ]]; then
    printf 'PASS: stable error message\n'
else
    printf 'FAIL: error message or status mismatch\n' >&2
fi
```

Thứ tự `2>&1 >/dev/null` rất quan trọng trong Bash: stderr được trỏ đến nơi stdout **ban đầu** đang đi, sau đó stdout mới chuyển tới `/dev/null`. Trong command substitution, kết quả thu được là **stderr**. Trái lại, `>/dev/null 2>&1` sẽ bỏ cả hai luồng.

### 8.4. Không bắt lỗi bằng cách chỉ so output

```bash
# PHẢN DIỆN: số dòng không nói rõ command success hay failure.
count=$(bash ./args-report.sh --format=count alpha)
printf 'got %s\n' "$count"
```

Mẫu này không chụp `$?`; nếu script lỗi nhưng đã phát output một phần, caller có thể hiểu sai. Hãy lưu status **ngay sau phép gán command substitution** trước khi chạy `printf`, hoặc dùng `if output=$(command); then ... else ... fi`.

### 8.5. Kiểm tra `--` và tokens có hình dạng options

```bash
actual=$(bash ./args-report.sh -- '-n' '--help')
rc=$?
if [[ $rc -eq 0 &&
      $actual == *'item[1]=-n'* &&
      $actual == *'item[2]=--help'* ]]; then
    printf 'PASS: option terminator\n'
else
    printf 'FAIL: -- terminator was not respected\n' >&2
fi
```

Trong điều kiện `[[ ... ]]`, dùng pattern `*...*` chỉ để kiểm tra fragment của **dữ liệu giả**; với machine-readable format phức tạp hơn, nên parse schema thay vì kiểm tra substring dễ trùng.

### 8.6. Kiểm thử lỗi không cho ra stdout một phần

```bash
actual=$(bash ./args-report.sh alpha $'bad\nitem' 2>/dev/null)
rc=$?

if [[ $rc -eq 2 && -z $actual ]]; then
    printf 'PASS: validated all input before output\n'
else
    printf 'FAIL: partial output on invalid input\n' >&2
fi
```

Mẫu này xác minh yêu cầu quan trọng: dù phần tử đầu `alpha` hợp lệ, phần tử tiếp theo có newline làm **toàn lời gọi bị từ chối** trước khi in `count=2` hoặc `item[1]`.

## 9. Kiểm thử phần lỗi có hệ thống

Một bộ kiểm thử tốt không chỉ có happy path. Đặt kỳ vọng **status, stdout, stderr, không có side effects** cho từng trường hợp.

| Case | Đối số đưa vào | Mã thoát kỳ vọng | Điều cần xác minh |
| --- | --- | ---: | --- |
| Mặc định | `alpha` | `0` | `count=1`, `item[1]=alpha` |
| Hai items | `alpha beta` | `0` | Hai dòng `item[n]` đúng thứ tự |
| Một item chứa space | `'alpha beta'` | `0` | `count=1`, không tách thành hai |
| Một item rỗng | `''` | `0` | `count=1`, `item[1]=` |
| Prefix rỗng | `--prefix '' alpha` | `0` | Giữ value rỗng, không báo thiếu option |
| Dạng gộp | `--prefix=dev: alpha` | `0` | Dạng gộp bằng dạng tách |
| Count | `--format=count alpha beta` | `0` | Chỉ có `count=2` |
| Help | `--help` | `0` | Hướng dẫn ở stdout, không cần ITEM |
| No args | Không có | `2` | stdout trống, stderr lỗi |
| Option chưa biết | `--unknown alpha` | `2` | Không coi option là item |
| Thiếu value | `--prefix` | `2` | Không truy cập `$2` khi chưa có |
| Thiếu value | `--format` | `2` | Stderr rõ nghĩa |
| Bad format | `--format json alpha` | `2` | Không tự đoán format |
| Sau `--` | `-- -n --help` | `0` | Mọi value là positional |
| `--` rỗng | `--` | `2` | Vẫn thiếu ITEM |
| Format `count` nhưng có newline | `--format=count $'a\nb'` | `2` | Vẫn validate dữ liệu |
| Prefix có tab | `--prefix $'a\tb' alpha` | `2` | Không in một phần stdout |
| Percent literal | `'100% done'` | `0` | Không biến input thành format |
| Unicode | `'Tiếng Việt'` | `0` | Giữ chuỗi trên locale phù hợp |
| Multiple options | `--prefix=P: --format=lines x` | `0` | Parsing đúng thứ tự |

### 9.1. Đừng nhầm `status` với số dòng stdout

Một lời gọi lỗi có thể **không in stdout** mà vẫn chạy đúng theo contract (exit `2`, stderr có thông báo). Một lời gọi thành công ở count mode cũng có thể chỉ in một dòng `count=...`. Caller nên kiểm tra **status trước**, sau đó parse stdout theo format.

### 9.2. Kiểm tra các trường hợp sát ranh giới

Quan trọng nhất là `""` khác **không có argument**, `--` khác `--help`, và một path `"report final.txt"` phải giữ nguyên thành một value. Viết test cho cả đầu lẫn cuối danh sách:

```bash
bash ./args-report.sh '' alpha
bash ./args-report.sh alpha ''
bash ./args-report.sh -- '' ''
bash ./args-report.sh --prefix= '' '100% done'
```

Không tự in output đầy đủ của script vào log CI nếu trên hệ thống thật các đối số có thể là secrets. Với bài này, mọi chuỗi đều là dữ liệu giả.

### 9.3. Kiểm tra điều gì khi test fail?

Khi một assertion thất bại, hãy khoanh vùng:

1. Caller dùng shell nào và quoting có làm thay **số lượng arguments** không?
2. Script có chạy bằng Bash thật không, hay đã bị gọi nhầm `sh`/Fish/PowerShell?
3. Parser nhận đúng option/value và dừng sau `--` chưa?
4. Validator có từ chối trước khi output bắt đầu không?
5. Stdout/stderr có bị redirect hoặc trộn lẫn không?
6. Có lệnh nào chạy trước phép kiểm tra status làm ghi đè `$?` không?

Không sửa bằng cách thêm một dấu nháy ngẫu nhiên. Đo **argc và từng argument** trong phiên thử với dummy data, rồi sửa đúng lớp gây lỗi.

## 10. `"$@"`, `$*`, array và vấn đề truyền tiếp arguments

Giả sử một wrapper gọi CLI chính. Wrapper phải giữ ranh giới của tập arguments nhận được:

```bash
#!/usr/bin/env bash
# Wrapper minh họa; chỉ có tác dụng nếu file args-report.sh tồn tại.
exec bash ./args-report.sh "$@"
```

`"$@"` tạo mỗi positional argument thành **một argument riêng** khi chuyển tiếp, kể cả empty strings. `exec` thay process wrapper bằng lệnh đích nếu thành công, giúp status/streams được truyền qua đúng process; **không tự thay đổi environment ở process cha**.

### 10.1. Phản ví dụ: mất ranh giới khi dùng `$*`

```bash
# PHẢN DIỆN: có thể tách một path thành nhiều arguments.
# bash ./args-report.sh $*
```

Nếu caller truyền `"alpha beta"` và `""`, `$*` không quote có thể làm mất phần tử rỗng và chia chuỗi theo `IFS`, tạo dữ liệu khác. Dùng `"$@"` thay vì ghép/split thủ công.

### 10.2. Bash arrays khi cần thêm options

```bash
options=(--prefix 'ci:' --format lines)
items=('report final.txt' '' '-weird')

bash ./args-report.sh "${options[@]}" -- "${items[@]}"
```

`"${options[@]}"` và `"${items[@]}"` bảo toàn boundaries của từng phần tử. Các phần tử của array **không được tự parse lại thành shell code**; dấu `-weird` trở thành một item vì nằm sau `--`.

Nếu dữ liệu đến từ user/network, vẫn cần kiểm tra contract trước khi đưa vào application. Arrays giúp **tránh lỗi cú pháp shell**, không tự bảo đảm dữ liệu an toàn cho SQL, JSON, path traversal hoặc business rules.

### 10.3. Không dùng `eval` để gọi một string

```bash
# PHẢN DIỆN: đừng làm thế với input không tin cậy.
# command_text="bash ./args-report.sh $user_input"
# eval "$command_text"
```

`eval` yêu cầu shell phân tích **lần nữa** và có thể thực thi command substitution, redirects hoặc commands mà input chứa. Dùng arrays hoặc API spawn có cấu trúc sẽ giữ đúng arguments mà không tạo thêm một vòng parser ngoài ý muốn.

### 10.4. `--` cũng là một phần của protocol

Trong một wrapper, `--` phải được đặt đúng vị trí theo hợp đồng của **application nhận**. Không phải mọi chương trình đều hỗ trợ dấu kết thúc options; ở script này chính parser `case` định nghĩa hành vi. Khi thay receiver, phải đọc `--help` của receiver thật.

## 11. Stdout, stderr, pipeline và mã thoát

Script tốt tạo ra **luồng dữ liệu** đủ ổn định để công cụ khác tiêu thụ. Stdout không nên chứa progress banner, prompt hoặc debug message; lỗi sử dụng nằm trên stderr.

### 11.1. Consumer chỉ xử lý stdout

```bash
bash ./args-report.sh --format=count alpha beta | cat
```

`cat` nhận stdout của script, ví dụ `count=2`. Stderr của script vẫn đi tới terminal/CI log theo cấu hình hiện hành, không tự đi vào pipe. Đừng gộp stderr bằng `2>&1` trước một parser chỉ đọc định dạng `count=N`, vì khi CLI lỗi, message `error: ...` sẽ trở thành **input sai schema**.

### 11.2. Pipeline có thể che lỗi của script

```bash
# Nếu script trả 2, cat vẫn có thể trả 0.
bash ./args-report.sh --format broken alpha | cat
```

Trong Bash khi không bật `pipefail`, `$?` ngay sau pipeline thường là status của **lệnh cuối**, nên `cat` thành công có thể che lỗi của `args-report.sh`.

Nếu cần kiểm tra mọi stages:

```bash
bash ./args-report.sh --format broken alpha | cat
stages=( "${PIPESTATUS[@]}" )
printf 'script=%s consumer=%s\n' "${stages[0]}" "${stages[1]}"
```

Kỳ vọng `script=2`, `consumer=0`. Phải chụp `PIPESTATUS` **ngay sau pipeline**, trước `printf` hoặc phép gán khác.

### 11.3. `pipefail` và ngoại lệ của `set -e`

```bash
(
    set -o pipefail
    if bash ./args-report.sh --format broken alpha | cat; then
        printf 'UNEXPECTED SUCCESS\n'
    else
        printf 'PASS: failure detected\n'
    fi
)
```

Với `pipefail`, aggregate pipeline status nonzero khi bất kỳ stage nào lỗi theo quy tắc Bash; nó không cho biết **mọi** status nếu nhiều stages cùng lỗi. Nếu bật `set -e`, đặt expected failures trong điều kiện `if` hoặc một cấu trúc xử lý status rõ ràng để script kiểm thử không thoát trước assertions.

### 11.4. Stdout lỗi ghi và downstream đóng sớm

Một chương trình đã bắt đầu in stdout có thể bị consumer đóng pipe sớm, ví dụ `head -n 1`. Trên Unix-like OS, lỗi `SIGPIPE`/`EPIPE` và buffering phụ thuộc timing. **Không hardcode một mã thoát cụ thể** cho mọi nền, và không coi pipeline thành công chỉ vì consumer đọc được dòng đầu.

### 11.5. Khi dữ liệu đầu ra cần có thể parse tự động

Định dạng dòng của ví dụ dễ học nhưng không phải JSON. Với API đầu ra phức tạp hoặc input có newline/control Unicode, dùng encoder/schema đúng chuẩn; mô tả version của output contract. Đừng để chương trình parser tự đoán với split whitespace hoặc regex mỏng manh. Nếu mở rộng CLI, cân nhắc một format `json` dùng thư viện serializer thay vì tự nối dấu nháy.

### 11.6. Lưu output vào file không thuộc phạm vi script

Người gọi có thể redirect:

```bash
# MINH HỌA CÓ TÁC DỤNG GHI/TRUNCATE nếu chạy:
# bash ./args-report.sh alpha > report-output.txt
```

`>` do **shell caller** xử lý và có thể tạo/ghi đè file trước khi script chạy. Script không tự mở file `report-output.txt`. Khi thực hành, chỉ dùng đường dẫn output trong thư mục thử riêng, kiểm tra target để tránh ghi đè dữ liệu.

## 12. Biến thể POSIX `sh` với `getopts`: cùng mục tiêu, phạm vi khác

Khi mục tiêu là một hệ thống chỉ có `/bin/sh`, cần viết bằng **cú pháp POSIX shell** thực sự, không chỉ đổi shebang từ Bash. Biến thể dưới đây **đơn giản hơn CLI chính**: chỉ có `-p VALUE`, `-h` và positional items, không hỗ trợ `--prefix`, `--format` hoặc kiểm tra toàn bộ control characters. Nó minh họa cách nhận arguments bằng `getopts` và cách giữ stdout/mã thoát. **Không quảng cáo nó có cùng input contract với bản Bash**.

```sh
#!/bin/sh
# posix-args-report.sh - minimal POSIX-style CLI.

usage() {
    printf '%s\n' 'Usage: posix-args-report.sh [-p PREFIX] [--] ITEM...'
}

prefix=
OPTIND=1

while getopts ':hp:' opt; do
    case "$opt" in
        h)
            usage
            exit 0
            ;;
        p)
            prefix=$OPTARG
            ;;
        :)
            printf 'error: an option needs a value\n' >&2
            exit 2
            ;;
        \?)
            printf 'error: unknown option\n' >&2
            exit 2
            ;;
    esac
done

shift "$((OPTIND - 1))"

if [ "$#" -eq 0 ]; then
    printf 'error: at least one ITEM is required\n' >&2
    exit 2
fi

printf 'count=%s\n' "$#" || exit 1
index=1
for item do
    printf 'item[%s]=%s%s\n' "$index" "$prefix" "$item" || exit 1
    index=$((index + 1))
done
```

### 12.1. Lời gọi biến thể POSIX

```sh
sh ./posix-args-report.sh -p 'dev:' 'alpha beta' ''
sh ./posix-args-report.sh -- '-strange' ''
```

**Lưu ý về `-p=demo:`:** Với `getopts`, cú pháp gộp này thường tạo **`OPTARG` là `=demo:`**, **không giống** long option `--prefix=demo:`. Nếu muốn thử sự khác nhau này với dữ liệu giả, dùng `sh ./posix-args-report.sh -p=demo: alpha`; đây là một **ca kiểm thử ngữ nghĩa**, không phải cách khuyến nghị. Dùng `-p demo:` cho rõ ràng. POSIX `getopts` hiểu short options theo grammar của nó, không tự hiểu long options có dấu `=`.

### 12.2. Vai trò của `OPTIND` và `shift`

`getopts` cập nhật `OPTIND` để chỉ vị trí argument tiếp theo chưa được xử lý. `shift "$((OPTIND - 1))"` bỏ phần đã parse, để positional parameters còn **ITEM...**. Đặt lại `OPTIND=1` ở top-level script giúp state phù hợp nếu script được thực thi riêng; trong môi trường source/function lặp lại nhiều lần phải hiểu phạm vi của `OPTIND` theo shell.

### 12.3. `getopts` không tự bảo đảm data contract

Ở biến thể POSIX này, nội dung `ITEM` có newline **chưa bị từ chối**. Khi cần line-oriented machine output, phải bổ sung validation phù hợp hoặc chọn một protocol escaping có kiểm thử. Không coi việc bỏ qua validation là tối ưu hóa phù hợp cho production chỉ vì snippet ngắn hơn.

### 12.4. Vì sao dùng `for item do`?

Trong POSIX shell, `for item do ... done` là một dạng duyệt positional parameters khi không chỉ rõ `in`. Nó tương đương về ý định với `for item in "$@"; do ...; done`, bảo toàn từng argument kể cả chứa spaces và chuỗi rỗng.

### 12.5. Cần kiểm thử trên `/bin/sh` thật

Một script dùng `#!/bin/sh` có thể chạy bằng dash, ash, Bash ở mode phù hợp hoặc shell khác tùy OS. `sh -n` chỉ kiểm tra cú pháp, không chứng minh runtime behavior, `getopts` option edge cases, utility availability hay encoding. Không dùng Bash arrays `("${args[@]}")`, `[[ ... ]]`, `local` hoặc `shopt` trong bản POSIX.

## 13. Biến thể PowerShell: parameter binding và output theo đối tượng

PowerShell không dùng cùng grammar `"$@"`, `shift` hay Bash `case`. Thay vì cố mô phỏng từng token `--prefix`, hãy cung cấp một **function idiomatic PowerShell** có named parameters được runtime xử lý:

```powershell
function Invoke-ArgumentReport {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [AllowEmptyCollection()]
        [AllowEmptyString()]
        [string[]] $Item,

        [string] $Prefix = '',

        [ValidateSet('lines', 'count')]
        [string] $Format = 'lines'
    )

    if ($null -eq $Item -or $Item.Count -lt 1) {
        throw [System.ArgumentException]::new(
            'At least one Item is required.'
        )
    }

    if ($Prefix -match '\p{Cc}') {
        throw [System.ArgumentException]::new(
            'Prefix contains a control character.'
        )
    }

    foreach ($value in $Item) {
        if ($null -eq $value -or $value -match '\p{Cc}') {
            throw [System.ArgumentException]::new(
                'Item contains a control character or is null.'
            )
        }
    }

    'count={0}' -f $Item.Count
    if ($Format -eq 'count') {
        return
    }

    for ($index = 0; $index -lt $Item.Count; $index++) {
        'item[{0}]={1}{2}' -f ($index + 1), $Prefix, $Item[$index]
    }
}

# Safe calls with dummy strings in the current PowerShell session:
Invoke-ArgumentReport -Item @('alpha beta', '') -Prefix 'dev:'
Invoke-ArgumentReport -Item @('alpha', 'beta') -Format count
```

Đoạn code **định nghĩa function trong PowerShell session hiện tại** và gọi với dữ liệu giả. Nó không tạo file hoặc sửa environment. `-Item @('alpha beta', '')` là một array có hai phần tử. PowerShell function/cmdlet parameter binding khác Bash positional arguments: tên `-Item`, `-Prefix`, `-Format` được PowerShell runtime nhận dạng trước khi body chạy.

### 13.1. Giống nhau ở hợp đồng, khác nhau ở cú pháp gọi

| Ý tưởng | Bash CLI | PowerShell function |
| --- | --- | --- |
| Danh sách items | `"$@"` còn lại sau parse | `[string[]] $Item` |
| Prefix | `--prefix value` | `-Prefix 'value'` |
| Chọn format | `--format=count` | `-Format count` |
| Bảo toàn space | `"$var"` và arrays | `@('alpha beta', '')` |
| Dạng help | `--help` tự viết | `Get-Help` nếu function có comment-based help; cơ chế chung không phải `--help` |
| Invalid format | `status=2` | `[ValidateSet]` tạo parameter-binding error |
| Trả dữ liệu | Bytes/text stdout | PowerShell success output stream (objects/strings) |
| Phát lỗi | `printf ... >&2`, `return 2` | `throw` terminating error; error stream |

Đây là **cùng bài toán** với API native của từng shell, không phải lời hứa mỗi đường lỗi sẽ có **exit code `2`** trong PowerShell. Với PowerShell function, lỗi `throw` thường được xử lý bằng `try/catch`. Nếu đóng gói thành `pwsh -File` cho CI, cần **mapping exit statuses tường minh** trong wrapper.

### 13.2. Tại sao dùng `throw` chứ không chỉ `Write-Error`?

`Write-Error` thường tạo **non-terminating error** trong PowerShell; một script/caller có thể tiếp tục phát output dù đã có error record. Với validation buộc phải dừng trước khi xuất bất kỳ dữ liệu, `throw` tạo **terminating error** để caller xử lý bằng `try/catch`. Không giả định mọi native `.exe` có `-ErrorAction Stop` hoặc cùng behavior với cmdlets.

### 13.3. PowerShell regex kiểm tra control characters

Trong .NET regex, `\p{Cc}` là Unicode category *Control*. Nó bắt các ký tự như tab, CR, LF và các control code khác trong strings. Đây là **một chính sách cho output đơn dòng**, không phải một bộ lọc Unicode tổng quát cho mọi trường hợp spoofing hoặc bidi controls. Nếu output dùng cho audit/JSON, hãy dùng serializer và schema được hỗ trợ.

### 13.4. Phép thử PowerShell dạng đối tượng

```powershell
$expected = @(
    'count=2'
    'item[1]=dev:alpha beta'
    'item[2]=dev:'
)

$actual = @(
    Invoke-ArgumentReport -Item @('alpha beta', '') -Prefix 'dev:'
)

$sameCount = $actual.Count -eq $expected.Count
$sameLines = $sameCount
if ($sameCount) {
    for ($i = 0; $i -lt $expected.Count; $i++) {
        if ($actual[$i] -cne $expected[$i]) {
            $sameLines = $false
            break
        }
    }
}

if ($sameCount -and $sameLines) {
    'PASS: PowerShell output contract'
}
else {
    throw 'FAIL: PowerShell output contract'
}
```

Vòng `for` kiểm tra **từng index** với `-cne` (case-sensitive not equal), tránh một phép so sánh không xét thứ tự hoặc có vấn đề với những dòng trùng nhau. Nếu một dòng bị thiếu, dư, đổi chữ hoa/thường hoặc đảo vị trí, assertion sẽ thất bại.

### 13.5. Phiên bản PowerShell và native command

Windows PowerShell 5.1 và PowerShell 7+ có khác biệt khi gọi **native executables**, chuyển empty arguments và xử lý quotes. Function trong ví dụ chạy theo **PowerShell parameter binding** nên không phải phép chứng minh mọi `.exe` sẽ nhận mảng argv giống hệt. Khi cần gọi chương trình ngoài, dùng `&`/splatting array arguments và kiểm tra behavior trên runtime thực; với `Start-Process -ArgumentList`, không tự giả định array được bảo toàn boundaries trên mọi phiên bản.

### 13.6. PowerShell wrapper khi cần exit status xác định

Nếu chuyển function này thành `.ps1` chạy trong **process PowerShell riêng** cho CI, một wrapper có thể dùng cấu trúc:

```powershell
# PSEUDOCODE cấu trúc entrypoint .ps1; chỉ gọi khi đã định nghĩa function.
try {
    Invoke-ArgumentReport -Item @('alpha', 'beta')
    exit 0
}
catch [System.ArgumentException] {
    [Console]::Error.WriteLine('error: invalid arguments')
    exit 2
}
catch {
    [Console]::Error.WriteLine('error: internal failure')
    exit 1
}
```

`exit` chỉ dành cho **entrypoint process/script** nơi bạn đã quyết định kết thúc và trả code cho caller; không chạy block này trong interactive PowerShell session nếu không muốn phiên có thể kết thúc. Trong function thư viện dùng `throw`/return và để caller quyết định exit code.

## 14. Kiểm thử PowerShell: dữ liệu và terminating errors

Sau khi đã định nghĩa `Invoke-ArgumentReport` từ phần 13 trong một PowerShell session thử, hãy kiểm tra các trường hợp tương đương Bash nhưng theo **kiểu dữ liệu PowerShell**.

### 14.1. Hai items, trong đó có empty string

```powershell
$actual = @(Invoke-ArgumentReport -Item @('a b', ''))
$expected = @('count=2', 'item[1]=a b', 'item[2]=')

if ($actual.Count -ne $expected.Count) {
    throw 'Wrong number of output records'
}

for ($i = 0; $i -lt $expected.Count; $i++) {
    if ($actual[$i] -cne $expected[$i]) {
        throw ('Wrong output at index {0}' -f $i)
    }
}

'PASS: PowerShell preserves input items'
```

Tạo array `@(...)` khi thu output để một item hay nhiều items không bị PowerShell scalar-unwrapping làm thay đổi cách test truy cập `.Count`. Trong ví dụ, result là **PowerShell success output strings**, không phải native `argv`.

### 14.2. Kiểm thử lỗi trước output

```powershell
$caught = $false

try {
    $null = @(
        Invoke-ArgumentReport -Item @('good', "bad`nvalue")
    )
}
catch [System.ArgumentException] {
    $caught = $true
}

if ($caught) {
    'PASS: invalid newline was rejected'
}
else {
    throw 'Expected validation failure was not raised'
}
```

Trong PowerShell, double-quoted string `"bad`nvalue"` chứa newline vì `` `n `` là escape sequence; dấu nháy đơn `'bad`nvalue'` sẽ là chuỗi literal khác. **Không dùng `Write-Error` như một cách thay `throw`** nếu hợp đồng yêu cầu lập tức dừng và không phát output.

### 14.3. Lỗi parameter binding có thể xảy ra trước body

```powershell
try {
    Invoke-ArgumentReport -Item @('ok') -Format unsupported
    throw 'Unexpected success'
}
catch {
    'PASS: invalid Format did not complete successfully'
}
```

Ví dụ mô tả ý tưởng, nhưng đoạn `catch` rộng có thể **bắt cả lỗi do dòng `throw 'Unexpected success'` tạo ra**, dẫn tới false pass. Một phép thử chặt chẽ hơn là:

```powershell
$unexpectedSuccess = $false
try {
    $null = Invoke-ArgumentReport -Item @('ok') -Format unsupported `
        -ErrorAction Stop
    $unexpectedSuccess = $true
}
catch [System.Management.Automation.ParameterBindingException] {
    # Expected: ValidateSet rejected "unsupported".
}

if ($unexpectedSuccess) {
    throw 'FAIL: invalid format was accepted'
}
'PASS: format validation'
```

Đối với tests của một function nhiều lỗi có thể xảy ra, cần bắt **loại exception và điều kiện mong đợi**; không dùng catch-all báo PASS cho mọi exception.

### 14.4. Kiểm tra stdout của PowerShell khác transcript

`Write-Host`, `Write-Verbose`, `Write-Debug`, `Write-Warning`, `Write-Error` và success output có **streams riêng** theo PowerShell. Một script có thể trả objects mà console formatter trình bày thành các dòng; transcript lại có thể ghi thêm thông tin của phiên. Để xây output contract máy đọc được, ưu tiên **success output là strings hoặc structured objects có schema**, còn diagnostics nằm trong error/verbose streams đúng mục đích.

### 14.5. Chọn PowerShell process hay function?

Nếu người dùng mở PowerShell rồi gọi function, lỗi `throw` được caller `try/catch` xử lý trong cùng process. Nếu CI gọi `pwsh -NoProfile -File ./Report.ps1 ...`, đó là một **process khác** và runner nhận native exit code. Viết rõ contract của entrypoint `.ps1`: translate validation exceptions thành mã `2`, failures khác thành `1`; đừng giả định trong mọi cách khởi chạy PowerShell tự trả mã đó.

## 15. Quản lý môi trường, PATH và vị trí thực thi

Một script có thể chạy đúng trên laptop nhưng lỗi trong CI vì **shell, cwd, PATH, locale, permissions hoặc phiên bản executable khác nhau**.

### 15.1. Dựa vào Bash rõ ràng

Shebang của script:

```bash
#!/usr/bin/env bash
```

chọn Bash theo `PATH` của launcher trong môi trường Unix-like có `/usr/bin/env`. `bash ./args-report.sh` gọi Bash tường minh ngay cả khi terminal người dùng đang chạy Zsh/Fish. Không viết cú pháp Bash (arrays, `[[ ... ]]`, `local`) trong file có shebang `#!/bin/sh` rồi hi vọng `sh` luôn là Bash.

### 15.2. `PATH` của CI có thể khác terminal

`/usr/bin/env bash` có thể tìm Bash theo PATH khác với phiên tương tác. Trong CI, ghi rõ dependency và kiểm tra executable/version **không in toàn bộ environment**. Một cách kiểm tra từ Bash:

```bash
command -v bash
bash --version
```

`command -v` có thể tìm shell builtin/function tùy tên; nếu mục tiêu là external executable cần đối chiếu đường dẫn thật. Trong Windows PowerShell:

```powershell
Get-Command bash -ErrorAction SilentlyContinue
$PSVersionTable.PSVersion
```

Đừng sửa PATH system-wide chỉ để chạy một bài tập; dùng launcher/runtime đã được cấu hình cho job.

### 15.3. CWD và đường dẫn tương đối

Trong lệnh `bash ./args-report.sh`, `./` phụ thuộc **working directory của process caller**. Nếu CLI chạy trong CI từ thư mục khác, script có thể báo `No such file or directory` trước khi code được parse. Cấu hình `working-directory` hoặc dùng đường dẫn tới script theo workspace thực; không suy từ đường dẫn nơi code được lưu ở máy developer.

Với script thực cần đọc file bên cạnh nó, có thể sử dụng cơ chế tìm vị trí script của **interpreter cụ thể**, nhưng path/symlink resolution có edge cases; không dùng một công thức `dirname "$0"` như lời bảo đảm tuyệt đối cho mọi shell, symlink và launcher.

### 15.4. Quyền execute và cách gọi

Trên Unix-like systems, `./args-report.sh` thường cần executable permission và shebang hợp lệ; `bash ./args-report.sh` cần quyền đọc file script và Bash executable. Trên Windows/Git Bash, NTFS/ACL, line endings và launcher khác Linux; CRLF có thể gây lỗi shebang ở môi trường Unix. Không tự chạy `chmod` hàng loạt trên repository để “sửa mọi script”.

### 15.5. Encoding và locale

Bài sử dụng `printf` và chuỗi UTF-8 tiếng Việt. Mã hóa của terminal/locale có thể làm ký tự hiển thị khác. `count=N` là số **arguments**, không phải số bytes, code points hay grapheme clusters; script không tính độ dài chuỗi. Khi cần byte-level protocol, thiết kế và kiểm tra **encoding riêng**, không dựa vào hình ảnh terminal.

### 15.6. Không yêu cầu dữ liệu từ environment cho CLI này

Script không cần `HOME`, token hay cấu hình trong profile để định nghĩa output của nó. Đây là một lợi thế: cùng arguments cho cùng stdout/status trong điều kiện shell và environment đáp ứng hợp đồng. Nếu sau này thêm fallback từ environment, cần nêu precedence rõ ràng **CLI args > environment > config file > default** (hoặc lựa chọn khác được tài liệu hóa), đồng thời test trường hợp unset vs empty.

## 16. Bảo mật cho script nhận tham số

### 16.1. `argv` và command history có thể làm lộ bí mật

Đừng gọi script với password, API token, private key hoặc cookie thật làm ITEM hay prefix. Even khi quotes đúng, argv vẫn có thể bị process inspection, audit, CI logs hoặc history ghi nhận. Ví dụ `--prefix "$PASSWORD"` không biến password thành dữ liệu vô hình.

Nếu nghiệp vụ cần credential, ưu tiên **OS credential store/secret manager/workload identity** hoặc giao thức stdin/FD được tool hỗ trợ, với access scope tối thiểu. Đừng thêm `--password` chỉ vì parser đã có vòng `case`.

### 16.2. Không in toàn bộ input khi báo lỗi

Nhánh unknown option của script chỉ in **thông báo generic**, không echo nguyên `$1`. Nhờ vậy một value bắt đầu bằng `-` chứa thông tin nội bộ không bị lặp lại trong stderr. Trong bài, success output cố ý in items giả; đối với app thật xử lý secrets, thiết kế output phải **redact theo policy**.

### 16.3. Không biến input thành format string

```bash
# PHẢN DIỆN (đừng dùng với dữ liệu không tin cậy):
# printf "$item"

# Cách tốt hơn:
printf '%s\n' "$item"
```

Format string cố định tránh việc input chứa `%` bị `printf` diễn giải thành placeholder hoặc escape. Điều này **không loại bỏ** mọi rủi ro terminal/log injection khi input có Unicode control/ANSI escape; CLI thực hành hạn chế control characters, còn phần mềm production cần output encoding phù hợp.

### 16.4. Không dùng `eval`, không `source` dữ liệu người dùng

Khi truyền `ITEM` cho một chương trình ngoài, dùng array/`"$@"` thay vì nối string thành command line rồi `eval`. `source` chạy nội dung file như shell code trong context caller, nên không phải phương thức “đọc dữ liệu config” an toàn nếu file chưa được tin cậy.

### 16.5. Không cần quyền cao cho bài này

Script chỉ in chuỗi; chạy bằng user thường. Không dùng `sudo`/Run as Administrator để sửa một lỗi quoting/option parsing. Nếu CI cần quyền cao cho công việc khác, giữ phân quyền ở launcher và chỉ cấp đúng capability cần thiết.

### 16.6. Cần giới hạn tài nguyên nếu nâng cấp thành tool thật

Ví dụ không áp giới hạn độ dài/`ITEM` count ngoài giới hạn argv/OS và bộ nhớ shell. Trong production, đặt giới hạn kích thước request, số lượng items, thời gian và tài nguyên để tránh log bùng nổ hoặc DoS. Không in hàng triệu items từ dữ liệu không tin cậy chỉ vì parser vẫn cho phép.

### 16.7. Xử lý ghi một phần

Tất cả inputs được validate trước output nên lỗi *tham số* không tạo partial stdout. Nhưng lỗi thực thi trong quá trình `printf`, downstream đóng pipe hoặc process bị kill vẫn có thể làm output dở dang. Nếu consumer sẽ commit dữ liệu, cần cơ chế **staging/transaction/validation** tại consumer; không coi status `0` của chương trình cuối pipeline là bằng chứng producer thành công.

## 17. Tổ chức thực hành và CI có thể tái lập

### 17.1. Quy trình phát triển an toàn

1. Chọn một thư mục thực hành riêng có quyền ghi; không ghi đè tệp có sẵn.
2. Chép đúng Bash script phần 5 vào `args-report.sh` với encoding phù hợp.
3. Chạy **syntax check** bằng `bash -n ./args-report.sh` trước khi gọi.
4. Chạy các ví dụ thành công với dữ liệu giả và so stdout.
5. Chạy các trường hợp lỗi, xác minh **mã thoát và stderr**, không chỉ message.
6. Chạy tests cho empty argument, space, dấu `--`, `%`, Unicode và control characters.
7. Đưa tests vào CI với Bash version/toolchain đã khai báo.
8. Nếu thêm tính năng, cập nhật help, schema, errors và regression tests cùng thay đổi code.

### 17.2. `bash -n` không thực thi code

```bash
# Kiểm tra cú pháp file có sẵn; không chạy main.
bash -n ./args-report.sh
```

`bash -n` giúp phát hiện lỗi cú pháp Bash, nhưng không chứng minh `--help`, ranh giới arguments, streams hay return status đúng. Ngược lại, một test thành công với `bash ./args-report.sh alpha` cũng không chứng minh file không có syntax error ở nhánh hiếm chưa được chạy.

### 17.3. Ma trận tương thích tối thiểu

| Kịch bản | Bash script chính | POSIX `sh` biến thể | PowerShell function |
| --- | --- | --- | --- |
| Interpreter | `bash` | `sh` đúng POSIX target | Windows PS 5.1 hoặc PS 7+ |
| Options | `--prefix`, `--format`, `--` | `getopts -p`, `-h`, `--` | Named parameters |
| Empty item | Có | Có | Có với array binding được kiểm thử |
| Space trong item | Dùng `"$@"` | Dùng positional parameters | Dùng `[string[]]` |
| Dòng stdout | Text theo format | Text tối giản | Success output string objects |
| Lỗi dùng CLI | `2` | `2` ở các nhánh tự xử lý | Terminating error; wrapper mapping nếu cần |
| Từ chối control chars | Có | Không trong biến thể ngắn | Có |
| `--help` | Có | `-h` | Dùng help semantics PowerShell |
| CI syntax check | `bash -n` | `sh -n` | PowerShell parser |
| Tests thực thi | Trên Bash môi trường đích | Trên `sh` mục tiêu | Trên đúng PowerShell runtime |

**Không dùng matrix như giấy chứng nhận portability:** đây là danh sách những điểm cần test, không phải kết quả chạy trên mọi OS. Một Bash script trên Git Bash/WSL/Linux có thể chịu khác biệt filesystem, newline, process signals và executable lookup.

### 17.4. Tách test fixture khỏi dữ liệu thật

Trong CI, mọi phép thử dùng `"alpha beta"`, `""`, `'-n'`, `"100% done"` và các chuỗi có kiểm soát. Không lấy giá trị từ file secrets, không dump environment và không bật `set -x` quanh credential flow. Nếu cần dùng một marker giống secret để kiểm thử redaction, đó phải là **giá trị giả do test tạo**.

### 17.5. Không làm test trở nên “xanh” bằng cách che lỗi

Một CI step kiểu `bash args-report.sh --format broken x || true` khiến job thành công **dù script trả `2`**. Trong test dự kiến thất bại, hãy bắt mã thoát đúng mục tiêu (ví dụ `2`) và khẳng định stdout trống; những mã nonzero khác hoặc nội dung bất ngờ phải **FAIL**.

### 17.6. Regression suite ngắn nên chạy mỗi lần sửa parser

Tối thiểu có: help, no args, prefix tách/gộp, format lines/count, `--`, empty string, spaces, bad format, unknown option, missing value, một control character, Unicode và output ordering. Với mỗi ca, xác minh **status** và **schema stdout**; với cases lỗi, kiểm tra **stderr** có thông tin chẩn đoán đúng và không có partial output.

## 18. Bảng chẩn đoán các lỗi thực hành

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/sửa đúng nơi |
| --- | --- | --- |
| Gọi Bash script từ Fish báo syntax error | Fish đang parse Bash code | Dùng `bash ./args-report.sh`, không `fish ./args-report.sh` |
| Gọi bằng `sh` lỗi `[[ ... ]]` hoặc `local` | `/bin/sh` không phải Bash | Dùng interpreter theo shebang, hoặc viết lại POSIX |
| `./args-report.sh: not found` | CWD/path, executable bit, line endings, interpreter | Kiểm tra vị trí/launcher/shebang; không đoán từ tên file |
| `bash: command not found` | PATH/Bash chưa có trong launcher | Kiểm tra version và dependency của CI |
| Một path có space thành hai items | Caller bỏ quotes ở biến | Dùng `"$path"` hoặc arrays đã quote |
| Mất empty argument | Wrapper dùng `$*` hoặc nối chuỗi | Dùng `"$@"`, kiểm tra `$#` và receiver |
| `--help` trở thành item | Xuất hiện sau item đầu hoặc `--` | Đọc hợp đồng options-before-items |
| `-file` bị coi là option | Token bắt đầu `-` trước `--` | Đưa `--` trước positional items |
| `--prefix` báo thiếu value | Không có `$2` | Dùng `--prefix ''` nếu muốn value rỗng |
| `--prefix=foo` hoạt động, `-p=foo` khác | Hai parser/syntax options khác nhau | Kiểm tra Bash long option vs POSIX `getopts` |
| `--format json` báo lỗi | Chưa hỗ trợ `json` | Dùng `lines|count`, hoặc mở rộng code và tests |
| `count` đúng nhưng output vẫn không parse được | Control char, schema không khớp | Xác định dữ liệu hợp lệ/encoding, dùng structured format |
| Newline gây `error` dù `count` mode | Script validate tất cả inputs | Đây là yêu cầu đã định, không phải bug |
| stdout chứa thông báo lỗi | Wrapper dùng `echo` thay `>&2` | Lỗi dùng CLI phải đi stderr |
| Error text bị lẫn với dữ liệu sau pipe | Caller dùng `2>&1` sai context | Tách channels; chỉ gộp khi consumer xử lý được |
| CI thấy pipeline thành công khi script trả `2` | Consumer cuối trả `0` | Bật `pipefail`/chụp `PIPESTATUS` theo Bash |
| `$?` khác dự kiến sau `printf` debug | Status đã bị ghi đè | Lưu ngay sau lệnh cần test |
| Script in một phần dữ liệu rồi báo bad input | Validate từng item khi đang in | Validate **toàn bộ input trước** |
| `echo -e` khác giữa máy | Echo implementation/shell khác | Dùng `printf` format cố định |
| `printf "$item"` xử lý `%s` không mong muốn | Dữ liệu thành format string | Dùng `printf '%s\n' "$item"` |
| PowerShell `-Format` lỗi trước function body | `[ValidateSet]`/binding từ chối | Catch parameter-binding error theo mục đích |
| PowerShell `.exe` nhận empty arguments khác function | Native arguments serialization/version | Test receiver và mode của PowerShell thật |
| `Write-Error` không dừng output PowerShell | Non-terminating error | `throw`, `-ErrorAction Stop` khi phù hợp |
| `Get-Help` không hiện help đầy đủ | Function thiếu comment-based help | Viết documentation theo PowerShell help format |
| Bash `--help` không hiện vì input `x --help` | Parser ngừng ở item đầu tiên | Đây là contract options-before-items |
| Test so stdout nhưng bỏ qua status | Script có thể trả nonzero dù output có giá trị | Assert cả exit code và output |
| Unicode hiển thị lỗi trên Windows | Console encoding/locale/font | Xác định UTF-8/PowerShell version, không sửa input bằng đoán |
| CI không thấy thông báo stderr | Runner redirect/suppress logs | Xem cấu hình stderr capture và quyền log |
| Secrets lộ qua output | Script đang in giá trị thật | Ngừng debug, rotate khi đã lộ, redact và dùng dummy inputs |

### 18.1. Quy trình khoanh vùng

```text
CLI không cho kết quả mong muốn
                 |
                 v
    Xác minh shell + interpreter thật
                 |
                 v
     Đo số arguments và ranh giới
                 |
                 v
    So cú pháp options với help/contract
                 |
                 v
      Tách stdout, stderr, exit code
                 |
                 v
     Test trên dữ liệu giả tối thiểu
                 |
                 v
          Sửa đúng một lớp
                 |
                 v
    Chạy lại regression cases/CI
```

### 18.2. Một phép đo Bash tạm để debug ranh giới

```bash
inspect_arguments() {
    local i=1
    local arg
    printf 'argc=%s\n' "$#"
    for arg in "$@"; do
        printf 'arg[%d]=<%q>\n' "$i" "$arg"
        ((i += 1))
    done
}

inspect_arguments 'a b' '' '-n'
```

`%q` là format Bash-specific để hiển thị một representation có quoting; nó **không bảo vệ bí mật**. Không bật probe với API token, password hay dữ liệu sản xuất có thể nhạy cảm; chỉ dùng chuỗi giả. Khi xong, bỏ probe khỏi đường chạy production để không ảnh hưởng stdout contract.

### 18.3. Đừng nhầm lỗi cú pháp với lỗi nghiệp vụ

Một script trả `2` do thiếu item là **lỗi gọi API**, không phải lỗi xử lý nội dung tệp; một script trả `1` do output pipe đóng sớm là **lỗi thực thi**, không phải dữ liệu input thiếu. Việc phân loại đúng giúp caller quyết định sửa tham số, retry hay báo lỗi theo chính sách. Tuy nhiên nếu lỗi process exit do signal, có thể nhận mã nonzero khác: ghi rõ những mã **được chính ứng dụng cam kết**, không tự chuẩn hóa các mã hệ điều hành không thuộc quyền kiểm soát.

### 18.4. Những cải tiến phù hợp cho phiên bản production

Nếu nâng CLI nhỏ thành công cụ dùng chung, cân nhắc bổ sung:

- Schema version hoặc `--format=json` có encoder thật, không tự ghép JSON strings.
- Giới hạn tối đa số items/kích thước mỗi item và timeout.
- Help chi tiết với examples và chẩn đoán lỗi có mã máy đọc được.
- Test Unicode normalization, CRLF/encoding và terminal control sequences.
- Structured logging **không chứa secrets**, correlation ID thay vì raw argv.
- Contract đảm bảo tính nguyên tử nếu chuyển từ in text sang ghi file/DB.
- Tương thích Bash versions hoặc chọn ngôn ngữ khác nếu logic/parser phức tạp.
- Kiểm thử trên Linux/macOS/Git Bash/WSL/PowerShell theo các nền tảng thực sự hỗ trợ.

## 19. Bài tập thực hành có lời giải

Các bài tập dưới đây dựa vào **script Bash đầy đủ ở phần 5**. Không cần chạy dữ liệu production. Nếu chưa tạo file, hãy giải bằng cách xem code trước; các lệnh thực hành chỉ có ý nghĩa khi file `args-report.sh` đã được lưu ở thư mục thử được phép. Các câu hỏi có output dự kiến giả định Bash hoạt động bình thường và locale hiển thị Unicode phù hợp.

### Bài 1 — Viết hợp đồng trước khi viết code

**Đề:** Một teammate muốn script in danh sách arguments nhưng chưa quyết định stdout/stderr/status. Hãy viết bốn quy tắc tối thiểu.

**Lời giải:** (1) Input là các `ITEM` còn lại sau options, yêu cầu ít nhất một item; (2) khi thành công, stdout theo format `count=N`, `item[n]=VALUE`; (3) khi lỗi dùng CLI, stdout trống, stderr có một message rõ, exit `2`; (4) help in stdout, exit `0`. Đồng thời phải xác định hành vi khi có empty arguments và options bắt đầu bằng dấu `-`, rồi thêm tests.

### Bài 2 — Một string có spaces

**Đề:** So hai lời gọi:

```bash
bash ./args-report.sh 'alpha beta'
bash ./args-report.sh alpha beta
```

**Lời giải:** Lời gọi đầu truyền **một** argument `alpha beta`, stdout có `count=1` và `item[1]=alpha beta`. Lời gọi sau truyền **hai** arguments, stdout `count=2`, `item[1]=alpha`, `item[2]=beta`. Dấu nháy chỉ giữ ranh giới khi shell caller thực hiện parsing.

### Bài 3 — Empty argument hay không có argument?

**Đề:** So `bash ./args-report.sh` với `bash ./args-report.sh ''`.

**Lời giải:** Lời gọi đầu thiếu `ITEM` nên stderr `error: at least one ITEM is required`, exit `2`, stdout trống. Lời gọi sau có **một empty argument** nên exit `0`, stdout:

```text
count=1
item[1]=
```

### Bài 4 — Khi nào script trả help?

**Đề:** Dự đoán hành vi của `bash ./args-report.sh --help` và `bash ./args-report.sh alpha --help`.

**Lời giải:** Lệnh đầu in usage, exit `0`. Lệnh thứ hai có `alpha` làm positional đầu, parser dừng đọc options và xử lý `--help` như **một item literal**, vì hợp đồng nói options phải đứng trước items. Output `count=2`, item thứ hai là `--help`.

### Bài 5 — Dấu `--`

**Đề:** Cần truyền đúng chuỗi `-debug` và `--format` như hai item, không cho parser coi là options.

**Lời giải:**

```bash
bash ./args-report.sh -- '-debug' '--format'
```

Sau `--`, mọi argument còn lại là item; stdout `count=2`, `item[1]=-debug`, `item[2]=--format`. Không cần escape dấu `-` trong chuỗi đã quote.

### Bài 6 — Hai cách đặt prefix

**Đề:** Viết hai lệnh cho cùng kết quả `item[1]=env:alpha`.

**Lời giải:**

```bash
bash ./args-report.sh --prefix 'env:' alpha
bash ./args-report.sh --prefix=env: alpha
```

`--prefix VALUE` lấy value từ `$2`, còn `--prefix=VALUE` loại phần `--prefix=` bằng `${1#--prefix=}`. Cả hai đều giữ literal `:` trong prefix.

### Bài 7 — Thiếu option value

**Đề:** `bash ./args-report.sh --format` trả status nào? Vì sao không kiểm tra `[[ -z $2 ]]` thay cho `$#`?

**Lời giải:** Trả **`2`**, stderr `error: --format needs a value`, stdout trống. Kiểm tra `$# < 2` phân biệt **không có `$2`** với `$2=""`. Nếu dùng `[[ -z $2 ]]`, một empty value có mặt cũng bị hiểu nhầm là thiếu, và với `set -u` có thể gặp lỗi đọc biến chưa tồn tại.

### Bài 8 — Format `count`

**Đề:** Output của:

```bash
bash ./args-report.sh --format=count 'alpha beta' '' gamma
```

**Lời giải:** Chỉ một dòng `count=3`, exit `0`; empty argument vẫn được tính. Format `count` không in từng item nhưng validator vẫn kiểm tra mọi item.

### Bài 9 — Input không hợp lệ giữa các items

**Đề:** Nếu item thứ hai có newline, script có được in `item[1]=alpha` rồi báo lỗi không?

**Lời giải:** **Không.** Script kiểm tra **tất cả items** trước lệnh `printf` đầu tiên tạo dữ liệu. Vì vậy trong trường hợp này stdout **trống**, stderr thông báo `ITEM contains a control character`, status `2`. Đây là một kiểm thử tránh partial output khi input đã không hợp lệ.

### Bài 10 — Dữ liệu chứa ký tự `%`

**Đề:** `bash ./args-report.sh '100% done'` có làm `printf` xem `% d` là format không?

**Lời giải:** Không. Format `item[%d]=%s%s\n` là hằng số; `100% done` được truyền như **một argument của `%s`**, không được parse lại thành format. Nếu viết `printf "$item"` thì mới nguy hiểm và có thể tạo output sai.

### Bài 11 — Redirect lỗi không làm bẩn stdout

**Đề:** Kiểm tra status và stdout của `--format unsupported` mà không in stderr trong một ca thử có dữ liệu giả.

**Lời giải:**

```bash
actual=$(bash ./args-report.sh --format unsupported alpha 2>/dev/null)
rc=$?
if [[ $rc -eq 2 && -z $actual ]]; then
    printf 'PASS\n'
else
    printf 'FAIL\n' >&2
fi
```

`2>/dev/null` trong test **chỉ để kiểm tra stdout riêng**. Ở production không nên nuốt mọi thông báo lỗi; việc diagnostic biến mất khiến việc truy vết khó hơn.

### Bài 12 — Ghi đúng stderr mà không lẫn stdout

**Đề:** Vì sao `printf 'error: %s\n' "$message" >&2` tốt hơn `echo "error: $message"` trong một CLI machine-readable?

**Lời giải:** `>&2` chuyển message sang **stderr**, giữ stdout thuần dữ liệu. `printf` có format cố định và không phụ thuộc `echo -e`/`-n` behavior. Khi caller dùng pipeline chỉ đọc stdout, thông báo lỗi không trở thành record dữ liệu.

### Bài 13 — Wrapper giữ arguments

**Đề:** Một wrapper nhận `"a b"` và `""` rồi muốn chuyển nguyên cho Bash CLI. Nên dùng `"$@"` hay `$*`?

**Lời giải:** Dùng:

```bash
# Bên trong wrapper đã nhận positional parameters:
bash ./args-report.sh "$@"
```

`"$@"` giữ hai elements riêng; `$*` không quote có thể chia theo `IFS`, bỏ chuỗi rỗng và globbing. Đây là bài toán **bảo toàn arguments**, không phải chỉ làm output đẹp.

### Bài 14 — Kiểm thử pipeline nhận lỗi

**Đề:** Lệnh `bash ./args-report.sh --format wrong x | cat` có thể cho status pipeline `0` không?

**Lời giải:** Có thể, nếu Bash chưa bật `pipefail` và `cat` kết thúc bình thường. `args-report.sh` trả `2` nhưng stage cuối `cat` trả `0`. Dùng:

```bash
bash ./args-report.sh --format wrong x | cat
stages=( "${PIPESTATUS[@]}" )
printf 'script=%s consumer=%s\n' "${stages[0]}" "${stages[1]}"
```

`PIPESTATUS` phải được snapshot ngay sau pipeline. `pipefail` có thể làm status chung nonzero nhưng không tự giữ hết mã từng stage.

### Bài 15 — Cách `getopts` trả prefix trong POSIX shell

**Đề:** Vì sao bản POSIX dùng `-p demo:` mà không có `--prefix=demo:`?

**Lời giải:** `getopts` trong ví dụ xử lý **short option `-p` với một value**. Nó không tự hiểu GNU-style long options. Viết `-p=demo:` có thể tạo `OPTARG` bằng `=demo:` thay vì `demo:`; dùng dạng tách rõ `-p demo:` theo hợp đồng POSIX bản này.

### Bài 16 — PowerShell function nhận list

**Đề:** Viết lời gọi PowerShell nhận hai items `alpha beta` (một item chứa space) và `''`, cùng prefix `dev:`.

**Lời giải:**

```powershell
Invoke-ArgumentReport -Item @('alpha beta', '') -Prefix 'dev:'
```

Nếu function ở phần 13 đã định nghĩa, output success stream gồm `count=2`, `item[1]=dev:alpha beta`, `item[2]=dev:`. PowerShell dùng `[string[]]` và parameter binding, không dùng Bash `"$@"`.

### Bài 17 — Lỗi PowerShell phải dừng trước output

**Đề:** Tại sao dùng `throw` cho validation error thay vì `Write-Error` trong ví dụ PowerShell?

**Lời giải:** `Write-Error` thường tạo non-terminating error và code có thể tiếp tục phát output; `throw` tạo **terminating error** để `try/catch` xử lý. Trong CLI PowerShell chạy từ CI, wrapper có thể chuyển lỗi validation thành exit `2`, còn lỗi nội bộ thành `1`; không nhầm function return behavior với mã process.

### Bài 18 — Thêm một option mới có hợp đồng

**Đề:** Muốn thêm `--no-count-line` chỉ cho mode `lines`, không in dòng `count=N`. Cần thay những gì để không phá người dùng cũ?

**Lời giải đề xuất:** (1) Thêm lựa chọn vào usage với default **tắt**, (2) khai báo biến `show_count=1`, (3) thêm nhánh parser `--no-count-line) show_count=0; shift ;;`, (4) trước output, nếu `format=count` và `show_count=0`, báo lỗi sử dụng rõ ràng thay vì âm thầm không in gì, (5) thay một dòng `printf 'count=%d\n'` của mode `lines` bằng điều kiện:

```bash
if ((show_count)); then
    printf 'count=%d\n' "$#" || return 1
fi
```

Cuối cùng, thêm tests cho default, option mới, xung đột format và empty item. Đây là **thiết kế mở rộng**; khối script gốc chưa có option này nên không thể chạy thử `--no-count-line` trước khi tự sửa code trong môi trường thực hành.

### Bài 19 — Tạo một test phải thất bại nếu output bị đảo thứ tự

**Đề:** Với PowerShell, vì sao không chỉ dùng một phép so sánh “hai tập hợp có cùng phần tử” nếu contract cần giữ thứ tự?

**Lời giải:** Nếu kết quả là `item[2]` rồi `item[1]`, một so sánh tập hợp không xét thứ tự có thể PASS sai. Phải so **số phần tử và từng index** bằng phép so sánh string thích hợp, ví dụ:

```powershell
if ($actual.Count -ne $expected.Count) {
    throw 'Wrong record count'
}
for ($i = 0; $i -lt $expected.Count; $i++) {
    if ($actual[$i] -cne $expected[$i]) {
        throw ('Wrong output order/content at {0}' -f $i)
    }
}
```

Đoạn này giả định `$actual`/`$expected` là arrays đã được tạo từ fixture; không tự thao tác dữ liệu thật.

### Bài 20 — Bài capstone: bàn giao CLI cho CI

**Tình huống:** Một team cần nhận danh sách tên artifacts từ pipeline, số lượng có thể thay đổi, tên có spaces/empty values, nhưng không được ghi hoặc đọc nội dung artifacts. Tool phải báo lỗi rõ để CI dừng đúng khi dùng sai.

**Lời giải tổng hợp:**

1. Chọn hợp đồng như phần 2: items là **strings**, không tự mở file; ít nhất một item; options đứng trước items; `--` tách option/operand.
2. Chọn Bash làm interpreter tường minh; dùng `#!/usr/bin/env bash` hoặc `bash ./args-report.sh`, ghi dependency/version.
3. Parse options bằng `while`/`case`, `shift`, so `$#` để phân biệt missing value và empty value.
4. Giữ arguments bằng `"$@"` và Bash arrays khi qua wrapper; không dùng `eval`/`$*`.
5. Validate tất cả inputs **trước khi in**; không cho control chars phá định dạng dòng.
6. Xuất `count=N` và `item[n]=...` bằng `printf` format cố định; không thêm debug banner vào stdout.
7. Báo lỗi usage sang stderr và exit `2`, help sang stdout và exit `0`, lỗi ghi/thi hành nonzero.
8. Viết tests so exact output lines và status cho cả success, help, lỗi, empty values, spaces, dấu `-`, `%`, Unicode và newline.
9. Trong CI pipeline, giữ stderr riêng; dùng `pipefail` hoặc chụp `PIPESTATUS` nếu có downstream consumer.
10. Không truyền password/token làm item; logs và process arguments không phải secret store.
11. Với consumers ghi artifacts, áp dụng validation/staging và chỉ publish khi **script status cùng output contract** đã qua kiểm tra.
12. Đảm bảo không có side effects ngoài phạm vi đã khai báo; review, chạy regression matrix trên runtime đích rồi mới sử dụng.

**Tiêu chí đạt:** Mọi lệnh hợp lệ tạo ra stdout nhất quán, mọi lỗi dùng CLI bị phát hiện và không để lại partial stdout, help đúng kênh, không in dữ liệu nhạy cảm, caller phân biệt được success/error qua status.

## 20. Ghi nhớ và checklist trước khi giao script

### 20.1. Những nguyên tắc cần nhớ

- **Xác định hợp đồng CLI trước khi code.** Một script tốt nêu rõ options, positional arguments, help, default values, stdout, stderr và exit statuses.
- **Không đồng nhất empty argument và thiếu argument.** `"$@"` bảo toàn từng value; `$#` cho biết số lượng; `""` vẫn là một argument.
- **Quote đúng tại shell caller.** `"report final.txt"` là một argument; `$path` không quote trong Bash có thể bị word splitting và globbing.
- **`--` là ranh giới do CLI hỗ trợ.** Nó cho phép truyền item bắt đầu bằng dấu `-` mà không bị parser của script coi là option.
- **Dùng `while`/`case` cho options dài nhỏ và `getopts` cho short options POSIX.** Đừng giả định `getopts` hiểu `--prefix=value`.
- **Validation trước output.** Phải từ chối dữ liệu không phù hợp ngay từ đầu thay vì in nửa báo cáo rồi mới biết input sai.
- **Dùng `printf` với format cố định.** Không dùng dữ liệu chưa tin cậy làm format, shell code hoặc `eval` string.
- **Stdout là dữ liệu, stderr là diagnostics.** Không trộn banner, debug hoặc exception vào đầu ra máy đọc được.
- **Mã thoát có ý nghĩa.** `0` thành công, `2` lỗi sử dụng được CLI này cam kết, lỗi thực thi trả nonzero; caller cần đọc ngay `$?` hoặc status tương đương.
- **Chính sách lỗi là của ứng dụng, không phải của shell.** Bash không tự biết `--format`; PowerShell parameter binder có semantics khác.
- **`pipefail` không thay thế data validation.** Nếu consumer pipeline trả `0`, producer vẫn có thể thất bại; cần status từng stage hoặc orchestration đúng.
- **Help là một interface.** `--help` không có giá trị nếu tài liệu không khớp parser và ví dụ không được kiểm thử.
- **Hãy thực hành bằng dữ liệu giả.** Không để token/password trong argv, history, CI logs hoặc verbose diagnostics.
- **Tách business logic khỏi shell tương tác.** CI không tự có alias, prompt hoặc config của terminal cá nhân.
- **Shell, OS, version và runtime quyết định tính di động.** POSIX `sh`, Bash, PowerShell, CMD, Zsh và Fish không có một grammar chung.
- **Test phải kiểm tra cả thành công và thất bại.** Syntax check, output assertion, stderr assertion và exit status checks bổ sung cho nhau.

### 20.2. Checklist tự đánh giá

| Câu hỏi trước khi bàn giao | Kết quả yêu cầu |
| --- | --- |
| Có cú pháp Usage rõ và đúng với parser không? | Có |
| Help chạy được khi không có positional ITEM? | Exit `0`, stdout help |
| Empty item có khác missing item? | Có, đã kiểm thử |
| Path có spaces/Unicode và item bắt đầu `-` được xử lý? | Có, đúng contract |
| Nhánh lỗi thiếu option value có kiểm tra `$#`? | Có |
| Có cú pháp kết thúc options `--`? | Có, đã kiểm thử |
| Có kiểm tra toàn bộ input trước khi in stdout? | Có |
| Stdout không lẫn debug/error? | Có |
| stderr có message an toàn, không in secrets? | Có |
| Return status được caller kiểm tra? | Có |
| Có test cho ít nhất một consumer pipeline? | Có |
| Có validation cho định dạng output và control chars? | Có |
| Có ranh giới quyền, không sửa file hay environment không được phép? | Có |
| Có version/OS/runtime matrix theo mục tiêu? | Có |
| Có regression tests cho các ca lỗi cơ bản? | Có |

### 20.3. Mẫu suy nghĩ cuối cùng

```text
Ai gọi?                Bash / POSIX sh / PowerShell / CI / ứng dụng khác
       |
       v
Arguments?             Số lượng, thứ tự, empty, quotes, wildcard
       |
       v
Options?               Mặc định, key/value, --, unknown, help
       |
       v
Validation?            Toàn bộ dữ liệu trước stdout
       |
       v
Execution?             Dùng helper rõ, không eval, không ghi file tùy tiện
       |
       v
Output?                Stdout schema / stderr error / status cụ thể
       |
       v
Tests?                 Success + failure + edge cases + CI
```

## Tài liệu tham khảo

Các nguồn dưới đây dùng để kiểm tra **ngữ nghĩa của interpreter và tiện ích**, không phải bằng chứng rằng mọi ví dụ đã được thử trên tất cả phiên bản/OS:

- [GNU Bash Reference Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html): `$1`, `$#`, `"$@"`, positional parameters và `shift`.
- [GNU Bash Reference Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html): `set -u`, `errexit`, `pipefail` và trạng thái shell.
- [GNU Bash Reference Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html): quoting, parameter expansion, word splitting, pathname expansion.
- [GNU Bash Reference Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): `getopts`, `shift`, `printf` và các builtins.
- [The Open Group — POSIX `getopts`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/getopts.html): chuẩn đọc short options và `OPTIND`.
- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): POSIX quoting, parameters và shell parsing.
- [Microsoft Learn — about_Functions](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions): cách định nghĩa PowerShell functions.
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters): `[CmdletBinding()]`, mandatory parameters và validation.
- [Microsoft Learn — about_Parameter_Binding](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parameter_binding): PowerShell parameter binding.
- [Microsoft Learn — about_Output_Streams](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_output_streams): success, error, warning, verbose và debug streams.
- [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): PowerShell argument mode, strings và native commands.
- [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): error preferences và native argument passing theo version.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): allowlist, input boundaries và nguyên tắc kiểm tra dữ liệu.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): bảo vệ credentials, tránh để secrets trong arguments và logs.

**Kết luận:** Viết script nhận tham số không khó ở số dòng code; cái khó là làm cho **người gọi dự đoán được mọi trường hợp**. Hãy định nghĩa API, giữ ranh giới arguments, validate trước khi phát dữ liệu, tách stdout/stderr, trả status tường minh và kiểm thử các edge cases trên đúng interpreter. Khi những điều đó được thực hiện nhất quán, script nhỏ có thể trở thành một thành phần tự động hóa **dễ kiểm tra, dễ dùng lại và an toàn hơn**.
