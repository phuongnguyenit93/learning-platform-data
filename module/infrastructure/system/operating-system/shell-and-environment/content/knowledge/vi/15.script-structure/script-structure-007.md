# Tổ chức phần cấu hình, tham số và luồng chính

Một script có thể chỉ gồm ba dòng lệnh và vẫn giải quyết được công việc đơn giản. Nhưng khi script bắt đầu có nhiều tùy chọn, đường dẫn, biến môi trường, thao tác I/O, xử lý lỗi và được gọi trong CI, việc đặt tất cả câu lệnh liên tiếp từ trên xuống dưới rất dễ tạo ra hành vi khó dự đoán. Đặc biệt, một đối số rỗng hoặc thư mục hiện tại thay đổi có thể khiến script đọc sai nguồn dữ liệu hoặc ghi ra vị trí không mong muốn.

Bài học này thuộc chương **Cấu trúc script** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành tổ chức Bash và PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Trọng tâm:** tách rõ **cấu hình (configuration)**, **tham số (arguments/parameters)** và **luồng chính (main execution flow)**. Một script tốt cần trả lời được: dùng cấu hình nào, vì sao chọn giá trị đó, khi nào được phép bắt đầu công việc, lỗi nào phải dừng và người gọi biết kết quả bằng cách nào.

Sau bài học, bạn có thể:

- Phân biệt giá trị mặc định, biến môi trường, tham số dòng lệnh và file cấu hình.
- Xây quy tắc ưu tiên cấu hình rõ ràng, không làm rơi giá trị rỗng hoặc làm biến dạng đường dẫn.
- Thiết kế cấu trúc `usage` → `load_config` → `parse_args` → `validate` → `main` → `cleanup`.
- Dùng Bash function, `"$@"`, mảng, `return`/`exit` và mã lỗi thống nhất.
- Dùng PowerShell `param(...)`, advanced function, `$PSBoundParameters`, `try/catch/finally`, pipeline đối tượng và exit code.
- Tách xử lý dữ liệu khỏi logging và tác động lên filesystem, giúp kiểm thử dễ hơn.
- Phân biệt “không có kết quả”, “lỗi đầu vào” và “công việc không hoàn tất”.
- Đánh giá cấu trúc script bằng các tình huống kiểm tra thực tế.

## 1. Vì sao cấu trúc quan trọng?

Xét một script Bash viết vội:

~~~bash
# Ví dụ phản diện, không dùng để xử lý dữ liệu quan trọng.
folder=$1
echo Processing $folder
find $folder -name *.log
echo Done
~~~

Đoạn code ngắn nhưng chứa nhiều lỗ hổng về độ tin cậy:

1. Không kiểm tra người gọi có cung cấp `$1` hay chưa.
2. Mở rộng `$folder` không quote có thể tách đường dẫn chứa dấu cách.
3. Mẫu `*.log` không quote có thể bị shell glob trong **working directory** trước khi đến `find`.
4. Không xác định cấu hình mặc định hay cách truyền từ môi trường.
5. Không kiểm tra mã thoát của `find`; vẫn in `Done` nếu tìm kiếm thất bại.
6. Không phân biệt log thông tin với kết quả trả về trên stdout.
7. Không có `--help` để giải thích hợp đồng sử dụng.
8. Không thể dễ dàng kiểm thử riêng bước parse, validation và xử lý chính.

Một cấu trúc tốt không nhất thiết dài dòng; nó **làm rõ các ranh giới trách nhiệm**.

### 1.1. Sơ đồ cấu trúc đề xuất

~~~text
               Người gọi / CI / Terminal
                          |
                          v
                 Tham số dòng lệnh
                 Biến môi trường
                 Cấu hình mặc định
                          |
                          v
                 Nạp cấu hình gốc
                          |
                          v
                 Phân tích tham số
                          |
                          v
                  Chuẩn hóa giá trị
                  Xác thực đầu vào
                          |
                   +------+------+
                   |             |
                  Lỗi           Hợp lệ
                   |             |
             stderr + code       v
                    khác 0   Luồng chính main
                                   |
                        +----------+----------+
                        |                     |
                 Hàm xử lý dữ liệu       Thao tác I/O
                        |                     |
                        +----------+----------+
                                   |
                              Kết quả
                                   |
                        stdout / object pipeline
                                   |
                          Dọn dẹp tài nguyên
                                   |
                              Exit status
~~~

Cấu trúc có thể khác theo độ lớn dự án, nhưng cần duy trì hợp đồng rằng **lỗi không được che đi** và **main không chạy khi cấu hình chưa hợp lệ**.

## 2. Ba nhóm trách nhiệm: config, args và main

| Nhóm | Câu hỏi cần trả lời | Ví dụ | Thứ không nên làm |
| --- | --- | --- | --- |
| **Configuration** | Script dùng mặc định/thiết lập nào? | Root directory, loại file, mức log | Đọc file rồi lập tức xóa dữ liệu |
| **Arguments** | Lần chạy này người gọi yêu cầu gì? | `--root`, `--type`, `--help` | Ghép giá trị thành mã lệnh qua `eval` |
| **Main flow** | Sau khi đầu vào hợp lệ, công việc diễn ra thế nào? | Quét file, tổng hợp, xuất báo cáo | Im lặng tiếp tục khi bước bắt buộc lỗi |
| **Validation** (ranh giới) | Có đủ và an toàn để chạy không? | Kiểm tra thư mục, enum option, quyền | Giả định tham số đầu vào luôn đúng |
| **Error/cleanup** (xuyên suốt) | Thất bại thế nào, tài nguyên được dọn ra sao? | stderr, trap, catch, exit code | In “Success” trước khi biết kết quả |

Đối với script chỉ đọc, main vẫn cần kiểm tra tính đầy đủ của kết quả. Đối với script có tác động (copy/move/delete/deploy), main càng cần có giai đoạn **preview**, xác nhận phạm vi và kế hoạch xử lý lỗi.

Một nguyên tắc thiết kế hữu ích là: **phân tích dữ liệu đầu vào càng sớm càng tốt, thực hiện tác động càng muộn càng tốt**. Điều này giúp trả lỗi usage trước khi động đến filesystem hoặc mạng.

## 3. Định nghĩa hợp đồng chạy trước khi viết code

Giả sử ta muốn viết script báo cáo các file `.log` hoặc `.txt` bên dưới một thư mục. Giao diện dự kiến:

~~~text
inventory-files [--root DIRECTORY] [--type log|txt] [--verbose] [--help]
~~~

Các câu hỏi phải được trả lời từ đầu:

- Nếu không truyền `--root`, lấy thư mục ở đâu?
- Có hỗ trợ biến môi trường `INVENTORY_ROOT` không?
- Nếu môi trường có giá trị, rồi CLI truyền một root khác, cái nào thắng?
- `--type` hỗ trợ những giá trị nào? Có chấp nhận pattern bất kỳ không?
- Root có dấu cách, newline hoặc ký tự `[` thì truyền ra sao?
- Không có file khớp là **thành công với count 0**, hay là lỗi?
- Nếu không đủ quyền đọc một subtree, script có được báo “quét thành công” không?
- Output chứa tên file trên stdout hay chỉ thống kê? Thông tin debug đi đâu?
- Mã thoát bao nhiêu nếu gọi sai tham số, root sai hoặc I/O lỗi?

Một hợp đồng minh họa:

| Điều kiện | Cách xử lý | Exit code |
| --- | --- | ---: |
| `--help` | Hiển thị usage, không chạy main | `0` |
| Root hợp lệ, quét hoàn tất, có file | Xuất danh sách và số lượng | `0` |
| Root hợp lệ, quét hoàn tất, không có match | Xuất `count=0` | `0` |
| Option thiếu giá trị, option không biết, type sai | Báo usage error | `2` |
| Root không tồn tại/không phải thư mục | Báo input error | `3` |
| Không thể tạo tài nguyên tạm hoặc quét bị lỗi | Báo runtime error, không tuyên bố hoàn tất | `4` |

Đây là **quy ước nội bộ của ví dụ**, không phải bảng mã chuẩn cho mọi CLI. Khi tích hợp với chương trình khác hoặc hệ thống CI, hãy nhất quán và ghi rõ hợp đồng exit code.

## 4. Thứ tự ưu tiên cấu hình: mặc định → môi trường → CLI

Một quy tắc dễ nhớ:

~~~text
Mặc định < Biến môi trường < Đối số CLI
                  độ ưu tiên tăng dần
~~~

Ví dụ cùng một tham số root:

| Nguồn | Giá trị |
| --- | --- |
| Giá trị mặc định trong script | `./logs` |
| `INVENTORY_ROOT` trong môi trường | `/srv/app-logs` |
| `--root` của lần gọi | `./my logs` |

Nếu người dùng truyền `--root './my logs'`, CLI nên thắng. Nếu không có CLI nhưng môi trường có `INVENTORY_ROOT`, dùng biến môi trường. Nếu cả hai vắng mặt, dùng `./logs`.

Điểm quan trọng: **ưu tiên chỉ xác định nguồn được chọn, chưa nói giá trị đó hợp lệ**. Một biến môi trường được đặt nhưng rỗng là điều kiện cần xử lý rõ ràng.

### 4.1. Không đánh đồng unset và empty

Trong Bash:

~~~bash
# Dùng default CHỈ khi biến chưa được đặt.
root=${INVENTORY_ROOT-./logs}

# Dùng default khi biến chưa đặt HOẶC chuỗi rỗng.
root=${INVENTORY_ROOT:-./logs}
~~~

Hai cách không tương đương. Với một đường dẫn bắt buộc khác rỗng, việc silently thay chuỗi rỗng bằng mặc định có thể làm script quét sai thư mục. Vì thế, ví dụ trong bài chọn `${INVENTORY_ROOT-./logs}` rồi **kiểm tra root rỗng và báo lỗi** nếu biến đã được đặt rỗng.

### 4.2. Không để mặc định phụ thuộc ngẫu nhiên vào CWD

`./logs` là đường dẫn **tương đối với current working directory**, không phải đương nhiên tương đối với vị trí script. Nếu chạy từ cron/CI hoặc từ thư mục khác, kết quả có thể khác.

Có ba chính sách hợp lý, phải chọn và ghi rõ:

1. Root tương đối với **working directory của người gọi**.
2. Root tương đối với **thư mục chứa script**.
3. Bắt buộc truyền root dưới dạng đường dẫn tuyệt đối hoặc đường dẫn đã được giải quyết.

Không tự thay CWD bằng `cd` chỉ để che một giả định mơ hồ. Nếu script cần vị trí của chính nó, Bash có `BASH_SOURCE` và PowerShell có `$PSScriptRoot`, nhưng cơ chế đó có khác biệt với symlink, module, nhập `source` và execution context.

## 5. Bố cục file script Bash đề xuất

Một script Bash nhỏ đến vừa có thể tổ chức theo thứ tự:

~~~bash
#!/usr/bin/env bash
# 1. Giới thiệu và hợp đồng chạy của script.

# 2. Shell options và cấu hình mặc định.
set -u
set -o pipefail

# 3. Hàm trợ giúp, logging, cleanup.
usage() { :; }
log_info() { :; }
cleanup() { :; }

# 4. Hàm phân tích và xác thực đầu vào.
load_config() { :; }
parse_args() { :; }
validate_config() { :; }

# 5. Hàm xử lý nghiệp vụ.
run_inventory() { :; }

# 6. Entry point điều phối.
main() { :; }

# 7. Gọi entry point khi chạy như script.
main "$@"
exit $?
~~~

Các thân hàm `:` ở đây là placeholder cú pháp của Bash, **không phải chương trình hoàn chỉnh**. Mục đích là nhìn thấy cấu trúc, không đưa ra một template giả vờ thực hiện công việc thật.

Vì sao bố cục này hữu ích?

- **Usage** có thể chạy mà chưa cần truy cập filesystem.
- **Parse** tập trung hiểu CLI, không thực hiện I/O ngoài ý muốn.
- **Validate** phát hiện lỗi trước khi chạy luồng chính.
- **Business logic** không phải biết cách CLI đánh vần tham số.
- **Cleanup** được định nghĩa tập trung, dễ audit.
- **Main** chỉ điều phối các bước và quyết định status.

### 5.1. Shebang và shell đích

~~~bash
#!/usr/bin/env bash
~~~

Shebang này yêu cầu chạy bằng Bash được tìm qua `env` trong `PATH`. Nó phù hợp script cần mảng, `[[ ... ]]`, `read -d` hoặc `BASH_SOURCE`. Trên hệ thống có PATH không tin cậy, interpreter lookup cần được kiểm soát; trong môi trường yêu cầu tuyệt đối, dùng đường dẫn Bash đã xác thực.

Đừng đặt shebang Bash rồi chạy bằng `sh script.sh`: khi gọi `sh` trực tiếp, interpreter được chọn bởi lệnh gọi, không phải shebang. Tương tự, đừng dùng cú pháp Bash đặc thù trong script gắn nhãn POSIX `sh` nếu muốn di động.

## 6. Hàm usage và kênh stdout/stderr

Cách viết `usage` nên giúp người dùng tra cú pháp mà không tác động dữ liệu:

~~~bash
usage() {
    cat <<'USAGE'
Usage: inventory-files [--root DIRECTORY] [--type log|txt]
                       [--verbose] [--help]

Priority: CLI > INVENTORY_ROOT/INVENTORY_TYPE > defaults.
--root DIRECTORY   Directory to scan recursively.
--type log|txt     Choose one allowed extension.
--verbose          Print diagnostics to stderr.
--help             Show this help text.
USAGE
}
~~~

Ở ví dụ, dấu `<<'USAGE'` làm phần nội dung here-document được giữ literal: biến, command substitution và nhiều dạng expansion không được thực hiện bên trong phần văn bản của help.

Khi người dùng chủ động yêu cầu trợ giúp:

~~~bash
usage
return 0
~~~

Đây là logic bên trong `main` hoặc một function. Khi **tham số không hợp lệ**, đưa thông báo lỗi và hướng dẫn sang **stderr**, rồi trả mã khác 0:

~~~bash
printf 'Error: --root requires a directory\n' >&2
usage >&2
return 2
~~~

Vì sao phân biệt stdout/stderr?

- `stdout` thích hợp cho dữ liệu chính hoặc help do người dùng yêu cầu.
- `stderr` thích hợp cho thông báo lỗi và log chẩn đoán không được trộn vào dữ liệu cho chương trình tiếp theo.
- Một command như `inventory-files ... > result.txt` không nên biến các thông báo “đang xử lý” thành dữ liệu trong `result.txt`.

## 7. Phân tích tham số Bash bằng while/case/shift

Nếu tập option nhỏ, viết parser rõ ràng bằng `while` và `case` thường dễ kiểm tra hơn việc ghép chuỗi.

~~~bash
parse_args() {
    while (( $# > 0 )); do
        case "$1" in
            --root)
                if (( $# < 2 )); then
                    printf 'Missing value for --root\n' >&2
                    return 2
                fi
                ROOT=$2
                shift 2
                ;;
            --type)
                if (( $# < 2 )); then
                    printf 'Missing value for --type\n' >&2
                    return 2
                fi
                FILE_TYPE=$2
                shift 2
                ;;
            --verbose)
                VERBOSE=true
                shift
                ;;
            --help)
                SHOW_HELP=true
                shift
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    printf 'Unexpected positional arguments\n' >&2
                    return 2
                fi
                ;;
            *)
                printf 'Unknown argument: %s\n' "$1" >&2
                return 2
                ;;
        esac
    done
}
~~~

Ý nghĩa:

1. `"$1"` là một đối số tại vị trí hiện tại.
2. `"$2"` là giá trị đi kèm option, chỉ đọc sau khi xác nhận `$#` đủ lớn.
3. `shift 2` tiêu thụ cả option và giá trị.
4. `shift` tiêu thụ cờ không có giá trị.
5. `--` là quy ước kết thúc option. Vì CLI ví dụ **không nhận positional argument**, mọi phần tử sau đó được coi là không hợp lệ.
6. Tham số có dấu cách vẫn là **một giá trị**, vì caller truyền `--root "my logs"` và script không tự split `$2`.
7. Không dùng `eval` để dựng lại danh sách đối số.

**Chính sách của ví dụ:** CLI này không cho phép positional arguments. Nhánh `--` dùng `shift` rồi báo lỗi nếu còn phần tử; khi không còn phần tử, vòng `while` tự kết thúc. Bản script hoàn chỉnh dùng thêm `break` để thể hiện rõ ý định. Nếu thiết kế CLI có positional arguments, hãy xử lý phần còn lại bằng `"$@"` theo hợp đồng riêng, không phân tích lại chuỗi.

### 7.1. Giá trị bắt đầu bằng dấu trừ

Lời gọi:

~~~bash
inventory-files --root '-logs' --type log
~~~

Với parser trên, `-logs` được gán làm giá trị `ROOT` vì nó nằm ở vị trí `$2` sau `--root`. Nó không bị phân tích lại làm option. Việc tên thư mục thực có bắt đầu bằng dấu trừ hay không là một vấn đề filesystem/CLI riêng; khi truyền cho công cụ ngoài cần dùng prefix đường dẫn/`--` phù hợp.

### 7.2. Dấu bằng và option ngắn

Có chương trình hỗ trợ `--root=DIR`, `-r DIR` hoặc `-rv`. Đó là **hợp đồng khác**, không tự có khi parser chỉ nhận `--root DIR`. Đừng để tài liệu ghi `--root=...` nếu code chưa hỗ trợ.

Nếu cần nhiều option, kiểu dữ liệu phức tạp hoặc subcommand, cân nhắc parser thích hợp theo ngôn ngữ và tính di động của môi trường. Dù dùng thư viện, vẫn nên có pha validation tách biệt.

## 8. Cấu hình trong Bash: nạp giá trị nhưng không chạy nghiệp vụ

Một hàm nạp cấu hình có thể chỉ gán các biến cho lần chạy:

~~~bash
load_config() {
    ROOT=${INVENTORY_ROOT-./logs}
    FILE_TYPE=${INVENTORY_TYPE-log}
    VERBOSE=false
    SHOW_HELP=false
}
~~~

Hàm này:

- Xác định mặc định có nguồn gốc rõ ràng.
- Không gọi `find`, `rm`, `cp` hoặc tải dữ liệu.
- Không thay current working directory.
- Không tự suy đoán rằng giá trị môi trường đã hợp lệ.
- Để phần parser CLI ghi đè theo quy tắc **CLI ưu tiên cao hơn môi trường**.

Nếu script được `source` vào một shell đang làm việc, những biến này có thể ảnh hưởng môi trường shell hiện tại. Vì vậy script hoàn chỉnh nên định nghĩa rõ được thiết kế để **chạy như một process riêng**, hay được thiết kế làm thư viện để `source`. Hai hình thức có hợp đồng side effect khác nhau.

### 8.1. Không source file .env không tin cậy

Một số người viết:

~~~bash
# Chỉ minh họa rủi ro; không tự chạy với file không tin cậy.
# source ./settings.env
~~~

`source` **thực thi nội dung file như shell code**, không chỉ đọc cặp key=value. Nếu file đến từ người dùng, repository không đáng tin hoặc dữ liệu do ứng dụng khác sinh, đây có thể là đường đưa lệnh không mong muốn vào môi trường thực thi.

Nếu cần file cấu hình, chọn định dạng dữ liệu và parser phù hợp (JSON, TOML, YAML hoặc key=value được giới hạn cú pháp), kiểm tra schema/permission và xác định precedence. Không dùng `eval` để “parse config” chứa dữ liệu không tin cậy.
## 9. Validation là một pha riêng, không phải vài câu if rải rác

Sau khi nạp cấu hình và parse CLI, script mới biết **các giá trị cuối cùng**. Đây là thời điểm xác thực:

~~~bash
validate_config() {
    if [[ -z "$ROOT" ]]; then
        printf 'Error: root must not be empty\n' >&2
        return 3
    fi

    case "$FILE_TYPE" in
        log|txt) ;;
        *)
            printf 'Error: --type must be log or txt\n' >&2
            return 2
            ;;
    esac

    if [[ ! -d "$ROOT" ]]; then
        printf 'Error: not a directory: <%s>\n' "$ROOT" >&2
        return 3
    fi

    return 0
}
~~~

Cấu trúc trên kiểm tra lần lượt:

1. Không để đường dẫn root rỗng trở thành một đường dẫn mặc định không dự định.
2. Giới hạn kiểu file vào **tập giá trị hợp lệ**; không cho đầu vào tùy ý chèn pattern vào `find`.
3. Xác minh root tồn tại và có dạng thư mục.
4. Trả mã lỗi thống nhất theo hợp đồng đã định.

`[[ -d "$ROOT" ]]` không đảm bảo mọi subtree có thể đọc, không đảm bảo root sẽ không thay đổi và không chứng minh script được phép ghi/xóa. Các lỗi quyền và I/O **phải được kiểm tra tại chính thao tác thực**, không chỉ ở giai đoạn validation.

### 9.1. Validation theo loại dữ liệu, không chỉ theo chuỗi

| Đầu vào | Ví dụ validation | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Directory | Khác rỗng, là thư mục, policy cho phép | Quét nhầm thư mục hoặc bị lỗi giữa chừng |
| Enum | Chỉ `log`/`txt` | Pattern không mong muốn |
| Số lượng | Số nguyên và giới hạn min/max | Vòng lặp vô hạn, cấp phát quá mức |
| Time window | Timestamp, timezone, thứ tự bắt đầu/kết thúc | Báo cáo sai khoảng thời gian |
| Destination path | Thư mục cha, quyền, ghi đè, symlink | Mất dữ liệu hoặc ghi sai đích |
| Command name | Đường dẫn executable được xác thực | PATH hijacking hoặc chạy nhầm công cụ |
| Secret | Có mặt nhưng không ghi ra log | Lộ thông tin nhạy cảm |

Một giá trị **đã parse thành công** chưa hẳn **hợp lệ để sử dụng**.

### 9.2. Biến đổi đường dẫn cần có chính sách

Một số script tự chuyển mọi pathname thành đường dẫn tuyệt đối. Việc đó có thể hữu ích nhưng cần hiểu:

- `pwd -P` trong Bash cho biết thư mục hiện tại theo đường dẫn vật lý ở những trường hợp phù hợp.
- `realpath` không sẵn trên mọi Unix tối thiểu và tùy chọn có thể khác nhau.
- Giải quyết symlink có thể đưa đường dẫn ra ngoài root dự kiến.
- Đường dẫn chứa dấu cách/newline phải được **quote khi sử dụng**, bất kể đã tuyệt đối hay chưa.
- Việc kiểm tra root tại một thời điểm không loại bỏ rủi ro đối tượng thay đổi sau đó (*TOCTOU*).

Trong ví dụ chỉ đọc, chúng ta giữ nguyên root theo ngữ nghĩa của CLI, không tự thực hiện phép chuẩn hóa rủi ro. Với script có tác động, cần bổ sung policy về root, mount, symlink và đích ghi.

## 10. Main: điều phối, không ôm tất cả chi tiết

Một hàm `main` tốt có thể đọc như một **kế hoạch thực thi**:

~~~bash
main() {
    load_config

    if parse_args "$@"; then
        :
    else
        local status=$?
        usage >&2
        return "$status"
    fi

    if [[ "$SHOW_HELP" == true ]]; then
        usage
        return 0
    fi

    if validate_config; then
        :
    else
        return $?
    fi

    run_inventory
}
~~~

Các bước rõ ràng:

1. **Load:** chọn mặc định và môi trường.
2. **Parse:** áp dụng yêu cầu CLI; nếu sai, phát usage error và dừng.
3. **Help:** hiển thị usage và dừng trước khi chạm filesystem.
4. **Validate:** chỉ cho phép tiếp tục khi cấu hình được chấp nhận.
5. **Run:** thực thi luồng nghiệp vụ và truyền status lên caller.

Ở đây dùng cấu trúc `if command; then ... else ... fi` thay vì giấu lỗi bằng `|| true`. Đặc biệt, lưu mã lỗi `$?` **ở nhánh else ngay sau command**, không sau một lệnh in hoặc một phép kiểm tra khác đã thay đổi status.

### 10.1. Không nhầm return với exit

- `return N` rời **function** và trả mã trạng thái cho caller.
- `exit N` chấm dứt shell/script trong ngữ cảnh tương ứng và đặt mã kết thúc.
- `"$@"` truyền **toàn bộ đối số vị trí** với ranh giới nguyên vẹn; `"$*"` ghép nhiều đối số thành một chuỗi.
- `$?` là trạng thái **câu lệnh gần nhất**, nên cần lưu ngay khi cần.
- `set -e` của Bash không phải một cơ chế bắt ngoại lệ đầy đủ: nhiều ngữ cảnh `if`, `while`, `&&`, `||`, subshell và function có quy tắc riêng; phải hiểu trước khi dựa vào nó.

Một pattern ổn định là **function trả status, entry point quyết định exit status**. Trong sản phẩm lớn, có thể tách `main` để kiểm thử hàm mà không tự kết thúc test runner.

## 11. Hàm nghiệp vụ: giữ nguyên ranh giới filename và trạng thái tìm kiếm

Giả sử main cần quét các tệp thường có đuôi `.log` hoặc `.txt`. Một phiên bản Bash chỉ đọc:

~~~bash
run_inventory() {
    local count=0
    local path=''

    if TEMP_FILE=$(mktemp); then
        :
    else
        printf 'Error: cannot create temporary file\n' >&2
        return 4
    fi

    # -name nhận pattern, nhưng Bash không glob vì được quote.
    if find "$ROOT" -type f -name "*.$FILE_TYPE" -print0 > "$TEMP_FILE"; then
        :
    else
        printf 'Error: directory scan incomplete\n' >&2
        return 4
    fi

    while IFS= read -r -d '' path; do
        if ! printf 'file=%q\n' "$path"; then
            printf 'Error: cannot write inventory output\n' >&2
            return 4
        fi
        count=$((count + 1))
    done < "$TEMP_FILE"

    printf 'count=%d\n' "$count" || return 4
}
~~~

Điểm thiết kế:

- `find -name "*.$FILE_TYPE"` nhận **một pattern** sau khi `FILE_TYPE` đã được giới hạn vào `log`/`txt`. Double quote ở đây ngăn **Bash globbing**, nhưng `find` vẫn tự áp dụng wildcard.
- `find -print0` phát mỗi pathname kết thúc bằng NUL, không phải newline.
- `IFS= read -r -d ''` của Bash giữ nguyên tên có dấu cách/newline.
- `printf '%q'` tạo dạng biểu diễn escaped để **xem bằng mắt**; đó không phải định dạng pathname để máy khác tự phân tích bằng cách split theo dòng.
- `TEMP_FILE` giữ tệp tạm có NUL. Ta chỉ đọc khi `find` đã kết thúc thành công, thay vì coi tập kết quả từng phần là hoàn chỉnh.
- `find` trả `0` nhưng không có file nào vẫn là **quét thành công với count 0**.
- Hàm chỉ đọc thông tin file và ghi báo cáo text; không xóa hay di chuyển file nguồn.

### 11.1. Vì sao không dùng find | while read ...?

~~~bash
# Không dùng cho filename tùy ý:
# find "$ROOT" -type f | while read path; do ...; done
~~~

Với tên file chứa newline, kiểu `read` tách dòng sẽ làm hỏng ranh giới. Cả cách viết `find ... -print0 | while ...` cũng cần xét **subshell** của vòng lặp trong Bash và trạng thái `find` bên trái pipeline.

Trong ví dụ trên, việc **tìm xong thành công rồi mới đọc tệp tạm** giúp phân biệt lỗi quét với danh sách trống. Cần bảo vệ quyền của tệp tạm, vì nó có thể chứa đường dẫn nhạy cảm.

### 11.2. Bảo toàn dữ liệu đầu ra cũng có giới hạn

Nếu pipeline cần dữ liệu machine-readable, dùng NUL cho pathname hoặc format có cấu trúc theo schema rõ ràng thay vì `file=%q`. Ví dụ, tên file có newline không phải một “dòng” một cách tự nhiên.

Dù đã có danh sách tệp, chúng có thể thay đổi giữa lúc quét và lúc đọc metadata hay ghi dữ liệu. Với thao tác cần tính nguyên tử/bảo mật cao, áp dụng handle/file descriptor hoặc transaction phù hợp; việc dùng `find` không tự loại bỏ rủi ro TOCTOU.

## 12. Cleanup: nơi dọn tài nguyên thuộc sở hữu script

Script mẫu tạo tệp tạm. Ta cần xác định **tài nguyên nào do script sở hữu và được phép dọn**:

~~~bash
TEMP_FILE=''

cleanup() {
    if [[ -n "$TEMP_FILE" ]]; then
        # Chỉ dọn tệp tạm do chính script tạo.
        rm -f -- "$TEMP_FILE" ||
            printf 'Warning: cannot remove temporary file\n' >&2
    fi
}
~~~

Không bao giờ xây cleanup như `rm -rf "$ROOT"/*` chỉ vì script đang xử lý root đó. Root là **nguồn dữ liệu của người dùng**, không phải tài nguyên tạm của script.

Khi script chạy như tiến trình riêng:

~~~bash
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
~~~

- `EXIT` yêu cầu gọi `cleanup` khi shell rời phiên thực thi theo quy tắc trap.
- `INT`, `TERM` được chuyển thành những mã exit thường dùng để biểu đạt tín hiệu tương ứng trong ví dụ, dẫn đến dọn dẹp qua `EXIT` trong trường hợp có thể.
- `SIGKILL` và crash mất điện không thể được trap bảo đảm.
- Trong script bị `source`, trap có thể ảnh hưởng đến shell của người gọi. Vì vậy cần định rõ **script dùng để chạy**, không mặc định là thư viện có thể source.
- Cleanup có thể thất bại; cần quyết định liệu cảnh báo dọn dẹp có ảnh hưởng tới thành công nghiệp vụ hay không.

### 12.1. Không giấu toàn bộ lỗi cleanup

Dùng `rm -f -- "$TEMP_FILE"` để dọn file cụ thể giúp hạn chế đối tượng bị tác động. Tuy nhiên, nếu nó thất bại do quyền hoặc I/O, thông điệp cảnh báo thích hợp hơn là nuốt mọi lỗi mà không có log. Ở môi trường xử lý dữ liệu nhạy cảm, việc để lại tệp tạm cũng là rủi ro cần ghi nhận và xử lý.

### 12.2. Chủ động quản lý vòng đời file tạm

`mktemp` là công cụ phổ biến trên Linux/macOS nhưng không phải mọi môi trường đều có cùng cú pháp và chính sách thư mục tạm. Trên các hệ Unix-like, công cụ này thường tạo file mới với quyền hạn chế; script nên thiết lập `umask 077` khi bảo mật pathname/log là yêu cầu. Tránh tự đặt tên kiểu `/tmp/report.$$` vì có thể tạo race/collision.

## 13. Ví dụ hoàn chỉnh: inventory-files.sh

Ví dụ sau là **một script Bash độc lập, chỉ đọc file nguồn**. Nó có cấu trúc load → parse → help → validate → run → cleanup, dùng mã thoát theo hợp đồng, và giữ nguyên ranh giới pathname khi quét. Nội dung này để thực hành trong một thư mục riêng; không cần và không được phép tạo thêm file trong phạm vi bài đang biên soạn.

~~~bash
#!/usr/bin/env bash

# Bash is required: arrays, [[ ]], read -d and printf %q.
set -u
set -o pipefail
umask 077

ROOT=''
FILE_TYPE=''
VERBOSE=false
SHOW_HELP=false
TEMP_FILE=''

usage() {
    cat <<'USAGE'
Usage: inventory-files.sh [--root DIR] [--type log|txt]
                          [--verbose] [--help]

Priority: CLI > INVENTORY_ROOT / INVENTORY_TYPE > defaults.
Defaults: root=./logs, type=log.
USAGE
}

log_verbose() {
    if [[ "$VERBOSE" == true ]]; then
        printf 'INFO: %s\n' "$*" >&2
    fi
}

load_config() {
    ROOT=${INVENTORY_ROOT-./logs}
    FILE_TYPE=${INVENTORY_TYPE-log}
}

parse_args() {
    while (( $# > 0 )); do
        case "$1" in
            --root)
                if (( $# < 2 )); then
                    printf 'Missing value: --root\n' >&2
                    return 2
                fi
                ROOT=$2
                shift 2
                ;;
            --type)
                if (( $# < 2 )); then
                    printf 'Missing value: --type\n' >&2
                    return 2
                fi
                FILE_TYPE=$2
                shift 2
                ;;
            --verbose)
                VERBOSE=true
                shift
                ;;
            --help)
                SHOW_HELP=true
                shift
                ;;
            --)
                shift
                if (( $# > 0 )); then
                    printf 'Positional arguments are not supported\n' >&2
                    return 2
                fi
                break
                ;;
            *)
                printf 'Unknown argument: %s\n' "$1" >&2
                return 2
                ;;
        esac
    done
    return 0
}

validate_config() {
    if [[ -z "$ROOT" ]]; then
        printf 'Root must not be empty\n' >&2
        return 3
    fi

    case "$FILE_TYPE" in
        log|txt) ;;
        *)
            printf 'Type must be log or txt\n' >&2
            return 2
            ;;
    esac

    if [[ ! -d "$ROOT" ]]; then
        printf 'Root is not a directory: <%s>\n' "$ROOT" >&2
        return 3
    fi
    return 0
}

cleanup() {
    if [[ -n "$TEMP_FILE" ]]; then
        rm -f -- "$TEMP_FILE" ||
            printf 'Warning: cannot remove temp file\n' >&2
    fi
}

run_inventory() {
    local count=0
    local path=''

    if TEMP_FILE=$(mktemp); then
        :
    else
        printf 'Cannot create temp file\n' >&2
        return 4
    fi

    log_verbose "Scanning root: $ROOT"

    if find "$ROOT" -type f -name "*.$FILE_TYPE" -print0 > "$TEMP_FILE"; then
        :
    else
        printf 'Scan failed or incomplete\n' >&2
        return 4
    fi

    while IFS= read -r -d '' path; do
        if ! printf 'file=%q\n' "$path"; then
            printf 'Cannot write inventory output\n' >&2
            return 4
        fi
        count=$((count + 1))
    done < "$TEMP_FILE"

    printf 'count=%d\n' "$count" || return 4
}

main() {
    load_config

    if parse_args "$@"; then
        :
    else
        local status=$?
        usage >&2
        return "$status"
    fi

    if [[ "$SHOW_HELP" == true ]]; then
        usage
        return 0
    fi

    if validate_config; then
        :
    else
        return $?
    fi

    run_inventory
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

main "$@"
exit $?
~~~

Script trên **không cần chạy để hiểu nội dung**. Khi thực hành, có thể đặt vào file `inventory-files.sh` trong một thư mục thử nghiệm và gọi `bash inventory-files.sh ...`. Nhớ rằng việc đọc danh sách file vẫn có thể thất bại nếu quyền truy cập đổi trong lúc chạy.

### 13.1. Điều gì xảy ra nếu người dùng nhập sai?

~~~bash
# Giả định script đã được tạo trong thư mục thử nghiệm.
bash inventory-files.sh --type pdf
bash inventory-files.sh --root
bash inventory-files.sh --unknown
~~~

Tất cả trường hợp trên được parser/validation phát hiện **trước khi chạy `find`**. Các code `2` và `3` được gán theo hợp đồng của script, không phải mã chuẩn bắt buộc cho mọi ứng dụng.

### 13.2. Cấu hình môi trường và CLI override

~~~bash
# Shell Bash; thay bằng thư mục thử nghiệm hiện có.
INVENTORY_ROOT='./logs' INVENTORY_TYPE=txt \
    bash inventory-files.sh --type log --verbose
~~~

`--type log` thắng giá trị `INVENTORY_TYPE=txt`. Nếu muốn sử dụng type từ môi trường, bỏ `--type` khỏi lời gọi. Các đường dẫn có dấu cách cần quote:

~~~bash
INVENTORY_ROOT='./demo logs' \
    bash inventory-files.sh --root './another logs' --type txt
~~~

Script truyền root qua `"$ROOT"`, không tách chuỗi tại dấu cách.

### 13.3. Nếu thư mục tên bắt đầu bằng dấu trừ?

Bash quote không làm một command ngoài ngừng phân tích option. Với pathname tương đối bắt đầu bằng dấu trừ, có thể cung cấp prefix `./`:

~~~bash
# Giả sử có directory thật tên -my-logs tại working directory.
bash inventory-files.sh --root './-my-logs'
~~~

Không dùng `--root '-my-logs'` rồi giả định mọi chương trình (`find` hoặc công cụ khác) sẽ coi giá trị bắt đầu bằng dấu trừ là pathname. Trong ví dụ, `find "$ROOT"` có thể diễn giải một đối số như thế là phần của biểu thức thay vì điểm bắt đầu, tùy triển khai. Việc dùng prefix hoặc đường dẫn tuyệt đối được xác minh giúp rõ ràng hơn.

### 13.4. Hạn chế có chủ đích của ví dụ

- Dựa trên Bash và `find -print0`, `mktemp`, `rm --` theo môi trường thường gặp; **không phải script POSIX `sh` thuần**.
- Không theo symlink thư mục theo chính sách mặc định phổ biến của `find`; không tự bảo đảm giới hạn qua mount point.
- Xuất `file=%q` để dễ kiểm tra bằng mắt trong Bash; không phải format JSON hay danh sách NUL machine-readable.
- Kết quả có thể rất lớn. Nếu không cần giữ đầy đủ danh sách trong file tạm, có thể sử dụng `find -exec ... {} +` cho công cụ đọc hoặc stream theo định dạng an toàn, đi kèm chính sách thu exit code.
- `trap` dọn file tạm best effort; không bảo đảm khi kill cưỡng bức hoặc sự cố host.
- Không tự động xóa dữ liệu nguồn. Muốn thêm thao tác thay đổi, cần giai đoạn preview, xác nhận phạm vi, kiểm tra symlink và idempotency.
- Không dùng `set -e` để lờ đi việc kiểm tra status: ví dụ **chủ động kiểm tra** những bước quan trọng, dễ quan sát nơi lỗi xuất hiện.
## 14. PowerShell có cấu trúc tương tự nhưng tham số được khai báo

PowerShell hỗ trợ **parameter binding** với `param(...)`, kiểu dữ liệu, validation attributes và common parameters. Vì vậy script PowerShell không cần tự viết `while/case/shift` cho các tham số cơ bản như Bash.

Một bố cục gợi ý:

~~~powershell
<#
.SYNOPSIS
    Mô tả chức năng script.
.PARAMETER Root
    Thư mục cần xử lý.
#>
[CmdletBinding()]
param(
    [string] $Root,
    [string] $Type
)

# 1. Resolve config from CLI/environment/defaults.
# 2. Validate selected values.
# 3. Run the main task inside try/catch.
# 4. Emit data on Success, diagnostics on other streams.
# 5. Set exit status at the script/process boundary.
~~~

`[CmdletBinding()]` giúp script dùng common parameters như `-Verbose`, `-Debug`, `-ErrorAction` khi phù hợp. `param(...)` phải nằm ở vị trí cú pháp hợp lệ gần đầu script, sau phần comment/help và attribute tương ứng, không tùy tiện chèn statement thực thi trước nó.

### 14.1. Tham số có tên, kiểu và cờ switch

~~~powershell
function Show-SampleParameters {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [ValidateNotNullOrEmpty()]
        [string] $Root,

        [ValidateSet('log', 'txt')]
        [string] $Type = 'log',

        [switch] $IncludeHidden
    )

    [pscustomobject]@{
        Root          = $Root
        Type          = $Type
        IncludeHidden = $IncludeHidden.IsPresent
    }
}

Show-SampleParameters -Root './my logs' -Type log
~~~

`[Parameter(Mandatory)]` yêu cầu một tham số, `[ValidateSet]` giới hạn giá trị, còn `[switch]` đại diện cờ boolean. Trên host tương tác, parameter bắt buộc chưa được truyền có thể dẫn đến lời nhắc; job CI nên cung cấp tham số đầy đủ và kiểm tra lỗi rõ ràng.

Khi PowerShell cần tính đến **giá trị rỗng có chủ đích**, hãy phân biệt “caller không truyền parameter” với “caller truyền một chuỗi rỗng”. Binder và validation có thể từ chối empty trước khi body của function chạy.

### 14.2. Log chẩn đoán không được lẫn vào dữ liệu

~~~powershell
function Get-CalculatedValue {
    [CmdletBinding()]
    param([int] $Count)

    Write-Verbose "Processing count=$Count"
    $Count * 2
}

Get-CalculatedValue -Count 3 -Verbose |
    Measure-Object
~~~

Đối tượng dữ liệu đi qua **Success stream**; Verbose thuộc luồng `4`. Trong Bash, script thường dùng stderr (`>&2`) cho log. Dù là shell nào, cần giữ output chính ổn định để bước tiếp theo không phải “lọc các dòng Processing...” trước khi parse.

## 15. PowerShell: chỉ áp dụng environment khi CLI không cung cấp

`$PSBoundParameters` chứa những parameter đã được bind bằng lời gọi. Ví dụ:

~~~powershell
[CmdletBinding()]
param(
    [string] $Root,
    [string] $Type
)

if (-not $PSBoundParameters.ContainsKey('Root')) {
    if (Test-Path Env:INVENTORY_ROOT) {
        $Root = $env:INVENTORY_ROOT
    }
    else {
        $Root = './logs'
    }
}

if (-not $PSBoundParameters.ContainsKey('Type')) {
    if (Test-Path Env:INVENTORY_TYPE) {
        $Type = $env:INVENTORY_TYPE
    }
    else {
        $Type = 'log'
    }
}
~~~

Quy tắc vẫn là **CLI > environment > default**. Nếu người gọi truyền `-Root ''`, parameter đã được bind và không nên âm thầm đổi thành giá trị mặc định; validation sẽ phản hồi.

Một số runtime/OS có khác biệt khi gán giá trị rỗng cho environment variable: chuỗi rỗng có thể bị xem là đã xóa biến. Khi chính sách phân biệt unset/empty quan trọng, cần kiểm tra thực tế trên phiên bản PowerShell và hệ điều hành đích.

### 15.1. $PSScriptRoot khác Get-Location

Trong một script PowerShell, `$PSScriptRoot` thường tham chiếu thư mục chứa script, còn `Get-Location` phản ánh **working directory** của session.

~~~powershell
# Bên trong .ps1:
$configPath = Join-Path -Path $PSScriptRoot -ChildPath 'settings.json'
~~~

`'./settings.json'` lại thường tương đối với working directory. Cần ghi rõ script chọn chính sách nào; không tự đổi CWD toàn session chỉ để một file “tình cờ được tìm thấy”.

### 15.2. Đọc cấu hình không đồng nghĩa thực thi file cấu hình

Dot-source `. ./settings.ps1` chạy **PowerShell code** và có thể thay đổi scope hiện tại. Nếu chỉ muốn dữ liệu, dùng định dạng có schema và parser phù hợp, chẳng hạn JSON với `Get-Content -Raw | ConvertFrom-Json`, cùng validation và chính sách quyền truy cập.

Không dùng `Invoke-Expression` để đánh giá nội dung file config không tin cậy. Ngay cả JSON được parse thành object cũng cần được kiểm tra kiểu, trường bắt buộc và phạm vi giá trị.

## 16. PowerShell: validation rồi mới chạy luồng chính

Một advanced function validation:

~~~powershell
function Assert-InventoryConfig {
    [CmdletBinding()]
    param(
        [AllowEmptyString()]
        [string] $Root,

        [AllowEmptyString()]
        [string] $Type
    )

    if ([string]::IsNullOrWhiteSpace($Root)) {
        throw [System.ArgumentException]::new(
            'Root must not be empty'
        )
    }

    if ($Type -cnotin @('log', 'txt')) {
        throw [System.ArgumentException]::new(
            'Type must be log or txt'
        )
    }

    if (-not (Test-Path -LiteralPath $Root -PathType Container `
        -ErrorAction Stop)) {
        throw [System.IO.DirectoryNotFoundException]::new(
            "Directory does not exist: $Root"
        )
    }
}
~~~

`[AllowEmptyString()]` cho phép trường hợp empty string đi vào function để **validation tự tạo lỗi với thông điệp nghiệp vụ**. Null/empty và binder có những quy tắc riêng; thử trên runtime đích nếu cần phân biệt chính xác các trường hợp.

Sử dụng trong luồng chính:

~~~powershell
try {
    Assert-InventoryConfig -Root $Root -Type $Type

    Write-Verbose "Scanning: $Root"

    $items = @(
        Get-ChildItem -LiteralPath $Root -Recurse -File -Force `
            -Filter "*.$Type" -ErrorAction Stop
    )

    foreach ($item in $items) {
        [pscustomobject]@{
            FullName = $item.FullName
            Bytes    = $item.Length
        }
    }
}
catch {
    Write-Error "Inventory failed: $($_.Exception.Message)" `
        -ErrorAction Continue
    throw
}
~~~

`-ErrorAction Stop` giúp lỗi non-terminating phù hợp của `Get-ChildItem` chuyển vào `catch`. Trong advanced function dùng như thư viện, `throw` phù hợp để caller quyết định cách phản ứng; không nên gọi `exit` sâu trong hàm tái sử dụng.

**Rủi ro dữ liệu từng phần:** nếu function phát một số đối tượng trước khi lỗi xảy ra, consumer đã có thể nhận một phần kết quả. Khi nghiệp vụ yêu cầu “quét đủ rồi mới công bố”, hãy thu kết quả/kiểm tra hoàn tất trước khi phát hoặc dùng quy trình staging/commit.

## 17. Ví dụ hoàn chỉnh: inventory-files.ps1

Script PowerShell dưới đây chỉ quét và trả đối tượng metadata, **không sửa file nguồn**. Nó được thiết kế để chạy như một script trong PowerShell process riêng, phục vụ ví dụ về exit code. Đối với thư viện tái sử dụng, hãy thiết kế function không gọi `exit`.

~~~powershell
<#
.SYNOPSIS
    Report .log or .txt files in a directory.
.DESCRIPTION
    CLI parameters override INVENTORY_ROOT and INVENTORY_TYPE.
    Defaults: Root=./logs, Type=log.
.PARAMETER Root
    Directory to scan recursively.
.PARAMETER Type
    Extension: log or txt.
#>
[CmdletBinding()]
param(
    [string] $Root,
    [string] $Type
)

# Stage 1: config resolution.
if (-not $PSBoundParameters.ContainsKey('Root')) {
    if (Test-Path Env:INVENTORY_ROOT) {
        $Root = $env:INVENTORY_ROOT
    }
    else {
        $Root = './logs'
    }
}

if (-not $PSBoundParameters.ContainsKey('Type')) {
    if (Test-Path Env:INVENTORY_TYPE) {
        $Type = $env:INVENTORY_TYPE
    }
    else {
        $Type = 'log'
    }
}

try {
    # Stage 2: validation.
    if ([string]::IsNullOrWhiteSpace($Root)) {
        throw [System.ArgumentException]::new(
            'Root must not be empty'
        )
    }

    if ($Type -cnotin @('log', 'txt')) {
        throw [System.ArgumentException]::new(
            'Type must be log or txt'
        )
    }

    if (-not (Test-Path -LiteralPath $Root -PathType Container `
        -ErrorAction Stop)) {
        throw [System.IO.DirectoryNotFoundException]::new(
            "Directory does not exist: $Root"
        )
    }

    # Stage 3: main work.
    Write-Verbose "Scanning root: $Root"

    $files = @(
        Get-ChildItem -LiteralPath $Root -Recurse -File -Force `
            -Filter "*.$Type" -ErrorAction Stop
    )

    # Stage 4: Success stream carries data objects only.
    foreach ($file in $files) {
        [pscustomobject]@{
            FullName = $file.FullName
            Bytes    = $file.Length
        }
    }

    Write-Verbose "Matched $($files.Count) files"
    exit 0
}
catch [System.ArgumentException] {
    Write-Error "Invalid parameter: $($_.Exception.Message)" `
        -ErrorAction Continue
    exit 2
}
catch [System.IO.DirectoryNotFoundException] {
    Write-Error "Invalid directory: $($_.Exception.Message)" `
        -ErrorAction Continue
    exit 3
}
catch {
    Write-Error "Scan failed: $($_.Exception.Message)" `
        -ErrorAction Continue
    exit 4
}
~~~

Bốn giai đoạn tương ứng với Bash: chọn nguồn cấu hình → validation → quét dữ liệu → công bố kết quả. `Get-ChildItem -LiteralPath` tránh diễn giải ký tự wildcard trong tên root; `-Filter` vẫn là **pattern lọc** do FileSystem provider xử lý. Lệnh `-Force` giúp bao gồm các mục ẩn theo quy tắc provider, nhưng không vượt quyền truy cập.

### 17.1. Cách chạy và lấy mã thoát

Ví dụ sau chỉ chạy khi file `inventory-files.ps1` đã được lưu riêng trong thư mục thử nghiệm và `pwsh` có sẵn:

~~~powershell
& pwsh -NoProfile -File './inventory-files.ps1' `
    -Root './demo logs' -Type log -Verbose

$exitCode = $LASTEXITCODE
"Exit code: $exitCode"
~~~

Trên Windows PowerShell 5.1, executable thường là `powershell.exe` thay vì `pwsh`.

`exit` ở script minh họa quyết định mã trạng thái tại ranh giới script/process. Không dán các dòng `exit` ở top-level của terminal tương tác vì có thể làm đóng phiên; hàm/module tái sử dụng nên báo lỗi bằng `throw` hoặc trả kết quả để caller tự quyết định exit.

### 17.2. PowerShell pipeline object khác process stdout

Khi PowerShell cmdlet phát `[pscustomobject]`, các lệnh cùng session nhận đối tượng có kiểu/thuộc tính. Nhưng nếu chạy script thông qua `pwsh -File` từ process khác, bên ngoài nhận **stdout dạng text/byte**, không có object PowerShell sống đi qua ranh giới process.

Với máy đọc và yêu cầu liên thông giữa các process, phải chọn hợp đồng serialization (JSON, CSV, NUL pathname hoặc protocol), xác định encoding và không để chẩn đoán trộn vào dữ liệu.

### 17.3. Hai script cùng cấu trúc nhưng không giống 100% về matching

Bash ví dụ dùng `find -name`, PowerShell dùng FileSystem provider `-Filter`. Case sensitivity, dotfile/hidden, symbolic link, việc đi qua mount point và rule pattern có thể khác giữa OS/version. Bài học ở đây là **tổ chức cấu hình, tham số, kiểm tra và main**, không giả định kết quả liệt kê file của hai runtime giống hệt nhau trên mọi máy.

## 18. Cấu hình bổ sung: file, schema và quyền truy cập

Khi script còn nhỏ, cấu hình mặc định và biến môi trường thường đã đủ. Khi cần file cấu hình, nên chọn **thứ tự ưu tiên rõ ràng** và phân biệt dữ liệu với mã lệnh:

~~~text
Defaults < Config file < Environment < CLI
                          độ ưu tiên tăng dần
~~~

Đây chỉ là một chính sách gợi ý; ứng dụng có thể dùng thứ tự khác nếu được tài liệu hóa và kiểm thử. Đừng thay đổi precedence một cách âm thầm giữa các phiên bản.

Một file JSON có schema đơn giản:

~~~json
{
  "root": "./logs",
  "type": "log",
  "verbose": false
}
~~~

Sau khi parser đọc file, còn phải xác minh:

- `root` có phải chuỗi hợp lệ, khác rỗng và nằm trong phạm vi được phép?
- `type` có thuộc tập `log`/`txt` không?
- `verbose` có thực sự là boolean, không phải chuỗi `"yes"`?
- Có chấp nhận những trường không biết đến không?
- Nếu file bị thiếu/hỏng, script dùng mặc định hay báo lỗi?
- File config có quyền phù hợp và không chứa secret bị log ra ngoài không?

Không `source` file shell hoặc dot-source file PowerShell không tin cậy chỉ để lấy cấu hình; hai thao tác đó **thực thi code**. Không dùng `eval` hoặc `Invoke-Expression` để parse dữ liệu.

### 18.1. Chốt cấu hình một lần trước main

Một khi config đã được giải quyết, nên truyền những giá trị cuối cùng vào main hoặc các function nghiệp vụ, không liên tục đọc lại file/env sau mỗi bước. Nếu cần **hot reload**, đó là một tính năng riêng phải có version, validation, đồng bộ và quy tắc áp dụng.

Chỉ ghi log **nguồn cấu hình** khi cần hỗ trợ, ví dụ “ROOT do CLI cung cấp”; tránh in giá trị secret hay toàn bộ file config vào Verbose hoặc CI log.

## 19. Tách xử lý giá trị khỏi thao tác I/O

Một tổ chức dễ kiểm thử thường có:

1. **Hàm logic thuần:** nhận giá trị, trả kết quả, không đọc/ghi dữ liệu ngoài.
2. **Hàm truy cập hệ thống:** thao tác filesystem, gọi executable hoặc ghi log.
3. **Main/orchestrator:** quyết định thứ tự, validation và xử lý lỗi.

Ví dụ kiểm tra enum trong Bash:

~~~bash
is_allowed_type() {
    case "$1" in
        log|txt) return 0 ;;
        *)       return 1 ;;
    esac
}

if is_allowed_type log; then
    printf 'Allowed\n'
fi
~~~

Tương đương trong PowerShell:

~~~powershell
function Test-AllowedType {
    param([string] $Type)

    return ($Type -cin @('log', 'txt'))
}

Test-AllowedType 'log'
Test-AllowedType 'pdf'
~~~

Ở Bash, `return` thường biểu thị **mã trạng thái** của function. Trong PowerShell, `return expression` đưa giá trị ra **Success stream** và rời function; không được coi một boolean trên pipeline là exit code của một executable.

### 19.1. Giảm phụ thuộc biến toàn cục

Bash example trong bài dùng `ROOT` và `FILE_TYPE` cấp script để dễ học, nhưng chương trình lớn nên nhận dependency qua tham số:

~~~bash
scan_files() {
    local root=$1
    local type=$2

    # Caller đã validate; vẫn cần kiểm tra exit code khi sử dụng.
    find "$root" -type f -name "*.$type" -print0
}
~~~

Trong PowerShell:

~~~powershell
function Get-FileSample {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Root
    )

    Get-ChildItem -LiteralPath $Root -File -ErrorAction Stop |
        Select-Object -First 5 FullName, Length
}
~~~

Hàm có dependency tường minh dễ thay root bằng thư mục thực hành khi kiểm thử, đồng thời tránh đọc environment ở mọi tầng của ứng dụng.

## 20. Hợp đồng đầu ra, lỗi và mã thoát

Một script cần xác định cả dữ liệu lẫn trạng thái:

| Loại | Bash | PowerShell |
| --- | --- | --- |
| Dữ liệu chính | stdout (`1`) | Success stream (`1`), thường là đối tượng |
| Chẩn đoán và lỗi | stderr (`2`) | Error/Warning/Verbose/Debug/Information |
| Trạng thái lệnh | Exit status, xem qua `$?` | `$?`, `$LASTEXITCODE` cho native, terminating error, exit code tại ranh giới process |
| Dọn dẹp | `trap`, code chủ động | `finally`, `Dispose()`, cleanup function |

Bash:

~~~bash
if some_command; then
    printf 'Command completed\n'
else
    status=$?
    printf 'Failed with code %d\n' "$status" >&2
    return "$status"  # Khi ở bên trong function.
fi
~~~

Chú ý: `status=$?` phải ở **ngay nhánh else sau command**; lệnh nào được chạy xen giữa có thể thay đổi `$?`.

PowerShell gọi executable native:

~~~powershell
& git --version
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    throw "git failed with exit code $nativeCode"
}
~~~

`$LASTEXITCODE` không phải trạng thái phổ quát cho mọi cmdlet. Đối với cmdlet PowerShell, lỗi non-terminating có thể cần `-ErrorAction Stop` để đưa vào `try/catch`. `Write-Warning` và redirection không tự biến thành lỗi dừng.

### 20.1. Không công bố thành công khi còn lỗi chưa kiểm tra

Một lệnh có thể xuất một số kết quả rồi thất bại ở nửa sau, đặc biệt khi quét filesystem. Nếu main in “completed” chỉ vì có vài dòng stdout, caller có thể tin một báo cáo **không đầy đủ**.

Với workflow nghiêm ngặt, tách **thu thập và kiểm tra** khỏi **công bố hoặc commit**. Với workflow chấp nhận kết quả từng phần, cần đưa ra trường trạng thái như `Complete=false` hoặc số lượng lỗi, không âm thầm ghi `count=0` khi quét không xong.

## 21. Cleanup và trạng thái thất bại có thể dự đoán

| Tình huống | Hành vi nên chọn |
| --- | --- |
| Option thiếu giá trị | Usage error, main không chạy |
| Root không tồn tại | Input error, không quét |
| Không có file khớp | Thành công count 0 theo hợp đồng ví dụ |
| Không đọc được một subtree bắt buộc | Runtime error, không tuyên bố quét đủ |
| Không tạo được tệp tạm | Runtime error, không bắt đầu phụ thuộc tệp đó |
| Nhận tín hiệu dừng | Dọn best effort và trả trạng thái thích hợp |
| Native command exit nonzero | Xử lý theo hợp đồng CLI đích |
| File bị thay đổi sau validation | Phát hiện và xử lý lỗi ở bước đọc/thao tác thực |

`set -e` của Bash có nhiều ngoại lệ ngữ cảnh (`if`, `&&`, `||`, function, pipeline). Nó không phải một hệ thống `try/catch` tổng quát. `$ErrorActionPreference = 'Stop'` của PowerShell cũng không bảo đảm mọi executable native trả nonzero sẽ tự tạo terminating exception.

### 21.1. Cleanup không phải rollback

`trap cleanup EXIT` hay `finally { ... }` giúp dọn tài nguyên **script sở hữu**, nhưng không tự phục hồi dữ liệu đã ghi dở. Với thao tác có tác động, cân nhắc staging, atomic rename nếu phù hợp, transaction, retry có giới hạn và idempotency.

Không để một function cleanup xóa cả root dữ liệu chỉ vì script đang xử lý root đó. Tệp tạm, handle hoặc lock do script tạo phải có vòng đời rõ ràng.

## 22. Kiểm thử theo từng tầng

| Tầng | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Config | Không có env/CLI | Dùng defaults |
| Config | Chỉ env có giá trị | Dùng env |
| Config | CLI override env | CLI thắng |
| Config | Giá trị được đặt rỗng | Validation báo lỗi theo chính sách |
| Parser | `--root` thiếu value | Usage error |
| Parser | Option lạ | Usage error |
| Parser | `--help` | In usage, không quét |
| Validation | Type là `pdf` | Bị từ chối trước main |
| Validation | Root không phải directory | Input error |
| Main | Không có match | count=0, exit 0 |
| Main | Path có dấu cách/newline | Không bị tách sai |
| Main | Subtree thiếu quyền | Không công bố kết quả quét đủ |
| Main | File đổi trong lúc quét | Chính sách lỗi/partial rõ |
| Cleanup | Lỗi sau khi tạo tệp tạm | Không dọn nhầm file nguồn |
| Exit | Lỗi parser/IO | Trả mã theo hợp đồng |

Có thể tạo một thư mục riêng để thử nghiệm Bash:

~~~bash
lab=$(mktemp -d) || exit 1

mkdir -p "$lab/subdir"
touch "$lab/app.log" "$lab/server error.log"
touch "$lab/subdir/old.log" "$lab/report[final].txt"

# Chỉ chạy nếu inventory-files.sh đã được tạo để thực hành.
bash inventory-files.sh --root "$lab" --type log --verbose
~~~

Không chạy các bài thử có khả năng xóa/di chuyển trên dữ liệu thật. Sau thực hành, chỉ dọn thư mục do chính mình tạo khi đã xác minh đường dẫn và nội dung.

Phân biệt ba loại kiểm thử:

- **Unit test:** kiểm tra `validate_config` hoặc `Test-AllowedType` mà không cần filesystem thật.
- **Integration test:** chạy trên thư mục thử với file ẩn, tên có khoảng trắng, đường dẫn sai và I/O lỗi.
- **Contract test:** đo stdout/stderr, kiểu dữ liệu PowerShell, exit code, JSON/encoding và hành vi không có match.

## 23. Những anti-pattern cần tránh

| Cách làm dễ mắc | Hậu quả | Phương án tốt hơn |
| --- | --- | --- |
| Gọi `rm`, `mv` hoặc ghi file ngay đầu script | Side effect xảy ra trước khi validation | Resolve/parse/validate rồi mới main |
| Đọc `$1` ngay dưới `set -u` khi có thể thiếu | Lỗi khó hiểu | Kiểm tra `$#` và hợp đồng parser |
| Mở rộng `$ROOT` không quote | Tách pathname hoặc glob ngoài ý muốn | `"$ROOT"` |
| Dùng `eval "command $args"` | Dữ liệu có thể trở thành code shell | Bash array, `"$@"`, tham số tường minh |
| Source/dot-source cấu hình không tin cậy | Thực thi code không mong muốn | Định dạng dữ liệu và parser |
| Lưu mọi đối số vào một chuỗi rồi split | Mất chuỗi rỗng/đường dẫn chứa whitespace | Mảng argv hoặc parameter binder |
| In log “Processing...” ra stdout | Làm nhiễm dữ liệu cho `jq`/JSON/CSV | stderr hoặc Verbose/Information |
| Đọc lại env ở mọi function | Kết quả không nhất quán trong một lần chạy | Resolve config một lần |
| Chỉ dùng `set -e` thay mọi bước kiểm tra | Có thể bỏ sót lỗi trong ngữ cảnh đặc biệt | Check status của bước bắt buộc |
| Catch lỗi rồi chỉ `Write-Warning` | Job có thể báo thành công giả | Rethrow hoặc đặt exit code |
| Gọi `exit` ở function library | Caller mất quyền điều khiển luồng lỗi | `return`/`throw` |
| Dùng tên temp dự đoán như `/tmp/report.$$` | Collision/race hoặc lộ dữ liệu | `mktemp`/API tệp tạm an toàn |
| Cleanup xóa tất cả root dữ liệu | Có thể mất dữ liệu người dùng | Chỉ dọn tài nguyên script tạo |
| In “Success” khi còn bước chưa xong | Downstream dùng dữ liệu từng phần | Chờ kiểm tra hoàn tất rồi mới công bố |
| Xử lý mọi trường hợp không match như lỗi | Job không ổn định với dữ liệu trống | Quy tắc “empty vs failed” rõ ràng |

## 24. Bài tập thực hành

### Bài tập 1 — Xác định thứ tự ưu tiên

Một script có mặc định `ROOT=./logs`, môi trường `INVENTORY_ROOT=./old-logs` và CLI `--root './new logs'`. Root cuối cùng là gì?

**Đáp án:** `./new logs` nếu policy là **CLI > environment > default**. Dấu cách trong `./new logs` là dữ liệu của pathname; khi truyền sang command phải quote.

### Bài tập 2 — Unset và empty không giống nhau

So sánh:

~~~bash
unset INVENTORY_ROOT
root=${INVENTORY_ROOT-./logs}
printf '<%s>\n' "$root"

INVENTORY_ROOT=''
root=${INVENTORY_ROOT-./logs}
printf '<%s>\n' "$root"
~~~

**Đáp án:** lần đầu dùng `./logs`; lần sau cho chuỗi rỗng vì biến đã được đặt. Validation nên từ chối root rỗng thay vì tự quét CWD theo một cách không được yêu cầu.

### Bài tập 3 — Parser thiếu tham số

Nếu gọi `inventory-files.sh --root`, tại sao `parse_args` phải kiểm tra `$# < 2` trước khi dùng `$2`?

**Định hướng:** khi không có giá trị, tham số vị trí thứ hai không tồn tại, đặc biệt dưới `set -u` có thể gây lỗi khó hiểu; parser phải trả usage error và không chạy main.

### Bài tập 4 — Tách log khỏi data

Function PowerShell sau có lỗi thiết kế gì?

~~~powershell
function Get-ReportBad {
    'Processing input...'
    [pscustomobject]@{ Count = 3 }
}

Get-ReportBad | ConvertTo-Json
~~~

**Đáp án:** dòng `Processing input...` cũng phát trên **Success stream**, bị serializer coi là dữ liệu. Chuyển nó sang `Write-Verbose` hoặc `Write-Information`, để Success chỉ chứa object nghiệp vụ.

### Bài tập 5 — Vẽ luồng chính

Với script có `load_config`, `parse_args`, `validate_config`, `run_inventory`, hãy viết pseudocode cho `main` sao cho:

1. `--help` in trợ giúp rồi thoát 0;
2. Tham số sai trả code 2;
3. Root sai trả code 3;
4. Main chỉ chạy sau validation;
5. Lỗi quét trả code 4.

**Đáp án định hướng:** lần lượt load → parse → xử lý help → validate → run, và truyền mã lỗi về entry point, không giấu status bằng một lệnh `echo` cuối script.

### Bài tập 6 — File có newline

Vì sao `files=$(find "$ROOT" -type f)` rồi `for f in $files` không phù hợp nếu tên tệp có dấu cách/newline?

**Định hướng:** command substitution tạo một chuỗi, tách từ theo `IFS` và glob có thể làm mất ranh giới. Dùng `find -print0` + `read -r -d ''` hoặc `find -exec ... {} +` trong runtime phù hợp.

### Bài tập 7 — Chọn mã thoát

Script quét hoàn tất và không thấy file `.log`; một lần khác không thể đọc subtree vì bị từ chối quyền. Hai trường hợp có cùng exit code không?

**Đáp án:** không nên nếu contract yêu cầu kết quả đầy đủ. Trường hợp không match nhưng quét thành công có thể trả `0`; lỗi quét trả mã khác 0, ví dụ `4` trong bài.

### Bài tập 8 — PowerShell với tham số rỗng

Nếu môi trường có `INVENTORY_ROOT=./logs` nhưng người gọi truyền `-Root ''`, tại sao không nên chỉ viết:

~~~powershell
if (-not $Root) {
    $Root = $env:INVENTORY_ROOT
}
~~~

**Định hướng:** biểu thức trên không phân biệt `Root` chưa được truyền với tham số được truyền **có chủ đích nhưng rỗng**. Dùng `$PSBoundParameters.ContainsKey('Root')` để quyết định nguồn, sau đó validation rỗng.

### Bài tập 9 — Cleanup khi lỗi

Một script tạo tệp tạm rồi gặp lỗi quét. Nêu cấu trúc bảo đảm tệp tạm được dọn trong những trường hợp script có thể xử lý.

**Định hướng:** Bash `trap cleanup EXIT` với biến lưu pathname temp do chính script tạo; PowerShell `try/finally`/`Dispose()`. Không bảo đảm với `SIGKILL` hoặc host sập, và không được dọn nhầm root của người dùng.

### Bài tập 10 — Kiểm tra full workflow

Hãy lập bảng kiểm thử cho một script chỉ đọc file `.txt`: không có input, input sai, path chứa dấu cách, path bắt đầu bằng dấu trừ, file ẩn, subtree không đủ quyền, kết quả 0 tệp, helper command không tồn tại.

**Định hướng:** kiểm tra parser, validation, quoting, chính sách file ẩn/symlink, báo lỗi và mã thoát. Xem kết quả ở phía chương trình nhận, không chỉ nhìn những dòng in ra terminal.

## 25. Checklist trước khi phát hành script

- [ ] Script có **một hợp đồng CLI** rõ ràng và cú pháp `--help`/`Get-Help`?
- [ ] Tôi đã xác định thứ tự ưu tiên **defaults, config file, env, CLI**?
- [ ] Giá trị **unset** và **empty** được xử lý theo chính sách đã ghi?
- [ ] Working directory và thư mục chứa script có được phân biệt?
- [ ] Mọi tham số được parse và validation **trước thao tác I/O quan trọng**?
- [ ] ROOT, FILE_TYPE và các enum có tập giá trị hợp lệ, không nhận pattern tùy ý?
- [ ] Biến Bash dùng trong pathname được quote, danh sách argv dùng `"$@"` hoặc mảng?
- [ ] PowerShell dùng named parameter và `-LiteralPath` khi xử lý pathname literal?
- [ ] `main` điều phối các function có trách nhiệm cụ thể, không ôm mọi logic?
- [ ] Dữ liệu chính và thông báo chẩn đoán không lẫn nhau trên stdout/Success stream?
- [ ] Mã thoát hoặc terminating error phản ánh **kết quả thực**, không chỉ việc in thông điệp?
- [ ] Không có match được phân biệt với **quét lỗi hoặc kết quả chưa đầy đủ**?
- [ ] Tệp tạm, handle và lock được cleanup theo đúng quyền sở hữu?
- [ ] Script có giới hạn về số lượng file, độ lớn argv, memory và thời gian chạy?
- [ ] Đã xét file có khoảng trắng/newline, wildcard literal, symlink và tên bắt đầu bằng `-`?
- [ ] Không có `eval`, `Invoke-Expression` hoặc source config không tin cậy?
- [ ] Secret không được in ra log, command line hay file artifact không bảo vệ?
- [ ] Các bước thay đổi dữ liệu, nếu có, phải có preview, kiểm tra phạm vi và chính sách ghi đè?
- [ ] Có test cho **success, zero-match, usage error, validation error và runtime error**?
- [ ] Script đã được thử trên đúng Bash/PowerShell version và OS mục tiêu?

**Tóm lại:** một script dễ bảo trì nên biến đầu vào mơ hồ thành **cấu hình cuối cùng đã kiểm tra**, rồi mới chạy **luồng chính** có hợp đồng kết quả rõ ràng. Bash có thể dùng `load_config → parse_args → validate_config → main` với `"$@"`, quoting, status và `trap`. PowerShell dùng `param(...)`, `$PSBoundParameters`, pipeline đối tượng và `try/catch/finally`. Dù chọn shell nào, hãy tách **dữ liệu, chẩn đoán và trạng thái**, chỉ công bố thành công khi toàn bộ bước bắt buộc đã hoàn tất, và dọn đúng những tài nguyên mà script sở hữu.
