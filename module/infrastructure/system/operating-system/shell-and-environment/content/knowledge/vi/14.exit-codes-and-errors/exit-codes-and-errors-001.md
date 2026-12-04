# Quy ước thành công, thất bại và mã thoát

> **Chương:** Mã thoát và lỗi
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi chạy một lệnh trong terminal, ta thường quan sát **những gì nó in ra**. Nhưng đối với shell script, CI/CD và chương trình gọi tiến trình khác, một câu hỏi còn quan trọng hơn là: **Lệnh vừa chạy có thành công hay không?** Trên hệ Unix/POSIX, chương trình và shell trao đổi kết quả thông qua **trạng thái kết thúc** (*exit status*, thường gọi là *exit code*). Theo quy ước phổ biến, **`0` biểu thị thành công; giá trị khác `0` biểu thị một tình huống không thành công hoặc trạng thái cần xử lý**.

Một lệnh có thể không in gì mà vẫn thành công. Nó cũng có thể in dữ liệu hợp lệ rồi kết thúc với mã lỗi. Đặc biệt, những công cụ như `grep` dùng mã `1` để nói rằng **không tìm thấy dòng khớp**, điều này có thể là kết quả nghiệp vụ bình thường chứ không phải sự cố hệ thống. Do vậy, viết script đáng tin cậy không chỉ là kiểm tra `$? -ne 0`, mà còn là **hiểu hợp đồng mã thoát của lệnh và bảo toàn trạng thái quan trọng qua các bước xử lý**.

Bài học giải thích quy ước cốt lõi trong POSIX `sh` và Bash, các khác biệt về pipeline, tín hiệu, `set -e`, rồi so sánh với PowerShell và CMD trên Windows.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **mã thoát** là kết quả điều khiển, khác với văn bản stdout và thông báo stderr.
2. Hiểu quy ước `0 = thành công`, `khác 0 = thất bại/trạng thái đặc biệt` và biết vì sao ý nghĩa mã cụ thể tùy chương trình.
3. Lấy và lưu `$?` trong POSIX `sh`/Bash **ngay sau lệnh cần kiểm tra**.
4. Dùng `if`, `&&`, `||`, `exit`, `return` để chuyển trạng thái thành nhánh xử lý rõ ràng.
5. Phân biệt **không tìm thấy dữ liệu** với **lỗi thực thi** khi dùng `grep`, `test` hoặc công cụ tương tự.
6. Hiểu cách pipeline chọn mã thoát, hạn chế của `set -e`, và khác biệt giữa `pipefail` với quy tắc POSIX phổ biến.
7. Nhận diện mã thoát do tín hiệu, lỗi không tìm được lệnh, lỗi quyền thực thi và vấn đề giới hạn số nguyên.
8. Theo dõi trạng thái tiến trình chạy nền bằng `wait`.
9. Dùng `$LASTEXITCODE`/`$?` trong PowerShell, `ERRORLEVEL` trong CMD mà không áp dụng máy móc quy tắc từ Bash.
10. Thiết kế script và bài kiểm tra tự động sao cho mã thoát nhất quán, stderr hữu ích, không che lỗi.

## 2. Ba kênh quan sát kết quả của một lệnh

Một tiến trình thường có ba descriptor chuẩn: `0` (**stdin**), `1` (**stdout**) và `2` (**stderr**). Ngoài dữ liệu được đọc/ghi qua các descriptor đó, tiến trình còn kết thúc với một **trạng thái**.

```mermaid
flowchart LR
    A["Shell gọi chương trình"] --> B["Tiến trình đang chạy"]
    I["stdin — FD 0"] --> B
    B --> O["stdout — FD 1: dữ liệu"]
    B --> E["stderr — FD 2: chẩn đoán"]
    B --> C["Exit status: mã trạng thái"]
    C --> D["Shell / CI / tiến trình cha quyết định bước tiếp"]
```

Ba thông tin này có ý nghĩa khác nhau:

| Kênh | Mục đích | Ví dụ |
| --- | --- | --- |
| **stdout** | Dữ liệu đầu ra bình thường để người dùng hoặc chương trình khác đọc. | Danh sách tệp, JSON, CSV, kết quả phép tính. |
| **stderr** | Thông báo lỗi, cảnh báo, chẩn đoán; một số công cụ còn dùng để in tiến độ. | `permission denied`, cấu hình thiếu, lời cảnh báo. |
| **exit status** | Trạng thái điều khiển để bên gọi đánh giá kết quả. | `0`, `1`, `2`, `7`... tùy hợp đồng chương trình. |

**Không suy mã thoát từ nội dung hiển thị.** Lệnh có thể ghi cảnh báo lên stderr nhưng trả `0` nếu vẫn hoàn thành được tác vụ; ngược lại, một chương trình có thể trả mã khác `0` mà không in thông điệp nào.

Ví dụ an toàn, chỉ tạo tiến trình con:

```sh
sh -c 'printf "DATA\n"; printf "WARNING\n" >&2; exit 7'
status=$?
printf 'Exit status: %s\n' "$status"
```

Chương trình con in `DATA` lên stdout, `WARNING` lên stderr rồi trả mã `7`. Lệnh `printf` sau đó cho thấy trạng thái được lưu là `7`.

## 3. Quy ước nền tảng: `0` và khác `0`

Trong shell và các tiện ích Unix/POSIX, quy ước chính là:

- **`0`**: lệnh thành công theo định nghĩa của chính lệnh đó.
- **Khác `0`**: có lỗi hoặc một kết quả **không thỏa điều kiện mà lệnh đang kiểm tra**.

Điểm thứ hai cần được hiểu tinh tế. Mã `1` không phải lúc nào cũng là “hỏng chương trình”; nó có thể biểu thị **điều kiện sai**, **không có kết quả**, **khác biệt giữa hai tệp** hoặc một trạng thái nghiệp vụ khác.

```sh
sh -c 'exit 0'
printf 'Code A: %s\n' "$?"

sh -c 'exit 5'
printf 'Code B: %s\n' "$?"
```

Kết quả:

```text
Code A: 0
Code B: 5
```

Lời gọi `sh -c` đảm bảo `exit` chạy trong **shell con**, không làm đóng phiên terminal tương tác của bạn.

### Thành công có nghĩa gì?

Một lệnh kiểm tra `grep` thành công khi tìm thấy mẫu; `cmp` thành công khi hai dữ liệu bằng nhau; `test` thành công khi điều kiện đúng; một chương trình tải tệp thành công khi hoàn thành theo quy tắc của nó. Vì thế, **thành công là “đúng theo hợp đồng của lệnh”**, không nhất thiết là “đã có tác dụng phụ” hoặc “đã tạo ra output”.

## 4. `$?`: đọc trạng thái lệnh vừa chạy trong POSIX sh/Bash

Trong POSIX shell và Bash, tham số đặc biệt **`$?`** chứa mã thoát của **pipeline hoặc lệnh gần nhất đã hoàn tất theo quy tắc shell**.

```sh
sh -c 'exit 9'
result=$?

printf 'Saved status: %s\n' "$result"
```

Kết quả là `Saved status: 9`.

### Vì sao phải lưu ngay?

Mỗi lệnh thực thi tiếp theo có thể **thay đổi `$?`**:

```sh
sh -c 'exit 9'

printf 'This printf succeeds\n'
printf 'Current status: %s\n' "$?"
```

Dòng `Current status` thường in `0`, vì lệnh gần nhất trước nó là `printf` thành công. Mã `9` của `sh -c` đã bị ghi đè trong `$?`.

Thói quen đúng:

```sh
some_command
code=$?

# Từ đây có thể log hoặc làm việc khác mà không đánh mất mã cần xử lý.
printf 'some_command returned %s\n' "$code"
```

`some_command` chỉ là tên minh họa. Để thử độc lập, thay bằng `sh -c 'exit 9'`.

### `$?` không phải biến môi trường cố định

`$?` là **tham số đặc biệt do shell quản lý**, không phải biến tên–giá trị thông thường để chương trình con tự sửa trong shell cha. Mỗi tiến trình có trạng thái kết thúc riêng; shell cha hoặc ứng dụng gọi tiến trình nhận và diễn giải trạng thái đó.

## 5. Số mã thoát có giới hạn: đừng coi nó là số nguyên tùy ý

Các shell Unix/POSIX thông thường trao đổi mã thoát với phạm vi hiệu dụng **từ `0` đến `255`**. Theo POSIX, nếu một ứng dụng dùng `exit n`, chỉ nên lựa chọn các giá trị được quy định phù hợp; các giá trị vượt phạm vi chuẩn có thể cho hành vi khác nhau theo shell.

Ví dụ, Bash thường áp dụng quy tắc lấy phần thấp của giá trị khi truyền mã thoát, nên `exit 256` có thể được quan sát thành `0`. **Không dựa vào điều này**: một mã lỗi bị biến thành `0` có thể làm CI tưởng tác vụ thành công.

```sh
# Kiểm tra mã thoát trong phạm vi nhỏ, không dùng giá trị quá lớn.
sh -c 'exit 42'
code=$?
printf 'Code=%s\n' "$code"
```

**Thực hành tốt:** Với script tự thiết kế, chọn một tập mã nhỏ, có ý nghĩa rõ ràng và được tài liệu hóa; ví dụ `0` cho hoàn thành, `2` cho đầu vào không hợp lệ, `3` cho lỗi truy cập dữ liệu. Đây là **hợp đồng của ứng dụng**, không phải bảng mã bắt buộc cho mọi chương trình.

## 6. `exit`: kết thúc shell hoặc script với mã rõ ràng

Lệnh `exit N` yêu cầu shell hiện tại kết thúc với mã `N`:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s INPUT\n' "$0" >&2
    exit 2
fi

printf 'Received: %s\n' "$1"
exit 0
```

Cấu trúc:

- Khi thiếu hoặc thừa đối số, script thông báo trên **stderr** rồi `exit 2`.
- Khi đầu vào hợp lệ theo điều kiện ví dụ, script in dữ liệu lên stdout rồi `exit 0`.
- Nếu một shell cha gọi script bằng `sh script.sh`, nó có thể đọc `$?` sau khi script kết thúc.

### Không chạy `exit` trực tiếp trong phiên tương tác để thử

Nếu gõ `exit 2` ngay trong shell tương tác chính, bạn có thể kết thúc phiên terminal đó. Khi thực hành, hãy gọi qua `sh -c 'exit 2'` hoặc chạy một script con.

### `exit` không đối số

Lệnh `exit` không chỉ định số có thể dùng trạng thái lệnh vừa chạy theo quy tắc shell, nhưng trạng thái đó rất dễ bị thay đổi bởi thao tác chẩn đoán. Nếu mục tiêu là truyền lại lỗi đã bắt được, hãy lưu và truyền **mã tường minh**:

```sh
sh -c 'exit 7'
code=$?

printf 'Child returned %s\n' "$code" >&2
# Trong một script thật, nếu cần giữ mã của con:
exit "$code"
```

Đoạn ví dụ trên chứa `exit "$code"` và nên chạy **trong script con**, không dán nguyên vào terminal tương tác.

## 7. `return` trong function khác `exit` của script

Trong POSIX `sh` và Bash, function có thể dùng **`return N`** để kết thúc **function** và báo trạng thái cho bên gọi mà không kết thúc toàn bộ shell.

```sh
check_number() {
    case "$1" in
        ''|*[!0123456789]*)
            printf 'Expected digits only\n' >&2
            return 2
            ;;
        *)
            return 0
            ;;
    esac
}

if check_number '123'; then
    printf 'Valid number\n'
else
    printf 'Invalid input\n'
fi
```

- `return 0`: điều kiện thành công.
- `return 2`: function báo vấn đề về dữ liệu.
- `exit 2` bên trong function sẽ kết thúc shell/script đang chạy, thay vì chỉ trả quyền điều khiển cho caller.

Một function không dùng `return` tường minh thường có trạng thái theo lệnh cuối nó thực thi. Vì vậy:

```sh
do_work() {
    sh -c 'exit 7'
    printf 'Done\n'
}
```

nếu dòng `printf` thành công thì function có thể trả `0` dù bước trước đã trả `7`. Muốn bảo đảm lỗi được truyền lên, phải kiểm tra hoặc trả mã một cách chủ động.

### Đừng tùy tiện dùng `return` ở cấp script

`return` không phải lệnh thay thế trực tiếp cho `exit` ở mọi ngữ cảnh. Trong POSIX shell, nó được dùng cho function và các trường hợp shell đang xử lý script được dot-source; ở cấp script bình thường, `return` có thể gây lỗi. Dùng `exit` khi muốn kết thúc script tiến trình con.

## 8. `if` và `test`: thành công của lệnh là điều kiện

Trong shell, `if` không bắt buộc nhận một biểu thức Boolean kiểu ngôn ngữ lập trình khác. Nó thực thi **một lệnh hoặc danh sách lệnh** và xem trạng thái kết thúc:

- **`0`**: điều kiện đúng, chạy nhánh `then`.
- **Khác `0`**: điều kiện không đúng, xét `elif` hoặc `else`.

```sh
if sh -c 'exit 0'; then
    printf 'Then branch\n'
else
    printf 'Else branch\n'
fi
```

Kết quả là `Then branch`.

Builtin `test` và dạng `[ ... ]` cung cấp lệnh kiểm tra có mã thoát theo quy ước đó:

```sh
count=5
limit=10

if [ "$count" -lt "$limit" ]; then
    printf 'Under limit\n'
fi
```

`[` là tên lệnh; phải có khoảng trắng sau `[` và trước `]`, đồng thời quote các biến dữ liệu khi thích hợp.

### Khác biệt với số Boolean trong biểu thức số học

Trong biểu thức số học kiểu C, **`0` thường biểu thị false**, số khác `0` biểu thị true. Nhưng ở **trạng thái kết thúc của shell**, `0` lại có nghĩa **thành công**. Ví dụ:

```sh
count=5

# Giá trị số của biểu thức là 1 nếu count > 0.
numeric_truth=$((count > 0))
printf 'Numeric truth=%s\n' "$numeric_truth"

# Status của [ ... ] là 0 khi điều kiện đúng.
if [ "$count" -gt 0 ]; then
    printf 'Condition command succeeded\n'
fi
```

Hai quy ước này thuộc **hai tầng khác nhau**; không đảo ngược chúng khi chuyển đổi giữa biểu thức số học và lệnh điều kiện.

## 9. `&&` và `||`: điều khiển theo mã thoát

POSIX shell có hai toán tử kết nối danh sách lệnh theo trạng thái:

- `A && B`: chỉ chạy `B` khi `A` trả **`0`**.
- `A || B`: chỉ chạy `B` khi `A` trả **khác `0`**.

Ví dụ:

```sh
sh -c 'exit 0' && printf 'First succeeded\n'
sh -c 'exit 7' || printf 'First failed\n'
```

Kết quả:

```text
First succeeded
First failed
```

### Cạm bẫy: `A && B || C` không luôn thay cho if–else

```sh
sh -c 'exit 0' &&
    sh -c 'exit 4' ||
    printf 'Fallback executed\n'
```

Dù lệnh `A` thành công, lệnh `B` thất bại nên `C` vẫn được chạy. Vì vậy cú pháp `A && B || C` **không tương đương tuyệt đối** với:

```sh
if A; then
    B
else
    C
fi
```

Ở dạng `if`, nhánh `else` chỉ liên quan kết quả của **điều kiện `A`**, không phải lỗi của **thân nhánh `B`**. Đối với xử lý lỗi có nhiều bước, `if ...; then ...; else ...; fi` thường rõ ràng hơn.

### Mã thoát của cả chuỗi lệnh

Trạng thái cuối cùng của `A && B` hoặc `A || B` phụ thuộc lệnh cuối thực sự được thực thi. Không xem kết quả của toàn chuỗi là một bản ghi tự động chứa mọi lỗi đã xảy ra.

## 10. `!` đảo điều kiện nhưng làm mất mã lỗi gốc

Toán tử `!` trước một pipeline/lệnh trong POSIX shell đảo **trạng thái logic**:

```sh
if ! sh -c 'exit 7'; then
    printf 'Child did not succeed\n'
fi
```

Điều này tiện khi chỉ quan tâm “có thành công hay không”. Tuy nhiên:

```sh
if ! sh -c 'exit 7'; then
    printf 'Status inside branch: %s\n' "$?"
fi
```

Giá trị `$?` bên trong nhánh phản ánh **phép phủ định** đã thành công (thường `0`), **không còn là `7`** của lệnh gốc.

Nếu muốn biết mã gốc:

```sh
sh -c 'exit 7'
code=$?

if [ "$code" -ne 0 ]; then
    printf 'Original code=%s\n' "$code"
fi
```

**Quy tắc:** Dùng `!` để hỏi “có thất bại không?”; muốn phân loại lỗi cụ thể, hãy lưu status trước khi một lệnh khác hoặc phép phủ định làm thay đổi cách quan sát.

## 11. Mã `1` của grep không nhất thiết là lỗi hệ thống

`grep` là ví dụ điển hình cho việc mã thoát thể hiện **kết quả tìm kiếm**:

| Trạng thái grep | Ý nghĩa thường gặp |
| --- | --- |
| `0` | Có ít nhất một dòng khớp. |
| `1` | Không có dòng khớp. |
| Lớn hơn `1` | Có lỗi (ví dụ I/O, cú pháp); phổ biến là `2`. |

Ví dụ có thể chạy ngay, không cần tạo tệp:

```sh
printf 'alpha\nbeta\n' | grep -F 'alpha'
code=$?
printf 'Match code=%s\n' "$code"

printf 'alpha\nbeta\n' | grep -F 'gamma'
code=$?
printf 'No match code=%s\n' "$code"
```

Kết quả thường gồm:

```text
alpha
Match code=0
No match code=1
```

**Lưu ý:** Đây là pipeline; khi `grep` đứng ở vị trí cuối, `$?` phản ánh status của `grep` theo quy tắc pipeline thông thường. Nếu lệnh phía trước gặp lỗi nhưng `grep` trả `0`, lỗi phía trước có thể bị che. Phần pipeline bên dưới sẽ phân tích kỹ hơn.

### Phân biệt không khớp với lỗi đọc tệp

```sh
file='./sample.txt'
needle='WARN'

grep -F -e "$needle" "$file"
code=$?

case "$code" in
    0)
        printf 'Co dong khop\n'
        ;;
    1)
        printf 'Khong co dong khop\n'
        ;;
    *)
        printf 'Loi tim kiem, code=%s\n' "$code" >&2
        exit "$code"
        ;;
esac
```

Trong ví dụ này `file` là đường dẫn minh họa: trước khi chạy, phải bảo đảm tệp tồn tại hoặc chủ động chấp nhận trường hợp lỗi đọc để quan sát nhánh `*`. `-F` tìm literal, `-e` giúp mẫu bắt đầu bằng dấu `-` vẫn được hiểu là dữ liệu tìm kiếm.

Một ứng dụng có thể coi **không có WARN** là kết quả thành công về mặt nghiệp vụ, dù `grep` trả `1`; ứng dụng phải **diễn giải và chuyển đổi** điều kiện đó một cách minh bạch thay vì áp dụng quy tắc “bất kỳ nonzero đều là hỏng hệ thống”.

## 12. `diff`, `cmp`, `test` và ý nghĩa mã thoát theo công cụ

Không chỉ `grep` có mã `1` mang ý nghĩa nghiệp vụ. Nhiều tiện ích dùng status để diễn đạt điều kiện:

| Lệnh | Status `0` | Status `1` | Status khác |
| --- | --- | --- | --- |
| `grep` | Tìm thấy mẫu. | Không tìm thấy mẫu. | Thường biểu thị lỗi. |
| `diff` | Hai đầu vào không khác nhau. | Hai đầu vào có khác biệt. | Thông thường lỗi khi so sánh. |
| `cmp` | Hai đầu vào giống nhau. | Hai đầu vào khác nhau. | Thông thường lỗi. |
| `test` / `[ ... ]` | Điều kiện đúng. | Điều kiện sai. | Có thể báo lỗi cú pháp hoặc đối số không hợp lệ. |

Ví dụ `test`:

```sh
[ 3 -lt 5 ]
printf '3 < 5 status=%s\n' "$?"

[ 5 -lt 3 ]
printf '5 < 3 status=%s\n' "$?"
```

Kết quả `0` rồi `1`.

Nếu công cụ so sánh báo **khác biệt** với status `1`, đó có thể là đầu ra mà chương trình kiểm thử cần phát hiện, không phải lỗi khởi chạy. Ngược lại, các mã lớn hơn `1` thường cần được xử lý như lỗi không thể thực hiện phép so sánh.

**Không chuẩn hóa ý nghĩa mã `2`, `3`, `4` của tất cả chương trình.** Chúng không phải mã chuẩn bắt buộc xuyên suốt mọi CLI; hãy đọc tài liệu cụ thể của từng công cụ.

## 13. Quy ước lỗi trong script do bạn thiết kế

Đối với script tự viết, nên mô tả rõ **hợp đồng kết thúc** ngay trong phần trợ giúp hoặc tài liệu:

| Mã ví dụ | Ý nghĩa ứng dụng tự quy định |
| --- | --- |
| `0` | Hoàn thành tác vụ hợp lệ, kể cả trường hợp không có dòng nào cần xử lý. |
| `2` | Tham số đầu vào hoặc cú pháp gọi script không hợp lệ. |
| `3` | Không thể đọc dữ liệu đầu vào hoặc kiểm tra môi trường thất bại. |
| `4` | Không thể ghi kết quả hoặc bước xử lý dữ liệu bị lỗi. |

Bảng trên là **ví dụ thiết kế**, không phải tiêu chuẩn toàn cầu. Một dự án khác có thể chọn mã khác, miễn bảo đảm:

1. `0` dành cho trường hợp được công bố là thành công.
2. Mỗi mã khác `0` có ý nghĩa có thể giải thích.
3. Không chọn mã xung đột một cách khó hiểu với các quy ước trình bao/hạ tầng nếu không cần thiết.
4. Các script con trả lỗi được xử lý, chuyển đổi hoặc truyền lên **có chủ đích**.
5. Thông báo chẩn đoán giải thích đủ để điều tra mà không làm rò bí mật.

### Đừng đưa dữ liệu đầu ra lên stderr chỉ vì muốn thể hiện thất bại

Nếu chương trình tạo một kết quả máy đọc (CSV/JSON) nhưng phát hiện lỗi, thông báo chẩn đoán nên đi stderr. Mã thoát báo trạng thái; stdout vẫn cần tuân thủ hợp đồng dữ liệu, ví dụ có thể rỗng hoặc chứa kết quả một phần theo thiết kế.

## 14. Chuyển hướng có thể che thông báo nhưng không đổi trạng thái

Redirection thay đổi **nơi dữ liệu được ghi**, không tự động sửa mã thoát của chương trình:

```sh
sh -c 'printf "diagnostic\n" >&2; exit 7' 2>/dev/null
code=$?

printf 'Exit status=%s\n' "$code"
```

Kết quả là `Exit status=7`, không hiển thị dòng `diagnostic`.

Các toán tử thường gặp:

| Cú pháp | Tác dụng |
| --- | --- |
| `command >out.log` | Ghi stdout vào tệp; stderr vẫn theo kênh hiện có. |
| `command 2>err.log` | Ghi stderr vào tệp riêng. |
| `command >all.log 2>&1` | Hướng stdout sang tệp rồi sao chép stderr theo stdout. |
| `command 2>/dev/null` | Bỏ stderr trên Unix-like, nhưng không đổi kết quả. |
| `command >/dev/null 2>&1` | Bỏ cả stdout và stderr; mã thoát vẫn phải được xét. |

### Thứ tự redirection vẫn quan trọng

`command >out.log 2>&1` khác `command 2>&1 >out.log` vì redirection được shell áp dụng **từ trái sang phải**. Để lưu cả dữ liệu và lỗi vào cùng tệp, thường dùng dạng đầu; nhưng với dữ liệu máy đọc, ghép stderr vào stdout có thể khiến tệp kết quả bị **lẫn log lỗi**.

### Redirection tự nó cũng có thể thất bại

Nếu shell không thể mở đích chuyển hướng, lệnh dự kiến có thể **không được chạy bình thường** và shell trả status thất bại. Vì vậy, “chương trình không xuất dữ liệu” có thể xuất phát từ **lỗi chuẩn bị I/O**, không hẳn từ logic bên trong chương trình.

## 15. Pipeline: mặc định status thường thuộc lệnh cuối

Pipeline:

```sh
producer | consumer
```

thường nối stdout của `producer` với stdin của `consumer`. Trong nhiều shell POSIX thông dụng, **exit status của toàn pipeline là status của lệnh cuối cùng** (nếu không bật tùy chọn thay đổi quy tắc này).

Ví dụ:

```sh
sh -c 'exit 7' | cat
code=$?

printf 'Pipeline status=%s\n' "$code"
```

`cat` chỉ đọc đầu vào rỗng rồi kết thúc thành công; vì thế `Pipeline status` thường là `0` mặc dù `sh -c 'exit 7'` đã thất bại.

Điều này quan trọng khi dùng:

```sh
grep -F 'ERROR' events.log | cut -d '|' -f 3 | sort
```

Lệnh `sort` thành công không chứng minh `grep` đã đọc dữ liệu thành công, càng không chứng minh có dòng `ERROR`.

### Không nhầm stdout và mã thoát

Một pipeline có thể không in gì và trả `0`; một pipeline khác có thể in dữ liệu trước khi lỗi. **Số dòng đầu ra không phải phương pháp đáng tin để suy kết quả của mọi bước**.

## 16. Bash `pipefail`: lợi ích và giới hạn

Bash hỗ trợ:

```bash
set -o pipefail
```

Khi bật tùy chọn này, status pipeline là **status khác `0` của lệnh ngoài cùng bên phải trong số các lệnh thất bại**, hoặc `0` nếu tất cả lệnh thành công.

Ví dụ Bash:

```bash
#!/usr/bin/env bash

set -o pipefail

bash -c 'exit 7' | cat
code=$?

printf 'Pipeline code=%s\n' "$code"
```

Kết quả thường là `Pipeline code=7`. Nếu pipeline có nhiều lệnh thất bại, Bash chọn **lệnh thất bại ngoài cùng bên phải**, không phải mã lỗi đầu tiên theo thời gian.

**Cẩn trọng:**

- `pipefail` **không được bảo đảm có trong mọi `/bin/sh`**; chỉ dùng khi biết shell đích hỗ trợ.
- `grep` không thấy dòng khớp trả `1` có thể khiến một pipeline dữ liệu được xem là “thất bại”, dù nghiệp vụ coi đây là kết quả bình thường.
- Khi `head` đọc đủ số dòng rồi đóng pipe, lệnh phía trước có thể bị `SIGPIPE`; `pipefail` có thể làm status của pipeline khác điều người dùng mong đợi.
- `pipefail` không thay thế việc xử lý lỗi theo **hợp đồng của từng công cụ**.

Một câu lệnh thường gặp của Bash là:

```bash
set -euo pipefail
```

Đây là kết hợp nhiều tùy chọn với những tác động riêng biệt: `-e` liên quan tới việc dừng khi lệnh thất bại trong các ngữ cảnh nhất định, `-u` xử lý biến chưa gán, còn `pipefail` ảnh hưởng mã thoát pipeline. Nó **không tạo ra một “chế độ an toàn tuyệt đối”** và không tương thích nguyên vẹn với mọi POSIX shell.

## 17. Bash `PIPESTATUS`: xem từng mã trong pipeline

Bash cung cấp mảng đặc biệt `PIPESTATUS`, chứa status của các lệnh trong **pipeline gần nhất**. Muốn đọc chúng, phải chụp lại **ngay sau pipeline**:

```bash
#!/usr/bin/env bash

bash -c 'exit 7' | cat

# Chụp trước khi bất kỳ lệnh tiếp theo nào thay PIPESTATUS.
statuses=("${PIPESTATUS[@]}")

printf 'First=%s, second=%s\n' "${statuses[0]}" "${statuses[1]}"
```

Kết quả thường là:

```text
First=7, second=0
```

Vì sao dùng `statuses=("${PIPESTATUS[@]}")`? Việc chạy `printf` hoặc một lệnh khác có thể cập nhật `PIPESTATUS`. Sao chép ngay vào mảng bình thường giúp giữ bằng chứng để báo cáo sau.

**Đây là tính năng riêng của Bash**. Một script `#!/bin/sh` cần chạy với Dash hoặc các POSIX shell khác không nên trông chờ mảng `PIPESTATUS` tồn tại. Nếu cần status của từng bước trên POSIX shell phổ thông, cân nhắc tổ chức các bước tuần tự qua kênh/tệp trung gian có kiểm soát rồi kiểm tra status mỗi bước.

### Trạng thái khi dùng `! pipeline`

Dấu `!` có thể đảo status của toàn pipeline. Khi cần điều tra từng bước, đừng kết luận từ status đã bị phủ định; hãy lưu những giá trị cần thiết trước khi biến đổi logic.

## 18. `set -e` không phải thay thế cho xử lý lỗi có chủ đích

Trong nhiều shell, `set -e` (*errexit*) khiến shell dừng trong một số trường hợp lệnh trả status khác `0`. Nhưng quy tắc có **nhiều ngoại lệ theo ngữ cảnh**, chẳng hạn điều kiện của `if`, `while`, những thành phần danh sách `&&`/`||`, phủ định `!` và một số tình huống pipeline/function.

Ví dụ Bash:

```bash
#!/usr/bin/env bash
set -e

printf 'Start\n'
bash -c 'exit 5'
printf 'End\n'
```

Trong trường hợp đơn giản này, script dừng sau lệnh con thất bại; dòng `End` không được in.

Ngược lại:

```bash
#!/usr/bin/env bash
set -e

if bash -c 'exit 5'; then
    printf 'Success\n'
else
    printf 'Handled failure\n'
fi

printf 'Continue\n'
```

Script **không** dừng tại lệnh trong điều kiện `if`, vì status khác `0` đang được **xử lý có chủ đích**.

### Cạm bẫy với function và command substitution

Hành vi `set -e` có thể phụ thuộc cách function được gọi (chẳng hạn trong điều kiện `if`) và cách shell xử lý command substitution. Không nên kết luận rằng `set -e` tự bảo đảm mọi lệnh con thất bại đều làm script dừng ngay. Các phiên bản Bash và POSIX shell có khác biệt đáng kể ở các chi tiết này.

**Thiết kế tốt hơn:** Dùng `if command; then ... else ... fi`, kiểm tra status cụ thể và nêu rõ bước nào được phép thất bại. `set -e` có thể là lớp bảo vệ bổ sung, nhưng không thay hợp đồng lỗi của ứng dụng.

## 19. Lỗi thường gặp: biểu thức `((...))` của Bash và `set -e`

Trong Bash, `(( expression ))` là một **arithmetic command**. Nó trả status `0` khi giá trị biểu thức khác `0`, trả `1` khi giá trị bằng `0`. Nó **khác** phép **arithmetic expansion** `$((...))`, vốn tạo giá trị số để dùng trong đối số hoặc phép gán.

Ví dụ dễ gây bất ngờ:

```bash
#!/usr/bin/env bash
set -e

counter=0
((counter++))
printf 'Counter is %s\n' "$counter"
```

`((counter++))` tăng `counter`, nhưng giá trị biểu thức **hậu tố** là giá trị cũ `0`, nên lệnh trả status `1`. Trong ngữ cảnh trên, `set -e` có thể làm script dừng **trước dòng `printf`** dù tác vụ tăng biến đã diễn ra.

Cách phù hợp cả với POSIX `sh`:

```sh
counter=0
counter=$((counter + 1))
printf 'Counter=%s\n' "$counter"
```

Phép gán với arithmetic expansion không đồng nghĩa với arithmetic command và không tự trả status `1` chỉ vì giá trị biểu thức bằng `0`.

## 20. Một số mã như 126, 127 và 128+n cần hiểu đúng mức

Trong các shell Unix/POSIX, những mã sau thường gặp:

| Giá trị | Ý nghĩa điển hình | Lưu ý |
| --- | --- | --- |
| `0` | Thành công. | Do lệnh quy định thế nào là thành công. |
| `1` | Thất bại/điều kiện sai ở nhiều công cụ. | Không có ý nghĩa phổ quát duy nhất. |
| `2` | Sai cú pháp/đối số ở nhiều tiện ích. | Tùy chương trình. |
| `126` | Shell tìm được tên lệnh nhưng không thể thực thi. | Ví dụ quyền thực thi/cấu hình không phù hợp; xem stderr. |
| `127` | Shell không tìm được lệnh được yêu cầu. | Thường gắn với vấn đề `PATH` hoặc tên lệnh. |
| `128 + n` | Nhiều shell báo tiến trình kết thúc do tín hiệu số `n` theo quy ước này. | Không phải cách mã hóa có thể suy ngược tin cậy trong mọi môi trường. |
| `130` | Thường gặp khi tiến trình bị gián đoạn bởi `SIGINT` (số 2). | Một chương trình cũng có thể chủ động `exit 130`. |
| `143` | Thường gặp với `SIGTERM` (số 15). | Không áp dụng cứng cho mọi hệ điều hành/cách gọi. |

Theo chuẩn POSIX, khi không thể thực thi một lệnh đã được tìm thấy, shell có quy tắc trả `126`, và khi không tìm thấy lệnh, trả `127`. Tuy nhiên, không dùng các mã này như **hệ thống mô tả mọi nguyên nhân lỗi** của chương trình. Để chẩn đoán, cần thông điệp stderr, ngữ cảnh và tài liệu lệnh.

### Tín hiệu không phải `exit` chủ động

Một tiến trình có thể kết thúc do tín hiệu như `SIGINT`, `SIGTERM` hoặc `SIGPIPE`. Shell thường báo một mã khác `0`; Bash nhiều khi dùng dạng `128 + số tín hiệu` (ví dụ `141` cho `SIGPIPE` số 13 trên nhiều hệ Unix). Nhưng quy tắc mã hóa, số tín hiệu và thông tin từ hệ điều hành khác nhau; chỉ nhìn status `143` không chứng minh tuyệt đối rằng chắc chắn có tín hiệu `SIGTERM`.

**Không cần gửi tín hiệu tới tiến trình thật để học bảng mã.** Các ví dụ phần này đủ để hiểu quy ước; thử nghiệm tín hiệu chỉ nên thực hiện trên tiến trình thử nghiệm do chính bạn tạo và quản lý.

## 21. Mã thoát của tiến trình chạy nền: phải dùng `wait`

Khi dùng `&`, shell có thể khởi chạy lệnh **bất đồng bộ** rồi tiếp tục, trước khi lệnh đó kết thúc. Status của thao tác khởi chạy **không thay thế** mã kết thúc thực sự của tiến trình nền.

Ví dụ an toàn:

```sh
sh -c 'exit 7' &
child_pid=$!

wait "$child_pid"
code=$?

printf 'Background child status=%s\n' "$code"
```

Giải thích:

- `&` cho phép shell tiếp tục mà không đợi lệnh con hoàn tất ngay.
- `$!` là PID của job bất đồng bộ gần nhất theo ngữ cảnh shell.
- `wait "$child_pid"` đợi tiến trình đó và trả về trạng thái của nó theo cơ chế shell.
- `$?` **ngay sau `wait`** chứa kết quả cần lưu.

Kết quả thường là `Background child status=7`.

Nếu không dùng `wait`, script có thể báo thành công rồi thoát khi công việc nền chưa hoàn tất hoặc đã thất bại. Với nhiều tiến trình nền, nên lưu từng PID và kiểm tra từng lần `wait`, thay vì chỉ đợi “tất cả” mà không biết tiến trình nào lỗi.

**Lưu ý:** Trong môi trường phức tạp, mã thoát từ `wait` cũng có thể bị ảnh hưởng bởi tín hiệu hoặc trạng thái PID không còn thuộc danh sách job của shell; cần đọc tài liệu của shell và thiết kế quản lý vòng đời rõ ràng.

## 22. `exec` và tác động tới nơi nhận mã thoát

`exec program args...` trong POSIX/Bash yêu cầu shell **thay thế tiến trình hiện tại** bằng chương trình đích nếu thực thi thành công.

```sh
#!/bin/sh
exec some-program "$@"
```

Trong một wrapper script như vậy, sau khi `exec` thành công, wrapper không còn chạy mã lệnh của nó nữa. Bên gọi thường nhận trạng thái kết thúc của **chương trình thay thế**, thay vì của một lớp wrapper tiếp tục xử lý.

Đây là một cách thiết kế đơn giản khi mục tiêu chỉ là chuyển tiếp mọi đối số và trạng thái cho chương trình thực, nhưng vẫn cần xét:

- Nếu không tìm thấy hoặc không chạy được chương trình, shell sẽ báo lỗi và status tương ứng.
- Nếu wrapper cần dọn tài nguyên hoặc phân loại lỗi sau khi chương trình đích chạy, `exec` không phù hợp vì code sau `exec` thành công không thực thi.
- `"$@"` được dùng để giữ nguyên từng đối số, không dùng `"$*"` hoặc ghép chuỗi rồi `eval`.
- Tên chương trình phải là công cụ tin cậy; một `PATH` bị thay đổi có thể khiến wrapper chạy nhầm chương trình cùng tên.

Tên `some-program` trong ví dụ là placeholder, không phải lệnh được giả định đã cài.

## 23. Command substitution: kết quả và trạng thái là hai chuyện khác nhau

`$(command)` thu **stdout** của một lệnh, sau đó bỏ các newline cuối theo quy tắc command substitution. Nhưng muốn biết lệnh có thành công hay không, phải xem status.

Ví dụ:

```sh
output=$(sh -c 'printf "partial data\n"; exit 7')
code=$?

printf 'Captured output=<%s>\n' "$output"
printf 'Captured code=%s\n' "$code"
```

Kết quả:

```text
Captured output=<partial data>
Captured code=7
```

Có dữ liệu không đồng nghĩa thành công. Lệnh có thể in một phần kết quả trước khi thất bại.

### Cẩn trọng khi lồng phép gán vào một builtin khác

Một số câu lệnh khai báo biến như `local` trong Bash là **builtin riêng có status**, nên có thể che mã của command substitution nếu viết chung:

```bash
# MẪU DỄ CHE LỖI:
local value="$(some-command)"
```

Trong function Bash, nên tách:

```bash
local value
value="$(some-command)"
code=$?
```

Khi cần xử lý lỗi, lưu `code` ngay sau phép gán có command substitution. Đây là một ví dụ vì sao **cách bố trí lệnh** quyết định status mà script quan sát được.

### Command substitution không bảo toàn dữ liệu nhị phân

Nó là cơ chế xử lý **text/stdout**, có thể loại newline ở cuối; không dùng để kiểm chứng bản sao byte của file nhị phân. Đối với dữ liệu như ZIP hoặc ảnh, dùng công cụ/API xử lý byte phù hợp.

## 24. Trap và cleanup: đừng vô tình che status cuối

Một script có thể dùng `trap` để dọn tài nguyên khi kết thúc. Tuy nhiên, các lệnh dọn dẹp hoặc log có thể tự có status, nên cần giữ mã thất bại ban đầu trước khi ghi đè.

Ví dụ Bash minh họa cách giữ lại status của bước công việc:

```bash
#!/usr/bin/env bash

do_work() {
    bash -c 'exit 7'
}

if do_work; then
    code=0
else
    code=$?
fi

# Bước dọn dẹp minh họa.
printf 'Cleaning up temporary state\n' >&2

# Trả lại kết quả công việc, không phải trạng thái của printf cleanup.
exit "$code"
```

Nếu sau này thêm xóa tệp tạm, đóng FD hoặc thu hồi tài nguyên, những thao tác đó không nên âm thầm biến lỗi của tác vụ chính thành mã `0`.

### Trap EXIT là tính năng thường dùng trong Bash

Bash có `trap 'handler' EXIT` và nhiều kỹ thuật giữ `$?` ngay lúc trap chạy. Tuy nhiên, cần đặc biệt cẩn thận với thứ tự lệnh, gọi `exit` trong trap, lỗi của cleanup và tương tác với `set -e`. Không xem một trap đơn giản là thay thế cho thiết kế mã thoát rõ ràng.

Trong POSIX shell, các quy tắc về `trap 0`/trạng thái thoát có thể được áp dụng nhưng chi tiết triển khai và bối cảnh có thể khác. Bài này ưu tiên mẫu **lưu trạng thái → dọn tài nguyên → `exit "$code"`** vì người đọc dễ kiểm tra.

## 25. PowerShell: `$?` và `$LASTEXITCODE` không phải một

PowerShell cũng dùng khái niệm thành công/thất bại, nhưng cú pháp và mô hình xử lý lỗi khác POSIX shell.

| Cơ chế | PowerShell | Mục đích |
| --- | --- | --- |
| `$?` | Giá trị Boolean `True`/`False`. | Trạng thái thành công của **lệnh/câu lệnh gần nhất** theo quy tắc PowerShell. |
| `$LASTEXITCODE` | Giá trị số nguyên. | Mã thoát của **chương trình native** gần nhất hoặc những trường hợp PowerShell script quy định. |
| `$Error` | Tập các error record gần đây. | Phục vụ chẩn đoán, không phải một mã thoát đơn. |
| `throw` | Tạo terminating error. | Dùng trong cơ chế exception của PowerShell. |
| `exit N` | Kết thúc script/process theo ngữ cảnh, đặt mã kết thúc. | Giao kết quả cho bên gọi phù hợp. |

### Kiểm tra native command

Trên Windows, có thể dùng `cmd.exe` làm ví dụ:

```powershell
& cmd.exe /c exit /b 7
$code = $LASTEXITCODE
$ok = $?

Write-Output "Native exit code: $code"
Write-Output "Last command succeeded: $ok"
```

**Chú ý thứ tự:** Ở ví dụ trên, `$code = $LASTEXITCODE` là một phép gán được thực thi **trước khi** `$ok = $?`, nên `$ok` có thể phản ánh **phép gán thành công**, không phải lệnh native thất bại. Đây chính là bẫy cần tránh.

Cách đúng là **chụp `$?` trước khi chạy phép gán khác**, hoặc chỉ dựa vào `$LASTEXITCODE` khi mục tiêu là mã số native:

```powershell
& cmd.exe /c exit /b 7

$ok = $?
$code = $LASTEXITCODE

Write-Output "Native exit code: $code"
Write-Output "Native success status: $ok"
```

Kết quả mong đợi trên Windows: mã `7` và `$ok` bằng `False` sau lời gọi native. Trên Linux/macOS, thay `cmd.exe /c exit /b 7` bằng chương trình `sh -c 'exit 7'` với cú pháp gọi PowerShell thích hợp:

```powershell
& sh -c 'exit 7'
$ok = $?
$code = $LASTEXITCODE
```

Khi cần xử lý nguyên nhân thất bại, ưu tiên lưu **`$LASTEXITCODE` ngay sau native command** và phân loại mã theo tài liệu của chính công cụ.

### Một lỗi phổ biến: `$LASTEXITCODE` giữ giá trị cũ

Chạy cmdlet PowerShell thành công sau lệnh native **không bảo đảm** `$LASTEXITCODE` được đặt lại thành `0`. Vì vậy, đừng gọi `Get-Item`, `Write-Output` rồi diễn giải một `$LASTEXITCODE` cũ như kết quả của cmdlet vừa chạy. Nó là thông tin cho **tiến trình native**, không phải mã thoát của mọi lệnh PowerShell.

## 26. PowerShell: lỗi terminating và non-terminating

PowerShell phân biệt lỗi có thể **không kết thúc pipeline** (*non-terminating error*) với lỗi chấm dứt luồng điều khiển (*terminating error*). Một số cmdlet có thể ghi error record nhưng tiếp tục xử lý các item khác.

Ví dụ cấu trúc xử lý lỗi:

```powershell
try {
    Get-Item -LiteralPath './definitely-missing-file.txt' -ErrorAction Stop |
        Out-Null

    Write-Output 'Read succeeded'
}
catch {
    Write-Error "Read failed: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` yêu cầu lỗi không kết thúc của cmdlet được nâng thành lỗi có thể bắt bởi `catch` trong trường hợp này. Nhưng:

- `$ErrorActionPreference = 'Stop'` không phải cơ chế đồng nhất để chuyển **mọi mã thoát native khác `0`** thành exception ở mọi phiên bản PowerShell.
- PowerShell 7 có những thay đổi/tùy chọn liên quan việc native command dùng `$ErrorActionPreference`; hành vi cần được kiểm tra theo phiên bản thực thi.
- Với native command, kiểm tra **`$LASTEXITCODE`** trực tiếp là cách rõ ràng để xây hợp đồng exit code đa phiên bản.

Ví dụ wrapper PowerShell báo lại mã native:

```powershell
& some-native-tool @args

$code = $LASTEXITCODE
if ($code -ne 0) {
    Write-Error "Native tool failed with exit code $code"
    exit $code
}

exit 0
```

`some-native-tool` là tên minh họa. Trong code sản xuất, cần xác định đúng công cụ/đối số và xem xét việc `exit` ở đâu sẽ làm kết thúc tiến trình PowerShell đang chạy. Không dán thẳng `exit` vào phiên tương tác đang sử dụng chỉ để thử.

### `pwsh -File` và `pwsh -Command` không hoàn toàn giống nhau

Khi gọi PowerShell từ hệ thống khác, mã thoát còn phụ thuộc cách khởi chạy (`-File`, `-Command`), terminating error và có hay không lời gọi `exit` tường minh. Nếu CI cần mã thoát chuẩn xác, **đặt `exit N` có chủ đích trong script**, kiểm tra từ tiến trình cha và tránh dựa vào việc lệnh cuối tình cờ thành công.

## 27. CMD trên Windows: `ERRORLEVEL` và `exit /b`

CMD có cơ chế riêng để theo dõi trạng thái chương trình.

```bat
@echo off
cmd /c exit /b 7
echo Exit code: %ERRORLEVEL%
```

Thông thường, `ERRORLEVEL` phản ánh mã mà chương trình vừa chạy trả về. Đối với batch script, có thể dùng:

```bat
@echo off

where git >nul 2>nul
if errorlevel 1 (
    echo Git was not found or could not be checked.
    exit /b 1
)

echo Git executable is visible to where.exe.
exit /b 0
```

Điểm cần nhớ:

- `exit /b N` kết thúc batch script hoặc thoát khỏi batch context hiện tại và trả mã `N` mà không đóng toàn bộ cửa sổ CMD như `exit` thông thường.
- Cú pháp `if errorlevel N` trong CMD kiểm tra **mã hiện tại lớn hơn hoặc bằng `N`**, **không phải bằng đúng `N`**.
- Nếu muốn phân loại các mã bằng `if errorlevel`, cần kiểm tra các ngưỡng theo thứ tự phù hợp hoặc so sánh giá trị đã lưu đúng cách.
- `%ERRORLEVEL%` có quy tắc mở rộng biến của CMD; trong khối lệnh có ngoặc, phép mở rộng `%...%` có thể diễn ra **trước khi các lệnh trong khối chạy**. Những script phức tạp có thể cần delayed expansion `!ERRORLEVEL!` hoặc thiết kế lại để không dùng giá trị cũ.

Không dùng nguyên cú pháp `$?`, `[[ ... ]]` hay `set -e` của Bash trong batch `.cmd`/`.bat` rồi cho rằng CMD hiểu giống nhau.

### So sánh nhanh

| Mục tiêu | POSIX/Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Xem status lệnh vừa chạy | `$?` (số). | `$?` (Boolean); `$LASTEXITCODE` (số native). | `%ERRORLEVEL%` hoặc `if errorlevel`. |
| Thành công theo hợp đồng tiến trình | `0`. | Native exit code `0` thường thành công. | `0` thường thành công. |
| Đặt mã thoát script | `exit N`. | `exit N`. | `exit /b N`. |
| Điều kiện dựa trên lệnh | `if command; then ...` | `if (...) { ... }`, `try/catch` hoặc `$LASTEXITCODE`. | `if errorlevel N (...)`. |
| Tương tác với pipeline | `pipefail` tùy shell, Bash `PIPESTATUS`. | Pipeline theo đối tượng/stream PowerShell; native status có quy tắc riêng. | Pipeline của CMD có quy tắc riêng, không áp dụng `PIPESTATUS` của Bash. |

## 28. CI/CD, container và hệ thống điều phối đọc mã thoát thế nào?

Nhiều hệ thống chạy script bằng cách tạo tiến trình rồi kiểm tra **mã thoát**:

- `0`: bước hoặc job thường được xem là **thành công**.
- Khác `0`: bước hoặc job thường được xem là **thất bại**, trừ khi workflow cấu hình rõ một quy tắc khác.

Tuy nhiên, điều này phụ thuộc runner và cách gọi lệnh. Một vài cạm bẫy:

**Lỗi bị che bởi lệnh cuối:**

```sh
#!/bin/sh

sh -c 'exit 7'
printf 'Done\n'

# Nếu không kiểm tra và không exit tường minh,
# script có thể kết thúc với status của printf, tức 0.
```

**Script được gọi trong pipeline:** Lỗi của lệnh đầu có thể không trở thành status của cả pipeline.

**Script chỉ in chữ ERROR:** Một dòng stderr chứa từ `ERROR` không tự làm CI đánh dấu thất bại nếu tiến trình trả `0`.

**Script trả lỗi nhưng không có log:** CI có thể thấy failed nhưng khó điều tra nguyên nhân. Nên gửi thông báo rõ ràng lên stderr, không chứa thông tin bí mật.

**Kết thúc do tín hiệu hoặc timeout:** Hệ điều hành/runner có thể báo mã riêng; không giả định mọi mã của runner là mã ứng dụng tự trả.

### Quy tắc thiết kế với CI

Khi script có vai trò bước kiểm tra, hãy đảm bảo **sai điều kiện nghiệp vụ được trả khác `0`** nếu workflow phải dừng, **không có kết quả phù hợp** được xử lý theo quy tắc đã công bố, và các lỗi đọc/ghi hoặc lỗi công cụ con được truyền lên thay vì bị che.

## 29. Xây một script minh họa có hợp đồng mã thoát rõ ràng

Bài toán: script `check-log.sh` nhận **đường dẫn tệp log** và **chuỗi literal cần tìm**. Ta quy định:

| Mã | Ý nghĩa của riêng `check-log.sh` |
| --- | --- |
| `0` | Đầu vào hợp lệ, đọc tệp thành công; có hoặc không có dòng khớp đều là kết quả xử lý bình thường. |
| `2` | Số lượng tham số không đúng hoặc chuỗi tìm rỗng. |
| `3` | Không có quyền đọc tệp hoặc thao tác đọc/tìm có lỗi. |

Lưu thành `check-log.sh`:

```sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s FILE NEEDLE\n' "$0" >&2
    exit 2
fi

file=$1
needle=$2

if [ -z "$needle" ]; then
    printf 'NEEDLE must not be empty\n' >&2
    exit 2
fi

if [ ! -f "$file" ] || [ ! -r "$file" ]; then
    printf 'Cannot read regular file: %s\n' "$file" >&2
    exit 3
fi

grep -F -e "$needle" "$file"
grep_code=$?

case "$grep_code" in
    0)
        printf 'Found matching lines\n' >&2
        exit 0
        ;;
    1)
        printf 'No matching lines\n' >&2
        exit 0
        ;;
    *)
        printf 'Search failed with status %s\n' "$grep_code" >&2
        exit 3
        ;;
esac
```

### Giải thích

1. Kiểm tra số đối số bằng `$#` trước khi dùng `$1`, `$2`.
2. Quote `"$file"` và `"$needle"` để bảo toàn khoảng trắng, ký tự wildcard, dấu chấm phẩy.
3. Dùng `grep -F -e` để chuỗi người dùng được xem là **literal**, không phải biểu thức regex hoặc tùy chọn bắt đầu bằng `-`.
4. In **dữ liệu khớp** qua stdout của `grep`.
5. In **thông báo chẩn đoán** qua stderr để không làm bẩn dữ liệu stdout.
6. Lưu mã `grep` **ngay sau khi chạy**, trước khi in thông báo.
7. Chủ động chuyển status `1` của `grep` thành status `0` của script, vì hợp đồng ứng dụng quy định **không có kết quả không phải lỗi**.

### Thử nghiệm an toàn

Tạo tệp thử nghiệm mới trong một thư mục riêng mà bạn kiểm soát:

```sh
mkdir './exit-status-lab' || exit 1
printf 'INFO: start\nWARN: retry\nINFO: done\n' > './exit-status-lab/demo.log'

sh ./check-log.sh './exit-status-lab/demo.log' 'WARN'
printf 'Script exit=%s\n' "$?"

sh ./check-log.sh './exit-status-lab/demo.log' 'ERROR'
printf 'Script exit=%s\n' "$?"
```

Hai lần chạy đều trả `0` theo **hợp đồng của script**, nhưng lần đầu có dòng khớp trên stdout, lần thứ hai không có dòng khớp. Đây là quyết định thiết kế có chủ đích; một script dùng làm điều kiện “có lỗi không?” có thể chọn status khác để phù hợp yêu cầu.

**Không phải kiểm tra chống race hoàn chỉnh:** Tệp có thể bị thay đổi giữa phép `[ -r "$file" ]` và lần mở của `grep`; `grep_code` vẫn phải được kiểm tra. Nếu thư mục đầu vào không đáng tin, cần quy trình xử lý đường dẫn, quyền và việc mở tệp phù hợp hơn.

## 30. Tình huống mở rộng: muốn “không có WARN” là điều kiện thành công

Giả sử workflow cần **thất bại nếu log chứa WARN**, nhưng **thành công nếu không có WARN**. Đây là mục đích khác bài trước.

```sh
#!/bin/sh

file=$1

grep -F -e 'WARN' "$file" > /dev/null
code=$?

case "$code" in
    0)
        printf 'Validation failed: WARN exists\n' >&2
        exit 1
        ;;
    1)
        printf 'Validation passed: no WARN\n'
        exit 0
        ;;
    *)
        printf 'Validation could not read the input\n' >&2
        exit 2
        ;;
esac
```

Đoạn minh họa giả định `$1` đã được cung cấp hợp lệ; trong script sản xuất cần bổ sung kiểm tra số đối số, quyền đọc và chính sách đường dẫn. Ở đây:

- `grep` **tìm thấy** mẫu → `code=0`, nhưng **bài kiểm tra nghiệp vụ thất bại** → script trả `1`.
- `grep` **không thấy** mẫu → `code=1`, nhưng **bài kiểm tra nghiệp vụ thành công** → script trả `0`.
- `grep` **bị lỗi** → script trả `2` để không báo “passed” khi chưa thực sự kiểm tra được log.

Đây là ví dụ rõ nhất về việc **mã thoát của công cụ** và **mã thoát cấp ứng dụng** có thể mang ý nghĩa khác nhau. Script điều phối phải chuyển đổi chúng theo hợp đồng đã công bố.

## 31. Cách kiểm tra mã thoát trong một bài test tự động

Một bài kiểm tra nên xác minh **cả mã thoát lẫn nội dung đầu ra** khi cần thiết.

Ví dụ POSIX `sh` đơn giản dùng lệnh con an toàn:

```sh
#!/bin/sh

sh -c 'printf "hello\n"; exit 7' > /dev/null
actual=$?
expected=7

if [ "$actual" -ne "$expected" ]; then
    printf 'FAIL: expected=%s actual=%s\n' "$expected" "$actual" >&2
    exit 1
fi

printf 'PASS: exit status matched %s\n' "$expected"
exit 0
```

Script trên **thành công khi xác nhận đúng một kết quả thất bại có chủ đích**. Đây là điểm thường gây nhầm khi kiểm thử: việc chương trình được kiểm tra trả `7` không khiến *test harness* phải trả `7` nếu **kết quả được kỳ vọng chính là `7`**.

### Những tình huống nên kiểm thử

| Tình huống | Điều cần xác minh |
| --- | --- |
| Tác vụ hoàn thành bình thường | Script trả `0` và dữ liệu đúng. |
| Thiếu tham số bắt buộc | Trả mã đã quy định, stderr có thông báo trợ giúp. |
| Tệp đầu vào không tồn tại | Không trả `0` giả; báo lỗi dễ chẩn đoán. |
| Không có bản ghi khớp | Có xử lý đúng theo hợp đồng nghiệp vụ không? |
| Công cụ con trả nonzero | Lỗi có được bắt hoặc truyền lên? |
| Pipeline bước đầu lỗi | Status có bị lệnh cuối che không? |
| Dòng stdout chứa dấu cách/ký tự đặc biệt | Có được giữ nguyên khi truyền cho bước khác? |
| Script chạy từ PowerShell/CMD/CI | Mã thoát có được chuyển tiếp theo shell gọi? |
| Tiến trình bị hủy/timeout | Kết quả có bị hiểu nhầm là thành công? |

## 32. Những lỗi phổ biến và cách sửa

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Cho rằng “không có output” nghĩa là thất bại. | Báo lỗi sai cho lệnh thành công nhưng im lặng. | Đọc exit status, không suy từ stdout. |
| Cho rằng có chữ `ERROR` trên stderr chắc chắn status khác `0`. | Phân loại sai warning hoặc chương trình thiết kế khác. | Xem status và tài liệu lệnh. |
| Gọi `printf` rồi mới xem `$?` của lệnh trước. | Mất mã gốc, thường thấy `0` của `printf`. | `code=$?` ngay sau lệnh quan trọng. |
| Dùng `if ! command; then code=$?` để lấy mã gốc. | `code` là status sau phép phủ định, không còn mã gốc. | Chạy lệnh, lưu `$?`, rồi kiểm tra `code`. |
| Coi mọi nonzero của `grep` là I/O lỗi. | Nhầm trường hợp không khớp (mã `1`) với lỗi. | Xử lý `0`, `1` và `>1` riêng. |
| Chỉ xem status của `grep | sort` mà muốn biết status `grep`. | Lệnh cuối có thể che lỗi lệnh đầu. | Bash `PIPESTATUS`/`pipefail` khi phù hợp hoặc chia bước để kiểm tra. |
| Bật `set -e` rồi bỏ toàn bộ kiểm tra lỗi. | Bỏ sót những trường hợp được `errexit` miễn trừ hoặc có status nghiệp vụ. | Dùng nhánh điều kiện và hợp đồng mã rõ ràng. |
| Dùng `((counter++))` trong Bash với `set -e` mà không hiểu status. | Script có thể dừng khi giá trị biểu thức là `0`. | Dùng `counter=$((counter + 1))`. |
| `exit 256` để báo lỗi. | Có thể được quan sát như `0` trong một số shell. | Chọn mã hợp lệ, nhỏ và được tài liệu hóa. |
| Chạy job nền rồi không `wait`. | Báo thành công trước khi job hoàn tất hoặc thất bại. | Lưu `$!`, dùng `wait PID`, kiểm tra status. |
| Dùng `$?` trong PowerShell như số exit code Bash. | `$?` là Boolean, không phải mã số native. | Dùng `$LASTEXITCODE` cho chương trình native. |
| Đọc `$LASTEXITCODE` sau nhiều lệnh PowerShell khác. | Có thể đang dùng mã cũ của native command khác. | Lưu ngay sau lệnh native cần kiểm tra. |
| Dùng `if errorlevel 1` trong CMD để kiểm tra đúng bằng `1`. | Thực tế nó kiểm tra `>=1`. | Sử dụng ngưỡng đúng thứ tự hoặc so sánh giá trị có chủ đích. |
| Chuyển stderr sang `/dev/null` rồi coi lỗi đã biến mất. | Chỉ che thông báo, mã thoát vẫn khác `0`. | Giữ log phù hợp và kiểm tra status. |
| Kết thúc script với một `echo` thành công sau bước thất bại. | Bên gọi có thể nhận `0` thay vì lỗi. | Lưu/truyền status hoặc `exit N` tường minh. |

## 33. Bài tập tự kiểm tra

### Bài 1 — Quy ước cơ bản

**Hỏi:** Vì sao `0` thường nghĩa là thành công, còn `1` không nhất thiết là lỗi hệ thống nghiêm trọng?

**Đáp án gợi ý:** `0` là quy ước thành công của lệnh; khác `0` mang nghĩa thất bại hoặc điều kiện không thỏa. Mã `1` của `grep` chẳng hạn có nghĩa không tìm thấy dòng khớp, có thể là kết quả bình thường.

### Bài 2 — Lưu `$?` đúng thời điểm

```sh
sh -c 'exit 7'
printf 'Logged\n'
printf 'Status=%s\n' "$?"
```

**Hỏi:** Tại sao dòng cuối thường in `Status=0`? Sửa thế nào để in `7`?

**Đáp án gợi ý:**

```sh
sh -c 'exit 7'
code=$?
printf 'Logged\n'
printf 'Status=%s\n' "$code"
```

### Bài 3 — stdout, stderr và exit status

**Hỏi:** Khi chạy `sh -c 'printf "WARN\n" >&2; exit 0'`, chương trình có thành công không?

**Đáp án gợi ý:** Có theo trạng thái kết thúc (`0`), dù nó đã in `WARN` lên stderr. Nội dung stderr và mã thoát là hai thông tin khác nhau.

### Bài 4 — `grep` không khớp

**Hỏi:** `grep` trả `1` khi không có dòng khớp. Trong một hệ thống “không có lỗi là đạt”, nên coi trường hợp đó là failed hay passed?

**Đáp án gợi ý:** **Passed** theo hợp đồng nghiệp vụ. Script điều phối có thể chuyển status `1` của `grep` thành status `0` cho bước kiểm tra; nhưng vẫn phải phân biệt status lớn hơn `1` do lỗi.

### Bài 5 — Pipeline che lỗi

```sh
sh -c 'exit 9' | cat
printf 'Code=%s\n' "$?"
```

**Hỏi:** Vì sao code thường là `0`? Cách nào trong Bash có thể theo dõi lỗi lệnh đầu?

**Đáp án gợi ý:** Mặc định status pipeline phản ánh lệnh cuối `cat`, vốn thành công. Trong Bash có thể dùng `set -o pipefail` hoặc chụp `"${PIPESTATUS[@]}"` ngay sau pipeline.

### Bài 6 — `set -e` và arithmetic

**Hỏi:** Trong Bash, `set -e; count=0; ((count++))` có thể làm script dừng vì sao?

**Đáp án gợi ý:** Arithmetic command trả status `1` khi giá trị biểu thức bằng `0`; toán tử hậu tố trả **giá trị cũ** là `0`. Dùng `count=$((count + 1))` để tăng biến bằng phép gán thông thường.

### Bài 7 — `!` làm mất mã gốc

**Hỏi:** Vì sao đoạn `if ! sh -c 'exit 7'; then printf '%s\n' "$?"; fi` không in `7`?

**Đáp án gợi ý:** Vì `!` đảo kết quả; nhánh `then` chạy khi lệnh gốc thất bại, nhưng status sau phủ định là `0`. Muốn mã `7`, cần lưu `$?` trước khi phủ định hoặc dùng nhánh `else` để chụp kết quả gốc một cách thích hợp.

### Bài 8 — Tiến trình nền

**Hỏi:** Viết cách lấy mã thoát của `sh -c 'exit 5'` khi chạy nền, không chỉ lấy status lúc khởi chạy.

**Đáp án gợi ý:**

```sh
sh -c 'exit 5' &
pid=$!
wait "$pid"
code=$?
printf 'Child code=%s\n' "$code"
```

### Bài 9 — PowerShell

**Hỏi:** Trong PowerShell, `$?` và `$LASTEXITCODE` khác nhau như thế nào?

**Đáp án gợi ý:** `$?` là Boolean thành công của lệnh/câu lệnh gần nhất theo quy tắc PowerShell; `$LASTEXITCODE` là mã số kết thúc của chương trình native hoặc một số trường hợp script. Muốn mã lỗi native, đọc `$LASTEXITCODE` ngay sau lệnh native.

### Bài 10 — CMD

**Hỏi:** `if errorlevel 2` trong CMD kiểm tra mã thoát **bằng `2`** hay **lớn hơn hoặc bằng `2`**?

**Đáp án gợi ý:** Lớn hơn hoặc bằng `2`. Nếu muốn phân biệt `1`, `2` và các mã cao hơn, phải thiết kế thứ tự điều kiện hoặc dùng phép so sánh giá trị phù hợp.

### Bài 11 — Thiết kế hợp đồng

Một chương trình đếm bản ghi trả `0` khi có 10 bản ghi, nhưng trả `1` khi không có bản ghi.

**Hỏi:** Cách thiết kế này có luôn đúng không?

**Đáp án gợi ý:** Không thể kết luận nếu chưa biết hợp đồng nghiệp vụ. Nếu “không có bản ghi” là một trạng thái hợp lệ, trả `0` thường dễ tích hợp hơn; nếu yêu cầu bắt buộc phải có bản ghi, `1` có thể là thất bại hợp lý. Điều quan trọng là **tài liệu hóa và nhất quán**.

### Bài 12 — CI/CD

**Hỏi:** Một script in `ERROR: connection failed` rồi chạy `printf 'Done\n'` và kết thúc với mã `0`. CI có nhất thiết đánh dấu bước đó thất bại không?

**Đáp án gợi ý:** Không. Nhiều runner dựa trên exit status của tiến trình. Script phải trả status khác `0` khi điều kiện lỗi cần làm bước thất bại; chuỗi `ERROR` chỉ là văn bản.

## 34. Checklist khi viết script cần trả mã thoát đáng tin cậy

Trước khi đưa script vào lịch chạy, CI hoặc môi trường có người khác phụ thuộc, hãy kiểm tra:

- [ ] Đã xác định rõ **thành công** theo nghiệp vụ là gì và có trường hợp “không có dữ liệu” nào được phép?
- [ ] Các mã `0`, `1`, `2`... mà script tự trả có được mô tả rõ và nằm trong phạm vi hợp lý?
- [ ] Mọi lệnh quan trọng đã được kiểm tra bằng `if` hoặc lưu `$?` **ngay lập tức**?
- [ ] Những công cụ có status biểu thị **điều kiện không khớp** (`grep`, `diff`, `test`) đã được xử lý riêng?
- [ ] Pipeline có thể che lỗi của lệnh đầu không? Nếu có, đã chọn cách kiểm tra phù hợp với shell đích?
- [ ] Nếu dùng `set -e`, đã hiểu các ngoại lệ theo ngữ cảnh, đặc biệt trong `if`, function, pipeline?
- [ ] Script có tiến trình nền không? Nếu có, đã dùng `wait` để thu trạng thái?
- [ ] Log ở stderr có đủ thông tin chẩn đoán nhưng không rò token, mật khẩu hoặc dữ liệu nhạy cảm?
- [ ] Dữ liệu stdout có giữ đúng định dạng máy đọc, không trộn stderr vào JSON/CSV ngoài ý định?
- [ ] Nếu có bước dọn dẹp, script có còn giữ và truyền đúng **trạng thái của tác vụ chính**?
- [ ] Khi chạy qua PowerShell/CMD/CI, script có chuyển tiếp đúng exit code giữa các lớp shell?
- [ ] Đã thử cả trường hợp thành công, lỗi đầu vào, lỗi I/O và **không có dòng khớp**?

Checklist này là công cụ kỹ thuật để tự rà soát; nó không thay thế bài kiểm thử thực tế hay quy trình kiểm tra nội dung chuyên môn của dự án.

## 35. Tổng kết

**Mã thoát là kênh điều khiển**, không phải văn bản kết quả. Trong POSIX shell và Bash, **`0` thường biểu thị thành công**, còn **khác `0` đòi hỏi diễn giải theo tài liệu và mục tiêu của từng lệnh**. `$?` chỉ giữ status gần nhất nên phải được lưu đúng thời điểm; `exit N` kết thúc script, còn `return N` báo kết quả của function.

Khi viết quy trình nhiều bước, cần đặc biệt chú ý **pipeline có thể che lỗi**, `set -e` có ngoại lệ, `grep` trả `1` khi không khớp, `wait` mới cung cấp kết quả thực của tiến trình nền và `2>/dev/null` chỉ che stderr chứ không sửa status. Trên Windows, PowerShell dùng **`$LASTEXITCODE`** cho mã native và **`$?`** dạng Boolean, còn CMD dùng **`ERRORLEVEL`** với quy tắc điều kiện riêng.

Một script đáng tin cậy luôn có **hợp đồng thành công–thất bại rõ ràng**, kiểm tra đúng mã trả về, không làm lẫn dữ liệu với log, và chuyển tiếp lỗi một cách có chủ đích cho chương trình cha, CI/CD hoặc hệ thống điều phối. Đây là nền tảng để tự động hóa shell an toàn, có thể quan sát và dễ chẩn đoán.
