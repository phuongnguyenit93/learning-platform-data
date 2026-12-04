# break, continue và điều kiện kết thúc

> **Chương:** Điều kiện và vòng lặp
>
> **Học phần:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát. Thực hành viết script, kiểm soát tiến trình, cấu hình PATH và phân biệt Bash với PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Khi viết shell script, vòng lặp giúp xử lý danh sách tệp, đọc từng dòng dữ liệu, thử lại một tác vụ hoặc chờ một điều kiện xảy ra. Tuy nhiên, một vòng lặp đáng tin cậy không chỉ cần cú pháp `for`, `while` hay `until`: nó phải có **điều kiện kết thúc rõ ràng**, biết khi nào cần **bỏ qua một lượt** bằng `continue`, khi nào cần **thoát vòng lặp** bằng `break`, và khi nào một lỗi đủ nghiêm trọng để **kết thúc function hoặc script**.

Nhầm lẫn những hành động này dễ gây ra lỗi tinh vi. Một `continue` đặt trước lệnh cập nhật bộ đếm có thể khiến `while` chạy mãi. Một `break` trong vòng lặp lồng nhau có thể chỉ thoát vòng trong, khiến phần còn lại của script tiếp tục xử lý dữ liệu không hợp lệ. Một pipeline `while read` có thể chạy trong subshell, làm biến đếm phía ngoài không được cập nhật. Trong PowerShell, từ khóa `break` và `continue` có cú pháp gần giống Bash nhưng làm việc với cơ chế điều khiển và đối tượng khác; trong CMD, vòng `for` lại **không có hai từ khóa này** theo cùng cách.

Bài học tập trung vào POSIX `sh` và Bash, sau đó đối chiếu PowerShell/CMD, kèm ví dụ có thể kiểm tra, mẫu xử lý EOF, giới hạn số lần lặp, retry và các bài tập có đáp án.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kết thúc **một lượt lặp**, **một vòng lặp**, **function** và **toàn bộ script**.
2. Dùng `break` để thoát vòng lặp gần nhất và `continue` để chuyển sang lượt kế tiếp.
3. Dự đoán tác động của `break n` và `continue n` trong các vòng lặp lồng nhau của shell POSIX.
4. Hiểu điều kiện kết thúc của `for`, `while`, `until` và vòng `for ((...))` riêng của Bash.
5. Tránh vòng lặp vô hạn do không cập nhật biến điều kiện hoặc do luôn nhận cùng một dữ liệu.
6. Phân biệt **EOF thông thường**, **không có bản ghi**, **lỗi đọc**, **timeout** và **tín hiệu hủy**.
7. Đọc từng dòng bằng `IFS= read -r`, xử lý dòng cuối không có newline và giữ nguyên khoảng trắng.
8. Xử lý các vòng lặp qua pipe, file descriptor và subshell mà không mất trạng thái.
9. Kết hợp `if`, `case`, `break`, `continue`, `return`, `exit` và mã thoát theo hợp đồng.
10. Thiết kế vòng retry có giới hạn, khoảng nghỉ và xử lý lỗi có thể quan sát.
11. Viết vòng lặp tương đương bằng `while`, `foreach`, `for` của PowerShell.
12. Biết khi nào phải mô phỏng `break`/`continue` bằng điều kiện hoặc `goto` trong CMD/batch.

## 2. Bốn cách thay đổi luồng điều khiển

| Cấu trúc | Tác động chính | Nơi tiếp tục thực thi |
| --- | --- | --- |
| `continue` | Bỏ phần còn lại của **lượt lặp hiện tại**. | Lượt tiếp theo hoặc lần đánh giá lại điều kiện của vòng. |
| `break` | Kết thúc **vòng lặp** đang được nhắm tới. | Lệnh ngay sau vòng lặp. |
| `return N` | Kết thúc **function** với trạng thái `N`. | Nơi gọi function (trừ các ngữ cảnh script được source có quy tắc riêng). |
| `exit N` | Kết thúc **shell/script hiện tại** với trạng thái `N`. | Tiến trình cha nhận mã kết thúc. |

Ví dụ minh họa sự khác nhau:

```sh
#!/bin/sh

for item in alpha skip stop omega; do
    case $item in
        skip)
            printf 'Skipping %s\n' "$item"
            continue
            ;;
        stop)
            printf 'Stopping loop at %s\n' "$item"
            break
            ;;
    esac
    printf 'Processing %s\n' "$item"
done

printf 'After loop\n'
```

Kết quả:

```text
Processing alpha
Skipping skip
Stopping loop at stop
After loop
```

`omega` không được xử lý vì `break` đã thoát vòng. Nhưng `After loop` vẫn chạy: `break` **không kết thúc script**.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A["Bắt đầu một lượt lặp"] --> B{"Dữ liệu cần bỏ qua?"}
    B -->|Có| C["continue: sang lượt kế tiếp"]
    B -->|Không| D{"Đã đạt điều kiện dừng?"}
    D -->|Có| E["break: rời vòng lặp"]
    D -->|Không| F{"Có lỗi không thể tiếp tục?"}
    F -->|Có| G["return / exit với mã lỗi"]
    F -->|Không| H["Xử lý dữ liệu"]
    H --> I["Cập nhật trạng thái"]
    I --> A
    C --> A
    E --> J["Code sau vòng lặp"]
```

Sơ đồ chỉ là mô hình khái niệm; với `while` hoặc `until`, sau `continue` shell còn phải **đánh giá lại điều kiện vòng lặp**, không nhảy ngay vào thân vô điều kiện.

## 3. `break` trong POSIX sh và Bash

`break` là shell builtin dùng bên trong `for`, `while` hoặc `until` để rời khỏi vòng lặp. Không cần nhãn hoặc dấu ngoặc:

```sh
for number in 1 2 3 4 5; do
    if [ "$number" -eq 4 ]; then
        break
    fi

    printf 'Number=%s\n' "$number"
done

printf 'Loop finished\n'
```

Kết quả:

```text
Number=1
Number=2
Number=3
Loop finished
```

Khi `number=4`, nhánh `if` gọi `break`. Shell bỏ mọi câu lệnh còn lại trong thân vòng, **không duyệt số `5`**, rồi chạy `Loop finished`.

### Khi nào nên dùng `break`?

- Đã tìm thấy mục tiêu đầu tiên và không cần kiểm tra phần còn lại.
- Gặp một bản ghi báo **dừng có chủ đích**, chẳng hạn `STOP`.
- Đã đạt đủ số lượng kết quả cần lấy.
- Cần hủy một quá trình quét dài khi thỏa giới hạn an toàn.
- Một tác vụ có thể dừng ở mức vòng lặp, nhưng script vẫn cần bước tổng hợp hoặc dọn dẹp phía sau.

Không dùng `break` để diễn đạt “script phải thất bại” nếu bên ngoài vòng còn những bước có thể tiếp tục gây tác dụng phụ. Trong trường hợp cần kết thúc cả tác vụ, hãy chọn `return N`/`exit N` thích hợp và giữ mã lỗi.

## 4. `continue` trong POSIX sh và Bash

`continue` dừng **phần còn lại của lượt hiện tại**, rồi đưa điều khiển về cơ chế chọn lượt tiếp theo:

```sh
for number in 1 2 3 4 5; do
    if [ "$number" -eq 3 ]; then
        continue
    fi

    printf 'Number=%s\n' "$number"
done
```

Kết quả:

```text
Number=1
Number=2
Number=4
Number=5
```

Khác với `break`, `continue` **không dừng toàn bộ vòng** khi vẫn còn lượt hợp lệ.

### Dùng với dữ liệu cần bỏ qua

```sh
for status in INFO SKIP WARN ERROR; do
    if [ "$status" = SKIP ]; then
        printf 'Ignored a record\n' >&2
        continue
    fi

    printf 'Processed status: %s\n' "$status"
done
```

`continue` giúp tránh lồng quá nhiều nhánh `if` cho phần xử lý chính. Tuy nhiên, phải bảo đảm mọi thay đổi trạng thái cần thiết đã xảy ra **trước** `continue`, đặc biệt trong `while` tự quản lý bộ đếm.

## 5. `break` khác `continue`: nhìn theo từng lượt

Với danh sách `A B C D E`:

| Hành động tại `C` | Kết quả xử lý | Tác vụ sau vòng |
| --- | --- | --- |
| Không có lệnh điều khiển | `A B C D E` | Chạy bình thường. |
| `continue` trước bước xử lý `C` | `A B D E` | Chạy bình thường. |
| `break` trước bước xử lý `C` | `A B` | Chạy ngay sau vòng. |
| `exit 5` trước bước xử lý `C` | `A B` | Script/shell hiện tại kết thúc với mã `5`. |
| `return 5` trong một function bao vòng | `A B` | Function trả mã `5` cho caller. |

Chỉ nhìn stdout thì `break` và `exit` có thể cho cùng số dòng đã xử lý, nhưng **ý nghĩa điều khiển và mã thoát không giống nhau**. Bên gọi script phải dựa trên status/hợp đồng thay vì suy từ lượng văn bản hiển thị.

## 6. `for`: kết thúc khi duyệt hết danh sách

Cú pháp POSIX:

```sh
for item in alpha beta gamma; do
    printf '<%s>\n' "$item"
done
```

Vòng lặp kết thúc bình thường sau khi dùng hết các item. Nếu danh sách rỗng, thân vòng **không chạy lần nào**.

Đặc điểm:

1. Các giá trị vòng `for ... in ...` được chuẩn bị theo quy tắc mở rộng của shell.
2. Mỗi lượt gán một giá trị vào biến vòng lặp.
3. `continue` chuyển sang item kế tiếp.
4. `break` kết thúc việc duyệt danh sách trước hạn.

### Duyệt các đối số của script

```sh
for argument in "$@"; do
    [ -n "$argument" ] || continue
    printf 'Argument: <%s>\n' "$argument"
done
```

`"$@"` giữ từng tham số như một giá trị riêng, kể cả khi chứa khoảng trắng. **Không** viết `for argument in $*` khi mục tiêu là giữ nguyên các đối số.

### Duyệt file bằng glob

```sh
for file in "./logs/"*.log; do
    [ -e "$file" ] || continue

    printf 'File: %s\n' "$file"
done
```

Trong nhiều shell POSIX, nếu glob không khớp file nào, mẫu có thể giữ nguyên dạng literal; `[ -e "$file" ] || continue` giúp bỏ qua trường hợp đó. Nó cũng bỏ qua symlink hỏng; nếu cần xử lý broken symlink, phải thiết kế điều kiện bổ sung.

## 7. `while`: đánh giá điều kiện trước mỗi lượt

Cú pháp POSIX:

```sh
while condition_command; do
    # Công việc.
done
```

Shell chạy `condition_command`. Khi status của điều kiện là `0`, thân vòng chạy; khi điều kiện trả khác `0`, vòng kết thúc.

Ví dụ:

```sh
count=0

while [ "$count" -lt 4 ]; do
    printf 'Count=%s\n' "$count"
    count=$((count + 1))
done

printf 'Final count=%s\n' "$count"
```

Kết quả:

```text
Count=0
Count=1
Count=2
Count=3
Final count=4
```

Điều kiện `[ "$count" -lt 4 ]` được đánh giá **trước mỗi lượt**. Phép gán `count=$((count + 1))` làm biến tiến về điều kiện dừng.

### `continue` trong `while` đi tới đâu?

Sau `continue`, shell quay lại đánh giá **điều kiện** của `while`; nó không tự chạy lại thân vòng mà không kiểm tra.

```sh
count=0

while [ "$count" -lt 5 ]; do
    count=$((count + 1))

    if [ "$count" -eq 3 ]; then
        continue
    fi

    printf '%s\n' "$count"
done
```

Kết quả là `1`, `2`, `4`, `5`. Bộ đếm được tăng **trước** nhánh `continue`, nên vòng vẫn tiến về kết thúc.

## 8. Cạm bẫy vô hạn: `continue` trước bước tiến trạng thái

Xem đoạn sau:

```sh
count=0

while [ "$count" -lt 5 ]; do
    if [ "$count" -eq 2 ]; then
        continue
    fi

    count=$((count + 1))
done
```

Khi `count=2`, `continue` bỏ qua lệnh tăng `count`. Điều kiện `2 < 5` luôn đúng và script có thể chạy liên tục.

**Không chạy đoạn sai này để thử.** Đây là ví dụ phân tích lỗi logic, không phải mã thực hành.

### Cách sửa thứ nhất: cập nhật trước

```sh
count=0

while [ "$count" -lt 5 ]; do
    count=$((count + 1))

    if [ "$count" -eq 2 ]; then
        continue
    fi

    printf 'Processed %s\n' "$count"
done
```

### Cách sửa thứ hai: bảo đảm cập nhật ở mọi nhánh

Nếu việc cập nhật nằm cuối thân, mọi nhánh `continue` phải thực hiện cập nhật trước khi nhảy. Cách này có thể dễ bỏ sót khi code phát triển; cập nhật tiến độ ở đầu lượt hoặc dùng `for` khi tập lượt đã biết thường an toàn hơn.

### Bài học thiết kế

Với mọi vòng `while`, hãy trả lời rõ:

- **Biến/trạng thái nào** quyết định điều kiện?
- **Thao tác nào** chắc chắn làm trạng thái đó tiến triển?
- Các nhánh `continue`, `break`, lỗi hoặc `return` ảnh hưởng tiến trình ra sao?
- Nếu nguồn dữ liệu không đổi hoặc tiến trình treo, vòng có **giới hạn số lượt hoặc timeout** không?

## 9. `until`: lặp cho tới khi điều kiện thành công

`until` là cú pháp POSIX, gần giống `while` nhưng ngược cách diễn giải trạng thái điều kiện:

```sh
attempt=0

until [ "$attempt" -ge 3 ]; do
    attempt=$((attempt + 1))
    printf 'Attempt=%s\n' "$attempt"
done
```

Kết quả:

```text
Attempt=1
Attempt=2
Attempt=3
```

`until` chạy thân khi điều kiện trả **khác `0`**, và kết thúc khi điều kiện trở thành thành công (`0`).

### So sánh `while` và `until`

| Dạng | Khi nào tiếp tục lặp? | Điều kiện dừng |
| --- | --- | --- |
| `while test; do ...; done` | Khi `test` trả `0`. | Khi `test` trả khác `0`. |
| `until test; do ...; done` | Khi `test` trả khác `0`. | Khi `test` trả `0`. |

Trong shell, `0` là **status thành công**, không phải số Boolean “false”. Vì vậy `until` thường được đọc như “lặp **chừng nào điều kiện chưa đạt**”.

`continue` trong `until` cũng quay lại kiểm tra điều kiện kết thúc; `break` vẫn rời vòng ngay lập tức.

## 10. `while :` và vòng lặp có chủ đích

Dấu `:` là lệnh POSIX có mục đích “không làm gì” và thông thường trả status thành công. Vì vậy:

```sh
while :; do
    # Phải có một đường thoát có thể đạt tới.
    break
done
```

là cấu trúc lặp vô hạn **về mặt điều kiện**, nhưng `break` làm nó dừng ngay.

Một ví dụ kiểm tra được:

```sh
attempt=0
limit=4

while :; do
    attempt=$((attempt + 1))
    printf 'Attempt %s\n' "$attempt"

    if [ "$attempt" -ge "$limit" ]; then
        printf 'Reached iteration limit\n' >&2
        break
    fi
done
```

Kết quả in bốn lần thử rồi kết thúc.

### Không dùng polling không giới hạn trong automation

Mẫu:

```sh
# Đừng dùng nguyên đoạn này khi không có chính sách dừng:
# while :; do
#     check_condition
# done
```

có thể tiêu tốn CPU liên tục hoặc gây tải lên hệ thống khác. Với retry và polling, cần ít nhất một trong các cơ chế:

- Giới hạn số lượt.
- Giới hạn thời gian (deadline/timeout).
- Khoảng nghỉ giữa các lần thử.
- Lối thoát khi có tín hiệu hủy hoặc job bị dừng.
- Lối thoát khi gặp lỗi không thể phục hồi.

## 11. `break` trong `case` bên trong vòng lặp

`case` dùng để chọn nhánh theo giá trị nhưng **không phải vòng lặp**. Vì thế `break` bên trong `case` thuộc về **vòng lặp bao quanh gần nhất**.

```sh
for token in READY COMMENT STOP AFTER; do
    case $token in
        COMMENT)
            continue
            ;;
        STOP)
            break
            ;;
        *)
            printf 'Token=%s\n' "$token"
            ;;
    esac
done

printf 'Finished scanning\n'
```

Kết quả:

```text
Token=READY
Finished scanning
```

Ở đây:

- `continue` trong nhánh `COMMENT` bỏ lượt tương ứng của vòng `for`.
- `break` trong nhánh `STOP` rời vòng `for`, **không chỉ rời `case`**.
- Dấu `;;` kết thúc nhánh của `case`; nó không giống `break`.

Dùng mẫu này khi đọc các lệnh điều khiển như `SKIP`, `STOP`, `END`, nhưng cần phân biệt chính xác trường nào được xem là lệnh, trường nào là dữ liệu thông thường.

## 12. Vòng lặp lồng nhau: `break` chỉ thoát một mức

Ví dụ có hai vòng lặp:

```sh
for region in north south; do
    for server in a b c; do
        if [ "$server" = b ]; then
            break
        fi

        printf '%s/%s\n' "$region" "$server"
    done

    printf 'Finished region=%s\n' "$region"
done
```

Kết quả:

```text
north/a
Finished region=north
south/a
Finished region=south
```

`break` chỉ rời vòng `for server ...` gần nhất. Vòng ngoài với `region` vẫn tiếp tục lượt `south`.

### Cấu trúc suy luận

```mermaid
flowchart TD
    O["Vòng ngoài: region"] --> I["Vòng trong: server"]
    I --> C{"server == b?"}
    C -->|Không| P["Xử lý server"]
    P --> I
    C -->|Có: break| A["Sau vòng trong"]
    A --> N["Tiếp tục vòng ngoài"]
    N --> O
```

Nếu bạn muốn dừng **cả hai vòng**, cần chỉ định mức phù hợp hoặc thiết kế lại bằng flag/return.

## 13. `break n`: thoát nhiều mức vòng lặp

POSIX shell và Bash hỗ trợ đối số số nguyên dương cho `break`:

```sh
break 2
```

Ý nghĩa: rời khỏi **hai vòng lặp bao quanh** tại vị trí thực hiện lệnh.

```sh
for region in north south; do
    for server in a b c; do
        if [ "$region" = north ] && [ "$server" = b ]; then
            printf 'Critical condition found\n' >&2
            break 2
        fi

        printf '%s/%s\n' "$region" "$server"
    done

    printf 'Completed region=%s\n' "$region"
done

printf 'After both loops\n'
```

Kết quả:

```text
north/a
Critical condition found
After both loops
```

`Completed region=north` không chạy vì `break 2` đã rời cả vòng trong và vòng ngoài.

### Giới hạn của `break n`

- `n` phải là số nguyên dương phù hợp với ngữ cảnh.
- Chỉ nhắm các vòng lặp **đang bao quanh** lệnh theo quy tắc shell; không dùng để nhảy tùy ý tới một vị trí khác trong script.
- Không nên truyền `n` lớn hơn số mức lồng thực tế rồi dựa vào một hành vi cụ thể giữa các shell.
- Khi logic quá sâu, `break 3` hay `break 4` làm code khó bảo trì; có thể tách thành function và dùng `return` rõ nghĩa hơn.

## 14. `continue n`: bỏ qua các phần còn lại và chuyển lượt ở mức ngoài

`continue 2` trong hai vòng lồng nhau làm điều khiển chuyển sang **lượt tiếp theo của vòng ngoài thứ hai**, bỏ qua phần còn lại của vòng trong và phần thân còn lại của vòng ngoài hiện tại.

```sh
for batch in A B; do
    printf 'Start batch %s\n' "$batch"

    for item in 1 2 3; do
        if [ "$item" -eq 2 ]; then
            printf 'Skip remaining batch %s\n' "$batch"
            continue 2
        fi

        printf 'Item %s/%s\n' "$batch" "$item"
    done

    printf 'End of batch %s\n' "$batch"
done

printf 'All batches considered\n'
```

Kết quả:

```text
Start batch A
Item A/1
Skip remaining batch A
Start batch B
Item B/1
Skip remaining batch B
All batches considered
```

Không có `Item A/3`, `Item B/3` hoặc `End of batch ...` vì `continue 2` nhắm lượt tiếp theo của vòng **ngoài**.

### Lưu ý về khả năng bảo trì

Khi đọc `continue 2`, người khác phải đếm số vòng đang lồng. Nếu các vòng đổi cấu trúc, ý nghĩa của lệnh có thể vô tình thay đổi. Với nghiệp vụ dài, đôi khi một function `process_batch()` trả một trạng thái riêng sẽ rõ hơn.

## 15. Một mẫu khác: dùng flag thay cho `break 2`

Không phải lúc nào cũng cần `break n`. Có thể dùng một biến cờ để thể hiện mục đích:

```sh
stop_all=0

for region in north south; do
    for server in a b c; do
        if [ "$region" = north ] && [ "$server" = b ]; then
            stop_all=1
            break
        fi

        printf '%s/%s\n' "$region" "$server"
    done

    if [ "$stop_all" -eq 1 ]; then
        break
    fi
done
```

Ưu điểm: tên `stop_all` thể hiện ý định nghiệp vụ, dễ thêm logging hoặc cleanup giữa hai mức. Nhược điểm: thêm biến trạng thái và cần đặt kiểm tra đúng chỗ.

### Khi nào nên tách function?

Nếu nhiều vòng xử lý lớn cùng chia sẻ điều kiện dừng, tách thành function có mã `return` rõ ràng thường giúp điều khiển đơn giản hơn:

```sh
scan_region() {
    region=$1

    for server in a b c; do
        if [ "$server" = b ]; then
            return 1
        fi
        printf '%s/%s\n' "$region" "$server"
    done

    return 0
}
```

Tuy nhiên, **mã `1` phải được định nghĩa theo hợp đồng function** (ví dụ “đã gặp điều kiện chặn”), không tự hiểu là lỗi I/O hay lỗi hệ thống.

## 16. `break` và `continue` không thay thế `exit`/`return`

Xem tình huống: một vòng quét phát hiện tệp cấu hình không đọc được.

```sh
for file in "$@"; do
    if [ ! -r "$file" ]; then
        printf 'Cannot read: %s\n' "$file" >&2
        break
    fi

    printf 'Checking: %s\n' "$file"
done

printf 'After scanning\n'
```

`break` thoát vòng nhưng script có thể tiếp tục tới `After scanning` và kết thúc với status `0` nếu lệnh cuối thành công. Nếu thất bại đọc tệp **phải khiến script thất bại**, dùng cách rõ ràng:

```sh
for file in "$@"; do
    if [ ! -r "$file" ]; then
        printf 'Cannot read: %s\n' "$file" >&2
        exit 3
    fi

    printf 'Checking: %s\n' "$file"
done
```

Trong function dùng lại, có thể thay `exit 3` bằng `return 3` nếu muốn caller quyết định bước tiếp. Trong script được **source** vào shell tương tác, `exit` có thể kết thúc shell người dùng: phải xác định ngữ cảnh trước khi lựa chọn.

**Tóm tắt:** `break` diễn đạt **luồng điều khiển của vòng**; `return` và `exit` diễn đạt **hợp đồng kết quả cho bên gọi**.

## 17. `while read`: vòng lặp kết thúc theo EOF

Một trường hợp phổ biến là đọc từng dòng tệp:

```sh
while IFS= read -r line; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

- `IFS=` ngăn việc `read` loại bỏ khoảng trắng đầu/cuối theo quy tắc tách trường.
- `read -r` giữ backslash literal.
- `< 'input.txt'` gắn stdin của **toàn vòng** vào file.
- `read` trả `0` khi đọc được một dòng theo quy tắc của nó; khi gặp EOF trước delimiter kết thúc dòng, status có thể khác `0`.

### Dòng cuối không có newline

Một file text có thể kết thúc bằng `last line` mà không có ký tự newline. Nếu chỉ dùng `while read`, dòng cuối có thể không được xử lý tùy điều kiện.

Mẫu thường dùng:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"
done < 'input.txt'
```

`[ -n "$line" ]` cho phép xử lý phần dữ liệu còn lại khi `read` trả nonzero do dòng cuối thiếu newline. Đây là kỹ thuật cho **text line-oriented**, không phải bộ kiểm tra hoàn chỉnh phân biệt mọi lỗi I/O với EOF.

### EOF là kết thúc bình thường, không tự là lỗi ứng dụng

Một lệnh `read` trả status khác `0` ở EOF là điều bình thường để `while` dừng. Không nên bật cơ chế “gặp nonzero thì thất bại ngay” mà không hiểu điều kiện vòng lặp.

## 18. Kết hợp `read`, `case`, `continue` và `break`

Giả sử đầu vào có những dòng rỗng, dòng comment và token `STOP`. Mục tiêu:

- Dòng rỗng/comment: bỏ qua bằng `continue`.
- Dòng `STOP`: dừng đọc bằng `break`.
- Dòng còn lại: xử lý.

```sh
while IFS= read -r line || [ -n "$line" ]; do
    case $line in
        '')
            continue
            ;;
        \#*)
            continue
            ;;
        STOP)
            break
            ;;
    esac

    printf 'DATA: <%s>\n' "$line"
done <<'EOF'
# header comment
alpha

beta
STOP
gamma
EOF
```

Kết quả:

```text
DATA: <alpha>
DATA: <beta>
```

Ở đây `\#*` là pattern trong shell `case` để khớp chuỗi bắt đầu bằng dấu `#`. Dữ liệu được truyền bằng here-document với delimiter được quote, nên nội dung không bị shell mở rộng.

**Vấn đề nghiệp vụ:** Nếu dữ liệu thật có dòng `STOP` là một giá trị hợp lệ, không nên dùng token đó để điều khiển. Cần có schema hoặc cách escape tường minh cho các marker điều khiển.

## 19. Đọc file trong pipeline có thể làm biến vòng lặp bị mất

Mẫu thường thấy:

```sh
count=0

printf 'one\ntwo\n' |
while IFS= read -r line; do
    count=$((count + 1))
done

printf 'Count outside=%s\n' "$count"
```

Trong nhiều POSIX shell và Bash ở cấu hình thông thường, vòng `while` thuộc một **subshell** của pipeline. Khi đó biến `count` được cập nhật **ở tiến trình khác**; bên ngoài có thể vẫn thấy `0`.

Không nên thiết kế script portable dựa vào việc biến gán trong vòng `while` ở phía sau pipe luôn tồn tại ở shell caller. Một số shell có tối ưu/chế độ riêng cho thành phần cuối của pipeline, nhưng đó **không phải giả định chung an toàn**.

### Dùng input redirection cho vòng lặp

```sh
count=0

while IFS= read -r line || [ -n "$line" ]; do
    count=$((count + 1))
done < 'input.txt'

printf 'Count=%s\n' "$count"
```

Cách này thường giữ vòng trong shell hiện tại, cho phép dùng `count` sau vòng.

### Bash có process substitution nhưng không phải POSIX

Trong Bash, có thể gặp:

```bash
while IFS= read -r line; do
    printf '%s\n' "$line"
done < <(some_command)
```

Đây là **process substitution** của Bash, không phải cú pháp bảo đảm chạy bằng `/bin/sh`. Nó giúp cấp dữ liệu mà không đặt `while` ở sau pipe, nhưng vẫn cần kiểm tra status của producer nếu tác vụ quan trọng: vòng lặp không tự thu mọi lỗi của quá trình sinh dữ liệu.

## 20. Lệnh trong thân vòng có thể vô tình đọc mất stdin

Trong vòng:

```sh
while IFS= read -r line; do
    some_command
done < 'input.txt'
```

`some_command` có thể **đọc từ cùng stdin** với `read`. Khi đó nó có thể tiêu thụ một hoặc nhiều dòng tiếp theo, khiến vòng bỏ sót dữ liệu.

Ví dụ một chương trình tương tác hoặc lệnh `cat` không có đường dẫn có thể đọc đến EOF từ stdin của vòng.

### Giải pháp: dành FD riêng cho vòng đọc

```sh
while IFS= read -r line <&3 || [ -n "$line" ]; do
    printf 'Line=<%s>\n' "$line"

    # Các lệnh trong thân mặc định không dùng FD 3,
    # trừ khi chúng cố ý đọc từ descriptor này.
done 3< 'input.txt'
```

Ở đây:

1. Shell mở file để đọc qua FD `3` cho toàn vòng.
2. Mỗi `read` dùng `<&3` để nhận dữ liệu từ FD `3`.
3. Stdin mặc định của các lệnh khác trong thân không bị chiếm bởi file đó.
4. Khi redirection của vòng hết phạm vi, descriptor tạm được đóng/khôi phục theo ngữ cảnh.

FD `3` là một ví dụ; trong script lớn cần quản lý việc sử dụng descriptor để không trùng kênh đang được dùng cho mục đích khác.

## 21. Đọc input theo dòng: giới hạn về dữ liệu

`read` và `while read` phù hợp cho dữ liệu **văn bản theo dòng**, không phải mọi loại tệp.

| Trường hợp | Điều cần lưu ý |
| --- | --- |
| Dòng cuối thiếu newline | Dùng điều kiện bổ sung để giữ phần dữ liệu cuối. |
| Dòng rỗng | `read` thành công với `line=""` nếu có newline. |
| Dữ liệu có backslash | `read -r` để tránh xử lý backslash theo cơ chế escape. |
| Khoảng trắng đầu/cuối | Dùng `IFS= read -r`. |
| Tên tệp chứa newline | Không coi mỗi dòng luôn là một tên tệp hoàn chỉnh. |
| Dữ liệu chứa NUL/binary | POSIX shell string không phải kênh vận chuyển byte tùy ý. |
| File bị lỗi đọc giữa chừng | Status `read`/EOF có thể khó phân biệt; yêu cầu robust cần reader thích hợp và kiểm tra ngoài vòng. |
| Encoding/CRLF | Có thể cần chuẩn hóa có kiểm soát; không tự xóa byte khi chưa hiểu định dạng. |

Đừng dùng `for word in $(cat file)` để duyệt từng dòng: command substitution và word splitting có thể làm mất newline, tách dấu cách và kích hoạt globbing. Khi cần đọc chính xác text line-by-line, `while IFS= read -r` là điểm khởi đầu tốt hơn.

## 22. Giới hạn số lượt xử lý để tránh vòng chạy vô hạn

Ngay cả khi nguồn là file, nên cân nhắc giới hạn số bản ghi trong một số tác vụ lớn hoặc đọc stream không kết thúc.

Ví dụ xử lý tối đa năm dòng:

```sh
limit=5
seen=0

while IFS= read -r line || [ -n "$line" ]; do
    if [ "$seen" -ge "$limit" ]; then
        printf 'Reached limit=%s\n' "$limit" >&2
        break
    fi

    seen=$((seen + 1))
    printf 'Line %s: %s\n' "$seen" "$line"
done < 'input.txt'
```

Nếu input còn dài, `break` dừng sớm và không xử lý những dòng còn lại. Chú ý vòng ở đây **có thể đã đọc thêm một dòng** trước khi phát hiện giới hạn vì điều kiện kiểm tra nằm trong thân; nếu việc đọc từ stream có tác dụng phụ, cấu trúc phải được điều chỉnh theo yêu cầu đó.

### Giới hạn lượt không phải timeout

Giới hạn `5` kiểm soát **số bản ghi đã đọc**, nhưng không bảo đảm tổng thời gian. Nếu một lần `read` hoặc lệnh xử lý bị treo, vòng có thể vượt thời gian vận hành dù số lượt chưa vượt giới hạn. Cần thêm cơ chế timeout hoặc điều phối bên ngoài nếu deadline là yêu cầu bắt buộc.

## 23. Retry có giới hạn: tránh lặp vô hạn khi dịch vụ lỗi

Một script thực tế thường thử lại thao tác có thể thất bại tạm thời. Mẫu cơ bản:

```sh
#!/bin/sh

max_attempts=4
attempt=0
success=0

while [ "$attempt" -lt "$max_attempts" ]; do
    attempt=$((attempt + 1))

    # DEMO: giả lập thành công ở lần thứ 3, không gọi mạng.
    if [ "$attempt" -eq 3 ]; then
        success=1
        printf 'Success at attempt=%s\n' "$attempt"
        break
    fi

    printf 'Attempt %s failed; retrying\n' "$attempt" >&2

    if [ "$attempt" -lt "$max_attempts" ]; then
        sleep 1
    fi
done

if [ "$success" -eq 1 ]; then
    exit 0
fi

printf 'All attempts failed\n' >&2
exit 4
```

Kết quả thông thường:

```text
Attempt 1 failed; retrying
Attempt 2 failed; retrying
Success at attempt=3
```

Trong ví dụ:

- `attempt` tăng trước khi thử, tránh nhánh bỏ quên cập nhật.
- `max_attempts` giới hạn vòng.
- `sleep 1` giảm tần suất thử nếu còn lượt; script thật có thể dùng backoff.
- `break` kết thúc retry sau thành công.
- Script trả `0` nếu thành công, `4` nếu không đạt sau số lượt đã quy định.

### Không retry mọi lỗi như nhau

Một lỗi xác thực, tham số sai hoặc quyền truy cập thường không thể sửa bằng việc thử lại liên tục. Chỉ retry những lỗi được **tài liệu công cụ hoặc nghiệp vụ** xác nhận là tạm thời. Với tác vụ ghi dữ liệu, còn cần biết thao tác có **idempotent** không: thử lại có thể tạo bản ghi trùng hoặc tính tiền hai lần nếu bước trước đã thực thi một phần.

## 24. Backoff và timeout: hai giới hạn độc lập

Một vòng retry có thể có:

- **Maximum attempts**: số lần thử tối đa.
- **Backoff**: thời gian nghỉ giữa các lần thử.
- **Deadline**: thời điểm phải dừng toàn bộ.
- **Per-attempt timeout**: giới hạn thời gian của từng thao tác.
- **Cancellation**: khả năng dừng có kiểm soát.

Ví dụ cách chọn backoff đơn giản theo số lượt:

```sh
attempt=1

while [ "$attempt" -le 4 ]; do
    delay=$attempt
    printf 'Attempt=%s, next delay=%s seconds\n' "$attempt" "$delay"

    # Minh họa không thực hiện yêu cầu mạng thật.
    if [ "$attempt" -eq 4 ]; then
        break
    fi

    sleep "$delay"
    attempt=$((attempt + 1))
done
```

Trong hệ thống tải lớn, backoff theo cấp số nhân và jitter có thể giảm tải đồng loạt; nhưng không nên tạo giá trị vô hạn hoặc thời gian chờ vượt giới hạn vận hành. Một `sleep` không phải timeout cho lệnh có thể treo, và không phải cách phản hồi tức thời khi có tín hiệu hủy.

### Timeout đa nền tảng

Một số hệ Unix có tiện ích `timeout`, nhưng **không phải tiện ích POSIX bắt buộc**. Trong Bash, PowerShell, CMD hoặc hệ thống CI, cách đặt timeout có thể khác nhau. Hãy chọn cơ chế phù hợp nền tảng thay vì giả định lệnh `timeout` có cùng cú pháp trên Linux và Windows.

## 25. Điều kiện kết thúc dựa trên status của lệnh

Vì lệnh shell trả mã thoát, ta có thể dùng trực tiếp trong `while`:

```sh
attempt=0

while [ "$attempt" -lt 3 ]; do
    attempt=$((attempt + 1))

    if sh -c 'exit 0'; then
        printf 'Check succeeded\n'
        break
    fi

    printf 'Check failed\n' >&2
done
```

Trong ví dụ này, `sh -c 'exit 0'` là tiến trình con giả lập thành công. Thực tế thay bằng lệnh kiểm tra phù hợp, đồng thời phải phân biệt các mã lỗi của nó.

### Cẩn trọng với `grep`

`grep` trả:

- `0`: tìm thấy mẫu.
- `1`: không tìm thấy mẫu.
- Lớn hơn `1`: thường là lỗi.

Nếu muốn dừng khi tìm thấy mẫu:

```sh
if grep -F -e 'READY' 'status.log' > /dev/null; then
    printf 'Ready\n'
else
    code=$?
    case $code in
        1)
            printf 'Not ready yet\n'
            ;;
        *)
            printf 'Failed to read status, code=%s\n' "$code" >&2
            exit 3
            ;;
    esac
fi
```

Tệp `status.log` trong ví dụ phải tồn tại khi thực hành. Không biến trạng thái `2` do lỗi I/O thành “chưa sẵn sàng” rồi retry mãi: đó là hành vi che lỗi.

## 26. `set -e` không thay thế điều kiện dừng có chủ đích

Một số script Bash dùng:

```bash
set -e
```

với mong muốn “bất kỳ lệnh lỗi nào cũng dừng ngay”. Nhưng `errexit` có nhiều ngoại lệ theo ngữ cảnh, bao gồm điều kiện của `if`, `while`, `until`, thành phần danh sách `&&`/`||`, phủ định `!`, một số pipeline và function.

Ví dụ:

```sh
#!/bin/sh

set -e

attempt=0

while [ "$attempt" -lt 3 ]; do
    attempt=$((attempt + 1))
done

printf 'Completed\n'
```

Ở đây `[ "$attempt" -lt 3 ]` cuối cùng trả `1` để vòng dừng; shell **không coi điều kiện vòng lặp false là lý do phải chấm dứt script**.

### Lỗi của một lệnh được phép thất bại

```sh
if grep -F 'READY' 'status.log' > /dev/null; then
    printf 'Found marker\n'
else
    printf 'Marker absent or command failed\n'
fi
```

Đây là xử lý status có chủ đích, nhưng nhánh `else` như viết trên vẫn **gộp lỗi I/O với không khớp**; nếu quan trọng, phải lưu `$?` và phân loại.

`set -e` không cung cấp hợp đồng retry, timeout, số lượt hay phân biệt các loại lỗi. Để vòng lặp an toàn, các điều kiện ấy phải được thể hiện trực tiếp.

## 27. Bash `((...))` và lỗi bất ngờ khi có `set -e`

Trong Bash, `((expression))` là **arithmetic command**. Nó trả status `0` khi giá trị biểu thức khác `0`, và `1` khi bằng `0`.

Ví dụ dễ gây bất ngờ:

```bash
#!/usr/bin/env bash
set -e

count=0
((count++))

printf 'Count=%s\n' "$count"
```

`((count++))` tăng biến nhưng **giá trị của biểu thức hậu tố** là giá trị cũ `0`, nên command trả status `1`; với `set -e`, script có thể dừng trước `printf`.

Cách dùng được cả POSIX sh:

```sh
count=0
count=$((count + 1))
printf 'Count=%s\n' "$count"
```

Ở đây `$((...))` là **arithmetic expansion** sinh giá trị số cho phép gán, không phải arithmetic command trả status theo truth value.

### Bash arithmetic `for`

Bash hỗ trợ:

```bash
for ((i = 0; i < 5; i++)); do
    if ((i == 2)); then
        continue
    fi
    printf '%s\n' "$i"
done
```

Đây **không phải cú pháp POSIX `/bin/sh`**. Với dạng arithmetic `for` của Bash, `continue` đưa điều khiển tới biểu thức cập nhật của vòng trước khi kiểm tra lượt tiếp. Khác với một `while` tự quản lý biến cập nhật trong thân, bạn không cần tự chép `i++` vào từng nhánh.

## 28. Exit status của vòng lặp không mô tả mọi sự kiện bên trong

Trong POSIX shell, status tổng thể của một vòng `while`/`until` hoặc `for` phụ thuộc vào những lệnh cuối được thực thi theo quy tắc shell, hoặc có thể là `0` khi thân không chạy. Vì vậy, **đừng coi status của toàn vòng là nhật ký tất cả các lệnh bên trong**.

Ví dụ:

```sh
for item in one two; do
    if [ "$item" = two ]; then
        break
    fi
    printf '%s\n' "$item"
done

printf 'Status after loop=%s\n' "$?"
```

Dòng status không tự chứng minh rằng vòng đã xử lý mọi item. `break` thường trả thành công trong ngữ cảnh hợp lệ, nên một lỗi trước đó có thể bị che bởi những thao tác thành công sau.

### Nếu cần báo lỗi ứng dụng, giữ cờ hoặc mã riêng

```sh
failed=0

for item in one two three; do
    if [ "$item" = two ]; then
        failed=1
        break
    fi
done

if [ "$failed" -ne 0 ]; then
    printf 'Validation failed\n' >&2
    exit 4
fi
```

Hãy đặt tên và ý nghĩa của `failed` theo nghiệp vụ thay vì dựa vào status của cấu trúc lặp.

## 29. Vòng lặp trong function: `return` biểu đạt hợp đồng tốt hơn

Một function có thể quét đến khi gặp điều kiện và trả mã cho caller:

```sh
find_target() {
    for item in "$@"; do
        if [ "$item" = target ]; then
            printf 'Found target\n'
            return 0
        fi
    done

    return 1
}

if find_target alpha target omega; then
    printf 'Caller: target exists\n'
else
    printf 'Caller: target absent\n'
fi
```

Ở đây:

- `return 0`: đã tìm thấy target.
- `return 1`: không có target theo hợp đồng function.
- Function không dùng `exit`, nên script gọi còn cơ hội xử lý kết quả.

### Đừng để function tự ý `break` vòng lặp của caller

Trong một số shell/ngữ cảnh, `break` hoặc `continue` bên trong function được gọi từ vòng lặp bên ngoài có hành vi phụ thuộc shell và phạm vi vòng lặp. Để code dễ đọc và portable, nên dùng **`return` trong function**, còn caller quyết định `break`/`continue` ở vòng của chính mình.

## 30. Cleanup và hủy vòng lặp

Một vòng xử lý dài có thể bị dừng bởi:

- `break` theo điều kiện nghiệp vụ.
- `return`/`exit` do lỗi.
- Tín hiệu như `SIGINT` khi người dùng nhấn Ctrl+C.
- `SIGTERM` từ hệ thống điều phối.
- Timeout hoặc việc tiến trình bị kết thúc từ bên ngoài.

Các cơ chế này **không đồng nhất**. `break` không tự gửi tín hiệu hoặc thực hiện cleanup; `exit` có thể khiến trap được kích hoạt tùy cách thiết kế; tín hiệu có thể chấm dứt tiến trình ngay hoặc được xử lý qua handler.

### Mẫu cleanup có bảo toàn status trong Bash

```bash
#!/usr/bin/env bash

work() {
    local attempt=0

    while ((attempt < 3)); do
        attempt=$((attempt + 1))

        if ((attempt == 2)); then
            return 4
        fi
    done

    return 0
}

if work; then
    result=0
else
    result=$?
fi

printf 'Cleanup of demo resources\n' >&2
exit "$result"
```

Ví dụ không tạo file thật. Nó tách **mã của công việc** khỏi status của lệnh thông báo cleanup. Trong script production có `trap`, cần bảo đảm cleanup không vô tình **ghi đè mã lỗi gốc**, không xóa nhầm workspace và không giữ bí mật trong log.

### Không dựa vào `break` để xử lý Ctrl+C

Tín hiệu và vòng lặp có quy tắc riêng theo OS/shell. Nếu cần hủy có kiểm soát, hãy thiết kế signal handler, giới hạn runtime và tài nguyên cần cleanup; không suy rằng nhấn Ctrl+C luôn dẫn đến cùng một mã thoát hoặc cùng hành vi trên Windows và Unix.

## 31. PowerShell: `break` và `continue` trong vòng lặp ngôn ngữ

PowerShell có các vòng `for`, `foreach`, `while`, `do { } while (...)` và `do { } until (...)`. Trong các cấu trúc này, `break` và `continue` có ý nghĩa gần với shell:

```powershell
foreach ($number in 1..5) {
    if ($number -eq 3) {
        continue
    }

    if ($number -eq 5) {
        break
    }

    Write-Output "Number=$number"
}

Write-Output 'After loop'
```

Kết quả:

```text
Number=1
Number=2
Number=4
After loop
```

PowerShell dùng điều kiện Boolean thay vì diễn giải mã thoát trực tiếp như POSIX `while command`.

### `while` PowerShell

```powershell
$count = 0

while ($count -lt 5) {
    $count++

    if ($count -eq 3) {
        continue
    }

    Write-Output "Count=$count"
}
```

Giống Bash `while`, tăng biến **trước** `continue` để bảo đảm tiến triển.

### Cấu trúc `for` PowerShell

```powershell
for ($i = 0; $i -lt 5; $i++) {
    if ($i -eq 2) {
        continue
    }

    Write-Output $i
}
```

Trong `for` này, cơ chế vòng xử lý biểu thức cập nhật giữa các lượt, nên `continue` không bỏ qua vĩnh viễn bước tăng `$i`.

## 32. PowerShell: labeled loops và cách thoát nhiều mức

PowerShell hỗ trợ **nhãn vòng lặp** trong một số cấu trúc điều khiển:

```powershell
:outer foreach ($region in @('north', 'south')) {
    foreach ($server in @('a', 'b', 'c')) {
        if ($region -eq 'north' -and $server -eq 'b') {
            break outer
        }

        Write-Output "$region/$server"
    }
}

Write-Output 'After loops'
```

Kết quả:

```text
north/a
After loops
```

Khác với `break 2` của POSIX shell, PowerShell có thể nhắm **nhãn được khai báo** thay vì đếm độ sâu vòng lặp.

### Cẩn trọng khi dùng trong scriptblock/pipeline

`ForEach-Object` là cmdlet xử lý đối tượng qua PowerShell pipeline, **không tương đương hoàn toàn** với cấu trúc ngôn ngữ `foreach (...) { ... }`. Hành vi `break`/`continue` trong scriptblock, `switch`, hoặc khi được gọi thông qua một cmdlet có thể ảnh hưởng tới phạm vi điều khiển rộng hơn mong đợi.

Nếu mục tiêu là thoát **một vòng lặp có thể dự đoán**, hãy ưu tiên `foreach`/`for`/`while` ở cấp ngôn ngữ hoặc chọn cơ chế lọc đối tượng phù hợp; không thay đổi máy móc từ `foreach (...)` sang `ForEach-Object { ... }` rồi giả định mọi `break` hoạt động giống hệt nhau.

## 33. PowerShell: `return`, `exit` và mã lỗi native

PowerShell có `return` để kết thúc việc thực thi trong phạm vi function/scriptblock theo ngữ cảnh, và `exit N` để kết thúc script/tiến trình tùy cách gọi. Không nên dùng `break` để báo mã lỗi của một chương trình native.

```powershell
& some-native-tool --check

$code = $LASTEXITCODE
if ($code -ne 0) {
    throw "Native tool failed with exit code $code"
}
```

`some-native-tool` là placeholder, không mặc định đã cài. `$LASTEXITCODE` là **mã số** của native command; `$?` trong PowerShell là Boolean biểu thị thành công của lệnh/câu lệnh gần nhất theo quy tắc PowerShell.

### Vòng retry với native command

```powershell
$maxAttempts = 4
$success = $false

for ($attempt = 1; $attempt -le $maxAttempts; $attempt++) {
    # DEMO: không gọi dịch vụ thật.
    if ($attempt -eq 3) {
        $success = $true
        break
    }

    if ($attempt -lt $maxAttempts) {
        Start-Sleep -Seconds 1
    }
}

if (-not $success) {
    throw 'Retry attempts exhausted'
}
```

`Start-Sleep` là công cụ PowerShell, khác lệnh `sleep` có thể có trong môi trường Unix; không dựa vào alias khi triển khai script đa nền tảng nếu muốn rõ lệnh đang được gọi.

## 34. CMD/batch không có `break`/`continue` như Bash

CMD có vòng `for`, ví dụ trong file `.cmd`:

```bat
@echo off

for /L %%I in (1,1,5) do (
    echo Number=%%I
)
```

`/L` duyệt số từ `1` tới `5` với bước `1`. Trong **batch file**, biến vòng được viết `%%I`; ở prompt CMD tương tác thường dùng `%I`.

CMD **không cung cấp** `break` và `continue` như các từ khóa vòng lặp độc lập tương đương Bash hoặc PowerShell. Có thể mô phỏng mục đích bằng `if`, `goto` hoặc tách logic thành subroutine.

### Bỏ qua một lượt bằng điều kiện

```bat
@echo off

for /L %%I in (1,1,5) do (
    if not %%I EQU 3 (
        echo Process %%I
    )
)
```

Đây là kiểu “continue” bằng cách **không thực hiện phần thân xử lý** khi giá trị là `3`.

### Dừng toàn vòng bằng `goto`

```bat
@echo off

for /L %%I in (1,1,5) do (
    if %%I GEQ 4 goto :afterLoop
    echo Process %%I
)

:afterLoop
echo After loop
```

Trong một batch file, `goto :afterLoop` nhảy khỏi khối `for` đến nhãn sau vòng. Nhưng `goto` có thể khiến luồng điều khiển khó theo dõi và không phù hợp để mô phỏng `continue` bằng cách nhảy vào giữa khối ngoặc. Với vòng phức tạp, cân nhắc PowerShell hoặc một ngôn ngữ scripting có vòng lặp phù hợp hơn.

### Biến trong khối CMD

`%VAR%` có thể được mở rộng khi CMD phân tích **cả khối `(...)`**, khiến bộ đếm thay đổi bên trong khối bị đọc dưới dạng giá trị cũ. `!VAR!` với delayed expansion giải quyết một số trường hợp, nhưng có rủi ro với dữ liệu chứa `!`. Đó là khác biệt đáng kể so với cú pháp `$count` của Bash và PowerShell.

## 35. So sánh nhanh POSIX, Bash, PowerShell và CMD

| Mục tiêu | POSIX sh | Bash | PowerShell | CMD/batch |
| --- | --- | --- | --- | --- |
| Duyệt danh sách | `for x in ...; do ...; done` | Tương tự; có mảng. | `foreach ($x in ...) { ... }` | `for %%X in (...) do (...)` |
| Lặp theo điều kiện | `while cmd; do ...; done` | Tương tự. | `while ($condition) { ... }` | Thường kết hợp nhãn và `goto` hoặc `for /L`. |
| Lặp tới khi điều kiện đúng | `until cmd; do ...; done` | Tương tự. | `do { ... } until ($condition)` | Không có `until` builtin tương đương. |
| Bỏ lượt hiện tại | `continue` | `continue`, `continue n`. | `continue`, có nhãn trong vòng thích hợp. | Dùng nhánh `if` để bỏ xử lý. |
| Rời một vòng | `break` | `break`. | `break`. | Có thể `goto` ra sau vòng. |
| Rời nhiều vòng | `break n` | `break n`. | `break label` (ngữ cảnh hỗ trợ). | Thiết kế nhãn/subroutine rõ. |
| Kết thúc function | `return N` | `return N` | `return`, `throw` theo mục tiêu. | `exit /b N` trong subroutine/batch context. |
| Kết thúc script | `exit N` | `exit N` | `exit N` | `exit /b N` cho batch. |
| Nhận mã native | `$?` | `$?`, `PIPESTATUS` cho pipeline. | `$LASTEXITCODE` | `%ERRORLEVEL%`/`if errorlevel`. |

**Đừng chỉ sao chép hình thức cú pháp.** Điều kiện của POSIX `while command` dựa trên exit status; PowerShell `while ($condition)` dựa trên biểu thức Boolean; CMD có cách mở rộng biến và điều khiển khác.

## 36. Bài thực hành lớn: quét log an toàn, có `continue` và `break`

Xây một script POSIX `sh` tên `scan-log.sh` nhận **đường dẫn file log** và **số dòng tối đa**. Hợp đồng:

- Dòng rỗng hoặc bắt đầu bằng `#`: bỏ qua bằng `continue`.
- Dòng đúng bằng `STOP`: kết thúc quét bằng `break`.
- Dòng có chuỗi literal `ERROR`: tăng bộ đếm lỗi.
- Khi đã đọc vượt số dòng tối đa: dừng với trạng thái riêng.
- Không xóa, ghi đè hoặc sửa dữ liệu nguồn.

### Mã thoát do script quy định

| Mã | Ý nghĩa |
| --- | --- |
| `0` | Quét kết thúc bình thường; không phát hiện dòng `ERROR`. |
| `1` | Quét kết thúc bình thường; có ít nhất một dòng `ERROR`. |
| `2` | Sai số tham số hoặc giới hạn không hợp lệ. |
| `3` | Không có file đầu vào hợp lệ/không đọc được ở bước kiểm tra. |
| `4` | Đạt giới hạn số dòng trước khi tới EOF/marker `STOP`. |

Mã script:

```sh
#!/bin/sh

if [ "$#" -ne 2 ]; then
    printf 'Usage: sh %s FILE MAX_LINES\n' "$0" >&2
    exit 2
fi

file=$1
max_lines=$2

# MAX_LINES phải là số thập phân dương theo hợp đồng demo.
case $max_lines in
    ''|*[!0123456789]*)
        printf 'MAX_LINES must contain digits only\n' >&2
        exit 2
        ;;
esac

if [ "$max_lines" -eq 0 ]; then
    printf 'MAX_LINES must be greater than zero\n' >&2
    exit 2
fi

if [ ! -f "$file" ] || [ ! -r "$file" ]; then
    printf 'Cannot read input file: %s\n' "$file" >&2
    exit 3
fi

seen=0
skipped=0
errors=0
stopped=0
truncated=0

while IFS= read -r line || [ -n "$line" ]; do
    seen=$((seen + 1))

    # Tránh xử lý quá giới hạn; lần đọc này đã nhận dòng dư.
    if [ "$seen" -gt "$max_lines" ]; then
        truncated=1
        break
    fi

    case $line in
        ''|\#*)
            skipped=$((skipped + 1))
            continue
            ;;
        STOP)
            stopped=1
            break
            ;;
    esac

    case $line in
        *ERROR*)
            errors=$((errors + 1))
            ;;
    esac
done < "$file"

printf 'Read=%s Skipped=%s Errors=%s Stopped=%s Truncated=%s\n' \
    "$seen" "$skipped" "$errors" "$stopped" "$truncated"

if [ "$truncated" -eq 1 ]; then
    printf 'Line safety limit was reached\n' >&2
    exit 4
fi

if [ "$errors" -gt 0 ]; then
    printf 'Found ERROR records\n' >&2
    exit 1
fi

exit 0
```

### Những điểm quan trọng

1. `max_lines` được kiểm tra trước khi dùng trong phép so sánh số.
2. `seen` tăng **trước** các nhánh `continue`, nên không bị bỏ quên việc tiến triển.
3. Dòng comment/rỗng không đi vào logic phân loại.
4. `STOP` dùng `break` để thoát vòng nhưng script vẫn chạy phần tổng hợp.
5. Giới hạn số dòng tạo một đường thoát độc lập với dữ liệu.
6. `errors` và `truncated` là **trạng thái nghiệp vụ**, không dựa vào status mơ hồ của `break`.
7. Các đường dẫn đầu vào được quote; script không ghi tệp mới.
8. Mọi mã kết thúc đều được định nghĩa theo mục đích riêng, không lấy nguyên status cuối của vòng làm kết quả.

**Giới hạn kỹ thuật:** `read` trả nonzero ở EOF và có thể ở một số lỗi đọc. Mẫu này phục vụ **tệp văn bản nhỏ, đáng tin cậy**; nó không phân biệt tuyệt đối lỗi I/O bất thường giữa chừng với EOF, không xác nhận tính hợp lệ của encoding, và giới hạn số học phụ thuộc phạm vi integer của shell. Nếu xử lý dữ liệu không tin cậy, file rất lớn hoặc cần bảo đảm I/O toàn vẹn, hãy dùng reader phù hợp và xác thực giới hạn thêm.

## 37. Tạo dữ liệu thực hành mà không đụng file cũ

Chạy trong thư mục thử nghiệm có quyền ghi. Đoạn này cố ý **không ghi vào thư mục đã tồn tại**:

```sh
lab='./loop-control-lab'

if ! mkdir "$lab"; then
    printf 'Cannot create a new lab directory: %s\n' "$lab" >&2
    exit 1
fi

cat > "$lab/events.log" <<'EOF'
# test data
INFO startup
ERROR connection failed

WARN retry
ERROR timeout
STOP
ERROR never processed
EOF

printf 'Created %s\n' "$lab/events.log"
```

Sau khi lưu `scan-log.sh` của mục trước vào đường dẫn bạn kiểm soát, chạy:

```sh
sh './scan-log.sh' './loop-control-lab/events.log' 10
code=$?

printf 'Exit=%s\n' "$code"
```

Vì hai dòng `ERROR` xuất hiện trước `STOP`, dự kiến:

```text
Read=7 Skipped=2 Errors=2 Stopped=1 Truncated=0
Exit=1
```

Nếu đổi giới hạn xuống `3`:

```sh
sh './scan-log.sh' './loop-control-lab/events.log' 3
printf 'Exit=%s\n' "$?"
```

Vòng đọc tới dòng thứ tư và phát hiện giới hạn đã vượt, rồi `break`. Theo hợp đồng bài mẫu, exit status là `4`, còn số dòng `seen` có thể là `4` vì dòng dư đã được **đọc** nhưng không xử lý.

**Lưu ý:** Mẫu không tự dọn thư mục để bạn kiểm tra kết quả. Trước khi xóa dữ liệu thử, xác minh đúng đường dẫn; không dùng lệnh xóa đệ quy với biến chưa kiểm soát.

## 38. Cải tiến hợp đồng: dừng do STOP hay do EOF?

Một câu hỏi nghiệp vụ quan trọng: **`STOP` có bắt buộc xuất hiện hay không?**

- Nếu `STOP` chỉ là marker tùy chọn, đến EOF mà không có `STOP` vẫn có thể xem là thành công.
- Nếu `STOP` là phần bắt buộc của giao thức, đến EOF trước `STOP` cần status lỗi riêng.
- Nếu input là stream vô hạn, không thể chờ EOF; bắt buộc dùng marker/giới hạn/timeout/cancel.
- Nếu `STOP` có thể xuất hiện trong dữ liệu bình thường, cần escaping hoặc định dạng có schema.

Ví dụ bổ sung sau vòng lặp nếu marker bắt buộc:

```sh
if [ "$truncated" -eq 1 ]; then
    exit 4
fi

if [ "$stopped" -ne 1 ]; then
    printf 'Missing required STOP marker\n' >&2
    exit 5
fi
```

Đây là **thay đổi hợp đồng** so với script mẫu; chỉ thêm khi bài toán yêu cầu. Không có ý nghĩa “đúng tuyệt đối” cho `break`: nó chỉ là cơ chế điều khiển, còn **điều kiện nào được xem là hoàn thành hợp lệ** do ứng dụng xác định.

## 39. Test các nhánh dừng và bỏ qua

Một vòng lặp đáng tin cậy cần kiểm thử:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Danh sách rỗng trong `for`. | Thân không chạy; code sau vòng vẫn chạy. |
| Điều kiện `while` sai ngay đầu. | Không có lượt nào được thực thi. |
| Điều kiện `until` đúng ngay đầu. | Không có lượt nào được thực thi. |
| `continue` ở lượt đầu. | Lượt đó bị bỏ, vòng vẫn chuyển tới lượt kế. |
| `break` ở lượt đầu. | Không xử lý các lượt sau. |
| `break` trong vòng lồng đôi. | Chỉ rời vòng trong. |
| `break 2` trong vòng lồng đôi. | Rời cả hai vòng. |
| `continue 2` trong vòng lồng đôi. | Nhảy tới lượt tiếp theo của vòng ngoài. |
| Dòng cuối thiếu newline. | Có thể được xử lý theo mẫu `read ... || [ -n "$line" ]`. |
| Dòng rỗng và comment. | Bị bỏ qua nếu hợp đồng yêu cầu. |
| Không thấy marker STOP. | Đúng theo hợp đồng tùy chọn/bắt buộc. |
| Giới hạn lượt bị vượt. | Dừng có trạng thái rõ ràng. |
| Lệnh thử tạm thời thất bại. | Retry có giới hạn, không chạy mãi. |
| Lỗi đầu vào không thể phục hồi. | Không retry mù; trả status lỗi. |
| Vòng trong pipeline. | Không dựa vào biến cập nhật ở subshell nếu cần dùng bên ngoài. |

Trong tự động hóa, test không chỉ xác nhận **nội dung stdout**, mà nên kiểm tra cả mã thoát, stderr, số lần thử, dữ liệu đã bỏ qua và điều kiện dừng.

## 40. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `break` để báo lỗi rồi tiếp tục code sau vòng. | Script có thể kết thúc thành công giả. | Lưu cờ lỗi rồi `return`/`exit` đúng hợp đồng. |
| Dùng `continue` trước bước tăng counter của `while`. | Vòng có thể chạy vô hạn. | Cập nhật trạng thái trước `continue`. |
| Tưởng `break` trong vòng lồng đôi sẽ thoát cả hai. | Vòng ngoài tiếp tục xử lý. | Dùng `break 2`, flag hoặc function. |
| Dùng `continue 2` mà không hiểu số mức. | Bỏ qua cả phần còn lại của vòng ngoài. | Vẽ lại mức lồng và test từng nhánh. |
| Coi `case` là vòng lặp. | Hiểu sai `break` trong `case`. | `break` tác động lên vòng bao quanh. |
| Dùng `for x in $*` với đối số chứa dấu cách. | Một đối số bị chia thành nhiều item. | Dùng `for x in "$@"`. |
| Dùng `while read line` cho dữ liệu cần giữ backslash/khoảng trắng. | Dữ liệu bị biến đổi. | `IFS= read -r line`. |
| Quên dòng cuối thiếu newline. | Mất bản ghi cuối. | Dùng điều kiện `read ... || [ -n "$line" ]`. |
| Đặt `while` sau pipe rồi muốn dùng biến count ở ngoài. | Biến có thể được cập nhật trong subshell. | Dùng input redirection hoặc thiết kế kênh kết quả. |
| Một lệnh trong thân đọc cùng stdin. | Vòng mất dòng dữ liệu. | Dùng FD riêng cho `read`, ví dụ FD 3. |
| Retry không có max attempts hoặc timeout. | Job treo, tăng tải CPU/network. | Thêm giới hạn và backoff, xử lý cancel. |
| Retry cả lỗi xác thực hoặc sai cú pháp. | Không thể tự phục hồi, có thể tăng rủi ro. | Phân loại mã lỗi trước khi quyết định thử lại. |
| Tin rằng `set -e` giải quyết mọi lỗi vòng lặp. | Có thể bỏ sót ngữ cảnh miễn trừ. | Dùng `if`, lưu status và nhánh rõ ràng. |
| Dùng `((i++))` với `set -e` trong Bash. | Status `1` khi giá trị cũ bằng `0`; script dừng. | Dùng `i=$((i + 1))` hoặc điều khiển phù hợp. |
| Coi EOF của `read` là lỗi ứng dụng. | Báo thất bại khi đã đọc xong bình thường. | Phân biệt kết thúc dữ liệu và lỗi thực sự. |
| Sao chép `break`/`continue` Bash vào CMD. | CMD không hiểu như vòng lặp Bash. | Dùng `if`/`goto` hoặc PowerShell. |
| Dùng `break` trong `ForEach-Object` như `foreach` PowerShell. | Phạm vi điều khiển có thể khác dự tính. | Dùng cấu trúc ngôn ngữ nếu cần break dự đoán được. |

## 41. Bài tập tự kiểm tra

### Bài 1 — Khác biệt cơ bản

**Hỏi:** `continue`, `break`, `return` và `exit` ảnh hưởng phạm vi nào?

**Đáp án:** `continue` bỏ phần còn lại của lượt lặp; `break` rời vòng; `return` rời function với status; `exit` kết thúc shell/script hiện tại.

### Bài 2 — Dự đoán kết quả

```sh
for x in 1 2 3 4; do
    [ "$x" -eq 2 ] && continue
    [ "$x" -eq 4 ] && break
    printf '%s\n' "$x"
done
```

**Đáp án:** In `1` và `3`. Lượt `2` bị bỏ, tới `4` thì dừng vòng.

### Bài 3 — Vòng vô hạn

```sh
n=0
while [ "$n" -lt 3 ]; do
    [ "$n" -eq 1 ] && continue
    n=$((n + 1))
done
```

**Hỏi:** Tại sao có thể lặp mãi?

**Đáp án:** Tại `n=1`, `continue` luôn bỏ lệnh tăng biến; điều kiện `1 < 3` luôn đúng. Cập nhật biến trước nhánh `continue`.

### Bài 4 — `until`

**Hỏi:** `until [ "$n" -ge 5 ]` tiếp tục khi nào?

**Đáp án:** Khi điều kiện `[ "$n" -ge 5 ]` trả status khác `0`, tức `n` chưa đạt `5`, nếu `n` là số nguyên hợp lệ.

### Bài 5 — `break` trong case

**Hỏi:** `break` nằm trong nhánh `case` bên trong `while` dừng `case` hay `while`?

**Đáp án:** Nó dừng vòng `while` gần nhất; `case` tự có dấu `;;` kết thúc từng nhánh.

### Bài 6 — `break 2`

**Hỏi:** Khi đang ở vòng trong của hai vòng lồng nhau, `break 2` đưa điều khiển tới đâu?

**Đáp án:** Lệnh sau **cả hai vòng**, không chạy phần thân còn lại của vòng ngoài ở lượt hiện tại.

### Bài 7 — `continue 2`

**Hỏi:** `continue 2` trong hai vòng `for` lồng nhau hoạt động thế nào?

**Đáp án:** Bỏ phần còn lại của các vòng liên quan ở lượt hiện tại và chuyển tới lượt kế tiếp của **vòng ngoài**.

### Bài 8 — Dòng cuối thiếu newline

**Hỏi:** Viết một mẫu `while read` giữ phần dữ liệu cuối dù file không kết thúc bằng newline.

**Đáp án:**

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '%s\n' "$line"
done < 'input.txt'
```

### Bài 9 — Pipeline và biến

**Hỏi:** Vì sao `printf 'a\nb\n' | while read ...; do count=...; done` có thể không cập nhật `count` phía ngoài?

**Đáp án:** Vòng `while` có thể chạy trong subshell của pipeline. Dùng file input redirection hoặc cơ chế truyền kết quả rõ ràng.

### Bài 10 — Retry

**Hỏi:** Một script retry khi lỗi mạng. Điều kiện kết thúc tối thiểu cần có là gì?

**Đáp án:** Thành công thì `break`/`return`; nếu thất bại quá số lượt hoặc deadline thì dừng với status rõ; thường cần khoảng nghỉ và phân loại lỗi có thể retry.

### Bài 11 — PowerShell

**Hỏi:** Trong PowerShell, `break`/`continue` của `foreach (...) {}` có cùng phạm vi với việc đặt chúng trong `ForEach-Object {}` không?

**Đáp án:** Không nên giả định giống hệt. `foreach` là cấu trúc ngôn ngữ, còn `ForEach-Object` là cmdlet pipeline và scriptblock có quy tắc điều khiển riêng.

### Bài 12 — CMD

**Hỏi:** CMD batch có `continue` và `break` trực tiếp cho `for /L` không?

**Đáp án:** Không theo cú pháp vòng lặp của Bash/PowerShell. Dùng điều kiện `if` để bỏ phần xử lý của lượt hoặc `goto` ra nhãn sau vòng khi cần dừng sớm.

### Bài 13 — Lỗi với `break`

Một vòng gặp file không đọc được, gọi `break`, sau đó script chạy `printf 'Completed\n'` và kết thúc `0`. **Hỏi:** Có phù hợp khi không đọc được file là lỗi nghiêm trọng?

**Đáp án:** Không. Phải dùng `return`/`exit` thích hợp hoặc lưu mã lỗi rồi trả nó sau cleanup; `break` chỉ rời vòng.

### Bài 14 — Điều kiện `while` trả nonzero

**Hỏi:** Một `while [ "$n" -lt 4 ]` dừng khi `n=4`. Đây có tự là lỗi chương trình vì điều kiện trả status `1` không?

**Đáp án:** Không. Status false của điều kiện vòng lặp là cơ chế dừng bình thường, không tự chứng minh thất bại nghiệp vụ.

### Bài 15 — Giới hạn số dòng

**Hỏi:** Nếu kiểm tra giới hạn ở đầu **thân** của `while read`, tại sao có thể đã đọc thêm một dòng trước khi `break`?

**Đáp án:** Điều kiện `read` đã lấy dòng từ stdin để bắt đầu lượt mới. Muốn không tiêu thụ dòng dư, cần thiết kế kiểm tra giới hạn **trước bước đọc tiếp theo**.

### Bài 16 — Đọc qua FD 3

**Hỏi:** Vì sao dùng `read -r line <&3` với `done 3< file` có thể hữu ích?

**Đáp án:** Nó tách kênh đọc của vòng khỏi stdin mặc định mà các lệnh khác trong thân có thể tiêu thụ, đồng thời giữ trạng thái đọc trong cùng FD.

## 42. Checklist trước khi triển khai

- [ ] Mỗi vòng có điều kiện kết thúc **có thể đạt tới**?
- [ ] Mỗi nhánh `continue` có bỏ qua thao tác cập nhật trạng thái thiết yếu không?
- [ ] `break` đang rời đúng vòng, nhất là khi có vòng lồng nhau?
- [ ] Đã phân biệt lỗi cần `return`/`exit` với sự kiện chỉ cần `break`?
- [ ] Vòng retry có max attempts, timeout/deadline, backoff và chính sách hủy?
- [ ] Mã lỗi của công cụ được phân loại theo tài liệu, không retry mọi nonzero?
- [ ] Có trường hợp EOF bình thường, không khớp, input rỗng hoặc thiếu newline cần xử lý?
- [ ] Vòng `while read` có giữ whitespace/backslash như yêu cầu?
- [ ] Có lệnh nào trong thân cùng đọc stdin làm mất dữ liệu?
- [ ] Vòng nằm trong pipeline có thể chạy trong subshell không?
- [ ] Có thu và truyền đúng mã thoát khi công việc thất bại không?
- [ ] Có dùng `set -e` hay arithmetic command làm thay đổi status bất ngờ?
- [ ] Có xử lý cleanup mà không che kết quả tác vụ chính?
- [ ] Có rủi ro vòng gọi mạng quá nhanh hoặc chạy vô hạn khi một dịch vụ lỗi?
- [ ] Đã kiểm tra khác biệt POSIX sh, Bash, PowerShell và CMD?
- [ ] Đã thử mọi nhánh dừng: dừng sớm, hết danh sách, giới hạn, lỗi và hủy?

## 43. Tổng kết

**`continue` bỏ phần còn lại của một lượt, `break` rời vòng lặp, `return` rời function và `exit` kết thúc shell/script hiện tại.** Đó là bốn cơ chế khác nhau; không nên dùng lẫn khi thiết kế một chương trình tự động hóa.

Trong POSIX `sh` và Bash, hãy đặc biệt chú ý điều kiện của `while`/`until`, cập nhật trạng thái **trước `continue`**, ý nghĩa của `break n` và `continue n` trong vòng lồng nhau, cũng như tác động của pipeline/subshell khi dùng `while read`. **EOF thông thường không đồng nghĩa lỗi I/O**, và `break` không tự động báo một script đã thất bại.

Một vòng lặp đáng tin cậy có **điều kiện dừng rõ**, giới hạn số lượt hoặc thời gian khi cần, cách xử lý lỗi có chủ đích, dữ liệu stdout sạch và mã thoát phù hợp cho bên gọi. Khi đổi sang PowerShell hoặc CMD, phải dùng cú pháp và mô hình điều khiển của chính shell đó thay vì sao chép máy móc từ Bash.

Hiểu đúng `break`, `continue` và điều kiện kết thúc giúp script **dễ kiểm thử, không treo vô hạn, không bỏ sót dữ liệu và an toàn hơn khi chạy trong CI/CD hoặc môi trường sản xuất**.
