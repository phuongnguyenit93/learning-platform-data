# Tìm tệp theo điều kiện mà vẫn giữ nguyên tên tệp

Khi quản trị hệ thống hoặc xử lý dữ liệu trên terminal, chúng ta thường phải tìm những tệp thỏa điều kiện: tên kết thúc bằng `.log`, nằm trong một thư mục cụ thể, được chỉnh sửa gần đây, lớn hơn một ngưỡng dung lượng hoặc không thuộc thư mục cache. Việc **tìm đúng tệp** mới là một nửa vấn đề. Nửa còn lại là **giữ nguyên chính xác tên và ranh giới của từng đường dẫn** khi đưa kết quả cho lệnh tiếp theo.

Một tên tệp có thể chứa khoảng trắng, tab, dấu nháy, dấu đô la, dấu sao, dấu gạch ngang đầu tên hoặc thậm chí ký tự xuống dòng trên các hệ Unix-like. Cách làm tưởng đơn giản như `for f in $(find ...)` hoặc tách output của `ls` thành từng dòng có thể biến **một tên tệp thành nhiều phần**, ghép nhầm đường dẫn, hoặc khiến thao tác sửa/xóa tác động sai đối tượng.

Bài học thuộc chương **Xử lý dữ liệu** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là kết hợp tìm kiếm tệp, quoting, mở rộng biểu thức, biến shell, pipeline, luồng vào/ra và mã thoát; phân biệt Bash với PowerShell để tạo quy trình tự động hóa **an toàn và có thể kiểm tra**.

**Sau bài học, bạn có thể:**

- Tìm tệp theo tên, kiểu, đường dẫn, kích thước, thời điểm sửa đổi và điều kiện kết hợp.
- Hiểu lý do output **mỗi tệp một dòng** không phải giao diện truyền pathname đáng tin cậy.
- Dùng `find ... -print0` với Bash `read -r -d ''` hoặc `find ... -exec ... {} +` để giữ ranh giới.
- Giữ đường dẫn nguyên vẹn qua vòng lặp, mảng, pipe và khi gọi chương trình ngoài.
- Dùng PowerShell `Get-ChildItem -LiteralPath`, `Where-Object` và các đối tượng `FileInfo` thay vì phân tích text.
- Xử lý trường hợp không có kết quả, lỗi quyền truy cập, symbolic link và tệp thay đổi trong khi quét.
- Xem trước tập đối tượng và kiểm tra mã thoát trước bất kỳ thao tác có nguy cơ thay đổi dữ liệu.

## 1. Tên tệp không phải là một dòng văn bản

Hãy xét cây thư mục minh họa:

~~~text
workspace/
├── app.log
├── server error.log
├── report[final].log
├── -draft.log
├── .hidden.log
├── old.txt
├── two<LF>lines.log
└── archive/
    └── archived.log
~~~

Ký hiệu `<LF>` ở ví dụ là **một ký tự xuống dòng nằm trong tên tệp**, không phải hai ký tự `<` và `>`. Đây là trường hợp có thể xảy ra trên hệ Unix-like. Trên Windows qua các API đặt tên file Win32 thông thường, các ký tự điều khiển như newline bị hạn chế; không được giả định hai nền tảng có cùng tập tên hợp lệ.

Một tên tệp Unix-like là một thành phần pathname không chứa byte NUL và dấu `/`. Dấu cách, tab, newline, dấu nháy và những ký tự giống cú pháp shell vẫn có thể là **dữ liệu bình thường của tên**.

Ví dụ Bash:

~~~bash
file='./workspace/server error.log'

# Một pathname, không phải hai đối số:
printf 'Filename: <%s>\n' "$file"
~~~

Quoting giữ nguyên ranh giới một đối số. Nhưng khi in `$file` ra màn hình, nếu giá trị chứa newline, output sẽ trông như nhiều dòng. Vì vậy **biểu diễn để người đọc** và **biểu diễn để máy truyền dữ liệu** phải được chọn riêng.

## 2. Sai lầm nền tảng: phân tích danh sách tên bằng khoảng trắng/newline

Ba mẫu dễ lỗi:

~~~bash
# KHÔNG NÊN dùng để xử lý pathname tùy ý:
# for file in $(find ./workspace -type f); do
#     process "$file"
# done

# files=$(ls ./workspace)
# for file in $files; do
#     process "$file"
# done

# find ./workspace -type f | while read file; do
#     process "$file"
# done
~~~

Vì sao sai?

1. `$(find ...)` tạo **một chuỗi output**, không phải mảng pathname. Command substitution có thể loại các newline cuối và bước mở rộng không quote lại tách từ theo `IFS`.
2. `ls` chủ yếu phục vụ **hiển thị cho người đọc**. Cách escape, quote hoặc xuống dòng trong output phụ thuộc chương trình/điều kiện xuất; không nên dùng text output này như định dạng trao đổi pathname.
3. `while read file` mặc định coi **newline là dấu kết thúc bản ghi**, nên tên tệp có newline bị cắt thành nhiều bản ghi. Không dùng `-r` còn có thể diễn giải backslash ngoài ý muốn.
4. Với vòng `for file in $files`, dấu cách/tab trong tên gây tách từ; sau đó **pathname expansion** còn có thể diễn giải lại dấu `*`, `?`, `[...]`.
5. Khi một script chuẩn bị gọi `mv`, `cp`, `rm` hoặc chương trình tự viết, lỗi ranh giới có thể chuyển từ “tên hiển thị xấu” thành **thao tác sai tệp**.

Quy tắc thực hành: **Không chuyển danh sách pathname thành text tách dòng để rồi cố khôi phục ranh giới**, trừ khi nguồn dữ liệu có hợp đồng rõ ràng rằng newline không thể xuất hiện trong tên.

## 3. Phân biệt điều kiện tìm tệp và cách xuất kết quả

Có hai câu hỏi tách biệt:

- **Điều kiện lọc:** tệp nào được chọn?
- **Định dạng/channels của kết quả:** đường dẫn đã chọn được gửi an toàn cho bước sau như thế nào?

Ví dụ:

~~~bash
find ./workspace -type f -name '*.log' -print
~~~

Trong câu lệnh này:

- `./workspace` là điểm bắt đầu tìm kiếm.
- `-type f` chỉ chọn những mục được coi là tệp thường theo quy tắc liên kết của `find`.
- `-name '*.log'` đối chiếu mẫu tên tệp với thành phần cuối của pathname.
- `-print` phát pathname dưới dạng **văn bản kết thúc bởi newline**.

Lệnh rất hữu ích để **xem nhanh** nhưng output của `-print` không an toàn nếu đưa cho một parser tách từng dòng trong trường hợp tên tệp chứa newline.

Thay bằng:

~~~bash
find ./workspace -type f -name '*.log' -print0
~~~

`-print0` kết thúc **mỗi pathname bằng byte NUL**. Trên những hệ có hỗ trợ `find -print0` (phổ biến với GNU/BSD find), đây là định dạng giúp chương trình nhận phân biệt ranh giới ngay cả khi tên chứa newline.

Một lựa chọn khác là **không xuất danh sách tên thành text**, mà để `find` truyền pathname trực tiếp như các đối số riêng qua `-exec`.

## 4. Cú pháp tìm theo tên và loại đối tượng với find

Cú pháp cơ bản:

~~~text
find START_PATH [ĐIỀU_KIỆN] [HÀNH_ĐỘNG]
~~~

Ví dụ **chỉ đọc**:

~~~bash
# Tệp thường với tên kết thúc .log.
find ./workspace -type f -name '*.log' -print

# Tệp thường có đuôi .csv hoặc .txt.
find ./workspace -type f \( -name '*.csv' -o -name '*.txt' \) -print

# Thư mục, không phải tệp thường.
find ./workspace -type d -print

# Tệp tên bắt đầu bằng report.
find ./workspace -type f -name 'report*' -print
~~~

Các dấu `\( ... \)` tạo nhóm biểu thức để kết hợp điều kiện; `\` bảo vệ ngoặc khỏi cú pháp của Bash. `-o` là OR. Các phép kiểm tra được xử lý theo logic và độ ưu tiên của `find`, vì vậy **cần nhóm rõ** khi có nhiều điều kiện.

### 4.1. Vì sao phải quote `'*.log'`?

~~~bash
# Nên: shell giữ pattern và find tự áp dụng cho từng entry.
find ./workspace -name '*.log' -print

# Không nên: Bash có thể mở rộng *.log ở working directory
# trước khi find thực hiện tìm kiếm.
# find ./workspace -name *.log -print
~~~

Đây là sự khác nhau giữa **globbing của Bash** và **pattern matching do `find` thực hiện**. Nếu working directory có nhiều file khớp `*.log`, phiên bản không quote có thể đưa sai số đối số cho `find`.

### 4.2. -name, -iname và -path

- `-name 'server*.log'` so khớp **tên phần tử cuối** (basename) theo pattern.
- `-path '*/archive/*'` so khớp **đường dẫn** theo quy tắc pattern của `find`; dấu `*` trong `-path` có thể khớp qua dấu `/` theo triển khai, khác glob pathname thường của shell.
- `-iname '*.LOG'` là cách không phân biệt hoa/thường ở những triển khai hỗ trợ, như GNU/BSD; không coi nó là tính năng POSIX bắt buộc.

Ví dụ:

~~~bash
find ./workspace -type f -name 'app*.log' -print
find ./workspace -type f -iname '*.log' -print
find ./workspace -type f -path '*/archive/*' -print
~~~

**Cẩn thận với đường dẫn gốc chứa `*` hoặc `[` literal:** nếu ghép đường dẫn người dùng nhập vào một biểu thức `-path` pattern, ký tự của tên thật có thể bị `find` hiểu là cú pháp wildcard. Khi cần so khớp chính xác một tệp, dùng API pathname hoặc phép kiểm tra literal phù hợp thay vì tự tạo pattern từ dữ liệu không tin cậy.

## 5. Lọc theo thời gian sửa và kích thước

Ví dụ với `find` trên môi trường hỗ trợ các tùy chọn tương ứng:

~~~bash
# Tệp được sửa gần đây theo logic -mtime của find.
find ./workspace -type f -mtime -1 -print

# Tệp có kích thước vượt 10 đơn vị M của find.
find ./workspace -type f -size +10M -print

# Kết hợp: log sửa gần đây và đủ lớn.
find ./workspace -type f -name '*.log' -mtime -1 -size +1M -print
~~~

**Chi tiết cần hiểu trước khi dùng làm hợp đồng chính xác:**

- `-mtime` của `find` thường tính theo khoảng **24 giờ**, với cách làm tròn về số ngày nguyên theo quy tắc của triển khai. `-mtime -1` thường chọn các mục có tuổi sửa đổi nhỏ hơn một đơn vị ngày, nhưng không nên nhầm với so sánh timestamp tùy ý mà không hiểu quy tắc làm tròn.
- Với `-size`, các hậu tố như `M` thường tính theo block `MiB` ở GNU find và số block được làm tròn; `-size +10M` không phải biểu thức so sánh byte đơn giản với mốc 10.000.000. Khi yêu cầu byte chính xác, sử dụng kiểm tra bằng đơn vị byte được hỗ trợ hoặc API stat.
- `-mmin` hoặc `-maxdepth` hữu ích nhưng không được mọi `find` POSIX tối thiểu hỗ trợ. Nếu cần di động rộng, xác định công cụ đích và thay thế tương ứng.
- Khi tệp đang được ghi, timestamp/kích thước có thể **thay đổi giữa lúc quét và lúc xử lý**.

Với log bảo mật hay tác vụ xóa file cũ, cần đặc tả cụ thể “cũ hơn bao lâu, theo múi giờ nào, chính xác đến mức nào”, rồi kiểm thử điều kiện đó trước khi dùng cho thao tác thay đổi dữ liệu.

## 6. Phối hợp AND, OR và loại trừ thư mục

Theo quy tắc thông thường của `find`, việc viết liên tiếp các phép kiểm tra biểu thị AND ngầm định:

~~~bash
find ./workspace -type f -name '*.log' -size +1M -print
~~~

Chỉ chọn mục thỏa **cả ba** điều kiện kiểu file, tên và kích thước. Khi dùng OR, nhóm các nhánh:

~~~bash
find ./workspace -type f \
    \( -name '*.log' -o -name '*.txt' \) \
    -print
~~~

Không nên viết OR không nhóm rồi suy rằng mọi điều kiện khác áp dụng cho cả hai nhánh: tính kết hợp và precedence của `find` có thể tạo kết quả không dự kiến.

### 6.1. Dùng -prune để bỏ qua thư mục không cần duyệt

Giả sử cần tìm `*.log` nhưng **không truy cập nội dung các thư mục `.git`**:

~~~bash
find ./workspace \
    -type d -name '.git' -prune -o \
    -type f -name '*.log' -print
~~~

Giải thích:

1. Nếu entry là thư mục tên `.git`, `-prune` yêu cầu không duyệt sâu vào nó.
2. `-o` tách nhánh “bỏ qua thư mục” khỏi nhánh “chọn tệp”.
3. Nhánh phải chỉ in các tệp thường đuôi `.log`.

Khác với lọc output **sau khi đã duyệt**, `-prune` có thể giảm đáng kể chi phí I/O và tránh truy cập những cây thư mục không cần thiết. Nhưng khi kết hợp `-depth` hoặc chính sách theo symlink, hiệu lực bỏ qua cây thư mục cần được kiểm tra; `-depth` có thể khiến `-prune` không đạt mục tiêu loại trừ.

Không dùng một phép `grep -v '.git'` sau `find` để thay thế việc không duyệt `.git`: đó chỉ là xử lý text, có thể lọc nhầm tên và vẫn mất thời gian truy cập cây thư mục.

## 7. Tạo bộ dữ liệu luyện tập an toàn

Để xem glob và `find` hoạt động ra sao, nên tạo một thư mục **mới, tách khỏi dữ liệu thật**. Ví dụ này dành cho **Bash trên Linux/macOS/WSL** và các công cụ thông dụng:

~~~bash
lab=$(mktemp -d) || exit 1
printf 'Practice directory: <%s>\n' "$lab"

mkdir -p "$lab/archive" "$lab/.git/objects"

touch "$lab/app.log"
touch "$lab/server error.log"
touch "$lab/report[final].log"
touch "$lab/-draft.log"
touch "$lab/.hidden.log"
touch "$lab/old.txt"
touch "$lab/archive/archived.log"
touch "$lab/.git/objects/internal.log"

# Tên file có newline thật (chỉ trên nền tảng cho phép).
touch "$lab"/$'two\nlines.log'
~~~

Đây là các thao tác **tạo dữ liệu thử nghiệm** trong đường dẫn do `mktemp` sinh, không sửa file công việc. Không tự động chạy các lệnh xóa nếu chưa xác minh thư mục mình sở hữu và nội dung thực tế.

Giờ thử lọc:

~~~bash
# Chỉ hiển thị, chưa xử lý file.
find "$lab" -type f -name '*.log' -print

# Bỏ qua thư mục .git.
find "$lab" -type d -name '.git' -prune -o \
    -type f -name '*.log' -print
~~~

Quan sát tên `server error.log` hoặc `two<LF>lines.log`: **điều kiện tìm có thể đúng**, nhưng output `-print` không thể được phân tích ngược chỉ bằng cách lấy mỗi dòng làm một pathname.

Một lưu ý nữa: `find -name '*.log'` tự áp dụng pattern cho basename nên có thể chọn tệp ẩn `.hidden.log` dù glob `*.log` của Bash mặc định thường không chọn tệp bắt đầu bằng dấu chấm. **Globbing của Bash và `-name` của `find` có luật riêng**.
## 8. Dùng -print0: mỗi tên tệp kết thúc bằng NUL

Khi xử lý bằng Bash, `find ... -print0` là một trong những cách đơn giản và đáng tin cậy nhất để truyền tên tệp vào vòng lặp:

~~~bash
find "$lab" -type f -name '*.log' -print0
~~~

Đầu ra là các byte tương tự:

~~~text
/path/app.log<NUL>/path/server error.log<NUL>/path/two<LF>lines.log<NUL>
~~~

Ở đây `<NUL>` và `<LF>` là ký hiệu minh họa, không phải văn bản thật. **Byte NUL đánh dấu hết một pathname**, còn LF bên trong tên vẫn được giữ như dữ liệu.

Tại sao NUL hợp lý?

- Trên Unix-like, tên file thông thường không thể chứa byte NUL.
- Tên file vẫn có thể chứa whitespace, dấu quote, wildcard, newline và cả những byte không phải UTF-8 hợp lệ.
- Không có ký tự “dòng mới” nào khác được đảm bảo vắng mặt trong tên tệp.
- Công cụ tiêu thụ dữ liệu cần hỗ trợ **đúng dấu phân cách NUL**; không thể dùng `while read` mặc định rồi hy vọng nó tự hiểu.

Dạng `-print0` được nhiều công cụ GNU/BSD cung cấp, nhưng không nên mặc định mọi triển khai `find` tối thiểu đều hỗ trợ. Khi cần POSIX di động rộng, `-exec` là một lựa chọn đáng cân nhắc.

### 8.1. Bash: read -r -d '' để nhận đúng từng tên

~~~bash
while IFS= read -r -d '' path; do
    # Mỗi vòng nhận đúng một pathname, kể cả chứa newline.
    printf 'Selected: %q\n' "$path"
done < <(find "$lab" -type f -name '*.log' -print0)
~~~

Giải thích từng phần:

1. `-print0` tạo dữ liệu phân tách bởi NUL.
2. `read -d ''` của Bash dùng byte NUL làm dấu kết thúc.
3. `-r` ngăn `read` diễn giải backslash trong pathname.
4. `IFS=` giúp không loại whitespace ở đầu/cuối theo quy tắc của `read`.
5. `"$path"` giữ mỗi giá trị thành **một đối số**.
6. `printf '%q'` tạo biểu diễn shell-escaped để kiểm tra bằng mắt, kể cả khi tên có newline.
7. `< <(...)` là **process substitution** của Bash, không phải cú pháp POSIX `sh`.

Khi giá trị là tên file thật, hãy truyền `"$path"` trực tiếp cho chương trình nhận thay vì tái phân tích biểu diễn `%q`. `%q` được dùng để **quan sát**, không phải chuẩn lưu trữ tên file cho mọi ngôn ngữ.

### 8.2. Vì sao không dùng đường ống trực tiếp một cách vô thức?

Cú pháp dưới đây cũng thường giữ nguyên filename:

~~~bash
find "$lab" -type f -name '*.log' -print0 |
    while IFS= read -r -d '' path; do
        printf '%q\n' "$path"
    done
~~~

Nhưng trong Bash thông thường, vòng `while` ở phía phải pipeline có thể chạy trong **subshell**. Một biến đếm thay đổi ở đó có thể **không tồn tại ở shell cha** sau pipeline:

~~~bash
count=0

find "$lab" -type f -print0 |
    while IFS= read -r -d '' path; do
        count=$((count + 1))
    done

# Không được mặc định count ở đây đã tăng.
printf 'Count in caller: %s\n' "$count"
~~~

Dùng **process substitution** như `done < <(find ...)` nếu muốn vòng lặp chạy trong shell hiện tại, hoặc dùng mảng/tệp tạm tùy yêu cầu. Bash có tùy chọn `lastpipe` thay đổi một số hành vi, nhưng không nên dựa vào nó trong script chung.

**Quan trọng hơn:** với cả pipeline và process substitution, cần suy nghĩ cách thu **trạng thái lỗi của chính `find`**. Lỗi quyền truy cập hoặc directory bị xóa giữa lúc duyệt có thể khiến kết quả chỉ là một tập **không đầy đủ**; xem xét ở phần kế tiếp.

## 9. Kiểm tra lỗi find trước khi tin vào danh sách

Giả sử `find` gặp `Permission denied` hoặc một subtree biến mất khi đang tìm. Nó có thể đã phát một số pathname rồi mới trả mã thoát khác 0. Nếu chỉ đếm các pathname đã đọc, script có thể hiểu **“tìm được ba tệp”** thành **“đã quét đủ và chỉ có ba tệp”**.

Với process substitution:

~~~bash
while IFS= read -r -d '' path; do
    printf 'File: %q\n' "$path"
done < <(find "$lab" -type f -print0)
~~~

mã thoát của vòng `while` **không tự phản ánh đáng tin cậy mã thoát của `find` bên trong process substitution**. Nếu cần quét hoàn chỉnh và có thể kiểm chứng, tách bước tìm và bước tiêu thụ qua tệp tạm có quyền truy cập phù hợp:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if (( $# != 1 )); then
    printf 'Usage: %s ROOT_DIRECTORY\n' "$0" >&2
    exit 2
fi

root=$1

if [[ ! -d "$root" ]]; then
    printf 'Not a directory: <%s>\n' "$root" >&2
    exit 2
fi

# Tệp tạm được tạo mới; chỉ chứa pathname phân tách bởi NUL.
results_file=$(mktemp) || exit 1

# Chỉ dọn tệp tạm của chính script này.
trap 'rm -f -- "$results_file"' EXIT

# Chỉ coi danh sách hợp lệ khi find đã hoàn thành thành công.
if ! find "$root" -type f -name '*.log' -print0 > "$results_file"; then
    printf 'File search failed; results may be incomplete\n' >&2
    exit 1
fi

count=0
while IFS= read -r -d '' path; do
    printf 'Matched: %q\n' "$path"
    count=$((count + 1))
done < "$results_file"

printf 'Total matched: %d\n' "$count"
~~~

Ví dụ dành cho Bash trên hệ có `mktemp`, `find -print0` và `rm` hỗ trợ `--`. Nó **không sửa các file được tìm**, chỉ tạo và tự dọn một file tạm; với workflow thật cần bảo vệ cả quyền truy cập thư mục tạm và tránh đưa pathname nhạy cảm vào log. Script kiểm tra số đối số trước khi đọc `$1`, nhờ vậy có thể báo lỗi rõ ràng ngay cả khi bật `set -u`.

Điểm mấu chốt: **không có kết quả** (0 pathname, `find` exit code 0) khác với **không hoàn tất tìm kiếm** (lỗi, output có thể thiếu).

## 10. find -exec: tránh chuyển pathname thành chuỗi rồi phân tích

Nếu công cụ sau cần nhận pathname qua đối số, có thể để `find` truyền trực tiếp:

~~~bash
# Chỉ đọc metadata của các file .log tìm được.
find "$lab" -type f -name '*.log' \
    -exec ls -ld -- {} +
~~~

Ý nghĩa:

- `{}` được `find` thay bằng pathname thật.
- `+` cho phép gom nhiều pathname thành **những nhóm đối số** phù hợp giới hạn hệ thống.
- Mỗi pathname được truyền như **một đối số riêng**, không tách theo space hoặc newline.
- `--` giúp `ls` ngừng diễn giải option nếu đường dẫn bắt đầu bằng dấu `-`, với những công cụ hỗ trợ quy ước này.
- `find` có thể gọi chương trình một hoặc nhiều lần, tùy số lượng kết quả.

Đây là **phép đọc**, không dùng `rm` hay `mv` để minh họa khi chưa có bước phê duyệt danh sách.

### 10.1. Khác nhau giữa dấu chấm phẩy và dấu cộng

~~~bash
# Mỗi pathname: một lời gọi ls (có thể tốn tài nguyên).
find "$lab" -type f -name '*.log' -exec ls -ld -- {} \;

# Gom nhiều pathname trong mỗi lời gọi (thường hiệu quả hơn).
find "$lab" -type f -name '*.log' -exec ls -ld -- {} +
~~~

- `-exec ... {} \;` thường gọi command **một lần cho từng entry**.
- `-exec ... {} +` gom các entry vào một hay nhiều lần gọi, giúp giảm overhead process.
- Hai chế độ **có khác biệt trong cách xác định exit status của `find` và điều kiện đánh giá biểu thức**; không tự đồng nhất chúng khi xây logic kiểm tra kết quả.
- Nếu không có pathname nào khớp, `-exec ... {} +` thường không gọi command. Đây là khác biệt so với một số cách dùng `xargs` khi stdin rỗng.

Đối với thao tác cần kiểm soát chi tiết từng tệp, có thể dùng `-exec ... {} \;`, nhưng chi phí có thể lớn khi có nhiều tệp. Ưu tiên `{} +` khi công cụ đích hỗ trợ nhiều pathname trong cùng lời gọi.

### 10.2. Khi cần logic shell, dùng code cố định và positional args

Ví dụ chỉ in danh sách để kiểm tra:

~~~bash
find "$lab" -type f -name '*.log' -exec sh -c '
    for path do
        printf "Matched: <%s>\n" "$path"
    done
' sh {} +
~~~

Lệnh `sh -c` được dùng với **chuỗi script cố định**, còn pathname được truyền vào các đối số vị trí cho shell con. Token `sh` đứng sau chuỗi code sẽ là `$0` của shell con; các pathname đi vào `"$@"`. Đây là cách đúng hơn nhiều so với **nối tên file vào câu lệnh shell để thực thi lại**.

Ví dụ nguy hiểm cần tránh:

~~~bash
# KHÔNG LÀM: pathname dữ liệu bị chèn vào mã lệnh shell.
# for file in $(find "$lab" -type f); do
#     eval "process $file"
# done
~~~

Quoting giúp bảo toàn ranh giới, nhưng không thay cho kiểm tra chính sách xử lý file. Nếu lệnh đích tự coi một pathname như option hoặc một URL, vẫn cần cơ chế giới hạn hành vi của công cụ đích.

## 11. find và xargs -0: khi cần tạo danh sách đối số

Một phương án khác là `find -print0` đi qua `xargs -0`:

~~~bash
# Chỉ đọc; minh họa chuyển pathname qua NUL.
find "$lab" -type f -name '*.log' -print0 |
    xargs -0 -n 1 ls -ld --
~~~

`-0` yêu cầu `xargs` đọc các phần tử kết thúc bằng NUL. `-n 1` giới hạn một pathname cho mỗi lời gọi `ls`; thường không cần khi muốn gom nhiều tệp, nhưng giúp quan sát ví dụ dễ hơn.

**Cảnh báo về tính di động và lỗi:**

- `-0` phổ biến ở GNU/BSD `xargs` nhưng không có trong mọi POSIX tối thiểu.
- Khi input rỗng, một số triển khai `xargs` có thể vẫn gọi command một lần với **không có pathname**, dẫn đến hành vi không mong đợi. GNU `xargs -r` tránh trường hợp này nhưng là tùy chọn không hoàn toàn di động.
- Khi pipeline có nhiều giai đoạn, cần kiểm tra exit code của **cả nguồn tìm và chương trình nhận**. Bash `set -o pipefail` hỗ trợ phát hiện lỗi nhiều bước; POSIX `sh` không bảo đảm có `pipefail`.
- Nếu mục tiêu chỉ là áp dụng một command cho pathname tìm được, `find ... -exec ... {} +` thường đơn giản và ít lỗi hơn.

Không dùng `xargs` mặc định (tách theo whitespace và quy tắc quote riêng) cho pathname tùy ý từ `find -print`.

## 12. Tên tệp bắt đầu bằng dấu trừ, dấu sao hoặc dấu ngoặc

Bash và nhiều công cụ có **hai cơ chế phân tích riêng**: shell phân tích wildcard và command phân tích option.

### 12.1. Tên bắt đầu bằng dấu trừ

Ví dụ file tên `-draft.log`:

~~~bash
file="$lab/-draft.log"

# Dùng đường dẫn có prefix directory và quote.
ls -ld -- "$file"
~~~

`"$file"` giữ nguyên pathname thành một đối số; `--` ngăn `ls` diễn giải nó thành option. Nếu công cụ không hỗ trợ `--`, cần theo tài liệu CLI của nó hoặc dùng đường dẫn tuyệt đối/prefix phù hợp.

### 12.2. Tên có ký tự trông như glob

~~~bash
file="$lab/report[final].log"

# Dùng quote để tên thật không trở thành bracket pattern của Bash.
if [[ -f "$file" ]]; then
    printf 'Found literal filename: %q\n' "$file"
fi
~~~

`find -name` có ngữ nghĩa pattern riêng. Nếu cần chọn **chính xác tên có ngoặc**, có thể thay vì nhồi chúng vào pattern, lấy pathname literal bằng API filesystem hoặc dùng một hàm kiểm tra đúng basename của từng entry.

### 12.3. Dấu nháy, backslash và ký tự đô la

Những ký tự này là dữ liệu khi chúng nằm trong một biến đã được quote đúng:

~~~bash
file="$lab/server error.log"
printf 'Selected: %q\n' "$file"

# Shell không phân tích lại ký tự $ hoặc quote nằm trong giá trị.
name='$HOME "report" *.log'
printf 'Literal value: %s\n' "$name"
~~~

Không dùng `eval` hoặc `bash -c "command $file"` để tự tạo lệnh từ một pathname. Nó khiến dữ liệu có thể bị **diễn giải lại thành cú pháp shell**, gây lỗi hoặc injection.

## 13. Mảng Bash: giữ từng tên một khi cần xử lý theo lô

Nếu số lượng tệp **vừa phải** và đã có danh sách NUL, có thể đưa vào mảng Bash:

~~~bash
files=()

while IFS= read -r -d '' file; do
    files+=("$file")
done < <(find "$lab" -type f -name '*.log' -print0)

printf 'Number of files: %s\n' "${#files[@]}"

for file in "${files[@]}"; do
    printf 'File: %q\n' "$file"
done
~~~

Mỗi phần tử mảng chứa **đúng một pathname**, kể cả có whitespace/newline. `"${files[@]}"` cho phép chuyển từng phần tử thành **một đối số riêng**:

~~~bash
# Chỉ in thông tin, giả sử ls hỗ trợ --.
if (( ${#files[@]} > 0 )); then
    ls -ld -- "${files[@]}"
fi
~~~

Điều kiện kiểm tra số phần tử giúp không vô tình gọi `ls` **không có pathname** khi không có kết quả. Mảng trống khác với mảng chứa một chuỗi rỗng; bản thân pathname rỗng không phải tên file hợp lệ trong cách gọi các filesystem API thông thường.

**Giới hạn quan trọng:** nếu hàng trăm nghìn file được tìm thấy, mảng có thể tốn bộ nhớ và một lệnh nhận toàn bộ mảng có thể vượt giới hạn kích thước argv. Khi đó dùng `find -exec ... {} +`, streaming hoặc API duyệt directory thay vì truyền toàn bộ danh sách trong một lần gọi.

## 14. Không có kết quả khác với tìm kiếm bị lỗi

Xét ba trạng thái:

| Tình trạng | Ý nghĩa | Phản ứng hợp lý |
| --- | --- | --- |
| Có tệp khớp, tìm thành công | Danh sách có ít nhất một pathname | Xử lý danh sách đã chọn |
| Không có tệp khớp, tìm thành công | Danh sách rỗng | Báo “0 kết quả” hoặc tiếp tục tùy nghiệp vụ |
| Tìm kiếm lỗi/chưa hoàn tất | Kết quả có thể thiếu | Báo lỗi, không xem là danh sách đầy đủ |

Ví dụ:

~~~bash
# Chỉ để hiển thị, find tự trả mã thoát cho shell.
find "$lab" -type f -name '*.not-existing' -print

status=$?
printf 'find exit status: %s\n' "$status"
~~~

Không có match thông thường không phải lỗi của `find`. Nếu chương trình phải phân biệt “tìm được 0” với “không đủ quyền đọc”, cần **kiểm tra mã thoát**, không chỉ kiểm tra stdout rỗng.

Quá trình duyệt filesystem có thể gặp lỗi vì quyền, pathname hỏng, directory bị xóa hoặc I/O. Chuyển hướng `2>/dev/null` để giấu mọi lỗi rồi coi output là hoàn chỉnh là cách làm nguy hiểm trong workflow yêu cầu tính đầy đủ.
## 15. Symbolic link, quyền và tệp thay đổi trong lúc tìm

Tên khớp điều kiện không có nghĩa đối tượng được phép đọc, sẽ còn tồn tại hoặc không đổi trong thời gian xử lý.

### 15.1. -type f và symbolic link

Theo chính sách mặc định của nhiều triển khai `find` Unix-like, việc duyệt **không tự theo symbolic link**; `-type f` không chọn một symlink chỉ vì đích của nó là tệp thường.

~~~bash
# Chọn tệp thường theo chính sách follow link hiện có.
find "$lab" -type f -name '*.log' -print

# Tìm symbolic link.
find "$lab" -type l -print
~~~

Tùy chọn `-L` của `find` có thể làm thay đổi cả đối tượng mà `-type` xét và chính sách duyệt thư mục liên kết. Không bật theo link nếu chưa kiểm tra khả năng đi ngoài cây gốc, vòng lặp hoặc quyền truy cập. Một số triển khai còn hỗ trợ `-xdev` để giới hạn qua filesystem/mount point; cần kiểm tra công cụ và nền tảng đích.

### 15.2. Kiểm tra trước khi xử lý

~~~bash
while IFS= read -r -d '' path; do
    if [[ -f "$path" && ! -L "$path" ]]; then
        printf 'Regular non-symlink: %q\n' "$path"
    fi
done < <(find "$lab" -type f -name '*.log' -print0)
~~~

`-f` và `-L` kiểm tra trạng thái **tại một thời điểm**. Sau đó tệp có thể bị sửa, di chuyển hoặc thay bằng symlink (**TOCTOU**, *time of check to time of use*). Với thao tác nhạy cảm, cần API xử lý theo handle/file descriptor hoặc chính sách filesystem thích hợp; một lần `[[ -f ]]` không phải bảo đảm an toàn tuyệt đối.

### 15.3. Đừng đồng nhất lỗi quyền với “không có kết quả”

Nếu `find` gặp `Permission denied` ở một subtree, kết quả phát ra trước đó có thể chỉ là **tập con**. Khi yêu cầu danh sách hoàn chỉnh, phải kiểm tra lỗi và mã thoát. Không chỉ lọc stderr đi rồi báo kết quả bằng 0.

## 16. PowerShell: Get-ChildItem trả về đối tượng FileInfo

PowerShell có pipeline thiên về **đối tượng**. Trên FileSystem provider, `Get-ChildItem` trả những đối tượng như `FileInfo` và `DirectoryInfo`, chứa thuộc tính `FullName`, `Name`, `Length`, `LastWriteTimeUtc`, `Attributes`.

Ví dụ:

~~~powershell
$root = './workspace'

Get-ChildItem -LiteralPath $root -File |
    Select-Object Name, FullName, Length
~~~

`-LiteralPath` giữ **đường dẫn root như dữ liệu literal**, không giải thích các ký tự `[ ]`, `*` hoặc `?` trong chính root thành wildcard. Điều này khác với `-Path`.

Tìm đệ quy:

~~~powershell
Get-ChildItem -LiteralPath $root -Recurse -File |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Mỗi đối tượng `FileInfo` là **một mục riêng** trên pipeline, dù `FullName` có dấu cách hoặc trên hệ hỗ trợ có thể có newline. Không cần tạo một chuỗi tên tệp tách dòng để lọc.

### 16.1. -Filter chọn mẫu, -LiteralPath giữ nguyên gốc

~~~powershell
Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.log' |
    ForEach-Object {
        "Selected: $($_.FullName)"
    }
~~~

Ở đây:

- `-LiteralPath $root` giữ pathname thư mục bắt đầu tìm kiếm.
- `-Filter '*.log'` được FileSystem provider diễn giải thành **pattern lọc tên**.
- `ForEach-Object` xử lý một `FileInfo` ở mỗi lần lặp.

Đừng cho rằng dấu nháy đơn quanh `'*.log'` sẽ làm `-Filter` trở thành một phép tìm literal. Quote của PowerShell và wildcard matching của cmdlet/provider là **hai lớp khác nhau**.

### 16.2. Tệp ẩn

PowerShell có `-Force` khi cần bao gồm các mục bị ẩn theo quy tắc FileSystem provider:

~~~powershell
Get-ChildItem -LiteralPath $root -Recurse -File -Force |
    Where-Object { $_.Name -like '*.log' } |
    Select-Object FullName
~~~

`-Force` không vượt quyền filesystem. Tệp ẩn trên Windows có thể dựa trên thuộc tính Hidden/System; trên Unix-like còn có quy ước tên bắt đầu bằng dấu chấm. Kiểm tra hành vi thực trên hệ đích.

## 17. PowerShell lọc thuộc tính mà không phân tích text

Vì mỗi file được biểu diễn bởi đối tượng, PowerShell có thể lọc bằng `Where-Object`.

### 17.1. Theo dung lượng

~~~powershell
$root = './workspace'

Get-ChildItem -LiteralPath $root -Recurse -File |
    Where-Object { $_.Length -gt 10MB } |
    Select-Object FullName, Length
~~~

Hậu tố `10MB` trong PowerShell tương đương `10 * 1024 * 1024` byte trong số học thông thường. `Length` là kích thước tệp từ metadata được FileSystem provider trả về.

### 17.2. Theo thời điểm sửa

~~~powershell
$cutoffUtc = [DateTime]::UtcNow.AddDays(-7)

Get-ChildItem -LiteralPath $root -Recurse -File |
    Where-Object { $_.LastWriteTimeUtc -ge $cutoffUtc } |
    Select-Object FullName, LastWriteTimeUtc
~~~

Chọn cả ngưỡng lẫn thuộc tính theo UTC để tránh trộn múi giờ. Timestamp có giới hạn độ chính xác theo filesystem và có thể đổi trong lúc quét.

### 17.3. Kết hợp tên, kích thước và thời gian

~~~powershell
$cutoffUtc = [DateTime]::UtcNow.AddHours(-24)

Get-ChildItem -LiteralPath $root -Recurse -File -Force |
    Where-Object {
        $_.Name -like '*.log' -and
        $_.Length -gt 1MB -and
        $_.LastWriteTimeUtc -ge $cutoffUtc
    } |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Ví dụ chọn tệp `.log` lớn hơn 1 MiB được sửa trong 24 giờ gần đây, với khả năng nhìn thấy tệp ẩn theo `-Force`. Phép `-like` mặc định thường **không phân biệt hoa/thường** trong PowerShell; cần `-clike` hoặc kiểm tra khác nếu bài toán đòi phân biệt chính xác.

### 17.4. Tên tệp có dấu ngoặc vuông literal

~~~powershell
# Nếu file thật có tên report[final].log:
Get-Item -LiteralPath './workspace/report[final].log'
~~~

`Get-Item -Path './workspace/report[final].log'` có thể coi `[final]` là wildcard pattern, dù cả chuỗi được single quote. Chọn `-LiteralPath` khi tên file đã được xác định đầy đủ.

## 18. PowerShell: giữ đối tượng qua pipeline

Một cách xử lý an toàn theo từng đối tượng:

~~~powershell
Get-ChildItem -LiteralPath './workspace' -File -Recurse |
    Where-Object { $_.Extension -eq '.log' } |
    ForEach-Object {
        $file = $_
        Write-Output "Selected: $($file.FullName)"
    }
~~~

Trong vòng lặp, biến `$file` là `FileInfo`. Dòng `Write-Output` là **chỉ hiển thị**; nó không được dùng để rồi tách lại thành danh sách tên tệp.

Không nên chuyển sang `Out-String` rồi parse lại:

~~~powershell
# KHÔNG NÊN:
# $text = Get-ChildItem -LiteralPath './workspace' | Out-String
# $text -split "\n" | ForEach-Object { ... }
~~~

`Out-String` còn có thể thêm cột, header, indent và newline phục vụ màn hình. Kết quả không phải giao diện pathname có cấu trúc ổn định.

### 18.1. Gọi chương trình native cho từng đối tượng

~~~powershell
Get-ChildItem -LiteralPath './workspace' -File -Recurse |
    ForEach-Object {
        $fullPath = $_.FullName

        # Chỉ là preview; chưa gọi tool xử lý dữ liệu.
        Write-Output "Would process: $fullPath"

        # Ví dụ cách gọi nếu có native CLI thật:
        # & my-native-tool -- $fullPath
    }
~~~

Dùng `&` để gọi lệnh với `$fullPath` làm giá trị đối số, thay vì ghép chuỗi rồi dùng `Invoke-Expression`. Không phải CLI nào cũng hỗ trợ `--` để chặn option; xác minh theo tài liệu chương trình đích.

Với **native executable** trên Windows, các quy tắc truyền dấu nháy/chuỗi rỗng còn phụ thuộc PowerShell version và chế độ native argument passing. Đối với pathname cần bảo toàn chính xác, thử nghiệm ngay tại tiến trình nhận. Pipeline giữa các cmdlet PowerShell thường là object; pipeline sang native command có thể chuyển thành văn bản theo giao diện của native program.

## 19. PowerShell: lỗi tìm kiếm không giống không có kết quả

Khi yêu cầu quét đầy đủ, dùng xử lý lỗi chủ động:

~~~powershell
$root = './workspace'

try {
    $files = @(
        Get-ChildItem -LiteralPath $root -Recurse -File -Force `
            -ErrorAction Stop
    )

    Write-Output "Files found: $($files.Count)"
}
catch {
    throw "Search incomplete: $($_.Exception.Message)"
}
~~~

`-ErrorAction Stop` chuyển các lỗi non-terminating phù hợp của cmdlet thành điều kiện để `catch` bắt. `@(...)` thu dữ liệu vào mảng, thích hợp khi số lượng tệp **vừa phải**; với tập cực lớn hãy xử lý theo luồng để tránh chi phí RAM.

Chỉ tìm tệp log:

~~~powershell
try {
    $logFiles = @(
        Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.log' `
            -ErrorAction Stop
    )
    "Log files found: $($logFiles.Count)"
}
catch {
    throw "Cannot complete log search: $($_.Exception.Message)"
}
~~~

Không đặt `-ErrorAction SilentlyContinue` rồi báo 0 tệp nếu không thể truy cập một phần cây thư mục. Đó là lỗi tìm kiếm, không nhất thiết là “không có file”.

### 19.1. Duyệt symlink/junction trong PowerShell

`Get-ChildItem -Recurse` và cách đi theo symbolic link/junction có những quy tắc riêng theo PowerShell version, FileSystem provider và OS. Các phiên bản mới có `-FollowSymlink` với FileSystem provider, nhưng Windows PowerShell cũ không có cùng tính năng.

Nếu yêu cầu không truy cập ngoài thư mục gốc, hãy kiểm tra chính sách traversal trên cây thư mục có symlink/junction thực. Chỉ lọc `FullName` **sau khi duyệt** không chứng minh tiến trình chưa truy cập subtree ngoài ý muốn.
## 20. Chọn phương pháp phù hợp với mục đích

| Bài toán | Cách tiếp cận thường phù hợp | Điểm cần giữ |
| --- | --- | --- |
| Tìm tệp `.log` theo điều kiện trên Unix-like | `find` | Pattern được quote để `find` tự áp dụng |
| Chuyển file cho native command | `find -exec ... {} +` | Không parse danh sách theo dòng |
| Xử lý từng file trong Bash | `find -print0` + `read -r -d ''` | NUL phân tách pathname |
| Gom danh sách vừa phải trong Bash | Mảng `files=(...)` | Quote `"${files[@]}"` khi truyền |
| Lọc kích thước/thời gian trong PowerShell | `Get-ChildItem` + `Where-Object` | Giữ `FileInfo` qua pipeline |
| Root có tên chứa wildcard literal trong PowerShell | `-LiteralPath` | Không để `-Path` giải thích nhầm root |
| Tìm rất nhiều tệp hoặc cần metadata phức tạp | API filesystem/streaming | Tránh nạp mọi pathname vào bộ nhớ |
| File nhạy cảm, không theo symlink hoặc thao tác có đặc quyền | Handle/FD và chính sách filesystem chặt chẽ | Giảm rủi ro TOCTOU, quyền và traversal |

Chọn đúng công cụ mới là bước đầu. Trước khi thao tác với đối tượng tìm được, vẫn cần xác minh phạm vi, quyền, dữ liệu có bị thay đổi và trạng thái hoàn thành của quá trình tìm kiếm.

## 21. Quy trình preview an toàn trước thao tác thay đổi dữ liệu

Tìm tệp theo điều kiện thường là bước đầu của những công việc lớn hơn như di chuyển log, sao lưu file cấu hình, dọn bản build cũ hoặc phân loại tài liệu. Với tác vụ này, cách làm hiệu quả nên tách thành:

1. **Xác định root rõ ràng:** sử dụng pathname đã được quote, kiểm tra nó có tồn tại và thuộc thư mục dự định.
2. **Định nghĩa điều kiện lọc:** tên, kiểu, timestamp, size, subtree cần loại trừ; không lẫn điều kiện với định dạng kết quả.
3. **Kiểm soát symlink và mount point:** phải biết lệnh có đi qua liên kết hay vùng dữ liệu bên ngoài không.
4. **Chạy chỉ đọc và kiểm tra mã thoát:** không có match khác với lỗi quyền hoặc lỗi I/O.
5. **Giữ ranh giới pathname:** dùng NUL, object pipeline hoặc danh sách đối số trực tiếp; không tự chuyển thành text newline rồi split.
6. **Xem trước tập kết quả:** đếm, kiểm tra mẫu bất thường, file ẩn và path bắt đầu bằng dấu trừ.
7. **Xác thực lại trước thay đổi dữ liệu:** file có thể thay đổi giữa lúc quét và lúc xử lý; xem xét biện pháp chống TOCTOU.
8. **Áp dụng thao tác có kiểm soát:** tránh ghi đè mặc định; dùng dry-run hoặc yêu cầu xác nhận khi chương trình hỗ trợ.
9. **Kiểm tra kết quả cuối:** xử lý mã thoát, stderr, số lượng file và tính toàn vẹn dữ liệu.

Ví dụ preview chỉ đọc trong Bash:

~~~bash
root='./workspace'

if [[ ! -d "$root" ]]; then
    printf 'Directory does not exist: %s\n' "$root" >&2
    exit 2
fi

while IFS= read -r -d '' file; do
    printf 'Would inspect: %q\n' "$file"
done < <(find "$root" -type f -name '*.log' -print0)
~~~

Đoạn trên phù hợp để **xem nhanh** nhưng do process substitution, mã lỗi của `find` không tự truyền đầy đủ vào exit status của vòng `while`. Nếu bắt buộc phải xác nhận quét hoàn chỉnh, áp dụng cách ghi tệp tạm và kiểm tra exit code như phần 9, hoặc dùng `-exec` khi thích hợp.

Ví dụ preview PowerShell:

~~~powershell
$root = './workspace'

Get-ChildItem -LiteralPath $root -Recurse -File -Filter '*.log' `
    -ErrorAction Stop |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

Đối tượng vẫn được truyền qua pipeline cho `Select-Object`; bước này chỉ hiển thị metadata, không sửa file. Nếu dùng `Format-Table` để xem đẹp, hãy đặt nó ở **cuối pipeline hiển thị**, không dùng output format rồi đưa sang chương trình cần pathname.

## 22. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `server error.log` bị chia thành hai mục | Mở rộng biến không quote, parse output `ls` hoặc tách whitespace | Dùng `"$path"`, NUL hoặc đối tượng |
| Tên file có newline bị xử lý hai lần | Dùng newline làm delimiter | `-print0`/`read -d ''` hoặc `-exec` |
| Dấu `[final]` khiến chọn sai file | Wildcard trong shell hoặc tham số `-Path` | Quote pathname và dùng `-LiteralPath` ở PowerShell |
| `find -name *.log` báo sai cú pháp | Bash glob trước khi `find` nhận pattern | Viết `-name '*.log'` |
| Lệnh không tìm thấy file ẩn trong Bash glob | `*.log` thường không chọn dotfile | Kiểm tra glob/dotglob hoặc dùng `find -name` |
| `xargs` vẫn chạy khi không có match | Cách xử lý input rỗng tùy implementation | Ưu tiên `find -exec ... {} +` hoặc chọn tùy chọn tương ứng |
| Biến đếm ngoài `while` bằng 0 | Vòng while chạy trong subshell pipeline | Dùng process substitution, mảng hoặc cách truyền trạng thái phù hợp |
| Báo 0 file nhưng thực tế bị từ chối quyền | Lỗi quét bị nuốt/giấu | Bắt mã thoát, stderr và fail rõ |
| Script tìm đúng nhưng xử lý nhầm tệp | Symlink, tên bắt đầu bằng `-`, tệp đổi giữa hai bước | Kiểm tra root/đối tượng, `--`, API an toàn |
| PowerShell trả bảng nhưng parser đọc không đúng | `Format-Table`/`Out-String` dùng để hiển thị | Giữ đối tượng `FileInfo`, lấy thuộc tính trực tiếp |
| Kết quả khác giữa Windows/Linux | Tính phân biệt hoa/thường, tên hợp lệ, symlink và provider khác | Thử trên đúng hệ điều hành |
| Nhiều tệp khiến lệnh ngoài không chạy | Danh sách argv quá lớn | Xử lý theo lô với `-exec ... {} +` hoặc streaming |

### 22.1. Kiểm tra môi trường trước khi kết luận

Trên Bash:

~~~bash
printf 'Current directory: %s\n' "$PWD"
printf 'Bash version: %s\n' "$BASH_VERSION"

# Kiểm tra số lượng match trong thư mục thử nghiệm.
find "$lab" -type f -name '*.log' -print
printf 'find exit code: %d\n' "$?"
~~~

Trên PowerShell:

~~~powershell
$PSVersionTable.PSVersion
Get-Location

# Chỉ đọc thông tin một file literal.
Get-Item -LiteralPath './workspace/report[final].log' `
    -ErrorAction Stop |
    Select-Object FullName, Length
~~~

Đừng in nội dung secret hoặc toàn bộ đường dẫn nhạy cảm vào log công khai chỉ để debug; có thể ghi số lượng, loại lỗi và metadata phù hợp với chính sách bảo mật.

## 23. Bài tập tự luyện

### Bài tập A — Tìm file có khoảng trắng

Trong bộ dữ liệu luyện tập ở phần 7, hãy tìm file `server error.log` bằng `find` rồi chuyển kết quả cho lệnh chỉ đọc mà không tách tên thành hai.

**Đáp án tham khảo:**

~~~bash
find "$lab" -type f -name 'server error.log' `
    -exec ls -ld -- {} +
~~~

### Bài tập B — Tên có newline

Tại sao `find "$lab" -name '*.log' -print | while read path` có thể làm hỏng tên `two<LF>lines.log`?

**Định hướng:** `-print` dùng newline phân tách record, trong khi tên tệp cũng chứa newline; thay bằng `-print0` cùng `read -r -d ''` hoặc dùng `-exec`.

### Bài tập C — Tìm file log nhưng bỏ qua .git

Viết lệnh `find` không duyệt subtree tên `.git`, chỉ in `*.log` là file thường.

**Đáp án:**

~~~bash
find "$lab" -type d -name '.git' -prune -o `
    -type f -name '*.log' -print
~~~

### Bài tập D — Tìm nhưng không có kết quả

Nếu `find` trả exit code `0` và không phát pathname nào, có thể kết luận “không có tệp khớp” không? Nếu nó trả exit code khác `0` thì sao?

**Định hướng:** exit code 0 thường cho thấy tìm kiếm hoàn thành theo chính sách hiện có; exit code lỗi có thể biểu thị quét không đầy đủ, không được xem như kết quả rỗng tin cậy.

### Bài tập E — Mảng Bash và tên đặc biệt

Hãy thu tên `*.log` từ `find -print0` vào Bash array, rồi kiểm tra có bao nhiêu phần tử và in từng giá trị với `printf '%q'`.

**Định hướng:** dùng `files+=("$file")` trong vòng `while IFS= read -r -d '' file`; truyền `"${files[@]}"` khi cần bảo toàn từng pathname.

### Bài tập F — PowerShell theo size và timestamp

Viết truy vấn chỉ đọc để lấy file `.log` trên 2 MiB được sửa trong 48 giờ gần đây. Không được parse tên từ output text.

**Đáp án tham khảo:**

~~~powershell
$cutoff = [DateTime]::UtcNow.AddHours(-48)

Get-ChildItem -LiteralPath './workspace' -Recurse -File -Filter '*.log' |
    Where-Object {
        $_.Length -gt 2MB -and
        $_.LastWriteTimeUtc -ge $cutoff
    } |
    Select-Object FullName, Length, LastWriteTimeUtc
~~~

### Bài tập G — Tên chứa dấu ngoặc vuông

Trên PowerShell, tại sao `Get-Item -Path 'report[final].log'` có thể không chọn đúng file thật?

**Định hướng:** `-Path` có wildcard matching, quote không vô hiệu wildcard của cmdlet. Dùng `Get-Item -LiteralPath 'report[final].log'`.

### Bài tập H — TOCTOU và symlink

Một script dùng `find` để chọn file cũ, chờ một phút rồi mới xử lý. Vì sao kết quả có thể không còn an toàn dù đã kiểm tra `-type f` lúc tìm?

**Định hướng:** file có thể đổi nội dung, bị di chuyển hoặc thay bởi symlink sau khi quét; cần xác minh lại và dùng API/file handle phù hợp với mức rủi ro.

### Bài tập I — Không biến tên thành câu lệnh

Một ứng dụng lấy pathname từ người dùng và gọi `eval "process $path"`. Giải thích hai nguy cơ và cách thay.

**Định hướng:** dữ liệu bị parse lại thành code và dễ mất ranh giới do whitespace/globbing; truyền pathname như một đối số đã quote hoặc qua API argv, kiểm tra option/path policy.

### Bài tập J — Khi nào không nên dùng Bash array?

Một thư mục có hàng triệu tệp. Vì sao `files=(...)` và một lệnh `tool "${files[@]}"` có thể không phù hợp?

**Định hướng:** tiêu thụ RAM lớn và giới hạn tổng kích thước argv; dùng `find -exec ... {} +` hoặc streaming có ranh giới an toàn.

## 24. Checklist ghi nhớ

- [ ] Tôi đã phân biệt **điều kiện tìm tệp** với **định dạng truyền pathname**?
- [ ] Đường dẫn root đã được quote và xác nhận đúng vị trí?
- [ ] Pattern cho `find -name` đã được quote để Bash không glob trước?
- [ ] Tôi tránh `for file in $(find ...)` và tránh parse output `ls`?
- [ ] Nếu có tên chứa newline, tôi dùng NUL, `-exec` hoặc object pipeline?
- [ ] Mỗi pathname đi vào chương trình khác vẫn là **một đối số riêng**?
- [ ] Có kiểm tra cả **0 kết quả** lẫn **mã lỗi tìm kiếm**?
- [ ] Tôi đã xác định chính sách tệp ẩn, symlink, subtree loại trừ và quyền?
- [ ] Với PowerShell, root cần literal đã dùng `-LiteralPath`?
- [ ] Với PowerShell, tôi vẫn xử lý `FileInfo`, không biến thành text rồi split?
- [ ] Có giới hạn số lượng/argv/memory khiến cần streaming hay xử lý theo lô?
- [ ] Trước sửa/xóa, tôi đã preview, xác minh quyền, ranh giới và đối tượng hiện tại?
- [ ] Các bước có thể thất bại đã được báo qua mã thoát/stderr thay vì bị ẩn?
- [ ] Log không tiết lộ thông tin nhạy cảm không cần thiết?

**Kết luận:** để *tìm tệp theo điều kiện mà vẫn giữ nguyên tên tệp*, hãy tách ba bước: **lọc chính xác**, **truyền pathname không mất ranh giới**, và **kiểm tra kết quả trước khi xử lý**. Trên Bash/Unix-like, `find -print0` kết hợp `read -r -d ''` hoặc `find -exec ... {} +` giải quyết tốt vấn đề whitespace/newline. Trên PowerShell, `Get-ChildItem -LiteralPath` cùng pipeline đối tượng `FileInfo` cho phép lọc theo thuộc tính mà không phải tự tách text. Quoting, kiểm tra mã thoát, chính sách symlink và preview an toàn là những bước quyết định để biến câu lệnh tìm kiếm thành quy trình tự động hóa đáng tin cậy.
