# Tùy chọn ngắn, tùy chọn dài và dấu kết thúc tùy chọn

Hãy tưởng tượng thư mục làm việc có một tệp tên `-report.txt`. Bạn chạy `tool -report.txt` để xử lý tệp, nhưng chương trình lại báo *unknown option*. Lỗi không nằm ở tên tệp hoặc dấu nháy: một chuỗi bắt đầu bằng `-` thường được **bộ phân tích đối số của chương trình** hiểu là tùy chọn. Nhiều công cụ dòng lệnh giải quyết trường hợp này bằng **`--`**, dấu kết thúc phần tùy chọn: `tool -- -report.txt`.

Trong chương **Tham số và đối số** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích ba quy ước quan trọng: **tùy chọn ngắn** như `-v`, **tùy chọn dài** như `--verbose`, và **dấu kết thúc tùy chọn** `--`. Bạn sẽ thấy cách các quy ước này tương tác với Bash, PowerShell, CMD, đường dẫn, quoting, biến, script và mã thoát. Điểm then chốt: **shell tạo danh sách đối số; chương trình đích quyết định cách hiểu các đối số đó**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **lệnh**, **tùy chọn (option/flag)**, **giá trị của tùy chọn** và **đối số vị trí (positional argument)**.
- Nhận biết `-v`, `-o FILE`, `-oFILE`, `--verbose`, `--output FILE` và `--output=FILE`, cùng giới hạn hỗ trợ của từng chương trình.
- Giải thích tại sao `--` thường báo rằng các đối số **theo sau** phải được xem là đối số vị trí, ngay cả khi chúng bắt đầu bằng `-`.
- Phân biệt dấu `--` với dấu nháy, dấu `-` đơn, `--help` và cú pháp riêng của PowerShell/CMD.
- Dùng `"$@"`, mảng, `getopts` hoặc vòng `case` trong Bash để đọc tham số mà không đánh mất khoảng trắng và chuỗi rỗng.
- Xử lý tên tệp bắt đầu bằng dấu trừ, giá trị âm, tên có khoảng trắng và thông tin nhận từ người dùng một cách có kiểm soát.
- Kiểm tra một chương trình có hỗ trợ tùy chọn và quy ước `--` hay không, thay vì đoán theo hình thức câu lệnh.

## 2. Shell truyền đối số; chương trình tự diễn giải

Xét câu lệnh:

```bash
tool -v --output=result.txt -- input.txt
```

Trong các shell kiểu Unix, sau các bước phân tích cú pháp và mở rộng thích hợp, chương trình thường được gọi với các chuỗi đối số:

```text
argv[0] = "tool"                  (tên/chương trình được gọi)
argv[1] = "-v"
argv[2] = "--output=result.txt"
argv[3] = "--"
argv[4] = "input.txt"
```

`argv` ở đây chỉ là cách mô tả phổ biến của các chương trình native: vị trí `argv[0]` thường biểu thị tên chương trình, còn các vị trí từ `argv[1]` là những đối số người gọi đưa vào. Một hàm shell, cmdlet hay runtime khác có cơ chế binding riêng, nhưng vẫn cần phân biệt **dữ liệu được truyền** và **ý nghĩa mà bên nhận gán cho dữ liệu**.

```text
Người dùng nhập
   │
   ▼
Shell (Bash, PowerShell, CMD...)
 - phân tích quote và ký tự đặc biệt
 - mở rộng biến, mẫu tên tệp... tùy shell
 - xác định chương trình đích và đối số
   │
   ▼
Chương trình / bộ phân tích tham số
 - nhận ra -v hay --verbose?
 - --output có cần giá trị?
 - có chấp nhận dấu -- không?
 - những gì còn lại là tên tệp hay từ khóa?
   │
   ▼
Thực hiện nghiệp vụ, in lỗi, trả mã thoát
```

**Dấu `-` hay `--` không tự tạo một chức năng phổ quát ở cấp hệ điều hành.** Đó là quy ước được rất nhiều công cụ sử dụng, nhưng cách hiểu cuối cùng do chương trình hoặc framework phân tích tham số quyết định.

## 3. Các nhóm đối số thông dụng

| Thành phần | Ví dụ | Vai trò thường gặp |
| --- | --- | --- |
| **Tên lệnh** | `tool` | Chương trình, hàm hoặc lệnh sẽ chạy |
| **Tùy chọn ngắn** | `-v` | Bật hoặc thay đổi một chế độ, thường dùng một ký tự |
| **Tùy chọn dài** | `--verbose` | Tên dễ đọc hơn cho một chế độ |
| **Tùy chọn kèm giá trị** | `-o output.txt` | `-o` yêu cầu giá trị ở đối số kế tiếp |
| **Tùy chọn dạng gắn giá trị** | `--output=output.txt` | Tùy chọn dài và giá trị trong một đối số |
| **Đối số vị trí** | `input.txt` | Dữ liệu theo vị trí, như tên tệp hoặc đường dẫn |
| **Dấu kết thúc tùy chọn** | `--` | Trong nhiều bộ phân tích: phần sau không được đọc như tùy chọn |
| **Dấu trừ đơn** | `-` | Một số tiện ích dùng để chỉ stdin/stdout; **không phải quy tắc chung** |

Ví dụ quen thuộc:

```bash
grep -n -- 'ERROR' app.log
```

Theo cú pháp của `grep`, `-n` yêu cầu thêm số dòng; `--` đánh dấu hết tùy chọn; `ERROR` là mẫu cần tìm và `app.log` là tệp được đọc. Dấu phân cách `--` hữu ích nhất khi mẫu tìm kiếm hoặc tên tệp **bắt đầu bằng dấu `-`**.

Trong các ví dụ của bài, `tool` là tên giả định để nói về quy tắc; không mặc định rằng trên máy bạn có chương trình mang tên đó.

## 4. Tùy chọn ngắn: dấu `-` và một chữ cái

Theo quy ước phổ biến trên Unix, một tùy chọn ngắn có dạng:

```text
-v
-q
-o
-h
```

Nhiều công cụ phân biệt chữ hoa/chữ thường: `-v` **không nhất thiết** giống `-V`. Một chương trình có thể dùng `-v` cho *verbose* còn `-V` cho *version*, trong khi chương trình khác định nghĩa khác hoàn toàn.

### 4.1. Tùy chọn dạng cờ và tùy chọn cần giá trị

Một **cờ (flag)** thường bật/tắt hành vi và không tiêu thụ giá trị riêng:

```bash
# Ví dụ một tiện ích thực có hỗ trợ cờ -n
grep -n 'warning' app.log
```

Trong nhiều công cụ, **tùy chọn cần giá trị** có thể nhận giá trị ở đối số kế tiếp:

```text
tool -o result.txt
```

Hoặc nhận giá trị gắn ngay sau tên tùy chọn ngắn:

```text
tool -oresult.txt
```

**Không có bảo đảm mọi công cụ đều hỗ trợ cả hai dạng.** Nếu `-o` không nhận giá trị, phần `result.txt` có thể được hiểu thành đối số vị trí. Hãy đọc `--help`, manual hoặc tài liệu chính thức của chương trình.

### 4.2. Gộp nhiều tùy chọn ngắn

Một số bộ phân tích cho phép gộp các cờ ngắn không cần giá trị:

```text
tool -a -b -c
tool -abc
```

Nếu công cụ hỗ trợ *short-option clustering*, hai lời gọi có thể tương đương. Nhưng không được mặc định:

- Một chương trình có thể coi `-abc` là **một tùy chọn riêng**.
- Nếu `-b` yêu cầu giá trị, phần sau `b` có thể trở thành giá trị của `-b` thay vì là tùy chọn `-c`.
- Cách nhóm cờ có thể khác khi chương trình dùng bộ phân tích riêng, ở những hệ điều hành khác nhau hoặc với công cụ legacy.

Ví dụ với một số tiện ích Unix có các cờ ngắn phổ biến:

```bash
# Chỉ minh họa sự khác biệt cú pháp; hành vi cụ thể theo tiện ích ls
ls -l -a
ls -la
```

Khi lập trình wrapper, ưu tiên các tùy chọn **viết tách rõ ràng** nếu mục tiêu là dễ đọc và tránh mơ hồ.

## 5. Tùy chọn dài: `--name` và `--name=value`

Tùy chọn dài thường có dạng `--verbose`, `--output`, `--color`, `--help`:

```text
tool --verbose --output result.txt
tool --verbose --output=result.txt
```

Một số bộ phân tích như các công cụ kiểu GNU chấp nhận **hai dạng truyền giá trị**:

1. Tùy chọn và giá trị là hai đối số: `--output result.txt`.
2. Tùy chọn và giá trị chung một đối số, ngăn bằng `=`: `--output=result.txt`.

Dạng thứ hai hữu ích khi **giá trị bắt đầu bằng `-`**, nhưng chỉ dùng khi tài liệu công cụ xác nhận hỗ trợ:

```text
tool --output=-report.txt
```

Ở đây `-report.txt` là **giá trị của `--output`** theo parser hỗ trợ cú pháp `=`, chứ không phải một tùy chọn mới. Ngược lại, `tool --output -report.txt` có thể mơ hồ nếu parser không biết đối số sau `--output` bắt buộc là giá trị.

### 5.1. Cờ dạng phủ định không phải tiêu chuẩn chung

Một số chương trình dùng:

```text
--color
--no-color
```

hoặc:

```text
--cache
--no-cache
```

Không có quy tắc chung rằng mọi `--feature` đều có phiên bản `--no-feature`, hay mọi chương trình nhận `--feature=true`. **Cách đặt tên và nhận giá trị là một phần của API dòng lệnh từng chương trình.**

### 5.2. `--help`, `--version` chỉ là các tên thường gặp

`--help` và `--version` rất phổ biến nhưng vẫn là **các tùy chọn do chương trình triển khai**; không phải mọi công cụ đều dùng chúng. Trên Windows, nhiều lệnh dùng `/?` cho trợ giúp. Trong PowerShell, cmdlet có hệ thống `Get-Help`, ví dụ:

```powershell
Get-Help Get-ChildItem
```

Trước khi giả định một tùy chọn có sẵn, hãy hỏi chính công cụ đích hoặc tra tài liệu của nó.

## 6. Dấu kết thúc tùy chọn `--`: ranh giới giữa option và dữ liệu

Theo quy ước được nhiều công cụ Unix/GNU hỗ trợ, một **đối số riêng biệt bằng đúng hai dấu trừ**:

```text
--
```

có nghĩa: **từ vị trí này trở đi, không diễn giải các đối số mới thành tùy chọn nữa**.

```text
tool -v -- -report.txt --help
             │
             └── Ranh giới kết thúc phần tùy chọn

Tùy chọn:  -v
Đối số vị trí sau --: -report.txt, --help
```

Một chương trình hỗ trợ quy ước này thường **tiêu thụ dấu `--`** trong lúc phân tích, rồi chuyển những chuỗi theo sau thành đối số vị trí. Nó không nhất thiết chuyển nguyên `--` cho phần xử lý nghiệp vụ.

### 6.1. Vì sao đây không phải cú pháp quote?

Xét hai lời gọi:

```bash
# Dấu nháy chỉ bảo toàn chuỗi, không tắt parser tùy chọn của grep
grep '-error' app.log

# -- yêu cầu grep xem -error là mẫu, không phải tùy chọn
grep -- '-error' app.log
```

Trong lời gọi đầu, Bash loại bỏ dấu nháy rồi truyền `-error` cho `grep`; `grep` có thể xem đó là một tùy chọn không hợp lệ. Trong lời gọi thứ hai, `grep` hỗ trợ dấu `--`, nên nhận `-error` là **mẫu tìm kiếm**.

**Quoting** giúp shell giữ ranh giới và ký tự của đối số. **`--`** tác động tới cách **bộ phân tích của chương trình đích** phân biệt option với positional argument. Hai nhiệm vụ bổ sung nhau chứ không thay thế nhau.

### 6.2. Các đối số theo sau `--` vẫn được sử dụng

`--` không có nghĩa “bỏ qua toàn bộ phần sau”:

```bash
grep -n -- '--help' app.log
```

Trong một tiện ích hỗ trợ cú pháp này, `--help` phía sau dấu phân cách chính là **mẫu tìm kiếm**, không phải yêu cầu in trợ giúp. Công cụ vẫn dùng `app.log` làm tệp đầu vào.

### 6.3. `--` phải là một đối số riêng

Phân biệt:

```text
tool -- file.txt          # -- riêng biệt: có thể kết thúc tùy chọn
tool --file.txt           # Một chuỗi bắt đầu bằng --, không phải dấu phân cách
tool --output=file.txt    # Một tùy chọn dài kèm giá trị, nếu parser hỗ trợ
tool ---                  # Ba dấu trừ, không phải đúng chuỗi --
```

Dấu phân cách `--` thường áp dụng **cho parser đang xử lý các đối số đó**. Nếu chương trình có nhiều cấp lệnh con, mỗi cấp có thể có phạm vi tùy chọn riêng; xem ví dụ Git ở phần tiếp theo.

### 6.4. Chương trình không hỗ trợ `--` thì sao?

Không phải mọi công cụ hoặc lệnh nội bộ đều theo quy ước `--`. Nếu dùng `--` với một chương trình không hỗ trợ, nó có thể xem `--` là đối số thông thường, báo lỗi hoặc hiểu theo quy tắc riêng.

Đừng “sửa” bằng cách thêm `--` trước mọi dữ liệu trong mọi ngữ cảnh. Hãy xác minh hợp đồng CLI của chương trình đích, đặc biệt với công cụ Windows đời cũ, cmdlet PowerShell và những chương trình được viết riêng.

## 7. Tên tệp bắt đầu bằng dấu `-` và cách xử lý an toàn

Một tên tệp hợp lệ trên Unix có thể là:

```text
-report.txt
--help
-1
```

Nếu đưa nguyên tên ấy vào một công cụ có parser tùy chọn, công cụ có thể hiểu nhầm là option.

Ví dụ chỉ **đọc/liệt kê**, không sửa dữ liệu:

```bash
# Với công cụ ls phiên bản hỗ trợ --
ls -l -- '-report.txt'

# Hoặc chỉ rõ đường dẫn tương đối: ./-report.txt
ls -l './-report.txt'
```

`./-report.txt` **không bắt đầu bằng dấu `-`**, nên thường không bị nhận nhầm thành option. Đây là một cách xử lý khi chương trình nhận đường dẫn nhưng không hỗ trợ dấu `--`.

**Điểm cần nhớ:** `./` chỉ hữu ích cho **tên đường dẫn**, không phù hợp để thay đổi nội dung một chuỗi tùy ý như mẫu tìm kiếm `-error`, tên chế độ `-fast` hoặc tham số số âm.

### 7.1. Dùng `--` đúng vị trí trong Git

Git có các subcommand và nhiều tùy chọn. Với các lệnh hỗ trợ dấu phân cách đường dẫn:

```bash
# Ví dụ tra trạng thái của file có tên bắt đầu bằng dấu trừ
git status -- '-report.txt'

# Ví dụ thêm file có tên bắt đầu bằng dấu trừ nếu bạn chủ đích stage tệp đó
git add -- '-report.txt'
```

Ở `git add -- '-report.txt'`, dấu `--` đặt cho **parser của subcommand `add`**, còn `-report.txt` trở thành pathspec. Không phải mọi cấp parser hoặc mọi Git subcommand có cùng tùy chọn, nên hãy tham khảo `git help <subcommand>` khi cần.

Chỉ chạy `git add` nếu bạn thật sự muốn thay đổi Git index; khi chỉ học cách đọc cú pháp, xem ví dụ hoặc dùng lệnh chỉ đọc như `git status`.

### 7.2. Giá trị số âm có thể bị nhầm với option

```text
tool -- -5
```

Nếu công cụ đích hỗ trợ dấu `--` và mong đợi một **positional argument là số**, mẫu trên giúp nó không coi `-5` là tùy chọn. Một số parser có logic riêng để nhận số âm mà **không cần `--`**; số khác lại không hỗ trợ. Quy tắc đúng là đọc contract của CLI và chạy thử trường hợp biên.

### 7.3. Tên có khoảng trắng cần cả quoting và dấu phân cách

```bash
file='-báo cáo cuối.txt'

# Nếu ls hỗ trợ --: một đường dẫn, không bị hiểu nhầm là tùy chọn
ls -l -- "$file"
```

Ở đây:

- `--` giúp parser hiểu `-báo cáo cuối.txt` là tên tệp.
- `"$file"` giúp Bash giữ nguyên **một đối số** chứa khoảng trắng.

Thiếu một trong hai có thể dẫn đến lỗi khác nhau. Không tự ghép câu lệnh bằng chuỗi rồi dùng `eval` để gọi chương trình.

## 8. Khi `--` đứng sau một tùy chọn yêu cầu giá trị

Điểm này dễ gây hiểu lầm:

```text
tool --output -- file.txt
```

Nhiều người cho rằng `--` ở đây chắc chắn kết thúc tùy chọn. Nhưng **parser của chương trình** có thể đang chờ một giá trị cho `--output` và xử lý chuỗi `--` như **giá trị đó**, hoặc có quy tắc riêng để báo thiếu giá trị.

Vì vậy:

- Đừng tự khẳng định `--` hoạt động trong mọi vị trí của câu lệnh.
- Nếu cần truyền giá trị **bắt đầu bằng dấu `-`**, cân nhắc dạng `--output=-report.txt` **khi chương trình hỗ trợ `=...`**.
- Nếu `--output` bắt buộc có giá trị và lệnh được chạy từ script, hãy kiểm tra giá trị tồn tại, có hợp lệ và được truyền theo định dạng đã định nghĩa.
- Khi nghi ngờ, kiểm tra bằng `--help`, tài liệu và một chương trình thử nghiệm chỉ in đối số mà nó nhận.

Trong một parser bạn tự viết, phải **quyết định rõ** liệu `--` sau một tùy chọn đang đợi giá trị là giá trị hợp lệ hay ký hiệu kết thúc tùy chọn. Hai thiết kế đều có thể xuất hiện trong thực tế; điều quan trọng là **nhất quán và được ghi lại**.

## 9. Tùy chọn có thể đứng trước hay sau positional argument không?

Không có bảo đảm chung. Nhiều công cụ kiểu GNU có thể tiếp tục nhận option sau positional arguments; một số tiện ích hoặc parser khác dừng ở đối số vị trí đầu tiên.

```text
tool -v file.txt          # Option trước positional
tool file.txt -v          # Option sau positional: có thể được nhận, hoặc bị coi là dữ liệu
```

Trong chương trình quản lý tham số tự viết, bạn có thể chọn:

1. **Chỉ cho phép option ở đầu**: parser dừng khi gặp positional đầu tiên.
2. **Cho phép option xen kẽ**: parser duyệt toàn bộ danh sách đến khi gặp `--`.
3. **Cho phép nhiều nhóm option khác nhau**: ví dụ option cấp chương trình và option cấp subcommand.

Không suy ra hành vi từ Bash, vì Bash **chỉ truyền những đối số đã hình thành**; cách kiểm tra thứ tự thường do thư viện hoặc code của chương trình.

Đối với script tự động hóa, viết **option trước, positional sau `--` khi cần** thường dễ đọc và tránh nhầm hơn việc đảo thứ tự ngẫu nhiên.

## 10. Bash: quan sát chính xác đối số mà shell truyền

Hàm sau chỉ **in các đối số**; nó không tự diễn giải option:

```bash
show_argv() {
  printf 'Số đối số: %d\n' "$#"

  local i=0
  local arg
  for arg in "$@"; do
    i=$((i + 1))
    printf '[%d] <%s>\n' "$i" "$arg"
  done
}

show_argv -v -- '-report.txt'
show_argv '--output=result.txt' 'a b'
show_argv ""
show_argv
```

Kết quả tiêu biểu:

```text
Số đối số: 3
[1] <-v>
[2] <-->
[3] <-report.txt>
Số đối số: 2
[1] <--output=result.txt>
[2] <a b>
Số đối số: 1
[1] <>
Số đối số: 0
```

Điều này chứng minh **Bash truyền cả chuỗi `--` cho hàm**. Chính `show_argv` ở đây chưa có logic nào để biến `--` thành “kết thúc tùy chọn”; nếu muốn, người viết hàm phải tự xử lý.

### 10.1. Dấu nháy không đổi bản chất của option

```bash
show_argv "--help"
show_argv '--help'
show_argv --help
```

Cả ba lời gọi đều đưa vào **một đối số mang nội dung `--help`**. Quoting không phải một cách “tắt” việc parser nhận ra `--help` là option.

### 10.2. Biến và mảng giữ ranh giới của đối số

```bash
file='-báo cáo cuối.txt'
args=(-v -- "$file")

show_argv "${args[@]}"
```

Kết quả có ba đối số, đối số cuối là **một chuỗi** chứa khoảng trắng. Mảng và `"${args[@]}"` phù hợp với Bash khi truyền nhiều tham số đã biết. Không tạo `args="-v -- $file"` rồi mở rộng biến không quote, vì Bash có thể tách tên tệp thành nhiều đối số.

## 11. Bash `getopts`: phân tích tùy chọn ngắn trong script

Bash có builtin `getopts`, phù hợp cho script muốn xử lý **tùy chọn ngắn theo quy ước POSIX**. Ví dụ chương trình nhận:

- `-v`: bật chế độ chi tiết.
- `-o FILE`: nhận đường dẫn đầu ra, bắt buộc có giá trị không rỗng trong ví dụ này.
- `-h`: in trợ giúp.
- Các đối số còn lại: tên tệp đầu vào, có thể bắt đầu bằng `-` nếu đặt sau `--`.

```bash
#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Cách dùng: %s [-v] [-o FILE] [-h] [--] [FILE ...]\n' "$0"
}

verbose=false
output=''

# Dấu : đầu chuỗi bật chế độ xử lý lỗi trực tiếp.
# v, h không cần giá trị; o: yêu cầu một giá trị.
while getopts ':vo:h' opt; do
  case "$opt" in
    v)
      verbose=true
      ;;
    o)
      output=$OPTARG
      if [[ -z $output ]]; then
        printf 'Lỗi: -o yêu cầu đường dẫn không rỗng\n' >&2
        exit 2
      fi
      ;;
    h)
      usage
      exit 0
      ;;
    :)
      printf 'Lỗi: -%s thiếu giá trị\n' "$OPTARG" >&2
      usage >&2
      exit 2
      ;;
    \?)
      printf 'Lỗi: tùy chọn không hợp lệ -%s\n' "$OPTARG" >&2
      usage >&2
      exit 2
      ;;
  esac
done

# Loại các từ mà getopts đã xử lý, giữ nguyên các từ còn lại.
shift "$((OPTIND - 1))"

printf 'verbose=%s; output=<%s>\n' "$verbose" "$output"
printf 'Số file đầu vào: %d\n' "$#"
for file in "$@"; do
  printf 'file=<%s>\n' "$file"
done
```

Đây là **bản minh họa đọc/in tham số**, không tạo hoặc ghi file. Giả sử lưu thành `demo.sh` rồi gọi:

```bash
bash demo.sh -v -o 'kết quả.txt' -- '-report.txt' 'có dấu cách.txt'
```

Kết quả ý nghĩa:

```text
verbose=true; output=<kết quả.txt>
Số file đầu vào: 2
file=<-report.txt>
file=<có dấu cách.txt>
```

### 11.1. Các biến điều khiển của `getopts`

| Thành phần | Vai trò |
| --- | --- |
| `getopts ':vo:h' opt` | Đọc các option ngắn đã khai báo |
| `OPTARG` | Giá trị của option cần đối số, hoặc ký tự option liên quan đến lỗi tùy trường hợp |
| `OPTIND` | Chỉ số của đối số mà `getopts` sẽ xử lý tiếp |
| `shift "$((OPTIND - 1))"` | Loại phần đã phân tích để còn positional arguments |
| `"$@"` | Danh sách positional sau khi `shift`, giữ chuỗi rỗng và khoảng trắng |
| `--` | Theo quy ước được `getopts` nhận biết là kết thúc phần tùy chọn |

`getopts` trong Bash **không tự hỗ trợ tùy chọn dài kiểu `--output`**. Khi cần cả short và long options, hãy dùng parser do bạn viết hoặc thư viện/công cụ phù hợp, đừng kỳ vọng `getopts` suy ra tên dài từ `-o`.

`getopts` thường dừng khi gặp đối số không phải option. Nếu muốn trộn tùy chọn và positional, cần thiết kế khác. Khi gọi `getopts` nhiều lần cho các tập tham số khác nhau trong cùng shell/hàm, quản lý lại `OPTIND` theo mục đích; đừng giả định trạng thái parser tự đặt lại ở mọi lần gọi.

### 11.2. Kiểm tra khi thiếu giá trị của `-o`

```text
bash demo.sh -o
```

Parser báo thiếu giá trị. Nhưng `-o --` có thể được xử lý khác tùy parser: ví dụ này dùng builtin `getopts`, và hành vi với tham số đang cần giá trị phải được hiểu theo quy tắc của `getopts`, không nên từ đó kết luận mọi chương trình đều xử lý giống nhau.

Nếu `-o` không được phép nhận chuỗi rỗng, kiểm tra `[[ -z $output ]]` là quyết định của **API script này**, không phải quy tắc bắt buộc của mọi chương trình.

## 12. Bash: parser hỗ trợ cả tùy chọn ngắn và dài

Nếu cần `-v`, `--verbose`, `-o FILE`, `--output FILE`, `--output=FILE` và `--`, có thể viết vòng lặp `case` rõ ràng.

Ví dụ sau là **hàm phân tích và in dữ liệu**, không đụng file:

```bash
parse_demo() {
  local verbose=false
  local output=''
  local output_given=false

  while (($# > 0)); do
    case "$1" in
      -v|--verbose)
        verbose=true
        shift
        ;;
      -o|--output)
        if (($# < 2)); then
          printf 'Lỗi: %s thiếu giá trị\n' "$1" >&2
          return 2
        fi
        # Quy ước của demo: -- đứng ở vị trí giá trị là lỗi.
        if [[ $2 == -- || -z $2 ]]; then
          printf 'Lỗi: %s cần đường dẫn khác rỗng\n' "$1" >&2
          return 2
        fi
        output=$2
        output_given=true
        shift 2
        ;;
      --output=*)
        output=${1#--output=}
        if [[ -z $output ]]; then
          printf 'Lỗi: --output= cần đường dẫn khác rỗng\n' >&2
          return 2
        fi
        output_given=true
        shift
        ;;
      --)
        shift
        break
        ;;
      -*)
        printf 'Lỗi: tùy chọn không được hỗ trợ <%s>\n' "$1" >&2
        return 2
        ;;
      *)
        # Quy ước của demo: dừng đọc option khi gặp positional đầu.
        break
        ;;
    esac
  done

  printf 'verbose=%s; có output=%s; output=<%s>\n' \
    "$verbose" "$output_given" "$output"
  printf 'Số đối số vị trí: %d\n' "$#"

  local file
  for file in "$@"; do
    printf 'file=<%s>\n' "$file"
  done
}

parse_demo -v --output='kết quả cuối.txt' -- '-report.txt' ''
```

Kết quả:

```text
verbose=true; có output=true; output=<kết quả cuối.txt>
Số đối số vị trí: 2
file=<-report.txt>
file=<>
```

**Những giới hạn được chủ động chọn trong demo:**

- Không nhận `-vO` hoặc `-oFILE` vì chưa triển khai cú pháp gộp/giá trị dính liền.
- Không nhận `--output=` với giá trị rỗng vì output được định nghĩa là **đường dẫn không rỗng**.
- Chỉ cho phép tùy chọn **trước** positional đầu tiên.
- `--` chỉ kết thúc phần đọc option khi xuất hiện tại vị trí parser đang chờ đọc option, không phải khi đang nhận giá trị cho `-o`/`--output`.
- `--output=-abc` được nhận là giá trị `-abc`; nếu muốn truyền chuỗi chỉ gồm `--` làm giá trị, hợp đồng và cách viết phải được định nghĩa rõ.
- Không xác thực đường dẫn có tồn tại hay không; việc đó thuộc logic nghiệp vụ và ngữ cảnh file.

Thiết kế parser cần công bố rõ **dạng nào được hỗ trợ**. Viết code tự phân tích option mà không có test cho các trường hợp biên dễ tạo lỗi sai tham số hoặc cho phép dữ liệu được hiểu thành option.

## 13. POSIX `sh`: dùng `getopts` hoặc `case` theo nhu cầu

POSIX `sh` hỗ trợ quy tắc shell và builtin `getopts` cho các **tùy chọn ngắn**; không được dựa vào cú pháp mảng Bash `items=(...)` hay `[[ ... ]]`.

Một parser tối giản có thể chọn chỉ hỗ trợ `-v` và dấu phân cách `--`:

```sh
#!/bin/sh

verbose=no

while [ "$#" -gt 0 ]; do
  case "$1" in
    -v)
      verbose=yes
      shift
      ;;
    --)
      shift
      break
      ;;
    -*)
      printf 'Tùy chọn không hợp lệ: %s\n' "$1" >&2
      exit 2
      ;;
    *)
      break
      ;;
  esac
done

printf 'verbose=%s\n' "$verbose"
for file in "$@"; do
  printf 'file=<%s>\n' "$file"
done
```

Nếu lưu thành `demo-sh.sh`, ví dụ:

```sh
sh demo-sh.sh -v -- '-file.txt' 'file hai.txt'
```

Hàm `case` sẽ xử lý `-v`, gặp `--` thì dừng đọc tùy chọn, sau đó vòng `for` in hai đối số vị trí. Sử dụng `"$@"` khi chuyển tiếp tất cả các giá trị để giữ **đối số rỗng** và dấu cách.

Với tiện ích và script phải tuân POSIX, hãy nhớ một số công cụ truyền thống có thể **không hỗ trợ tùy chọn dài** hoặc quy ước thêm của GNU. Portable không có nghĩa “mọi trình phân tích option đều giống nhau”.

## 14. PowerShell: tên tham số, cú pháp khác với CLI kiểu GNU

Trong PowerShell, **cmdlet và function có tham số được binding theo tên**:

```powershell
Get-ChildItem -Path '.'
Get-ChildItem -LiteralPath './-report.txt'
```

`-Path` và `-LiteralPath` là **tên tham số PowerShell**, không phải tùy chọn ngắn `-P` hoặc tùy chọn dài `--path` của GNU. Parameter binding của PowerShell thường **không phân biệt hoa/thường** với tên tham số; viết tắt tên tham số có thể được hỗ trợ khi không mơ hồ, nhưng không nên dựa vào những chữ viết tắt khó đọc trong script.

### 14.1. Vì sao dùng `-LiteralPath` cho một tên tệp chính xác?

```powershell
$path = './[draft]-report.txt'

# Nếu cmdlet hỗ trợ -LiteralPath, tránh diễn giải ký tự wildcard như [ ]
Get-Item -LiteralPath $path
```

`-LiteralPath` kiểm soát cách PowerShell **diễn giải ký tự wildcard của đường dẫn**, không phải là dấu kết thúc tùy chọn của GNU. Khi xử lý một tên bắt đầu bằng `-`, truyền nó **dưới dạng giá trị** cho một tham số như `-LiteralPath` thường tránh nhầm với tên tham số mới.

Các cmdlet khác nhau có parameter set khác nhau; không phải cmdlet nào cũng có `-LiteralPath`. Khi không chắc, dùng:

```powershell
Get-Help Get-Item -Full
```

### 14.2. `--` và `--%` không thể áp dụng máy móc

PowerShell có quy tắc riêng về **dấu kết thúc phần tham số** `--` trong những ngữ cảnh hỗ trợ và một **stop-parsing token** `--%` dành cho các trường hợp gọi chương trình native trên Windows. Chúng không phải một bộ thay thế phổ quát cho `--` của GNU:

- `--` trong một lệnh native có thể là **đối số mà chương trình đích cần diễn giải**, tùy cách PowerShell và executable nhận tham số.
- `--%` là cú pháp **ngừng phân tích tiếp bởi PowerShell** trong các tình huống hỗ trợ trên Windows; nó **không buộc chương trình đích** ngừng nhận tùy chọn.
- Trong PowerShell 7+, cơ chế truyền đối số tới chương trình native còn có khác biệt theo phiên bản/chế độ, nhất là trường hợp đối số rỗng và ký tự quote.

Với chương trình ngoài hỗ trợ `--`, kiểm tra tài liệu của chính chương trình và quan sát **đối số mà nó thực nhận**, thay vì dựa vào việc cú pháp nhìn giống Bash.

### 14.3. Function PowerShell có API tham số rõ ràng

```powershell
function Show-Demo {
    param(
        [switch]$VerboseMode,
        [AllowEmptyString()]
        [string]$Output = ''
    )

    "VerboseMode=$VerboseMode"
    "Output=<$Output>"
    "Output được bind? $($PSBoundParameters.ContainsKey('Output'))"
}

Show-Demo -VerboseMode -Output 'kết quả cuối.txt'
```

`[switch]` phù hợp cho cờ Boolean, còn `[string]` phù hợp cho giá trị văn bản. `$PSBoundParameters` cho biết người gọi đã bind tham số khai báo hay chưa. Tên tham số tự định nghĩa này thuộc cơ chế PowerShell, không tự tạo cú pháp GNU `--output=...`.

Khi chuyển thiết kế CLI từ Bash sang PowerShell, hãy chuyển cả **hợp đồng tham số và cách kiểm tra**, không chỉ thay dấu gạch.

## 15. CMD và chương trình Windows: không có một quy ước tùy chọn thống nhất

Trong CMD, nhiều lệnh nội bộ và tiện ích Windows truyền thống dùng **dấu `/`** cho tùy chọn:

```bat
dir /?
```

Trong khi đó, những chương trình đa nền tảng chạy trên Windows (Git, Python và nhiều tiện ích khác) có thể vẫn dùng `-v`, `--help`, `--` **nếu chính chúng hỗ trợ**.

CMD không tự biến mọi chuỗi `--` thành “dấu kết thúc tùy chọn”. Một chương trình `.exe` trên Windows thường nhận command line theo API của hệ điều hành, sau đó runtime hoặc chính chương trình mới tách và diễn giải các đối số. Điều này khiến quoting và phân tích option có thể khác giữa:

```text
CMD          → ứng dụng native
PowerShell   → ứng dụng native
Git Bash     → ứng dụng native
```

Khi một batch file sử dụng `%1`, `%2`, `%*`, đó là **các tham số batch**. Batch có thể tự viết logic nhận `--`, nhưng không có bảo đảm mọi lệnh được batch gọi sẽ hiểu `--` giống nhau.

Nếu thao tác với đường dẫn có dấu cách hoặc dấu `-` trên Windows, đừng dựa vào một mẹo quote chung cho tất cả công cụ. Hãy xem **cú pháp cụ thể được công bố**, dùng đường dẫn đầy đủ nếu cần và kiểm tra thực tế bằng một mẫu dữ liệu không quan trọng.

## 16. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `unknown option -report.txt` | Tên tệp bắt đầu bằng `-` bị hiểu như tùy chọn | Dùng `--` nếu công cụ hỗ trợ, hoặc đường dẫn `./-report.txt` khi phù hợp |
| `grep '-error' ...` lỗi | Quote chỉ bảo vệ shell, không tắt parser option | Dùng `grep -- '-error' ...` nếu phiên bản hỗ trợ |
| `--output result.txt` không hoạt động | Công cụ chỉ hỗ trợ dạng khác hoặc không có option đó | Xem tài liệu CLI, thử `--output=result.txt` khi được hỗ trợ |
| `-abc` gây lỗi | Parser không cho gộp hoặc một cờ cần giá trị | Viết tách `-a -b -c`, xác minh từng cờ |
| `--no-color` không được nhận | Parser không triển khai dạng phủ định | Dùng đúng option công cụ cung cấp |
| `--` xuất hiện trong dữ liệu | Parser không hỗ trợ hoặc dấu nằm ở vị trí chờ giá trị | Kiểm tra quy tắc parser; không giả định dấu phân cách ở mọi vị trí |
| Đối số có dấu cách bị tách | Mở rộng biến không quote trong Bash | Dùng `"$path"`, mảng và `"${args[@]}"` |
| Một positional bắt đầu bằng `-` bị từ chối dù có quote | Parser CLI vẫn nhận dạng là option | Dùng end-of-options hoặc dạng giá trị có `=` theo tài liệu |
| `getopts` không nhận `--verbose` | `getopts` chỉ phục vụ tùy chọn ngắn | Viết parser thêm hoặc chọn framework hỗ trợ long options |
| Script Bash nhận `-v` sau positional như tên file | Parser dừng đọc option khi gặp positional đầu | Viết rõ quy tắc thứ tự hoặc đổi parser |
| PowerShell `-Path` hoạt động nhưng `--path` không | Cmdlet dùng cơ chế named parameter riêng | Dùng cú pháp PowerShell thực sự |
| `--%` không tắt option của `.exe` | `--%` chỉ tác động tới quá trình phân tích của PowerShell | Kiểm tra ký hiệu end-of-options mà `.exe` hỗ trợ |

### 16.1. Quy trình kiểm tra một câu lệnh đáng nghi

1. **Xác định shell và chương trình thực.** Trong Bash dùng `type -a`, `command -v`; trong PowerShell dùng `Get-Command -All`.
2. **Đọc tài liệu CLI**: tên option, có cần giá trị không, có cho gộp short options không, có hỗ trợ `--` không.
3. **Quan sát ranh giới đối số** bằng hàm `show_argv` hoặc công cụ thử nghiệm an toàn phía đích.
4. **Kiểm tra quoting**, nhất là biến chứa dấu cách, dấu `*`, chuỗi rỗng và đường dẫn bắt đầu bằng `-`.
5. **Xem vị trí `--`**, chú ý option đứng trước đang chờ giá trị hay chưa.
6. **Thử với dữ liệu không quan trọng** trước khi dùng lệnh thao tác file hoặc thay đổi Git index.
7. **Đọc stderr và mã thoát**; đừng giả định mọi parser dùng cùng mã lỗi cho option sai.

Một câu lệnh có cú pháp giống nhau có thể có kết quả khác khi thay shell, phiên bản chương trình hoặc thư viện parser. Kiểm tra luôn cần được thực hiện **trong môi trường đích**.

## 17. Bài tập thực hành có lời giải

### Bài 1 — Phân loại thành phần

Cho câu lệnh giả định:

```text
tool -v --output=report.json -- -draft.txt
```

**Câu hỏi:** Tên lệnh, option, giá trị và positional argument là gì nếu tool hỗ trợ quy ước nêu trong bài?

**Đáp án:** `tool` là chương trình; `-v` là cờ ngắn; `--output=report.json` là tùy chọn dài kèm giá trị `report.json`; `--` đánh dấu hết option; `-draft.txt` là đối số vị trí dù bắt đầu bằng dấu trừ.

### Bài 2 — Quoting có đủ chưa?

```bash
grep '-warning' app.log
```

**Câu hỏi:** Tại sao lệnh có thể lỗi dù mẫu đã được quote?

**Đáp án:** Bash loại bỏ dấu nháy trước khi `grep` xử lý các đối số. `grep` vẫn nhận một chuỗi bắt đầu bằng `-`. Nếu `grep` hỗ trợ `--`, dùng `grep -- '-warning' app.log`.

### Bài 3 — Dấu phân cách có xóa dữ liệu không?

```text
tool -- --help -v
```

**Câu hỏi:** Nếu parser hỗ trợ `--`, phần nào vẫn là positional argument?

**Đáp án:** `--help` và `-v` nằm sau dấu kết thúc tùy chọn, nên được xem là **hai đối số vị trí**. Dấu `--` chỉ tác động tới cách nhận diện option, không bảo chương trình bỏ qua phần sau.

### Bài 4 — Tùy chọn đang cần giá trị

```text
tool --output -- -report.txt
```

**Câu hỏi:** Có thể kết luận chắc chắn `--` được coi là dấu kết thúc tùy chọn không?

**Đáp án:** Không. Parser đang đợi giá trị của `--output` có thể coi `--` như một giá trị hoặc báo lỗi thiếu giá trị. Cần kiểm tra quy tắc CLI cụ thể. Nếu chương trình cho phép, `--output=-report.txt` là cách thể hiện giá trị bắt đầu bằng dấu `-` rõ ràng hơn.

### Bài 5 — Viết lời gọi Bash giữ đúng tên file

Bạn có một biến Bash:

```bash
file='-báo cáo cuối.txt'
```

**Yêu cầu:** Dùng `ls` để liệt kê tệp mà không để tên bị tách hoặc hiểu thành option.

**Đáp án gợi ý:**

```bash
ls -l -- "$file"
```

`--` giúp `ls` dừng phân tích option nếu hỗ trợ; `"$file"` bảo toàn một đối số có dấu cách.

### Bài 6 — Parser `getopts` đọc được `--verbose` không?

Một script Bash dùng:

```bash
while getopts ':vh' option; do
  :
done
```

**Câu hỏi:** Có tự đọc đúng `--verbose` như long option không?

**Đáp án:** Không. Bash `getopts` được thiết kế cho các tùy chọn ngắn, không tự tạo ánh xạ `--verbose` sang `-v`. Cần thêm parser hỗ trợ long options hoặc yêu cầu người dùng gọi `-v`.

### Bài 7 — Dấu `--` thuộc shell hay chương trình?

```bash
show_argv -v -- '-file.txt'
```

**Câu hỏi:** Hàm `show_argv` có tự bỏ `--` không?

**Đáp án:** Không. Hàm chỉ in `"$@"`, nên nhận ba đối số `-v`, `--`, `-file.txt`. Shell truyền chuỗi `--` như một đối số; **hàm hoặc chương trình đích** phải tự triển khai quy tắc end-of-options.

### Bài 8 — Chọn cú pháp phù hợp trên PowerShell

Bạn muốn đọc đúng file có tên `[draft]-report.txt` bằng cmdlet hỗ trợ `-LiteralPath`.

**Đáp án gợi ý:**

```powershell
Get-Item -LiteralPath './[draft]-report.txt'
```

`-LiteralPath` ngăn cmdlet diễn giải dấu `[` và `]` thành wildcard. Nó không phải cú pháp `--` của GNU.

### Bài 9 — Kiểm thử một parser tự viết

Một function Bash hỗ trợ `-v`, `--verbose`, `--output=FILE` và `--`.

**Yêu cầu:** Đề xuất ít nhất bốn trường hợp cần test.

**Đáp án gợi ý:** Test `-v` và `--verbose` riêng; `--output=result.txt`; thiếu giá trị `--output=`; tên tệp `-report.txt` sau `--`; tên tệp có dấu cách; một chuỗi rỗng sau `--`; option lạ `--unknown`; và thứ tự `file.txt -v`. Với mỗi trường hợp, xác minh số đối số, giá trị và mã thoát theo hợp đồng công bố.

## 18. Ghi nhớ

- **Tùy chọn ngắn** thường có dạng `-v`, **tùy chọn dài** thường có dạng `--verbose`; giá trị có thể truyền tách hoặc gắn theo quy tắc **của từng chương trình**.
- **`--` thường là dấu kết thúc phần tùy chọn** của parser hỗ trợ: các đối số sau đó là dữ liệu/positional, kể cả khi bắt đầu bằng `-`. Nó **không** là một cơ chế được mọi shell và mọi chương trình thực hiện giống nhau.
- **Quoting không tắt phân tích option.** `"-report.txt"` vẫn bắt đầu bằng `-` khi tới chương trình; nếu cần, dùng `--` được hỗ trợ hoặc đường dẫn `./-report.txt`.
- **Bash `getopts` phù hợp tùy chọn ngắn**; parser tự viết cần làm rõ long option, giá trị, thứ tự và xử lý lỗi. Dùng `"$@"` và `"${args[@]}"` để giữ ranh giới, dấu cách và chuỗi rỗng.
- **PowerShell cmdlet, CMD và chương trình Windows** có cơ chế tham số riêng. Đừng tự áp quy ước GNU hay token `--%` lên mọi lệnh.
- Khi tự động hóa, **xác minh tài liệu công cụ, thử các trường hợp biên và kiểm tra mã thoát** trước khi chạy lệnh có tác dụng phụ.
