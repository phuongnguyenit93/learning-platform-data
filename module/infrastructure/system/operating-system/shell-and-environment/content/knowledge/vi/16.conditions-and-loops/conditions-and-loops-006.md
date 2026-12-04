# Vòng lặp `while` hoặc `until`

Khi viết script shell, nhiều công việc không có sẵn số lần lặp cố định: đọc từng dòng từ file, chờ một dịch vụ sẵn sàng, lặp qua các tác vụ còn tồn đọng hoặc thử lại một bước có thể thất bại tạm thời. Hai cấu trúc **`while`** và **`until`** giúp mô tả những công việc như vậy. Chúng có cú pháp gần giống nhau nhưng **ngược nghĩa ở điều kiện dừng**; quan trọng hơn, trong Bash và POSIX shell, điều kiện của chúng là **mã thoát của một lệnh/danh sách lệnh**, không phải bắt buộc là giá trị boolean như trong nhiều ngôn ngữ khác.

Bài thuộc chương **Điều kiện và vòng lặp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Mục tiêu là nắm cú pháp và nguyên lý của `while`/`until`, cách kiểm soát vòng lặp và mã thoát, đọc stdin/file/pipe an toàn, xử lý đường dẫn và quoting, giới hạn retry để tránh vòng lặp vô hạn, cùng khác biệt giữa Bash, PowerShell và Windows CMD khi tự động hóa công việc.

## 1. So sánh nhanh `while` và `until`

- **`while condition; do ...; done`**: lặp **khi điều kiện thành công** (trạng thái `0`).
- **`until condition; do ...; done`**: lặp **khi điều kiện chưa thành công** (trạng thái **khác `0`**).
- Cả hai đều **kiểm tra điều kiện trước mỗi lượt**, bao gồm trước lượt đầu. Vì vậy, thân vòng lặp có thể **không chạy lần nào**.
- `condition` có thể là một lệnh, builtin test, hàm hoặc **danh sách lệnh**, chứ không chỉ một biểu thức số học.
- `do` mở đầu phần thân, `done` kết thúc vòng lặp.

```mermaid
flowchart TD
    A["Bắt đầu"] --> B["Chạy điều kiện và nhận exit status"]
    B --> C{"while: status = 0?<br/>until: status != 0?"}
    C -->|"Có"| D["Chạy thân vòng lặp"]
    D --> B
    C -->|"Không"| E["Kết thúc vòng lặp"]
```

| Câu hỏi | `while` | `until` |
| --- | --- | --- |
| Khi nào thực hiện thân? | Khi status điều kiện bằng `0`. | Khi status điều kiện khác `0`. |
| Khi nào dừng? | Khi điều kiện trả khác `0`. | Khi điều kiện trả `0`. |
| Dùng khi nào thuận ý? | “Trong khi còn dữ liệu / vẫn thỏa điều kiện”. | “Thử cho đến khi đạt trạng thái mong muốn”. |
| Thân có thể chạy `0` lượt? | Có. | Có. |
| Thuộc cú pháp Bash hay POSIX? | Có trong Bash và POSIX shell. | Có trong Bash và POSIX shell. |

**Nhớ quy tắc shell:** `0` tương đương **thành công/đúng** ở ngữ cảnh điều kiện. Giá trị khác `0` tương đương **không thành công/sai**, nhưng không tự cho biết đó là “điều kiện chưa đạt” hay “chương trình bị lỗi nghiêm trọng”.

## 2. Cú pháp chuẩn của shell

Cú pháp đa dòng:

```bash
while command_or_test; do
  # Các lệnh cần lặp
  :
done
```

Cú pháp của `until`:

```bash
until command_or_test; do
  # Các lệnh cần lặp
  :
done
```

Dấu `:` là builtin của shell trả trạng thái thành công, thường dùng làm thân rỗng trong ví dụ. Khi viết trên một dòng, cần phân cách các thành phần bằng dấu `;` hoặc newline:

```bash
while test 1 -eq 0; do printf 'never\n'; done
until test 1 -eq 1; do printf 'never\n'; done
```

Với hai ví dụ này, điều kiện dừng ngay trước lượt đầu nên không có dòng `never`.

### 2.1. Điều kiện có thể là cả một danh sách lệnh

Ví dụ:

```bash
while
  printf 'Check...\n'
  test -f './ready.flag'
do
  printf 'File ready.flag exists\n'
  break
done
```

Một danh sách lệnh ở vị trí điều kiện sẽ dùng **trạng thái của lệnh cuối trong danh sách** để quyết định có vào thân hay không. `printf` thành công không làm điều kiện thành công nếu `test -f` phía sau thất bại. Lưu ý `ready.flag` trong ví dụ chỉ là đường dẫn minh họa, không cần tạo file.

**Không viết `while $flag`** với ý nghĩ shell sẽ diễn giải chuỗi `"true"` hoặc `"false"` thành boolean. Trong Bash, chuỗi sau mở rộng có thể trở thành **tên một chương trình** được gọi. Nếu chỉ muốn so sánh dữ liệu, sử dụng `test`, `[ ... ]`, `[[ ... ]]` hoặc phép so sánh số học phù hợp.

## 3. Vòng `while` với bộ đếm giới hạn

Bắt đầu từ một ví dụ không đọc/ghi file:

```bash
count=1

while (( count <= 5 )); do
  printf 'Lan %s\n' "$count"
  count=$((count + 1))
done

printf 'Ket thuc voi count=%s\n' "$count"
```

Kết quả:

```text
Lan 1
Lan 2
Lan 3
Lan 4
Lan 5
Ket thuc voi count=6
```

Giải thích trình tự:

1. Gán `count=1`.
2. `(( count <= 5 ))` trả thành công vì điều kiện số học đúng.
3. Chạy thân, in giá trị và tăng `count` lên một.
4. Quay lại kiểm tra điều kiện **trước lượt tiếp theo**.
5. Khi `count=6`, so sánh sai, vòng lặp kết thúc.

`(( ... ))` và `$(( ... ))` **khác nhau**:

- `(( expression ))` là **lệnh số học Bash**, trạng thái `0` nếu giá trị biểu thức khác `0`, ngược lại `1`.
- `$(( expression ))` là **mở rộng số học**, tạo giá trị để gán hoặc truyền làm dữ liệu.

Vì thế `count=$((count + 1))` là mẫu tăng bộ đếm dễ kiểm soát.

### 3.1. Cú pháp tương thích POSIX `sh`

POSIX `sh` không có lệnh `(( ... ))` theo cú pháp Bash, nhưng có `test`/`[ ... ]` và mở rộng số học `$(( ... ))`:

```sh
count=1

while [ "$count" -le 5 ]; do
  printf 'Lan %s\n' "$count"
  count=$((count + 1))
done
```

Với `[` là một lệnh, **phải có khoảng trắng** sau `[` và trước `]`. `-le` là toán tử so sánh số nguyên (*less than or equal*). Trong các ngữ cảnh shell đơn giản, quoting `"$count"` giúp giữ nguyên một đối số sau mở rộng biến.

Không bê nguyên `[[ ... ]]`, mảng Bash, `read -d` hay `(( ... ))` vào một script khai báo `#!/bin/sh` nếu chưa kiểm tra shell đích.

### 3.2. Điều kiện chuỗi và số không giống nhau

Trong Bash:

```bash
value='10'

if [[ $value == 10 ]]; then
  printf 'Bang chuoi "10"\n'
fi

if [[ $value =~ ^[0-9]+$ ]] && (( value > 5 )); then
  printf 'La chuoi chu so va so lon hon 5\n'
fi
```

`[[ $value == 10 ]]` là so sánh chuỗi; `(( value > 5 ))` là so sánh số học. Với đầu vào người dùng, **kiểm tra định dạng số trước khi đưa vào phép toán số học**, vì cú pháp hoặc giá trị số quá lớn có thể gây lỗi/hiểu không đúng. Một chuỗi có `*` trong phần dữ liệu cũng không nên được xem là mẫu glob ngoài chủ đích.

## 4. `until`: làm việc cho tới khi điều kiện thành công

`until` đặc biệt phù hợp để diễn đạt: **“cứ thực hiện bước tiếp theo khi mục tiêu chưa đạt”**.

Ví dụ mô phỏng một công việc sẵn sàng sau ba lượt, không cần mạng hay file:

```bash
attempt=0

ready() {
  (( attempt >= 3 ))
}

until ready; do
  attempt=$((attempt + 1))
  printf 'Chua san sang: lan %s\n' "$attempt"
done

printf 'San sang sau %s lan\n' "$attempt"
```

Ở những lần kiểm tra đầu, `ready` trả `1` (chưa đạt) nên **thân `until` chạy**. Khi `attempt=3`, hàm trả `0`, `until` dừng.

Một cách viết tương đương với `while`:

```bash
attempt=0

while ! (( attempt >= 3 )); do
  attempt=$((attempt + 1))
done
```

Sự tương đương ở đây nói về **điều kiện vào thân**, không có nghĩa người viết nên thay mọi `until` bằng `while ! ...`. Chọn cấu trúc diễn đạt ý định rõ nhất.

### 4.1. `until` không tự giới hạn số lần thử

Đoạn sau có nguy cơ chạy mãi:

```bash
# KHONG CHAY khi chua biet dieu kien co the thanh cong
until some_service_is_ready; do
  sleep 1
done
```

Nếu tên lệnh không tồn tại hoặc dịch vụ không bao giờ sẵn sàng, điều kiện có thể liên tục trả nonzero. Vòng lặp tiếp diễn vô thời hạn, gây tiêu tốn thời gian và tài nguyên.

Khi thử lại một tác vụ thực, hãy đặt **giới hạn số lượt hoặc deadline**, cùng chính sách phân loại lỗi trước khi retry. Với yêu cầu cao, cần thêm timeout cho **chính lệnh kiểm tra**: deadline của vòng lặp không ngắt một lời gọi bị kẹt nếu lời gọi ấy không có timeout riêng.

## 5. Khác biệt quan trọng: trạng thái không thành công có thể là lỗi

Với `until command`, mọi mã khác `0` đều khiến thân chạy. Nhưng đối với chương trình đích, không phải mã nào cũng có nghĩa “chưa sẵn sàng, thử lại được”.

Ví dụ một lệnh kiểm tra kết nối có thể trả:

- `0`: điều kiện sẵn sàng.
- `1`: chưa sẵn sàng, có thể thử lại.
- `2`: cấu hình sai; thử lại vô ích.
- `127`: shell không tìm thấy lệnh.

Các mã là **hợp đồng ví dụ** của `check_ready`, không phải quy tắc chung của mọi công cụ. Nếu chỉ dùng `until check_ready; do sleep 1; done`, một lỗi cấu hình hoặc lệnh không tồn tại cũng có thể dẫn đến vòng lặp vô hạn.

### 5.1. Ví dụ `until` có phân loại mã thoát và số lượt tối đa

Khung Bash:

```bash
#!/usr/bin/env bash

max_attempts=5
attempt=1

until check_ready; do
  status=$?

  case $status in
    1)
      printf 'Chua ready (lan %s/%s)\n' \
        "$attempt" "$max_attempts" >&2
      ;;
    *)
      printf 'Loi khong the thu lai: %s\n' "$status" >&2
      exit "$status"
      ;;
  esac

  if (( attempt >= max_attempts )); then
    printf 'Het so lan thu\n' >&2
    exit 1
  fi

  sleep 1
  attempt=$((attempt + 1))
done

printf 'Check ready thanh cong\n'
```

**`check_ready` là tên giả định**, phải thay bằng một chương trình/hàm thật có hợp đồng status như mô tả. Không chạy nguyên ví dụ khi chưa định nghĩa `check_ready`: trong Bash, lệnh thiếu có thể trả `127` và vào nhánh lỗi không retry.

Lưu ý có thể có `max_attempts` lần kiểm tra, nhưng chỉ `max_attempts - 1` khoảng chờ trước khi vòng lặp dừng hoặc thành công; không ngủ thêm khi đã hết lượt. Việc `sleep 1` thành công cũng cần được đánh giá nếu đây là job nghiêm ngặt; đừng cho rằng mọi lệnh phụ đều không thể lỗi.

### 5.2. `!` đảo trạng thái và có thể làm mất mã gốc

Trong Bash:

```bash
if ! check_ready; then
  printf 'Status da bi dao: %s\n' "$?"
fi
```

Trong nhánh này, `$?` là trạng thái của **kết quả sau khi `!` đảo**, thường là `0`, chứ không phải mã lỗi gốc của `check_ready`.

`until check_ready; do status=$?; ...; done` thuận tiện khi muốn thu **status nguyên gốc của lần kiểm tra thất bại** ngay đầu thân. Một cách khác là viết `if check_ready; then ... else status=$?; ... fi` để kiểm soát rõ ràng.

## 6. Đọc file theo dòng với `while read`

Một nhu cầu điển hình: xử lý lần lượt các dòng của tệp log, không cần đưa cả file vào bộ nhớ.

```bash
input_file='./events.log'

while IFS= read -r line; do
  printf 'Dong: [%s]\n' "$line"
done < "$input_file"
```

Các thành phần quan trọng:

- `done < "$input_file"` mở file làm **stdin của toàn vòng lặp**.
- `IFS=` ngăn `read` tự bỏ khoảng trắng ở đầu/cuối dòng theo quy tắc tách trường.
- `read -r` giữ nguyên dấu backslash thay vì coi nó là escape.
- `line` là biến Bash chứa dòng vừa đọc, không bao gồm newline kết thúc.
- `"$line"` giữ toàn bộ giá trị **một đối số**, kể cả khi chứa dấu cách hoặc `*`.

Ví dụ giả định `events.log` tồn tại và đọc được. Không dùng `for line in $(cat "$input_file")`: command substitution và word splitting sẽ làm hỏng khoảng trắng, tab và ranh giới dòng.

### 6.1. EOF là trạng thái không thành công *được mong đợi*

`read` trả `0` khi đọc đủ một dòng theo delimiter; đến **EOF**, nó trả trạng thái khác `0`. Trong điều kiện của `while`, đây là cơ chế dừng bình thường, **không phải lỗi khiến `set -e` lập tức kết thúc toàn script**.

Đầu vào có thể kết thúc bằng newline hoặc không. Nếu dòng cuối **không có newline**, `read` có thể gán dữ liệu vào `line` nhưng trả false. Mẫu thông dụng để vẫn xử lý dữ liệu đó:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Dong: [%s]\n' "$line"
done < "$input_file"
```

Điều kiện phía sau `||` kiểm tra có dữ liệu còn lại được đặt vào `line` hay không. Mẫu này dành cho **văn bản theo dòng**, không phải parser phát hiện mọi lỗi đọc: một lỗi I/O có thể không được phân biệt rõ với EOF.

### 6.2. Tệp CRLF và dữ liệu chứa NUL

Với tệp văn bản Windows dùng CRLF (`\r\n`), Bash `read -r` thường bỏ delimiter LF nhưng **giữ `\r`** ở cuối biến. Nếu dữ liệu được quy định là text CRLF, bạn có thể chuẩn hóa có chủ đích; nhưng **không âm thầm xóa `\r`** khi ký tự đó có thể là dữ liệu hợp lệ.

Với luồng bản ghi phân cách NUL, `read` theo dòng là sai giao thức. Bash có:

```bash
printf 'A\0B\0' |
  while IFS= read -r -d '' item; do
    printf 'Record=[%s]\n' "$item"
  done
```

Trong Bash, `-d ''` khiến `read` dùng **NUL** làm dấu kết thúc bản ghi. Biến Bash giữ **từng record không có NUL nội bộ**; nó không giữ một chuỗi chứa byte NUL. Tùy chọn `-d` thuộc Bash, không phải tính năng của mọi POSIX `sh`.

### 6.3. Không trộn stderr vào luồng dữ liệu

Nếu producer xuất bản ghi văn bản hoặc NUL tới stdin của vòng lặp, **đừng tự ý dùng `2>&1`** để trộn thông báo lỗi vào dữ liệu; vòng lặp có thể xử lý dòng lỗi như một record bình thường.

```bash
# Dung khi can doc stdout du lieu; stderr van tach rieng
producer |
  while IFS= read -r line; do
    printf 'Data: [%s]\n' "$line"
  done
```

`producer` là tên giữ chỗ. Nếu muốn lưu log lỗi, chuyển stderr tới một kênh/tệp riêng. Trong CI, luôn phân biệt **dữ liệu**, **diagnostics** và **mã thoát**.

## 7. File descriptor và phạm vi biến: vì sao `count` không đổi sau pipe?

Trong Bash, các thành phần pipeline thường được thực thi trong môi trường subshell. Do đó biến được cập nhật **bên trong vòng lặp nhận dữ liệu từ pipe** có thể không quay lại Bash gọi.

```bash
count=0

printf 'A\nB\nC\n' |
  while IFS= read -r item; do
    count=$((count + 1))
  done

printf 'Count outside: %s\n' "$count"
```

Trong Bash với cấu hình pipeline thông thường, kết quả bên ngoài là `0`, **không phải `3`**. Ba lượt lặp đã thực hiện, nhưng `count` được tăng trong môi trường của phần vòng lặp ở pipeline.

Có một số ngoại lệ cấu hình Bash như `lastpipe` khi job control phù hợp; vì vậy **đừng thiết kế script portable phụ thuộc vào khả năng biến trong pipeline “tình cờ” được giữ lại**.

### 7.1. Chuyển hướng trực tiếp từ tệp để giữ biến

```bash
count=0

while IFS= read -r item; do
  count=$((count + 1))
done < "$input_file"

printf 'Count: %s\n' "$count"
```

Vòng `while` không phải thành phần nhận pipe nên chạy trong môi trường shell hiện tại của script thông thường; `count` được cập nhật và dùng tiếp.

### 7.2. Bash process substitution: giữ biến, nhưng phải nghĩ tới mã lỗi nguồn

Nếu dữ liệu đến từ một producer:

```bash
count=0

while IFS= read -r item; do
  count=$((count + 1))
done < <(printf 'A\nB\nC\n')

printf 'Count: %s\n' "$count"
```

`<(...)` là **process substitution của Bash**. Vòng lặp được chạy trong Bash gọi, nên `count` thành `3`. Tuy nhiên, **trạng thái producer bên trong process substitution không tự trở thành trạng thái của vòng lặp**. Khi producer có thể thất bại, cần cách thu trạng thái riêng hoặc thiết kế khác.

Đừng kết luận dữ liệu đã được tạo đầy đủ chỉ vì vòng lặp kết thúc và `count` có một số dương.

### 7.3. Chú ý mã thoát của pipeline

Bash mặc định thường trả status **lệnh cuối của pipeline**. Nếu dùng:

```bash
find . -type f -print |
  while IFS= read -r line; do
    printf '%s\n' "$line"
  done
```

`find` có thể báo lỗi duyệt thư mục nhưng trạng thái của vòng lặp sau vẫn thành công, dẫn đến **che lỗi nguồn**.

Trong Bash, có thể cân nhắc:

```bash
(
  set -o pipefail

  if find . -type f -print |
     while IFS= read -r line; do
       printf '%s\n' "$line"
     done
  then
    printf 'Pipeline completed\n'
  else
    status=$?
    printf 'Pipeline failed: %s\n' "$status" >&2
  fi
)
```

`pipefail` khiến trạng thái tổng hợp phản ánh lỗi ở thành phần phía trước, nhưng không tự cho biết **từng mã** khi nhiều thành phần lỗi. Muốn giữ các mã riêng, Bash có `PIPESTATUS`, cần sao chép ngay sau pipeline. Trên POSIX `sh`, đừng mặc định có `pipefail` hoặc `PIPESTATUS`.

Đối với **danh sách tên tệp** có thể chứa newline, `find -print`/`read` theo dòng không phải lựa chọn đúng. Hãy dùng `find -print0` kết hợp `read -d ''`, `xargs -0` hoặc `find -exec`, tùy shell và công cụ hỗ trợ.

## 8. `break`, `continue` và vòng lặp lồng nhau

Hai builtin quan trọng:

- **`break`**: kết thúc vòng lặp hiện tại trước khi điều kiện dừng tự nhiên.
- **`continue`**: bỏ qua phần thân còn lại trong lượt này, quay lại bước kiểm tra điều kiện trước lượt kế tiếp.

Ví dụ có giới hạn:

```bash
number=0

while (( number < 8 )); do
  number=$((number + 1))

  if (( number == 3 )); then
    continue
  fi

  if (( number == 6 )); then
    break
  fi

  printf 'Value=%s\n' "$number"
done
```

Kết quả: `1`, `2`, `4`, `5`. Ở `3`, `continue` bỏ qua lệnh in; ở `6`, `break` kết thúc ngay.

**Dấu hiệu nguy hiểm:** nếu tăng bộ đếm đặt **sau** một lệnh `continue`, thì các lượt rơi vào nhánh `continue` có thể không tăng bộ đếm và lặp mãi. Đảm bảo biến quyết định điều kiện dừng được cập nhật trên mọi nhánh cần thiết.

### 8.1. `break 2` và `continue 2`

Bash và nhiều shell kiểu POSIX hỗ trợ đối số mức lồng cho `break`/`continue`; chi tiết khi vượt quá số vòng lồng phụ thuộc shell.

```bash
for group in A B; do
  index=1

  while (( index <= 4 )); do
    if [[ $group == B && $index -eq 2 ]]; then
      break 2
    fi

    printf '%s-%s\n' "$group" "$index"
    index=$((index + 1))
  done
done
```

`break 2` kết thúc **cả vòng `while` bên trong và vòng `for` bên ngoài**. Với `continue 2`, luồng điều khiển tiếp tục ở lượt kế tiếp của vòng ngoài, thay vì chỉ lặp lại `while` hiện tại.

Không dùng `break 2` trong code phức tạp khi người đọc không thể nhìn rõ hai cấp vòng lặp. Với logic nhiều nhánh, một hàm có `return` trạng thái rõ ràng đôi khi dễ bảo trì hơn.

## 9. `while true`, `until false` và vòng lặp chạy dài

Hai mẫu sau đều tạo vòng lặp vô hạn trừ khi có `break`, `return`, `exit`, tín hiệu hoặc một điều kiện dừng khác trong thân:

```bash
while true; do
  # Công việc chạy lặp
  break
done

until false; do
  # Công việc chạy lặp
  break
done
```

Trong Bash/POSIX shell, `true` trả `0` và `false` trả khác `0`. Vì thế `while true` và `until false` đều cho phép vào thân mỗi lần. Các câu lệnh ở trên chủ động `break` ngay để ví dụ không chạy vô hạn.

### 9.1. Vòng lặp dịch vụ cần điều kiện thoát và xử lý tín hiệu

Một worker dài hạn nên xác định:

1. **Điều kiện hoàn tất**: hết dữ liệu, đủ số lần thử, nhận yêu cầu dừng hoặc deadline.
2. **Khoảng nghỉ khi không có việc**: tránh vòng lặp bận chiếm CPU.
3. **Timeout cho thao tác bên trong**: vòng ngoài có deadline không bảo vệ được lệnh con mắc kẹt vĩnh viễn.
4. **Cách đóng file descriptor/kết nối**: tài nguyên mở ra trong mỗi lượt phải được giải phóng đúng lúc.
5. **Chính sách lỗi**: lỗi tạm thời có thể retry, lỗi cấu hình phải thoát, lỗi nghiệp vụ có thể ghi lại để xử lý sau.
6. **Kết quả cuối**: trả mã thoát phù hợp cho CI, service manager hoặc script caller.

Ví dụ polling có **giới hạn vòng lặp**, không gọi dịch vụ bên ngoài:

```bash
attempt=0
max_attempts=4

while (( attempt < max_attempts )); do
  attempt=$((attempt + 1))
  printf 'Polling turn %s/%s\n' "$attempt" "$max_attempts"

  if (( attempt == 3 )); then
    printf 'Simulated condition reached\n'
    break
  fi
done

if (( attempt >= max_attempts )); then
  printf 'No success after attempts\n' >&2
fi
```

Khi ứng dụng thật thực hiện polling qua mạng, cần giới hạn thời gian tổng, timeout kết nối và giới hạn tải để không làm quá tải dịch vụ.

### 9.2. Lệnh `sleep` và hủy công việc

```bash
while condition; do
  work
  sleep 1
done
```

Đây chỉ là mẫu cấu trúc, **không phải code chạy trực tiếp** khi `condition`/`work` chưa được định nghĩa. `sleep` giúp giới hạn tần suất vòng lặp; nó **không** giải quyết trường hợp `work` bị treo hoặc không bao giờ trả về. Ngoài ra, script nhận `SIGINT`/`SIGTERM` có thể cần dọn tài nguyên trước khi kết thúc, nhưng `trap` không chạy khi bị `SIGKILL`.

Không gộp dữ liệu nhạy cảm vào thông báo debug của một vòng lặp chạy lâu; những log lặp lại có thể vô tình tiết lộ token/đường dẫn bí mật và nhanh chóng đầy ổ đĩa.

## 10. `set -e` không thay thế xử lý lỗi trong vòng lặp

Trong Bash, `set -e` (*errexit*) có các **ngoại lệ theo ngữ cảnh**. Những lệnh dùng làm điều kiện cho `while`/`until` **không khiến shell thoát ngay vì status khác `0`**. Nếu không có ngoại lệ này, `while read` không thể dừng tự nhiên khi EOF và `until` không thể dùng nonzero làm tín hiệu “chưa đạt”.

Ví dụ:

```bash
bash -c '
  set -e
  attempt=0

  until (( attempt >= 2 )); do
    attempt=$((attempt + 1))
    printf "Attempt=%s\n" "$attempt"
  done

  printf "Finished\n"
'
```

Ở hai lần kiểm tra đầu, điều kiện số học trả `1`, nhưng vòng lặp vẫn chạy hợp lệ. Đây không phải `set -e` bị lỗi; điều kiện được **miễn trừ chủ đích**.

### 10.1. Lệnh lỗi ở thân vòng lặp có thể làm script thoát

```bash
bash -c '
  set -e
  count=0

  while (( count < 2 )); do
    count=$((count + 1))
    false
    printf "Unreachable\n"
  done
'
```

`false` là một lệnh đơn trong **thân**, không ở điều kiện điều khiển. Bash con thường thoát trước dòng `printf`.

Tuy nhiên, nếu toàn bộ một hàm chứa vòng lặp được gọi trong `if`, `&&` hoặc một ngữ cảnh **miễn trừ `errexit`**, một số lệnh lỗi bên trong hàm có thể **không làm dừng** như khi gọi hàm độc lập. Vì vậy, tại các bước cần thành công, nên kiểm tra mã ngay lập tức bằng `if command; then ... else status=$?; ... fi`.

### 10.2. Bẫy với `((counter++))`

Trong Bash, lệnh số học `(( expression ))` trả status `1` nếu **giá trị biểu thức bằng `0`**, dù không có lỗi tính toán.

```bash
bash -c '
  set -e
  counter=0

  while (( counter < 3 )); do
    ((counter++))
    printf "Counter=%s\n" "$counter"
  done
'
```

Trong lượt đầu, `((counter++))` làm `counter` tăng từ `0` lên `1`, nhưng **giá trị của biểu thức là `0` cũ**, nên status của lệnh là `1`. Khi ở thân vòng lặp dưới `set -e`, nó có thể làm script thoát ngoài dự kiến.

Cách tăng dễ dự đoán hơn:

```bash
counter=$((counter + 1))
```

Nếu chủ đích dùng `(( ... ))` làm điều kiện `while`/`if`, status `1` là tín hiệu boolean **đúng ngữ nghĩa**. Nhưng nếu chủ đích chỉ cập nhật biến, tránh dựa vào status của postfix increment.

### 10.3. `while` không tự phản ánh mọi lỗi của thân

Bash/POSIX shell định nghĩa trạng thái thoát của vòng `while`/`until` thường là **status của lệnh cuối trong thân của lượt cuối cùng được thực thi**, hoặc `0` nếu thân không được thực thi. Điều kiện cuối thất bại để kết thúc `while` **không nhất thiết làm cả vòng lặp trả nonzero**.

```bash
while false; do
  printf 'Never\n'
done

printf 'Loop status: %s\n' "$?"
```

`while` không thực hiện thân, nên status vòng lặp là `0` trong trường hợp thông thường. **Không dựa vào `$?` sau toàn vòng lặp để biết mọi lần kiểm tra/đọc dữ liệu đã thành công**.

Nếu mỗi lượt chạy một chương trình có thể lỗi, xử lý mã ngay tại lượt đó, lưu tổng hợp riêng hoặc dừng với mã cụ thể theo hợp đồng.

## 11. Dùng `while`/`until` để retry an toàn

Một thao tác thất bại không có nghĩa có thể retry: gọi lại lệnh ghi dữ liệu, gửi tiền, đặt hàng hoặc triển khai có thể tạo **tác động lặp**. Cần phân biệt:

- **Thử lại phép kiểm tra trạng thái** (*polling*): thường ít tác động nếu API kiểm tra là chỉ đọc.
- **Thử lại một hành động** (*retry*): cần biết hành động có *idempotent* hay cơ chế khóa/mã yêu cầu chống trùng không.
- **Không thử lại lỗi vĩnh viễn**: sai tham số, thiếu quyền, executable không tồn tại hoặc cấu hình không hợp lệ.
- **Giới hạn tần suất**: backoff, timeout và số lần thử tối đa giúp hệ thống phục hồi mà không bị quá tải.

### 11.1. Mẫu retry rõ mã lỗi hơn dùng `until` thuần

Đây là **khung kiến trúc**, trong đó `probe_service` là chương trình giả định có status `0` (ready), `1` (chưa ready) và các mã khác (lỗi không retry):

```bash
attempt=1
max_attempts=4
succeeded=false

while (( attempt <= max_attempts )); do
  if probe_service; then
    succeeded=true
    break
  else
    status=$?
    if (( status != 1 )); then
      printf 'Probe error: %s\n' "$status" >&2
      exit "$status"
    fi
  fi

  if (( attempt == max_attempts )); then
    break
  fi

  sleep 1
  attempt=$((attempt + 1))
done

if [[ $succeeded != true ]]; then
  printf 'Service not ready after %s attempts\n' "$max_attempts" >&2
  exit 1
fi

printf 'Service ready\n'
```

Lưu ý `probe_service` không phải builtin có sẵn. Để dùng thật, cần thay bằng lệnh đã xác minh và kiểm tra **hợp đồng mã thoát** của nó. Điểm then chốt là mọi lần thử phải phân biệt **chưa đạt có thể retry** với **lỗi nghiêm trọng cần dừng**.

### 11.2. Deadline và thời gian thực

Số lần thử không đồng nghĩa thời gian tối đa. Một phép kiểm tra đơn lẻ có thể tốn nhiều giây hoặc bị treo. Muốn giới hạn thời gian thật:

1. Áp timeout **cho từng lần gọi** theo công cụ/API của chương trình.
2. Theo dõi **deadline** của toàn quy trình bằng đồng hồ phù hợp.
3. Ngừng gửi yêu cầu mới sau deadline.
4. Nếu đã khởi chạy tiến trình con, quản lý việc dừng/chờ dọn tài nguyên đúng quyền và cơ chế hệ điều hành.

Không dùng `date` hoặc một so sánh chuỗi thời gian đơn giản như bằng chứng chính xác cho mọi hệ khi có thay đổi đồng hồ hệ thống; với timeout nghiêm ngặt, API đồng hồ đơn điệu và công cụ quản lý tiến trình thường phù hợp hơn.

## 12. Vòng lặp xử lý file thực tế: đếm dòng lỗi

Ví dụ script Bash hoàn chỉnh **chỉ đọc một file văn bản** và đếm các dòng bắt đầu bằng `ERROR:`. Để minh họa lỗi đầu vào, script kiểm tra số đối số và khả năng đọc trước khi chạy. Tệp vẫn có thể thay đổi giữa lúc kiểm tra và mở, vì vậy không coi các phép kiểm tra này là sandbox.

```bash
#!/usr/bin/env bash

usage() {
  printf 'Usage: %s <log-file>\n' "$0" >&2
}

if (( $# != 1 )); then
  usage
  exit 2
fi

log_file=$1

if [[ ! -f $log_file || ! -r $log_file ]]; then
  printf 'Not a readable regular file: %s\n' "$log_file" >&2
  exit 2
fi

line_count=0
error_count=0

if ! exec {log_fd}< "$log_file"; then
  printf 'Cannot open log: %s\n' "$log_file" >&2
  exit 2
fi

while IFS= read -r -u "$log_fd" line || [[ -n $line ]]; do
  line_count=$((line_count + 1))

  case $line in
    ERROR:*)
      error_count=$((error_count + 1))
      ;;
  esac
done

exec {log_fd}<&-

printf 'Lines=%s Errors=%s\n' "$line_count" "$error_count"
```

Những điểm đáng chú ý:

1. `"$log_file"` luôn được quote ở nơi dùng như đối số đường dẫn, để tên có dấu cách vẫn nguyên vẹn.
2. `exec {log_fd}< "$log_file"` yêu cầu Bash **cấp một descriptor** để đọc; nó không ghi/truncate file. Đóng bằng `exec {log_fd}<&-` sau khi đọc.
3. `read -u "$log_fd"` là **tính năng Bash**; POSIX `sh` không có cú pháp này.
4. Biến `line_count` và `error_count` được cập nhật trong **shell chính của script**, không phải một nhánh pipeline chạy subshell.
5. `read -r` + `IFS=` giữ khoảng trắng và backslash; nhánh `|| [[ -n $line ]]` cho phép xử lý dòng cuối thiếu newline.
6. `case $line in ERROR:*)` là **mẫu shell**, không phải regex; nó chỉ kiểm tra tiền tố dòng.
7. `exec {log_fd}<&-` chủ động đóng FD; trong code sản xuất cần xử lý thêm tình huống lỗi I/O giữa chừng và yêu cầu xác nhận dữ liệu đầy đủ.
8. Các phép kiểm tra `-f`, `-r` là kiểm tra ban đầu, không ngăn được thay đổi file hoặc symlink race trước/lúc đọc.

Ví dụ này thích hợp học cú pháp, **không phải bộ đọc log bảo đảm tính toàn vẹn**. Nếu cần phát hiện chính xác lỗi đọc giữa chừng, xử lý encoding hoặc file rất lớn, có thể cần API stream của ngôn ngữ lập trình phù hợp và cơ chế kiểm tra dữ liệu đầu vào rõ hơn.

## 13. PowerShell: `while`, `do ... while` và `do ... until`

PowerShell cũng có `while`, nhưng điều kiện được đánh giá theo **ngữ nghĩa biểu thức/giá trị của PowerShell**, không dựa mặc định vào exit status của lệnh như Bash.

### 13.1. `while` trong PowerShell

```powershell
$count = 1

while ($count -le 5) {
    "Lan $count"
    $count++
}
```

Điều kiện `$count -le 5` là phép so sánh boolean; thân được thực hiện cho tới khi biểu thức sai. Các toán tử PowerShell như `-eq`, `-ne`, `-lt`, `-le`, `-gt`, `-ge`, `-and`, `-or` khác ký hiệu kiểm tra chuỗi/số trong Bash.

### 13.2. PowerShell có `do ... until`, còn Bash có `until` kiểm tra trước

```powershell
$count = 0

do {
    $count++
    "Lan $count"
} until ($count -ge 3)
```

PowerShell `do { ... } until (condition)` **chạy thân trước, kiểm tra sau**, nên **ít nhất một lượt** luôn diễn ra. Bash `until condition; do ...; done` **kiểm tra trước**, nên có thể không có lượt nào.

Bảng so sánh:

| Cấu trúc | Khi kiểm tra điều kiện? | Điều kiện để tiếp tục |
| --- | --- | --- |
| Bash `while condition; do ...; done` | **Trước** thân. | Status điều kiện là `0`. |
| Bash `until condition; do ...; done` | **Trước** thân. | Status điều kiện khác `0`. |
| PowerShell `while (expr) { ... }` | **Trước** thân. | Biểu thức được coi là true. |
| PowerShell `do { ... } while (expr)` | **Sau** thân. | Biểu thức được coi là true. |
| PowerShell `do { ... } until (expr)` | **Sau** thân. | Biểu thức được coi là false. |

Do đó, khi chuyển script từ Bash sang PowerShell, không được thay từ khóa `until` một cách máy móc mà bỏ qua sự khác biệt về **thời điểm kiểm tra điều kiện**.

### 13.3. Không dùng `$LASTEXITCODE` như boolean mà không xác định ý nghĩa

PowerShell gọi native program bằng đường dẫn hay call operator `&` có thể đặt **`$LASTEXITCODE`**. Giá trị `0` thường là thành công, nhưng trong một biểu thức boolean PowerShell, số nguyên `0` lại được coi là **false**.

Ví dụ:

```powershell
& cmd.exe /d /c 'exit /b 7'
$nativeCode = $LASTEXITCODE

if ($nativeCode -ne 0) {
    "Native command failed: $nativeCode"
}
```

Ví dụ dành cho Windows có `cmd.exe`. Điều kiện **`$nativeCode -ne 0`** làm rõ ý định kiểm tra lỗi. Đừng viết `while ($LASTEXITCODE) { ... }` rồi mong nó có nghĩa “tiếp tục khi native thành công” như `while command` của Bash.

Ngoài ra, cmdlet PowerShell có **terminating** và **non-terminating error**; không phải mọi lỗi đều tạo `$LASTEXITCODE`. Với cmdlet, dùng `try/catch`, `-ErrorAction Stop` và kiểm tra kết quả/exception phù hợp.

### 13.4. Đọc văn bản dòng một trong PowerShell

PowerShell thường làm việc với **object pipeline**, ví dụ:

```powershell
Get-Content -LiteralPath '.\events.log' |
    ForEach-Object {
        "Line: [$_]"
    }
```

Ở đây `ForEach-Object` xử lý từng chuỗi do `Get-Content` phát ra; không cần mô phỏng chính xác Bash `while read` nếu mục tiêu chỉ là duyệt nội dung.

Nếu muốn dùng `while` để đọc file theo API .NET, có thể quản lý vòng đời stream:

```powershell
$reader = [System.IO.StreamReader]::new('.\events.log')

try {
    while ($null -ne ($line = $reader.ReadLine())) {
        "Line: [$line]"
    }
}
finally {
    $reader.Dispose()
}
```

`ReadLine()` trả `null` khi EOF; một **dòng rỗng** là chuỗi `''`, **không** phải EOF. Đây là lý do kiểm tra `$null -ne` thay vì chỉ `while ($line)`. Đường dẫn minh họa phải tồn tại và đọc được; nếu mở file thất bại, constructor ném exception. `try/finally` đảm bảo `Dispose()` được gọi sau khi khởi tạo thành công, kể cả khi quá trình xử lý gặp lỗi thông thường.

## 14. Windows CMD: không có `while`/`until` builtin cùng cú pháp

`cmd.exe` không có cặp cấu trúc `while`/`until` tương đương Bash. Để lặp có giới hạn, batch script thường dùng `for /L`; để lặp theo điều kiện biến động, có thể dùng **nhãn và `goto`**, nhưng dễ mắc lỗi mở rộng biến sớm.

### 14.1. Dùng `for /L` khi biết số lượt

Trong file `.bat` hoặc `.cmd`:

```bat
@echo off
for /L %%I in (1,1,5) do echo Lan %%I
```

Cú pháp `(1,1,5)` là (bắt đầu, bước nhảy, kết thúc). Khi gõ trực tiếp tại prompt CMD, thường dùng **`%I`** thay vì **`%%I`** trong file batch.

`for /L` là lựa chọn dễ hiểu cho bộ đếm có giới hạn, nhưng không thay thế trực tiếp vòng `while` chờ một sự kiện có thể đến ở thời điểm bất kỳ.

### 14.2. Mô phỏng `while` bằng label và `goto`

Ví dụ batch có giới hạn ba lượt:

```bat
@echo off
setlocal EnableDelayedExpansion

set /a count=1

:loop
if !count! GTR 3 goto done

echo Lan !count!
set /a count+=1
goto loop

:done
endlocal
```

- `if !count! GTR 3 goto done`: kiểm tra điều kiện dừng.
- `set /a count+=1`: tăng biến số học.
- `goto loop`: lặp lại.
- `setlocal EnableDelayedExpansion`: cho phép đọc giá trị cập nhật `!count!` trong những ngữ cảnh lặp/khối cần thiết.

Trong CMD, `%VAR%` có thể bị **mở rộng sớm** khi parser đọc cả khối ngoặc, nên không thể bê nguyên cách tăng biến của Bash vào batch. Đồng thời, delayed expansion có thể làm biến đổi dữ liệu chứa dấu `!`, vì vậy ví dụ này chỉ dùng **biến đếm số**, không áp dụng mù quáng cho tên file hoặc dữ liệu chưa tin cậy.

### 14.3. Kiểm tra mã thoát trong batch

Một chương trình native có thể đặt `ERRORLEVEL`. Trong CMD:

```bat
some_program.exe
if errorlevel 1 (
    echo Program failed 1>&2
    exit /b 1
)
```

`some_program.exe` là placeholder, không chạy nguyên nếu không có executable tương ứng. `if errorlevel 1` có nghĩa **mã thoát lớn hơn hoặc bằng 1**, không phải “bằng đúng 1”. Để phân loại chi tiết, cần thiết kế điều kiện theo thứ tự và quy tắc `%ERRORLEVEL%`/delayed expansion phù hợp.

CMD không có cơ chế `until` tự kiểm tra mã thoát lệnh theo cú pháp Bash; nếu cần polling phức tạp, PowerShell hoặc ngôn ngữ scripting có API tiến trình/timeout rõ ràng thường dễ bảo trì hơn.

## 15. Những lỗi thực tế khi dùng `while`/`until`

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `while condition` nhưng điều kiện trả `1` khi muốn tiếp tục | Vòng lặp không chạy hoặc dừng sớm. | Xác định rõ **0=true** của shell; dùng `until` nếu muốn lặp khi chưa thành công. |
| `until command` và không giới hạn lượt | Chạy vô hạn khi dịch vụ không thể sẵn sàng. | Giới hạn attempts/deadline, timeout từng lượt, phân loại lỗi. |
| Quên tăng bộ đếm trước `continue` | Một nhánh lặp mãi. | Cập nhật biến trạng thái trên mọi nhánh liên quan. |
| `((counter++))` dưới `set -e` | Exit ngoài ý muốn ở giá trị cũ `0`. | Dùng `counter=$((counter+1))` cho phép gán. |
| `while read` không có `IFS=`, `-r` | Mất khoảng trắng đầu/cuối hoặc xử lý sai backslash. | `while IFS= read -r line`. |
| Dòng cuối không có newline | Mất đoạn cuối. | `read ... || [[ -n $line ]]` theo hợp đồng văn bản. |
| `producer | while ...` và cần biến bên ngoài | Biến cập nhật trong subshell không quay về caller. | Dùng input redirection hoặc kiến trúc thu kết quả rõ ràng. |
| `find -print` đọc theo dòng cho pathname | Tên có newline bị tách thành nhiều bản ghi. | Dùng NUL-delimited hoặc `find -exec` khi thao tác tên file. |
| Chỉ nhìn status của vòng lặp | Bỏ sót lỗi I/O của producer hoặc bước bên trong. | `pipefail`/`PIPESTATUS`/`if`/`wait` tùy cấu trúc. |
| Gộp stderr vào dữ liệu | Dòng lỗi bị xử lý như dữ liệu. | Giữ stderr riêng; dùng log lỗi thích hợp. |
| Xử lý PowerShell như Bash | Sai điều kiện dừng và sai kiểu boolean. | So sánh rõ `-eq`, `-ne`, phân biệt `do ... until`. |
| Dùng CMD `%VAR%` trong khối lặp không đúng | Đọc giá trị cũ do expansion sớm. | Quản lý delayed expansion thận trọng. |
| Không đóng tài nguyên trong mỗi lượt | Rò rỉ descriptor/handle, cạn file hoặc deadlock. | Dùng cleanup/Dispose/trap đúng vòng đời. |

### 15.1. Checklist trước khi đưa vòng lặp vào CI

1. **Vòng lặp kiểm tra điều kiện trước hay sau thân?** Bash `while/until` kiểm tra trước; PowerShell `do ...` kiểm tra sau.
2. **Điều kiện trả trạng thái nào khi chưa đạt?** Phân biệt mã dự kiến với mã lỗi nghiêm trọng.
3. **Có giới hạn vòng lặp và thời gian không?** Một lệnh bên trong có thể bị treo dù vòng ngoài có bộ đếm.
4. **Tất cả nhánh có cập nhật trạng thái tiến triển không?** Kiểm tra `continue`, `break`, `return` và lỗi.
5. **Input có tên file đặc biệt không?** Quote biến, tránh tách pathname theo newline.
6. **Có dựa vào biến cập nhật trong pipe không?** Xem quy tắc subshell của Bash.
7. **Có mất status nguồn hoặc lệnh con không?** Dùng kiểm tra tường minh, `pipefail`, `PIPESTATUS` và `wait` khi phù hợp.
8. **Dữ liệu và stderr có được giữ riêng không?** Tránh đưa text lỗi vào luồng record.
9. **Có làm tác vụ không idempotent trong retry không?** Thêm idempotency key hoặc chính sách chống trùng phù hợp.
10. **Có log đủ nhưng không lộ bí mật không?** Ghi attempt, trạng thái và nguyên nhân; không dump secret.
11. **Có dọn stream/handle không?** Kết thúc vòng lặp không mặc nhiên đóng mọi tài nguyên đã mở thủ công.
12. **Có kiểm tra trên đúng shell/runner không?** Bash khác POSIX `sh`, PowerShell và CMD.

## 16. Bài thực hành

### Bài A — Dự đoán vòng `while`

Chạy trong Bash:

```bash
value=2

while (( value < 6 )); do
  printf '%s\n' "$value"
  value=$((value + 2))
done

printf 'End: %s\n' "$value"
```

Hãy dự đoán các giá trị được in, số lần thân chạy và giá trị cuối. Thay `< 6` thành `<= 6` để quan sát khác biệt.

### Bài B — Viết lại `while` thành `until`

Dùng ví dụ:

```bash
number=0

while (( number < 3 )); do
  number=$((number + 1))
done
```

Hãy viết lại bằng `until` sao cho có cùng số lần lặp và kết quả cuối. Vì sao điều kiện `until (( number >= 3 ))` phù hợp hơn `until (( number < 3 ))`?

### Bài C — Kiểm tra mã lỗi khi polling

Giả sử `probe_service` trả `0` khi sẵn sàng, `1` khi chưa sẵn sàng và `2` khi cấu hình sai. Viết một vòng `until` với tối đa bốn lần kiểm tra. Khi mã `2`, phải **dừng ngay**; khi mã `1`, có thể chờ rồi thử tiếp; khi thành công, in một dòng xác nhận. Tại sao `until probe_service; do sleep 1; done` không đủ cho hệ thống thật?

### Bài D — Đọc dòng và dòng cuối không có newline

Giả sử một file có ba dòng và dòng thứ ba không kết thúc bằng newline. So sánh:

```bash
while IFS= read -r line; do
  printf '[%s]\n' "$line"
done < "$file"
```

với:

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf '[%s]\n' "$line"
done < "$file"
```

Hãy giải thích vì sao đoạn sau có thể xử lý được dòng thứ ba. Nếu dữ liệu chứa NUL hoặc file có CRLF, cần xét thêm điều gì?

### Bài E — Biến ngoài pipeline

```bash
count=0
printf 'a\nb\nc\n' |
  while IFS= read -r line; do
    count=$((count + 1))
  done

printf 'Count=%s\n' "$count"
```

Dự đoán kết quả trong Bash với cấu hình pipeline thông thường. Chuyển ví dụ sang **input redirection** hoặc **process substitution** để giữ `count` ở caller. Nếu dùng process substitution, lỗi producer có được báo tự động không?

### Bài F — `break` và `continue`

```bash
n=0

while (( n < 7 )); do
  n=$((n + 1))

  if (( n == 2 )); then
    continue
  fi

  if (( n == 5 )); then
    break
  fi

  printf 'N=%s\n' "$n"
done
```

Dự đoán các dòng được in. Nếu chuyển `n=$((n + 1))` xuống cuối thân **sau** các câu lệnh `continue`, vì sao có thể xuất hiện vòng lặp vô hạn?

### Bài G — `set -e` và tăng bộ đếm

```bash
bash -c '
  set -e
  n=0

  while (( n < 3 )); do
    ((n++))
    printf "n=%s\n" "$n"
  done
'
```

Giải thích tại sao Bash con có thể dừng ngay lần đầu dù `n` đã tăng. Sửa bằng phép gán số học và phân biệt trạng thái của điều kiện `while` với trạng thái của lệnh trong thân.

### Bài H — PowerShell `while` và `do ... until`

Dự đoán số lần thực thi:

```powershell
$count = 5
while ($count -lt 3) {
    'while body'
}

do {
    'do-until body'
} until ($count -ge 3)
```

Vì sao PowerShell `do ... until` chạy một lần trong khi Bash `until (( count >= 3 )); do ...; done` có thể không chạy lần nào? Nếu lệnh native trả `$LASTEXITCODE = 0`, điều kiện PowerShell nào kiểm tra thành công đúng nhất?

### Bài I — CMD và delayed expansion

Trong file batch:

```bat
@echo off
setlocal EnableDelayedExpansion
set /a n=1

:loop
if !n! GTR 3 goto done
echo !n!
set /a n+=1
goto loop

:done
endlocal
```

Dự đoán đầu ra. So sánh với `for /L %%I in (1,1,3) do echo %%I`. Vì sao không nên dùng delayed expansion với dữ liệu tên tệp bất kỳ chứa dấu `!` khi chưa hiểu parser?

### Bài J — Thiết kế worker kiểm tra log an toàn

Bạn cần nhận một file log qua argv, đếm những dòng bắt đầu bằng `ERROR:`, nhưng không được bỏ sót dòng cuối thiếu newline. Hãy thiết kế script Bash có:

- Kiểm tra `$#`, đường dẫn và quyền đọc trước khi mở.
- Duyệt `while IFS= read -r line || [[ -n $line ]]`.
- Bộ đếm bằng `count=$((count + 1))`, không dùng postfix increment dễ mắc `set -e`.
- Mã thoát tường minh khi không mở được file.
- Không dùng `cat | while` nếu cần giữ kết quả đếm ở shell gọi.

Sau đó giải thích giới hạn về lỗi I/O, symlink và việc file có thể thay đổi trong lúc xử lý. Nếu đổi bài toán thành duyệt **pathname**, vì sao phải dùng NUL-delimited hoặc API đường dẫn phù hợp thay vì tách theo newline?

**Kết quả cần đạt:** người học dùng đúng `while`/`until` theo **mã thoát lệnh**, phân biệt điều kiện dừng và lỗi thật, xử lý file/pipe có quoting, giữ trạng thái biến và mã thoát khi cần, giới hạn retry và tránh vòng lặp vô hạn, đồng thời chuyển đổi ý tưởng sang PowerShell và CMD mà không nhầm ngữ nghĩa.
