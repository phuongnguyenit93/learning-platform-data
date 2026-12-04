# Thay thế lệnh và ảnh hưởng tới ký tự xuống dòng cuối

Một lệnh Bash có thể in đúng ba dòng ra terminal, nhưng khi lấy đầu ra ấy bằng `$(command)` rồi lưu vào biến, bạn phát hiện dấu xuống dòng cuối đã biến mất. Đây không phải lỗi của `printf` hay lỗi mã hóa tệp: đó là một quy tắc của **command substitution** (thay thế lệnh) trong Bash và những shell tương thích. Nếu không biết quy tắc này, script có thể làm sai định dạng tệp, thay đổi thông điệp gửi qua API hoặc vô tình loại bỏ những dòng trống có ý nghĩa.

Trong chương **Mở rộng biểu thức** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này làm rõ cách đưa đầu ra của một lệnh vào đối số hoặc biến, đặc biệt là **việc loại bỏ các ký tự xuống dòng LF ở cuối kết quả**. Chúng ta cũng xem xét quoting, phân tách đối số, pipeline, luồng stdout/stderr, mã thoát và sự khác nhau với PowerShell. Mục tiêu không chỉ là nhớ cú pháp mà là viết script có kết quả **dễ dự đoán và kiểm tra**.

Sau khi học, bạn có thể:

- Giải thích ý nghĩa của `$(command)` và cú pháp dấu backtick cũ trong Bash.
- Dự đoán chính xác những ký tự LF nào sẽ bị bỏ khỏi đầu ra khi thay thế lệnh.
- Phân biệt **dấu xuống dòng nằm giữa chuỗi** với **những dấu xuống dòng ở cuối chuỗi**.
- Dùng quoting để tránh word splitting và pathname expansion khi nhận đầu ra lệnh.
- Nhận biết trường hợp không nên dùng command substitution để đọc tệp hoặc dữ liệu nhị phân.
- Bảo toàn dấu xuống dòng cuối bằng một kỹ thuật phù hợp, đồng thời kiểm tra mã thoát.
- Phân biệt Bash `$(command)` với subexpression `$(...)` trong PowerShell.

## 1. Thay thế lệnh là gì?

**Command substitution** là cơ chế shell thực hiện một lệnh (hoặc tập lệnh), thu **đầu ra chuẩn – stdout** của nó, rồi thay biểu thức bằng nội dung đầu ra đó.

Ví dụ trong Bash:

```bash
today=$(date +%F)
printf 'Ngày hôm nay: %s\n' "$today"
```

Nếu ngày tại thời điểm chạy là 2026-12-04, đầu ra có thể là:

```text
Ngày hôm nay: 2026-12-04
```

Quá trình diễn ra về mặt ý tưởng:

1. Bash gặp `$(date +%F)` trong phép gán.
2. Bash thực thi `date +%F` trong môi trường thay thế lệnh.
3. Bash thu stdout của `date`.
4. Bash **xóa các ký tự LF nằm liên tiếp ở cuối** nội dung được thu.
5. Giá trị còn lại trở thành giá trị của biến `today`.

Điểm số 4 đặc biệt quan trọng: `date` thông thường in thêm dấu xuống dòng sau ngày, nhưng biến `today` không chứa dấu xuống dòng đó.

```mermaid
flowchart TD
    A["Bash gặp biểu thức $(command)"] --> B["Thực hiện command"]
    B --> C["Thu byte stdout"]
    C --> D["Bỏ tất cả LF liên tiếp ở cuối"]
    D --> E["Thay biểu thức bằng dữ liệu còn lại"]
    E --> F["Tiếp tục quoting, splitting hoặc truyền đối số theo ngữ cảnh"]
```

Sơ đồ tập trung vào phần kết quả cần hiểu; thứ tự xử lý các loại mở rộng trong Bash còn phụ thuộc ngữ cảnh cụ thể của biểu thức.

## 2. Quy tắc trọng tâm: bỏ **tất cả** LF cuối, không phải chỉ một

Trong Bash, kết quả của `$(command)` sẽ bị loại bỏ **mọi ký tự newline LF ở cuối**. LF thường là byte hexadecimal `0A` trong dữ liệu văn bản kiểu Unix.

Thử ba lệnh sau:

```bash
one=$(printf 'A\n')
two=$(printf 'A\n\n')
three=$(printf 'A\n\n\n')

printf '<%s>\n' "$one"
printf '<%s>\n' "$two"
printf '<%s>\n' "$three"
```

Kết quả:

```text
<A>
<A>
<A>
```

Mặc dù `printf` đã tạo lần lượt một, hai và ba dấu xuống dòng cuối, cả ba biến đều chứa đúng chữ `A`. Các dấu `<` và `>` ở ví dụ được thêm khi in để dễ thấy ranh giới của giá trị.

Một bảng dự đoán:

| Stdout mà lệnh tạo ra | Nội dung sau `$(...)` trong Bash |
| --- | --- |
| `A` | `A` |
| `A\n` | `A` |
| `A\n\n\n` | `A` |
| `A\nB\n` | `A\nB` |
| `\n\n` | Chuỗi rỗng |
| Không có stdout | Chuỗi rỗng |

Trong bảng, ký hiệu `\n` mô tả **một ký tự LF thực sự**, không phải hai ký tự backslash và chữ `n`. Điều này giúp phân biệt dữ liệu đầu ra với cách viết dữ liệu ở mã nguồn.

## 3. Dấu xuống dòng ở giữa chuỗi vẫn được giữ

Command substitution **không xóa mọi dấu xuống dòng**. Nó chỉ bỏ đoạn LF liên tiếp tại **cuối kết quả**.

Ví dụ:

```bash
text=$(printf 'dòng một\ndòng hai\n\n')
printf '<%s>\n' "$text"
```

Kết quả hiển thị:

```text
<dòng một
dòng hai>
```

LF giữa `dòng một` và `dòng hai` vẫn còn, vì phía sau nó là dữ liệu `dòng hai`. Hai LF xuất hiện sau `dòng hai` đều bị loại bỏ.

Một cách tư duy chính xác:

```text
stdout gốc:      d ò n g _ m ộ t [LF] d ò n g _ h a i [LF] [LF]
                                |                        \_____/
                                |                    bị loại bỏ
                              còn lại

giá trị biến:     d ò n g _ m ộ t [LF] d ò n g _ h a i
```

Nếu ý nghĩa của dữ liệu phụ thuộc vào việc có một hay nhiều dòng trống ở cuối, không thể chỉ nhìn giá trị biến sau `$(...)` để khôi phục số dòng trống ban đầu.

## 4. Dùng `printf` và `od` để kiểm chứng từng byte

Terminal hiển thị ký tự xuống dòng bằng cách di chuyển vị trí in, nên khó nhìn bằng mắt. Hãy dùng `printf` và công cụ xem byte như `od`:

```bash
text=$(printf 'A\nB\n\n')

# In giá trị biến không tự thêm LF
printf '%s' "$text" | od -An -tx1
```

Kết quả dự kiến:

```text
 41 0a 42
```

Trong hệ mã ASCII/UTF-8:

- `41` là chữ `A`.
- `0a` là một ký tự LF ở giữa.
- `42` là chữ `B`.

Không còn `0a` nào sau `42`. Để so sánh với stdout **trước khi thay thế lệnh**, chạy:

```bash
printf 'A\nB\n\n' | od -An -tx1
```

Kết quả:

```text
 41 0a 42 0a 0a
```

**Tại sao dùng `printf '%s'` chứ không dùng `echo`?** Vì `echo` thường tự thêm một dấu xuống dòng, có thể khiến bạn tưởng giá trị biến vẫn chứa LF cuối. Hơn nữa, việc `echo` xử lý chuỗi bắt đầu bằng `-n` hoặc chứa backslash có khác biệt giữa các shell. Khi cần quan sát chính xác dữ liệu, `printf` đáng tin cậy hơn.

## 5. Quoting quyết định giữ một đối số hay tách thành nhiều đối số

Hai vấn đề khác nhau thường bị nhầm:

1. **Command substitution loại LF cuối** khi tạo kết quả.
2. **Word splitting và globbing** có thể xử lý tiếp kết quả nếu phép thay thế không được quote.

Ví dụ:

```bash
result=$(printf 'một hai\nba\n')

# Một đối số, có dấu cách và LF nội bộ:
printf '<%s>\n' "$result"

# Không quote: Bash có thể chia theo khoảng trắng và LF:
printf '<%s>\n' $result
```

Lời gọi đầu:

```text
<một hai
ba>
```

Lời gọi thứ hai thường cho:

```text
<một>
<hai>
<ba>
```

Quy tắc thực hành:

```bash
# Giữ nguyên một đối số:
command "$(some_command)"

# Truyền kết quả đã lưu trong biến thành một đối số:
command "$result"
```

Không quote kết quả command substitution khi bạn muốn **giữ nguyên một chuỗi**, đặc biệt là đường dẫn có khoảng trắng, ký tự `*` hoặc dấu `[`. Khi không quote, pathname expansion sau word splitting còn có thể biến một mẫu thành **nhiều tên tệp**.

Quoting **không giữ lại LF cuối** đã bị command substitution xóa. Nó chỉ ngăn các giai đoạn tách từ/mở rộng bổ sung sau đó.

## 6. Dùng `$(...)` bên trong nháy kép và nháy đơn

Trong Bash, command substitution được thực hiện trong chuỗi **nháy kép**, nhưng **không** được thực hiện trong chuỗi **nháy đơn**:

```bash
printf 'Kết quả: <%s>\n' "$(printf 'hello\n')"
printf 'Kết quả: <%s>\n' '$(printf "hello\n")'
```

Kết quả:

```text
Kết quả: <hello>
Kết quả: <$(printf "hello\n")>
```

Nháy kép giữ kết quả thay thế lệnh thành một phần của cùng một đối số; nháy đơn giữ nguyên các ký tự của biểu thức.

Một trường hợp nối nội dung:

```bash
name=$(printf 'team A\n')
file="./reports/$name.txt"
printf '%s\n' "$file"
```

Kết quả là `./reports/team A.txt`. LF cuối từ `printf` không xuất hiện trong tên tệp, nhưng dấu cách trong `team A` vẫn được giữ vì phép gán và thao tác truyền biến có quoting phù hợp.

Đừng suy luận rằng một dấu nháy ở **bên trong chuỗi kết quả của lệnh** sẽ được Bash phân tích lại thành cú pháp quoting. Shell không tự động phân tích lại dữ liệu được đưa vào từ kết quả command substitution.

## 7. Thay thế lệnh có thể dùng trực tiếp trong đối số

Kết quả lệnh không nhất thiết phải gán cho biến trước:

```bash
printf 'Thư mục hiện tại: %s\n' "$(pwd)"
printf 'Ngày: %s\n' "$(date +%F)"
```

Ví dụ thực tế khi tạo tên tệp báo cáo:

```bash
report_name="report-$(date +%Y%m%d).txt"
printf 'Tên báo cáo: %s\n' "$report_name"
```

Điều này hoạt động thuận tiện bởi `date` thường in LF cuối dòng, và command substitution loại LF đó.

Với đầu ra nhiều dòng, hãy cân nhắc xem việc nhét dữ liệu vào **một đối số** có phù hợp với chương trình nhận hay không. Một công cụ có thể chấp nhận ký tự xuống dòng trong đối số nhưng có thể không mong đợi hoặc không xử lý đúng trường hợp đó.

## 8. Cú pháp backtick cũ và lý do ưu tiên `$(...)`

Bash còn hỗ trợ cú pháp command substitution cũ bằng **cặp dấu backtick**:

```bash
today=`date +%F`
printf '%s\n' "$today"
```

Nó cũng thu stdout và loại LF cuối. Tuy nhiên, backtick dễ gây khó đọc khi có nhiều dấu nháy hoặc lệnh thay thế lồng nhau:

```bash
# Cú pháp hiện đại, dễ lồng và dễ đọc:
value=$(printf 'Giá trị: %s\n' "$(date +%F)")
printf '%s\n' "$value"
```

Với Bash và nhiều shell tương thích POSIX, nên ưu tiên `$(command)` khi viết script mới. Tuy nhiên, **đừng nhầm** cú pháp này với `$(...)` của PowerShell: tên giống nhau nhưng có khác biệt về dữ liệu và ngữ nghĩa, được giải thích ở phần sau.

## 9. Command substitution thu stdout; stderr không tự đi vào biến

Một tiến trình thường có ít nhất ba luồng tiêu chuẩn:

- **stdin**: luồng đầu vào chuẩn.
- **stdout**: luồng đầu ra chuẩn, được command substitution thu lại.
- **stderr**: luồng lỗi chuẩn, thường vẫn hiển thị ở terminal hoặc đi theo chuyển hướng riêng.

Ví dụ:

```bash
message=$(
  printf 'thành công\n'
  printf 'cảnh báo\n' >&2
)

printf 'Giá trị biến: <%s>\n' "$message"
```

Kết quả hiển thị thông thường:

```text
cảnh báo
Giá trị biến: <thành công>
```

Vì `cảnh báo` được ghi vào stderr, nó không nằm trong `message`. Nếu thực sự muốn thu cả stdout và stderr, có thể chuyển stderr vào stdout của nhóm lệnh:

```bash
combined=$(
  {
    printf 'thành công\n'
    printf 'cảnh báo\n' >&2
  } 2>&1
)

printf '<%s>\n' "$combined"
```

Ở trường hợp này, cả hai dòng có thể xuất hiện trong `combined`, và **những LF cuối của stdout sau khi đã trộn luồng** vẫn bị loại bỏ. Nhưng đừng gộp stderr một cách mặc định: thông báo lỗi và dữ liệu kết quả có mục đích khác nhau; trộn chúng có thể làm hỏng định dạng hoặc để lộ thông tin chẩn đoán nhạy cảm.

## 10. Mã thoát không phải nội dung stdout

Command substitution lấy **dữ liệu stdout** chứ không tự chuyển **mã thoát** thành nội dung chuỗi. Một chương trình có thể in văn bản rồi trả mã thoát khác 0:

```bash
if output=$(sh -c 'printf "partial\n"; exit 7'); then
  printf 'Thành công: %s\n' "$output"
else
  status=$?
  printf 'Lỗi mã %s; stdout thu được: <%s>\n' "$status" "$output" >&2
fi
```

Ở ví dụ này, `output` chứa `partial` vì LF cuối đã bị xóa; điều kiện kiểm tra nhận mã thoát `7`. Dữ liệu đã xuất ra **trước khi lỗi** vẫn có thể được thu lại.

Với một phép gán đơn giản:

```bash
output=$(some_command)
status=$?
```

`status` thường là trạng thái của command substitution cuối trong phép gán đó. Tuy nhiên, có một bẫy khi dùng lệnh builtin như `local`:

```bash
example() {
  local output
  if output=$(some_command); then
    printf 'OK: %s\n' "$output"
  else
    printf 'Không thể lấy dữ liệu\n' >&2
    return 1
  fi
}
```

Nên **khai báo `local` và gán kết quả ở hai bước** để tránh việc mã thoát của builtin `local` che mất trạng thái thất bại của lệnh bên trong. Mã thoát phải được kiểm tra ngay sau phép gọi liên quan, trước khi chạy một lệnh khác ghi đè `$?`.

## 11. Thay thế lệnh thường chạy trong môi trường subshell

Trong Bash, nội dung của command substitution thường được thực hiện trong **môi trường subshell**. Thay đổi biến shell bên trong nó không tự phản ánh trở lại shell gọi:

```bash
state=before

captured=$(
  state=inside
  printf '%s\n' "$state"
)

printf 'Biến cha: %s\n' "$state"
printf 'Đã thu: %s\n' "$captured"
```

Kết quả:

```text
Biến cha: before
Đã thu: inside
```

**Tác dụng phụ bên ngoài vẫn có thể xảy ra**: lệnh bên trong có thể ghi tệp, gửi yêu cầu mạng hoặc thay đổi tài nguyên ngoài shell. Quy tắc subshell chỉ giải thích vì sao những thay đổi đối với biến và trạng thái shell nội bộ không truyền ngược trực tiếp.

Ngoài ra, hành vi của `set -e` (*errexit*) trong command substitution có những ngoại lệ và khác biệt tùy phiên bản hoặc chế độ Bash. Đừng phụ thuộc vào `set -e` để tự kiểm soát mọi thất bại bên trong `$(...)`; khi độ tin cậy quan trọng, hãy kiểm tra mã thoát một cách tường minh.

## 12. Vì sao không nên dùng command substitution để sao chép nguyên vẹn tệp?

Xét lệnh:

```bash
content=$(cat -- "./report.txt")
```

Nếu `report.txt` kết thúc bằng một hoặc nhiều LF, `content` **không còn chứa** những LF ấy. Nếu sau đó ghi lại bằng:

```bash
printf '%s' "$content" > "./copy.txt"
```

thì `copy.txt` không nhất thiết giống byte-for-byte với `report.txt`. Thậm chí nếu người viết dùng:

```bash
printf '%s\n' "$content" > "./copy.txt"
```

thì đây là thao tác **thêm đúng một LF mới**, không phục hồi được số LF cuối ban đầu.

Khi cần **sao chép tệp chính xác**, dùng công cụ đọc/ghi tệp trực tiếp thay vì biến shell:

```bash
cp -- "./report.txt" "./copy.txt"
```

Hoặc nếu cần chuyển dữ liệu thô tới một chương trình, có thể dùng redirection/pipeline tùy yêu cầu:

```bash
some_program < "./report.txt"
cat -- "./report.txt" | some_program
```

Hai phương án sau không tự gói nội dung tệp thành biến và không chịu quy tắc cắt LF cuối của command substitution. Chọn cách phù hợp với cách chương trình nhận stdin, xử lý mã thoát và pipeline.

## 13. Cách bảo toàn LF cuối khi bắt buộc phải lưu dữ liệu văn bản vào biến Bash

Trong một số script, bạn cần giữ **đúng số lượng LF cuối** nhưng vẫn muốn lưu văn bản vào biến. Một mẹo là **thêm một ký tự đánh dấu không phải LF vào cuối stdout trong cùng command substitution**, rồi bỏ đúng ký tự đánh dấu ấy sau khi thu kết quả.

Ví dụ:

```bash
raw=$(
  printf 'A\nB\n\n'
  printf '.'
)

# Bỏ duy nhất dấu '.' cuối do chính ta thêm:
raw=${raw%.}

printf '%s' "$raw" | od -An -tx1
```

Kết quả:

```text
 41 0a 42 0a 0a
```

**Vì sao hoạt động?** Trước khi thay thế lệnh kết thúc, stdout không kết thúc bằng LF mà kết thúc bằng dấu `.`. Bash vì vậy không xóa hai LF nằm ngay trước dấu `.`. Sau đó, thao tác `${raw%.}` chỉ xóa đúng một dấu chấm cuối cùng do script thêm, để lại những LF ban đầu.

Kỹ thuật này có những giới hạn cần biết:

1. Nó chỉ phù hợp với **văn bản không chứa byte NUL**, vì biến Bash không thể lưu byte NUL.
2. Dấu chấm phải được thêm **sau toàn bộ dữ liệu** trong cùng kết quả command substitution.
3. Nếu chỉ viết `raw=$(some_command; printf '.')`, mã thoát của `printf` có thể che lỗi của `some_command`. Cần kiểm tra trạng thái riêng khi lệnh nguồn có thể thất bại.
4. Dùng `${raw%.}` để bỏ **chỉ ký tự đánh dấu cuối**, không dùng một phép trim chung có thể xóa thêm dữ liệu hợp lệ.

Một ví dụ giữ trạng thái lỗi đồng thời bảo toàn LF cuối:

```bash
raw=$(
  cat -- "./report.txt"
  source_status=$?
  printf '.'
  exit "$source_status"
)
status=$?
raw=${raw%.}

if (( status != 0 )); then
  printf 'Không đọc được dữ liệu đầy đủ (status=%s)\n' "$status" >&2
else
  printf '%s' "$raw" > "./output.txt"
fi
```

Ví dụ này kiểm tra mã thoát của `cat` và không ghi tệp đích khi nguồn thất bại. Nó không tự biến biến shell thành nơi lưu dữ liệu nhị phân; với yêu cầu bảo toàn byte tuyệt đối, vẫn nên thao tác trực tiếp với tệp hoặc luồng.

## 14. Byte NUL, dữ liệu nhị phân và giới hạn của biến shell

Một biến Bash không thể lưu byte **NUL** (`00`). Nếu command substitution nhận stdout chứa NUL, những byte đó không được bảo toàn trong biến; các phiên bản Bash hiện đại có thể cảnh báo rằng chúng bỏ qua byte NUL trong command substitution.

Ví dụ chỉ nhằm quan sát:

```bash
binary_like=$(printf 'A\0B\n')
printf '%s' "$binary_like" | od -An -tx1
```

Trên Bash thông thường, kết quả chỉ còn các byte cho `AB` (và LF cuối cũng đã bị loại bỏ). Hành vi cảnh báo và xử lý có thể khác giữa các phiên bản và shell; đừng sử dụng lối này làm phép biến đổi dữ liệu nhị phân.

Các lựa chọn an toàn hơn:

- Để dữ liệu nhị phân trong **tệp** và dùng công cụ sao chép phù hợp.
- Truyền dữ liệu giữa các chương trình qua **pipe** mà không đưa vào biến shell.
- Nếu ứng dụng thật sự cần biểu diễn dữ liệu trong biến chuỗi, sử dụng **mã hóa văn bản có hợp đồng rõ ràng** như Base64 rồi giải mã ở chương trình nhận; cần nhớ command substitution vẫn loại LF cuối của đầu ra mã hóa nếu có.

Không dựa vào việc `printf '%s' "$data"` in ra trông giống bản gốc để kết luận nội dung đã được bảo toàn byte-for-byte.

## 15. Trường hợp CRLF: không phải mọi ký tự xuống dòng đều giống nhau

Trên Unix, dòng văn bản thường kết thúc bằng LF (`0A`). Nhiều tệp Windows sử dụng cặp CRLF (`0D 0A`). Bash command substitution loại **LF ở cuối**, không tự động loại **CR** (`0D`).

Ví dụ:

```bash
value=$(printf 'A\r\n')
printf '%s' "$value" | od -An -tx1
```

Kết quả:

```text
 41 0d
```

Byte `0A` đã bị loại bỏ, nhưng `0D` vẫn còn trong biến. Vì vậy giá trị có thể nhìn như `A` trên terminal mà lại chứa một ký tự carriage return ẩn ở cuối. Khi dùng nó làm tên tệp, đối số hoặc giá trị so sánh, bạn có thể gặp lỗi khó hiểu.

Đừng tự động áp dụng `tr -d '\r'` với mọi đầu ra: thao tác ấy sẽ xóa **tất cả CR**, kể cả CR có thể mang ý nghĩa trong dữ liệu. Nếu cần chuẩn hóa CRLF, hãy làm dựa trên **hợp đồng định dạng của nguồn dữ liệu** và thử nghiệm trên mẫu thực.

## 16. Thay thế lệnh và pipeline có hai tầng mã thoát

Một lệnh thay thế có thể chứa pipeline:

```bash
result=$(producer | filter)
```

Trong Bash, nếu không có cấu hình khác, mã thoát của pipeline thường là mã thoát của **lệnh cuối**. Như vậy `producer` có thể thất bại nhưng `filter` trả 0, khiến script không phát hiện lỗi nguồn.

Bạn có thể cân nhắc chế độ `pipefail` trong Bash khi muốn pipeline thất bại nếu có thành phần thất bại:

```bash
set -o pipefail

if result=$(producer | filter); then
  printf 'Kết quả: %s\n' "$result"
else
  printf 'Pipeline thất bại\n' >&2
fi
```

Đoạn trên minh họa **cơ chế**; `producer` và `filter` là tên chỗ giữ ví dụ, phải thay bằng chương trình thật trước khi chạy. Khi bật `pipefail`, mã thoát của pipeline được xác định theo thành phần thất bại phù hợp, thay vì chỉ lệnh cuối.

Hãy nhớ hai khía cạnh độc lập: **stdout** có thể đã được thu một phần và bị xóa LF cuối, trong khi **mã thoát** cho biết phép chạy có thành công hay không. Đừng quyết định thành công chỉ bằng việc biến có khác chuỗi rỗng.

## 17. So sánh với PowerShell: `$(...)` không phải Bash command substitution

PowerShell cũng có cú pháp `$(...)`, nhưng ở đó nó là **subexpression**, cho phép đánh giá một biểu thức hoặc pipeline trong PowerShell. Nó không có cùng quy tắc “thu stdout byte rồi cắt mọi LF cuối” của Bash.

Ví dụ trong PowerShell:

```powershell
$name = 'Linh'
$message = "Xin chào, $($name.ToUpperInvariant())"
Write-Output $message
```

Đầu ra là `Xin chào, LINH`. Trong ngữ cảnh này, `$(...)` thực hiện lời gọi phương thức để tạo nội dung chuỗi; nó không cần chạy một chương trình ngoài.

PowerShell cũng có thể thu đầu ra lệnh vào biến:

```powershell
$items = Get-ChildItem -File
$names = $items | Select-Object -ExpandProperty Name
```

PowerShell truyền **đối tượng** trong pipeline và có cơ chế chuyển đầu ra nhiều đối tượng thành biến/mảng. Không nên suy luận rằng kết quả sẽ giống quá trình thu và cắt LF cuối của Bash.

Nếu mục tiêu là đọc **toàn bộ văn bản của tệp**, gồm những LF ở cuối, PowerShell có thể dùng:

```powershell
$text = Get-Content -LiteralPath '.\report.txt' -Raw
```

Tham số `-Raw` cho phép đọc nội dung văn bản thành một chuỗi nhiều dòng và thường giữ các ký tự xuống dòng có trong tệp. Ngược lại, `Get-Content` mặc định trả các dòng dưới dạng các đối tượng chuỗi và không giữ nguyên ranh giới xuống dòng như một khối byte duy nhất.

Đối với yêu cầu **bảo toàn dữ liệu nhị phân** ở PowerShell/.NET, dùng API đọc byte thích hợp như `[System.IO.File]::ReadAllBytes(...)` thay vì dùng biểu diễn chuỗi. Khi thu đầu ra chương trình native, PowerShell có cơ chế xử lý văn bản/đối số riêng theo phiên bản, không đồng nghĩa việc lưu nguyên byte stdout vào biến.

## 18. Phân biệt command substitution với process substitution

Trong Bash, hai cú pháp sau dễ bị nhầm:

```bash
# Command substitution: thay bằng stdout đã được xử lý
captured=$(printf 'A\n\n')

# Process substitution: tạo một đường dẫn/nguồn luồng để chương trình đọc
cat <(printf 'A\n\n')
```

`$(...)` dùng để tạo **văn bản kết quả** trong ngữ cảnh mở rộng của shell; `<(...)` là **process substitution**, cung cấp một đường dẫn đặc biệt (thường trỏ đến luồng) để chương trình đọc.

Ở ví dụ thứ hai, `cat` nhận nguồn luồng và in cả hai LF theo dữ liệu nhận được, vì không có bước lưu nội dung vào biến thông qua command substitution. `<(...)` là tính năng của Bash và một số shell khác; nó không phải cú pháp POSIX `sh` chung và không nên sao chép trực tiếp sang PowerShell.

Nếu mục tiêu chỉ là truyền stdout của chương trình này vào stdin của chương trình khác, **pipeline** thường là hình thức dễ hiểu nhất:

```bash
printf 'A\n\n' | cat
```

Pipeline không tự áp dụng quy tắc cắt LF cuối của `$(...)`. Đừng nhầm “một chương trình đọc luồng đầu vào” với “shell thu toàn bộ stdout rồi biến thành nội dung đối số”.

## 19. Quy trình chẩn đoán khi mất dòng cuối hoặc sai nội dung

Khi một script tạo tệp thiếu dấu xuống dòng cuối hoặc đối số bị chia sai, hãy kiểm tra theo thứ tự:

1. **Xác định shell thực tế**: Bash, Zsh, PowerShell hay `cmd.exe`? Không áp dụng một quy tắc cho mọi shell.
2. **Tìm vị trí command substitution**: có `$(command)` hoặc backtick trong Bash không?
3. **Kiểm tra stdout gốc bằng byte**: dùng `command | od -An -tx1` trên dữ liệu thử không nhạy cảm, không dùng `echo` làm bằng chứng.
4. **Kiểm tra giá trị sau thay thế**: `printf '%s' "$result" | od -An -tx1` để xem LF nào còn lại.
5. **Kiểm tra quoting**: `"$(command)"` hoặc `"$result"` có bảo toàn dấu cách và LF nội bộ thành một đối số không?
6. **Phân biệt stdout/stderr**: thông báo lỗi có nằm trên stderr không? Có vô tình gộp luồng bằng `2>&1`?
7. **Kiểm tra mã thoát**: lệnh nguồn hoặc một lệnh trong pipeline có thất bại không? Có bị che bởi `local` hay `printf` thêm sentinel không?
8. **Xác định mục tiêu dữ liệu**: chỉ cần giá trị ngắn đã bỏ LF cuối, cần khối văn bản giữ nguyên LF, hay cần byte-for-byte?
9. **Chọn cơ chế phù hợp**: command substitution cho giá trị ngắn; sentinel nếu cần giữ LF với văn bản; file/pipe/API đọc byte nếu yêu cầu bảo toàn dữ liệu thô.

Khi phân tích trên dữ liệu thực, tránh in token, mật khẩu, khóa truy cập hoặc toàn bộ nội dung nhạy cảm ra log. Hãy tái hiện lỗi với chuỗi thử như `A\nB\n\n` trước khi thao tác lên dữ liệu quan trọng.

## 20. Bài tập thực hành

**Bài 1 — Dự đoán LF cuối.** Không chạy ngay, hãy dự đoán kết quả của `text=$(printf 'hello\n\n\n')` rồi `printf '<%s>\n' "$text"`. Có bao nhiêu LF trong giá trị biến?

**Bài 2 — LF nội bộ.** Với `text=$(printf 'a\nb\n\n')`, dùng `od -An -tx1` để chứng minh LF ở giữa được giữ lại trong khi LF cuối bị xóa.

**Bài 3 — Quoting.** Tạo `text=$(printf 'one two\nthree\n')`, sau đó so sánh `printf '<%s>\n' "$text"` và `printf '<%s>\n' $text`. Giải thích vì sao số đối số khác nhau.

**Bài 4 — Chuỗi rỗng.** Nếu stdout chỉ có ba LF, command substitution trả giá trị gì? Phân biệt trường hợp đó với một lệnh không in stdout nhưng trả mã thoát lỗi.

**Bài 5 — Khôi phục LF cuối.** Dùng kỹ thuật thêm ký tự sentinel và `${value%.}` để bảo toàn ba LF ở cuối chuỗi. Kiểm tra bằng `od`, không chỉ nhìn màn hình.

**Bài 6 — Mã thoát.** Viết một lệnh in `partial` rồi thoát mã `7`. Dùng `if output=$(...)` để thu stdout và kiểm tra mã thoát mà không nhầm “có đầu ra” với “thành công”.

**Bài 7 — CRLF.** Dự đoán byte của biến sau `value=$(printf 'A\r\n')`. Vì sao `0D` vẫn còn khi `0A` bị loại bỏ?

**Bài 8 — Tệp văn bản.** Tạo tệp thử có hai LF cuối. So sánh byte tệp gốc với tệp ghi lại từ `content=$(cat file)` và `printf '%s' "$content"`. Nêu cách sao chép nếu cần giữ nguyên byte.

**Bài 9 — Process substitution và pipeline.** So sánh `cat <(printf 'A\n\n')`, `printf 'A\n\n' | cat` và `text=$(printf 'A\n\n')`. Trường hợp nào chịu quy tắc cắt LF cuối?

**Bài 10 — Bash và PowerShell.** Giải thích vì sao `$(...)` trong PowerShell được gọi là subexpression, không phải công cụ bảo toàn hoặc loại bỏ LF theo đúng quy tắc của Bash. Dùng `Get-Content -Raw` để nêu cách đọc văn bản nhiều dòng trong PowerShell.

## 21. Ghi nhớ

- **Bash command substitution `$(command)` thu stdout và bỏ tất cả LF liên tiếp ở cuối**, không chỉ một LF.
- **LF nằm giữa dữ liệu vẫn được giữ** trong kết quả thay thế lệnh; việc tách từ sau đó là cơ chế khác.
- **Nháy kép bảo toàn ranh giới đối số** khi dùng kết quả `"$(command)"` hoặc `"$variable"`, nhưng không thể phục hồi LF cuối đã bị cắt.
- **Đừng dùng `echo` để kiểm chứng byte**: dùng `printf '%s'` kết hợp `od` trên dữ liệu thử.
- **Mã thoát và stdout là hai thông tin độc lập**; kiểm tra thất bại của chương trình và pipeline trước khi tin dữ liệu thu được.
- **Không dùng biến Bash để lưu dữ liệu nhị phân hay sao chép tệp byte-for-byte**; byte NUL không được bảo toàn và LF cuối bị xóa.
- **Kỹ thuật thêm sentinel rồi loại bỏ sentinel** có thể bảo toàn LF cuối của văn bản, nhưng cần kiểm soát lỗi nguồn.
- **`$(...)` trong PowerShell mang ý nghĩa subexpression**, không được mặc định có cùng quy tắc xử lý stdout và LF cuối với Bash.

Hiểu cơ chế thay thế lệnh giúp bạn chọn đúng giữa biến, đối số, pipeline và tệp, giữ dữ liệu chính xác khi tự động hóa và chẩn đoán được những khác biệt nhỏ nhưng quan trọng ở cuối chuỗi trong Bash và PowerShell.
