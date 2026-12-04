# Đối số chứa khoảng trắng, xuống dòng hoặc chuỗi rỗng

Khi gọi một chương trình qua terminal, shell không đơn thuần gửi cả dòng lệnh như một chuỗi văn bản cho chương trình. Nó phân tích cú pháp, mở rộng biểu thức và xây dựng một **danh sách đối số** (*argument vector*, thường gọi là `argv`). Trong danh sách này, mỗi đối số có ranh giới riêng. **Khoảng trắng, tab hoặc ký tự xuống dòng có thể nằm ngay trong một đối số**, còn chuỗi rỗng cũng có thể là một đối số hợp lệ.

Nếu không phân biệt các trường hợp này, script có thể xử lý sai đường dẫn, bỏ sót giá trị rỗng, truyền nhầm option, hoặc không bảo toàn dữ liệu khi chuyển tiếp đến tiến trình con.

Bài học thuộc chương **Tham số và đối số** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, liên hệ trực tiếp với quoting/escaping, biến môi trường, đường dẫn, pipeline và mã thoát khi viết script Bash và PowerShell an toàn, dễ kiểm tra.

Mục tiêu của bài:

- Phân biệt **không truyền đối số**, **một đối số rỗng**, **đối số có dấu cách** và **đối số có newline**.
- Dùng `"$1"`, `"$@"` và mảng Bash để giữ nguyên ranh giới giá trị.
- Hiểu tác động của `IFS`, word splitting, globbing và command substitution.
- Truyền danh sách tên file chứa newline bằng cơ chế an toàn như NUL hoặc API filesystem.
- So sánh cách PowerShell xử lý chuỗi rỗng và đối số của script/cmdlet so với native executable.
- Kiểm tra những gì chương trình **thật sự nhận** trước khi thực thi lệnh thay đổi dữ liệu.

## 1. Ranh giới đối số quan trọng hơn cách hiển thị

Xét chương trình giả định `tool`:

~~~bash
tool "annual summary.csv" "" "approved"
~~~

Shell truyền ba đối số dữ liệu:

~~~text
argv[0] = tool
argv[1] = annual summary.csv
argv[2] =                 (chuỗi rỗng)
argv[3] = approved
~~~

Dấu nháy kép trong câu lệnh trên giúp shell tạo ranh giới; chúng **không tự nằm trong nội dung các đối số**.

So sánh:

| Câu gọi Bash | Số đối số dữ liệu | Giá trị |
| --- | ---: | --- |
| `tool` | 0 | Không có đối số |
| `tool ""` | 1 | Chuỗi rỗng, độ dài 0 |
| `tool " "` | 1 | Một dấu cách |
| `tool "a b"` | 1 | Một chuỗi chứa dấu cách |
| `tool a b` | 2 | Hai chuỗi `a` và `b` |
| `tool "a" "b"` | 2 | Hai chuỗi |
| `tool "a""b"` | 1 | Một chuỗi `ab` |
| `tool $'a\nb'` | 1 | Một chuỗi chứa newline thật (Bash) |

Ở cấp giao diện `execve` trên Unix-like, một tiến trình nhận mảng các chuỗi đối số. Byte dấu cách hoặc newline **không phải dấu phân cách argv**; việc tách thành nhiều đối số thường xuất phát từ cú pháp và các phép mở rộng shell trước khi tiến trình được tạo.

Số lượng đối số được truyền **không nhất thiết bằng số dòng** được in ra màn hình. Một chuỗi chứa newline có thể chiếm nhiều dòng hiển thị.

## 2. Hàm Bash quan sát đối số, không sửa dữ liệu

Dùng hàm sau để kiểm tra chính xác số lượng, độ dài và biểu diễn giá trị:

~~~bash
show_args() {
    local index=0

    printf 'argc=%d\n' "$#"

    for value in "$@"; do
        printf 'argv[%d] length=%d shell_repr=%q\n' \
            "$index" "${#value}" "$value"
        index=$((index + 1))
    done
}
~~~

`$#` là số đối số vị trí trong hàm; `"$@"` giữ mỗi đối số thành một phần tử riêng. `%q` là định dạng riêng của Bash giúp hiển thị chuỗi theo biểu diễn có thể escape cho shell. `${#value}` là độ dài theo cách Bash/locale xử lý ký tự, không nhất thiết là số byte UTF-8.

Thử:

~~~bash
show_args
show_args ''
show_args ' '
show_args 'annual summary.csv'
show_args 'first' 'second'
show_args $'line 1\nline 2'
~~~

Kết quả cần quan sát:

- `show_args` có `argc=0`.
- `show_args ''` có `argc=1`, giá trị độ dài `0`.
- `show_args ' '` có `argc=1`, giá trị độ dài `1`.
- `show_args 'annual summary.csv'` có đúng `1` đối số.
- `show_args 'first' 'second'` có `2` đối số.
- `show_args $'line 1\nline 2'` có `1` đối số nhưng chứa newline.

Dùng hàm quan sát trong môi trường thực hành, không ghi giá trị bí mật vào log. `%q` hữu ích với Bash nhưng không phải định dạng trao đổi dữ liệu chung cho PowerShell, JSON hay CLI khác.

### 2.1. Phiên bản POSIX sh đơn giản

POSIX `sh` không bắt buộc hỗ trợ `local`, `%q` và `$'...'`. Một cách di động hơn:

~~~sh
show_args_posix() {
    printf 'argc=%s\n' "$#"
    index=0
    for value do
        printf 'argv[%s]=<%s>\n' "$index" "$value"
        index=$((index + 1))
    done
}

show_args_posix '' 'two words'
~~~

`for value do` duyệt từng tham số vị trí; trong trường hợp không có đối số, vòng lặp không chạy. Định dạng `<%s>` không đủ để phân biệt mọi nội dung có newline/ký tự điều khiển khi nhìn bằng mắt, nên chỉ dùng để học trường hợp đơn giản.

## 3. Khoảng trắng: quote biến để giữ một đối số

~~~bash
filename='./reports/annual summary.csv'

# Một đối số chứa dấu cách:
show_args "$filename"

# Có thể bị chia thành hai đối số:
show_args $filename
~~~

Ở shell word thông thường, **biến được mở rộng mà không quote** có thể bị *word splitting* theo `IFS`, sau đó bị *pathname expansion* (globbing). Cùng một giá trị có thể cho kết quả khác nhau tùy filesystem.

Viết một pathname trong biến theo đúng dữ liệu thực, rồi quote **tại vị trí sử dụng**:

~~~bash
filename='./reports/annual summary.csv'
program "$filename"
~~~

Không tự lưu backslash với hy vọng shell sẽ dùng chúng làm quote khi giá trị được mở rộng về sau:

~~~bash
# Sai nếu tên thật không có backslash:
# filename='./reports/annual\ summary.csv'
# program $filename
~~~

Backslash bên trong giá trị của biến không tự trở thành cú pháp quoting ở một lần mở rộng không quote. Nếu cần truyền một pathname, dùng `"$filename"`.

### 3.1. Dấu sao trong biến cũng là một rủi ro

~~~bash
pattern='report*.csv'
show_args "$pattern"   # Literal: một đối số.
show_args $pattern     # Có thể glob thành nhiều pathname.
~~~

Quoting bảo toàn cả số lượng và nội dung đối số. Nếu muốn glob thật, tách đường dẫn thư mục và mẫu một cách chủ đích:

~~~bash
directory='./reports'
printf '<%s>\n' "$directory"/*.csv
~~~

Ở đây `"$directory"` được quote, còn phần `*.csv` ngoài quote cho phép shell tìm file.

## 4. Newline thật vẫn có thể ở trong một đối số

Bash có cú pháp ANSI-C quoting `$'...'`, trong đó `\n` có thể tạo ký tự LF thật:

~~~bash
message=$'line one\nline two'
show_args "$message"
~~~

`show_args` báo **một** đối số. Trong khi đó:

~~~bash
printf '<%s>\n' "$message"
~~~

có thể hiển thị:

~~~text
<line one
line two>
~~~

Đầu ra nhiều dòng không chứng minh có nhiều đối số. Ngược lại, nếu dùng:

~~~bash
# Không an toàn: newline có thể bị tách theo IFS.
show_args $message
~~~

Bash có thể truyền hai hoặc nhiều đối số. Cùng quy tắc áp dụng cho tab và dấu cách theo giá trị `IFS`.

### 4.1. Newline trong tên file

Trên Unix-like, một thành phần tên file thường có thể chứa newline; không thể chứa byte NUL và dấu `/`. Vì vậy, filename không nên được phân tích từ output `ls` hoặc `find -print` theo từng dòng khi cần bảo toàn dữ liệu.

Không dùng:

~~~bash
# Không an toàn với tên có whitespace, newline hoặc wildcard:
# for file in $(find ./data -type f); do
#     process "$file"
# done
~~~

Command substitution loại bỏ newline cuối; mở rộng không quote tiếp tục có thể tách từ và glob. Phương án xử lý đúng với danh sách file được trình bày ở phần sau.

## 5. Đối số rỗng không giống đối số bị thiếu

Trong Bash:

~~~bash
show_args
show_args ""
show_args ''
show_args " "
~~~

Tương ứng là `0`, `1`, `1`, `1` đối số. Ba lần sau có độ dài lần lượt `0`, `0` và `1`.

So sánh biến rỗng:

~~~bash
empty=''

show_args "$empty"    # Có một đối số rỗng.
show_args $empty      # Thường không có đối số.
~~~

Điều này làm thay đổi ý nghĩa của CLI nhận nhiều tham số theo vị trí:

~~~bash
subject=''
body='Deployment complete'

# Hai đối số riêng: subject rỗng và body không rỗng.
show_args "$subject" "$body"

# Có thể chỉ còn một đối số; dễ lệch vị trí tham số.
show_args $subject "$body"
~~~

Quoting giúp giữ chuỗi rỗng **nếu chuỗi rỗng được phép**. Nếu đường dẫn nguồn hay đích bắt buộc khác rỗng, phải có **validation**, không trông cậy vào quote.

## 6. Phân biệt unset, empty và whitespace trong parameter expansion

~~~bash
unset NOTE
printf 'Unset flag: <%s>\n' "${NOTE+x}"

NOTE=''
printf 'Empty flag: <%s>\n' "${NOTE+x}"
printf 'Empty length: %s\n' "${#NOTE}"
~~~

Kết quả kỳ vọng:

~~~text
Unset flag: <>
Empty flag: <x>
Empty length: 0
~~~

Bash/POSIX parameter expansion có những dạng khác nhau:

| Biểu thức | Khi nào dùng giá trị mặc định hoặc thay thế? |
| --- | --- |
| `${var-default}` | Chỉ khi biến chưa được đặt |
| `${var:-default}` | Khi chưa đặt **hoặc rỗng** |
| `${var+alternate}` | Khi đã đặt, kể cả rỗng |
| `${var:+alternate}` | Khi đã đặt và khác rỗng |
| `${var?message}` | Báo lỗi nếu chưa đặt |
| `${var:?message}` | Báo lỗi nếu chưa đặt hoặc rỗng |

Nếu chuỗi rỗng là một giá trị hợp lệ, ví dụ “xóa nội dung mô tả”, `${1:-default}` có thể làm sai ý định vì thay cả giá trị rỗng. Sử dụng `${1-default}` hoặc kiểm tra sự hiện diện của tham số theo hợp đồng.

Không suy rằng một giá trị chỉ chứa dấu cách là rỗng. `[[ -z "$value" ]]` kiểm tra độ dài `0`; để loại giá trị chỉ gồm whitespace phải có quy tắc nghiệp vụ riêng, được kiểm thử cùng locale.

## 7. Kiểm tra `$#` trước khi dùng tham số vị trí

Trong một script Bash, `$1` là tham số vị trí đầu tiên, `$2` là thứ hai, `$#` là số lượng đối số vị trí, còn `$0` thường là tên shell/script.

Ví dụ script **chỉ kiểm tra, không copy hay ghi đè**:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    printf 'Usage: %s SOURCE DESTINATION\n' "$0" >&2
    exit 2
fi

source_path=$1
destination_path=$2

if [[ -z "$source_path" || -z "$destination_path" ]]; then
    printf 'SOURCE and DESTINATION must be non-empty\n' >&2
    exit 2
fi

printf 'Source: <%s>\n' "$source_path"
printf 'Dest  : <%s>\n' "$destination_path"
printf 'Preflight only: no data changed\n'
~~~

`set -u` khiến việc đọc biến hoặc tham số chưa được đặt có thể báo lỗi; kiểm tra `$#` trước khi đọc `$1`/`$2` giúp tạo thông báo rõ ràng. Với script thật, cần kiểm tra loại đường dẫn, symlink, quyền và chính sách ghi đè trước thao tác.

**Cảnh báo:** số lượng đúng không đồng nghĩa nội dung hợp lệ. Một đối số chứa newline hay toàn dấu cách có thể không được nghiệp vụ chấp nhận; điều này cần xác thực riêng.

## 8. `"$@"` giữ nguyên tất cả đối số, kể cả rỗng

Bash và POSIX shell có một quy tắc quan trọng:

> `"$@"` mở rộng thành từng tham số vị trí **riêng biệt**, mỗi tham số vẫn là một đối số, giữ nguyên dấu cách, newline và giá trị rỗng.

~~~bash
forward() {
    show_args "$@"
}

forward 'annual summary.csv' '' $'line A\nline B'
~~~

Kết quả là **3 đối số**, không phải một chuỗi ghép hoặc bốn dòng.

### 8.1. `"$@"` và `"$*"` khác nhau

~~~bash
set -- 'a b' '' 'c'

show_args "$@"  # Ba đối số.
show_args "$*"  # Một đối số ghép.
~~~

| Cú pháp | Ý nghĩa khi dùng trong Bash/POSIX shell |
| --- | --- |
| `"$@"` | Từng đối số độc lập, giữ cả rỗng và newline |
| `"$*"` | Một chuỗi duy nhất, các tham số ghép bằng ký tự đầu của `IFS` |
| `$@` không quote | Có thể tách từ và glob, mất ranh giới |
| `$*` không quote | Có thể tách từ và glob, mất ranh giới |

**Khi không có đối số**, `"$@"` mở rộng thành **không có phần tử nào**; `"$*"` trong ngữ cảnh được quote biểu diễn một chuỗi rỗng. Khi chuyển tiếp tham số, mặc định dùng `"$@"`.

~~~bash
for arg in "$@"; do
    printf 'One argument: <%s>\n' "$arg"
done
~~~

Vòng lặp không chạy nếu không có tham số; chạy một lần nếu có chính một đối số rỗng.

## 9. Bash -c: phân biệt phần tử đặt `$0` và dữ liệu

Khi truyền đối số qua `bash -c`, phần tử đầu sau chuỗi lệnh trở thành `$0` của Bash con:

~~~bash
bash -c '
    printf "Script label: %s\n" "$0"
    printf "Argument count: %s\n" "$#"
    for value in "$@"; do
        printf "Child got: <%s>\n" "$value"
    done
' child-label 'two words' '' $'line 1\nline 2'
~~~

Ở child: `$0` là `child-label`; `$#` bằng `3`; các đối số còn lại vẫn nguyên ranh giới.

Cách này an toàn hơn nối dữ liệu vào chuỗi lệnh:

~~~bash
# Không nên nếu dữ liệu do người dùng cung cấp:
# bash -c "process $user_input"
~~~

Với `bash -c`, hãy giữ **mã lệnh cố định**, truyền dữ liệu bằng các tham số riêng biệt.

## 10. Dùng mảng Bash để xây danh sách đối số

Bash array là công cụ phù hợp khi chương trình cần tập option động:

~~~bash
args=()
args+=('--output')
args+=('./reports/annual summary.csv')
args+=('--note')
args+=('')
args+=('--message')
args+=($'line 1\nline 2')

show_args "${args[@]}"
~~~

`"${args[@]}"` đưa từng phần tử mảng thành **một đối số riêng**, không mất phần tử rỗng.

Thêm option có điều kiện:

~~~bash
input='./data/file one.csv'
output='./out/report.csv'
verbose=false

args=(--input "$input" --output "$output")

if [[ "$verbose" == true ]]; then
    args+=(--verbose)
fi

# Xem trước danh sách, chưa chạy chương trình thật.
show_args "${args[@]}"
~~~

Sự khác nhau giữa **mảng không có phần tử** và **mảng có một chuỗi rỗng**:

~~~bash
a=()
b=('')

show_args "${a[@]}"   # 0 đối số.
show_args "${b[@]}"   # 1 đối số rỗng.
~~~

`${#a[@]}` đếm số phần tử mảng; `${#value}` đếm độ dài chuỗi. Mảng Bash không phải tính năng POSIX `sh`, nên dùng `"$@"` hoặc thiết kế khác khi cần di động.

## 11. POSIX sh: `set --` và `shift`

POSIX shell có thể dùng tham số vị trí làm một danh sách các chuỗi:

~~~sh
set -- '--input' 'file with spaces.csv' '--note' ''

printf 'Argument count: %s\n' "$#"

for value do
    printf 'Value: <%s>\n' "$value"
done
~~~

Dấu `--` sau `set` giúp tránh hiểu giá trị bắt đầu bằng `-` thành option của lệnh `set`.

Thêm vào cuối danh sách mà vẫn giữ ranh giới:

~~~sh
set -- "$@" '--mode' 'review'
~~~

Lấy phần tử đầu:

~~~sh
if [ "$#" -gt 0 ]; then
    first=$1
    shift
    printf 'First: <%s>\n' "$first"
fi
~~~

`shift` khi không có đủ tham số có thể báo lỗi; kiểm tra `$#` trước. Đối với option như `--title ""`, cần phân biệt **có đối số nhưng rỗng** với **không có giá trị sau option**.

## 12. IFS và word splitting

`IFS` (*Internal Field Separator*) ảnh hưởng đến việc tách từ của shell trong các ngữ cảnh phù hợp. Mặc định phổ biến gồm dấu cách, tab và newline.

~~~bash
text=$'red blue\ngreen'

show_args "$text"    # 1 đối số.
show_args $text      # Có thể thành 3 đối số.
~~~

Thử đổi `IFS` trong một subshell:

~~~bash
(
    IFS=:
    text='red:blue:green'

    show_args $text      # Có thể tách theo dấu :.
    show_args "$text"    # Vẫn một đối số.
)
~~~

Không thay đổi `IFS` toàn cục chỉ để “sửa” một pathname. Dùng quote, argv array và parser bản ghi phù hợp.

## 13. Đọc dòng từ stdin không giống nhận argv

Một chương trình nhận dữ liệu qua **đối số** hoặc **luồng stdin**, nhưng hai cơ chế không có cùng ranh giới.

| Kênh | Ranh giới | Phù hợp |
| --- | --- | --- |
| `argv` | Mỗi đối số là một chuỗi riêng | Option, đường dẫn, cấu hình ngắn |
| stdin theo dòng | Newline phân cách bản ghi | Dữ liệu text một dòng/record |
| stdin với NUL | Byte NUL phân cách bản ghi | Danh sách pathname Unix-like |
| File hoặc IPC | Phụ thuộc định dạng/giao thức | Dữ liệu lớn, nhiều dòng, nhị phân |

Đọc từng dòng trong Bash:

~~~bash
while IFS= read -r line; do
    show_args "$line"
done < messages.txt
~~~

`IFS=` giúp giữ whitespace đầu/cuối theo quy tắc của `read`; `-r` ngăn backslash bị hiểu như escape. `read` loại bỏ dấu xuống dòng phân cách khỏi biến `line`. Nếu file có dòng cuối **có nội dung** nhưng không kết thúc bằng LF:

~~~bash
while IFS= read -r line || [[ -n "$line" ]]; do
    show_args "$line"
done < messages.txt
~~~

Một bản ghi rỗng không có ký tự phân cách/độ dài không thể được suy ra chắc chắn từ kiểu file “mỗi dòng một record”. Nếu bản ghi có newline nội tại, phải dùng định dạng có escaping hoặc độ dài rõ ràng.

**Đừng nhầm:** một đối số chứa newline có thể đi qua argv mà không tách; nhưng khi ghi nội dung ấy vào stdin rồi đọc theo từng dòng, parser text sẽ tạo nhiều dòng.

## 14. Danh sách tên file chứa newline: dùng NUL

Trên Unix-like, pathname không thể chứa byte NUL; vì thế NUL là dấu phân cách an toàn cho danh sách tên có dấu cách/newline.

Với Bash và `find` hỗ trợ `-print0`:

~~~bash
while IFS= read -r -d '' filename; do
    # Chỉ hiển thị dạng escaped, không thay đổi file.
    printf 'File: %q\n' "$filename"
done < <(find ./data -type f -print0)
~~~

Trong ví dụ:

- `find ... -print0` kết thúc mỗi tên bằng NUL.
- `read -r -d ''` của Bash đọc đến NUL, không coi newline là dấu phân cách.
- `IFS=` giữ whitespace; `-r` giữ backslash.
- `<(...)` là process substitution của Bash.
- `%q` in escaped representation cho mục đích chẩn đoán.

`-print0`, `read -d` và process substitution không phải bộ cú pháp POSIX `sh` tối thiểu; kiểm tra runtime trước khi dùng.

Có thể để `find` trực tiếp truyền pathname cho chương trình:

~~~bash
# Chỉ xem metadata, không sửa file.
find ./data -type f -exec ls -ld -- {} +
~~~

`-exec ... {} +` gom các pathname thành nhóm đối số, tránh phân tích từ văn bản tách dòng. `--` chỉ dùng khi CLI đích hỗ trợ. Trước thao tác xóa/sửa cần kiểm tra root, symlink, quyền và phạm vi.

### 14.1. Không phân tích output của ls để lấy tên file

~~~bash
# Sai với filename chứa whitespace/newline:
# files=$(ls ./data)
# for file in $files; do
#     process "$file"
# done
~~~

Output của `ls` là văn bản hiển thị, không phải danh sách pathname có ranh giới đáng tin cậy. Cả `ls -1` cũng không làm newline an toàn nếu chính tên file có newline.

## 15. Command substitution không tạo argv array

~~~bash
paths=$(find ./data -type f -name '*.csv')
~~~

Dòng trên tạo **một chuỗi** chứa output, không phải một danh sách pathname có ranh giới. Command substitution của Bash/POSIX shell loại bỏ các newline ở cuối output; nếu sau đó biến được mở rộng không quote, shell lại word-split rồi glob.

~~~bash
show_args "$paths"    # Một đối số dài, có thể chứa newline.
show_args $paths      # Có thể thành nhiều từ hoặc pathname mới.
~~~

Không cách nào tự khôi phục chắc chắn danh sách filename gốc.

Với glob hữu hạn, dùng mảng Bash:

~~~bash
(
    shopt -s nullglob
    directory='./data'
    files=("$directory"/*.csv)

    printf 'Count: %s\n' "${#files[@]}"
    for filename in "${files[@]}"; do
        printf '%q\n' "$filename"
    done
)
~~~

`nullglob` làm mảng rỗng khi không có match. Với số lượng file rất lớn, nên xử lý streaming hoặc API filesystem thay vì chứa mọi tên trong một biến hoặc gọi một chương trình với hàng trăm nghìn đối số.

## 16. Chuỗi rỗng có thể là một giá trị CLI hợp lệ

Giả sử chương trình tưởng tượng có hợp đồng:

~~~text
send-message RECIPIENT SUBJECT BODY
~~~

Muốn subject rỗng nhưng body có dữ liệu:

~~~bash
send-message 'team@example.com' '' 'Deployment complete'
~~~

Ba đối số dữ liệu lần lượt là người nhận, **chủ đề rỗng**, nội dung. Nếu bỏ subject:

~~~bash
send-message 'team@example.com' 'Deployment complete'
~~~

ứng dụng có thể hiểu nhầm nội dung thành subject hoặc báo thiếu tham số. Không phải mọi CLI chấp nhận rỗng; có công cụ phân biệt `--name ''` với `--name=`. Phải đọc hợp đồng CLI cụ thể.

~~~bash
recipient='team@example.com'
subject=''
body='Deployment complete'

if [[ -z "$recipient" ]]; then
    printf 'Recipient required\n' >&2
    exit 2
fi

# Chỉ in các đối số, không gửi email.
show_args "$recipient" "$subject" "$body"
~~~

Khi chuỗi rỗng là lựa chọn có ý nghĩa, không mặc định thay nó bằng giá trị khác qua `${subject:-default}`.

## 17. PowerShell: đối số có khoảng trắng, newline và chuỗi rỗng

PowerShell dùng cách quote và escape khác Bash. Chuỗi đơn nháy giữ literal, chuỗi kép nháy cho phép nội suy biến; ký tự **backtick** (dấu nháy ngược) được sử dụng để escape trong một số ngữ cảnh.

~~~powershell
$path = '.\reports\annual summary.csv'
$message = "line one`nline two"
$empty = ''

$path
$message
$empty
~~~

Trong PowerShell, ``n` trong chuỗi double-quoted biểu diễn newline. Trong Bash, cú pháp tương tự thường là `$'line one\nline two'`.

### 17.1. Quan sát ở bên trong script PowerShell

Giả sử tạo script `Show-Args.ps1` (chỉ để chẩn đoán đối số):

~~~powershell
# Show-Args.ps1
Write-Output "argc=$($args.Count)"

for ($i = 0; $i -lt $args.Count; $i++) {
    $value = [string] $args[$i]
    $display = ConvertTo-Json -InputObject $value -Compress
    Write-Output "argv[$i] length=$($value.Length) repr=$display"
}
~~~

Chạy trong PowerShell:

~~~powershell
& ./Show-Args.ps1 'one two' '' "line 1`nline 2"
~~~

Ở đây `$args` là danh sách các đối số **chưa được bind** vào tham số khai báo. Nếu script có `param(...)`, các đối số đã bind không nhất thiết còn nằm trong `$args`. Parameter binder và validator có thể chuyển đổi kiểu hoặc từ chối giá trị rỗng dù lời gọi ban đầu có truyền chuỗi rỗng.

### 17.2. Dùng mảng và array splatting

~~~powershell
$items = @(
    'one two'
    ''
    "line A`nline B"
)

$items.Count

# Truyền từng phần tử mảng làm đối số.
& ./Show-Args.ps1 @items
~~~

`@items` là **array splatting**. Không dùng `$items -join ' '` nếu mục tiêu là bảo toàn các phần tử: nó biến nhiều đối số thành một chuỗi, không còn phân biệt `'a b'` với `'a','b'` hoặc phần tử rỗng.

Chú ý: việc truyền một mảng như **một đối số kiểu array** cho tham số cmdlet khác với việc splat nhiều positional arguments. Kiểm tra hợp đồng của script/cmdlet đang gọi.

## 18. PowerShell gọi native executable: khác biệt phiên bản

Một lời gọi native program (ví dụ Python) khác với việc gọi PowerShell function/cmdlet. Hãy đo chính dữ liệu chương trình đích nhận:

~~~powershell
$first = 'one two'
$empty = ''
$multiline = "line 1`nline 2"

& python -c 'import sys; print(repr(sys.argv[1:]))' `
    $first $empty $multiline
~~~

Đoạn trên yêu cầu `python` có trong PATH. Python in danh sách `sys.argv[1:]` để thấy có giữ được phần tử rỗng hay newline không.

**Lưu ý quan trọng:**

- **PowerShell 7.3+** có cơ chế native argument passing được cải thiện, với biến `$PSNativeCommandArgumentPassing` và các chế độ như `Standard`, `Windows`, `Legacy`.
- **Windows PowerShell 5.1** và chế độ `Legacy` có khác biệt lịch sử khi dựng command line cho native process; chuỗi rỗng hoặc dấu quote literal có thể không được chuyển theo ý định.
- `cmd.exe`, file `.bat` và một số native executable có parser riêng, nên cùng một chuỗi đầu vào có thể được xử lý khác.
- Không phải phiên bản nào cũng có biến cấu hình native argument passing; đo **bên trong native process** đáng tin cậy hơn suy từ phía caller.

~~~powershell
$PSVersionTable.PSVersion
Get-Variable PSNativeCommandArgumentPassing -ErrorAction SilentlyContinue
~~~

### 18.1. Start-Process -ArgumentList không luôn tương đương argv array

`Start-Process -ArgumentList` có thể nhận nhiều chuỗi, nhưng một số implementation **nối chúng thành một command-line string** thay vì giữ ranh giới từng phần tử một cách tuyệt đối. Do đó cần kiểm thử quoting trên đúng runtime/OS và executable đích.

Nếu ứng dụng .NET chạy trên runtime hỗ trợ, `System.Diagnostics.ProcessStartInfo.ArgumentList` cho phép thêm từng argument riêng biệt, thường phù hợp hơn với yêu cầu giữ ranh giới. Vẫn cần kiểm thử cách chương trình đích nhận đối số.

Đừng dùng `Invoke-Expression` để “sửa quoting”: nó biến dữ liệu thành code PowerShell mới và có nguy cơ injection.

## 19. Windows CMD là một ngữ cảnh khác

Trong `cmd.exe`, batch script thường nhận tham số qua `%1`, `%2` và `%*`, nhưng quote và escape không giống Bash hay PowerShell:

~~~bat
@echo off
echo First argument: [%1]
echo Second argument: [%2]
~~~

Những khác biệt cần nhớ:

- `%1` có thể mang theo ký tự quote trong cách biểu diễn của batch; modifier như `%~1` thường dùng để bỏ quote bao quanh khi thích hợp.
- Dấu `%`, `!`, `^`, `&`, `|`, `<` và `>` có vai trò cú pháp; *delayed expansion* còn thay đổi thời điểm một số phép mở rộng diễn ra.
- Ở Windows, các API tạo process thông thường nhận một command-line string; runtime của chương trình đích có thể chuyển chuỗi đó thành `argv` theo quy tắc riêng.
- File batch và native executable có thể xử lý cùng dữ liệu khác nhau. `%*` không phải bản sao hoàn toàn tương đương `"$@"` trong Bash.

Không chuyển nguyên cú pháp Bash vào CMD. Với workflow đa nền tảng, xây tham số theo interface của từng shell/API rồi kiểm tra ở bên nhận.

## 20. Giới hạn NUL và kích thước argv

Trên giao diện POSIX thông thường, các đối số là chuỗi kết thúc bằng byte **NUL** (`\0`). Vì thế một đối số **có thể chứa newline**, nhưng **không thể chứa byte NUL** nguyên vẹn. Biến Bash cũng không lưu được NUL. Trên Windows, NUL cũng đóng vai trò kết thúc trong các giao diện chuỗi thường dùng cho command line.

Kích thước argv có giới hạn: rất nhiều đối số hoặc dữ liệu quá dài có thể khiến process không khởi chạy, ví dụ thông báo `Argument list too long` trên Unix-like. Tổng `argv + environment` và các giới hạn riêng của kernel/runtime đều có thể liên quan.

| Nhu cầu | Kênh nên cân nhắc | Lý do |
| --- | --- | --- |
| Một pathname, option ngắn | argv đã quote/splat đúng | Có ranh giới rõ |
| Danh sách pathname vừa phải | Bash array hoặc `"$@"` | Mỗi tên là một phần tử |
| Rất nhiều file | Streaming, `find -exec ... {} +` hoặc filesystem API | Tránh một command line quá lớn |
| Dữ liệu nhiều dòng có cấu trúc | File hoặc stdin với parser rõ ràng | Không dùng newline tùy tiện làm ranh giới |
| Dữ liệu nhị phân chứa NUL | File, pipe, socket | Không thể chuyển nguyên vẹn qua đối số text |
| Bí mật/token | Kênh secret chuyên dụng phù hợp hệ thống | Argv có thể hiện trong log/process listing |

Không bật shell trace hoặc in mọi đối số nếu có secret. Mã thoát của chương trình và luồng stderr giúp debug mà không cần hiển thị nội dung nhạy cảm.

## 21. Quy trình chẩn đoán lỗi mất hoặc tách đối số

Khi chương trình báo thiếu tham số, dùng sai file hoặc nhận sai dữ liệu:

1. **Xác nhận shell/phiên bản:** Bash, POSIX `sh`, PowerShell 5.1, PowerShell 7.x hay CMD.
2. **Đếm đối số ở bên nhận:** `$#`, `sys.argv`, `$args.Count` hoặc API chương trình.
3. **Phân biệt empty/unset/missing:** có phần tử độ dài `0` hay không có phần tử?
4. **Kiểm tra whitespace thật:** space, tab, LF, CRLF, ký tự điều khiển.
5. **Kiểm tra quoting:** `"$value"`, `"$@"`, `"${array[@]}"` có được dùng đúng chỗ?
6. **Tìm split/glob ngoài ý muốn:** có mở rộng biến không quote hoặc phân tích output `ls` không?
7. **Kiểm tra tái phân tích:** có `eval`, ghép chuỗi `sh -c`, `Invoke-Expression` hoặc `cmd /c` không?
8. **Kiểm tra ranh giới của pipeline:** danh sách tên file có bị tách theo newline không?
9. **Xem mã thoát và stderr:** shell lỗi cú pháp, process không tạo được, hay ứng dụng từ chối dữ liệu?

Ví dụ Bash gọi Python chỉ để quan sát:

~~~bash
if ! command -v python3 >/dev/null 2>&1; then
    printf 'python3 not found in PATH\n' >&2
    exit 127
fi

python3 -c 'import sys; print(repr(sys.argv[1:]))' \
    'one two' '' $'line 1\nline 2'
~~~

Nếu `python3` có sẵn và được gọi theo cách thông thường, kết quả là danh sách có **ba chuỗi**: chuỗi chứa dấu cách, chuỗi rỗng và chuỗi chứa newline.

Để xử lý đường dẫn thật, còn cần kiểm tra nguồn/đích, symlink, quyền và chính sách thay đổi dữ liệu. **Quoting giữ ranh giới đối số nhưng không tự đảm bảo pathname an toàn.**

## 22. Bài tập thực hành

### Bài tập A — Chuyển tiếp nguyên vẹn

Viết hàm Bash `wrapper` gọi `show_args` với chính xác những gì wrapper nhận:

~~~bash
wrapper() {
    show_args "$@"
}

wrapper 'file one.txt' '' $'note A\nnote B'
~~~

**Kỳ vọng:** `argc=3`. Vì sao `show_args "$*"` sai? Vì nó nối mọi phần tử thành một chuỗi duy nhất.

### Bài tập B — Không có đối số và chuỗi rỗng

~~~bash
set --
printf '%s\n' "$#"

set -- ''
printf '%s\n' "$#"

set -- ' '
printf '%s\n' "$#"
~~~

**Đáp án:** `0`, `1`, `1`. Ở lần cuối, đối số chứa một dấu cách nên khác rỗng.

### Bài tập C — Tên file chứa dấu cách

~~~bash
input='./data/quarterly report.csv'
# Không an toàn nếu dùng: process_file $input
~~~

**Đáp án:** `process_file "$input"` nếu chương trình nhận một pathname. Cần xác minh file và chính sách xử lý trước khi tác động dữ liệu.

### Bài tập D — Giá trị rỗng có ý nghĩa

Ứng dụng cần `--note ""` để chủ động xóa một trường mô tả. Vì sao `${note:-default}` có thể sai?

**Định hướng:** `:-` thay cả unset và empty bằng default. Cần phân biệt trường hợp đã truyền đối số rỗng với chưa truyền option.

### Bài tập E — File có newline

Vì sao `for file in $(find . -type f)` không giữ đúng danh sách tên tùy ý?

**Định hướng:** command substitution bỏ newline cuối, word splitting và globbing làm mất ranh giới; dùng NUL hoặc `find -exec ... {} +`.

### Bài tập F — Mảng Bash rỗng

~~~bash
a=()
b=('')

show_args "${a[@]}"
show_args "${b[@]}"
~~~

**Đáp án:** `0` đối số và `1` đối số rỗng.

### Bài tập G — PowerShell và native process

Từ PowerShell, truyền `'a b'`, `''` và một chuỗi có newline cho Python. Quan sát `sys.argv` thực nhận. Thử so sánh PowerShell 7.3+ với Windows PowerShell 5.1.

**Định hướng:** cơ chế native argument passing và handling chuỗi rỗng/dấu quote có thể khác theo phiên bản. Kết luận từ phía process nhận, không từ biến caller.

### Bài tập H — Dữ liệu quá lớn

Một script định truyền file JSON vài megabyte như một đối số. Kể hai rủi ro và đề xuất cách thay thế.

**Định hướng:** giới hạn argv/command line, thông tin bị ghi trong process listing/log; chọn stdin hoặc file có parser và quyền truy cập phù hợp.

## 23. Checklist trước khi chạy lệnh nhận đối số

- [ ] Đã phân biệt **không truyền đối số** với **một đối số rỗng**?
- [ ] Đường dẫn và chuỗi có whitespace được quote đúng?
- [ ] Wrapper dùng `"$@"` hoặc mảng argv, không nối thành `"$*"`?
- [ ] Script kiểm tra `$#` trước khi đọc `$1`, `$2` dưới `set -u`?
- [ ] Chuỗi rỗng là giá trị hợp lệ hay phải từ chối theo nghiệp vụ?
- [ ] Danh sách file có newline được xử lý bằng NUL hoặc API filesystem?
- [ ] Không có `eval`/`sh -c`/`Invoke-Expression` biến dữ liệu thành mã lệnh?
- [ ] Đã kiểm tra khác biệt giữa PowerShell script/cmdlet và native executable?
- [ ] Đã quan sát số lượng, độ dài, nội dung đối số ở phía **bên nhận**?
- [ ] Đã xử lý mã thoát, stderr và nguy cơ lộ secret trong log?

**Kết luận:** khoảng trắng và newline **có thể nằm bên trong một đối số**; chuỗi rỗng cũng là một đối số khi được truyền có chủ đích. Vấn đề chính là các bước **shell parsing, word splitting và globbing** có thể làm thay đổi ranh giới trước lúc chương trình nhận dữ liệu. Trong Bash, `"$1"`, `"$@"` và `"${array[@]}"` giúp giữ cấu trúc; trong PowerShell, dùng chuỗi/mảng và cách truyền phù hợp với phiên bản. Hãy kiểm tra đối số từ chính phía chương trình nhận và chọn file, stdin hoặc API cấu trúc nếu cần truyền nhiều dữ liệu phức tạp.
