# Tham số vị trí và số lượng đối số trong script

## 1. Từ dòng lệnh đến dữ liệu đầu vào của script

Một script thường cần nhận dữ liệu tại **thời điểm được gọi** thay vì gắn cứng tên tệp, thư mục hoặc chế độ chạy trong mã nguồn. Ví dụ, người dùng muốn chạy cùng một script cho hai tệp khác nhau:

```bash
bash ./report.sh 'bao cao thang 1.csv' preview
bash ./report.sh 'bao cao thang 2.csv' verify
```

Trong mỗi lời gọi, tên script và các giá trị phía sau có vai trò khác nhau:

- `bash` là chương trình được shell gọi để thực thi script.
- `./report.sh` là đường dẫn tệp script truyền cho Bash.
- Hai chuỗi phía sau là **đối số** (*arguments*) được truyền vào script.
- Trong Bash, script truy cập các giá trị đầu vào thông qua **tham số vị trí** (*positional parameters*) như `$1`, `$2`; số lượng đối số được truy cập qua `$#`.

**Đối số** là giá trị bên gọi cung cấp; **tham số** là vị trí hoặc tên mà phía nhận sử dụng để tiếp cận giá trị đó. Một chương trình khác có thể dùng cách định nghĩa tham số khác: PowerShell ưu tiên khối `param(...)` với tên tham số, kiểu và quy tắc binding.

Bài thuộc chương **Tham số và đối số** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu đúng việc nhận, đếm, kiểm tra và chuyển tiếp đối số sẽ giúp viết script Bash/PowerShell an toàn, quản lý đường dẫn có khoảng trắng, tránh lỗi quoting, điều khiển tiến trình và trả mã thoát dễ kiểm tra.

### 1.1. Mô hình truyền đối số

```mermaid
flowchart TD
    A["Người dùng gọi script kèm các đối số"] --> B["Shell gọi phân tích quoting và mở rộng"]
    B --> C["Chuyển từng đối số với ranh giới riêng"]
    C --> D["Script nhận giá trị"]
    D --> E["Kiểm tra số lượng và nội dung"]
    E --> F["Xử lý hoặc chuyển tiếp an toàn"]
```

Điểm mấu chốt: quoting được xử lý **ở phía gọi** trước khi script nhận tham số. Script không nhận nguyên văn những dấu quote chỉ dùng để nhóm từ trong câu lệnh gốc; nó nhận **giá trị đối số** và ranh giới tương ứng.

## 2. Tham số vị trí trong Bash

Bash cung cấp một số tham số đặc biệt:

| Cú pháp | Vai trò |
| --- | --- |
| `$0` | Tên được sử dụng để gọi script hoặc shell; không nằm trong danh sách đối số vị trí thông thường. |
| `$1` đến `$9` | Đối số thứ nhất đến thứ chín của script hoặc hàm trong ngữ cảnh tương ứng. |
| `${10}`, `${11}`, ... | Đối số thứ mười trở đi; cần dấu ngoặc nhọn để phân định tên tham số. |
| `$#` | Số tham số vị trí hiện tại, không tính `$0`. |
| `"$@"` | Mở rộng tất cả tham số vị trí thành các từ đối số riêng biệt, bảo toàn ranh giới. |
| `"$*"` | Kết hợp các tham số vị trí thành một từ khi đặt trong nháy kép, dùng ký tự đầu của `IFS` làm dấu nối nếu có. |
| `shift` | Bỏ tham số đầu (hoặc một số tham số đầu) và dịch các vị trí còn lại về trước. |

Trong Bash, **tham số vị trí của script bắt đầu tại `$1`**, còn `$0` là thông tin về cách script/shell được gọi. Khác với mảng của nhiều ngôn ngữ lập trình, đừng coi `$0` là “phần tử đầu tiên của danh sách đầu vào”.

### 2.1. Đọc từng tham số và đếm

Giả sử tạo tệp `show-args.sh` với nội dung sau:

```bash
#!/usr/bin/env bash

printf 'Ten duoc dung de goi script: <%s>\n' "$0"
printf 'So doi so: %s\n' "$#"
printf 'Doi so 1: <%s>\n' "${1-}"
printf 'Doi so 2: <%s>\n' "${2-}"
```

Chạy từ một terminal Bash:

```bash
bash ./show-args.sh 'bao cao.csv' verify
```

Ví dụ đầu ra (phần `$0` phụ thuộc cách gọi):

```text
Ten duoc dung de goi script: <./show-args.sh>
So doi so: 2
Doi so 1: <bao cao.csv>
Doi so 2: <verify>
```

Biểu thức `"${1-}"` trả về giá trị của đối số thứ nhất nếu có, hoặc chuỗi rỗng nếu không được đặt. Đây là cách hữu ích khi chỉ cần quan sát tham số mà không muốn gặp lỗi nếu script bật chế độ `set -u`. Trong script thực tế, cần **kiểm tra số lượng đối số** thay vì âm thầm chấp nhận đầu vào thiếu.

### 2.2. Tham số thứ mười cần ngoặc nhọn

Với mười đối số trở lên, hãy viết:

```bash
printf 'Doi so thu 10: <%s>\n' "${10-}"
printf 'Doi so thu 11: <%s>\n' "${11-}"
```

Không viết `$10` với ý định đọc đối số thứ mười. Trong Bash, `$10` được hiểu là **`$1` nối với ký tự `0`**. Tương tự, `$11` không đồng nghĩa `${11}`.

### 2.3. Chuỗi rỗng vẫn là một đối số

```bash
bash ./show-args.sh '' 'bao cao.csv'
```

Ở đây `$#` bằng **2**. Đối số đầu tiên là chuỗi rỗng nhưng **đã được cung cấp**; đối số thứ hai là `bao cao.csv`.

Điều này dẫn đến sự khác biệt giữa hai câu hỏi:

1. “Người gọi đã truyền đối số ở vị trí này chưa?”
2. “Giá trị của đối số tại vị trí này có khác chuỗi rỗng không?”

Ví dụ, `[[ $# -ge 1 ]]` trả lời câu hỏi đầu tiên, trong khi `[[ -n $1 ]]` trả lời câu hỏi thứ hai khi `$1` đã có giá trị. Không nên thay hoàn toàn việc kiểm tra số lượng bằng `-n`.

## 3. Phía gọi quyết định ranh giới đối số bằng quoting

Ví dụ:

```bash
bash ./show-args.sh bao cao.csv
bash ./show-args.sh 'bao cao.csv'
```

Ở lời gọi thứ nhất, Bash phía gọi phân tích `bao` và `cao.csv` thành **hai đối số**. Ở lời gọi thứ hai, nháy đơn giúp cả chuỗi thành **một đối số**. Khi vào script, các dấu nháy dùng để nhóm từ không còn là một phần của dữ liệu.

Ví dụ truyền một ký tự glob nguyên văn:

```bash
bash ./show-args.sh '*.txt'
```

Script nhận chuỗi `*.txt`. Nếu bỏ quote, shell phía gọi có thể mở rộng mẫu thành nhiều tên tệp đang có tại thư mục làm việc; số lượng `$#` của script khi ấy có thể tăng và phụ thuộc trạng thái thư mục.

### 3.1. Quoting khi *đọc lại* tham số trong script

Ngay cả khi phía gọi truyền đúng một đối số, script vẫn cần quote lúc sử dụng:

```bash
path=$1
printf 'Mot doi so: <%s>\n' "$path"
```

Nếu bỏ quote trong `printf ... $path`, Bash có thể thực hiện word splitting và filename expansion trên giá trị mở rộng. Như vậy, **dữ liệu từng được truyền đúng ranh giới có thể bị tách lại** trong script.

Các ví dụ an toàn:

```bash
input_path=$1

if [[ -f $input_path ]]; then
    printf 'Tep ton tai: %s\n' "$input_path"
fi
```

Trong điều kiện `[[ ... ]]` của Bash, word splitting và pathname expansion không diễn ra như với đối số lệnh thông thường, nhưng quote giá trị khi truyền cho chương trình ngoài vẫn là thói quen quan trọng.

## 4. Khác nhau giữa `"$@"` và `"$*"`

Đây là một trong những điểm dễ gây lỗi nhất khi viết script nhận nhiều đối số.

Giả sử script được gọi với ba đối số:

```bash
bash ./show-args.sh 'alpha beta' '' '*.csv'
```

Cả ba đều là đối số riêng biệt, trong đó đối số thứ hai rỗng và đối số thứ ba chứa dấu `*` nguyên văn.

### 4.1. `"$@"` giữ từng đối số độc lập

```bash
index=1
for arg in "$@"; do
    printf 'Doi so %s: <%s>\n' "$index" "$arg"
    index=$((index + 1))
done
```

Với ba giá trị trên, vòng lặp chạy **ba lần**, kể cả lần dành cho chuỗi rỗng:

```text
Doi so 1: <alpha beta>
Doi so 2: <>
Doi so 3: <*.csv>
```

Khi không có đối số nào, `"$@"` mở rộng thành **không từ nào**, nên vòng `for` này không chạy. Đây là hành vi phù hợp để chuyển tiếp chính xác một danh sách đối số.

### 4.2. `"$*"` thường biến nhiều đối số thành một chuỗi

```bash
for value in "$*"; do
    printf 'Chuoi gop: <%s>\n' "$value"
done
```

Khi có ba đối số, vòng lặp thường chỉ chạy **một lần**, vì `"$*"` nối các giá trị thành một chuỗi. Với `IFS` mặc định, dấu cách thường được dùng làm dấu nối, làm mất thông tin đâu là dấu cách nằm trong một đối số và đâu là ranh giới giữa các đối số.

Vì vậy, **không dùng `"$*"` khi muốn chuyển tiếp một danh sách tham số giữ nguyên từng phần tử**.

### 4.3. `$@` không quote cũng có thể làm hỏng ranh giới

```bash
# Nen dung:
some_function "$@"

# Can tranh khi muon bao toan danh sach:
# some_function $@
```

Trong dạng không quote, dữ liệu có thể chịu word splitting và filename expansion, làm mất ranh giới ban đầu. Mặc dù `"$@"` có cách mở rộng đặc biệt khi đặt trong dấu nháy kép, nó chính là cú pháp thích hợp để chuyển nhiều đối số riêng biệt.

### 4.4. Khi cần lưu danh sách để dùng sau

Bash có mảng:

```bash
saved_args=( "$@" )
printf 'So phan tu da luu: %s\n' "${#saved_args[@]}"

for item in "${saved_args[@]}"; do
    printf 'Du lieu: <%s>\n' "$item"
done
```

Không lưu toàn bộ tham số vào một biến chuỗi duy nhất rồi mong tách lại chính xác bằng dấu cách. Danh sách `'alpha beta'`, `''`, `'*.csv'` không thể khôi phục đáng tin từ một chuỗi nối bằng khoảng trắng.

## 5. Kiểm tra số lượng: `$#`, điều kiện và mã thoát

Một script nên nói rõ nó yêu cầu bao nhiêu đối số và xử lý ra sao khi thiếu hoặc thừa.

### 5.1. Yêu cầu đúng hai đối số

```bash
#!/usr/bin/env bash

if (( $# != 2 )); then
    printf 'Cach dung: %s INPUT OUTPUT\n' "${0##*/}" >&2
    exit 2
fi

input_path=$1
output_path=$2
printf 'Input: <%s>; Output: <%s>\n' "$input_path" "$output_path"
```

Trong Bash, biểu thức `(( ... ))` là ngữ cảnh số học; `$#` là số nguyên đếm số đối số. Script ở ví dụ **chỉ in thông tin**, không tự sao chép hay ghi tệp.

Các quy ước:

- Nếu `$#` khác 2, in hướng dẫn sử dụng ra **stderr** bằng `>&2`.
- `exit 2` báo lỗi sử dụng lệnh theo một quy ước thường gặp; các chương trình có thể định nghĩa mã lỗi riêng.
- `${0##*/}` lấy phần cuối của chuỗi tên script để viết thông báo gọn hơn. Giá trị `$0` không được tính vào `$#`.
- Kiểm tra số lượng **trước khi** dùng `$1` hoặc `$2` sẽ rõ ràng hơn, đặc biệt khi script bật `set -u`.

Đừng nhầm `$#` (đếm đối số) với `$?` (mã thoát của lệnh/pipeline gần nhất). Hai tham số đặc biệt có mục đích hoàn toàn khác nhau.

### 5.2. Ít nhất, nhiều nhất và khoảng hợp lệ

```bash
# It nhat mot doi so:
if (( $# < 1 )); then
    printf 'Can it nhat 1 doi so\n' >&2
    exit 2
fi

# Toi da ba doi so:
if (( $# > 3 )); then
    printf 'Chi cho phep toi da 3 doi so\n' >&2
    exit 2
fi
```

Trong script thực tế, gộp điều kiện thành `(( $# < 1 || $# > 3 ))` khi khoảng hợp lệ là 1–3. Các toán tử `||` ở đây nằm trong **biểu thức số học** của Bash; không nhầm với `||` dùng để nối hai lệnh ngoài ngữ cảnh số học.

### 5.3. Đối số không có và đối số rỗng

Trong Bash, các mở rộng tham số sau có ý nghĩa khác:

| Cú pháp | Khi đối số chưa được đặt | Khi đối số đã được truyền là chuỗi rỗng |
| --- | --- | --- |
| `"${2-default}"` | Lấy `default` | Giữ chuỗi rỗng |
| `"${2:-default}"` | Lấy `default` | Lấy `default` |
| `"$2"` | Có thể gặp lỗi khi `set -u` được bật | Lấy chuỗi rỗng |

Ví dụ:

```bash
mode="${3:-preview}"
printf 'Che do: %s\n' "$mode"
```

Nếu `$3` chưa có hoặc rỗng, `mode` nhận `preview`. Hãy chọn `:-` chỉ khi **chuỗi rỗng cũng được coi như không cung cấp giá trị**; nếu chuỗi rỗng có ý nghĩa riêng, dùng `-` và kiểm tra số lượng trước.

### 5.4. Đếm đối số không thay thế kiểm tra nội dung

Script nhận đúng hai tham số vẫn có thể nhận `''` và `''`. Nếu yêu cầu đường dẫn không rỗng, hãy kiểm tra rõ:

```bash
if [[ -z $input_path || -z $output_path ]]; then
    printf 'Duong dan khong duoc rong\n' >&2
    exit 2
fi
```

Tùy nhiệm vụ, còn cần kiểm tra tệp có tồn tại, quyền truy cập, định dạng đầu vào, tên tùy chọn và đường dẫn tương đối/đường dẫn tuyệt đối. Quoting bảo vệ ranh giới đối số nhưng **không tự xác minh dữ liệu hợp lệ**.

## 6. `shift`: xử lý lần lượt các tham số vị trí

Trong Bash, `shift` loại bỏ tham số vị trí đầu tiên: giá trị ở `$2` trở thành `$1`, `$3` thành `$2`, và `$#` giảm một nếu trước đó có đủ tham số.

Ví dụ script được gọi với ba đối số `one`, `two`, `three`:

```bash
printf 'Truoc: so=%s, dau=%s\n' "$#" "${1-}"
shift
printf 'Sau mot shift: so=%s, dau=%s\n' "$#" "${1-}"
```

Sau `shift`, số đối số từ 3 giảm còn 2, và đối số đầu hiện tại là `two`.

Có thể dùng `shift 2` để bỏ hai tham số đầu, nhưng phải bảo đảm đang có đủ số tham số cần bỏ. Không chạy `shift` vô điều kiện trên danh sách rỗng, đặc biệt khi script yêu cầu xử lý mã lỗi chính xác.

### 6.1. Duyệt lần lượt một danh sách

```bash
while (( $# > 0 )); do
    current=$1
    printf 'Dang xu ly: <%s>\n' "$current"
    shift
done
```

Vòng lặp trên chỉ đọc và in từng đối số. Dù ranh giới được giữ đúng, `shift` **thay đổi danh sách tham số vị trí hiện tại**: sau vòng lặp, `$#` bằng 0. Nếu còn cần dùng lại danh sách ban đầu, hãy lưu trước bằng `original_args=( "$@" )`.

### 6.2. Dấu `--` và việc phân tích tùy chọn

Nhiều tiện ích quy ước `--` đánh dấu kết thúc phần tùy chọn, nhưng **script Bash không tự loại bỏ `--`**. Nếu bên gọi truyền `--`, nó vẫn là một đối số vị trí; chính script hoặc bộ phân tích tùy chọn phải hiểu và xử lý nó.

Ví dụ đơn giản:

```bash
while (( $# > 0 )); do
    case $1 in
        --)
            shift
            break
            ;;
        --verbose)
            printf 'Bat che do hien thong tin\n'
            shift
            ;;
        -*)
            printf 'Tuy chon khong ho tro: %s\n' "$1" >&2
            exit 2
            ;;
        *)
            break
            ;;
    esac
done
```

Đây chỉ là một ví dụ về logic phân tích tùy chọn; các chương trình thực tế có thể dùng `getopts` hoặc thư viện/tiện ích phù hợp để xử lý tập tham số phức tạp. Không trộn lẫn **số lượng đối số thô** với **số lượng đối số còn lại sau khi xử lý tùy chọn**.

## 7. Tham số vị trí của hàm và thay đổi bằng `set --`

### 7.1. Hàm Bash có tham số riêng trong thời gian được gọi

```bash
show_pair() {
    printf 'Ham: %s doi so\n' "$#"
    printf 'A=<%s>; B=<%s>\n' "${1-}" "${2-}"
}

show_pair 'alpha beta' 'gamma'
```

Khi hàm chạy, `$1`, `$2`, `$#` và `"$@"` của hàm biểu thị **đối số truyền cho hàm**, không tự động là toàn bộ đối số gốc của script. Sau khi hàm trả về, các tham số vị trí của caller được khôi phục theo quy tắc của Bash.

Nếu muốn chuyển tiếp đúng tất cả đối số của script cho một hàm:

```bash
show_pair "$@"
```

Nếu script được gọi với nhiều hơn hai đối số, hàm sẽ nhận toàn bộ danh sách; ví dụ `show_pair` ở trên chỉ in hai giá trị đầu.

### 7.2. `set --` thay thế danh sách tham số vị trí hiện tại

```bash
set -- 'file one.txt' '' 'file three.txt'
printf 'So doi so moi: %s\n' "$#"

for item in "$@"; do
    printf '<%s>\n' "$item"
done
```

Trong Bash, `set -- ...` đặt lại danh sách positional parameters của **ngữ cảnh hiện tại**. Nó hữu ích khi muốn chuẩn hóa danh sách đối số, nhưng có thể làm mất danh sách cũ nếu không lưu trước.

Ví dụ lưu và khôi phục trong script Bash:

```bash
saved=( "$@" )
set -- 'temporary' 'args'
printf 'Tam thoi: %s\n' "$#"
set -- "${saved[@]}"
printf 'Da khoi phuc: %s\n' "$#"
```

Khi thử nghiệm tương tác, đừng chạy `set --` một cách tùy tiện nếu bạn còn muốn giữ các tham số hiện tại của shell. Trong script độc lập, các thay đổi không quay về tiến trình shell cha.

### 7.3. Tên script và trường hợp `bash -c`

```bash
bash -c 'printf "zero=<%s>; one=<%s>; count=%s\n" "$0" "$1" "$#"' marker 'hello world'
```

Ở lời gọi `bash -c` này, chuỗi `marker` trở thành `$0` của Bash con, còn `hello world` là `$1`, và `$#` bằng 1. Đừng dùng `$0` như một đường dẫn đã được xác minh; nó phản ánh **cách shell được gọi**, có thể khác với đường dẫn vật lý của script hoặc thay đổi theo cách chạy.

## 8. Script Bash hoàn chỉnh: kiểm tra đầu vào mà không sửa dữ liệu

Ví dụ sau trình bày một giao diện dòng lệnh nhỏ: nhận **đường dẫn nguồn**, **đường dẫn đích**, và một cờ tùy chọn `--dry-run`. Script chỉ in thông tin nhận được, không đọc/ghi tệp. Đây là mẫu an toàn để thử nghiệm việc nhận và đếm đối số.

Lưu nội dung thành `preview-job.sh`:

```bash
#!/usr/bin/env bash

usage() {
    printf 'Cach dung: %s SOURCE DEST [--dry-run]\n' "${0##*/}" >&2
}

if (( $# < 2 || $# > 3 )); then
    usage
    exit 2
fi

source_path=$1
destination_path=$2

if [[ -z $source_path || -z $destination_path ]]; then
    printf 'SOURCE va DEST khong duoc rong\n' >&2
    usage
    exit 2
fi

if (( $# == 3 )) && [[ $3 != '--dry-run' ]]; then
    printf 'Tuy chon khong ho tro: <%s>\n' "$3" >&2
    usage
    exit 2
fi

printf 'So doi so da nhan: %s\n' "$#"
printf 'Nguon: <%s>\n' "$source_path"
printf 'Dich: <%s>\n' "$destination_path"

if (( $# == 3 )); then
    printf 'Che do: dry-run\n'
else
    printf 'Che do: preview\n'
fi
```

Chạy thử:

```bash
bash ./preview-job.sh 'bao cao goc.csv' 'ket qua.csv'
bash ./preview-job.sh 'bao cao goc.csv' 'ket qua.csv' --dry-run
```

Lệnh đầu nhận 2 đối số; lệnh thứ hai nhận 3. Cả hai bảo toàn chuỗi nguồn chứa dấu cách nhờ quoting ở phía gọi và khi sử dụng biến trong script.

Thử lỗi một cách không phá hủy:

```bash
bash ./preview-job.sh 'chi co mot doi so'
bash ./preview-job.sh '' 'dich.csv'
bash ./preview-job.sh 'nguon.csv' 'dich.csv' --unknown
```

Các lời gọi này đều nhận thông báo lỗi sử dụng hoặc lỗi giá trị và kết thúc với mã khác 0. Ở phiên shell gọi, hãy lưu `$?` ngay sau lệnh lỗi nếu muốn kiểm tra mã thoát; đừng chạy một lệnh thành công khác trước khi lấy trạng thái.

**Giới hạn cố ý:** đây là ví dụ về **giao diện nhận tham số**, chưa phải công cụ xử lý file. Khi thêm thao tác thật, phải kiểm tra quyền, tồn tại tệp, đường dẫn đích, hành vi ghi đè và mã lỗi chương trình con.

## 9. PowerShell: `param(...)`, `$args` và tham số có tên

PowerShell cũng nhận đối số theo vị trí, nhưng hỗ trợ trực tiếp **tham số có tên**, **kiểu dữ liệu**, **switch**, **giá trị mặc định** và các quy tắc binding. Không dịch máy móc `$1` hay `$#` từ Bash sang PowerShell.

### 9.1. Khối `param(...)` trong một script PowerShell

Lưu nội dung thành `show-params.ps1`:

```powershell
param(
    [Parameter(Position = 0)]
    [string]$SourcePath,

    [Parameter(Position = 1)]
    [string]$DestinationPath,

    [switch]$DryRun
)

Write-Output "Nguon: <$SourcePath>"
Write-Output "Dich: <$DestinationPath>"
Write-Output "DryRun: $($DryRun.IsPresent)"
Write-Output "So tham so duoc bind tu loi goi: $($PSBoundParameters.Count)"
Write-Output "So doi so chua duoc bind: $($args.Count)"
```

Trong PowerShell, có thể gọi với tham số vị trí:

```powershell
./show-params.ps1 'bao cao goc.csv' 'ket qua.csv'
```

Hoặc gọi theo tên:

```powershell
./show-params.ps1 -DestinationPath 'ket qua.csv' -SourcePath 'bao cao goc.csv' -DryRun
```

Cùng một script có thể tiếp nhận giá trị theo tên hoặc theo vị trí khai báo (nhờ `Position = 0` và `Position = 1`). Với tham số có tên, **thứ tự xuất hiện trên dòng lệnh không còn quyết định đối số đó gắn vào tham số nào**.

Khối `param(...)` ở cấp script phải đứng trước các câu lệnh thực thi thông thường trong script, ngoại trừ những cấu trúc được ngôn ngữ cho phép đặt trước như chú thích hoặc khai báo `using`. Trên Windows, chính sách thực thi có thể ảnh hưởng khả năng chạy tệp `.ps1`; không thay đổi chính sách bảo mật chỉ để bỏ qua lỗi mà chưa xác định nguyên nhân.

### 9.2. `$args.Count` không tương đương trực tiếp `$#` của Bash

Trong PowerShell, `$args` thường chứa các **đối số chưa được binding vào tham số khai báo** trong ngữ cảnh script/hàm thích hợp. Do đó:

- `$args[0]` là phần tử đầu của **danh sách đối số chưa được bind** nếu danh sách đó có phần tử.
- `$args.Count` đếm các phần tử còn lại ở danh sách ấy, **không nhất thiết đếm tất cả giá trị người dùng đã truyền**.
- Khi khai báo các tham số bằng `param(...)`, các giá trị bind vào tham số khai báo được truy cập qua **tên biến** tương ứng, chẳng hạn `$SourcePath`.

Ví dụ hàm PowerShell đơn giản:

```powershell
function Show-Remaining {
    param([string]$First)
    Write-Output "First: <$First>"
    Write-Output "Remaining count: $($args.Count)"
}

Show-Remaining 'mot' 'hai' 'ba'
```

Trong hàm đơn giản này, đối số `mot` bind vào `$First`, còn `hai` và `ba` thuộc phần chưa bind, nên `$args.Count` là 2. Với **advanced functions** có `[CmdletBinding()]`, các đối số không khớp có thể bị từ chối theo quy tắc binding thay vì được chấp nhận như trong hàm đơn giản.

Nếu mục tiêu là bảo đảm giao diện có đúng hai giá trị bắt buộc, hãy kiểm tra **tham số đã định nghĩa**, thay vì phụ thuộc vào `$args.Count == 2`.

### 9.3. `$PSBoundParameters` đếm những tham số được bind từ lời gọi

`$PSBoundParameters` là một dictionary cho biết các tham số đã được **binding một cách rõ ràng** trong lời gọi vào script/hàm có khối tham số, bao gồm tham số được truyền theo vị trí hoặc theo tên.

Nếu script có tham số mặc định:

```powershell
param(
    [Parameter(Position = 0)]
    [string]$Mode = 'preview'
)

Write-Output "Mode = $Mode"
Write-Output "Nguoi goi co cung cap Mode? $($PSBoundParameters.ContainsKey('Mode'))"
```

Khi không truyền `Mode`, biến `$Mode` vẫn có giá trị `preview` nhưng dictionary **không tự tính tham số mặc định đó là do người gọi truyền**. Khi truyền `-Mode verify` hoặc cung cấp giá trị vị trí hợp lệ, dictionary ghi nhận `Mode`.

Vì vậy `$PSBoundParameters.Count` không phải một bản sao của `$#` trong Bash. Nó đếm **tên tham số đã bind**, không đại diện một cách tổng quát cho số token hay số đối số thô của dòng lệnh.

### 9.4. Tham số bắt buộc và switch

PowerShell hỗ trợ `[Parameter(Mandatory = $true)]` để đánh dấu một tham số bắt buộc. Trong phiên tương tác, PowerShell có thể **nhắc người dùng nhập giá trị** thay vì chỉ tự in hướng dẫn, nên trong tự động hóa không tương tác phải thiết kế cách báo lỗi phù hợp.

Với cờ kiểu `[switch]$DryRun`, một lời gọi `-DryRun` làm giá trị switch được bật. Kiểm tra `$DryRun.IsPresent` thể hiện việc cờ xuất hiện ở ngữ cảnh thông thường; với cú pháp gán rõ `-DryRun:$false`, trạng thái hiệu lực của switch là false. Nếu muốn logic phụ thuộc vào giá trị bật/tắt, có thể kiểm tra trực tiếp `if ($DryRun) { ... }`.

## 10. Script PowerShell hoàn chỉnh: đếm và kiểm tra đầu vào

Ví dụ sau tương đương **về mục tiêu giao diện** với ví dụ Bash ở phần 8, nhưng sử dụng cách binding tham số của PowerShell. Lưu thành `preview-job.ps1`:

```powershell
param(
    [Parameter(Position = 0)]
    [string]$SourcePath,

    [Parameter(Position = 1)]
    [string]$DestinationPath,

    [switch]$DryRun
)

if ([string]::IsNullOrWhiteSpace($SourcePath) -or
    [string]::IsNullOrWhiteSpace($DestinationPath)) {
    [Console]::Error.WriteLine(
        'Cach dung: ./preview-job.ps1 SOURCE DEST [-DryRun]'
    )
    exit 2
}

if ($args.Count -gt 0) {
    [Console]::Error.WriteLine('Co doi so khong duoc nhan dien')
    exit 2
}

Write-Output "Nguon: <$SourcePath>"
Write-Output "Dich: <$DestinationPath>"
Write-Output "So tham so duoc bind: $($PSBoundParameters.Count)"
Write-Output "Che do DryRun: $([bool]$DryRun)"
```

Chạy từ PowerShell:

```powershell
./preview-job.ps1 'bao cao goc.csv' 'ket qua.csv'
./preview-job.ps1 -SourcePath 'bao cao goc.csv' -DestinationPath 'ket qua.csv' -DryRun
```

Lệnh đầu chỉ bind hai tham số, lệnh thứ hai bind thêm `DryRun`. Khác với Bash, **không dùng `$args.Count` làm số lượng toàn bộ tham số** nếu script có khối `param(...)`.

Ví dụ này chỉ in thông tin, không sửa tệp. Đối với script PowerShell nâng cao, có thể dùng `ValidateNotNullOrEmpty`, `ValidateSet`, parameter sets và xử lý lỗi có cấu trúc thay vì viết toàn bộ logic kiểm tra bằng tay. Nếu cần hỗ trợ Windows PowerShell 5.1 và PowerShell 7+, hãy kiểm tra hành vi thực tế trên các phiên bản được dự án cam kết.

## 11. Chuyển tiếp đối số giữa script và chương trình khác

### 11.1. Trong Bash: dùng `"$@"`

Nếu cần chuyển **toàn bộ tham số ban đầu** đến một script Bash con:

```bash
# Script cha, minh hoa khi child.sh da ton tai:
bash ./child.sh "$@"
```

Cú pháp `"$@"` giữ cả ranh giới đối số chứa dấu cách và **đối số rỗng**. Tránh viết:

```bash
# De mat ranh gioi, khong nen dung:
# bash ./child.sh $*
# bash ./child.sh "$*"
```

Ví dụ thứ nhất có nguy cơ tách từ/globbing; ví dụ thứ hai thường gộp toàn bộ danh sách thành một đối số, thay vì truyền từng đối số.

Trường hợp cần thêm một đối số vào đầu danh sách:

```bash
bash ./child.sh --preview "$@"
```

Script con nhận `--preview` là đối số mới đầu tiên và các giá trị gốc theo sau. Đừng giả định dấu `--preview` được shell tự hiểu; script con phải có giao diện hỗ trợ nó.

### 11.2. PowerShell: mảng và splatting

Trong PowerShell, một mảng giữ được từng giá trị:

```powershell
$ForwardArgs = @('bao cao.csv', '', '*.txt')

# Script dich phai da ton tai va chap nhan giao dien tuong ung:
# & ./child.ps1 @ForwardArgs
```

Khi dùng `@ForwardArgs` ở vị trí gọi lệnh, PowerShell **splat** các phần tử mảng thành các đối số riêng. Có thể dùng hashtable splatting để truyền **tham số có tên**:

```powershell
$Options = @{
    SourcePath      = 'bao cao goc.csv'
    DestinationPath = 'ket qua.csv'
    DryRun          = $true
}

# & ./preview-job.ps1 @Options
```

Giới hạn cần nhớ: cách PowerShell truyền đối số cho **chương trình native** có thể khác giữa phiên bản PowerShell và cách chương trình Windows phân tích command line. Splatting và trích dẫn giúp duy trì cấu trúc trong PowerShell, nhưng không thay thế việc thử nghiệm với chương trình đích khi gặp dấu nháy, đối số rỗng hoặc dấu gạch chéo ngược.

### 11.3. Dữ liệu không đáng tin không nên trở thành mã shell

Giả sử tên tệp do người dùng cung cấp chứa dấu cách, dấu `*`, `;` hoặc `$`. Không dựng một chuỗi rồi yêu cầu shell phân tích lại:

```bash
# Sai huong khi du lieu co the khong dang tin:
# eval "some_tool $1"
```

Thay vào đó, dùng chương trình đã xác minh và truyền **giá trị từng đối số**:

```bash
# Minh hoa cau truc, some_tool phai la chuong trinh duoc xac minh:
# some_tool -- "$1"
```

Dấu `--` được nhiều tiện ích hỗ trợ để đánh dấu kết thúc tùy chọn; **không phải mọi chương trình đều hỗ trợ**, nên phải kiểm tra giao diện đích. Nếu thông tin nhạy cảm được truyền qua dòng lệnh, lưu ý trên nhiều hệ thống đối số tiến trình có thể bị quan sát bởi cơ chế quản trị/giám sát; nên dùng stdin hoặc kênh cấp secret chuyên dụng khi thích hợp.

## 12. Bảng đối chiếu và lỗi thường gặp

| Nhu cầu | Bash | PowerShell |
| --- | --- | --- |
| Lấy đối số vị trí thứ nhất | `$1` | `$args[0]` **chỉ khi đối số chưa bind**; nên dùng tham số khai báo như `$SourcePath` |
| Lấy đối số vị trí thứ mười | `${10}` | Dùng tham số khai báo với `Position` hoặc phần tử mảng tương ứng trong ngữ cảnh phù hợp |
| Đếm toàn bộ đối số vị trí hiện tại | `$#` | Không có biến tự động tương đương hoàn toàn khi dùng binding tham số |
| Duyệt và giữ ranh giới từng đối số | `for x in "$@"` | Mảng dữ liệu, `foreach` và splatting phù hợp |
| Lưu danh sách đối số | `saved=( "$@" )` | `$saved = @($args)` khi đang xử lý đối số chưa bind |
| Đếm tham số đã bind | Cần tự phân tích nếu dùng tên tùy chọn | `$PSBoundParameters.Count` |
| Dịch tham số đầu | `shift` | Không có phép dịch trực tiếp tương đương cho `param(...)`; thao tác trên mảng hoặc thiết kế binding rõ ràng |
| Đặt lại tham số vị trí | `set -- ...` | Thay thế nội dung mảng hoặc biến đã khai báo theo nhu cầu |

Các lỗi phổ biến và cách phòng tránh:

1. **Nhầm `$0` là đối số đầu:** trong Bash, `$1` mới là đối số đầu do người gọi truyền cho script.
2. **Dùng `$10`:** Bash hiểu khác với `${10}`.
3. **Dùng `"$*"` để chuyển tiếp:** có thể gộp nhiều đối số thành một chuỗi; dùng `"$@"`.
4. **Bỏ quote khi dùng đối số:** giá trị đã được truyền đúng vẫn có thể bị tách lại bên trong script.
5. **Kiểm tra `-n $1` thay cho `$#`:** không phân biệt được đối số vắng mặt với đối số đã truyền nhưng rỗng.
6. **Gọi `shift` quá số tham số hiện có:** dẫn đến lỗi và làm xử lý tham số khó dự đoán.
7. **Giả định PowerShell `$args.Count` đếm tất cả đầu vào:** các tham số khai báo đã bind không nằm trong danh sách này.
8. **Dùng số tham số đã bind để đo số đối số thô:** `$PSBoundParameters.Count` không tính các giá trị mặc định chưa được người gọi cung cấp.
9. **Nối chuỗi để thực thi lại bằng shell:** dữ liệu có thể bị hiểu thành cú pháp, làm mất ranh giới hoặc gây thực thi ngoài ý muốn.

## 13. Bài tập thực hành và đáp án

### Bài tập A — Đếm chính xác cả đối số rỗng

Chạy:

```bash
bash ./show-args.sh 'bao cao.csv' '' '*.csv'
```

**Câu hỏi:** `$#` bằng bao nhiêu, và `$2` có giá trị gì?

**Đáp án:** `$#` bằng **3**; `$2` là **chuỗi rỗng**. Hai dấu nháy đơn liền nhau ở phía gọi tạo một đối số có độ dài bằng 0; nó vẫn được tính.

### Bài tập B — Tham số thứ mười

```bash
set -- a b c d e f g h i j
printf 'Ten=%s; Nhan=%s\n' "$10" "${10}"
```

**Đáp án:** `Ten=a0; Nhan=j`. `$10` ghép `$1` với ký tự 0, còn `${10}` đọc đúng đối số thứ mười. Chỉ thực hành `set --` trong script hoặc shell thử nghiệm vì nó thay đổi tham số vị trí hiện tại.

### Bài tập C — Giữ ranh giới danh sách

```bash
set -- 'mot hai' '' 'ba'
for arg in "$@"; do
    printf '<%s>\n' "$arg"
done
```

**Đáp án:** vòng lặp in ba dòng: `<mot hai>`, `<>`, `<ba>`. Nếu thay `"$@"` bằng `"$*"`, vòng lặp với `IFS` mặc định không còn ba lượt tương ứng.

### Bài tập D — `shift` tác động thế nào?

```bash
set -- red green blue
shift
printf 'Count=%s; First=%s\n' "$#" "$1"
```

**Đáp án:** `Count=2; First=green`. `shift` bỏ `red` và dịch các tham số còn lại lên một vị trí.

### Bài tập E — Phân biệt PowerShell `$args` và tham số có tên

```powershell
function Show-Input {
    param([string]$Name = 'guest')
    Write-Output "Name=$Name"
    Write-Output "ArgsCount=$($args.Count)"
    Write-Output "BoundCount=$($PSBoundParameters.Count)"
}

Show-Input -Name Lan
```

**Đáp án:** thông thường in `Name=Lan`, `ArgsCount=0`, `BoundCount=1`. Giá trị `Lan` được bind theo tên `Name`; nó không thuộc danh sách `$args` chưa bind.

### Bài tập F — Tham số mặc định có được tính là do người gọi truyền?

```powershell
function Show-Mode {
    param([string]$Mode = 'preview')
    Write-Output "Mode=$Mode"
    Write-Output "Duoc cung cap? $($PSBoundParameters.ContainsKey('Mode'))"
}

Show-Mode
```

**Đáp án:** `Mode=preview` và `Duoc cung cap? False`. Tham số được khởi tạo bằng giá trị mặc định không tự xuất hiện trong `$PSBoundParameters` khi người gọi chưa cung cấp nó.

## 14. Checklist để thiết kế giao diện script đáng tin cậy

Trước khi coi một script nhận tham số là hoàn chỉnh, hãy tự kiểm tra:

- **Hợp đồng đầu vào:** script yêu cầu bao nhiêu giá trị, đâu là bắt buộc, đâu là tùy chọn, có tham số có tên hay không?
- **Đếm và kiểm tra:** số đối số được kiểm tra **trước khi sử dụng**; đối số rỗng, thiếu, thừa hoặc không hợp lệ có được xử lý khác nhau không?
- **Quoting và chuyển tiếp:** tên tệp chứa dấu cách, wildcard, ký tự đặc biệt và chuỗi rỗng còn giữ nguyên ranh giới không?
- **Thay đổi tham số:** `shift` hoặc `set --` có làm mất danh sách ban đầu không? Có cần lưu mảng trước không?
- **Khác biệt shell:** Bash dùng `$#` và `"$@"`, còn PowerShell có `param(...)`, `$args` và `$PSBoundParameters`; mã có đúng ngữ nghĩa shell đích không?
- **Lỗi và quan sát:** lỗi sử dụng có được báo ra stderr, có mã thoát thích hợp, và có tránh ghi dữ liệu nhạy cảm vào log không?
- **Tính an toàn:** dữ liệu được truyền như đối số/đối tượng thay vì bị ghép vào một chuỗi lệnh rồi phân tích lại không?

Kết luận: **tham số vị trí không chỉ là cách lấy chuỗi từ dòng lệnh, mà còn là hợp đồng dữ liệu giữa người gọi và script**. Trong Bash, hãy nhớ đối số đầu là `$1`, số lượng hiện tại là `$#`, và `"$@"` giữ từng đối số khi cần duyệt hoặc chuyển tiếp. Trong PowerShell, ưu tiên khai báo `param(...)` rõ ràng và phân biệt `$args.Count` với `$PSBoundParameters.Count`. Khi kết hợp kiểm tra số lượng, quoting, phạm vi biến và mã thoát đúng cách, script trở nên dễ dùng, dễ kiểm tra và ít lỗi hơn khi tự động hóa.
