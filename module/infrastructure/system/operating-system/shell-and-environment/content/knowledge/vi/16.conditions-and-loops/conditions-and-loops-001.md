# Kiểm tra điều kiện trong shell kiểu POSIX

## 1. Điều kiện trong shell dựa trên trạng thái thực thi

Trong nhiều ngôn ngữ lập trình, `if` kiểm tra một biểu thức kiểu Boolean. Trong shell kiểu POSIX, `if` kiểm tra **mã trạng thái của một danh sách lệnh**: **0** nghĩa là thành công, **khác 0** nghĩa là không thành công hoặc một trường hợp đặc biệt do chương trình định nghĩa. Điều kiện có thể là một phép so sánh, một hàm hoặc một lệnh thật.

```sh
if true; then
    printf 'Nhanh then chay\n'
fi

if false; then
    printf 'Khong duoc in\n'
else
    printf 'Nhanh else chay\n'
fi
```

Các lệnh `true` và `false` trả trạng thái thành công/thất bại, không cần in ra một giá trị Boolean trên stdout.

Bài thuộc chương **Điều kiện và vòng lặp**, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Chủ đề giúp làm chủ dòng lệnh, đường dẫn, quoting, biến môi trường, luồng, pipeline và mã thoát khi viết script an toàn, dễ kiểm tra. Bài nhấn mạnh cú pháp **POSIX sh**, đồng thời đối chiếu Bash và PowerShell để tránh sao chép mã sai môi trường.

```mermaid
flowchart TD
    A["Thực hiện lệnh điều kiện"] --> B{"Mã thoát là 0?"}
    B -->|"Có"| C["Nhánh then"]
    B -->|"Không"| D["Nhánh elif / else"]
    C --> E["Tiếp tục thực thi"]
    D --> E
```

### 1.1. POSIX sh không đồng nghĩa Bash

Một script thường dùng shebang `#!/bin/sh` để chạy trong môi trường shell tương thích POSIX. Trên từng máy, `/bin/sh` có thể trỏ tới `dash`, Bash trong một cấu hình tương thích, hoặc shell khác. Vì vậy:

- Ưu tiên `if`, `test`, `[ ]`, `case`, `&&`, `||`, `while` và `until`.
- **Không dùng `[[ ... ]]`, `(( ... ))` hoặc `=~`** như các cú pháp điều kiện mặc định của POSIX sh; đây là phần mở rộng phổ biến ở Bash và các shell khác.
- Không suy rằng script chạy được bằng `bash script.sh` thì chắc chắn chạy được bằng `sh script.sh`.

## 2. Cấu trúc `if / elif / else / fi`

```sh
mode='preview'

if [ "$mode" = 'preview' ]; then
    printf 'Chi xem truoc\n'
elif [ "$mode" = 'apply' ]; then
    printf 'Nhanh apply (chua thay doi tep)\n'
else
    printf 'Che do khong ho tro\n' >&2
fi
```

- `if` bắt đầu một danh sách lệnh điều kiện.

- `then` chứa nhánh chạy nếu điều kiện có mã thoát **0**.

- `elif` thử điều kiện mới nếu các nhánh trước không được chọn.

- `else` là nhánh dự phòng; có thể bỏ.

- `fi` kết thúc khối điều kiện.

Dấu chấm phẩy trong `if [ ... ]; then` phân tách các phần cú pháp trên cùng một dòng. Có thể viết thành nhiều dòng mà không cần dấu `;` ngay trước `then`:

```sh
if [ "$mode" = 'preview' ]
then
    printf 'OK\n'
fi
```

### 2.1. Kiểm tra **lệnh thật** trực tiếp

```sh
# Chỉ chạy khi sample.log đã tồn tại:
if grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Tim thay chuoi ERROR\n'
fi
```

`grep` tự trả mã trạng thái. Không viết `if [ grep ... ]`: dấu `[` không phải ngoặc cú pháp để bao mọi lệnh, mà là **một lệnh test riêng**. Một số lệnh như `grep` có thể trả 1 khi không khớp và trả mã khác khi lỗi. Nếu cần phân biệt, phải xét trạng thái ở nhánh `else`.

## 3. `test` và `[ ]` là các lệnh kiểm tra

Trong POSIX sh, hai kiểu sau có ý nghĩa tương đương:

```sh
name='Lan'

if test "$name" = 'Lan'; then
    printf 'test: khop\n'
fi

if [ "$name" = 'Lan' ]; then
    printf 'bracket: khop\n'
fi
```

Lệnh `[` có **đối số đóng bắt buộc là `]`**, vì vậy phải có khoảng trắng:

```sh
# Dung:
[ "$name" = 'Lan' ]

# Sai: thieu khoang trang truoc ]
# [ "$name" = 'Lan']

# Sai: thieu khoang trang sau [
# ["$name" = 'Lan' ]
```

Trong shell, mỗi khoảng trắng hoặc ranh giới quote tác động tới **danh sách đối số**. Lệnh `test` phân tích đối số đó để thực hiện phép kiểm tra; nó không tự đọc một biểu thức Boolean bằng cú pháp giống JavaScript hay PowerShell.

| Cú pháp | Kết quả được kiểm tra |
| --- | --- |
| `[ -n "$value" ]` | Chuỗi không rỗng |
| `[ -z "$value" ]` | Chuỗi rỗng |
| `[ "$a" = "$b" ]` | Hai chuỗi bằng nhau |
| `[ "$a" != "$b" ]` | Hai chuỗi khác nhau |
| `[ "$n" -eq 5 ]` | Số nguyên bằng 5 |
| `[ "$n" -gt 5 ]` | Số nguyên lớn hơn 5 |
| `[ -f "$path" ]` | Tệp thường |
| `[ -d "$path" ]` | Thư mục |

Khi phép kiểm tra đúng, lệnh thường trả mã **0**; khi sai, thường trả **1**. Một biểu thức sai cú pháp có thể trả mã lỗi khác. Vì vậy, đừng nhầm “điều kiện không thỏa” với “cú pháp điều kiện hỏng”.

## 4. Kiểm tra chuỗi: quote biến và phân biệt rỗng/chưa đặt

```sh
actual='not ready'
expected='not ready'
empty_text=''

if [ "$actual" = "$expected" ]; then
    printf 'Chuoi khop\n'
fi

if [ -z "$empty_text" ]; then
    printf 'Chuoi rong\n'
fi

if [ "$actual" != 'failed' ]; then
    printf 'Khong phai failed\n'
fi
```

**Luôn quote các phép mở rộng biến dưới dạng một đối số** trong `[ ... ]` theo kiểu POSIX. Nếu bỏ quote, một giá trị có khoảng trắng có thể bị tách thành nhiều đối số, và wildcard như `*` có thể bị mở rộng theo tên tệp.

```sh
# Khong nen:
# [ $actual = 'not ready' ]
# [ -n $empty_text ]
```

Để so sánh chuỗi, dùng toán tử **`=`**, không dựa vào `==` (một phần mở rộng ở một số shell). POSIX `test` cũng không có một toán tử thứ tự từ điển `<`/`>` di động: ở ngoài quote, hai ký tự ấy còn là cú pháp chuyển hướng shell.

### 4.1. Biến chưa đặt và `set -u`

Nếu script bật `set -u` (*nounset*), đọc biến chưa được gán bằng `"$value"` có thể gây lỗi. Mở rộng POSIX `${value-}` cung cấp chuỗi rỗng nếu biến chưa đặt:

```sh
unset optional
value=${optional-}

if [ -z "$value" ]; then
    printf 'Khong co noi dung\n'
fi
```

Khi cần biết một biến đã được đặt hay chưa **kể cả nếu giá trị là chuỗi rỗng**, dùng mở rộng `${optional+x}`:

```sh
if [ "${optional+x}" = 'x' ]; then
    printf 'Bien da duoc dat\n'
else
    printf 'Bien chua duoc dat\n'
fi
```

| Cú pháp | Nếu chưa đặt | Nếu đã đặt nhưng rỗng |
| --- | --- | --- |
| `${var-default}` | `default` | Chuỗi rỗng |
| `${var:-default}` | `default` | `default` |
| `${var+x}` | Chuỗi rỗng | `x` |
| `${var:+x}` | Chuỗi rỗng | Chuỗi rỗng |

Lưu ý `-z` chỉ kiểm tra **độ dài chuỗi**, không tự xác định người dùng có thật sự truyền tham số hay biến còn chưa đặt.

## 5. So sánh số nguyên: đừng nhầm với so sánh chuỗi

Các toán tử số nguyên của POSIX `test`:

| Toán tử | Ý nghĩa |
| --- | --- |
| `-eq` | Bằng |
| `-ne` | Khác |
| `-gt` | Lớn hơn |
| `-ge` | Lớn hơn hoặc bằng |
| `-lt` | Nhỏ hơn |
| `-le` | Nhỏ hơn hoặc bằng |

Ví dụ:

```sh
retry_count=3

if [ "$retry_count" -ge 3 ]; then
    printf 'Da dat nguong retry\n'
fi

if [ "$retry_count" -ne 0 ]; then
    printf 'Da co lan thu lai\n'
fi
```

`=` kiểm tra **hai chuỗi có cùng ký tự hay không**; `-eq` kiểm tra **hai số nguyên có bằng nhau hay không**. Chẳng hạn `'08'` và `'8'` khác chuỗi, nhưng có thể biểu diễn cùng một giá trị số trong ngữ cảnh so sánh số của một triển khai `test`.

### 5.1. Kiểm tra định dạng trước khi so sánh

Nếu `count` đến từ tham số dòng lệnh, cần kiểm tra rỗng, ký tự lạ và miền giá trị thay vì để `test` nhận `abc` hoặc `12x` làm số:

```sh
#!/bin/sh

count=${1-}
case $count in
    ''|*[!0-9]*)
        printf 'ERROR: count phai la so nguyen khong am\n' >&2
        exit 2
        ;;
esac

if [ "$count" -gt 10 ]; then
    printf 'Count vuot 10\n'
else
    printf 'Count nam trong khoang 0..10\n'
fi
```

Biểu thức mẫu `*[!0-9]*` trong `case` kiểm tra chuỗi có **ít nhất một ký tự không phải chữ số 0–9**. Đây là một chính sách xác thực **số nguyên không âm**, nên chủ ý từ chối dấu `+` hoặc `-`. Để chấp nhận số âm, cần một chính sách khác.

Chuỗi toàn chữ số vẫn có thể **quá lớn** so với số nguyên mà `test` xử lý được, vì vậy ứng dụng thật có thể cần giới hạn độ dài và khoảng giá trị. Đừng dùng một biểu thức số học phức tạp với dữ liệu chưa xác thực làm “bộ lọc đầu vào”.

Ví dụ có `exit` nên hãy lưu vào tệp script và gọi `sh ./script.sh ...`; không dán trực tiếp vào terminal nếu bạn không muốn kết thúc shell tương tác.

### 5.2. Số học POSIX với `$((...))`

POSIX shell hỗ trợ **arithmetic expansion**:

```sh
attempt=2
attempt=$((attempt + 1))
printf 'Attempt=%s\n' "$attempt"
```

Đây là cách tính toán một giá trị trong script, **khác** cú pháp `(( attempt++ ))` của Bash khi dùng như một lệnh điều kiện. Với dữ liệu số bên ngoài, vẫn phải kiểm tra định dạng và phạm vi; một số biểu diễn có số 0 đầu chuỗi hoặc giá trị lớn có thể có ngữ nghĩa phụ thuộc môi trường và gây lỗi số học.

## 6. Kiểm tra tệp và thư mục

Shell thường cần quyết định nên đọc hay bỏ qua một đường dẫn. Các toán tử POSIX phổ biến:

| Kiểm tra | Mục đích |
| --- | --- |
| `[ -f "$path" ]` | Đường dẫn tham chiếu tới tệp thường |
| `[ -d "$path" ]` | Đường dẫn tham chiếu tới thư mục |
| `[ -r "$path" ]` | Kiểm tra quyền đọc theo ngữ cảnh thực thi |
| `[ -w "$path" ]` | Kiểm tra quyền ghi theo ngữ cảnh thực thi |
| `[ -x "$path" ]` | Kiểm tra quyền thực thi/tìm kiếm tùy loại đối tượng |
| `[ -s "$path" ]` | Tệp tồn tại và có kích thước lớn hơn 0 theo ngữ nghĩa kiểm tra |

Ví dụ kiểm tra đường dẫn:

```sh
input='records.txt'

if [ -f "$input" ] && [ -r "$input" ]; then
    printf 'Co the thu doc tep: %s\n' "$input"
else
    printf 'Khong tim thay tep thuong co the doc: %s\n' "$input" >&2
fi
```

Dùng quote quanh `"$input"` để đường dẫn chứa dấu cách, wildcard hoặc ký tự đặc biệt vẫn là **một đối số**. Kết hợp nhiều phép kiểm tra bằng `&&` của shell thay vì nối các toán tử test mơ hồ.

### 6.1. Kiểm tra đường dẫn không đảm bảo thao tác sau luôn thành công

Giữa thời điểm `[ -r "$input" ]` và lúc một công cụ thật mở tệp, tệp có thể bị thay đổi, đổi quyền hoặc bị xóa. Đây là rủi ro *time-of-check to time-of-use* (**TOCTOU**). Một kiểm tra thành công chỉ giúp lựa chọn nhánh, không phải giấy bảo đảm.

Vì vậy cần **kiểm tra mã thoát của chính thao tác đọc/ghi**:

```sh
if cat < "$input"; then
    printf 'Doc tep thanh cong\n' >&2
else
    read_status=$?
    printf 'Doc tep that bai, status=%s\n' "$read_status" >&2
fi
```

Lưu ý phần `else` lấy `$?` **ngay trước khi in log**, để không bị thay đổi bởi lệnh `printf`. Cách viết `cat < "$input"` còn giúp shell tự mở tệp làm stdin; nếu không thể thiết lập chuyển hướng thì lệnh có thể không được chạy.

### 6.2. Symlink, thư mục và quyền hiệu lực

Nhiều phép kiểm tra tệp làm việc trên đối tượng mà đường dẫn trỏ tới, kể cả sau khi theo liên kết tượng trưng; một liên kết gãy có thể không thỏa `-f` hoặc `-d`. Quyền truy cập còn phụ thuộc tài khoản thực thi, nhóm, ACL, mount và cơ chế bảo mật khác. Đừng dựa vào `-r`/`-w` để kết luận người dùng hay tiến trình chắc chắn có thể làm mọi thao tác mong muốn.

Đối với script chạy với quyền cao, cần thêm kiểm tra **mức tin cậy của thư mục/đường dẫn và loại thao tác**, không chỉ biết đường dẫn có tồn tại.

## 7. `case`: kiểm tra nhiều giá trị và mẫu ký tự di động

Khi so khớp một biến với nhiều giá trị hoặc một mẫu đơn giản, `case` thường dễ đọc và an toàn hơn nhiều lần `[ ... ]`.

```sh
mode=${1-preview}

case $mode in
    preview)
        printf 'Chi xem truoc\n'
        ;;
    verify|check)
        printf 'Chi kiem tra\n'
        ;;
    apply)
        printf 'Che do thuc hien (vi du khong sua du lieu)\n'
        ;;
    *)
        printf 'Che do khong ho tro: %s\n' "$mode" >&2
        exit 2
        ;;
esac
```

Trong mẫu `verify|check)`, dấu `|` phân cách **hai nhánh mẫu** của cùng một điều kiện `case`, không phải pipeline. Mẫu `*` khớp với các giá trị còn lại. `;;` kết thúc nhánh, `esac` đóng cấu trúc.

Các mẫu của `case` dùng ngôn ngữ **shell pattern**, không phải regex. Ví dụ:

```sh
filename='worker.log'

case $filename in
    *.log) printf 'Tep log\n' ;;
    *.csv) printf 'Tep CSV\n' ;;
    *)     printf 'Dinh dang khac\n' ;;
esac
```

Trong `*.log`, dấu `*` là phần của mẫu `case`, không phải lệnh liệt kê các file trên đĩa. Tương tự, `case $value in ...` so khớp **giá trị chuỗi** chứ không tự kiểm tra tệp có tồn tại.

### 7.1. Dùng `case` để xác thực một tập giá trị cố định

```sh
environment=${APP_ENV-development}

case $environment in
    development|staging|production)
        printf 'Environment hop le: %s\n' "$environment"
        ;;
    *)
        printf 'Environment khong hop le\n' >&2
        exit 2
        ;;
esac
```

Đây là **kiểm tra danh sách cho phép** (*allowlist*) hữu ích trước khi script chọn cấu hình, thư mục hoặc dịch vụ. Không thay đoạn `case` bằng việc ghép giá trị môi trường trực tiếp vào chuỗi lệnh rồi gọi `eval`.

## 8. Ghép điều kiện bằng `&&`, `||` và `!`

Trong shell POSIX, `&&` và `||` là các **toán tử điều khiển danh sách lệnh** dựa trên trạng thái thực thi:

- `A && B`: chỉ chạy `B` nếu `A` thành công.
- `A || B`: chỉ chạy `B` nếu `A` không thành công.
- `! A`: đảo trạng thái thành công/thất bại của pipeline hoặc danh sách tương ứng theo ngữ cảnh.

Ví dụ:

```sh
value='ready'

[ "$value" = 'ready' ] && printf 'Ready\n'
[ "$value" = 'failed' ] || printf 'Khong phai failed\n'
```

Khi cần nhiều điều kiện trong `if`, viết:

```sh
path='records.txt'

if [ -f "$path" ] && [ -r "$path" ]; then
    printf 'Co the thu doc records.txt\n'
else
    printf 'Tep khong dap ung dieu kien\n' >&2
fi
```

### 8.1. Vì sao không nên dùng `-a`/`-o` trong `test`?

`test` ở các môi trường khác nhau có những trường hợp mơ hồ khi kết hợp `-a` (*AND*) và `-o` (*OR*) với số lượng và nội dung đối số biến thiên. Để tránh lỗi khả năng di động, **đừng viết**:

```sh
# De tranh:
# [ -f "$path" -a -r "$path" ]
# [ "$a" = x -o "$a" = y ]
```

Thay bằng `[ -f "$path" ] && [ -r "$path" ]` hoặc `case`. Cách này dùng **ngữ nghĩa AND/OR của shell**, thay vì phụ thuộc độ ưu tiên và cách phân tích đối số của lệnh `test`.

### 8.2. `&&` và `||` có cùng mức ưu tiên trong POSIX shell

Trong danh sách lệnh POSIX, `&&` và `||` được đánh giá theo **thứ tự trái sang phải**, không phải `&&` luôn ưu tiên cao hơn `||` như trong nhiều ngôn ngữ lập trình.

```sh
true || false && printf 'Dong nay van duoc in\n'
```

Ở đây, `true || false` thành công, nên phần `&& printf ...` vẫn được chạy. Nếu mục đích là điều kiện phức hợp, hãy dùng **các khối `if` lồng nhau** hoặc nhóm lệnh với ngữ nghĩa đã kiểm chứng, thay vì dựa trên trực giác từ ngôn ngữ khác.

### 8.3. Đảo trạng thái có thể làm mất mã lỗi gốc

```sh
if ! grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Khong khop hoac gap loi\n' >&2
fi
```

Ở đây, nhánh `then` chạy khi trạng thái của `grep` khác 0. Nhưng điều đó có thể là **không khớp** hoặc **lỗi đọc**, và toán tử `!` làm giá trị mã đã bị đảo. Nếu muốn phân biệt chính xác, viết:

```sh
if grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Co ket qua khop\n'
else
    grep_status=$?
    if [ "$grep_status" -eq 1 ]; then
        printf 'Khong tim thay\n'
    else
        printf 'Grep loi: %s\n' "$grep_status" >&2
    fi
fi
```

Điều kiện trên phù hợp với quy ước mã thoát `grep` thông dụng. Khi cần tự động hóa trên nhiều hệ thống, xác minh tài liệu của phiên bản `grep` đang sử dụng.

## 9. Kiểm tra trạng thái lệnh, hàm và `return`

Trong POSIX sh, một hàm shell có thể trả **mã trạng thái** thông qua `return`. Đây là cách làm cho `if` kiểm tra một thao tác có nhiều bước:

```sh
check_mode() {
    case $1 in
        preview|verify) return 0 ;;
        *)              return 2 ;;
    esac
}

if check_mode 'preview'; then
    printf 'Che do duoc cho phep\n'
else
    status=$?
    printf 'Khong hop le, ma=%s\n' "$status" >&2
fi
```

- Mẫu định nghĩa hàm `check_mode() { ...; }` là cú pháp POSIX. Không dùng từ khóa `function` như một yêu cầu của POSIX.

- `return N` kết thúc hàm và cho caller mã `N`; `exit N` kết thúc script/shell hiện tại. Không đặt `exit` vô điều kiện trong hàm thư viện có thể được dùng lại bởi một shell khác.

- Biến đặt trong hàm POSIX không mặc định có phạm vi cục bộ như ở nhiều ngôn ngữ. `local` rất phổ biến trong Bash nhưng không phải tiện ích di động bắt buộc của POSIX sh; hãy tránh ghi đè biến của caller nếu có thể.

### 9.1. Trạng thái cuối cùng của một khối `if` có thể gây bất ngờ

Một khối `if` là **cấu trúc lệnh có trạng thái riêng**. Khi không có điều kiện nào đúng và không có `else`, trạng thái của toàn bộ cấu trúc là **0** theo POSIX:

```sh
if false; then
    printf 'Khong chay\n'
fi

printf 'Trang thai cua if: %s\n' "$?"
```

Điều này không có nghĩa lệnh `false` đã thành công. Nó có nghĩa **cấu trúc `if` hoàn thành mà không chọn nhánh**. Nếu viết một hàm kiểm tra rồi để `if` không có nhánh `else` làm lệnh cuối cùng, bạn có thể vô tình trả 0.

Vì vậy, với hàm có hợp đồng “kiểm tra đúng/sai”, hãy dùng `return 0`/`return N` rõ ràng tại các điểm cần thiết thay vì suy mã lỗi từ một chuỗi các câu lệnh.

### 9.2. Lưu `$?` trước khi ghi log

```sh
if grep -q -e 'ERROR' < 'sample.log'; then
    printf 'Da tim thay\n'
else
    original_status=$?
    printf 'Grep returned %s\n' "$original_status" >&2
fi
```

Mỗi lệnh tiếp theo có thể thay trạng thái mà `$?` phản ánh. Lưu `original_status=$?` ở **đầu nhánh else**; đừng in log trước rồi mới hỏi mã của `grep`.

## 10. Điều kiện của vòng lặp `while` và `until`

Trong POSIX shell, `while` lặp lại **khi danh sách lệnh điều kiện trả 0**. `until` lặp lại **khi danh sách lệnh điều kiện chưa trả 0**:

```sh
counter=0

while [ "$counter" -lt 3 ]; do
    counter=$((counter + 1))
    printf 'While: %s\n' "$counter"
done
```

Kết quả lần lượt là `While: 1`, `While: 2`, `While: 3`. Khi `counter` đạt 3, `[ "$counter" -lt 3 ]` trở thành sai và vòng lặp kết thúc.

Tương tự với `until`:

```sh
attempt=0

until [ "$attempt" -ge 3 ]; do
    attempt=$((attempt + 1))
    printf 'Until: %s\n' "$attempt"
done
```

Vòng này chạy khi `attempt < 3` và dừng khi điều kiện `[ "$attempt" -ge 3 ]` đúng. Cả hai ví dụ đều **có điều kiện dừng rõ ràng**; đừng tạo retry vô hạn trong script tự động hóa nếu chưa có chính sách giới hạn thời gian hoặc số lần thử.

### 10.1. Đọc từng dòng: `read` làm điều kiện

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

- `read -r` giữ nguyên gạch chéo ngược của dữ liệu thay vì coi chúng là escape của `read`.

- `IFS=` giúp giữ khoảng trắng đầu/cuối trong dòng.

- Vế `|| [ -n "$line" ]` giúp xử lý dòng cuối có nội dung **nhưng không có newline kết thúc**.

- Chuyển hướng `< 'input.txt'` gắn stdin của cả vòng lặp với tệp; tệp phải tồn tại và có quyền đọc.

Trong dữ liệu cần bảo toàn byte NUL hoặc dữ liệu nhị phân, đọc theo dòng không phù hợp; cần dùng định dạng/protocol và công cụ khác.

### 10.2. Tránh mất biến do vòng lặp nằm trong pipeline

```sh
count=0

printf 'one\ntwo\n' |
while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count in caller may remain: %s\n' "$count"
```

Ở nhiều shell POSIX, vòng `while` bên phải pipe chạy trong một môi trường subshell; biến `count` bên trong **không tự cập nhật** biến của shell cha. Ngữ nghĩa môi trường của các phần pipeline có thể có khác biệt được chuẩn/triển khai cho phép, nên không viết script di động dựa vào việc cập nhật biến sau pipeline theo một cách cụ thể.

Nếu dữ liệu đã ở trong tệp, dùng `done < 'input.txt'` như ở ví dụ trước để tránh tạo pipeline chỉ nhằm đọc file. Khi cần đếm từ nguồn stream, hãy chọn cấu trúc xử lý/trao đổi kết quả được thiết kế rõ ràng.

### 10.3. `for` duyệt đối số, `if` kiểm tra từng giá trị

```sh
for item in "$@"; do
    if [ -n "$item" ]; then
        printf 'Non-empty arg=<%s>\n' "$item"
    else
        printf 'Found empty arg\n' >&2
    fi
done
```

- `"$@"` giữ riêng từng đối số dòng lệnh, kể cả đối số rỗng và tên có khoảng trắng.

- Không dùng `for item in $@` nếu muốn giữ nguyên ranh giới; bỏ quote có thể gây word splitting và filename expansion.

- Các phép kiểm tra `[ -n "$item" ]` chạy trên từng giá trị, không dựa vào việc tên file có dấu cách hay ký tự glob.

## 11. Pipeline, `!` và giới hạn của POSIX sh

Trong shell POSIX, một pipeline thông thường trả **trạng thái công đoạn cuối**. Lỗi ở công đoạn trước có thể bị che:

```sh
false | true
status=$?
printf 'Pipeline status=%s\n' "$status"
```

Trạng thái thường là **0**, mặc dù `false` đã trả 1. Bash có các tính năng như `set -o pipefail` và mảng `PIPESTATUS` để quan sát nhiều công đoạn, nhưng **đây không phải cú pháp POSIX sh bảo đảm có ở mọi hệ thống**.

### 11.1. Đừng suy rằng “pipeline có dữ liệu” nghĩa là thành công

Một producer có thể xuất dữ liệu một phần rồi lỗi; consumer vẫn đọc được phần đã có và thành công. Khi cần báo lỗi chính xác cho caller:

1. Kiểm tra trạng thái của producer **riêng biệt** nếu nó là bước bắt buộc.
2. Kiểm tra trạng thái consumer theo hợp đồng riêng.
3. Chỉ dùng dữ liệu đầu ra khi đã xác nhận đầy đủ/đúng định dạng.
4. Nếu phải lưu dữ liệu trung gian, dùng vùng staging có quyền an toàn và chính sách ghi đè rõ.

Chuyển hướng stderr riêng giúp stdout sạch cho máy đọc, nhưng **không tự đổi mã pipeline**. Tương tự, việc nối `tee` vào cuối pipeline có thể làm trạng thái cuối phản ánh chính `tee` chứ không phải producer.

### 11.2. Đừng coi mọi mã khác 0 là cùng một loại lỗi

`grep` thường có ba tình huống:

- **0**: tìm được dòng khớp.
- **1**: không có dòng khớp.
- **Mã khác**: có lỗi theo hợp đồng công cụ triển khai.

Tình huống “không tìm thấy” có thể hoàn toàn hợp lệ trong một tác vụ tìm kiếm, nhưng lại là lỗi nghiệp vụ nếu yêu cầu phải tìm thấy ít nhất một dòng. Thiết kế điều kiện phải bám **ngữ nghĩa công việc**, không chỉ có một nhánh “mọi lỗi đều giống nhau”.

## 12. Dùng điều kiện để xử lý lỗi mà không che trạng thái

Một mẫu script POSIX cần trả mã cho chương trình gọi nên dùng cấu trúc rõ ràng:

```sh
#!/bin/sh

if some_required_command; then
    printf 'Buoc bat buoc thanh cong\n' >&2
else
    child_status=$?
    printf 'Buoc bat buoc that bai: %s\n' "$child_status" >&2
    exit "$child_status"
fi
```

Trong ví dụ, `some_required_command` là tên **tượng trưng**; phải thay bằng lệnh đáng tin có thật trước khi chạy. Điểm cốt lõi là **lưu `$?` trước khi in log** và `exit "$child_status"` nếu hợp đồng yêu cầu truyền nguyên mã của lệnh con.

### 12.1. Vì sao `set -e` không thể thay mọi `if`?

`set -e` có thể làm shell kết thúc khi một số lệnh thất bại, nhưng các ngoại lệ và quy tắc phụ thuộc ngữ cảnh `if`, `while`, `until`, `&&`/`||`, pipeline và một số cấu trúc con. Dựa vào `set -e` thay cho việc xác định rõ **lỗi nào cần xử lý, lỗi nào có thể chấp nhận và mã nào phải trả** là một chiến lược mong manh.

Khi dùng `grep` với trường hợp “không khớp” có ý nghĩa bình thường, hãy đưa nó vào `if` hoặc xử lý mã cụ thể. Không thêm `|| true` tùy tiện để xóa lỗi của một bước bắt buộc.

### 12.2. Điều kiện có nhiều lệnh

```sh
if
    [ -n "$HOME" ] &&
    [ -d "$HOME" ]
then
    printf 'HOME la duong dan thu muc khong rong\n'
else
    printf 'HOME khong thoa dieu kien\n' >&2
fi
```

Ở đây, kết quả điều kiện là trạng thái của danh sách `[ -n "$HOME" ] && [ -d "$HOME" ]`. Nếu có nguy cơ `HOME` chưa đặt và script bật `set -u`, hãy dùng một giá trị trung gian an toàn như `home_path=${HOME-}` rồi kiểm tra `"$home_path"`.

Tách điều kiện thành nhiều dòng có thể làm code dễ đọc hơn, nhưng **ngữ nghĩa thành công/thất bại vẫn là mã thoát của các lệnh được chạy**, không phải một phép Boolean mới.

## 13. Đối chiếu POSIX sh với Bash và PowerShell

Trong môi trường dòng lệnh đa nền tảng, một cú pháp kiểm tra điều kiện có thể hoạt động trên Bash nhưng lỗi khi chạy bằng `sh` hoặc PowerShell.

| Mục đích | POSIX `sh` | Bash (có phần mở rộng) | PowerShell |
| --- | --- | --- | --- |
| So sánh hai chuỗi | `[ "$a" = "$b" ]` | `[ ... ]` hoặc `[[ $a == $b ]]` | `$a -eq $b` |
| Chuỗi rỗng | `[ -z "$a" ]` | `[ -z "$a" ]` hoặc `[[ -z $a ]]` | `[string]::IsNullOrEmpty($a)` |
| Số lớn hơn 5 | `[ "$n" -gt 5 ]` | `[ "$n" -gt 5 ]` hoặc `(( n > 5 ))` | `$n -gt 5` |
| Tệp thường tồn tại | `[ -f "$path" ]` | `[ -f "$path" ]` / `[[ -f $path ]]` | `Test-Path -LiteralPath $path -PathType Leaf` |
| Ghép điều kiện | `[ ... ] && [ ... ]` | Có thể dùng `[[ A && B ]]` | `(A) -and (B)` |
| Kiểm tra một lệnh | `if command; then` | Giống POSIX | Kiểm tra `$?`, kết quả cmdlet hoặc lỗi theo ngữ cảnh |
| Nhiều giá trị định trước | `case ... in ... esac` | `case` hoặc cú pháp khác | `switch` |

### 13.1. `[[ ... ]]` không phải cú pháp bắt buộc của POSIX

Trong Bash, có thể gặp:

```bash
name='report.log'
if [[ $name == *.log ]]; then
    printf 'Bash: file log\n'
fi
```

Trong script POSIX, dùng `case` để so khớp mẫu:

```sh
name='report.log'
case $name in
    *.log) printf 'POSIX: file log\n' ;;
    *)     printf 'Dinh dang khac\n' ;;
esac
```

Không chuyển nguyên `[[ $name == *.log ]]` sang tệp chạy bằng `/bin/sh` rồi giả định nó sẽ được hiểu đúng.

### 13.2. PowerShell dùng toán tử khác và có quy tắc so chuỗi riêng

```powershell
$name = 'ready'
$count = 3

if ($name -eq 'ready' -and $count -ge 2) {
    Write-Output 'PowerShell: dieu kien dung'
}
```

PowerShell không dùng dấu `[ ... ]` làm lệnh kiểm tra POSIX; dấu ngoặc vuông trong PowerShell thường liên quan kiểu hoặc cú pháp khác. Các toán tử `-eq`/`-gt` là **toán tử biểu thức** của PowerShell, trong khi trong POSIX `sh` chúng là đối số của lệnh `test`.

Đặc biệt, so sánh chuỗi `-eq` trong PowerShell thường **không phân biệt chữ hoa/chữ thường** theo mặc định; dùng `-ceq` khi cần phân biệt. So sánh chuỗi bằng `[ "$a" = "$b" ]` trong POSIX sh là so khớp ký tự theo quy tắc của shell, không mặc nhiên giống PowerShell.

### 13.3. Điều kiện về tệp cần hiểu đúng đối tượng

```powershell
$path = './records.txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'Duong dan Leaf ton tai'
}
```

- `-LiteralPath` ngăn việc PowerShell diễn giải wildcard trong đường dẫn ở vị trí này.

- `-PathType Leaf` kiểm tra đường dẫn tham chiếu tới đối tượng kiểu leaf theo cách của provider; nó không đồng nghĩa mọi thuộc tính và quyền truy cập của `-f` trên mọi hệ POSIX.

- Dù kiểm tra thành công, thao tác đọc/ghi tiếp theo vẫn có thể thất bại vì quyền, thay đổi trạng thái tệp hoặc điều kiện hệ thống khác.

## 14. Ví dụ script POSIX hoàn chỉnh: kiểm tra một bản ghi trong tệp

Yêu cầu: nhận đúng **hai đối số** `INPUT_FILE` và `TEXT`. Script cần kiểm tra tệp đầu vào là tệp thường có thể đọc, từ chối chuỗi tìm kiếm rỗng, rồi tìm **chuỗi literal** bằng `grep -F`. Kết quả phải có **mã thoát rõ ràng** để chương trình gọi xử lý:

| Mã của script | Ý nghĩa |
| --- | --- |
| `0` | Tìm thấy chuỗi literal trong tệp |
| `1` | Không tìm thấy chuỗi |
| `2` | Gọi script sai hoặc chuỗi tìm kiếm rỗng |
| `3` | Không thể đọc đầu vào hoặc lỗi tìm kiếm |

Lưu mã sau thành `check-record.sh`:

```sh
#!/bin/sh

usage() {
    printf 'Cach dung: %s INPUT_FILE TEXT\n' "$0" >&2
}

if [ "$#" -ne 2 ]; then
    usage
    exit 2
fi

input_file=$1
needle=$2

if [ -z "$needle" ]; then
    printf 'ERROR: TEXT khong duoc rong\n' >&2
    usage
    exit 2
fi

if [ ! -f "$input_file" ] || [ ! -r "$input_file" ]; then
    printf 'ERROR: khong doc duoc tep thuong: %s\n' "$input_file" >&2
    exit 3
fi

if grep -F -q -e "$needle" < "$input_file"; then
    printf 'MATCH: %s\n' "$needle"
    exit 0
else
    grep_status=$?
    if [ "$grep_status" -eq 1 ]; then
        printf 'NO MATCH: %s\n' "$needle"
        exit 1
    fi

    printf 'ERROR: grep status=%s\n' "$grep_status" >&2
    exit 3
fi
```

**Diễn giải lần lượt:**

1. `[ "$#" -ne 2 ]` kiểm tra số đối số ngay đầu, tránh đọc tham số chưa có.
2. `[ -z "$needle" ]` kiểm tra chuỗi tìm kiếm rỗng theo chính sách của bài.
3. `[ ! -f "$input_file" ] || [ ! -r "$input_file" ]` kiểm tra loại tệp và quyền đọc. Dấu `!` ở đây là **đối số của lệnh `[`** trong cách dùng POSIX hợp lệ với một phép test, khác với `! command` đảo trạng thái một pipeline.
4. `grep -F` hiểu `TEXT` như chuỗi literal, không phải regex. `-e "$needle"` chỉ định mẫu rõ ràng, kể cả khi chuỗi bắt đầu bằng dấu `-`.
5. `< "$input_file"` cho `grep` đọc dữ liệu từ stdin, tránh việc đường dẫn bắt đầu bằng dấu `-` bị hiểu là một tùy chọn dòng lệnh.
6. Nhánh `else` lưu `grep_status=$?` **ngay khi grep trả về**, trước khi ghi log.
7. Script chủ động `exit 0/1/2/3`, tạo hợp đồng trạng thái cho caller.

Các phép kiểm tra tệp trước đó không loại bỏ hoàn toàn tình huống tệp bị thay đổi giữa kiểm tra và lúc đọc. `grep -q` có thể dừng khi đã tìm được kết quả phù hợp; nó **không phải** cơ chế xác nhận toàn bộ tệp đã được đọc đầy đủ. Nếu hợp đồng yêu cầu đọc/kiểm tra mọi dòng, phải thiết kế một quy trình khác.

### 14.1. Thử với dữ liệu không quan trọng

Trong thư mục thử nghiệm, tạo tệp mẫu:

```sh
printf 'INFO boot\nERROR retry\nINFO done\n' > 'sample.log'
```

**Lệnh trên tạo hoặc ghi đè `sample.log`.** Chỉ chạy khi tệp đó không chứa dữ liệu cần giữ.

Sau đó kiểm tra:

```sh
sh ./check-record.sh 'sample.log' 'ERROR'
status=$?
printf 'Caller nhan status=%s\n' "$status"

sh ./check-record.sh 'sample.log' 'MISSING'
status=$?
printf 'Caller nhan status=%s\n' "$status"
```

Lời gọi đầu dự kiến trả **0**, lời gọi sau trả **1**. Để kiểm tra lỗi sử dụng, gọi `sh ./check-record.sh 'sample.log'` thiếu đối số; script trả **2**. Với đường dẫn không có tệp thường, script dự kiến trả **3**.

### 14.2. Chuyển stdout/stderr không đổi ý nghĩa điều kiện

```sh
sh ./check-record.sh 'sample.log' 'MISSING' \
    > 'result.log' 2> 'diagnostic.log'
status=$?
printf 'Trang thai: %s\n' "$status"
```

Việc chuyển hướng ghi stdout và stderr vào tệp riêng **không tự biến không khớp thành thành công**. Bên gọi vẫn nhận 1 theo hợp đồng script. Cẩn thận: `>` và `2>` có thể tạo/cắt ngắn tệp. Nếu chuyển hướng thất bại, mã quan sát có thể đến từ **lỗi thiết lập chuyển hướng**, không phải logic tìm kiếm.

## 15. Lỗi thường gặp khi kiểm tra điều kiện POSIX

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `[: missing ]` hoặc lỗi tương tự | Dấu `]` không đứng thành đối số riêng | Viết `[ "$x" = y ]`, đủ khoảng trắng |
| `[: too many arguments` | Biến không quote bị tách từ hoặc mở rộng glob | Dùng `"$value"` trong `[ ... ]` |
| Shell báo `[[: not found` | Chạy cú pháp Bash bằng `/bin/sh` không hỗ trợ `[[` | Dùng `[ ]`/`case` POSIX hoặc thay shebang phù hợp nếu thực sự dùng Bash |
| Điều kiện chuỗi không hoạt động | Dùng `==` hay so thứ tự chuỗi kiểu Bash | Dùng `=`/`!=`; dùng `case` cho mẫu |
| `integer expression expected` | Biến chưa phải số nguyên hợp lệ | Xác thực dữ liệu bằng `case` trước khi dùng `-gt`/`-eq` |
| Tên đường dẫn có khoảng trắng bị tách | Thiếu quote quanh biến đường dẫn | Viết `[ -f "$path" ]`, quote tại mọi vị trí cần một đối số |
| `if [ command ]` chọn sai nhánh | `[` không thực thi `command`, mà kiểm tra chuỗi đối số | Viết `if command; then` |
| `-a`/`-o` cho kết quả khác giữa shell | Cú pháp/độ ưu tiên mơ hồ của `test` | Tách thành `[ ... ] && [ ... ]` hoặc `case` |
| `if ! command` nhưng mất mã lỗi gốc | `!` đảo trạng thái | Dùng `if command; then ... else status=$?; ... fi` |
| `grep` không khớp bị coi là lỗi I/O | Mã 1 mang nghĩa “không tìm thấy” | Phân biệt mã theo tài liệu tiện ích |
| Lỗi producer không khiến pipeline lỗi | POSIX pipeline thường trả trạng thái lệnh cuối | Thiết kế kiểm tra công đoạn riêng; không giả định có `pipefail` |
| Biến đếm ngoài `while` vẫn là 0 | Vòng nhận pipeline có thể chạy trong subshell | Dùng `done < file` hoặc cấu trúc trao đổi kết quả rõ ràng |
| Kiểm tra `-r` đúng mà đọc vẫn lỗi | Tệp/quyền thay đổi giữa kiểm tra và sử dụng | Kiểm tra mã của thao tác đọc thật |
| Đang dùng `set -u` thì script lỗi ở biến chưa đặt | Mở rộng biến chưa đặt trực tiếp | Dùng `${var-}` khi biến có thể vắng mặt |
| PowerShell xử lý biểu thức khác kỳ vọng | Dùng cú pháp POSIX/khác quy tắc so sánh chuỗi | Dùng `if (...)` và toán tử PowerShell đúng |

### 15.1. Cách chẩn đoán một điều kiện sai

1. **Đúng shell chưa?** `sh`, `dash`, Bash hay PowerShell? Xem shebang và cách chương trình gọi thực tế.
2. **Lệnh điều kiện có thật không?** `if command` khác `if [ command ]`.
3. **Có đủ khoảng trắng quanh `[`, toán tử và `]` không?**
4. **Giá trị biến thực tế là gì?** Rỗng, chưa đặt, chứa dấu cách, wildcard, newline hay đường dẫn bắt đầu bằng `-`?
5. **Đang kiểm tra chuỗi, số hay đường dẫn?** Chọn toán tử và cách xác thực phù hợp.
6. **Trạng thái nào đang được đọc?** Có lệnh log chạy giữa công đoạn cần kiểm tra và `$?` không?
7. **Có pipeline hay subshell không?** Trạng thái và phạm vi biến có thể khác trực giác.
8. **Lỗi cú pháp, điều kiện sai hay lỗi ứng dụng?** Đừng gộp tất cả vào một thông báo “không thỏa điều kiện”.

Với thông tin có thể chứa bí mật, **không in toàn bộ biến môi trường hoặc đối số nhạy cảm** chỉ để gỡ lỗi điều kiện. Hãy log có chọn lọc và che giá trị cần bảo vệ.

## 16. Bài tập thực hành và đáp án

### Bài tập A — Một điều kiện đúng là mã nào?

```sh
if false; then
    printf 'A\n'
else
    printf 'B\n'
fi
```

**Đáp án:** in `B`. Lệnh `false` trả mã khác 0, khiến nhánh `else` chạy. `if` kiểm tra trạng thái, không đọc stdout từ `false`.

### Bài tập B — Vì sao phải có khoảng trắng?

```sh
name='Lan'
# Dòng sai:
# [ "$name" = 'Lan']
```

**Đáp án:** trong `[ ... ]`, dấu `]` phải là một đối số riêng. Viết `[ "$name" = 'Lan' ]`. Dòng sai có thể báo lỗi thiếu dấu đóng, vì chuỗi `Lan]` là một đối số chứ không phải `Lan` và `]`.

### Bài tập C — Chuỗi rỗng và biến chưa đặt

```sh
unset key
if [ -z "${key-}" ]; then
    printf 'Empty or unset\n'
fi
```

**Đáp án:** in `Empty or unset`. Dạng `${key-}` cho chuỗi rỗng khi biến chưa đặt. Nếu muốn phân biệt **chưa đặt** với **đã đặt nhưng rỗng**, kiểm tra `${key+x}`.

### Bài tập D — Chuỗi khác số

```sh
value='08'

if [ "$value" = '8' ]; then
    printf 'Equal strings\n'
else
    printf 'Different strings\n'
fi
```

**Đáp án:** in `Different strings` vì hai chuỗi có ký tự khác nhau. Khi muốn so số nguyên, dùng toán tử như `-eq` sau khi đã xác thực giá trị.

### Bài tập E — Kiểm tra một tập chế độ

Viết một đoạn POSIX sh chỉ chấp nhận `preview`, `verify` hoặc `apply`.

**Đáp án mẫu:**

```sh
case ${1-} in
    preview|verify|apply)
        printf 'Mode OK\n'
        ;;
    *)
        printf 'Mode invalid\n' >&2
        ;;
esac
```

- `case` so khớp một giá trị với nhiều mẫu, tránh nhiều nhánh `if [ "$mode" = ... ]` lặp lại.

- Nếu script cần báo lỗi cho caller, ở nhánh không hợp lệ nên `exit 2` (khi ở entrypoint độc lập); mẫu trên chỉ in thông báo để dễ thử trong terminal.

### Bài tập F — `&&` và `||` có ưu tiên thế nào?

```sh
true || false && printf 'RUN\n'
```

**Đáp án:** dòng `RUN` vẫn được in. Trong danh sách lệnh POSIX, `&&` và `||` có cùng mức ưu tiên và liên kết trái sang phải: kết quả thành công của `true || false` làm `printf` được chạy.

### Bài tập G — `-a` trong test có cần thiết không?

```sh
# De tranh:
# [ -f "$file" -a -r "$file" ]
```

**Đáp án:** không cần. Nên dùng:

```sh
if [ -f "$file" ] && [ -r "$file" ]; then
    printf 'File thoa hai dieu kien\n'
fi
```

Hai phép test tách riêng, AND do shell điều khiển, tránh cách phân tích mơ hồ của toán tử `-a` trong `test`. Chỉ chạy khi biến `file` đã được gán (hoặc đã xử lý trường hợp chưa đặt).

### Bài tập H — `!` có giữ mã gốc?

```sh
if ! false; then
    printf 'Inverted status=%s\n' "$?"
fi
```

**Đáp án:** trong nhánh này `$?` phản ánh trạng thái **đã bị đảo**; thường là 0, không còn mã 1 của `false`. Nếu cần mã gốc, dùng nhánh `else` của một `if false; then ... else original_status=$?; fi`.

### Bài tập I — Điều kiện `while`

```sh
n=1
while [ "$n" -le 3 ]; do
    printf '%s\n' "$n"
    n=$((n + 1))
done
```

**Đáp án:** in `1`, `2`, `3`. `while` chạy khi phép kiểm tra `-le 3` thành công, sau đó dừng khi `n` bằng 4.

### Bài tập J — Pipeline có thể che lỗi không?

```sh
false | true
printf 'Pipeline=%s\n' "$?"
```

**Đáp án:** thường in `Pipeline=0` vì công đoạn cuối `true` thành công. POSIX `sh` không yêu cầu `pipefail`; khi producer là công đoạn bắt buộc, phải thiết kế cách quan sát trạng thái riêng.

### Bài tập K — Kiểm tra `grep` như một điều kiện

Nếu `grep` trả 1 vì không có dòng khớp, việc viết `if grep ...; then ... else ... fi` có tự kết luận là lỗi đọc không?

**Đáp án:** không. Nhánh `else` chỉ nói rằng trạng thái không phải 0. Phải đọc trạng thái ngay đầu nhánh và phân biệt **1 = không khớp** với các mã biểu thị lỗi của công cụ khi cần.

### Bài tập L — Vì sao chỉ kiểm tra `-r` là chưa đủ?

Script kiểm tra `[ -r "$path" ]` thành công; liệu lệnh `cat < "$path"` chạy sau đó chắc chắn đọc được không?

**Đáp án:** không. Tệp có thể bị thay đổi quyền, bị xóa hoặc đổi mục tiêu liên kết giữa hai thao tác. Cần kiểm tra **trạng thái của lệnh đọc thật** và xử lý lỗi theo hợp đồng, không chỉ xét kiểm tra trước.

## 17. Checklist thiết kế điều kiện di động và an toàn

- **Xác nhận shell đích:** đang chạy `/bin/sh` POSIX hay Bash/PowerShell? Không dùng cú pháp mở rộng nếu cần chạy `sh`.
- **Hiểu trạng thái:** `if` kiểm tra mã thoát, không đọc Boolean từ stdout.
- **Viết `[ ]` đúng:** chừa khoảng trắng đầy đủ và xem `[` là một lệnh riêng.
- **Quoting:** dùng `"$var"` khi truyền một giá trị làm đối số cho `test` hoặc công cụ ngoài.
- **Biến tùy chọn:** phân biệt chưa đặt, rỗng và có giá trị; cân nhắc `${var-}` dưới `set -u`.
- **Đúng loại so sánh:** `=`/`!=` cho chuỗi, `-eq`/`-gt`/... cho số nguyên đã xác thực.
- **Đường dẫn:** dùng `-f`/`-d`/`-r` phù hợp nhưng kiểm tra cả thao tác thực vì rủi ro TOCTOU.
- **AND/OR:** ghép các phép test bằng `&&`/`||`; hạn chế `-a`/`-o` trong `test`.
- **Mã gốc:** sau một lệnh lỗi, lưu `$?` trước lệnh ghi log; không dùng `!` nếu còn cần mã nguyên bản.
- **Vòng lặp:** có điều kiện dừng, không phụ thuộc việc biến trong pipeline luôn còn ở shell cha.
- **Pipeline:** kiểm tra trạng thái của producer nếu công đoạn ấy bắt buộc; đừng giả định `pipefail` luôn có.
- **Bảo mật:** không biến dữ liệu đầu vào thành mã shell bằng `eval`; không in secret vào log.
- **Thực hành:** thử cả trường hợp đúng, sai, chuỗi rỗng, đường dẫn có khoảng trắng, file không tồn tại và lỗi chương trình con.

**Kết luận:** kiểm tra điều kiện trong shell kiểu POSIX có trọng tâm là **mã thoát của lệnh được chạy**. `test`/`[ ]` cung cấp phép kiểm tra chuỗi, số và tệp; `if`, `case`, `&&`, `||`, `while` và `until` dùng trạng thái đó để điều khiển luồng thực thi. Khi quote biến, phân biệt rỗng/chưa đặt, chụp mã lỗi đúng thời điểm và tránh phụ thuộc vào cú pháp riêng của Bash hay PowerShell, script sẽ dễ đọc, di động và đáng tin cậy hơn trong tự động hóa.
