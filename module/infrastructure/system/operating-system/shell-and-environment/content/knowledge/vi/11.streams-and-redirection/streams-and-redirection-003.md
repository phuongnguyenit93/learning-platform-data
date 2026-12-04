# Đọc từ tệp, ghi đè tệp và ghi nối

Một lệnh như `cat < input.txt > output.txt` có thể trông đơn giản, nhưng chỉ một ký hiệu khác đi sẽ thay đổi dữ liệu trên đĩa: `>` **tạo mới hoặc ghi đè**, còn `>>` **ghi nối**. Nếu dùng nhầm `>` với một tệp log đang chứa lịch sử, nội dung cũ có thể mất ngay khi shell chuẩn bị chạy chương trình. Nếu nhầm luồng đầu ra với luồng lỗi, bạn có thể ghi được kết quả bình thường nhưng lại bỏ sót thông báo lỗi.

Trong chương **Luồng và chuyển hướng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này hướng dẫn cách đưa dữ liệu **từ tệp vào stdin**, đưa **stdout ra tệp bằng ghi đè**, và **ghi nối** kết quả vào tệp có sẵn. Nội dung đặt các thao tác trong bối cảnh làm chủ shell, đường dẫn, quoting, biến môi trường, pipeline, mã thoát và viết script an toàn. Trọng tâm là Bash/POSIX `sh`, với phần đối chiếu PowerShell và CMD để bạn không áp dụng nhầm cú pháp giữa các nền tảng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận biết ba luồng chuẩn **stdin**, **stdout**, **stderr** và số hiệu file descriptor `0`, `1`, `2` trên shell Unix.
- Dùng `<`, `>`, `>>`, `2>`, `2>>` để đọc, ghi đè và ghi nối đúng luồng trong Bash/POSIX `sh`.
- Giải thích **ai mở tệp**, **thời điểm tệp bị cắt rỗng**, và vì sao lệnh chưa in gì vẫn có thể làm mất nội dung cũ.
- Dùng quoting để bảo vệ đường dẫn có dấu cách và đọc tệp theo dòng mà không làm hỏng nội dung do `read` xử lý.
- Phân biệt việc ghi stdout với ghi stderr; hiểu `2>&1` và **thứ tự** các phép chuyển hướng.
- Sử dụng `noclobber` cùng quy trình ghi vào tệp mới để giảm nguy cơ ghi đè nhầm.
- Chọn cú pháp tương ứng trong PowerShell (`Get-Content`, `Set-Content`, `Add-Content`) và CMD (`type`, `>`, `>>`) khi cần.
- Kiểm tra tệp đầu vào, mã thoát, định dạng dòng, encoding và những tình huống ghi nối đồng thời.

## 2. Mô hình ba luồng chuẩn của tiến trình

Khi được khởi chạy theo cách thông thường trong một terminal, chương trình thường có các luồng:

| Luồng | Số hiệu trên Unix | Hướng nhìn từ chương trình | Dùng cho |
| --- | --- | --- | --- |
| **stdin** — standard input | `0` | Chương trình **đọc** | Nội dung nhập từ bàn phím, tệp hoặc pipeline |
| **stdout** — standard output | `1` | Chương trình **ghi** | Kết quả bình thường, dữ liệu xử lý |
| **stderr** — standard error | `2` | Chương trình **ghi** | Lỗi, chẩn đoán, cảnh báo tùy chương trình |

Sơ đồ cơ bản:

```text
                    Tiến trình xử lý dữ liệu
      stdin (0) ───────────────►│
      đọc từ tệp / terminal     │
                                 ├────────────► stdout (1)
                                 │              kết quả bình thường
                                 └────────────► stderr (2)
                                                thông báo lỗi
```

Nếu không chỉ định chuyển hướng, stdin thường đến từ terminal, còn stdout/stderr thường xuất ra terminal. Shell có thể **thay đầu mút** của các luồng này bằng tệp, pipe hoặc nơi nhận khác mà không yêu cầu bản thân chương trình biết tên tệp.

Ví dụ:

```bash
printf 'Thông tin thông thường\n'
printf 'Thông báo lỗi minh họa\n' >&2
```

Lệnh đầu ghi lên **stdout**; cú pháp `>&2` ở lệnh thứ hai khiến `printf` ghi lên **stderr**. Khi cả hai hướng ra terminal, bạn có thể thấy hai dòng ở cùng cửa sổ, nhưng chúng vẫn là **hai luồng khác nhau**.

**Quan trọng:** file descriptor `0/1/2` và ký hiệu `2>&1` dưới đây thuộc quy tắc shell kiểu Unix. PowerShell có hệ thống *output streams* riêng với đối tượng và các số luồng, còn CMD có cơ chế chuyển hướng riêng. Chúng có điểm tương đồng nhưng không hoàn toàn giống nhau ở mức byte/encoding.

## 3. Bảng cú pháp cần nhớ trong Bash/POSIX `sh`

| Cú pháp | Ý nghĩa | Có thể thay đổi tệp đích không? |
| --- | --- | --- |
| `command < input.txt` | Lấy **stdin** từ `input.txt` | Chỉ đọc tệp đầu vào |
| `command 0< input.txt` | Tương đương, ghi rõ fd `0` | Chỉ đọc tệp đầu vào |
| `command > output.txt` | Ghi **stdout** ra tệp, **ghi đè/cắt rỗng** nếu đã tồn tại | **Có** |
| `command 1> output.txt` | Giống `>` nhưng chỉ rõ fd `1` | **Có** |
| `command >> output.txt` | **Ghi nối stdout** vào cuối tệp | **Có** |
| `command 1>> output.txt` | Giống `>>` nhưng ghi rõ fd `1` | **Có** |
| `command 2> errors.log` | Ghi đè **stderr** vào tệp | **Có** |
| `command 2>> errors.log` | Ghi nối **stderr** vào tệp | **Có** |
| `command > all.log 2>&1` | Hướng stdout vào tệp, sau đó cho stderr đi theo stdout | **Có** |
| `command < in.txt > out.txt` | Đọc stdin từ một tệp, ghi stdout sang tệp khác | **Có**, với tệp ra |

Các ký hiệu được shell xử lý **trước khi chạy chương trình đích** trong trường hợp thông thường. Chúng không phải là các đối số thông thường mà chương trình nhận trong `argv`.

Ví dụ:

```bash
# Dùng đối số -- để chỉ đường dẫn tệp cho một tiện ích hỗ trợ --
cat -- 'input file.txt'

# Dùng redirection: tệp được shell mở làm stdin của cat
cat < 'input file.txt'
```

Cả hai có thể in cùng nội dung, nhưng cách chương trình nhận dữ liệu khác: lệnh đầu chuyển **tên tệp qua đối số**, lệnh sau chuyển **luồng đã mở qua stdin**.

**Không thêm dấu cách vào giữa số fd và toán tử.** `2>errors.log` là chuyển hướng stderr; `2 > errors.log` có thể khiến `2` trở thành một đối số thông thường rồi stdout mới bị chuyển hướng. Đặt tên tệp sau toán tử có hoặc không có dấu cách đều được, chẳng hạn `2> errors.log` và `2>errors.log`.

## 4. Đọc dữ liệu từ tệp bằng `<`

Cú pháp:

```bash
command < input.txt
```

Nó yêu cầu shell mở `input.txt` để **đọc**, rồi nối tệp ấy với **stdin** của `command`. Chương trình đọc các byte từ stdin theo quy tắc của nó.

Ví dụ:

```bash
cat < notes.txt
```

`cat` không cần nhận đối số tên tệp; nó đọc từ fd `0`, vốn đang trỏ đến `notes.txt`. Với file chứa:

```text
alpha
beta
```

stdout thường hiển thị:

```text
alpha
beta
```

Bạn có thể thay `cat` bằng một chương trình chuyên đọc từ stdin:

```bash
sort < names.txt
wc -l < names.txt
```

Lệnh `sort` sắp xếp những dòng đầu vào theo quy tắc locale; `wc -l` đếm **ký tự newline**, không nhất thiết trùng số dòng hiển thị nếu dòng cuối không kết thúc bằng newline.

### 4.1. Phân biệt `< file` với đối số `file`

```bash
wc -l < notes.txt
wc -l notes.txt
```

Hai lệnh đều có thể đếm dòng, nhưng đầu ra thông thường khác:

- `wc -l < notes.txt`: `wc` đọc từ stdin, thường in **chỉ số đếm**.
- `wc -l notes.txt`: `wc` biết tên file từ đối số, nên thường in **số đếm kèm tên tệp**.

Không phải chương trình nào cũng đọc stdin khi không có đối số. Một số chương trình chỉ đọc tên tệp do người gọi chỉ định, hoặc có cú pháp riêng để bật việc đọc stdin. Hãy đọc tài liệu của chính chương trình.

### 4.2. Quoting đường dẫn

```bash
input_file='báo cáo tháng 12.txt'
cat < "$input_file"
```

`"$input_file"` bảo toàn dấu cách trong đường dẫn thành **một tên tệp**. Không dùng `cat < $input_file` khi dữ liệu có thể chứa khoảng trắng, ký tự đặc biệt hoặc wildcard.

Trong vị trí đích của redirection, các shell có quy tắc mở rộng riêng; Bash có thể báo lỗi **ambiguous redirect** khi kết quả không chỉ rõ một tệp. Quoting giúp tránh nhiều trường hợp mơ hồ và là cách viết nên dùng.

### 4.3. Khi tệp đầu vào không tồn tại hoặc không đọc được

```bash
cat < missing.txt
```

Nếu không thể mở `missing.txt`, shell thường báo lỗi và không thực thi `cat` theo cách dự kiến. Nguyên nhân có thể là không có tệp, thiếu quyền, sai đường dẫn tương đối hoặc mục cha không truy cập được.

Kiểm tra có chủ đích:

```bash
input_file='notes.txt'

if [[ -r "$input_file" && -f "$input_file" ]]; then
  cat < "$input_file"
else
  printf 'Không đọc được tệp thường: %s\n' "$input_file" >&2
fi
```

`-r`/`-f` là phép kiểm tra sơ bộ; giữa lúc kiểm tra và lúc mở tệp, trạng thái filesystem vẫn có thể thay đổi. Vì thế, **vẫn phải xử lý lỗi của phép đọc thực tế** nếu script cần độ tin cậy cao. Trên những hệ thống tệp đặc biệt, đường dẫn có thể không phải tệp thường nhưng vẫn đọc qua stdin được, chẳng hạn FIFO; việc yêu cầu `-f` là **chính sách của ví dụ**, không phải quy tắc bắt buộc của redirection.

## 5. Đọc từng dòng bằng vòng `while ... read`

Một tình huống phổ biến là đọc tệp cấu hình dạng văn bản, mỗi lần xử lý một dòng mà không làm mất dấu cách:

```bash
input_file='lines.txt'

while IFS= read -r line || [[ -n $line ]]; do
  printf 'Nội dung dòng: <%s>\n' "$line"
done < "$input_file"
```

Giải thích:

1. `done < "$input_file"` chuyển hướng stdin cho **toàn bộ vòng lặp**, không phải chỉ một lệnh `read`.
2. `IFS=` ngăn việc `read` tự bỏ khoảng trắng đầu/cuối theo cơ chế tách trường mặc định.
3. `-r` bảo toàn dấu backslash thay vì coi nó là escape.
4. `|| [[ -n $line ]]` cho phép xử lý **dòng cuối không có ký tự newline** nếu dòng đó chứa dữ liệu.
5. `"$line"` bảo toàn nội dung dòng khi in ra.

Đoạn trên dùng cú pháp **Bash** (`[[ ... ]]`). Trên POSIX `sh`, dùng biểu thức kiểm tra tương đương:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '<%s>\n' "$line"
done < "lines.txt"
```

Với đầu vào không đáng tin, đừng biến từng dòng thành lệnh shell bằng `eval`, cũng đừng dùng mở rộng không quote để truyền nguyên dòng cho chương trình khác.

### 5.1. Vì sao dùng `<` thay vì pipe trong trường hợp này?

So sánh hai dạng Bash:

```bash
while IFS= read -r line; do
  printf '%s\n' "$line"
done < lines.txt
```

và:

```bash
cat lines.txt | while IFS= read -r line; do
  printf '%s\n' "$line"
done
```

Trong nhiều shell và chế độ Bash, vòng lặp ở vế phải **pipeline** có thể chạy trong **subshell**, làm cho biến được cập nhật trong vòng lặp không tồn tại sau đó trong shell cha. Với chuyển hướng `< file`, vòng `while` thường chạy trong ngữ cảnh hiện tại của script, nên thuận tiện nếu cần giữ bộ đếm sau vòng lặp.

Hành vi pipeline/subshell có khác biệt theo shell và tùy chọn như `lastpipe` của Bash; đây là lý do chọn cú pháp theo mục tiêu, không chỉ theo thói quen.

## 6. Ghi stdout ra tệp bằng `>`: tạo mới hoặc ghi đè

Cú pháp:

```bash
command > output.txt
```

Nếu `output.txt` chưa tồn tại và quyền cho phép, shell thường **tạo tệp mới**. Nếu tệp đã tồn tại và việc mở tệp thành công, shell thường **cắt nội dung tệp về độ dài 0** rồi cho `command` ghi dữ liệu stdout mới.

Ví dụ:

```bash
printf 'Phiên bản mới\n' > report.txt
```

Sau đó, nếu chạy:

```bash
printf 'Đã thay thế\n' > report.txt
```

nội dung cũ `Phiên bản mới` không còn: tệp thường chỉ chứa `Đã thay thế` và newline. Dấu `>` là thao tác **thay thế nội dung hiện có**, không chỉ đơn giản “chọn một nơi hiển thị”.

### 6.1. Ghi đè có thể xảy ra trước khi lệnh thực sự chạy

Ví dụ mang tính minh họa, **không chạy với tệp cần giữ**:

```bash
command-does-not-exist > output.txt
```

Trên shell Unix, bước mở `output.txt` bằng `>` có thể đã **tạo/cắt rỗng tệp**, dù sau đó shell phát hiện chương trình không tồn tại hoặc chương trình không tạo ra dữ liệu.

Tương tự:

```bash
printf '' > output.txt
```

Lệnh có thể khiến `output.txt` trở thành tệp rỗng, mặc dù không ghi ký tự nào lên stdout. Đừng dùng “lệnh không in gì” làm lý do tin rằng `>` không thay đổi tệp.

### 6.2. Ghi đúng chuỗi, giữ nguyên dấu cách

```bash
message='Báo cáo cuối ngày'
printf '%s\n' "$message" > report.txt
```

Nên dùng `printf` với **format cố định** thay vì `printf "$message"`: nếu dữ liệu chứa `%s`, `\` hoặc các ký tự đặc biệt, nó không nên được diễn giải như format string. `echo` có sự khác biệt về cách xử lý `-n` và backslash giữa các shell, nên `printf` thường dễ đoán hơn khi ghi dữ liệu tự động.

### 6.3. Ghi đè khác với cập nhật một phần nội dung

`>` **không** tìm dòng cũ rồi sửa riêng dòng đó. Nó mở luồng tệp theo chế độ có thể cắt rỗng nội dung cũ; chương trình ghi gì thì tệp mới chứa dữ liệu đó.

Nếu cần chỉnh cấu hình theo cấu trúc, sửa một dòng JSON hoặc thay một phần tệp, hãy dùng công cụ xử lý định dạng phù hợp, ghi sang tệp mới rồi kiểm tra, thay vì giả định `>` có khả năng sửa một phần.

## 7. Ghi nối bằng `>>`: thêm dữ liệu vào cuối tệp

Cú pháp:

```bash
command >> output.txt
```

Nếu tệp chưa tồn tại, shell thường tạo tệp. Nếu tệp đã tồn tại, dữ liệu stdout mới được **ghi nối vào cuối**, không chủ động cắt rỗng nội dung cũ.

```bash
printf 'Bắt đầu\n' > activity.log
printf 'Bước 1: OK\n' >> activity.log
printf 'Bước 2: OK\n' >> activity.log
```

Nội dung dự kiến:

```text
Bắt đầu
Bước 1: OK
Bước 2: OK
```

`>>` rất hữu ích cho log đơn giản, ghi thêm kết quả từng lượt xử lý hoặc lưu lịch sử thử nghiệm. Tuy nhiên, nó có những giới hạn.

### 7.1. Ghi nối không tự thêm newline

```bash
printf 'A' > letters.txt
printf 'B' >> letters.txt
```

Kết quả là `AB`, **không phải**:

```text
A
B
```

Nếu mỗi bản ghi phải ở một dòng riêng, hãy **chủ động ghi `\n`**:

```bash
printf 'A\n' > letters.txt
printf 'B\n' >> letters.txt
```

Khi tệp cũ **không kết thúc bằng newline**, ngay cả việc nối bản ghi mới có `\n` vẫn có thể dính vào cuối bản ghi trước. Việc duy trì định dạng file là trách nhiệm của ứng dụng/script, không phải của toán tử `>>`.

### 7.2. Ghi nối đồng thời không phải hệ thống log hoàn chỉnh

Nếu **nhiều tiến trình** cùng `>>` vào một tệp, hệ điều hành và filesystem có thể cung cấp một số bảo đảm về vị trí append của từng lần ghi, nhưng **không bảo đảm mỗi bản ghi logic dài hoặc mỗi chuỗi nhiều lần ghi luôn liền mạch**, không lẫn dữ liệu của tiến trình khác.

Trên filesystem mạng, hành vi còn phụ thuộc cơ chế máy chủ, mount và ứng dụng. Với log quan trọng, nhiều tiến trình hoặc dữ liệu có cấu trúc, nên dùng logging service, cơ chế đồng bộ/khóa hoặc format có chính sách ghi nhận rõ ràng thay vì chỉ dựa vào `>>`.

### 7.3. `>` và `>>` không thay thế `mkdir`

Nếu đường dẫn cha không tồn tại:

```bash
printf 'Thông tin\n' > logs/today.log
```

shell có thể báo lỗi vì không mở được tệp. Redirection có thể tạo **tệp cuối cùng** khi quyền cho phép, nhưng **không tự tạo các thư mục cha**.

Nếu thực sự muốn tạo thư mục, làm rõ thao tác này:

```bash
mkdir -p -- logs
printf 'Thông tin\n' >> logs/today.log
```

Hai lệnh trên có tác dụng lên filesystem; chỉ chạy trong một thư mục bạn có quyền thao tác và đã xác định đúng.

## 8. Chuyển hướng stderr: `2>` và `2>>`

Mặc định `>` và `>>` thường tác động tới **stdout**, không phải stderr. Ví dụ:

```bash
{
  printf 'Kết quả bình thường\n'
  printf 'Thông báo lỗi mô phỏng\n' >&2
} > result.txt
```

`result.txt` nhận dòng bình thường. Dòng lỗi vẫn có thể xuất hiện ở terminal vì fd `2` **chưa** được chuyển hướng.

Để tách thành hai tệp:

```bash
{
  printf 'Kết quả bình thường\n'
  printf 'Thông báo lỗi mô phỏng\n' >&2
} > result.txt 2> errors.log
```

Nếu muốn **ghi nối** lỗi:

```bash
{
  printf 'Một thông báo lỗi khác\n' >&2
} 2>> errors.log
```

Khi đọc cú pháp, nhớ:

- `1>` hoặc `>`: ghi **stdout**.
- `2>`: ghi **stderr**, có thể cắt rỗng tệp lỗi cũ.
- `2>>`: **ghi nối stderr**.
- `2>&1`: cho stderr trỏ tới **đích hiện tại** của stdout; nó **không** có nghĩa là ghi vào tệp có tên `1`.

### 8.1. Gộp stdout và stderr vào cùng tệp

```bash
{
  printf 'Kết quả\n'
  printf 'Cảnh báo\n' >&2
} > combined.log 2>&1
```

Shell thực hiện từ trái sang phải:

1. `> combined.log`: chuyển stdout sang `combined.log`.
2. `2>&1`: cho stderr đi theo **đích stdout vừa được đặt**.

Cả hai luồng đều vào cùng tệp. Nếu đảo thứ tự:

```bash
{
  printf 'Kết quả\n'
  printf 'Cảnh báo\n' >&2
} 2>&1 > result.txt
```

thì stderr được nối với đích stdout **trước lúc** stdout chuyển vào `result.txt`; stderr có thể vẫn hiển thị trên terminal, còn stdout mới ghi vào tệp.

**Quy tắc quan trọng:** chuyển hướng **được xử lý theo thứ tự viết**. Không coi `> file 2>&1` và `2>&1 > file` là tương đương.

### 8.2. Tránh mở cùng tệp độc lập cho stdout và stderr

Không nên viết:

```bash
# KHÔNG KHUYẾN NGHỊ
some_command > combined.log 2> combined.log
```

Hai phép mở tệp độc lập có thể khiến vị trí ghi và nội dung bị xung đột hoặc ghi đè không như ý. Nếu cần gộp hai luồng theo một đích, dùng `> combined.log 2>&1` khi shell hỗ trợ và chấp nhận rằng thứ tự giữa các lần ghi từ hai luồng vẫn phụ thuộc buffering/lịch thực thi.

## 9. Chuyển hướng `<`, `>`, `>>` khác pipeline và `tee`

| Cơ chế | Ví dụ | Dùng để |
| --- | --- | --- |
| **Input redirection** | `sort < input.txt` | Lấy dữ liệu từ một tệp làm stdin |
| **Output overwrite** | `sort < input.txt > sorted.txt` | Ghi kết quả ra tệp, thay nội dung cũ |
| **Output append** | `sort < input.txt >> history.txt` | Nối kết quả vào cuối tệp |
| **Pipeline** | `cat input.txt | sort` | Nối stdout của lệnh trước sang stdin của lệnh sau |
| **`tee`** | `sort < input.txt | tee sorted.txt` | Vừa in kết quả ra stdout vừa ghi ra tệp |
| **`tee -a`** | `sort < input.txt | tee -a history.txt` | Vừa in vừa **ghi nối** tệp |

`tee` mặc định thường **ghi đè** tệp đích, còn `tee -a` ghi nối. Đây là **chương trình riêng** đọc stdin và ghi sang nhiều nơi, không phải một toán tử redirection của shell.

Ví dụ:

```bash
printf 'b\na\n' | sort | tee sorted.txt
```

Kết quả được in ở terminal **và** ghi ra `sorted.txt`. Trái lại:

```bash
printf 'b\na\n' | sort > sorted.txt
```

chỉ ghi stdout cuối cùng vào tệp; không còn bản sao kết quả bình thường ở terminal.

### 9.1. Mã thoát khi có pipeline

Trong Bash, mã thoát của một pipeline thông thường là trạng thái của **lệnh cuối cùng**. Nếu lệnh xử lý dữ liệu thất bại nhưng `tee` vẫn thành công, kiểm tra duy nhất `$?` sau pipeline có thể không phát hiện lỗi ở lệnh trước.

```bash
# Chạy trong subshell để không đổi tùy chọn của terminal cha
(
  set -o pipefail
  printf 'b\na\n' | sort | tee /dev/null
)
```

`pipefail` là tính năng của Bash và một số shell khác, **không phải** tùy chọn bắt buộc của POSIX `sh`. Nó giúp pipeline có trạng thái lỗi nếu một thành phần thất bại. Trong script cần portable, hãy thiết kế quy trình bắt lỗi theo các khả năng có thật của shell.

Đừng dùng pipeline có `tee` vào tệp quan trọng để “thử lệnh” khi chưa xác định rõ nó ghi đè hay ghi nối.

## 10. Thực hành tích hợp trong thư mục tạm

Ví dụ dưới đây minh họa **đọc từ tệp, ghi đè và ghi nối** trong một luồng công việc, nhưng chỉ tạo dữ liệu bên trong một thư mục tạm mới. Đọc toàn bộ ví dụ trước khi chạy:

```bash
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  input="$demo_dir/input.txt"
  output="$demo_dir/output.txt"

  # Tạo dữ liệu đầu vào.
  printf 'alpha\nbeta\n' > "$input"

  # 1. Đọc từ tệp qua stdin.
  printf 'Đầu vào:\n'
  cat < "$input"

  # 2. Ghi đè dữ liệu đầu ra bằng chữ in hoa.
  tr '[:lower:]' '[:upper:]' < "$input" > "$output"

  # 3. Ghi nối thêm một dòng.
  printf 'GAMMA\n' >> "$output"

  # 4. Xem kết quả.
  printf 'Đầu ra sau ghi nối:\n'
  cat < "$output"
)
```

Kết quả minh họa trên một môi trường có `mktemp`, `tr` và `cat`:

```text
Đầu vào:
alpha
beta
Đầu ra sau ghi nối:
ALPHA
BETA
GAMMA
```

Giải thích:

1. `mktemp -d` tạo **thư mục mới riêng**; hai tệp đầu vào/đầu ra chỉ nằm ở đó.
2. `printf ... > "$input"` ghi dữ liệu ban đầu.
3. `cat < "$input"` đọc từ stdin đã nối với tệp.
4. `tr ... < "$input" > "$output"` đọc một tệp và ghi kết quả sang **tệp khác**, không ghi đè tệp đang đọc.
5. `printf ... >> "$output"` **giữ các dòng trước** rồi nối thêm `GAMMA`.
6. `trap ... EXIT` dọn thư mục thử nghiệm do script vừa tạo; dấu `(...)` cô lập trap và biến khỏi shell cha.

Không thay `demo_dir` thành thư mục dữ liệu thật chỉ để thử. Nếu cần kiểm chứng trên hệ thống không có các tiện ích tương ứng, hãy sử dụng một **thư mục thử nghiệm riêng** theo cách phù hợp với nền tảng, không chạy xóa đệ quy với biến đường dẫn chưa được kiểm soát.

## 11. Những lỗi nguy hiểm: cùng tệp ở hai đầu, và thứ tự mở tệp

### 11.1. Không đọc và ghi đè cùng một tệp qua redirection

```bash
# NGUY HIỂM: có thể làm mất nội dung tệp
cat < report.txt > report.txt
```

Shell có thể mở tệp đầu vào để đọc, rồi mở **chính tệp đó** để ghi đè; bước mở đầu ra cắt rỗng nội dung trước khi `cat` kịp đọc. Việc đặt `<` trước `>` không bảo vệ dữ liệu: file descriptor đọc vẫn trỏ đến cùng tệp đã bị cắt rỗng.

Lỗi tương tự:

```bash
# NGUY HIỂM nếu input và output cùng một file
sort < records.txt > records.txt
```

**Cách an toàn hơn:** ghi ra **tệp mới khác tên**, xác minh kết quả, rồi mới quyết định có thay thế tệp cũ theo một quy trình được kiểm soát hay không. Với tài liệu quan trọng, cần tính đến backup, quyền file, encoding, cùng filesystem và tính nguyên tử của thao tác thay thế; không có một công thức rename duy nhất bảo đảm an toàn trên mọi nền tảng.

### 11.2. Thứ tự redirection có thể quyết định tệp nào bị tác động

Hai mẫu sau không có bảo đảm tác dụng phụ giống nhau nếu không mở được input:

```bash
# Minh họa, KHÔNG CHẠY với tệp cần bảo toàn
cat < missing.txt > output.txt

# Đảo thứ tự phép mở:
cat > output.txt < missing.txt
```

Shell xử lý redirection **từ trái sang phải**. Nếu input không mở được, trường hợp đầu thường dừng trước khi mở output. Ở trường hợp thứ hai, `output.txt` có thể đã bị **tạo/cắt rỗng** trước khi shell phát hiện `missing.txt` không tồn tại.

Vì vậy, nếu đầu ra quan trọng, **đừng phụ thuộc vào thứ tự redirection như một cơ chế bảo vệ chính**. Hãy kiểm tra đường dẫn đầu vào và ghi vào tệp mới có chủ đích.

### 11.3. Đường dẫn tương đối phụ thuộc working directory

```bash
printf 'data\n' > output.txt
```

Tệp `output.txt` sẽ nằm theo **thư mục làm việc hiện tại** của lệnh, không nhất thiết nằm cạnh script. Khi chạy từ CI hoặc service, working directory có thể khác terminal cá nhân.

Để tránh viết nhầm nơi, xác định rõ đường dẫn và kiểm tra:

```bash
pwd
output_file='/duong-dan-da-xac-minh/output.txt'
printf 'data\n' > "$output_file"
```

Đường dẫn trên là **minh họa**; không chạy nếu chưa thay bằng đường dẫn thật được phép ghi.

## 12. Giảm rủi ro ghi đè: `noclobber` và ghi vào tệp mới

Bash hỗ trợ chế độ `noclobber` (cũng có trong nhiều shell POSIX):

```bash
# Chỉ bật trong subshell và dùng thư mục tạm riêng
(
  demo_dir="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$demo_dir"' EXIT

  printf 'Dữ liệu ban đầu\n' > "$demo_dir/result.txt"
  set -C

  # Với tệp đã tồn tại, dấu > thường bị từ chối để tránh cắt rỗng.
  if printf 'Dữ liệu thay thế\n' > "$demo_dir/result.txt"; then
    printf 'Cảnh báo: phép ghi đè đã thành công\n'
  else
    printf 'Đã chặn ghi đè tệp hiện có\n'
  fi
)
```

`set -C` / `set -o noclobber` yêu cầu shell tránh ghi đè tệp **đã tồn tại** bằng kiểu redirection `>` trong các trường hợp được chế độ này bảo vệ. Một số shell hỗ trợ `>|` để **cố ý ghi đè dù có noclobber**:

```bash
# Ví dụ cú pháp, KHÔNG dùng với tệp quan trọng:
printf 'Nội dung thay thế\n' >| result.txt
```

**Giới hạn:**

- `noclobber` **không** thay thế việc chọn đúng đường dẫn hoặc quy trình backup.
- Nó không biến `>>` thành một thao tác “không được ghi nối”. Nếu bạn append vào một tệp không mong muốn, vẫn là thay đổi dữ liệu.
- Hành vi cụ thể đối với loại tệp không phải tệp thường, liên kết tượng trưng và tình huống nhiều tiến trình có thể phụ thuộc shell/filesystem.
- `set -C` thay đổi hành vi của shell hiện tại; dùng subshell để **không thay đổi** terminal lâu dài trong bài thử nghiệm.

Khi muốn “chỉ tạo nếu chưa có”, `noclobber` có thể là một lớp phòng ngừa, nhưng quy trình đáng tin hơn vẫn cần xác định đích, kiểm tra lỗi và quản lý dữ liệu đầu ra.

### 12.1. Kiểm tra trạng thái ghi thành công

Trong một script Bash:

```bash
output_file='result.txt'

if printf 'Bản ghi\n' >> "$output_file"; then
  printf 'Đã ghi nối thành công\n'
else
  status=$?
  printf 'Ghi nối thất bại (mã %s)\n' "$status" >&2
fi
```

`if ...; then ... else ... fi` cho phép bắt thất bại của lệnh hoặc bước mở tệp. Trong nhánh `else`, `$?` cần được lấy **trước khi** gọi lệnh khác. Đừng viết `if ! command; then status=$?` rồi coi đó là mã lỗi gốc, vì toán tử `!` đã đảo trạng thái.

Nếu log chứa thông tin nhạy cảm, không tự động in toàn bộ nội dung tệp hoặc thông báo lỗi có bí mật vào terminal/log công khai.

## 13. PowerShell: đọc tệp và ghi nội dung

PowerShell xử lý dữ liệu trong pipeline dưới dạng **đối tượng**, không chỉ byte. Khi thao tác văn bản, các cmdlet sau thường dễ hiểu hơn việc sao chép nguyên `<`/`>` từ Bash:

| Nhu cầu | Bash | PowerShell |
| --- | --- | --- |
| Đọc văn bản từ tệp | `cat < input.txt` | `Get-Content -LiteralPath './input.txt'` |
| Đọc toàn bộ văn bản thành một chuỗi | Tùy chương trình đọc stdin | `Get-Content -LiteralPath './input.txt' -Raw` |
| Ghi mới/ghi đè văn bản | `printf ... > output.txt` | `Set-Content -LiteralPath './output.txt' -Value '...'` |
| Ghi nối văn bản | `printf ... >> output.txt` | `Add-Content -LiteralPath './output.txt' -Value '...'` |
| Chuyển stdout PowerShell ra tệp | `command > output.txt` | `command > './output.txt'` (thông qua cơ chế ghi file của PowerShell) |
| Ghi nối output stream | `command >> output.txt` | `command >> './output.txt'` |

Ví dụ PowerShell:

```powershell
# Các đường dẫn chỉ là ví dụ; nên chạy trong thư mục thử nghiệm riêng.
$inputFile = './input.txt'
$outputFile = './output.txt'

# Đọc văn bản; -Raw trả nội dung thành một chuỗi.
$text = Get-Content -LiteralPath $inputFile -Raw

# Ghi đè output, rồi ghi nối thêm một dòng.
Set-Content -LiteralPath $outputFile -Value $text -Encoding UTF8
Add-Content -LiteralPath $outputFile -Value 'Bản ghi bổ sung' -Encoding UTF8

# Đọc lại.
Get-Content -LiteralPath $outputFile
```

**Lưu ý:** đây là xử lý **văn bản**, không phải một bản sao byte nguyên vẹn của tệp đầu vào. `Set-Content`/`Add-Content` có thể điều chỉnh newline/encoding tùy tham số và phiên bản. Nếu nhiệm vụ là **sao chép nguyên file kể cả nhị phân**, hãy dùng công cụ copy chuyên dụng như `Copy-Item`, không đọc text rồi ghi lại.

### 13.1. PowerShell không dùng `< file` như Bash

Trong PowerShell, toán tử input redirection `<` theo cú pháp Bash **không được hỗ trợ như trong Bash**. Để cấp nội dung tệp vào một lệnh PowerShell, thường dùng `Get-Content` và pipeline:

```powershell
Get-Content -LiteralPath './input.txt' | ForEach-Object {
    "Dòng: $_"
}
```

Hoặc một cmdlet có tham số `-Path`/`-LiteralPath` nhận đường dẫn trực tiếp. Nếu cần đưa **byte nguyên gốc** làm stdin của một chương trình native, phải kiểm tra cách PowerShell xử lý pipeline/encoding ở phiên bản đang dùng; trong nhiều trường hợp cần dùng API stream/.NET hoặc một launcher thích hợp thay vì giả định `Get-Content | native.exe` giống hệt `native.exe < file` trong Bash.

### 13.2. Dấu `>` và `>>` trong PowerShell không nhất thiết ghi cùng byte với Bash

PowerShell có các stream riêng (success, error, warning, verbose...) và có quy tắc **format/encoding** khi đưa output vào tệp:

```powershell
'Dòng đầu' > './output.txt'
'Dòng tiếp' >> './output.txt'
```

Các phép trên có thể ghi đè và ghi nối giống ý tưởng chung, nhưng **encoding mặc định khác nhau giữa phiên bản**:

- **Windows PowerShell 5.1**: `>` thường dùng cơ chế `Out-File` với mặc định UTF-16LE.
- **PowerShell 7+**: nhiều thao tác văn bản dùng UTF-8 không BOM theo mặc định; hành vi cụ thể còn phụ thuộc cmdlet và phiên bản.
- **PowerShell 7.4+**: redirection stdout của chương trình native được thay đổi để bảo toàn luồng byte tốt hơn trong những tình huống hỗ trợ.
- `Set-Content -Encoding UTF8` cũng không bảo đảm byte kết quả giống nhau giữa Windows PowerShell 5.1 (thường có BOM) và PowerShell 7 (thường không có BOM).

Với file cần trao đổi giữa Linux/Windows, hãy **chọn encoding có chủ đích và kiểm tra byte/newline**, đặc biệt khi chương trình phía sau yêu cầu UTF-8 không BOM, CRLF hay LF.

### 13.3. Phân biệt stdout và error stream của PowerShell

```powershell
# Success stream (1) ra một tệp, error stream (2) ra tệp khác.
Get-Item -LiteralPath './not-found.txt' 1> './result.txt' 2> './errors.txt'
```

Các file output của PowerShell có thể chứa văn bản **được format từ đối tượng**, không phải các byte chương trình Unix ghi thẳng lên fd. `2>&1` trong PowerShell gộp error stream sang success stream của PowerShell, nhưng các bản ghi lỗi vẫn có thể là đối tượng/định dạng lỗi tùy ngữ cảnh.

Nếu chỉ muốn **bỏ qua success output** của một lệnh PowerShell mà vẫn để lỗi hiện ra:

```powershell
Get-ChildItem -LiteralPath '.' | Out-Null
```

Đừng tự động bỏ qua stderr/error stream trong script triển khai: mất thông tin chẩn đoán sẽ khiến việc kiểm tra mã thoát và lỗi khó hơn.

## 14. CMD trên Windows: `<`, `>` và `>>`

Trong CMD, các toán tử chuyển hướng nhìn khá giống shell Unix:

```bat
REM sort co the doc stdin duoc chuyen huong tu file.
sort < "input.txt"

REM type nhan ten tep lam doi so, khong doc stdin neu thieu ten tep.
REM Ghi đè một file bằng stdout.
type "input.txt" > "output.txt"

REM Ghi nối nội dung file vào file đích.
type "input.txt" >> "history.txt"
```

`type` là lệnh nội bộ của CMD để hiện nội dung tệp **được chỉ định bằng tên**; `type < "input.txt"` khi thiếu tên tệp là **không hợp lệ** trong CMD thông thường. Trái lại, `sort < "input.txt"` minh họa một lệnh Windows có thể đọc dữ liệu được chuyển từ tệp vào stdin. Không phải lệnh nào cũng đọc stdin khi bạn dùng `<`; khả năng đó phụ thuộc chương trình.

Ví dụ ghi hai dòng văn bản:

```bat
@echo off
echo Dau tien> "log.txt"
echo Tiep theo>> "log.txt"
```

`>` ghi đè, `>>` nối; dấu cách ở các ví dụ có thể ảnh hưởng dữ liệu nếu bạn vô tình thêm khoảng trắng vào nội dung `echo`. CMD còn có cơ chế mở rộng `%VAR%`, delayed expansion `!VAR!` và escape dấu `^`, nên **không dùng `echo` như một cách ghi dữ liệu tùy ý hoàn toàn an toàn** khi dữ liệu có ký tự đặc biệt như `&`, `|`, `<`, `>` hoặc `!`.

### 14.1. CMD stderr và nơi bỏ qua dữ liệu

```bat
REM stdout sang result.txt, stderr sang errors.txt
some_command > "result.txt" 2> "errors.txt"

REM Ghi nối stderr
some_command 2>> "errors.txt"

REM Gộp stderr theo đích hiện tại của stdout
some_command > "all.log" 2>&1
```

`some_command` là tên minh họa: hãy thay bằng lệnh thực có tài liệu phù hợp. Các tệp được ghi đè hoặc nối đúng theo operator; **không chạy trên đường dẫn quan trọng** nếu chưa kiểm tra.

Nơi bỏ đầu ra cũng khác nền tảng:

| Nền tảng | Đích bỏ stdout thường dùng |
| --- | --- |
| Bash/Linux/macOS | `> /dev/null` |
| CMD trên Windows | `> NUL` |
| PowerShell | `| Out-Null` để loại success output của pipeline |

Chỉ bỏ đầu ra khi có lý do rõ ràng. Nếu lỗi biến mất khỏi log, bạn có thể bỏ lỡ tín hiệu một tác vụ thất bại.

## 15. Quy trình chẩn đoán khi đọc/ghi tệp không như mong muốn

Khi output trống, tệp bị ghi đè hoặc log không có thông báo lỗi, hãy kiểm tra theo thứ tự:

1. **Xác định shell đang chạy.** Bash, POSIX `sh`, PowerShell và CMD không dùng cùng cách xử lý tất cả stream.
2. **Xác định đường dẫn đầy đủ và working directory.** Tránh vô tình ghi vào `output.txt` ở một thư mục khác.
3. **Phân biệt luồng nào cần lưu.** Lệnh có in dữ liệu lên stdout, stderr, hay một luồng riêng của PowerShell?
4. **Xem toán tử và thứ tự.** `<` đọc stdin, `>` ghi đè stdout, `>>` nối stdout; `2>` và `2>>` dành cho stderr trên Unix/CMD.
5. **Kiểm tra đầu vào và quyền mở tệp.** Tệp có tồn tại không, thư mục cha có tồn tại không, tiến trình có quyền đọc/ghi không?
6. **Kiểm tra có đang đọc và ghi cùng một file không.** Tránh `sort < data > data` hoặc dạng tương tự.
7. **Kiểm tra newline và encoding.** `printf` không tự thêm newline nếu format không yêu cầu; PowerShell có chính sách encoding tùy phiên bản.
8. **Kiểm tra mã thoát và stderr**, đặc biệt với pipeline kết thúc bằng `tee`.
9. **Kiểm tra ghi đồng thời** nếu nhiều tác vụ cùng append vào một log.
10. **Thử trên tệp riêng không quan trọng**, quan sát kết quả, rồi mới áp dụng trên dữ liệu thật.

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Tệp kết quả mất nội dung cũ | Dùng `>` thay vì `>>` | Xác định cần ghi mới hay nối; tránh ghi đè nhầm |
| File bị rỗng dù lệnh không chạy | Shell mở/cắt rỗng tệp trước khi thực thi lệnh | Ghi sang file mới, xử lý lỗi redirection |
| Lệnh báo lỗi ở terminal nhưng log trống | Chỉ redirect stdout, lỗi nằm trên stderr | Dùng `2>`/`2>>` hoặc gộp có chủ đích |
| File output thiếu những dòng cuối | Chương trình lỗi, buffering, thiếu newline hoặc ghi chưa hoàn tất | Kiểm tra mã thoát, stderr và cách chương trình flush |
| `cat < missing.txt` thất bại | Không mở được tệp đầu vào | Kiểm tra tên, quyền, thư mục làm việc |
| `printf ... > logs/app.log` thất bại | Thư mục `logs` chưa tồn tại hoặc không cho ghi | Tạo/kiểm tra thư mục cha nếu được phép |
| Kết quả không đúng khi ghi sang chính input | Đích `>` cắt rỗng file đang đọc | Dùng tệp đích khác và quy trình thay thế có kiểm soát |
| `2>&1 > file` không gộp hai luồng vào file | Thứ tự chuyển hướng ngược | Dùng `> file 2>&1` nếu muốn gộp |
| `>>` tạo các dòng dính nhau | Bản ghi cũ hoặc mới thiếu newline | Ghi newline rõ ràng theo format |
| PowerShell output bị sai encoding | Mặc định khác Windows PowerShell 5.1 và PowerShell 7 | Chỉ định encoding, kiểm tra byte/newline |
| Nhiều tiến trình ghi log bị xen lẫn | Không có cơ chế đồng bộ bản ghi | Dùng logger/queue/khóa phù hợp |
| Pipeline trông thành công nhưng lệnh đầu lỗi | Exit status cuối pipeline hoặc mất stderr | Dùng kiểm tra trạng thái phù hợp, `pipefail` khi có |

## 16. Bài tập thực hành có lời giải

### Bài 1 — Phân biệt ba toán tử

Cho ba câu lệnh:

```bash
cat < data.txt
printf 'A\n' > data.txt
printf 'B\n' >> data.txt
```

**Câu hỏi:** Lệnh nào chỉ đọc, lệnh nào có thể mất nội dung cũ, và lệnh nào nối thêm dữ liệu?

**Đáp án:** `cat < data.txt` chỉ đọc stdin từ tệp; `printf ... > data.txt` tạo/cắt rỗng file trước khi ghi; `printf ... >> data.txt` nối dữ liệu mới vào cuối file.

### Bài 2 — Dự đoán nội dung sau các lần ghi

Giả sử bắt đầu trong **thư mục thử nghiệm mới**, tệp `result.txt` chưa tồn tại:

```bash
printf 'A\n' > result.txt
printf 'B\n' >> result.txt
printf 'C\n' > result.txt
```

**Câu hỏi:** Nội dung cuối là gì?

**Đáp án:** Chỉ còn `C` và một newline. Lần cuối dùng `>`, nên hai dòng `A` và `B` bị thay bằng nội dung mới.

### Bài 3 — Vì sao lỗi vẫn xuất hiện ở terminal?

```bash
{
  printf 'ok\n'
  printf 'fail\n' >&2
} > result.txt
```

**Câu hỏi:** `result.txt` chứa gì? Dòng nào vẫn có thể hiện trên terminal?

**Đáp án:** `result.txt` nhận `ok`; dòng `fail` được gửi sang stderr nên vẫn có thể hiển thị ở terminal. Để lưu riêng stderr, thêm `2> errors.txt`.

### Bài 4 — Thứ tự redirect có tương đương không?

```bash
some_command > combined.log 2>&1
some_command 2>&1 > combined.log
```

**Câu hỏi:** Hai dòng có luôn cho ra tệp giống nhau không?

**Đáp án:** Không. Lệnh đầu chuyển stdout vào tệp rồi cho stderr đi theo stdout, nên cả hai vào `combined.log`. Lệnh thứ hai nối stderr vào đích stdout cũ trước, sau đó mới chuyển stdout sang tệp, nên stderr có thể còn xuất ra terminal.

### Bài 5 — Có nên ghi lên chính tệp đang đọc?

```bash
sort < names.txt > names.txt
```

**Câu hỏi:** Vì sao nguy hiểm và cần làm gì?

**Đáp án:** Shell có thể cắt rỗng `names.txt` khi mở đầu ra trước khi `sort` đọc xong. Ghi sang một tệp **khác**, kiểm tra rồi mới thay thế tệp gốc bằng quy trình có sao lưu và xác minh nếu cần.

### Bài 6 — Ghi nối nhưng không có dòng mới

```bash
printf 'alpha' > text.txt
printf 'beta\n' >> text.txt
```

**Câu hỏi:** Vì sao không có hai dòng riêng?

**Đáp án:** `>>` không tự chèn newline; lệnh đầu ghi `alpha` không xuống dòng, nên lệnh sau tạo nội dung `alphabeta\n`. Muốn mỗi bản ghi nằm trên một dòng, phải chủ động thêm newline theo format.

### Bài 7 — Đọc một tệp trong PowerShell

**Yêu cầu:** Đọc văn bản từ `input.txt`, ghi đè `output.txt`, rồi nối thêm một bản ghi. Không dùng toán tử `<` của Bash.

**Đáp án gợi ý:**

```powershell
$text = Get-Content -LiteralPath './input.txt' -Raw
Set-Content -LiteralPath './output.txt' -Value $text -Encoding UTF8
Add-Content -LiteralPath './output.txt' -Value 'done' -Encoding UTF8
```

Đây là xử lý **text**; format newline/encoding có thể thay đổi. Với tệp nhị phân hoặc yêu cầu bảo toàn byte, dùng thao tác phù hợp khác.

### Bài 8 — Đọc dòng cuối không có newline

**Yêu cầu:** Viết một vòng lặp Bash xử lý cả dòng cuối khi file không kết thúc bằng newline.

**Đáp án:**

```bash
while IFS= read -r line || [[ -n $line ]]; do
  printf 'Đọc được <%s>\n' "$line"
done < input.txt
```

`read` có thể trả trạng thái không thành công khi gặp EOF mà dòng cuối chưa có newline; nhánh kiểm tra độ dài giữ lại dòng cuối có nội dung.

### Bài 9 — `tee` là ghi đè hay ghi nối?

```bash
printf 'A\n' | tee activity.log
printf 'B\n' | tee -a activity.log
```

**Câu hỏi:** Sau hai lệnh, file thường chứa gì? Vì sao cả terminal cũng thấy dữ liệu?

**Đáp án:** Thường chứa `A` rồi `B`, mỗi giá trị một dòng. `tee` vừa chuyển dữ liệu stdin ra stdout vừa ghi file; mặc định nó ghi đè, còn `-a` ghi nối.

### Bài 10 — Chẩn đoán mã thoát

Một script có:

```bash
some_command | tee output.log
printf 'Mã thoát: %s\n' "$?"
```

**Câu hỏi:** Vì sao kết quả `0` có thể không chứng minh `some_command` thành công?

**Đáp án:** Trong Bash khi chưa bật `pipefail`, mã thoát pipeline thường là mã của `tee`, thành phần cuối. Nếu `some_command` lỗi nhưng `tee` thành công, bạn có thể đọc được `0`. Hãy chọn cách kiểm tra mã thoát của từng giai đoạn hoặc bật `pipefail` trong một script Bash được kiểm soát.

## 17. Ghi nhớ

- **`<` đọc stdin từ tệp; `>` ghi đè stdout vào tệp; `>>` ghi nối stdout vào tệp.** Ghi đè có thể làm trống file ngay lúc shell mở tệp, trước khi lệnh in dữ liệu.
- **`stderr` độc lập với stdout:** dùng `2>`/`2>>` trên Bash/CMD khi cần lưu lỗi; `> file 2>&1` gộp hai luồng theo thứ tự trái sang phải.
- **Giữ dữ liệu an toàn:** quote đường dẫn, không ghi đầu ra lên chính tệp đầu vào, dùng thư mục thử nghiệm và cân nhắc `noclobber` cùng quy trình ghi tệp mới.
- **`>>` không tự thêm newline** và không phải công cụ đồng bộ log giữa nhiều tiến trình. Với dữ liệu quan trọng, kiểm tra format, quyền truy cập, mã thoát và lỗi ghi thực tế.
- **`pipe` và `tee` khác redirection:** pipeline nối tiến trình, `tee` vừa ghi file vừa chuyển tiếp stdout; hãy xem tác động lên mã thoát và phần dữ liệu ở stderr.
- **PowerShell dùng pipeline đối tượng và cmdlet đọc/ghi file**, với quy tắc encoding riêng; CMD có các toán tử tương tự Bash nhưng cách xử lý dữ liệu và escape khác nhau. Không sao chép cú pháp mà bỏ qua shell thực tế.
