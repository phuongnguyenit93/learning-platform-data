# Vì sao cách escape của một shell không áp dụng cho mọi shell

## 1. Một chuỗi ký tự, nhiều cách diễn giải

Khi viết câu lệnh, ta cần phân biệt **nội dung dữ liệu muốn truyền** với **cú pháp mà shell dùng để điều khiển cách chạy lệnh**. Dấu cách, nháy đơn, nháy kép, dấu đô la, gạch chéo ngược, dấu mũ hay dấu nháy ngược có thể là dữ liệu bình thường trong ngữ cảnh này nhưng là ký tự điều khiển trong ngữ cảnh khác. Vì mỗi shell có bộ quy tắc phân tích riêng, không tồn tại một công thức escape dùng đúng cho mọi shell.

Ví dụ, ba dòng dưới đây đều hướng đến việc giữ một chuỗi có dấu cách thành **một đối số**, nhưng cú pháp thuộc về những môi trường khác nhau:

```bash
# Bash
printf '<%s>\n' 'bao cao.txt'
```

```powershell
# PowerShell
Write-Output 'bao cao.txt'
```

```bat
rem cmd.exe tren Windows: dấu nháy kép thường được dùng để nhóm đường dẫn
echo "bao cao.txt"
```

Chúng không hoàn toàn đồng nghĩa: Bash `printf` áp dụng chuỗi định dạng, PowerShell `Write-Output` ghi đối tượng vào success stream, còn `echo` trong `cmd.exe` là lệnh nội bộ và dấu nháy kép có thể được giữ trong văn bản in. Mục tiêu không phải ghi nhớ một “bản dịch ký tự”, mà là hiểu **shell nào đang phân tích, chuỗi đang nằm trong loại quote nào, và dữ liệu sẽ được chuyển thành đối số ra sao**.

Bài này thuộc chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung kết nối việc dùng shell, quoting, đường dẫn, biến môi trường, luồng vào/ra, pipeline, mã thoát và viết script Bash/PowerShell an toàn, dễ kiểm tra; đồng thời giới thiệu những điểm cần biết khi lệnh đi qua `cmd.exe` trên Windows.

## 2. Trước khi escape, phải biết mình muốn bảo vệ điều gì

Một chuỗi như `report 2026 (final).txt` có thể xuất hiện ở nhiều vị trí:

| Ngữ cảnh | Điều có thể xảy ra | Mục tiêu |
| --- | --- | --- |
| Một đối số đường dẫn | Dấu cách bị tách thành nhiều từ; dấu ngoặc mang ý nghĩa cú pháp | Truyền toàn bộ tên tệp như **một đối số** |
| Trong chuỗi có biến | `$HOME` hoặc `$env:HOME` được mở rộng thành giá trị | Chọn rõ muốn **giữ nguyên ký tự** hay **lấy giá trị biến** |
| Trong biểu thức lệnh | `&`, dấu pipe và `;` có thể nối lệnh, chạy nền hoặc tạo pipeline | Không để dữ liệu vô tình trở thành **cú pháp điều khiển** |
| Trong biểu thức chính quy | `.`, `*`, `[`, `]` có ý nghĩa của regex | Escape theo **ngôn ngữ regex**, không chỉ theo shell |
| Trong JSON, YAML hoặc URL | Dấu nháy, gạch chéo ngược, dấu phần trăm có quy tắc riêng | Encode theo **định dạng dữ liệu đích** |
| Qua hai shell liên tiếp | Chuỗi bị phân tích ở phía gọi và phân tích tiếp ở phía nhận | Xác định **từng lớp diễn giải** |

Một tên tệp được quote đúng trong shell vẫn có thể bị ứng dụng hiểu là **tùy chọn** nếu nó bắt đầu bằng dấu `-`. Ngược lại, một regex đúng về cú pháp regex vẫn có thể bị shell biến đổi trước khi tới chương trình nhận. Do vậy, **quy tắc escape luôn phụ thuộc cả ngữ cảnh**.

### 2.1. Ba khái niệm không nên gộp làm một

- **Quoting (trích dẫn):** dùng dấu nháy để xác định ranh giới chuỗi và kiểm soát một số phép mở rộng.
- **Escaping:** dùng ký tự/chuỗi đặc biệt để loại bỏ ý nghĩa cú pháp của ký tự khác trong ngữ cảnh cụ thể.
- **Encoding:** biến dữ liệu sang biểu diễn của một định dạng hoặc giao thức, như JSON escaping hoặc URL percent-encoding.

Ví dụ, quote một đường dẫn khi gọi lệnh **không thay thế** bước escape chuỗi nếu ta còn nhúng chính đường dẫn ấy vào một tài liệu JSON. Với dữ liệu JSON, cách đúng thường là dùng bộ tuần tự hóa JSON thay vì tự nối dấu nháy và dấu gạch chéo ngược.

## 3. Bash: gạch chéo ngược, nháy đơn và nháy kép

### 3.1. Không quote: shell xử lý nhiều lớp mở rộng

Xét trong Bash:

```bash
file='bao cao.txt'
printf 'Co quote: <%s>\n' "$file"
printf 'Khong quote: <%s>\n' $file
```

Ở dòng đầu, `"$file"` giữ chuỗi `bao cao.txt` thành một đối số. Ở dòng sau, kết quả mở rộng `$file` không quote có thể chịu **word splitting** nên `printf` nhận hai đối số `bao` và `cao.txt`, dẫn đến hai dòng kết quả. Nếu có ký tự glob như `*` hoặc `?`, filename expansion còn có thể tiếp tục biến dữ liệu thành các tên tệp.

**Quy tắc thực hành Bash:** khi muốn truyền giá trị một biến dưới dạng **một đối số dữ liệu**, hãy dùng `"$variable"`; đừng bỏ quote chỉ vì giá trị hiện tại chưa có dấu cách.

### 3.2. Gạch chéo ngược bên ngoài quote

Trong Bash, `\` có thể loại ý nghĩa đặc biệt của ký tự ngay sau nó khi nằm ngoài các dạng quote:

```bash
printf '<%s>\n' bao\ cao.txt
printf '<%s>\n' 'bao cao.txt'
```

Hai cách này cùng cho một đối số `bao cao.txt`. Tuy nhiên, **cách dùng `\` này không tự áp dụng cho PowerShell**; trong PowerShell, `\` thường là ký tự bình thường hoặc dấu phân cách đường dẫn.

Dấu gạch chéo ngược ở cuối dòng trong Bash có thể nối dòng nếu ngay sau nó là ký tự xuống dòng:

```bash
printf '%s\n' \
  'Noi dung'
```

Ký tự `\` phải đứng ngay trước newline; nếu có khoảng trắng sau `\`, hành vi thay đổi. Đây là lý do nên thận trọng khi sao chép đoạn lệnh đa dòng giữa các shell.

### 3.3. Nháy đơn Bash: giữ nguyên nội dung

Trong Bash, `'...'` giữ các ký tự bên trong gần như nguyên văn:

```bash
name='Lan'
printf '%s\n' 'Xin chao $name'
# Xin chao $name
```

Nháy đơn **không tự chứa được một nháy đơn khác** bằng cách đặt gạch chéo ngược ở bên trong:

```bash
# Cách biểu diễn an toàn trong Bash bằng cách ghép các đoạn liền nhau:
printf '%s\n' 'can'\''t'
# can't
```

Diễn giải `'can'\''t'`: phần `'can'` được quote đơn, tiếp theo `\'` biểu diễn nháy đơn ngoài quote, và phần `'t'` tiếp tục được quote đơn. Các đoạn nằm kề nhau trở thành **một từ lệnh**.

Một chuỗi trông giống như `'can\'t'` không phải giải pháp: dấu `\` bên trong nháy đơn Bash là ký tự thường, nên nháy đơn tiếp theo vẫn kết thúc chuỗi.

### 3.4. Nháy kép Bash: vẫn mở rộng biến và command substitution

Trong Bash, `"..."` thường cho phép parameter expansion `$name`, command substitution `$(...)` và arithmetic expansion `$((...))`, đồng thời ngăn word splitting và pathname expansion trên kết quả mở rộng:

```bash
name='Lan'
printf '%s\n' "Xin chao $name"
# Xin chao Lan
```

Trong dấu nháy kép Bash, gạch chéo ngược **không biến mọi tổ hợp thành escape**. Nó có ý nghĩa đặc biệt trước một số ký tự như `$`, `"`, `\`, dấu nháy ngược và newline:

```bash
name='Lan'
printf '%s\n' "Gia tri: \$name"
# Gia tri: $name
printf '%s\n' "Dau nhay: \""
# Dau nhay: "
```

Ví dụ, `"\n"` trong Bash **không mặc nhiên trở thành newline**. Nếu muốn in newline bằng `printf`, đó là quy tắc của **chuỗi định dạng printf**:

```bash
printf 'Dong 1\nDong 2\n'
```

Không nhầm escape của Bash dùng để **phân tích lệnh** với các escape mà một lệnh hoặc định dạng dữ liệu hỗ trợ.

### 3.5. Chuỗi ANSI-C của Bash không phải cú pháp phổ quát

Bash hỗ trợ chuỗi kiểu `$'...'`, có xử lý một số escape dạng ANSI-C:

```bash
printf '%s' $'Dong 1\nDong 2\n'
```

Đây là **tính năng của Bash và một số shell khác**, không phải cú pháp tương thích chung cho mọi `/bin/sh` hay PowerShell. Nếu mục tiêu là sinh văn bản có dòng mới trong script shell POSIX, `printf` thường là lựa chọn dễ kiểm soát hơn.

## 4. PowerShell: dấu nháy ngược, chuỗi và biểu thức

### 4.1. Gạch chéo ngược không phải escape ký tự chuỗi

PowerShell sử dụng **dấu nháy ngược (backtick)** làm ký tự escape trong nhiều ngữ cảnh, không dùng dấu `\` theo kiểu Bash:

```powershell
$name = 'Lan'
Write-Output "Xin chao $name"
Write-Output "Gia tri: `$name"
```

Ở đoạn mã trên, ký tự đặt ngay trước `$name` trong câu `Write-Output` thứ hai là **backtick PowerShell**, khiến `$name` được giữ như chữ. Kết quả lần lượt là `Xin chao Lan` và `Gia tri: $name`.

Ví dụ PowerShell cho ký tự xuống dòng:

```powershell
Write-Output "Dong 1`nDong 2"
```

Trong một chuỗi kép PowerShell, **backtick theo sau bởi chữ n** là escape tạo newline. Đây là khác biệt trực tiếp với Bash, nơi `\n` bên trong dấu nháy kép không có ý nghĩa tương tự; Bash dùng chuỗi định dạng của `printf` hoặc một kiểu biểu diễn khác.

**Lưu ý quan trọng về cú pháp:** dấu backtick trong các khối mã PowerShell là ký tự thực sự của ngôn ngữ PowerShell, không phải dấu gạch chéo ngược của Bash hay một ký hiệu thay thế để trình bày.

### 4.2. Nháy đơn PowerShell và cách viết nháy đơn bên trong

PowerShell có chuỗi nháy đơn mang tính literal:

```powershell
$name = 'Lan'
Write-Output 'Xin chao $name'
# Xin chao $name

Write-Output 'can''t'
# can't
```

Khác Bash, trong chuỗi nháy đơn PowerShell, **hai nháy đơn liên tiếp** `''` biểu diễn một dấu nháy đơn dữ liệu. Không chuyển nguyên `'can'\''t'` từ Bash sang PowerShell và kỳ vọng cho kết quả giống nhau.

### 4.3. Nháy kép PowerShell và subexpression

Trong PowerShell, chuỗi kép mở rộng các biến như `$name`. Nếu cần lấy thuộc tính đối tượng hoặc tính một biểu thức phức tạp, dùng `$(...)`:

```powershell
$person = [pscustomobject]@{ Name = 'Lan'; Age = 20 }
Write-Output "Ten: $($person.Name); tuoi: $($person.Age)"
```

Đây là **subexpression của PowerShell**, không phải cơ chế command substitution trong subshell như `$(...)` của Bash. Trông giống ký tự chưa có nghĩa là có cùng hành vi về tiến trình, phạm vi biến hay đầu ra.

Để ghi literal ký tự đô la trong chuỗi kép PowerShell:

```powershell
Write-Output "Day la ky tu do la: `$"
```

### 4.4. Dòng tiếp nối trong PowerShell

PowerShell cũng có thể dùng dấu backtick ở cuối dòng để nối lệnh, nhưng rất dễ lỗi khi có khoảng trắng sau backtick hoặc khi sao chép code. Thường nên tận dụng ngữ cảnh cú pháp cho phép xuống dòng (sau `|`, sau dấu phẩy trong cấu trúc thích hợp hoặc trong nhóm ngoặc) thay vì phụ thuộc vào ký tự tiếp nối:

```powershell
Get-Process |
    Select-Object ProcessName, Id
```

Không thay backtick bằng `\` chỉ vì quen với cách xuống dòng trong Bash.

## 5. cmd.exe: dấu mũ và phần trăm có quy tắc khác

Trên Windows, `cmd.exe` là shell khác với PowerShell. Trong nhiều ngữ cảnh lệnh `cmd.exe`, ký tự **`^`** được dùng để escape một số ký tự đặc biệt; còn **`%NAME%`** là cú pháp mở rộng biến môi trường thông dụng.

Ví dụ trong cửa sổ `cmd.exe` tương tác:

```bat
echo A ^& B
echo %USERNAME%
```

Lệnh đầu in ký tự `&` như dữ liệu thay vì dùng nó làm dấu phân cách hai lệnh. Lệnh thứ hai dùng cú pháp phần trăm để lấy giá trị biến môi trường `USERNAME`.

So sánh với PowerShell:

```powershell
Write-Output 'A & B'
Write-Output $env:USERNAME
```

Không chuyển cú pháp `%USERNAME%` hay `^&` vào PowerShell như một cách escape chung. Trong PowerShell, `&` còn là **call operator** để thực thi lệnh/đường dẫn được chỉ định, còn `^` không phải dấu escape tổng quát tương đương dấu backtick.

### 5.1. Sự khác biệt giữa prompt cmd.exe và tệp batch

Trong batch, cách biểu diễn ký tự `%` còn tùy ngữ cảnh. Ví dụ biến lặp trong vòng `for` được viết bằng một dấu phần trăm tại prompt nhưng thường dùng **hai dấu phần trăm** trong tệp `.bat`/`.cmd`:

```bat
rem Ví dụ đặt trong tệp .bat:
for %%F in (*.txt) do echo %%F
```

Không sao chép nguyên mẫu `for %%F` sang prompt tương tác rồi mặc định nó sẽ hoạt động giống nhau. Ngay trong cùng một shell, **ngữ cảnh nhập lệnh** cũng quan trọng.

### 5.2. Delayed expansion và dấu chấm than

`cmd.exe` có tính năng *delayed environment variable expansion*, thường dùng cú pháp `!NAME!` khi được bật. Vì vậy một chuỗi có dấu chấm than có thể chịu biến đổi khác khi chạy trong script bật delayed expansion so với khi chạy ở ngữ cảnh không bật.

Trong Bash tương tác, dấu chấm than lại có thể liên quan đến **history expansion** nếu tính năng ấy được bật; trong nhiều script Bash không tương tác, history expansion không được bật mặc định. Không thể giải quyết hai trường hợp bằng cách đặt một ký tự escape chung cho dấu `!`.

### 5.3. Dấu nháy kép trong cmd.exe không giống Bash

`cmd.exe` có quy tắc riêng khi phân tích chuỗi, dấu `^`, dấu `%`, các dấu phân cách và các lệnh nội bộ. Dấu nháy đơn thường **không** đóng vai trò quote chuỗi phổ quát như trong Bash hay PowerShell. Dấu nháy kép có thể nhóm đường dẫn có khoảng trắng, nhưng **không đảm bảo mọi ký tự đặc biệt bên trong đều trở thành dữ liệu nguyên văn**.

Khi truyền đối số đến chương trình native trên Windows, còn phải xét quy tắc phân tích command line của chương trình đích. Vì thế không nên xây dựng bộ quy tắc escape tùy tiện rồi cho rằng nó đủ dùng cho mọi tệp `.exe`.

## 6. Bảng đối chiếu nhanh: cùng ký tự, khác ý nghĩa

| Ký tự hoặc mẫu | Bash | PowerShell | cmd.exe |
| --- | --- | --- | --- |
| `'...'` | Quote đơn, gần như giữ nguyên nội dung | Quote đơn, có thể gấp đôi `''` để biểu diễn một dấu nháy | Không phải cơ chế quote chung như hai shell kia |
| `"..."` | Vẫn mở rộng biến, `$(...)`; bảo toàn nhiều ranh giới từ | Vẫn mở rộng biến, `$()` | Dùng để nhóm một số đối số; xử lý metacharacter có quy tắc khác |
| `\` | Có thể escape ký tự kế tiếp ngoài quote | Thường không phải escape của chuỗi | Không phải dấu escape tổng quát của cmd |
| Backtick (dấu nháy ngược) | Có thể dùng cho command substitution kiểu cũ; nên ưu tiên `$(...)` | Ký tự escape trong nhiều ngữ cảnh | Không phải escape tổng quát |
| `^` | Không phải escape thông dụng của Bash | Không phải escape thông dụng của PowerShell | Thường là escape ký tự đặc biệt của cmd |
| `$name` | Mở rộng biến shell | Mở rộng biến PowerShell | Không phải cú pháp biến môi trường thông dụng |
| `%NAME%` | Không phải cú pháp mở rộng biến Bash | Không phải cú pháp `$env:NAME` | Cú pháp mở rộng biến môi trường |
| `!NAME!` | Có thể liên quan history expansion, không phải biến môi trường | Không phải cú pháp biến môi trường thông thường | Delayed expansion khi được bật |
| `&` | Toán tử chạy danh sách bất đồng bộ trong vị trí cú pháp phù hợp | Call operator trong vị trí gọi lệnh | Có thể phân tách các lệnh |
| Dấu pipe | Pipeline dữ liệu theo byte/văn bản thông thường | Pipeline đối tượng giữa nhiều cmdlet | Pipeline theo cơ chế cmd |

Bảng này chỉ là **bản đồ định hướng**, không phải bộ quy tắc thay thế mọi tài liệu cú pháp. Ý nghĩa còn thay đổi theo việc ký tự đang ở **ngoài quote, trong quote, trong here-document, trong batch, trong một lớp lệnh lồng nhau hoặc trong đối số chương trình khác**.

## 7. Vấn đề không dừng ở shell: chương trình còn có cách phân tích đối số

### 7.1. Từ dòng lệnh đến danh sách đối số

Trên hệ Unix, shell thông thường xây dựng một **danh sách đối số** rồi gọi chương trình qua cơ chế như `execve`. Mỗi phần tử của danh sách đã có ranh giới riêng; chương trình không cần tự suy từ dấu cách đâu là một đối số.

```bash
file='bao cao 2026.txt'
printf 'Mot doi so: <%s>\n' "$file"
```

Trên Windows, cơ chế tạo tiến trình native thường chuyển một **chuỗi command line** đến chương trình, rồi runtime hoặc chương trình tự phân tích thành đối số. Một số runtime có quy tắc đặc biệt cho cặp dấu nháy và gạch chéo ngược; chương trình khác có thể phân tích khác.

PowerShell cố gắng truyền các đối số theo ngữ nghĩa của PowerShell; chi tiết truyền đối số đến **native commands** có thể khác nhau giữa Windows PowerShell 5.1, PowerShell 7+ và cấu hình `$PSNativeCommandArgumentPassing` ở các bản mới. Vì vậy không nên suy rằng một ví dụ escape thử trong một phiên bản sẽ luôn đúng cho mọi chương trình Windows.

### 7.2. Đường dẫn Windows chứa gạch chéo ngược

Trong PowerShell, đường dẫn:

```powershell
$file = 'C:\Work Files\report.txt'
Write-Output $file
```

là một chuỗi đường dẫn thông thường. Trái lại, nếu chép đúng chuỗi `C:\Work Files\report.txt` vào Bash mà không quote, Bash có thể coi dấu `\` là escape và tách theo khoảng trắng. Nếu thực sự cần truyền một đường dẫn chứa `\` qua Bash, phải phân biệt **dữ liệu đường dẫn** với cú pháp của shell đang nhận.

Trên Linux/macOS, dấu `\` không phải dấu phân cách thư mục phổ quát như trên Windows. Escape đúng cho một shell không biến đường dẫn Windows thành đường dẫn Unix hợp lệ.

### 7.3. Đường dẫn đúng vẫn có thể bị hiểu là tùy chọn

Giả sử một tệp được đặt tên `-draft.txt`. Quoting trong Bash giữ nguyên tên thành một đối số nhưng một số chương trình vẫn có thể hiểu nó như **option**, vì ký tự đầu là `-`:

```bash
file='-draft.txt'
# Khi công cụ hỗ trợ dấu kết thúc option:
# some_tool -- "$file"
```

Ký hiệu `--` là quy ước kết thúc tùy chọn của **nhiều** công cụ, không phải đảm bảo cho mọi chương trình hoặc mọi cmdlet. Để đọc tệp từ CWD bằng công cụ phù hợp, đường dẫn `./-draft.txt` cũng làm rõ rằng đây là đường dẫn, không phải tên option đơn thuần.

Vì vậy, **quote an toàn là điều kiện cần, chưa chắc là điều kiện đủ**: còn phải hiểu giao diện tham số của chương trình đích.

## 8. Nhiều lớp shell: escape tại đâu, rồi còn lớp nào nữa?

Một lệnh có thể đi qua hai hay nhiều bộ phân tích:

```text
Terminal / shell gọi lệnh
           |
           v
Shell con hoặc chương trình trung gian
           |
           v
Shell phía xa, trình phân tích CLI hoặc định dạng dữ liệu
```

Mỗi lớp có thể tiêu thụ hoặc giữ lại ký tự trích dẫn. Một dấu quote có thể chỉ phục vụ **shell ngoài** và không còn xuất hiện khi chuỗi tới **shell trong**.

### 8.1. Bash gọi Bash: truyền dữ liệu như đối số

Ví dụ đúng về truyền một giá trị chứa dấu cách sang Bash con:

```bash
name='Lan Anh'
bash -c 'printf "Nhan duoc: <%s>\n" "$1"' _ "$name"
```

Giải thích:

1. Bash ngoài dùng nháy đơn để giữ nguyên **chuỗi mã** truyền cho `bash -c`.
2. Giá trị biến `name` được truyền riêng làm một đối số nhờ `"$name"`.
3. Trong Bash con, `_` nhận vai trò `$0` còn giá trị của `name` là `$1`.
4. Bash con quote `"$1"` nên `Lan Anh` vẫn là **một đối số** của `printf`.

Đây là mẫu dễ kiểm soát hơn việc **nối dữ liệu vào mã shell**:

```bash
# Không nên xây dựng mã để shell phân tích lại bằng cách nối dữ liệu:
# bash -c "printf '%s\n' $name"
```

Đặc biệt không đưa dữ liệu từ người dùng, tệp cấu hình hoặc đầu ra chương trình khác vào chuỗi mã `bash -c` nếu có thể truyền qua **đối số hoặc stdin**. Việc “escape lần nữa” bằng các phép nối chuỗi thường mong manh và dễ thành lỗi thực thi không mong muốn.

### 8.2. Gọi cmd.exe từ PowerShell là hai ngôn ngữ liên tiếp

Ví dụ minh họa trên Windows:

```powershell
# PowerShell truyền chuỗi lệnh cho cmd.exe:
cmd.exe /c 'echo %USERNAME%'
```

Nháy đơn ở đây được **PowerShell** dùng để truyền literal `echo %USERNAME%`; sau đó `cmd.exe` mới diễn giải `%USERNAME%`. Trong PowerShell thuần, nếu muốn đọc cùng biến môi trường thì dùng `$env:USERNAME`, không dùng cú pháp phần trăm.

Nếu chuỗi lệnh còn chứa `&`, `|`, `^`, dấu nháy hoặc dữ liệu không tin cậy, số lớp diễn giải sẽ tăng. **Không coi `cmd.exe /c` là giải pháp mặc định** để chạy chương trình native từ PowerShell; ưu tiên gọi chương trình trực tiếp bằng toán tử `&` và truyền từng đối số.

### 8.3. Chạy lệnh qua SSH

Với một lệnh dạng:

```bash
# Minh họa cú pháp, không cần thực thi nếu không có máy đích:
# ssh user@host 'printf "%s\n" "$HOME"'
```

Bash phía máy gọi bảo toàn đoạn trong nháy đơn, sau đó cơ chế SSH truyền một chuỗi lệnh cho môi trường phía xa xử lý. **Shell ở máy từ xa không nhất thiết là Bash**, và cách SSH/server khởi chạy lệnh còn tùy cấu hình.

Với tác vụ phức tạp, nên chuyển một script đã kiểm soát, dùng cơ chế truyền dữ liệu/đối số rõ ràng hoặc API phù hợp, thay vì nối nhiều lớp quote để nhét dữ liệu động vào một chuỗi lệnh từ xa.

## 9. Here-document, here-string và các định dạng dữ liệu

### 9.1. Bash here-document: quote delimiter để giữ literal

Trong Bash, heredoc có delimiter được quote thường **không mở rộng biến hoặc command substitution trong nội dung**:

```bash
name='Lan'
cat <<'EOF'
Gia tri duoc viet nguyen van: $name
EOF
```

Nếu delimiter không quote, shell có thể thực hiện các phép mở rộng tương ứng:

```bash
name='Lan'
cat <<EOF
Gia tri da mo rong: $name
EOF
```

Không nhầm hành vi này với PowerShell: PowerShell dùng **here-string** chứ không dùng cú pháp `<<'EOF'` giống Bash.

### 9.2. PowerShell here-string: quote đơn và quote kép

```powershell
$name = 'Lan'
$literal = @'
Gia tri duoc viet nguyen van: $name
'@
$expanded = @"
Gia tri da mo rong: $name
"@
Write-Output $literal
Write-Output $expanded
```

Here-string nháy đơn giữ literal, here-string nháy kép mở rộng biến. Dấu mở/đóng here-string có quy tắc xuống dòng riêng của PowerShell; không sao chép cú pháp heredoc Bash sang đó.

### 9.3. Shell escaping không phải JSON escaping

Giả sử cần tạo JSON có nội dung `C:\Work Files\report.txt`. Trong JSON, **gạch chéo ngược phải được mã hóa theo quy tắc JSON**, còn dấu quote cũng thuộc cú pháp JSON. Chỉ dùng quote của Bash hay PowerShell **không đảm bảo** sinh JSON hợp lệ.

PowerShell có công cụ tuần tự hóa đối tượng:

```powershell
$record = [pscustomobject]@{
    File = 'C:\Work Files\report.txt'
    Message = 'Xin chao'
}
$record | ConvertTo-Json
```

Với Bash, cách tốt thường là dùng công cụ hỗ trợ định dạng đích (ví dụ bộ tuần tự hóa của ngôn ngữ xử lý dữ liệu) thay vì tự ghép chuỗi JSON bằng `echo`. Đây cũng là lý do quy tắc escape cho regex, SQL, HTML, URL hoặc YAML **không thể thay thế nhau**.

## 10. Truyền dữ liệu an toàn: ưu tiên cấu trúc hơn ghép lệnh

### 10.1. Trong Bash: dùng mảng để giữ ranh giới đối số

```bash
input_file='bao cao 2026.txt'
output_file='ket qua 2026.txt'

args=(--input "$input_file" --output "$output_file")
printf 'Doi so: <%s>\n' "${args[@]}"
```

Mảng Bash lưu từng đối số độc lập. Khi gọi chương trình thực tế:

```bash
# Ví dụ cú pháp — chỉ chạy với chương trình đã xác minh:
# /opt/trusted/bin/report-tool "${args[@]}"
```

Việc quote `"${args[@]}"` giữ nguyên số phần tử và ranh giới từng đối số. Không dùng `$args` hoặc `"${args[*]}"` khi cần truyền nhiều phần tử riêng biệt.

### 10.2. Trong PowerShell: gọi chương trình bằng đường dẫn và đối số riêng

```powershell
$inputFile = 'bao cao 2026.txt'
$outputFile = 'ket qua 2026.txt'
$arguments = @('--input', $inputFile, '--output', $outputFile)

# Ví dụ cú pháp, chỉ bỏ comment nếu có công cụ đáng tin:
# $exe = 'C:\Tools\report-tool.exe'
# & $exe @arguments
```

Toán tử gọi `&` và splatting mảng `@arguments` giúp tách tên chương trình với các giá trị tham số. Khi gọi một chương trình native cụ thể, vẫn cần kiểm tra phiên bản PowerShell và cách chương trình Windows phân tích đối số; không tự giả định mọi trường hợp có dấu nháy và gạch chéo ngược đều giống nhau.

### 10.3. Khi nào nên dùng stdin hoặc file dữ liệu?

Nếu dữ liệu dài, chứa nhiều dấu nháy, xuống dòng hoặc một cấu trúc phức tạp, việc nhét tất cả vào một chuỗi shell dễ tạo thêm lớp escape. Thay vào đó, nếu chương trình đích hỗ trợ:

- Truyền nội dung qua **stdin** hoặc pipeline dữ liệu.
- Chuyển dữ liệu bằng một **file cấu hình** đúng định dạng, được tạo bằng bộ tuần tự hóa phù hợp.
- Dùng **đối số có ranh giới riêng** thay vì nối chúng thành chuỗi mã chạy bằng `bash -c`, `sh -c` hay `cmd /c`.

Trong PowerShell, pipeline giữa các cmdlet thường truyền **đối tượng**, còn trong Bash pipeline thường truyền dữ liệu byte/văn bản. Sự khác biệt này cũng ảnh hưởng cách xử lý chuỗi, quote và truyền tham số.

## 11. Lỗi thường gặp khi mang cú pháp từ shell này sang shell khác

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| PowerShell in ra `\` hoặc không escape được `$` | Dùng gạch chéo ngược kiểu Bash | Dùng quote đơn để giữ literal hoặc backtick PowerShell trong ngữ cảnh cần thiết |
| Dùng tổ hợp backtick + n của PowerShell trong Bash | Bash không có quy tắc escape tương tự; backtick ngoài quote còn có thể bắt đầu command substitution | Dùng định dạng `printf` hoặc cú pháp Bash phù hợp |
| PowerShell hiển thị sai dấu nháy đơn | Dùng mẫu `'can'\''t'` từ Bash | Trong chuỗi nháy đơn PowerShell dùng `'can''t'` |
| `cmd.exe` không hiểu `$env:PATH` | Đang dùng cú pháp biến PowerShell | Trong cmd dùng `%PATH%`; trong PowerShell dùng `$env:PATH` |
| Lệnh batch có `%%F` không chạy giống ở prompt | Khác ngữ cảnh .bat và cmd tương tác | Viết cú pháp `for` phù hợp ngữ cảnh |
| Biến Bash có dấu cách bị tách | Mở rộng `$name` không quote | Dùng `"$name"` hoặc mảng cho nhiều đối số |
| Đường dẫn Windows bị biến dạng khi dùng Bash | Gạch chéo ngược bị Bash dùng như ký tự escape | Bảo toàn nội dung bằng quote và xác định loại đường dẫn của môi trường |
| Chuỗi qua `bash -c` không còn như mong muốn | Dữ liệu bị diễn giải thêm ở shell con | Truyền dữ liệu qua `"$1"` và các đối số riêng |
| JSON sinh bằng `echo` không hợp lệ | Quy tắc quote shell không phải JSON escape | Dùng bộ tuần tự hóa JSON |
| Cùng câu gọi native cho kết quả khác trên máy khác | Khác phiên bản PowerShell, runtime hoặc chương trình đích | Xác minh ranh giới đối số ở đúng môi trường triển khai |

### Quy trình chẩn đoán theo lớp

Khi lệnh có ký tự đặc biệt không chạy đúng, hãy trả lời tuần tự:

1. **Shell hiện tại là gì?** Bash, `sh`, PowerShell 5.1/7+ hay `cmd.exe`?
2. **Chuỗi đang nằm ở đâu?** Ngoài quote, trong quote đơn/kép, heredoc, here-string hoặc lệnh được gọi lại bằng một shell khác?
3. **Muốn kết quả nào?** Một đối số chứa dữ liệu, nhiều đối số, một phép mở rộng biến, hay một biểu thức điều khiển shell?
4. **Ai phân tích tiếp?** Chương trình native, regex engine, JSON parser, cmd.exe, Bash con hay shell từ xa?
5. **Có thể tránh ghép chuỗi mã không?** Dùng mảng, truyền đối số riêng, đường dẫn tuyệt đối, stdin hoặc file dữ liệu phù hợp.

Muốn quan sát cách Bash biểu diễn một đối số, có thể dùng tính năng **Bash-specific** `printf '%q\n' "$value"` để hiển thị cách quote lại cho Bash. Kết quả đó **không** phải là chuỗi escape chung cho PowerShell, cmd.exe, JSON hay URL.

## 12. Bài tập dự đoán kết quả

### Bài tập A — Giữ nguyên dấu đô la

Trong Bash:

```bash
name='Lan'
printf '%s\n' '$name'
printf '%s\n' "$name"
```

**Đáp án:** lần lượt in `$name` và `Lan`. Nháy đơn giữ literal, nháy kép cho phép mở rộng biến.

Trong PowerShell:

```powershell
$name = 'Lan'
Write-Output '$name'
Write-Output "$name"
```

**Đáp án:** cũng lần lượt là `$name` và `Lan`, nhưng không có nghĩa mọi escape khác giữa hai shell sẽ giống nhau.

### Bài tập B — Biểu diễn nháy đơn bên trong chuỗi

Yêu cầu in `can't` bằng một đối số.

```bash
printf '%s\n' 'can'\''t'
```

```powershell
Write-Output 'can''t'
```

**Giải thích:** Bash ghép các phần quote và escaped quote; PowerShell gấp đôi nháy đơn bên trong single-quoted string.

### Bài tập C — Không nhầm xuống dòng

```bash
printf 'A\nB\n'
```

```powershell
Write-Output "A`nB"
```

**Đáp án:** cả hai tạo hai dòng nội dung A và B, nhưng newline do **các cơ chế khác nhau** tạo ra. Escape `\n` trong chuỗi định dạng Bash `printf` không phải tổ hợp backtick + n của PowerShell.

### Bài tập D — Hai lớp mở rộng

```bash
value='hai tu'
bash -c 'printf "<%s>\n" "$1"' _ "$value"
```

**Đáp án:** in `<hai tu>` trên một dòng; `"$value"` giữ một đối số ở shell ngoài và `"$1"` tiếp tục giữ một đối số ở shell trong. Không cần nhúng giá trị vào chuỗi mã của `bash -c`.

### Bài tập E — Cú pháp biến môi trường không chuyển nguyên xi

Yêu cầu đọc biến môi trường `USERNAME` trên Windows:

```powershell
$env:USERNAME
```

```bat
echo %USERNAME%
```

**Đáp án:** trong PowerShell dùng namespace `env:`; trong cmd.exe dùng cú pháp `%NAME%`. Cả hai có thể truy cập một biến môi trường nhưng cách viết khác vì khác bộ phân tích lệnh.

### Bài tập F — Shell quoting đã bảo vệ JSON chưa?

Trong PowerShell, nếu cần dữ liệu JSON chứa đường dẫn `C:\Reports\new file.txt`, chỉ đặt chuỗi trong nháy đơn có đủ không?

**Đáp án:** chỉ đủ để PowerShell giữ đường dẫn dưới dạng chuỗi literal. Khi tạo JSON, còn phải tuân thủ quy tắc escape của JSON. Dùng `ConvertTo-Json` hoặc bộ tuần tự hóa tương ứng thay vì tự ghép chuỗi.

## 13. Kết luận và nguyên tắc áp dụng

Không nên học quoting dưới dạng một bảng “gặp ký tự X thì thêm ký tự Y” mà không biết đang ở shell nào. **Bash thường dùng `\` để escape bên ngoài quote; PowerShell dùng backtick trong nhiều ngữ cảnh; cmd.exe thường dùng dấu mũ, ký hiệu phần trăm và các quy tắc batch riêng.** Ngay cả nháy đơn hay nháy kép cũng không mang cùng một nghĩa ở mọi nơi.

Khi xây dựng script và pipeline tự động hóa, hãy làm rõ **đối số cần truyền**, **thời điểm mở rộng**, **ranh giới shell**, **định dạng dữ liệu đích** và **tài khoản/tiến trình thực thi**. Ưu tiên truyền đối số như dữ liệu có cấu trúc; hạn chế ghép chuỗi để shell phân tích lại; dùng bộ tuần tự hóa chuyên dụng cho JSON, URL hoặc các định dạng khác. Đó là cách giảm lỗi quoting, tránh thực thi ngoài ý muốn và giúp chương trình Bash/PowerShell dễ kiểm tra trên nhiều môi trường.
