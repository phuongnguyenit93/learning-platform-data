# Tách từ (word splitting) và vai trò IFS

## 1. Bài học giải quyết vấn đề gì?

Khi nhập một lệnh, chuỗi nhìn thấy trên màn hình không nhất thiết trùng với danh sách đối số mà chương trình thực sự nhận. **Word splitting** (*tách từ*, hay *tách trường*) là bước shell POSIX/Bash chia một số kết quả mở rộng **không được đặt dấu nháy** thành nhiều trường. Biến đặc biệt **IFS** (*Internal Field Separator*) cho biết những ký tự nào được dùng để chia.

Đây là kiến thức nền trong module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`, chương **Mở rộng biểu thức**. Hiểu cơ chế này giúp viết script đúng với đường dẫn chứa dấu cách, quoting, biến môi trường, stdin/stdout, pipeline, PATH và mã thoát, đặc biệt khi phải đối chiếu Bash với PowerShell.

Sau bài học, bạn có thể giải thích khi nào xảy ra tách từ, phân biệt IFS mặc định với IFS tự đặt, dùng `IFS= read -r` để đọc nguyên dòng, chuyển tiếp tham số bằng `"$@"` và duyệt tệp có ký tự đặc biệt an toàn.

## 2. Một giá trị có thể thành nhiều đối số

Chạy trong POSIX sh hoặc Bash:

```sh
title='bao cao.txt'

# Không quote: mặc định tạo hai đối số
printf '<%s>\n' $title

# Quote: chỉ tạo một đối số
printf '<%s>\n' "$title"
```

Kết quả lần lượt:

```text
<bao>
<cao.txt>

<bao cao.txt>
```

Trong ví dụ đầu, shell mở rộng `$title` thành `bao cao.txt` rồi tách thành hai trường do khoảng trắng. Trong ví dụ thứ hai, dấu nháy kép giữ nguyên nội dung thành **một đối số**.

Cần phân biệt **khoảng trắng vốn có trong cú pháp lệnh** và **word splitting sau mở rộng**:

```sh
IFS=:
value='mot:hai'

printf '[%s]\n' mot:hai     # một đối số literal
printf '[%s]\n' $value   # hai đối số từ phép mở rộng biến
printf '[%s]\n' "$value" # một đối số được quote
```

Đặt `IFS=:` không khiến chuỗi literal `mot:hai` tự tách ra. Shell đã phân tích cú pháp lệnh gốc trước khi thay biến. Hãy chạy ví dụ trong một **subshell** khi đang làm việc tương tác nếu không muốn thay IFS của phiên hiện tại:

```sh
(
    IFS=:
    value='mot:hai'
    printf '[%s]\n' $value
)
```

## 3. Word splitting nằm ở đâu trong quá trình mở rộng?

Với một lệnh Bash thông thường, có thể hình dung:

```mermaid
flowchart TD
    A["Shell phân tích cú pháp lệnh"] --> B["Mở rộng biến, thay thế lệnh, số học ..."]
    B --> C{"Có quoting hoặc ngữ cảnh miễn tách?"}
    C -->|"Không"| D["Word splitting theo IFS"]
    C -->|"Có"| E["Giữ ranh giới đối số"]
    D --> F["Pathname expansion (glob), nếu phù hợp"]
    F --> G["Bỏ dấu nháy cú pháp"]
    E --> G
    G --> H["Chạy lệnh hoặc truyền argv"]
```

Trong POSIX sh/Bash, word splitting thông thường áp dụng với **kết quả không được quote** của:

- Mở rộng biến/tham số: `$name`, `${name}`.
- Thay thế lệnh: `$(command)` (và dạng cũ dùng dấu backtick).
- Mở rộng số học: `$((expression))`, tại ngữ cảnh áp dụng.

Word splitting **không** diễn ra theo cùng cách ở mọi nơi. Các trường hợp đặc biệt cần nhớ:

1. Dùng `"$value"` trong đối số lệnh: mở rộng biến nhưng không tách từ hay mở rộng glob.
2. Dùng `value=$other` làm phép gán shell: vế phải không bị word splitting/pathname expansion như đối số lệnh thông thường.
3. Dùng `"$@"`: mỗi tham số vị trí được giữ thành **một đối số riêng**, khác với một biến chuỗi.
4. Trong cú pháp đặc thù Bash `[[ ... ]]`, mở rộng biến không chịu word splitting thông thường như lệnh ngoài.
5. Mẫu trực tiếp `*.log` dùng pathname expansion, không phải word splitting theo IFS.

**Quoting không bám theo một biến.** Việc bạn dùng dấu nháy đơn khi gán `value='a b'` chỉ bảo vệ giá trị lúc gán; nếu sau đó viết `$value` không quoted, shell vẫn có thể tách.

## 4. IFS mặc định, IFS mới và IFS rỗng

### 4.1. IFS chưa được đặt: space, tab, newline

POSIX sh và Bash sử dụng mặc định ba ký tự phân cách khi IFS **chưa được đặt**: **dấu cách**, **tab ngang** và **xuống dòng**. Các ký tự thuộc tập *IFS whitespace* này, khi đứng liên tiếp, thường hoạt động như một điểm tách; whitespace ở đầu và cuối kết quả mở rộng bị bỏ.

```sh
(
    unset IFS
    text='   mot    hai   ba   '
    set -- $text
    printf 'Số trường: %s\n' "$#"
    printf '<%s>\n' "$@"
)
```

Kết quả:

```text
Số trường: 3
<mot>
<hai>
<ba>
```

`set --` đặt lại các tham số vị trí của shell; `$#` là số tham số. Vì ví dụ nằm trong `( ... )`, các thay đổi không ảnh hưởng shell bên ngoài.

### 4.2. IFS có ký tự khác whitespace

Ví dụ đặt IFS thành dấu hai chấm:

```sh
(
    IFS=:
    record='lan:editor:/home/lan'
    set -- $record
    printf 'Số trường: %s\n' "$#"
    printf '<%s>\n' "$@"
)
```

Kết quả là ba trường: `lan`, `editor` và `/home/lan`. Khoảng trắng không còn là ký tự tách nếu IFS chỉ chứa `:`.

Với IFS chứa ký tự **không thuộc IFS whitespace**, các dấu phân cách liên tiếp có thể tạo **trường rỗng**. Trong Bash:

```bash
(
    IFS=:
    record='an::quantri'
    set -- $record
    printf 'Số trường: %s\n' "$#"
    printf '<%s>\n' "$@"
)
```

Ví dụ trên có ba trường: `an`, **trường rỗng** ở giữa và `quantri`. Quy tắc về trường rỗng ở **đầu/cuối** chuỗi hoặc khi IFS có cả whitespace và ký tự khác whitespace phức tạp hơn. Không dùng word splitting để đọc một định dạng có cấu trúc khi cần bảo đảm bảo toàn mọi trường rỗng.

### 4.3. IFS rỗng khác IFS chưa đặt

```sh
(
    unset IFS
    text='mot hai'
    set -- $text
    printf 'IFS chưa đặt: %s trường\n' "$#"
)

(
    IFS=
    text='mot hai'
    set -- $text
    printf 'IFS rỗng: %s trường\n' "$#"
)
```

Kết quả lần lượt là **2 trường** và **1 trường**. `unset IFS` dùng lại quy tắc mặc định, còn `IFS=` tắt tách trường theo IFS trong tình huống này. Tuy nhiên, IFS rỗng **không tắt pathname expansion (globbing)** sau đó. Muốn giữ dữ liệu chắc chắn, vẫn phải quote.

| IFS | Hành vi điển hình với biến không quoted |
|---|---|
| Chưa được đặt (`unset IFS`) | Tách theo space, tab, newline mặc định |
| Chỉ chứa IFS whitespace | Tách theo các whitespace được chỉ định; thường bỏ whitespace ở đầu/cuối |
| Có dấu `:`, `,` hoặc ký tự khác whitespace | Tách theo ký tự đó; các dấu phân cách kề nhau có thể tạo trường rỗng |
| Rỗng (`IFS=`) | Không tách theo IFS, nhưng globbing có thể vẫn xảy ra |

### 4.4. Đổi IFS với phạm vi rõ ràng

IFS ảnh hưởng các phép mở rộng và lệnh `read` kế tiếp, nên tránh thay toàn cục không kiểm soát:

```sh
(
    IFS=:
    value='a:b:c'
    set -- $value
    printf '<%s>\n' "$@"
)
# IFS bên ngoài subshell vẫn giữ trạng thái ban đầu
```

Nếu cần lưu rồi khôi phục IFS trong shell hiện tại, phải phân biệt **trước đó IFS chưa đặt** với **IFS đã đặt nhưng rỗng**. Một lệnh `old=$IFS` đơn thuần không giữ được sự khác biệt này. Subshell thường dễ kiểm tra hơn.

## 5. Dấu nháy kép bảo vệ ranh giới đối số

```sh
file='./bao cao thang 12.log'

# Đúng: tên tệp có dấu cách được truyền thành một đối số
grep 'ERROR' "$file"

# Sai: bị tách theo whitespace mặc định
grep 'ERROR' $file
```

Trong dấu nháy đơn, shell không mở rộng biến:

```sh
name='Lan'
printf '<%s>\n' '$name'   # in nguyên văn $name
printf '<%s>\n' "$name"   # in Lan
printf '<%s>\n' $name     # mở rộng rồi có thể tách
```

**Dấu nháy nằm bên trong giá trị biến không được diễn giải lại như cú pháp shell:**

```sh
args='"bao cao.txt"'
printf '<%s>\n' $args
```

Các ký tự `"` trong `args` là dữ liệu, không có quyền nhóm hai từ sau khi biến đã mở rộng. Không dùng `eval` để “sửa” lỗi này: `eval` có thể diễn giải dữ liệu không tin cậy thành lệnh thực thi. Hãy giữ mỗi giá trị trong một biến đúng nghĩa hoặc sử dụng danh sách tham số/mảng.

## 6. Word splitting khác pathname expansion

Sau khi tách từ, các trường có ký tự `*`, `?` hoặc `[...]` có thể bị **mở rộng tên tệp (globbing)**.

```bash
pattern='*.log'

# Nếu có tệp .log, có thể in nhiều tên tệp
printf '<%s>\n' $pattern

# Luôn in literal *.log
printf '<%s>\n' "$pattern"
```

Ngay cả khi `IFS=` rỗng, khai triển `$pattern` không quoted có thể kích hoạt glob. Đây là lý do **đổi IFS không thể thay thế quoting**.

| Cú pháp | Tách theo IFS? | Mở rộng glob? |
|---|---|---|
| `$value` dùng làm đối số lệnh | Có thể | Có thể |
| `"$value"` | Không | Không |
| `*.log` trực tiếp | Không phải do IFS | Có |
| `value=$other` làm phép gán shell | Không theo quy tắc đối số lệnh | Không theo quy tắc đối số lệnh |
| `"$@"` | Giữ mỗi tham số độc lập | Không |

Quoting cũng không ngăn tên tệp bắt đầu bằng `-` bị **chương trình đích** hiểu là tùy chọn. Khi công cụ hỗ trợ, sử dụng `--` để kết thúc phần tùy chọn, hoặc truyền đường dẫn có tiền tố `./`. Quoting và kiểm soát option là hai lớp an toàn khác nhau.

## 7. Tham số vị trí: `"$@"` và `"$*"`

Xét ba tham số vị trí:

```sh
set -- 'bao cao.txt' 'du lieu.csv' ''
printf '<%s>\n' "$@"
```

Kết quả:

```text
<bao cao.txt>
<du lieu.csv>
<>
```

`"$@"` là **ba đối số** riêng (kể cả đối số cuối rỗng). Trong khi đó, `"$*"` ghép tất cả tham số thành **một chuỗi** bằng ký tự đầu tiên của IFS (thường là dấu cách).

```sh
(
    IFS=:
    set -- 'bao cao.txt' 'du lieu.csv' ''
    printf 'Ghép: <%s>\n' "$*"
    printf 'Từng mục: <%s>\n' "$@"
)
```

Dòng đầu in `Ghép: <bao cao.txt:du lieu.csv:>` và chỉ có một đối số nội dung; dòng thứ hai vẫn in ba mục. Hai cú pháp `$@` và `$*` **không quoted** có các quy tắc tách đặc biệt, không thích hợp để chuyển tiếp tham số an toàn.

Khi viết wrapper POSIX sh:

```sh
#!/bin/sh
# Chuyển tiếp đúng từng tham số cho công cụ thực tế
exec some_tool "$@"
```

`exec` thay tiến trình shell bằng chương trình đích khi thành công. `some_tool` là tên minh họa cần thay; `"$@"` giữ chính xác số lượng và ranh giới tham số của người gọi.

## 8. IFS và builtin `read`

IFS còn ảnh hưởng đến cách `read` đọc và gán các trường. Để giữ nguyên một dòng, bao gồm dấu cách ở đầu/cuối và backslash:

```sh
while IFS= read -r line || [ -n "$line" ]; do
    printf '<%s>\n' "$line"
done < input.txt
```

Ý nghĩa từng phần:

- `IFS=` gắn vào `read` tránh việc lược khoảng trắng đầu/cuối.
- `-r` khiến `read` giữ nguyên backslash, không dùng nó làm escape.
- `line` nhận nội dung không bao gồm newline kết thúc dòng.
- `|| [ -n "$line" ]` xử lý cả dòng cuối có dữ liệu nhưng thiếu newline kết thúc.
- `done < input.txt` lấy đầu vào từ tệp qua stdin; không tạo một danh sách đối số khổng lồ từ nội dung tệp.

Với tệp:

```text
  Lan Nguyen
\server\share\file
```

vòng lặp giữ hai khoảng trắng đầu dòng một và các backslash của dòng hai.

### 8.1. Chia dòng theo một dấu phân cách đơn giản

```sh
IFS=: read -r user role home <<'DATA'
lan:editor:/home/lan
DATA

printf 'user=<%s> role=<%s> home=<%s>\n' "$user" "$role" "$home"
```

Lệnh `read` lấy các trường theo `:`. Khi số trường không đúng với số biến, biến cuối có quy tắc nhận phần dư và các biến thiếu được gán rỗng; đừng giả định đây là parser đầy đủ cho mọi định dạng.

**IFS không phải bộ phân tích CSV chuẩn:**

```sh
IFS=, read -r name city note <<'DATA'
"Nguyen, Lan",Ha Noi,"ghi chu"
DATA
```

Ở đây dấu phẩy nằm **trong cặp dấu nháy của dữ liệu CSV** vẫn có thể bị `read` coi là dấu phân cách. `read` không hiểu quy tắc quote/escape, xuống dòng nội bộ và các chi tiết CSV. Hãy dùng thư viện CSV khi dữ liệu có cấu trúc.

### 8.2. Đừng nhầm IFS với phạm vi biến trong pipeline

```sh
count=0
printf 'a\nb\n' | while IFS= read -r line; do
    count=$((count + 1))
done
printf 'count=%s\n' "$count"
```

Trong nhiều shell, phần tử pipeline chạy trong **subshell**, nên biến `count` thay đổi trong vòng lặp không được phản ánh ra shell cha. Một số phiên bản/cấu hình Bash có ngoại lệ (như `lastpipe`). Nếu cần biến đếm sau vòng lặp và nguồn là tệp, dùng `done < file`. Nếu nguồn là lệnh tạo dữ liệu, Bash có thể dùng process substitution `done < <(command)`, nhưng cú pháp này không thuộc POSIX sh.

## 9. Command substitution và hiệu ứng loại bỏ newline cuối

`$(command)` thay thế lệnh bằng stdout của lệnh đó. POSIX sh/Bash **loại bỏ các ký tự newline ở cuối** kết quả command substitution, kể cả khi biểu thức nằm trong dấu nháy kép.

```sh
value=$(printf 'a  b\n\n')
printf '[%s]\n' "$value"
```

Kết quả chỉ còn **một đối số** chứa `a  b`. Nếu đổi thành:

```sh
printf '[%s]\n' $value
```

thì word splitting theo IFS mặc định tách tiếp thành `a` và `b`. **Loại bỏ newline cuối** và **word splitting** là hai bước riêng biệt.

Một lỗi nghiêm trọng khi xử lý đường dẫn là thu kết quả `find` vào command substitution:

```sh
# Không an toàn nếu tên tệp có space, tab hoặc newline
for file in $(find . -name '*.log'); do
    printf '<%s>\n' "$file"
done
```

Đầu ra dạng văn bản của `find` bị chia theo IFS và có thể tiếp tục bị pathname expansion. Quoting `"$file"` bên trong vòng lặp **không thể sửa lại ranh giới tệp đã bị phá trước đó**. Không thể lưu byte NUL vào biến shell Bash rồi dùng lại command substitution để phân tách tên tệp an toàn; hãy đọc **luồng NUL trực tiếp** khi cần.

## 10. Mẫu xử lý tên tệp an toàn

### 10.1. Khi đã có mẫu glob: duyệt trực tiếp

```sh
for file in ./*.log; do
    [ -f "$file" ] || continue
    printf 'Đang xử lý: <%s>\n' "$file"
done
```

Mẫu `./*.log` được shell thực hiện **pathname expansion** trực tiếp, tạo từng tên tệp độc lập, kể cả tên chứa dấu cách. Trong vòng lặp, `"$file"` giữ nguyên tên. Phần `[ -f ... ] || continue` bỏ qua mẫu literal nếu glob không khớp trên các shell không tự loại bỏ nó. Mẫu trên không mặc định duyệt đệ quy và thường không gồm tệp ẩn.

### 10.2. Bash: dùng NUL khi danh sách tên tệp đến từ lệnh ngoài

```bash
#!/usr/bin/env bash

while IFS= read -r -d '' file; do
    printf 'Tên tệp: <%s>\n' "$file"
done < <(find ./logs -type f -name '*.log' -print0)
```

`-print0` phân cách từng tên bằng byte NUL thay vì newline. Trên Unix, tên tệp có thể chứa space, tab, newline, dấu nháy và backslash nhưng **không chứa byte NUL**. `read -r -d ''` là cú pháp **Bash** đọc đến NUL; `< <(...)` là process substitution Bash. Đừng chạy đoạn này bằng POSIX sh.

Nếu chỉ cần chuyển tên tệp sang một công cụ xử lý, có thể để `find` tự gom lô:

```sh
find ./logs -type f -name '*.log' -exec grep -l 'ERROR' {} +
```

Hoặc trên hệ có `xargs -0`:

```sh
find ./logs -type f -name '*.log' -print0 |
    xargs -0 grep -l 'ERROR'
```

Cặp `-print0` và `-0` giữ nguyên ranh giới tên tệp khi truyền qua pipe. Với `xargs`, cần kiểm tra phiên bản có chạy chương trình khi đầu vào rỗng hay không; GNU `xargs -r` có thể tránh điều này nhưng không phải cờ của mọi hệ. Các công cụ này cũng giúp gom nhiều tên tệp thành lô phù hợp giới hạn kích thước danh sách đối số của hệ điều hành.

### 10.3. Khi muốn xử lý dữ liệu dòng, không tự tạo danh sách đối số

```sh
# File đầu vào chứa các dòng văn bản, không phải danh sách tên tệp
while IFS= read -r line || [ -n "$line" ]; do
    printf 'Xử lý: <%s>\n' "$line"
done < data.txt
```

Ở đây chương trình đọc tuần tự qua **stdin**. Không cần gom toàn bộ tệp thành biến rồi dùng `for part in $data` — cách đó vừa tách sai whitespace vừa có thể làm tăng kích thước đối số hoặc mất nội dung xuống dòng.

## 11. IFS không kiểm soát mọi loại phân cách

Tên *Internal Field Separator* dễ gây hiểu lầm rằng thay IFS sẽ đổi mọi cách tách trong shell. Trên thực tế:

- **Lệnh gốc:** dấu cách giữa các từ của câu lệnh được parser xử lý, không bị đổi thành dấu `:` chỉ vì có `IFS=:`.
- **Quoting:** dấu nháy quyết định phần nào là dữ liệu và phần nào vẫn được mở rộng; IFS không thay thế quoting.
- **Globbing:** `*.txt` được mở rộng theo mẫu tên tệp, độc lập với cơ chế tách IFS.
- **PATH:** hệ Unix dùng dấu `:` để ngăn thư mục trong PATH theo quy ước riêng, không phụ thuộc giá trị IFS. Windows thường dùng `;`.
- **Pipeline:** `|` nối stdout với stdin, không tự chuyển dữ liệu thành các đối số qua IFS của shell.
- **Chương trình ngoài:** `awk`, `cut`, `sort`, các parser CSV/JSON và ngôn ngữ lập trình có quy tắc phân tích riêng, không tự tuân theo IFS của shell gọi chúng.

Ví dụ `IFS=:` không khiến `grep` tự chia nội dung `a:b:c` thành các trường; nó chỉ ảnh hưởng đến những mở rộng shell thuộc phạm vi word splitting và một số builtin cụ thể.

## 12. So sánh với Fish, PowerShell và CMD

Các quy tắc trên chủ yếu dành cho **POSIX sh và Bash**. Không nên sao chép mặc định hành vi này sang shell khác.

| Shell | Cách tiếp cận đối số/chuỗi | Ví dụ minh họa |
|---|---|---|
| POSIX sh/Bash | Biến không quoted có thể tách theo IFS và tiếp tục glob | `IFS=:; set -- $record` |
| Fish | Có danh sách phần tử; không dùng word splitting POSIX qua IFS | `string split ':' -- "$record"` |
| PowerShell | Biến, mảng, cmdlet và pipeline đối tượng; tách chuỗi tường minh | `$record.Split(':')` |
| CMD | Có khai triển `%VAR%`, `for /f` và cú pháp batch riêng | `for /f "tokens=1,2 delims=:" %%A in (data.txt) do ...` |

Ví dụ **Fish**:

```fish
set record "lan:editor:/home/lan"
set parts (string split ':' -- "$record")
printf '<%s>\n' $parts
```

Ví dụ **PowerShell**:

```powershell
$record = 'lan:editor:/home/lan'
$parts = $record.Split(':')
$parts | ForEach-Object { "<$_>" }
```

PowerShell không tự dùng IFS của Bash khi truyền một biến chuỗi cho cmdlet. Khi gọi chương trình `.exe` bên ngoài PowerShell, cần xét quy tắc truyền tham số native của phiên bản PowerShell và môi trường Windows, không áp logic IFS của Bash.

Trong **CMD**, `for /f` cũng có thể tách token theo các dấu phân cách cấu hình, nhưng quy tắc riêng của CMD không tương đương `IFS= read`. Trong tệp `.bat`/`.cmd`, biến vòng lặp viết `%%A`, còn khi nhập trực tiếp CMD thường viết `%A`.

## 13. Các lỗi phổ biến và cách sửa

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| `cd: too many arguments` | Đường dẫn chứa space từ biến không quoted | Dùng `cd "$dir"` |
| `[: too many arguments` | Biến trong phép kiểm tra `[ ... ]` bị tách | Dùng `[ -n "$value" ]` |
| `for f in $files` xử lý sai tên tệp | Danh sách tệp ghép bằng dấu cách | Duyệt glob trực tiếp, dùng mảng Bash hoặc luồng NUL |
| Chuỗi `*.log` thành nhiều tên tệp | Pathname expansion sau mở rộng không quoted | Dùng `"$pattern"` để giữ chuỗi literal |
| Lệnh `read` mất dấu cách đầu dòng | Quá trình tách theo IFS | Dùng `IFS= read -r line` |
| `read` mất backslash | Không dùng `-r` | Thêm `-r` |
| `for f in $(find ...)` làm hỏng tên tệp | Command substitution rồi word splitting/globbing | `find -exec` hoặc `-print0` và reader NUL |
| IFS phân chia sai chuỗi CSV có dấu nháy | IFS không hiểu CSV quoting/escaping | Dùng thư viện CSV |
| `"$*"` làm mất ranh giới các tham số | Nối tất cả thành một chuỗi | Dùng `"$@"` |
| Lệnh tiếp theo thay đổi kết quả bất ngờ | Đổi IFS ở phạm vi rộng | Đổi IFS trong subshell hoặc phạm vi hẹp |

### Cảnh giác khi ghép chuỗi lệnh

```sh
target='file one.txt; echo NOT_A_COMMAND'
printf '%s\n' "$target"
```

Dấu `;` nằm trong **giá trị dữ liệu** `"$target"` không tự biến thành dấu ngắt lệnh. Dùng quoting để giữ dữ liệu là dữ liệu. Nếu ghép dữ liệu vào chuỗi rồi gọi `eval` hoặc `sh -c`, dữ liệu có thể bị **phân tích lại thành mã lệnh**. Không dùng `eval` để khắc phục lỗi tách từ; hãy truyền tham số bằng `"$@"`, mảng Bash, stdin hoặc giao diện dữ liệu đúng chuẩn.

## 14. Thực hành có đáp án

### Bài A — Từ một biến thành bao nhiêu đối số?

```sh
(
    unset IFS
    message='  an   binh  '
    set -- $message
    printf 'A=%s\n' "$#"

    set -- "$message"
    printf 'B=%s\n' "$#"
    printf 'Nội dung B=<%s>\n' "$1"
)
```

**Đáp án:** `A=2` vì word splitting theo IFS mặc định; `B=1` vì quoted expansion giữ nguyên cả khoảng trắng đầu/cuối và ba dấu cách giữa hai từ.

### Bài B — Thử IFS là dấu hai chấm

```sh
(
    IFS=:
    value='red:green:blue'
    set -- $value
    printf 'Số trường=%s\n' "$#"
    printf '[%s]\n' "$@"
)
```

**Đáp án:** Ba trường `red`, `green`, `blue`. Nếu đổi `set -- $value` thành `set -- "$value"` thì chỉ còn **một** trường chứa toàn bộ chuỗi.

### Bài C — Bảo toàn whitespace và backslash của dòng

```sh
printf '  line one  \npath\\to\\file\n' > lines.txt

while IFS= read -r line || [ -n "$line" ]; do
    printf 'Đọc=<%s>\n' "$line"
done < lines.txt
```

**Đáp án:** Dòng đầu vẫn có hai dấu cách ở đầu/cuối; dòng hai giữ nguyên các backslash. Thử bỏ `IFS=` hoặc `-r` rồi so sánh đầu ra.

### Bài D — Chọn cách duyệt danh sách tệp

Thư mục `logs` có tên `a.log`, `b report.log` và một tên chứa newline. Cách nào không làm hỏng ranh giới tên?

1. `for f in $(find logs -name '*.log')`.
2. `find logs -type f -name '*.log' -exec grep -l 'ERROR' {} +`.
3. `for f in $files` khi biến `files` chứa các tên ngăn bằng dấu cách.

**Đáp án:** **Cách 2** truyền mỗi đường dẫn thành đối số riêng. Nếu cần thực hiện nhiều lệnh với từng tệp trong Bash, dùng vòng `while IFS= read -r -d ''` đọc đầu ra `find -print0` như mục 10.2.

## 15. Tự kiểm tra trước khi tự động hóa

Trước khi mở rộng một biến trong shell, hãy xác định:

1. Biến biểu diễn **một chuỗi** hay **danh sách các phần tử**?
2. Bạn muốn giữ nguyên chuỗi hay **chủ động tách** nó thành nhiều đối số?
3. Có dấu cách, tab, newline, dấu nháy, glob `*` hay tên tệp bắt đầu bằng `-` không?
4. Mẫu tách có phải định dạng được kiểm soát hay thực ra là CSV/JSON cần parser riêng?
5. Bạn đang chạy POSIX sh, Bash, Fish, PowerShell hay CMD?

Quy tắc thực hành: **quote những phép mở rộng mang dữ liệu** (ví dụ `"$file"`), **dùng `"$@"` để chuyển tiếp các đối số có sẵn**, và chỉ chủ động dùng word splitting không quoted khi hiểu đầy đủ IFS, globbing và quy ước dữ liệu. Với danh sách đường dẫn động, sử dụng các cơ chế giữ ranh giới như glob, mảng Bash hoặc NUL.

### Tài liệu kỹ thuật tra cứu thêm

- [GNU Bash Manual — Word Splitting](https://www.gnu.org/software/bash/manual/html_node/Word-Splitting.html).
- [GNU Bash Manual — Shell Expansions](https://www.gnu.org/software/bash/manual/html_node/Shell-Expansions.html).
- [GNU Bash Manual — Special Parameters](https://www.gnu.org/software/bash/manual/html_node/Special-Parameters.html).
- [POSIX Shell Command Language — Field Splitting](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
