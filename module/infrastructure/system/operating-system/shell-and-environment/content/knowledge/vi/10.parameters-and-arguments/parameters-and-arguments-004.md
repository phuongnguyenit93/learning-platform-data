# Phân biệt các cách mở rộng danh sách tham số trong Bash

> **Chương:** Tham số và đối số
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script nhận ba tham số: tên tệp `bao cao.txt`, một chuỗi rỗng `""` và mẫu ký tự `*.log`. Nếu dùng `"$@"`, Bash có thể truyền nguyên vẹn ba tham số cho chương trình khác. Nếu dùng `"$*"`, toàn bộ tham số bị ghép thành **một chuỗi**. Nếu bỏ dấu nháy với `$@` hoặc `$*`, các quy tắc *word splitting* và *pathname expansion* có thể làm mất đối số rỗng, chia tên chứa dấu cách hoặc mở rộng dấu `*` theo những tệp thực sự tồn tại.

Vì thế, hiểu đúng cách mở rộng **danh sách tham số** là điều kiện tiên quyết để viết wrapper script, vòng lặp, bộ xử lý dòng lệnh và chương trình tự động hóa Bash đáng tin cậy. Bài viết phân biệt đầy đủ các dạng `$@`, `$*`, `"$@"`, `"$*"`, cũng như các dạng tương ứng của **mảng Bash** như `"${array[@]}"` và `"${array[*]}"`.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tham số vị trí `$0`, `$1`, `$2`..., `$#`, `$@`, `$*` và cách truy cập tham số thứ 10 bằng `${10}`.
2. Giải thích vì sao `"$@"` giữ số lượng, thứ tự và ranh giới tham số, kể cả tham số rỗng.
3. Hiểu khác biệt giữa `$@`, `$*`, `"$@"` và `"$*"`; dự đoán ảnh hưởng của `IFS`, khoảng trắng và ký tự glob.
4. Phân biệt mảng Bash `"${array[@]}"` và `"${array[*]}"` với `"${array}"`, `${#array[@]}` và các phép cắt mảng.
5. Sử dụng `set --`, `shift`, `for arg in "$@"` và cách chuyển tiếp tham số tới lệnh khác.
6. Nhận diện khác biệt giữa danh sách tham số trong Bash với một chuỗi ghép thủ công, với POSIX `sh` và với PowerShell.
7. Xây dựng các script xử lý đối số an toàn, đặc biệt khi có khoảng trắng, ký tự `*`, dấu `-` đầu tên tệp hoặc tham số không được cung cấp.
8. Phân biệt nội dung được in ra với **số lượng đối số thực sự** mà lệnh đã nhận.

## 2. Tham số và đối số trong Bash là gì?

**Đối số** (*argument*) là giá trị được cung cấp khi gọi một lệnh hoặc function. **Tham số vị trí** (*positional parameter*) là cách shell truy cập các đối số của script, function hoặc một ngữ cảnh tham số cụ thể.

Ví dụ người dùng gọi:

```bash
bash ./inspect.sh 'bao cao.txt' '' '*.log'
```

Trong file `inspect.sh`:

| Cú pháp | Ý nghĩa | Giá trị ở ví dụ |
| --- | --- | --- |
| `$0` | Tên dùng để gọi script hoặc shell, tùy cách chạy. | `./inspect.sh` |
| `$1` | Đối số vị trí thứ nhất. | `bao cao.txt` |
| `$2` | Đối số thứ hai. | Chuỗi rỗng `''` |
| `$3` | Đối số thứ ba. | Chuỗi literal `*.log` |
| `$#` | **Số đối số vị trí** hiện có, không đếm `$0`. | `3` |
| `$@` | Toàn bộ đối số vị trí, cách mở rộng còn tùy quoting. | Ba đối số |
| `$*` | Toàn bộ đối số vị trí, với quy tắc ghép đặc biệt khi có nháy kép. | Ba đối số hoặc một chuỗi ghép |

Khi gọi function Bash, các biến `$1`, `$2`... bên trong function mô tả **đối số của chính function**. Sau khi function kết thúc, tập tham số của ngữ cảnh gọi nó được khôi phục. Điều này khác với việc đọc một biến môi trường như `$PATH`, vốn không phải một danh sách tham số vị trí.

### Tham số thứ 10 trở đi

Cần dùng ngoặc nhọn để phân định số nhiều chữ số:

```bash
# Ví dụ khi script đã nhận ít nhất 10 đối số:
printf 'First: <%s>\n' "$1"
printf 'Tenth: <%s>\n' "${10}"
```

Viết `$10` không có ngoặc nhọn thường được hiểu thành `$1` cộng ký tự `0`, **không** phải tham số vị trí thứ 10. Kiểm tra `$#` trước khi đọc các tham số bắt buộc để tránh trường hợp thiếu đối số, nhất là khi bật `set -u`.

## 3. Bảng so sánh quan trọng nhất: `$@`, `$*`, `"$@"`, `"$*"`

Giả sử Bash đang giữ ba đối số: `alpha beta`, chuỗi rỗng và `*.txt`. Bốn cách viết cho hành vi khác nhau:

| Cách mở rộng | Số từ/đối số được tạo | Ranh giới và nội dung được bảo toàn? | Nên dùng khi nào? |
| --- | --- | --- | --- |
| `"$@"` | **Mỗi tham số vị trí tạo một từ riêng**; không có tham số thì không tạo từ. | **Có**, kể cả rỗng, dấu cách và glob. | Chuyển tiếp nguyên vẹn đối số, xử lý từng tham số. |
| `"$*"` | **Một từ duy nhất** gồm các giá trị được nối với nhau. | **Không giữ ranh giới**; những chỗ tách ban đầu không thể khôi phục chắc chắn. | Khi thực sự muốn một chuỗi tổng hợp để hiển thị. |
| `$@` không nháy | Các giá trị có thể tiếp tục bị tách trường và glob. | **Không**: đối số chứa khoảng trắng có thể tách, đối số rỗng có thể biến mất. | Hầu như không nên dùng để chuyển tiếp dữ liệu. |
| `$*` không nháy | Có thể bị tách trường và glob theo quy tắc shell. | **Không**; thường mất cấu trúc danh sách. | Hầu như không nên dùng để chuyển tiếp dữ liệu. |

Cần hiểu sự khác biệt ở **danh sách đối số mà lệnh nhận**, không phải chỉ so sánh văn bản `echo` in ra. Một chuỗi có dấu cách có thể nhìn giống nhiều đối số khi in lên màn hình, nhưng chương trình được gọi thấy chúng khác nhau.

> **Quy tắc thực hành:** Khi muốn “chuyển toàn bộ đối số script sang lệnh hoặc function khác mà không làm thay đổi chúng”, hãy bắt đầu bằng `"$@"`. Dùng `"$*"` khi yêu cầu thật sự là **tổng hợp danh sách thành một chuỗi**.

## 4. Thực nghiệm đếm đối số: cách nhìn đáng tin cậy

Để quan sát số lượng đối số thực, tạo một function chỉ đọc và in dữ liệu nhận được:

```bash
#!/usr/bin/env bash

show_args() {
    local label=$1
    shift

    printf '%s — count=%s\n' "$label" "$#"

    local index=1
    local value
    for value in "$@"; do
        printf '  arg[%s]=<%s>\n' "$index" "$value"
        index=$((index + 1))
    done
}

set -- 'alpha beta' '' '*.txt'

show_args 'quoted @' "$@"
show_args 'quoted *' "$*"
```

Đầu ra dự kiến với `IFS` mặc định:

```text
quoted @ — count=3
  arg[1]=<alpha beta>
  arg[2]=<>
  arg[3]=<*.txt>
quoted * — count=1
  arg[1]=<alpha beta  *.txt>
```

Dòng thứ ba của lời gọi đầu tiên giữ literal `*.txt` nhờ `"$@"`. Ở lời gọi `"$*"`, các giá trị được ghép thành một chuỗi; vì tham số thứ hai rỗng, có **hai dấu cách liên tiếp** giữa phần đầu và phần cuối khi dấu nối của `IFS` là dấu cách.

`show_args` giúp bạn quan sát **ranh giới tham số**. Khi gặp một ví dụ lệnh phức tạp, đây là cách kiểm tra tốt hơn so với chỉ chạy `echo $@`.

### Vì sao function tự dùng `shift`?

Ở đầu function, `$1` là nhãn `quoted @` hoặc `quoted *` do người gọi truyền để mô tả phép thử. `shift` loại bỏ **tham số thứ nhất trong tập tham số của function**, sau đó `$#` đếm đúng các tham số dữ liệu cần kiểm tra. Nó không sửa tham số vị trí của script cha khi function trả về.

## 5. `"$@"`: giữ nguyên từng đối số

`"$@"` có cách mở rộng đặc biệt trong nháy kép: mỗi tham số vị trí được bảo vệ thành **một từ riêng**. Điều này khác với nhiều biểu thức khác trong nháy kép, thường tạo một từ tổng hợp.

```bash
set -- 'a b' '' '*.log'

for arg in "$@"; do
    printf 'Value: <%s>\n' "$arg"
done
```

Kết quả:

```text
Value: <a b>
Value: <>
Value: <*.log>
```

Các thuộc tính được giữ nguyên:

- **Thứ tự:** `a b` đứng trước chuỗi rỗng, rồi `*.log`.
- **Số lượng:** Có đúng ba lượt lặp.
- **Khoảng trắng:** `a b` vẫn là một đối số.
- **Đối số rỗng:** Không biến mất.
- **Ký tự glob:** `*.log` vẫn là literal, không biến thành danh sách tệp hiện có.
- **Ký tự shell đặc biệt:** Một chuỗi chứa `;`, `|` hay `$(` được truyền như dữ liệu, không tự được phân tích lại thành câu lệnh.

### Không có đối số khác với có một đối số rỗng

```bash
show_count() {
    printf 'count=%s\n' "$#"
}

set --
show_count "$@"       # count=0

set -- ''
show_count "$@"       # count=1
```

Bộ tham số rỗng và bộ tham số có một chuỗi rỗng là **hai trạng thái khác nhau**. Dùng `"$@"` giúp bảo toàn phân biệt đó. Đây là lý do các wrapper CLI có thể xử lý chính xác trường hợp “người dùng không truyền đường dẫn” khác với “người dùng truyền một đường dẫn rỗng”.

## 6. `"$*"`: gộp tất cả thành một chuỗi

Khi được đặt trong nháy kép, `"$*"` ghép các tham số vị trí thành **một từ**, dùng **ký tự đầu tiên của `IFS`** để nối giữa các giá trị. Nếu `IFS` chưa đặt, dấu cách được dùng làm dấu nối; nếu `IFS` là chuỗi rỗng, các giá trị được nối liền không có dấu phân cách.

```bash
set -- 'north zone' '' 'south'

show_count() {
    printf 'count=%s\n' "$#"
    printf 'value=<%s>\n' "$1"
}

show_count "$*"
```

Với `IFS` mặc định, kết quả:

```text
count=1
value=<north zone  south>
```

Đây là **một đối số** có hai dấu cách liên tiếp, không phải ba đối số.

### Cạm bẫy: không thể khôi phục ranh giới ban đầu chắc chắn

Hai tập tham số khác nhau:

```bash
set -- 'a b' 'c'
```

và:

```bash
set -- 'a' 'b c'
```

đều có thể thành cùng một chuỗi `a b c` khi dùng `"$*"` với dấu nối là dấu cách. Sau khi ghép, dữ liệu đã mất thông tin ranh giới. Vì vậy `"$*"` không nên dùng để lưu danh sách tham số rồi “tách lại” với kỳ vọng khôi phục nguyên trạng.

Đối với file log chỉ dành cho con người, `"$*"` đôi khi đủ để hiển thị ngắn gọn; nhưng nếu cần log không nhập nhằng, hãy biểu diễn từng phần tử riêng, che giá trị nhạy cảm và chọn định dạng có quy tắc escape rõ ràng.

## 7. `IFS` thay đổi `"$*"` như thế nào?

`IFS` (*Internal Field Separator*) là biến shell ảnh hưởng tới một số phép tách trường và tới dấu nối của `"$*"`.

```bash
set -- 'red blue' '' 'green'

(
    IFS=:
    printf 'Joined with colon: <%s>\n' "$*"
)

(
    IFS=''
    printf 'Joined without separator: <%s>\n' "$*"
)
```

Kết quả dự kiến:

```text
Joined with colon: <red blue::green>
Joined without separator: <red bluegreen>
```

Dấu `:` là ký tự đầu của `IFS` trong ví dụ thứ nhất, nên xuất hiện giữa các tham số. Tham số rỗng vẫn tạo vị trí nối, dẫn đến hai dấu `:` cạnh nhau. Trong ví dụ thứ hai, `IFS` rỗng nên không có ký tự nối.

Nếu `IFS` là một chuỗi nhiều ký tự, ví dụ `IFS=':,'`, dạng `"$*"` sử dụng **ký tự đầu tiên**, tức `:`, làm dấu nối; nó không chèn toàn bộ chuỗi `:,` giữa các phần tử.

### Có nên sửa IFS trong script?

Việc gán lại `IFS` trong shell có thể thay đổi các thao tác khác ở cùng phạm vi. Các ví dụ đặt nó trong nhóm lệnh `(...)` để giới hạn tác động vào subshell. Khi viết script thực tế, tránh đổi `IFS` toàn cục rồi quên khôi phục, vì điều đó làm các phép mở rộng không quote hoặc thao tác `read` có thể thay đổi hành vi.

**Quan trọng:** `"$@"` giữ từng tham số riêng **bất kể `IFS` đang dùng ký tự nào**. Đây là một ưu điểm lớn của `"$@"` so với `"$*"`.

## 8. Vì sao `$@` và `$*` không nháy thường gây lỗi?

Khi các tham số được mở rộng **không đặt nháy**, dữ liệu có thể tiếp tục chịu *word splitting* và *pathname expansion*:

```bash
set -- 'alpha beta' '' '*.txt'

# Không nên dùng làm mẫu chuyển tiếp đối số thực tế:
# some-command $@
# some-command $*
```

Với `IFS` mặc định:

- `alpha beta` có thể bị chia thành `alpha` và `beta`.
- Tham số rỗng có thể bị loại bỏ.
- `*.txt` có thể mở rộng thành nhiều tệp `.txt` trong thư mục hiện tại.
- Số lượng và nội dung đối số cuối cùng có thể **thay đổi khi danh sách tệp thay đổi**.

Có thể quan sát mà không phụ thuộc glob của thư mục bằng cách tạm tắt glob trong một subshell:

```bash
show_args() {
    printf 'count=%s\n' "$#"
    local x
    for x in "$@"; do
        printf '<%s>\n' "$x"
    done
}

(
    set -f
    set -- 'alpha beta' '' 'gamma'
    show_args "$@"
    show_args $@
)
```

Với `IFS` mặc định, lần đầu có ba đối số (`alpha beta`, rỗng, `gamma`); lần sau thường có ba đối số **khác nội dung** (`alpha`, `beta`, `gamma`). Việc số lượng tình cờ vẫn bằng `3` không chứng minh dữ liệu được bảo toàn.

Dùng `set -f` trong bài thử để vô hiệu hóa pathname expansion; nó **không ngăn word splitting**. Trong thực tế, không dùng cách bỏ nháy rồi chỉ dựa vào `set -f` để xử lý danh sách tham số an toàn.

### Vì sao `$@` không nháy và `$*` không nháy vẫn là hai cú pháp khác nhau?

Bash định nghĩa hai tham số đặc biệt với các quy tắc mở rộng riêng; không nên coi chúng là tương đương tuyệt đối trong mọi ngữ cảnh. Điểm chung đáng nhớ để viết wrapper là **cả hai dạng không nháy đều không đáng tin để bảo toàn danh sách tùy ý**. Sự khác biệt mà hầu hết script cần khai thác là cặp có nháy kép: `"$@"` tách từng phần tử, `"$*"` nối thành một phần tử.

## 9. Đừng dùng `echo` làm công cụ kiểm tra số đối số

Các lệnh sau có thể trông giống nhau trên màn hình:

```bash
set -- 'a b' 'c'

echo "$@"
echo "$*"
```

Nhưng lời gọi đầu truyền **hai** đối số cho `echo`, còn lời gọi thứ hai truyền **một** đối số. Cả hai có thể in cùng `a b c`, nên nhìn stdout không đủ để kết luận.

Thay vì chỉ dùng `echo`, hãy dùng function đếm tham số như `show_args` hoặc `printf` với cách biểu diễn rõ ràng:

```bash
for arg in "$@"; do
    printf 'argument=<%s>\n' "$arg"
done
```

Khi cần ghi log có thể tái dựng cho người vận hành, Bash có định dạng `%q` của builtin `printf` giúp trình bày một đối số dưới dạng có thể quote cho Bash:

```bash
for arg in "$@"; do
    printf 'bash-quoted=%q\n' "$arg"
done
```

**Lưu ý:** `%q` là tính năng của **Bash**, không phải định dạng `printf` POSIX phổ quát; đầu ra dùng cú pháp shell nên không phải định dạng trao đổi dữ liệu đa ngôn ngữ. Không đưa mật khẩu hoặc token thật vào log dù đã quote.

## 10. Mảng Bash: `"${array[@]}"` và `"${array[*]}"`

Bash có **indexed arrays**: mỗi phần tử của mảng là một giá trị riêng, tương tự vai trò của một tham số vị trí.

```bash
files=('bao cao.txt' '' '*.log')

printf 'Element count=%s\n' "${#files[@]}"
```

Kết quả là `Element count=3`.

| Cú pháp với mảng Bash | Ý nghĩa |
| --- | --- |
| `"${files[@]}"` | **Mỗi phần tử thành một đối số riêng**, giữ cả chuỗi rỗng. |
| `"${files[*]}"` | **Tất cả phần tử thành một đối số**, nối theo ký tự đầu của `IFS`. |
| `${files[@]}` không nháy | Có thể bị tách trường và pathname expansion. |
| `${files[*]}` không nháy | Không bảo toàn ranh giới; có thể bị tách trường và pathname expansion. |
| `${files[0]}` | Lấy phần tử ở chỉ số `0` của mảng indexed. |
| `${#files[@]}` | Số **phần tử đã có** của mảng. |
| `"${!files[@]}"` | Danh sách các **chỉ số** hiện có, mỗi chỉ số là một từ riêng. |

Hai phép mở rộng quan trọng nhất tương ứng trực tiếp với `"$@"` và `"$*"`.

### Thử nghiệm trực tiếp

```bash
#!/usr/bin/env bash

show_args() {
    printf 'count=%s\n' "$#"
    local item
    for item in "$@"; do
        printf '  <%s>\n' "$item"
    done
}

files=('bao cao.txt' '' '*.log')

show_args "${files[@]}"
show_args "${files[*]}"
```

Đầu ra với `IFS` mặc định:

```text
count=3
  <bao cao.txt>
  <>
  <*.log>
count=1
  <bao cao.txt  *.log>
```

**Nguyên tắc mảng:** Khi muốn truyền tất cả phần tử mảng làm các đối số riêng, viết `"${array[@]}"`. Khi thật sự muốn **một chuỗi ghép**, chọn `"${array[*]}"` và hiểu rõ cách `IFS` định nghĩa dấu nối.

### Một nhầm lẫn phổ biến: `"$files"` không phải cả mảng

Với mảng indexed Bash, sử dụng `$files` mà không có chỉ số thường tham chiếu tới **phần tử chỉ số 0**, không phải toàn bộ mảng:

```bash
files=('one' 'two' 'three')

printf 'First=<%s>\n' "$files"
printf 'All count=%s\n' "${#files[@]}"
```

Kết quả là `First=<one>` và `All count=3`. Vì vậy, chuyển nguyên `"$files"` cho function khác không bảo toàn danh sách; phải dùng `"${files[@]}"`.

## 11. Mảng rỗng, phần tử rỗng và mảng có chỉ số thưa

Một **mảng không có phần tử** khác với **mảng có một phần tử là chuỗi rỗng**:

```bash
empty=()
one_empty=('')

show_args() {
    printf 'count=%s\n' "$#"
}

show_args "${empty[@]}"      # count=0
show_args "${one_empty[@]}"  # count=1
```

Trong trường hợp mảng indexed đơn giản này, cách mở rộng `"${array[@]}"` giữ đúng sự khác biệt. Tương tự, `"$@"` phân biệt không có tham số và một tham số rỗng.

### Mảng indexed không nhất thiết có chỉ số liên tiếp

```bash
values=()
values[2]='second'
values[5]='fifth'

printf 'Elements=%s\n' "${#values[@]}"
printf 'Indices: '
printf '<%s> ' "${!values[@]}"
printf '\n'
```

Số phần tử là `2`, dù chỉ số lớn nhất là `5`. Do vậy:

- `${#values[@]}` đếm các phần tử đã được gán, **không phải chỉ số lớn nhất cộng 1**.
- `"${!values[@]}"` cung cấp các chỉ số hiện có.
- `"${values[@]}"` cung cấp giá trị các phần tử đã có, không tự thêm chuỗi rỗng cho mọi chỉ số bị thiếu.

Thứ tự duyệt mảng indexed thông thường theo các chỉ số hiện có. Với associative array, cách quản lý khóa khác và không nên dựa vào một thứ tự cố định nếu ứng dụng không quy định tường minh.

## 12. Danh sách tham số và mảng: chuyển đổi qua lại

Trong Bash, có thể lưu danh sách tham số vị trí vào một mảng để xử lý mà **không mất ranh giới dữ liệu**:

```bash
set -- 'first path' '' '*.json'

args=("$@")
printf 'Saved=%s\n' "${#args[@]}"

# Sau khi xử lý mảng:
set -- "${args[@]}"

printf 'Restored=%s\n' "$#"
```

Kết quả:

```text
Saved=3
Restored=3
```

Các phép gán `args=("$@")` và `set -- "${args[@]}"` là hai thao tác tương ứng:

- Mỗi tham số vị trí trở thành **một phần tử mảng**.
- Mỗi phần tử mảng trở thành **một tham số vị trí**.

Những trường hợp tên có dấu cách, dấu sao hoặc chuỗi rỗng đều được bảo toàn. Không nên thay thế bằng:

```bash
# Ví dụ sai khi cần giữ ranh giới:
all="$*"
args=($all)
```

Chuỗi `all` không còn thông tin phân tách ban đầu; việc dùng `args=($all)` còn chịu word splitting và globbing. Không có phép tách ngược chung nào có thể khôi phục mọi danh sách đối số từ chuỗi `"$*"`.

## 13. Cắt danh sách tham số bằng Bash parameter expansion

Bash hỗ trợ cắt danh sách tham số mà không phải sửa nó bằng `shift`, ví dụ:

```bash
set -- 'program' 'first path' '' '*.txt'

show_args() {
    printf 'count=%s\n' "$#"
    local item
    for item in "$@"; do
        printf '<%s>\n' "$item"
    done
}

show_args "${@:2}"
show_args "${@:2:2}"
```

Ý nghĩa:

- `"${@:2}"` mở rộng các tham số vị trí từ `$2` trở đi (bỏ `$1`).
- `"${@:2:2}"` lấy hai tham số bắt đầu tại `$2`.
- Cặp nháy kép giữ ranh giới từng tham số, kể cả phần tử rỗng.

Kết quả hai lời gọi:

```text
count=3
<first path>
<>
<*.txt>
count=2
<first path>
<>
```

**Khác biệt quan trọng:** Đây là cách cắt danh sách của **Bash**, không phải cú pháp POSIX `sh` phổ quát. Khi dùng dạng offset `0`, Bash có quy tắc đặc biệt liên quan đến `$0`; người học nên bắt đầu với offset `1` cho `$1` và offset `2` cho `$2` để tránh nhầm.

Mảng cũng hỗ trợ lấy lát cắt:

```bash
items=('zero' 'one two' '' 'three')
show_args "${items[@]:1:2}"
```

Kết quả là **hai** đối số: `one two` và chuỗi rỗng. Khả năng cắt này không đòi hỏi ghép danh sách thành một chuỗi trung gian.

## 14. `set --` và `shift` thay đổi tham số vị trí thế nào?

**`set --`** thay thế các tham số vị trí của ngữ cảnh Bash hiện tại bằng những đối số sau `--`. **`shift`** bỏ một hoặc nhiều tham số đầu, dịch các tham số còn lại sang các vị trí `$1`, `$2`...

```bash
set -- 'first' 'second' 'third'

printf 'Before: count=%s first=<%s>\n' "$#" "$1"

shift
printf 'After one shift: count=%s first=<%s>\n' "$#" "$1"

shift 2
printf 'After two more shifts: count=%s\n' "$#"
```

Kết quả:

```text
Before: count=3 first=<first>
After one shift: count=2 first=<second>
After two more shifts: count=0
```

`shift` không nên được gọi với số lượng vượt quá số tham số hiện có nếu chưa kiểm tra; nó có thể báo lỗi. Trong bộ xử lý option, nên xác nhận `$#` trước khi đọc `$2` hoặc thực hiện `shift 2`.

### `set --` trong function và script

Ở cấp script, `set -- ...` thay đổi tập tham số vị trí của script từ thời điểm đó. Trong function, Bash sử dụng tập tham số vị trí riêng cho function; thay đổi bằng `shift` hoặc `set --` trong function không tự sửa tập tham số vị trí của lời gọi ngoài khi function trả về.

`set --` cũng là cách mô phỏng đối số để học mà không cần tạo một script riêng hoặc thay đổi biến hệ thống. Các ví dụ của bài đều ưu tiên `set --` với dữ liệu vô hại.

## 15. Vòng lặp `for arg in "$@"` và dạng `for arg`

Để duyệt tất cả tham số vị trí, hai mẫu sau hữu ích:

```bash
for arg in "$@"; do
    printf 'Value=<%s>\n' "$arg"
done
```

Trong Bash và POSIX shell, cú pháp `for arg; do ...; done` cũng duyệt các tham số vị trí tương tự:

```bash
for arg; do
    printf 'Value=<%s>\n' "$arg"
done
```

Cả hai cách đều có thể lặp đúng qua một tham số rỗng hoặc tên có khoảng trắng. Cách thứ nhất thể hiện rõ ý định ngay cả với người mới đọc shell script.

### Khi nào cần `while` và `shift`?

Khi parser cần **tiêu thụ** đối số theo cặp option–value, `while (($# > 0)); do ... shift ...; done` của Bash có thể thích hợp. Khi chỉ cần duyệt để xử lý từng đối số mà không thay danh sách, dùng `for item in "$@"` thường ngắn và an toàn hơn.

Ví dụ minh họa hai thao tác khác nhau:

```bash
set -- 'a b' 'c'

# Duyệt mà không đổi tập tham số:
for arg in "$@"; do
    printf 'Seen=<%s>\n' "$arg"
done

printf 'After for: %s\n' "$#"

# Tiêu thụ từng tham số:
while (($# > 0)); do
    printf 'Consume=<%s>\n' "$1"
    shift
done

printf 'After while: %s\n' "$#"
```

Dòng `After for` in `2`, còn `After while` in `0`.

## 16. Mẫu wrapper Bash chuyển tiếp tham số an toàn

Một wrapper thường cần gọi chương trình thật, đồng thời giữ nguyên toàn bộ đối số do người dùng cung cấp. Mẫu chính:

```bash
#!/usr/bin/env bash
set -euo pipefail

# some-command là tên minh họa, cần thay bằng công cụ thật.
exec some-command "$@"
```

Tác dụng của `"$@"`:

- Tên tệp `bao cao.txt` không bị tách.
- Một tham số rỗng không biến mất.
- Chuỗi `*.log` không bị glob thành tên tệp.
- Dữ liệu chứa `;`, `|` không tự tạo thêm câu lệnh shell.

Mẫu trên sử dụng Bash vì có `pipefail`. Trong script POSIX `sh` tối giản, có thể viết `exec some-command "$@"` nhưng không dùng `set -o pipefail` nếu cần tính tương thích POSIX.

**Lưu ý về công cụ đích:** Việc giữ đúng đối số không bảo đảm giá trị hợp lệ đối với công cụ. Nếu một đối số tên tệp bắt đầu bằng `-`, chương trình đích vẫn có thể coi nó là tùy chọn. Nếu công cụ hỗ trợ cú pháp kết thúc tùy chọn `--`, hãy áp dụng phù hợp với giao diện của công cụ đó; đừng chèn `--` vô điều kiện cho mọi chương trình.

### Không ghép đối số thành lệnh rồi `eval`

Mẫu không an toàn:

```text
# Không thực thi — ví dụ về thiết kế dễ sai:
command_line="some-command $*"
eval "$command_line"
```

Ở đây, các ranh giới đối số bị mất trong chuỗi; lần gọi `eval` còn **phân tích lại** dữ liệu như mã lệnh Bash. Nếu nội dung từ bên ngoài chứa cấu trúc shell, kết quả có thể thực thi lệnh ngoài ý muốn. Hãy truyền tên chương trình và các đối số **riêng biệt**, bằng `"${args[@]}"` hoặc `"$@"`, không bằng một chuỗi lệnh ghép thủ công.

## 17. Ví dụ thực tế: parser CLI giữ nguyên các tên tệp

Giả sử script chấp nhận cú pháp:

```text
bash inspect-files.sh [--mode MODE] [--] FILE...
```

Trong đó `--mode` nhận `check` hoặc `preview`, còn `--` kết thúc phần tùy chọn để các tên tệp bắt đầu bằng dấu `-` không bị hiểu là option của **script**.

```bash
#!/usr/bin/env bash
set -euo pipefail

usage() {
    printf 'Usage: %s [--mode check|preview] [--] FILE...\n' "$0" >&2
}

mode='check'

while (($# > 0)); do
    case "$1" in
        --mode)
            if (($# < 2)); then
                printf 'Missing value for --mode\n' >&2
                usage
                exit 2
            fi
            mode=$2
            shift 2
            ;;
        --)
            shift
            break
            ;;
        -*)
            printf 'Unknown option: %s\n' "$1" >&2
            usage
            exit 2
            ;;
        *)
            break
            ;;
    esac
done

case "$mode" in
    check|preview) ;;
    *)
        printf 'Unsupported mode: %s\n' "$mode" >&2
        exit 2
        ;;
esac

if (($# == 0)); then
    printf 'At least one FILE argument is required\n' >&2
    usage
    exit 2
fi

printf 'Mode: %s\n' "$mode"
printf 'Files: %s\n' "$#"

file_number=0
for file in "$@"; do
    file_number=$((file_number + 1))
    printf 'File %s: <%s>\n' "$file_number" "$file"
done
```

Script này **chỉ in dữ liệu**, không mở, thay đổi hoặc xóa tệp. Nó có các đặc điểm tốt:

1. Kiểm tra có đủ tham số cho `--mode` trước khi đọc `$2`.
2. Dùng `shift 2` sau khi nhận option có giá trị và `shift` một lần để bỏ `--`.
3. Dừng phân tích option khi gặp đối số tệp đầu tiên hoặc `--`.
4. Dùng `"$@"` cho các tên tệp còn lại, không mất ranh giới.
5. In giá trị với `printf '%s'`, không để dữ liệu thành format string.
6. Không dùng `eval`, không dựa vào `ls` hay tách bằng khoảng trắng.

Ví dụ gọi:

```bash
bash inspect-files.sh --mode preview -- 'bao cao.txt' '' '*.log' '-draft.txt'
```

Kết quả gồm `Files: 4` và bốn tên tệp đúng như truyền vào. Dấu `--` ở đây bảo vệ cách **script phân tích tham số**, không tự bảo vệ mọi chương trình mà script có thể gọi ở bước sau.

## 18. Trường hợp Bash gọi Bash con bằng `bash -c`

Một cạm bẫy khác là lệnh:

```bash
bash -c 'printf "arg1=<%s>\n" "$1"' 'first'
```

Với `bash -c COMMAND_STRING ARG0 ARG1 ...`, **đối số đầu tiên sau chuỗi lệnh** được dùng làm `$0` của Bash con, **không phải `$1`**. Nếu không để ý, bạn có thể nghĩ lệnh đã “làm mất” đối số đầu tiên.

Mẫu truyền toàn bộ tham số một cách có chủ đích:

```bash
set -- 'a b' '' '*.log'

bash -c '
    printf "Bash child argc=%s\n" "$#"
    for value in "$@"; do
        printf "<%s>\n" "$value"
    done
' bash "$@"
```

Đối số `bash` sau chuỗi lệnh trở thành `$0` ở Bash con. Các phần tử của `"$@"` ở Bash cha trở thành `$1`, `$2`, `$3`... trong con; Bash con nhận đúng ba đối số. Đây là cách sử dụng `bash -c` không chắp nội dung người dùng vào `COMMAND_STRING`.

Khi gọi chương trình khác bình thường, không cần thêm lớp `bash -c`; ưu tiên gọi trực tiếp `some-command "$@"` để tránh thêm một lượt phân tích cú pháp shell.

## 19. Vòng lặp, pipeline và cách tạo mảng từ dữ liệu

Danh sách tham số và mảng có thể được xây dựng từ kết quả một chương trình khác. Cần chú ý rằng đầu ra văn bản có newline **không phải** định dạng an toàn cho mọi tên tệp: tên tệp Unix có thể chứa cả newline.

Không nên viết:

```text
# MẪU KHÔNG AN TOÀN — KHÔNG CHẠY
files=($(find . -type f))
some-command ${files[@]}
```

Mẫu này bị tách trường và glob, mất các tên có dấu cách hoặc newline.

### Một mẫu Bash bảo toàn tên tệp bằng NUL

Khi công cụ `find` hỗ trợ `-print0`, có thể dùng `read -r -d ''` và process substitution của Bash:

```bash
#!/usr/bin/env bash

files=()

while IFS= read -r -d '' path; do
    files+=("$path")
done < <(find . -type f -print0)

printf 'Collected=%s\n' "${#files[@]}"

for file in "${files[@]}"; do
    printf 'File=<%s>\n' "$file"
done
```

Trong ví dụ:

- `find ... -print0` phân tách đường dẫn bằng byte NUL thay vì newline.
- `read -r -d ''` đọc từng phần tới byte NUL trong Bash, không biến backslash thành escape.
- `files+=("$path")` thêm **một phần tử nguyên vẹn**.
- `"${files[@]}"` duyệt giữ nguyên từng phần tử.

Đây là mẫu của **Bash** và cần `find` hỗ trợ `-print0`; không coi `read -d`, process substitution hay `-print0` là cú pháp POSIX `sh` phổ quát.

### Vì sao không nên đưa vòng `while` sang cuối pipeline?

Trong Bash thông thường, cú pháp `producer | while ...; do ...; done` có thể thực thi phần vòng lặp trong subshell. Mảng được sửa bên trong subshell khi đó không tự xuất hiện ở shell cha sau pipeline. Dạng `done < <(producer)` ở ví dụ trên giúp vòng `while` chạy trong shell hiện tại; cần hiểu phạm vi biến khi tự động hóa.

## 20. `IFS`, quoting, `PATH` và an toàn thực thi

Một số vấn đề gần với bài học này nhưng không thể bỏ qua:

**`IFS` không phải danh sách tham số.** Nó là biến quy định các ký tự phân cách trong những phép tách trường của shell. Thay `IFS` không biến một chuỗi nối từ `"$*"` thành một mảng có thể khôi phục hoàn hảo.

**`PATH` không phải `$@`.** `PATH` là một biến môi trường chứa danh sách thư mục tìm chương trình (thường dùng dấu `:` trên Unix và `;` trên Windows). Còn `$@` là các tham số vị trí hiện tại của Bash. Không dùng `$PATH` để suy ra danh sách đối số script.

**Quoting không thay thế xác thực dữ liệu.** `"$@"` và `"${array[@]}"` bảo toàn dữ liệu khỏi bị shell vô tình tách/glob, nhưng không ngăn chương trình đích diễn giải đối số thành tùy chọn nguy hiểm hoặc đường dẫn không được phép.

**Không in bí mật.** Nhiều tham số dòng lệnh có thể chứa token, tên người dùng hoặc đường dẫn riêng. Hàm in mọi đối số chỉ nên dùng trong bài thực hành với dữ liệu giả; ở hệ thống thực tế, cần kiểm soát log và loại bỏ thông tin nhạy cảm.

**Không suy shell theo hệ điều hành.** Bash trên Linux, macOS, WSL hay Git Bash có cú pháp tham số Bash. PowerShell chạy trên Linux vẫn sử dụng cú pháp PowerShell, không tự hiểu `"$@"` như Bash.

## 21. So sánh ngắn với POSIX `sh` và PowerShell

| Nhu cầu | Bash | POSIX `sh` | PowerShell |
| --- | --- | --- | --- |
| Đọc số đối số vị trí | `"$#"` | `"$#"` | Tùy cơ chế tham số, ví dụ `$args.Count` với đối số không gắn tham số định danh. |
| Chuyển toàn bộ đối số vị trí | `"$@"` | `"$@"` | Dùng danh sách/mảng và cơ chế truyền đối số của PowerShell; không dùng cú pháp Bash. |
| Ghép thành một chuỗi | `"$*"` | `"$*"` | Ví dụ `($items -join ' ')` nếu thật sự muốn một chuỗi. |
| Mảng | `"${array[@]}"` | Không có indexed array tương đương trong chuẩn POSIX. | `@(...)`, biến mảng và splatting khi phù hợp. |
| Dịch tham số đầu | `shift` | `shift` | Điều chỉnh mảng hoặc bind tham số theo cách của PowerShell. |
| Cắt tham số bằng slice | `"${@:2}"` (Bash) | Không bảo đảm có slice tương đương. | Truy cập/cắt mảng bằng cú pháp PowerShell. |

Trong PowerShell, `$args` là biến tự động chứa **các đối số chưa được ràng buộc với tham số khai báo** ở những ngữ cảnh như function hoặc script. Nó không luôn tương đương một-một với `"$@"` của Bash, đặc biệt khi script có `param(...)`. Ngoài ra, việc truyền đối số tới chương trình native còn phụ thuộc phiên bản PowerShell và quy tắc gọi chương trình.

Ví dụ một function nhận một danh sách giá trị còn lại rồi xử lý theo từng phần tử:

```powershell
function Show-Items {
    param(
        [Parameter(ValueFromRemainingArguments = $true)]
        [string[]] $Items
    )

    Write-Output "Count: $($Items.Count)"
    foreach ($item in $Items) {
        Write-Output "Item: [$item]"
    }
}

Show-Items 'one two' 'three'
```

PowerShell quản lý các đối số thành giá trị và đối tượng theo cơ chế riêng; không chuyển nguyên script Bash với `"$@"`, `IFS` hay `set --` sang PowerShell rồi mong có cùng cách phân giải.

## 22. Bài tập tự kiểm tra

### Bài 1 — Hai cách mở rộng có quote

```bash
set -- 'a b' '' '*.txt'
```

**Hỏi:** `show_args "$@"` và `show_args "$*"` nhận bao nhiêu đối số (giả sử `show_args` chỉ đếm đúng các đối số được gọi)?

**Đáp án gợi ý:** `"$@"` cho **3** đối số, còn `"$*"` cho **1** đối số ghép.

### Bài 2 — Không có đối số và một chuỗi rỗng

```bash
set --
printf 'Count=%s\n' "$#"

set -- ''
printf 'Count=%s\n' "$#"
```

**Hỏi:** Hai lần in là gì và chúng liên quan thế nào đến `"$@"`?

**Đáp án gợi ý:** Lần lượt `Count=0` và `Count=1`. `"$@"` bảo toàn khác biệt: tập rỗng không tạo đối số, còn một tham số rỗng tạo một đối số rỗng.

### Bài 3 — Dấu nối IFS

```bash
set -- 'a b' '' 'c'
(
    IFS=:
    printf '<%s>\n' "$*"
)
```

**Đáp án gợi ý:** `<a b::c>`. `"$*"` ghép các giá trị theo dấu `:`; phần tử giữa rỗng.

### Bài 4 — Mảng Bash

```bash
items=('first file' '' '*.json')
```

**Hỏi:** Viết lệnh truyền đúng ba phần tử của mảng tới function `inspect` mà không glob và không làm mất chuỗi rỗng.

**Đáp án gợi ý:**

```bash
inspect "${items[@]}"
```

Không dùng `inspect "$items"` vì như vậy không truyền toàn mảng.

### Bài 5 — Tham số thứ 10

**Hỏi:** Vì sao phải viết `"${10}"` thay cho `"$10"` khi muốn đọc tham số thứ mười?

**Đáp án gợi ý:** `${10}` phân định số chỉ vị trí là `10`; `$10` thường được hiểu là `$1` theo sau ký tự `0`.

### Bài 6 — `shift` và danh sách hiện tại

```bash
set -- 'A' 'B' 'C'
shift 2
```

**Hỏi:** `$#` và `$1` còn bao nhiêu/giá trị gì?

**Đáp án gợi ý:** `$#` bằng `1`, `$1` bằng `C`.

### Bài 7 — `bash -c`

```bash
bash -c 'printf "<%s>\n" "$1"' 'hello'
```

**Hỏi:** Vì sao dòng lệnh trên không in `hello` như tham số `$1` của shell con? Sửa thế nào?

**Đáp án gợi ý:** `hello` được dùng làm `$0`. Cần truyền một `$0` tường minh rồi mới truyền dữ liệu:

```bash
bash -c 'printf "<%s>\n" "$1"' bash 'hello'
```

### Bài 8 — Nguy cơ của dạng không quote

```bash
set -- 'bao cao.txt' '*.log'
some-command $@
```

**Hỏi:** Có thể xảy ra những thay đổi nào trước khi `some-command` nhận đối số?

**Đáp án gợi ý:** `bao cao.txt` có thể bị tách theo dấu cách; `*.log` có thể mở rộng theo các tệp `.log` hiện có. Cần dùng `some-command "$@"` nếu mục tiêu là chuyển tiếp nguyên trạng.

### Bài 9 — Phân biệt số phần tử mảng và chỉ số

```bash
values=()
values[2]='two'
values[7]='seven'
```

**Hỏi:** `${#values[@]}` bằng bao nhiêu? Có thể dùng `"${!values[@]}"` để xem điều gì?

**Đáp án gợi ý:** Số phần tử bằng `2`, không phải `8`. `"${!values[@]}"` mở rộng các chỉ số đã tồn tại, ở đây là `2` và `7`.

### Bài 10 — Chọn thiết kế wrapper

Một script cần chuyển tiếp mọi tham số người dùng sang một công cụ khác và có thể gặp tên tệp chứa ký tự `;`, `*`, khoảng trắng và chuỗi rỗng. Có người đề xuất ghép chúng bằng `command_line="$*"` rồi `eval "$command_line"`.

**Hỏi:** Vì sao thiết kế này sai và cần thay bằng gì?

**Đáp án gợi ý:** `"$*"` làm mất ranh giới của danh sách; `eval` có thể diễn giải dữ liệu thành mã shell. Cần gọi công cụ trực tiếp cùng danh sách đối số riêng, chẳng hạn `exec some-command "$@"`, đồng thời kiểm tra hợp lệ theo giao diện công cụ.

## 23. Ghi nhớ

- **`"$@"` là lựa chọn mặc định để chuyển tiếp danh sách tham số vị trí trong Bash**: mỗi giá trị là một đối số, giữ cả chuỗi rỗng, khoảng trắng và ký tự glob.
- **`"$*"` gộp các tham số thành một chuỗi**, nối bằng ký tự đầu của `IFS`; không thể dựa vào nó để khôi phục ranh giới ban đầu.
- **`$@` và `$*` không quote dễ làm mất cấu trúc dữ liệu** do word splitting và pathname expansion.
- **`"${array[@]}"` tương ứng với `"$@"` cho mảng Bash**; còn `"${array[*]}"` tương ứng với `"$*"` khi muốn một chuỗi ghép.
- **`$#` đếm tham số vị trí, `${#array[@]}` đếm phần tử mảng**; `${10}` dùng để đọc tham số thứ mười.
- **`shift` và `set --` thay đổi danh sách tham số hiện tại**, còn slicing như `"${@:2}"` giúp lấy phần danh sách mà không sửa nó trong Bash.
- **Không ghép tham số thành chuỗi lệnh rồi `eval`**. Hãy tách dữ liệu khỏi cú pháp, kiểm tra tùy chọn theo công cụ đích và bảo vệ các thông tin nhạy cảm khỏi log.

Nắm rõ các phép mở rộng này giúp viết wrapper, parser dòng lệnh, vòng lặp và pipeline Bash bảo toàn dữ liệu đầu vào, kiểm tra được hành vi và tránh những lỗi khó phát hiện khi tự động hóa trên Linux, macOS hay WSL.
