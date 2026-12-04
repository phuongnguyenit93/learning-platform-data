# Thiết kế tham số mặc định và cấu hình ghi đè

Một hàm tự động hóa thường cần hoạt động ngay cả khi người gọi **không truyền đủ mọi tùy chọn**. Chẳng hạn, script tạo báo cáo mặc định ghi vào thư mục `./reports`, thử lại tối đa ba lần và không in log chi tiết. Khi chạy trên CI, người vận hành muốn ghi đè đường dẫn bằng biến môi trường; khi thử thủ công, họ muốn thay đổi ngay trên dòng lệnh. Nếu không xác định rõ **giá trị mặc định, thứ tự ưu tiên và cách xử lý giá trị rỗng**, cùng một script có thể cho kết quả khác nhau giữa Bash, PowerShell, terminal và pipeline CI/CD.

Trong chương **Hàm và thư viện** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn thiết kế **tham số mặc định và cấu hình ghi đè** sao cho nhất quán, kiểm chứng được và an toàn. Kiến thức liên hệ trực tiếp đến quoting, đường dẫn/CWD, `PATH`, biến môi trường, đối số, pipeline, luồng stdout/stderr và mã thoát — những thành phần quyết định một công cụ dòng lệnh có dễ tích hợp và bảo trì hay không.

Sau bài học, bạn có thể:

- Thiết kế một **hợp đồng cấu hình** nêu tên, kiểu, mặc định, nguồn ghi đè và thứ tự ưu tiên.
- Phân biệt **không được truyền**, **được truyền nhưng rỗng**, giá trị `0`, `false` và giá trị không hợp lệ.
- Dùng mở rộng biến Bash `${x-default}`, `${x:-default}`, `${x=default}`, `${x:=default}` và những dạng kiểm tra lỗi.
- Viết hàm Bash có tham số tùy chọn, không làm bẩn biến toàn cục và giữ nguyên ranh giới `"$@"`.
- Ghép cấu hình mặc định, tệp, biến môi trường và CLI theo thứ tự có chủ đích.
- Dùng `param(...)`, `$PSBoundParameters` và validation trong PowerShell để nhận ra tham số nào đã được truyền tường minh.
- Xử lý quoting, đường dẫn, cấu hình nhạy cảm và giá trị bị ghi đè một cách an toàn.
- Kiểm thử ma trận ưu tiên cấu hình, tình huống rỗng/sai kiểu và trạng thái lỗi.

## 1. Tại sao tham số mặc định là một phần của giao diện hàm?

Một hàm có thể hoạt động với **ít thông tin nhập hơn** khi các giá trị mặc định được chọn hợp lý:

```bash
# Ví dụ dự kiến:
generate_report
generate_report "./build-output"
```

Lời gọi thứ nhất cần có thư mục đầu ra mặc định; lời gọi thứ hai cho phép ghi đè. Khi mở rộng sang môi trường CI, ứng dụng còn có thể nhận `REPORT_DIR` qua environment. Đó là nhu cầu thực tế của một hàm/thư viện: **cùng logic**, nhiều nguồn cấu hình, không phải sao chép toàn bộ mã cho từng môi trường.

Nhưng mặc định không chỉ là “giá trị dự phòng”. Chúng là **quyết định vận hành**:

- Thư mục ghi có an toàn và tồn tại không?
- Số lần thử lại `0` nghĩa là không retry, hay là giá trị lỗi?
- `verbose=false` có nên là một trạng thái riêng với “chưa chọn”?
- Nếu người dùng cố ý truyền chuỗi rỗng, có phải họ muốn xóa cấu hình mặc định?
- Khi cấu hình tệp và CLI mâu thuẫn, giá trị nào thắng?
- Nếu có lỗi nhập liệu, lệnh báo lỗi hay âm thầm quay về mặc định?

Thiết kế tốt **công bố các quy tắc đó**, thay vì để chúng vô tình phát sinh từ thứ tự câu lệnh.

## 2. Ba trạng thái khác nhau: thiếu, rỗng và có giá trị

Giả sử cấu hình `OUTPUT_DIR` có mặc định `./reports`. Đây là ba tình huống riêng:

| Trạng thái | Ví dụ | Cách hiểu cần được định nghĩa |
| --- | --- | --- |
| **Không được cung cấp** | Không có đối số, environment chưa đặt | Dùng nguồn ưu tiên thấp hơn hoặc mặc định |
| **Được cung cấp nhưng rỗng** | `--output ""` hoặc `OUTPUT_DIR=''` | Từ chối, cho phép xóa, hoặc fallback — phải quyết định rõ |
| **Có giá trị** | `--output "./Tổng hợp cuối kỳ"` | Kiểm tra và sử dụng nếu hợp lệ |

Tương tự với Boolean và số:

- `0` là một **giá trị số thực**, không có nghĩa “chưa cung cấp”.
- Chuỗi `'false'` là văn bản chứa năm ký tự, không đồng nghĩa Boolean `false`.
- Một environment variable tồn tại nhưng có giá trị `''` khác với biến **chưa được đặt**.
- Trong PowerShell, `$null`, `''` và việc **không bind tham số** là các trường hợp cần phân biệt.

Một lỗi thiết kế phổ biến là dùng “truthy/falsy” để quyết định nguồn cấu hình. Nếu `0` hoặc `false` hợp lệ, cách đó có thể làm **mất khả năng ghi đè**.

## 3. Định nghĩa thứ tự ưu tiên trước khi viết mã

Một quy tắc dễ hiểu cho công cụ CLI:

**Mặc định trong chương trình < tệp cấu hình < biến môi trường < tham số dòng lệnh.**

Ví dụ:

| Nguồn | Giá trị thư mục đầu ra | Mức ưu tiên |
| --- | --- | --- |
| Mặc định | `./reports` | 1 — thấp nhất |
| Tệp cấu hình | `./shared-reports` | 2 |
| Environment | `REPORT_DIR=./ci-artifacts` | 3 |
| CLI | `--output "./Báo cáo phát hành"` | 4 — cao nhất |

Khi cả bốn cùng tồn tại, giá trị cuối là `./Báo cáo phát hành`.

```mermaid
flowchart TD
    A["Giá trị mặc định có tài liệu"] --> B["Nạp tệp cấu hình hợp lệ"]
    B --> C["Áp dụng environment đã được đặt"]
    C --> D["Áp dụng tham số CLI tường minh"]
    D --> E["Kiểm tra kiểu và ràng buộc"]
    E --> F{"Cấu hình hợp lệ?"}
    F -->|Có| G["Thực thi với cấu hình đã chốt"]
    F -->|Không| H["Thông báo lỗi trên stderr; mã thoát khác 0"]
```

Đây là **một chính sách thiết kế**, không phải quy luật bắt buộc của Bash/PowerShell. Có dự án đặt cấu hình quản trị tổ chức trên CLI hoặc cấm người dùng ghi đè một số khóa. Quy tắc nào cũng được nếu **được công bố, thực thi và kiểm thử nhất quán**.

Quan trọng nhất: **chỉ ghi đè khi nguồn cấp trên đã thật sự cung cấp giá trị theo hợp đồng**. Đừng để một giá trị `null` ngẫu nhiên ghi đè cấu hình hợp lệ từ nguồn thấp hơn.

## 4. Hợp đồng cấu hình mẫu cho một công cụ báo cáo

Trước khi triển khai, nên liệt kê từng khóa:

| Khóa | Kiểu và mặc định | Ghi đè | Kiểm tra |
| --- | --- | --- | --- |
| `output_dir` | Đường dẫn, `./reports` | Tệp / `REPORT_DIR` / `--output` | Không được rỗng; tạo/chỉ ghi trong phạm vi cho phép |
| `retries` | Số nguyên, `3` | Tệp / `REPORT_RETRIES` / `--retries` | Trong khoảng `0..10` |
| `verbose` | Boolean, `false` | Tệp / `REPORT_VERBOSE` / `--verbose` / `--quiet` | Chỉ nhận true/false có quy ước |
| `config_file` | Không có mặc định bắt buộc | `--config` | Phải đọc/parse được khi đã chỉ định |

Hai quyết định nên công bố rõ:

1. **Giá trị rỗng:** với `output_dir` và `retries`, khi người dùng truyền rỗng thì **báo lỗi**, không tự chuyển về mặc định.
2. **Tệp cấu hình tùy chọn:** nếu người dùng **không chỉ định** tệp, bỏ qua nguồn này. Nếu **đã chỉ định** mà tệp không tồn tại hoặc lỗi parse, **báo lỗi** thay vì âm thầm chuyển sang nguồn khác.

Sự phân biệt này đặc biệt quan trọng trong CI: lỗi đánh máy đường dẫn cấu hình không nên khiến script chạy với mặc định vào nhầm thư mục.

## 5. Bash: `${parameter-word}` chỉ fallback khi chưa đặt

Trong Bash và POSIX shell, mở rộng:

```sh
result=${VALUE-default}
```

có nghĩa: dùng `default` **nếu `VALUE` chưa được đặt**. Nếu `VALUE` được đặt nhưng rỗng, nó vẫn cho chuỗi rỗng.

Ví dụ Bash:

```bash
unset VALUE
printf '<%s>\n' "${VALUE-default}"

VALUE=''
printf '<%s>\n' "${VALUE-default}"

VALUE='custom'
printf '<%s>\n' "${VALUE-default}"
```

Kết quả:

```text
<default>
<>
<custom>
```

Hình thức này rất hữu ích khi **chuỗi rỗng là một giá trị có chủ đích** và không nên bị thay bằng mặc định.

## 6. Bash: `${parameter:-word}` fallback cả khi rỗng

Thêm dấu `:`:

```sh
result=${VALUE:-default}
```

nghĩa là dùng `default` khi biến **chưa được đặt hoặc đã được đặt nhưng rỗng**.

```bash
unset VALUE
printf '<%s>\n' "${VALUE:-default}"

VALUE=''
printf '<%s>\n' "${VALUE:-default}"

VALUE='custom'
printf '<%s>\n' "${VALUE:-default}"
```

Kết quả:

```text
<default>
<default>
<custom>
```

Bảng ghi nhớ:

| Trạng thái của `VALUE` | `${VALUE-default}` | `${VALUE:-default}` |
| --- | --- | --- |
| Chưa đặt | `default` | `default` |
| Đã đặt, rỗng | `''` | `default` |
| Đã đặt, `custom` | `custom` | `custom` |

**Không mặc định dùng `:-` cho mọi trường hợp.** Nếu CLI hoặc environment có ý nghĩa “đã cung cấp nhưng rỗng là lỗi”, `:-` sẽ **che lỗi** bằng một giá trị mặc định tưởng như hợp lệ.

## 7. Bash: `=` và `:=` là phép gán mặc định có tác dụng phụ

Hai dạng tiếp theo không chỉ lấy giá trị mà còn **gán vào biến** trong bối cảnh thích hợp:

```bash
unset RETRIES
printf '%s\n' "${RETRIES=3}"
printf 'Sau đó RETRIES=%s\n' "$RETRIES"
```

`${RETRIES=3}` gán `3` khi `RETRIES` chưa được đặt. Nếu `RETRIES=''`, nó **không ghi đè**.

```bash
RETRIES=''
printf '%s\n' "${RETRIES:=3}"
printf 'Sau đó RETRIES=%s\n' "$RETRIES"
```

`${RETRIES:=3}` gán khi biến chưa đặt **hoặc rỗng**.

| Biểu thức | Khi chưa đặt | Khi rỗng | Có làm đổi biến? |
| --- | --- | --- | --- |
| `${x-word}` | Trả `word` | Trả chuỗi rỗng | Không |
| `${x:-word}` | Trả `word` | Trả `word` | Không |
| `${x=word}` | Gán `word` | Giữ rỗng | Có, khi chưa đặt |
| `${x:=word}` | Gán `word` | Gán `word` | Có, khi thiếu hoặc rỗng |

Không nên dùng `:=` để âm thầm sửa biến environment toàn cục trong một **hàm thư viện tái sử dụng**. Nên chọn một biến `local` để giữ cấu hình cuối, tránh làm thay đổi ý nghĩa của những lời gọi sau.

Ngoài ra, vế `word` chỉ được mở rộng khi thực sự cần dùng trong các dạng fallback/assignment này. Nếu vế đó có command substitution gọi chương trình, **giá trị mặc định có thể gây tác dụng phụ**, nên tránh đặt một thao tác tốn kém hoặc nguy hiểm trong mặc định mà không có chủ đích.

## 8. Bash: `?` và `:?` báo lỗi khi thiếu cấu hình bắt buộc

Khi một khóa **bắt buộc** phải được cung cấp, không nên dùng mặc định giả.

Trong Bash/POSIX shell:

```sh
: "${API_URL:?Thiếu API_URL hoặc biến rỗng}"
```

Biểu thức `${API_URL:?message}` báo lỗi khi `API_URL` chưa đặt **hoặc rỗng**. Biểu thức `${API_URL?message}` chỉ báo khi **chưa đặt**.

Phân biệt:

| Biểu thức | Chưa đặt | Đã đặt nhưng rỗng |
| --- | --- | --- |
| `${x?message}` | Lỗi | Chấp nhận rỗng |
| `${x:?message}` | Lỗi | Lỗi |

Chúng hữu ích cho **điều kiện tiên quyết không thể tiếp tục**. Tuy nhiên, trong shell không tương tác, lỗi mở rộng có thể làm kết thúc script trước khi logic xử lý của bạn chạy; trong thư viện dùng lại hoặc CLI cần mã lỗi riêng, có thể chủ động kiểm tra bằng `if` rồi in thông báo stderr và `return`/`exit`.

Ví dụ:

```bash
require_input() {
    if [[ -z ${1-} ]]; then
        printf 'ERROR: cần INPUT_FILE\n' >&2
        return 2
    fi
}
```

Hàm trả trạng thái lỗi bằng `return 2`, để **người gọi quyết định** dừng script hay xử lý tiếp. Không cần đưa `exit` vào mọi hàm thư viện.

## 9. `set -u` và giá trị mặc định cho tham số vị trí

Trong Bash, khi bật `set -u` (nounset), tham chiếu trực tiếp tới biến/đối số chưa được đặt có thể báo lỗi:

```bash
set -u

# Lỗi nếu không có đối số 1:
# printf '%s\n' "$1"

printf 'Dự phòng: %s\n' "${1-default}"
```

Đối với một hàm có tham số tùy chọn:

```bash
greet() {
    local name=${1:-Bạn}
    printf 'Xin chào, %s\n' "$name"
}

greet
greet 'Minh Anh'
```

Trong ví dụ, thiếu đối số hoặc truyền `''` đều dùng `Bạn` vì có dấu `:`. Nếu muốn **cho phép người gọi chủ động truyền chuỗi rỗng**, đổi sang `${1-Bạn}`, rồi quyết định cách hiển thị chuỗi rỗng.

`local` là builtin Bash có phạm vi biến trong function; không portable sang mọi POSIX `sh`. Một hàm POSIX portable có thể dùng tham số vị trí và lệnh gán, nhưng phải cân nhắc phạm vi biến vì POSIX shell không bắt buộc có `local`.

## 10. Thiết kế hàm Bash: tham số vào, kết quả ra, tránh trạng thái ẩn

Hàm thư viện nên có **hợp đồng rõ ràng**: cần bao nhiêu tham số, tham số nào tùy chọn, trả gì qua stdout, lỗi gì qua stderr và mã trả về nào biểu thị thất bại.

Ví dụ:

```bash
format_label() {
    if (( $# > 2 )); then
        printf 'ERROR: tối đa hai tham số\n' >&2
        return 2
    fi

    local name=${1:-anonymous}
    local prefix=${2:-USER}

    printf '%s:%s\n' "$prefix" "$name"
}

format_label
format_label 'Minh Anh'
format_label 'Minh Anh' 'ADMIN'
```

Kết quả:

```text
USER:anonymous
USER:Minh Anh
ADMIN:Minh Anh
```

Lựa chọn `:-` ở đây có chủ đích: cả tham số bỏ trống và không được truyền đều dùng mặc định. Nếu chuỗi rỗng có ý nghĩa riêng (ví dụ muốn “không có prefix”), cần `${2-USER}` thay vì `${2:-USER}`.

**Giữ biến cục bộ** giảm việc một lời gọi làm đổi biến của lời gọi khác:

```bash
prefix='GLOBAL'
format_label 'Linh' 'LOCAL'
printf 'Prefix bên ngoài: %s\n' "$prefix"
```

Biến `prefix` trong hàm là `local`, không làm thay đổi biến `prefix` bên ngoài. Tuy nhiên, những thao tác như ghi tệp hoặc gọi chương trình ngoài vẫn có tác dụng phụ thực; `local` chỉ kiểm soát **phạm vi biến shell**, không tự làm hàm thuần túy.

## 11. Đừng để `local` che mã lỗi của phép tính mặc định

Trong Bash, `local` là một builtin có mã thoát riêng. Việc kết hợp khai báo với command substitution có thể khiến bạn **khó bắt mã lỗi của lệnh bên trong**:

```bash
# Không khuyến khích nếu cần bắt lỗi của producer:
# local output=$(producer)
```

Để kiểm soát lỗi, tách bước khai báo và gán:

```bash
read_config_value() {
    local value

    if value=$(some_producer); then
        printf '%s\n' "$value"
    else
        local status=$?
        printf 'ERROR: producer thất bại, mã %s\n' "$status" >&2
        return "$status"
    fi
}
```

`some_producer` là tên minh họa cho chương trình cung cấp dữ liệu, cần thay bằng lệnh thật. Command substitution `$(...)` trong Bash loại bỏ **các LF liên tiếp ở cuối stdout**, nên đây cũng không phải cách bảo toàn mọi byte của tệp.

**Không dùng chuỗi đầu ra** để thay thế việc kiểm tra **trạng thái thực thi**. Hàm thư viện nên thông báo lỗi rõ ràng và cho người gọi quyết định có tiếp tục hay không.

## 12. Thiết kế tham số CLI: `--output DIR` và `--retries N`

Tham số dòng lệnh thường là tầng ghi đè cao nhất vì người dùng có ý định **riêng cho một lần chạy**.

Một mẫu Bash cho các tùy chọn có tên:

```bash
parse_args() {
    local output_dir='./reports'
    local retries='3'

    while (( $# > 0 )); do
        case $1 in
            --output)
                if (( $# < 2 )); then
                    printf 'ERROR: --output cần đường dẫn\n' >&2
                    return 2
                fi
                output_dir=$2
                shift 2
                ;;
            --retries)
                if (( $# < 2 )); then
                    printf 'ERROR: --retries cần số nguyên\n' >&2
                    return 2
                fi
                retries=$2
                shift 2
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    printf 'ERROR: không chấp nhận đối số vị trí\n' >&2
                    return 2
                fi
                ;;
            *)
                printf 'ERROR: tùy chọn lạ: %s\n' "$1" >&2
                return 2
                ;;
        esac
    done

    printf 'output=<%s> retries=<%s>\n' "$output_dir" "$retries"
}

parse_args --output './Báo cáo cuối kỳ' --retries 0
```

Ví dụ này minh họa cách **không tách một đường dẫn có khoảng trắng thành nhiều từ**. Người gọi phải quote đường dẫn; script giữ đúng một đối số khi lấy `$2`.

Trong hàm, `shift 2` loại bỏ tên tùy chọn và giá trị đã tiêu thụ. Mỗi lần lặp phải có nhánh thực sự tiêu thụ đối số, nếu không có thể gây vòng lặp vô hạn.

**Chú ý:** đoạn mẫu chưa kiểm tra khoảng giá trị của `retries`. Việc parse tham số và việc **xác thực giá trị cuối cùng** nên là hai bước riêng.

## 13. Khi nào dùng `getopts` của POSIX?

`getopts` có trong POSIX `sh` để phân tích **tùy chọn ngắn** như `-o DIR` hoặc `-r N`, thay vì tự viết nhiều nhánh `case`:

```sh
#!/bin/sh

output_dir='./reports'
retries='3'

while getopts 'o:r:' opt; do
    case "$opt" in
        o) output_dir=$OPTARG ;;
        r) retries=$OPTARG ;;
        ?) printf 'ERROR: tùy chọn không hợp lệ\n' >&2; exit 2 ;;
    esac
done

shift $((OPTIND - 1))

if [ "$#" -ne 0 ]; then
    printf 'ERROR: không nhận đối số vị trí\n' >&2
    exit 2
fi

printf 'Output=%s, retries=%s\n' "$output_dir" "$retries"
```

Trong `'o:r:'`, dấu hai chấm sau chữ báo tùy chọn **cần một đối số**. `OPTARG` chứa giá trị; `OPTIND` cho biết chỉ số đối số tiếp theo sau khi parse.

Điểm cần nắm:

- `getopts` của POSIX không phải trình phân tích chung cho các tùy chọn dài `--output`/`--retries`.
- Nếu một hàm gọi `getopts` nhiều lần, cần quản lý/khởi tạo lại `OPTIND` theo quy tắc shell đích; không giả định một bộ trạng thái phân tích dùng được vô hạn giữa các lời gọi.
- Cần xác định hợp đồng cho tham số lặp lại: **lần cuối thắng**, lần đầu thắng hay báo lỗi? Ví dụ này chọn **lần cuối thắng**.
- Trước khi dùng kết quả `retries` hoặc `output_dir`, phải kiểm tra kiểu và tính hợp lệ.

Trong CLI nhiều tùy chọn dài và quan hệ phức tạp, thư viện parse chuyên dụng hoặc một ngôn ngữ như Python có `argparse` có thể dễ bảo trì hơn.

## 14. Tệp cấu hình là dữ liệu, không phải mã shell

Một cách thường gặp nhưng rủi ro là nạp tệp cấu hình như script:

```bash
# KHÔNG source tệp không tin cậy như cách parse cấu hình:
# source "./settings.conf"
# . "./settings.conf"
```

`source` và dấu chấm `.` **thực thi nội dung** trong shell hiện tại. Nếu tệp có `rm`, command substitution, thay đổi `PATH` hoặc lệnh khác, những thao tác ấy có thể chạy với quyền của tiến trình script.

Hãy **định nghĩa format rõ ràng**. Ví dụ sau quy ước một dòng `key=value`, không cho phép escape, comment đầu dòng bằng `#`, và giá trị được giữ nguyên sau dấu `=` đầu tiên:

```text
# settings.conf — định dạng giản lược dành riêng cho công cụ này
output_dir=./shared-reports
retries=2
verbose=false
```

Parser Bash:

```bash
load_config() {
    local config_file=$1
    local line key value

    if [[ ! -r $config_file ]]; then
        printf 'ERROR: không đọc được config: %s\n' "$config_file" >&2
        return 2
    fi

    while IFS= read -r line || [[ -n $line ]]; do
        case $line in
            ''|'#'*) continue ;;
            *=*) ;;
            *)
                printf 'ERROR: dòng cấu hình không có dấu =\n' >&2
                return 2
                ;;
        esac

        key=${line%%=*}
        value=${line#*=}
        case $key in
            output_dir) output_dir=$value ;;
            retries) retries=$value ;;
            verbose) verbose=$value ;;
            *)
                printf 'ERROR: khóa cấu hình không hỗ trợ: %s\n' "$key" >&2
                return 2
                ;;
        esac
    done < "$config_file"
}
```

**Phạm vi của ví dụ:** hàm `load_config` cố ý gán vào các biến `output_dir`, `retries`, `verbose` của hàm gọi nếu chúng đã được khai báo `local` trong caller: Bash có **dynamic scoping** cho biến `local`. Nếu gọi độc lập mà không có biến trong phạm vi gọi, phép gán có thể tác động tới biến ngoài ý muốn. Vì vậy, chỉ dùng `load_config` như **helper nội bộ có hợp đồng phạm vi rõ**, không sao chép nó thành API thư viện công cộng mà không thiết kế trả kết quả rõ ràng.

Với tệp cấu hình phức tạp, nên chọn JSON/INI/TOML cùng **parser phù hợp**, thay vì tự viết quy tắc quote/escape thiếu chặt chẽ. Mẫu trên không tự là một parser tổng quát cho các định dạng đó.

## 15. Quyết định khi nào nạp tệp cấu hình

Với thứ tự **mặc định < tệp < environment < CLI**, bạn phải biết **đường dẫn config file** trước khi áp các nguồn phía sau. Có hai chính sách dễ giải thích:

**A. Vị trí cố định:** chẳng hạn chỉ dùng `./report.conf` trong thư mục cấu hình được chỉ định trước. Cần ghi rõ đường dẫn tính theo CWD hay thư mục script, và phải quyết định nếu tệp không có thì bỏ qua hay báo lỗi.

**B. Tùy chọn `--config FILE`:** người dùng chỉ định tệp mỗi lần chạy. Để CLI có thể xuất hiện **bất cứ vị trí nào**, thường cần một lượt parse sơ bộ để tìm `--config`, sau đó nạp tệp, áp environment, rồi parse toàn bộ CLI.

Nếu muốn viết chương trình nhỏ, có thể **quy định `--config FILE` phải nằm đầu lời gọi**, tránh một parser hai lượt. Nhưng giới hạn đó phải được ghi trong `--help`:

```text
report-tool [--config FILE] [--output DIR] [--retries N]
```

Ví dụ này quy định `--config` (nếu có) đứng trước các tùy chọn ghi đè. **Không được âm thầm nạp lại config sau khi đã áp CLI**, vì làm vậy có thể khiến nguồn ưu tiên thấp nhất ghi đè ý định của người dùng.

## 16. Biến môi trường chỉ có hiệu lực khi được kế thừa

Trong Bash:

```bash
REPORT_DIR='./ci-artifacts' bash ./report.sh
```

biến `REPORT_DIR` được cung cấp cho tiến trình `bash` con trong lời gọi đó. Trong khi:

```bash
REPORT_DIR='./ci-artifacts'
```

đặt biến trong shell hiện tại nhưng **chưa chắc export** cho tiến trình con. Để các lệnh con nhận được:

```bash
export REPORT_DIR='./ci-artifacts'
bash ./report.sh
```

Tại thời điểm chạy, environment còn chịu ảnh hưởng bởi `PATH`, user, shell, container và các công cụ CI. **Biến môi trường không phải nguồn cấu hình đáng tin cậy một cách mặc định**: bất cứ ai có quyền điều khiển môi trường gọi có thể ghi đè chúng.

Khi đọc biến:

```bash
if [[ ${REPORT_DIR+x} ]]; then
    output_dir=$REPORT_DIR
fi
```

`${REPORT_DIR+x}` trả chuỗi `x` khi biến đã được đặt (kể cả đặt rỗng), và chuỗi rỗng khi chưa đặt. Đây là cách phân biệt **“đã cung cấp nhưng rỗng”** với **“không cung cấp”** để sau đó báo lỗi đúng.

Nếu dùng `output_dir=${REPORT_DIR:-$output_dir}`, chuỗi rỗng sẽ âm thầm bị thay bằng giá trị cũ. Điều đó chỉ đúng khi chính sách của bạn nói **rỗng nghĩa là bỏ qua**.

## 17. Chỉ xác thực sau khi chốt các nguồn, nhưng không bỏ qua lỗi nguồn

Một quy tắc thường dễ thực hiện là:

1. Parse **từng nguồn** và báo lỗi cú pháp/định dạng không hợp lệ ngay.
2. Áp các nguồn theo **thứ tự ưu tiên**.
3. Kiểm tra **giá trị cuối cùng** về kiểu, khoảng, đường dẫn và những ràng buộc kết hợp.
4. Khi cần, kiểm tra điều kiện tài nguyên/permissions **ngay trước lúc thực hiện thao tác**.

Ví dụ kiểm tra số lần retry trong Bash:

```bash
validate_retries() {
    local retries=${1-}

    if [[ ! $retries =~ ^(0|[1-9][0-9]?)$ ]]; then
        printf 'ERROR: retries phải là số nguyên 0..10\n' >&2
        return 2
    fi
    if (( retries > 10 )); then
        printf 'ERROR: retries phải không lớn hơn 10\n' >&2
        return 2
    fi
}
```

Regex này chấp nhận `0` hoặc các số không có số 0 ở đầu và tối đa hai chữ số; phép so sánh sau giới hạn `0..10`. Nó **từ chối** `''`, `'-1'`, `'3.5'`, `'03'` và `'abc'`.

Trong hợp đồng khác, `03` có thể được phép và cần chuẩn hóa thành `3`. Cách chọn nào cũng phải nhất quán, đặc biệt để tránh bẫy Bash xem một số dạng số bắt đầu bằng `0` theo cơ số 8 trong biểu thức số học.

## 18. Ví dụ Bash hoàn chỉnh: tệp < environment < CLI

Đoạn dưới là **chương trình mô phỏng cấu hình**, chỉ in cấu hình đã chốt mà **không tạo hoặc xóa tệp**. Nó có những quy tắc cụ thể:

- Mặc định: `./reports`, `3` lần thử lại, `verbose=false`.
- Chỉ nạp config khi người gọi đặt `--config FILE` **ở đầu**.
- Tệp config dùng định dạng giản lược `key=value` ở mục 14.
- Biến môi trường `REPORT_DIR`, `REPORT_RETRIES`, `REPORT_VERBOSE` ghi đè tệp nếu **đã được đặt**, kể cả đặt rỗng.
- `--output`, `--retries`, `--verbose`, `--quiet` ở CLI được xử lý sau cùng; nếu lặp tùy chọn, **lần cuối thắng**.
- Giá trị cuối không hợp lệ gây lỗi, không quay lại mặc định.

Tạo file `report-config.bash`:

```bash
#!/usr/bin/env bash
set -u

usage() {
    printf '%s\n' \
      'Usage: report-config.bash [--config FILE] [OPTIONS]' \
      'OPTIONS: --output DIR --retries N --verbose --quiet --help' \
      'Lưu ý: --config FILE (nếu có) phải đứng đầu.'
}

error() {
    printf 'ERROR: %s\n' "$1" >&2
    return 2
}

main() {
    local output_dir='./reports'
    local retries='3'
    local verbose='false'
    local config_file=''
    local config_provided='false'
    local line key value

    # Bước 1: tìm tệp cấu hình tại vị trí đã quy ước.
    if [[ ${1-} == --config ]]; then
        (( $# >= 2 )) || { error '--config cần FILE'; return 2; }
        config_file=$2
        config_provided='true'
        shift 2
    fi

    # Bước 2: áp dụng tệp; tuyệt đối không source tệp.
    if [[ $config_provided == true ]]; then
        [[ -n $config_file && -f $config_file && -r $config_file ]] ||
            { error 'config thiếu hoặc không đọc được'; return 2; }

        while IFS= read -r line || [[ -n $line ]]; do
            case $line in
                ''|'#'*) continue ;;
                *=*) ;;
                *) error 'dòng config thiếu dấu ='; return 2 ;;
            esac

            key=${line%%=*}
            value=${line#*=}
            case $key in
                output_dir) output_dir=$value ;;
                retries) retries=$value ;;
                verbose) verbose=$value ;;
                *) error "khóa config lạ: $key"; return 2 ;;
            esac
        done < "$config_file"
    fi

    # Bước 3: environment — đã đặt nhưng rỗng vẫn là ghi đè.
    if [[ ${REPORT_DIR+x} ]]; then
        output_dir=$REPORT_DIR
    fi
    if [[ ${REPORT_RETRIES+x} ]]; then
        retries=$REPORT_RETRIES
    fi
    if [[ ${REPORT_VERBOSE+x} ]]; then
        verbose=$REPORT_VERBOSE
    fi

    # Bước 4: tham số CLI — mức ưu tiên cao nhất.
    while (( $# > 0 )); do
        case $1 in
            --output)
                (( $# >= 2 )) ||
                    { error '--output cần DIR'; return 2; }
                output_dir=$2
                shift 2
                ;;
            --retries)
                (( $# >= 2 )) ||
                    { error '--retries cần N'; return 2; }
                retries=$2
                shift 2
                ;;
            --verbose) verbose='true'; shift ;;
            --quiet) verbose='false'; shift ;;
            --help) usage; return 0 ;;
            --config)
                error '--config phải đứng ở đầu'
                return 2
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    error 'không nhận đối số vị trí'
                    return 2
                fi
                ;;
            *)
                error "tùy chọn không hỗ trợ: $1"
                return 2
                ;;
        esac
    done

    # Bước 5: xác thực giá trị cuối sau mọi ghi đè.
    [[ -n $output_dir ]] ||
        { error 'output_dir không được rỗng'; return 2; }

    [[ $retries =~ ^(0|[1-9][0-9]?)$ ]] ||
        { error 'retries phải là số nguyên 0..10'; return 2; }
    (( retries <= 10 )) ||
        { error 'retries vượt quá 10'; return 2; }

    case $verbose in
        true|false) ;;
        *) error 'verbose phải là true hoặc false'; return 2 ;;
    esac

    # Chỉ in thử cấu hình; không tiến hành ghi tệp.
    printf 'output_dir=<%s>\n' "$output_dir"
    printf 'retries=<%s>\n' "$retries"
    printf 'verbose=<%s>\n' "$verbose"
}

main "$@"
```

Ví dụ chạy:

```bash
bash ./report-config.bash
REPORT_DIR='./ci-results' bash ./report-config.bash --retries 0
bash ./report-config.bash --output './Báo cáo quý' --verbose
```

Trong lần chạy thứ nhất, công cụ in ba mặc định. Lần thứ hai dùng thư mục môi trường và cho phép `0` retry. Lần thứ ba nhận tên thư mục có khoảng trắng như **một đối số**.

Để thử nguồn tệp, tạo `report.conf` có ba dòng `output_dir=./shared`, `retries=2`, `verbose=false` như mục 14, rồi chạy:

```bash
REPORT_DIR='./from-env' \
    bash ./report-config.bash --config './report.conf' \
    --output './from-cli' --retries 0
```

Kết quả về thứ tự:

```text
output_dir=<./from-cli>
retries=<0>
verbose=<false>
```

**Giới hạn của ví dụ:** cú pháp `key=value` là định dạng cấu hình nhỏ tự định nghĩa, không xử lý dấu cách quanh tên khóa, escape hoặc comment cuối dòng; giá trị đường dẫn có newline cũng không thích hợp để xuất bằng định dạng dòng `<...>` này. Trong sản phẩm thật, hãy định nghĩa format/schema chính thức và kiểm soát quyền truy cập tệp cấu hình. Việc kiểm tra `-f`/`-r` trước lúc đọc không thay thế việc bắt lỗi I/O thực tế khi tệp thay đổi.

## 19. PowerShell: tham số có mặc định trong `param(...)`

PowerShell có cú pháp khai báo tham số có tên và kiểu dữ liệu trực tiếp:

```powershell
param(
    [string]$OutputDir = './reports',
    [ValidateRange(0, 10)]
    [int]$Retries = 3,
    [switch]$VerboseOutput
)

Write-Output "OutputDir: $OutputDir"
Write-Output "Retries: $Retries"
Write-Output "VerboseOutput: $VerboseOutput"
```

Tạo tệp `report.ps1` rồi gọi trong PowerShell:

```powershell
.\report.ps1
.\report.ps1 -OutputDir '.\Báo cáo cuối kỳ' -Retries 0
.\report.ps1 -VerboseOutput
```

`[ValidateRange(0, 10)]` giúp giới hạn tham số số nguyên khi binder xử lý nó. `[switch]` biểu diễn tùy chọn bật/tắt; giá trị mặc định của switch chưa được cung cấp thường là false, và người gọi có thể truyền `-VerboseOutput:$false` để **tắt một cách tường minh**.

**Lưu ý:** đoạn ví dụ dùng `VerboseOutput`, không dùng tham số common `-Verbose` của PowerShell. Khi xây dựng advanced function với `[CmdletBinding()]`, các common parameters như `-Verbose` có quy tắc và tên riêng; nên phân biệt chúng với tùy chọn ứng dụng tự định nghĩa.

## 20. PowerShell: `$PSBoundParameters` nhận ra ghi đè tường minh

Một giá trị của tham số **bằng mặc định** không chứng minh người gọi không truyền nó. Ví dụ người gọi có thể chủ đích viết `-Retries 3` dù mặc định cũng là `3`.

Trong function PowerShell:

```powershell
function Show-RetryPolicy {
    param([int]$Retries = 3)

    if ($PSBoundParameters.ContainsKey('Retries')) {
        Write-Output "Người gọi đã cung cấp: $Retries"
    }
    else {
        Write-Output "Đang dùng mặc định: $Retries"
    }
}

Show-RetryPolicy
Show-RetryPolicy -Retries 3
Show-RetryPolicy -Retries 0
```

`$PSBoundParameters` là từ điển các tham số đã bind tường minh trong ngữ cảnh function/script, không phải danh sách mọi tham số cùng giá trị mặc định. Nó giúp bảo toàn **ý định ghi đè**, bao gồm trường hợp người gọi truyền `0` hoặc `$false`.

Đặc biệt, khi cần phân biệt **không truyền** với **truyền `$null` hoặc chuỗi rỗng**, không được chỉ kiểm tra `if ($OutputDir)`. Với tham số kiểu `[string]`, binding và chuyển đổi kiểu có thể can thiệp giá trị; tốt hơn dùng `ContainsKey` rồi áp ràng buộc rõ ràng, ví dụ `[ValidateNotNullOrEmpty()]` khi thích hợp.

## 21. PowerShell: ghép JSON, environment và CLI theo thứ tự

Thay vì tự `source` một file PowerShell chứa mã tùy ý, có thể đặt cấu hình trong **JSON**:

```json
{
  "outputDir": "./from-config",
  "retries": 2,
  "verbose": false
}
```

Một function PowerShell có thể thực hiện các bước sau, **không tự tạo tệp cấu hình**:

```powershell
function Resolve-ReportOptions {
    param(
        [string]$ConfigPath,
        [string]$OutputDir,
        [Nullable[int]]$Retries,
        [Nullable[bool]]$VerboseOutput
    )

    $resolved = [ordered]@{
        OutputDir = './reports'
        Retries = 3
        VerboseOutput = $false
    }

    if ($PSBoundParameters.ContainsKey('ConfigPath')) {
        if (-not (Test-Path -LiteralPath $ConfigPath -PathType Leaf)) {
            throw "Không tìm thấy config: $ConfigPath"
        }
        $config = Get-Content -LiteralPath $ConfigPath -Raw |
            ConvertFrom-Json -ErrorAction Stop

        if ($null -ne $config.outputDir) {
            $resolved.OutputDir = $config.outputDir
        }
        if ($null -ne $config.retries) {
            $resolved.Retries = $config.retries
        }
        if ($null -ne $config.verbose) {
            $resolved.VerboseOutput = $config.verbose
        }
    }

    if (Test-Path Env:REPORT_DIR) {
        $resolved.OutputDir = $env:REPORT_DIR
    }
    if (Test-Path Env:REPORT_RETRIES) {
        $resolved.Retries = $env:REPORT_RETRIES
    }
    if (Test-Path Env:REPORT_VERBOSE) {
        $resolved.VerboseOutput = $env:REPORT_VERBOSE
    }

    if ($PSBoundParameters.ContainsKey('OutputDir')) {
        $resolved.OutputDir = $OutputDir
    }
    if ($PSBoundParameters.ContainsKey('Retries')) {
        $resolved.Retries = $Retries
    }
    if ($PSBoundParameters.ContainsKey('VerboseOutput')) {
        $resolved.VerboseOutput = $VerboseOutput
    }

    [pscustomobject]$resolved
}
```

**Đây là ví dụ về thứ tự nguồn**, chưa phải bộ xác thực hoàn chỉnh. Cần ép và xác thực kiểu cuối cùng: environment là **chuỗi**, JSON có thể chứa chuỗi, số, Boolean, `null` hoặc mảng; không dùng `[bool]'false'` để chuyển văn bản cấu hình thành false vì chuỗi không rỗng có thể cho true. Hãy parse rõ `'true'`/`'false'` và từ chối giá trị khác.

Nếu cần chính sách “JSON ghi `null` có nghĩa là xóa cấu hình”, đừng dùng kiểm tra `$null -ne ...` ở trên; phải phân biệt **thuộc tính không tồn tại** với **thuộc tính tồn tại và có giá trị null**, rồi định nghĩa rõ ý nghĩa. Với cấu hình bắt buộc, lỗi đọc/parse JSON phải được báo, không lặng lẽ bỏ qua.

## 22. PowerShell: xác thực giá trị cuối thay vì dựa vào truthy/falsy

Trong PowerShell, dữ liệu từ environment hoặc JSON có thể khác kiểu với tham số được bind trực tiếp. Không nên dùng `if ($env:REPORT_RETRIES)` để quyết định có cấu hình hay không; cần tách bước **phát hiện nguồn cung cấp** và bước **parse giá trị cuối**.

Ví dụ function xác thực:

```powershell
function Assert-ReportOptions {
    param([Parameter(Mandatory)]$Options)

    if ([string]::IsNullOrWhiteSpace([string]$Options.OutputDir)) {
        throw 'OutputDir không được rỗng'
    }

    $parsedRetries = 0
    $retriesText = [string]$Options.Retries
    if (-not [int]::TryParse($retriesText, [ref]$parsedRetries)) {
        throw 'Retries phải là số nguyên'
    }
    if ($parsedRetries -lt 0 -or $parsedRetries -gt 10) {
        throw 'Retries phải thuộc khoảng 0..10'
    }

    $verboseText = [string]$Options.VerboseOutput
    if ($verboseText -notin @('True', 'False')) {
        throw 'VerboseOutput phải là true hoặc false'
    }

    [pscustomobject]@{
        OutputDir = [string]$Options.OutputDir
        Retries = $parsedRetries
        VerboseOutput = [bool]::Parse($verboseText)
    }
}
```

Chạy sau khi đã định nghĩa `Resolve-ReportOptions` ở mục 21:

```powershell
$rawOptions = Resolve-ReportOptions -Retries 0
$options = Assert-ReportOptions -Options $rawOptions
$options
```

`-Retries 0` được giữ vì đây là một ghi đè **hợp lệ**. Hàm trả ra đối tượng có kiểu dữ liệu rõ, không chuyển trực tiếp chuỗi `'false'` thành Boolean bằng truthiness.

`[string]::IsNullOrWhiteSpace` từ chối cả chuỗi chỉ có dấu cách — chính sách phù hợp với đường dẫn đầu ra trong bài. Đường dẫn có khoảng trắng **bên trong** như `C:\Báo cáo cuối kỳ` vẫn có thể hợp lệ.

## 23. PowerShell: biến môi trường rỗng và switch CLI

Trong PowerShell:

```powershell
$env:REPORT_RETRIES = '0'
$env:REPORT_VERBOSE = 'false'
```

Environment truyền các giá trị như **chuỗi**. Không dùng `[bool]$env:REPORT_VERBOSE`: chuỗi `'false'` không rỗng có thể cho kết quả true theo quy tắc truthiness của PowerShell.

`Test-Path Env:REPORT_RETRIES` thường được dùng để xem biến có tồn tại. Tuy nhiên, việc biểu diễn **environment rỗng** thay đổi giữa Windows PowerShell 5.1 và các phiên bản PowerShell 7+ trên một số nền tảng. Nếu cần phân biệt chắc chắn **unset** và **empty**, phải xác minh môi trường đích và chọn giao diện cấu hình tường minh thay vì suy đoán.

Với `[switch]`, có thể phân biệt bỏ qua, bật và tắt tường minh:

```powershell
function Show-VerboseChoice {
    param([switch]$VerboseOutput)

    if ($PSBoundParameters.ContainsKey('VerboseOutput')) {
        Write-Output "Đã cung cấp: $($VerboseOutput.IsPresent)"
    }
    else {
        Write-Output 'Không cung cấp switch'
    }
}

Show-VerboseChoice
Show-VerboseChoice -VerboseOutput
Show-VerboseChoice -VerboseOutput:$false
```

`if ($VerboseOutput)` chỉ kiểm tra trạng thái bật/tắt, còn `ContainsKey` giúp biết người gọi có **cố ý cung cấp** tham số hay không — hữu ích khi áp precedence với một cấu hình trước đó.

## 24. Python `argparse`: giữ ý định khi người gọi truyền `0`

Python `argparse` giúp parse tham số dài và xuất trợ giúp. Khi cần biết **người dùng có truyền tùy chọn hay không**, có thể dùng `default=None`:

```python
import argparse
import os

parser = argparse.ArgumentParser()
parser.add_argument("--output", default=None)
parser.add_argument("--retries", type=int, default=None)
args = parser.parse_args()

defaults = {"output": "./reports", "retries": 3}
config = {"output": "./shared", "retries": 2}  # Đã parse sẵn

resolved = defaults.copy()
resolved.update(config)

if "REPORT_DIR" in os.environ:
    resolved["output"] = os.environ["REPORT_DIR"]

if "REPORT_RETRIES" in os.environ:
    # Giữ giá trị thô; CLI có thể ghi đè nguồn này.
    resolved["retries"] = os.environ["REPORT_RETRIES"]

if args.output is not None:
    resolved["output"] = args.output

if args.retries is not None:
    resolved["retries"] = args.retries

if not isinstance(resolved["output"], str) or not resolved["output"].strip():
    parser.error("output không được rỗng")

try:
    if isinstance(resolved["retries"], bool):
        raise ValueError("boolean không phải số lần retry")
    resolved["retries"] = int(resolved["retries"])
except (TypeError, ValueError):
    parser.error("retries phải là số nguyên")

if not 0 <= resolved["retries"] <= 10:
    parser.error("retries phải thuộc 0..10")

print(resolved)
```

Đoạn này minh họa precedence giống Bash/PowerShell. `config` chỉ là dictionary **đã parse sẵn**, không phải quy trình nạp tệp thật; ứng dụng cần xác thực nguồn config riêng. Việc chuyển `retries` thành số được thực hiện **sau khi áp CLI**, vì vậy environment sai định dạng có thể được CLI hợp lệ thay thế, nhất quán với chính sách xác thực giá trị cuối ở ví dụ Bash. Nếu ứng dụng yêu cầu mọi nguồn hiện diện đều hợp lệ, hãy kiểm tra từng nguồn ngay khi nạp và công bố quy tắc khác đó. Ví dụ Python này chấp nhận chuỗi số `'03'` như số `3`, còn ví dụ Bash trước từ chối số 0 đứng đầu; đó là **khác biệt chính sách parse cần được chuẩn hóa nếu hai công cụ dùng chung hợp đồng**.

Sai lầm thường gặp là viết `if args.retries:`, khiến giá trị `0` bị bỏ qua dù hợp lệ. `is not None` cho biết tham số đã được cung cấp khi giao diện không dùng `None` như một giá trị hợp lệ. Nếu `None` cũng là một giá trị ghi đè, cần một **sentinel riêng** hoặc kiểm tra sự có mặt của option.

## 25. Đường dẫn mặc định tính theo CWD hay vị trí script?

`./reports` là đường dẫn **tương đối**, thường được hiểu từ **current working directory (CWD)** của tiến trình. Nó không tự có nghĩa “thư mục reports nằm cạnh file script”.

Ví dụ:

```bash
cd /tmp
bash /opt/tools/report.sh --output ./reports
```

Nếu script không đổi CWD, `./reports` trong lần gọi này trỏ vào `/tmp/reports`, không tự là `/opt/tools/reports`.

Khi thiết kế giao diện, chọn một quy tắc:

1. Đường dẫn người dùng truyền được hiểu **tương đối với CWD của người gọi**.
2. Tài nguyên nội bộ của script được tính từ **thư mục chứa script**.
3. Dữ liệu ứng dụng dùng một vị trí được cấu hình riêng theo hệ điều hành.

Trong Bash, một cách thường gặp để tìm thư mục script:

```bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
printf 'Script dir: %s\n' "$script_dir"
```

Ví dụ này dùng `BASH_SOURCE` riêng của Bash, và có giới hạn với symlink/source. Trong PowerShell script file, `$PSScriptRoot` thường trỏ đến thư mục tệp; trong Python có thể dùng `pathlib.Path(__file__)` khi `__file__` có mặt.

Không giải thích đường dẫn bằng `eval` hoặc cách ghép câu lệnh chuỗi. Nếu đầu vào có khoảng trắng, wildcard, dấu `-` ở đầu hoặc symlink, cần giữ nguyên ranh giới đối số và kiểm tra hợp đồng đường dẫn của từng công cụ.

## 26. Giá trị mặc định động: tính khi nào và ở múi giờ nào?

Mặc định đôi khi phụ thuộc thời gian, CWD, tên user hoặc đầu ra một chương trình:

```bash
generate_name() {
    local prefix=${1:-report}
    local day
    day=$(date +%Y%m%d) || return 1
    printf '%s-%s\n' "$prefix" "$day"
}
```

Hàm này tính ngày **mỗi lần gọi**. Nếu nhiều bước của một workflow phải dùng cùng ngày, hãy chốt giá trị **một lần** và truyền như tham số:

```bash
generate_name_fixed() {
    local prefix=${1:-report}
    local day=${2:?Thiếu ngày chạy}
    printf '%s-%s\n' "$prefix" "$day"
}

run_day=$(date -u +%Y%m%d) || exit 1
generate_name_fixed report "$run_day"
```

`date -u` sử dụng UTC theo tùy chọn thường gặp trên Unix. Trong ứng dụng thật, hãy xác định rõ múi giờ và việc chốt thời gian. Nếu CI qua mốc nửa đêm hoặc nhiều máy có giờ địa phương khác nhau, một mặc định động có thể làm dữ liệu rơi vào nhiều thư mục khác nhau.

Một giá trị mặc định có command substitution còn có thể chạy **mã có tác dụng phụ**. Tránh các biểu thức fallback gây xóa, gửi dữ liệu hoặc gọi mạng nếu không có chủ đích; tốt hơn tính mặc định riêng và bắt lỗi.

## 27. Mặc định và precedence là một phần của API phiên bản

Khi hàm/thư viện đã được dùng bởi script khác, thay đổi mặc định hoặc thứ tự ghi đè có thể làm thay đổi hành vi **dù lời gọi không sửa**:

| Thay đổi | Rủi ro |
| --- | --- |
| `retries` mặc định `3` thành `10` | Tăng số yêu cầu và thời gian chạy |
| `output_dir` đổi từ `./reports` thành thư mục dùng chung | Có thể ghi vào vị trí không mong muốn |
| Environment thắng CLI thay vì CLI thắng environment | Ghi đè tường minh bị bỏ qua |
| Chuỗi rỗng từ “lỗi” thành “fallback” | Che lỗi cấu hình của CI |
| Đổi khóa `output_dir` thành `destination` | Cấu hình cũ không còn tác dụng |

Hãy công bố mặc định và precedence trong `--help` và tài liệu giao diện, kiểm thử trường hợp **không truyền gì**, có chính sách đổi tên khóa hoặc deprecation, và cân nhắc `schema_version` nếu cấu hình có nhiều trường.

Một **default** là thành phần của hợp đồng API, không chỉ là chi tiết implementation. Đặc biệt, **không âm thầm bỏ qua khóa cấu hình lạ** nếu người dùng có thể hiểu nhầm rằng cấu hình ấy đã được áp dụng.

## 28. Ghi đè CLI và đường dẫn có ký tự đặc biệt

Giá trị cấu hình được chọn cuối cùng vẫn phải truyền cho chương trình ngoài theo đúng **ranh giới đối số**, nhất là tên tệp/thư mục chứa khoảng trắng.

Trong Bash:

```bash
destination='./Báo cáo cuối kỳ'
args=(--output "$destination" --retries 0)

# Tên chương trình minh họa, cần tồn tại trong môi trường thật:
report-tool "${args[@]}"
```

Mảng `args` giữ `./Báo cáo cuối kỳ` thành **một đối số**, còn số `0` được truyền dưới dạng chuỗi `'0'` như CLI thông thường.

Không nên làm:

```bash
# RỦI RO: ghép chương trình và đối số thành chuỗi để reparse
# command_text="report-tool --output $destination"
# eval "$command_text"
```

Khi tệp có tên bắt đầu bằng dấu `-`, một số CLI cần dấu `--` để ngừng phân tích option:

```bash
file='./-draft.txt'
grep -F -- 'ERROR' "$file"
```

`--` là quy ước của nhiều tiện ích GNU/BSD, **không được bảo đảm cho mọi chương trình**. Hãy kiểm tra giao diện lệnh được gọi, đừng nghĩ rằng mọi CLI đều chấp nhận cùng một cách kết thúc tùy chọn.

PowerShell cũng nên giữ đối số có cấu trúc và dùng toán tử gọi:

```powershell
$program = 'report-tool'
$arguments = @('--output', '.\Báo cáo cuối kỳ', '--retries', '0')
& $program @arguments
```

Việc truyền đối số đến **native executable** của PowerShell có những khác biệt giữa phiên bản Windows PowerShell 5.1 và PowerShell 7+. Với các đối số phức tạp chứa nháy kép, chuỗi rỗng hoặc ký tự điều khiển, cần thử bằng một chương trình nhận và in `argv` thật sự.

## 29. Bảo mật cấu hình: không xem file, environment hay CLI là bí mật tuyệt đối

Một chính sách precedence tốt **không thay thế** việc kiểm soát nguồn và quyền hạn:

- **File config:** tránh `source` hoặc `eval` tệp nhận từ nguồn ngoài; tệp chứa bí mật phải có quyền truy cập tối thiểu và vị trí lưu trữ phù hợp.
- **Biến môi trường:** thường dễ dùng trong CI, nhưng có thể bị tiến trình cùng user, hệ thống chẩn đoán, dump hoặc công cụ quan sát tiết lộ tùy nền tảng; không tự là vault bí mật.
- **CLI arguments:** có thể xuất hiện trong lịch sử shell, log chạy và danh sách tiến trình trên một số hệ; đừng đưa mật khẩu trực tiếp bằng `--password=...` nếu ứng dụng có kênh an toàn hơn.
- **Thông báo lỗi:** không in nguyên tệp config, token hoặc mật khẩu khi báo sai định dạng.
- **Đường dẫn đầu ra:** không tự tạo/xóa ở vị trí ngoài phạm vi được phép chỉ vì biến môi trường hoặc CLI chỉ tới đó.
- **Interpreter và `PATH`:** người gọi có thể làm script chọn một executable trùng tên nhưng không đáng tin cậy nếu `PATH` bị thao túng.

Mặc định cho thao tác nguy hiểm nên theo nguyên tắc **ít tác động**:

```text
dry_run = true     # Ví dụ thiết kế, không phải cú pháp config chung
overwrite = false
delete_existing = false
```

Không nên cho phép một cờ hiển thị `--verbose` vô tình kích hoạt thao tác ghi/xóa, hoặc để `--output ''` quy đổi thành CWD rồi ghi dữ liệu lên thư mục làm việc mà không được kiểm soát.

Trong môi trường quản lý tập trung, một số chính sách như **danh sách đường dẫn được phép**, giới hạn retry hoặc chỉ định máy chủ đích có thể cần **không cho CLI ghi đè**. Khi đó hãy tách **chính sách bắt buộc** khỏi **cấu hình lựa chọn của người dùng**, thay vì chỉ đảo thứ tự nguồn.

## 30. Thông báo lỗi, stdout và mã thoát khi cấu hình sai

Một công cụ có dữ liệu đầu ra máy đọc được nên giữ **stdout sạch**; chẩn đoán cấu hình sai nên đi qua stderr và trạng thái lỗi.

Mẫu Bash:

```bash
validate_output_dir() {
    local directory=${1-}

    if [[ -z $directory ]]; then
        printf 'ERROR: --output không được rỗng\n' >&2
        return 2
    fi

    # Chỉ xác thực; không tự tạo hay xóa thư mục.
    return 0
}

if validate_output_dir './results'; then
    printf '%s\n' '{"ok":true}'
else
    status=$?
    printf 'Không thể tiếp tục, mã %s\n' "$status" >&2
    exit "$status"
fi
```

Theo quy ước do ứng dụng quyết định, có thể dùng:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `0` | Cấu hình hợp lệ, công việc thành công |
| `2` | Cú pháp CLI/config không hợp lệ |
| `1` | Lỗi thao tác hoặc điều kiện vận hành khác |

Đây là **quy ước minh họa**, không phải mọi CLI đều dùng đúng các mã trên. Khi gọi chương trình khác, phải tuân theo tài liệu exit status của chính nó.

Nếu có pipeline:

```bash
set -o pipefail
producer | consumer
```

`pipefail` giúp phát hiện một số lỗi nguồn của pipeline theo quy tắc Bash, nhưng không đảm bảo mọi đoạn mã đã xác thực đúng config. Kiểm tra lỗi **tại bước parse**, **sau ghi đè**, **khi mở tài nguyên** và **sau thao tác**, không chỉ nhìn stdout.

Trong PowerShell, `throw` hoặc lỗi có cơ chế riêng của PowerShell; khi gọi native executable cần kiểm tra `$LASTEXITCODE`, còn cmdlet có error records và `$?`. Script nên chuyển lỗi theo hợp đồng của runner/CI thay vì bỏ qua vì terminal vẫn in được thông báo.

## 31. Ma trận kiểm thử precedence và giá trị biên

Giả sử:

- Mặc định `output_dir=./reports`, `retries=3`.
- Config `output_dir=./shared`, `retries=2`.
- Env `REPORT_DIR=./ci`, `REPORT_RETRIES=1`.
- CLI `--output ./run --retries 0`.

Hãy kiểm tra từng tình huống:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Không có config/env/CLI | `./reports`, `3` |
| Chỉ có config | `./shared`, `2` |
| Config + env | `./ci`, `1` |
| Config + env + CLI | `./run`, `0` |
| Env `REPORT_RETRIES=0` | `0`, **không** fallback về `3` |
| Env `REPORT_DIR=''`, không CLI sửa | **Lỗi** vì thư mục rỗng |
| Env `REPORT_DIR=''`, CLI truyền thư mục hợp lệ | Dùng CLI nếu chính sách xác thực sau ghi đè |
| CLI `--retries abc` | **Lỗi**, không tự dùng `3` |
| CLI `--retries -1` hoặc `11` | **Lỗi ngoài khoảng** |
| CLI lặp `--retries 2 --retries 0` | `0` theo chính sách “lần cuối thắng” |
| Tệp config bị chỉ định nhưng không tồn tại | **Lỗi**, không bỏ qua |
| Config có khóa không hỗ trợ | **Lỗi parse**, tránh typo bị che |
| Tên thư mục có khoảng trắng | Được giữ là **một giá trị** |
| Runtime Bash 3/POSIX `sh` chạy script có `[[` | Không bảo đảm tương thích; yêu cầu Bash đúng phiên bản |

**Mẹo thử nghiệm:** không chỉ kiểm tra một lệnh in kết quả đúng, mà phải kiểm tra **stdout, stderr và exit status**. Với cấu hình rỗng, cần khẳng định script **không ghi vào thư mục mặc định** nếu chính sách nói đó là lỗi.

Khi nhiều nguồn cùng tồn tại, hãy thay đổi **từng nguồn một** và kiểm tra nguồn thắng, thay vì thử duy nhất một kịch bản lý tưởng.

## 32. Case study: một hàm sao lưu cho terminal và CI

**Yêu cầu:** một công cụ sao lưu dùng mặc định an toàn, nhưng CI cần ghi đè nơi đặt bản sao và số lần thử lại.

Giao diện đề xuất:

```text
backup-tool [--config FILE] [--destination DIR] [--retries N] [--dry-run]
```

Định nghĩa hợp đồng:

- `destination` mặc định vào thư mục ứng dụng đã xác định; đường dẫn tương đối được hiểu từ CWD hoặc vị trí quy ước, công bố rõ.
- `retries` mặc định `2`; có thể ghi đè `0..5`.
- `dry-run` mặc định `true` trong giai đoạn thử nghiệm, chỉ thay thành thực thi thật bằng lựa chọn tường minh được kiểm soát.
- Config file tùy chọn; environment `BACKUP_DIR` và `BACKUP_RETRIES` dùng để cấu hình trong CI.
- CLI là nguồn cuối và cao nhất cho các khóa **được phép ghi đè**.

Quy trình của một lần chạy:

```mermaid
flowchart TD
    A["Nhận argv, env và config"] --> B["Giải quyết precedence"]
    B --> C["Kiểm tra đường dẫn và khoảng retries"]
    C --> D{"Dry-run?"}
    D -->|Có| E["In kế hoạch không ghi/xóa"]
    D -->|Không| F["Thực hiện với quyền tối thiểu"]
    F --> G["Kiểm tra mã thoát, báo kết quả"]
    E --> G
```

Các trường hợp cần thử trước khi cho phép ghi thật:

1. Không truyền gì: script chỉ in kế hoạch theo mặc định an toàn.
2. CI đặt `BACKUP_DIR` có khoảng trắng: không bị chia thành nhiều đối số.
3. Người vận hành truyền `--retries 0`: giữ đúng 0, không biến thành mặc định.
4. CLI chỉ định thư mục rỗng hoặc nằm ngoài vùng cho phép: **báo lỗi trước khi ghi**.
5. Tệp config sai cú pháp: báo lỗi, không lặng lẽ dùng các giá trị khác.
6. Chạy bằng interpreter không hỗ trợ cú pháp: báo yêu cầu môi trường, không thay đổi tệp đích.

Mẫu này cho thấy **mặc định, precedence, validation và an toàn thao tác** là các tầng khác nhau. Đúng thứ tự ghi đè chưa đủ để một lệnh sao lưu trở nên an toàn.

## 33. Quy trình kiểm tra khi cấu hình ghi đè “không có tác dụng”

Khi người dùng truyền một giá trị nhưng công cụ vẫn dùng mặc định hoặc giá trị khác, hãy chẩn đoán theo thứ tự:

1. **Xác minh interpreter và phiên bản.** Script đang chạy bằng Bash, POSIX `sh`, PowerShell 5.1 hay `pwsh` 7+? Những cú pháp như `[[ ... ]]`, `local` hoặc `$PSBoundParameters` có được hỗ trợ đúng không?
2. **Kiểm tra đúng tên khóa.** CLI nhận `--output` hay `--output-dir`? File dùng `output_dir` hay `outputDir`? Environment tên `REPORT_DIR` có viết đúng không?
3. **Kiểm tra nguồn có thật sự được cung cấp.** Biến environment có được `export` sang tiến trình con không? PowerShell tham số đã nằm trong `$PSBoundParameters` chưa?
4. **Phân biệt unset và empty.** Bash dùng `${x-word}` khác `${x:-word}`; PowerShell cần phân biệt not-bound với `$null` và chuỗi rỗng.
5. **Xác minh thứ tự apply.** Có đoạn mã nào **nạp config lại sau CLI** hoặc lấy lại mặc định sau khi đã ghi đè không?
6. **Kiểm tra tính hợp lệ cuối.** `0` có được chấp nhận cho retry? `'false'` có bị ép thành Boolean true? Đường dẫn có được quote đúng?
7. **Xác định đường dẫn tương đối.** Người chạy CI/IDE có cùng CWD với terminal phát triển không? Có chứa dấu cách hoặc symlink không?
8. **Xem bước gọi chương trình ngoài.** Có truyền mảng đối số `"${args[@]}"` trong Bash hoặc splatting PowerShell đúng không? Tên tệp bắt đầu `-` có bị hiểu là cờ không?
9. **Kiểm tra luồng và mã thoát.** Lỗi parse có được ghi vào stderr và trả mã khác 0? Pipeline có che thất bại ở bước trước không?
10. **Quan sát mà không lộ bí mật.** Có thể in **tên nguồn thắng** và những giá trị không nhạy cảm, nhưng không in token, mật khẩu hoặc nguyên file config.

Trong công cụ thật, một chế độ chẩn đoán có thể hiển thị:

```text
output_dir: <./from-cli> (source: cli)
retries:    <0>          (source: cli)
verbose:    <false>      (source: default)
```

Đây chỉ là **mẫu báo cáo cho người đọc**; trong một API máy đọc được, nên xuất đối tượng JSON có tên trường rõ ràng và không để log trộn vào dữ liệu.

## 34. Bài tập thực hành

**Bài 1 — Precedence.** Cho mặc định `retries=3`, tệp `2`, environment `1` và CLI `0`. Giá trị cuối là gì nếu thứ tự là default < file < env < CLI?

**Bài 2 — Unset và empty.** Trong Bash, `unset X` rồi so sánh `${X-default}` với `${X:-default}`. Lặp lại khi `X=''` và khi `X='value'`.

**Bài 3 — Có gán hay không?** Giải thích sự khác nhau giữa `${RETRIES=3}` và `${RETRIES:=3}` khi biến được đặt nhưng rỗng. Kiểm tra giá trị biến sau mở rộng.

**Bài 4 — Bắt buộc và tùy chọn.** Thiết kế một tham số `API_URL` bắt buộc và `TIMEOUT` tùy chọn. Khi nào dùng `${API_URL:?message}`, khi nào nên trả trạng thái lỗi từ function?

**Bài 5 — Hàm Bash.** Viết `greet NAME [PREFIX]` có mặc định `PREFIX=Hello`. Làm rõ việc truyền `''` có nghĩa “không có prefix” hay “dùng mặc định”.

**Bài 6 — Biến cục bộ.** Gọi một hàm Bash có `local output_dir` rồi in `output_dir` của shell gọi. Giải thích tại sao hai giá trị không nhất thiết giống nhau.

**Bài 7 — Mã thoát của command substitution.** Viết hàm chạy một producer mô phỏng thất bại và thu stdout. So sánh `local value=$(producer)` với tách `local value; value=$(producer)` khi cần bắt lỗi.

**Bài 8 — Parser CLI.** Viết `--output DIR` và `--retries N` bằng `while`/`case`/`shift`. Thử đường dẫn `./Báo cáo cuối kỳ`, tùy chọn lạ và thiếu đối số.

**Bài 9 — getopts.** Viết bản POSIX `sh` với `getopts 'o:r:'`. Vì sao parser này không tự cung cấp `--output`/`--retries` giống nhiều thư viện parse hiện đại?

**Bài 10 — Config file an toàn.** Tạo tệp `key=value` hợp lệ, có comment và khóa lạ. Nêu lý do không nên `source` một tệp không đáng tin cậy để đọc cấu hình.

**Bài 11 — Thứ tự nguồn.** Chạy ví dụ Bash mục 18 với config, environment và CLI cùng đặt giá trị `output_dir`. Chứng minh CLI thắng dù environment được export.

**Bài 12 — Giá trị rỗng.** Đặt `REPORT_DIR=''` và không dùng `--output`. Vì sao script phải báo lỗi theo hợp đồng ví dụ? Sau đó truyền `--output ./results` và quan sát kết quả.

**Bài 13 — Retry bằng 0.** Đặt `REPORT_RETRIES=0`. Giải thích vì sao không nên dùng logic truthy/falsy để quyết định có ghi đè; kiểm tra kết quả ở Bash, PowerShell và Python.

**Bài 14 — Validate.** Với `retries` lần lượt là `''`, `-1`, `0`, `3`, `03`, `11`, `abc`, hãy xác định những trường hợp được mẫu Bash chấp nhận và lý do.

**Bài 15 — PowerShell default.** Viết function `param([int]$Retries = 3)` rồi thử gọi không đối số, `-Retries 3` và `-Retries 0`. Dùng `$PSBoundParameters.ContainsKey('Retries')` để phân biệt.

**Bài 16 — PowerShell switch.** So sánh `Show-VerboseChoice`, `Show-VerboseChoice -VerboseOutput` và `Show-VerboseChoice -VerboseOutput:$false`. Vì sao kiểm tra switch bằng một câu `if` chưa đủ cho precedence?

**Bài 17 — JSON + environment + CLI.** Tạo JSON cấu hình báo cáo, dùng `ConvertFrom-Json`, environment và `$PSBoundParameters` theo mục 21. Sau đó chạy `Assert-ReportOptions` để kiểm tra kiểu cuối.

**Bài 18 — Đường dẫn và CWD.** Cùng một script với `--output ./reports` được gọi từ hai thư mục khác nhau. Hãy giải thích sự khác biệt và đề xuất chính sách đường dẫn dễ dự đoán.

**Bài 19 — Boolean dạng chuỗi.** Vì sao `[bool]'false'` trong PowerShell không phải parser an toàn cho môi trường? Viết cách chỉ chấp nhận chuỗi `true` hoặc `false`.

**Bài 20 — Versioning.** Một công cụ đổi mặc định từ `retries=3` sang `retries=10`. Dù API tên tham số không đổi, những tác vụ CI cũ có thể bị ảnh hưởng thế nào?

**Bài 21 — Bảo mật.** Người dùng truyền thư mục ngoài phạm vi cho phép và token qua đối số CLI. Hãy liệt kê các kiểm tra cần có trước khi chạy lệnh ghi và cách bảo vệ thông tin nhạy cảm.

**Bài 22 — Thiết kế tổng hợp.** Thiết kế CLI sao lưu có `--config`, `--destination`, `--retries`, `--dry-run`, hai biến environment và giá trị mặc định an toàn. Viết bảng precedence, matrix thử nghiệm và quy ước stdout/stderr/exit status trước khi viết code.

## 35. Ghi nhớ

- **Mặc định là một phần của hợp đồng hàm/CLI**: tên, kiểu, đơn vị, ý nghĩa giá trị rỗng và thứ tự ghi đè phải rõ ràng.
- **Thiết kế một precedence nhất quán**, ví dụ default < config file < environment < CLI; có thể thay đổi khi chính sách tổ chức yêu cầu.
- **Không đánh đồng unset, empty, `0` và `false`**. Những trạng thái này có thể mang ý nghĩa rất khác nhau.
- Trong Bash, **`${x-word}`** fallback khi unset; **`${x:-word}`** fallback khi unset hoặc rỗng; **`=`/`:=`** còn có tác dụng gán; **`?`/`:?`** báo lỗi khi thiếu giá trị theo quy tắc tương ứng.
- **Dùng `local` và `"$@"`/`"${args[@]}"` trong hàm Bash** để tránh thay đổi biến ngoài ý muốn và giữ ranh giới đối số.
- **CLI options và environment phải được parse/validate**, không chỉ lấy chuỗi và mặc định coi đúng; file config không nên bị `source` nếu là dữ liệu không tin cậy.
- **PowerShell `param(...)` và `$PSBoundParameters`** giúp phân biệt giá trị mặc định với tham số được bind tường minh, kể cả `0`/`$false`.
- **Không ép trực tiếp chuỗi `'false'` thành Boolean** theo truthiness; dùng parser tường minh và từ chối giá trị sai.
- **Đường dẫn tương đối, CWD, `PATH` và interpreter thực tế** quyết định kết quả giữa terminal, IDE, CI và container.
- **Cấu hình cuối cần được xác thực trước khi dùng**, đồng thời phải bắt lỗi I/O thật khi thao tác tệp/chương trình ngoài.
- **Ghi lỗi vào stderr, trả mã thoát có quy ước và giữ stdout sạch** nếu công cụ xuất dữ liệu cho chương trình khác.
- **Kiểm thử thứ tự ưu tiên và các giá trị biên**, không chỉ kịch bản truyền đầy đủ các tham số hợp lệ.

Thiết kế tốt **tham số mặc định và cấu hình ghi đè** giúp hàm/thư viện dòng lệnh dễ tái sử dụng, giảm phụ thuộc môi trường vô hình và làm rõ lý do một giá trị cuối cùng được chọn — nền tảng quan trọng để xây dựng script Bash–PowerShell an toàn, dễ kiểm tra và dễ bảo trì.
