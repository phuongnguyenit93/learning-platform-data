# Phân biệt lệnh test, cú pháp ngoặc vuông và phần mở rộng Bash

Trong script shell, câu lệnh `if [ "$file" -f ]; then ...` trông như một biểu thức điều kiện nhưng lại **sai thứ tự toán hạng**; `[ -f "$file" ]` mới là dạng đúng. Trong một trường hợp khác, `if [[ $name == *.txt ]]; then ...` chạy tốt trên Bash, nhưng script ghi `#!/bin/sh` có thể báo lỗi cú pháp khi gặp `[[`. Vấn đề không chỉ nằm ở dấu ngoặc: **`test`, `[ ... ]` và `[[ ... ]]` có bản chất, cách phân tích cú pháp, quoting và mức độ tương thích khác nhau**.

Trong chương **Điều kiện và vòng lặp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích cách shell quyết định thực hiện nhánh `if` hoặc lặp `while` thông qua **trạng thái thoát của lệnh**; so sánh `test` và `[ ... ]` theo POSIX với `[[ ... ]]` và biểu thức số học `(( ... ))` của Bash. Bạn cũng sẽ gặp những tình huống thường gây lỗi: biến rỗng, đường dẫn có khoảng trắng, wildcard, phép kiểm tra tệp, số nguyên, kết hợp điều kiện, pipeline và khác biệt với PowerShell.

Mục tiêu sau bài học:

- Hiểu vì sao shell điều kiện theo **mã thoát** chứ không cần một giá trị Boolean in ra stdout.
- Dùng `test` và `[ ... ]` đúng cú pháp trong POSIX `sh` và Bash.
- Giải thích `[[ ... ]]` là cú pháp mở rộng của Bash/ksh và vì sao không mang vào `#!/bin/sh` một cách mặc định.
- So sánh chuỗi, số nguyên, thuộc tính tệp và xử lý biến rỗng bằng đúng toán tử.
- Phân biệt pattern matching, regex và so sánh chuỗi **nguyên văn** trong Bash.
- Kết hợp điều kiện bằng `&&`, `||`, `!` và các cấu trúc `if`/`while` mà không dùng cú pháp mơ hồ.
- Viết script an toàn với quoting, đường dẫn, `PATH`, CWD, luồng stdout/stderr và mã thoát.
- Chọn tương đương phù hợp trong PowerShell thay vì sao chép nguyên cú pháp Bash.

## 1. Điều kiện shell trước hết là trạng thái của một lệnh

Trong Bash và POSIX shell, `if` chạy một **danh sách lệnh** và dựa trên trạng thái thoát của danh sách đó:

```sh
if true; then
    printf 'Nhánh thành công\n'
fi

if false; then
    printf 'Không chạy nhánh này\n'
else
    printf 'Nhánh thất bại\n'
fi
```

Trong quy ước thông dụng, **`0` biểu thị thành công**, còn giá trị khác `0` biểu thị thất bại hoặc tình trạng đặc biệt. Vì vậy:

- `if true` thực hiện nhánh `then`;
- `if false` thực hiện nhánh `else` nếu có;
- `if test ...` và `if [ ... ]` thực hiện nhánh `then` khi phép kiểm tra trả `0`.

Ví dụ:

```sh
value='hello'

if test -n "$value"; then
    printf 'Chuỗi không rỗng\n'
fi
```

`test -n "$value"` không cần in `True` ra màn hình. Nó truyền thông tin **qua mã thoát**, không phải stdout.

```mermaid
flowchart TD
    A["if CONDITION; then ..."] --> B["Thực thi lệnh/biểu thức CONDITION"]
    B --> C{"Mã thoát = 0?"}
    C -->|Có| D["Thực hiện nhánh then"]
    C -->|Không| E["Thực hiện nhánh else, nếu có"]
    D --> F["Tiếp tục script"]
    E --> F
```

Phân biệt **“điều kiện sai”** với **“phép kiểm tra có lỗi”**. Một số cách dùng `test` trả trạng thái khác nhau khi điều kiện không đúng và khi cú pháp/đối số sai; khi đáng tin cậy là quan trọng, hãy xác minh cú pháp và xử lý lỗi thích hợp.

## 2. `test` là lệnh kiểm tra, không phải dấu ngoặc của ngôn ngữ

POSIX định nghĩa tiện ích `test` để đánh giá các biểu thức về **chuỗi**, **số nguyên** và **tệp**.

```sh
name='Linh'

test -n "$name"
printf 'Exit status: %s\n' "$?"

test "$name" = 'Linh'
printf 'Exit status: %s\n' "$?"
```

Hai phép kiểm tra thành công nên thường in `0`. Trong một script thực, bạn hiếm khi cần in `$?` sau mỗi lần gọi; hãy dùng `if` trực tiếp:

```sh
if test "$name" = 'Linh'; then
    printf 'Trùng tên\n'
fi
```

`test` có thể là **shell builtin** và cũng có bản external executable trên một số hệ. Shell thường ưu tiên builtin nếu có. Bạn có thể quan sát trong Bash:

```bash
type -a test
command -v test
```

Không nên tự kết luận `test` nhất thiết tạo tiến trình ngoài. Và cũng không nên dựa vào `echo`/`printf` từ một chương trình khác để quyết định điều kiện nếu hợp đồng của chương trình đã sử dụng mã thoát.

## 3. `[ ... ]` là cách viết khác của `test`, nhưng `]` là bắt buộc

Cú pháp:

```sh
[ -n "$name" ]
```

thường có tác dụng tương đương:

```sh
test -n "$name"
```

**Dấu `[` trong POSIX shell là tên của một lệnh/tiện ích** (thường là builtin). Nó nhận các đối số biểu thức, và **`]` phải là một đối số kết thúc riêng**.

Ví dụ đúng:

```sh
if [ "$name" = 'Linh' ]; then
    printf 'Đúng tên\n'
fi
```

Các ví dụ sai:

```sh
# Sai: thiếu dấu cách sau [
# if ["$name" = 'Linh' ]; then ...

# Sai: thiếu dấu cách trước ]
# if [ "$name" = 'Linh']; then ...

# Sai: thiếu đối số kết thúc ]
# if [ "$name" = 'Linh'; then ...
```

Đối với `test`, **không** thêm đối số `]`:

```sh
test "$name" = 'Linh'
```

Hãy ghi nhớ: dấu cách trong `[ "$x" = y ]` là thành phần **phân tách các đối số của lệnh**, không chỉ là phong cách trình bày.

## 4. POSIX `[` khác `[[` của Bash như thế nào?

`[[ ... ]]` trong Bash là **cấu trúc điều kiện đặc biệt do shell phân tích** (compound command/keyword), không phải bản sao của tiện ích `[` với thêm một ký tự.

| Đặc điểm | `test ...` | `[ ... ]` | Bash `[[ ... ]]` |
| --- | --- | --- | --- |
| Thuộc POSIX `sh` | Có | Có | **Không** |
| Dấu kết thúc | Không có | `]` | `]]` |
| Bản chất | Lệnh/tiện ích | Lệnh/tiện ích | Cú pháp điều kiện của shell |
| Biến không quote có thể bị word splitting/globbing? | **Có**, khi shell mở rộng đối số bên ngoài biểu thức | **Có** | **Không theo quy tắc mở rộng của `[[`** |
| So khớp chuỗi theo pattern bên phải `==` | Không theo cùng ngữ nghĩa | Không theo cùng ngữ nghĩa portable | Có |
| Regex `=~` | Không | Không | Có trong Bash |
| Dùng `&&`/`||` *bên trong* biểu thức | Không | Không | Có |
| Dùng được trong script `#!/bin/sh` portable | Có | Có | Không |

Trong Bash:

```bash
name='report.txt'

if [[ $name == *.txt ]]; then
    printf 'Tên kết thúc bằng .txt\n'
fi
```

Ví dụ này dùng tính năng **pattern matching của `[[ ... ]]`**. Không đổi shebang sang `#!/bin/sh` rồi giữ nguyên cú pháp.

Một số shell khác như ksh và zsh cũng hỗ trợ `[[ ... ]]`, nhưng có thể khác chi tiết; không coi `[[` là một chuẩn chung cho mọi shell.

## 5. Vì sao quoting quan trọng hơn với `[ ... ]`?

Xét biến chứa dấu cách:

```sh
file='Báo cáo cuối kỳ.txt'

if [ -n "$file" ]; then
    printf 'Có tên tệp\n'
fi
```

Trong `[ ... ]`, shell xử lý `"$file"` **trước khi** gọi tiện ích `[`. Quoting giữ nội dung thành **một đối số**.

Ngược lại:

```sh
file='Báo cáo cuối kỳ.txt'

# Không nên viết:
# [ -n $file ]
```

`$file` không quote có thể bị **word splitting**, khiến `[` nhận nhiều đối số hơn dự định và báo lỗi hoặc đánh giá sai. Nếu biến chứa ký tự `*`, phần mở rộng không quote còn có thể bị **pathname expansion**, phụ thuộc những tệp hiện có trong CWD.

Trong Bash, `[[ -n $file ]]` tránh những kiểu word splitting/globbing đó ở nội dung biểu thức:

```bash
if [[ -n $file ]]; then
    printf 'Có tên tệp\n'
fi
```

Tuy nhiên, đừng suy luận rằng **không cần quoting ở mọi nơi trong Bash**. Khi chuyển `"$file"` làm đối số cho chương trình khác hoặc dùng `[ ... ]`, quoting vẫn rất quan trọng.

## 6. Kiểm tra chuỗi rỗng, chuỗi không rỗng

Ba cách POSIX thường gặp:

```sh
value=''

test -z "$value"     # Đúng nếu độ dài chuỗi bằng 0
[ -z "$value" ]      # Cùng mục đích
[ -n "$value" ]      # Đúng nếu độ dài chuỗi khác 0
```

Trong Bash:

```bash
[[ -z $value ]]
[[ -n $value ]]
```

Giả sử script nhận đúng một đối số:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s NAME\n' "$0" >&2
    exit 2
fi

name=$1
if [ -z "$name" ]; then
    printf 'Tên không được rỗng\n' >&2
    exit 2
fi

printf 'Xin chào, %s\n' "$name"
```

**Không có đối số** khác với **có một đối số rỗng**. Điều kiện `[ "$#" -ne 1 ]` phát hiện sai số lượng; `[ -z "$name" ]` phát hiện giá trị trống.

Trong Bash với `set -u`, việc tham chiếu biến **chưa gán** có thể báo lỗi trước khi `test` được chạy. Khi cần cho phép biến chưa đặt, sử dụng dạng mở rộng có mặc định, ví dụ `"${OPTIONAL_NAME-}"`, rồi kiểm tra giá trị. Một biến “không tồn tại” và biến tồn tại nhưng rỗng có thể cần được phân biệt tùy hợp đồng ứng dụng.

## 7. So sánh chuỗi nguyên văn trong `test` hoặc `[`

POSIX dùng `=` và `!=` để so sánh chuỗi:

```sh
expected='release'
mode='release'

if [ "$mode" = "$expected" ]; then
    printf 'Đúng chế độ\n'
fi

if [ "$mode" != 'debug' ]; then
    printf 'Không phải debug\n'
fi
```

Trong `[ ... ]`, `=` là so sánh **chuỗi**, không có nghĩa giá trị phải là số. Để portable, dùng `=` thay vì `==`: một số shell chấp nhận `==` như mở rộng, nhưng POSIX không yêu cầu.

Ví dụ biến chứa dấu `*`:

```sh
left='*.txt'
right='*.txt'

if [ "$left" = "$right" ]; then
    printf 'Hai chuỗi giống hệt nhau\n'
fi
```

Quoting làm hai giá trị giữ nguyên ký tự `*`. `[ ... ]` không tự biến đối số bên phải thành biểu thức glob theo cú pháp `[[ ... ]]` của Bash.

## 8. `[[ ... == pattern ]]`: so khớp mẫu trong Bash

Trong Bash, `==` bên trong `[[ ... ]]` cho phép **pattern matching** ở vế phải khi mẫu không bị quote:

```bash
file='Báo cáo cuối kỳ.txt'

if [[ $file == *.txt ]]; then
    printf 'Có hậu tố .txt\n'
fi
```

Khác với việc glob mở rộng thành danh sách tên tệp ở CWD, ở đây `*.txt` là **mẫu so khớp đối với giá trị của biến `file`**.

So sánh ba trường hợp:

```bash
value='report.txt'

[[ $value == *.txt ]]       # true: *.txt là pattern
[[ $value == '*.txt' ]]     # false: so với chuỗi literal "*.txt"
[[ $value == "report.txt" ]] # true: literal string
```

Khi **pattern được lưu trong biến**:

```bash
pattern='*.txt'
value='report.txt'

[[ $value == $pattern ]]     # Vế phải được hiểu là pattern
[[ $value == "$pattern" ]]   # Vế phải được hiểu nguyên văn
```

Đây là một điểm rất quan trọng: **quote vế phải của `==` trong `[[ ... ]]` nếu bạn muốn so sánh chuỗi đúng từng ký tự**, còn để không quote khi thật sự cần pattern.

## 9. Cách so khớp mẫu portable: `case`

Script POSIX `sh` không có `[[ ... == pattern ]]` chuẩn, nhưng có `case`:

```sh
file='Báo cáo cuối kỳ.txt'

case "$file" in
    *.txt)
        printf 'Tệp văn bản theo tên\n'
        ;;
    *.csv)
        printf 'Tệp CSV theo tên\n'
        ;;
    *)
        printf 'Hậu tố khác\n'
        ;;
esac
```

`case` là cách portable để so khớp chuỗi theo mẫu shell. Nó không tự kiểm tra tệp có tồn tại không và cũng không mở nội dung tệp để biết định dạng thật.

Nếu cần tránh nhầm hậu tố với nội dung hoặc loại file, hãy kết hợp thêm kiểm tra tệp thực tế `[ -f "$file" ]` hoặc cơ chế nhận dạng định dạng phù hợp.

## 10. Regex `=~` là mở rộng của Bash, khác glob

Bash hỗ trợ so khớp **biểu thức chính quy mở rộng (ERE)** qua `=~` trong `[[ ... ]]`:

```bash
input='4821'

if [[ $input =~ ^[0-9]+$ ]]; then
    printf 'Chỉ chứa chữ số ASCII\n'
fi
```

Ở đây `^` và `$` neo đầu/cuối; `[0-9]+` yêu cầu một hoặc nhiều chữ số. Không thể dùng biểu thức này như toán tử regex của POSIX `test` hoặc `[`.

Ví dụ tách nhóm trong Bash:

```bash
label='build-42'
regex='^([[:alpha:]]+)-([0-9]+)$'

if [[ $label =~ $regex ]]; then
    printf 'Tên nhóm: %s\n' "${BASH_REMATCH[1]}"
    printf 'Số phiên bản: %s\n' "${BASH_REMATCH[2]}"
fi
```

`BASH_REMATCH` là mảng Bash chứa kết quả match và các nhóm được bắt, không thuộc POSIX `sh`. Khi muốn dùng **biểu thức chính quy**, nên lưu regex trong biến rồi sử dụng `[[ $value =~ $regex ]]` để tránh những tương tác khó đọc giữa quoting và parser.

**Không nhầm glob với regex:** `*.txt` là glob shell, trong khi regex tương ứng với tên có hậu tố `.txt` có thể là `.*[.]txt$`. Hai ngôn ngữ mẫu có cú pháp và ý nghĩa riêng.

## 11. So sánh số nguyên bằng `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge`

`test`/`[` không dùng các toán tử `<`, `>` theo nghĩa số học portable. Thay vào đó:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-eq` | Bằng nhau | `[ "$count" -eq 5 ]` |
| `-ne` | Khác nhau | `[ "$count" -ne 0 ]` |
| `-lt` | Nhỏ hơn | `[ "$count" -lt 10 ]` |
| `-le` | Nhỏ hơn hoặc bằng | `[ "$count" -le 10 ]` |
| `-gt` | Lớn hơn | `[ "$count" -gt 0 ]` |
| `-ge` | Lớn hơn hoặc bằng | `[ "$count" -ge 1 ]` |

Ví dụ POSIX shell:

```sh
count=7

if [ "$count" -ge 1 ] && [ "$count" -le 10 ]; then
    printf 'Trong khoảng 1..10\n'
fi
```

**`-eq` khác `=`**: `-eq` so sánh số nguyên, `=` so sánh chuỗi. `[ '07' = '7' ]` thường sai vì hai chuỗi khác nhau; so sánh số có cách hiểu khác, tùy tính hợp lệ của cú pháp số nguyên trên tiện ích đang chạy.

Không dùng `-eq` với chuỗi chưa được kiểm chứng:

```sh
value='not-a-number'

# Có thể báo lỗi vì đối số không phải số nguyên hợp lệ:
# [ "$value" -eq 10 ]
```

Một phép kiểm tra số bị lỗi không đồng nghĩa với “số nhỏ hơn hoặc lớn hơn”. Khi ứng dụng cần xác thực đầu vào, **kiểm tra định dạng trước rồi mới so sánh giá trị**.

## 12. Đừng nhầm thứ tự toán hạng trong phép kiểm tra tệp

Các phép kiểm tra thông dụng:

| Biểu thức | Ý nghĩa thông thường |
| --- | --- |
| `[ -e "$path" ]` | Đường dẫn tồn tại theo phép kiểm tra tệp |
| `[ -f "$path" ]` | Là tệp thường |
| `[ -d "$path" ]` | Là thư mục |
| `[ -L "$path" ]` | Là symbolic link |
| `[ -s "$path" ]` | Tệp có kích thước lớn hơn 0 |
| `[ -r "$path" ]` | Có khả năng đọc theo phép kiểm tra quyền |
| `[ -w "$path" ]` | Có khả năng ghi theo phép kiểm tra quyền |
| `[ -x "$path" ]` | Có khả năng thực thi/truy cập theo phép kiểm tra quyền |

Ví dụ:

```sh
file='./Báo cáo cuối kỳ.txt'

if [ -f "$file" ]; then
    printf 'Tệp thường tồn tại: %s\n' "$file"
else
    printf 'Không tìm thấy tệp thường\n' >&2
fi
```

Sai:

```sh
# Sai thứ tự: -f là toán tử một ngôi, đứng TRƯỚC tên tệp
# [ "$file" -f ]
```

Đặc biệt, `-e` kiểm tra đường dẫn trỏ tới đối tượng tồn tại, còn symbolic link bị đứt có thể khiến `-e` trả sai trong khi `-L` vẫn nhận ra chính liên kết đó. Đừng dùng một phép kiểm tra thay cho mọi khái niệm “tồn tại”.

**Giới hạn quan trọng:** `-r`, `-w` và `-x` không bảo đảm thao tác đọc/ghi/chạy tiếp theo sẽ thành công. Quyền thực tế, ACL, đường dẫn cha, mount, tệp thay đổi giữa lúc kiểm tra và lúc mở (**TOCTOU**) đều có thể ảnh hưởng. Khi cần thao tác, vẫn phải kiểm tra **kết quả thao tác thật**.

## 13. Kiểm tra tệp và thư mục trong Bash `[[ ... ]]`

Với Bash, các unary operators tương tự thường dùng bên trong `[[ ... ]]`:

```bash
directory='./reports'
file='./reports/final.txt'

if [[ -d $directory && -f $file ]]; then
    printf 'Có thư mục và tệp mong đợi\n'
fi
```

`[[ ... ]]` không thực hiện word splitting và pathname expansion thông thường trên `$directory` và `$file`, nên dấu cách không làm tách thành nhiều đối số trong cấu trúc này.

Nhưng khi **mở hoặc truyền tệp cho chương trình ngoài**, vẫn phải quote:

```bash
if [[ -f $file ]]; then
    wc -l -- "$file"
fi
```

Không phải phiên bản `wc` nào cũng chấp nhận mọi tùy chọn giống nhau, nhưng `--` được nhiều tiện ích GNU hỗ trợ để kết thúc danh sách option. Với chương trình không hỗ trợ `--`, có thể dùng đường dẫn bắt đầu bằng `./` khi phù hợp để tránh việc tên tệp mở đầu bằng dấu `-` bị hiểu là option.

Nếu đường dẫn là dữ liệu không tin cậy, chỉ kiểm tra `-f` trước `rm` hay `cp` chưa đủ để loại bỏ rủi ro về quyền, symlink hoặc thay đổi giữa bước kiểm tra và hành động. Cần hạn chế phạm vi, xác định đường dẫn và bắt lỗi thực tế.

## 14. Kết hợp điều kiện: dùng `&&` và `||` ngoài `[ ... ]`

Với script portable, nên kết hợp **các lệnh kiểm tra độc lập**:

```sh
name='report.txt'
count=3

if [ -n "$name" ] && [ "$count" -gt 0 ]; then
    printf 'Tên hợp lệ và count > 0\n'
fi
```

Trong shell:

- `A && B` chỉ chạy `B` khi `A` thành công;
- `A || B` chỉ chạy `B` khi `A` thất bại;
- `! A` đảo trạng thái của lệnh/đường điều kiện `A` trong ngữ cảnh cú pháp cho phép.

Ví dụ:

```sh
if [ ! -e "$file" ]; then
    printf 'Chưa thấy đường dẫn\n'
fi

if [ -f "$file" ] || [ -d "$file" ]; then
    printf 'Là tệp thường hoặc thư mục\n'
fi
```

`[ ! -e "$file" ]` đặt toán tử `!` **bên trong** tiện ích `[`. Cách viết `if ! [ -e "$file" ]; then` dùng toán tử `!` của **shell** để đảo mã thoát toàn bộ lệnh. Cả hai có thể dùng nhưng cần hiểu chúng hoạt động ở hai tầng.

**Không cần nhồi mọi logic vào một cặp `[ ... ]`.** Việc tách thành các phép kiểm tra rõ ràng thường dễ đọc và an toàn hơn.

## 15. Vì sao tránh `-a` và `-o` bên trong `test`/`[`?

Một số shell/tiện ích chấp nhận:

```sh
# Không nên dùng cho mã POSIX mới:
# [ -n "$name" -a -f "$file" ]
# [ -f "$file" -o -d "$file" ]
```

Nhưng quy tắc phân tích `test` có thể trở nên **mơ hồ** khi kết hợp nhiều toán hạng, đặc biệt với chuỗi có giá trị giống toán tử. Các dạng `-a`/`-o` không phải lựa chọn portable đáng khuyến khích để ghép biểu thức phức tạp; những chuẩn POSIX mới cũng thu hẹp/loại bỏ cách dùng này.

Thay bằng các lệnh điều kiện riêng:

```sh
if [ -n "$name" ] && [ -f "$file" ]; then
    printf 'Có tên và có tệp\n'
fi

if [ -f "$file" ] || [ -d "$file" ]; then
    printf 'Có tệp thường hoặc thư mục\n'
fi
```

Với Bash `[[ ... ]]`, `&&` và `||` là **toán tử của cấu trúc điều kiện**:

```bash
if [[ -n $name && -f $file ]]; then
    printf 'Có tên và có tệp\n'
fi
```

Đừng viết `[ ... && ... ]` với suy nghĩ rằng `&&` ở giữa các đối số trở thành toán tử của `[`. Shell sẽ phân tích `&&` ở **tầng cú pháp shell** và cách viết này không tạo ra một biểu thức `test` hợp lệ như bạn mong muốn.

## 16. Dấu ngoặc tròn: nhóm lệnh không phải nhóm biểu thức `test`

Trong Bash/POSIX shell, `( ... )` là **nhóm lệnh trong subshell**:

```sh
mode='parent'

(
    mode='child'
    printf 'Trong nhóm: %s\n' "$mode"
)

printf 'Ngoài nhóm: %s\n' "$mode"
```

Kết quả điển hình:

```text
Trong nhóm: child
Ngoài nhóm: parent
```

Ngược lại, `[[ ( condition1 || condition2 ) && condition3 ]]` là cách Bash có thể nhóm **logic bên trong một cấu trúc điều kiện**:

```bash
file='./report.csv'

if [[ ( $file == *.csv || $file == *.txt ) && -n $file ]]; then
    printf 'Tên có hậu tố dữ liệu được chấp nhận\n'
fi
```

Không copy kiểu dấu ngoặc ấy vào `[ ... ]` rồi mong nó hoạt động giống nhau. Với POSIX `sh`, có thể dùng `case` hoặc nhiều lệnh `[ ... ]` kết hợp `&&`/`||` theo cách rõ ràng.

Nếu sử dụng `( command1; command2 )` ở mức shell, mọi cập nhật biến thường nằm trong môi trường subshell. Do đó, cần phân biệt **nhóm điều kiện để đọc rõ** với **nhóm lệnh tạo môi trường thực thi riêng**.

## 17. `[[ ... ]]` so sánh thứ tự chữ và toán tử `<`, `>`

Trong Bash, `[[ $a < $b ]]` và `[[ $a > $b ]]` là so sánh **thứ tự từ điển của chuỗi**, phụ thuộc quy tắc locale/collation:

```bash
left='apple'
right='banana'

if [[ $left < $right ]]; then
    printf 'apple đứng trước banana theo phép so sánh hiện tại\n'
fi
```

**Không sử dụng `<` để so sánh số nguyên.** Ví dụ chuỗi `'10'` và `'2'` có thể được sắp theo thứ tự chữ khác thứ tự số; để so sánh giá trị số, dùng `-lt`/`-gt` hoặc biểu thức số học.

Ở mức POSIX `sh`, dấu `<` và `>` còn là **toán tử chuyển hướng luồng** trong cú pháp shell. Không viết `[ "$a" < "$b" ]` và mong có phép so sánh chuỗi portable: nó có thể bị shell hiểu là chuyển hướng stdin.

Với ứng dụng yêu cầu thứ tự sắp xếp ổn định giữa máy, hãy chọn **locale rõ ràng** hoặc dùng ngôn ngữ/hàm so sánh theo schema phù hợp. Đối với tên tệp Unicode, thứ tự từ điển theo locale không tự tương đương thứ tự byte.

## 18. Bash `(( ... ))`: biểu thức số học là một cấu trúc khác

Bash có lệnh số học:

```bash
count=3

if (( count > 0 && count < 10 )); then
    printf 'Trong khoảng 1..9\n'
fi
```

Điểm khác:

- `(( ... ))` là cấu trúc số học của Bash, **không thuộc cú pháp điều kiện POSIX `sh` tổng quát**.
- Bên trong, `>`, `<`, `==`, `!=` có nghĩa theo số học.
- Trạng thái của `(( expression ))` là **`0` nếu giá trị biểu thức khác 0**; nếu biểu thức có giá trị `0`, trạng thái là **khác 0**.

Ví dụ:

```bash
count=0

if (( count )); then
    printf 'Khác 0\n'
else
    printf 'Bằng 0\n'
fi
```

Lưu ý bẫy với `set -e`:

```bash
set -e
count=0

# Nguy cơ làm script thoát vì biểu thức trả giá trị cũ bằng 0:
# ((count++))

# Mẫu tăng bộ đếm dễ dùng hơn khi bắt đầu bằng 0:
((count += 1))
```

`((count += 1))` trả giá trị 1 sau khi gán, nên thành công trong trường hợp này. Tuy nhiên, với những phép tính có thể cho kết quả 0, vẫn phải xem **ngữ cảnh mã thoát**.

## 19. Đầu vào số chưa tin cậy: xác thực trước khi tính toán

Với POSIX `sh`, có thể kiểm tra một chuỗi gồm **chữ số ASCII không âm** trước khi chuyển cho toán tử số:

```sh
port=$1

case "$port" in
    ''|*[!0-9]*)
        printf 'Port phải là chuỗi chữ số\n' >&2
        exit 2
        ;;
esac

if [ "$port" -ge 1 ] && [ "$port" -le 65535 ]; then
    printf 'Port thuộc khoảng cho phép\n'
else
    printf 'Port ngoài khoảng 1..65535\n' >&2
    exit 2
fi
```

Mẫu `*[!0-9]*` trong `case` có nghĩa chuỗi chứa **ít nhất một ký tự không phải chữ số ASCII theo mẫu này**. Trường hợp rỗng được bắt riêng.

Trong Bash có thể kết hợp regex với kiểm tra khoảng:

```bash
port='8080'

if [[ $port =~ ^[0-9]+$ ]] && (( 10#$port >= 1 && 10#$port <= 65535 )); then
    printf 'Port hợp lệ\n'
fi
```

`10#` yêu cầu Bash diễn giải những chữ số theo cơ số 10, tránh bẫy số bắt đầu bằng `0` khi được hiểu như cơ số 8 trong số học shell.

**Giới hạn của ví dụ:** số nguyên quá dài có thể vượt phạm vi số học/runtime, gây tràn hoặc lỗi. Trong hệ thống thật, nên giới hạn **độ dài chuỗi đầu vào**, định nghĩa kiểu số và dùng parser thích hợp khi cần xử lý dữ liệu không tin cậy ở quy mô lớn.

## 20. Trong `if` và `while`, điều kiện sai không phải lỗi script

POSIX shell:

```sh
count=0

while [ "$count" -lt 3 ]; do
    printf 'count=%s\n' "$count"
    count=$((count + 1))
done
```

Kết quả:

```text
count=0
count=1
count=2
```

Khi `count` đạt 3, `[ "$count" -lt 3 ]` trả trạng thái **khác 0** và vòng lặp kết thúc. Đó là hành vi bình thường.

Trong Bash:

```bash
count=0

while (( count < 3 )); do
    printf 'count=%s\n' "$count"
    ((count += 1))
done
```

Hai vòng có kết quả tương đương cho bộ đếm đơn giản; vòng đầu sử dụng cú pháp portable, vòng sau sử dụng cú pháp Bash.

Với `set -e`, shell có các ngoại lệ dành cho điều kiện `if`/`while`, nên phép thử trả false **không làm script thoát chỉ vì được dùng làm điều kiện**. Tuy nhiên, một lệnh kiểm tra sai cú pháp hoặc lỗi bên trong vòng vẫn cần được xử lý đúng; đừng dùng `set -e` làm giải pháp thay cho kiểm tra lỗi cụ thể.

## 21. Chuỗi `false` không phải trạng thái thất bại

Trong `test`/`[`, một chuỗi **không rỗng** khi đứng một mình thường được coi là true:

```sh
value='false'

if [ "$value" ]; then
    printf 'Chuỗi không rỗng vẫn là true\n'
fi
```

Kết quả:

```text
Chuỗi không rỗng vẫn là true
```

Điều này khác với việc thực thi **lệnh** `false`:

```sh
if false; then
    printf 'Không in dòng này\n'
else
    printf 'Lệnh false trả trạng thái thất bại\n'
fi
```

Tương tự, `printf '%s\n' false` thường trả trạng thái `0` khi in thành công, dù stdout là chữ `false`. **Lệnh `if` kiểm tra trạng thái**, không phân tích từ khóa “true/false” trong đầu ra.

Nếu cấu hình chứa Boolean dưới dạng văn bản, hãy định nghĩa cách chuyển đổi rõ ràng:

```sh
enabled='false'

case "$enabled" in
    true|yes|1) printf 'Đang bật\n' ;;
    false|no|0) printf 'Đang tắt\n' ;;
    *) printf 'Giá trị không hợp lệ\n' >&2; exit 2 ;;
esac
```

Không dùng `if [ "$enabled" ]; then` để hiểu chuỗi `false` như Boolean false.

## 22. Phân biệt điều kiện false với lỗi cú pháp của `test`

Trong nhiều triển khai, `test` hoặc `[` trả `0` cho điều kiện đúng, `1` cho điều kiện sai và giá trị khác (thường `2`) cho lỗi cú pháp/đối số. Mã lỗi chính xác có thể khác theo shell; đừng mặc định mọi trạng thái khác 0 đều có ý nghĩa giống nhau.

Với so sánh hợp lệ:

```sh
value='abc'

if [ "$value" = 'xyz' ]; then
    printf 'Hai chuỗi trùng nhau\n'
else
    printf 'Hai chuỗi khác nhau\n'
fi
```

Nhánh `else` ở đây là hành vi bình thường. Ngược lại, phép kiểm tra:

```sh
# Có thể gây lỗi do abc không phải số nguyên:
# [ "$value" -gt 10 ]
```

không nên được hiểu như “abc nhỏ hơn hoặc bằng 10”.

Khi cần chẩn đoán mã thoát trong môi trường không bật `errexit`:

```sh
test "$value" = 'xyz'
status=$?

case "$status" in
    0) printf 'Đúng\n' ;;
    1) printf 'Sai\n' ;;
    *) printf 'Lỗi kiểm tra, mã %s\n' "$status" >&2 ;;
esac
```

Nếu `set -e` đang bật, một phép `test` trả false **được gọi độc lập** có thể khiến script thoát trước khi bạn thu `$?`. Lúc đó hãy đặt phép thử trong `if`/`else` hoặc cơ chế xử lý lỗi rõ ràng, không dựa vào đoạn thử độc lập trên.

## 23. `A && B || C` không luôn là `if/else`

Với thao tác đơn giản, cách viết:

```sh
[ -f "$file" ] && printf 'Có tệp\n'
```

có thể gọn. Nhưng `A && B || C` **không phải phép điều kiện ba ngôi** trong mọi trường hợp: khi `A` đúng nhưng `B` thất bại, `C` vẫn chạy.

```sh
true && false || printf 'Nhánh cuối vẫn chạy\n'
```

Kết quả:

```text
Nhánh cuối vẫn chạy
```

Nếu hai nhánh phải loại trừ nhau, dùng `if/else` rõ ràng:

```sh
if [ -f "$file" ]; then
    printf 'Có tệp: %s\n' "$file"
else
    printf 'Không có tệp thường ở đường dẫn này\n'
fi
```

Việc tách nhánh cũng giúp kiểm tra và báo lỗi của **hành động sau phép thử**, thay vì gộp thành một biểu thức khó đọc.

## 24. Điều kiện có thể là một lệnh ngoài có hợp đồng mã thoát

Không phải chỉ `test` mới dùng được trong `if`:

```sh
if command -v git >/dev/null 2>&1; then
    printf 'Shell có thể phân giải tên git\n'
else
    printf 'Không tìm thấy git\n' >&2
fi
```

`command -v` cho biết cách shell nhận diện một tên lệnh (có thể là builtin, function hoặc executable), **không chứng nhận** nguồn gốc/phiên bản của nó.

Ví dụ `grep`:

```sh
if grep -q 'ERROR' './app.log'; then
    printf 'Có dòng khớp\n'
else
    printf 'Không khớp hoặc grep lỗi\n'
fi
```

Nhiều bản `grep` trả `0` khi có khớp, `1` khi không có khớp, `2` khi có lỗi; nếu ứng dụng cần phân biệt “không tìm thấy” và “lỗi đọc”, hãy **xử lý mã trạng thái theo tài liệu công cụ**, không gộp chúng vào một nhánh.

Không nên thay bằng `if [ "$(grep ...)" ]; then` một cách máy móc. Cách ấy thu stdout và thử độ dài chuỗi, **làm mất ý nghĩa mã thoát** và có thể làm thay đổi dấu newline ở cuối do command substitution.

## 25. Quoting đúng chưa bảo đảm thao tác với tệp sẽ thành công

Một tên tệp có dấu cách nên được quote:

```sh
file='./Báo cáo cuối kỳ.txt'

if [ -f "$file" ]; then
    printf 'Tệp thường tồn tại tại thời điểm kiểm tra\n'
fi
```

Nhưng điều kiện `-f` không bảo đảm bạn có thể đọc/xóa tệp **sau đó**. Giữa bước kiểm tra và thao tác, tệp có thể bị thay đổi; quyền, mount, symlink và đường dẫn cha cũng có thể ảnh hưởng.

Với Bash, ví dụ gọi công cụ:

```bash
file='./-draft.txt'

if [[ -f $file ]]; then
    cat -- "$file"
fi
```

Ở đây `cat` nhận một đối số đường dẫn được quote. `--` là quy ước kết thúc tùy chọn mà nhiều tiện ích hỗ trợ; nếu ứng dụng khác không hỗ trợ, cần kiểm tra tài liệu và dùng đường dẫn cụ thể phù hợp.

**Hai tầng cần kiểm soát:** shell có giữ đúng một đối số không, và chương trình ngoài có hiểu đối số ấy là đường dẫn hay một tùy chọn không? Không thể dùng `test` thay cho kiểm tra kết quả thực tế của `cat`, `cp` hay `rm`.

## 26. PowerShell dùng `if (...)` và toán tử riêng

PowerShell không dùng tiện ích POSIX `[ ... ]` như một cú pháp kiểm tra điều kiện. Thay vào đó:

```powershell
$name = 'Linh'
$count = 3

if ($name -eq 'Linh' -and $count -gt 0) {
    Write-Output 'Điều kiện đúng'
}
```

Đối chiếu:

| Mục đích | POSIX shell/Bash | PowerShell |
| --- | --- | --- |
| So sánh chuỗi bằng nhau | `[ "$name" = 'Linh' ]` | `$name -eq 'Linh'` |
| So sánh số lớn hơn 0 | `[ "$count" -gt 0 ]` | `$count -gt 0` |
| Kiểm tra đường dẫn tồn tại | `[ -e "$path" ]` | `Test-Path -LiteralPath $path` |
| Kiểm tra là tệp | `[ -f "$path" ]` | `Test-Path -LiteralPath $path -PathType Leaf` |
| So khớp hậu tố wildcard | Bash `[[ $name == *.txt ]]` | `$name -like '*.txt'` |
| So khớp regex | Bash `[[ $name =~ $regex ]]` | `$name -match $regex` |
| Kết hợp AND/OR | `&&`, `||` hoặc Bash `[[ ... ]]` | `-and`, `-or` |
| Phủ định | `! command` hoặc `[ ! ... ]` | `-not expression` |

PowerShell có cú pháp kiểu dữ liệu `[string]` và truy cập mảng `$arr[0]`; đây **không phải lệnh `[ ... ]`** của POSIX shell. `[[ ... ]]` cũng không phải cú pháp điều kiện tiêu chuẩn trong PowerShell.

Với tên tệp chứa dấu ngoặc vuông:

```powershell
$path = '.\Báo cáo [cuối kỳ].txt'

if (Test-Path -LiteralPath $path -PathType Leaf) {
    Write-Output 'Có tệp theo đường dẫn nguyên văn'
}
```

`-LiteralPath` tránh diễn giải dấu `[`/`]` theo wildcard như những tham số `-Path` của các cmdlet hỗ trợ wildcard.

## 27. So khớp PowerShell có quy tắc khác Bash

Trong PowerShell:

```powershell
$name = 'REPORT.TXT'

$name -like '*.txt'        # Wildcard PowerShell
$name -match '[.]txt$'     # Regex .NET
$name -eq 'report.txt'     # So sánh bằng
$name -ceq 'report.txt'    # So sánh bằng phân biệt hoa/thường
```

Theo mặc định, những toán tử so sánh chuỗi thông dụng của PowerShell như `-eq`, `-like`, `-match` thường **không phân biệt hoa/thường**; các dạng bắt đầu bằng `-c` yêu cầu phân biệt khi được hỗ trợ (`-ceq`, `-clike`, `-cmatch`).

Trong Bash/POSIX shell, phép so sánh chuỗi `[ "$a" = "$b" ]` thường phân biệt hoa/thường. Bash pattern matching còn có tùy chọn như `nocasematch` ảnh hưởng cách so khớp khi được bật; không nên giả định mọi phiên Bash có cùng thiết lập.

PowerShell `$false` là Boolean false, khác chuỗi `'false'`. Cũng cần chú ý các quy tắc truthy/falsy và so sánh kiểu .NET của PowerShell. Khi xử lý script đa nền tảng, hãy chuẩn hóa đầu vào thay vì sao chép phép so sánh theo hình dạng ký tự.

## 28. Shebang quyết định phạm vi cú pháp khi chạy trên Unix

Nếu script khai báo:

```sh
#!/bin/sh
```

thì mã nên tuân theo **POSIX shell** nếu bạn muốn chạy trên nhiều hệ. Cấu trúc:

```bash
if [[ $name == *.txt ]]; then
    printf 'Tên .txt\n'
fi
```

không portable sang `sh`. Có hai lựa chọn:

**Yêu cầu Bash rõ ràng:**

```bash
#!/usr/bin/env bash

name='report.txt'
if [[ $name == *.txt ]]; then
    printf 'Tên .txt\n'
fi
```

**Giữ POSIX `sh` bằng `case`:**

```sh
#!/bin/sh

name='report.txt'
case "$name" in
    *.txt) printf 'Tên .txt\n' ;;
esac
```

Shebang chỉ phát huy vai trò chọn interpreter khi script được gọi theo cơ chế hỗ trợ. **`sh ./script.sh` vẫn dùng `sh` để đọc mã**, dù script có shebang Bash. Trong IDE/CI, kiểm tra runner dùng shell gì và lệnh gọi thực tế.

Các shell như zsh/ksh có thể hỗ trợ `[[ ... ]]`, nhưng không dùng sự hỗ trợ đó để suy ra mã là POSIX portable. Tùy chọn của `test` hay tiện ích ngoài cũng có thể khác trên những nền tảng cụ thể.

## 29. Quy trình gỡ lỗi điều kiện sai

Khi kết quả không đúng dự kiến, kiểm tra lần lượt:

1. **Interpreter:** Bash, Dash, POSIX `sh`, zsh hay PowerShell? Shebang có thực sự được sử dụng?
2. **Cú pháp:** `[` có khoảng trắng hai đầu không? Có đối số đóng `]`? `[[` có bị dùng trong `sh` không?
3. **Giá trị biến:** rỗng, chưa gán, có dấu cách, newline hoặc ký tự `*` không?
4. **Quoting:** `test`/`[` nhận bao nhiêu đối số thực sau word splitting và pathname expansion?
5. **Phép so sánh:** `=` cho chuỗi, `-eq` cho số, glob `*.txt` hay regex `=~`?
6. **Kết hợp logic:** có `-a`/`-o` mơ hồ hoặc mẫu `A && B || C` dễ chạy nhánh khác ngoài ý muốn không?
7. **Tệp và CWD:** đường dẫn đang kiểm tra tương đối với thư mục nào; có symlink hoặc quyền hạn gây khác biệt không?
8. **Mã thoát:** false bình thường, lỗi kiểu dữ liệu hay lỗi của tiện ích ngoài?
9. **Vòng lặp:** số lần lặp đúng nhưng biến trong Bash có bị giữ trong subshell của pipeline không?
10. **Môi trường đích:** CI, IDE, WSL/container có cùng interpreter, locale, `PATH` và biến môi trường với terminal không?

Trong Bash, có thể dùng `printf '%q\n' "$value"` để xem biểu diễn một giá trị có ký tự đặc biệt. `%q` là định dạng mở rộng của Bash `printf`, không phải định dạng POSIX chung.

**Lưu ý bảo mật:** `set -x` có thể in toàn bộ giá trị đối số và các biến được mở rộng vào stderr/log, bao gồm token và mật khẩu. Chỉ dùng tracing trên dữ liệu thử hoặc môi trường có kiểm soát.

## 30. Tình huống thực tế: lọc tệp CSV mà không nhầm mẫu với tệp thật

**Yêu cầu:** chỉ xử lý một tệp `.csv` khi tham số được truyền vào đúng số lượng, có hậu tố `.csv`, và trỏ tới một tệp thường.

**Cách Bash:**

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
    printf 'Usage: %s FILE.csv\n' "$0" >&2
    exit 2
fi

file=$1

if [[ $file != *.csv ]]; then
    printf 'ERROR: yêu cầu hậu tố .csv\n' >&2
    exit 2
fi

if [[ ! -f $file ]]; then
    printf 'ERROR: không có tệp thường: %s\n' "$file" >&2
    exit 1
fi

printf 'Sẵn sàng xử lý: <%s>\n' "$file"
```

Điểm chính:

- `(( $# != 1 ))` là phép số học Bash để kiểm tra **số lượng đối số**.
- `[[ $file != *.csv ]]` so khớp **hậu tố theo mẫu**, không phụ thuộc việc glob có tìm thấy tệp trong CWD.
- `[[ ! -f $file ]]` kiểm tra đường dẫn trỏ tới tệp thường tại thời điểm đó.
- `"$file"` ở `printf` giúp giữ nguyên chuỗi, đặc biệt khi có khoảng trắng.

**Cách POSIX `sh` tương ứng:**

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE.csv\n' "$0" >&2
    exit 2
fi

file=$1

case "$file" in
    *.csv) ;;
    *) printf 'ERROR: yêu cầu hậu tố .csv\n' >&2; exit 2 ;;
esac

if [ ! -f "$file" ]; then
    printf 'ERROR: không có tệp thường\n' >&2
    exit 1
fi

printf 'Sẵn sàng xử lý: <%s>\n' "$file"
```

Hai script minh họa **kiểm tra đầu vào**, không tự đọc nội dung CSV hay cam kết tệp an toàn. Khi xử lý thật, hãy dùng parser CSV phù hợp, kiểm tra quyền/encoding và bắt lỗi từ thao tác mở tệp thay vì chỉ tin kết quả `-f`.

## 31. Kiểm thử những đầu vào dễ gây lỗi

Một điều kiện đúng trên đầu vào “đẹp” chưa chứng minh nó hoạt động với trường hợp biên. Khi kiểm thử, nên có ít nhất các nhóm:

| Nhóm dữ liệu | Ví dụ | Lỗi dễ phát hiện |
| --- | --- | --- |
| Chuỗi rỗng | `''` | Nhầm “rỗng” với “không truyền đối số” |
| Khoảng trắng | `'Báo cáo cuối kỳ.txt'` | Biến không quote trong `[ ... ]` |
| Dấu sao literal | `'*.txt'` | Pattern/globbing ngoài ý định |
| Tên bắt đầu bằng `-` | `'-draft.txt'` | Chương trình ngoài hiểu tên là option |
| Giá trị trông như Boolean | `'false'` | `[ "$value" ]` vẫn true |
| Số được viết thành chuỗi | `'09'`, `'abc'`, `''` | Trộn so sánh chuỗi và số học |
| Symlink bị đứt | `broken-link` | `-L` và `-e` cho kết quả khác |
| Tệp cuối không có LF | `last-line` | Vòng `read` có thể bỏ qua dòng cuối |
| Script chạy bằng shell khác | `sh script.sh` thay vì `bash script.sh` | `[[`, mảng và `((...))` không portable |

Trong Bash, bạn có thể viết một phép thử nhỏ để quan sát điều kiện khác nhau:

```bash
value='*.txt'

if [ "$value" = '*.txt' ]; then
    printf 'POSIX test: chuỗi giống hệt\n'
fi

if [[ $value == *.txt ]]; then
    printf 'Bash: giá trị khớp glob\n'
fi

if [[ $value == '*.txt' ]]; then
    printf 'Bash: chuỗi giống hệt literal\n'
fi
```

Ở đây cả ba điều kiện có thể đúng, **nhưng vì hai lý do khác nhau**: kiểm tra thứ nhất và thứ ba là bằng nhau từng ký tự, còn kiểm tra thứ hai là pattern matching. Thử đổi `value='report.txt'` sẽ làm nổi bật sự khác biệt.

Trước khi chạy script có hành động ghi/xóa tệp, hãy kiểm tra **chỉ với đầu ra chẩn đoán hoặc dữ liệu thử**. Không sử dụng tên tệp của người dùng trong một câu lệnh được ghép lại rồi đưa cho `eval`/`Invoke-Expression`.

## 32. Bài tập thực hành

**Bài 1 — Trạng thái thay vì stdout.** Chạy `if true; then ...; fi` và `if false; then ...; else ...; fi`. Giải thích vì sao điều kiện không cần in chữ `true`/`false`.

**Bài 2 — `test` và `[`.** Viết hai điều kiện kiểm tra `name='Linh'`, một dùng `test "$name" = Linh` và một dùng `[ "$name" = Linh ]`. Chỉ ra vai trò của `]`.

**Bài 3 — Khoảng trắng.** Với `file='Báo cáo cuối kỳ.txt'`, so sánh `[ -n "$file" ]` và `[ -n $file ]`. Dự đoán số đối số thực trước khi thử trên Bash.

**Bài 4 — Biến rỗng.** Viết điều kiện phân biệt trường hợp không truyền đối số, truyền một đối số rỗng `""` và truyền một tên bình thường. Dùng `$#` và `-z`.

**Bài 5 — Chuỗi `false`.** Giải thích vì sao `[ 'false' ]` trả true theo phép kiểm tra chuỗi không rỗng. Viết một `case` xử lý `true`/`false` đúng nghĩa Boolean cấu hình.

**Bài 6 — Chuỗi và số.** So sánh mục đích của `[ "$a" = "$b" ]`, `[ "$a" -eq "$b" ]` và Bash `(( a == b ))`. Đầu vào nào cần xác thực trước?

**Bài 7 — Kiểm tra tệp.** Với một tệp thường, một thư mục và một symlink thử nghiệm, dự đoán kết quả `-e`, `-f`, `-d` và `-L`. Sau đó kiểm tra symlink khi đích bị xóa.

**Bài 8 — Quy tắc mẫu.** Với `value='report.txt'`, so sánh Bash `[[ $value == *.txt ]]` và `[[ $value == '*.txt' ]]`. Giải thích tác dụng của quoting ở vế phải.

**Bài 9 — POSIX `case`.** Thay một điều kiện Bash `[[ $file == *.csv ]]` bằng `case` chạy được với `/bin/sh`. Không dùng glob để liệt kê tệp trong thư mục.

**Bài 10 — Regex.** Dùng `[[ $value =~ ^[0-9]+$ ]]` để kiểm tra chuỗi số trong Bash. Thử `'008'`, `'abc'` và chuỗi rỗng. Vì sao toán tử `=~` không dùng được trong POSIX `test`?

**Bài 11 — Logic AND/OR.** Viết điều kiện yêu cầu một tên không rỗng **và** một tệp thường tồn tại bằng hai lệnh `[ ... ]` kết hợp `&&`. Tại sao không nên nhồi mọi thứ vào `[ ... -a ... ]`?

**Bài 12 — Bẫy ba ngôi.** Chạy `true && false || printf 'fallback\n'` và giải thích vì sao `fallback` xuất hiện. Viết lại bằng `if/else` để hai nhánh không lẫn nhau.

**Bài 13 — Vòng lặp.** Tạo vòng lặp POSIX `while [ "$i" -lt 3 ]` với `i=$((i+1))` và vòng Bash `while (( i < 3 ))`. So sánh tính di động và mã thoát khi kết thúc.

**Bài 14 — `set -e` và số học.** Trong một script Bash thử nghiệm, giải thích vì sao `((count++))` với `count=0` có thể làm `set -e` kết thúc script. Đề xuất `((count += 1))` và nêu giới hạn khi biểu thức cho kết quả 0.

**Bài 15 — Kiểm tra một lệnh ngoài.** Dùng `command -v git` trong `if`. Giải thích khác biệt giữa “có tên git theo cách shell phân giải” với “đang dùng đúng phiên bản git tin cậy”.

**Bài 16 — Port không hợp lệ.** Viết điều kiện từ chối `port=''`, `port='abc'`, `port='99999'`; chấp nhận `port='8080'`. Xác thực định dạng trước khi so sánh khoảng.

**Bài 17 — PowerShell.** Viết biểu thức tương đương với Bash `[[ $name == *.txt && -f $path ]]` trong PowerShell, dùng `-like`, `-and` và `Test-Path -LiteralPath ... -PathType Leaf`.

**Bài 18 — Tương thích shell.** Một script ghi `#!/bin/sh` nhưng dùng `[[ ... ]]` và `(( ... ))`. Đề xuất hai lựa chọn: chuyển hợp đồng runtime sang Bash hoặc viết lại bằng `[ ... ]`, `case` và `$(( ... ))`.

**Bài 19 — Bảo mật.** Đường dẫn có dấu cách, dấu `-` ở đầu và ký tự `[`/`]`. Chọn cách kiểm tra và cách truyền nguyên vẹn đường dẫn cho một ứng dụng ngoài. Vì sao `test -f` không bảo đảm thao tác ghi/xóa sẽ thành công?

**Bài 20 — Tình huống tổng hợp.** Hoàn thiện hai script của mục 30: nhận đúng một tệp CSV, in lỗi vào stderr, trả mã thoát `2` khi tham số sai, trả `1` khi tệp không tồn tại và `0` khi kiểm tra thành công. Thử tên tệp có khoảng trắng trên cả Bash và POSIX `sh`.

## 33. Ghi nhớ

- **`if` và `while` kiểm tra trạng thái thoát của lệnh**, không phải chữ `true`/`false` trên stdout.
- **`test ...` và `[ ... ]` thuộc POSIX shell**; trong `[ ... ]`, dấu `]` là đối số kết thúc riêng, phải có khoảng trắng thích hợp.
- **`[[ ... ]]` là cấu trúc của Bash và một số shell khác**, không phải cú pháp POSIX `sh` dùng được ở mọi nơi.
- **Quote biến trong `test`/`[`**, nhất là đường dẫn có khoảng trắng, biến rỗng và ký tự wildcard.
- **`=` so sánh chuỗi, `-eq` so sánh số**; kiểm tra định dạng dữ liệu trước khi thực hiện số học.
- **Bash `[[ $x == pattern ]]` dùng glob** ở vế phải không quote; **`[[ $x == "$y" ]]` so sánh nguyên văn** với chuỗi biến `y`.
- **`=~` trong Bash dùng regex mở rộng**, khác glob. POSIX `sh` có thể dùng `case` cho pattern matching portable.
- **Dùng `&&`/`||` giữa các lệnh `[ ... ]`**, tránh phụ thuộc `-a`/`-o` mơ hồ trong một biểu thức dài.
- **`(( expression ))` là lệnh số học Bash**, còn `$(( expression ))` là mở rộng số học hỗ trợ trong POSIX shell.
- **Các phép kiểm tra tệp chỉ mô tả trạng thái tại thời điểm kiểm tra**; thao tác đọc/ghi/xóa thực tế vẫn có thể thất bại.
- **PowerShell dùng `if (...)`, `-eq`, `-like`, `-match`, `Test-Path` và `-and`/`-or`**, không sao chép trực tiếp cú pháp Bash.
- **Kiểm tra trên interpreter và môi trường đích**, đặc biệt khi script chuyển giữa Bash, `/bin/sh`, PowerShell, IDE, CI và container.

Nắm rõ sự khác biệt giữa **lệnh `test`, cú pháp `[ ... ]` và phần mở rộng `[[ ... ]]` của Bash** giúp bạn viết điều kiện có ý nghĩa chính xác, giữ đúng dữ liệu đối số, giảm lỗi khó đoán khi đổi shell và xây dựng script dòng lệnh an toàn, dễ kiểm chứng.
