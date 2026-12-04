# Phạm vi biến khi vòng lặp nằm trong pipeline

Một vòng lặp Bash có thể đếm đúng số dòng trong lúc đang chạy nhưng **biến đếm lại không thay đổi sau vòng lặp**:

~~~bash
count=0

printf '%s\n' alpha beta gamma |
  while IFS= read -r line; do
    count=$((count + 1))
    printf 'Đã xử lý: %s, count=%s\n' "$line" "$count"
  done

printf 'Sau pipeline: count=%s\n' "$count"
~~~

Trong Bash với cấu hình thông dụng, ba dòng đầu báo `count=1`, `count=2`, `count=3`, nhưng dòng cuối vẫn là:

~~~text
Sau pipeline: count=0
~~~

Lỗi không nằm ở phép cộng hay `read`. **Phần tử của pipeline thường chạy trong một *subshell environment***: vòng `while` ở bên phải dấu `|` có bản sao trạng thái shell riêng. Những thay đổi lên biến `count` tồn tại trong môi trường chạy vòng lặp nhưng **không tự quay về shell cha**.

Đây là một chi tiết rất quan trọng của chương **Điều kiện và vòng lặp** trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Khi dùng shell để tự động hóa, bạn phải hiểu quan hệ giữa pipeline, stdin/stdout, scope biến, tiến trình, mã thoát và shell đang chạy. Nếu không, script có thể đếm sai, không giữ được danh sách file, không lưu trạng thái kiểm tra hoặc tưởng công việc thành công dù producer thất bại.

Bài này tập trung vào **Bash**, đồng thời chỉ rõ các trường hợp khác trên POSIX `sh`, PowerShell và Windows Command Prompt. Các ví dụ có thể tự thử trên dữ liệu giả, không cần chạy lệnh xóa hay thay đổi cấu hình hệ thống.

> **Nguyên tắc xuyên suốt:** *Có thể nhìn thấy một giá trị biến trong vòng lặp* không đồng nghĩa với *có thể sửa biến đó ở shell cha*. Cần xác định **vòng lặp đang thực thi trong môi trường nào** và **kết quả được truyền về bằng kênh nào**.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Giải thích cơ chế `producer | while read ...; do ...; done` và vì sao phép gán bên trong thường không còn ở shell cha.
- Phân biệt **shell hiện tại**, **subshell environment** và **tiến trình ngoài được khởi chạy với biến môi trường đã export**.
- Hiểu vì sao vòng `for` hoặc `while` bình thường có thể sửa biến của caller nhưng khi là phần tử pipeline thì hành vi khác.
- Quan sát đúng ngữ nghĩa bằng `BASHPID`, `BASH_SUBSHELL` và hiểu hạn chế của `$$`.
- Chọn cách lấy dữ liệu mà vẫn cập nhật biến: **redirect từ file**, **here-document**, **here-string**, **process substitution** hoặc thiết kế trả kết quả qua stdout.
- Biết khi nào `shopt -s lastpipe` có hiệu lực, phụ thuộc Bash version/job control và vì sao không mặc định portable.
- Phân biệt **giữ scope biến** với **giữ exit status của producer**; nhận ra bẫy của `<(...)`.
- Kiểm tra thành phần pipeline bằng `PIPESTATUS` và `pipefail`, không để lỗi của producer bị che.
- Đọc tên file chứa khoảng trắng, tab/newline an toàn bằng byte NUL khi môi trường hỗ trợ.
- Hiểu sự khác biệt với PowerShell `ForEach-Object` và lý do không sao chép kết luận về subshell sang ngôn ngữ khác.
- Thiết kế script đọc dữ liệu, đếm/lọc và trả trạng thái đáng tin cậy.

## 2. Pipeline tạo đường truyền dữ liệu, không đơn giản là nối câu lệnh

Xét hai công cụ:

~~~bash
printf '%s\n' one two three | wc -l
~~~

Bash nối **stdout (file descriptor 1)** của `printf` với **stdin (file descriptor 0)** của `wc`. `wc -l` đọc dữ liệu rồi in số newline đã nhận.

~~~mermaid
flowchart LR
    P["Producer: printf"] -->|"stdout fd 1"| Q["Pipe có bộ đệm"]
    Q -->|"stdin fd 0"| C["Consumer: wc -l"]
    C --> O["stdout: 3"]
    P -->|"stderr fd 2 riêng"| E["Terminal hoặc đích lỗi"]
~~~

Với vòng lặp:

~~~bash
printf '%s\n' one two three |
  while IFS= read -r line; do
    printf 'line=<%s>\n' "$line"
  done
~~~

vòng `while` đóng vai trò **consumer** của pipe. Mỗi lần `read` lấy dữ liệu từ stdin của vòng lặp, lệnh trong `do ... done` chạy.

Nhưng Bash không chỉ thay stdin: trong cấu hình thông dụng, các phần tử của pipeline còn thực thi trong **môi trường subshell**. Chính điều này quyết định biến nào có thể được cập nhật ở caller.

### Ba kênh không tự trộn lẫn

| Kênh | Số FD Unix-like thường gặp | Vai trò |
| --- | --- | --- |
| `stdin` | `0` | Dữ liệu đầu vào, nơi `read` nhận dòng |
| `stdout` | `1` | Kết quả để gửi qua `|` hoặc ra terminal |
| `stderr` | `2` | Thông báo chẩn đoán, mặc định không đi vào pipe |

Chuyển dữ liệu từ stdout sang stdin **không phải** truyền trực tiếp biến của producer sang biến của consumer. Dữ liệu qua pipe là **byte stream**; mỗi shell hoặc chương trình phải tự parse thành giá trị tương ứng.

## 3. Vì sao `count` không đổi sau vòng `while`?

Quan sát một ví dụ tối thiểu:

~~~bash
count=0

printf '%s\n' A B |
  while IFS= read -r value; do
    count=$((count + 1))
    printf 'Trong vòng: %s\n' "$count"
  done

printf 'Sau vòng: %s\n' "$count"
~~~

Với Bash chạy theo cách thông dụng:

~~~text
Trong vòng: 1
Trong vòng: 2
Sau vòng: 0
~~~

Diễn biến:

1. Shell cha khởi tạo `count=0`.
2. Pipeline được thiết lập. Vòng `while` chạy trong **một subshell environment** của phần tử phía phải pipe.
3. Vòng lặp nhìn thấy giá trị ban đầu `count=0`, rồi cập nhật **bản trạng thái riêng**.
4. Pipeline kết thúc, môi trường thực thi vòng lặp không còn được dùng.
5. Shell cha tiếp tục từ sau `done` và biến `count` của nó vẫn bằng 0.

~~~mermaid
flowchart TB
    A["Shell cha: count=0"] --> B["Pipeline"]
    B --> C["printf: producer"]
    B --> D["Subshell cho while: count bắt đầu từ 0"]
    C -->|"pipe"| D
    D --> E["while tăng count tới 2"]
    E --> F["Subshell kết thúc"]
    A --> G["Shell cha tiếp tục: count vẫn 0"]
    F -. "Không có cơ chế ghi ngược biến" .-> G
~~~

Điểm cần nhớ: **subshell không dùng chung biến mutable theo kiểu hai thread cùng một vùng nhớ**. Shell cha không được thông báo rằng một phép gán trong subshell đã thay đổi.

## 4. Khi nào vòng lặp sửa được biến shell hiện tại?

Một vòng `while` không nằm trong pipeline có thể chạy trong **môi trường shell hiện tại**:

~~~bash
count=0

while (( count < 3 )); do
  count=$((count + 1))
done

printf 'count=%s\n' "$count"
~~~

Kết quả:

~~~text
count=3
~~~

Tương tự, `for` bình thường:

~~~bash
sum=0

for n in 1 2 3; do
  sum=$((sum + n))
done

printf 'sum=%s\n' "$sum"
~~~

Kết quả:

~~~text
sum=6
~~~

Lý do: đây là các **compound commands** được thực thi ngay trong shell hiện tại, không phải các thành phần của pipeline yêu cầu một môi trường thực thi riêng.

Nhưng khi đặt **toàn vòng lặp** vào pipeline, câu chuyện thay đổi:

~~~bash
sum=0

for n in 1 2 3; do
  sum=$((sum + n))
  printf '%s\n' "$sum"
done | cat

printf 'sum ngoài pipeline=%s\n' "$sum"
~~~

Trong Bash thông thường, `cat` nhận ba dòng `1`, `3`, `6` nhưng `sum` ngoài pipeline vẫn bằng `0`. Vòng `for` ở **vế trái pipe** cũng thường chạy trong subshell.

**Kết luận:** Vấn đề không phải “`while` là kiểu vòng lặp đặc biệt”. Vấn đề là **vòng lặp đang nằm ở vị trí nào trong pipeline**.

## 5. Shell cha, subshell và tiến trình con khác nhau như thế nào?

Các khái niệm thường bị gọi chung là “process con” nhưng cần phân biệt rõ.

| Khái niệm | Ý nghĩa | Phép gán biến quay lại shell cha? |
| --- | --- | --- |
| Vòng lặp chạy trực tiếp trong shell hiện tại | Thực thi lệnh theo scope hiện có | **Có thể** |
| `( ... )` | Yêu cầu thực thi trong **subshell environment** | **Không** |
| Một phần tử pipeline thông thường của Bash | Thường có **subshell environment** riêng | **Không**, trừ ngoại lệ có điều kiện như `lastpipe` ở phần tử cuối |
| `bash -c '...'` | Khởi chạy một Bash mới, nhận environment theo cơ chế tiến trình | **Không** |
| Executable ngoài như `awk`, `grep` hoặc `python` | Tiến trình chương trình khác | **Không** |
| Hàm Bash gọi thông thường | Thực thi trong ngữ cảnh shell gọi hàm | **Có thể**, nếu không tạo subshell bởi ngữ cảnh ngoài |

Một subshell Bash thường **kế thừa trạng thái shell cha** đủ để chạy code, kể cả nhiều biến shell chưa được export. Ngược lại, khi tạo một Bash mới bằng `bash -c`, việc truyền biến thông thường phụ thuộc **environment được export**.

Ví dụ:

~~~bash
name='parent'

(
  printf 'Subshell thấy: %s\n' "$name"
  name='child'
)

printf 'Parent vẫn thấy: %s\n' "$name"
~~~

Kết quả:

~~~text
Subshell thấy: parent
Parent vẫn thấy: parent
~~~

### `export` không giúp con sửa biến cha

~~~bash
value='original'
export value

printf '%s\n' change |
  while IFS= read -r line; do
    value=$line
    export value
  done

printf 'value=%s\n' "$value"
~~~

Kết quả thông thường:

~~~text
value=original
~~~

`export` cho phép **các tiến trình mới được khởi chạy bên trong môi trường đó** nhận giá trị. Nó **không** tạo đường truyền giá trị ngược từ child về parent.

## 6. Dấu ngoặc nhọn `{ ...; }` không chữa được subshell của pipeline

Có thể bạn từng học:

- `{ list; }` không tự yêu cầu tạo subshell chỉ để nhóm lệnh.
- `( list )` thực hiện danh sách lệnh trong subshell environment.

Vì vậy dễ nghĩ rằng bọc vòng `while` bằng ngoặc nhọn sẽ giữ biến:

~~~bash
count=0

printf '%s\n' one two | {
  while IFS= read -r line; do
    count=$((count + 1))
  done
}

printf 'count=%s\n' "$count"
~~~

Trong Bash thông dụng kết quả **vẫn là 0**.

Lý do: nhóm `{ ...; }` đang đứng ở **vế phải của pipeline**. Chính ngữ cảnh pipeline khiến nó chạy trong subshell environment, bất kể bản thân ngoặc nhọn không tự tạo subshell.

So sánh với:

~~~bash
count=0

{
  count=5
  printf 'Trong nhóm: %s\n' "$count"
}

printf 'Ngoài nhóm: %s\n' "$count"
~~~

Nhóm ngoặc nhọn trên **không** nằm trong pipeline nên `count` ngoài nhóm bằng 5.

**Đừng đoán phạm vi chỉ dựa vào dấu ngoặc.** Cần nhìn toàn bộ câu lệnh, đặc biệt `|`, `&`, `$(...)` và `( ... )`.

## 7. Quan sát bằng `$$`, `BASHPID` và `BASH_SUBSHELL`

Bash cung cấp các biến giúp nhìn rõ ngữ cảnh thực thi:

~~~bash
printf 'Parent: $$=%s BASHPID=%s BASH_SUBSHELL=%s\n' \
  "$$" "$BASHPID" "$BASH_SUBSHELL"

printf '%s\n' sample |
  while IFS= read -r line; do
    printf 'While:  $$=%s BASHPID=%s BASH_SUBSHELL=%s\n' \
      "$$" "$BASHPID" "$BASH_SUBSHELL"
  done
~~~

Thông thường, bạn có thể thấy:

- `$$` có **cùng giá trị** trong shell cha và subshell.
- `BASHPID` cho biết PID của tiến trình Bash đang thực thi và **có thể khác nhau**.
- `BASH_SUBSHELL` thể hiện mức lồng nhau của subshell theo cách Bash theo dõi và thường **cao hơn** trong vòng lặp pipeline.

Đừng dùng **`$$` giống nhau** làm bằng chứng rằng code chạy chung scope. Trong Bash, `$$` không nhất thiết thay đổi chỉ vì tạo một subshell environment.

Tương tự, đừng xây logic nghiệp vụ bằng giả định mọi câu lệnh luôn tạo số lượng PID cố định: shell có thể tối ưu hóa cách thực thi, và `lastpipe` có thể thay đổi môi trường của thành phần cuối. **Hành vi giữ/mất biến mới là điều quan trọng đối với script**.

## 8. Các lệnh bên trong vòng lặp vẫn có tác dụng phụ thật

“Biến không quay về parent” **không có nghĩa** mọi việc trong subshell bị hoàn tác.

Ví dụ:

~~~bash
output=''

printf '%s\n' alpha beta |
  while IFS= read -r line; do
    printf '%s\n' "$line" >> './lines.log'
    output=$line
  done

printf 'output=<%s>\n' "$output"
~~~

Trong thư mục thực hành, file `lines.log` có thể được tạo hoặc nối thêm hai dòng. Nhưng biến `output` ở parent vẫn rỗng.

| Tác động thực hiện bên trong subshell | Sau pipeline |
| --- | --- |
| `count=123` | Không cập nhật biến cùng tên của shell cha |
| `cd /tmp` | Không đổi thư mục làm việc của shell cha |
| `export MODE=test` | Không đổi thuộc tính/value của biến trong shell cha |
| `umask 077` | Không đổi umask của shell cha |
| Ghi vào file được mở qua đường dẫn | **Có thể còn tồn tại** |
| Gửi yêu cầu mạng hoặc gọi cơ sở dữ liệu | **Có thể có hiệu lực thật** |
| Khởi chạy một tiến trình có tác dụng phụ | Công việc đã thực hiện không tự rollback |

Một subshell **không phải sandbox**. Nếu bạn xóa file hoặc thay cấu hình bên trong, việc đó không được đảo ngược chỉ vì vòng lặp kết thúc.

**Lưu ý:** `>> './lines.log'` sẽ tạo/nối thêm file trong thư mục đang chạy. Hãy chỉ thử trong thư mục học tập do bạn kiểm soát; không dùng tên trùng file log quan trọng.

## 9. Giải pháp 1: dùng input redirection từ tệp

Khi dữ liệu đã nằm trong file, bạn **không cần `cat file | while`**. Hãy gắn stdin trực tiếp cho vòng lặp:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'line=<%s>\n' "$line"
done < './data.txt'

printf 'count=%s\n' "$count"
~~~

Trong Bash, vòng `while` chạy trong **shell hiện tại**; `< './data.txt'` chỉ thay stdin của vòng lặp. `count` được giữ sau vòng.

### Sơ đồ

~~~mermaid
flowchart LR
    F["data.txt"] -->|"stdin được redirect"| W["while trong shell hiện tại"]
    W --> M["Cập nhật count của shell hiện tại"]
    M --> O["Sau while: count giữ giá trị mới"]
~~~

### Tạo dữ liệu thử an toàn

Trong một thư mục thực hành riêng:

~~~bash
printf '%s\n' alpha beta gamma > './data.txt'
~~~

Rồi chạy vòng ở trên. Giá trị `count` dự kiến là 3.

### Khi nào chọn cách này?

- Dữ liệu đầu vào **đã là file**.
- Bạn muốn sửa biến ở caller.
- Bạn muốn code portable hơn so với process substitution của Bash.
- Bạn muốn có thể kiểm tra quyền/đường dẫn của file và xem lại input khi lỗi.

**Cảnh báo:** Đọc từ file không bảo đảm file không thay đổi giữa lúc kiểm tra và sử dụng. Vẫn cần xử lý lỗi mở/đọc và cân nhắc file lớn, Unicode, delimiter thực tế.

## 10. Phải đọc đúng cả khoảng trắng và backslash

Khi duyệt những dòng dữ liệu tùy ý, nên dùng:

~~~bash
while IFS= read -r line; do
  printf 'Giữ nguyên dòng: <%s>\n' "$line"
done < './data.txt'
~~~

Giải thích từng thành phần:

| Thành phần | Tác dụng |
| --- | --- |
| `IFS=` | Đặt IFS rỗng **cho lời gọi `read`**; tránh cắt khoảng trắng đầu/cuối theo quy tắc mặc định |
| `read` | Đọc một bản ghi, mặc định phân tách bởi newline |
| `-r` | Không coi backslash trong input là escape của `read` |
| `line` | Biến nhận dữ liệu; được cập nhật trong shell chạy vòng lặp |
| `"$line"` | Giữ giá trị thành một đối số khi in hoặc truyền cho lệnh khác |

Nếu bỏ `-r`, một dòng chứa backslash có thể bị diễn giải không giống dữ liệu gốc. Nếu bỏ `IFS=`, khoảng trắng đầu/cuối có thể bị thay đổi theo quy tắc đọc trường.

### Dòng cuối không có newline

Một file text có thể kết thúc bằng nội dung mà **không có ký tự newline cuối**. Vòng lặp thuần `while read ...` có thể bỏ qua phần nội dung cuối nếu `read` trả khác 0 tại EOF.

Trong Bash:

~~~bash
count=0
line=''

while IFS= read -r line || [[ -n "$line" ]]; do
  count=$((count + 1))
  printf 'line=<%s>\n' "$line"
done < './data.txt'

printf 'count=%s\n' "$count"
~~~

Điều kiện thứ hai xử lý trường hợp `read` đã lấy ký tự nhưng gặp EOF trước newline. Việc khởi tạo `line=''` cũng làm ví dụ dễ hiểu khi đang bật `set -u`.

**Giới hạn:** Dùng newline làm ranh giới record chỉ đúng khi định dạng dữ liệu cam kết *mỗi record một dòng*. Tên file Unix có thể chứa newline; trường CSV có quote cũng có thể chứa newline. Với dữ liệu có cấu trúc, hãy dùng parser hoặc delimiter của đúng định dạng.

## 11. Giải pháp 2: dùng here-document khi dữ liệu có sẵn trong script

Để đọc một tập dòng cố định, có thể cấp stdin bằng **here-document**:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf '<%s>\n' "$line"
done <<'DATA'
alpha
beta gamma
delta\path
DATA

printf 'count=%s\n' "$count"
~~~

Trong Bash thông thường, `count` sau vòng bằng 3. Vòng lặp không đứng ở vế nào của pipeline.

Delimiter `'DATA'` được quote để nội dung here-document **không bị Bash mở rộng biến, command substitution hoặc arithmetic expansion**. Đây là lựa chọn phù hợp cho dữ liệu cố định:

~~~bash
while IFS= read -r line; do
  printf 'Literal: <%s>\n' "$line"
done <<'TEXT'
$HOME
$(date)
TEXT
~~~

Hai dòng được coi là dữ liệu literal, không tự thực thi `date`.

### Here-document khác pipe ở đâu?

- Here-document **cấp stdin** cho vòng lặp, không tạo pipeline chỉ vì có nhiều dòng.
- Biến được gán bởi vòng lặp trong shell hiện tại **có thể tồn tại sau vòng**.
- Nếu bạn đưa **chính vòng lặp** vào pipeline, phạm vi biến vẫn phụ thuộc cơ chế pipeline.
- Here-document là hợp đồng của shell; dữ liệu lớn hoặc từ API thường nên dùng file/stream thay vì nhúng hàng nghìn dòng trong script.

## 12. Giải pháp 3: here-string cho chuỗi nhỏ trong Bash

Bash hỗ trợ **here-string** `<<<`:

~~~bash
line_count=0
text=$'first\nsecond\nthird'

while IFS= read -r line; do
  line_count=$((line_count + 1))
done <<< "$text"

printf 'line_count=%s\n' "$line_count"
~~~

Kết quả dự kiến: `3`.

Ở đây:

- `$'first\nsecond\nthird'` là **ANSI-C quoting của Bash**, tạo một chuỗi có newline.
- `<<< "$text"` cung cấp chuỗi đó qua stdin cho vòng lặp.
- Trong Bash, here-string thường thêm một ký tự newline vào dữ liệu cung cấp; hãy nhớ điều này nếu cần ranh giới byte chính xác.

**Here-string không phải cú pháp portable POSIX `sh`.** Khi yêu cầu chạy Dash hoặc `/bin/sh`, sử dụng here-document hoặc file redirection.

### Không nhầm `<<<` với `<` và `<<`

| Cú pháp | Nguồn stdin |
| --- | --- |
| `< file` | Đọc từ file |
| `<<'TAG' ... TAG` | Đọc nội dung here-document |
| `<<< "$text"` | Đọc một here-string do Bash cung cấp |
| `producer \| consumer` | Nối stdout của producer vào stdin consumer, tạo pipeline |

Mọi cách đều có thể cấp dữ liệu, nhưng **không có cùng ngữ nghĩa thực thi và xử lý lỗi**.

## 13. Giải pháp 4: process substitution `< <(producer)`

Khi dữ liệu **không có sẵn trong file** mà đến từ một lệnh khác, Bash hỗ trợ một lựa chọn thường dùng:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta gamma)

printf 'count=%s\n' "$count"
~~~

Kết quả dự kiến: `3`.

Hai phần có ý nghĩa khác nhau:

1. `<(printf ...)` là **process substitution**: Bash tạo một đường truy cập dữ liệu để consumer có thể đọc output của producer.
2. `< ...` là **input redirection**: vòng `while` lấy đường đó làm stdin, thay vì trở thành vế phải của `|`.

~~~mermaid
flowchart LR
    P["Producer trong process substitution"] -->|"FIFO / fd theo nền tảng"| S["Đầu vào của redirection"]
    S --> W["while trong shell hiện tại"]
    W --> V["count thay đổi ở shell hiện tại"]
~~~

### Điểm mạnh

- Vòng lặp chạy trong môi trường shell hiện tại.
- Có thể cập nhật counter, array hoặc state sau vòng.
- Dữ liệu vẫn được sinh động qua producer.
- Không phải tạo một file trung gian bằng tay.

### Điểm cần nhớ

- `<(...)` là **Bash-specific** và phụ thuộc khả năng runtime hỗ trợ process substitution.
- Producer vẫn thực thi trong một ngữ cảnh riêng.
- **Exit status của producer không tự trở thành exit status của vòng `while`.**
- Một producer thất bại có thể khiến vòng xử lý **0 dòng** và kết thúc bình thường, nếu không có cơ chế quan sát lỗi riêng.

Đây là sự đánh đổi quan trọng nhất khi chọn process substitution thay cho pipeline: **giải quyết phạm vi biến không đồng nghĩa giải quyết kiểm tra lỗi**.

## 14. Bẫy: producer lỗi nhưng vòng lặp vẫn báo thành công

Xét:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(bash -c 'printf "Lỗi producer\n" >&2; exit 7')

status=$?
printf 'count=%s; while status=%s\n' "$count" "$status"
~~~

Producer chủ động trả `7`, nhưng vòng `while` có thể **không nhận dòng nào** và trả status `0`. Vì thế bạn có thể thấy:

~~~text
count=0; while status=0
~~~

Thông báo lỗi vẫn có thể xuất hiện trên stderr của producer, nhưng mã lỗi `7` **không được tổng hợp vào vòng lặp**.

### Vì sao `set -o pipefail` không chữa được?

`pipefail` thay đổi exit status của **pipeline Bash**. Trong ví dụ, `while` nhận đầu vào qua **process substitution**, chứ không nằm cùng một pipeline có các thành phần được tổng hợp mã theo `pipefail`.

~~~bash
set -o pipefail

# Producer trong <(...) vẫn không tự gộp mã thoát vào while.
while IFS= read -r line; do
  :
done < <(some-producer)
~~~

Nếu producer bắt buộc phải thành công, bạn cần **một kênh hoặc chiến lược kiểm tra status riêng**, không chỉ nhìn `$?` sau `done`.

### Khi nào process substitution vẫn phù hợp?

- Producer được kiểm soát và lỗi ít ảnh hưởng quyết định nghiệp vụ.
- Bạn chỉ cần đọc dữ liệu có sẵn hoặc vòng lặp có thể phát hiện dữ liệu thiếu theo **hợp đồng định lượng rõ ràng**.
- Bạn có cơ chế giám sát producer khác.
- Hoặc bạn chấp nhận điều kiện “không có dữ liệu” là một kết quả hợp lệ và đã chủ động thiết kế như vậy.

Với dữ liệu tài chính, triển khai, backup hay CI, **đừng lặng lẽ coi dòng rỗng là producer thành công**.

## 15. Giải pháp 5: ghi tệp tạm rồi đọc — giữ cả scope và status

Khi cần **biến được cập nhật ở shell cha** và **mã thoát producer phải được kiểm tra**, tệp tạm là một lựa chọn đơn giản, dễ quan sát.

Ví dụ self-contained:

~~~bash
#!/usr/bin/env bash
set -u

tmp=$(mktemp) || exit 1

cleanup() {
  rm -f -- "$tmp"
}
trap cleanup EXIT

# Minh họa một producer có thể thất bại.
if printf '%s\n' alpha beta gamma > "$tmp"; then
  :
else
  rc=$?
  printf 'Không tạo được dữ liệu: %s\n' "$rc" >&2
  exit "$rc"
fi

count=0
line=''

while IFS= read -r line || [[ -n "$line" ]]; do
  count=$((count + 1))
done < "$tmp"

printf 'Số record: %s\n' "$count"
~~~

Diễn giải:

1. `mktemp` tạo một file tạm không trùng tên theo cơ chế tiện ích.
2. Lệnh producer được chạy **riêng**, nên `if ...; then ... else ...` có thể kiểm tra chính mã thoát của nó.
3. Chỉ sau khi producer thành công mới chạy vòng `while`.
4. `while ... done < "$tmp"` ở **shell hiện tại** nên `count` tồn tại sau vòng.
5. `trap ... EXIT` giúp dọn file tạm khi script kết thúc theo những đường thông thường.

**Giới hạn:** Ghi file tạm tốn I/O và đĩa, có thể không phù hợp dữ liệu cực lớn hoặc cần streaming latency thấp. Với dữ liệu nhạy cảm, phải chú ý quyền thư mục, nội dung, vòng đời và chính sách xóa. `EXIT` trap không đảm bảo chạy nếu tiến trình bị `SIGKILL` hay hệ thống mất điện. Chỉ xóa **đúng file tạm do script tạo**, không dùng wildcard hoặc đường dẫn từ người dùng không được kiểm soát.

### Vì sao không dùng một pipe rồi mong cả hai yêu cầu?

Pipeline giúp streaming nhưng thay đổi ngữ nghĩa scope. Process substitution giúp scope nhưng **không tự phản ánh status producer**. Tệp tạm là một thiết kế **tách bước rõ ràng**: produce → verify → consume.

## 16. `lastpipe`: ngoại lệ có điều kiện của Bash

Bash có shell option `lastpipe`. Khi **được bật** và **job control không hoạt động**, Bash có thể thực thi **thành phần cuối** của pipeline trong **môi trường shell hiện tại**.

Đây là một ngoại lệ so với mô hình Bash thông dụng “mỗi thành phần pipeline nằm trong một subshell environment”.

Trong Bash hỗ trợ `lastpipe` (được giới thiệu ở Bash 4.2), ví dụ cô lập:

~~~bash
bash -c '
  set +m                 # Tắt job control trong Bash con.
  shopt -s lastpipe      # Cho phép phần tử cuối chạy tại shell hiện tại.

  count=0

  printf "%s\n" alpha beta gamma |
    while IFS= read -r line; do
      count=$((count + 1))
    done

  printf "count=%s\n" "$count"
'
~~~

Trong môi trường thỏa điều kiện, kết quả cuối là:

~~~text
count=3
~~~

### Những điều kiện phải nhớ

- `lastpipe` là tính năng **Bash**, không phải POSIX `sh`.
- Yêu cầu phiên bản Bash phù hợp; chẳng hạn Bash mặc định trên một số bản macOS cũ là **3.2**, không có `lastpipe`.
- **Job control phải tắt**. Trong terminal Bash tương tác, job control thường bật; bật `lastpipe` nhưng không đáp ứng điều kiện sẽ không cho kết quả mong đợi.
- Ngoại lệ áp dụng cho **phần tử cuối** của pipeline, không khiến tất cả các phần tử chạy chung shell.
- Không áp dụng đơn giản cho một pipeline chạy nền bằng `&`.
- Nếu bật `lastpipe` rồi code phụ thuộc vào biến **không** được thay đổi, hành vi thực tế có thể đổi theo cấu hình.

### Vì sao không coi `lastpipe` là cách sửa phổ quát?

Một script được chạy ở CI, trong shell tương tác, ở macOS/BSD hoặc từ `sh` có thể khác phiên bản/cấu hình. Nếu cần portable, việc **đổi cấu trúc đọc input** thường rõ ràng hơn việc phụ thuộc shell option ẩn.

**Khuyến nghị:** Chỉ dựa vào `lastpipe` khi bạn kiểm soát interpreter, phiên bản, job control, và có bài thử xác minh. Nếu không, dùng redirection, process substitution hoặc thiết kế trả kết quả rõ ràng.

## 17. Phần tử cuối không phải luôn là vòng lặp

Một bẫy nữa: bạn có thể đặt vòng lặp ở **vế trái** pipeline để gửi output tới `tee`:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'Record %s\n' "$count"
done < './data.txt' | tee './records.log'

printf 'Sau pipeline: count=%s\n' "$count"
~~~

Trong Bash thông dụng, `count` ngoài pipeline vẫn là `0` vì **vòng lặp là phần tử bên trái**, còn `tee` ở bên phải.

Ngay cả khi `lastpipe` được bật, **thành phần cuối là `tee`**, không phải `while`, nên `lastpipe` không biến vòng lặp bên trái thành lệnh của shell cha.

### Cách giữ biến và vẫn ghi log

Đặt một redirection cho vòng lặp hoặc dùng một công cụ ghi log với thiết kế riêng:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'Record %s\n' "$count"
done < './data.txt' > './records.log'

printf 'Sau vòng: count=%s\n' "$count"
~~~

Ở đây vòng lặp không là phần tử pipeline; biến `count` được giữ và stdout đi vào file.

Nếu cần **vừa hiển thị vừa log**, có thể cân nhắc process substitution với `tee`:

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
  printf 'Record %s\n' "$count"
done < './data.txt' > >(tee './records.log')
~~~

Tuy nhiên, `>(tee ...)` cũng là **process substitution**: việc chờ `tee` hoàn tất và kiểm tra lỗi ghi log không tự được bảo đảm bởi status của vòng lặp. Với job nghiêm ngặt, hãy ưu tiên một cơ chế có status/synchronization rõ ràng thay vì coi mẫu này là tương đương hoàn toàn với ghi file trực tiếp.

## 18. `PIPESTATUS`: trạng thái từng thành phần của pipeline

Bash có mảng đặc biệt `PIPESTATUS` để quan sát status của các thành phần trong **foreground pipeline** vừa chạy.

~~~bash
bash -c 'exit 7' |
  while IFS= read -r line; do
    printf '%s\n' "$line"
  done

statuses=("${PIPESTATUS[@]}")

printf 'producer rc=%s\n' "${statuses[0]}"
printf 'while rc=%s\n' "${statuses[1]}"
~~~

Dự kiến:

~~~text
producer rc=7
while rc=0
~~~

Producer cố tình thoát `7`, vòng lặp đọc EOF không có dòng và thường kết thúc `0`.

**Tại sao phải sao chép ngay?**

`PIPESTATUS` được Bash cập nhật sau những lệnh tiếp theo. Ví dụ:

~~~bash
producer | consumer
statuses=("${PIPESTATUS[@]}")  # Lưu ngay.
~~~

Nếu bạn gọi `printf`, gán một biến khác hoặc chạy lệnh mới trước khi sao chép, thông tin pipeline cần xem có thể đã biến mất.

### Vòng lặp không tự tổng hợp mọi lỗi trong thân

Status của `while` thường phản ánh lệnh cuối thực thi trong phần thân, hoặc 0 nếu phần thân không được chạy, theo ngữ nghĩa shell. Ví dụ:

~~~bash
printf '%s\n' one |
  while IFS= read -r line; do
    false
    printf 'Tiếp tục\n'
  done
~~~

Vì lệnh cuối trong thân có thể thành công, status của vòng có thể là 0 dù `false` thất bại. Cả `PIPESTATUS` lẫn `pipefail` **không sửa được logic không kiểm tra lỗi bên trong vòng lặp**. Với bước quan trọng, dùng `if ...; then ... else ... fi` hoặc `return/exit` có chủ đích.

## 19. `pipefail`: sửa cách tổng hợp status, không sửa phạm vi biến

Mặc định, trong Bash, status của pipeline thường là status **lệnh cuối**. Nếu producer lỗi nhưng vòng lặp kết thúc 0, toàn pipeline có thể trả 0.

Bật `pipefail`:

~~~bash
set -o pipefail
~~~

Khi đó status của pipeline là status của **thành phần lỗi ngoài cùng bên phải**, hoặc 0 nếu tất cả thành công.

Ví dụ cô lập:

~~~bash
(
  set -o pipefail

  bash -c 'exit 7' |
    while IFS= read -r line; do
      :
    done

  rc=$?
  printf 'pipeline rc=%s\n' "$rc"
)
~~~

Kết quả dự kiến: `pipeline rc=7`.

Nhưng:

~~~bash
count=0

(
  set -o pipefail

  printf '%s\n' one two |
    while IFS= read -r line; do
      count=$((count + 1))
    done
)

printf 'count ngoài subshell=%s\n' "$count"
~~~

Biến `count` **vẫn bằng 0** ngoài nhóm ngoặc tròn. `pipefail` không giúp biến từ subshell trở lại shell cha.

| Công cụ | Giải quyết vấn đề nào? | Không tự giải quyết |
| --- | --- | --- |
| `PIPESTATUS` | Cho biết status từng bước trong pipeline Bash | Cập nhật biến ở cha |
| `set -o pipefail` | Cho status tổng hợp phản ánh thành phần lỗi | Scope biến hoặc lỗi trong process substitution |
| `< file` | Đọc input mà không đưa vòng lặp vào pipeline | Thành công của producer đã tạo file |
| `< <(producer)` | Giữ vòng lặp ở shell hiện tại | Status producer bên trong process substitution |
| `lastpipe` | Có thể giữ phần tử cuối ở shell hiện tại | Portability và các phần tử không phải cuối |
| Trả kết quả qua stdout | Truyền dữ liệu ra ngoài môi trường thực thi | Tự xác thực dữ liệu hay bảo đảm từng bước thành công |

## 20. `set -e` không phải cơ chế cứu biến hoặc bắt mọi lỗi

Một script có thể bật:

~~~bash
set -euo pipefail
~~~

Các tùy chọn giúp phát hiện một số tình trạng thất bại nhưng phải hiểu giới hạn:

- `-e` (`errexit`) có **ngoại lệ theo ngữ cảnh**, như điều kiện `if`, `while`, danh sách `&&`/`||`, pipeline.
- `-u` (`nounset`) báo lỗi khi mở rộng nhiều biến chưa gán; không cấm biến rỗng.
- `pipefail` thay đổi cách tổng hợp status của pipeline, không truyền biến ngược qua subshell.

### Bẫy tăng biến bằng `((count++))`

~~~bash
count=0

((count++))
~~~

Dù `count` tăng lên 1, biểu thức **post-increment** trả giá trị cũ là 0. Bash `(( ... ))` dùng kết quả số học để quyết định exit status: kết quả **0 → status 1**. Trong script có `set -e`, phép tăng này có thể gây thoát bất ngờ nếu ở ngữ cảnh chịu errexit.

An toàn và rõ nghĩa hơn cho việc tăng biến:

~~~bash
count=$((count + 1))
~~~

hoặc dùng phép toán đã được cân nhắc status trả về.

### Bẫy khác: lỗi bên trong loop bị che

~~~bash
while IFS= read -r item; do
  process_one "$item"
  printf 'Đã xử lý %s\n' "$item"
done < './data.txt'
~~~

Nếu `process_one` thất bại và script không xử lý rõ mã lỗi, lệnh `printf` tiếp theo có thể khiến trạng thái cuối của loop là 0. Khi hàm được gọi trong điều kiện `if`, cơ chế `errexit` còn có những ngoại lệ ảnh hưởng lệnh bên trong.

Một mẫu tường minh:

~~~bash
while IFS= read -r item; do
  if process_one "$item"; then
    printf 'Đã xử lý %s\n' "$item"
  else
    rc=$?
    printf 'Không xử lý được %s (rc=%s)\n' "$item" "$rc" >&2
    exit "$rc"
  fi
done < './data.txt'
~~~

`process_one` là hàm/CLI minh họa, cần được định nghĩa trước khi dùng. Với tác vụ quan trọng, kiểm soát kết quả của **mỗi hành động** là đáng tin hơn dựa ngầm vào `-e`.

## 21. Trả giá trị qua stdout thay vì cố thay đổi biến cha

Nhiều vòng lặp thực chất muốn **tính ra kết quả** chứ không nhất thiết phải gán vào một biến bên ngoài từ bên trong subshell. Một thiết kế rõ ràng là **in kết quả ra stdout**, rồi để shell cha nhận qua command substitution.

Ví dụ đếm dòng:

~~~bash
line_count=$(
  printf '%s\n' alpha beta gamma |
    wc -l
)

printf 'line_count=%s\n' "$line_count"
~~~

Kết quả là `3`. Shell cha gán trực tiếp giá trị xuất ra vào `line_count`; không cần biến trong consumer tự quay về cha.

### Cẩn thận status của command substitution

Một phép gán chỉ chứa command substitution có thể phản ánh status của lệnh cuối bên trong:

~~~bash
if result=$(some-producer | wc -l); then
  printf 'Đếm thành công: %s\n' "$result"
else
  rc=$?
  printf 'Đếm thất bại: %s\n' "$rc" >&2
fi
~~~

Tuy nhiên **nếu không có `pipefail`**, producer có thể thất bại trong khi `wc` kết thúc `0`. Hơn nữa, thay thế lệnh loại các newline ở cuối stdout; không dùng `$(...)` để bảo toàn byte stream tùy ý.

### Bẫy `local` che status

~~~bash
my_function() {
  local result=$(some-producer)
}
~~~

Trong Bash, status của lệnh `local` có thể che status của substitution. Nếu cần kiểm tra:

~~~bash
my_function() {
  local result

  if result=$(some-producer); then
    printf '%s\n' "$result"
  else
    rc=$?
    printf 'Producer thất bại: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

Không nên coi command substitution là một cách “truyền biến hai chiều”. Đây là **truyền dữ liệu có mã hóa theo stdout** với quy tắc của shell.

## 22. Dùng công cụ phù hợp để tính tổng hay đếm ngay trong pipeline

Nếu mục tiêu chỉ là số lượng hoặc tổng, đôi khi **không cần vòng lặp Bash**.

### Đếm dòng

~~~bash
printf '%s\n' alpha beta gamma | wc -l
~~~

### Tính tổng

~~~bash
printf '%s\n' 10 20 30 |
  awk '{ total += $1 } END { print total + 0 }'
~~~

Kết quả:

~~~text
60
~~~

Cách này làm phép tính bên trong `awk` và **trả kết quả qua stdout**. Nó thường phù hợp khi dữ liệu có quy ước rõ: mỗi dòng một số và bộ dữ liệu đã được kiểm tra.

### Khi nào vẫn nên dùng Bash loop?

- Mỗi bản ghi cần quyết định điều kiện, gọi hàm hoặc lệnh ngoài.
- Cần cập nhật một số biến/mảng cho các bước tiếp theo trong cùng script.
- Cần kiểm soát lỗi từng record.
- Cần xử lý tên file và ranh giới dữ liệu đặc biệt.
- Chương trình xử lý chuyên dụng không mô tả đúng logic nghiệp vụ.

**Chọn theo hợp đồng dữ liệu.** `awk` không tự biến input sai định dạng thành “số hợp lệ”. Dữ liệu JSON/CSV/XML phức tạp cần parser phù hợp, không chỉ `awk` hoặc `read`.

## 23. Mảng Bash: thêm phần tử trong pipeline có thể bị mất

Ví dụ thường gặp:

~~~bash
items=()

printf '%s\n' apple banana |
  while IFS= read -r item; do
    items+=("$item")
  done

printf 'Số phần tử: %s\n' "${#items[@]}"
~~~

Trong Bash thông dụng, mảng `items` của shell cha vẫn rỗng vì vòng lặp đã thêm phần tử vào **mảng ở subshell**.

### Dùng input redirection hoặc process substitution

~~~bash
items=()

while IFS= read -r item; do
  items+=("$item")
done < <(printf '%s\n' apple banana)

printf 'Số phần tử: %s\n' "${#items[@]}"
printf 'item: <%s>\n' "${items[@]}"
~~~

Kết quả thông thường:

~~~text
Số phần tử: 2
item: <apple>
item: <banana>
~~~

Đây là một ví dụ phù hợp với `<(...)` khi producer chỉ là `printf` kiểm soát được. Nhưng với producer có thể lỗi, **kiểm tra thành công của producer riêng** hoặc chọn phương án dựa trên tệp tạm.

### `mapfile` / `readarray`

Bash hỗ trợ builtin `mapfile` (tên khác là `readarray`) để nạp các dòng vào mảng:

~~~bash
mapfile -t items < './data.txt'

printf 'items=%s\n' "${#items[@]}"
~~~

`-t` loại delimiter newline ở cuối mỗi dòng khi nạp. Với dữ liệu có newline nằm trong giá trị, dùng dòng làm delimiter là sai; với file lớn, nạp toàn bộ vào mảng có thể tốn nhiều bộ nhớ.

Khi dùng:

~~~bash
mapfile -t items < <(some-producer)
~~~

`mapfile` có thể báo thành công dù producer bên trong process substitution thất bại. Vẫn là **bẫy status producer** như ở vòng `while`.

## 24. Tên file có khoảng trắng, tab, newline: nên dùng byte NUL

Không nên đọc danh sách tên file Unix bằng newline nếu cần hỗ trợ **mọi tên file hợp lệ**. Ví dụ:

~~~bash
# Dễ sai nếu filename chứa newline:
find . -type f |
  while IFS= read -r path; do
    printf '%s\n' "$path"
  done
~~~

Tên file Unix có thể chứa dấu cách, tab và newline. Nếu tên chứa newline, một filename có thể bị hiểu thành **nhiều record**.

### Dùng NUL-delimited data

Trong Bash, với `find` hỗ trợ `-print0`:

~~~bash
count=0

while IFS= read -r -d '' path; do
  count=$((count + 1))
  printf 'File: %q\n' "$path"
done < <(find . -type f -print0)

printf 'Số file đã đọc: %s\n' "$count"
~~~

- `find -print0` phát byte NUL sau mỗi filename.
- `read -d ''` trong Bash dùng NUL làm delimiter.
- `IFS=` và `-r` giữ nguyên khoảng trắng/backslash.
- `printf '%q'` in tên file dạng thuận tiện để quan sát ký tự đặc biệt.
- Vì vòng lặp không nằm sau dấu pipe, biến `count` có thể được cập nhật ở shell hiện tại.

**Nhưng** exit status của `find` bên trong `<(...)` **không tự được kiểm tra**. Nếu gặp lỗi quyền truy cập, số đếm có thể thấp hơn thực tế.

### Khi cần cả an toàn filename và kiểm tra producer

Một lựa chọn là ghi danh sách NUL-delimited vào **file tạm an toàn**, kiểm tra trạng thái `find` rồi đọc từ file:

~~~bash
tmp=$(mktemp) || exit 1
trap 'rm -f -- "$tmp"' EXIT

if find . -type f -print0 > "$tmp"; then
  count=0

  while IFS= read -r -d '' path; do
    count=$((count + 1))
  done < "$tmp"

  printf 'Số file: %s\n' "$count"
else
  rc=$?
  printf 'find thất bại (rc=%s)\n' "$rc" >&2
  exit "$rc"
fi
~~~

Mẫu này phù hợp hơn nếu **sai số lượng do producer thất bại là không thể chấp nhận**. Tránh tự tạo file tạm bằng tên cố định dễ bị đụng/symlink và chỉ dọn đúng file do script tạo ra.

## 25. `read` và stdin chung: một lệnh trong thân có thể “ăn mất” input

Đôi khi vòng lặp không xử lý hết các dòng dù không có lỗi scope. Nguyên nhân khác: **lệnh trong thân cũng đọc từ stdin của vòng lặp**.

Ví dụ:

~~~bash
printf '%s\n' first second third |
  while IFS= read -r line; do
    printf 'Current: %s\n' "$line"
    cat > /dev/null
  done
~~~

`cat` **đọc tiếp stdin**, tức đọc từ cùng pipe với `read`, nên nó có thể tiêu thụ hết các dòng còn lại ngay ở lượt đầu. Vòng lặp không còn dữ liệu.

### Cách kiểm soát stdin của lệnh trong thân

Nếu một lệnh phụ không được phép đọc từ nguồn input của vòng:

~~~bash
while IFS= read -r line; do
  printf 'Current: %s\n' "$line"
  some-command < /dev/null
done < './data.txt'
~~~

Ở ví dụ này, `some-command` là lệnh minh họa. `< /dev/null` cung cấp EOF ngay cho stdin của lệnh phụ trên Unix-like. Với CLI cụ thể, có thể cần **tùy chọn non-interactive** hoặc cơ chế không hỏi người dùng; một số chương trình đọc trực tiếp từ terminal thay vì stdin.

Ví dụ quen thuộc là một lệnh remote như `ssh` có thể đọc stdin; `ssh -n` là một lựa chọn của `ssh` trong những tình huống không muốn tiêu thụ stdin. Luôn xem hợp đồng của ứng dụng trước khi dùng.

**Hai lỗi dễ nhầm nhau:**

- **Biến không đổi ở parent:** do subshell environment.
- **Vòng dừng sớm hoặc thiếu record:** có thể do lệnh phụ tiêu thụ cùng stdin, producer dừng, dữ liệu thiếu newline hoặc lỗi đọc.

## 26. Vòng lặp chạy trong hàm: scope còn chịu ảnh hưởng pipeline

Một hàm Bash thông thường có thể cập nhật biến của shell gọi, tùy cách khai báo:

~~~bash
count=0

count_lines() {
  while IFS= read -r line; do
    count=$((count + 1))
  done < './data.txt'
}

count_lines
printf 'count=%s\n' "$count"
~~~

Trong trường hợp thông thường, biến `count` bên ngoài hàm được cập nhật vì hàm và vòng lặp thực thi trong **shell hiện tại**.

Nhưng:

~~~bash
count=0

count_lines_from_stdin() {
  while IFS= read -r line; do
    count=$((count + 1))
  done
}

printf '%s\n' A B C | count_lines_from_stdin

printf 'count=%s\n' "$count"
~~~

Hàm `count_lines_from_stdin` là **phần tử cuối pipeline**; trong Bash thông thường nó chạy trong subshell environment, nên `count` của caller vẫn 0.

### `local` không vượt qua ranh giới tiến trình

~~~bash
count_lines() {
  local local_count=0

  printf '%s\n' alpha beta |
    while IFS= read -r line; do
      local_count=$((local_count + 1))
    done

  printf 'local_count=%s\n' "$local_count"
}
~~~

`local` tạo biến cục bộ cho hàm, nhưng **không buộc vòng lặp pipeline cập nhật biến ở môi trường hàm cha**. Trong Bash thông dụng, nó vẫn có thể in 0.

Để sửa, đưa stdin của vòng về từ file/here-doc/process substitution hoặc trả kết quả có chủ đích, thay vì thêm `local` rồi mong scope tự liên thông.

## 27. Biến môi trường, thư mục làm việc và shell options trong loop

Tất cả thay đổi trạng thái shell bên trong vòng lặp pipeline chịu cùng ranh giới:

~~~bash
mode='normal'
start_dir=$PWD

printf '%s\n' test |
  while IFS= read -r line; do
    mode='test'
    export mode
    cd /tmp || exit 1
    umask 077
  done

printf 'mode=%s\n' "$mode"
printf 'PWD vẫn là %s\n' "$PWD"
~~~

Trong Bash thông dụng:

- `mode` ở shell cha vẫn là `normal`.
- `PWD` ở shell cha vẫn là thư mục ban đầu.
- `umask` thay đổi bên trong môi trường loop không làm umask cha đổi.
- Tuy nhiên nếu vòng lặp **tạo file** khi umask mới có hiệu lực, quyền file đó đã chịu ảnh hưởng.

### Đừng dùng `exit` như một phép “return bình thường”

Nếu `exit 1` chạy bên trong vòng lặp ở subshell, nó có thể chỉ kết thúc **phần tử pipeline đó**, không phải toàn bộ script cha. Nếu shell cha đang bật `set -e` hoặc `pipefail`, hành vi tiếp theo còn tùy vị trí/ngữ cảnh.

Một script muốn dừng toàn bộ công việc cần **kiểm tra trạng thái pipeline từ caller**, không dựa vào giả định `exit` trong child luôn giết parent.

Ví dụ:

~~~bash
if printf '%s\n' bad |
   while IFS= read -r line; do
     if [[ "$line" == bad ]]; then
       printf 'Bad record\n' >&2
       exit 7
     fi
   done
then
  printf 'All good\n'
else
  rc=$?
  printf 'Loop failed with %s\n' "$rc" >&2
fi
~~~

Bash shell cha có thể quan sát status của pipeline, vì thành phần cuối trả `7`. Mẫu này khác việc cố đặt một biến `error_seen=true` trong child rồi đọc nó ở cha.

## 28. Background pipeline và `wait`

Một pipeline được chạy ở nền:

~~~bash
printf '%s\n' alpha beta |
  while IFS= read -r line; do
    printf 'Background item: %s\n' "$line"
  done &
pid=$!

wait "$pid"
status=$?

printf 'Background pipeline status=%s\n' "$status"
~~~

Có nhiều trạng thái cần xem xét:

- Pipeline chạy **bất đồng bộ**; shell cha có thể thực thi tiếp trước khi vòng lặp kết thúc.
- `$!` cho biết một PID liên quan job background gần nhất theo quy tắc Bash.
- `wait` giúp chờ job/process và thu status được shell cung cấp.
- Phép gán biến ở background không tự cập nhật biến của shell cha.
- Tùy cách tổ chức và job control, bạn phải kiểm tra xem status thu được **có thực sự phản ánh mọi thành phần** mà nghiệp vụ yêu cầu hay không.

**`lastpipe` không biến một async pipeline thành một chuỗi thao tác sửa biến ở shell cha.** Nếu cần đưa kết quả job nền về caller, phải thiết kế **stdout/file/IPC hoặc cơ chế thu kết quả**.

## 29. POSIX `sh` và các shell Unix khác không phải lúc nào giống Bash

Với POSIX shell, quy tắc pipeline cho phép **khác biệt triển khai** trong việc lệnh nào chạy trong subshell environment. Nhiều shell chạy từng thành phần trong subshell; một số shell có thể chạy **thành phần cuối ở shell hiện tại** theo phần mở rộng được phép.

Do đó câu sau không đúng với mọi shell:

> “Mọi `while` ở bên phải dấu pipe luôn làm mất biến của parent.”

Điều đúng và portable hơn là:

> **Không nên dựa vào việc thay đổi biến ở một thành phần pipeline sẽ tồn tại ở shell cha** khi chưa biết rõ shell/phiên bản và hợp đồng thực thi.

Ví dụ một số shell như `ksh` hoặc `zsh` có hành vi khác Bash mặc định trong những tình huống pipeline. Ngay cả Bash cũng có `lastpipe`.

| Khía cạnh | Bash mặc định thông dụng | Bash với `lastpipe` và điều kiện phù hợp | POSIX `sh` nói chung |
| --- | --- | --- | --- |
| Phần tử bên trái pipe | Subshell environment | Vẫn thường riêng | Không dựa vào khả năng cập nhật cha |
| Phần tử cuối pipe | Thường subshell | Có thể chạy trong shell hiện tại | Có khác biệt triển khai |
| `BASH_SUBSHELL`, `BASHPID` | Có | Có | Không portable |
| `shopt -s lastpipe` | Có trên bản Bash hỗ trợ | Đang bật | Không thuộc POSIX |
| `< <(...)` | Bash hỗ trợ | Bash hỗ trợ | Không thuộc POSIX |
| `while ... done < file` | Thường ở shell hiện tại | Tương tự | Portable theo cú pháp shell |
| `IFS= read -r` | Có | Có | Có với các giới hạn định dạng thích hợp |

### Cách thiết kế tương thích POSIX hơn

Khi input đến từ file:

~~~sh
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < input.txt

printf 'count=%s\n' "$count"
~~~

Đoạn này dùng `read -r`, redirection và arithmetic expansion phổ biến trong POSIX shell. Không dùng mảng Bash hoặc `process substitution`.

Nếu input chỉ có thể đến từ producer, và bạn bắt buộc kiểm tra lỗi, hãy **tách bước tạo dữ liệu và xử lý** theo hợp đồng phù hợp, thay vì dựa vào biến của last pipeline component.

## 30. Khác biệt với PowerShell `ForEach-Object`

PowerShell có pipeline **đối tượng** giữa cmdlet, không chỉ byte stream text giữa CLI Unix. Ví dụ:

~~~powershell
$total = 0

1, 2, 3 | ForEach-Object {
    $total += $_
}

Write-Output "Total: $total"
~~~

Trong cách thực thi pipeline cmdlet PowerShell thông thường, script block của `ForEach-Object` có thể cập nhật biến `$total` trong ngữ cảnh gọi và kết quả là `6`. **Không được áp dụng máy móc kết luận “while sau pipe mất biến” của Bash sang PowerShell**.

### Vòng lặp ngôn ngữ `foreach`

~~~powershell
$total = 0

foreach ($n in 1, 2, 3) {
    $total += $n
}

Write-Output "Total: $total"
~~~

`foreach` là cấu trúc ngôn ngữ PowerShell, không phải Bash `while read`. Nó chạy trên **collection đối tượng** đã có và có quy tắc scope của PowerShell.

### `ForEach-Object -Parallel` lại khác

PowerShell 7+ hỗ trợ:

~~~powershell
1..3 | ForEach-Object -Parallel {
    "Item $_"
}
~~~

Những script block song song có thể chạy trong các **runspace riêng**, với quy tắc truy cập/copy dữ liệu khác script block `ForEach-Object` thông thường. Thay đổi một biến thường của caller bên trong parallel script block **không tự truyền về caller**.

Để nhận kết quả từ parallel work, ưu tiên **xuất object/kết quả qua pipeline** hoặc dùng cơ chế đồng bộ được tài liệu PowerShell hỗ trợ, không dựa vào phép gán một biến scalar từ nhiều runspace.

### Job và tiến trình cũng có môi trường riêng

`Start-Job` trong PowerShell thường thực thi công việc trong một môi trường job riêng; dữ liệu được đưa về caller qua `Receive-Job`. Một chương trình native cũng không thể trực tiếp sửa biến PowerShell của caller. Phải phân biệt **pipeline cmdlet**, **runspace**, **job** và **process**.

## 31. Windows Command Prompt: không suy luận theo scope Bash

Trong CMD, dấu `|` cũng kết nối output và input, nhưng parser, biến môi trường và việc thực thi từng phía của pipeline khác Bash.

~~~bat
@echo off
set "COUNT=0"

echo alpha | findstr /i "alpha"
echo COUNT=%COUNT%
~~~

Lệnh trên chỉ minh họa kết nối stdout→stdin trong CMD; **nó không tạo một vòng lặp tự cập nhật COUNT**.

Trong batch, các khối `(...)` có hành vi **percent expansion tại thời điểm parse**:

~~~bat
@echo off
set "COUNT=0"

(
    set /a COUNT+=1
    echo COUNT=%COUNT%
)
~~~

Lệnh `echo` có thể hiển thị giá trị cũ do `%COUNT%` đã được mở rộng khi khối được parse, dù `set /a` thay đổi biến trong tiến trình CMD thích hợp.

Khi các khối có mặt trong **pipeline CMD**, việc tạo các tiến trình command interpreter con có thể càng làm thay đổi hiệu lực của phép gán. Không coi `cmd.exe` có một bản sao trực tiếp của `lastpipe` hay Bash `BASH_SUBSHELL`.

**Nguyên tắc đa nền tảng:** Với Windows, xác định rõ script đang chạy bằng **PowerShell hay CMD** và dùng cách xử lý dữ liệu phù hợp ngôn ngữ đó, thay vì chép nguyên một vòng `while read` Bash sang Windows.

## 32. Mẫu script thực tế: đếm log theo trạng thái mà không mất biến

Giả sử cần đọc một file log **mỗi sự kiện một dòng**, và đếm hai nhóm `ERROR`, `WARN`. Cần giữ hai counter để in một bản tổng kết.

Script Bash:

~~~bash
#!/usr/bin/env bash
set -u

if (( $# != 1 )); then
  printf 'Usage: %s LOG_FILE\n' "$0" >&2
  exit 2
fi

log_file=$1

if [[ ! -f "$log_file" ]]; then
  printf 'Không phải regular file: %s\n' "$log_file" >&2
  exit 2
fi

errors=0
warnings=0
records=0
line=''

# File redirection: vòng lặp chạy trong shell hiện tại.
while IFS= read -r line || [[ -n "$line" ]]; do
  records=$((records + 1))

  case "$line" in
    *ERROR*) errors=$((errors + 1)) ;;
    *WARN*)  warnings=$((warnings + 1)) ;;
  esac
done < "$log_file"

printf 'records=%s\n' "$records"
printf 'errors=%s\n' "$errors"
printf 'warnings=%s\n' "$warnings"
~~~

### Tạo dữ liệu giả để tự thử

Trong thư mục thực hành riêng:

~~~bash
printf '%s\n' \
  'INFO startup' \
  'WARN high latency' \
  'ERROR cannot reach database' \
  'INFO recovered' \
  'ERROR retry failed' > './sample.log'
~~~

Chạy:

~~~bash
bash ./count-log.sh './sample.log'
~~~

Kết quả dự kiến:

~~~text
records=5
errors=2
warnings=1
~~~

### Vì sao thiết kế này giữ được biến?

- Vòng `while` nhận stdin **qua `< "$log_file"`**, không qua `cat "$log_file" | while`.
- Các phép gán vào `errors`/`warnings`/`records` thực hiện trong môi trường shell của script.
- `case` phân loại một dòng theo shell pattern. Đây là ví dụ cho log text đơn giản; nó không phải một parser JSON/CSV tổng quát.
- Biến đường dẫn được quote để giữ khoảng trắng.
- Toán tử `records=$((records + 1))` không mắc bẫy status của `((records++))` nếu sau này bạn bật `set -e`.

### Giới hạn cần xử lý khi nâng cấp thành production

- Kiểm tra `-f` không thay thế việc kiểm tra lỗi mở/đọc file thực tế và không loại bỏ rủi ro TOCTOU.
- Nếu file có nội dung nhị phân, newline trong record hoặc encoding không tương thích, loop text có thể đọc sai.
- Pattern `*ERROR*` khớp từ con trong toàn dòng; nó cũng khớp `NOERROR`. Nếu format có trường severity riêng, nên parse đúng trường.
- Chương trình nên quyết định có chấp nhận file đang được ghi đồng thời hay không.
- Với dữ liệu lớn, dùng `awk` hoặc công cụ chuyên xử lý log có thể hiệu quả hơn.
- Nếu muốn báo lỗi I/O trong quá trình đọc một cách chi tiết, cần cơ chế chẩn đoán/đọc thích hợp hơn việc chỉ đếm vòng lặp; `read` dùng status khác 0 cả cho EOF thông thường.

## 33. Mẫu streaming nhưng vẫn cần kết quả ở caller

Khi bắt buộc xử lý streaming từ một producer thay vì file, có ba hướng thiết kế.

### Hướng A — Chấp nhận process substitution với hợp đồng đã kiểm soát

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' alpha beta)
~~~

Ưu điểm: stream đến vòng lặp, `count` được giữ. Giới hạn: producer status không tự được thu.

### Hướng B — Trả kết quả tính toán qua stdout

~~~bash
count=$(
  printf '%s\n' alpha beta |
    awk 'END { print NR }'
)
~~~

Ưu điểm: trạng thái biến của caller được đặt bằng output; không cần phụ thuộc lastpipe. Giới hạn: dữ liệu qua stdout, command substitution và pipeline có chính sách exit status riêng, cần kiểm tra nếu producer có thể hỏng.

### Hướng C — Tách bước và kiểm tra status bằng file tạm

~~~bash
tmp=$(mktemp) || exit 1
trap 'rm -f -- "$tmp"' EXIT

if some-producer > "$tmp"; then
  count=0
  while IFS= read -r line; do
    count=$((count + 1))
  done < "$tmp"
else
  rc=$?
  printf 'Producer thất bại: %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Ưu điểm: kiểm tra được producer trước khi xử lý và giữ biến. Nhược điểm: cần đĩa, bảo vệ quyền file, cleanup và xử lý dữ liệu lớn.

### Ma trận lựa chọn

| Yêu cầu | Hướng phù hợp |
| --- | --- |
| Data có sẵn trong file, cần counter sau vòng | `while ... done < file` |
| Dữ liệu ngắn nhúng trong script | Here-document |
| Chuỗi nhỏ có sẵn trong biến Bash | Here-string `<<<` |
| Producer streaming, cần biến ở caller, chấp nhận theo dõi lỗi riêng | `while ... done < <(producer)` |
| Producer thất bại phải làm workflow thất bại, dữ liệu vừa phải | Tệp tạm, kiểm tra status, rồi loop đọc file |
| Chỉ cần count/sum | Tool chuyên dụng như `wc`/`awk` và đọc output |
| Kiểm soát Bash version/job control và cần phần tử cuối ở caller | Xem xét `lastpipe` với kiểm thử |
| Cần portable POSIX `sh` | Tránh giả định biến sửa trong phần tử pipeline sẽ còn ở caller |

## 34. Các lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Counter tăng trong loop nhưng ngoài vẫn 0 | Loop là phần tử pipeline ở subshell | Dùng input redirection/process substitution hoặc trả output |
| Bọc loop bằng `{ ...; }` vẫn mất biến | Ngữ cảnh pipeline vẫn tạo subshell | Chuyển nguồn stdin, không chỉ bọc ngoặc |
| `export count` rồi vẫn không đổi | Export không cho con sửa environment của cha | Trả dữ liệu bằng stdout/IPC |
| `cd` trong loop không đổi thư mục cha | Subshell chỉ đổi cwd riêng | Dùng loop ở shell hiện tại nếu thực sự cần đổi cwd |
| `lastpipe` bật nhưng vẫn mất biến | Job control bật, Bash quá cũ hoặc loop không phải phần tử cuối | Kiểm tra phiên bản, `set +m`, vị trí phần tử |
| `while ... | tee` làm mất counter | Loop đứng phía trái pipe | Dùng redirect log hoặc thiết kế output/status riêng |
| Process substitution giữ biến nhưng lệnh nguồn lỗi bị bỏ qua | Status producer không nằm trong status của loop | Tách bước hoặc theo dõi producer tường minh |
| `set -o pipefail` không làm biến đổi ở cha | `pipefail` chỉ điều chỉnh exit status | Phân biệt status và scope |
| Vòng dừng sau record đầu | Lệnh trong thân tiêu thụ stdin của loop | Đổi stdin lệnh phụ hoặc cờ non-interactive |
| Dòng cuối không có newline bị bỏ | `read` trả EOF trước khi gặp delimiter | Dùng `read ... || [[ -n "$line" ]]` trong Bash |
| Tên file có newline bị tách thành hai | Newline không phải delimiter an toàn cho filename | `find -print0` + `read -d ''` |
| `((count++))` làm script `set -e` thoát | Giá trị post-increment cũ là 0 nên status 1 | `count=$((count + 1))` |
| `PIPESTATUS` không còn mã của pipeline | Đã chạy lệnh khác trước khi lưu | Sao chép ngay: `statuses=("${PIPESTATUS[@]}")` |
| Lỗi producer bị che bởi consumer trả 0 | Status pipeline mặc định lấy lệnh cuối | `pipefail` hoặc lưu `PIPESTATUS` |
| Trong PowerShell `ForEach-Object` lại giữ biến | Pipeline đối tượng PowerShell khác Bash | Xem đúng scope/runspace của PowerShell |
| Trong CMD khối ngoặc in giá trị cũ | Percent expansion tại thời điểm parse | Tìm hiểu delayed expansion, không nhầm với subshell |

## 35. Bài tập có đáp án

### Bài 1 — Dự đoán counter

~~~bash
count=0

printf '%s\n' one two |
  while IFS= read -r line; do
    count=$((count + 1))
  done

printf '%s\n' "$count"
~~~

**Đáp án:** Trong Bash thông dụng, in `0`. Vòng `while` chạy trong subshell environment của pipeline.

### Bài 2 — Chỉnh một dòng để biến tồn tại

Có file `data.txt` hai dòng. Thay cấu trúc:

~~~bash
cat './data.txt' |
  while IFS= read -r line; do
    count=$((count + 1))
  done
~~~

để sửa được biến `count` ngoài vòng.

**Đáp án:**

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < './data.txt'
~~~

### Bài 3 — Ngoặc nhọn có giải quyết không?

~~~bash
flag=old
printf '%s\n' new | {
  while IFS= read -r line; do flag=$line; done
}
printf '%s\n' "$flag"
~~~

**Đáp án:** Thông thường in `old`. Ngoặc nhọn không tự tạo subshell, nhưng cả nhóm đứng trong pipeline nên có subshell environment.

### Bài 4 — Export biến trong child

~~~bash
MODE=old
export MODE

printf '%s\n' new |
  while IFS= read -r line; do
    MODE=$line
    export MODE
  done

printf '%s\n' "$MODE"
~~~

**Đáp án:** Thông thường in `old`. `export` chỉ cung cấp environment cho các tiến trình được khởi chạy từ context đó.

### Bài 5 — Kiểm tra bằng `BASHPID`

**Câu hỏi:** Vì sao `$$` có thể giống nhau trong parent và subshell nhưng `BASHPID` khác?

**Đáp án:** Bash định nghĩa `$$` theo PID của shell gốc theo những ngữ cảnh liên quan subshell; `BASHPID` phản ánh PID của Bash đang thực thi. Dùng các biến này để **quan sát**, không xây logic business dựa trên một PID.

### Bài 6 — Process substitution

~~~bash
count=0

while IFS= read -r line; do
  count=$((count + 1))
done < <(printf '%s\n' A B C)
~~~

**Câu hỏi:** `count` cuối bằng bao nhiêu và giới hạn quan trọng là gì?

**Đáp án:** Thông thường bằng `3`. Producer trong `<(...)` có status riêng, không tự gộp vào status của vòng.

### Bài 7 — `lastpipe` cần gì?

**Câu hỏi:** Bật `shopt -s lastpipe` trong Bash nhưng vòng cuối vẫn không sửa biến. Nêu hai lý do có thể.

**Đáp án:** Job control đang bật; hoặc Bash/phiên bản không hỗ trợ hoặc không thỏa điều kiện. Ngoài ra, loop có thể không phải phần tử cuối hoặc pipeline chạy nền. Không coi `lastpipe` là tính năng POSIX.

### Bài 8 — Vòng lặp bên trái `tee`

~~~bash
count=0

for n in 1 2 3; do
  count=$((count + 1))
  printf '%s\n' "$n"
done | tee './out.txt'
~~~

**Câu hỏi:** Vì sao count ở caller có thể vẫn 0?

**Đáp án:** Vòng `for` là phần tử **bên trái** của pipeline. `lastpipe` nếu bật cũng chỉ xét phần tử cuối, ở đây là `tee`.

### Bài 9 — Phân biệt lỗi input

~~~bash
while IFS= read -r line; do
  :
done < <(bash -c 'exit 9')

printf '%s\n' "$?"
~~~

**Đáp án:** Vòng có thể trả 0 dù producer trả 9. Không dựa vào `$?` của vòng để xác nhận thành công của lệnh bên trong process substitution.

### Bài 10 — `PIPESTATUS`

~~~bash
bash -c 'exit 5' | cat
codes=("${PIPESTATUS[@]}")
~~~

**Đáp án:** Thông thường `codes[0]=5`, `codes[1]=0`. Việc copy phải thực hiện ngay sau pipeline.

### Bài 11 — Mảng trong loop

**Yêu cầu:** Có file `items.txt` một tên mỗi dòng; thêm tất cả tên vào mảng Bash và dùng được mảng sau loop.

**Đáp án:**

~~~bash
items=()

while IFS= read -r item; do
  items+=("$item")
done < './items.txt'

printf 'count=%s\n' "${#items[@]}"
~~~

Giữ nguyên dữ liệu có khoảng trắng nhờ `IFS= read -r` và `"$item"`. Cần định dạng khác nếu tên có newline.

### Bài 12 — Filename chứa newline

**Câu hỏi:** Vì sao `find . -type f | while read name` không đủ an toàn cho mọi filename Unix?

**Đáp án:** Filename có thể chứa newline. Dùng `find -print0` và Bash `IFS= read -r -d '' name`, đồng thời thiết kế cách kiểm tra lỗi của `find`.

### Bài 13 — Lệnh phụ đọc mất stdin

~~~bash
while IFS= read -r line; do
  cat > /dev/null
done < './data.txt'
~~~

**Đáp án:** `cat` có thể đọc hết dữ liệu còn lại từ stdin chung, nên vòng xử lý ít record hơn dự kiến. Dùng `cat < /dev/null` nếu chỉ muốn nó nhận stdin rỗng, hoặc bỏ lệnh không cần thiết.

### Bài 14 — PowerShell

~~~powershell
$sum = 0
1..3 | ForEach-Object { $sum += $_ }
$sum
~~~

**Đáp án:** Với pipeline cmdlet PowerShell thông thường, biến `$sum` trong ngữ cảnh gọi được cập nhật và kết quả thường là `6`. Không suy luận theo subshell của Bash. Với `-Parallel` hoặc job riêng, phải xét runspace/process và cơ chế truyền kết quả.

### Bài 15 — Thiết kế chắc chắn nhất

**Câu hỏi:** Job CI lấy danh sách từ producer, producer có thể thất bại, sau đó loop cần cập nhật mảng và không được bỏ qua lỗi. Chọn giải pháp nào?

**Đáp án:** Một lựa chọn đơn giản, dễ kiểm tra là producer ghi vào **file tạm an toàn**, kiểm tra exit status, sau đó loop đọc file bằng `< file` để mảng được cập nhật trong shell hiện tại. Process substitution chỉ giải quyết scope nếu không có cơ chế theo dõi producer riêng.

## 36. Checklist trước khi đưa vào script

- [ ] Tôi biết vòng `while`/`for` đang nằm **ngoài pipeline, vế trái hay vế phải**.
- [ ] Tôi không mặc định biến được sửa trong phần tử pipeline sẽ quay về shell cha.
- [ ] Tôi hiểu `{ ...; }` không khắc phục việc pipeline tạo subshell environment.
- [ ] Tôi không coi `export` là cách child cập nhật biến môi trường của parent.
- [ ] Tôi chọn **`done < file`** khi dữ liệu đã ở file.
- [ ] Tôi hiểu here-document/here-string cấp stdin mà không nhất thiết tạo pipeline.
- [ ] Tôi dùng `< <(producer)` chỉ khi chấp nhận và đã xử lý giới hạn của producer status.
- [ ] Tôi không coi `pipefail` là cơ chế sửa scope biến.
- [ ] Tôi sao chép `PIPESTATUS` ngay sau pipeline khi cần mã từng bước.
- [ ] Tôi không dựa vào `lastpipe` nếu chưa kiểm soát Bash version/job control.
- [ ] Tôi không dùng `((count++))` bừa bãi trong code có `set -e`.
- [ ] Tôi đọc text bằng `IFS= read -r` và xử lý dòng cuối thiếu newline nếu cần.
- [ ] Tôi dùng delimiter NUL khi filename có thể chứa newline.
- [ ] Tôi không để lệnh con trong thân loop tiêu thụ stdin của vòng ngoài ý muốn.
- [ ] Tôi phân biệt lỗi producer, lỗi đọc, lỗi xử lý record và trường hợp không có dữ liệu.
- [ ] Tôi không dùng subshell như cách “rollback” tệp hoặc tác động network.
- [ ] Tôi kiểm tra đúng shell khi chạy script: Bash, POSIX `sh`, PowerShell hay CMD.
- [ ] Tôi có bài thử cho input rỗng, một dòng, nhiều dòng, dấu cách, newline cuối, producer thất bại và consumer đóng sớm.
- [ ] Tôi không bật debug/tracing làm lộ dữ liệu nhạy cảm.

## 37. Ghi nhớ

Trong Bash, cấu trúc **`producer | while IFS= read -r line; do ...; done`** thường khiến vòng `while` chạy trong **subshell environment**. Vòng lặp nhìn thấy giá trị ban đầu của biến shell cha nhưng những phép gán như `count=$((count + 1))`, thêm vào mảng, `cd` hoặc `export` **không tự quay ngược về parent**. Bọc vòng bằng `{ ...; }` không loại bỏ hiệu ứng subshell khi cả nhóm vẫn là một phần tử pipeline.

Nếu input đã có trong file, cách dễ hiểu là **`while ...; done < file`**. Nếu dữ liệu được sinh từ lệnh khác, `while ...; done < <(producer)` giúp giữ biến trong shell hiện tại nhưng **không tự kiểm tra mã thoát producer**. Với công việc cần tính đúng và phát hiện lỗi producer, hãy tách bước ghi dữ liệu tạm, kiểm tra status rồi mới xử lý — hoặc thiết kế một kênh truyền kết quả/trạng thái riêng. `PIPESTATUS` và `pipefail` hỗ trợ kiểm tra pipeline nhưng **không thay đổi quy tắc scope**.

Bash có ngoại lệ **`lastpipe`** cho thành phần cuối khi đáp ứng điều kiện phiên bản và job control. Những shell Unix khác có thể có hành vi riêng; PowerShell pipeline đối tượng và CMD cũng không tuân cùng ngữ nghĩa Bash. Vì vậy, khi viết automation, hãy xác định **môi trường thực thi của vòng lặp, nguồn stdin, ranh giới dữ liệu, exit status và cách truyền kết quả về caller**. Làm rõ năm điểm này sẽ tránh được lỗi biến “biến mất” và những sai lệch khó tìm trong script.
