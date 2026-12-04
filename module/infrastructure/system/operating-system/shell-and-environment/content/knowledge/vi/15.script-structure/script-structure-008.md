# Kiểm tra điều kiện đầu vào và công cụ bắt buộc

## 1. Vì sao script cần kiểm tra trước khi xử lý?

Một script có thể chạy đúng trên máy của người viết nhưng thất bại khi đưa lên máy chủ, CI/CD hoặc máy của đồng nghiệp: thiếu chương trình `git`, `curl`; thiếu biến môi trường; gọi với sai số lượng tham số; không đọc được tệp nguồn; hay vô tình ghi đè dữ liệu quan trọng. Nếu chỉ phát hiện lỗi sau khi đã bắt đầu ghi tệp hoặc thay đổi cấu hình, việc khôi phục sẽ phức tạp hơn nhiều.

Trong chương **Cấu trúc script** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, bài học này tập trung vào **kiểm tra điều kiện đầu vào và công cụ bắt buộc** (*preflight validation*). Đây là bước nối giữa kiến thức shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và việc tự động hóa công việc **an toàn, dễ kiểm tra** trên Bash, PowerShell và CMD.

Sau bài học, bạn có thể:

1. Xác định **hợp đồng đầu vào**: tham số bắt buộc, tùy chọn, kiểu dữ liệu, đường dẫn, quyền và biến môi trường.
2. Phát hiện thiếu công cụ bằng `command -v` (POSIX sh/Bash) hoặc `Get-Command` (PowerShell), đồng thời hiểu ảnh hưởng của `PATH`.
3. Kiểm tra điều kiện **trước thao tác có tác dụng phụ**, nhưng vẫn xử lý lỗi thực tế khi sử dụng tài nguyên.
4. Xuất thông báo lỗi ra **stderr**, trả mã thoát ổn định và phân biệt lỗi sử dụng với lỗi vận hành.
5. Viết một script Bash hoàn chỉnh có `--help`, phân tích đối số, kiểm tra tệp, công cụ và tệp đầu ra tạm.
6. Áp dụng ý tưởng tương tự vào PowerShell và batch CMD mà không sao chép cú pháp sai hệ shell.

### Tình huống gợi mở

```bash
# KHÔNG phải mẫu nên dùng trong production:
sed 's/ERROR/WARN/g' "$1" > "$2"
```

Chỉ một dòng này chứa nhiều giả định ngầm: `$1` và `$2` đã được cung cấp; `sed` có trong PATH; tệp nguồn đọc được; tệp đích khác nguồn; đường dẫn đầu ra hợp lệ; lỗi được xử lý. Đặc biệt, nếu `$1` và `$2` trỏ tới cùng tệp, redirection `>` có thể **cắt rỗng tệp trước khi `sed` đọc**.

Mục tiêu của preflight không phải “đảm bảo mọi thứ sẽ không bao giờ lỗi”, mà là **chặn sớm những điều kiện sai có thể xác định**, rồi xử lý đúng lỗi phát sinh trong lúc thực thi.

## 2. Đặt preflight ở đâu trong cấu trúc script?

Một cấu trúc phổ biến:

```mermaid
flowchart TD
    A["Khởi động script"] --> B["Đọc -help và phân tích tham số"]
    B --> C{"Hợp đồng đầu vào hợp lệ?"}
    C -->|"Không"| X["Thông báo stderr + exit code"]
    C -->|"Có"| D["Kiểm tra môi trường, PATH và công cụ"]
    D --> E{"Đủ điều kiện chạy?"}
    E -->|"Không"| X
    E -->|"Có"| F["Kiểm tra tài nguyên và tạo vùng làm việc tạm"]
    F --> G["Thực thi thao tác chính"]
    G --> H{"Mã thoát và hậu điều kiện đạt?"}
    H -->|"Không"| I["Dọn tạm, báo lỗi, trả mã phù hợp"]
    H -->|"Có"| J["Ghi/đổi tên kết quả, dọn tạm và hoàn thành"]
```

| Giai đoạn | Cần xác minh | Ví dụ |
|---|---|---|
| Giao diện CLI | Đủ đối số, không có cờ lạ, giá trị hợp lệ | `--input file --output file` |
| Môi trường | Đúng shell, biến môi trường bắt buộc, cấu hình | `APP_MODE`, `PATH` |
| Phụ thuộc | Công cụ tồn tại, chạy được, có tính năng cần dùng | `sed`, `git` |
| Tài nguyên | Đường dẫn, loại tệp, quyền, dung lượng/quota khi cần | `-f`, `-r`, thư mục đích |
| Thao tác chính | Lệnh thành công theo chính sách của chương trình | Mã thoát và stderr |
| Hậu kiểm | Kết quả hợp lệ về nội dung, không chỉ có mã 0 | Tệp đúng cấu trúc, checksum, số bản ghi |

**Thứ tự có ý nghĩa:** xử lý `--help` trước khi yêu cầu tệp đầu vào hoặc công cụ nặng; phát hiện lỗi tham số trước khi mở/cắt output; tạo tệp tạm chỉ sau khi những điều kiện dễ kiểm tra đã đạt.

## 3. Xác định hợp đồng đầu vào trước khi viết câu lệnh

Viết rõ trong tài liệu hoặc phần `usage` của script:

- **Bắt buộc:** những tham số không thể bỏ trống, ví dụ `--input` và `--output`.
- **Tùy chọn:** cờ có mặc định, ví dụ `--mode strict` hoặc `--dry-run`.
- **Kiểu và miền giá trị:** số nguyên trong khoảng, một trong các chuỗi hợp lệ, URL theo định dạng được phép.
- **Quan hệ giữa tham số:** đầu vào/đầu ra có được trùng nhau không; có phải đặt hai cờ cùng lúc không.
- **Ràng buộc hệ thống:** công cụ tối thiểu, cấu hình mạng, thư mục làm việc và phiên bản shell.
- **Mã thoát:** mã 0 chỉ dùng khi hoàn thành; mã khác 0 được giải thích cho người hoặc bộ điều phối.

Ví dụ hợp đồng cho một công cụ xử lý văn bản:

```text
Usage: transform.sh --input FILE --output FILE

--input  Đường dẫn tệp văn bản đã tồn tại và đọc được
--output Đường dẫn kết quả; thư mục cha phải tồn tại
--help   In hướng dẫn rồi thoát với mã 0

Yêu cầu: Bash, sed, mktemp và các tiện ích tệp dùng trong script.
Không cho phép đầu vào và đầu ra là cùng một tệp.
```

Người dùng cần biết **cái gì được kiểm tra** và **cái gì không được đảm bảo**. Ví dụ, kiểm tra quyền ghi ở preflight chỉ là ảnh chụp tại một thời điểm; hệ thống tệp vẫn có thể thay đổi ngay sau đó.

## 4. Kiểm tra số lượng và giá trị đối số trong POSIX sh/Bash

### 4.1. Positional parameters: `$#`, `$1`, `$2` và `"$@"`

Ví dụ tối giản nhận **đúng hai đối số**:

```sh
#!/bin/sh

usage() {
    printf 'Cách dùng: %s INPUT OUTPUT\n' "$0" >&2
}

if [ "$#" -ne 2 ]; then
    usage
    exit 2
fi

input=$1
output=$2

if [ -z "$input" ] || [ -z "$output" ]; then
    printf 'INPUT và OUTPUT không được rỗng\n' >&2
    exit 2
fi

printf 'Nguồn: <%s>; đích: <%s>\n' "$input" "$output"
```

Trong đó:

| Biểu thức | Ý nghĩa |
|---|---|
| `$#` | Số đối số vị trí đã truyền |
| `$1`, `$2` | Các giá trị đối số thứ nhất, thứ hai |
| `"$@"` | Mỗi đối số giữ ranh giới riêng, kể cả chứa dấu cách |
| `"$*"` | Khi được quote, gộp các đối số thành một chuỗi theo ký tự đầu của IFS |
| `shift` | Loại bỏ đối số đầu để xử lý các đối số còn lại |

**Quoting cực kỳ quan trọng:** `"$input"` giữ một đường dẫn như `./bao cao thang 12.txt` thành **một đối số**. Không dùng `$*` hoặc ghép `"$@"` thành một chuỗi rồi dùng `eval` để “chạy lại” câu lệnh.

### 4.2. Đối số tùy chọn bằng `getopts`

POSIX sh hỗ trợ builtin `getopts` để xử lý cờ **ngắn** như `-i`, `-o`:

```sh
#!/bin/sh

input=
output=

while getopts ':i:o:h' opt; do
    case "$opt" in
        i) input=$OPTARG ;;
        o) output=$OPTARG ;;
        h) printf 'Dùng: %s -i INPUT -o OUTPUT\n' "$0"; exit 0 ;;
        :) printf 'Thiếu giá trị cho -%s\n' "$OPTARG" >&2; exit 2 ;;
        ?) printf 'Tùy chọn không hợp lệ: -%s\n' "$OPTARG" >&2; exit 2 ;;
    esac
done

shift "$((OPTIND - 1))"

if [ "$#" -ne 0 ] || [ -z "$input" ] || [ -z "$output" ]; then
    printf 'Cần -i INPUT và -o OUTPUT, không nhận đối số thừa\n' >&2
    exit 2
fi

printf 'input=%s; output=%s\n' "$input" "$output"
```

Dấu `:` đầu chuỗi option cho phép script **tự xử lý lỗi** của `getopts`. Khi thiếu giá trị, `opt` thường là `:`; khi gặp cờ không hợp lệ, `opt` thường là `?`. `getopts` **không phân tích tên tùy chọn dài** `--input` theo chuẩn POSIX; cần vòng lặp `case` riêng hoặc dùng thư viện parser phù hợp.

Nếu ứng dụng nhận cả tên tệp có dấu `-` ở đầu, xác định rõ **ranh giới tùy chọn và dữ liệu**, thường bằng `--` nơi công cụ hỗ trợ. Không tự cho rằng mọi tiện ích hiểu `--` giống nhau.

## 5. Kiểm tra tệp, thư mục và quyền truy cập

Với POSIX sh/Bash, các phép kiểm tra `test` (hay `[ ... ]`) xác minh điều kiện cơ bản:

| Biểu thức | Câu hỏi |
|---|---|
| `[ -f "$path" ]` | Đường dẫn có phải tệp thường? |
| `[ -d "$path" ]` | Có phải thư mục? |
| `[ -r "$path" ]` | Có khả năng đọc theo kiểm tra hiện tại? |
| `[ -w "$path" ]` | Có khả năng ghi theo kiểm tra hiện tại? |
| `[ -x "$path" ]` | Có khả năng thực thi/truy cập thư mục theo kiểm tra hiện tại? |
| `[ -e "$path" ]` | Có tồn tại? Phổ biến nhưng không có trên mọi POSIX sh cũ |
| `[ -L "$path" ]` | Có phải symbolic link? Kiểm tra mức hỗ trợ trên shell mục tiêu |

Ví dụ xác minh tệp nguồn:

```sh
input='./source data.csv'

if [ ! -f "$input" ]; then
    printf 'Tệp nguồn không tồn tại hoặc không phải tệp thường: %s\n' "$input" >&2
    exit 3
fi

if [ ! -r "$input" ]; then
    printf 'Không thể đọc tệp nguồn: %s\n' "$input" >&2
    exit 3
fi
```

**Giới hạn quan trọng:** `-r` hay `-w` chỉ dự đoán khả năng truy cập tại thời điểm kiểm tra. Quyền, mount, ACL, dung lượng đĩa hoặc tệp có thể thay đổi giữa kiểm tra và hành động (**TOCTOU — time of check to time of use**). Cần tiếp tục kiểm tra mã thoát của thao tác **mở/đọc/ghi thật**.

### 5.1. Kiểm tra thư mục đích và tránh ghi vào chính tệp nguồn

```bash
input='./logs/2026 errors.log'
output='./reports/filtered.log'

output_dir=$(dirname -- "$output")
[[ -d "$output_dir" ]] || {
    printf 'Thư mục đích không tồn tại: %s\n' "$output_dir" >&2
    exit 3
}
[[ -w "$output_dir" ]] || {
    printf 'Không thể ghi vào thư mục đích: %s\n' "$output_dir" >&2
    exit 3
}

# Bash hỗ trợ -ef: hai đường dẫn trỏ tới cùng một tệp hiện hữu.
if [[ -e "$output" && "$input" -ef "$output" ]]; then
    printf 'Nguồn và đích trỏ tới cùng tệp\n' >&2
    exit 3
fi
```

Ví dụ sử dụng **Bash**, vì `[[ ... ]]` và `-ef` không phải cú pháp `[ ... ]` POSIX sh phổ quát. `-ef` có thể phát hiện hai tên đường dẫn trỏ cùng tệp (như hard link hoặc symbolic link tới tệp đang có); so sánh **chuỗi đường dẫn** đơn thuần không đủ.

Ngay cả khi preflight đã kiểm tra khác tệp, chương trình khác có thể thay đổi symlink hoặc thay tệp giữa các bước. Với đường dẫn do người lạ kiểm soát hoặc thao tác đặc quyền, cần dùng API mở tệp có kiểm soát, chính sách symlink và sandbox thích hợp; shell check đơn giản **không giải quyết hoàn toàn race/security**.

### 5.2. Đường dẫn chứa dấu cách, wildcard và ký tự xuống dòng

```sh
input='./Bao cao quy 4/data 01.txt'

# ĐÚNG: dùng một giá trị đường dẫn.
cat -- "$input"

# KHÔNG NÊN: không quote, có thể word splitting và globbing.
cat $input
```

Ví dụ `cat --` phù hợp GNU/BSD và nhiều công cụ, nhưng `--` không phải option được mọi tiện ích POSIX hỗ trợ. Để di động hơn với tên bắt đầu bằng dấu trừ, có thể dùng đường dẫn có tiền tố `./` khi phù hợp hoặc tham khảo cú pháp riêng của công cụ.

Không kiểm tra file bằng cách phân tích `ls` rồi cắt chuỗi theo dấu cách: tên file trên Unix có thể chứa khoảng trắng, tab, newline hoặc ký tự đặc biệt. Dùng bài kiểm tra đường dẫn trực tiếp, và với nhiều file, dùng cách duyệt an toàn theo công cụ/shell tương ứng.

## 6. Kiểm tra biến môi trường và cấu hình

Script thường được cấu hình qua các biến như `APP_MODE`, `DATA_DIR` hoặc `API_ENDPOINT`. Cần phân biệt:

- **Chưa được khai báo** (*unset*): biến chưa tồn tại trong môi trường shell.
- **Đã đặt nhưng rỗng**: biến tồn tại nhưng giá trị là chuỗi trống.
- **Có giá trị**: cần xác minh giá trị thuộc miền cho phép.

Trong POSIX sh/Bash, dạng `${VAR:-default}` dùng mặc định khi biến chưa đặt **hoặc rỗng**; dạng `${VAR-default}` chỉ dùng mặc định khi biến **chưa đặt**. Dạng `${VAR:?message}` báo lỗi nếu biến chưa đặt hoặc rỗng; trong script phi tương tác, phép mở rộng này thường khiến shell kết thúc với mã khác 0.

```sh
mode="${APP_MODE:-safe}"
case "$mode" in
    safe|strict) ;;
    *)
        printf 'APP_MODE phải là safe hoặc strict\n' >&2
        exit 2
        ;;
esac

if [ -z "${DATA_DIR:-}" ]; then
    printf 'Cần khai báo DATA_DIR và không được để rỗng\n' >&2
    exit 2
fi
```

Để minh họa cách yêu cầu một biến bắt buộc:

```sh
: "${API_ENDPOINT:?Thiếu API_ENDPOINT hoặc giá trị rỗng}"
```

Dấu `:` ở đây là builtin không làm gì, còn phần kiểm tra nằm trong **parameter expansion**. Nếu cần tự định dạng thông báo hoặc mã thoát, nên dùng `if` tường minh thay vì phụ thuộc hành vi lỗi mở rộng của shell.

**Không in bí mật:** nếu biến chứa token, mật khẩu hoặc API key, tránh log toàn bộ `env`, `set`, giá trị biến hoặc chạy `set -x` trên dữ liệu nhạy cảm. Script có thể kiểm tra **có cấu hình** mà không xuất giá trị ra log.

### `set -u` không thay cho hợp đồng đầu vào

Bash `set -u` báo lỗi khi mở rộng một số biến chưa đặt, nhưng không xác minh rằng biến có **giá trị đúng**. Với biến tùy chọn, dùng `${VAR:-}`; với biến bắt buộc, dùng kiểm tra tường minh hoặc `${VAR:?}`. Một biến được đặt thành `0`, `false` hoặc đường dẫn sai vẫn vượt qua kiểm tra “đã đặt”, nên phải xác minh **ngữ nghĩa giá trị**.

## 7. Phát hiện chương trình bắt buộc trong PATH

### 7.1. POSIX sh/Bash: `command -v`

Khi script cần công cụ ngoài, kiểm tra trước:

```sh
require_command() {
    name=$1
    if ! command -v "$name" >/dev/null 2>&1; then
        printf 'Thiếu công cụ bắt buộc: %s\n' "$name" >&2
        return 1
    fi
}

require_command git || exit 4
require_command curl || exit 4
```

`command -v` do shell cung cấp và di động hơn việc dựa vào tiện ích `which`: `which` có thể vắng mặt, có format khác nhau hoặc xử lý function/alias không nhất quán. Chuyển hướng `>/dev/null 2>&1` tránh đưa kết quả chẩn đoán vào stdout nghiệp vụ.

**Giới hạn:** `command -v` có thể trả tên của shell builtin, function, alias hoặc executable trong PATH. Nó chứng minh shell **nhận diện tên lệnh**, không chứng minh đúng tệp executable, đúng phiên bản hoặc rằng chương trình sẽ chạy thành công. Với phụ thuộc nhạy cảm, sử dụng executable từ nguồn đã kiểm soát và kiểm tra tại lúc chạy thực.

### 7.2. Kiểm tra nhiều công cụ và báo tất cả thiếu sót

```sh
missing=0
for tool in sed mktemp mv dirname rm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Thiếu công cụ: %s\n' "$tool" >&2
        missing=1
    fi
done

if [ "$missing" -ne 0 ]; then
    printf 'Dừng trước thao tác ghi vì chưa đủ phụ thuộc\n' >&2
    exit 4
fi
```

Mẫu này liệt kê các tiện ích còn thiếu **trong một lượt kiểm tra**. Trong script POSIX sh, `printf`, `command` và `case` là thành phần shell/syntax đã được yêu cầu bởi interpreter; không cần coi tất cả thành external executable.

### 7.3. PATH là một phần của hợp đồng môi trường

```sh
printf 'PATH đang có %s ký tự\n' "${#PATH}"
command -v git
command -v sed
```

Trên Unix, các mục PATH thường phân tách bằng dấu hai chấm `:`. Một tên chương trình như `git` có thể trỏ đến các bản cài khác nhau giữa máy developer và CI. Không thêm thư mục ghi được bởi người dùng không tin cậy vào **đầu PATH** khi chạy script đặc quyền: có thể bị **PATH hijacking**.

Khi cần xác định tuyệt đối một binary:

```sh
tool='/usr/bin/git'  # chỉ là đường dẫn minh họa
if [ ! -x "$tool" ]; then
    printf 'Không thực thi được chương trình đã chỉ định: %s\n' "$tool" >&2
    exit 4
fi
"$tool" --version
```

Đường dẫn `/usr/bin/git` không có trên mọi hệ thống; lựa chọn giữa PATH và đường dẫn tuyệt đối cần là quyết định có chủ ý. `-x` vẫn chỉ kiểm tra ở một thời điểm, nên phải kiểm tra **mã thoát khi thực sự gọi**.

## 8. Kiểm tra phiên bản, tính năng và interpreter

Việc một tên lệnh **tồn tại** chưa bảo đảm có đúng **khả năng** cần dùng. Chẳng hạn:

- Một script dùng Bash arrays hoặc `[[ ... ]]` không thể bảo đảm chạy dưới `/bin/sh`.
- `sed -i` có khác biệt tùy GNU/BSD; hãy tránh phụ thuộc cú pháp chưa kiểm tra.
- `git` có mặt nhưng một option mới có thể không có trên bản rất cũ.
- `python` có thể là Python 2, Python 3 hoặc không tồn tại; `python3` cũng không có ở mọi Windows.
- Một `curl` có thể thiếu giao thức hoặc tính năng build-time, dù in ra phiên bản hợp lệ.

### 8.1. Kiểm tra khả năng thay vì chỉ so sánh chuỗi phiên bản

```sh
if ! command -v git >/dev/null 2>&1; then
    printf 'Thiếu Git\n' >&2
    exit 4
fi

if ! git --version >/dev/null 2>&1; then
    printf 'Tìm thấy tên git nhưng không khởi chạy được\n' >&2
    exit 4
fi
```

`git --version` chứng minh công cụ khởi chạy được trong ngữ cảnh đó, **không** chứng minh mọi thao tác Git sẽ thành công. Khi cần so sánh phiên bản tối thiểu, dùng một parser có kiểm soát theo định dạng của đúng công cụ, hoặc thử trực tiếp **tính năng cần thiết** với một tình huống an toàn. Đừng so sánh chuỗi phiên bản kiểu từ điển: `"2.9"` và `"2.10"` không thể so sánh đúng bằng thứ tự chữ đơn thuần.

### 8.2. Shebang và shell được khởi chạy thực tế

```sh
#!/bin/sh
# Yêu cầu cú pháp POSIX sh.
```

```bash
#!/usr/bin/env bash
# Yêu cầu Bash và các tiện ích Bash được script sử dụng.
```

Shebang chỉ có ý nghĩa khi hệ điều hành thực thi tệp theo cơ chế phù hợp; nếu người dùng gõ `sh script.sh`, họ **chủ động chọn `sh`**, nên shebang Bash bên trong không cứu được cú pháp Bash-specific. `/usr/bin/env bash` dựa vào PATH để tìm Bash, linh hoạt nhưng cũng cần cân nhắc PATH tin cậy.

Trong Bash, có thể đặt yêu cầu phiên bản tối thiểu bằng `BASH_VERSINFO`, nhưng phải bảo đảm script **được Bash phân tích** trước khi dùng cú pháp Bash mới:

```bash
#!/usr/bin/env bash

if (( BASH_VERSINFO[0] < 4 )); then
    printf 'Script này yêu cầu Bash 4 trở lên\n' >&2
    exit 4
fi
```

Ví dụ này yêu cầu Bash từ đầu và chỉ kiểm tra **major version**. Trên một số máy macOS mặc định có Bash 3.2; đừng mặc định Bash 4+ được cài sẵn.

## 9. Kiểm tra dữ liệu theo miền hợp lệ

Kiểm tra “có giá trị” không đủ. Đối số kiểu số cần được kiểm tra **đúng định dạng**, **đúng phạm vi** trước khi dùng:

```sh
limit=$1
case "$limit" in
    ''|*[!0-9]*)
        printf 'LIMIT phải là số nguyên không âm\n' >&2
        exit 2
        ;;
esac

# Tránh để số quá lớn tràn số học shell: giới hạn số chữ số.
if [ "${#limit}" -gt 5 ]; then
    printf 'LIMIT không được dài quá 5 chữ số\n' >&2
    exit 2
fi
```

Đây là ví dụ kiểm tra ASCII digits và độ dài, chưa phải toàn bộ chính sách nghiệp vụ. Nếu cần khoảng `1..1000`, loại bỏ số 0 và giới hạn giá trị; nếu muốn chấp nhận `+10`, số thập phân hoặc ký hiệu khoa học, phải thiết kế parser khác. Đừng truyền giá trị chưa kiểm tra vào phép tính số nguyên trong shell hoặc một chương trình có option nguy hiểm.

Với danh sách lựa chọn, `case` thường dễ đọc hơn regex:

```sh
mode=$1
case "$mode" in
    check|convert|preview) ;;
    *)
        printf 'MODE phải là check, convert hoặc preview\n' >&2
        exit 2
        ;;
esac
```

Khi kiểm tra URL, tên nhánh Git, tên file hoặc tham số có thể mang ký tự đặc biệt, hãy **giữ dữ liệu là dữ liệu** bằng quoting và truyền từng đối số. Không dùng `eval`, ghép câu lệnh rồi truyền `sh -c`, hoặc nhúng trực tiếp đầu vào chưa tin cậy vào mã shell.

## 10. Một script Bash hoàn chỉnh có preflight

Ví dụ sau thực hiện tác vụ minh họa: nhận `--input FILE`, `--output FILE`, đổi mọi chữ `ERROR` thành `WARN` rồi lưu sang tệp đích. Script **không ghi trực tiếp vào tệp nguồn**; đầu ra được ghi sang tệp tạm trước khi thay thế. Nếu tệp đích đã tồn tại, người gọi phải chỉ rõ `--overwrite`.

**Phạm vi chạy:** Bash trên GNU/Linux với `sed`, `mktemp`, `dirname`, `mv`, `rm` kiểu GNU. Script không tuyên bố tương thích nguyên xi với POSIX sh, macOS mặc định hay Windows. Chỉ thử với các tệp **không chứa dữ liệu thật quan trọng**.

```bash
#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf '%s\n' \
        "Usage: ${0##*/} --input FILE --output FILE [--overwrite]" \
        '  --input FILE   Tệp văn bản cần xử lý, phải đọc được và không rỗng' \
        '  --output FILE  Tệp kết quả; thư mục cha phải tồn tại' \
        '  --overwrite    Cho phép thay tệp đích đã tồn tại' \
        '  --help         In hướng dẫn rồi thoát'
}

die() {
    local code=$1
    shift
    printf 'ERROR: %s\n' "$*" >&2
    exit "$code"
}

# 1. Parse CLI trước mọi thao tác ghi
input=
output=
overwrite=false

while (( $# > 0 )); do
    case "$1" in
        --help|-h)
            usage
            exit 0
            ;;
        --input|--output)
            flag=$1
            (( $# >= 2 )) || die 2 "Thiếu giá trị sau $flag"
            value=$2
            [[ -n "$value" ]] || die 2 "$flag không được rỗng"
            if [[ "$flag" == '--input' ]]; then
                input=$value
            else
                output=$value
            fi
            shift 2
            ;;
        --overwrite)
            overwrite=true
            shift
            ;;
        *)
            die 2 "Tham số không hợp lệ: $1 (dùng --help)"
            ;;
    esac
done

[[ -n "$input" && -n "$output" ]] ||
    die 2 'Cần đủ --input FILE và --output FILE'

# 2. Kiểm tra công cụ có thể được tìm thấy
missing=()
for tool in sed mktemp mv dirname rm; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        missing+=( "$tool" )
    fi
done
if (( ${#missing[@]} > 0 )); then
    die 4 "Thiếu công cụ: ${missing[*]}"
fi

# 3. Kiểm tra đầu vào và thư mục đích
[[ -f "$input" ]] || die 3 "Nguồn không phải tệp thường: $input"
[[ -r "$input" ]] || die 3 "Không đọc được nguồn: $input"
[[ -s "$input" ]] || die 3 "Nguồn rỗng, tác vụ này không hỗ trợ: $input"

output_dir=$(dirname -- "$output")
[[ -d "$output_dir" ]] || die 3 "Thiếu thư mục đích: $output_dir"
[[ -w "$output_dir" ]] || die 3 "Không thể ghi thư mục đích: $output_dir"
[[ ! -d "$output" ]] || die 3 "Đích là thư mục: $output"

# Chính sách ví dụ: không dùng symbolic link làm tên đích
[[ ! -L "$output" ]] || die 3 "Đích symbolic link không được hỗ trợ"

# Nếu cả hai đã có, kiểm tra chúng có trỏ cùng tệp hay không
if [[ -e "$output" && "$input" -ef "$output" ]]; then
    die 3 'Nguồn và đích là cùng một tệp'
fi

if [[ -e "$output" && "$overwrite" != true ]]; then
    die 3 'Đích đã tồn tại; cần thêm --overwrite nếu muốn thay thế'
fi

# 4. Thao tác chính lên tệp tạm, KHÔNG cắt tệp gốc
temp=$(mktemp "$output_dir/.transform.XXXXXXXX") ||
    die 5 'Không tạo được tệp tạm'
trap 'rm -f -- "$temp"' EXIT

if ! sed 's/ERROR/WARN/g' -- "$input" > "$temp"; then
    die 5 'sed không xử lý được dữ liệu'
fi
[[ -s "$temp" ]] || die 5 'Kết quả rỗng, không thay thế đích'

# 5. Chỉ thay tệp đích sau khi đã tạo kết quả và hậu kiểm
mv -f -- "$temp" "$output" ||
    die 5 "Không thay thế được tệp đích: $output"
trap - EXIT
printf 'OK: đã tạo %s\n' "$output"
```

### 10.1. Cách thử không làm ảnh hưởng dữ liệu thật

Tạo một thư mục kiểm thử bằng lệnh terminal phù hợp (ở đây dùng Bash):

```bash
mkdir -p './demo-script'
printf '%s\n' 'OK: first' 'ERROR: sample' > './demo-script/input.txt'

# Lưu ví dụ thành transform.sh, cấp quyền thực thi nếu hệ thống cần.
bash './transform.sh' \
    --input './demo-script/input.txt' \
    --output './demo-script/output.txt'

cat './demo-script/output.txt'
```

Sau khi chạy thành công, kết quả dự kiến:

```text
OK: first
WARN: sample
```

Tệp `input.txt` vẫn giữ dòng `ERROR: sample`. Lần chạy kế tiếp với cùng đích và **không** có `--overwrite` sẽ bị từ chối. Muốn thay tệp đầu ra trong môi trường kiểm thử, truyền rõ `--overwrite`.

### 10.2. Những điều script mẫu đã kiểm tra — và chưa kiểm tra

| Đã thực hiện | Chưa bảo đảm |
|---|---|
| Phân tích option và từ chối thiếu/sai đối số | Không hỗ trợ mọi kiểu parser CLI hoặc option dạng `--key=value` |
| Phát hiện tên công cụ bị thiếu trong PATH | Không xác thực nguồn cài đặt, hash hoặc tính tương thích từng phiên bản |
| Xác minh nguồn là tệp thường, đọc được, không rỗng | Không thể ngăn thay đổi tệp/quyền sau preflight |
| Từ chối đích trùng nguồn, đích là symbolic link | Không phòng tránh hoàn toàn race với đường dẫn do người khác thao túng |
| Yêu cầu `--overwrite` nếu đích đã tồn tại | Kiểm tra tồn tại rồi `mv -f` **không phải** cơ chế nguyên tử “không ghi đè” |
| Ghi tạm cùng thư mục rồi kiểm tra mới `mv` | Không giữ nguyên mọi metadata, hard link, ACL hoặc bảo đảm bền vững dữ liệu sau mất điện |
| Kiểm tra mã thoát `sed` và `mv` | Không xác thực toàn bộ ngữ nghĩa nội dung; chỉ kiểm tra đầu ra không rỗng |

**Ghi chú an toàn:** Script dùng `mv -f` sau một lần kiểm tra tồn tại. Trong môi trường có tiến trình khác có thể tạo tệp đích giữa preflight và `mv`, việc ghi đè **vẫn có thể xảy ra ngay cả khi không truyền `--overwrite`**. Do đó mẫu này phù hợp cho thư mục làm việc **được kiểm soát**, không phải cơ chế fail-if-exists an toàn tuyệt đối cho đường dẫn không tin cậy. Nếu cần bảo đảm “tạo mới hoặc thất bại” ở mức nguyên tử, phải dùng API/cơ chế tệp hỗ trợ tạo độc quyền, locking hoặc transaction phù hợp.

### 10.3. Vì sao dùng tệp tạm rồi mới thay thế?

Với `sed ... > "$temp"`, nếu `sed` thất bại, việc cắt/ghi ảnh hưởng **tệp tạm**, không phải nguồn và chưa phải đích đang tồn tại. Khi đi tới bước `mv`, script đã xác nhận `sed` trả trạng thái 0 và kết quả không rỗng.

Tuy vậy, `mv` có thể thất bại vì quyền, khóa, mount hoặc lỗi hệ thống. Việc xử lý lỗi vẫn là bắt buộc. Đổi tên trong cùng filesystem thường có thể nguyên tử ở tầng tên tệp khi môi trường hỗ trợ, nhưng **không có nghĩa đã đồng bộ dữ liệu xuống đĩa**. Cần backup, giữ metadata, kiểm tra checksum hoặc cơ chế transaction nếu bài toán yêu cầu mức bảo đảm cao hơn.

## 11. Báo lỗi chuẩn và dùng mã thoát nhất quán

Khi preflight thất bại, script nên:

- Thông báo **điều kiện nào chưa đạt** và người dùng có thể sửa gì.
- Ghi thông báo vào **stderr** để pipeline xử lý dữ liệu stdout không bị nhiễm thông báo lỗi.
- Trả **mã thoát khác 0**; không in câu “ERROR” rồi kết thúc với mã 0 do lệnh cuối là `printf` thành công.
- Tránh tiết lộ mật khẩu, token, nội dung tệp bí mật hoặc đường dẫn nội bộ không cần thiết.
- Dọn tệp tạm khi đã tạo và không làm hỏng tệp đích đang có.

Một quy ước minh họa, không phải tiêu chuẩn chung của mọi chương trình:

| Mã thoát | Quy ước riêng của script ví dụ |
|---:|---|
| 0 | Hoàn tất thành công |
| 2 | Sai cú pháp CLI, đối số thiếu hoặc giá trị không hợp lệ |
| 3 | Điều kiện về tệp, thư mục, quyền không đạt |
| 4 | Thiếu công cụ hoặc môi trường chạy không phù hợp |
| 5 | Lỗi xử lý hoặc ghi kết quả |

Ví dụ:

```sh
printf 'ERROR: thiếu --input FILE\n' >&2
exit 2
```

Shell có thể trả 126 khi tìm thấy chương trình nhưng không thực thi được, 127 khi không tìm thấy lệnh. Khi chương trình con trả một mã khác 0, **mã đó không tự động trở thành mã của script** nếu script tiếp tục in log hoặc chạy thêm lệnh. Cần chủ động `exit "$code"` hoặc `return "$code"` nơi thích hợp.

### 11.1. `set -e` và pipeline không thay trách nhiệm kiểm tra

```bash
#!/usr/bin/env bash
set -euo pipefail
```

Đây là cấu hình Bash thường hữu ích, nhưng:

- `set -e` (*errexit*) có ngoại lệ ở `if`, `while`, `&&`/`||`, một số ngữ cảnh hàm, subshell và pipeline.
- `set -u` phát hiện một số biến chưa được đặt, **không** xác minh dữ liệu đúng định dạng/miền hợp lệ.
- `pipefail` giúp nhận mã lỗi của phần tử pipeline trước lệnh cuối, nhưng có thể báo `SIGPIPE` khi người đọc dừng sớm theo thiết kế.
- Không áp nguyên cụm `set -euo pipefail` vào `#!/bin/sh`; `pipefail` không được POSIX sh bảo đảm.

Ví dụ xử lý `grep`:

```sh
grep -q 'READY' './status.txt'
rc=$?
case "$rc" in
    0) printf 'Đã sẵn sàng\n' ;;
    1) printf 'Chưa có READY, không phải lỗi đọc\n' ;;
    *) printf 'Lỗi grep, mã %s\n' "$rc" >&2; exit "$rc" ;;
esac
```

Nếu bật `set -e`, để kiểm tra mã grep đầy đủ như trên, cần đặt lệnh grep trong **ngữ cảnh điều kiện** được xử lý phù hợp; tránh để script thoát **trước** khi bạn có cơ hội đọc mã 1 hợp lệ. Không dùng `grep ... || true` tùy tiện vì sẽ bỏ qua cả lỗi đọc hoặc cú pháp.

### 11.2. Đầu vào đến từ stdin và chế độ không tương tác

Khi script cần nhập từ terminal hoặc stdin, xác định rõ **có cho phép chạy không tương tác** hay không. Ví dụ Bash:

```bash
if [[ ! -t 0 ]]; then
    printf 'Script này yêu cầu stdin gắn với terminal\n' >&2
    exit 2
fi
```

`-t 0` kiểm tra descriptor stdin có phải terminal không. Nhưng **script xử lý pipeline tự động** thường cần chấp nhận stdin không phải terminal; không chèn kiểm tra này vào mọi script. Nếu muốn cung cấp input qua pipe, thiết kế mode `--input -` có tài liệu rõ và tránh vô tình đọc từ tty/pipe sai nguồn.

## 12. PowerShell: tham số, môi trường và phụ thuộc

PowerShell có **parameter binder**, kiểu .NET, validation attributes và cmdlet kiểm tra đường dẫn. Nó khác Bash về quoting, pipeline đối tượng và cách phát sinh lỗi; không thể sao chép `[ -f ]` hoặc `command -v` nguyên xi.

### 12.1. Khai báo hợp đồng tham số trong `.ps1`

```powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$InputPath,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$OutputPath,

    [ValidateSet('safe', 'strict')]
    [string]$Mode = 'safe',

    [switch]$Overwrite
)

"Mode=$Mode; Overwrite=$Overwrite"
```

Đoạn này chỉ minh họa **khai báo giao diện**, chưa thao tác tệp. `Mandatory` có thể khiến PowerShell **nhắc nhập tham số khi thiếu** trong phiên tương tác; với job không có người giám sát, prompt có thể khiến job lỗi hoặc chờ. Nếu yêu cầu “thiếu là thất bại ngay”, có thể dùng `[string]` không Mandatory rồi **kiểm tra rỗng tường minh**.

```powershell
if ([string]::IsNullOrWhiteSpace($InputPath) -or
    [string]::IsNullOrWhiteSpace($OutputPath)) {
    throw 'Thiếu InputPath hoặc OutputPath'
}
```

`ValidateSet`, `ValidatePattern`, `ValidateRange` và `ValidateScript` hữu ích để ràng buộc theo kiểu dữ liệu. Tuy nhiên, URL hợp regex vẫn có thể không truy cập được; một đường dẫn hợp lệ về ký tự vẫn có thể thiếu quyền mở.

### 12.2. Phát hiện ứng dụng native bằng `Get-Command`

```powershell
$tool = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $tool) {
    throw 'Thiếu Git trong PATH'
}

"Executable: $($tool.Source)"
```

`Get-Command` có thể nhận diện alias, function, cmdlet hoặc Application; `-CommandType Application` giúp giới hạn vào chương trình native thay vì alias cùng tên. Nếu tên trùng cmdlet, gọi rõ `.exe` hoặc sử dụng đường dẫn executable mà `Get-Command` trả về.

Để kiểm tra phiên bản PowerShell:

```powershell
$PSVersionTable.PSVersion
if ($PSVersionTable.PSVersion.Major -lt 7) {
    throw 'Tác vụ này yêu cầu PowerShell 7 trở lên'
}
```

Không thêm điều kiện trên nếu script đã được thiết kế cho **Windows PowerShell 5.1**; hãy viết theo cú pháp và API được phiên bản đó hỗ trợ.

### 12.3. Tệp, thư mục và biến môi trường trong PowerShell

```powershell
$InputPath = '.\Bao cao quy 4\data.txt'
$OutputPath = '.\output.txt'

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    throw "Tệp đầu vào không tồn tại: $InputPath"
}

$fullOutput = [System.IO.Path]::GetFullPath($OutputPath)
$outputDir = Split-Path -Path $fullOutput -Parent
if (-not (Test-Path -LiteralPath $outputDir -PathType Container)) {
    throw "Thiếu thư mục đích: $outputDir"
}

if ([string]::IsNullOrWhiteSpace($env:APP_MODE)) {
    throw 'APP_MODE chưa được cấu hình'
}
```

`-LiteralPath` tránh diễn giải ký tự `*` hoặc `?` trong tên tệp như wildcard của PowerShell. `Test-Path` **không bảo đảm** tệp còn đó hoặc có quyền tại thời điểm mở thật; dùng `-ErrorAction Stop` và `try/catch` quanh thao tác thật.

**Cẩn thận khi so sánh đường dẫn:** `GetFullPath` chuẩn hóa chuỗi theo cú pháp và thư mục làm việc nhưng không giải quyết mọi symbolic link, hard link hay race condition. So sánh hai đường dẫn đã normalize **không phải** bằng chứng tuyệt đối rằng chúng trỏ hai tệp khác nhau.

### 12.4. Script PowerShell chỉ thực hiện preflight

Ví dụ sau tương thích cú pháp **Windows PowerShell 5.1 và PowerShell 7 trên Windows**. Nó không sửa tệp; chỉ kiểm tra tham số, nguồn, đích và `git.exe`:

```powershell
[CmdletBinding()]
param(
    [string]$InputFile,
    [string]$OutputFile
)

$ErrorActionPreference = 'Stop'
try {
    if ([string]::IsNullOrWhiteSpace($InputFile) -or
        [string]::IsNullOrWhiteSpace($OutputFile)) {
        throw 'Cần -InputFile và -OutputFile'
    }

    $source = Get-Item -LiteralPath $InputFile -ErrorAction Stop
    if ($source.PSIsContainer) {
        throw 'Đầu vào phải là tệp, không phải thư mục'
    }

    $outputFull = [System.IO.Path]::GetFullPath($OutputFile)
    $parent = [System.IO.Path]::GetDirectoryName($outputFull)
    if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
        throw "Thư mục đầu ra không tồn tại: $parent"
    }

    if ([string]::Equals($source.FullName, $outputFull,
        [System.StringComparison]::OrdinalIgnoreCase)) {
        throw 'Đầu vào và đầu ra trùng đường dẫn'
    }

    $git = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $git) {
        throw 'Không tìm thấy git.exe trong PATH'
    }

    Write-Output 'PREFLIGHT OK: đủ điều kiện cơ bản để thử chạy'
    exit 0
}
catch {
    [Console]::Error.WriteLine("PREFLIGHT ERROR: $($_.Exception.Message)")
    exit 2
}
```

Đây là kiểm tra **tối thiểu trên Windows**, không phải bộ giải quyết symlink/hard link, không xác minh Git có đủ tính năng và chưa thực thi thao tác sản xuất. Một script thực sự vẫn phải bao bọc lệnh đọc/ghi bằng `try/catch`, chọn cơ chế ghi tạm/thay thế và kiểm tra mã thoát của native tool.

### 12.5. Native exit code không phải lỗi cmdlet

```powershell
$git = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction Stop
$exe = $git.Source
& $exe --version
$nativeCode = $LASTEXITCODE
if ($nativeCode -ne 0) {
    throw "Git thất bại: exit code $nativeCode"
}
```

`$LASTEXITCODE` lưu mã thoát **chương trình native gần nhất**; `$?` là Boolean trạng thái của thao tác PowerShell gần nhất và có thể bị một lệnh chen vào cập nhật. Cmdlet có thể phát sinh lỗi **non-terminating**, không tự vào `catch` trong mọi trường hợp. Dùng `-ErrorAction Stop` với cmdlet phù hợp và `try/catch` khi muốn xử lý lỗi theo exception.

Với PowerShell 7.4+ có thêm cơ chế `$PSNativeCommandUseErrorActionPreference` ảnh hưởng cách áp dụng chính sách lỗi cho native command; đừng giả định tất cả phiên bản/cấu hình hoạt động giống nhau. Nếu cần script chạy cả 5.1 và 7+, nên kiểm tra `$LASTEXITCODE` ngay sau lời gọi native một cách tường minh.

## 13. CMD và batch: kiểm tra bằng `if`, `where`, `ERRORLEVEL`

Trên Windows, `.cmd` và `.bat` được xử lý theo cú pháp **Command Prompt**, không phải POSIX sh hoặc PowerShell. Có thể kiểm tra sơ bộ số tham số và phụ thuộc bằng:

```bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

rem Mẫu .cmd: nhận đúng INPUT OUTPUT, không chấp nhận đối số dư
if "%~1"=="" goto :usage
if "%~2"=="" goto :usage
if not "%~3"=="" goto :usage

rem Yêu cầu tìm thấy findstr.exe
where.exe /q findstr.exe
if errorlevel 1 (
    echo ERROR: thieu findstr.exe trong PATH 1>&2
    exit /b 4
)

rem Kiểm tra đường dẫn nguồn và thư mục cha của OUTPUT
if not exist "%~1" (
    echo ERROR: khong tim thay INPUT 1>&2
    exit /b 3
)
if not exist "%~dp2" (
    echo ERROR: thu muc OUTPUT khong ton tai 1>&2
    exit /b 3
)

rem Kiểm tra tên đường dẫn chuẩn hóa (không giải quyết symlink)
if /I "%~f1"=="%~f2" (
    echo ERROR: INPUT va OUTPUT trung duong dan 1>&2
    exit /b 3
)

echo PREFLIGHT OK
exit /b 0

:usage
echo Usage: %~nx0 INPUT OUTPUT 1>&2
exit /b 2
```

**Chú ý:** đây là minh họa cho **đối số được kiểm soát**, không phải bộ parser CMD an toàn với mọi chuỗi không tin cậy. Batch parser diễn giải các ký tự như `&`, `|`, `^`, `"`, `%`, `!` và dấu ngoặc theo ngữ cảnh. Giá trị chứa dấu nháy kép hoặc ký tự đặc biệt có thể khiến kiểu kiểm tra `if "%~1"==""` khó an toàn. Với input không tin cậy, nên dùng một chương trình hoặc PowerShell/.NET có parser đối số phù hợp.

Trong batch, `%~1` bỏ dấu nháy ngoài của đối số thứ nhất, `%~f1` tạo dạng đường dẫn đầy đủ theo cách CMD hiểu, còn `%~dp2` lấy ổ đĩa và thư mục cha của đối số thứ hai. Các phép biến đổi này **không** chứng minh đường dẫn đích không trỏ vào cùng inode/file qua symlink, hard link hoặc reparse point.

### 13.1. `if errorlevel N` không có nghĩa bằng chính xác N

```bat
where.exe /q absent_program_98765.exe
if errorlevel 1 (
    echo Khong tim thay hoac where.exe loi 1>&2
    exit /b 4
)
```

Trong CMD, `if errorlevel N` kiểm tra mức lỗi **lớn hơn hoặc bằng N**. Một chương trình có thể dùng mã bitmask hoặc các mã đặc biệt; không dùng ngưỡng `>=1` như tiêu chí duy nhất với mọi công cụ. Với script batch gọi batch con và muốn tiếp tục, cần `call child.cmd` để quay lại batch cha.

### 13.2. Mở rộng biến trong khối CMD

```bat
@echo off
set "COUNT=0"
(
    set "COUNT=1"
    echo Gia tri co the van la %COUNT%
)
```

CMD có thể mở rộng `%COUNT%` lúc phân tích cả khối, **trước** khi phép gán bên trong thực thi. Điều tương tự có thể làm `%ERRORLEVEL%` trong khối trở nên cũ. Dùng `if errorlevel` ở chỗ thích hợp hoặc delayed expansion có kiểm soát; nhưng delayed expansion `!NAME!` cũng tác động đến dữ liệu chứa dấu cảm thán.

## 14. Bảng đối chiếu nhanh giữa các shell

| Nhu cầu | POSIX sh/Bash | PowerShell | CMD |
|---|---|---|---|
| Đếm số tham số | `$#` | `param(...)`, `$args.Count` với tham số không bind | `%1`, `%2`...; không có bộ đếm đơn giản tương đương |
| Bắt buộc giá trị | `[ -n "$x" ]` hoặc parameter expansion | `ValidateNotNullOrEmpty`, `IsNullOrWhiteSpace` | `if "%~1"==""` (có hạn chế parser) |
| Tệp là file? | `[ -f "$p" ]` | `Test-Path -LiteralPath $p -PathType Leaf` | `if exist` chỉ kiểm tra tồn tại, không đủ để xác định loại |
| Thư mục tồn tại? | `[ -d "$p" ]` | `Test-Path -PathType Container` | `if exist "%~dp1"` (phụ thuộc tham số) |
| Có công cụ? | `command -v tool` | `Get-Command -CommandType Application` | `where.exe /q tool.exe` |
| Biến môi trường | `$NAME`, parameter expansion | `$env:NAME` | `%NAME%` |
| Ghi lỗi | `printf '...' >&2` | `Write-Error` hoặc `[Console]::Error.WriteLine` | `echo ... 1>&2` |
| Dừng với mã lỗi | `exit N` | `exit N` hoặc `throw` theo hợp đồng | `exit /b N` |
| Mã native gần nhất | `$?` | `$LASTEXITCODE` (số), `$?` (Boolean) | `ERRORLEVEL` |
| Mặc định tránh ghi đè tệp? | Không; `>` thường cắt tệp | Không; `>` hoặc `Set-Content` có thể ghi đè | Không; `>` thường cắt tệp |

Bảng này chỉ là đối chiếu **khái niệm**, không chứng minh các công cụ tương đương hoàn toàn. Trên PowerShell, `$args` chỉ chứa đối số không được parameter binder bind; trong một script có `param(...)`, đừng dùng `$args.Count` như một bộ đếm tổng của mọi tham số đã khai báo.

## 15. Kiểm thử preflight theo ma trận điều kiện

Trước khi đưa script vào CI, thử cả đường đi thành công và các đường đi bị từ chối. Với script Bash ở mục 10, ví dụ:

| Tình huống | Cách tạo tình huống trong thư mục demo | Kỳ vọng |
|---|---|---|
| Không có tham số | `bash transform.sh` | Mã 2; báo thiếu đầu vào/đầu ra |
| Chỉ có `--input` | `bash transform.sh --input` | Mã 2; thiếu giá trị |
| Tên cờ lạ | `bash transform.sh --unknown` | Mã 2; từ chối cờ lạ |
| Xem hướng dẫn | `bash transform.sh --help` | Mã 0; in usage; không yêu cầu công cụ/file |
| Nguồn không tồn tại | `--input ./demo/missing.txt` | Mã 3; không tạo đích |
| Nguồn là thư mục | `--input ./demo` | Mã 3 |
| Nguồn rỗng | Tạo `empty.txt` trong demo | Mã 3 theo hợp đồng mẫu |
| Tên tệp có dấu cách | `--input './demo/bao cao.txt'` | Một đối số đúng; xử lý được |
| Thư mục đầu ra thiếu | `--output ./missing-dir/out.txt` | Mã 3 |
| Đích đã tồn tại | Chạy lại cùng `--output` không có `--overwrite` | Mã 3; không thay |
| Nguồn và đích trùng | Chọn cùng đường dẫn cho `--input` và `--output` | Mã 3 |
| Thiếu công cụ | Chạy trong môi trường kiểm thử với PATH đã kiểm soát | Mã 4; nêu tên phụ thuộc thiếu |
| Công cụ xử lý thất bại | Mô phỏng lỗi có kiểm soát, không sửa binary thật | Mã khác 0; không cập nhật tệp đích |

**Không vô tình thử bằng cách đổi PATH của hệ thống thật** hoặc xóa chương trình để tạo tình huống thiếu công cụ. Sử dụng container/test environment riêng hoặc dependency injection với executable giả lập ở một thư mục kiểm thử không đặc quyền. Chỉ thêm test sau khi hiểu rõ nó ảnh hưởng đường dẫn/tệp nào.

### 15.1. Kiểm tra cả mã thoát, stderr và tác dụng phụ

Chỉ thấy câu `ERROR` trên terminal chưa đủ để xác nhận script thất bại đúng cách. Trong Bash, có thể quan sát mã và các luồng:

```bash
bash './transform.sh' --unknown > './stdout-demo.txt' 2> './stderr-demo.txt'
code=$?

printf 'Exit code: %s\n' "$code"
cat './stderr-demo.txt'
```

Chạy trong thư mục thử nghiệm. Theo hợp đồng script mẫu, kết quả kỳ vọng là mã 2; stderr có thông báo tham số không hợp lệ; stdout rỗng hoặc không chứa dữ liệu nghiệp vụ. Nếu bật `set -e` ở **shell kiểm thử bên ngoài**, lệnh thất bại có thể làm shell thoát trước khi đọc `$?`. Hãy đặt lệnh kiểm thử trong ngữ cảnh có kiểm soát (ví dụ `if ...; then ... else ... fi`) khi cần.

### 15.2. Mọi kiểm tra phải có câu trả lời khi thất bại

Một preflight tốt không chỉ trả `false` im lặng. Với mỗi điều kiện, hãy quyết định:

1. **Từ chối**: sai cú pháp, tệp bắt buộc không tồn tại, công cụ thiết yếu thiếu.
2. **Cung cấp mặc định**: giá trị tùy chọn chưa đặt, có default được tài liệu hóa.
3. **Tạo tài nguyên một cách có chủ ý**: tạo thư mục đầu ra nếu CLI cho phép và biết rõ nơi được ghi.
4. **Cảnh báo và tiếp tục**: chỉ với điều kiện không bắt buộc, không ảnh hưởng tính đúng đắn.
5. **Chuyển sang phương án dự phòng**: nếu có công cụ/tính năng thay thế đã được kiểm thử.

Tránh đặt mọi thất bại vào một nhánh `|| true`: kiểu này sẽ che cả lỗi thực sự. Tương tự, đừng chạy `mkdir -p` để “sửa” mọi đường dẫn mà không xác minh thư mục đích được phép tạo.

## 16. Bài tập thực hành và đáp án

### Bài A — Đếm tham số: có giá trị khác với đúng số lượng

Trong POSIX sh, bạn viết:

```sh
if [ -n "$1" ]; then
    printf 'Đủ tham số\n'
fi
```

**Câu hỏi:** Tại sao điều kiện này không phải preflight đầy đủ cho chương trình cần đúng hai đối số? **Đáp án:** Nó chỉ thử đối số thứ nhất không rỗng, không kiểm tra `$2` tồn tại, không từ chối đối số thừa và có thể thất bại do `set -u` nếu `$1` chưa đặt. Cần kiểm tra `[ "$#" -eq 2 ]` trước, rồi xác minh mỗi giá trị.

### Bài B — Quoting đầu vào có dấu cách

Đường dẫn là `./Bao cao thang 12.txt`. Chọn cách gọi:

```sh
file='./Bao cao thang 12.txt'

# Phương án 1
grep 'READY' $file

# Phương án 2
grep 'READY' "$file"
```

**Đáp án:** phương án 2 giữ đường dẫn thành một đối số. Phương án 1 có thể bị word splitting thành nhiều đối số rồi bị pathname expansion. Quoting cần được duy trì từ lúc nhận biến đến khi chuyển cho công cụ.

### Bài C — Phát hiện công cụ thiếu

Bạn muốn kiểm tra `curl` trước khi chạy mà không phụ thuộc `which`. Hoàn thành:

```sh
if ! command -v curl >/dev/null 2>&1; then
    printf 'Cần cài curl hoặc bổ sung PATH\n' >&2
    exit 4
fi
```

**Đáp án:** đây là mẫu POSIX sh thông dụng. Tuy nhiên, lệnh kiểm tra chỉ xác minh shell có thể nhận diện tên `curl`; cần kiểm tra thêm phiên bản/tính năng hoặc gọi thử một thao tác **không gây tác dụng phụ** nếu nhiệm vụ phụ thuộc chúng.

### Bài D — Biến unset và biến rỗng

Đọc và dự đoán:

```sh
unset APP_MODE
printf '<%s>\n' "${APP_MODE:-safe}"
APP_MODE=
printf '<%s>\n' "${APP_MODE-safe}"
printf '<%s>\n' "${APP_MODE:-safe}"
```

**Đáp án:** dòng đầu in `<safe>`, dòng thứ hai in `<>` vì biến đã tồn tại nhưng rỗng, dòng cuối in lại `<safe>`. Phân biệt cặp `:-` và `-` để không vô tình chấp nhận cấu hình rỗng.

### Bài E — Có quyền ghi chưa có nghĩa ghi chắc chắn thành công

Bạn kiểm tra:

```sh
if [ -w './reports' ]; then
    printf 'Có thể ghi\n'
fi
```

**Câu hỏi:** Có thể bỏ qua xử lý lỗi của lệnh ghi không? **Đáp án:** Không. Quyền hoặc filesystem có thể thay đổi, đĩa có thể đầy, quota bị giới hạn, tệp đích có thể bị khóa hoặc chương trình bị lỗi. Kiểm tra `-w` chỉ là một dự đoán tại thời điểm thực hiện, không thay cho **kiểm tra mã thoát và hậu điều kiện**.

### Bài F — Đường dẫn khác tên nhưng cùng tệp

Giả sử `origin.txt` và `alias.txt` là hai hard link trỏ cùng inode. Bạn kiểm tra:

```bash
if [[ "$input" == "$output" ]]; then
    echo 'Hai tệp trùng'
fi
```

**Câu hỏi:** Có phát hiện cùng tệp không? **Đáp án:** Không nếu chuỗi tên khác nhau. Trong Bash trên hệ thống tệp hỗ trợ, `[[ "$input" -ef "$output" ]]` kiểm tra hai đường dẫn có trỏ cùng file khi chúng đang tồn tại. Nhưng mọi phép kiểm tra này vẫn chịu rủi ro **TOCTOU**.

### Bài G — Quy tắc `--help`

Một script có đối số `--help` nhưng kiểm tra ngay `-f "$input"` trước khi in hướng dẫn. Người dùng chỉ gọi `script.sh --help` và bị báo “thiếu input”.

**Đáp án:** nên phân tích giao diện CLI trước, cho `--help` in hướng dẫn và trả mã 0 mà **không** cần kiểm tra dữ liệu hoặc công cụ chỉ phục vụ xử lý chính. Việc này giúp hệ thống tài liệu/CI có thể hỏi usage ngay cả khi môi trường chưa đủ phụ thuộc.

### Bài H — PowerShell: giá trị Boolean khác trạng thái lệnh

```powershell
Test-Path -LiteralPath '.\khong-ton-tai.txt'
```

**Câu hỏi:** Nếu kết quả in `False`, có phải chắc chắn cmdlet chạy lỗi không? **Đáp án:** Không. `Test-Path` có thể thực thi thành công nhưng trả **Boolean false** vì đường dẫn không tồn tại. Muốn kiểm tra file, dùng `if (Test-Path -LiteralPath ... -PathType Leaf) { ... }`. Đừng nhầm Boolean đầu ra với `$?` trạng thái pipeline.

### Bài I — CMD: ý nghĩa `if errorlevel 1`

```bat
some_tool.exe
if errorlevel 1 echo Tool returned a positive errorlevel
```

**Câu hỏi:** Điều kiện này có đúng khi mức lỗi bằng 2 không? **Đáp án:** Có, vì CMD kiểm tra **mức lỗi lớn hơn hoặc bằng 1**. Nếu công cụ dùng mã bitmask hoặc mã khác 0 mang ý nghĩa thành công có cảnh báo, cần áp dụng chính sách riêng của công cụ đó.

### Bài J — Sửa một preflight có nguy cơ mất dữ liệu

Đoạn Bash:

```bash
input=$1
output=$2
sed 's/ERROR/WARN/g' "$input" > "$output"
```

**Yêu cầu:** Nêu ít nhất năm điều kiện cần kiểm tra. **Đáp án gợi ý:** đủ hai đối số, tên không rỗng, `sed` khả dụng, nguồn tồn tại/là file/đọc được, thư mục đích tồn tại, không trùng nguồn-đích, chính sách xử lý đích đã tồn tại, kết quả không rỗng nếu đó là yêu cầu nghiệp vụ, và xử lý mã thoát khi lệnh chạy thật. **Tránh trỏ `>` trực tiếp vào nguồn**; nên ghi tệp tạm rồi xác minh trước khi thay thế.

## 17. Ghi nhớ và tài liệu tham khảo

Một cấu trúc script có kiểm tra đầu vào tốt thường:

1. **Nêu rõ hợp đồng CLI**, có `--help` và thông báo sử dụng.
2. **Từ chối sớm** đối số thiếu, sai loại hoặc sai miền giá trị.
3. **Kiểm tra môi trường**: shell/phiên bản, biến bắt buộc, PATH và executable.
4. **Xác minh tài nguyên** nhưng không nhầm kiểm tra trước với bảo đảm tại lúc dùng.
5. **Tránh tác dụng phụ trước khi thành công**, nhất là mở/cắt tệp đầu ra.
6. **Kiểm tra mã thoát và hậu điều kiện**, dọn tạm khi lỗi, trả mã phù hợp.
7. **Phân biệt Bash/POSIX sh, PowerShell và CMD**; mỗi họ có cú pháp, cơ chế lỗi và công cụ riêng.

**Kết luận:** Preflight làm script minh bạch và giảm rủi ro, nhưng không loại bỏ được thay đổi hệ thống trong lúc chạy. Phương pháp bền vững là **kiểm tra đầu vào trước, thực thi với quoting và ranh giới đối số đúng, xử lý lỗi thực tế, xác minh kết quả**, rồi mới công bố thành công.

### Nguồn kỹ thuật để tự nghiên cứu thêm

- [POSIX Shell Command Language — Parameters, Command Search, Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [POSIX `getopts`](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/getopts.html).
- [GNU Bash Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html).
- [GNU Bash Manual — Bash Conditional Expressions](https://www.gnu.org/software/bash/manual/html_node/Bash-Conditional-Expressions.html).
- [GNU Bash Manual — Bourne Shell Builtins (`getopts`)](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html).
- [Microsoft Learn — about_Functions_Advanced_Parameters](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_functions_advanced_parameters).
- [Microsoft Learn — about_Parameter_Attributes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parameter_attributes).
- [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command).
- [Microsoft Learn — Test-Path](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/test-path).
- [Microsoft Learn — Windows CMD IF](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
