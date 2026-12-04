# Mở rộng số học

> **Chương:** Mở rộng biểu thức
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Một script cần tăng số lần thử kết nối, tính tổng số tệp được xử lý hoặc xác định còn bao nhiêu bước trước khi kết thúc. Trong shell kiểu POSIX, bạn có thể dùng **mở rộng số học** (*arithmetic expansion*) với cú pháp `$(( biểu_thức ))`:

```sh
count=4
next=$((count + 1))
printf 'Lan tiep theo: %s\n' "$next"
```

Kết quả là `Lan tiep theo: 5`. Ở đây, shell **tính biểu thức số nguyên**, rồi thay toàn bộ `$((count + 1))` bằng kết quả để lệnh gán hoặc chương trình khác sử dụng. Không cần tạo tiến trình chạy máy tính riêng chỉ để cộng hai số.

Tuy nhiên, cú pháp tương đối ngắn này có những điểm dễ sai: số nguyên khác số thực, dấu `0` đầu có thể ảnh hưởng cơ số, phép chia cho `0` gây lỗi, biến chưa khởi tạo không phải dữ liệu đáng tin cậy, và câu lệnh `((...))` của Bash **không phải** chính cú pháp POSIX `$((...))`. Bài học làm rõ từng vấn đề qua các ví dụ an toàn, có thể kiểm tra lại.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `$((...))` hoạt động như một **phép mở rộng** của shell, khác command substitution `$(...)`.
2. Viết phép cộng, trừ, nhân, chia nguyên, lấy dư và nhóm biểu thức bằng ngoặc.
3. Dự đoán kết quả dựa trên **thứ tự ưu tiên**, dấu của số và quy tắc phép chia số nguyên.
4. Tham chiếu biến trong biểu thức, khởi tạo biến đúng cách và kiểm tra giá trị trước khi tính.
5. Nhận biết khác biệt giữa cú pháp số học POSIX và những mở rộng riêng của Bash, đặc biệt `((...))`, `**`, `++` và `base#number`.
6. Xử lý an toàn tình huống số có số `0` đầu, đầu vào không phải số, vượt phạm vi hoặc chia cho `0`.
7. Phân biệt cách tính trong Bash/POSIX `sh` với biểu thức số học trong PowerShell, đặc biệt phép `/`.
8. Ứng dụng số học vào vòng lặp, kiểm tra giới hạn, tính tỷ lệ phần trăm nguyên và mã thoát script.

## 2. `$((...))` thực hiện điều gì?

Trong shell kiểu POSIX, **arithmetic expansion** đánh giá một biểu thức số nguyên theo các quy tắc số học của shell và thay nó bằng biểu diễn văn bản của kết quả.

```sh
printf 'Sum: %s\n' "$((2 + 3))"
printf 'Product: %s\n' "$((2 * 3))"
```

Đầu ra:

```text
Sum: 5
Product: 6
```

Cách đọc câu lệnh đầu tiên:

- Shell nhận ra cặp mở rộng số học `$(( ... ))`.
- Nó đánh giá biểu thức `2 + 3`.
- Kết quả `5` trở thành một đối số cho `printf`.
- `printf` in đối số theo định dạng được cung cấp.

Bản thân `$((...))` **không phải chương trình bên ngoài**, không đọc stdin và không sinh một lệnh con riêng chỉ vì có dấu ngoặc. Nó là một phần của cách shell xây dựng đối số trước khi chạy lệnh.

### Mở rộng số học không phải command substitution

| Cú pháp | Chức năng | Ví dụ |
| --- | --- | --- |
| `$((2 + 3))` | Shell đánh giá **biểu thức số học**. | Kết quả `5`. |
| `$(printf '5')` | Chạy **lệnh** và lấy stdout của lệnh đó. | Kết quả chuỗi `5`. |
| `'$((2 + 3))'` | Nháy đơn giữ nội dung literal. | In nguyên `$((2 + 3))`. |
| `"$((2 + 3))"` | Nháy kép cho phép mở rộng số học. | Một đối số chứa `5`. |

Ví dụ:

```sh
printf '<%s>\n' '$((2 + 3))'
printf '<%s>\n' "$((2 + 3))"
printf '<%s>\n' "$(printf '5')"
```

Kết quả:

```text
<$((2 + 3))>
<5>
<5>
```

Hai dòng cuối **có thể cho đầu ra giống nhau**, nhưng cơ chế khác nhau. `$(...)` chạy một lệnh, thu stdout và bỏ các newline cuối theo quy tắc command substitution; `$((...))` trực tiếp tính số nguyên trong shell.

## 3. Các toán tử số học thường dùng

Hãy bắt đầu với các phép toán cơ bản và ngoặc nhóm trong biểu thức POSIX shell.

| Toán tử | Ý nghĩa | Ví dụ | Kết quả |
| --- | --- | --- | --- |
| `+` | Cộng | `$((7 + 3))` | `10` |
| `-` | Trừ | `$((7 - 3))` | `4` |
| `*` | Nhân | `$((7 * 3))` | `21` |
| `/` | Chia số nguyên | `$((7 / 3))` | `2` |
| `%` | Chia lấy dư | `$((7 % 3))` | `1` |
| `-` một ngôi | Đổi dấu | `$((-5))` | `-5` |
| `+` một ngôi | Dấu dương | `$((+5))` | `5` |
| `( ... )` | Nhóm phép tính | `$(((7 + 3) * 2))` | `20` |

Ví dụ POSIX `sh`:

```sh
a=17
b=5

printf 'Cong : %s\n' "$((a + b))"
printf 'Tru  : %s\n' "$((a - b))"
printf 'Nhan : %s\n' "$((a * b))"
printf 'Chia : %s\n' "$((a / b))"
printf 'Du   : %s\n' "$((a % b))"
```

Kết quả:

```text
Cong : 22
Tru  : 12
Nhan : 85
Chia : 3
Du   : 2
```

Ở đây, `a` và `b` là biến shell đã được gán chuỗi chữ số hợp lệ. Với cú pháp thường gặp trong biểu thức số học, có thể viết `a + b` thay vì `$a + $b`; shell tham chiếu tới giá trị số của biến trong biểu thức. Việc viết thế nào còn liên quan đến cách kiểm tra dữ liệu đầu vào, được bàn kỹ ở phần sau.

## 4. Thứ tự ưu tiên của phép tính

Shell số học sử dụng thứ tự ưu tiên tương tự các biểu thức kiểu C với những toán tử tương ứng:

1. Ngoặc nhóm `( ... )` giúp xác định thứ tự rõ ràng.
2. Toán tử một ngôi như `-` áp dụng cho toán hạng của nó.
3. Nhân, chia, chia lấy dư (`*`, `/`, `%`) ưu tiên hơn cộng/trừ.
4. Cộng, trừ (`+`, `-`) thực hiện sau các phép nhân/chia cùng mức biểu thức.
5. Các toán tử so sánh và logic có mức ưu tiên riêng, được trình bày ở mục sau.

```sh
printf '%s\n' "$((2 + 3 * 4))"
printf '%s\n' "$(((2 + 3) * 4))"
printf '%s\n' "$((20 / 2 + 3))"
printf '%s\n' "$((20 / (2 + 3)))"
```

Kết quả:

```text
14
20
13
4
```

Dòng `20 / 2 + 3` được hiểu là `(20 / 2) + 3`, không phải `20 / (2 + 3)`. Để code dễ đọc và giảm nhầm lẫn trong những biểu thức nhiều toán tử, hãy **thêm ngoặc nhóm khi có ý nghĩa nghiệp vụ**, ngay cả khi thứ tự ưu tiên mặc định đã đúng.

### Vì sao có ba hoặc bốn dấu ngoặc liên tiếp?

Cú pháp `$(( ... ))` đã có cặp dấu ngoặc của **arithmetic expansion**. Khi biểu thức bên trong còn chứa một nhóm `(2 + 3)`, nó tạo ra dạng như:

```sh
result=$(((2 + 3) * 4))
```

Về ý nghĩa, phần bên trong cặp `$((` và `))` là `(2 + 3) * 4`. Các dấu ngoặc không phải một cú pháp shell đặc biệt thứ hai; chỉ là dấu nhóm của biểu thức số học.

## 5. Số học trong shell thông thường là số nguyên

POSIX shell arithmetic sử dụng số nguyên có dấu với độ rộng tối thiểu theo yêu cầu của chuẩn. Phạm vi chính xác và cách xử lý tràn số phụ thuộc vào triển khai; không nên giả định mọi máy đều có cùng giới hạn.

Điều dễ nhận ra nhất: **phép chia `/` là chia số nguyên**, không tự cho kết quả thập phân.

```sh
printf '7 / 2 = %s\n' "$((7 / 2))"
printf '8 / 3 = %s\n' "$((8 / 3))"
printf '%s\n' "$((-7 / 2))"
```

Trên các POSIX shell thông dụng, kết quả:

```text
7 / 2 = 3
8 / 3 = 2
-3
```

Phần lẻ bị bỏ theo ngữ nghĩa chia số nguyên; với số âm, phép chia trên các shell phổ biến làm tròn về phía `0`, không phải phép lấy sàn toán học. Nếu ứng dụng cần số thực, hãy dùng công cụ phù hợp như `awk`, `bc` (khi được cài và biết cách gọi) hoặc ngôn ngữ lập trình có kiểu số thực. Đừng mong `$((7 / 2))` tự trả `3.5`.

### Phép `%` dùng để kiểm tra số dư

Một trường hợp phổ biến là kiểm tra chẵn/lẻ:

```sh
number=18

if [ "$((number % 2))" -eq 0 ]; then
    printf 'So chan\n'
else
    printf 'So le\n'
fi
```

Với số nguyên không âm, `number % 2` bằng `0` khi số chẵn và `1` khi số lẻ. Các ví dụ liên quan tới số âm cần xét riêng quy tắc phần dư của shell triển khai; không nên suy rằng `%` luôn trả một số không âm trong mọi tình huống.

## 6. Biến, giá trị gán và mở rộng số học

Bạn có thể lưu kết quả bằng phép gán:

```sh
processed=8
failed=2

total=$((processed + failed))
remaining=$((total - processed))

printf 'Total=%s; Remaining=%s\n' "$total" "$remaining"
```

Kết quả là `Total=10; Remaining=2`. Trong một phép gán biến shell đơn giản, kết quả mở rộng số học được gán thành văn bản biểu diễn số nguyên. Khi truyền biến cho lệnh khác, tiếp tục quote `"$total"` để giữ đúng dữ liệu theo thói quen scripting tốt.

### Có cần dấu `$` trước tên biến trong biểu thức không?

Trên các shell phổ biến, cả hai cách thường hợp lệ khi `count` đã được khởi tạo bằng số nguyên:

```sh
count=6
a=$((count + 1))
b=$(($count + 1))

printf 'a=%s; b=%s\n' "$a" "$b"
```

Kết quả là `a=7; b=7`.

Với ví dụ dùng số nguyên đã được kiểm tra, viết `count + 1` thường ngắn gọn và dễ đọc hơn. Không nên sử dụng sự linh hoạt này làm lý do bỏ qua **kiểm tra giá trị biến do bên ngoài cung cấp**: một chuỗi không phải số hoặc biểu thức bị cài vào biến có thể gây lỗi hay hành vi không mong muốn, đặc biệt trong Bash.

### Khởi tạo trước khi tính

Không nên trông chờ shell tự quyết định một biến chưa gán sẽ mang giá trị số nào. Tùy shell và chế độ `set -u`, việc tham chiếu có thể tạo lỗi; với Bash thông thường, biến chưa gán có thể được hiểu như `0` trong một số biểu thức, dẫn đến **che giấu lỗi cấu hình**.

```sh
count=0
count=$((count + 1))
printf 'Count=%s\n' "$count"
```

Khởi tạo tường minh bằng `0` thể hiện rõ ý định và tránh phụ thuộc vào hành vi của biến chưa gán.

## 7. So sánh và logic trong biểu thức số học

Các biểu thức số học theo kiểu C có toán tử so sánh và logic, thường dùng kết quả **`1` cho đúng, `0` cho sai**:

| Toán tử | Ý nghĩa | Ví dụ | Kết quả |
| --- | --- | --- | --- |
| `>` | Lớn hơn | `$((5 > 3))` | `1` |
| `<` | Nhỏ hơn | `$((5 < 3))` | `0` |
| `>=` | Lớn hơn hoặc bằng | `$((5 >= 5))` | `1` |
| `<=` | Nhỏ hơn hoặc bằng | `$((3 <= 5))` | `1` |
| `==` | Bằng trong biểu thức số học | `$((3 == 3))` | `1` |
| `!=` | Khác | `$((3 != 3))` | `0` |
| `&&` | Và logic | `$((1 && 0))` | `0` |
| `||` | Hoặc logic | `$((1 || 0))` | `1` |
| `!` | Phủ định logic | `$((!0))` | `1` |

Ví dụ:

```sh
current=7
limit=10
within_limit=$((current < limit))

printf 'Within limit (1=yes, 0=no): %s\n' "$within_limit"
```

Kết quả là `1`. Để viết **điều kiện shell** cho người đọc dễ hiểu, cách sử dụng `test`/`[` thường phù hợp hơn:

```sh
if [ "$current" -lt "$limit" ]; then
    printf 'Con trong gioi han\n'
fi
```

**Cần phân biệt hai hệ quy ước:** Trong biểu thức số học, `0` có nghĩa *false* và số khác `0` có nghĩa *true*. Trong **mã thoát tiến trình**, `0` lại thường có nghĩa **thành công**. Đây không phải mâu thuẫn: một bên là **giá trị số bên trong biểu thức**, bên kia là **trạng thái kết thúc lệnh**.

## 8. Arithmetic expansion khác lệnh kiểm tra và lệnh số học của Bash

Trong shell script, ba dạng sau dễ bị nhầm:

```sh
# POSIX: mở rộng số học, tạo ra một giá trị dạng số.
result=$((2 + 3))
```

```sh
# POSIX: test là lệnh kiểm tra điều kiện.
if [ "$result" -gt 4 ]; then
    printf 'Lon hon 4\n'
fi
```

```bash
# Bash: arithmetic command riêng, không phải cú pháp POSIX sh.
result=5
(( result += 1 ))
```

Trong **Bash**, câu lệnh `(( expression ))` đánh giá biểu thức và đặt **exit status** là `0` nếu giá trị biểu thức khác `0`, ngược lại đặt status là `1`. Nó hữu ích trong điều kiện Bash nhưng không nên đặt vào script `#!/bin/sh` nếu cần tính tương thích POSIX.

### Cạm bẫy khi dùng `set -e` với `((...))`

```bash
#!/usr/bin/env bash
set -e

count=0
(( count++ ))  # Giá trị của biểu thức là giá trị cũ: 0
printf 'Dong nay co the khong duoc thuc thi\n'
```

Nếu Bash gặp câu lệnh trên như một **simple command** không thuộc các trường hợp loại trừ của `set -e`, `((count++))` trả exit status `1` vì giá trị biểu thức là `0`; shell có thể dừng trước dòng `printf`, dù biến `count` đã tăng. Hành vi `set -e` còn phụ thuộc ngữ cảnh lệnh, nên không nên diễn giải nó thành một cơ chế xử lý lỗi tổng quát đơn giản.

Cách dễ hiểu và tương thích POSIX hơn khi chỉ cần tăng số:

```sh
count=0
count=$((count + 1))
printf 'Count=%s\n' "$count"
```

Lệnh gán thành công có status thông thường là `0`, trong khi lỗi đánh giá số học vẫn cần được xử lý theo cách phù hợp với shell.

## 9. Cơ số: số bắt đầu bằng `0` có thể không phải hệ thập phân

Một rủi ro thường gặp trong Bash là **số có chữ số `0` ở đầu**. Trong biểu thức số học Bash:

| Biểu thức Bash | Ý nghĩa | Kết quả |
| --- | --- | --- |
| `$((10))` | Thập phân mười. | `10` |
| `$((010))` | Số bát phân (octal), tương đương thập phân tám. | `8` |
| `$((0x10))` | Số hexadecimal. | `16` |
| `$((2#1010))` | Cách viết riêng của Bash: nhị phân `1010`. | `10` |
| `$((10#08))` | Cách viết riêng của Bash: ép biểu diễn dương `08` ở cơ số 10. | `8` |
| `$((08))` | Không phải số bát phân hợp lệ. | Báo lỗi số học trong Bash. |

**Không mặc định `10#...` là cú pháp POSIX.** Cú pháp `base#number`, toán tử lũy thừa `**`, cùng nhiều cú pháp số học khác là tính năng riêng của Bash/ksh và không bảo đảm chạy với `/bin/sh` trên mọi máy.

### Vì sao dữ liệu biểu mẫu có thể gây lỗi?

Một ứng dụng có thể nhập `08` để biểu diễn tháng tám hoặc số lượng tám. Nếu đưa trực tiếp vào arithmetic expansion của Bash với ngữ nghĩa cơ số tự động, giá trị có thể làm phép tính lỗi:

```bash
raw='08'
# Không làm phép tính trực tiếp trên raw nếu chưa kiểm tra và chuẩn hóa.
```

Ngay cả giá trị `010` cũng có thể được hiểu là số `8` thay vì `10`. Khi nghiệp vụ xác định **thập phân**, nên xác minh chỉ có chữ số rồi chuẩn hóa đầu vào cho đúng quy tắc; không giả định chuỗi chữ số luôn là decimal.

## 10. Thực hành an toàn: chuẩn hóa số thập phân dương đầu vào

Ví dụ sau dùng cú pháp POSIX `sh`: chỉ chấp nhận một chuỗi **không rỗng**, gồm chữ số `0` đến `9`, dài tối đa 9 ký tự, rồi bỏ các chữ số `0` đầu trước khi tính. Giới hạn độ dài giúp ví dụ không vượt phạm vi số nguyên có dấu 32-bit khi cộng thêm `1`.

Lưu thành `decimal-demo.sh` rồi thử bằng `sh decimal-demo.sh 0008`:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: sh decimal-demo.sh NUMBER\n' >&2
    exit 2
fi

raw=$1

# Kiểm tra chuỗi là chữ số thập phân, không âm, không rỗng.
case "$raw" in
    ''|*[!0123456789]*)
        printf 'NUMBER phai gom cac chu so 0..9\n' >&2
        exit 2
        ;;
esac

# Giới hạn kích thước trước khi sử dụng phép tính.
if [ "${#raw}" -gt 9 ]; then
    printf 'NUMBER qua dai cho vi du nay\n' >&2
    exit 2
fi

# Bỏ tất cả chữ số 0 ở đầu.
number=$raw
while [ "${number#0}" != "$number" ]; do
    number=${number#0}
done

# Trường hợp dữ liệu toàn số 0.
[ -n "$number" ] || number=0

result=$((number + 1))
printf 'Input=%s; Decimal=%s; Next=%s\n' "$raw" "$number" "$result"
```

Ví dụ đầu ra:

```text
Input=0008; Decimal=8; Next=9
```

Các bước bảo vệ có mục đích rõ ràng:

1. `case` chặn đầu vào không phải chữ số: dấu âm, dấu cách, dấu `+`, ký tự shell hoặc đoạn biểu thức.
2. Giới hạn độ dài tránh nhiều trường hợp tràn số ở bài thực hành.
3. `${number#0}` chỉ xóa **một** số `0` đầu; vòng lặp xóa lần lượt để không đưa dạng `08` vào biểu thức.
4. Khi đầu vào toàn số `0`, biến sau vòng lặp rỗng nên được gán `0` tường minh.
5. Chỉ **sau khi chuẩn hóa**, `$((number + 1))` mới chạy.

Đây là mẫu minh họa cho số **không âm**. Nếu phải hỗ trợ số âm, số lớn hoặc số thực, cần mở rộng chính sách kiểm tra và chọn công cụ/kiểu số phù hợp. Không nên dùng bài mẫu này để nhận dữ liệu tài chính hoặc số nguyên không giới hạn.

### Bash có thể dùng `10#` nhưng vẫn cần kiểm tra

Trên Bash, khi đã xác nhận `raw` chỉ có chữ số dương và không rỗng, cách viết như `$((10#$raw))` có thể buộc diễn giải cơ số mười. Tuy nhiên, tiền tố đó **không tự giải quyết** dữ liệu âm, rỗng, vượt phạm vi hoặc bị cài biểu thức, và không phải POSIX. Với script cần chạy bằng `sh`, bước loại số `0` đầu trong ví dụ trên có tính tương thích tốt hơn.

## 11. Phép chia cho `0`, miền giá trị và lỗi tính toán

Trước khi dùng `/` hoặc `%`, phải kiểm tra mẫu số:

```sh
total=42
divisor=6

if [ "$divisor" -eq 0 ]; then
    printf 'Khong the chia cho 0\n' >&2
    exit 2
fi

quotient=$((total / divisor))
remainder=$((total % divisor))
printf 'Thuong=%s; Du=%s\n' "$quotient" "$remainder"
```

Kết quả:

```text
Thuong=7; Du=0
```

Ví dụ giả định `total` và `divisor` đã được khởi tạo bằng số nguyên hợp lệ. Nếu mẫu số đến từ người dùng, **phải kiểm tra cú pháp số trước** rồi mới dùng `-eq`, `/` hoặc `%`. Biểu thức chia cho `0` trong arithmetic expansion là lỗi của shell và có thể chấm dứt script tùy ngữ cảnh/trình thông dịch; không nên dùng phép tính lỗi như một cách thử nghiệm rồi mong script tiếp tục.

### Tràn số và giá trị quá lớn

POSIX không hứa mọi triển khai có kiểu số nguyên 64-bit và cũng không định nghĩa một quy tắc chung đủ để bạn dựa vào cho mọi trường hợp tràn số. Bash thường sử dụng số nguyên có độ rộng cố định và không tự chuyển sang số nguyên tùy ý lớn.

Nếu tính số lượng có thể vượt giới hạn, hãy chọn công cụ có miền giá trị phù hợp. Với tiền tệ hoặc tỷ lệ cần độ chính xác thập phân, cần xác định đơn vị, làm tròn và kiểu số thay vì chỉ áp dụng `$((...))` tùy tiện.

## 12. Kết hợp arithmetic expansion với vòng lặp

Một ứng dụng thực tế của số học là đếm số lần thực hiện công việc.

```sh
#!/bin/sh

attempt=0
max_attempts=3

while [ "$attempt" -lt "$max_attempts" ]; do
    attempt=$((attempt + 1))
    printf 'Lan thu %s tren %s\n' "$attempt" "$max_attempts"

    # Đây chỉ là bài thực hành in số thứ tự;
    # chưa gọi mạng hoặc thực hiện tác vụ cần retry.
done
```

Kết quả:

```text
Lan thu 1 tren 3
Lan thu 2 tren 3
Lan thu 3 tren 3
```

Quy trình:

- Hai biến được khởi tạo trước khi tính.
- `[ "$attempt" -lt "$max_attempts" ]` dùng `test` với toán tử so sánh số nguyên.
- `attempt=$((attempt + 1))` tăng số lần chạy, dùng cú pháp POSIX.
- `printf` in giá trị đã được quote.

**Không nhầm:** `$((...))` tính giá trị; nó không phải cú pháp điều kiện `while` và không tự lặp. Cấu trúc `while` chạy lệnh kiểm tra; mã thoát của lệnh kiểm tra quyết định việc tiếp tục.

## 13. Dùng số học trong tỷ lệ phần trăm và ngân sách nguyên

Giả sử một chương trình xử lý `18` trong tổng `24` tác vụ. Tỷ lệ phần trăm nguyên có thể tính như sau:

```sh
completed=18
total=24

if [ "$total" -le 0 ]; then
    printf 'Tong phai lon hon 0\n' >&2
    exit 2
fi

percent=$((completed * 100 / total))
printf 'Progress=%s%%\n' "$percent"
```

Kết quả là `Progress=75%`.

**Lưu ý phép làm tròn:** Số học nguyên bỏ phần lẻ. Nếu hoàn thành `1` trong `3` tác vụ, `1 * 100 / 3` thường cho `33`, không phải `33.333...`. Cách tính này chỉ phù hợp khi ứng dụng chấp nhận tỷ lệ **nguyên bị cắt phần lẻ**.

Để làm tròn số dương về số nguyên gần nhất bằng cách cộng nửa mẫu số trước khi chia, có thể dùng:

```sh
completed=1
total=3

# Chỉ áp dụng cho total > 0, completed >= 0 và tích không tràn.
rounded=$(((completed * 100 + total / 2) / total))
printf 'Rounded=%s%%\n' "$rounded"
```

Ví dụ cho `33`. Đây là mẹo xử lý **số không âm** có điều kiện; với số âm, quy tắc làm tròn khác và cần xác định rõ trước khi viết biểu thức.

Cũng phải cân nhắc tràn số trong `completed * 100` nếu số lượng rất lớn: đổi thứ tự phép tính có thể giảm một rủi ro nhưng cũng thay đổi sai số. Đối với báo cáo quan trọng, dùng ngôn ngữ/thư viện số học phù hợp và kiểm thử với dữ liệu biên.

## 14. Arithmetic expansion và quoting

Kết quả `$((...))` là một giá trị số nguyên được thay vào câu lệnh. Đặt nó trong nháy kép thường là thói quen nhất quán khi truyền dữ liệu cho lệnh:

```sh
count=4
printf 'Count=%s\n' "$((count + 1))"
```

Với các giá trị số nguyên đơn giản, kết quả arithmetic expansion không tạo ra tên tệp glob hoặc chuỗi có khoảng trắng như một biến văn bản tùy ý. Nhưng dùng nháy kép làm rõ mục đích: **đây là một đối số**.

Nháy đơn chặn arithmetic expansion:

```sh
printf '%s\n' '$((2 + 3))'
printf '%s\n' "$((2 + 3))"
```

Kết quả:

```text
$((2 + 3))
5
```

Tương tự, arithmetic expansion có thể xuất hiện trong một phép gán hoặc trong đối số của công cụ:

```sh
a=3
b=5
sum=$((a + b))
printf '%s\n' "$sum"
```

Đừng ghép biểu thức từ dữ liệu không tin cậy rồi yêu cầu shell đánh giá lại nó như mã lệnh. Quoting bảo vệ ranh giới đối số **ở lớp gọi lệnh**, không biến một biểu thức số học chưa được xác minh thành dữ liệu hợp lệ.

## 15. Quan hệ với `expr`, `test` và các công cụ khác

Trước khi cú pháp `$((...))` được dùng rộng rãi, shell script thường dùng tiện ích `expr`:

```sh
expr 2 + 3
expr 2 \* 3
```

`expr` thường là một công cụ riêng có cú pháp toán tử và cách xử lý tham số khác arithmetic expansion. Dấu `*` được escape trong ví dụ để tránh shell dùng nó như glob. **Mã thoát `expr` có thể là `1` khi biểu thức được tính ra giá trị bằng `0` hoặc chuỗi rỗng**, không đồng nghĩa lỗi cú pháp. Vì vậy, đừng tự chuyển mọi ví dụ `$((...))` thành `expr` mà không xem khác biệt stdout và exit status.

| Nhu cầu | Cách tiếp cận |
| --- | --- |
| Cộng/trừ/nhân/chia nguyên ngay trong POSIX `sh` | `$((...))` |
| Kiểm tra điều kiện số nguyên trong `if` | `[ "$a" -lt "$b" ]` hoặc `test` |
| Bash script cần cú pháp số học riêng | `((...))`, `[[ ... ]]` hoặc mở rộng riêng của Bash, có ghi rõ Bash |
| Tính số thực/độ chính xác thập phân | `awk`, `bc` hoặc ngôn ngữ/thư viện số học thích hợp |
| Số nguyên vượt độ rộng số nguyên của shell | Công cụ/kiểu số có giới hạn rõ ràng, tùy bài toán |

### Mã thoát không phải kết quả số học

Ví dụ:

```sh
value=$((1 - 1))
printf 'Value=%s\n' "$value"
```

`value` bằng `0`; điều đó không có nghĩa phép gán đã thất bại. Trong Bash, **arithmetic command** `((1 - 1))` trả exit status `1` theo quy tắc riêng của nó; POSIX arithmetic expansion `$((1 - 1))` chỉ tạo ra giá trị `0` cho một phép gán hoặc đối số. Phân biệt **giá trị tính được** với **mã thoát của lệnh** là kỹ năng quan trọng khi viết script với `set -e` hoặc pipeline.

## 16. Bash có thêm gì ngoài số học POSIX?

Bash hỗ trợ một số toán tử và cú pháp thuận tiện riêng:

| Tính năng | Cú pháp Bash | Có nên dùng trong script `#!/bin/sh`? |
| --- | --- | --- |
| Lũy thừa | `$((2 ** 5))` | Không; `**` không phải phép toán số học POSIX phổ quát. |
| Tăng/giảm kiểu C | `((count++))`, `((--count))` | Không; cú pháp `((...))` và dạng tăng/giảm không tương thích mọi `sh`. |
| Lệnh kiểm tra số học | `if ((count > 0)); then ...` | Không; dùng `test` khi cần POSIX. |
| Cơ số tùy ý | `$((2#1010))`, `$((10#08))` | Không; là phần mở rộng của Bash. |
| Kiểm tra số học như biểu thức | `$((a > b))` | Các toán tử so sánh/logic có trong số học kiểu POSIX, nhưng vẫn cần kiểm tra đầu vào. |

Ví dụ Bash-only:

```bash
#!/usr/bin/env bash

count=3
power=$((2 ** count))
printf '2^%s=%s\n' "$count" "$power"
```

Kết quả là `2^3=8`. Nếu yêu cầu chạy bằng `/bin/sh`, cần viết lại theo những phép toán được POSIX hỗ trợ; không nên thay shebang thành `#!/bin/sh` rồi giả định mọi cú pháp Bash vẫn chạy.

### Dữ liệu biến bên trong số học Bash cần được xem là biểu thức có thể được diễn giải

Bash có cách đánh giá biến trong ngữ cảnh số học rộng hơn một phép chuyển đổi chuỗi số nguyên đơn giản. Do đó, dữ liệu đầu vào chưa kiểm tra có thể chứa chuỗi không phải số hoặc cú pháp khiến biểu thức không diễn ra như mong muốn. **Không coi `$((user_input))` là hàm parse số an toàn**.

Quy trình đúng là xác định miền dữ liệu (chẳng hạn số nguyên không âm với độ dài giới hạn), kiểm tra ký tự, chuẩn hóa cơ số rồi mới tính, như ví dụ ở mục 10. Không dùng `eval` để bù cho dữ liệu sai định dạng.

## 17. PowerShell: toán tử số học không dùng `$((...))`

PowerShell có ngôn ngữ biểu thức riêng, không dùng cú pháp POSIX arithmetic expansion để cộng số. Ví dụ:

```powershell
$count = 4
$next = $count + 1
Write-Output "Next: $next"
```

Kết quả là `Next: 5`. Trong PowerShell, biến thường có tiền tố `$` cả khi đứng trong biểu thức, và kiểu dữ liệu ảnh hưởng tới kết quả phép toán.

### Phép chia là khác biệt dễ gây lỗi

```powershell
Write-Output (7 / 2)
Write-Output ([math]::Truncate(7 / 2))
Write-Output ([math]::Pow(2, 3))
```

Kết quả thông dụng:

```text
3.5
3
8
```

`7 / 2` trong PowerShell tạo kết quả số thực `3.5`, khác phép chia số nguyên `$((7 / 2))` trong POSIX shell. `[math]::Truncate(...)` là một cách minh họa lấy phần nguyên hướng về `0` khi điều đó đúng với nhu cầu. Với dữ liệu số lớn, loại số và quy tắc chuyển kiểu còn quan trọng; hãy chọn phương pháp phù hợp với ứng dụng.

### So sánh trong PowerShell cũng khác

```powershell
$a = 3
$b = 5

if ($a -lt $b) {
    Write-Output 'a is smaller'
}
```

PowerShell dùng `-lt`, `-gt`, `-eq`... trong điều kiện thông thường. Không chép trực tiếp `[ "$a" -lt "$b" ]` của POSIX `sh` sang PowerShell hoặc dùng `(( ... ))` của Bash trong PowerShell.

| Bài toán | POSIX `sh` | PowerShell |
| --- | --- | --- |
| Cộng hai số | `sum=$((a + b))` | `$sum = $a + $b` |
| Chia `7` cho `2` | `$((7 / 2))` → `3` | `7 / 2` → `3.5` |
| Tăng biến | `count=$((count + 1))` | `$count += 1` |
| So sánh trong `if` | `[ "$a" -lt "$b" ]` | `if ($a -lt $b) { ... }` |
| Lũy thừa | Cần giải pháp phù hợp ngoài các toán tử POSIX cơ bản | `[math]::Pow(2, 3)` |

Khi viết script chạy trên nhiều hệ điều hành, trước hết phải chọn **shell thực thi script**. PowerShell trên Linux vẫn dùng **cú pháp PowerShell**, không tự trở thành cú pháp Bash chỉ vì đang chạy trên hệ Unix-like.

## 18. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `$((7 / 2))` cho `3`, không phải `3.5` | Số học nguyên. | Dùng công cụ/kiểu số thực khi cần số lẻ. |
| `08` gây lỗi số học trong Bash | Dấu `0` đầu khiến Bash diễn giải cơ số bát phân. | Kiểm tra đầu vào và chuẩn hóa sang decimal; chỉ dùng `10#` khi thực sự chạy Bash. |
| `((count++))` làm script Bash dừng với `set -e` | Arithmetic command trả status `1` khi giá trị biểu thức bằng `0`. | Dùng `count=$((count + 1))` cho phép gán rõ ràng. |
| Chia hoặc lấy dư với mẫu số `0` | Lỗi toán học trong arithmetic expansion. | Kiểm tra mẫu số trước khi tính. |
| Script `#!/bin/sh` báo lỗi với `(( ... ))` | Cú pháp arithmetic command thuộc Bash/ksh, không phải POSIX. | Dùng `x=$((x + 1))` và `[ ... ]`. |
| Biến sai tên vẫn cho kết quả khó hiểu | Biến chưa gán và cách diễn giải của shell có thể che lỗi. | Khởi tạo và kiểm tra biến trước khi dùng; cân nhắc `set -u` với hiểu biết phù hợp. |
| Giá trị số lớn cho kết quả sai | Tràn số do miền số nguyên hữu hạn. | Giới hạn dữ liệu và chọn công cụ số học khác. |
| Đầu vào `'1 + 2'` bị xử lý như biểu thức | Gán dữ liệu chưa kiểm tra vào ngữ cảnh số học. | Chỉ nhận định dạng số được phép, không đánh giá biểu thức của người dùng. |
| Đầu ra hiển thị `0` nhưng bước CI bị đánh dấu lỗi | Có thể do lệnh `expr` hoặc Bash `((...))` trả status `1`. | Phân biệt stdout, giá trị số học và mã thoát của lệnh. |

Một quy trình chẩn đoán đáng tin cậy là: **kiểm tra shell đang chạy → xem đầu vào và loại số → xác định phép chia/ngoặc/cơ số → kiểm tra mã thoát và stderr**. Không nên chuyển ngay sang lệnh phức tạp hơn nếu chỉ thiếu bước kiểm tra giá trị đầu vào.

## 19. Bài tập thực hành

### Bài 1 — Thứ tự ưu tiên

Dự đoán:

```sh
printf '%s\n' "$((4 + 2 * 3))"
printf '%s\n' "$(((4 + 2) * 3))"
```

**Đáp án:** `10` rồi `18`. Phép nhân ưu tiên hơn phép cộng; ngoặc nhóm thay đổi thứ tự.

### Bài 2 — Chia số nguyên

```sh
a=19
b=4
printf 'Q=%s R=%s\n' "$((a / b))" "$((a % b))"
```

**Đáp án:** `Q=4 R=3`. Đẳng thức `19 = 4 * 4 + 3` đúng với trường hợp hai số dương này.

### Bài 3 — Mở rộng số học hay chạy lệnh?

```sh
printf '<%s>\n' '$((3 + 2))'
printf '<%s>\n' "$((3 + 2))"
printf '<%s>\n' "$(printf 5)"
```

**Đáp án:** Lần lượt là `<$((3 + 2))>`, `<5>`, `<5>`. Dòng thứ hai là arithmetic expansion, dòng thứ ba là command substitution.

### Bài 4 — Sửa một vòng đếm cho POSIX `sh`

Một script dùng:

```bash
count=0
((count++))
```

**Hỏi:** Làm sao đổi sang cách tương thích POSIX mà không phụ thuộc exit status riêng của arithmetic command?

**Đáp án:**

```sh
count=0
count=$((count + 1))
```

### Bài 5 — Dữ liệu có số `0` đầu

**Hỏi:** Trong Bash, tại sao `$((010))` khác `$((10))`? Làm sao xử lý dữ liệu nhập `0008` để tính giá trị decimal đáng tin cậy trong script POSIX?

**Đáp án:** `010` là ký pháp bát phân (cho kết quả `8`) trong Bash. Với input `0008`, cần kiểm tra chỉ chứa chữ số, giới hạn kích thước, bỏ các số `0` đầu và tính trên giá trị `8`; có thể áp dụng script ở mục 10.

### Bài 6 — Phân biệt giá trị và exit status

**Hỏi:** Tại sao `x=$((1 - 1))` không mang cùng ý nghĩa mã thoát như câu lệnh Bash `((1 - 1))`?

**Đáp án:** Dạng đầu là phép gán bằng kết quả mở rộng số học `0`. Dạng sau là arithmetic **command** của Bash, có status `1` vì giá trị biểu thức bằng `0`.

### Bài 7 — Quy tắc chia trên các shell

**Hỏi:** Giá trị `7 / 2` được xử lý khác nhau như thế nào giữa POSIX arithmetic expansion và PowerShell?

**Đáp án:** POSIX shell thường cho số nguyên `3` qua `$((7 / 2))`; PowerShell cho số thực `3.5` qua `7 / 2`.

### Bài 8 — Thiết kế script an toàn

Một script nhận đối số `RETRIES` từ người dùng và muốn tăng lên `1`. Có người đề xuất:

```sh
result=$((RETRIES + 1))
```

**Hỏi:** Vì sao chưa thể xem đây là code an toàn nếu `RETRIES` chưa được kiểm tra?

**Đáp án:** Đầu vào có thể chưa gán, rỗng, chứa chữ hoặc biểu thức khác, bị hiểu ở cơ số không mong muốn hoặc vượt miền số nguyên. Nên xác định phạm vi cho phép, kiểm tra chữ số, chuẩn hóa và giới hạn kích thước, rồi mới tính.

## 20. Tổng kết

**Mở rộng số học `$((...))`** là cơ chế shell tính **biểu thức số nguyên** và thay vào vị trí cần dữ liệu. Nó khác `$(...)` (chạy lệnh lấy stdout), khác điều kiện `[ ... ]`/`test`, và khác câu lệnh arithmetic `((...))` riêng của Bash.

Khi dùng nó trong script, hãy nhớ các nguyên tắc:

- **Khởi tạo biến và kiểm tra dữ liệu đầu vào trước khi tính.**
- **Dùng ngoặc nhóm** để biểu diễn đúng thứ tự tính toán; chú ý `/` là phép chia nguyên.
- **Kiểm tra mẫu số khác `0`**, giới hạn kích thước số, chuẩn hóa các số `0` đầu để tránh lỗi cơ số.
- **Phân biệt giá trị tính toán với mã thoát** của lệnh, nhất là khi có `set -e`.
- **Chọn cú pháp theo shell**: POSIX `$((...))` dùng cho phép toán nguyên phổ biến; Bash có các mở rộng riêng; PowerShell dùng biểu thức và kiểu số khác.

Nắm chắc arithmetic expansion giúp bạn đếm vòng lặp, kiểm tra giới hạn, xử lý cấu hình, theo dõi tiến trình và tính toán trong pipeline một cách rõ ràng, có thể kiểm tra và an toàn hơn.
