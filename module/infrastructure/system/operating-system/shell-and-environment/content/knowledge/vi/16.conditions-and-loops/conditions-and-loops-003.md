# So sánh chuỗi, số và thuộc tính tệp

> **Chương:** Điều kiện và vòng lặp  
> **Phạm vi:** Viết điều kiện shell để phân biệt hai chuỗi, so sánh giá trị số và kiểm tra thuộc tính của đường dẫn trước khi thực hiện một thao tác. Bài học đi từ POSIX sh đến Bash và PowerShell, nhấn mạnh quoting, kiểu dữ liệu, locale, symbolic link, quyền truy cập và các bẫy khiến một điều kiện trông đúng nhưng cho kết quả sai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Dùng đúng `test` / `[ ... ]` trong POSIX sh và hiểu vì sao dấu cách quanh dấu ngoặc vuông là bắt buộc.
2. Phân biệt **so sánh chuỗi** bằng `=`, `!=`, `-z`, `-n` với **so sánh số nguyên** bằng `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge`.
3. Biết khi nào dùng `[[ ... ]]` của Bash để so sánh chuỗi theo thứ tự từ điển, pattern hoặc biểu thức chính quy; không nhầm cú pháp Bash với POSIX `/bin/sh`.
4. Kiểm tra giá trị số trước khi đưa vào phép so sánh hoặc phép tính; hiểu giới hạn số nguyên và sự khác biệt giữa chuỗi số với số thực.
5. Kiểm tra file, thư mục, quyền đọc/ghi/thực thi, kích thước và symbolic link bằng các file test operators.
6. Hiểu sự khác nhau giữa **đường dẫn tồn tại**, **đối tượng đích tồn tại**, **đối tượng là symlink** và **process thực sự có thể thao tác**.
7. Viết nhánh `if`, `case` và vòng lặp `while` dựa trên điều kiện có quoting và xử lý lỗi rõ ràng.
8. So sánh với PowerShell: `-eq` mặc định không phân biệt hoa/thường, `-ceq` phân biệt, ép kiểu số và `Test-Path`.
9. Tránh các lỗi thường gặp: biến rỗng làm hỏng biểu thức, glob mở rộng ngoài ý muốn, so sánh số như chuỗi, `-a/-o` mơ hồ, symlink hỏng và kiểm tra quyền kiểu TOCTOU.

**Kiến thức đầu vào:** Biết biến shell, quoting, đường dẫn, mã thoát, `if` và vòng lặp cơ bản. Ví dụ sử dụng dữ liệu giả; không cần quyền quản trị, không đọc dữ liệu cá nhân và không sửa file hệ thống.

## 2. Điều kiện là một lệnh trả về trạng thái

Trong POSIX sh/Bash, biểu thức điều kiện thường được đặt trong một lệnh kiểm tra:

~~~sh
if [ "$mode" = "safe" ]; then
    printf '%s\n' 'continue'
else
    printf '%s\n' 'choose another path'
fi
~~~

`[ ... ]` thực chất là cách viết lệnh `test` với dấu ngoặc vuông đóng là một đối số riêng. Lệnh trả exit status:

- `0`: điều kiện đúng.
- Khác `0`: điều kiện sai hoặc có lỗi kiểm tra.

Vì vậy, `if` không đánh giá chuỗi “true/false” theo kiểu đọc hiểu; nó kiểm tra **status của lệnh** đứng sau `if`.

### 2.1. Dấu cách quanh `[ ... ]` là cú pháp bắt buộc

~~~sh
value='ready'

if [ "$value" = "ready" ]; then
    printf '%s\n' 'matched'
fi
~~~

Các phần sau là những đối số riêng:

1. `[`: tên lệnh/builtin `test`.
2. `"$value"`: giá trị cần kiểm tra.
3. `=`: toán tử so sánh chuỗi.
4. `"ready"`: giá trị kỳ vọng.
5. `]`: đối số kết thúc cú pháp.

Viết `["$value" = "ready"]` sẽ không tạo cùng cấu trúc; shell tìm một lệnh có tên bắt đầu bằng dấu ngoặc. Hãy giữ dấu cách trước `[` và trước `]`.

### 2.2. POSIX `test` và Bash `[[ ... ]]` không phải một

| Cú pháp | Phạm vi | Đặc điểm |
|---|---|---|
| `test EXPRESSION` | POSIX sh | Lệnh kiểm tra chuẩn, không có dấu ngoặc vuông. |
| `[ EXPRESSION ]` | POSIX sh | Cách viết quen thuộc của `test`; dấu `]` là đối số riêng. |
| `[[ EXPRESSION ]]` | Bash và một số shell khác | Cấu trúc điều kiện riêng của shell, không phải POSIX sh. |

Nếu script có shebang `#!/bin/sh`, hãy dùng cú pháp POSIX như `[ ... ]`. Trên một số hệ thống, `/bin/sh` là dash hoặc shell khác, không hỗ trợ `[[ ... ]]`.

### 2.3. Không cần tự viết `true` hoặc `false` bằng chuỗi

~~~sh
if true; then
    printf '%s\n' 'the command succeeded'
fi

if false; then
    printf '%s\n' 'not reached'
else
    printf '%s\n' 'the command returned nonzero'
fi
~~~

Hai lệnh `true` và `false` minh họa status. Trong script thật, điều kiện thường là phép kiểm tra biến, file hoặc trạng thái của chương trình.

### 2.4. Cấu trúc `if / elif / else`

~~~sh
if [ "$mode" = "check" ]; then
    printf '%s\n' 'run validation'
elif [ "$mode" = "report" ]; then
    printf '%s\n' 'generate report'
else
    printf '%s\n' 'unsupported mode' >&2
    exit 2
fi
~~~

Các nhánh được kiểm tra theo thứ tự. Khi một điều kiện đúng, nhánh tương ứng chạy và những nhánh còn lại được bỏ qua. Giá trị `mode` đã được quote để chuỗi rỗng, khoảng trắng hoặc ký tự wildcard không phá vỡ cấu trúc lệnh.

## 3. So sánh chuỗi trong POSIX sh

Chuỗi là dữ liệu văn bản. Khi so sánh, cần xác định đang kiểm tra **bằng nhau**, **khác nhau**, **rỗng**, hay muốn so thứ tự từ điển.

### 3.1. Bằng nhau và khác nhau

~~~sh
left='production'
right='production'

if [ "$left" = "$right" ]; then
    printf '%s\n' 'same value'
fi

if [ "$left" != 'development' ]; then
    printf '%s\n' 'not development'
fi
~~~

Kết quả:

~~~text
same value
not development
~~~

Trong POSIX `test`:

- `=`: hai chuỗi bằng nhau.
- `!=`: hai chuỗi khác nhau.

Dùng `=` là lựa chọn portable. Một số shell cũng chấp nhận `==`, nhưng không cần dùng extension này khi viết script POSIX.

### 3.2. Chuỗi rỗng và không rỗng

~~~sh
value=''

if [ -z "$value" ]; then
    printf '%s\n' 'value is empty'
fi

if [ -n "$value" ]; then
    printf '%s\n' 'value is nonempty'
else
    printf '%s\n' 'value is not set to a nonempty string'
fi
~~~

Kết quả:

~~~text
value is empty
value is not set to a nonempty string
~~~

| Toán tử | Đúng khi |
|---|---|
| `-z STRING` | Độ dài chuỗi bằng 0. |
| `-n STRING` | Độ dài chuỗi lớn hơn 0. |

**Biến chưa đặt và biến rỗng** có thể là hai trạng thái khác nhau về nghiệp vụ, nhưng khi mở rộng thông thường cả hai có thể cho chuỗi rỗng. Nếu phải phân biệt, cần chính sách kiểm tra biến chưa đặt tương thích với shell đang dùng, hoặc dùng cách khởi tạo/default rõ ràng.

### 3.3. Luôn quote biến trong `[ ... ]`

~~~sh
value='two words'
expected='two words'

if [ "$value" = "$expected" ]; then
    printf '%s\n' 'exact match'
fi
~~~

Nếu bỏ quote:

~~~sh
# Không dùng:
# [ $value = $expected ]
~~~

shell có thể tách `two words` thành hai đối số. Nếu biến chứa `*` hoặc `?`, pathname expansion có thể thay chúng bằng tên file hiện tại. Nếu biến rỗng, cấu trúc đối số của `[ ... ]` có thể bị thiếu và gây lỗi cú pháp.

**Quy tắc thực hành:** Trong POSIX sh, quote cả hai phía của phép so sánh chuỗi: `[ "$actual" = "$expected" ]`. Với biến đường dẫn, cũng quote: `[ -f "$path" ]`.

### 3.4. Không dùng `=` để kiểm tra thứ tự chữ

POSIX `test` chuẩn có phép bằng/khác chuỗi, nhưng không cung cấp toán tử portable để so sánh thứ tự từ điển kiểu `<` / `>`. Viết:

~~~sh
# Không portable và dấu > có thể được shell hiểu là redirection:
# [ "$a" > "$b" ]
~~~

Nếu đang dùng Bash, có thể dùng `[[ $a < $b ]]` như mục 4. Với POSIX script, hãy dùng công cụ xử lý chuỗi/sắp xếp phù hợp hoặc định nghĩa phép so sánh ở tầng ứng dụng; không đặt dấu `<` / `>` vào `[ ... ]` như thể đó là toán tử chuẩn.

### 3.5. So sánh chính xác khác với tìm chuỗi con

~~~sh
value='release-candidate'

if [ "$value" = 'release' ]; then
    printf '%s\n' 'exact release'
else
    printf '%s\n' 'not an exact match'
fi
~~~

Kết quả là `not an exact match`. Phép `=` so sánh **toàn bộ chuỗi**; nó không kiểm tra một chuỗi con có xuất hiện bên trong hay không.

Nếu cần nhận diện prefix/suffix hoặc mẫu phức tạp, có thể dùng `case` trong POSIX shell:

~~~sh
case $value in
    release-*)
        printf '%s\n' 'release family'
        ;;
    hotfix-*)
        printf '%s\n' 'hotfix family'
        ;;
    *)
        printf '%s\n' 'other value'
        ;;
esac
~~~

Trong `case`, mẫu có wildcard theo quy tắc pattern matching của shell. Giá trị được viết không quote ở vị trí word sau `case`; shell không thực hiện word splitting/pathname expansion lên word này theo cách mở rộng đối số thông thường.

## 4. Bash `[[ ... ]]`: so sánh chuỗi, pattern và regex

`[[ ... ]]` là compound command của Bash. Nó giảm nhiều lỗi do word splitting và pathname expansion so với `[ ... ]`, nhưng **không phải cú pháp POSIX**.

### 4.1. So sánh chuỗi literal

~~~bash
actual='two words'
expected='two words'

if [[ $actual == "$expected" ]]; then
    printf '%s\n' 'exact match'
fi
~~~

Trong `[[ ... ]]`, biến không bị word splitting hay pathname expansion theo quy tắc thông thường, nhưng **vế phải của `==` có thể được hiểu như pattern** nếu không quote. Quote `"$expected"` khi muốn so sánh literal chính xác.

### 4.2. So sánh theo thứ tự từ điển

~~~bash
a='apple'
b='pear'

if [[ $a < $b ]]; then
    printf '%s comes before %s\n' "$a" "$b"
fi
~~~

`<` và `>` trong `[[ ... ]]` là phép so sánh chuỗi theo collation của locale hiện tại. Vì vậy kết quả với chữ có dấu hoặc ký tự Unicode có thể khác theo môi trường. Nếu mục tiêu là thứ tự byte xác định cho dữ liệu máy, thiết lập locale có chủ đích cho tiến trình; nếu mục tiêu là thứ tự ngôn ngữ, chọn locale phù hợp.

### 4.3. Pattern matching

~~~bash
branch='feature/login'

if [[ $branch == feature/* ]]; then
    printf '%s\n' 'feature branch'
fi
~~~

Vế phải `feature/*` là pattern shell; `*` khớp chuỗi bất kỳ, kể cả rỗng. Nếu viết `[[ $branch == "$pattern" ]]` thì pattern được quote và được hiểu như chuỗi literal.

### 4.4. Regex với `=~`

~~~bash
version='v12'

if [[ $version =~ ^v[0-9]+$ ]]; then
    printf '%s\n' 'version syntax is valid'
else
    printf '%s\n' 'invalid version syntax'
fi
~~~

`=~` là tính năng Bash; vế phải là biểu thức chính quy mở rộng (ERE). Trong Bash, không quote toàn bộ regex nếu muốn các ký tự đặc biệt như `+`, `^` và `$` giữ ý nghĩa regex. Regex chỉ kiểm tra **hình dạng**, không chứng minh version tồn tại hoặc tương thích với ứng dụng.

### 4.5. Không nhầm `[[ ... ]]` với `[ ... ]`

| Ý định | POSIX sh | Bash |
|---|---|---|
| Chuỗi bằng nhau | `[ "$a" = "$b" ]` | `[[ $a == "$b" ]]` |
| Chuỗi khác nhau | `[ "$a" != "$b" ]` | `[[ $a != "$b" ]]` |
| Chuỗi rỗng | `[ -z "$a" ]` | `[[ -z $a ]]` |
| Số nguyên nhỏ hơn | `[ "$a" -lt "$b" ]` | `(( a < b ))` sau khi validate |
| Pattern | `case $a in pattern) ...;; esac` | `[[ $a == pattern ]]` |
| Regex | Dùng công cụ phù hợp như `grep` / `awk` | `[[ $a =~ regex ]]` |
| Thứ tự chuỗi | Không có toán tử portable trong `test` | `[[ $a < $b ]]` theo locale |

Nếu script có thể chạy trên dash, BusyBox ash hoặc shell POSIX khác, đừng để một dòng `[[ ... ]]` lọt vào mã nguồn `#!/bin/sh`.

## 5. So sánh số nguyên trong POSIX sh

Để so sánh **số nguyên**, dùng các toán tử số học của `test`:

| Toán tử | Ý nghĩa |
|---|---|
| `-eq` | Bằng nhau. |
| `-ne` | Khác nhau. |
| `-lt` | Nhỏ hơn. |
| `-le` | Nhỏ hơn hoặc bằng. |
| `-gt` | Lớn hơn. |
| `-ge` | Lớn hơn hoặc bằng. |

### 5.1. Ví dụ so sánh số

~~~sh
current=8
minimum=5

if [ "$current" -ge "$minimum" ]; then
    printf '%s\n' 'threshold reached'
fi
~~~

Kết quả:

~~~text
threshold reached
~~~

Không dùng `=` để so sánh số. Với chuỗi `"10"` và `"2"`, phép bằng/khác chỉ xét văn bản; còn `-lt` xét giá trị số nguyên.

### 5.2. Số cần được xác thực trước khi so sánh

`[ "$value" -gt 5 ]` giả định `value` là một số nguyên hợp lệ. Nếu người dùng truyền `five`, chuỗi rỗng hoặc dữ liệu khác, `test` có thể báo lỗi toán hạng. Hãy kiểm tra cú pháp trước:

~~~sh
value='12'

case $value in
    ''|*[!0-9]*)
        printf '%s\n' 'ERROR: expected a non-negative integer' >&2
        exit 2
        ;;
esac

if [ "$value" -gt 5 ]; then
    printf '%s\n' 'value is above five'
fi
~~~

Mẫu này chấp nhận **số nguyên không âm chỉ gồm chữ số ASCII**. Nó cố ý từ chối dấu cộng, dấu trừ, dấu thập phân, khoảng trắng và ký pháp khoa học. Nếu nghiệp vụ cho phép số âm, phải định nghĩa và kiểm tra dạng âm riêng.

### 5.3. Vì sao kiểm tra trước giúp tránh lỗi

~~~sh
value='not-a-number'

case $value in
    ''|*[!0-9]*)
        printf '%s\n' 'invalid numeric input'
        ;;
    *)
        if [ "$value" -gt 5 ]; then
            printf '%s\n' 'greater than five'
        fi
        ;;
esac
~~~

Ở đây phép so sánh số chỉ chạy trong nhánh đã xác nhận chuỗi là số nguyên không âm. Việc kiểm tra này là **validation cú pháp**; vẫn có thể cần giới hạn miền như `0..100000` trước khi tính toán hoặc dùng làm số lần lặp.

### 5.4. So sánh chuỗi số không giống so sánh số

~~~sh
a='10'
b='2'

if [ "$a" = "$b" ]; then
    printf '%s\n' 'same text'
else
    printf '%s\n' 'different text'
fi

if [ "$a" -lt "$b" ]; then
    printf '%s\n' 'a is numerically smaller'
else
    printf '%s\n' 'a is not numerically smaller'
fi
~~~

Kết quả:

~~~text
different text
a is not numerically smaller
~~~

So sánh văn bản `"10" = "2"` là khác nhau; so sánh số `10 -lt 2` cũng sai. Nếu dùng sort chuỗi mặc định, `10` có thể đứng trước `2`, nhưng đó là quy tắc sắp chuỗi, không phải kết luận toán học.

### 5.5. Không giả định số nguyên có phạm vi vô hạn

Giới hạn số nguyên mà shell và tiện ích hỗ trợ phụ thuộc nền tảng/implementation. Một giá trị quá lớn có thể gây lỗi hoặc kết quả không như mong đợi. Nếu dữ liệu có thể vượt miền integer của shell, dùng công cụ có kiểu số và miền biểu diễn được xác định (ví dụ `awk`, ngôn ngữ lập trình hoặc thư viện số chính xác), đồng thời xác thực đầu vào.

### 5.6. Số thực và số thập phân không thuộc `test -lt`

Các toán tử `-lt`, `-ge`... của `test` dành cho **số nguyên**, không phải phép so sánh số thực tổng quát. Không viết:

~~~sh
# Không phải cách portable để so sánh số thực:
# [ "$temperature" -lt "20.5" ]
~~~

Nếu cần so sánh số thập phân, chọn công cụ xử lý số thực phù hợp, xác định dấu thập phân/locale và precision. Ví dụ với `awk` cho dữ liệu đã validate:

~~~sh
temperature='19.75'
LC_ALL=C awk -v value="$temperature" 'BEGIN {
    if (value + 0 < 20.5) print "below threshold"
    else print "at or above threshold"
}'
~~~

Kết quả:

~~~text
below threshold
~~~

Mẫu `awk` trên chỉ minh họa phép so sánh sau khi **đầu vào đã được kiểm tra** là số thập phân theo dấu chấm. `awk` dùng kiểu số dấu phẩy động, không thay thế arithmetic decimal chính xác cho tiền tệ.

## 6. Phép tính số học trong Bash và POSIX sh

### 6.1. Arithmetic expansion tạo giá trị

~~~sh
count=4
next=$((count + 1))
printf 'next=%s\n' "$next"
~~~

Kết quả:

~~~text
next=5
~~~

`$((...))` là arithmetic expansion; kết quả được mở rộng thành chuỗi để gán hoặc truyền làm đối số. POSIX sh có hỗ trợ dạng này, nhưng cú pháp lệnh `(( expression ))` độc lập là đặc điểm Bash/Ksh và không nên dùng trong script POSIX.

### 6.2. Bash arithmetic command

~~~bash
count=4
if (( count >= 4 )); then
    printf '%s\n' 'enough'
fi
~~~

`(( ... ))` trong Bash thực hiện phép toán số học và trả status theo kết quả biểu thức: giá trị khác 0 là true/status `0`; giá trị 0 là false/status khác 0. Điều này khác cách đọc exit status của một chương trình bình thường.

### 6.3. Cẩn trọng với số có số 0 ở đầu trong Bash

Bash arithmetic có thể diễn giải số có số 0 ở đầu theo cơ số tám. Ví dụ giá trị như `08` không phải một số octal hợp lệ. Nếu đầu vào là chuỗi thập phân từ người dùng:

1. Validate chỉ gồm chữ số trước.
2. Kiểm tra phạm vi/độ dài trước khi dùng phép tính.
3. Nếu cần ép cơ số 10 trong Bash, dùng cú pháp có chỉ định cơ số phù hợp như `10#08` sau khi đã validate.

Không đưa dữ liệu tùy ý vào arithmetic context; nó là cú pháp số học của shell, không phải parser an toàn cho chuỗi bất kỳ.

### 6.4. Phân biệt biểu thức số với status lệnh

~~~bash
count=0

if (( count )); then
    printf '%s\n' 'nonzero'
else
    printf '%s\n' 'zero'
fi
~~~

Kết quả:

~~~text
zero
~~~

Trong `(( count ))`, số 0 là điều kiện false. Nhưng nếu gọi lệnh `false` thì status `1` mới biểu thị thất bại theo quy ước command. Đừng nhầm giá trị số trong arithmetic với exit code của tiến trình.

## 7. Kiểm tra thuộc tính tệp trong POSIX sh

Shell có các **file test operators** để kiểm tra loại đối tượng, quyền truy cập và một số thuộc tính của đường dẫn. Kết quả là status đúng/sai của phép kiểm tra.

### 7.1. Các phép kiểm tra phổ biến

| Biểu thức | Đúng khi |
|---|---|
| `[ -e "$path" ]` | Đường dẫn tồn tại và được phân giải tới một đối tượng. |
| `[ -f "$path" ]` | Đường dẫn phân giải tới file thông thường. |
| `[ -d "$path" ]` | Đường dẫn phân giải tới thư mục. |
| `[ -L "$path" ]` | Đường dẫn là symbolic link. |
| `[ -r "$path" ]` | Process hiện tại có thể đọc theo phép kiểm tra quyền của hệ thống. |
| `[ -w "$path" ]` | Process hiện tại có thể ghi theo phép kiểm tra quyền của hệ thống. |
| `[ -x "$path" ]` | Process hiện tại có thể thực thi file hoặc search/traverse thư mục theo ngữ cảnh. |
| `[ -s "$path" ]` | Đối tượng là file có kích thước lớn hơn 0. |
| `[ -p "$path" ]` | Đường dẫn là FIFO/named pipe. |

`-e`, `-f` và `-d` là các kiểm tra phổ biến nhưng không có nghĩa giống nhau: một thư mục tồn tại nên thường `-e` và `-d` đúng, còn `-f` sai.

### 7.2. Ví dụ kiểm tra file đầu vào

~~~sh
path='./sales.psv'

if [ -f "$path" ] && [ -r "$path" ]; then
    printf '%s\n' 'regular input file is readable'
else
    printf '%s\n' 'input is missing, not regular, or not readable' >&2
fi
~~~

Điều kiện trên yêu cầu **cả hai phép kiểm tra** thành công. Dấu `&&` nằm **giữa hai lệnh test riêng**, rõ ràng hơn cách nhét `-a` vào một biểu thức `[ ... ]` phức tạp.

### 7.3. Phân biệt file, thư mục và symlink

~~~sh
path='./input'

if [ -L "$path" ]; then
    printf '%s\n' 'path itself is a symbolic link'
elif [ -d "$path" ]; then
    printf '%s\n' 'path resolves to a directory'
elif [ -f "$path" ]; then
    printf '%s\n' 'path resolves to a regular file'
elif [ -e "$path" ]; then
    printf '%s\n' 'path exists but is another object type'
else
    printf '%s\n' 'path does not resolve to an existing object'
fi
~~~

Thứ tự nhánh có chủ đích: symlink được kiểm tra trước, bởi `-f` và `-d` có thể **theo symlink tới đích**. Một symlink trỏ tới file thường có thể làm `-f` đúng; một symlink trỏ tới thư mục có thể làm `-d` đúng.

### 7.4. Symlink hỏng (*dangling symbolic link*)

Một symbolic link có thể tồn tại như một đối tượng nhưng trỏ tới đích không tồn tại:

~~~text
./shortcut  ----symbolic link---->  ./missing-target
     |                                      |
     | tồn tại                              | không tồn tại
     v                                      v
   -L đúng                                -e sai
~~~

Vì vậy:

- `[ -L "$path" ]` có thể đúng.
- `[ -e "$path" ]` có thể sai vì đích không tồn tại.
- `[ -f "$path" ]` cũng sai vì không phân giải được tới file thông thường.

Nếu nghiệp vụ cần biết **đường dẫn symlink có tồn tại** hay **đích của nó tồn tại**, phải chọn phép kiểm tra tương ứng.

### 7.5. Quyền đọc, ghi, thực thi

~~~sh
if [ -r "$path" ]; then
    printf '%s\n' 'read check passed'
fi

if [ -w "$path" ]; then
    printf '%s\n' 'write check passed'
fi

if [ -x "$path" ]; then
    printf '%s\n' 'execute/search check passed'
fi
~~~

Đối với file thông thường, `-x` liên quan khả năng thực thi. Với thư mục, `-x` mang nghĩa **search/traverse permission**: có thể đi qua thư mục để truy cập các entry bên trong nếu các quyền khác cũng cho phép.

Để tạo/xóa entry trong một thư mục, thường cần quyền **write và search** trên thư mục đó; chỉ có quyền ghi file bên trong không nhất thiết đủ.

**Quan trọng:** `-r`/`-w`/`-x` là phép kiểm tra tại một thời điểm dựa trên thông tin quyền mà hệ thống cung cấp. Nó không bảo đảm lệnh đọc/ghi/thực thi tiếp theo chắc chắn thành công; ACL, mount, race, trạng thái file, quota và chính sách bảo mật có thể ảnh hưởng.

### 7.6. File rỗng và file có dữ liệu

~~~sh
if [ -s "$path" ]; then
    printf '%s\n' 'file has nonzero size'
else
    printf '%s\n' 'file is empty, missing, or not a nonempty regular file'
fi
~~~

`-s` hữu ích để kiểm tra file có kích thước lớn hơn 0, nhưng không xác minh nội dung hợp lệ. File có một byte bất kỳ vẫn có thể không phải JSON, CSV hoặc dữ liệu đúng schema.

### 7.7. Một số kiểm tra khác

Các hệ thống Unix còn hỗ trợ các phép kiểm tra như:

- `-b`: block special file.
- `-c`: character special file.
- `-p`: FIFO.
- `-S`: socket trong nhiều shell/implementation.
- `-t FD`: file descriptor có gắn với terminal hay không.

Không phải mọi phép kiểm tra mở rộng đều portable trên mọi shell. Với script đa nền tảng, giới hạn vào tập POSIX mà môi trường yêu cầu hoặc kiểm tra tài liệu shell đích.

## 8. Kiểm tra nhiều thuộc tính và tránh biểu thức mơ hồ

### 8.1. Dùng `&&` và `||` giữa các lệnh test

~~~sh
if [ -f "$path" ] && [ -r "$path" ]; then
    printf '%s\n' 'regular and readable'
fi

if [ -d "$path" ] || [ -L "$path" ]; then
    printf '%s\n' 'directory or symbolic link'
fi
~~~

Các biểu thức riêng giúp nhìn rõ từng điều kiện và tránh bẫy phân tích của `test` khi kết hợp nhiều phép kiểm tra.

### 8.2. Tránh `-a` và `-o` trong biểu thức `test`

Một số ví dụ cũ dùng:

~~~sh
# Tránh viết điều kiện phức tạp kiểu này:
# [ -f "$path" -a -r "$path" ]
~~~

`-a` và `-o` có lịch sử khác biệt/nhập nhằng khi phân tích biểu thức `test`, nhất là khi toán hạng chứa chuỗi trông như toán tử. Thay bằng:

~~~sh
if [ -f "$path" ] && [ -r "$path" ]; then
    printf '%s\n' 'valid input candidate'
fi
~~~

Khi cần nhóm logic nhiều tầng, dùng `if` lồng nhau hoặc function nhỏ có tên diễn tả ý nghĩa, thay vì tạo một dòng `test` khó đọc.

### 8.3. Đừng đặt dấu `>` vào `[ ... ]` như phép so sánh chuỗi

~~~sh
# Sai hoặc không portable; > có thể là redirection:
# [ "$a" > "$b" ]
~~~

Nếu shell thấy `>` ở cú pháp lệnh thông thường, nó có thể hiểu là **chuyển hướng stdout**, không phải phép lớn hơn. POSIX `test` không có phép so sánh từ điển portable; Bash có thể dùng `[[ $a > $b ]]`.

### 8.4. Dùng ngoặc để biểu diễn ý định, nhưng đúng loại ngoặc

Trong POSIX sh, cách dễ hiểu nhất là:

~~~sh
if [ "$mode" = 'safe' ] && { [ -f "$path" ] || [ -L "$path" ]; }; then
    printf '%s\n' 'condition satisfied'
fi
~~~

`{ ...; }` nhóm lệnh shell; dấu `;` trước `}` là cần thiết. Ví dụ này nói: mode phải là `safe` và đường dẫn hoặc là file thường, hoặc là symlink. Đọc kỹ thứ tự và nhóm logic trước khi dùng cho hành động ghi/xóa.

## 9. Kiểm tra đường dẫn an toàn và giới hạn của phép kiểm tra

### 9.1. Quote đường dẫn, kể cả khi có khoảng trắng

~~~sh
path='./input data/sales final.psv'

if [ -f "$path" ]; then
    printf '%s\n' 'input file found'
fi
~~~

Quoting giữ đường dẫn thành **một đối số**, kể cả khi tên chứa khoảng trắng, dấu wildcard hoặc ký tự shell đặc biệt.

### 9.2. Kiểm tra biến rỗng trước khi kiểm tra file

~~~sh
path=''

if [ -z "$path" ]; then
    printf '%s\n' 'ERROR: path is required' >&2
else
    if [ -f "$path" ]; then
        printf '%s\n' 'regular file'
    fi
fi
~~~

Đây là hai câu hỏi khác nhau: **người gọi có cung cấp path hay không?** và **path có trỏ tới file thường hay không?** Đừng gộp cả hai thành một điều kiện dài nếu cần thông báo lỗi khác nhau.

### 9.3. Tránh để kiểm tra tồn tại thay thế cho xử lý lỗi thực tế

~~~sh
if [ -r "$path" ]; then
    if cat "$path" >/dev/null; then
        printf '%s\n' 'read operation succeeded'
    else
        printf '%s\n' 'read operation failed' >&2
        exit 1
    fi
else
    printf '%s\n' 'path is not currently readable' >&2
    exit 1
fi
~~~

Phép kiểm tra `-r` giúp đưa ra thông báo sớm; thao tác `cat` mới cho biết lần đọc thực tế có thành công hay không. Đây là cách tránh coi kết quả kiểm tra trước đó là bảo đảm tuyệt đối.

### 9.4. TOCTOU: trạng thái có thể đổi giữa kiểm tra và thao tác

**TOCTOU** (*time of check to time of use*) xảy ra khi đối tượng thay đổi giữa lúc kiểm tra và lúc sử dụng:

1. Script kiểm tra `[ -f "$path" ]`.
2. Một process khác thay file bằng symlink hoặc thay nội dung.
3. Script mở/ghi path và thao tác lên đối tượng khác với đối tượng đã kiểm tra.

Với file có giá trị hoặc môi trường nhiều người dùng, ưu tiên API mở file an toàn, quyền thư mục phù hợp, file descriptor đã mở và thao tác nguyên tử theo nền tảng. Shell test là **điều kiện sơ bộ**, không phải cơ chế khóa hoặc sandbox.

### 9.5. Đường dẫn tương đối phụ thuộc CWD

`./config/settings.conf` được diễn giải theo **current working directory** của process tại thời điểm chạy. Nếu script được gọi từ thư mục khác, cùng chuỗi có thể trỏ đến file khác.

Với script thực tế, hãy quyết định path tương đối tính từ CWD của người gọi hay từ thư mục chứa script. Chuẩn hóa đường dẫn theo cách phù hợp với shell/nền tảng trước khi kiểm tra; không đoán CWD chỉ từ vị trí file script.

## 10. Kết hợp điều kiện với vòng lặp trong POSIX sh

So sánh và file tests thường quyết định **khi nào lặp**, **khi nào dừng** và **khi nào chuyển nhánh**.

### 10.1. Vòng `while` với điều kiện số

~~~sh
attempt=1
maximum=3

while [ "$attempt" -le "$maximum" ]; do
    printf 'attempt=%s\n' "$attempt"
    attempt=$((attempt + 1))
done
~~~

Kết quả:

~~~text
attempt=1
attempt=2
attempt=3
~~~

Điều kiện `-le` được đánh giá trước mỗi lượt. Khi `attempt` thành 4, điều kiện sai và vòng dừng. Đầu vào số cần validate trước vòng lặp để tránh phép so sánh integer nhận chuỗi không hợp lệ.

### 10.2. Vòng `until`: lặp đến khi điều kiện đúng

~~~sh
ready=no
checks=0

until [ "$ready" = yes ]; do
    checks=$((checks + 1))
    printf 'check=%s\n' "$checks"

    if [ "$checks" -ge 2 ]; then
        ready=yes
    fi
done
~~~

Kết quả:

~~~text
check=1
check=2
~~~

`until` tiếp tục khi điều kiện **sai** và dừng khi điều kiện **đúng**. Nếu vòng phụ thuộc một sự kiện bên ngoài, phải có giới hạn thời gian/lượt và nhánh báo lỗi; nếu không, script có thể chờ mãi.

### 10.3. Dùng `break` và `continue` có chủ đích

~~~sh
for value in alpha skip beta stop gamma; do
    case $value in
        skip)
            continue
            ;;
        stop)
            break
            ;;
    esac

    printf '%s\n' "$value"
done
~~~

Kết quả:

~~~text
alpha
beta
~~~

- `continue`: bỏ phần còn lại của lượt hiện tại và chuyển lượt kế.
- `break`: thoát khỏi vòng lặp hiện tại.

Không dùng `break` để che một điều kiện lỗi bắt buộc; hãy ghi nhận vì sao vòng dừng và trả status thích hợp.

### 10.4. Đọc từng dòng mà giữ nguyên whitespace

~~~sh
while IFS= read -r line; do
    if [ -z "$line" ]; then
        printf '%s\n' 'blank record'
    else
        printf 'record=<%s>\n' "$line"
    fi
done <<'DATA'
first line

third line
DATA
~~~

Kết quả:

~~~text
record=<first line>
blank record
record=<third line>
~~~

`IFS= read -r` giữ khoảng trắng đầu/cuối và backslash theo cách phù hợp khi đọc dữ liệu văn bản. Nếu cần giữ dòng cuối **không có newline kết thúc**, vòng đọc thường cần mẫu điều kiện bổ sung như `while IFS= read -r line || [ -n "$line" ]; do ...; done`; chọn mẫu dựa trên định dạng input.

### 10.5. Kiểm tra file trước vòng lặp, nhưng vẫn bắt lỗi đọc

~~~sh
path='./records.txt'

if [ -f "$path" ] && [ -r "$path" ]; then
    while IFS= read -r line; do
        printf 'line=<%s>\n' "$line"
    done < "$path"
else
    printf '%s\n' 'ERROR: input file is unavailable' >&2
    exit 1
fi
~~~

Đây là mẫu minh họa cho file text. Với pipeline thật, cần kiểm tra cả mã thoát của bước đọc/xử lý; một số mẫu `while read` có thể kết thúc bình thường khi input bị lỗi hoặc bị cắt giữa chừng. Nếu tính đầy đủ của dữ liệu quan trọng, hãy xác thực số bản ghi, checksum hoặc metadata phù hợp.

## 11. Một số phép kiểm tra file riêng của Bash

Bash cung cấp một số điều kiện hữu ích ngoài tập portable cơ bản:

| Biểu thức Bash | Ý nghĩa |
|---|---|
| `[[ file1 -nt file2 ]]` | File1 mới hơn file2 theo thời gian sửa đổi. |
| `[[ file1 -ot file2 ]]` | File1 cũ hơn file2. |
| `[[ file1 -ef file2 ]]` | Hai đường dẫn cùng tham chiếu một file theo nhận diện filesystem. |

Ví dụ:

~~~bash
if [[ './output.dat' -nt './input.dat' ]]; then
    printf '%s\n' 'output is newer than input'
else
    printf '%s\n' 'output is not newer'
fi
~~~

Các điều kiện trên phù hợp khi script **đã xác nhận đang chạy Bash**. Đừng đưa chúng vào script `#!/bin/sh` nếu cần portable. So sánh thời gian file còn phụ thuộc độ phân giải timestamp và filesystem; timestamp mới hơn không chứng minh nội dung đúng hay thao tác ghi hoàn tất.

## 12. PowerShell: so sánh chuỗi và số

PowerShell có các toán tử so sánh dạng từ khóa bắt đầu bằng dấu `-`. Chúng không có cùng ngữ nghĩa với `test` của POSIX.

### 12.1. So sánh chuỗi không phân biệt hoa/thường mặc định

~~~powershell
$left = 'Production'
$right = 'production'

if ($left -eq $right) {
    Write-Output 'equal by default comparison'
}

if ($left -ceq $right) {
    Write-Output 'case-sensitive exact match'
}
else {
    Write-Output 'case-sensitive comparison differs'
}
~~~

Kết quả:

~~~text
equal by default comparison
case-sensitive comparison differs
~~~

| Toán tử | Ý nghĩa |
|---|---|
| `-eq` | Bằng nhau, không phân biệt hoa/thường theo mặc định. |
| `-ne` | Khác nhau, không phân biệt hoa/thường theo mặc định. |
| `-ceq` / `-cne` | Bằng/khác có phân biệt hoa/thường. |
| `-ieq` / `-ine` | Bằng/khác không phân biệt hoa/thường một cách tường minh. |

Nếu hệ thống yêu cầu mã định danh phân biệt chữ hoa/thường, hãy chọn `-ceq` thay vì mặc định `-eq`.

### 12.2. Pattern và regex trong PowerShell

~~~powershell
$branch = 'feature/login'

if ($branch -like 'feature/*') {
    Write-Output 'feature branch'
}

if ($branch -match '^feature/[a-z]+$') {
    Write-Output 'branch format matches'
}
~~~

- `-like` dùng wildcard pattern như `*` và `?`.
- `-match` dùng regex .NET.
- Các phép so sánh này mặc định không phân biệt hoa/thường; có phiên bản phân biệt như `-clike` và `-cmatch`.

Regex kiểm tra cấu trúc chuỗi, không xác nhận tên branch có tồn tại trong repository hoặc được phép triển khai.

### 12.3. So sánh số: kiểu của toán hạng bên trái quan trọng

~~~powershell
'10' -lt '2'
[int]'10' -lt [int]'2'
~~~

Kết quả lần lượt:

~~~text
True
False
~~~

Ở phép đầu, hai toán hạng là chuỗi nên so sánh theo thứ tự chuỗi. Ở phép sau, cả hai được chuyển thành số nguyên, vì vậy `10` không nhỏ hơn `2`.

**Quy tắc:** Đừng dựa vào ép kiểu ngầm. Khi dữ liệu đến từ `Import-Csv`, input người dùng hoặc environment variable, validate rồi chuyển kiểu rõ:

~~~powershell
$raw = '12'
$number = 0

if ([int]::TryParse($raw, [ref]$number)) {
    if ($number -ge 5) {
        Write-Output 'threshold reached'
    }
}
else {
    Write-Warning 'Expected a valid integer'
}
~~~

`[int]::TryParse` kiểm tra việc chuyển chuỗi sang số nguyên mà không ném exception cho dữ liệu không hợp lệ. Với số lớn hơn miền `Int32`, dùng kiểu thích hợp như `[long]` hoặc `[decimal]` theo yêu cầu.

### 12.4. Số thập phân và tiền trong PowerShell

~~~powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$temperature = [decimal]::Parse('19.75', $culture)
$threshold = [decimal]::Parse('20.5', $culture)

if ($temperature -lt $threshold) {
    Write-Output 'below threshold'
}
~~~

Ép kiểu `[decimal]` có thể phù hợp cho phép tính thập phân chính xác hơn `[double]` trong một số bài toán. Tuy nhiên chuỗi đầu vào vẫn cần được parse theo culture/quy ước số đã thống nhất; không trộn dấu phẩy thập phân với dấu phẩy phân tách hàng/cột.

### 12.5. Collection comparison khác so sánh một scalar

~~~powershell
$regions = @('north', 'south', 'east')
$regions -eq 'south'
$regions -contains 'south'
~~~

Kết quả của cả hai biểu thức có thể hiển thị `south`, nhưng ý nghĩa khác:

- `-eq` với collection bên trái lọc/trả về những phần tử khớp.
- `-contains` kiểm tra collection có chứa giá trị hay không, trả Boolean.

Khi cần kiểm tra membership trong `if`, viết rõ:

~~~powershell
if ($regions -contains 'south') {
    Write-Output 'region is allowed'
}
~~~

### 12.6. So sánh với `$null`

PowerShell khuyến nghị đặt `$null` ở **vế trái** khi kiểm tra:

~~~powershell
if ($null -eq $value) {
    Write-Output 'value is null'
}
~~~

Điều này tránh một số hành vi đặc biệt khi toán tử so sánh được áp dụng lên collection ở vế trái. Cần phân biệt `$null`, chuỗi rỗng `''` và chuỗi chỉ chứa whitespace.

## 13. PowerShell: kiểm tra file và thư mục bằng `Test-Path`

### 13.1. Kiểm tra đường dẫn tồn tại

~~~powershell
$path = './sales.psv'

if (Test-Path -LiteralPath $path) {
    Write-Output 'path exists'
}
else {
    Write-Output 'path does not exist'
}
~~~

`Test-Path` trả Boolean. Dùng `-LiteralPath` khi giá trị là **đường dẫn literal** và có thể chứa ký tự wildcard như `[` hoặc `*`. `-Path` có thể diễn giải wildcard.

### 13.2. Phân biệt file và thư mục

~~~powershell
if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'file-like leaf path'
}
elseif (Test-Path -LiteralPath $path -PathType Container) {
    Write-Output 'directory/container path'
}
else {
    Write-Output 'not an existing leaf or container'
}
~~~

`-PathType Leaf` thường dùng để kiểm tra đối tượng không phải container; `Container` dùng cho thư mục/container. Kết quả phụ thuộc filesystem và provider PowerShell đang làm việc.

### 13.3. Kiểm tra cú pháp path không có nghĩa là path tồn tại

~~~powershell
Test-Path -IsValid -Path './some/path'
~~~

`-IsValid` kiểm tra đường dẫn có hợp lệ về cú pháp theo provider hay không; ví dụ dùng `-Path` cho parameter set này. Nó **không** chứng minh file tồn tại, đọc được hoặc ghi được.

### 13.4. Đọc thuộc tính bằng `Get-Item`

~~~powershell
$item = Get-Item -LiteralPath './sales.psv' -ErrorAction Stop

if (-not $item.PSIsContainer) {
    Write-Output 'item is not a directory'
}
~~~

`Get-Item` lấy đối tượng filesystem để đọc thêm metadata như thuộc tính, kích thước hoặc thời gian sửa đổi. Với dữ liệu thực, xử lý exception vì file có thể bị xóa/đổi giữa lúc kiểm tra và lúc lấy item.

### 13.5. `Test-Path` không bảo đảm quyền ghi hay thao tác thành công

`Test-Path` chủ yếu kiểm tra đường dẫn theo provider; nó không phải phép thử chắc chắn rằng lần ghi kế tiếp sẽ thành công. Nếu cần ghi, hãy thực hiện thao tác trong `try/catch` với `-ErrorAction Stop` ở cmdlet hỗ trợ, và bảo toàn trạng thái file nếu lỗi.

Ví dụ kiểm tra đọc thật:

~~~powershell
try {
    Get-Content -LiteralPath $path -ErrorAction Stop | Out-Null
    Write-Output 'read succeeded'
}
catch {
    Write-Warning 'The input could not be read'
}
~~~

Với quyền ghi, chỉ thử trên **file thử nghiệm trong thư mục riêng**; không tạo file tạm tùy tiện ở vị trí nhạy cảm để “test quyền”.

## 14. Kết hợp điều kiện với vòng lặp trong PowerShell

### 14.1. `while` với điều kiện số

~~~powershell
$attempt = 1
$maximum = 3

while ($attempt -le $maximum) {
    Write-Output "attempt=$attempt"
    $attempt++
}
~~~

Kết quả:

~~~text
attempt=1
attempt=2
attempt=3
~~~

### 14.2. `foreach` và nhánh `continue` / `break`

~~~powershell
foreach ($value in @('alpha', 'skip', 'beta', 'stop', 'gamma')) {
    if ($value -eq 'skip') {
        continue
    }

    if ($value -eq 'stop') {
        break
    }

    Write-Output $value
}
~~~

Kết quả:

~~~text
alpha
beta
~~~

### 14.3. Kiểm tra đường dẫn trước khi xử lý một danh sách

~~~powershell
$paths = @('./input-a.txt', './input-b.txt')

foreach ($path in $paths) {
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        Write-Output 'file candidate found'
    }
    else {
        Write-Warning 'one input is unavailable'
    }
}
~~~

Mẫu này minh họa cách phân nhánh theo từng path. Nếu tất cả file là bắt buộc, cần tích lũy trạng thái lỗi hoặc ném exception để dừng trước bước xử lý tiếp; chỉ in warning không tự làm script thất bại.

## 15. Các lỗi thường gặp và cách chẩn đoán

### 15.1. “Biến có dấu cách làm điều kiện báo sai cú pháp”

**Nguyên nhân:** Biến không được quote, nên shell tách một giá trị thành nhiều đối số. **Cách sửa:** Trong POSIX sh, viết `[ "$value" = "$expected" ]` và `[ -n "$value" ]`.

### 15.2. “Điều kiện file đúng với thư mục dù mình cần file thường”

**Nguyên nhân:** Dùng `-e` chỉ kiểm tra đường dẫn tồn tại. **Cách sửa:** Dùng `-f` cho file thường, `-d` cho thư mục; xác định rõ symlink có được chấp nhận hay không.

### 15.3. “Symlink có vẻ tồn tại nhưng `-e` trả false”

**Nguyên nhân:** Symlink có thể tồn tại nhưng đích không còn. **Cách sửa:** Dùng `-L` để kiểm tra bản thân symbolic link và `-e` để kiểm tra đích phân giải được.

### 15.4. “Số 10 nhỏ hơn 2”

**Nguyên nhân:** Đang so sánh chuỗi hoặc sort theo từ điển. **Cách sửa:** Validate kiểu số rồi dùng `-lt`/`-gt` trong POSIX, `[int]` hoặc kiểu số thích hợp trong PowerShell.

### 15.5. “`test` báo integer expression expected”

**Nguyên nhân:** Giá trị rỗng, chứa chữ, số thập phân hoặc nằm ngoài định dạng số nguyên mà test hỗ trợ. **Cách sửa:** Validate cú pháp và miền trước phép so sánh; dùng công cụ số thập phân khi cần.

### 15.6. “Dấu `>` tạo file thay vì so sánh chuỗi”

**Nguyên nhân:** Dùng `>` trong `[ ... ]`, nơi shell có thể phân tích thành redirection. **Cách sửa:** POSIX `test` dùng `=` / `!=` cho equality; Bash dùng `[[ $a > $b ]]` khi cần lexical ordering.

### 15.7. “Script chạy trên Bash nhưng lỗi với `/bin/sh`”

**Nguyên nhân:** Dùng cú pháp riêng của Bash như `[[ ... ]]` hoặc `(( ... ))` command. **Cách sửa:** Dùng `[ ... ]` và `$((...))` theo POSIX hoặc đổi shebang/interpreter một cách có chủ đích.

### 15.8. “Điều kiện có `-a` / `-o` cho kết quả khó hiểu”

**Nguyên nhân:** Biểu thức `test` kết hợp nhiều toán tử dễ mơ hồ. **Cách sửa:** Tách thành nhiều lệnh `[ ... ]` và nối bằng `&&` / `||` bên ngoài.

### 15.9. “`-x` đúng với thư mục dù không thể chạy thư mục”

**Nguyên nhân:** Với directory, `-x` mang nghĩa search/traverse, không phải execute như file chương trình. **Cách sửa:** Diễn giải theo loại đối tượng và kiểm tra quyền cần thiết cho thao tác thực tế.

### 15.10. “Kiểm tra `-w` thành công nhưng ghi file vẫn lỗi”

**Nguyên nhân:** Trạng thái/quyền thay đổi sau kiểm tra, ACL/mount/quota hoặc lỗi I/O. **Cách sửa:** Thử thao tác thực tế trong phạm vi an toàn và bắt lỗi; đừng dùng phép test như bảo đảm quyền tuyệt đối.

### 15.11. “PowerShell `-eq` xem hai chuỗi khác hoa/thường là bằng nhau”

**Nguyên nhân:** `-eq` mặc định không phân biệt hoa/thường. **Cách sửa:** Dùng `-ceq` nếu nghiệp vụ yêu cầu phân biệt.

### 15.12. “PowerShell sort/số học sai khi nhập từ CSV”

**Nguyên nhân:** `Import-Csv` tạo property dạng string. **Cách sửa:** Validate và ép kiểu rõ ràng trước khi so sánh/tính.

### 15.13. “PowerShell `$items -eq 'x'` trả về 'x' thay vì True/False”

**Nguyên nhân:** Vế trái là collection, toán tử `-eq` lọc các phần tử khớp. **Cách sửa:** Dùng `-contains` khi mục tiêu là membership Boolean.

### 15.14. “`Test-Path` báo tồn tại nhưng lệnh đọc/ghi thất bại”

**Nguyên nhân:** Test-Path không bảo đảm quyền hoặc trạng thái sẽ không đổi. **Cách sửa:** Gọi thao tác trong `try/catch` và kiểm tra postcondition.

### 15.15. “Path chứa ký tự `*` bị hiểu thành wildcard”

**Nguyên nhân:** Dùng `-Path` hoặc wildcard matching thay vì path literal. **Cách sửa:** Dùng `-LiteralPath` trong PowerShell; trong POSIX shell, quote biến đường dẫn.

### 15.16. “Kiểm tra đúng lúc đầu nhưng thao tác sau chạm nhầm file”

**Nguyên nhân:** TOCTOU hoặc path tương đối bị diễn giải theo CWD khác. **Cách sửa:** Xác định CWD/path semantics, dùng thư mục có quyền kiểm soát, mở file an toàn và kiểm tra lỗi ngay ở thao tác sử dụng.

## 16. Bảng đối chiếu POSIX sh, Bash và PowerShell

| Ý định | POSIX sh | Bash | PowerShell |
|---|---|---|---|
| Chuỗi bằng nhau | `[ "$a" = "$b" ]` | `[[ $a == "$b" ]]` | `$a -eq $b` (không phân biệt hoa/thường mặc định) |
| Chuỗi bằng nhau, phân biệt hoa/thường | `[ "$a" = "$b" ]` theo quy tắc so chuỗi | `[[ $a == "$b" ]]` | `$a -ceq $b` |
| Chuỗi rỗng | `[ -z "$a" ]` | `[[ -z $a ]]` | `[string]::IsNullOrEmpty($a)` hoặc `$a -eq ''` |
| Số nguyên nhỏ hơn | `[ "$a" -lt "$b" ]` | `(( a < b ))` sau validation | `[int]$a -lt [int]$b` sau validation |
| Pattern | `case $a in pattern) ...;; esac` | `[[ $a == pattern ]]` | `$a -like 'pattern'` |
| Regex | Công cụ phù hợp như `grep` / `awk` | `[[ $a =~ regex ]]` | `$a -match 'regex'` |
| Path tồn tại | `[ -e "$path" ]` | `[[ -e $path ]]` | `Test-Path -LiteralPath $path` |
| File thường | `[ -f "$path" ]` | `[[ -f $path ]]` | `Test-Path -LiteralPath $path -PathType Leaf` |
| Thư mục | `[ -d "$path" ]` | `[[ -d $path ]]` | `Test-Path -LiteralPath $path -PathType Container` |
| Symlink | `[ -L "$path" ]` trên shell hỗ trợ POSIX | `[[ -L $path ]]` | Kiểm tra item/metadata filesystem theo phiên bản/provider |
| Quyền đọc | `[ -r "$path" ]` | `[[ -r $path ]]` | Thử thao tác đọc và bắt lỗi; `Test-Path` không tương đương |
| Kết hợp điều kiện | `if [ ... ] && [ ... ]; then` | `[[ ... && ... ]]` | `if ($a -and $b) { ... }` |
| Vòng theo điều kiện | `while [ ... ]; do ...; done` | `while [[ ... ]]; do ...; done` | `while (...) { ... }` |

### 16.1. Các khác biệt cần nhớ

- **POSIX sh** ưu tiên tính portable: dùng `[ ... ]`, quote biến và tránh Bash-only syntax.
- **Bash** có `[[ ... ]]`, `(( ... ))`, pattern/regex và file tests mở rộng; tiện hơn nhưng phải chắc chắn interpreter là Bash.
- **PowerShell** so sánh theo kiểu dữ liệu của toán hạng và có quy tắc hoa/thường riêng; `Test-Path` làm việc theo provider, không giống hoàn toàn file test của Unix.
- Trong cả ba môi trường, kiểm tra quyền/tồn tại chỉ là **bước đánh giá điều kiện**, không thay thế xử lý lỗi của thao tác thực tế.

## 17. Lab POSIX sh/Bash: so sánh chuỗi, số và thuộc tính file

**Mục tiêu:** kiểm tra chuỗi rỗng, so sánh số sau validation và phân biệt file thường, file rỗng, thư mục. Lab chỉ tạo dữ liệu giả trong một thư mục mới.

**Chuẩn bị:** chạy tại workspace có quyền ghi và bảo đảm thư mục `condition-lab` chưa tồn tại. Nếu đã tồn tại, chọn workspace khác; không xóa thư mục cũ để chạy lại.

### 17.1. Chạy nguyên khối

~~~sh
(
    if [ -e './condition-lab' ]; then
        printf '%s\n' 'ERROR: condition-lab already exists' >&2
        exit 1
    fi

    mkdir './condition-lab' || exit 1
    cd './condition-lab' || exit 1
    mkdir './reports' || exit 1

    cat > './sample.txt' <<'DATA'
first record
second record
DATA
    : > './empty.txt'

    printf '%s\n' '--- string comparison ---'
    actual='two words'
    expected='two words'
    if [ "$actual" = "$expected" ]; then
        printf '%s\n' 'exact match'
    fi

    if [ -z '' ]; then
        printf '%s\n' 'empty string'
    fi

    printf '%s\n' '--- integer validation and comparison ---'
    value='12'
    case $value in
        ''|*[!0-9]*)
            printf '%s\n' 'invalid integer' >&2
            exit 2
            ;;
    esac

    if [ "$value" -ge 5 ]; then
        printf '%s\n' 'threshold reached'
    fi

    printf '%s\n' '--- file attributes ---'
    if [ -f './sample.txt' ] && [ -s './sample.txt' ]; then
        printf '%s\n' 'sample.txt is a nonempty regular file'
    fi

    if [ -f './empty.txt' ] && [ ! -s './empty.txt' ]; then
        printf '%s\n' 'empty.txt is an empty regular file'
    fi

    if [ -d './reports' ]; then
        printf '%s\n' 'reports is a directory'
    fi
)
~~~

### 17.2. Kết quả dự kiến

~~~text
--- string comparison ---
exact match
empty string
--- integer validation and comparison ---
threshold reached
--- file attributes ---
sample.txt is a nonempty regular file
empty.txt is an empty regular file
reports is a directory
~~~

### 17.3. Giải thích

1. `[ "$actual" = "$expected" ]` so sánh toàn bộ chuỗi; khoảng trắng vẫn nằm trong một đối số nhờ quote.
2. `[ -z '' ]` kiểm tra chuỗi rỗng.
3. `case` xác thực `value` chỉ gồm chữ số trước khi dùng `-ge`.
4. `-f` kiểm tra file thường; `-s` kiểm tra kích thước lớn hơn 0.
5. `! -s` đảo phép kiểm tra kích thước; `-d` kiểm tra thư mục.

### 17.4. Bài tập mở rộng

1. Đổi `actual` thành `two words` nhưng bỏ quote trong phép so sánh. Giải thích vì sao cấu trúc đối số bị thay đổi.
2. Đổi `value` thành `12x`. Nhánh validation nào chạy? Phép so sánh số có được thực hiện không?
3. Đổi `value` thành `2`. Điều kiện `-ge 5` còn đúng không?
4. Đổi `sample.txt` thành `empty.txt` trong phép `-s`. Nhánh nào được chọn?
5. Tạo một symlink trong môi trường Unix phù hợp rồi so sánh `-L`, `-e` và `-f` khi đích tồn tại và khi đích không tồn tại. Chỉ làm trong thư mục lab và không thay đổi symlink/file bên ngoài.

**Tiêu chí đạt:** giải thích đúng từng toán tử, validate số trước khi so sánh và phân biệt file thường/thư mục/file rỗng. Không cần xóa thư mục lab để hoàn thành bài; giữ nó để xem lại các file đã tạo.

## 18. Lab PowerShell: so sánh và kiểm tra đường dẫn

**Mục tiêu:** so sánh chuỗi theo hai chế độ hoa/thường, chuyển kiểu số bằng `TryParse`, kiểm tra file/thư mục và bắt lỗi khi đọc. Lab chỉ tạo file giả trong thư mục mới.

**Chuẩn bị:** mở PowerShell ở workspace có quyền ghi, bảo đảm chưa có thư mục `condition-pwsh-lab`. Không đổi execution policy và không chạy với quyền quản trị chỉ để làm lab.

### 18.1. Chạy script block

~~~powershell
& {
    $lab = Join-Path -Path (Get-Location).Path -ChildPath 'condition-pwsh-lab'
    if (Test-Path -LiteralPath $lab) {
        throw 'condition-pwsh-lab already exists; choose another workspace'
    }

    New-Item -ItemType Directory -Path $lab -ErrorAction Stop | Out-Null
    $reports = Join-Path -Path $lab -ChildPath 'reports'
    New-Item -ItemType Directory -Path $reports -ErrorAction Stop | Out-Null

    $sample = Join-Path -Path $lab -ChildPath 'sample.txt'
    $empty = Join-Path -Path $lab -ChildPath 'empty.txt'
    Set-Content -LiteralPath $sample -Value @('first record', 'second record')
    New-Item -ItemType File -Path $empty -ErrorAction Stop | Out-Null

    Write-Output '--- string comparison ---'
    if ('Production' -eq 'production') {
        Write-Output 'equal by default'
    }
    if ('Production' -ceq 'production') {
        Write-Output 'case-sensitive match'
    }
    else {
        Write-Output 'case-sensitive difference'
    }

    Write-Output '--- numeric comparison ---'
    $raw = '12'
    $number = 0
    if ([int]::TryParse($raw, [ref]$number) -and $number -ge 5) {
        Write-Output 'threshold reached'
    }

    Write-Output '--- path comparison ---'
    if (Test-Path -LiteralPath $sample -PathType Leaf) {
        Write-Output 'sample is a leaf'
    }
    if ((Get-Item -LiteralPath $sample).Length -gt 0) {
        Write-Output 'sample is nonempty'
    }
    if (Test-Path -LiteralPath $empty -PathType Leaf) {
        if ((Get-Item -LiteralPath $empty).Length -eq 0) {
            Write-Output 'empty file has zero length'
        }
    }
    if (Test-Path -LiteralPath $reports -PathType Container) {
        Write-Output 'reports is a directory'
    }

    Write-Output '--- actual read ---'
    try {
        Get-Content -LiteralPath $sample -ErrorAction Stop | Out-Null
        Write-Output 'read succeeded'
    }
    catch {
        Write-Warning 'read failed'
    }
}
~~~

### 18.2. Kết quả dự kiến

~~~text
--- string comparison ---
equal by default
case-sensitive difference
--- numeric comparison ---
threshold reached
--- path comparison ---
sample is a leaf
sample is nonempty
empty file has zero length
reports is a directory
--- actual read ---
read succeeded
~~~

### 18.3. Bài tập mở rộng

1. Thay `-eq` bằng `-ceq`. Vì sao nhánh đầu không còn chạy?
2. Thay `$raw` bằng `twelve`. `TryParse` trả gì và phép so sánh `-ge` có chạy không?
3. Thêm giá trị `10` và `2` để so sánh dạng string với dạng `[int]`.
4. Thay `-LiteralPath` bằng `-Path` khi đường dẫn có ký tự wildcard. Kết quả có thể khác ra sao?
5. Nếu file bị xóa sau `Test-Path` nhưng trước `Get-Content`, nhánh nào xử lý lỗi? Vì sao vẫn cần `try/catch`?

**Tiêu chí đạt:** phân biệt `-eq` và `-ceq`, kiểm tra được kiểu số trước khi so sánh, đọc được file qua thao tác thật và hiểu rằng `Test-Path` không thay thế xử lý exception.

## 19. Câu hỏi tự kiểm tra

1. Vì sao trong POSIX sh, `[ "$a" = "$b" ]` cần khoảng trắng ở những vị trí cụ thể?
2. `[ "$value" = "$expected" ]` khác `[ "$value" != "$expected" ]` như thế nào?
3. `-z` và `-n` kiểm tra điều gì?
4. Vì sao nên quote biến khi dùng `[ ... ]`?
5. POSIX `test` có toán tử so sánh thứ tự chuỗi `<` / `>` portable không?
6. Khi nào dùng `case` thay cho equality test?
7. `[[ ... ]]` có thuộc POSIX sh không?
8. Trong Bash, vế phải của `[[ $value == $pattern ]]` được xử lý thế nào nếu không quote?
9. Các toán tử `-eq`, `-lt`, `-ge` dành cho kiểu dữ liệu nào?
10. Vì sao phải validate `value` trước khi dùng `[ "$value" -gt 5 ]`?
11. Kết quả so sánh số giữa `10` và `2` khác so sánh chuỗi như thế nào?
12. Vì sao `test -lt` không phải phép so sánh số thập phân?
13. Trong Bash, `(( count ))` cho kết quả false khi nào?
14. `-e`, `-f` và `-d` khác nhau ra sao?
15. Vì sao symlink hỏng có thể làm `-L` đúng nhưng `-e` sai?
16. `-x` trên thư mục có nghĩa gì?
17. Vì sao `-r` đúng không bảo đảm lần đọc tiếp theo chắc chắn thành công?
18. PowerShell `-eq` và `-ceq` khác nhau thế nào?
19. Vì sao `'10' -lt '2'` và `[int]'10' -lt [int]'2'` cho kết quả khác nhau?
20. `Test-Path -LiteralPath` khác `Test-Path -Path` trong trường hợp tên path có wildcard thế nào?
21. Vì sao `$null` thường được đặt ở vế trái trong so sánh PowerShell?
22. Khi so sánh một collection với `-eq`, kết quả có luôn là Boolean không?
23. Tại sao không nên gộp nhiều test bằng `-a` / `-o`?
24. TOCTOU là gì và ảnh hưởng thế nào đến kiểm tra file?
25. Vì sao cần bắt lỗi thao tác đọc/ghi thật sau khi đã kiểm tra path?

### 19.1. Đáp án gợi ý

1. Vì `[` là lệnh `test` và `]` là đối số riêng kết thúc biểu thức; shell cần tách các đối số đúng.
2. `=` đúng khi hai chuỗi giống nhau; `!=` đúng khi khác nhau.
3. `-z` kiểm tra chuỗi rỗng; `-n` kiểm tra chuỗi không rỗng.
4. Để giữ giá trị thành một đối số và tránh word splitting/pathname expansion.
5. Không; POSIX `test` không có phép so thứ tự chuỗi portable.
6. Khi cần phân nhánh theo nhiều giá trị/pattern, đặc biệt prefix hoặc hậu tố.
7. Không; đây là compound command của Bash và một số shell khác.
8. Nó có thể được hiểu là shell pattern; quote vế phải nếu muốn literal equality.
9. Số nguyên.
10. Chuỗi rỗng/chữ/định dạng không hợp lệ có thể làm test báo lỗi hoặc so sánh sai.
11. So chuỗi theo thứ tự từ điển; so số theo giá trị toán học, nên 10 không nhỏ hơn 2.
12. Vì toán tử của `test` yêu cầu số nguyên; dùng công cụ số thực/decimal phù hợp.
13. Khi biểu thức số học có giá trị 0.
14. `-e` tồn tại; `-f` file thường; `-d` thư mục.
15. `-L` kiểm tra đối tượng link; `-e` kiểm tra đường dẫn phân giải tới đích tồn tại.
16. Quyền search/traverse qua thư mục, không phải “thực thi thư mục”.
17. Quyền/trạng thái có thể đổi, filesystem/ACL/quota/I/O có thể gây lỗi và có race.
18. `-eq` mặc định không phân biệt hoa/thường; `-ceq` có phân biệt.
19. Toán hạng chuỗi được so theo văn bản; ép kiểu số thì so theo giá trị integer.
20. `-LiteralPath` coi ký tự wildcard là dữ liệu literal; `-Path` có thể mở rộng wildcard.
21. Để tránh hành vi so sánh đặc biệt khi vế trái là collection.
22. Không; collection bên trái có thể trả về các phần tử khớp. Dùng `-contains` cho kiểm tra membership Boolean.
23. Cách phân tích có thể mơ hồ; nối các lệnh `[ ... ]` riêng bằng `&&` / `||` rõ ràng hơn.
24. Đối tượng thay đổi giữa thời điểm kiểm tra và sử dụng, khiến thao tác sau không còn tác động lên đối tượng đã kiểm tra.
25. Phép kiểm tra chỉ là snapshot sơ bộ; thao tác thực tế mới xác nhận được kết quả và có thể thất bại.

## 20. Checklist trước khi viết điều kiện

| Câu hỏi | Quy tắc thực hành |
|---|---|
| **Script chạy bằng shell nào?** | POSIX sh dùng `[ ... ]`; Bash có thêm `[[ ... ]]` và `(( ... ))`. |
| **Đang so chuỗi hay số?** | Chuỗi dùng `=`/`!=`; integer dùng `-eq`/`-lt`... |
| **Biến có được quote?** | Quote giá trị trong `[ ... ]` để tránh split/glob và lỗi chuỗi rỗng. |
| **Có thể rỗng hoặc chưa đặt?** | Xác định ý nghĩa của rỗng; kiểm tra `-z` / `-n` và xử lý biến chưa đặt phù hợp. |
| **Có cần so thứ tự chuỗi?** | POSIX `test` không có phép portable; Bash `[[ < ]]` phụ thuộc locale. |
| **Dữ liệu số đã hợp lệ?** | Validate định dạng và miền trước phép so sánh/tính toán. |
| **Số có thập phân?** | Không dùng `test -lt`; chọn công cụ và decimal/culture phù hợp. |
| **Đang kiểm tra file hay thư mục?** | Dùng `-f` / `-d` thay cho chỉ `-e`. |
| **Symlink có được chấp nhận?** | Phân biệt `-L` với việc đích phân giải tồn tại. |
| **Quyền có đủ cho thao tác?** | `-r/-w/-x` là kiểm tra sơ bộ; thao tác thật vẫn phải bắt lỗi. |
| **Path có wildcard hoặc khoảng trắng?** | Quote path trong shell; PowerShell dùng `-LiteralPath` khi cần literal. |
| **Có nhiều điều kiện?** | Dùng `&&` / `||` giữa các test riêng; tránh `-a/-o` mơ hồ. |
| **Có vòng lặp?** | Kiểm tra điều kiện trước mỗi lượt, validate biến đếm và đặt giới hạn khi chờ. |
| **Có nhiều phần tử PowerShell?** | Phân biệt `-eq` trên collection với `-contains`. |
| **Có thao tác đọc/ghi sau kiểm tra?** | Bắt lỗi thật và xem xét TOCTOU, CWD, quyền và tính nguyên tử. |

## 21. Tổng kết

Điều kiện shell chỉ đáng tin khi **toán tử khớp với kiểu dữ liệu và ý nghĩa nghiệp vụ**. Với POSIX sh, dùng `=`/`!=`/`-z`/`-n` cho chuỗi, `-eq`/`-lt`/`-ge` cho số nguyên và `-f`/`-d`/`-r`/`-w`/`-x` cho thuộc tính đường dẫn. Bash bổ sung `[[ ... ]]`, pattern/regex, arithmetic command và một số file tests riêng; phải phân biệt với cú pháp portable.

Trong PowerShell, toán tử `-eq` mặc định không phân biệt hoa/thường, `-ceq` phân biệt; kiểu của toán hạng ảnh hưởng so sánh số; `Test-Path` kiểm tra đường dẫn theo provider nhưng không bảo đảm lần đọc/ghi tiếp theo. Vì vậy hãy **validate → so sánh → kiểm tra thuộc tính → thực hiện thao tác thật → xử lý lỗi** thay vì tin vào một phép kiểm tra đơn lẻ.

**Ghi nhớ cuối bài:** Quote dữ liệu, so sánh đúng kiểu, phân biệt file với thư mục/symlink, và luôn coi file test là **ảnh chụp tại một thời điểm**. Khi các điều kiện được viết rõ, vòng lặp và nhánh phục hồi sẽ dễ đọc, dễ kiểm thử và an toàn hơn trong tự động hóa Bash/PowerShell.
