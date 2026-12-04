# Tham số hàm và phạm vi biến

## 1. Vì sao một hàm shell cần giao diện tham số rõ ràng?

Khi một tập lệnh lớn dần, ta thường tách các thao tác lặp lại thành **hàm**: kiểm tra đối số, chuẩn hóa đường dẫn, ghi log, xử lý một bản ghi hoặc gọi một chương trình con. Hai câu hỏi quyết định hàm đó có dễ dùng lại và đáng tin cậy hay không:

1. **Dữ liệu vào hàm bằng cách nào?** Qua đối số vị trí, biến môi trường, stdin hay dữ liệu được khai báo ở phạm vi khác?
2. **Thay đổi của hàm ảnh hưởng đến ai?** Chỉ trong lần gọi đó, script chứa hàm, shell tương tác hay cả tiến trình con?

Nhầm lẫn giữa **tham số hàm** và **biến dùng chung** có thể khiến một hàm vô tình làm đổi đường dẫn, cấu hình hoặc trạng thái mà bước sau đang sử dụng. Ngược lại, nếu truyền nhiều tên tệp qua một chuỗi rồi tự tách bằng khoảng trắng, tên chứa dấu cách và ký tự đặc biệt có thể bị hỏng.

Bài học thuộc chương **Hàm và thư viện** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là làm chủ Bash và shell kiểu POSIX, đối chiếu PowerShell, áp dụng quoting, biến môi trường, đường dẫn, pipeline và mã thoát để viết các hàm cùng thư viện tự động hóa **an toàn, dễ kiểm tra**.

### 1.1. Mô hình dữ liệu đi qua hàm

```mermaid
flowchart LR
    C["Script gọi"] -->|"Đối số của một lần gọi"| F["Hàm"]
    E["Biến của shell và môi trường"] -.->|"Có thể được đọc"| F
    F -->|"stdout: dữ liệu"| D["Bước xử lý kế tiếp"]
    F -->|"stderr: chẩn đoán"| L["Terminal hoặc log"]
    F -->|"return: mã trạng thái"| C
    F -.->|"Có thể sửa biến chung nếu không cô lập"| E
```

Sơ đồ thể hiện một **quy ước thiết kế** chứ không phải luật ngôn ngữ: hàm có thể đọc/sửa biến bên ngoài nếu shell cho phép. Bài sẽ chỉ rõ khi nào điều đó xảy ra và cách tránh tác dụng phụ ngoài ý muốn.

## 2. Khai báo và gọi hàm trong shell POSIX

Một cú pháp khai báo hàm di động trên shell kiểu POSIX:

```sh
greet() {
    printf 'Xin chao, %s\n' "$1"
}

greet 'Mai'
greet 'Minh Anh'
```

Mỗi lần gọi `greet` cung cấp một tập đối số mới. Trong phần thân hàm:

- `$1` là đối số thứ nhất.
- `$2` là đối số thứ hai, tiếp tục đến `$9`.
- `$#` là **số lượng đối số** của lần gọi hiện tại.
- `"$@"` biểu diễn **từng đối số riêng biệt**, giữ ranh giới khi được quote.
- `"$*"` thông thường gộp tất cả thành **một chuỗi** theo ký tự đầu của `IFS`.

Trong shell POSIX, `$0` **không biến thành tên hàm**: nó thường vẫn là tên shell/script đang thực thi. Đây là điểm dễ nhầm khi sao chép ví dụ từ các ngôn ngữ mà đối tượng gọi tự mang tên của chính nó.

### 2.1. Tham số của hàm khác tham số của script gọi

```sh
#!/bin/sh

describe() {
    printf 'Trong ham: argc=%s\n' "$#"
    printf 'Trong ham: arg1=<%s>\n' "${1-}"
}

printf 'Script argc truoc: %s\n' "$#"
describe 'first value' second
printf 'Script argc sau: %s\n' "$#"
```

Hàm nhận hai đối số, dù script có thể được chạy với số đối số khác. **Bộ tham số vị trí của caller được khôi phục sau khi hàm kết thúc** trong ngữ cảnh shell thông thường; lời gọi `describe` không tự ghi đè danh sách đối số của script.

Để kiểm tra ý nghĩa `$0` và `$1` mà không phụ thuộc tệp ngoài:

```sh
show_args() {
    printf '0=<%s>; 1=<%s>; count=%s\n' "$0" "${1-}" "$#"
}
show_args 'hello world'
```

Ở đây `$1` là chuỗi `hello world` **một đối số**, còn `$0` không phải `show_args`.

### 2.2. Đối số thứ mười phải dùng ngoặc tham số

Trong shell POSIX, dùng `${10}` để lấy đối số thứ mười, thay vì `$10` (thường được hiểu là `$1` rồi ký tự `0`):

```sh
show_tenth() {
    printf 'Count=%s; tenth=<%s>\n' "$#" "${10-}"
}

show_tenth a b c d e f g h i 'ten th'
```

Dạng `${10-}` trong ví dụ trả chuỗi rỗng nếu tham số thứ mười không được cung cấp; khi biết chắc có đủ đối số có thể dùng `${10}`. Cần kiểm tra `$#` trước nếu tham số thứ mười là bắt buộc.

### 2.3. Kiểm tra số đối số là một phần giao diện

```sh
sum_two() {
    if [ "$#" -ne 2 ]; then
        printf 'Cach dung: sum_two NUMBER NUMBER\n' >&2
        return 2
    fi
    printf 'Da nhan hai gia tri: <%s> va <%s>\n' "$1" "$2"
}

if sum_two 3 5; then
    printf 'Goi ham hop le\n' >&2
else
    status=$?
    printf 'Goi ham loi, ma=%s\n' "$status" >&2
fi
```

Hàm ví dụ chỉ kiểm tra **số lượng**, chưa chứng minh hai giá trị là số. Nếu cần làm số học, phải kiểm tra định dạng và phạm vi trước khi tính. Trả trạng thái **2** ở đây là quy ước của hàm, không phải mã lỗi phổ quát của mọi công cụ.

## 3. Giữ nguyên ranh giới đối số: `"$@"`, `"$*"` và `shift`

Nếu một hàm xử lý danh sách tên tệp, giá trị có dấu cách, wildcard hoặc đối số rỗng phải được giữ nguyên. Cặp quote của `"$@"` là cơ chế quan trọng nhất:

```sh
inspect_args() {
    printf 'So doi so: %s\n' "$#"
    for item in "$@"; do
        printf 'ITEM=<%s>\n' "$item"
    done
}

inspect_args 'report final.txt' '' '*.log'
```

Kết quả có **ba mục**: một chuỗi có dấu cách, một chuỗi rỗng và chuỗi literal `*.log`. Nếu viết `for item in $@` không quote, shell có thể tách chuỗi thành nhiều từ và mở rộng glob thành tên tệp trong thư mục hiện tại.

| Biểu thức | Trong ngữ cảnh được quote | Dùng khi nào? |
| --- | --- | --- |
| `"$1"` | Một đối số thứ nhất | Giá trị tham số bắt buộc hoặc tùy chọn |
| `"$@"` | Mỗi tham số vị trí là một đối số riêng | **Chuyển tiếp toàn bộ danh sách** |
| `"$*"` | Một chuỗi ghép từ tất cả tham số | Chỉ khi thực sự muốn tạo một chuỗi tổng hợp |
| `$@` không quote | Có thể bị tách từ và glob | Tránh khi cần giữ ranh giới |
| `"$#"` | Một giá trị biểu thị số tham số | Kiểm tra số lượng |

### 3.1. Chuyển tiếp đối số giữa hai hàm

```sh
print_values() {
    printf 'Target argc=%s\n' "$#"
    for value in "$@"; do
        printf '[%s]\n' "$value"
    done
}

forward_values() {
    print_values "$@"
}

forward_values 'a b' '' 'c'
```

Hàm đích vẫn nhận **ba đối số**. Nếu viết `print_values "$*"`, hàm đích sẽ nhận **một đối số duy nhất** chứa văn bản gộp lại.

### 3.2. Dùng `shift` khi phân tích đối số có thứ tự

Trong hàm, `shift` loại tham số vị trí đầu tiên của **tập tham số hiện tại**, làm `$2` thành `$1`, và giảm `$#`. Mẫu phổ biến:

```sh
process_list() {
    if [ "$#" -lt 1 ]; then
        printf 'Thieu ten nhom\n' >&2
        return 2
    fi

    group=$1
    shift
    printf 'Nhom=%s; con lai=%s\n' "$group" "$#"
    for item in "$@"; do
        printf '  <%s>\n' "$item"
    done
}

process_list alpha 'one item' 'two items'
```

**Cảnh báo:** trong POSIX sh, biến `group` của ví dụ không tự là biến cục bộ — vấn đề phạm vi sẽ được giải thích ở phần sau. Chỉ gọi `shift` khi còn đủ tham số; một số shell báo lỗi hoặc có hành vi không mong muốn nếu dịch quá số tham số đang có.

### 3.3. `set --` thay đổi danh sách tham số hiện tại

```sh
demo_parameters() {
    set -- alpha 'beta gamma'
    printf 'Ham argc=%s\n' "$#"
    printf '  <%s>\n' "$@"
}

demo_parameters one two three
```

Trong hàm POSIX, `set -- ...` thiết lập lại **tham số vị trí trong ngữ cảnh hàm**, thường được khôi phục về bộ tham số caller khi hàm trả về. Nhưng nếu dùng `set --` **ở cấp script**, nó thay thế danh sách đối số của script. Đừng nhầm thao tác điều chỉnh `argv` với việc đặt biến có tên thông thường.

## 4. Phạm vi biến trong POSIX sh: đừng giả định có `local`

Trong phần lớn các ngôn ngữ lập trình, khai báo biến trong hàm tạo biến cục bộ. POSIX shell **không bảo đảm có builtin `local`** để tạo phạm vi cục bộ cho biến thông thường. Phép gán `name=value` trong hàm thường tác động đến biến của chính shell đang thực thi hàm.

```sh
color='blue'

change_color() {
    color='red'
}

change_color
printf 'Color sau khi goi ham: %s\n' "$color"
```

Trong cách thực thi POSIX sh thông thường, đoạn này in `red`. Biến `color` không tự được khôi phục về `blue` khi hàm kết thúc.

Điều này nguy hiểm khi hai thư viện cùng chọn tên biến ngắn như `tmp`, `status` hoặc `path`. Một hàm phụ được gọi trong quá trình kiểm tra có thể vô tình ghi đè biến mà caller dùng để chọn tệp đầu ra.

### 4.1. Bộ tham số vị trí được cô lập, biến có tên thì không

Xét:

```sh
value='before'

demonstrate() {
    value='after'
    set -- 'inner one' 'inner two'
    printf 'Inside argc=%s, value=%s\n' "$#" "$value"
}

set -- 'outer'
demonstrate 'given'
printf 'Outside argc=%s, value=%s\n' "$#" "$value"
```

Trong lời gọi hàm, `set --` thay đổi các **tham số vị trí** của hàm. Sau lời gọi, caller vẫn có tham số `outer`. Nhưng phép gán biến có tên `value='after'` lại ảnh hưởng biến dùng chung của shell.

**Kết luận:** không đánh đồng “đối số hàm được tách biệt” với “mọi biến gán trong hàm đều được tách biệt”.

### 4.2. Cách hạn chế va chạm khi cần POSIX di động

Nếu bắt buộc dùng `/bin/sh` chuẩn:

- Truyền dữ liệu qua **tham số vị trí** và hạn chế sửa biến bên ngoài.
- Dùng tên biến có **tiền tố riêng theo thư viện/hàm** khi thực sự cần gán ở cùng shell.
- Xem kết quả qua stdout hoặc mã `return`, tránh sử dụng một “biến kết quả” toàn cục khó kiểm soát.
- Khi cần cô lập **mọi phép gán và thay đổi thư mục**, chạy phần thân trong **subshell**.
- Đừng áp dụng `local` từ Bash vào script POSIX rồi giả định mọi `/bin/sh` đều hỗ trợ.

Một tên biến có tiền tố chỉ **giảm xác suất trùng tên**, không tạo phạm vi cục bộ thực sự. Khi có lệnh lồng nhau hoặc thư viện dùng chung, cách thiết kế giao diện hàm vẫn quan trọng hơn việc đổi tên.

## 5. Dùng subshell để cô lập trạng thái khi viết hàm POSIX

Trong shell POSIX, ngoặc đơn `( ... )` tạo môi trường **subshell** cho một nhóm lệnh. Thay đổi biến, thư mục hiện hành và một số thiết lập trong đó không được truyền ngược về shell cha.

```sh
current='outside'

isolated() (
    current='inside'
    printf 'Inside current=%s\n' "$current"
)

isolated
printf 'Outside current=%s\n' "$current"
```

Đây là dạng định nghĩa hàm với phần thân là **subshell compound command**. Nội dung có thể in ra stdout hoặc trả mã trạng thái, nhưng thay đổi `current` không làm thay đổi biến ở shell cha.

Để ưu tiên cú pháp rõ ràng trên các hệ thống, cũng có thể viết:

```sh
isolated_task() {
    (
        work_dir='.'
        cd "$work_dir" || exit 3
        printf 'Work dir in subshell: %s\n' "$PWD"
    )
}

isolated_task
```

Nhóm trong `( ... )` có môi trường riêng; sau khi nó kết thúc, **thư mục hiện hành của caller không tự bị đổi** bởi câu `cd` ở trong nhóm.

### 5.1. Subshell không thay thế giao diện dữ liệu rõ ràng

Subshell hạn chế tác dụng phụ trên biến và thư mục của shell cha, nhưng không phải “sandbox bảo mật”:

- Nếu phần thân tạo, sửa hoặc xóa **tệp trên đĩa**, tác động đó vẫn tồn tại.
- Nếu gọi dịch vụ ngoài qua mạng hoặc thay đổi trạng thái hệ thống, tác động vẫn có thể xảy ra.
- Output và exit status của nhóm vẫn cần được thu thập.
- Có thể có chi phí thực thi và các khác biệt về trạng thái của tiến trình con.

Vì vậy, chỉ xem subshell là cơ chế **cô lập trạng thái của shell**, không phải giới hạn quyền truy cập hoặc cơ chế đảo ngược mọi thao tác.

### 5.2. Xuất dữ liệu từ subshell bằng stdout

```sh
format_label() (
    if [ "$#" -ne 1 ]; then
        printf 'Can dung mot doi so\n' >&2
        exit 2
    fi
    printf 'LABEL:<%s>\n' "$1"
)

if result=$(format_label 'report final'); then
    printf 'Ket qua: %s\n' "$result"
else
    status=$?
    printf 'Format loi: %s\n' "$status" >&2
fi
```

Với `$(...)`, shell thu stdout của lệnh vào biến `result`; lệnh `printf` gửi ra stderr bên trong hàm **không trở thành dữ liệu trong `result`**. Trong POSIX shell, command substitution thường loại bỏ các ký tự newline ở **cuối** output. Bởi vậy nó phù hợp với một giá trị văn bản ngắn; không nên dùng để vận chuyển dữ liệu nhị phân hoặc danh sách tên tệp cần giữ chính xác mọi ranh giới.

Chú ý rằng việc gán `result=$(format_label ...)` ở ví dụ này là **phép gán tại caller**, vì vậy nó có thể ảnh hưởng biến `result` của caller. Điều được cô lập là các phép gán trong subshell.

## 6. Bash bổ sung `local`: phạm vi của biến trong hàm

Trong Bash, builtin `local` tạo một biến được ràng buộc với ngữ cảnh thực thi hàm:

```bash
color='blue'

change_color() {
    local color='red'
    printf 'Trong ham: %s\n' "$color"
}

change_color
printf 'Ngoai ham: %s\n' "$color"
```

Kết quả dự kiến:

```text
Trong ham: red
Ngoai ham: blue
```

Lệnh `local color='red'` tạo một ràng buộc biến cục bộ, nên giá trị `color` ngoài hàm không bị thay đổi sau khi hàm trả về.

### 6.1. Khai báo `local` và gán giá trị là hai việc khác nhau

Mẫu Bash thường dùng:

```bash
build_label() {
    local name
    local prefix='report'
    name=$1
    printf '%s:%s\n' "$prefix" "$name"
}

build_label 'alpha'
```

Khai báo `local name` tách ràng buộc `name` khỏi biến cùng tên bên ngoài. Với chương trình cần xử lý lỗi của câu lệnh con, tách **khai báo** và **gán từ command substitution** còn tránh được một bẫy trạng thái:

```bash
# Khong nen neu can giu ma loi goc:
# local output=$(some_command)

# Nen tach:
local output
if output=$(some_command); then
    printf 'OK: %s\n' "$output"
else
    status=$?
    printf 'Command failed: %s\n' "$status" >&2
    return "$status"
fi
```

Khối này là **đoạn mã đặt bên trong một hàm Bash**; `some_command` là tên tượng trưng cần thay bằng lệnh thật. Khi viết `local output=$(command)` trong một câu lệnh duy nhất, trạng thái cuối có thể là trạng thái của builtin `local`, làm mất mã lỗi của command substitution. Việc tách bước giúp kiểm tra `status` của phép gán chứa command substitution trực tiếp.

### 6.2. `local` chỉ dùng trong hàm Bash (và không phải POSIX)

Đừng đặt `local name=value` ở cấp cao nhất của Bash script rồi mặc định nó luôn hợp lệ. Trong Bash, `local` dùng trong ngữ cảnh hàm; một số môi trường có hỗ trợ đặc biệt nhưng không nên dựa vào.

Với `#!/bin/sh`, cách an toàn là **không dùng `local`** nếu yêu cầu chạy trên nhiều shell POSIX khác nhau. Nếu môi trường của bạn được xác định rõ là Bash, dùng `#!/usr/bin/env bash` (khi đường dẫn Bash trong PATH đáng tin) hoặc một shebang Bash phù hợp với hệ thống triển khai, đồng thời kiểm thử đúng interpreter.

### 6.3. Bash dùng phạm vi động cho biến `local`

Một điểm ít trực quan: Bash thường thực hiện **dynamic scoping** đối với biến cục bộ. Một hàm được gọi *trong* hàm khác có thể thấy ràng buộc `local` của caller:

```bash
show_context() {
    printf 'Nested sees: %s\n' "$context"
}

outer() {
    local context='only inside outer'
    show_context
}

context='global value'
outer
printf 'After call: %s\n' "$context"
```

Hàm `show_context` có thể đọc `context` cục bộ của `outer` dù nó được **định nghĩa bên ngoài** `outer`. Kết quả sau khi `outer` kết thúc vẫn là `global value`.

Vì vậy `local` không đồng nghĩa với *lexical scope* của JavaScript hoặc Python. Một helper không tự khai báo biến cùng tên có thể vô tình đọc hoặc sửa biến cục bộ của hàm gọi nó.

**Cách thiết kế tốt hơn:** truyền dữ liệu quan trọng bằng đối số, giảm phụ thuộc vào biến kế thừa ngầm, đặt tên biến rõ ràng và dùng `local` ở từng hàm Bash có biến riêng.

## 7. Bash: biến toàn cục, thay đổi có chủ đích và tên tham chiếu

Một hàm Bash có thể cố tình cập nhật biến của caller. Đây là một **tác dụng phụ** cần có hợp đồng rõ ràng, bởi nó tạo phụ thuộc giữa hàm và môi trường gọi:

```bash
total=0

add_one() {
    total=$((total + 1))
}

add_one
add_one
printf 'Total=%s\n' "$total"
```

Kết quả dự kiến là `Total=2`. Đây có thể là yêu cầu hợp lệ khi quản lý một bộ đếm duy nhất trong script. Nhưng nếu một thư viện cũng dùng biến `total`, hai bên có thể tác động lẫn nhau.

### 7.1. Trả dữ liệu thay vì sửa một biến ngầm

Với hàm tính toán độc lập, thường dễ kiểm thử hơn khi trả **dữ liệu qua stdout**:

```bash
next_number() {
    local current=$1
    printf '%s\n' "$((current + 1))"
}

count=2
if next=$(next_number "$count"); then
    count=$next
else
    status=$?
    printf 'Failed: %s\n' "$status" >&2
fi
printf 'Count=%s\n' "$count"
```

Hàm `next_number` không sửa `count` trực tiếp; caller tự quyết định có chấp nhận giá trị mới không. Ví dụ dùng `local current=$1` vì đây là phép gán từ đối số đã có; nếu gán kết quả của lệnh có thể thất bại, nên tách khai báo và gán như đã giải thích.

**Lưu ý:** phép toán số học có giới hạn phạm vi của Bash; nếu `current` đến từ dữ liệu không tin cậy, cần xác thực số trước khi dùng `$((...))`.

### 7.2. Gán biến toàn cục bằng `declare -g` là tính năng riêng của Bash

Trong Bash hỗ trợ `declare -g`, có thể yêu cầu khai báo/ghi một biến ở phạm vi toàn cục ngay cả bên trong hàm:

```bash
set_mode_global() {
    declare -g app_mode='preview'
}

set_mode_global
printf 'Global mode=%s\n' "$app_mode"
```

Hành vi này **không thuộc POSIX sh** và nên dùng ít, bởi helper sẽ thay đổi trạng thái ngoài phạm vi đối số của nó. Đừng dùng `declare -g` như cách né tránh thiết kế tham số và kết quả rõ ràng.

### 7.3. Nameref `local -n`: nâng cao và dễ tạo tác dụng phụ

Một số phiên bản Bash hiện đại hỗ trợ *nameref*:

```bash
set_target() {
    local -n target_ref=$1
    target_ref=$2
}

result='old'
set_target result 'new'
printf 'Result=%s\n' "$result"
```

Lúc này `target_ref` tham chiếu đến biến có **tên được truyền vào**. Nếu thiết kế không kiểm soát, tên biến tùy ý đến từ người dùng có thể làm hàm ghi vào trạng thái không mong đợi. Đây là **tính năng riêng của Bash**, không phải cú pháp POSIX, và không nên dùng trong thư viện dùng chung nếu truyền dữ liệu qua stdout/đối số đã đáp ứng đủ.

Khi buộc phải dùng nameref, cần xác thực tên đích, tránh xung đột và kiểm thử trên phiên bản Bash được hỗ trợ.

## 8. Thư viện shell, `.`/`source` và thời điểm biến bị thay đổi

Một tệp thư viện shell thường chứa định nghĩa hàm để script khác nạp và sử dụng. Trong POSIX sh, cú pháp **`. path`** (*dot command*) thực thi nội dung tệp trong **môi trường shell hiện tại**:

```sh
# Vi du khi file thu vien da ton tai:
# . './lib/format.sh'
# format_value 'alpha beta'
```

Bash hỗ trợ cả `. file` và `source file`. Từ khóa `source` không thuộc POSIX sh, nên một thư viện di động nên được nạp bằng `.`.

### 8.1. Nạp thư viện **không** tạo namespace mới

Nếu tệp được nạp chứa:

```sh
# Noi dung minh hoa cua mot thu vien:
format_item() {
    printf 'ITEM:<%s>\n' "$1"
}

library_mode='verbose'
```

Thì việc dot-source có thể tạo hàm `format_item` **và** thay đổi `library_mode` ngay trong script gọi. Nó không giống việc chạy một tiến trình khác. Nếu thư viện đặt `PATH`, `IFS`, `PWD`, trạng thái `set` hoặc `trap` mà không có chủ đích, các lệnh sau có thể hoạt động khác đi.

Vì thế, thư viện tốt nên:

- Chủ yếu **định nghĩa hàm**, hạn chế chạy logic có tác dụng phụ lúc được nạp.
- Tránh `exit` ở cấp cao nhất, vì nó có thể kết thúc **cả shell đang gọi**.
- Đặt tiền tố hàm rõ ràng như `lib_format_item` để giảm khả năng định nghĩa đè.
- Xác định biến cấu hình nào được phép đọc/ghi và tài liệu hóa tác dụng phụ.
- Nạp **chỉ những tệp thư viện đáng tin**; dot-sourcing thực thi mã của chúng với quyền của shell gọi.

### 8.2. Nạp bằng đường dẫn đáng tin và quoting

Đường dẫn có dấu cách cần được quote:

```sh
library_path='./shared scripts/format.sh'

# Chi dung khi tep da duoc kiem soat va ton tai:
# . "$library_path"
```

Lệnh dot `.` trong POSIX có quy tắc tìm tệp theo PATH khi tên tệp không chứa dấu slash và một số chi tiết khác tùy shell. Không dựa vào việc thư mục hiện tại luôn được tìm trước. Dùng **đường dẫn rõ ràng**, tránh tải nhầm thư viện cùng tên từ một thư mục không đáng tin.

Trong một số môi trường, đường dẫn dạng tương đối được tính từ **thư mục làm việc hiện tại**, không tự từ thư mục chứa script. Nếu muốn thư viện được tìm theo vị trí script, cần xác định và kiểm tra quy tắc xây dựng đường dẫn của môi trường đó; đừng mặc định `./lib/...` luôn đúng dù script được gọi ở đâu.

### 8.3. Hàm của thư viện thường thấy các biến của caller

Một hàm POSIX/Bash được nạp vào shell hiện tại có thể tham chiếu biến đang tồn tại ở caller:

```sh
prefix='caller'

label() {
    printf '%s:%s\n' "$prefix" "$1"
}

label 'alpha'
```

Điều này tiện dụng cho cấu hình chung nhưng cũng gây **phụ thuộc ngầm**: nếu caller đặt `prefix` khác đi, đầu ra đổi mà giao diện hàm không thể hiện điều đó. Với hàm dùng lại ở nhiều nơi, nên ưu tiên:

```sh
label_explicit() {
    label_prefix=$1
    label_value=$2
    printf '%s:%s\n' "$label_prefix" "$label_value"
}

label_explicit 'caller' 'alpha'
```

Ví dụ này làm phụ thuộc rõ hơn qua hai đối số, nhưng vẫn dùng các biến `label_prefix` và `label_value` **không cục bộ** trong POSIX sh. Một phiên bản tránh hẳn gán biến tạm có thể viết:

```sh
label_no_state() {
    if [ "$#" -ne 2 ]; then
        return 2
    fi
    printf '%s:%s\n' "$1" "$2"
}

label_no_state 'caller' 'alpha'
```

Đây là một mẫu dễ tái sử dụng hơn vì hàm có **danh sách đối số rõ ràng**, không sửa biến chung và không chứa logic cần thiết lúc được source.

## 9. Biến shell, biến môi trường và hàm không tự được xuất sang tiến trình con

**Biến shell** tồn tại trong môi trường làm việc của shell hiện tại; **biến môi trường** được truyền tới tiến trình con khi shell gọi chương trình khác nếu biến đó được đánh dấu export.

```sh
project_mode='preview'
export project_mode

sh -c 'printf "Child sees: %s\n" "$project_mode"'
```

Ở ví dụ, tiến trình `sh` con có thể đọc `project_mode` vì biến đã được export.

Nếu không export biến, shell con thông thường không nhận biến đó như một mục trong môi trường kế thừa. Có thể xuất ngay khi gán:

```sh
export project_mode='verify'
sh -c 'printf "Mode=%s\n" "$project_mode"'
```

### 9.1. Export biến không phải biến nó thành đối số hàm

Khi gọi một **hàm trong cùng shell**, hàm có thể đọc biến shell chưa export vì nó đang chạy trong môi trường hiện tại. Export chỉ quyết định **môi trường truyền cho tiến trình con**, không phải chính sách phạm vi cục bộ/toàn cục của hàm.

| Dữ liệu | Hàm cùng shell | Tiến trình con |
| --- | --- | --- |
| Đối số `"$@"` | Nhận rõ qua lời gọi | Chỉ nhận khi caller chuyển chúng khi khởi chạy |
| Biến shell chưa export | Có thể được đọc trong shell | Không tự được đưa vào môi trường |
| Biến đã `export` | Có thể đọc trong shell | Được kế thừa qua môi trường khi chạy |
| Định nghĩa hàm shell | Có trong shell đã định nghĩa/nạp | Không phải phần của môi trường POSIX thông thường |

Một số Bash có `export -f function_name` để truyền định nghĩa hàm theo cơ chế đặc biệt cho Bash con, nhưng **không phải tính năng POSIX**, không đáng tin khi gọi trình thông dịch khác và có những rủi ro bảo mật/lệ thuộc môi trường. Ưu tiên đặt hàm trong thư viện được quản lý và nạp tường minh khi tiến trình con cần chúng.

### 9.2. Môi trường không phải nơi an toàn để giấu bí mật

Biến môi trường có thể được quan sát bởi tiến trình con, công cụ chẩn đoán hoặc người dùng có quyền thích hợp theo hệ thống. Đừng xuất token, mật khẩu hoặc chuỗi nhạy cảm không cần thiết chỉ để hàm khác trong **cùng shell** có thể đọc nó.

Khi cần bí mật cho một chương trình cụ thể, hãy thiết kế cơ chế cấp phát/thu hồi quyền phù hợp và giảm phạm vi tiến trình được tiếp cận. Export không phải cơ chế mã hóa hay bảo vệ bí mật.

## 10. Phạm vi biến khi dùng pipeline, subshell và command substitution

Shell có nhiều cơ chế có thể chạy câu lệnh trong một môi trường khác với **shell đang gọi**. Nếu một hàm được gọi ở đó, thay đổi biến của nó có thể không quay lại caller, kể cả khi hàm không dùng `local`.

### 10.1. Subshell do ngoặc đơn tạo ra

```sh
status_text='before'

update_status() {
    status_text='after'
}

(
    update_status
    printf 'Subshell: %s\n' "$status_text"
)

printf 'Caller: %s\n' "$status_text"
```

Subshell thấy `after`, nhưng caller thường vẫn thấy `before`. Câu `( ... )` tạo ranh giới môi trường; nó không biến mọi biến trong hàm thành biến cục bộ của chính hàm.

### 10.2. Command substitution tạo ranh giới kết quả

```sh
state='original'

emit_value() {
    state='changed inside substitution'
    printf 'data\n'
}

value=$(emit_value)
printf 'value=<%s>; state=<%s>\n' "$value" "$state"
```

Kết quả `value` chứa `data`, nhưng `state` của caller thông thường vẫn là `original`. Mẫu này rất hữu ích cho hàm kiểu “nhận đối số → tạo một giá trị”, song phải nhớ rằng command substitution:

- Thu **stdout**, không tự thu stderr.
- Loại các newline ở cuối kết quả.
- Không phải giao thức an toàn để lưu byte NUL hoặc toàn bộ danh sách tên tệp tùy ý.
- Có **mã trạng thái** cần kiểm tra, dù stdout có thể đã chứa dữ liệu.

### 10.3. Pipeline có thể chạy hàm trong môi trường không cập nhật caller

```sh
count=0

printf 'a\nb\n' |
while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Outside count=%s\n' "$count"
```

Trong nhiều shell POSIX, vòng `while` sau pipe chạy trong subshell, khiến `count` ở ngoài vẫn bằng 0. Chuẩn và triển khai có những khác biệt về môi trường thực thi công đoạn pipeline, do đó **script di động không nên dựa vào việc gán biến trong pipeline luôn lan ra ngoài**.

Khi dữ liệu có sẵn trong một tệp, có thể viết:

```sh
count=0
while IFS= read -r line; do
    count=$((count + 1))
done < 'input.txt'
printf 'Count=%s\n' "$count"
```

Đoạn này yêu cầu `input.txt` tồn tại và đọc được. Vì chuyển hướng áp dụng cho **toàn bộ vòng lặp** thay vì tạo pipeline, việc tăng `count` diễn ra trong shell hiện tại. Nếu thao tác đọc thất bại, cần kiểm tra mã của công cụ thực tế và xử lý EOF theo yêu cầu dữ liệu.

### 10.4. Trạng thái `return` khác với stdout của hàm

Trong Bash/POSIX, `return N` là **mã trạng thái**, không phải “trả một số nguyên như giá trị của biểu thức gọi hàm”.

```sh
make_output() {
    printf '%s\n' 'value-123'
    return 7
}

if result=$(make_output); then
    printf 'Thanh cong: %s\n' "$result"
else
    code=$?
    printf 'Ham tra ma %s; output da nhan=<%s>\n' "$code" "$result" >&2
fi
```

Hàm có thể **in dữ liệu trước khi thất bại**, vì vậy `result` có thể chứa `value-123` dù trạng thái là 7. Nếu dữ liệu phải đầy đủ trước khi dùng, caller cần kiểm tra trạng thái và tính hợp lệ của kết quả.

Với dữ liệu phức tạp, thay vì ép nhiều trường vào một chuỗi rồi dùng word splitting để giải mã, nên dùng giao thức có cấu trúc: JSON/CSV được escape đúng, tệp trung gian có kiểm tra hoặc API của ngôn ngữ thích hợp.

## 11. Bash: hàm xử lý nhiều đối số và mảng

Bash có **mảng indexed** và **mảng kết hợp** (tùy phiên bản), nhưng **POSIX sh không bảo đảm hỗ trợ mảng Bash**. Nếu một hàm Bash cần giữ tên tệp có dấu cách, có thể dùng mảng:

```bash
list_files() {
    local -a items=( "$@" )
    local item
    for item in "${items[@]}"; do
        printf 'FILE=<%s>\n' "$item"
    done
}

list_files 'quarter 1.csv' 'quarter 2.csv' '*.txt'
```

Cặp `"${items[@]}"` giữ từng phần tử mảng là một đối số riêng. Tránh `"${items[*]}"` khi muốn duyệt từng phần tử, bởi cách đó tạo một chuỗi kết hợp.

### 11.1. Chuyển mảng từ caller vào hàm

```bash
paths=( 'file one.txt' 'file two.txt' '' )

consume_paths() {
    local path
    printf 'Count=%s\n' "$#"
    for path in "$@"; do
        printf '  <%s>\n' "$path"
    done
}

consume_paths "${paths[@]}"
```

Hàm nhận đúng ba đối số, kể cả phần tử rỗng. Không dùng `consume_paths $paths` để chuyển toàn bộ mảng: biểu thức không quote sẽ không giữ được các phần tử.

### 11.2. Khi nào nên chọn mảng, khi nào chọn `"$@"`?

- Nếu chỉ cần **nhận và chuyển tiếp danh sách đối số**, `"$@"` đơn giản và chạy được trong POSIX sh.
- Nếu Bash cần **thêm, xóa, chọn phần tử theo chỉ số**, mảng thường thích hợp hơn.
- Nếu dữ liệu là danh sách đường dẫn lấy từ `find`, hãy nhớ đường dẫn có thể chứa newline và tên bất kỳ; **không** đọc bằng cách chia chuỗi theo whitespace. Có thể dùng luồng NUL-delimited hoặc cơ chế giữ ranh giới được xác minh trên Bash đích.

Mảng Bash không tự tạo danh sách đối số an toàn cho một lệnh **không tin cậy**. Vẫn phải biết chương trình đích diễn giải tên bắt đầu bằng dấu `-`, đường dẫn tương đối và ký tự đặc biệt như thế nào.

## 12. PowerShell: khai báo tham số hàm bằng `param(...)`

PowerShell dùng cú pháp khai báo tham số và **parameter binding** khác shell POSIX. Một hàm có thể nhận tham số bằng tên, theo vị trí, có kiểu và giá trị mặc định:

```powershell
function Get-Label {
    param(
        [string]$Name,
        [string]$Prefix = 'item'
    )

    '{0}:{1}' -f $Prefix, $Name
}

Get-Label -Name 'report final'
Get-Label -Prefix 'file' -Name 'data.csv'
```

Các giá trị được đưa ra từ biểu thức cuối trở thành **Success output** của PowerShell. Trong PowerShell, lời gọi hàm có thể tạo **đối tượng** trên pipeline chứ không phải chỉ ghi chuỗi byte lên stdout như POSIX sh.

### 12.1. Tham số theo tên và theo vị trí

```powershell
function Show-Item {
    param(
        [Parameter(Position=0)]
        [string]$Name,

        [Parameter(Position=1)]
        [int]$Count = 1
    )

    "Name=$Name; Count=$Count"
}

Show-Item 'alpha' 3
Show-Item -Count 3 -Name 'alpha'
```

PowerShell có thể **bind** giá trị vào tham số theo vị trí hoặc tên, và **chuyển kiểu** đầu vào. Một chuỗi không thể chuyển thành kiểu `[int]` có thể tạo lỗi binding trước khi thân hàm thực thi. Điều này khác với POSIX `[ "$value" -eq N ]`, nơi hàm phải tự lựa chọn cách xác thực.

Đừng suy rằng một chuỗi trông giống `-Name` luôn được coi là dữ liệu literal khi gọi PowerShell function: cú pháp PowerShell có quy tắc nhận diện **named parameters**. Khi cần rõ ràng, truyền đối số bằng tên đã xác minh hoặc xử lý theo giao diện được thiết kế.

### 12.2. Đối số không bind có thể nằm trong `$args`

PowerShell có biến tự động `$args` cho các đối số chưa được bind trong những ngữ cảnh hàm/script phù hợp; với hàm advanced hoặc khai báo ràng buộc tham số chặt chẽ, hành vi đối số không được nhận có thể khác.

```powershell
function Show-Unbound {
    param([string]$Name)

    "Name=$Name"
    "Extra count=$($args.Count)"
}

Show-Unbound 'alpha' 'extra-1' 'extra-2'
```

Trong Bash, `$#` thường biểu thị số đối số được chuyển vào hàm. Trong PowerShell, không thể lấy `$args.Count` rồi coi đó là tổng số tham số đã nhận, vì nhiều giá trị đã được bind vào biến có tên như `$Name`.

### 12.3. `$PSBoundParameters` cho biết tham số nào được cung cấp rõ ràng

```powershell
function Show-Configuration {
    param(
        [string]$Name = 'default',
        [int]$Retries = 0
    )

    if ($PSBoundParameters.ContainsKey('Retries')) {
        "Caller explicitly supplied Retries=$Retries"
    } else {
        "Retries used default value $Retries"
    }
}

Show-Configuration
Show-Configuration -Retries 0
```

Hai lời gọi đều có giá trị `$Retries` bằng 0, nhưng `$PSBoundParameters` giúp phân biệt **không cung cấp tham số** với **chủ động cung cấp giá trị 0**. Đây là khác biệt hữu ích khi mặc định và việc người gọi ghi đè mặc định có ý nghĩa khác nhau.

### 12.4. Xác thực tham số bằng thuộc tính PowerShell

```powershell
function Set-DemoMode {
    param(
        [ValidateSet('preview','verify','apply')]
        [string]$Mode = 'preview'
    )

    "Selected mode: $Mode"
}

Set-DemoMode -Mode 'verify'
```

- `ValidateSet` giới hạn tập giá trị hợp lệ cho PowerShell parameter binding. Ví dụ này chỉ hiển thị chế độ, không thực hiện thay đổi hệ thống.

- Có thể dùng `[Parameter(Mandatory)]` khi muốn yêu cầu một tham số, nhưng PowerShell có thể hỏi tương tác nếu tham số vắng mặt ở một số ngữ cảnh; với tự động hóa không tương tác, hãy thiết kế cách báo lỗi rõ ràng và thử đúng cách gọi thực tế.

- Không đưa secret vào thông báo lỗi validation nếu giá trị nhạy cảm có thể xuất hiện trong log.

## 13. Phạm vi biến và hàm trong PowerShell

PowerShell có hệ thống **scope** khác cả POSIX sh và Bash. Khi gọi một hàm thông thường, PowerShell thường tạo **scope con**: hàm có thể tìm thấy các biến từ scope cha nếu chưa bị che khuất, nhưng phép gán không chỉ định scope thường tạo hoặc sửa biến trong **scope hiện tại**.

Ví dụ:

```powershell
$Color = 'blue'

function Set-ColorLocally {
    $Color = 'red'
    "Inside: $Color"
}

Set-ColorLocally
"Outside: $Color"
```

Thông thường, ví dụ cho hai dòng `Inside: red` và `Outside: blue`. Điều này khác ví dụ `color='red'` trong hàm POSIX sh không tạo biến cục bộ. Tuy nhiên, một đối tượng được đọc từ scope cha vẫn có thể bị **thay đổi thuộc tính hoặc nội dung** qua tham chiếu; gán lại tên biến và sửa chính đối tượng không phải cùng một thao tác.

### 13.1. Các scope thường gặp

| Scope | Ý nghĩa vận hành |
| --- | --- |
| `local` | Scope hiện tại, ví dụ scope của hàm đang thực thi |
| `script` | Scope của script hoặc module chứa mã, theo ngữ cảnh |
| `global` | Scope toàn cục của phiên PowerShell |
| `private` | Giới hạn khả năng nhìn thấy biến trong các scope con theo cơ chế PowerShell |

PowerShell hỗ trợ cú pháp **scope modifier**:

```powershell
# Minh hoa, khong chay neu khong muon sua session:
# $global:AppMode = 'preview'
# $script:Counter = 0
# $local:Temporary = 'only here'
# $private:InternalNote = 'internal'
```

Không nhầm `$script:...` với `$global:...`: trong module, script scope thường gắn với phạm vi riêng của module; trong tệp script, nó thường gắn với script đó. `global` có phạm vi rộng hơn và dễ tạo xung đột giữa các lệnh/ứng dụng dùng chung phiên.

### 13.2. Cập nhật biến `$script:` có chủ đích

Giả sử đoạn dưới nằm trong tệp script hoặc module quản lý bộ đếm:

```powershell
$script:RequestCount = 0

function Add-RequestCount {
    $script:RequestCount = $script:RequestCount + 1
}

Add-RequestCount
Add-RequestCount
"RequestCount=$script:RequestCount"
```

Hàm đang cố tình cập nhật biến ngoài scope cục bộ của nó. Đây là ví dụ về **trạng thái dùng chung có chủ đích**, không phải hành vi nên có ở mọi hàm. Với thao tác cần song song hoặc tái sử dụng, truyền dữ liệu vào và trả kết quả rõ ràng thường dễ kiểm soát hơn.

### 13.3. Dot-sourcing PowerShell khác lời gọi script bình thường

PowerShell có cú pháp `. ./helpers.ps1` để **dot-source** một tệp vào scope hiện tại:

```powershell
# Khi tep helpers.ps1 da duoc kiem soat va ton tai:
# . ./helpers.ps1
# Get-HelperResult -Name 'alpha'
```

Nếu gọi script qua toán tử `&`:

```powershell
# Cung voi script duoc xac minh:
# & ./helpers.ps1
```

thì script thường chạy trong **scope con**, nên biến/hàm được định nghĩa bên trong không tự luôn trở thành biến/hàm của scope caller. Khi dot-source, các định nghĩa và phép gán trong tệp có thể ảnh hưởng trực tiếp scope hiện tại.

**Nguyên tắc an toàn:** chỉ dot-source nội dung đáng tin, bởi đó là **thực thi mã**, không phải đọc một tệp dữ liệu vô hại. Nếu cần phân phối thư viện PowerShell có giao diện được quản lý, có thể dùng module với quy tắc export rõ ràng thay vì nạp tùy tiện vào global scope.

### 13.4. PowerShell module có scope và cơ chế export riêng

Trong một PowerShell script module `.psm1`, có thể xuất các hàm cần làm API công khai:

```powershell
# Noi dung minh hoa cua mot module da duoc quan ly:
function Get-PublicLabel {
    param([string]$Name)
    "PUBLIC:$Name"
}

function Get-InternalLabel {
    param([string]$Name)
    "INTERNAL:$Name"
}

Export-ModuleMember -Function Get-PublicLabel
```

Khi module được import hợp lệ, `Get-PublicLabel` là hàm công khai theo lựa chọn export; `Get-InternalLabel` không được xuất bằng câu lệnh này. Đây là cách tổ chức **thư viện PowerShell** với giao diện có chủ đích.

Không đặt ví dụ trên vào phiên PowerShell bình thường rồi kỳ vọng `Export-ModuleMember` có hiệu lực như trong module: lệnh này cần **ngữ cảnh module hợp lệ**.

## 14. PowerShell: chuyển tiếp tham số bằng splatting

Khi wrapper gọi hàm khác, việc viết lại từng tham số bằng tay dễ bỏ sót tùy chọn. PowerShell có **splatting**, cho phép đưa nội dung một hashtable hoặc mảng thành tham số khi gọi lệnh.

### 14.1. Forward những tham số đã bind

```powershell
function Show-Target {
    param(
        [string]$Name = 'unnamed',
        [int]$Retries = 0
    )
    "Target Name=$Name; Retries=$Retries"
}

function Invoke-Wrapper {
    param(
        [string]$Name = 'unnamed',
        [int]$Retries = 0
    )

    Show-Target @PSBoundParameters
}

Invoke-Wrapper -Name 'alpha' -Retries 2
```

- `$PSBoundParameters` có các tham số đã được bind rõ ràng theo giao diện của lệnh hiện tại; `@PSBoundParameters` ở vị trí đối số của lời gọi là cú pháp **splatting**.

- Tham số không được caller chỉ định nhưng có giá trị mặc định **không nhất thiết nằm trong `$PSBoundParameters`**. Nếu wrapper và hàm đích có mặc định khác nhau, việc splat chỉ các tham số đã bind có thể tạo kết quả khác với chuyển tất cả giá trị.

- Chỉ forward tham số mà lệnh đích hỗ trợ. Một tham số hợp lệ cho wrapper không mặc nhiên hợp lệ với hàm khác.

### 14.2. Splat mảng theo vị trí

```powershell
function Show-Two {
    param(
        [Parameter(Position=0)][string]$First,
        [Parameter(Position=1)][string]$Second
    )
    "First=<$First>; Second=<$Second>"
}

$values = @('alpha beta', 'gamma')
Show-Two @values
```

Đây là hai đối số vị trí, **không** phải một chuỗi do PowerShell tự tách tại dấu cách trong `alpha beta`.

Khi gọi chương trình **native**, việc truyền mảng đối số và bảo toàn quote/giá trị rỗng còn phụ thuộc cách PowerShell chuyển tham số cho tiến trình ngoài. Windows PowerShell 5.1 và PowerShell 7+ có những khác biệt; cần kiểm thử trên **đúng phiên bản và chương trình đích**, không suy hành vi từ một hàm PowerShell thuần túy.

### 14.3. Tránh biến tham số thành chuỗi lệnh rồi thực thi lại

Không nên xây dựng chuỗi lệnh PowerShell chứa trực tiếp giá trị không tin cậy rồi gọi `Invoke-Expression`. Điều đó có thể khiến dữ liệu chứa quote, dấu phân cách hoặc biểu thức đặc biệt bị **diễn giải như mã**.

Thay vào đó:

- Gọi hàm hoặc chương trình đích bằng **tham số có tên/vị trí**.
- Dùng mảng/hashtable splatting khi cần chuyển nhiều giá trị.
- Xác thực kiểu và miền giá trị với các thuộc tính như `ValidateSet`.
- Tách dữ liệu đầu ra khỏi chẩn đoán và kiểm tra lỗi của cmdlet/native command theo đúng hợp đồng.

## 15. Dữ liệu trả về trong PowerShell khác `return` của Bash

Một hàm PowerShell có thể phát dữ liệu ra Success stream bằng **biểu thức**, `Write-Output` hoặc `return value`:

```powershell
function Get-Square {
    param([int]$Value)
    return ($Value * $Value)
}

$result = Get-Square -Value 4
"Square=$result"
```

Ở đây, `return ($Value * $Value)` đưa giá trị **16** vào luồng kết quả rồi rời hàm; nó **không có nghĩa** “kết thúc tiến trình PowerShell với exit code 16”.

### 15.1. PowerShell có output ngầm

```powershell
function Get-DemoOutput {
    'first'
    Write-Output 'second'
    return 'third'
}

$items = @(Get-DemoOutput)
$items
```

Hàm có thể phát ba chuỗi thành công, bởi các biểu thức không bị chặn có thể trở thành output trên pipeline. Một câu lệnh debug vô tình tạo output có thể làm hỏng giao diện dữ liệu máy đọc.

Nên dùng `Write-Verbose`, `Write-Warning` hoặc cơ chế chẩn đoán thích hợp cho thông tin vận hành; không dùng Success stream để xen kẽ log nếu downstream mong một đối tượng hay JSON cụ thể.

### 15.2. Lỗi PowerShell không kết thúc không tự làm hàm dừng

```powershell
function Get-RequiredItem {
    param([string]$Path)

    try {
        Get-Item -LiteralPath $Path -ErrorAction Stop
    } catch {
        Write-Error "Khong doc duoc item: $($_.Exception.Message)"
        throw
    }
}
```

`Get-Item` có thể tạo error record nếu tệp không tồn tại; `-ErrorAction Stop` yêu cầu coi lỗi tương ứng là lỗi kết thúc để `catch` chạy. `throw` báo thất bại cho caller; điều này khác với `return 2` trong Bash, vốn **trả một mã trạng thái số**.

Ở PowerShell, `$?` là Boolean trạng thái thao tác gần nhất; `$LASTEXITCODE` thường là mã thoát của chương trình native gần nhất theo ngữ cảnh hỗ trợ. Không dùng chúng thay thế lẫn nhau, và không dùng `return 7` để báo mã thoát native cho CI: tại entrypoint riêng, dùng `exit 7` khi hợp đồng yêu cầu.

### 15.3. Trả đối tượng thay vì sửa biến toàn cục

```powershell
function Test-Record {
    param([string]$Name)

    [pscustomobject]@{
        Name    = $Name
        IsValid = -not [string]::IsNullOrWhiteSpace($Name)
    }
}

$record = Test-Record -Name 'alpha'
if ($record.IsValid) {
    "Valid name: $($record.Name)"
}
```

Thay vì viết vào `$global:Result` rồi yêu cầu caller tự tìm, hàm trả một đối tượng có **hai trường có tên**. Cách này phù hợp với pipeline đối tượng PowerShell, giảm phụ thuộc vào trạng thái ngầm và dễ kiểm thử.

## 16. So sánh nhanh POSIX sh, Bash và PowerShell

| Khía cạnh | POSIX sh | Bash | PowerShell |
| --- | --- | --- | --- |
| Khai báo hàm | `name() { ...; }` | Cùng dạng; có thêm phần mở rộng | `function Name { param(...) ... }` |
| Đối số hàm | `$1`, `$2`, `$#`, `"$@"` | Giống POSIX, thêm mảng Bash | Tham số có tên/vị trí trong `param` |
| Tham số thứ 10 | `${10}` | `${10}` | Qua tên tham số/đối số được bind |
| Biến tạm cục bộ | Không bảo đảm builtin `local` | `local` trong hàm; phạm vi động | Scope con mặc định; biến có scope modifier |
| Tác dụng phụ khi gán biến | Có thể đổi biến shell caller | Trừ khi che bằng `local` hoặc môi trường cô lập | Gán không chỉ định scope thường ở scope hiện tại |
| Tách môi trường | Subshell `( ... )` | Subshell, pipeline, command substitution | Script/scope, job/runspace theo ngữ cảnh |
| Nạp thư viện | `. path` | `. path` hoặc `source path` | Dot-source hoặc Import-Module |
| Chuyển tiếp tham số | `target "$@"` | `target "$@"` hoặc mảng | Splat mảng/hashtable, `@PSBoundParameters` |
| Kết quả dữ liệu | Thường stdout | Thường stdout | Success stream chứa đối tượng |
| Tín hiệu trạng thái | `return N`; `$?` | `return N`; `$?` | Lỗi/`$?`; `return value` là output, không phải exit code |

### 16.1. Không di chuyển nguyên cú pháp giữa các shell

Một ví dụ Bash dùng `local -a values=( "$@" )` sẽ không chạy đúng trên `/bin/sh` không có mảng. Một ví dụ PowerShell dùng `$script:Counter` không tương đương việc gán `counter=...` bên trong hàm POSIX sh. Khi viết thư viện dùng trên nhiều hệ điều hành, cần quyết định **môi trường thực thi được hỗ trợ** trước, rồi mới xây dựng và kiểm thử giao diện hàm.

## 17. Ví dụ tổng hợp: giao diện hàm rõ ràng, không sửa biến chung

Yêu cầu: nhận một **chế độ** và một **tên**. Hàm kiểm tra số lượng đối số, chế độ thuộc danh sách cho phép và tên không rỗng. Nếu hợp lệ, nó xuất **một dòng dữ liệu**. Nếu lỗi, nó xuất thông báo ra stderr và trả mã rõ ràng. Caller chỉ dùng dữ liệu khi hàm thành công.

### 17.1. Bản POSIX sh: truyền tham số và trả mã

Đặt nội dung sau trong một tệp script riêng, ví dụ `format-record.sh`:

```sh
#!/bin/sh

format_record() {
    if [ "$#" -ne 2 ]; then
        printf 'ERROR: can dung MODE va NAME\n' >&2
        return 2
    fi

    case $1 in
        preview|verify)
            ;;
        *)
            printf 'ERROR: mode khong hop le\n' >&2
            return 2
            ;;
    esac

    if [ -z "$2" ]; then
        printf 'ERROR: name khong duoc rong\n' >&2
        return 2
    fi

    printf '%s:%s\n' "$1" "$2"
}

if record=$(format_record "$@"); then
    printf 'RESULT=<%s>\n' "$record"
    exit 0
else
    result_status=$?
    printf 'Format failed: %s\n' "$result_status" >&2
    exit "$result_status"
fi
```

Ví dụ gọi:

```sh
sh ./format-record.sh preview 'report final'
status=$?
printf 'Caller status=%s\n' "$status"
```

Kết quả dữ liệu dự kiến là `RESULT=<preview:report final>` và trạng thái **0**. Nếu thiếu tham số hoặc chế độ không hợp lệ, caller nhận **2**.

Tại sao mẫu này dễ tái sử dụng?

- Hàm dùng **`$#`, `$1` và `$2`** làm giao diện rõ ràng, không đọc biến `mode` hoặc `name` từ caller.
- Không cần biến tạm bên trong hàm nên tránh ghi đè một biến có tên tại scope POSIX sh.
- Chuỗi tên có dấu cách vẫn là **một đối số** nhờ `"$@"`.
- Dữ liệu ở stdout, thông điệp lỗi ở stderr và mã `return` tách khỏi dữ liệu.
- Khi dùng command substitution, script **kiểm tra trạng thái trước khi dùng `record`**; nếu hàm in một phần dữ liệu rồi lỗi, caller không công bố kết quả.

Đây là ví dụ về xây dựng **một giá trị văn bản**, không phải mã hóa dữ liệu có cấu trúc tổng quát. Nếu tên có newline, bản ghi cũng có thể chứa newline; nếu hệ thống phía sau cần một dòng duy nhất, phải kiểm tra hoặc escape ký tự ấy theo hợp đồng dữ liệu.

### 17.2. Bản Bash: biến `local` và trả cùng hợp đồng

```bash
format_record_bash() {
    if (( $# != 2 )); then
        printf 'ERROR: need MODE and NAME\n' >&2
        return 2
    fi

    local mode=$1
    local name=$2

    case $mode in
        preview|verify) ;;
        *) printf 'ERROR: unsupported mode\n' >&2; return 2 ;;
    esac

    if [[ -z $name ]]; then
        printf 'ERROR: empty name\n' >&2
        return 2
    fi

    printf '%s:%s\n' "$mode" "$name"
}

if record=$(format_record_bash preview 'report final'); then
    printf 'RESULT=<%s>\n' "$record"
else
    status=$?
    printf 'Failed with status %s\n' "$status" >&2
fi
```

Hàm dùng `local mode` và `local name` để giữ các biến tạm khỏi va chạm với biến caller. Đồng thời, nó sử dụng `(( ... ))` và `[[ ... ]]` nên **chỉ dành cho Bash**, không phải POSIX sh. Nếu cần bảo toàn mã lỗi của một lời gọi command substitution, tách `local result` và `result=$(command)` như ở phần 6.1.

### 17.3. Bản PowerShell: đối tượng kết quả và binding

```powershell
function New-Record {
    param(
        [ValidateSet('preview', 'verify')]
        [string]$Mode,

        [string]$Name
    )

    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw 'Name must not be empty'
    }

    [pscustomobject]@{
        Mode = $Mode
        Name = $Name
    }
}

try {
    $record = New-Record -Mode 'preview' -Name 'report final'
    "RESULT=<$($record.Mode):$($record.Name)>"
} catch {
    [Console]::Error.WriteLine("Format failed: $($_.Exception.Message)")
}
```

Đối với PowerShell:

- `ValidateSet` kiểm tra chế độ qua parameter binding.
- `$Name` là tham số trong scope của hàm; không cần ghi vào `$global:Name`.
- Hàm trả **một đối tượng** thay vì chuỗi được ghép thủ công; caller có thể truy cập `Mode` và `Name` riêng.
- `throw` chuyển lỗi cho caller để caller có thể xử lý bằng `try/catch`. Nếu cần truyền **mã thoát của tiến trình** cho CI, entrypoint PowerShell phải quyết định `exit N` theo hợp đồng riêng.

Ví dụ này không ghi hay xóa tệp. Trong ứng dụng thật, xử lý lỗi nên phân biệt thông báo có thể công khai với dữ liệu nhạy cảm để tránh ghi secrets vào log.

## 18. Các lỗi thường gặp khi truyền tham số và quản lý phạm vi

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Tên tệp có dấu cách bị chia thành nhiều mục | Dùng `$@` không quote hoặc `"$*"` không đúng mục đích | Dùng `"$@"` để giữ từng đối số riêng |
| Hàm nhìn thấy `$1` khác script | Bộ tham số vị trí thay theo lần gọi hàm | Tách giao diện hàm khỏi đối số script; kiểm tra `$#` |
| `$0` không phải tên hàm | `$0` vẫn chỉ tên shell/script trong POSIX/Bash | Đừng dùng `$0` để tự xác định tên hàm |
| Biến caller thay đổi sau khi gọi hàm POSIX | Phép gán biến có tên trong hàm không tự cục bộ | Tránh gán biến chung; dùng subshell hoặc thiết kế tham số/kết quả rõ ràng |
| `local: not found` khi chạy `sh` | `local` không được POSIX sh bảo đảm | Dùng Bash rõ ràng hoặc chọn thiết kế POSIX không phụ thuộc `local` |
| Helper Bash thấy biến `local` của hàm khác | Bash dùng phạm vi động | Khai báo biến riêng, truyền dữ liệu qua tham số, hạn chế phụ thuộc ngầm |
| Biến tăng bên trong pipeline nhưng ngoài vẫn không đổi | Công đoạn có thể chạy trong subshell | Tránh dựa vào side effect của pipeline; dùng chuyển hướng tệp hoặc kênh kết quả |
| Biến `result` rỗng hoặc thiếu newline cuối | Command substitution thu stdout và cắt newline cuối | Chọn kênh output có hợp đồng phù hợp, không dùng nó cho dữ liệu nhị phân |
| Hàm trả lỗi nhưng caller vẫn dùng kết quả | Caller chỉ đọc stdout, không kiểm tra mã trạng thái | Kiểm tra `if result=$(function); then ...` |
| `local output=$(command)` che lỗi | Trạng thái của builtin `local` thay cho lệnh bên trong | Khai báo `local output`, rồi gán và kiểm tra riêng |
| Thư viện làm đổi PATH hoặc cấu hình | Dot-source thực thi ngay trong shell caller | Nạp thư viện tin cậy, hạn chế side effects khi nạp |
| Tiến trình con không thấy biến shell | Biến chưa được export | `export name` nếu thực sự cần truyền qua môi trường |
| PowerShell đổi biến trong hàm mà caller không thấy | Gán ở scope con mặc định | Trả giá trị hoặc dùng scope modifier có chủ đích |
| Splatting bỏ qua mặc định của wrapper | `$PSBoundParameters` chỉ chứa tham số đã bind rõ ràng | Căn chỉnh mặc định hoặc forward các giá trị cần thiết |
| PowerShell `return 7` không khiến CI nhận exit code 7 | `return` phát giá trị trên Success stream | Quy đổi lỗi thành `exit 7` tại script entrypoint khi cần |
| Hàm PowerShell in thêm dòng ngoài ý muốn | Biểu thức trần trở thành output ngầm | Tách dữ liệu với `Write-Verbose`/các stream thông điệp |

### 18.1. Trình tự chẩn đoán hợp lý

1. Xác định shell đang dùng: POSIX `sh`, Bash phiên bản nào hay PowerShell.
2. Ghi rõ **số đối số** và từng giá trị được truyền, nhưng không in secret hoặc dữ liệu nhạy cảm.
3. Kiểm tra quote của `"$@"` và các phép mở rộng biến; xác nhận không vô tình tách từ/glob.
4. Xác định **scope** thực thi hàm: shell hiện tại, subshell, command substitution, pipeline hay scope con PowerShell.
5. Kiểm tra thư viện được nạp bằng **dot/source** hay chạy trong tiến trình/scope khác.
6. Phân biệt **giá trị output** với **mã trạng thái**; lưu mã lỗi ngay trước khi in log.
7. Kiểm tra chính sách export biến và tác dụng phụ lên biến môi trường hoặc đường dẫn.
8. Khi có tham số native qua PowerShell, xác minh ranh giới đối số trên hệ điều hành và runtime thực tế.

## 19. Bài tập thực hành có đáp án

### Bài tập A — Đếm tham số hàm, không phải tham số script

```sh
show_count() {
    printf 'Count=%s\n' "$#"
}

show_count 'one item' '' 'three'
```

**Câu hỏi:** hàm nhận bao nhiêu đối số?

**Đáp án:** **3**. Chuỗi `one item` là một đối số vì được quote; chuỗi rỗng `''` vẫn được truyền như một đối số thực sự.

### Bài tập B — `"$@"` khác `"$*"` ra sao?

```sh
target() {
    printf 'Argc=%s\n' "$#"
}

forward_at() { target "$@"; }
forward_star() { target "$*"; }

forward_at 'a b' 'c'
forward_star 'a b' 'c'
```

**Đáp án:** `forward_at` làm `target` nhận **2** đối số; `forward_star` làm `target` nhận **1** đối số đã gộp. Khi API yêu cầu giữ đúng từng tên tệp/giá trị, dùng `"$@"`.

### Bài tập C — Tham số thứ mười

Một hàm shell POSIX nhận 10 đối số. `$10` có bảo đảm lấy đối số thứ mười không?

**Đáp án:** không. Dùng **`${10}`** cho đối số thứ mười. Khi tham số này bắt buộc, cần kiểm tra `$#` trước để tránh thiếu dữ liệu; `$0` vẫn không phải tên hàm.

### Bài tập D — Biến có tên trong hàm POSIX

```sh
mode='before'

change_mode() {
    mode='after'
}

change_mode
printf '%s\n' "$mode"
```

**Đáp án:** trên shell POSIX thông thường, in **after**, vì biến có tên không tự cục bộ trong hàm. Khi cần cô lập, có thể chạy phần thân hàm trong `( ... )` và trả dữ liệu qua stdout.

### Bài tập E — Bash `local` có thay đổi biến ngoài?

```bash
value='outside'

demo() {
    local value='inside'
    printf 'Function=%s\n' "$value"
}

demo
printf 'Caller=%s\n' "$value"
```

**Đáp án:** bên trong in `inside`; caller in `outside`. Biến `local` che ràng buộc bên ngoài trong thời gian gọi hàm. Cú pháp này không thuộc yêu cầu POSIX sh.

### Bài tập F — Phạm vi động của Bash

```bash
see_value() {
    printf 'Seen=%s\n' "$label"
}

caller() {
    local label='caller-local'
    see_value
}

label='global'
caller
```

**Đáp án:** `see_value` có thể in **caller-local**, vì Bash cho phép hàm được gọi đọc biến `local` ở các scope hàm đang bao quanh **theo chuỗi gọi**. Đây là phạm vi động, không phải một biến chỉ được nhìn thấy trong văn bản định nghĩa của hàm.

### Bài tập G — Tại sao biến ngoài pipeline không tăng?

```sh
count=0
printf 'a\nb\n' |
while IFS= read -r item; do
    count=$((count + 1))
done
printf '%s\n' "$count"
```

**Đáp án:** trong nhiều shell POSIX, kết quả ngoài vòng là **0** vì công đoạn vòng lặp chạy trong subshell. Một số shell có cách thực thi công đoạn cuối khác; không viết script di động dựa vào việc `count` chắc chắn cập nhật qua pipeline.

### Bài tập H — Kết quả stdout và mã lỗi có độc lập không?

```sh
emit_value() {
    printf 'partial\n'
    return 7
}

if output=$(emit_value); then
    printf 'OK=%s\n' "$output"
else
    status=$?
    printf 'Failed=%s\n' "$status" >&2
fi
```

**Đáp án:** hàm có thể in `partial` nhưng vẫn trả mã **7**. Nhánh `else` nhận lỗi và không công bố `output` như một kết quả thành công. Không đồng nhất “có output” với “thành công”.

### Bài tập I — `source` khác chạy script riêng thế nào?

**Câu hỏi:** một thư viện POSIX khai báo hàm và gán `PATH=...` ở cấp cao nhất. Điều gì có thể xảy ra khi dùng `. ./library.sh`?

**Đáp án:** nội dung thư viện chạy trong **shell hiện tại**, nên cả định nghĩa hàm lẫn phép gán `PATH` có thể ảnh hưởng caller. Nếu chạy bằng `sh ./library.sh`, những thay đổi shell đó nằm trong tiến trình con và không tự cập nhật caller. Chỉ nạp thư viện đã được kiểm soát và tránh thay cấu hình vào lúc nạp nếu không có chủ đích.

### Bài tập J — PowerShell có tạo scope con khi gọi hàm?

```powershell
$State = 'outer'
function Change-State {
    $State = 'inner'
}
Change-State
"State=$State"
```

**Đáp án:** thường in **State=outer**, bởi phép gán `$State` trong hàm là ở scope hàm. Nếu cố tình sửa biến ở script scope, có thể chỉ rõ `$script:State` trong ngữ cảnh thích hợp, nhưng nên ưu tiên trả giá trị.

### Bài tập K — Mặc định và `$PSBoundParameters`

```powershell
function Test-Options {
    param([int]$Count = 0)
    $PSBoundParameters.ContainsKey('Count')
}

Test-Options
Test-Options -Count 0
```

**Đáp án:** lời gọi đầu thường trả `False` và lời gọi sau trả `True`. Giá trị `$Count` bằng 0 ở cả hai trường hợp, nhưng chỉ lời gọi sau **bind rõ ràng** tham số `Count`.

### Bài tập L — PowerShell `return 7` có phải mã tiến trình?

```powershell
function Get-Seven {
    return 7
}

$value = Get-Seven
"Value=$value"
```

**Đáp án:** `7` là **giá trị output** của hàm, không phải mã thoát của tiến trình PowerShell. Nếu entrypoint cần trả mã khác 0 cho CI, phải dùng cơ chế xử lý lỗi và `exit N` đúng ngữ cảnh.

## 20. Checklist thiết kế hàm và thư viện dễ bảo trì

- **Chọn shell mục tiêu:** dùng POSIX sh thuần hay Bash/PowerShell? Không trộn cú pháp `local`, mảng hoặc `param(...)` giữa các môi trường.
- **Giao diện đối số:** có kiểm tra `$#` hoặc ràng buộc tham số PowerShell? Có quy định giá trị rỗng, thiếu tham số và mặc định không?
- **Quoting:** khi chuyển tiếp danh sách trong shell POSIX/Bash, đã dùng `"$@"` thay vì `$@` hoặc `"$*"` sai mục đích chưa?
- **Phạm vi biến:** hàm có thay đổi biến caller ngoài ý muốn không? Trong Bash đã dùng `local` đúng chỗ và hiểu phạm vi động chưa?
- **Tác dụng phụ:** hàm có `cd`, đổi `PATH`/`IFS`, thiết lập trap, sửa file hoặc gửi yêu cầu ra ngoài không? Các tác dụng đó có được công bố không?
- **Môi trường riêng:** khi dùng subshell, pipeline hoặc command substitution, caller có đang trông chờ một phép gán biến không thể quay trở lại không?
- **Thư viện:** nạp bằng `.`/`source` hoặc dot-sourcing PowerShell có thực thi mã đáng tin và hạn chế tác dụng phụ lúc nạp không?
- **Biến môi trường:** chỉ `export` dữ liệu khi cần cho tiến trình con, không xuất secret không cần thiết.
- **Mã trạng thái:** phân biệt `return N` của shell với dữ liệu stdout, và `return value` của PowerShell với `exit N` của entrypoint.
- **Output:** hàm có giữ stdout/Success stream dành cho dữ liệu, còn chẩn đoán ở stderr/Error/Verbose phù hợp không?
- **PowerShell:** đã chọn đúng scope modifier, tham số có tên và chính sách splatting/`@PSBoundParameters` chưa?
- **Kiểm thử:** đã thử tên có khoảng trắng, đối số rỗng, nhiều đối số, mã lỗi của lệnh con, gọi lồng nhau, scope bị che và môi trường triển khai thực tế chưa?

**Kết luận:** tham số hàm là **giao diện tường minh** giữa caller và helper, còn phạm vi biến quyết định những thay đổi nào có thể ảnh hưởng đến phần còn lại của script. Trong POSIX sh, cần dựa vào tham số vị trí và `"$@"`, đồng thời thận trọng vì biến có tên không tự cục bộ. Bash bổ sung `local` và mảng nhưng cũng có phạm vi động. PowerShell dùng `param(...)`, parameter binding, scope modifier và splatting để quản lý giao diện hàm có cấu trúc hơn. Khi tách **đầu vào**, **dữ liệu trả về**, **trạng thái** và **tác dụng phụ**, thư viện dòng lệnh trở nên an toàn, dễ thử nghiệm và đáng tin cậy khi tự động hóa.
