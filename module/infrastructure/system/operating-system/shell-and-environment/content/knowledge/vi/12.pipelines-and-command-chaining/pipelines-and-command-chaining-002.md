# Pipeline byte hoặc văn bản và pipeline đối tượng

## 1. Hai pipeline trông giống nhau nhưng truyền dữ liệu khác nhau

Xét hai cách ghép lệnh:

```bash
printf 'alpha\nbeta\ngamma\n' | grep -F beta | wc -l
```

```powershell
1, 2, 3 | Where-Object { $_ -gt 1 } | ForEach-Object { $_ * 10 }
```

Ở Bash, toán tử `|` nối **stdout của chương trình bên trái** với **stdin của chương trình bên phải** qua một pipe hệ điều hành. Pipe chuyển **byte**; `grep`, `wc` và nhiều công cụ Unix diễn giải những byte này như dòng văn bản theo quy tắc riêng.

Ở PowerShell, `|` giữa cmdlet thường chuyển **đối tượng .NET** qua một *object pipeline*. `Where-Object` có thể truy cập thuộc tính hoặc so sánh giá trị trực tiếp, không cần tự phân tích văn bản thành các cột. Nhưng khi PowerShell đọc stdout từ chương trình native, hoặc gửi đối tượng cho một executable, nó cần **chuyển đổi giữa dữ liệu có cấu trúc và văn bản/byte**.

Bài thuộc chương **Pipeline và ghép lệnh** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Hiểu sự khác biệt này giúp làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát và tiến trình, đồng thời viết script Bash/PowerShell an toàn, dễ kiểm tra.

Sau bài học, bạn có thể:

- Giải thích pipeline byte của Unix và pipeline đối tượng của PowerShell ở đúng tầng.
- Nhận diện lúc dữ liệu là byte, dòng văn bản, chuỗi, đối tượng hay bản ghi lỗi.
- Thiết kế pipeline lọc, chọn trường, biến đổi và xuất dữ liệu đúng cơ chế.
- Phân biệt `stdin/stdout/stderr` với các stream logic của PowerShell.
- Kiểm tra mã thoát pipeline Bash và trạng thái lệnh native/PowerShell phù hợp.
- Sử dụng JSON/CSV để truyền cấu trúc qua ranh giới tiến trình thay vì phân tích màn hình hiển thị.
- Tránh lỗi encoding, newline, buffer, phá vỡ tên file và dùng nhầm kết quả `Format-Table` làm dữ liệu.

## 2. “Byte”, “văn bản” và “đối tượng” là ba lớp riêng

| Lớp dữ liệu | Ví dụ | Có sẵn tên trường/kiểu dữ liệu? |
|---|---|---|
| **Byte stream** | `0x41 0x00 0x42 0x0A` trên stdout | Không; chỉ là các byte |
| **Văn bản** | `name,age\nLan,25\n` sau khi giải mã UTF-8 | Có ký tự/dòng, nhưng ý nghĩa cột tùy parser |
| **Đối tượng** | `[pscustomobject]@{ Name='Lan'; Age=25 }` | Có thuộc tính và kiểu dữ liệu do runtime quản lý |

Một byte stream có thể chứa văn bản UTF-8, ảnh PNG, file ZIP, dữ liệu nhị phân hoặc giao thức tự định nghĩa. **Pipe không quyết định nội dung là văn bản.**

Một chuỗi văn bản có thể biểu diễn CSV/JSON, nhưng chưa thành đối tượng chỉ vì nó được hiển thị bằng dấu ngoặc hoặc có dấu phẩy. Cần một **parser** hiểu định dạng ấy.

Một đối tượng có thể được PowerShell hiển thị dưới dạng bảng, nhưng **bảng chỉ là cách trình bày**. Những cột người dùng nhìn thấy không nhất thiết là định dạng văn bản mà cmdlet trước đó đã gửi qua pipeline.

```mermaid
flowchart LR
    A["Bash/Unix: stdout bytes"] --> B["Pipe của OS"]
    B --> C["Công cụ đọc stdin và parse bytes"]
    D["PowerShell: .NET objects"] --> E["Object pipeline"]
    E --> F["Cmdlet lọc thuộc tính / biến đổi"]
    C --> G["Text / bytes được ghi ra"]
    F --> H["Objects được chuyển tiếp"]
    H --> I["Khi ghi file hoặc gọi native: chuyển đổi / serialization"]
```

**Câu hỏi định hướng:** tại mỗi ranh giới, dữ liệu được truyền dưới dạng **byte**, **chuỗi** hay **đối tượng**? Ai quyết định encoding, format, tên cột và cách xử lý lỗi?

## 3. Pipeline Bash là kết nối các descriptor

Mô hình Unix điển hình:

```text
producer.stdout (FD 1)
        |
        v
     OS pipe
        |
        v
consumer.stdin (FD 0)

producer.stderr (FD 2) ──> đích stderr riêng
```

```bash
printf 'red\nblue\ngreen\n' | grep -F blue
```

`printf` tạo byte biểu diễn ba dòng, `grep` đọc stdin rồi tìm dòng chứa chuỗi literal `blue`. Bash không tạo object có thuộc tính `Color`; mọi việc hiểu “một dòng” hay “một từ” là do công cụ.

Một pipeline có thể có nhiều thành phần:

```bash
printf 'error\nok\nerror\n' | grep -F error | wc -l
```

Kết quả thường là `2` vì `grep` lọc hai dòng, `wc -l` đếm hai ký tự xuống dòng trong đầu vào. `wc -l` đếm LF, **không nhất thiết đếm số bản ghi văn bản** nếu dòng cuối không có LF.

Ví dụ byte không phải text:

```bash
printf 'A\0B\n' | od -An -tx1
```

Kết quả hex thường chứa `41 00 42 0a`. Byte `00` vẫn được pipe truyền nguyên; việc công cụ tiếp nhận xử lý NUL ra sao là một câu hỏi khác. `printf` dùng chuỗi format cố định, còn `od` chỉ hiển thị byte.

### Pipe không lưu ngữ nghĩa kiểu dữ liệu

Nếu chương trình A ghi JSON, pipe không thông báo cho B rằng “đây là JSON”. B phải tự biết định dạng, giải mã và parse. Nếu B nghĩ dữ liệu là văn bản tách theo dấu cách trong khi A ghi CSV có quoted field, việc parse sẽ sai dù byte được truyền hoàn toàn chính xác.

## 4. Công cụ text trong Bash tự đặt luật về dòng, trường và locale

Các tiện ích dòng lệnh thường xử lý văn bản:

| Công cụ | Cách hiểu đầu vào thường gặp | Cạm bẫy |
|---|---|---|
| `grep` | Tìm dòng khớp literal/regex | Mẫu regex khác chuỗi literal; file có NUL có thể kích hoạt hành vi binary |
| `sed` | Xử lý các dòng và biểu thức sửa văn bản | Ký tự phân cách, escape và newline có ý nghĩa riêng |
| `awk` | Tách bản ghi và trường theo quy tắc `RS`/`FS` | Mặc định không phải parser CSV hoàn chỉnh |
| `cut` | Tách byte/ký tự/trường theo tùy chọn | Delimiter đơn giản không hiểu mọi quy tắc quoting CSV |
| `sort` | Sắp xếp các dòng theo quy tắc locale/options | Thứ tự có thể khác giữa máy |
| `wc -l` | Đếm LF | Dòng cuối không có LF có thể không được tính như mong đợi |
| `head`/`tail` | Chọn phần đầu/cuối theo dòng hoặc byte | Đầu ra không nhất thiết là record hoàn chỉnh |

Thử với dữ liệu có khoảng trắng:

```bash
printf 'Lan 25\nMinh 30\n' | awk '{ print $1 }'
```

Đầu ra dự kiến:

```text
Lan
Minh
```

`awk` ở đây dùng phân tách trường kiểu khoảng trắng, không phải vì Bash pipe có khái niệm cột `Name`. Nếu tên người có khoảng trắng hoặc dữ liệu là CSV đúng chuẩn, cách tách `$1` này có thể không còn phù hợp.

Với dữ liệu dạng CSV, ưu tiên parser CSV thực sự. Không viết `cut -d, -f2` rồi mặc định sẽ xử lý chính xác một trường có dấu phẩy nằm trong nháy kép.

### Byte và locale

`LC_ALL`, `LANG` và encoding có thể ảnh hưởng so sánh, phân loại chữ và thứ tự sort của công cụ text. Nếu mục tiêu là so sánh byte thô, một số tác vụ có thể dùng locale C có chủ đích; nhưng không thay đổi locale toàn phiên chỉ để “sửa” dữ liệu Unicode. Hãy xác định rõ đầu vào là byte hay văn bản Unicode cần xử lý theo quy tắc ngôn ngữ.

## 5. PowerShell truyền đối tượng giữa các cmdlet

PowerShell pipeline được thiết kế để truyền giá trị có kiểu. Ví dụ:

```powershell
1, 2, 3, 4 |
    Where-Object { $_ -gt 2 } |
    ForEach-Object { $_ * 10 }
```

Dự kiến:

```text
30
40
```

`Where-Object` kiểm tra trực tiếp giá trị số. `ForEach-Object` nhận giá trị được chuyển tiếp, không cần parse chuỗi văn bản trên stdout của một công cụ trước đó.

Với đối tượng có thuộc tính:

```powershell
$people = @(
    [pscustomobject]@{ Name = 'Lan'; Age = 25; Team = 'A' }
    [pscustomobject]@{ Name = 'Minh'; Age = 30; Team = 'B' }
    [pscustomobject]@{ Name = 'An'; Age = 22; Team = 'A' }
)

$people |
    Where-Object { $_.Team -eq 'A' } |
    Select-Object Name, Age
```

`Where-Object` truy cập thuộc tính `Team`; `Select-Object` tạo đối tượng với những thuộc tính được chọn, không xuất một đoạn “bảng text” để lệnh kế tiếp tự tách cột.

Có thể kiểm tra kiểu dữ liệu:

```powershell
$people | ForEach-Object {
    '{0}: {1}' -f $_.Name, $_.GetType().FullName
}
```

`$_` (alias `$PSItem`) là đối tượng hiện tại trong script block của pipeline. Không giả định ngoài khối `Where-Object`/`ForEach-Object` nó vẫn tham chiếu đối tượng cuối.

## 6. Đọc thuộc tính, không parse cột được in ra màn hình

Trong PowerShell, một cmdlet thường xuất object có nhiều thuộc tính hơn số cột mà terminal hiển thị. Ví dụ:

```powershell
Get-Process |
    Select-Object -First 3 Name, Id
```

Lệnh hiển thị hai cột, nhưng pipeline trước `Select-Object` chứa các đối tượng tiến trình. Bạn có thể sử dụng thuộc tính:

```powershell
Get-Process |
    Where-Object { $_.Id -gt 0 } |
    Select-Object -First 3 Name, Id, ProcessName
```

Kết quả phụ thuộc máy; không cần ghi chính xác tên tiến trình nào xuất hiện. Nếu cần xem các thuộc tính hoặc phương thức:

```powershell
Get-Process | Select-Object -First 1 | Get-Member
```

`Get-Member` giúp xem kiểu và thành viên được PowerShell nhìn thấy. Tuy nhiên, một số thuộc tính tính toán có thể tốn tài nguyên, không có dữ liệu ở mọi nền tảng hoặc cần quyền truy cập khác nhau.

### `Select-Object` và `Format-Table` không tương đương

```powershell
$people | Select-Object Name, Age
$people | Format-Table Name, Age
```

Lệnh thứ nhất chuyển tiếp **đối tượng có thuộc tính `Name` và `Age`**. Lệnh thứ hai tạo thông tin **định dạng hiển thị**, phục vụ hệ thống formatting của PowerShell.

Không đặt `Format-Table` giữa pipeline nếu những lệnh sau cần truy cập thuộc tính gốc:

```powershell
# Nên giữ đối tượng cho các bước lọc và xử lý:
$people |
    Where-Object { $_.Age -ge 25 } |
    Sort-Object Age |
    Select-Object Name, Age

# Chỉ format ở cuối khi mục tiêu là hiển thị:
$people | Sort-Object Age | Format-Table Name, Age
```

**Nguyên tắc:** lọc, chọn trường và tính toán trên **object**; format khi thực sự chuẩn bị cho con người đọc.

## 7. Pipeline object có thể chứa các kiểu dữ liệu khác nhau

Một PowerShell pipeline không bắt buộc mọi phần tử cùng kiểu:

```powershell
$mixed = @(1, 'two', [datetime]'2026-01-01')
$mixed |
    ForEach-Object {
        $_.GetType().Name
    }
```

Dự kiến các kiểu lần lượt gần `Int32`, `String`, `DateTime`. Điều này linh hoạt nhưng dễ tạo lỗi nếu pipeline phía sau giả định mọi phần tử đều có thuộc tính `Age` hoặc hỗ trợ phép toán `-gt` như nhau.

Trong các tác vụ có cấu trúc, nên xác định **schema** và kiểm tra dữ liệu. Ví dụ, đối tượng từ `Import-Csv` thường có thuộc tính dạng chuỗi, vì CSV không tự lưu đủ kiểu số, Boolean hoặc DateTime:

```powershell
$record = [pscustomobject]@{ Name = 'Lan'; Age = '25' }
[int]$record.Age
```

Ép kiểu có thể thất bại nếu đầu vào là `'hai mươi lăm'`, rỗng hoặc không đúng format. Object pipeline giúp giữ thuộc tính, nhưng **không thay thế validation**.

Một sự tinh tế khác: PowerShell thường **enumerate (trải phần tử)** của một mảng khi mảng được ghi vào pipeline. Nếu cần chuyển nguyên một mảng như **một object**, phải cân nhắc `Write-Output -NoEnumerate`, unary comma hoặc hợp đồng tham số đích. “Pipeline truyền đối tượng” không có nghĩa cả một mảng luôn được coi là một đối tượng duy nhất.

## 8. Dòng văn bản và đối tượng khác nhau ở ranh giới parse

Một dòng CSV dạng text:

```text
Name,Age
Lan,25
Minh,30
```

PowerShell không tự biết `Age` là một trường số nếu chỉ có chuỗi. Khi dùng parser CSV, chuỗi được chuyển thành đối tượng có thuộc tính:

```powershell
$csv = @'
Name,Age
Lan,25
Minh,30
'@

$csv |
    ConvertFrom-Csv |
    Where-Object { [int]$_.Age -ge 26 } |
    Select-Object Name, Age
```

Dự kiến còn record của `Minh`. `ConvertFrom-Csv` đọc văn bản CSV, tạo object; `Age` vẫn là chuỗi trước khi được ép kiểu trong điều kiện. Với file CSV có encoding cụ thể, nên đọc bằng công cụ đúng encoding và dùng `Import-Csv` nếu đang xử lý file.

Trong Bash, công cụ đọc CSV chuẩn cần biết quoting, dấu phân cách và newline trong trường. Một pipeline byte vẫn có thể chuyển **CSV nguyên dạng**, nhưng việc lấy cột đòi hỏi parser có hiểu định dạng; `awk -F,` đơn giản không an toàn cho mọi CSV hợp lệ.

## 9. Phát hiện ranh giới từ native executable sang PowerShell

Khi chạy một executable native trong PowerShell, stdout của chương trình không tự biến thành đối tượng tùy ý. PowerShell thường **giải mã đầu ra văn bản và trình bày theo các dòng chuỗi** trong pipeline.

Giả sử máy đã cài Python với lệnh `python`:

```powershell
python -c 'print("one"); print("two")' |
    ForEach-Object { "Line=<$($_)>" }
```

Các phần tử mà `ForEach-Object` nhận thường là các chuỗi tương ứng dòng `one` và `two`. Đây là **bước chuyển đổi** từ stdout của chương trình native sang đối tượng chuỗi của PowerShell, không phải Python đã gửi một đối tượng .NET tên `Line`.

Một ví dụ kiểm tra kiểu:

```powershell
python -c 'print("alpha")' |
    ForEach-Object { $_.GetType().FullName }
```

Đầu ra thường là `System.String`.

**Không dùng ví dụ trên để khẳng định PowerShell bảo toàn byte gốc**, vì việc tạo chuỗi đã liên quan encoding và newline handling. Hành vi stdout/stderr native, chuyển đối số và redirection có những thay đổi giữa các phiên bản PowerShell; khi cần kết quả chính xác, ghi nhận phiên bản và kiểm tra tại môi trường triển khai.

## 10. Ranh giới ngược: PowerShell object sang chương trình native

Xét:

```powershell
$people = @(
    [pscustomobject]@{ Name = 'Lan'; Age = 25 }
    [pscustomobject]@{ Name = 'Minh'; Age = 30 }
)
```

Nếu chỉ đưa các đối tượng này thẳng vào stdin của chương trình native, chương trình đó **không tự nhận được một mảng PSCustomObject với thuộc tính Name/Age**. Khi đi ra ranh giới native, PowerShell phải chuyển đối tượng thành văn bản/byte theo cơ chế của shell và tiến trình.

Nếu chương trình native mong CSV, bạn cần **serialization rõ ràng**:

```powershell
$csv = $people | ConvertTo-Csv -NoTypeInformation
$csv
```

Nếu chương trình native mong JSON:

```powershell
$json = $people | ConvertTo-Json -Depth 5
$json
```

Khi gửi văn bản này sang chương trình khác, cần xác nhận encoding, newline và giao thức của bên nhận. `ConvertTo-Csv` trả các dòng CSV; `ConvertTo-Json` tạo chuỗi JSON. Không dùng `Format-Table | Out-String` làm định dạng trao đổi với chương trình chỉ vì bảng trông dễ đọc.

**Lưu ý:** việc gửi dữ liệu vào native stdin khác việc truyền **argv**. Một đối số chứa chuỗi JSON có thể bị giới hạn độ dài command line, chịu quy tắc quoting và lộ trong thông tin tiến trình. Với payload lớn, ưu tiên stdin/file/protocol phù hợp và kiểm tra mã thoát.

## 11. Byte stream trên Bash không nhất thiết có ranh giới dòng

Pipe Unix không có khái niệm “mỗi lần write là một dòng” ở tầng API ứng dụng:

```bash
printf 'ab'
printf 'cd\n'
```

Nếu hai lệnh ghi vào cùng stdout theo thứ tự trên, người đọc có thể thấy `abcd` rồi LF; nhưng một lần `read` từ pipe không bắt buộc trả đúng một lần `write` của bên gửi. Chương trình nhận phải **tự xác định ranh giới thông điệp**: LF, NUL, độ dài khai báo trước hoặc parser định dạng.

Một ví dụ hoàn toàn text:

```bash
printf 'first\nsecond' | wc -l
```

`wc -l` thường trả `1` dù mắt người thấy hai phần văn bản; phần `second` không có LF cuối. Vì vậy, “một dòng text” theo người dùng không luôn đồng nghĩa với “một bản ghi có LF kết thúc”.

### Command substitution không phải pipe nhị phân

```bash
captured="$(printf 'A\n\n')"
printf '%s' "$captured" | od -An -tx1
```

Bash loại những LF liên tiếp ở cuối kết quả của command substitution. Biến Bash cũng **không chứa được NUL** nguyên dạng. Nếu bạn cần chuyển byte không mất mát, tiếp tục dùng pipe/file descriptor/file/API byte, không lưu tùy ý stdout vào một biến rồi kỳ vọng giữ nguyên byte.

## 12. Những ranh giới dữ liệu khó: NUL, tên file và Unicode

Trên hệ kiểu POSIX, tên thành phần đường dẫn có thể chứa dấu cách, tab và LF, nhưng **không thể chứa NUL hoặc dấu `/`**. Vì vậy, xử lý danh sách file theo dòng `ls | while read ...` không đủ an toàn cho mọi tên hợp lệ.

Dùng cơ chế **NUL-delimited** nếu cả hai phía hỗ trợ:

```bash
find . -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'File: <%q>\n' "$path"
done
```

`find -print0` xuất tên file phân cách bằng NUL; `read -d ''` của Bash đọc tới NUL. `%q` hiển thị đường dẫn đã escape cho mục đích debug; không dùng `eval` để tái phân tích tên file từ văn bản log.

Một ví dụ pipeline byte đơn giản:

```bash
printf 'A\0B\n' | od -An -tx1
```

Byte NUL đi qua pipe nhưng **không phù hợp làm một ký tự trong biến Bash**. Phân biệt đường truyền byte với cấu trúc dữ liệu do shell lưu giữ.

Unicode cũng cần chú ý. Một ký tự tiếng Việt trong UTF-8 có thể chiếm nhiều byte; PowerShell chuỗi .NET dùng UTF-16 bên trong. Khi chuyển text qua ranh giới Bash ↔ PowerShell ↔ ứng dụng native, phải thống nhất encoding đầu vào/đầu ra thay vì giả định mọi bên dùng cùng một biểu diễn byte.

## 13. Encoding, newline và redirection giữa các hệ

Những vấn đề thực tế có thể xảy ra:

| Ranh giới | Sai khác cần xem | Hậu quả |
|---|---|---|
| Chương trình native → PowerShell | Encoding stdout được PowerShell giải mã | Ký tự tiếng Việt biến thành dấu hỏi/ký tự lỗi |
| PowerShell object → native stdin | Cách stringify, encoding, cách ghi newline | Native parser nhận format khác kỳ vọng |
| Bash pipeline giữa công cụ Unix | Locale và quy tắc phân tích dòng | Thứ tự sort/regex/trường khác nhau |
| Windows PowerShell 5.1 ghi file text | Encoding mặc định của cmdlet có thể khác PS 7+ | File sinh ra không đúng encoding cho chương trình đọc |
| PowerShell 7.4+ redirect native stdout vào file | Có hỗ trợ giữ dữ liệu byte stream cho những trường hợp native redirection được tài liệu hóa | Không nên suy toàn bộ object pipeline là byte-preserving |
| Text file có CRLF → công cụ Unix | Ký tự CR có thể còn ở cuối dòng sau khi bỏ LF | So sánh chuỗi hoặc parse fail |

**Điểm đặc biệt của PowerShell 7.4:** khi redirect stdout của **native command** trực tiếp tới file trong một số ngữ cảnh, PowerShell đã thay đổi để bảo toàn byte stream của native output. Điều đó **không** có nghĩa mọi pipeline cmdlet hoặc mọi cách `Out-File` đều trở thành sao chép nhị phân. Các trường hợp cần chính xác byte phải kiểm thử đường đi dữ liệu cụ thể và phiên bản PowerShell.

Nếu cần đọc hoặc ghi byte trong PowerShell một cách tường minh, có thể dùng API .NET:

```powershell
$bytes = [byte[]](65, 0, 66, 10)
[BitConverter]::ToString($bytes)
```

Kết quả hex thường là `41-00-42-0A`. Đoạn trên chỉ tạo mảng byte trong bộ nhớ, không mở file hay phụ thuộc encoding.

### Vì sao đổi newline có thể làm hỏng dữ liệu?

Một số giao thức yêu cầu CRLF, trong khi text Unix thường dùng LF. Không chuyển mọi `\r\n` thành `\n` một cách mù quáng; file có thể là một giao thức hoặc định dạng có quy định chính xác về byte. Khi cần bảo toàn toàn bộ dữ liệu, chọn API byte thay vì đọc text rồi ghi lại bằng encoding mặc định.

## 14. stdout, stderr và các luồng PowerShell không đồng nhất

Trong Bash/Unix, `|` mặc định nối **stdout FD 1** của lệnh bên trái vào **stdin FD 0** của lệnh bên phải. Stderr FD 2 vẫn có đích riêng:

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) | grep -F DATA
```

`grep` chỉ nhận `DATA` qua pipe; dòng `WARNING` đi tới stderr ban đầu, thường là terminal. Muốn cố ý gộp stdout và stderr:

```bash
(
  printf 'DATA\n'
  printf 'WARNING\n' >&2
) 2>&1 | grep -F WARNING
```

Nhưng khi gộp, chương trình sau pipe **không còn biết byte nào vốn là stderr**. Đây có thể là vấn đề nếu stdout phải là CSV/JSON sạch.

PowerShell có nhiều stream logic:

| Stream | Số PowerShell | Loại thông tin |
|---|---|---|
| Success | 1 | Dữ liệu chính |
| Error | 2 | Bản ghi lỗi |
| Warning | 3 | Cảnh báo |
| Verbose | 4 | Thông tin chi tiết |
| Debug | 5 | Thông tin debug |
| Information | 6 | Thông tin bổ sung |
| Progress | Không như một stream redirect 1–6 | Tiến độ có cơ chế hiển thị riêng |

`2>&1` trong PowerShell là **chuyển Error stream sang Success stream**, không phải cùng một thao tác raw file-descriptor ở tầng kernel như Bash với chương trình native.

```powershell
& {
    Write-Output 'DATA'
    Write-Error 'ERROR' -ErrorAction Continue
} 2>&1 | ForEach-Object {
    $_.GetType().Name
}
```

Lệnh sau `2>&1` có thể nhận cả chuỗi và đối tượng ErrorRecord. Đừng giả định dữ liệu lỗi ghép vào success stream có cùng kiểu với các bản ghi thành công.

## 15. Mã thoát của pipeline Bash: `$?`, `PIPESTATUS`, `pipefail`

Pipeline truyền byte nhưng **trạng thái thành công/thất bại là một kênh logic khác**.

```bash
false | true
status=$?
printf 'Trạng thái pipeline mặc định: %s\n' "$status"
```

Trong Bash mặc định, trạng thái pipeline thường theo **lệnh cuối**. Ví dụ trên có thể trả `0` dù `false` đã thất bại.

Để xem trạng thái từng thành phần:

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'false=%s true=%s\n' "${parts[0]}" "${parts[1]}"
```

`PIPESTATUS` là mảng Bash ghi nhận trạng thái từng lệnh trong pipeline foreground vừa hoàn tất. **Chụp ngay sau pipeline**, vì lệnh tiếp theo — kể cả phép gán biến — có thể cập nhật dữ liệu đó.

Nếu muốn pipeline trả lỗi khi có thành phần thất bại, Bash hỗ trợ `pipefail`:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Trạng thái với pipefail: %s\n' "$status"
)
```

Với `pipefail`, trạng thái của pipeline là mã của lệnh thất bại ở ngoài cùng bên phải, hoặc `0` nếu tất cả thành công. Subshell `(...)` giới hạn thay đổi option để không làm ảnh hưởng shell cha.

**Quan trọng:** `pipefail` không giải quyết mọi lỗi nghiệp vụ. Một số công cụ như `grep` dùng mã `1` cho “không có dòng khớp”, có thể là kết quả bình thường. Script phải phân biệt đúng **không tìm thấy** với **lỗi thao tác** theo hợp đồng của từng công cụ.

## 16. PowerShell: `$?` và `$LASTEXITCODE` không phải một điều

Trong PowerShell:

- `$?` thường phản ánh trạng thái thành công/thất bại của lệnh PowerShell vừa chạy.
- `$LASTEXITCODE` là mã thoát số của chương trình native hoặc các ngữ cảnh chạy script liên quan.
- Cmdlet có **non-terminating error** có thể phát ErrorRecord nhưng pipeline vẫn tiếp tục; `try/catch` không tự bắt mọi lỗi loại này nếu không có cơ chế chuyển thành terminating error.

Ví dụ một cmdlet có thể tạo lỗi:

```powershell
try {
    Get-Item -LiteralPath './file-khong-co-002.txt' -ErrorAction Stop |
        Out-Null
    Write-Output 'Có file.'
}
catch {
    Write-Output "Không tìm thấy file: $($_.Exception.Message)"
}
```

`-ErrorAction Stop` cho phép `catch` xử lý lỗi của cmdlet `Get-Item` như một lỗi kết thúc. Với chương trình **native**, đừng mặc định mã thoát khác 0 luôn chuyển thành ngoại lệ giống cmdlet trên mọi phiên bản. Kiểm tra `$LASTEXITCODE` ngay sau lời gọi native cần quan sát và cân nhắc các cơ chế lỗi native phù hợp phiên bản.

Ví dụ với Python khi có sẵn:

```powershell
python -c 'import sys; sys.exit(7)'
$nativeStatus = $LASTEXITCODE
Write-Output "Native exit code: $nativeStatus"
```

`$LASTEXITCODE` có thể giữ giá trị cũ sau khi chạy cmdlet, vì thế không dùng nó để kết luận trạng thái của một cmdlet bất kỳ. PowerShell pipeline có object, nhưng thành công/thất bại của lệnh vẫn phải được kiểm tra tường minh.

## 17. Streaming không có nghĩa mọi bước đều xử lý từng phần tử ngay

Pipeline Bash có thể truyền dữ liệu dần theo những buffer của pipe và ứng dụng; pipeline PowerShell cũng có các lệnh xử lý từng object. Nhưng một số bước cần **thu toàn bộ đầu vào** trước khi trả kết quả.

| Hoạt động | Có thể xử lý dần? | Vì sao |
|---|---|---|
| Bash `grep` lọc dòng | Thường có | Đọc và kiểm tra các dòng theo luồng |
| Bash `sort` toàn bộ dữ liệu | Thường cần tích lũy/chọn chiến lược bộ nhớ hoặc file tạm | Phải biết các phần tử để sắp thứ tự |
| PowerShell `Where-Object` | Thường có | Kiểm tra mỗi object nhận được |
| PowerShell `ForEach-Object` | Thường có | Biến đổi từng object |
| PowerShell `Sort-Object` | Thường tích lũy đầu vào | Cần biết thứ tự toàn cục trước khi phát |
| PowerShell `Group-Object` | Thường tích lũy đầu vào | Cần gom các nhóm |
| PowerShell `Get-Content -Raw` | Đọc nội dung file như một chuỗi | Không phù hợp streaming file rất lớn |
| PowerShell `Measure-Object` | Phát kết quả tổng hợp sau khi xử lý | Cần thống kê cả dòng dữ liệu |

Ví dụ PowerShell:

```powershell
1..100 |
    Where-Object { ($_ % 10) -eq 0 } |
    ForEach-Object { $_ / 10 }
```

`Where-Object` và `ForEach-Object` có thể xử lý mỗi số ngay khi nó tới. Nhưng:

```powershell
1..100 | Sort-Object -Descending | Select-Object -First 3
```

`Sort-Object` cần xem nhiều hoặc toàn bộ giá trị để sắp thứ tự trước khi `Select-Object` lấy ba giá trị đầu.

**Tránh nhầm pipeline với tiến trình chạy song song.** Một pipeline có thể cho phép các bước hoạt động đồng thời hoặc nối tiếp tùy shell/cmdlet, nhưng dấu `|` tự nó không có nghĩa “mỗi bước chạy ở một CPU core” hoặc “toàn bộ pipeline là song song”.

## 18. Side effect và phạm vi thực thi trong pipeline Bash

Một lỗi thường gặp:

```bash
count=0
printf 'one\ntwo\n' |
while IFS= read -r line; do
  ((count+=1))
done
printf 'count=%s\n' "$count"
```

Trong Bash thường gặp, vòng lặp sau `|` chạy trong **subshell**, nên việc tăng `count` không cập nhật biến ở shell cha; kết quả in sau pipeline có thể là `0`.

Bash có tùy chọn `lastpipe` với điều kiện liên quan job control và phiên bản, nên không nên nói vòng cuối **luôn luôn** chạy trong subshell. Khi muốn biến của vòng lặp tồn tại trong shell hiện tại, một cách Bash-specific thường dùng là process substitution:

```bash
count=0
while IFS= read -r line; do
  ((count+=1))
done < <(printf 'one\ntwo\n')
printf 'count=%s\n' "$count"
```

Vòng lặp ở đây chạy trong shell hiện hành và thường cho `count=2`. Tuy nhiên, kiểm tra mã thoát của producer nằm trong process substitution đòi hỏi cách tổ chức riêng nếu pipeline sản xuất cần bảo đảm toàn bộ lỗi được phát hiện. Không coi process substitution tương đương hoàn toàn với pipeline về mặt kiểm soát lỗi.

### PowerShell khác ở scope và object flow

PowerShell `ForEach-Object { ... }` chạy theo cơ chế pipeline của PowerShell, không phải Bash subshell theo đúng mô hình trên. Nhưng **scope biến** và chạy song song có quy tắc riêng; `ForEach-Object -Parallel` trong PowerShell 7+ có cơ chế cô lập/điều phối khác. Không sao chép một mô hình scope giữa hai shell mà không thử nghiệm.

## 19. Lọc dữ liệu rồi mới ghi ra file: PowerShell objects, Bash bytes

Ví dụ Bash: lọc dòng rồi ghi kết quả text:

```bash
printf 'INFO:start\nERROR:failed\nINFO:done\n' |
grep -F 'ERROR:' > ./errors.txt
```

Tác vụ trên ghi một file `errors.txt` trong working directory và có thể **ghi đè file có sẵn**. Chỉ chạy trong thư mục thử nghiệm đã chuẩn bị, không dùng tên file có dữ liệu cần giữ.

Tương đương **theo ý định** trong PowerShell đối với dữ liệu có cấu trúc:

```powershell
$records = @(
    [pscustomobject]@{ Level='INFO'; Message='start' }
    [pscustomobject]@{ Level='ERROR'; Message='failed' }
    [pscustomobject]@{ Level='INFO'; Message='done' }
)

$errorsOnly = $records |
    Where-Object { $_.Level -eq 'ERROR' } |
    Select-Object Level, Message

$errorsOnly
```

Kết quả ở đây **vẫn là object**, không phải file `errors.txt`. Nếu muốn lưu để ứng dụng khác đọc, chọn định dạng trao đổi:

```powershell
$errorsOnly | ConvertTo-Json -Depth 4
$errorsOnly | ConvertTo-Csv -NoTypeInformation
```

JSON và CSV đều là **văn bản tuần tự hóa**. Khi đọc lại, parser phải hiểu kiểu dữ liệu, mảng vs một đối tượng đơn và encoding. Không mặc định bảng được format khi hiển thị là dữ liệu thích hợp để lưu và phân tích lại.

## 20. PowerShell: `Tee-Object`, `Out-File` và `Export-Csv` có mục đích khác nhau

| Cách làm | Ý định chính | Có giữ object cho bước sau? |
|---|---|---|
| `... \| Tee-Object -FilePath path` | Vừa ghi bản trình bày vào file vừa chuyển tiếp đối tượng | Thường có, trong pipeline tiếp theo |
| `... \| Out-File path` | Ghi biểu diễn text đã format của output | Không còn object ở downstream |
| `... \| Export-Csv path -NoTypeInformation` | Ghi thuộc tính đối tượng thành dữ liệu CSV | Không phát object gốc xuống pipeline |
| `... \| ConvertTo-Json -Depth N` | Chuyển object thành chuỗi JSON | Không, downstream nhận chuỗi |
| `... \| Select-Object Name, Age` | Chọn/biến đổi các thuộc tính object | Có, vẫn là đối tượng |

Ví dụ:

```powershell
$records = @(
    [pscustomobject]@{ Name='Lan'; Age=25 }
    [pscustomobject]@{ Name='Minh'; Age=30 }
)

$records |
    Tee-Object -Variable snapshot |
    Where-Object { $_.Age -gt 25 } |
    Select-Object Name, Age
```

`Tee-Object -Variable snapshot` vừa chuyển tiếp các object, vừa gán đầu vào vào biến `snapshot` theo cơ chế của cmdlet. Ví dụ này tránh ghi file nhưng vẫn minh họa “quan sát trung gian mà không chủ động làm mất object”.

`Out-File` thường dùng để lưu **văn bản hiển thị**; `Export-Csv` hoặc `ConvertTo-Json` phù hợp hơn cho dữ liệu có schema. Với bảng rất rộng, `Format-Table` có thể rút ngắn/cắt bớt cột khi format ra màn hình, nên không dùng để trao đổi dữ liệu chính xác.

## 21. Chọn giao thức nối Bash, PowerShell, Python hoặc ứng dụng khác

Một hệ thống có thể gồm Bash gọi Python, PowerShell chạy CLI native hoặc ứng dụng đọc dữ liệu được tạo bởi một pipeline. Lúc ấy nên chọn giao thức tại ranh giới:

| Loại dữ liệu | Gợi ý truyền | Cần kiểm soát |
|---|---|---|
| Một giá trị ngắn | Argv hoặc biến môi trường khi phù hợp | Quoting, độ dài, secret và parser option |
| Text đơn giản theo dòng | stdout/stdin với quy ước LF hoặc CRLF | Encoding, newline, dòng cuối |
| Các bản ghi có schema | CSV/JSON/JSON Lines hoặc format có parser | Trường rỗng, kiểu dữ liệu, escaped newline |
| Danh sách đường dẫn POSIX tùy ý | NUL-delimited stream hoặc API argv | NUL không có trong tên file; không tách theo LF |
| Dữ liệu nhị phân | Pipe, file descriptor, file hoặc API byte | Không tự giải mã thành text |
| Các object trong cùng PowerShell pipeline | Object pipeline | Tương thích kiểu, binding, serialization nếu ra ngoài |

**JSON Lines (NDJSON)** có thể thuận tiện cho xử lý từng bản ghi vì mỗi dòng là một JSON value theo giao ước, nhưng phải đảm bảo newline bên trong chuỗi được JSON escape đúng cách; không chỉ ghép các chuỗi JSON nhiều dòng tùy tiện.

### Không để stdout lẫn thông báo chẩn đoán

Nếu stdout là JSON dùng cho parser downstream, một dòng kiểu `INFO: starting` chèn vào đầu có thể khiến toàn bộ dữ liệu mất tính hợp lệ. Với chương trình native, hãy tách diagnostics sang stderr hoặc một kênh logging khác, theo giao diện chương trình. Với PowerShell cmdlet, dùng các stream Warning/Verbose/Error phù hợp thay vì `Write-Output` cho mọi thông báo.

## 22. Bài thực hành A: Unix pipe chuyển byte, công cụ hiểu dòng

Chạy những lệnh sau trong Bash trên môi trường có `printf`, `od`, `grep`, `wc`:

```bash
printf 'A\0B\n' | od -An -tx1

printf 'red\nblue\nred\n' |
    grep -F red |
    wc -l

printf 'one\ntwo' | wc -l
```

Quan sát dự kiến:

1. Lệnh đầu cho byte hex có `41 00 42 0a`, chứng minh pipe có thể chứa NUL.
2. Lệnh thứ hai thường cho `2`, vì `grep` lọc hai dòng.
3. Lệnh cuối thường cho `1`, vì `wc -l` đếm LF, không tự cộng dòng cuối không kết thúc bằng LF.

Giải thích vì sao ba kết quả này không mâu thuẫn: **pipe chuyển byte**, còn các chương trình được ghép vào pipe tự diễn giải những byte đó theo cấu trúc và tính năng của chúng.

### Thử kiểm tra lỗi pipeline

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'Trạng thái từng phần: %s, %s\n' "${parts[0]}" "${parts[1]}"
```

Kỳ vọng các mã là `1` và `0`. Bài học ở đây là dữ liệu stdout, dữ liệu stderr và trạng thái lệnh là **những kênh thông tin khác nhau**.

## 23. Bài thực hành B: PowerShell truyền object và kiểm tra ranh giới text

Không cần chương trình ngoài hoặc sửa file:

```powershell
$items = @(
    [pscustomobject]@{ Name='Lan'; Score=8; Passed=$true }
    [pscustomobject]@{ Name='Minh'; Score=5; Passed=$false }
    [pscustomobject]@{ Name='An'; Score=9; Passed=$true }
)

Write-Output '--- Lọc trên thuộc tính của object ---'
$passed = $items |
    Where-Object { $_.Passed -eq $true } |
    Sort-Object Score -Descending |
    Select-Object Name, Score

$passed

Write-Output '--- Kiểm tra kiểu từng phần tử ---'
$passed | ForEach-Object { $_.GetType().FullName }

Write-Output '--- Serialization thành JSON ---'
$jsonText = $passed | ConvertTo-Json -Depth 4
Write-Output $jsonText

Write-Output '--- Parse JSON trở lại thành object ---'
$jsonText | ConvertFrom-Json |
    ForEach-Object { "{0}: {1}" -f $_.Name, $_.Score }
```

**Kỳ vọng:** `Lan` và `An` qua bộ lọc; `Sort-Object` sắp theo Score; `Select-Object` giữ object có hai thuộc tính. Chỉ khi dùng `ConvertTo-Json`, dữ liệu mới chuyển thành văn bản JSON. `ConvertFrom-Json` tạo lại object nhưng kiểu và cấu trúc có thể khác object nguồn ở các trường hợp phức tạp; serialization không phải phép giữ lại mọi loại object .NET.

Để thử sự khác biệt giữa *trình bày* và *dữ liệu*, so sánh:

```powershell
$passed | Select-Object Name, Score | Get-Member
$passed | Format-Table Name, Score | Get-Member
```

Ở lệnh sau, `Get-Member` quan sát các đối tượng phục vụ formatting, không còn là các record học viên với thuộc tính `Name`/`Score` như trước.

## 24. Bài thực hành C: lưu dữ liệu có cấu trúc không làm hỏng bản gốc

Bài này tạo **một file tạm có tên ngẫu nhiên** và dọn đúng file đã tạo; không ghi đè file cấu hình người dùng:

```powershell
$file = Join-Path ([IO.Path]::GetTempPath()) (
    'pipeline-' + [guid]::NewGuid().ToString('N') + '.csv'
)

try {
    $rows = @(
        [pscustomobject]@{ Name='Lan'; Score=8 }
        [pscustomobject]@{ Name='Minh'; Score=5 }
    )

    $rows | Export-Csv -LiteralPath $file -NoTypeInformation -Encoding UTF8

    $loaded = Import-Csv -LiteralPath $file -Encoding UTF8

    $loaded | ForEach-Object {
        [pscustomobject]@{
            Name = $_.Name
            Score = [int]$_.Score
        }
    }
}
finally {
    if (Test-Path -LiteralPath $file) {
        Remove-Item -LiteralPath $file -Force
    }
}
```

Ví dụ minh họa hai lần chuyển đổi:

1. `Export-Csv` chuyển object thành CSV text lưu trên đĩa.
2. `Import-Csv` parse CSV trở lại object nhưng `Score` thường được đọc thành chuỗi.
3. `[int]$_.Score` thực hiện **chuyển kiểu tường minh** sau khi validate rằng nội dung có thể chuyển thành số.

`-Encoding UTF8` tồn tại trên Windows PowerShell 5.1 và PowerShell 7+, nhưng quy tắc BOM mặc định của mã hóa được chọn có thể khác; với hệ thống yêu cầu byte đầu ra cụ thể, hãy kiểm tra phiên bản và format giao tiếp. Bài không tự thay đổi cấu hình lâu dài hoặc các file trong dự án.

## 25. Bảng chẩn đoán lỗi chuyển kiểu trong pipeline

| Triệu chứng | Ranh giới thường gây lỗi | Cách kiểm tra |
|---|---|---|
| Bash grep không tìm thấy dù text trông đúng | Encoding, CRLF, regex/literal | Kiểm tra byte, dùng `grep -F` nếu muốn literal |
| `wc -l` nhỏ hơn số dòng người nhìn thấy | Không có LF cuối | Kiểm tra byte `0x0A` |
| PowerShell `Where-Object` không thấy thuộc tính | Đầu vào là chuỗi, không phải object mong đợi | `Get-Member` và `GetType()` |
| `Format-Table` làm downstream mất `Name`/`Age` | Chuyển dữ liệu sang formatting records | Đưa `Format-Table` về cuối |
| CSV import có số ở dạng chuỗi | CSV không mang đủ kiểu dữ liệu | Ép kiểu + validation sau `Import-Csv` |
| JSON parser báo lỗi khi nhận stdout native | Stdout lẫn log, output không phải JSON, BOM/encoding | Xem raw stdout và tách stderr |
| Tên file chứa LF bị tách thành nhiều phần | Dùng văn bản phân cách theo dòng | NUL delimiter hoặc danh sách argv |
| Native output mất byte khi đi qua PowerShell | Chuyển đổi byte → string/encoding hoặc khác phiên bản | Dùng byte API/redirection native phù hợp |
| Bash pipeline trả 0 nhưng producer lỗi | Mã pipeline theo lệnh cuối | Chụp `PIPESTATUS` hoặc `pipefail` |
| PowerShell có ErrorRecord trong success output | `2>&1` merge logical streams | Kiểm tra kiểu; không xử lý mọi record như dữ liệu |
| Dữ liệu lớn tiêu tốn bộ nhớ | `Sort-Object`, `Get-Content -Raw`, buffer/aggregation | Dùng streaming hoặc tool xử lý external/sắp xếp phù hợp |
| Pipeline cập nhật biến Bash nhưng ngoài vòng lặp vẫn 0 | Subshell trong pipeline | Hiểu scope, dùng process substitution nếu phù hợp |
| Script chạy ở terminal nhưng sai trong CI | Shell/phiên bản/encoding/cwd khác | Ghi nhận runtime, locale, đường dẫn, kiểu dữ liệu |

Nên chẩn đoán theo thứ tự: **dữ liệu ban đầu ở dạng gì → tại điểm nào bị parse/format/serialize → ai quyết định encoding/newline → stderr và exit status đi đâu → có bước nào buffer hoặc đổi scope không**.

## 26. Quy tắc thiết kế pipeline an toàn, dễ tái hiện

1. **Định nghĩa hợp đồng của từng bước**: đầu vào là bytes, dòng UTF-8, JSON, CSV hay đối tượng có những thuộc tính/kiểu nào?
2. **Đừng nhầm pipe byte với text parser.** `grep`/`awk` hoạt động trên văn bản theo quy tắc riêng; pipe hệ điều hành chỉ truyền byte.
3. **Trong PowerShell, giữ đối tượng càng lâu càng tốt** khi các bước là cmdlet; chỉ format cho con người đọc ở cuối.
4. **Tại ranh giới native/file, chọn serialization rõ ràng** và định nghĩa encoding, newline, schema, kiểu dữ liệu.
5. **Tránh parse text hiển thị như dữ liệu cấu trúc.** `Format-Table`/`Out-String` không phải thay thế cho CSV/JSON.
6. **Tách stdout dữ liệu và stderr chẩn đoán** nếu bước sau cần parse output chính xác; đừng gộp lỗi vào JSON/CSV mà không có giao thức riêng.
7. **Kiểm tra mã thoát độc lập với dữ liệu**: Bash `PIPESTATUS`/`pipefail`, PowerShell `$LASTEXITCODE` với native, `-ErrorAction Stop` và `try/catch` với cmdlet phù hợp.
8. **Không dùng shell command substitution cho dữ liệu nhị phân** vì mất NUL và LF cuối; dùng pipe/stream/file.
9. **Kiểm tra bước có tích lũy dữ liệu** như `sort`/`Sort-Object` hoặc `Get-Content -Raw` để tránh vượt bộ nhớ với input lớn.
10. **Không xem pipeline là tự động chạy song song.** Semantics đồng thời, scope, buffering và lỗi phụ thuộc từng shell/cmdlet.
11. **Không in secret vào log** hay chuyển toàn bộ môi trường khi không cần; pipeline và redirect có thể đưa dữ liệu nhạy cảm vào file/CI log.
12. **Kiểm thử trên đúng phiên bản và môi trường triển khai**: Bash vs `sh`, Windows PowerShell 5.1 vs PowerShell 7+, locale, UTF-8/UTF-16 và công cụ native.

## 27. Câu hỏi tự kiểm tra

1. Trong Bash, `|` nối những descriptor nào và truyền loại dữ liệu gì?
2. `grep` và `wc -l` tự hiểu thế nào là “dòng”? Có phải pipe định nghĩa ranh giới dòng không?
3. Vì sao một pipeline Unix có thể truyền NUL nhưng biến Bash không lưu được byte NUL?
4. Đầu ra `Get-Process` trong PowerShell là text bảng hay object? Cách xác minh?
5. `Where-Object { $_.Age -ge 25 }` khác cách grep dòng chứa số 25 thế nào?
6. Vì sao `Format-Table` không nên nằm giữa pipeline cần tiếp tục xử lý thuộc tính?
7. Khi PowerShell chạy executable native, stdout thường trở thành loại đối tượng nào trong PowerShell pipeline?
8. Vì sao không nên gửi thẳng PSCustomObject cho ứng dụng native rồi giả định nó hiểu Name/Age?
9. Khác biệt giữa serialization CSV/JSON và format hiển thị là gì?
10. Tại sao `Import-Csv` thường tạo các thuộc tính giá trị chuỗi dù dữ liệu nguồn từng chứa số?
11. Lỗi nào có thể xuất hiện khi text UTF-8 được đọc bằng encoding không đúng?
12. PowerShell 7.4 thay đổi điều gì trong native stdout file redirection? Có khiến mọi pipeline là byte-preserving không?
13. Trong Bash, stderr có đi qua `|` mặc định không? Khi nào nên dùng `2>&1`?
14. Trong PowerShell, `2>&1` merge những loại stream nào và có thể đưa đối tượng kiểu gì vào success stream?
15. Vì sao `false | true` có thể trả mã 0 trong Bash mặc định? Cách lấy mã từng thành phần?
16. `$LASTEXITCODE` có phản ánh trạng thái mọi cmdlet PowerShell không?
17. `Where-Object` và `Sort-Object` khác nhau về khả năng xử lý streaming như thế nào?
18. Vì sao biến tăng trong `while read` sau Bash pipeline có thể không đổi bên ngoài?
19. Khi chuyển danh sách filename Unix, vì sao NUL-delimited stream phù hợp hơn LF?
20. Khi xây pipeline cho CI, những thông tin nào về môi trường và schema cần được ghi lại?

**Gợi ý:** (1) FD 1 sang FD 0, truyền byte; (2) do chương trình tự parse LF; (3) pipe truyền byte nhưng chuỗi biến Bash không chứa NUL; (4) object, dùng `Get-Member`/`GetType()`; (5) dùng thuộc tính và kiểu thay vì tìm chuỗi biểu diễn; (6) tạo formatting records; (7) thường là string theo dòng sau giải mã; (8) cần serialization; (9) dữ liệu máy đọc so với văn bản trình bày; (10) CSV không giữ kiểu dữ liệu; (11) ký tự lỗi/mojibake; (12) giữ byte trong một số trường hợp native redirect, không cho mọi object pipeline; (13) không, trừ khi redirect/merge có chủ đích; (14) Error vào Success, có thể có ErrorRecord; (15) pipeline theo lệnh cuối, dùng `PIPESTATUS`/`pipefail`; (16) không; (17) lọc từng phần tử so với cần tích lũy để sort; (18) scope/subshell; (19) tên POSIX có thể chứa LF nhưng không có NUL; (20) shell, phiên bản, encoding, locale, contract input/output, đường dẫn, mã thoát và diagnostics.

**Ghi nhớ:** Unix pipe truyền **byte**, còn công cụ có thể hiểu chúng thành **dòng văn bản**; PowerShell pipeline giữa cmdlet truyền **đối tượng**, nhưng khi đi tới file hoặc chương trình native cần **chuyển đổi** có chủ đích. Muốn tự động hóa đáng tin cậy, hãy xác định rõ **dữ liệu đang ở lớp nào, ai parse nó, khi nào mất kiểu hoặc byte, và lỗi được báo qua kênh nào**.
