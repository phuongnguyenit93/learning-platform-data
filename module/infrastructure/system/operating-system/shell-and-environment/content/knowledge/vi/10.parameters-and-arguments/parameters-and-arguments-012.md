# Kiểm tra đầu vào trước khi gọi chương trình khác

Một script nhận tên tệp, số lần thử, chế độ hoạt động hoặc tên máy chủ rồi gọi một chương trình khác. Nếu không kiểm tra các đầu vào đó, script có thể truyền **sai số lượng đối số**, chọn nhầm file, hiểu tên file là **tùy chọn lệnh**, chạy sai executable hoặc vô tình cho dữ liệu trở thành **cú pháp shell**. Trên thực tế, **quá trình kiểm tra dữ liệu** và **cách truyền dữ liệu an toàn** phải đi cùng nhau; kiểm tra regex không thay thế quoting, và quoting không chứng minh dữ liệu hợp lệ.

Bài thuộc chương **Tham số và đối số** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là xây dựng quy trình kiểm tra rõ ràng trước khi gọi tiến trình ngoài, đặc biệt qua Bash, PowerShell và Windows CMD. Kiến thức này gắn liền với shell, đường dẫn, quoting, biến môi trường, PATH, pipeline, mã thoát và viết script tự động hóa có thể kiểm tra, hạn chế tác động ngoài ý muốn.

## 1. Phân biệt tham số, đối số và đầu vào

**Tham số (parameter)** là tên hoặc vị trí mà một lệnh/script khai báo để nhận dữ liệu; **đối số (argument)** là giá trị thực được cung cấp khi gọi. Chẳng hạn trong:

```bash
./check-log.sh 'ERROR: disk' './logs/app 01.log'
```

- `./check-log.sh` là chương trình được gọi.
- `'ERROR: disk'` là đối số thứ nhất, chứa dấu cách nhưng vẫn **một đối số** nhờ quoting.
- `'./logs/app 01.log'` là đối số thứ hai, cũng là một giá trị đơn.
- Trong Bash script, hai giá trị tương ứng `$1` và `$2`; `$#` bằng `2`.

**Đầu vào** không chỉ có positional arguments: script còn có thể nhận **option** (`--mode`), biến môi trường, stdin, file cấu hình hoặc dữ liệu từ pipeline. Mỗi nguồn cần được hiểu theo một **hợp đồng đầu vào** riêng.

| Thuộc tính cần xác định | Ví dụ hợp đồng |
| --- | --- |
| Số lượng | Chính xác hai đối số: mẫu tìm và tên file. |
| Bắt buộc hay tùy chọn | `--mode` có giá trị mặc định `test`; file là bắt buộc. |
| Kiểu/cú pháp | `count` là số nguyên dương; `mode` nằm trong `dev`, `test`, `prod`. |
| Phạm vi | `count` từ 1 đến 10, độ dài chuỗi không vượt giới hạn ứng dụng. |
| Ý nghĩa | File phải tồn tại, có thể đọc; ứng dụng có quyền xử lý file đó. |
| Cách gọi chương trình | Dùng tên executable đã xác minh; mỗi giá trị là **một đối số**, không nối thành chuỗi lệnh. |
| Trường hợp lỗi | In thông báo rõ, dùng mã thoát khác 0; không gọi chương trình đích khi dữ liệu sai. |

### Quy trình xử lý đề xuất

```mermaid
flowchart TD
    A["Nhận argv, option và môi trường"] --> B{"Đủ và đúng số lượng?"}
    B -->|"Không"| X["Thông báo lỗi + mã thoát khác 0"]
    B -->|"Có"| C{"Đúng kiểu, phạm vi, tập giá trị?"}
    C -->|"Không"| X
    C -->|"Có"| D{"Đường dẫn, quyền và ràng buộc nghiệp vụ hợp lệ?"}
    D -->|"Không"| X
    D -->|"Có"| E["Xác định chương trình đích tin cậy"]
    E --> F["Truyền argv tách biệt, quote đúng và chặn option injection"]
    F --> G["Chạy chương trình, nhận stdout/stderr và mã thoát"]
    G --> H["Xử lý kết quả thành công hoặc lỗi"]
```

**Không nhất thiết** mọi script cần đủ từng phép kiểm tra trên; kiểm tra nào phải phụ thuộc rủi ro và hợp đồng cụ thể. Nhưng **đầu vào chưa hợp lệ thì không được đến bước gọi chương trình có tác động**.

## 2. Kiểm tra số lượng và sự hiện diện của đối số trong Bash

Bash có những tham số vị trí đặc biệt:

| Cú pháp | Ý nghĩa |
| --- | --- |
| `$0` | Tên/chuỗi dùng để gọi shell hoặc script; không mặc định là đường dẫn tuyệt đối đáng tin. |
| `$1`, `$2`, ... | Đối số theo vị trí; `${10}` để lấy đối số thứ mười. |
| `$#` | Số lượng đối số vị trí. |
| `"$@"` | Mỗi đối số ban đầu vẫn là **một đối số riêng**, giữ cả dấu cách và giá trị rỗng. |
| `"$*"` | Gộp mọi đối số thành **một chuỗi** theo ký tự đầu của `IFS`. |
| `shift` | Dịch các đối số vị trí sang trái, thường dùng sau khi xử lý option. |

Ví dụ Bash chỉ kiểm tra và in ra, không gọi chương trình bên ngoài:

```bash
#!/usr/bin/env bash

if (( $# != 2 )); then
  printf 'Cach dung: %s <pattern> <file>\n' "$0" >&2
  exit 2
fi

pattern=$1
input_file=$2

printf 'Pattern: [%s]\nFile: [%s]\n' "$pattern" "$input_file"
```

**Đừng chỉ kiểm tra `"$1"` có rỗng để suy luận đã đủ số lượng.** Người gọi có thể chủ động truyền đối số rỗng `''`, và `$#` vẫn đếm đối số ấy. Tách **kiểm tra số lượng** khỏi **kiểm tra nội dung không rỗng** sẽ chính xác hơn.

### 2.1. Không có đối số và đối số rỗng khác nhau

Các lời gọi:

```bash
./script.sh
./script.sh ''
./script.sh ' '
```

lần lượt là: **0 đối số**, **1 đối số rỗng**, **1 đối số có một khoảng trắng**. Với các kiểu dữ liệu không chấp nhận giá trị trắng, cần kiểm tra phù hợp với ràng buộc ứng dụng.

```bash
if [[ -z $pattern ]]; then
  printf 'Pattern khong duoc rong\n' >&2
  exit 2
fi
```

`[[ -z $pattern ]]` chỉ kiểm tra **chuỗi rỗng**, không coi một hoặc nhiều dấu cách là rỗng. Nếu yêu cầu “không chỉ gồm whitespace”, phải thiết kế quy tắc phù hợp, ví dụ regex cho tập ký tự cho phép hoặc xử lý khoảng trắng theo đặc tả. Đừng tự ý trim mọi chuỗi, vì khoảng trắng có thể là dữ liệu hợp lệ trong tên file hay mẫu tìm.

### 2.2. Giữ nguyên danh sách đối số

Một lỗi phổ biến là đưa toàn bộ đối số vào một chuỗi:

```bash
args="$*"
some_program $args
```

Cách này có thể gây **word splitting** và pathname expansion lần nữa. Nếu muốn chuyển tiếp đối số từ script này sang chương trình khác mà không đổi ranh giới từng đối số:

```bash
some_program "$@"
```

Với danh sách tự xây dựng, dùng **mảng Bash**:

```bash
options=(--quiet --color never)
options+=(--output "$output_path")

some_program "${options[@]}"
```

Các lệnh `some_program` chỉ là ví dụ cú pháp; chúng cần được thay bằng chương trình thật có hỗ trợ các option tương ứng. Mảng bảo đảm `"$output_path"` vẫn là một đối số ngay cả khi có dấu cách.

**Chú ý:** `"$@"`, mảng và cú pháp `[[ ... ]]` là những kiến thức cụ thể của Bash; POSIX `sh` có `"$@"` nhưng **không có mảng Bash**.

## 3. Phân biệt dữ liệu với option: tránh option injection

Ngay cả khi quoting đúng, một chuỗi bắt đầu bằng dấu `-` có thể bị **chương trình đích** hiểu là option. Ví dụ một file tên `-n` có thể bị nhầm là tùy chọn nếu truyền trực tiếp cho một chương trình nhận cờ `-n`.

Với những công cụ hỗ trợ, đặt **`--`** để đánh dấu kết thúc các option:

```bash
grep -Fn -- "$needle" "$input_file"
```

Trong lệnh này:

- `-F`: tìm mẫu **literal** thay vì regex.
- `-n`: in số dòng.
- `--`: kết thúc danh sách option nếu bản `grep` hỗ trợ cú pháp này.
- `"$needle"`: một đối số mẫu tìm, kể cả khi bắt đầu bằng `-`.
- `"$input_file"`: một đối số tên file, kể cả khi có dấu cách hoặc bắt đầu bằng `-`.

**Không phải chương trình nào cũng hỗ trợ `--`.** Hãy đọc giao diện CLI của ứng dụng. Một số công cụ có quy tắc tham số riêng, hoặc cho phép dùng đường dẫn có tiền tố `./` để tránh việc tên tương đối bắt đầu bằng `-`. Đừng tự động gắn `--` vào mọi công cụ và kỳ vọng luôn đúng.

### 3.1. Quoting không phải phép kiểm tra dữ liệu

Hai lệnh khác nhau về việc đưa dữ liệu cho parser:

```bash
grep -Fn -- "$needle" "$input_file"
grep -Fn -- $needle $input_file
```

Dòng đầu giúp mỗi biến giữ nguyên **một đối số**. Dòng sau có thể tách theo khoảng trắng hoặc mở rộng `*` thành tên tệp, khiến chương trình nhận sai số lượng đối số.

Nhưng kể cả dòng đầu, giá trị `$input_file` vẫn có thể là đường dẫn ngoài vùng cho phép, hoặc `$needle` có thể dài quá mức ứng dụng chấp nhận. Do đó cần **quy tắc hợp lệ riêng** trước khi thực thi.

### 3.2. Một đối số không tự biến thành shell code

Khi gọi chương trình bằng cấu trúc argv rõ ràng, các ký tự như `;`, `&`, `|`, `$(...)` **trong một đối số đã quote** không tự biến thành câu lệnh của Bash. Tuy nhiên, nếu đưa chúng vào một chuỗi rồi dùng `eval`, `bash -c`, `sh -c` hoặc `cmd /c`, chúng có thể bị **parser khác phân tích lại**.

Không dùng:

```bash
command_line="some_program $user_input"
eval "$command_line"
```

Dòng trên là ví dụ **không an toàn**, không nên chạy với đầu vào không tin cậy. Cách tốt hơn là chọn executable cố định, dựng mảng đối số từ dữ liệu đã kiểm tra và thực thi trực tiếp, không ghép thành chuỗi lệnh.

## 4. Kiểm tra kiểu, khoảng giá trị và tập lựa chọn

Đầu vào dòng lệnh về bản chất thường đến dưới dạng **chuỗi**. Nếu script cần số, chế độ hoặc mã định danh, phải diễn giải có kiểm soát.

### 4.1. Chỉ chấp nhận một trong các chế độ đã định

```bash
case $mode in
  dev|test|prod)
    ;;
  *)
    printf 'Mode phai la dev, test hoac prod\n' >&2
    exit 2
    ;;
esac
```

Đây là **allowlist (danh sách cho phép)**: thay vì cố liệt kê mọi giá trị sai, ta định nghĩa chính xác những giá trị hợp lệ.

Nếu không cần cho phép người dùng chọn executable bất kỳ, đừng truyền chuỗi của họ làm tên chương trình. Ánh xạ một giá trị được phép vào **chương trình/nhánh xử lý cố định** sẽ an toàn và dễ kiểm tra hơn.

### 4.2. Kiểm tra số nguyên dương trong Bash

Ví dụ biến `$retry_text` phải là chuỗi chữ số và có giá trị từ 1 tới 10:

```bash
if [[ ! $retry_text =~ ^[0-9]+$ ]]; then
  printf 'Retry phai la so nguyen khong am\n' >&2
  exit 2
fi

retry=$((10#$retry_text))
if (( retry < 1 || retry > 10 )); then
  printf 'Retry phai trong [1, 10]\n' >&2
  exit 2
fi
```

Tại sao viết `10#$retry_text` trong phép toán Bash? Dấu `10#` buộc Bash diễn giải chuỗi chữ số theo **cơ số 10**, tránh trường hợp chuỗi như `08` bị xử lý sai do quy tắc số bắt đầu bằng `0` trong ngữ cảnh số học Bash. Nhưng đây chưa phải một bộ kiểm tra đầy đủ cho mọi chuỗi số: nếu cho phép **chuỗi cực dài**, có thể phát sinh tràn số hoặc giới hạn số nguyên của shell.

Để chắc chắn hơn, khi giá trị chỉ được phép từ 1 tới 10, có thể kiểm tra bằng **allowlist chuỗi**:

```bash
case $retry_text in
  1|2|3|4|5|6|7|8|9|10)
    ;;
  *)
    printf 'Retry chi duoc la so tu 1 den 10\n' >&2
    exit 2
    ;;
esac
```

Cách allowlist trên cố ý **không** nhận `01`, `08`, `+2` hoặc `2.0`. Chọn cách phù hợp với hợp đồng đầu vào. Không bắt buộc chuyển chuỗi thành số nếu chỉ cần nhận một tập số nhỏ.

### 4.3. Chiều dài, định dạng, encoding và ràng buộc nghiệp vụ

Một giá trị có thể đúng regex nhưng vẫn không phù hợp:

- Chuỗi hợp lệ về ký tự nhưng dài hàng triệu ký tự.
- Tên máy chủ đúng mẫu đơn giản nhưng không phân giải DNS được.
- File có đuôi `.json` nhưng nội dung không phải JSON hợp lệ.
- Đường dẫn là tệp thật nhưng người chạy không được phép xử lý theo chính sách nghiệp vụ.
- Một số nhận dạng có số `0` ở đầu có ý nghĩa riêng; không nên vô tình chuyển thành số rồi làm mất ký tự.

Nếu chỉ hỗ trợ tên thành phần ASCII gồm chữ cái, chữ số, gạch dưới và gạch nối, có thể đặt quy tắc:

```bash
if [[ ! $identifier =~ ^[A-Za-z0-9_-]{1,32}$ ]]; then
  printf 'Identifier phai co 1-32 ky tu ASCII cho phep\n' >&2
  exit 2
fi
```

Đây là **ví dụ hợp đồng**, không phải quy tắc chung cho tên file hay tên người dùng. Không tự cấm Unicode hoặc khoảng trắng nếu bài toán thực tế cho phép chúng.

## 5. Kiểm tra đường dẫn trước khi chuyển cho chương trình khác

Đường dẫn là một dạng đầu vào dễ lỗi: người dùng có thể truyền tên tệp không tồn tại, tên thư mục thay cho file, đường dẫn chứa dấu cách, symlink hoặc đường dẫn đi ra ngoài thư mục được phép.

### 5.1. Kiểm tra đúng loại tài nguyên

Trong Bash:

```bash
if [[ ! -f $input_file ]]; then
  printf 'Input khong phai regular file: %s\n' "$input_file" >&2
  exit 2
fi

if [[ ! -r $input_file ]]; then
  printf 'Input khong the doc: %s\n' "$input_file" >&2
  exit 2
fi
```

`-f` kiểm tra regular file và thường cũng đúng cho symlink trỏ đến regular file; `-r` kiểm tra khả năng đọc theo điều kiện shell đánh giá. **Đây không phải cam kết rằng ứng dụng đích chắc chắn mở được tệp về sau**: quyền và trạng thái file có thể thay đổi.

Khi cần thư mục:

```bash
if [[ ! -d $work_dir ]]; then
  printf 'Khong ton tai thu muc: %s\n' "$work_dir" >&2
  exit 2
fi
```

Bằng chứng `"*.csv"` hoặc `.json` **không đủ** để xác nhận file chứa đúng định dạng. Nếu chương trình nhận dữ liệu cấu trúc, cần xác thực bằng parser của định dạng đó khi phù hợp.

### 5.2. Cẩn thận với đường dẫn bắt đầu bằng dấu gạch nối

Giả sử file tên `-report.txt`. Với công cụ chấp nhận `--`, có thể truyền:

```bash
some_program -- "$input_file"
```

Nhưng chỉ dùng khi `some_program` hỗ trợ `--`. Nếu tham chiếu file tại CWD, có thể tạo đường dẫn `./-report.txt` để tên không bắt đầu bằng `-`, sau khi xác nhận đúng vị trí. **Dấu nháy kép không vô hiệu hóa option parser của chương trình ngoài**.

### 5.3. Symlink, path traversal và TOCTOU

Nếu script chỉ được phép đọc file dưới một thư mục dự án, **kiểm tra `-f` hoặc kiểm tra chuỗi bắt đầu bằng thư mục dự án là chưa đủ**:

- `../` có thể đưa đường dẫn ra ngoài vị trí dự kiến.
- Symlink có thể trỏ tới tệp bên ngoài dù tên đường dẫn ban đầu nằm trong thư mục.
- Đường dẫn nhìn giống hợp lệ nhưng sau bước kiểm tra, tệp có thể bị đổi trước khi ứng dụng mở. Đây là vấn đề **time-of-check to time-of-use (TOCTOU)**.
- Windows có drive, UNC path, dấu phân cách và quy tắc chuẩn hóa khác Unix-like.

Với thao tác nhạy cảm, hãy chọn API mở file có kiểm soát tại **thời điểm sử dụng**, giới hạn quyền của tiến trình, chuẩn hóa/đối chiếu đường dẫn theo API tin cậy và cân nhắc symlink/race. **Quoting và kiểm tra tên** không tạo ra một sandbox bảo mật.

## 6. Ví dụ Bash hoàn chỉnh: kiểm tra trước khi gọi `grep`

Giả sử cần script `check-log.sh` nhận **đúng hai đối số**: mẫu literal không rỗng, không chứa newline và tên regular file đọc được. Chương trình gọi `grep` để tìm số dòng khớp, không sửa file.

```bash
#!/usr/bin/env bash

usage() {
  printf 'Cach dung: %s <literal-pattern> <input-file>\n' "$0" >&2
}

if (( $# != 2 )); then
  usage
  exit 2
fi

needle=$1
input_file=$2

if [[ -z $needle || $needle == *$'\n'* || $needle == *$'\r'* ]]; then
  printf 'Pattern phai khac rong va nam tren mot dong\n' >&2
  exit 2
fi

if (( ${#needle} > 256 )); then
  printf 'Pattern qua dai (toi da 256 ky tu)\n' >&2
  exit 2
fi

if [[ ! -f $input_file || ! -r $input_file ]]; then
  printf 'Input phai la regular file doc duoc: %s\n' "$input_file" >&2
  exit 2
fi

if grep -Fn -- "$needle" "$input_file"; then
  exit 0
else
  grep_status=$?
  case $grep_status in
    1) printf 'Khong tim thay mau\n' >&2 ;;
    *) printf 'Grep loi, ma: %s\n' "$grep_status" >&2 ;;
  esac
  exit "$grep_status"
fi
```

Điểm cần hiểu:

1. **`$# != 2`** kiểm tra số lượng, trước khi truy cập `$1` và `$2`.
2. **`-z`**, giới hạn độ dài, chặn `\n`/`\r` kiểm tra hợp đồng của *một mẫu literal trên một dòng*. Không thể coi đây là một validator chung cho mọi quy tắc dữ liệu.
3. **`-f` và `-r`** kiểm tra điều kiện ban đầu của file; file vẫn có thể thay đổi sau bước này.
4. **`grep -F`** tìm literal, không cho mẫu của người dùng trở thành regex; **`-n`** in số dòng.
5. **`--`** hạn chế nhầm dữ liệu bắt đầu bằng `-` thành option trong những bản `grep` hỗ trợ.
6. **`"$needle"` và `"$input_file"`** bảo toàn ranh giới đối số.
7. **`if grep ...`** giúp xử lý mã thoát rõ ràng, kể cả khi script được dùng trong môi trường có chế độ dừng khi lỗi.
8. **Mã thoát**: `0` khi tìm thấy; `1` khi không có kết quả; các mã khác phản ánh lỗi `grep` theo triển khai; `2` được script dùng cho lỗi đầu vào.

Ví dụ lời gọi (chỉ chạy khi tệp có thật):

```bash
bash ./check-log.sh 'ERROR:' './logs/app 01.log'
bash ./check-log.sh '-warning' './logs/app 01.log'
```

Trong pipeline, đừng kết luận chương trình thành công chỉ từ việc có stdout. Nếu thêm một lệnh `cat` hoặc `tee`, quy tắc mã thoát pipeline cần được xét riêng (`pipefail` trong Bash khi cần).

### 6.1. Tại sao không dùng `eval` hoặc `bash -c`?

Một cách không nên dùng:

```bash
cmd="grep -Fn $needle $input_file"
eval "$cmd"
```

Đó là **mã minh họa lỗi**, không chạy với đầu vào từ người dùng. Việc tạo chuỗi lệnh rồi đánh giá lại có thể biến dữ liệu thành cú pháp: dấu cách, nháy, `;`, `$()` hoặc dấu chuyển hướng có thể bị diễn giải lại ở tầng shell khác. **Danh sách đối số có quote** là lựa chọn đúng cho lệnh ngoài đã biết.

### 6.2. Kiểm tra chương trình nào sẽ được gọi

Khi ứng dụng phụ thuộc vào executable trong `PATH`, có thể kiểm tra:

```bash
type -a grep
command -v grep
```

Những lệnh này giúp **chẩn đoán** thứ tự phân giải tên; chúng không chứng minh executable được tìm là tin cậy. Trong môi trường có nguy cơ PATH bị giả mạo, hãy quản lý PATH, quyền trên các thư mục và chọn đường dẫn executable đáng tin thay vì nhận đường dẫn chạy lệnh từ người dùng.

## 7. Phân tích tùy chọn: `getopts` trong Bash

Nhiều script có option, ví dụ:

```text
run-check.sh -m test -n 3 input.txt
```

Trong Bash, `getopts` hỗ trợ phân tích **short options**. Đoạn sau chỉ kiểm tra và in kết quả:

```bash
#!/usr/bin/env bash

mode=test
count=1

while getopts ':m:n:' opt; do
  case $opt in
    m) mode=$OPTARG ;;
    n) count=$OPTARG ;;
    :)
      printf 'Option -%s can gia tri\n' "$OPTARG" >&2
      exit 2
      ;;
    \?)
      printf 'Option khong ho tro: -%s\n' "$OPTARG" >&2
      exit 2
      ;;
  esac
done

shift "$((OPTIND - 1))"

if (( $# != 1 )); then
  printf 'Can dung mot input-file\n' >&2
  exit 2
fi

case $mode in
  dev|test|prod) ;;
  *) printf 'Mode khong hop le\n' >&2; exit 2 ;;
esac

case $count in
  1|2|3|4|5) ;;
  *) printf 'Count phai tu 1 toi 5\n' >&2; exit 2 ;;
esac

input_file=$1
if [[ ! -f $input_file || ! -r $input_file ]]; then
  printf 'Input file khong doc duoc\n' >&2
  exit 2
fi

printf 'mode=%s count=%s file=%s\n' "$mode" "$count" "$input_file"
```

Ở đây:

- Chuỗi `':m:n:'` khai báo `-m` và `-n` cần giá trị, và dùng chế độ báo lỗi do script xử lý.
- `OPTARG` chứa giá trị option hoặc ký tự option lỗi.
- `OPTIND` theo dõi vị trí đối số tiếp theo; sau vòng lặp, `shift` loại những đối số option đã phân tích.
- `case` kiểm tra allowlist; không dùng giá trị bất kỳ để định danh chương trình chạy.
- `getopts` **không phải bộ phân tích long option `--mode` tiêu chuẩn**. Nếu cần long option, thiết kế parser cẩn thận hoặc dùng công cụ/thư viện phù hợp.

**Chú ý:** nếu gọi `getopts` nhiều lần trong cùng tiến trình/hàm Bash, cần quản lý trạng thái `OPTIND`; đừng giả định nó tự được reset ở mọi lời gọi.

## 8. PowerShell: khai báo hợp đồng đầu vào bằng `param`

PowerShell cung cấp **parameter binding** và các thuộc tính kiểm tra dữ liệu như `[Parameter()]`, `[ValidateSet()]`, `[ValidateRange()]`, `[ValidatePattern()]`, `[ValidateScript()]` và `[ValidateNotNullOrEmpty()]`.

Ví dụ file `invoke-check.ps1`:

```powershell
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet('dev', 'test', 'prod')]
    [string]$Mode,

    [Parameter(Mandatory = $true, Position = 1)]
    [ValidateRange(1, 5)]
    [int]$Count,

    [Parameter(Mandatory = $true, Position = 2)]
    [ValidateNotNullOrEmpty()]
    [string]$TargetName
)

"Mode=$Mode"
"Count=$Count"
"Target=$TargetName"
```

Khi PowerShell bind tham số, nó có thể **chuyển kiểu** rồi áp dụng các validator. Ví dụ `[int]$Count` nhận đối số theo khả năng chuyển đổi kiểu của PowerShell; không nên coi nó tương đương kiểm tra định dạng chuỗi nghiêm ngặt: nếu yêu cầu chính xác chữ số ASCII không có dấu hay ký tự khác, hãy xác thực biểu diễn đầu vào theo hợp đồng trước hoặc thiết kế validator riêng.

`[ValidateSet]` phù hợp cho tập giá trị cố định; `[ValidateRange]` phù hợp giới hạn số; `[ValidatePattern]` kiểm tra regex. Đừng dùng regex cho mọi bài toán nếu enum/range đủ rõ.

### 8.1. Kiểm tra đường dẫn và ý nghĩa của `-LiteralPath`

Đối với PowerShell, đường dẫn thường có các ký tự wildcard như `[` hoặc `]` nếu nằm trong tên file. Dùng `-LiteralPath` khi muốn **kiểm tra đúng tên do người gọi cung cấp**:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$InputFile
)

if (-not (Test-Path -LiteralPath $InputFile -PathType Leaf)) {
    throw "Khong tim thay file: $InputFile"
}

$file = Get-Item -LiteralPath $InputFile -ErrorAction Stop
"File: $($file.FullName)"
```

`-PathType Leaf` xác minh đối tượng tệp theo provider, không đánh đồng mọi đường dẫn với regular file theo khái niệm POSIX. Có thể gặp symlink/reparse point và quyền truy cập khác nhau. Đối với yêu cầu bảo mật cao, phải kiểm tra quyền và đối tượng thực tế lúc sử dụng.

PowerShell cũng cho phép kiểm tra ngay trên tham số:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidateScript({
        if (-not (Test-Path -LiteralPath $_ -PathType Leaf)) {
            throw 'Duong dan phai tro toi tep ton tai'
        }
        $true
    })]
    [string]$InputFile
)
```

`$_` là giá trị đang được validation; biểu thức cuối `$true` xác nhận thành công. Nhưng `ValidateScript` chạy mã PowerShell, vì vậy chỉ sử dụng **mã kiểm tra đáng tin và không có tác động ngoài ý muốn**.

### 8.2. Kiểm tra trước khi gọi native program trong PowerShell

Giả sử trên **Windows** cần gọi `ping.exe` với số gói từ 1 đến 4 và một tên máy chủ ASCII giản lược. Tên này **không** chấp nhận IPv6 hoặc hostname Unicode; đây là **giới hạn có chủ đích của ví dụ**, không phải quy tắc DNS tổng quát.

```powershell
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[A-Za-z0-9][A-Za-z0-9.-]{0,252}$')]
    [string]$TargetName,

    [ValidateRange(1, 4)]
    [int]$Count = 1
)

$ping = Get-Command -Name 'ping.exe' -CommandType Application -ErrorAction Stop

& $ping.Source '-n' "$Count" $TargetName
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    Write-Error "ping.exe tra ma loi: $nativeCode"
}

exit $nativeCode
```

Ví dụ này minh họa:

1. **ValidatePattern** từ chối dấu cách, dấu nháy và ký tự điều khiển theo tập ký tự cho phép. Nó vẫn là **kiểm tra cú pháp sơ bộ**, không chứng minh tên DNS tồn tại hay là đích được phép gửi gói.
2. **ValidateRange** giới hạn số lần thử; bản Windows của `ping.exe` sử dụng `-n`, khác `-c` của nhiều bản Unix-like.
3. **Get-Command -CommandType Application** tìm ứng dụng ngoài chứ không chọn function/cmdlet cùng tên.
4. **`& $ping.Source`** gọi đường dẫn chương trình được tìm, truyền **những đối số tách biệt**, không ghép một chuỗi rồi gọi `Invoke-Expression`.
5. **`$LASTEXITCODE`** được lấy ngay sau lệnh native để không bị ghi đè bởi lệnh ngoài tiếp theo; `exit` trả trạng thái cho caller.

Lưu ý: một hostname hợp lệ về cú pháp nhưng chỉ định máy chủ không được phép vẫn **không hợp lệ về nghiệp vụ**. Khi ping bị mạng chặn hoặc tên không phân giải, chương trình trả lỗi bình thường. Trong ứng dụng thật, dùng chính sách cho phép mục tiêu thay vì chỉ regex.

### 8.3. Khi nào dùng `-like`, `-match` hoặc enum?

Trong PowerShell:

- Dùng **`[ValidateSet('dev','test','prod')]`** khi số lựa chọn cố định.
- Dùng **`[ValidateRange(1,4)]`** khi dữ liệu số có giới hạn rõ.
- Dùng **`[ValidatePattern('^...$')]`** khi cần dạng chuỗi; đây là regex .NET, không phải glob.
- Dùng **`-like '*.csv'`** nếu cần wildcard đơn giản cho tên/chuỗi.
- Dùng **`Test-Path -LiteralPath`** khi cần kiểm tra đường dẫn literal; đừng đưa đường dẫn chưa tin cậy vào wildcard expansion ngoài chủ đích.

PowerShell `-match` và `-like` thường không phân biệt hoa/thường; `-cmatch` và `-clike` là biến thể phân biệt hoa/thường. Kiểm tra đúng yêu cầu ứng dụng, nhất là khi định danh cần phân biệt chữ hoa/chữ thường.

## 9. Truyền đối số tới chương trình native trong PowerShell

Sau khi kiểm tra đầu vào, gọi executable bằng cú pháp **không đánh giá chuỗi thành script**:

```powershell
$tool = Get-Command -Name 'git.exe' -CommandType Application -ErrorAction Stop
$arguments = @('--version')

& $tool.Source @arguments
$exitCode = $LASTEXITCODE
```

Trên Windows, ví dụ này chỉ chạy khi `git.exe` đã được cài và tìm thấy. `@arguments` sử dụng *splatting* để truyền các phần tử của mảng làm đối số, tránh tự nối toàn bộ command line bằng dấu cách.

Với một chương trình thật nhận dữ liệu kiểm tra từ người dùng, cấu trúc tư duy là:

```powershell
# Gia su $Executable da duoc chon, $InputFile da duoc kiem tra
$arguments = @('--input', $InputFile, '--mode', $Mode)
& $Executable @arguments
$nativeCode = $LASTEXITCODE
```

`--input` và `--mode` chỉ là option minh họa; **đọc tài liệu của chương trình đích** trước khi sử dụng. Khi một giá trị có thể bắt đầu bằng `-`, nếu CLI hỗ trợ `--` hoặc cú pháp `--option=value`, hãy sử dụng đúng quy tắc của CLI để tránh option injection.

**Cảnh báo về phiên bản:** cách PowerShell biến các đối số thành command line native trên Windows có khác biệt lịch sử giữa Windows PowerShell 5.1 và PowerShell 7. Khi cần truyền dấu nháy literal, đối số rỗng hoặc ký tự đặc biệt, hãy kiểm tra **argv ứng dụng thực nhận** trên phiên bản đang dùng. Tránh coi `Start-Process -ArgumentList` là lời giải tự động cho mọi vấn đề quoting, vì cách xây dựng command line của nó cũng có những quy tắc riêng.

### Đừng lẫn `$?` với `$LASTEXITCODE`

- `$LASTEXITCODE`: mã thoát của ứng dụng native mới chạy gần nhất (trong ngữ cảnh thích hợp).
- `$?`: trạng thái thành công/thất bại của lệnh hoặc pipeline PowerShell; đây là boolean, không phải mã thoát số.

Nếu cần trả mã lỗi native chính xác cho CI, lưu `$LASTEXITCODE` **ngay sau** lời gọi và trả `exit $nativeCode`, thay vì gán tùy tiện một boolean cho exit code.

## 10. CMD và batch: kiểm tra được nhưng parser có giới hạn

Trong file `.cmd` hoặc `.bat`, đối số vị trí được tham chiếu bằng `%1`, `%2`, ...; `%~1` bỏ lớp dấu nháy bao quanh tham số theo quy tắc batch. `%*` là tập tham số, nhưng không đồng nghĩa hoàn toàn với `"$@"` trong Bash.

Ví dụ **chỉ dành cho đầu vào được kiểm soát** (tệp batch `lesson-args.cmd`):

```bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" goto usage
if not "%~2"=="" goto usage

set "INPUT_FILE=%~1"
if not exist "%INPUT_FILE%" (
    echo Khong tim thay input file 1>&2
    exit /b 2
)

echo Duong dan: "%INPUT_FILE%"
exit /b 0

:usage
echo Cach dung: lesson-args.cmd "input-file" 1>&2
exit /b 2
```

Tệp batch kiểm tra đối số thứ nhất không rỗng, đối số thứ hai không có và đường dẫn có tồn tại. Ví dụ **không đủ an toàn cho input tùy ý chưa tin cậy**: khi dữ liệu chứa dấu nháy kép, metacharacter hoặc cú pháp mở rộng của CMD, việc nhúng `%~1`/`%INPUT_FILE%` vào dòng lệnh có thể làm thay đổi cách parser hiểu câu lệnh. Đây là giới hạn kiến trúc quan trọng của batch, không phải thiếu một ký tự caret.

Nếu cần nhận **đường dẫn bất kỳ từ nguồn không tin cậy**, hoặc xử lý chuỗi chứa `!`, `%`, `&`, `^`, dấu nháy hay ngoặc, ưu tiên chương trình/PowerShell với cách xử lý đối số rõ ràng và kiểm tra bằng API thay vì tự dựng biểu thức CMD phức tạp. `setlocal DisableDelayedExpansion` giảm một lớp lỗi do `!` nhưng **không loại bỏ command injection**.

### 10.1. Quy tắc đối số và biến môi trường trong CMD

| Cú pháp | Ý nghĩa |
| --- | --- |
| `%1`, `%2` | Tham số đầu tiên, thứ hai trong batch. |
| `%~1` | Giá trị tham số thứ nhất sau khi xử lý bỏ dấu nháy bao ngoài theo quy tắc CMD. |
| `%*` | Tập đối số batch, cần cẩn trọng nếu dùng trong chuỗi lệnh khác. |
| `%ERRORLEVEL%` | Giá trị lỗi thường dùng trong batch, có thể bị mở rộng sớm trong khối ngoặc. |
| `!VAR!` | Delayed expansion nếu được bật; có thể làm thay đổi dữ liệu chứa dấu `!`. |
| `setlocal` / `endlocal` | Tạo/khôi phục môi trường trong file batch, tránh thay biến môi trường của caller lâu dài. |

Nếu dùng batch để gọi **batch khác**, `call` có tác dụng quay lại sau khi batch con kết thúc. Tuy nhiên, `call` có thể dẫn đến **một lượt phân tích cú pháp bổ sung**, nên không dùng nó như phương pháp bảo vệ dữ liệu chưa tin cậy.

## 11. Kiểm tra chương trình được gọi và môi trường thực thi

Kiểm tra đầu vào còn phải xác định **chương trình đích**. Khi gõ tên trần `python`, `git` hoặc `tool`, shell có thể tìm theo `PATH`; trên Windows còn có `PATHEXT`, PowerShell alias/function và wrapper `.ps1` hoặc `.cmd`.

Để chẩn đoán:

**Bash:**

```bash
type -a python
command -v python
```

**PowerShell:**

```powershell
Get-Command python -All
Get-Command python.exe -All
```

**CMD:**

```bat
where.exe python
echo %PATH%
echo %PATHEXT%
```

Nếu lệnh không tồn tại, công cụ kiểm tra có thể trả lỗi — đó là kết quả thông thường. **Việc tìm thấy một executable không chứng minh nó an toàn**: PATH chứa thư mục người khác có thể ghi hoặc executable trùng tên vẫn là rủi ro.

Đối với lệnh có tác động cao, hãy dùng executable từ nguồn tin cậy và quyền hạn tối thiểu. Một đầu vào “chỉ gồm chữ và số” vẫn có thể trở thành tên executable nguy hiểm nếu cho phép người dùng chọn chương trình tùy ý.

## 12. Kiểm tra biến môi trường, đường dẫn và dữ liệu trong CI

Đầu vào không chỉ đến từ argv. Script có thể đọc biến như `APP_MODE`, `INPUT_DIR` hoặc `RETRY_COUNT`, rồi chuyển chúng cho chương trình con. Trước khi sử dụng, cần xác định:

- **Biến có tồn tại không, có rỗng không?** “Không đặt” có thể khác “đặt thành chuỗi rỗng”.
- **Biến được đặt ở đâu?** Trong Bash, biến shell chưa `export` không tự chuyển cho chương trình con; trong PowerShell, `$mode` khác `$env:MODE`.
- **Biến có được shell khác mở rộng sớm không?** `sh -c`, `cmd /c`, SSH và task runner có thể thêm tầng phân tích.
- **Đường dẫn thuộc tài khoản nào?** Home, CWD, filesystem, container, WSL hoặc CI runner có thể khác máy cá nhân.
- **Có dữ liệu bí mật không?** Đừng in toàn bộ biến môi trường hoặc giá trị token chỉ để debug.

Một kiểm tra đơn giản trong Bash, không in giá trị bí mật:

```bash
if [[ -z ${SERVICE_ENDPOINT:-} ]]; then
  printf 'SERVICE_ENDPOINT thieu hoac rong\n' >&2
  exit 2
fi
```

Kiểm tra trên chưa xác thực URL. Nếu ứng dụng chỉ cho phép các host hoặc giao thức cụ thể, cần thêm quy tắc tương ứng. Regex đơn giản không tự bảo đảm URL không dẫn đến host nội bộ hoặc tài nguyên không được phép.

### Mô hình đe dọa: tại sao kiểm tra cú pháp là chưa đủ?

Các tình huống cần cân nhắc:

| Tình huống | Kiểm tra bổ sung |
| --- | --- |
| Người dùng chọn file xuất kết quả | Giới hạn thư mục, xử lý symlink và quyền ghi; không ghi đè tệp không mong muốn. |
| Người dùng chọn hostname/URL | Cho phép đúng đích, giao thức, cổng; cân nhắc DNS và chính sách truy cập mạng. |
| Người dùng cung cấp regex | Giới hạn độ phức tạp và thời gian chạy theo công cụ, hoặc tìm literal nếu không cần regex. |
| Người dùng cung cấp tên executable | Không dùng trực tiếp làm lệnh; ánh xạ tới danh sách chương trình cố định, đáng tin. |
| CI truyền biến bí mật | Không ghi giá trị vào log, không ghép secret vào chuỗi lệnh; dùng cơ chế secret của CI. |
| Đầu vào chứa dấu cách/ký tự đặc biệt | Truyền từng đối số, quote đúng shell; không dùng `eval` và tránh parser shell thứ hai. |

## 13. Quy trình chẩn đoán khi chương trình con nhận sai đối số

1. **Xác định shell đang chạy.** Bash, PowerShell, CMD có cách quote và escape khác nhau.
2. **Kiểm tra số lượng đối số thực.** Trong Bash dùng `$#`, `"$@"`; trong PowerShell xem parameter binding hoặc mảng đối số; CMD dùng `%1`, `%2` ở phạm vi batch.
3. **Kiểm tra phân tách đối số.** Đường dẫn có khoảng trắng đã được quote đúng chưa? Có biến Bash nào bị tách từ một chuỗi thành nhiều phần không?
4. **Kiểm tra option injection.** Giá trị bắt đầu bằng `-` có bị CLI đích xem thành option không? Chương trình có hỗ trợ `--` không?
5. **Xác định các tầng parser.** Có gọi `eval`, `bash -c`, `cmd /c`, `Invoke-Expression` hoặc SSH khiến dữ liệu bị diễn giải lần nữa không?
6. **Kiểm tra hợp đồng dữ liệu.** Giá trị hợp lệ về kiểu, tập cho phép, phạm vi, quyền và chính sách nghiệp vụ không?
7. **Kiểm tra executable được phân giải.** Cùng một tên có thể chỉ lệnh khác do PATH, PATHEXT, function hoặc alias.
8. **Đọc stderr và mã thoát.** Mã lỗi do bước validation, do shell hay do chương trình đích? Lưu trạng thái ngay sau lời gọi quan trọng.
9. **Dùng giá trị kiểm thử vô hại.** Không ghi secret, không tự động chạy lệnh xóa file để “xem thử” parser truyền đúng không.

## 14. Bài thực hành

### Bài A — Số lượng và ranh giới đối số Bash

Chạy thử với một script chỉ in đối số:

```bash
#!/usr/bin/env bash
printf 'Count=%s\n' "$#"

index=0
for item in "$@"; do
  index=$((index + 1))
  printf 'Arg %s = [%s]\n' "$index" "$item"
done
```

Gọi với ba trường hợp:

```bash
bash ./show-args.sh 'hello world' ''
bash ./show-args.sh hello world
bash ./show-args.sh '-n' 'file name.txt'
```

Hãy giải thích giá trị `$#`, vì sao một đối số rỗng vẫn được đếm, và tại sao `"$@"` phù hợp khi chuyển tiếp danh sách đối số.

### Bài B — Option injection và `--`

Giả sử một chương trình hỗ trợ `--` nhận tên tệp bắt đầu bằng dấu `-`. Trong Bash, hãy đề xuất cách truyền file đó **như dữ liệu**, không phải option. Tại sao `"$file"` đơn lẻ chưa giải quyết việc CLI đích phân tích tên bắt đầu bằng `-`?

Thử với mẫu vô hại:

```bash
printf '%s\n' 'ERROR' | grep -Fn -- '-ERROR'
```

Lệnh trên không tìm thấy kết quả vì mẫu literal là `-ERROR`; điều cần quan sát là `grep` **không hiểu `-ERROR` như option** sau `--`.

### Bài C — Xây validator cho chế độ và số lần thử

Viết đoạn Bash chỉ chấp nhận `mode` thuộc `dev`, `test`, `prod` và `count` là một trong `1`, `2`, `3`, `4`, `5`; sai thì in stderr và thoát mã `2` **trước khi gọi chương trình**. Giải thích vì sao allowlist chuỗi có thể dễ kiểm soát hơn ép chuỗi tùy ý thành số.

### Bài D — PowerShell parameter validation

Dựa trên file `invoke-check.ps1`, thử các lời gọi:

```powershell
.\invoke-check.ps1 -Mode test -Count 3 -TargetName server01
.\invoke-check.ps1 -Mode unknown -Count 3 -TargetName server01
.\invoke-check.ps1 -Mode test -Count 99 -TargetName server01
```

Lệnh đầu qua bước parameter validation; hai lệnh sau bị từ chối theo `ValidateSet` hoặc `ValidateRange`. Hãy xác định lỗi xảy ra **trước hay sau** phần thân xử lý của script.

### Bài E — Điều tra lỗi script CI

Một Bash script gọi:

```bash
target_file=$1
grep -E "$pattern" $target_file
```

Trong CI, đường dẫn là `./release logs/app.log`, và mẫu tìm có thể chứa regex do người dùng nhập.

Hãy nêu tối thiểu **năm rủi ro**: đối số thiếu, đường dẫn bị tách, option injection, regex không hợp lệ hoặc quá phức tạp, file không tồn tại hoặc không đọc được, pathname expansion, parser thứ hai hay tên chương trình bị PATH che khuất. Sau đó viết lại ý tưởng theo hướng kiểm tra `$#`, chọn tìm **literal** nếu nghiệp vụ không yêu cầu regex, quote `"$target_file"`, dùng `--` khi công cụ hỗ trợ, kiểm tra file và xử lý mã thoát `grep`.

**Kết quả cần đạt:** bạn thiết lập được hợp đồng đầu vào, xác thực trước khi gọi chương trình con, giữ nguyên ranh giới từng đối số, hạn chế option/command injection, kiểm tra đường dẫn và executable được chọn, đồng thời xử lý stdout/stderr/mã thoát đúng với Bash, PowerShell và những giới hạn của CMD.
