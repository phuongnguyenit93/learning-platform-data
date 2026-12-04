# Mở rộng tên tệp bằng ký tự đại diện

Khi gõ `ls *.log` trong một thư mục có nhiều file nhật ký, ta thường nhận được danh sách các file đuôi `.log` mà không cần nêu từng tên. Lý do là shell có thể **mở rộng tên tệp** (*pathname expansion*, thường gọi là *globbing*): nó đối chiếu một mẫu chứa ký tự đại diện với các đường dẫn trong filesystem rồi thay mẫu bằng những pathname phù hợp **trước khi khởi chạy lệnh**.

Đây là kỹ năng quan trọng trong chương **Mở rộng biểu thức** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu globbing giúp bạn thao tác với đường dẫn có hệ thống, viết script Bash an toàn, dự đoán các đối số một chương trình nhận được, và tránh nhầm glob của shell với regex, pipeline, quoting hoặc wildcard trong PowerShell.

**Mục tiêu học tập:**

- Hiểu thời điểm Bash mở rộng `*`, `?` và biểu thức ngoặc vuông `[...]`.
- Phân biệt mẫu glob với chuỗi tên tệp literal, dấu nháy, biến shell và mẫu do ứng dụng tự xử lý.
- Dự đoán hành vi khi **không có file khớp**, khi gặp **file ẩn**, thư mục con và đường dẫn chứa khoảng trắng.
- Dùng `nullglob`, `failglob`, `globstar` có kiểm soát trong Bash, đồng thời biết giới hạn di động.
- Xem trước tập đường dẫn và xử lý từng file an toàn trước khi chuyển sang thao tác có khả năng sửa/xóa dữ liệu.
- Phân biệt Bash, POSIX `sh`, zsh, PowerShell và các công cụ như `find`, `grep`.

## 1. Globbing thay đổi lệnh trước khi chương trình chạy

Giả sử thư mục `practice` chứa:

~~~text
practice/
├── app.log
├── server.log
├── notes.txt
├── report1.csv
├── report2.csv
├── report[final].csv
├── .hidden.log
└── archive/
    └── old.log
~~~

Khi thực thi trong Bash với tùy chọn glob mặc định:

~~~bash
printf '<%s>\n' ./practice/*.log
~~~

Bash đối chiếu `./practice/*.log` với các tên ở **một cấp** bên trong `practice` rồi truyền các pathname tìm được cho `printf`. Kết quả minh họa:

~~~text
<./practice/app.log>
<./practice/server.log>
~~~

`printf` không tự tìm file `.log`; Bash đã mở rộng mẫu thành hai đối số. Thứ tự kết quả chịu ảnh hưởng của quy tắc sắp xếp/collation và cấu hình shell, không nên dùng làm hợp đồng nếu workflow yêu cầu thứ tự ổn định.

Mô hình:

~~~text
Người dùng: printf '<%s>\n' ./practice/*.log
                               |
                     Bash pathname expansion
                               |
             ./practice/app.log  ./practice/server.log
                               |
              printf nhận 2 đối số pathname
~~~

Nếu chương trình là `cp`, `mv` hoặc `rm`, chính các pathname **sau khi được mở rộng** mới là đối tượng bị tác động. Do đó cần xem trước danh sách kết quả trước khi thêm thao tác thay đổi dữ liệu.

## 2. Ký tự đại diện cơ bản

Các ký tự sau được Bash và nhiều POSIX shell hỗ trợ trong mẫu pathname:

| Mẫu | Nghĩa khi glob | Ví dụ | Điều cần nhớ |
| --- | --- | --- | --- |
| `*` | Khớp không hoặc nhiều ký tự trong **một thành phần đường dẫn** | `*.log` | Mặc định không đi qua dấu `/` |
| `?` | Khớp đúng một ký tự | `file?.txt` | `file10.txt` không khớp mẫu này |
| `[abc]` | Khớp một ký tự thuộc tập | `report[12].csv` | Khớp `report1.csv` hoặc `report2.csv` |
| `[a-z]` | Khớp một ký tự thuộc khoảng | `[a-z]*.txt` | Cách hiểu khoảng có thể phụ thuộc locale |
| `[!abc]` | Khớp một ký tự **không** thuộc tập | `file[!0].txt` | Dấu `!` là cách phủ định chuẩn trong bracket expression |
| `[[:digit:]]` | Khớp một ký tự thuộc lớp chữ số | `item[[:digit:]].txt` | POSIX character class, có ngữ cảnh locale |

Các mẫu trên xét **tên đường dẫn**. Chúng không phải regex; chẳng hạn `*.log` là glob phổ biến, nhưng trong regex, `*` là toán tử lặp áp dụng cho biểu thức đứng trước nó.

### 2.1. Mẫu `*`

~~~bash
# Những tên tại cấp đầu của practice kết thúc bằng .log.
printf '%s\n' ./practice/*.log

# Những tên bắt đầu bằng report và kết thúc bằng .csv.
printf '%s\n' ./practice/report*.csv
~~~

Trong trường hợp thứ hai, `report1.csv`, `report2.csv` và `report[final].csv` đều có thể khớp, vì dấu ngoặc vuông **trong tên thực** vẫn là ký tự mà `*` có thể khớp. Ngữ nghĩa đặc biệt của dấu `[` chỉ phát sinh khi nó thuộc **mẫu glob**, không phải khi nó nằm trong tên file được so khớp.

### 2.2. Mẫu `?`

~~~bash
printf '%s\n' ./practice/report?.csv
~~~

Mẫu này khớp `report1.csv` và `report2.csv`, nhưng không khớp `report10.csv` hay `report[final].csv`: phần `?` chỉ đại diện **một ký tự**.

Trong môi trường Unicode, các chi tiết về “một ký tự” có thể liên quan locale, encoding và triển khai shell. Không dùng dấu `?` như công cụ đếm byte của tên file.

### 2.3. Biểu thức `[...]`

~~~bash
printf '%s\n' ./practice/report[12].csv
printf '%s\n' ./practice/report[[:digit:]].csv
~~~

Mẫu đầu chỉ chọn tên có ký tự `1` hoặc `2` tại vị trí tương ứng. Mẫu sau thể hiện lớp ký tự số theo quy tắc bracket expression.

Không nhầm:

- `[12]` là một **vị trí** nhận `1` hoặc `2`.
- `[12]*` là một ký tự `1`/`2`, theo sau bởi bất kỳ chuỗi phù hợp.
- `{1,2}` trong Bash lại liên quan **brace expansion**, không phải bracket glob.

Khi xây pattern phụ thuộc locale, cân nhắc dùng lớp `[[:digit:]]` hoặc cấu hình locale rõ ràng thay vì giả định mọi khoảng như `[a-z]` luôn gồm đúng một tập code point cố định.

## 3. Dấu `/` chia đường dẫn thành các thành phần

Thông thường, `*` và `?` của pathname expansion **không khớp dấu gạch chéo `/`**.

Ví dụ:

~~~bash
# Chỉ chọn các entry .log trực tiếp trong thư mục practice.
printf '%s\n' ./practice/*.log

# Chọn các entry .log trong đúng một thư mục con.
printf '%s\n' ./practice/*/*.log
~~~

Với cây thư mục mẫu, lệnh thứ hai có thể chọn `./practice/archive/old.log`; lệnh thứ nhất thì không. Không nên tưởng rằng `*.log` tự tìm mọi file ở bất kỳ độ sâu nào.

Mẫu `./practice/*/*.log` cũng chỉ bao phủ **một tầng** thư mục con giữa `practice` và tên file. Nếu muốn duyệt đệ quy, dùng `find` hoặc tùy chọn `globstar` của Bash theo chính sách rõ ràng.

Dấu phân cách trên Windows thường là backslash trong đường dẫn filesystem, nhưng **quy tắc đối số và wildcard của PowerShell không giống Bash**; không chuyển nguyên ngữ nghĩa mẫu Unix sang Windows CMD hoặc PowerShell.

## 4. Tạo môi trường luyện tập có kiểm soát

Để quan sát kết quả mà không đụng đến file công việc, có thể tạo một thư mục thử nghiệm riêng. Ví dụ này dùng Bash trên Linux/macOS/WSL và các công cụ thông thường; **không chạy ở thư mục chứa dữ liệu quan trọng**.

~~~bash
# Tạo một thư mục thử nghiệm mới với tên được hệ thống sinh.
lab=$(mktemp -d) || exit 1
printf 'Lab directory: %s\n' "$lab"

mkdir -p "$lab/archive"

touch "$lab/app.log" "$lab/server.log" "$lab/notes.txt"
touch "$lab/report1.csv" "$lab/report2.csv"
touch "$lab/report[final].csv" "$lab/.hidden.log"
touch "$lab/archive/old.log"
~~~

Dùng biến `"$lab"` làm tiền tố đường dẫn để tránh nhầm working directory. Các ví dụ tiếp theo có thể thay `./practice` bằng `"$lab"`:

~~~bash
printf '<%s>\n' "$lab"/*.log
printf '<%s>\n' "$lab"/report?.csv
printf '<%s>\n' "$lab"/*/*.log
~~~

Lưu ý `"$lab"/*.log` là cách viết có chủ đích: **biến thư mục được quote**, còn phần `*.log` ở ngoài quote nên Bash mới thực hiện glob cho thành phần tên tệp. Nếu viết `"$lab/*.log"`, toàn bộ dấu sao bị quote, không còn pathname expansion.

Không yêu cầu tự động xóa thư mục khi kết thúc: trước khi dọn file thử nghiệm, hãy xem lại chính xác đường dẫn `"$lab"` và nội dung bên trong.

## 5. Quoting quyết định mẫu có được mở rộng không

Hãy so sánh:

~~~bash
printf '%s\n' ./practice/*.log
printf '%s\n' './practice/*.log'
printf '%s\n' "./practice/*.log"
printf '%s\n' ./practice/\*.log
~~~

- Dòng 1: `*` không quote, Bash có thể mở rộng thành pathname.
- Dòng 2, 3: toàn bộ biểu thức được quote, chương trình nhận chính chuỗi `./practice/*.log`.
- Dòng 4: dấu sao được escape bằng backslash, không còn tác dụng glob.

Điều này cũng áp dụng cho các dấu `?` và `[ ... ]` nếu cần giữ như tên literal.

### 5.1. Tên file có ký tự `[` và `]` thật

Giả sử file thực sự tên `report[final].csv`:

~~~bash
# Cả tên được quote để giữ dấu ngoặc vuông literal.
printf '%s\n' './practice/report[final].csv'

# Hoặc quote biến chứa toàn bộ tên:
filename='./practice/report[final].csv'
printf '%s\n' "$filename"
~~~

Nếu bỏ quote và gõ `./practice/report[final].csv`, dấu `[final]` có thể được diễn giải thành **tập một ký tự** (`f`, `i`, `n`, `a`, `l`); điều này không có nghĩa shell sẽ tìm chính file có ngoặc vuông trong tên.

### 5.2. Biến chứa pattern: quote khác unquote

~~~bash
pattern='./practice/*.log'

# In một chuỗi literal.
printf '<%s>\n' "$pattern"

# Bash có thể word-split rồi pathname-expand giá trị biến.
printf '<%s>\n' $pattern
~~~

Dòng thứ hai **có thể** mở rộng glob, nhưng có nguy cơ tách tên nếu giá trị biến chứa khoảng trắng. Trong script xử lý file, cách tốt hơn là quote phần **đường dẫn thư mục** và viết pattern glob riêng trong cú pháp:

~~~bash
directory='./practice'
printf '<%s>\n' "$directory"/*.log
~~~

Tách cấu trúc đường dẫn và phần glob theo cách này giúp một thư mục có khoảng trắng hoặc ký tự `*` trong **tên thật** không bị hiểu là pattern mới.

## 6. Bash pathname expansion nằm ở đâu trong quá trình mở rộng?

Với những Bash word thông thường, có thể hình dung thứ tự tổng quát:

~~~text
Phân tích lệnh và nhận diện phần quote
      |
Brace expansion (nếu có)
      |
Tilde, parameter/variable, arithmetic, command substitution
      |
Word splitting (trong các trường hợp áp dụng)
      |
Filename/pathname expansion (globbing)
      |
Quote removal
      |
Đối số cuối cùng chuyển cho command
~~~

Đây là mô hình học tập, không thay cho toàn bộ quy tắc chuyên biệt của Bash. Các ngữ cảnh như phép gán biến, `[[ ... ]]`, `case`, array và các phép mở rộng đặc biệt có hành vi khác.

Ví dụ:

~~~bash
file_pattern='*.log'
printf '%s\n' $file_pattern
~~~

Nếu dùng giá trị biến **không quote**, Bash có thể thực hiện word splitting rồi globbing. Với:

~~~bash
printf '%s\n' "$file_pattern"
~~~

Bash truyền đúng chuỗi `*.log`, không mở rộng tên file. Vì thế, câu “biến đã có dấu sao thì Bash sẽ tự glob” là **sai nếu biến được quote đúng cách**.

### 6.1. Brace expansion không phải glob

~~~bash
printf '%s\n' file{1,2}.txt
~~~

Trong Bash, `{1,2}` tạo hai từ `file1.txt` và `file2.txt` **ngay cả khi những file đó không tồn tại**. Đây là *brace expansion*; nó khác `file[12].txt`, chỉ trở thành danh sách pathname khi có mục tương ứng phù hợp.

Brace expansion không được POSIX `sh` bảo đảm; dùng cú pháp này chỉ khi shell đích hỗ trợ. Cũng không nhầm `$(...)` (command substitution) với glob: dấu sao hoặc ngoặc vuông trong câu lệnh không chỉ có một ý nghĩa duy nhất.

## 7. Nếu không có file nào khớp: ba hành vi phổ biến của Bash

Đây là một trong những nguồn lỗi automation thường gặp nhất.

Giả sử không có file `.missing` nào trong `practice`:

~~~bash
printf '<%s>\n' ./practice/*.missing
~~~

**Bash theo cấu hình mặc định thường giữ nguyên mẫu chưa khớp** và in:

~~~text
<./practice/*.missing>
~~~

Điều đó khác với “danh sách rỗng”. Một script dùng `rm *.missing` cũng có thể chuyển chính chuỗi `*.missing` vào chương trình khi không có match; nếu tồn tại một file **thật** có dấu sao trong tên, cần đặc biệt thận trọng.

Bash cung cấp hai tùy chọn thay đổi hành vi khi glob không khớp:

| Tùy chọn Bash | Nếu mẫu không khớp | Trường hợp dùng |
| --- | --- | --- |
| Mặc định (không `nullglob`, không `failglob`) | Giữ lại chính mẫu | Tương thích với hành vi phổ biến |
| `shopt -s nullglob` | Loại bỏ từ chứa pattern không khớp | Tạo mảng danh sách file, đếm số match |
| `shopt -s failglob` | Báo lỗi mở rộng; command không được thực thi bình thường | Muốn phát hiện ngay mẫu không khớp |

Không bật đồng thời nhiều tùy chọn chỉ vì muốn “an toàn hơn”: chúng thay đổi cách câu lệnh hoạt động và có thể ảnh hưởng script khác nếu được bật trong shell đang làm việc.

### 7.1. Dùng nullglob trong một subshell riêng

~~~bash
(
    shopt -s nullglob

    matches=(./practice/*.missing)
    printf 'Matching paths: %s\n' "${#matches[@]}"

    for item in "${matches[@]}"; do
        printf '<%s>\n' "$item"
    done
)
~~~

`( ... )` chạy trong môi trường subshell nên thay đổi `nullglob` không tồn tại sau khi khối kết thúc. Với giả định không có file khớp, mảng có độ dài `0`. Đây là cách hữu ích để tránh biến một mẫu không khớp thành “tên file” trong script.

**Không dựa vào `ls` để đếm khi dùng nullglob:**

~~~bash
# Không nên dùng kết quả này để suy số match:
# shopt -s nullglob
# ls ./practice/*.missing
~~~

Khi pattern biến mất, `ls` không nhận đối số pathname và có thể **liệt kê cả thư mục hiện tại**. Hãy thu vào mảng và kiểm tra số lượng trước khi thao tác.

### 7.2. failglob để phát hiện lỗi sớm

~~~bash
(
    shopt -s failglob
    printf '<%s>\n' ./practice/*.missing
)
~~~

Nếu không có file phù hợp, Bash có thể báo lỗi dạng `no match` và không chạy `printf`. Vì lỗi xảy ra trong **bước mở rộng**, cách xử lý nó có thể khác mã thoát của một chương trình đã được khởi chạy. Dùng subshell riêng khi thử nghiệm để không ảnh hưởng session hiện tại.

### 7.3. POSIX sh và zsh khác nhau

`nullglob`/`failglob` qua `shopt` là **tùy chọn riêng của Bash**, không có trong POSIX `sh`. POSIX pathname expansion nói chung giữ nguyên pattern khi không có match theo quy tắc tương ứng. zsh mặc định trong nhiều cấu hình báo lỗi với glob không khớp (`NOMATCH`); zsh cũng cung cấp cơ chế điều chỉnh riêng.

Khi cần viết script có tính di động, hãy xác định **shell thực thi script**, không suy từ shell hiển thị trong tab terminal.

## 8. File ẩn và dấu chấm đầu tên

Theo mặc định của Bash, các mẫu như `*` và `*.log` thường **không khớp** tên bắt đầu bằng dấu chấm, ví dụ `.hidden.log`. Mẫu phải nêu dấu chấm đầu rõ ràng, hoặc phải bật tùy chọn phù hợp.

~~~bash
# Mặc định: không khớp .hidden.log.
printf '%s\n' ./practice/*.log

# Pattern bắt đầu bằng dấu chấm: có thể khớp .hidden.log.
printf '%s\n' ./practice/.*.log
~~~

Với Bash:

~~~bash
(
    shopt -s dotglob nullglob

    files=(./practice/*.log)
    printf 'Including dotfiles: %s\n' "${#files[@]}"

    for file in "${files[@]}"; do
        printf '%s\n' "$file"
    done
)
~~~

`dotglob` cho phép wildcard khớp các tên bắt đầu bằng dấu chấm trong các tình huống được thiết kế cho nó. Chạy trong subshell để tự phục hồi trạng thái shell khi thoát khối.

**Đừng dùng `.*` một cách thiếu kiểm soát cho thao tác đệ quy hoặc xóa:** các entry đặc biệt `.` và `..` có thể ảnh hưởng kết quả theo phiên bản/cấu hình shell và công cụ; Bash mới có tùy chọn `globskipdots` với quy tắc riêng. Hãy xem trước danh sách và ràng buộc phạm vi thực tế.

Ngoài `dotglob`, biến `GLOBIGNORE` và tùy chọn shell khác có thể tác động tập kết quả. Khi debug khác biệt giữa máy, kiểm tra trạng thái shell thay vì giả định mỗi Bash giống nhau.

## 9. Tìm tên ở nhiều tầng: globstar và find

Mẫu `*.log` không tự đệ quy. Bash có tính năng mở rộng `globstar`:

~~~bash
(
    shopt -s globstar nullglob

    # ** ở vị trí thành phần đường dẫn: có thể khớp 0 hoặc nhiều thư mục.
    logs=(./practice/**/*.log)

    printf 'Matched .log files: %s\n' "${#logs[@]}"
    for file in "${logs[@]}"; do
        printf '%s\n' "$file"
    done
)
~~~

Nếu cây thư mục như ví dụ và tùy chọn phù hợp, danh sách có thể chứa file `.log` ở cấp trực tiếp cùng file trong `archive`. `globstar` là mở rộng của **Bash**, không phải glob POSIX `sh` chuẩn. Phải bật bằng `shopt -s globstar` trước khi mở rộng.

Đối với file ẩn, muốn globstar bao gồm cả thư mục/file có dấu chấm đầu thì phải xét thêm `dotglob` và quy tắc phiên bản shell. Không mặc định globstar có hành vi đi theo symlink thư mục giống `find -L`; chúng là công cụ khác với chính sách duyệt khác.

### 9.1. Khi nào dùng find?

`find` phù hợp khi cần:

- Duyệt đệ quy với điều kiện **loại file**, độ sâu, thời gian sửa, dung lượng hoặc quyền.
- Xử lý số lượng pathname lớn mà không đưa toàn bộ chúng vào một command line.
- Truyền tên file an toàn cho một chương trình khác bằng `-exec ... {} +`.
- Kiểm soát chính sách theo symlink theo tùy chọn của `find`.

Ví dụ chỉ đọc:

~~~bash
find ./practice -type f -name '*.log' -print
~~~

Ở đây **Bash không mở rộng** `'*.log'` vì mẫu đã quote. Sau khi chạy, **find tự đối chiếu** pattern `*.log` với tên mục ở các thư mục nó duyệt. Đó không phải pathname expansion do Bash thực hiện.

Với tên file chứa newline, output `-print` không phải định dạng phân tách bản ghi an toàn cho lập trình. Các triển khai hỗ trợ `-print0` cho phép tách theo byte NUL; Bash có `read -r -d ''` để đọc các tên file theo cách này.

~~~bash
# Ví dụ đọc, không thay đổi file:
while IFS= read -r -d '' file; do
    printf 'Found: %s\n' "$file"
done < <(find ./practice -type f -name '*.log' -print0)
~~~

Cú pháp process substitution `<(...)` và `read -d ''` trong ví dụ là **Bash-specific**. Với chương trình không cần shell đọc từng file, `find ... -exec command ... {} +` có thể là lựa chọn tốt hơn.

## 10. Mở rộng tên tệp không đồng nghĩa chỉ chọn file thường

Globbing so khớp **tên mục trong directory**. Một pattern có thể khớp:

- File thường.
- Thư mục có tên thỏa mẫu.
- Symbolic link.
- Những loại filesystem entry khác, tùy hệ điều hành.

Ví dụ `./practice/*` không chỉ chọn file; nó có thể bao gồm thư mục `archive`. Nếu script cần **chỉ file thường**, phải kiểm tra:

~~~bash
for entry in ./practice/*; do
    # Bỏ qua mẫu chưa khớp hoặc entry không phải file thường.
    [[ -f "$entry" ]] || continue
    printf 'Regular file: %s\n' "$entry"
done
~~~

Phép `-f` thường **theo symbolic link** ở đích, nên một symlink trỏ đến file thường cũng có thể vượt qua kiểm tra. Nếu chính sách không cho phép symlink, kiểm tra `-L` riêng và cân nhắc đường dẫn thực/đối tượng thực theo mức độ rủi ro.

Không phải mọi glob khớp với tên file đều có thể **thực thi**, **đọc** hoặc **sửa**; quyền truy cập, mount point và trạng thái của file có thể khác. Xem trước tên file không tự xác minh quyền và sự ổn định của đối tượng.

## 11. Mảng Bash giúp giữ nguyên ranh giới từng pathname

Khi cần xử lý nhiều file, một mảng Bash thường dễ kiểm soát hơn việc ghép kết quả vào một biến chuỗi.

~~~bash
(
    shopt -s nullglob

    directory='./practice'
    files=("$directory"/*.log)

    printf 'Number of files: %s\n' "${#files[@]}"

    for file in "${files[@]}"; do
        printf 'File: <%s>\n' "$file"
    done
)
~~~

Điểm quan trọng:

1. `"$directory"` được quote, nên đường dẫn thư mục có khoảng trắng không bị tách.
2. Phần `/*.log` nằm ngoài quote, nên glob áp dụng cho **các file dưới đúng directory**.
3. `files=( ... )` lưu từng pathname như một phần tử mảng, không phân tách theo newline.
4. `"${files[@]}"` truyền từng phần tử mảng như **một đối số riêng**.
5. `nullglob` đảm bảo mảng rỗng khi không có match, thay vì chứa nguyên pattern.
6. `( ... )` cô lập thay đổi tùy chọn shell trong một subshell.

**Sai lầm phổ biến:**

~~~bash
# Không an toàn với tên file có dấu cách/newline:
# files=$(ls ./practice/*.log)
# for file in $files; do ...; done
~~~

Không phân tích output của `ls` để lấy danh sách pathname. Với số lượng cực lớn, mảng cũng có chi phí bộ nhớ; cân nhắc `find` và luồng phân tách NUL khi cần streaming.

## 12. Bash extglob và nocaseglob: tính năng thêm, không phải mặc định di động

Bash còn có các tùy chọn mở rộng:

### 12.1. nocaseglob

~~~bash
(
    shopt -s nocaseglob nullglob

    # Có thể khớp app.LOG bên cạnh app.log.
    files=(./practice/*.log)
    printf 'Matches ignoring case: %s\n' "${#files[@]}"
)
~~~

`nocaseglob` làm pathname expansion không phân biệt hoa/thường trong các trường hợp Bash hỗ trợ. Không áp dụng mặc định cho mọi shell hoặc mọi thao tác so khớp, và không có nghĩa bản thân filesystem đã đổi tính phân biệt hoa/thường.

### 12.2. extglob

Bash `extglob` cung cấp các pattern mở rộng như:

| Mẫu | Ý nghĩa |
| --- | --- |
| `@(a|b)` | Khớp đúng một trong các lựa chọn |
| `?(pattern)` | Khớp 0 hoặc 1 lần nhóm pattern |
| `*(pattern)` | Khớp 0 hoặc nhiều lần nhóm pattern |
| `+(pattern)` | Khớp 1 hoặc nhiều lần nhóm pattern |
| `!(pattern)` | Khớp phần không tương ứng với pattern theo quy tắc extglob |

Ví dụ minh họa cần chạy trong **Bash** có `extglob` được bật trước khi shell phân tích phần cú pháp extglob:

~~~bash
# Chạy trong Bash, có thể bật cho script trước khi định nghĩa
# hàm hoặc câu lệnh chứa extglob.
shopt -s extglob

# Khớp một trong hai đuôi .log hoặc .txt ở cấp này.
printf '%s\n' ./practice/*.@(log|txt)
~~~

Khi không chắc shell/phiên bản hỗ trợ `extglob` hoặc đã bật trước lúc **parse** script, nên dùng hai mẫu thông thường riêng biệt hoặc `find`. Lưu ý trong một số ngữ cảnh, bật `extglob` ngay trong cùng block đã được shell parse sẵn sẽ không đủ; thực hành an toàn là bật ở cấp script trước khi chứa biểu thức extglob trong hàm.

Đối với bài toán cơ bản, `*`, `?` và `[...]` đủ cho phần lớn các thao tác.

## 13. Mẫu glob không phải regex

Dù cùng xuất hiện ký tự `*` hoặc ngoặc vuông, glob và regular expression có ngữ nghĩa khác:

| Ý định | Bash glob | Regex mở rộng (ví dụ grep -E) |
| --- | --- | --- |
| Tên có đuôi `.log` | `*.log` | `.*\.log$` |
| Một ký tự bất kỳ | `?` | `.` |
| Một dãy ký tự bất kỳ | `*` | `.*` |
| Một chữ số | `[[:digit:]]` | `[[:digit:]]` (trong vị trí bracket class của regex) |

Trong regex, `*` lặp lại biểu thức đứng ngay trước; còn trong glob, `*` tự nó đại diện chuỗi ký tự bất kỳ. Dấu `.` trong regex thường có nghĩa “một ký tự bất kỳ”, còn trong glob nó là dấu chấm literal.

Ví dụ:

~~~bash
# Bash mở rộng các pathname thật trong working directory.
printf '%s\n' *.log

# grep nhận pattern regex và tìm trong nội dung file.
grep -E '.*\.log$' index.txt

# find nhận glob-like pattern cho basename của từng entry.
find ./practice -type f -name '*.log' -print
~~~

Quote `'*.log'` trong `find` là cần thiết để **Bash không mở rộng trước**; nhưng bản thân `find` vẫn hiểu đó là một pattern. Tương tự, quote regex cho `grep` không làm regex trở thành chuỗi literal; dùng `grep -F` khi muốn tìm một chuỗi cố định.

## 14. Những ngữ cảnh Bash có ý nghĩa pattern riêng

Không phải cứ thấy dấu `*` là pathname expansion.

### 14.1. Pattern trong case

~~~bash
filename='server.log'

case "$filename" in
    *.log) printf 'This is a log filename\n' ;;
    *)     printf 'Other filename\n' ;;
esac
~~~

`*.log` trong `case` là **pattern để so sánh chuỗi**, không được mở rộng thành danh sách file ở working directory.

### 14.2. Vế phải của [[ == ]]

~~~bash
filename='server.log'
pattern='*.log'

if [[ $filename == $pattern ]]; then
    printf 'Pattern matches\n'
fi

if [[ $filename == "$pattern" ]]; then
    printf 'Exact string matches\n'
fi
~~~

Trong Bash, vế phải không quote ở biểu thức đầu được dùng làm **pattern matching**. Vế phải được quote ở biểu thức sau chuyển thành **so sánh literal** với chuỗi `*.log`. Vì vậy lời khuyên “quote mọi wildcard” cần hiểu theo **ngữ cảnh cú pháp**.

### 14.3. Mẫu dùng trong điều kiện không phải tập file

`[[ ... ]]` và `case` so khớp chuỗi, không chứng minh file đó tồn tại. Trước khi mở, ghi, xóa hoặc di chuyển file, cần xác minh riêng loại và phạm vi pathname.

## 15. PowerShell: wildcard của tham số khác pathname expansion Bash

PowerShell có wildcard matching, nhưng cách xử lý thường nằm trong **cmdlet/provider**, không theo cùng cơ chế mọi token đường dẫn `*.log` đều được mở rộng bởi Bash trước khi chương trình chạy.

Ví dụ PowerShell với FileSystem provider:

~~~powershell
# Cmdlet hỗ trợ -Path có thể giải thích ký tự * là wildcard.
Get-ChildItem -Path '.\practice\*.log'

# -Filter có thể lọc tên do provider xử lý.
Get-ChildItem -LiteralPath '.\practice' -File -Filter '*.log'
~~~

Ngay cả khi `'.\practice\*.log'` được **single quote**, tham số `-Path` của cmdlet vẫn có thể áp dụng wildcard. Quote ở PowerShell chỉ khiến chuỗi không nội suy biến; nó không buộc `-Path` hiểu tên theo nghĩa literal.

Nếu file thực sự tên `report[final].csv`:

~~~powershell
# Dùng -LiteralPath để tên có [ ] không trở thành pattern.
Get-Item -LiteralPath '.\practice\report[final].csv'
~~~

`-LiteralPath` không phải là cơ chế glob; nó yêu cầu coi đầu vào là đường dẫn literal khi cmdlet có tham số này. Không phải mọi cmdlet đều có cùng tham số; cần kiểm tra cú pháp cụ thể.

### 15.1. Lọc đối tượng sau khi liệt kê

~~~powershell
Get-ChildItem -LiteralPath '.\practice' -File |
    Where-Object { $_.Extension -eq '.log' } |
    Select-Object FullName, Length
~~~

Pipeline PowerShell có thể truyền **đối tượng** giữa các cmdlet, không chỉ chuỗi pathname giống Bash. Các tham số `-File` và cách lọc phụ thuộc provider, phiên bản và hệ điều hành.

Khi cần đệ quy, có thể dùng `Get-ChildItem -LiteralPath $dir -File -Recurse`; chính sách theo symlink/junction và quyền truy cập cần được xem xét riêng, không suy ra rằng nó hoàn toàn giống `globstar` hoặc `find`.

### 15.2. Xem trước thay đổi trong PowerShell

Với cmdlet hỗ trợ `-WhatIf`:

~~~powershell
# Chỉ mô phỏng xóa, không xóa dữ liệu.
Get-ChildItem -LiteralPath '.\practice' -File -Filter '*.log' |
    Remove-Item -WhatIf
~~~

`-WhatIf` hỗ trợ xem tác động dự kiến nhưng **không khóa** tập đối tượng; file có thể thay đổi giữa thời điểm preview và thực thi. Với dữ liệu quan trọng, cần xác minh thêm đường dẫn thực, quyền và chính sách ghi đè/xóa.

## 16. Globbing trên zsh, POSIX sh và Windows CMD

Các shell có cú pháp gần giống nhau nhưng không đồng nhất hành vi:

| Môi trường | Điều đáng lưu ý |
| --- | --- |
| POSIX `sh` | Hỗ trợ glob cơ bản `*`, `?`, bracket expression; không có `shopt`, mảng Bash hay `globstar` chuẩn |
| Bash | Mặc định thường giữ pattern không khớp; có `nullglob`, `failglob`, `dotglob`, `globstar` |
| zsh | Nhiều cấu hình báo lỗi nếu glob không khớp; hỗ trợ pattern mở rộng riêng |
| PowerShell | Wildcard thường do cmdlet/provider xử lý; `-Path` và `-LiteralPath` mang ý nghĩa khác |
| Windows CMD | Quy tắc wildcard và mở rộng tên file khác Bash; nhiều chương trình tự xử lý wildcard nhận vào |

Đừng chép một ví dụ Bash có `shopt -s nullglob` vào script POSIX `sh` rồi kỳ vọng chạy được. Tương tự, một PowerShell string `'*.log'` không tương đương với việc Bash quote cùng chuỗi ở mọi ngữ cảnh.

Nếu viết workflow đa nền tảng, hãy xác định rõ **ngôn ngữ shell và hệ điều hành** được hỗ trợ, hoặc chuyển thao tác duyệt file sang API thư viện như `pathlib`, `glob` của Python hoặc API filesystem phù hợp. Khi đó vẫn cần xác minh đường dẫn và quyền trước khi thay đổi dữ liệu.

## 17. Xem trước an toàn trước khi copy/move/delete

Globbing rất tiện nhưng cũng có thể khiến một lệnh tác động đến **nhiều file hơn dự kiến**. Quy trình nên có:

1. **Xác nhận working directory:** `pwd -P` hoặc `Get-Location`. Nếu dùng đường dẫn tương đối, biết nó gắn với thư mục nào.
2. **Khóa phạm vi:** dùng thư mục gốc được chỉ định rõ; tránh vô tình mở rộng pattern ở thư mục quá rộng.
3. **Xem tập pathname:** in kết quả ra màn hình hoặc log đã kiểm soát; kiểm tra số lượng và loại đối tượng.
4. **Kiểm tra tên đặc biệt:** dấu cách, newline, wildcard literal, file ẩn, symlink và tên bắt đầu bằng `-`.
5. **Kiểm tra nguồn và đích:** nếu copy/move, cần xác minh cả thư mục cha đích, chính sách ghi đè và quyền.
6. **Thực thi có kiểm soát:** sử dụng lệnh mô phỏng hoặc yêu cầu xác nhận khi công cụ hỗ trợ.
7. **Kiểm tra kết quả:** mã thoát, số lượng file còn lại, tính toàn vẹn của dữ liệu nếu cần.

Ví dụ **chỉ preview** bằng Bash:

~~~bash
(
    shopt -s nullglob

    directory='./practice'
    files=("$directory"/*.log)

    printf 'Would examine %s entries:\n' "${#files[@]}"

    for file in "${files[@]}"; do
        [[ -f "$file" ]] || continue
        printf '  %s\n' "$file"
    done

    printf 'Preview complete; no data changed\n'
)
~~~

Không nên biến mẫu preview thành lệnh `rm -rf` tự động mà không có xác nhận phạm vi và cơ chế phù hợp. Với một cây thư mục có symlink hoặc thay đổi đồng thời, kết quả kiểm tra ở thời điểm preview không bảo đảm đối tượng vẫn giống lúc thực thi (**TOCTOU**).

### 17.1. Tránh tên tệp bắt đầu bằng dấu trừ

Tên như `-draft.log` có thể bị một số chương trình hiểu là option nếu truyền trực tiếp. Khi pattern có prefix thư mục như `./practice/*.log`, đối số được mở rộng thường bắt đầu bằng `./practice/`, giúp tránh trường hợp này; nhiều CLI còn hỗ trợ `--` để ngăn đọc option.

~~~bash
# Ví dụ in literal, không xóa:
printf '%s\n' './practice/-draft.log'

# Một số công cụ hỗ trợ phân cách option bằng --.
ls -ld -- './practice/-draft.log'
~~~

Không mặc định mọi chương trình đều hỗ trợ `--`. Trong script, luôn quote pathname của từng phần tử mảng khi chuyển cho lệnh.

### 17.2. Globbing lớn và giới hạn đối số

Nếu glob khớp hàng trăm nghìn file, shell có thể tạo danh sách đối số quá lớn cho một chương trình ngoài, dẫn đến lỗi khởi chạy như `Argument list too long` tùy hệ điều hành và môi trường. Khi đó, sử dụng `find ... -exec ... {} +` hoặc cơ chế duyệt streaming/NUL thay vì truyền tất cả tên file trong một lần.

Lưu ý: chuyển dữ liệu qua pipeline chưa tự bảo toàn filename nếu bạn dùng **dòng newline** làm ranh giới. Tên file Unix-like có thể chứa newline; chọn NUL hoặc API nhận danh sách pathname để tránh sai lệch.

## 18. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `*.log` được in nguyên dạng | Không có match và Bash giữ pattern mặc định, hoặc mẫu đã quote | Kiểm tra file thật và trạng thái glob/quote |
| `ls` liệt kê cả thư mục thay vì file định chọn | Dùng `nullglob` khiến mẫu không khớp biến mất, `ls` không nhận pathname | Thu vào mảng và kiểm tra số phần tử |
| File `.hidden.log` không xuất hiện | Dấu chấm đầu tên không được khớp mặc định | Dùng pattern có dấu chấm hoặc `dotglob` có kiểm soát |
| File ở thư mục con không xuất hiện | `*` không khớp `/` | Dùng mẫu theo tầng, `globstar` hoặc `find` |
| Mẫu `file?.txt` không khớp `file10.txt` | `?` chỉ đại diện một ký tự | Dùng pattern đúng số lượng ký tự |
| Tên `report[final].csv` bị hiểu sai | `[...]` trở thành bracket pattern | Quote tên literal hoặc dùng `-LiteralPath` trong PowerShell |
| Tên có dấu cách bị tách thành nhiều đối số | Dùng biến không quote hoặc parse output `ls` | Dùng `"$directory"/*.log` và mảng quoted |
| Mã thao tác file sai môi trường | CWD, host, shell, container hoặc quyền khác | Kiểm tra `pwd`, user, shell, nơi thực thi |
| `find -name *.log` chạy khác kỳ vọng | Shell glob trước khi `find` nhận pattern | Viết `find ... -name '*.log'` |
| Script Bash đúng nhưng zsh/`sh` lỗi | Option shell và zero-match khác nhau | Chốt shell đích, không dùng tính năng riêng ngoài yêu cầu |
| File được preview nhưng thao tác sau vẫn sai | File/symlink thay đổi giữa hai bước | Hiểu TOCTOU và dùng API/giao dịch phù hợp khi nhạy cảm |

### 18.1. Chẩn đoán nhanh trên Bash

~~~bash
# Kiểm tra shell và working directory.
printf 'Bash version: %s\n' "$BASH_VERSION"
pwd -P

# Xem các tùy chọn glob quan trọng.
shopt nullglob failglob dotglob globstar nocaseglob

# Thử xem kết quả mở rộng ở thư mục thử nghiệm.
printf '<%s>\n' ./practice/*.log
~~~

`shopt` có thể trả mã thoát khác 0 nếu tùy chọn đang bị tắt; trong script dùng `set -e`, nên đặt lệnh quan sát `shopt` trong điều kiện hoặc xử lý mã thoát có chủ đích. Không bật các tùy chọn để “thử” ngay trong shell đang làm việc khi chưa hiểu ảnh hưởng của chúng đến lệnh tiếp theo.

## 19. Bài tập tự luyện

### Bài tập 1 — Dự đoán glob cơ bản

Giả sử có `app.log`, `server.log`, `report1.csv`, `report2.csv` và `notes.txt`. Những mẫu sau khớp gì?

~~~bash
printf '%s\n' *.log
printf '%s\n' report?.csv
printf '%s\n' 'report?.csv'
~~~

**Định hướng:** mẫu đầu chọn hai file log; mẫu thứ hai chọn hai file report một chữ số; mẫu thứ ba in literal `report?.csv`.

### Bài tập 2 — Không match

Giả sử không có file `*.zip`. So sánh Bash mặc định, `nullglob` và `failglob` khi chạy:

~~~bash
printf '<%s>\n' *.zip
~~~

**Định hướng:** Bash mặc định thường in pattern, `nullglob` bỏ argument chứa glob không khớp, `failglob` báo lỗi mở rộng trước khi command chạy. Cần chú ý `printf` với format có `%s` nhưng **không có đối số dữ liệu** vẫn có thể in một giá trị rỗng, nên dùng **mảng và `${#array[@]}`** để đếm chính xác.

### Bài tập 3 — File ẩn

Vì sao `*.log` không chọn `.secret.log` trong Bash mặc định? Hãy đề xuất cách chỉ đọc để liệt kê nó, và cách dùng `dotglob` trong một subshell.

**Định hướng:** tên bắt đầu bằng dấu chấm cần pattern có dấu chấm đầu hoặc tùy chọn phù hợp.

### Bài tập 4 — Giữ một directory có dấu cách

Biến `directory='./My Project/logs'`. Tại sao `"$directory"/*.log` phù hợp hơn `$directory/*.log`?

**Định hướng:** quote biến giữ nguyên tên thư mục; dấu sao ngoài quote vẫn làm glob cho phần tên tệp.

### Bài tập 5 — Mẫu và find

Giải thích sự khác nhau giữa:

~~~bash
find ./practice -name *.log
find ./practice -name '*.log'
~~~

**Định hướng:** ở dòng đầu, Bash có thể mở rộng pattern dựa trên **current directory** trước khi `find` chạy; dòng sau truyền pattern cho chính `find`.

### Bài tập 6 — Regex không phải glob

Muốn tìm mọi dòng trong file `index.txt` có kết thúc bằng `.log`, vì sao `grep -E '*.log' index.txt` không phải regex thích hợp?

**Định hướng:** regex cần `.*\.log$` để biểu diễn chuỗi bất kỳ rồi dấu chấm literal và đuôi log ở cuối dòng.

### Bài tập 7 — Thao tác nhiều file có kiểm soát

Viết đoạn Bash liệt kê số lượng file `.log` trong một thư mục có thể chứa dấu cách. Script cần xử lý trường hợp không có match và không ghi/xóa file.

**Đáp án tham khảo:**

~~~bash
(
    shopt -s nullglob

    directory='./My Project/logs'
    files=("$directory"/*.log)

    printf 'Matched: %s\n' "${#files[@]}"
    printf '%s\n' "${files[@]}"
)
~~~

Lưu ý dòng `printf` cuối khi mảng rỗng có thể in một dòng rỗng; nếu cần không in dòng nào khi không match, bọc trong `if (( ${#files[@]} > 0 )); then ... fi` hoặc dùng vòng `for` trên mảng.

### Bài tập 8 — PowerShell LiteralPath

Giả sử có file tên `report[final].csv`. Vì sao `Get-Item -Path 'report[final].csv'` có thể không tìm đúng? Hãy viết lệnh với tham số phù hợp.

**Đáp án:** `Get-Item -LiteralPath 'report[final].csv'`.

### Bài tập 9 — Tên file có newline

Tại sao việc lấy tên file bằng `for file in $(find ... )` có thể sai? Đề xuất một cách truyền tên file không dựa trên khoảng trắng/newline.

**Định hướng:** dùng Bash mảng pathname, hoặc `find -print0` kết hợp `read -d ''`, hoặc `find -exec ... {} +`.

### Bài tập 10 — Trường hợp an toàn

Một script dọn file tạm sử dụng `rm -rf "$root"/*`. Tại sao việc quote `"$root"` **chưa đủ** để chắc chắn không xóa nhầm dữ liệu?

**Định hướng:** `*` vẫn mở rộng; `root` có thể trỏ sai thư mục, chứa symlink/mount hoặc quá rộng; cần kiểm tra đường dẫn thực, phạm vi, tập mục tiêu, quyền, môi trường thực thi và thay đổi cạnh tranh. Không chạy lệnh xóa này trong bài tập.

## 20. Tổng kết và bảng kiểm trước khi dùng glob

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Ai mở rộng pattern? | Bash, `find`, `grep` hay PowerShell cmdlet? |
| Mẫu được quote chưa? | Quote sẽ giữ literal đối số, trừ khi công cụ nhận tự hiểu pattern |
| Khi không có file khớp thì sao? | Bash mặc định, `nullglob` hoặc `failglob`? |
| Có file ẩn không? | Dotfile có thể bị bỏ qua bởi glob mặc định |
| Mẫu có cần đệ quy không? | `*` không vượt qua `/`; cần `globstar` hoặc `find` |
| Có tên chứa dấu cách/newline không? | Mảng quoted, NUL hoặc API pathname thay vì tách text |
| Có chọn nhầm thư mục/symlink không? | Glob chọn tên entry, chưa xác minh loại/đối tượng thực |
| Có giới hạn tài nguyên không? | Globbing rất nhiều file có thể vượt giới hạn đối số |
| Có chuẩn bị sửa/xóa không? | Preview danh sách, kiểm tra root/quyền, xác nhận và xử lý lỗi |

**Nguyên tắc then chốt:** globbing là quá trình **thay một mẫu bằng các pathname thực** trước khi command xử lý chúng, theo quy tắc của shell. Bash dùng `*`, `?` và `[...]` để chọn tên, nhưng cách quote, file ẩn, trường hợp không match, độ sâu thư mục và tùy chọn shell đều quyết định tập đối số cuối cùng. Khi tự động hóa với Bash hoặc PowerShell, luôn xác định **lớp nào diễn giải wildcard** và **xem trước đối tượng thực** trước bất kỳ thao tác thay đổi dữ liệu nào.
