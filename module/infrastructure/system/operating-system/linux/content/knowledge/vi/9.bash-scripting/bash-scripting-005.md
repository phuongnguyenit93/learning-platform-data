# Hàm, tham số hàm và mã trả về

Một script quản trị Ubuntu có thể bắt đầu bằng vài lệnh, rồi dần có thêm kiểm tra đầu vào, xử lý nhiều tệp và báo lỗi. Hàm giúp đặt tên cho từng phần công việc để người đọc hiểu được ý định và dùng lại các bước chung mà không sao chép nguyên khối lệnh.

Trong Bash, hàm được gọi như một lệnh. Nó nhận danh sách đối số, có mã trạng thái hoàn tất và có thể ghi dữ liệu ra stdout hoặc chẩn đoán ra stderr. `return` chủ yếu báo trạng thái; nó không trả về một chuỗi hoặc một danh sách theo cách quen thuộc của nhiều ngôn ngữ lập trình.

Bài học dùng Bash trên Ubuntu. Các ví dụ chỉ quan sát biến, đếm newline trong tệp tự tạo và in kết quả. Không cần `sudo`, không chỉnh cấu hình hoặc gọi dịch vụ thật. Script thực hành được chạy riêng bằng Bash, không nạp bằng `source` vào shell đang dùng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Khai báo và gọi một hàm bằng cú pháp Bash thông thường.
- Phân biệt tham số của script với tham số trong một lần gọi hàm.
- Dùng `local` để giới hạn các biến làm việc của hàm.
- Phân biệt `return`, `exit` và trạng thái của lệnh cuối.
- Thiết kế stdout cho dữ liệu, stderr cho chẩn đoán và mã trả về cho trạng thái.
- Thu kết quả của hàm mà vẫn kiểm tra được lỗi.
- Hiểu ảnh hưởng của command substitution và ngữ cảnh gọi lên trạng thái shell.

## 1. Định nghĩa một hàm và gọi như một lệnh

Dạng dễ đọc thường dùng:

```bash
say_hello() {
    printf '%s\n' 'Xin chao tu ham Bash'
}

say_hello
```

Trong định nghĩa, `say_hello` là tên hàm, `()` đánh dấu cú pháp khai báo và `{ ...; }` chứa phần thân. Việc shell đọc định nghĩa chưa thực hiện phần thân; lời gọi `say_hello` phía sau mới chạy các lệnh bên trong.

Khi gọi hàm Bash, không viết dấu ngoặc như một lời gọi hàm kiểu ngôn ngữ khác:

```text
say_hello
```

Với đối số, dùng cú pháp lệnh:

```text
say_hello doi_so_1 doi_so_2
```

Không viết `say_hello(doi_so_1)` trong câu lệnh Bash thông thường. Các đối số là những từ do shell phân tích, nên vẫn cần bảo toàn ranh giới bằng dấu nháy khi dữ liệu có dấu cách hoặc ký tự đặc biệt.

### Định nghĩa phải được thực hiện trước khi gọi

Trong một script đơn giản, đặt định nghĩa các hàm trước phần gọi chính. Nếu tên hàm chưa được định nghĩa vào lúc được gọi, shell không có cơ chế tự đọc trước mọi định nghĩa phía sau để giúp lời gọi thành công.

Đặt tên thể hiện công việc như `count_lines`, `print_usage` hoặc `check_input_file`. Tránh đặt trùng tên một tiện ích như `ls` hoặc `cat` nếu không chủ động muốn che khuất lệnh đó trong ngữ cảnh shell. Hàm có thể được gọi từ hàm khác, nhưng nên giữ luồng gọi rõ để có thể xác định nơi lỗi bắt đầu.

Cú pháp, thời điểm thực hiện và môi trường của hàm được mô tả trong [Bash Reference Manual, phần Shell Functions](https://www.gnu.org/software/bash/manual/bash.pdf#page=26).

## 2. Hàm nhận đối số qua tham số vị trí

Một hàm nhận một nhãn và in nó:

```bash
print_label() {
    if (( $# != 1 )); then
        printf '%s\n' 'print_label: can dung mot doi so.' >&2
        return 2
    fi

    printf 'Nhan: <%s>\n' "$1"
}

print_label 'ubuntu lab'
```

Kết quả:

```text
Nhan: <ubuntu lab>
```

Bên trong hàm, `$1` là đối số thứ nhất của **lần gọi hàm**, không nhất thiết là đối số thứ nhất của script.

| Biểu thức trong hàm | Ý nghĩa trong lần gọi hiện tại |
|---|---|
| `$1`, `$2`, ... | Các đối số vị trí của hàm |
| `${10}` | Đối số vị trí thứ mười |
| `$#` | Số đối số truyền cho hàm |
| `"$@"` | Từng đối số riêng, giữ cả đối số có khoảng trắng và đối số rỗng |
| `$0` | Vẫn là tên script/shell theo ngữ cảnh gọi, không tự đổi thành tên hàm |
| `${FUNCNAME[0]}` | Tên hàm đang thực hiện trong cơ chế theo dõi hàm của Bash |

Không gán `$1=...` để đặt biến nội bộ. Lấy giá trị vào một biến có tên hoặc dùng các builtin quản lý positional parameters khi thực sự cần.

### 2.1. Truyền tiếp các đối số

```bash
show_arguments() {
    printf 'So doi so cua ham: %d\n' "$#"

    local arg_value
    for arg_value in "$@"; do
        printf '<%s>\n' "$arg_value"
    done
}

show_arguments 'du lieu' '' '*.log'
```

Hàm nhận ba giá trị, trong đó có một chuỗi rỗng và một mẫu được giữ nguyên văn. `"$@"` duyệt đúng ba đối số đó; nó không ghép chúng thành một chuỗi rồi tách lại.

Nếu một hàm điều phối muốn chuyển toàn bộ đối số cho hàm khác, gọi `ham_khac "$@"`. `"$*"` có ý nghĩa ghép thành một chuỗi theo IFS và không thay thế được `"$@"` cho nhu cầu chuyển tiếp danh sách đường dẫn.

### 2.2. shift chỉ dịch tham số của lần gọi đang xét

```bash
show_second_after_shift() {
    if (( $# < 2 )); then
        printf '%s\n' 'Can it nhat hai doi so.' >&2
        return 2
    fi

    shift
    printf 'Doi so dau sau shift: %s\n' "$1"
}

show_second_after_shift 'first' 'second'
```

Hàm in `second`. Khi hàm kết thúc, các positional parameters của bên gọi được khôi phục theo cơ chế Bash. Không suy từ việc hàm làm `shift` rằng danh sách tham số ở cấp script cũng mất đối số đầu.

Điều đó khác với một biến toàn cục bị hàm sửa: biến thường không được tự khôi phục chỉ vì hàm kết thúc. Các quy tắc tham số vị trí và `shift` được mô tả trong [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html).

## 3. Hàm thường chạy trong ngữ cảnh shell gọi nó

Với lời gọi trực tiếp thông thường, Bash không tạo một tiến trình shell mới chỉ để thực hiện phần thân hàm. Vì vậy, các thay đổi trạng thái có thể tác động tới bên gọi.

Ví dụ chỉ thay biến trong một subshell để không làm thay đổi phiên tương tác bên ngoài:

```bash
(
    message='before'

    change_message() {
        message='after'
    }

    change_message
    printf '%s\n' "$message"
)
```

Kết quả là `after`. Biến không có `local`, nên lần gán trong hàm tác động tới biến đang nhìn thấy từ bên gọi trong khối này.

Tương tự, `cd`, thay đổi `umask` hoặc bật/tắt tùy chọn shell bên trong hàm gọi trực tiếp có thể còn ảnh hưởng sau khi hàm trả về. `local` cho một biến không tự cô lập mọi loại trạng thái này. Nếu một hàm cần tạm đổi thư mục, có thể dùng một subshell có chủ đích hoặc một cách quản lý trạng thái phù hợp; đừng thêm `cd` vào hàm chỉ vì muốn rút ngắn đường dẫn.

Hàm được gọi bên trong `$(...)`, pipeline hoặc subshell có thể nằm trong ngữ cảnh thực thi riêng. Do đó, hãy phân biệt **hàm** với **cách gọi hàm**: cách gọi quyết định còn có lớp môi trường nào bao quanh hay không.

## 4. Dùng local cho các biến làm việc

```bash
message='outside'

show_local_message() {
    local message='inside'
    printf 'Trong ham: %s\n' "$message"
}

show_local_message
printf 'Ngoai ham: %s\n' "$message"
```

Kết quả:

```text
Trong ham: inside
Ngoai ham: outside
```

`local` tạo biến cục bộ của hàm, che giá trị cùng tên ở ngữ cảnh bên ngoài trong thời gian phạm vi tương ứng tồn tại. Khi hàm trả về, giá trị bên ngoài lại được nhìn thấy.

Đây là khả năng của Bash, không phải một cơ chế có thể mặc định dùng y hệt trong mọi `/bin/sh`. Dùng Bash để chạy các script của bài.

### 4.1. Khai báo rồi gán rõ ràng

Với tham số đầu vào:

```bash
inspect_path() {
    if (( $# != 1 )); then
        return 2
    fi

    local inspect_path_value
    inspect_path_value=$1

    printf 'Dang xet: <%s>\n' "$inspect_path_value"
}
```

Kiểm tra số đối số trước khi lấy tham số bắt buộc. Dùng biến cục bộ giúp đọc ý nghĩa của `$1` trong phần còn lại của hàm, nhưng vẫn đặt dấu nháy khi truyền giá trị cho lệnh.

Việc một tên được khai báo `local` không có nghĩa giá trị của nó luôn hợp lệ hoặc đã được gán theo ý định. Gán rõ trước lần sử dụng, đặc biệt khi script có chế độ coi biến chưa gán là lỗi.

### 4.2. local trong Bash có phạm vi động

Một hàm con có thể nhìn thấy biến local của hàm đã gọi nó nếu nó tham chiếu tên đó mà không có khai báo local riêng. Ví dụ:

```bash
read_scope() {
    printf 'Gia tri nhin thay: %s\n' "$scope_label"
}

call_reader() {
    local scope_label='from-caller'
    read_scope
}

call_reader
```

`read_scope` nhìn thấy `scope_label` từ `call_reader`. Đây là phạm vi động của Bash, không phải một liên kết từ vựng cố định với nơi `read_scope` được định nghĩa. Quy tắc này được giải thích trong [Bash Reference Manual, phần local và dynamic scoping](https://www.gnu.org/software/bash/manual/bash.pdf#page=27).

Trong thiết kế thông thường, truyền dữ liệu cần thiết qua đối số rõ ràng hơn việc hàm con âm thầm phụ thuộc tên biến của hàm cha. Khai báo các biến làm việc bằng local và tránh tên quá chung trong các chuỗi hàm lồng nhau giúp giảm va chạm ngoài ý muốn.

## 5. return báo trạng thái, không phải nội dung tùy ý

Một hàm kiểm tra đường dẫn có phải tệp thường đọc được:

```bash
is_readable_regular_file() {
    if (( $# != 1 )); then
        printf '%s\n' 'Can dung mot duong dan.' >&2
        return 2
    fi

    [[ -f "$1" && -r "$1" ]]
}
```

Nếu phép thử cuối đúng, trạng thái hàm là `0`; nếu sai, trạng thái là `1`. Nó không cần in chữ `true` hoặc `false` để bên gọi dùng được kết quả.

```bash
if is_readable_regular_file '/etc/os-release'; then
    printf '%s\n' 'Co the tiep tuc voi tep theo phep kiem tra'
else
    file_check_status=$?
    printf 'Kiem tra khong dat; ma = %d\n' "$file_check_status" >&2
fi
```

Trong ví dụ, tài khoản và bố trí hệ thống thực tế quyết định kết quả. Phép kiểm tra trước cũng không khóa đường dẫn; khi đọc thật, vẫn phải xử lý trạng thái của thao tác mở/đọc.

### 5.1. Không có return thì lấy trạng thái lệnh cuối

```bash
masked_status() {
    false
    printf '%s\n' 'Da den cuoi ham'
}
```

Nếu `printf` thành công, hàm này trả `0` khi được chạy trong điều kiện không tự dừng trước đó, dù `false` đã báo thất bại. Bash không tự cộng dồn trạng thái mọi lệnh trong hàm thành một “cờ có lỗi”.

Khi lỗi phải kết thúc hàm, xử lý trực tiếp:

```bash
check_example() {
    if false; then
        return 0
    else
        printf '%s\n' 'Phep kiem tra that bai.' >&2
        return 1
    fi
}
```

Đây là ví dụ cơ chế, không phải một kiểm tra hệ thống thật. Trong hàm thực tế, thay `false` bằng lệnh cần kiểm tra và chọn quy ước mã có ý nghĩa.

`return` không có đối số dùng trạng thái của lệnh trước đó. Nếu cần giữ mã từ một công cụ, lưu ngay trước khi in chẩn đoán:

```bash
run_check() {
    local check_status

    if some_check_command; then
        return 0
    else
        check_status=$?
        printf 'Kiem tra loi, ma = %d\n' "$check_status" >&2
        return "$check_status"
    fi
}
```

`some_check_command` là tên minh họa, không phải tiện ích cần chạy trên Ubuntu. Điểm cần đọc là thứ tự lưu trạng thái, in lỗi rồi return mã đã lưu.

### 5.2. return và exit có phạm vi khác nhau

| Lệnh | Tác động chính |
|---|---|
| `return N` trong hàm | Kết thúc lời gọi hàm hiện tại, đưa trạng thái về bên gọi |
| `exit N` | Kết thúc shell/ngữ cảnh thực thi hiện tại theo cách gọi đang dùng |

Nếu gọi hàm trực tiếp trong một script, `exit` bên trong có thể kết thúc cả script thay vì chỉ kết thúc hàm. Nếu script được source vào một phiên tương tác, phạm vi còn có thể là phiên đó. Vì vậy, một hàm dùng lại thường dùng `return` để bên điều phối quyết định có dừng chương trình hay không.

`return` còn có ngữ nghĩa riêng trong một tệp được nạp bằng `source`; đó không phải cách bài thực hành khởi chạy. `return` ở cấp ngoài cùng của một script đang được chạy riêng, không trong hàm, không phải cách thay `exit` hợp lệ.

Mã trạng thái Bash dùng phạm vi 0..255. Không dùng `return` để gửi một số dòng có thể lớn hơn 255 hoặc chuỗi tên tệp. Giá trị ngoài phạm vi có thể bị lấy phần 8 bit thấp và không còn bằng dữ liệu gốc. Các quy tắc `return` được mô tả trong [Bash, builtin return](https://www.gnu.org/software/bash/manual/bash.pdf#page=63).

## 6. Hai kênh kết quả: dữ liệu và trạng thái

Một hàm đếm dòng có thể cần đưa ra số `300`. Dữ liệu ấy nên đi qua stdout, còn `return 0` biểu thị việc tính đã hoàn tất theo điều kiện của hàm.

```text
Hàm
├── stdout: dữ liệu, chẳng hạn số newline
├── stderr: chẩn đoán dành cho người gọi
└── return status: thành công hoặc loại không thành công
```

Một số đếm bằng `0` vẫn có thể là kết quả thành công: tệp rỗng có 0 newline. Không biến số dữ liệu 0 thành trạng thái thất bại chỉ vì câu hỏi đang dùng số học ở nơi khác.

### 6.1. Thu stdout bằng command substitution

```bash
make_label() {
    printf '%s\n' 'ubuntu lab'
    return 0
}

if label=$(make_label); then
    printf 'Da nhan: <%s>\n' "$label"
else
    label_status=$?
    printf 'Khong tao duoc nhan, ma = %d\n' "$label_status" >&2
fi
```

Biến nhận stdout của hàm; trạng thái của phép gán chỉ có command substitution này phản ánh kết quả được thu theo cơ chế Bash. `if` kiểm tra trạng thái trước khi dùng dữ liệu. Khi in lại, `"$label"` bảo toàn nội dung thành một đối số.

Command substitution loại các newline ở cuối stdout. Nó phù hợp với các giá trị văn bản như số đếm hoặc nhãn, nhưng không phải phương pháp bảo toàn nguyên vẹn mọi byte của dữ liệu nhị phân hoặc một tệp văn bản cần giữ chính xác các newline cuối.

Nếu hàm vừa in dữ liệu vừa in thông báo tiến độ lên stdout, biến có thể nhận cả hai và không còn chứa một giá trị như bên gọi mong đợi. Thiết kế chẩn đoán đi stderr ngay từ đầu. Đặc điểm môi trường và newline của `$(...)` được mô tả trong [Bash, phần Command Substitution](https://manpages.debian.org/trixie/bash/bash.1.en.html).

### 6.2. Tránh che mã lỗi bằng local

Bên trong một hàm, không viết theo thói quen:

```bash
local result=$(some_command)
```

Trong cấu trúc này, trạng thái cuối có thể là của builtin `local`, làm mất thông tin mà bạn đang định kiểm tra từ `some_command`. Tách khai báo và phép gán có kiểm tra:

```bash
local result
local result_status

if result=$(some_command); then
    printf '%s\n' "$result"
else
    result_status=$?
    printf 'Lenh tao du lieu that bai: %d\n' "$result_status" >&2
    return "$result_status"
fi
```

Các tên `some_command` ở đây vẫn là chỗ minh họa. Quy tắc thực hành là không gộp một thao tác khai báo có trạng thái riêng với lần thực thi mà trạng thái của nó cần được quan sát.

Không viết `if ! result=$(some_command); then code=$?; ...` nếu bạn muốn lấy nguyên mã của `some_command` bằng `$?` trong nhánh ấy: `!` đã đảo trạng thái. Dùng nhánh `else` trực tiếp như trên để giữ quy tắc dễ theo dõi.

## 7. Cách gọi ảnh hưởng tới thay đổi biến và xử lý lỗi

### 7.1. Hàm trong command substitution không cập nhật biến cha theo cách gọi trực tiếp

Ví dụ chạy trong một subshell ngoài để giữ phiên đang dùng:

```bash
(
    count_value=0

    change_and_print() {
        count_value=5
        printf '%s\n' 'done'
    }

    captured=$(change_and_print)
    printf 'Du lieu thu: %s\n' "$captured"
    printf 'Bien ben ngoai substitution: %d\n' "$count_value"
)
```

Bạn nhận dữ liệu `done` nhưng `count_value` ở bên ngoài `$(...)` vẫn là `0`. Phần gán trong hàm nằm trong môi trường thực thi command substitution. Nếu cần dữ liệu ra, hãy dùng stdout với hợp đồng rõ thay vì vừa mong có dữ liệu vừa mong cập nhật ngầm một biến ở cha.

Các cơ chế như nameref hoặc tham số biến đầu ra cũng tồn tại trong Bash, nhưng có quy tắc về tên và phạm vi riêng. Với bài này, đối số vào và stdout ra đủ cho công việc; chưa cần thêm tham chiếu biến theo tên.

### 7.2. Không dựa vào set -e để định nghĩa toàn bộ hợp đồng lỗi

Một hàm được gọi trong điều kiện `if`, một danh sách `&&`/`||` hoặc các ngữ cảnh khác có thể chịu quy tắc `errexit` khác với lời gọi đơn giản. Trong một số ngữ cảnh kiểm tra, `set -e` bị bỏ qua cho các lệnh trong thân hàm tương ứng.

Vì vậy, hàm có thao tác bắt buộc thành công nên chủ động kiểm tra thao tác đó rồi `return` trạng thái thích hợp. Một dòng `set -e` ở đầu script không thay thế các nhánh kiểm tra này. Script thực hành không dùng `set -e` để che giấu việc xử lý lỗi; từng hàm thể hiện rõ điều kiện tiếp tục.

Tương tự, nếu có pipeline, trạng thái còn phụ thuộc `pipefail` và các thành phần của pipeline. Khi chức năng chỉ cần đọc một tệp, truyền tệp trực tiếp thường dễ kiểm soát trạng thái hơn tạo pipeline không cần thiết.

## 8. Thiết kế một script có hàm đếm dòng và hàm điều phối

Tác vụ của phần thực hành:

- Người gọi truyền một hoặc nhiều đường dẫn.
- Mỗi đường dẫn hợp lệ phải phân giải tới tệp thường đọc được.
- Hàm `count_lines` in số newline của đúng một tệp, không in thông báo tiến độ lên stdout.
- Hàm `main` gọi hàm đếm cho từng đường dẫn, in một dòng số đếm và đường dẫn khi thành công.
- Nếu một tệp không đạt, ghi lỗi lên stderr, tiếp tục xét các đối số còn lại và kết thúc toàn chương trình với mã `1`.
- Nếu không có đối số, báo cách dùng và kết thúc với mã `2`.

Đây là thống kê newline, không phải cơ chế tự nhận diện số sự kiện của mọi định dạng nhật ký. Với dữ liệu bài, mỗi dòng nội dung kết thúc bằng LF, nên số newline tương ứng số dòng được chuẩn bị.

### Quy ước của các hàm

| Hàm/ngữ cảnh | stdout | stderr | Trạng thái |
|---|---|---|---|
| `count_lines` với đầu vào hợp lệ | Một số đếm | Chỉ khi có chẩn đoán cần báo | 0 |
| `count_lines` với sai số đối số | Không có kết quả dùng được | Cách dùng của hàm | 2 |
| `count_lines` không đọc được tệp phù hợp | Không được coi là dữ liệu thành công | Lỗi | 1 |
| `main` không nhận đối số | Không có báo cáo | Cách dùng chương trình | 2 |
| `main` xử lý mọi tệp thành công | Các dòng báo cáo | Không có lỗi | 0 |
| `main` có ít nhất một tệp lỗi | Các dòng thành công đã có | Lỗi tương ứng | 1 |

Nếu một công cụ bên trong đã in một phần stdout rồi thất bại, bên gọi không được dùng phần thu đó như dữ liệu hoàn chỉnh. Mã trạng thái vẫn quyết định dữ liệu có được chấp nhận hay không.

## 9. Thực hành: tạo và chạy chương trình hoàn chỉnh

### 9.1. Chuẩn bị dữ liệu riêng

Trong Bash trên Ubuntu bằng tài khoản thường:

```bash
if thu_muc_lab=$(mktemp -d); then
    mkdir -- "$thu_muc_lab/du lieu"
    printf 'alpha\nbeta\ngamma\n' > "$thu_muc_lab/du lieu/three.txt"
    touch -- "$thu_muc_lab/empty.txt"
    ln -s -- 'du lieu/three.txt' "$thu_muc_lab/good-link"
    printf 'Thu muc thuc hanh: %s\n' "$thu_muc_lab"
else
    printf '%s\n' 'Khong tao duoc thu muc tam' >&2
fi
```

Chỉ tiếp tục nếu chuẩn bị thành công và biến chứa đúng thư mục mới. Tệp `three.txt` có 3 newline, `empty.txt` có 0 newline. `good-link` là symlink tới tệp có ba dòng trong thư mục con; chính sách của hàm cho phép đường dẫn như vậy nếu đích là tệp thường đọc được.

### 9.2. Tạo script với hai hàm

```bash
cat > "$thu_muc_lab/report-lines.sh" <<'EOF'
#!/bin/bash

count_lines() {
    local lc_path
    local lc_status

    if (( $# != 1 )); then
        printf '%s\n' 'count_lines: can dung mot duong dan.' >&2
        return 2
    fi

    lc_path=$1

    if [[ ! -f "$lc_path" || ! -r "$lc_path" ]]; then
        printf 'count_lines: khong xac nhan duoc tep thuong doc duoc: <%s>\n' "$lc_path" >&2
        return 1
    fi

    if wc -l < "$lc_path"; then
        return 0
    else
        lc_status=$?
        printf 'count_lines: doc that that bai, ma wc = %d: <%s>\n' "$lc_status" "$lc_path" >&2
        return 1
    fi
}

main() {
    local main_path
    local main_count
    local main_status=0

    if (( $# == 0 )); then
        printf 'Cach dung: %s TEP [TEP ...]\n' "$0" >&2
        return 2
    fi

    for main_path in "$@"; do
        if main_count=$(count_lines "$main_path"); then
            printf '%s\t%s\n' "$main_count" "$main_path"
        else
            main_status=1
        fi
    done

    return "$main_status"
}

main "$@"
exit "$?"
EOF
```

Dấu phân cách `'EOF'` bảo toàn các biến trong here-document khi tạo script. Các `$1`, `$#` và `"$@"` được ghi vào mã, không bị shell ngoài khai triển sớm.

Đọc luồng gọi:

1. Bash đọc và đăng ký hai định nghĩa hàm.
2. Cấp script gọi `main "$@"`, chuyển nguyên danh sách đối số đầu vào.
3. `main` duyệt từng đường dẫn, mỗi lần gọi `count_lines` bằng một đối số.
4. `count_lines` kiểm tra, gọi `wc` với stdin từ tệp và dùng trạng thái để báo hoàn tất.
5. `main` chỉ chấp nhận số đếm khi lời gọi thành công, rồi ghi báo cáo.
6. Một biến cục bộ tích lũy việc đã có lỗi, để một tệp thành công về sau không xóa trạng thái lỗi trước đó.
7. `exit "$?"` ở cấp script chuyển ngay mã của `main` thành mã chương trình.

Các biến `lc_...` và `main_...` là biến làm việc được đặt tên riêng cho từng hàm. Việc tách tên giúp người đọc thấy hàm nào sở hữu chúng và giảm phụ thuộc ngầm do phạm vi động.

### 9.3. Kiểm tra cú pháp

```bash
bash -n -- "$thu_muc_lab/report-lines.sh"
ma_cu_phap=$?
printf 'Ma cu phap: %d\n' "$ma_cu_phap"
```

Chỉ chạy các ca sau khi cú pháp đúng. `bash -n` không chạy hàm đếm, không xác nhận đầu vào có tồn tại và không kiểm thử hợp đồng lỗi thay bạn.

Script được đọc qua `bash`, nên phần thực hành không cần cấp bit thực thi. Không dùng `source` để chạy chương trình có `exit` ở cuối vào shell hiện tại.

### 9.4. Đề bài A: tất cả tệp hợp lệ

```bash
bash -- "$thu_muc_lab/report-lines.sh" "$thu_muc_lab/du lieu/three.txt" "$thu_muc_lab/empty.txt" "$thu_muc_lab/good-link"
ma_script=$?
printf 'Ma bao cao hop le: %d\n' "$ma_script"
```

Dự đoán số dòng báo cáo và ba số đếm theo đúng thứ tự đối số. `wc` có thể đệm khoảng trắng theo cách hiển thị của bản công cụ; điểm cần đọc là số đếm trước Tab và đường dẫn tương ứng.

Tệp rỗng có được xem là lỗi không? Symlink có làm script đếm số ký tự của chuỗi đích không, hay mở nội dung tệp đích theo chuyển hướng?

### 9.5. Đề bài B: có một đầu vào không đạt

```bash
bash -- "$thu_muc_lab/report-lines.sh" "$thu_muc_lab/du lieu/three.txt" "$thu_muc_lab/khong-ton-tai.txt" "$thu_muc_lab/empty.txt"
ma_script=$?
printf 'Ma bao cao co loi: %d\n' "$ma_script"
```

Theo giao diện đã định nghĩa, script tiếp tục xét `empty.txt` sau lỗi đường dẫn ở giữa. Dự đoán stdout có mấy dòng dữ liệu, stderr cần nhắc đến tên nào và mã cuối là gì.

Có thể tách hai kênh để đọc rõ hơn:

```bash
bash -- "$thu_muc_lab/report-lines.sh" "$thu_muc_lab/du lieu/three.txt" "$thu_muc_lab/khong-ton-tai.txt" "$thu_muc_lab/empty.txt" > "$thu_muc_lab/report.tsv" 2> "$thu_muc_lab/errors.txt"
ma_script=$?
printf 'Ma khi tach kenh: %d\n' "$ma_script"
cat -- "$thu_muc_lab/report.tsv"
cat -- "$thu_muc_lab/errors.txt"
```

Hai tệp kết quả được ghi đè trong đúng thư mục lab. Chúng không có nghĩa một báo cáo thiếu một đầu vào đã trở thành thành công: mã cuối vẫn thể hiện lỗi theo hợp đồng.

### 9.6. Đề bài C: không có đối số hoặc đầu vào là thư mục

```bash
bash -- "$thu_muc_lab/report-lines.sh"
ma_script=$?
printf 'Khong co doi so: %d\n' "$ma_script"

bash -- "$thu_muc_lab/report-lines.sh" "$thu_muc_lab/du lieu"
ma_script=$?
printf 'Doi so la thu muc: %d\n' "$ma_script"
```

Phân biệt kiểm tra ở `main` và kiểm tra ở `count_lines`. Một thư mục đang tồn tại không đáp ứng yêu cầu tệp thường chỉ vì nó có thể chứa tệp.

## 10. Phần tự đối chiếu thực hành

| Ca | stdout | stderr | Mã script |
|---|---|---|---:|
| A: ba đường dẫn hợp lệ | Ba dòng, số đếm 3, 0, 3 | Không có lỗi trong điều kiện bình thường | 0 |
| B: tệp 3 dòng, tên vắng, tệp rỗng | Hai dòng thành công, số đếm 3 và 0 | Lỗi nêu tên khong-ton-tai.txt | 1 |
| C: không có đối số | Không có báo cáo | Cách dùng từ main | 2 |
| C: truyền thư mục | Không có báo cáo thành công | Lỗi loại tệp từ count_lines | 1 |

Số đếm 0 của tệp rỗng là dữ liệu hợp lệ, không phải trạng thái lỗi. `good-link` dẫn việc mở tới `three.txt`, nên cùng đếm 3 newline. Nếu symlink mất đích trước khi đọc, kết quả kiểm tra hoặc thao tác đọc thực sẽ không còn thành công.

Ở ca B, việc `empty.txt` được xử lý thành công sau lỗi không đổi `main_status` trở về 0. Đây là quyết định điều phối rõ ràng, khác với việc để trạng thái của một `printf` cuối vô tình quyết định toàn bộ chương trình.

Kết quả báo cáo có đường dẫn ngẫu nhiên của máy thực hành. Bảng TSV này dành cho các tên do bài tạo, không phải giao diện bảo toàn mọi tên tệp có Tab hoặc newline. Khi công việc thực tế cho phép các tên đó, cần chọn định dạng hoặc dấu phân cách phù hợp để chương trình nhận không mất ranh giới.

### Dọn dữ liệu đã tạo

Sau khi các ca đã hoàn tất và biến vẫn trỏ đúng thư mục thực hành:

```bash
rm -- "$thu_muc_lab/du lieu/three.txt" "$thu_muc_lab/empty.txt" "$thu_muc_lab/good-link" "$thu_muc_lab/report-lines.sh"
rm -- "$thu_muc_lab/report.tsv" "$thu_muc_lab/errors.txt"
rmdir -- "$thu_muc_lab/du lieu"
rmdir -- "$thu_muc_lab"
```

Nếu chưa chạy phần tách stdout/stderr, hai tệp cuối có thể chưa có. Kiểm tra thông báo và các tên còn lại; không cần xóa đệ quy để hoàn thành bài. `rmdir` không bỏ một thư mục vẫn chứa dữ liệu khác.

## 11. Chọn ranh giới hàm có ích

Một hàm nên mô tả một công việc có đầu vào, đầu ra và trạng thái đủ rõ để bên gọi sử dụng. Ví dụ, `count_lines` nhận đúng một tệp và cung cấp một số đếm; `main` quyết định duyệt những tên nào và toàn chương trình có hoàn tất theo yêu cầu không.

Không cần biến mọi dòng thành một hàm hoặc thêm lớp gọi chỉ để làm script dài hơn. Tách khi khối có tên giúp thể hiện ý định, cần dùng lại, hoặc có hợp đồng lỗi nên được quản lý độc lập. Nếu hàm buộc người đọc biết nhiều biến toàn cục chưa công bố, ranh giới đó chưa làm công việc rõ hơn.

Khi sửa một hàm, xem cả ba kênh: stdout có còn đúng dạng dữ liệu mà bên gọi thu không, stderr có còn giải thích lỗi và mã trả về có giữ nguyên quy ước không. Thêm một dòng `printf` để “debug” trên stdout có thể phá giao diện của một hàm ngay cả khi phần tính toán không đổi.

Một cấu trúc Bash dễ kiểm chứng dùng đối số để nhận dữ liệu, local cho biến làm việc, return để báo trạng thái và một phần điều phối quyết định khi nào kết thúc chương trình. Các quy tắc này giúp script quản trị Ubuntu lớn dần mà người đọc vẫn theo được mỗi lời gọi nhận gì, tạo gì và báo lỗi như thế nào.
