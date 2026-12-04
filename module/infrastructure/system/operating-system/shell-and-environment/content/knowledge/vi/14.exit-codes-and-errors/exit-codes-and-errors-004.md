# Trạng thái lệnh cuối, pipeline và nhóm lệnh

## 1. Mục tiêu và vấn đề mở đầu

Một chương trình có thể báo lỗi, trả ít dữ liệu hoặc thất bại giữa chừng, nhưng **trạng thái mà shell ghi nhận cuối cùng** chưa chắc phản ánh mọi lệnh đã chạy. Ba ví dụ POSIX sh/Bash:

```sh
false
printf 'Lệnh đơn: %s\n' "$?"

false | true
printf 'Pipeline: %s\n' "$?"

( false; true )
printf 'Nhóm lệnh: %s\n' "$?"
```

Trong shell thông dụng với cấu hình mặc định, kết quả lần lượt là **1, 0, 0**: `false` trả 1; pipeline thường lấy mã của **phần tử cuối** `true`; nhóm ngoặc tròn trả trạng thái của **lệnh cuối trong nhóm**, cũng là `true`.

Đây là trọng tâm bài **Trạng thái lệnh cuối, pipeline và nhóm lệnh** thuộc chương **Mã thoát và lỗi** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Kiến thức gắn với mục tiêu làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline, tiến trình, PATH và tự động hóa Bash/PowerShell an toàn, dễ kiểm tra.

Sau bài này, bạn sẽ biết:

1. Phân biệt **dữ liệu stdout/stderr** với **exit status**.
2. Đọc `$?` ngay sau lệnh, không vô tình kiểm tra kết quả của lệnh khác.
3. Hiểu mã tổng pipeline trên POSIX sh và Bash, tùy chọn `pipefail` và mảng `PIPESTATUS`.
4. Giải thích trạng thái nhóm `{ ...; }`, `( ... )`, hàm, command substitution và công việc nền.
5. Viết nhánh lỗi có điều kiện, phân biệt lỗi thực sự với “không tìm thấy kết quả”.
6. Chọn đúng biến trạng thái trên PowerShell (`$?`, `$LASTEXITCODE`) và CMD (`ERRORLEVEL`).

## 2. Trạng thái thoát khác nội dung đầu ra

Một lệnh ngoài thường có ba kết quả quan sát được: **stdout** (descriptor 1), **stderr** (descriptor 2) và **mã thoát**. POSIX quy ước trạng thái **0** là thành công, **khác 0** là thất bại hoặc một tình trạng do tiện ích định nghĩa. Việc có in chữ “ERROR” hay có ghi dữ liệu ra stdout **không tự quyết định** exit status.

```sh
true                    # không in dữ liệu, thường trả 0
false                   # không in dữ liệu, thường trả 1
printf 'Hoàn thành\n'    # in dữ liệu, thường trả 0
```

Chính chương trình quy định ý nghĩa từng mã. Ví dụ:

| Công cụ | Mã thường gặp | Ý nghĩa |
|---|---|---|
| `grep` | 0 / 1 / lớn hơn 1 | Có khớp / không khớp / có lỗi |
| `diff` | 0 / 1 / lớn hơn 1 | Không khác nhau / có khác biệt / có lỗi |
| `true` | 0 | Thành công |
| `false` | 1 | Thất bại theo quy ước |
| `robocopy.exe` (Windows) | Bitmask | Từ 0 đến 7 thường chưa phải lỗi nghiêm trọng; từ 8 trở lên thường báo lỗi |

**Không mặc định mọi mã khác 0 là lỗi vận hành nghiêm trọng.** Một bài kiểm tra tìm kiếm trả 1 khi không có khớp có thể vẫn là kết quả nghiệp vụ hợp lệ.

### Các mã đặc biệt khi shell không chạy được chương trình

Trong POSIX sh/Bash, khi shell **không tìm thấy lệnh**, mã thường là **127**; khi tìm thấy tệp nhưng **không thể thực thi**, thường là **126**. Ví dụ:

```sh
totally_missing_command_987654
code=$?
printf 'Mã không tìm thấy: %s\n' "$code"
```

Chương trình cũng có thể tự trả 126/127, nên chỉ nhìn con số không đủ để biết lỗi nằm ở shell hay ứng dụng. Khi tiến trình bị tín hiệu kết thúc, Bash thường báo mã lớn hơn 128, thường theo quy tắc 128 + số tín hiệu; **đừng coi đây là biểu diễn di động tuyệt đối** giữa mọi shell và hệ điều hành.

Trên nhiều hệ Unix, shell quan sát giá trị trong khoảng **0–255**; các giá trị ngoài khoảng khi dùng `exit N` có thể bị biến đổi. Nên tài liệu hóa một bộ mã nhỏ, ổn định thay vì phụ thuộc mã nguyên tùy ý.

## 3. `$?` ghi trạng thái gần nhất, không phải “lỗi gần nhất”

`$?` là **tham số đặc biệt** của POSIX sh/Bash, phản ánh trạng thái của pipeline đồng bộ hoặc lệnh/nhóm vừa hoàn thành.

```sh
false
printf 'Mã của false: %s\n' "$?"
printf 'Mã ngay lúc này: %s\n' "$?"
```

Dòng đầu thường in 1; dòng thứ hai thường in 0, do `printf` trước đó đã chạy thành công.

### Lưu mã ngay sau lệnh cần kiểm tra

```sh
some_tool --check './data file.txt'
rc=$?

printf 'Tool trả mã %s\n' "$rc"
if [ "$rc" -ne 0 ]; then
    printf 'Kiểm tra thất bại\n' >&2
fi
```

`some_tool` là tên minh họa; thay bằng công cụ thực tế. Nếu chèn `printf`, `test` hoặc một lệnh khác **trước khi** gán `rc=$?`, giá trị đang kiểm tra có thể đã thuộc về lệnh chen vào.

**Sai về logic:**

```sh
some_tool --check './data file.txt'
printf 'Đã chạy kiểm tra\n'
if [ "$?" -ne 0 ]; then
    printf 'Lỗi từ tool\n' >&2
fi
```

Nhánh `if` ở đây thực chất kiểm tra `printf`, **không phải** `some_tool`.

Khi chỉ cần nhánh thành công/thất bại, thường đơn giản hơn:

```sh
if some_tool --check './data file.txt'; then
    printf 'Đã xác minh dữ liệu\n'
else
    printf 'Công cụ trả trạng thái không thành công\n' >&2
fi
```

Nếu cần phân loại lỗi theo **mã số**, vẫn phải lưu mã ngay tại vị trí thích hợp.

## 4. Danh sách lệnh tuần tự và có điều kiện trả mã nào?

Trạng thái của một danh sách lệnh thường phản ánh **lệnh được thực thi cuối cùng**, không tổng hợp toàn bộ mã của những lệnh trước.

```sh
false; true
printf 'Danh sách tuần tự: %s\n' "$?"

true && false
printf 'Danh sách AND: %s\n' "$?"

false || true
printf 'Danh sách OR: %s\n' "$?"
```

Kết quả tương ứng là **0, 1, 0**:

- `;` ngăn hai lệnh tuần tự; `true` chạy cuối và trả 0.
- `&&` chỉ chạy vế phải khi trái trả 0; ở đây `false` chạy cuối và trả 1.
- `||` chỉ chạy vế phải nếu trái trả khác 0; `true` dự phòng chạy cuối và trả 0.

Nếu một nhánh bị **bỏ qua**, trạng thái của danh sách thường chính là trạng thái lệnh/pipeline **được thực thi cuối**:

```sh
false && printf 'Không chạy\n'
printf 'Mã sau AND: %s\n' "$?"

true || printf 'Không chạy\n'
printf 'Mã sau OR: %s\n' "$?"
```

Kết quả lần lượt là **1** rồi **0**. Short-circuit không “sửa” thất bại; chỉ quyết định vế nào có chạy hay không.

### `A && B || C` không phải if/else tổng quát

```sh
true && false || printf 'Fallback vẫn được gọi\n'
```

A thành công, B thất bại, nên C vẫn chạy. Với `if A; then B; else C; fi`, nhánh `else` không chạy chỉ vì B thất bại. Trong POSIX sh/Bash, `&&` và `||` có cùng mức ưu tiên và kết hợp từ trái sang phải. Với logic nhiều nhánh, ưu tiên cấu trúc `if`/`case` rõ ràng.

### Dấu `!` đảo trạng thái nhưng che mã gốc

```sh
! false
printf 'Sau phủ định: %s\n' "$?"
```

Kết quả là 0. Nhưng `! grep -q 'ERROR' ./app.log` không cho biết grep trả **1 (không khớp)** hay **mã khác (lỗi đọc)**. Dùng `!` khi chỉ cần Boolean thành công/thất bại; khi cần phân loại, lưu **mã gốc**.

## 5. Trạng thái pipeline POSIX sh/Bash mặc định

Pipeline `A | B` đưa stdout của A vào stdin của B. Các phần tử thường hoạt động **đồng thời**, không phải A thành công xong B mới chạy. Mặc định, POSIX sh và Bash lấy **trạng thái phần tử cuối** làm trạng thái toàn pipeline (ngoại trừ `!`).

```sh
false | true
printf 'Mã pipeline: %s\n' "$?"

true | false
printf 'Mã đổi thứ tự: %s\n' "$?"
```

Kết quả thường là **0** và **1**. Cùng một lỗi lệnh con, nhưng mã tổng khác nhau khi thay vị trí phần tử.

```mermaid
flowchart LR
    A["Nguồn: trả 1"] -->|"stdout qua pipe"| B["Đích: trả 0"]
    B --> C["Pipeline mặc định: 0"]
    D["Nguồn: trả 0"] -->|"stdout qua pipe"| E["Đích: trả 2"]
    E --> F["Pipeline mặc định: 2"]
```

### Vì sao điều kiện sau pipeline đôi khi sai ý định?

```sh
false | true && printf 'Pipeline được coi là thành công\n'
```

Nhánh `&&` có thể chạy vì shell nhìn trạng thái của **toàn pipeline**: 0 của `true`.

Trong xử lý log:

```sh
grep 'ERROR' './app.log' | sort | uniq
```

Nếu grep không tìm thấy dòng khớp và trả 1, hai lệnh sau vẫn có thể hoàn thành với dữ liệu rỗng và pipeline báo 0. Điều đó **không nhất thiết là sai**: có thể bạn chủ ý muốn in ra các lỗi có sẵn và chấp nhận kết quả rỗng. Cần xác định yêu cầu nghiệp vụ trước khi quyết định coi kết quả này là thất bại.

Phủ định `!` đứng trước pipeline đảo **mã tổng**, không đảo riêng mã của A:

```sh
! false | true
printf 'Mã sau !: %s\n' "$?"
```

Pipeline gốc trả 0, nên mã sau `!` là **1**.

## 6. Bash `pipefail` và `PIPESTATUS`

Bash có tùy chọn `pipefail`. Khi bật, trạng thái pipeline là **mã khác 0 của phần tử thất bại nằm ngoài cùng bên phải**, hoặc 0 nếu tất cả phần tử thành công.

```bash
(
    set -o pipefail
    false | true
    printf 'Có pipefail: %s\n' "$?"

    true | false | true
    printf 'Lỗi ở giữa: %s\n' "$?"
)
```

Kết quả của hai pipeline là **1** thay vì 0 ở chế độ mặc định. Ngoặc tròn tạo subshell để không thay tùy chọn của shell bên ngoài.

| Mã các phần tử, từ trái sang phải | Mặc định | Bash bật pipefail |
|---|---:|---:|
| `0, 0, 0` | 0 | 0 |
| `1, 0, 0` | 0 | 1 |
| `0, 2, 0` | 0 | 2 |
| `1, 2, 0` | 0 | 2 |
| `1, 0, 3` | 3 | 3 |

Không giả định `pipefail` luôn có trên mọi `/bin/sh`: nó không phải yêu cầu phổ quát của POSIX sh. Khi cần tính di động, kiểm tra trạng thái từng bước theo một quy trình riêng.

### 6.1. Bash `PIPESTATUS` giữ được từng mã

Ngay sau pipeline, Bash có mảng đặc biệt `PIPESTATUS` chứa trạng thái các phần tử theo đúng thứ tự:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf 'Số phần tử: %s\n' "${#codes[@]}"
printf 'Mã từng bước: <%s>\n' "${codes[@]}"
```

Mảng thu được thường là **1, 0, 1**. Hãy **sao chép ngay** bằng lệnh `codes=( "${PIPESTATUS[@]}" )`: kể cả `echo` hoặc `printf` dùng để debug cũng có thể cập nhật `PIPESTATUS` và làm mất trạng thái của pipeline cần kiểm tra.

`PIPESTATUS` là tính năng riêng Bash, **không** thuộc POSIX sh. Nếu cần tự chọn mã khác 0 của phần tử thất bại ngoài cùng bên phải:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
result=0
for code in "${codes[@]}"; do
    if (( code != 0 )); then
        result=$code
    fi
done
printf 'Mã lỗi xa bên phải nhất: %s\n' "$result"
```

Đây là phép tính từ **bản sao của mảng**, không phải cách tự thay đổi `$?` của shell. Nếu muốn kết thúc script bằng mã đã tính, dùng `exit "$result"` tại nơi cần kết thúc.

### 6.2. SIGPIPE khi người đọc kết thúc sớm

Nếu người đọc chỉ cần một phần kết quả rồi đóng pipe, phía ghi có thể nhận **SIGPIPE**. Điều này dễ xuất hiện với `head` hoặc `grep -q`:

```bash
(
    set -o pipefail
    yes | head -n 1
    printf 'Mã pipeline: %s\n' "$?"
)
```

`yes` liên tục phát dòng; `head` lấy một dòng rồi thoát. Producer có thể bị SIGPIPE, khiến pipeline có pipefail báo khác 0 dù yêu cầu **lấy một dòng** đã hoàn tất. Trạng thái cụ thể còn phụ thuộc hệ thống/lịch chạy. Cần hiểu ý nghĩa chương trình chứ không chỉ “bật pipefail là xong”.

## 7. Pipeline và phạm vi biến

Trong Bash, các phần tử pipeline thường chạy trong môi trường subshell; có ngoại lệ trong một số cấu hình như `lastpipe`. Thay đổi biến trong vòng lặp thuộc pipeline thường **không** hiện ra ở shell cha:

```sh
count=0
printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done
printf 'Sau pipeline: count=%s\n' "$count"
```

Nhiều shell in `0`, vì vòng lặp chạy trong subshell. Nhưng một số shell và cấu hình khác xử lý phần tử cuối khác đi, nên **không dựa vào kết quả biến này** khi muốn script di động.

Nếu nguồn là tệp, dùng redirection mà không tạo pipeline:

```sh
count=0
while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
done < './lines.txt'
printf 'Đã đọc %s dòng\n' "$count"
```

Nếu nguồn là lệnh phát dữ liệu, Bash có cú pháp `< <(command)` gọi là process substitution:

```bash
count=0
while IFS= read -r line; do
    count=$((count + 1))
done < <(printf 'a\nb\n')
printf 'Đã đọc %s dòng\n' "$count"
```

Process substitution **không phải POSIX sh**; trạng thái của tiến trình phát dữ liệu cũng không tự trở thành mã của vòng lặp. Nếu nguồn bắt buộc thành công, phải kiểm tra nó bằng cơ chế riêng.

## 8. Trạng thái nhóm `{ ...; }` và `( ... )`

Hai kiểu nhóm POSIX sh/Bash có **trạng thái của danh sách bên trong**, nhưng khác về phạm vi thực thi:

| Thuộc tính | `{ list; }` | `( list )` |
|---|---|---|
| Môi trường | Shell hiện tại | Subshell |
| Thay đổi `cd`, biến, `IFS` | Có thể ảnh hưởng phía sau | Không ảnh hưởng shell cha |
| Mã tổng | Mã của danh sách trong nhóm | Mã của danh sách trong subshell |
| Tự tổng hợp mọi lỗi con? | Không | Không |
| Có thể đặt `> file` cho cả nhóm? | Có | Có |

### 8.1. Ngoặc nhọn: mã của lệnh cuối được thực thi

```sh
{ false; true; }
printf 'Mã nhóm ngoặc nhọn: %s\n' "$?"
```

Kết quả là **0** dù `false` bên trong thất bại, vì `true` cuối nhóm trả 0.

```sh
name='ban đầu'
{ name='đã đổi'; printf 'Bên trong: %s\n' "$name"; }
printf 'Bên ngoài: %s\n' "$name"
```

Biến ngoài trở thành `đã đổi`: dấu ngoặc nhọn **không** tạo subshell. Cú pháp yêu cầu khoảng trắng và dấu `;` hoặc newline trước `}`.

### 8.2. Ngoặc tròn: nhóm chạy trong subshell

```sh
name='ban đầu'
( name='trong subshell'; false; true )
group_code=$?
printf 'Bên ngoài: %s; mã nhóm: %s\n' "$name" "$group_code"
```

Biến `name` bên ngoài vẫn là `ban đầu`, và `group_code` bằng **0**. Thay đổi biến trong subshell không trở lại shell cha. Mã của subshell vẫn phản ánh lệnh cuối trong danh sách của nó.

Nếu lỡ gọi lệnh khác sau nhóm:

```sh
( false )
printf 'Thông báo sau nhóm\n'
printf 'Mã hiện tại: %s\n' "$?"
```

thì mã cuối là của `printf` trước đó (thường 0), **không** còn là 1 của `( false )`. Hãy lưu mã ngay sau dấu ngoặc đóng.

### 8.3. Chuyển hướng cả nhóm không phải rollback

```sh
{ false; printf 'Vẫn tiếp tục\n'; } > './group.log'
status=$?
printf 'Nhóm báo %s\n' "$status"
```

Nhóm thường trả 0 vì `printf` cuối thành công. Đồng thời `> group.log` có thể **mở và cắt nội dung tệp trước khi nhóm thực thi**. Một nhóm báo thành công không chứng minh mọi lệnh con đã thành công hay dữ liệu trước đó được bảo toàn.

Khi muốn các bước phải cùng thành công, cần đặt điều kiện:

```sh
{
    command_a &&
    command_b
} || {
    printf 'Một bước bị lỗi\n' >&2
    exit 1
}
```

Hai tên `command_a`, `command_b` là placeholder minh họa, phải đổi thành công cụ thực. `exit 1` ở ví dụ nhằm kết thúc **script**, không nên thử ở terminal tương tác bạn muốn giữ mở; đồng thời mã lỗi gốc sẽ bị thay bằng 1 nếu không lưu trước.

## 9. Hàm shell và câu lệnh điều kiện có trạng thái nào?

### 9.1. Hàm trả mã cuối hoặc mã `return` chủ động

Trong POSIX sh/Bash, một hàm có trạng thái của lệnh cuối chạy trong hàm, trừ khi dùng `return` để quyết định rõ:

```sh
check_one() {
    false
    printf 'Vẫn chạy trong hàm\n'
}

check_one
printf 'Mã hàm: %s\n' "$?"
```

Nếu `printf` thành công, mã hàm là **0** mặc dù `false` trước đó trả 1. Hàm không tự tổng hợp mọi lỗi.

Hàm trả mã chủ động:

```sh
check_file() {
    if [ ! -r "$1" ]; then
        printf 'Không đọc được: %s\n' "$1" >&2
        return 2
    fi

    grep -q 'READY' "$1"
    return $?
}

check_file './status.txt'
result=$?
printf 'check_file trả: %s\n' "$result"
```

Ở đây, mã 2 được **chủ ý** dành cho điều kiện không thể đọc tệp, trong khi `grep` trả 0 khi có mẫu hoặc 1 khi không có mẫu. Khi thiết kế API hàm, cần ghi rõ mã nào thể hiện trạng thái nghiệp vụ và mã nào là lỗi.

**Cẩn thận:** mã 2 cũng có thể xuất hiện khi chính `grep` gặp lỗi, nên nếu cần phân biệt chính xác mọi nguyên nhân, đừng gộp các mã không kiểm soát vào cùng một dải mà không có quy ước.

### 9.2. `if`, vòng lặp và `case` đều trả trạng thái theo quy tắc cấu trúc

```sh
if false; then
    printf 'Không chạy\n'
else
    printf 'Nhánh else chạy\n'
fi
printf 'Mã của if: %s\n' "$?"
```

Trạng thái của `if` là trạng thái của danh sách lệnh trong nhánh được chọn, hoặc 0 nếu không có điều kiện nào đúng và không có nhánh else (theo POSIX sh). Ở ví dụ trên, `printf` của nhánh else thường trả 0, nên `if` cũng trả 0, **không phải** mã 1 của điều kiện `false`.

Tương tự, `while`, `until` và `for` không tự tổng hợp mọi lỗi trong các lượt lặp. Trong các điều kiện nhất định, trạng thái thường dựa trên **lệnh cuối được thực thi trong thân**, hoặc 0 khi không có vòng lặp/thân phù hợp được thực hiện. Cần xem đặc tả của chính cấu trúc nếu muốn dùng mã tổng như hợp đồng.

Với `case`:

```sh
value='ok'
case "$value" in
    ok)  printf 'Hợp lệ\n' ;;
    *)   printf 'Không hợp lệ\n' >&2; false ;;
esac
printf 'Mã case: %s\n' "$?"
```

Vì nhánh `ok` in thành công, mã của `case` là 0. Một nhánh được chọn có thể tự đặt trạng thái khác 0 nếu yêu cầu.

## 10. Command substitution có thể che mã lỗi

`$(command)` chạy một lệnh để lấy stdout làm chuỗi. **Trạng thái của lệnh chứa phép thay thế** phụ thuộc **toàn bộ câu lệnh bên ngoài**, không luôn là trạng thái của lệnh con.

Trong POSIX sh/Bash:

```sh
output=$(false)
printf 'Mã lúc này: %s\n' "$?"
```

Dòng `printf` trên thực hiện mở rộng `$?` trước khi chạy chính nó, nên thường **in 1**, là mã của phép gán ngay trước đó. Tuy vậy, cách đọc mã trực tiếp trong lệnh in khó bảo trì khi thêm logging; nếu cần xử lý mã ở nhiều chỗ, hãy lưu riêng:

```sh
output=$(false)
rc=$?
printf 'Mã phép gán: %s\n' "$rc"
```

Vì đây là **lệnh chỉ gồm phép gán và command substitution**, trạng thái của nó thường là trạng thái của command substitution cuối, tức 1.

Nhưng khi lệnh ngoài là `printf`:

```sh
printf 'Kết quả: <%s>\n' "$(false)"
printf 'Mã của printf: %s\n' "$?"
```

`false` chạy trong quá trình mở rộng, nhưng lệnh ngoài `printf` thường trả **0**, che mất mã khác 0 của phép thay thế.

**Bash lưu ý:** viết `local output=$(some_command)` trong hàm có thể khiến trạng thái của builtin `local` che mất lỗi của command substitution. `local` không phải một thành phần POSIX sh bắt buộc. Khi dùng Bash, hãy tách thành hai lệnh nếu cần giữ chính xác mã:

```bash
work() {
    local output rc
    output=$(some_command)
    rc=$?
    if (( rc != 0 )); then
        printf 'some_command thất bại: %s\n' "$rc" >&2
        return "$rc"
    fi
    printf 'Kết quả: %s\n' "$output"
}
```

`some_command` chỉ là tên minh họa. Ví dụ dùng Bash cụ thể để tách lệnh khai báo và phép gán. Khi đầu ra có dữ liệu nhị phân hoặc newline ở cuối mang ý nghĩa, cần nhớ command substitution không thích hợp để giữ nguyên mọi byte; POSIX/Bash loại bỏ các newline cuối kết quả.

## 11. Lệnh nền: trạng thái lúc khởi chạy không phải lúc hoàn tất

Ký hiệu `&` đặt sau lệnh hoặc danh sách ở POSIX sh/Bash cho biết công việc được **khởi động bất đồng bộ**. Shell có thể báo trạng thái khởi động danh sách là 0 khi công việc nền chưa thực sự hoàn thành. Muốn biết mã hoàn tất, cần `wait`:

```sh
( exit 7 ) &
pid=$!

printf 'Đã khởi động công việc nền, PID=%s\n' "$pid"
wait "$pid"
rc=$?
printf 'Mã hoàn tất công việc nền: %s\n' "$rc"
```

Kết quả `rc` thường là **7**. `$!` giữ PID của công việc nền phù hợp vừa khởi động, còn `wait "$pid"` đợi công việc đó và trả trạng thái hoàn tất.

Hai giá trị khác nhau:

```sh
( exit 9 ) &
started=$?
pid=$!

wait "$pid"
finished=$?

printf 'Mã danh sách bất đồng bộ: %s; mã công việc: %s\n' "$started" "$finished"
```

Mã `started` thường là 0, nhưng `finished` là 9. Không dùng `$?` ngay sau dấu `&` để kết luận công việc nền đã thành công.

Với **nhiều** công việc nền, phải lưu PID và kết quả của từng công việc; nếu chỉ đợi một công việc cuối thì có thể bỏ sót lỗi công việc khác. Trong kịch bản có job control, tín hiệu, tiến trình bị hủy hoặc shell kết thúc, `wait` còn có những quy tắc riêng cần tra tài liệu shell.

## 12. Vì sao `set -e` không phải trình kiểm tra lỗi tổng quát?

`set -e` (*errexit*) làm shell thoát ở **một số ngữ cảnh** khi gặp trạng thái thất bại. Tuy nhiên, những lệnh được dùng làm điều kiện của `if`, `while`, hoặc các vị trí nhất định trong danh sách `&&`/`||`, pipeline và phủ định `!` có **ngoại lệ**.

```bash
#!/usr/bin/env bash
set -euo pipefail

if grep -q 'READY' ./status.txt; then
    printf 'Đã sẵn sàng\n'
else
    printf 'Không thấy READY hoặc gặp lỗi đọc\n' >&2
fi
```

Trạng thái khác 0 của `grep` trong điều kiện `if` không khiến `errexit` dừng script ngay trước khi nhánh else được xét. Lỗi truy cập và “không tìm thấy” vẫn cần phân loại nếu ý nghĩa nghiệp vụ khác nhau.

### 12.1. Một hàm được gọi trong điều kiện có thể không dừng tại lệnh lỗi

```bash
#!/usr/bin/env bash
set -e

do_work() {
    false
    printf 'Bước sau false vẫn có thể chạy\n'
}

if do_work; then
    printf 'Hàm được xem là thành công\n'
fi
```

Trong Bash, khi hàm được gọi ở **ngữ cảnh điều kiện** của `if`, hành vi `errexit` đối với các lệnh bên trong có thể bị vô hiệu trong ngữ cảnh này. `printf` sau `false` vẫn có thể chạy và làm mã hàm thành 0. Đây là lý do không thiết kế API hàm chỉ dựa vào `set -e` để truyền mọi lỗi.

### 12.2. Một lệnh tạo tệp có thể làm hỏng dữ liệu trước khi trả lỗi

```sh
# KHÔNG thực hiện trên dữ liệu thật
cat ./data.txt > ./data.txt
```

Shell có thể cắt tệp đích **trước khi** `cat` đọc nội dung. `cat` sau đó còn có thể trả **0** vì đọc được tệp đã rỗng. `set -e` và kiểm tra `$?` không tự nhận ra dữ liệu vừa bị mất.

Vì vậy trạng thái thành công **không đồng nghĩa dữ liệu đã chính xác**. Khi xử lý tệp quan trọng, ghi sang tệp tạm, xác minh nội dung rồi mới thay thế.

### 12.3. Khi nào dùng `trap`?

Trong Bash, `trap` có thể dọn tài nguyên khi script thoát:

```bash
#!/usr/bin/env bash
set -euo pipefail

tmp=$(mktemp)
trap 'rm -f -- "$tmp"' EXIT

printf '%s\n' 'Nội dung kiểm tra' > "$tmp"
test -s "$tmp"
printf 'Đã xác minh tệp tạm\n'
```

`trap EXIT` thực hiện dọn tệp tạm khi script kết thúc theo các con đường thoát bình thường mà trap được chạy. Nó **không** thay thế backup, không chạy được sau mọi loại tín hiệu/kết thúc đột ngột và không hoàn tác ghi dữ liệu đã xảy ra. Trong Bash, `trap ERR` và `set -E` còn có quy tắc riêng và nhiều ngoại lệ gắn với `errexit`; đừng coi `ERR` là callback chắc chắn cho mọi thất bại ở mọi ngữ cảnh.

**Thiết kế tốt:** xác định một bước “thành công” bằng cả **mã thoát** lẫn **điều kiện hậu kiểm** (tệp đầu ra tồn tại, đúng định dạng, số bản ghi hợp lệ), thay vì chỉ dựa vào cờ tự dừng.

## 13. PowerShell: trạng thái lệnh cuối có hai biến khác nhau

PowerShell dùng pipeline đối tượng và có hệ thống lỗi cmdlet khác với chương trình native. Hai biến quan trọng:

| Biến | Kiểu | Ý nghĩa |
|---|---|---|
| `$?` | Boolean `$true`/`$false` | Trạng thái thành công của thao tác PowerShell gần nhất |
| `$LASTEXITCODE` | Số nguyên khi có giá trị | Mã thoát của chương trình native gần nhất (và một số trường hợp script) |

Khi gọi một chương trình native:

```powershell
& cmd.exe /d /c 'exit /b 7'
$nativeCode = $LASTEXITCODE
$nativeSucceeded = $?

"Exit code: $nativeCode"
"PowerShell status: $nativeSucceeded"
```

Lưu hai biến **ngay sau lời gọi** (phép gán `$nativeCode` tự thành công, có thể khiến `$?` ở lệnh sau không còn phản ánh native call). Vì vậy **ví dụ trên cố tình minh họa một bẫy**: giá trị `$nativeSucceeded` thường đã thành `$true` do phép gán trước đó. Cách đúng nếu cần cả hai:

```powershell
& cmd.exe /d /c 'exit /b 7'
$succeeded = $?
$nativeCode = $LASTEXITCODE

"Native trả $nativeCode; trạng thái lệnh là $succeeded"
```

Kỳ vọng: `nativeCode=7` và `succeeded=False` khi không có cấu hình đặc biệt thay đổi cách chạy. `$LASTEXITCODE` **không được cập nhật bởi mọi cmdlet**; đừng đọc nó sau một loạt cmdlet và nghĩ đó là mã thoát của cmdlet cuối.

### 13.1. Cmdlet trả `$false` chưa chắc đã thất bại

```powershell
$exists = Test-Path -LiteralPath '.\does-not-exist-98765.txt'
"Giá trị trả về: $exists"
```

`Test-Path` có thể chạy hoàn toàn thành công về mặt kỹ thuật nhưng trả giá trị Boolean `$false` vì đường dẫn không tồn tại. Đó **không** phải cùng một thứ với `$?` bằng `$false` do lệnh lỗi.

PowerShell 7 có toán tử `&&` và `||` cho *pipeline chain*:

```powershell
# PowerShell 7+: đây là phép kiểm tra trạng thái pipeline, KHÔNG kiểm tra giá trị Boolean.
Test-Path -LiteralPath '.\does-not-exist-98765.txt' && 'Vế phải vẫn có thể chạy'
```

Nếu muốn kiểm tra **đường dẫn tồn tại**, dùng `if (Test-Path ...)`:

```powershell
if (Test-Path -LiteralPath '.\config.json' -PathType Leaf) {
    'Có config.json'
} else {
    'Không có config.json'
}
```

**Windows PowerShell 5.1 không hỗ trợ** hai toán tử pipeline-chain `&&` và `||`. Trên phiên bản đó, dùng `if`, `try/catch` và kiểm tra trạng thái riêng.

### 13.2. PowerShell 5.1 và PowerShell 7 khác nhau về `$?` trong ngoặc

Theo Microsoft Learn, **trước PowerShell 7**, việc bọc câu lệnh trong biểu thức ngoặc `(...)`, subexpression `$(...)` hoặc array expression `@(...)` có thể **đặt lại `$?` thành True**, dù lệnh bên trong có lỗi. Từ PowerShell 7, biến này phản ánh đúng hơn trạng thái lệnh trong những biểu thức đó.

Ngoài ra, dấu ngoặc `( ... )` của **PowerShell** là cú pháp biểu thức, **không tương đương** subshell POSIX `( list )`. Không dùng một quy tắc Bash cho PowerShell mà chưa đối chiếu phiên bản và mục đích cú pháp.

### 13.3. Lỗi cmdlet và `try/catch`

PowerShell có lỗi **non-terminating** và **terminating**; không phải mọi lỗi cmdlet đều vào `catch` theo mặc định. Với cmdlet hỗ trợ, dùng `-ErrorAction Stop` để chuyển nhiều lỗi non-terminating thành terminating:

```powershell
try {
    $text = Get-Content -LiteralPath '.\config.txt' -ErrorAction Stop
    "Đọc được $($text.Count) dòng"
}
catch {
    Write-Error "Không đọc được config.txt: $($_.Exception.Message)"
}
```

Với **native executable**, mã khác 0 không tự trở thành exception cho `try/catch` theo mọi cấu hình. PowerShell 7.4+ có biến `$PSNativeCommandUseErrorActionPreference` cho phép thay đổi cách áp dụng chính sách lỗi native; khi cần tính di động, hãy lưu và kiểm tra `$LASTEXITCODE` trực tiếp.

### 13.4. Pipeline PowerShell không hoàn toàn giống pipeline Unix

Giữa các cmdlet, PowerShell truyền **đối tượng**, không đơn thuần là byte stdout. Các cmdlet có thể báo lỗi non-terminating, còn chương trình native ghi stdout/stderr và trả mã thoát riêng. Vì thế, đừng giả định công thức `PIPESTATUS` của Bash hoặc cách tính `pipefail` áp dụng nguyên xi cho pipeline PowerShell.

Nếu từng bước rất quan trọng, có thể chủ động chia ra:

```powershell
try {
    $files = Get-ChildItem -LiteralPath '.\logs' -File -ErrorAction Stop
    $names = $files | ForEach-Object { $_.Name }
    $names | Set-Content -LiteralPath '.\names.txt' -ErrorAction Stop
}
catch {
    throw "Xử lý danh sách thất bại: $($_.Exception.Message)"
}
```

Mẫu này có thao tác ghi tệp và chỉ bảo đảm **bắt lỗi**, không bảo đảm rollback nếu tệp đầu ra đã bị ghi/cắt; cần dùng tệp tạm nếu tính toàn vẹn dữ liệu quan trọng.

## 14. CMD trên Windows: `ERRORLEVEL` và khối ngoặc

Trong `cmd.exe`, trạng thái chương trình được quan sát qua cơ chế **ERRORLEVEL**, không qua biến shell `$?` của Unix/Bash.

```bat
@echo off
where.exe notepad.exe >nul 2>&1
if errorlevel 1 (
    echo Khong tim thay Notepad hoac where.exe loi 1>&2
    exit /b 1
)
echo Da tim thay
```

`where.exe` dùng để tìm tệp/chương trình theo PATH; đoạn trên chỉ là ví dụ Windows. Sau lời gọi, `if errorlevel 1` kiểm tra mức lỗi **lớn hơn hoặc bằng 1**, **không phải** chỉ bằng 1.

| CMD | Ý nghĩa |
|---|---|
| `if errorlevel 1 ...` | Đúng nếu mức lỗi hiện hành **≥ 1** |
| `if errorlevel 2 ...` | Đúng nếu mức lỗi hiện hành **≥ 2** |
| `%ERRORLEVEL%` | Mở rộng thành văn bản trạng thái hiện hành khi command extensions hoạt động và không bị biến môi trường tên `ERRORLEVEL` che khuất |
| `exit /b N` | Thoát batch script hiện tại với mã N |
| `call child.cmd` | Chạy batch con rồi trở về batch cha sau khi child kết thúc |

### 14.1. Vì sao `%ERRORLEVEL%` trong ngoặc có thể “cũ”?

CMD có quy tắc **mở rộng `%NAME%` khi phân tích cả khối lệnh** được bao trong ngoặc, có thể trước khi từng lệnh bên trong thực thi:

```bat
@echo off
set "COUNT=0"
(
    set "COUNT=1"
    echo COUNT co the van la %COUNT%
)
```

Đầu ra có thể là `0`, không phải 1. Tương tự, `%ERRORLEVEL%` đọc bên trong một khối `(...)` sau khi gọi lệnh có thể không phản ánh trạng thái vừa thay đổi như mong đợi.

Nếu cần biến được mở rộng tại lúc thực thi trong CMD, có thể dùng **delayed expansion** (ví dụ `setlocal EnableDelayedExpansion` rồi tham chiếu `!COUNT!`), nhưng ký tự `!` trong dữ liệu literal cũng cần được xử lý. Với kiểm tra lỗi đơn giản, đặt `if errorlevel` ngay sau lời gọi thích hợp thường dễ hiểu hơn.

### 14.2. Trạng thái của một khối lệnh CMD cũng có thể bị che

```bat
@echo off
where.exe missing_program_98765 >nul 2>&1
echo Da thu tim chuong trinh
```

Không nên dùng **thành công của câu lệnh thông báo** để khẳng định `where.exe` đã tìm thấy chương trình. Cần bắt trạng thái của chính `where.exe` ngay tại nơi phù hợp, hoặc đặt câu lệnh vào nhánh điều kiện.

Ngoài ra, khi CMD gọi một batch khác, dùng `call child.cmd` nếu muốn chạy tiếp trong batch cha. Không mặc định một lệnh nội bộ CMD cập nhật ERRORLEVEL theo cùng cách một `.exe` cập nhật.

### 14.3. CMD pipeline không có mảng `PIPESTATUS` của Bash

CMD dùng `|` để nối luồng giữa các lệnh và có thể tạo các phiên interpreter con cho các phần tử. Không dùng `PIPESTATUS` hay `set -o pipefail` trong CMD. Nếu cần biết chính xác bước nào thất bại, tách các lệnh, kiểm tra ERRORLEVEL và lưu dữ liệu trung gian ở vị trí kiểm soát được.

## 15. Cách thiết kế một bước tự động hóa dễ kiểm tra

Một bước xử lý an toàn thường có bốn phần rõ ràng: **chạy lệnh**, **lưu trạng thái**, **kiểm tra dữ liệu**, và **quyết định bước tiếp theo**.

### 15.1. POSIX sh: mã thoát của bộ lọc có nhiều ý nghĩa

Giả sử `grep` tìm mẫu `READY` trong `status.txt`. Viết:

```sh
grep -q 'READY' './status.txt'
rc=$?

case "$rc" in
    0)
        printf 'Đã sẵn sàng\n'
        ;;
    1)
        printf 'Chưa có READY, đây có thể là trạng thái bình thường\n'
        ;;
    *)
        printf 'grep không kiểm tra được tệp, mã %s\n' "$rc" >&2
        exit "$rc"
        ;;
esac
```

Ví dụ này không đánh đồng “không có READY” với “không đọc được tệp”. Một câu lệnh `grep ... || echo fail` đơn giản hơn, nhưng sẽ không phân biệt được hai trường hợp đó.

### 15.2. Bash: bước tạo tệp phải vừa báo thành công vừa tạo kết quả hợp lệ

Mẫu Bash sử dụng công cụ GNU `mktemp`, `sed`, `mv`:

```bash
#!/usr/bin/env bash
set -euo pipefail

target='./config.txt'
dir=$(dirname -- "$target")
temp=$(mktemp "$dir/.build.XXXXXXXX")
trap 'rm -f -- "$temp"' EXIT

if sed 's/old/new/g' "$target" > "$temp" && test -s "$temp"; then
    mv -f -- "$temp" "$target"
    trap - EXIT
else
    printf 'Công cụ lỗi hoặc kết quả trống\n' >&2
    exit 1
fi
```

**Điều kiện `test -s` chỉ phù hợp nếu kết quả không được rỗng.** Nếu đầu ra rỗng vẫn hợp lệ, phải thay bằng tiêu chí khác (ví dụ kiểm tra cú pháp hoặc số bản ghi). Tệp tạm nên cùng thư mục với đích để hỗ trợ thay thế bằng rename trên cùng filesystem; thay thế không mặc nhiên giữ metadata, hard link, symlink, ACL hoặc bảo đảm dữ liệu đã được đồng bộ bền vững. Nếu nhiều tiến trình có thể sửa cùng tệp, cần thêm locking/version check.

### 15.3. PowerShell: phân biệt lỗi cmdlet với mã native

```powershell
try {
    $files = Get-ChildItem -LiteralPath '.\logs' -File -ErrorAction Stop
    $files | Select-Object -ExpandProperty Name |
        Set-Content -LiteralPath '.\log-names.txt' -ErrorAction Stop
}
catch {
    throw "Không thể tạo log-names.txt: $($_.Exception.Message)"
}
```

Ở đây, `-ErrorAction Stop` giúp bắt lỗi cmdlet. Nhưng nếu ứng dụng native làm một bước khác, hãy kiểm tra `$LASTEXITCODE` ngay sau lời gọi; và đừng coi việc `Set-Content` thất bại là bằng chứng rằng tệp đích chưa từng bị tạo hoặc ghi một phần.

## 16. Bảng tra cứu: “mã cuối” thực sự thuộc về đâu?

| Tình huống | Trạng thái được dùng/quan sát | Cảnh báo |
|---|---|---|
| `false; true` (POSIX/Bash) | 0 của `true` cuối | Lỗi trước có thể bị che |
| `true && false` | 1 của `false` | Có điều kiện thực thi vế sau |
| Danh sách OR: `false` rồi `true` dự phòng | 0 của `true` | Khôi phục trạng thái 0 không bảo đảm nguyên nhân đã được sửa |
| Pipeline: `false` nối với `true` (mặc định) | 0 của phần tử cuối | Không kiểm tra tất cả phần tử |
| Pipeline: `false` nối với `true` (Bash pipefail) | 1 của phần tử thất bại xa bên phải | Có thể gặp SIGPIPE do tiêu thụ kết thúc sớm |
| Bash `PIPESTATUS` | Mảng từng trạng thái | Cần sao chép ngay |
| `{ false; true; }` | 0 của lệnh cuối trong nhóm | Nhóm không tự gom lỗi |
| `( false; true )` | 0 của danh sách trong subshell | Không truyền thay đổi biến về cha |
| `result=$(false)` | Thường 1 nếu chỉ là phép gán | Lệnh ngoài có thể che mã của command substitution |
| `( exit 7 ) &` | Ban đầu thường 0; `wait` trả 7 | Phải chờ PID đúng |
| PowerShell `$?` | Boolean trạng thái thao tác gần nhất | Không phải giá trị Boolean do cmdlet xuất ra |
| PowerShell `$LASTEXITCODE` | Mã native gần nhất | Cmdlet không nhất thiết cập nhật |
| CMD `if errorlevel 1` | Kiểm tra mã `>=1` | Không phải bằng chính xác 1 |

### Những lỗi chẩn đoán thường gặp

| Triệu chứng | Nguyên nhân | Sửa thế nào? |
|---|---|---|
| Báo thành công dù tool từng lỗi | `$?` được đọc sau một lệnh `printf`/`echo` | Lưu ngay `rc=$?` |
| Lỗi ở đầu pipeline biến mất | Pipeline mặc định lấy mã cuối | Dùng Bash pipefail/PIPESTATUS hoặc tách bước |
| Nhóm chứa `false` nhưng báo 0 | Lệnh cuối trong nhóm thành công | Thiết kế trạng thái nhóm rõ qua `return`/`exit`/điều kiện |
| Dùng `! grep` không biết lỗi hay không khớp | Phủ định chỉ cho biết 0/khác 0 | Đọc mã gốc của grep |
| `set -e` không dừng hàm | Hàm nằm trong điều kiện/chuỗi logic có ngoại lệ errexit | Kiểm tra mã từng bước |
| Script nền mới chạy đã báo 0 | Mã bất đồng bộ không phải mã hoàn tất | Dùng `wait "$pid"` |
| PowerShell `$LASTEXITCODE` trông “cũ” | Đang gọi cmdlet chứ không phải native | Dùng `$?` hoặc try/catch cho cmdlet |
| PowerShell `Test-Path` ra `$false` nhưng chain `&&` vẫn chạy | Boolean dữ liệu khác trạng thái thành công | Dùng `if (Test-Path ...)` |
| CMD so sánh `if errorlevel 1` sai ý định | Đây là kiểm tra lớn hơn hoặc bằng | Chọn đúng điều kiện hoặc so sánh số theo ngữ cảnh |
| Mã báo 0 nhưng tệp rỗng | Lệnh có thể đọc/ghi tệp sai, pipeline hoặc nhóm che lỗi | Kiểm tra thêm nội dung đầu ra, tệp tạm và backup |

## 17. Thực hành có đáp án

### Bài A — Lệnh cuối của danh sách nào?

Chạy trong POSIX sh/Bash:

```sh
( false; true )
code_a=$?

{ true; false; }
code_b=$?

printf 'A=%s B=%s\n' "$code_a" "$code_b"
```

**Đáp án:** `A=0 B=1`. Subshell A kết thúc bằng `true`, còn nhóm B kết thúc bằng `false`. Dấu ngoặc không tự tổng hợp tất cả mã lỗi.

### Bài B — Đọc `$?` sau bao nhiêu lệnh?

```sh
false
printf 'Đã thử bước A\n'
code=$?
printf 'code=%s\n' "$code"
```

**Câu hỏi:** `code` thường bằng mấy? **Đáp án:** bằng **0**, vì ta đã lưu mã của `printf`, không phải `false`. Sửa bằng cách chuyển `code=$?` lên ngay sau `false`.

### Bài C — Pipeline mặc định và pipefail

```sh
false | true | true
printf 'Trạng thái mặc định: %s\n' "$?"
```

**Đáp án:** thường là **0**. Đổi sang Bash và bật:

```bash
(
    set -o pipefail
    false | true | true
    printf 'Trạng thái có pipefail: %s\n' "$?"
)
```

**Đáp án:** **1**, do phần tử đầu thất bại. Trong POSIX sh thuần không mặc định có `pipefail`.

### Bài D — Kiểm tra `PIPESTATUS` trước khi bị ghi đè

Trong Bash:

```bash
false | true | false
codes=( "${PIPESTATUS[@]}" )
printf '<%s>\n' "${codes[@]}"
```

**Đáp án:** In ba dòng `<1>`, `<0>`, `<1>`. Nếu chạy `printf` để log **trước khi** sao chép `PIPESTATUS`, mảng có thể đã bị thay bằng trạng thái của `printf`.

### Bài E — Trạng thái command substitution

Chạy trong POSIX sh/Bash:

```sh
value=$(false)
code_a=$?

printf '<%s>\n' "$(false)"
code_b=$?

printf 'A=%s B=%s\n' "$code_a" "$code_b"
```

**Đáp án:** `A=1 B=0` trong môi trường thông thường. Phép gán A chỉ chứa command substitution nên nhận mã từ `false`. Dòng B là lệnh `printf` có command substitution làm **đối số**, và trạng thái của dòng B là mã của `printf`.

### Bài F — Công việc nền đã thành công chưa?

```sh
( exit 4 ) &
pid=$!
wait "$pid"
code=$?
printf 'Công việc nền trả %s\n' "$code"
```

**Đáp án:** mã thông thường là **4**. Nếu đọc `$?` ngay sau `&` mà không dùng `wait`, ta chỉ có trạng thái danh sách bất đồng bộ, **không phải** kết quả khi công việc kết thúc.

### Bài G — PowerShell: mã số hay Boolean?

Chạy trong PowerShell trên Windows:

```powershell
& cmd.exe /d /c 'exit /b 5'
$status = $?
$code = $LASTEXITCODE

"status=$status; code=$code"
```

**Đáp án:** `status=False`, `code=5` trong điều kiện thông thường. `$?` của PowerShell là **Boolean**, trong khi `$LASTEXITCODE` là mã thoát **số** của native program. Dùng hai lệnh gán liền nhau như trên, với phép gán `$status` đứng trước.

### Bài H — CMD: điều kiện so sánh mức lỗi

Chạy trong Command Prompt:

```bat
cmd.exe /d /c exit /b 3
if errorlevel 2 echo Muc loi it nhat la 2
if errorlevel 4 echo Muc loi it nhat la 4
```

**Đáp án:** Trong CMD, lệnh `if errorlevel N` là phép so sánh **lớn hơn hoặc bằng N**. Nếu trạng thái vẫn là 3 ở hai phép kiểm tra, dòng thứ nhất đúng và dòng thứ hai sai. Đây không phải cú pháp POSIX sh/Bash hoặc PowerShell.

### Bài I — Một lỗi lặng lẽ trong nhóm và cách sửa

Bạn có đoạn POSIX sh:

```sh
{ command_a; command_b; printf 'Xong\n'; } && printf 'Thành công\n'
```

**Vấn đề:** Nếu `command_a` thất bại, `command_b` và `printf` vẫn có thể được chạy, cuối cùng nhóm có mã 0. Để chỉ tiếp tục khi mọi bước phụ thuộc thành công, một cách là:

```sh
if command_a && command_b; then
    printf 'Thành công\n'
else
    printf 'Không hoàn thành quy trình\n' >&2
    exit 1
fi
```

Các tên `command_a`, `command_b` là tên minh họa. Trong script quan trọng, cần giữ mã lỗi gốc nếu phải chẩn đoán chính xác hoặc trả lại cho hệ thống gọi.

## 18. Checklist và ghi nhớ

Khi nhìn một lệnh, pipeline hoặc nhóm, hãy xác định:

1. **Lệnh nào thực sự được thực thi cuối cùng?** Có `;`, `&&`, `||` hoặc một nhánh `if` bỏ qua lệnh không?
2. **Đang quan sát mã của phần tử nào?** Pipeline có mặc định lấy mã cuối hay đang bật `pipefail`?
3. **Mã đã được lưu ngay chưa?** Một lệnh log hoặc kiểm tra mới có thể thay `$?` hoặc `PIPESTATUS`.
4. **Có subshell, command substitution, function hay tiến trình nền không?** Phạm vi thực thi và quy tắc trả trạng thái có thể khác một lệnh đơn.
5. **Mã khác 0 thuộc loại nào?** Một kết quả “không tìm thấy” có thể hợp lệ nhưng lỗi quyền đọc có thể không.
6. **Trạng thái thành công có đủ không?** Cần kiểm tra thêm tệp đầu ra, encoding, định dạng, số bản ghi hoặc tính toàn vẹn.
7. **Bạn đang ở shell nào?** `$?` của POSIX sh là mã số; PowerShell là Boolean; CMD dùng ERRORLEVEL. Không dùng chung một ví dụ cho mọi shell.

**Kết luận:** Trạng thái thoát trong shell là **thông tin điều khiển luồng**, không phải bản ghi tổng hợp toàn bộ lỗi trong quá khứ. Một pipeline hoặc nhóm có thể báo thành công dù một phần tử trước đó đã thất bại. Hãy chủ động xác định **phần tử nào quyết định mã tổng**, lưu mã đúng thời điểm, phân loại kết quả theo ứng dụng và kiểm tra hậu điều kiện trước khi xác nhận một quy trình hoàn thành.

### Tài liệu kỹ thuật tham khảo

- [GNU Bash Manual — Pipelines](https://www.gnu.org/software/bash/manual/html_node/Pipelines.html).
- [GNU Bash Manual — Lists of Commands](https://www.gnu.org/software/bash/manual/html_node/Lists.html).
- [GNU Bash Manual — Compound Commands](https://www.gnu.org/software/bash/manual/html_node/Compound-Commands.html).
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html).
- [GNU Bash Manual — The Set Builtin](https://www.gnu.org/software/bash/manual/html_node/The-Set-Builtin.html).
- [POSIX Shell Command Language — Pipelines, Lists and Exit Status](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- [Microsoft Learn — PowerShell Automatic Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables).
- [Microsoft Learn — PowerShell Pipeline Chain Operators](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_pipeline_chain_operators).
- [Microsoft Learn — CMD IF command and ERRORLEVEL](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/if).
