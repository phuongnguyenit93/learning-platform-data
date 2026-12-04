# Chế độ phân tích biểu thức và chế độ phân tích đối số

## 1. Vấn đề: cùng ký hiệu, PowerShell có thể hiểu khác nhau

Xét hai câu lệnh:

```powershell
2 + 3
Write-Output 2+3
```

Câu thứ nhất là phép tính, cho kết quả `5`. Câu thứ hai gọi cmdlet `Write-Output` và truyền đối số văn bản `2+3`; nó **không tự tính thành 5**. Nếu muốn truyền kết quả của phép cộng, dùng:

```powershell
Write-Output (2 + 3)
```

Cả ba đều có các ký tự tương tự nhau, nhưng **ngữ cảnh cú pháp** khác nhau. Đây là chìa khóa của bài: PowerShell có **chế độ phân tích biểu thức** (*expression mode*) và **chế độ phân tích đối số** (*argument mode*). Parser có thể chuyển giữa hai chế độ trong cùng một dòng.

Bài thuộc chương **PowerShell** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Module hướng tới làm chủ môi trường dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline và mã thoát; thực hành viết script, kiểm soát tiến trình, PATH và đối chiếu Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Nhận ra khi nào parser đang hiểu **biểu thức** và khi nào đang đọc **đối số của lệnh**.
2. Giải thích kết quả của literal, toán tử, biến, dấu nháy, ngoặc đơn, mảng và hashtable.
3. Phân biệt tên tham số cmdlet với giá trị đối số và với toán tử PowerShell.
4. Gọi lệnh từ biến, dùng splatting và truyền dữ liệu không tin cậy mà không tự thực thi thành code.
5. Tách PowerShell parser khỏi bước chuyển đối số đến executable native, vốn còn phụ thuộc phiên bản/OS.
6. Viết ví dụ có thể chạy trong PowerShell 5.1 hoặc 7+, với giới hạn phiên bản được nêu rõ.

## 2. Bản đồ khái niệm: parser chuyển chế độ ở đâu?

```mermaid
flowchart TD
    A["Đọc statement / pipeline"] --> B["Phân tích theo ngữ cảnh biểu thức"]
    B --> C{"Gặp cú pháp gọi lệnh?"}
    C -->|"Không"| D["Biểu thức: literal, toán tử, biến, cú pháp tính toán"]
    C -->|"Có"| E["Command name / call operator / command invocation"]
    E --> F["Đối số: parameter, bareword, quoting, expansion"]
    F --> G{"Có ngoặc / subexpression?"}
    G -->|"Có"| H["Phân tích phần bên trong theo cú pháp biểu thức/lệnh phù hợp"]
    H --> F
    G -->|"Không"| I["Parameter binding / native argument passing"]
    D --> I
    I --> J["Thực thi cmdlet/function/script/native command"]
```

Sơ đồ là **mô hình tư duy**, không thay thế đầy đủ grammar của PowerShell. Khi gặp một lời gọi lệnh, parser chuyển sang đọc các đối số theo quy tắc command invocation. Tuy nhiên các dấu như `(...)` và `$(...)` tạo **ngữ cảnh phân tích riêng**, vì thế một dòng không có “một chế độ duy nhất” từ đầu đến cuối.

Hãy đặt ba câu hỏi trước khi sửa lỗi cú pháp:

- Ở vị trí này PowerShell đang mong đợi **một biểu thức** hay **một tên lệnh/đối số**?
- Ký hiệu `-Something` là **toán tử** hay **tên tham số của lệnh**?
- Giá trị này sẽ được PowerShell **đánh giá thành object**, **mở rộng thành chuỗi**, hay **chuyển tiếp thành argv cho native executable**?

## 3. Chế độ biểu thức (expression mode)

Trong **expression mode**, cú pháp giống một ngôn ngữ lập trình: số là số, biến được đánh giá, toán tử thực hiện phép toán và dấu ngoặc xác định ưu tiên.

```powershell
1 + 2 * 3
(1 + 2) * 3

$price = 12
$quantity = 4
$total = $price * $quantity

$total
$total -gt 40
'Power' + 'Shell'
```

Kết quả theo thứ tự là `7`, `9`, phép gán biến, `48`, `True` và chuỗi `PowerShell`. Toán tử so sánh `-gt` được hiểu trong **biểu thức**; nó không phải tên tham số của một cmdlet.

Các ngữ cảnh biểu thức phổ biến:

- Vế phải của phép gán: `$n = 2 + 3`.
- Điều kiện: `if ($n -gt 4) { ... }`.
- Các phép tính trong ngoặc: `(2 + 3)`.
- Thành phần mảng, hashtable hoặc biểu thức được xây dựng tường minh.
- Một biểu thức đứng riêng như `1 + 2` ở nơi PowerShell cho phép.

**Không suy từ việc có chữ số rằng một đối số command sẽ được tính toán.** Phân tích biểu thức phụ thuộc **vị trí cú pháp**, không chỉ loại ký tự.

## 4. Chế độ đối số (argument mode)

Khi PowerShell đã nhận ra một lời gọi lệnh, nó đọc phần tiếp theo theo quy tắc **đối số**. Nhiều barewords được hiểu như các chuỗi có thể mở rộng biến, chứ không phải biểu thức tính toán.

```powershell
Write-Output hello
Write-Output hello-world
Write-Output 2+3
Write-Output '2+3'
```

Ở đây `hello`, `hello-world` và `2+3` đều được dùng như dữ liệu đầu vào cho `Write-Output`. Trường hợp có dấu nháy đơn cũng là chuỗi `2+3`; dấu nháy đơn làm ý định rõ ràng hơn.

Mô hình thử nhanh:

| Cú pháp | Ngữ cảnh chính | Kết quả có ý nghĩa |
|---|---|---|
| `2 + 3` | Biểu thức | Số 5 |
| `Write-Output 2+3` | Đối số command | Chuỗi `2+3` |
| `Write-Output (2 + 3)` | Đối số chứa biểu thức nhóm | Số 5 |
| `$x = 2 + 3` | Vế phải phép gán | `$x` là 5 |
| `Write-Output "$x"` | Đối số là expandable string | Chuỗi `5` sau khi gán |

PowerShell có thể còn thực hiện **parameter binding và type conversion** sau khi parse. Một tham số có kiểu `[int]` có thể chuyển chuỗi số thành integer; điều ấy không có nghĩa parser đang tự đánh giá mọi text như biểu thức.

## 5. Đầu dòng và vị trí gọi lệnh quyết định nhiều thứ

Một chuỗi đặt riêng trong expression mode không biến thành một lời gọi lệnh:

```powershell
'Get-Date'
```

Đoạn này xuất ra chính chuỗi `Get-Date`. Ngược lại:

```powershell
Get-Date -Format 'yyyy-MM-dd'
```

PowerShell nhận `Get-Date` như command name; `-Format` được bind làm tên tham số và chuỗi ngày là giá trị. Khi muốn gọi một tên lệnh lưu trong biến hoặc có khoảng trắng trong đường dẫn, phải dùng **call operator** `&` (sẽ học ở phần sau).

```powershell
$commandName = 'Get-Date'
& $commandName -Format 'yyyy-MM-dd'
```

**Không có quy tắc “thêm dấu nháy vào tên command để nó được thực thi”.** Đặt tên trong dấu nháy chỉ tạo một string; để **gọi**, cần cú pháp invocation như `&`.

## 6. Toán học: điều gì xảy ra với ký hiệu `+`, `*` và dấu cách?

So sánh:

```powershell
# Expression mode:
10 + 5
10 * 5

# Argument mode:
Write-Output 10+5
Write-Output 10*5

# Ép phần cần tính trở lại expression:
Write-Output (10 + 5)
Write-Output (10 * 5)
```

Trong lời gọi `Write-Output`, `10+5` và `10*5` là các đối số dạng text, không phải phép cộng/nhân. Có thêm các token cách nhau bằng khoảng trắng cũng **không làm PowerShell tự suy toán học** trong argument mode.

Muốn truyền kết quả tính toán, **bao biểu thức trong `(...)`** hoặc tính trước:

```powershell
$calculated = 10 * 5
Write-Output $calculated
```

Điều này hữu ích khi gọi cmdlet cần một số tùy chọn, ví dụ `-Seconds (1 + 2)`, thay vì viết `-Seconds 1+2` rồi trông đợi phép cộng diễn ra.

## 7. Bareword không phải “giá trị có type cố định”

Một giá trị không có dấu nháy trong argument mode có thể được hiểu là chuỗi, còn trong expression mode cú pháp tương tự có thể là một tên lệnh hoặc lỗi biểu thức.

```powershell
Write-Output report-2026
Write-Output ready
Write-Output 'report-2026'
Write-Output 'ready'
```

Đừng gán ý nghĩa biến hoặc command invocation cho mỗi bareword. PowerShell có luật riêng cho các ký tự bắt đầu token như `$`, `@` và dấu nháy. Một số dấu câu còn có vai trò cú pháp ngoài chuỗi.

**Thực hành dễ đọc:** khi giá trị là dữ liệu văn bản, nhất là chuỗi chứa space, dấu ngoặc, ký tự đặc biệt hoặc ký hiệu toán học, hãy quote rõ. Khi giá trị là kết quả của biểu thức, hãy đặt vào biến hoặc `(...)`.

## 8. Ngoặc đơn tạo ranh giới rõ để đánh giá biểu thức

Một đối số viết dưới dạng `(...)` có thể dùng kết quả bên trong như một object được tính theo cú pháp PowerShell:

```powershell
Write-Output (4 + 6)
Write-Output ('a' + 'b')

$items = @('a', 'b', 'c')
Write-Output ($items.Count)
```

Kết quả lần lượt là `10`, `ab` và `3`. Lợi thế:

- Parser có dấu hiệu rõ phần bên trong không phải một bareword.
- Có thể dùng operator, member access, method invocation theo đúng ngữ cảnh.
- Cmdlet nhận **object kết quả** thay vì một chuỗi nguồn không được đánh giá.

`(...)` không có nghĩa lúc nào cũng chỉ thực hiện toán học; một lời gọi lệnh có thể nằm bên trong ngoặc đơn khi grammar cho phép:

```powershell
Write-Output (Get-Date -Format 'yyyy')
```

Trong trường hợp này, PowerShell thực thi `Get-Date` bên trong nhóm, lấy kết quả của command và truyền tiếp cho `Write-Output`.

## 9. Dấu nháy đơn: literal string, không nội suy biến

Trong PowerShell, single-quoted string thường giữ nguyên dấu `$` và các escape-like sequences; nó **không tự mở rộng biến**:

```powershell
$name = 'Lan'

Write-Output 'Hello $name'
Write-Output 'Line1\nLine2'
```

Kết quả là các ký tự tương ứng, không thay `$name` thành `Lan` và không biến `\n` thành xuống dòng. Đây là điểm khác với nhiều người quen C/JavaScript: **backslash không phải ký tự escape thông dụng của PowerShell strings**.

Muốn chứa dấu nháy đơn trong single-quoted string, lặp dấu nháy đơn:

```powershell
Write-Output 'It''s a literal string.'
```

Single quotes là lựa chọn thuận tiện khi hiển thị chuỗi có `$`, dấu nháy kép, dấu backslash hoặc nội dung mà bạn **không muốn PowerShell interpolation**.

## 10. Dấu nháy kép: expandable string

Double-quoted strings thường **mở rộng biến đơn giản** và hỗ trợ các escape sequences theo cú pháp PowerShell:

```powershell
$name = 'Lan'
$count = 3

Write-Output "Hello $name"
Write-Output "Count: $count"
Write-Output "Path example: C:\Temp\report.txt"
```

Với `$name='Lan'`, dòng đầu xuất `Hello Lan`. Dấu backslash trong path Windows được giữ thông thường. Đừng lầm với Bash nơi dấu `\` là escape trong nhiều ngữ cảnh.

PowerShell dùng **backtick (ASCII 0x60)** làm escape character. Trong expandable string:

```powershell
Write-Output "First`nSecond"
Write-Output "Literal dollar: `$name"
Write-Output "Quote: `"hello`""
```

Backtick trước `n`, `$` và dấu nháy kép trong code là **cú pháp PowerShell thực**, không phải backslash.

## 11. Backtick: escape và nối dòng

PowerShell dùng backtick (ASCII 0x60) để escape ký tự đặc biệt hoặc nối các dòng lệnh, thay vì dùng backslash như nhiều cú pháp Bash.

```powershell
Write-Output "A`tB"
Write-Output "First`nSecond"
Write-Output "Literal dollar sign: `$"

# Hai dòng vật lý thuộc một command:
Write-Output -InputObject `
    'ready'
```

Backtick cuối dòng rất dễ lỗi nếu có **space/comment sau nó**. Khi chia dòng nên ưu tiên ngoặc đơn, mảng hoặc splatting. Trong single-quoted string, backtick thường giữ nguyên nghĩa literal.

## 12. Whitespace, dấu chấm phẩy và pipeline

```powershell
Write-Output 'alpha beta'
Write-Output 'alpha','beta'

Write-Output 'first'; Write-Output 'second'
Write-Output 'first; second'

Write-Output 'x|y'
Write-Output 'x' | ForEach-Object { $_.ToUpperInvariant() }
```

Whitespace thường phân tách đối số trong command invocation. Dấu `;` ở ngoài string có thể tách statement; `|` nối pipeline. Bên trong chuỗi có quote, những ký tự ấy là **dữ liệu**, không phải cú pháp điều khiển.

Ở ví dụ trên, `Write-Output 'alpha','beta'` truyền một danh sách hai phần tử; **không phải cmdlet nào cũng nhận nhiều đối số positional đặt cách nhau bởi space**. Đặc biệt, `Write-Output 'alpha' 'beta'` có thể lỗi binding vì `Write-Output` không có hai tham số positional tách biệt.

Đừng dùng quy tắc “chỉ cần thêm dấu cách” để biến một bareword có toán tử thành expression; muốn tính toán, đặt phép toán trong `(...)` hoặc tính trước.

## 13. Biến `$` và bareword không đồng nghĩa

`$name` là biến PowerShell, còn bareword `name` trong một đối số thường là string:

```powershell
$name = 'Lan'
Write-Output name
Write-Output $name
Write-Output "$name"
Write-Output '$name'
```

Kết quả là `name`, `Lan`, `Lan` và `$name`. Khi cần đặt tên biến sát một hậu tố, dùng cú pháp ngoặc nhọn:

```powershell
$name = 'report'
Write-Output "${name}-final"
```

Đoạn cuối sau khi viết thành PowerShell có dạng dollar + ngoặc nhọn (`$` + `{name}`), giúp parser biết biến dừng trước `-final`. Biến `$env:PATH` đọc environment qua PowerShell provider/drive, không tương đương một biến `$PATH` kiểu Bash.

## 14. Member access: truyền object khác với in property

```powershell
$record = [pscustomobject]@{
    Name = 'report'
    Count = 3
}
$record.Name
Write-Output ($record.Count)
Write-Output "Name=$($record.Name); Count=$($record.Count)"
```

Dấu chấm trong expression mode có thể truy cập property. Trong expandable string, muốn nội suy property hoặc phép toán, hãy dùng `$(...)`. Chuỗi `"$record.Name"` không tự suy ra member access như vậy.

Có thể dùng format operator trong một biểu thức:

```powershell
Write-Output ('Name={0}; Count={1}' -f $record.Name, $record.Count)
```

Khi property phải được truyền thành **object argument**, `($record.Count)` hoặc một biến đã tính trước làm ý định rõ ràng hơn.

## 15. `$(...)`: subexpression và chuyển kiểu thành text

```powershell
$x = 7
Write-Output "Double=$($x * 2)"
Write-Output "Date=$(Get-Date -Format 'yyyy-MM-dd')"

$values = @(1, 2, 3)
Write-Output "Values=$($values -join ',')"
```

`$(...)` đánh giá statement bên trong và thu output của chúng. Trong double-quoted string, kết quả phải được **chuyển thành text**. Một collection nhiều object có thể được nối theo quy tắc string conversion; không dùng nội suy string khi cmdlet cần object/array giữ nguyên type.

PowerShell `$(...)` không đồng nghĩa hoàn toàn với command substitution của Bash, bởi ranh giới object/string, parser và expansion khác nhau.

## 16. Các toán tử so sánh và named parameters khác nhau

```powershell
5 -gt 3
'cat' -eq 'cat'
'report.txt' -like '*.txt'
'abc123' -match '\d+'

Write-Output (5 -gt 3)
Write-Output ('report.txt' -like '*.txt')
```

Các ví dụ này trả boolean `True`. Toán tử `-gt` có nghĩa logic ở ngữ cảnh biểu thức, còn `-Format` ở `Get-Date -Format 'yyyy'` là named parameter của cmdlet. Không viết `Write-Output 5 -gt 3` rồi mong parser tự tính: nó có thể gây lỗi **parameter binding**.

## 17. Named parameter và argument value có vai trò khác nhau

Một cmdlet có thể nhận các tham số theo tên, vị trí và kiểu:

```powershell
Get-Date -Format 'yyyy-MM-dd'

$text = '-Format'
Write-Output $text
Write-Output '-InputObject'
```

- `-Format` sau `Get-Date` là **parameter name** mà binder nhận diện.
- `'yyyy-MM-dd'` là giá trị đối số.
- `'-InputObject'` trong quote là **string value**, không được tự biến thành tên tham số khi được truyền làm dữ liệu.

Lỗi thường gặp là một giá trị bắt đầu bằng `-` bị hiểu thành parameter khi đặt không quote:

```powershell
Write-Output '-Warning'
```

**Type conversion diễn ra sau parsing**: nếu tham số khai báo kiểu `[int]`, binder có thể chuyển một chuỗi số thành integer, nhưng không tự tính string `'2+3'` thành phép cộng.

## 18. `--`: end-of-parameters, không vô hiệu hóa parser

PowerShell có **end-of-parameters token** `--` cho những trường hợp phù hợp: các token phía sau không tiếp tục được xem như tên tham số cmdlet.

```powershell
# Minh họa value trông giống tên tham số:
Write-Output -- -InputObject

# Cách quote tường minh, thường dễ hiểu hơn:
Write-Output '-InputObject'
```

Không nhầm `--` với `--%` (stop-parsing token có giới hạn trên Windows). `--` không làm biến mất mọi quy tắc **variable expansion, quoting hoặc argument parsing** của PowerShell.

Khi gọi native executable, `--` thường được truyền cho chương trình đích như một argument, và chính chương trình quyết định liệu nó có nghĩa “kết thúc options” hay không.

## 19. Mảng: dấu phẩy, `@(...)` và object output

Dấu phẩy có thể tạo array trong expression mode:

```powershell
$numbers = 1, 2, 3
$letters = @('a', 'b', 'c')

$numbers.GetType().Name
$numbers.Count
$letters[0]
```

PowerShell pipeline thường **enumerate** array elements khi chúng được xuất ra Success stream:

```powershell
Write-Output @(1, 2, 3)
Write-Output -NoEnumerate @(1, 2, 3)
```

Mặc dù bản render ở terminal có thể tương tự, `-NoEnumerate` giúp giữ array như một object trong output của `Write-Output`. Một downstream consumer có thể phân biệt collection object với những phần tử được xuất riêng lẻ.

`@(...)` là một biểu thức array subexpression; nó không có nghĩa rằng mọi ký tự bên trong đều là literal argument text.

## 20. Hashtable literal `@{...}`

```powershell
$settings = @{
    Name = 'report'
    Enabled = $true
    RetryCount = 3
}

$settings['Name']
$settings.Enabled
Write-Output -InputObject $settings
```

`@{...}` tạo một hashtable; dấu xuống dòng hoặc `;` có thể phân cách các entry của hashtable. Đây là **ngữ cảnh dữ liệu/biểu thức**, không phải lệnh shell tự được chạy vì có dấu ngoặc.

Phân biệt ba cấu trúc:

| Dạng | Ý nghĩa |
|---|---|
| `@('a', 'b')` | Array subexpression/literal dạng array |
| `@{ Name = 'a' }` | Hashtable literal |
| `@options` trong lời gọi lệnh | Splatting một biến chứa hashtable hoặc array |

Nếu cần JSON cho máy, serialize object bằng `ConvertTo-Json`, không coi cách formatter mặc định in hashtable là schema ổn định.

## 21. Script block `{ ... }` không phải command tự chạy ngay

Một script block là object chứa các statement có thể được thực thi khi được gọi hoặc chuyển đến một cmdlet chấp nhận script block:

```powershell
$work = { 2 + 3 }

# In một script-block object không phải lời gọi thực thi:
$work.GetType().Name

# Thực thi script block có chủ đích:
& $work

# Lệnh xử lý từng element nhận một script block:
1, 2, 3 | ForEach-Object { $_ * 2 }
```

Kết quả của `& $work` là 5. Dấu `{...}` thường dùng trong `if`, `function`, `ForEach-Object` và các cấu trúc PowerShell, nhưng **không có nghĩa mọi block đều chạy ngay lúc parser nhìn thấy**.

Đừng dùng script block được dựng từ text chưa tin cậy rồi gọi `&`: đó là thực thi code. Giữ dữ liệu ở dạng object hoặc string và chỉ thực thi logic đã được review.

## 22. Splatting: `@name` là mở rộng đối số có cấu trúc

Splatting truyền một biến chứa hashtable thành các **named parameters**, hoặc mảng thành **positional arguments**:

```powershell
$options = @{
    Format = 'yyyy-MM-dd'
}

Get-Date @options

# Ví dụ positional splatting với một function có hai tham số positional:
$values = @('alpha', 'beta')
& {
    function Show-Pair {
        param([string]$First, [string]$Second)
        Write-Output "$First + $Second"
    }

    Show-Pair @values
}
```

`@options` trong lời gọi trên không phải một chuỗi có ký tự `@`. PowerShell mở rộng các entry hashtable thành parameter/value pairs theo cơ chế binder.

**Lợi ích:** cấu trúc code rõ khi nhiều option; giảm nhu cầu xây một command string rồi parse lại. Nhưng không tự động an toàn nếu chính *tên lệnh* hoặc *parameter names* đến từ nguồn không được phép.

Khi sử dụng dữ liệu do user cung cấp, hãy **chỉ cho phép các key đã được chương trình định nghĩa**, kiểm tra type và giá trị trước khi đưa vào splatting.

## 23. Call operator `&`: tên lệnh lưu trong biến

`&` yêu cầu PowerShell **gọi** một command name, đường dẫn lệnh hoặc script block:

```powershell
$commandName = 'Get-Date'
& $commandName -Format 'yyyy'

$operation = { 6 * 7 }
& $operation
```

Lời gọi `& $commandName` thực hiện `Get-Date` và bind `-Format` như tham số. Lời gọi `& $operation` chạy script block và xuất 42.

Nếu viết:

```powershell
$commandName
```

PowerShell chỉ xuất **nội dung biến** (một string), không tự biến nó thành lệnh. Tương tự, một quoted path trỏ tới executable không tự chạy khi chỉ được đánh giá như string.

## 24. `&` không tự chia một command string thành tên và arguments

Mẫu sai phổ biến:

```powershell
$commandLine = 'Get-Date -Format yyyy'

# KHÔNG làm như vậy, nó cố tìm một command có tên chứa cả chuỗi:
# & $commandLine
```

**Call operator không re-parse nội dung string thành PowerShell source code.** Nó coi string là đối tượng xác định *command được gọi*. Thiết kế đúng:

```powershell
$command = 'Get-Date'
$format = 'yyyy'

& $command -Format $format
```

Khi cần gọi native executable, truyền **executable path và danh sách args riêng**. Không nối raw user input vào một chuỗi source rồi đưa cho `Invoke-Expression`; đó là một dạng command injection risk.

## 25. Call operator và dot sourcing `.` khác nhau về scope

Khi gọi một script block với `&`, PowerShell thường thực thi nó trong **child scope**; dùng dot sourcing `.` thường thực thi trong scope hiện tại:

```powershell
$x = 'before'
$block = { $x = 'inside' }

& $block
Write-Output "After &: $x"

. $block
Write-Output "After dot-source: $x"
```

Với script block đơn giản này, sau `&` giá trị `$x` ở caller vẫn là `before`; sau dot sourcing, nó trở thành `inside`. **Scope** không phải là một loại token quoting; đó là cách gọi code ảnh hưởng state.

Một file được dot-source có thể thay variables/functions/aliases của caller và thực thi lệnh ngay. Chỉ dot-source file **đáng tin cậy** và thật sự thuộc thư viện script được thiết kế để nạp.

## 26. `&` và lời gọi có tên chứa dấu cách

Giả sử executable hoặc script có path chứa khoảng trắng. **Quote chỉ tạo một path string**, còn call operator dùng string đó làm tên lệnh:

```powershell
# Ví dụ mang tính cấu trúc, không tự chạy file chưa xác minh:
# $exe = 'C:\Program Files\Example\example.exe'
# & $exe '-mode' 'safe'
```

Không ghép dấu nháy kép vào từng argument theo thói quen Bash khi truyền cho PowerShell cmdlets. Với native executables, PowerShell còn có tầng **native argument passing**, được trình bày sau.

## 27. Parser mode trong pipeline nhiều stage

Mỗi command trong pipeline có các **argument positions** riêng. Một expression nằm ở đầu pipeline có thể tạo giá trị để downstream command xử lý:

```powershell
1, 2, 3 | ForEach-Object { $_ * 10 }

$numbers = @(4, 5, 6)
$numbers | Where-Object { $_ -gt 4 }
```

Trong `ForEach-Object { $_ * 10 }`, dấu ngoặc nhọn là script block được cmdlet thực thi; `$_ * 10` bên trong là expression. Sau pipeline bar, `ForEach-Object` lại được parse như tên command và `{ ... }` là argument theo grammar thích hợp.

Đây là lý do không nên gán một nhãn “cả dòng là argument mode” hoặc “cả dòng là expression mode”.

## 28. Wildcard: parameter quyết định ý nghĩa dấu `*`

Trong PowerShell, dấu `*` trong một path argument **không bảo đảm shell tự mở rộng thành danh sách file** như nhiều người quen POSIX shells. Cmdlet có parameter hỗ trợ wildcard sẽ diễn giải pattern theo quy tắc của chính nó.

```powershell
# Chỉ đọc metadata của thư mục hiện tại, không chỉnh file:
Get-ChildItem -Path '.'

# Các ví dụ minh họa, kết quả tùy file thực tế:
# Get-ChildItem -Path '*.txt'
# Get-Content -LiteralPath './report[1].txt'
```

- `-Path` của nhiều FileSystem cmdlets chấp nhận wildcard.
- `-LiteralPath` biểu thị đường dẫn literal, quan trọng khi filename chứa `[`, `]`, `*`.
- Native executable có thể nhận `*.txt` như **một chuỗi** nếu chính executable không mở rộng wildcard; đừng giả định giống Bash.

Quoting ngăn một số diễn giải cú pháp ở tầng parser, nhưng **không tự tắt wildcard semantics của một parameter `-Path`**. Muốn chỉ đúng file, dùng `-LiteralPath` khi cmdlet hỗ trợ.

## 29. Redirection và pipeline là cú pháp, không phải đối số literal

PowerShell có các toán tử redirect output streams, ví dụ `>` hoặc `2>`, và dấu `|` để nối các stage. Các ký hiệu này **không đơn thuần là ký tự trong argument** nếu được đặt ở vị trí cú pháp.

```powershell
# Không ghi file:
Write-Output 'a>b'
Write-Output 'a|b'

# Các ví dụ cú pháp, chỉ tham khảo:
# Get-Date > './date-output.txt'
# Get-Item './not-found' 2> './errors.txt'
```

Nếu cần truyền ký tự `>`, `<`, `|` hoặc `;` như dữ liệu, quote string. Trong PowerShell, `<` không phải cú pháp input-redirection hỗ trợ tương đương Bash theo cùng cách.

**Không coi việc redirection an toàn là kết quả của quote ngẫu nhiên.** Muốn điều khiển stdout/stderr, phải hiểu stream và loại chương trình được gọi. PowerShell cmdlet pipeline chở object còn native commands thường phát byte/text streams.

## 30. Ranh giới thứ ba: gọi một chương trình native

Sau khi PowerShell parser đã nhận ra một lệnh, PowerShell cần **truyền đối số đến native executable** nếu command là chương trình bên ngoài. Đây là tầng khác với việc parse một PowerShell expression và khác với cmdlet parameter binding.

```mermaid
flowchart LR
    A["PowerShell source"] --> B["Parser: expression / argument mode"]
    B --> C["PowerShell arguments đã đánh giá"]
    C --> D{"Loại command"}
    D -->|"Cmdlet/function"| E["Parameter binder: named, positional, type conversion"]
    D -->|"Native executable"| F["Native argument marshalling: argv/command line theo OS/version"]
    E --> G["PowerShell objects/streams"]
    F --> H["Executable tự parse argument flags"]
```

Ví dụ, nếu một executable native yêu cầu một **mảng argv**, tốt nhất là tách rõ đường dẫn executable và từng argument:

```powershell
# Khung minh họa, không chạy vì chưa có executable đã kiểm chứng:
# $exe = '/absolute/path/to/trusted-tool'
# $arguments = @('--name', 'alpha beta', '--count', '3')
# & $exe @arguments
```

PowerShell xử lý cú pháp trước; sau đó việc giữ nguyên ranh giới đối số còn tùy PowerShell/OS và chương trình đích. **Không tự build command line text** khi bạn có thể truyền arguments tách biệt.

## 31. Windows PowerShell 5.1 và PowerShell 7.3+ có native argument passing khác nhau

Những vấn đề nổi bật khi gọi native executables:

| Môi trường | Điều đáng lưu ý |
|---|---|
| Windows PowerShell 5.1 | Legacy native argument passing; quote và empty args có các giới hạn cũ |
| PowerShell 7.0–7.2 | Một số hành vi cũ vẫn có thể ảnh hưởng; kiểm tra bản cụ thể |
| PowerShell 7.3+ | Có cơ chế native argument passing cải tiến và preference `$PSNativeCommandArgumentPassing` |
| Windows trong PowerShell 7.3+ | Chế độ `Windows` có xử lý tương thích cho một số loại command/file đặc thù |
| Linux/macOS với PowerShell mới | Thường dùng truyền argv theo cơ chế phù hợp native process trên Unix |

`$PSNativeCommandArgumentPassing` có các chế độ như `Legacy`, `Standard` và `Windows` tùy phiên bản/nền tảng. Không tự giả định biến này có trong Windows PowerShell 5.1.

Kiểm tra an toàn, chỉ đọc:

```powershell
$PSVersionTable.PSVersion

if ($PSVersionTable.PSVersion -ge [version]'7.3') {
    Write-Output "Native passing mode: $PSNativeCommandArgumentPassing"
}
```

Các edge cases phải kiểm thử thực tế khi nâng phiên bản: **empty-string arguments**, **embedded double quotes**, whitespace, non-ASCII/Unicode và native tools dùng parser riêng như `cmd.exe` hoặc batch files.

## 32. `--%`: stop-parsing token có phạm vi hẹp

PowerShell hỗ trợ **stop-parsing token** `--%` cho một số tình huống gọi native commands trên Windows. Nó làm phần còn lại của command line được xử lý theo cơ chế literal hơn, với các ngoại lệ như mở rộng `%ENVVAR%` theo kiểu Windows.

```powershell
# Ví dụ minh họa CHỈ trên Windows, không tự chạy:
# native-tool.exe --% /special:(value) &literal
```

Điều cần phân biệt:

- `--%` **không dành cho mọi cmdlet/function**.
- Trên nền tảng không phải Windows, **không dựa vào** nó.
- Khi dùng, bạn hạn chế khả năng dùng cú pháp biến/biểu thức PowerShell để xây phần arguments phía sau.
- Nó không an toàn hơn về mặt input nếu executable đích còn có parser riêng và dữ liệu không tin cậy được ghép vào.
- Không nhầm nó với token `--` dùng end-of-parameters.

Với script portable, ưu tiên **argument array**, quote rõ và kiểm thử cách native executable nhận argv thay vì dùng `--%` như một giải pháp tổng quát.

## 33. Native argv với khoảng trắng, quote và argument rỗng

Các giá trị:

```powershell
$arguments = @(
    'alpha beta'
    'quoted "value"'
    ''
    'C:\Temp\report.txt'
)
```

Về logic, đây là **bốn phần tử** trong một array của PowerShell. Khi chuyển sang native executable, phiên bản và OS quyết định liệu các argument có được giữ nguyên như mong đợi.

Không suy từ việc một array có 4 phần tử rằng executable nhận đúng 4 argv trong mọi bản PowerShell/Windows, nhất là với legacy native argument passing. Khi API yêu cầu giữ ranh giới chính xác, **kiểm thử argv bằng một executable echo-arguments đáng tin cậy của dự án**, với phiên bản PowerShell và OS đích.

**Không tự thêm dấu nháy kép quanh từng array element** nếu chưa hiểu marshalling. Dấu quote literal trong dữ liệu khác với quote dùng để nhóm các token nguồn; double-quoting thủ công có thể tạo ký tự quote dư hoặc phá parsing.

## 34. Đối số PowerShell và parser của `cmd.exe` không trộn làm một

Một lệnh như:

```powershell
# Chỉ mô tả cấu trúc, không thực thi:
# & 'cmd.exe' '/c' 'echo hello & echo world'
```

đi qua **hai parser**: trước tiên PowerShell phân tích arguments, sau đó `cmd.exe` hiểu phần command text sau `/c` theo grammar riêng. Dấu `&` trong nội dung command text có thể là dấu phân tách lệnh của `cmd.exe`, dù PowerShell đã truyền cả chuỗi ấy như một argument.

Tương tự với:

- `bash -c 'source text'`: Bash parse text lần nữa.
- `pwsh -Command 'source text'`: PowerShell process con parse text lần nữa.
- `Invoke-Expression`: PowerShell parse một string như code.
- Một SQL interpreter, template engine hoặc config interpreter: có grammar riêng.

Vì vậy **không có cơ chế quote duy nhất chống injection qua mọi tầng parser**. Tránh truyền raw user input vào tham số “command text”; dùng APIs/data arguments, whitelist và cấu trúc rõ.

## 35. Format operator `-f`: đặt trong biểu thức

PowerShell có toán tử định dạng string `-f`:

```powershell
'Total={0}' -f (2 + 3)
'Name={0}, Count={1}' -f 'report', 3

Write-Output ('Total={0}' -f (2 + 3))
```

Kết quả bao gồm `Total=5` và `Name=report, Count=3`. Dạng có `Write-Output` đặt biểu thức `-f` trong ngoặc để parser không nhầm nó thành argument/parameter token của cmdlet.

Để tránh lỗi về thứ tự ưu tiên, hãy sử dụng **dấu ngoặc rõ ràng** khi format operator có nhiều giá trị và phép tính:

```powershell
$name = 'report'
$count = 2 + 3
Write-Output ('{0}: {1}' -f $name, $count)
```

## 36. Boolean và null: `$true`, `$false`, `$null` là giá trị đặc biệt

Trong PowerShell:

```powershell
$enabled = $true
$disabled = $false
$missing = $null

Write-Output $enabled
Write-Output 'true'
Write-Output ($null -eq $missing)
```

`$true` là boolean, còn bareword/quoted `true` trong argument mode thường là một string. `$null` là sentinel không có giá trị, không phải chuỗi `'null'`.

Trong các ví dụ điều kiện, dùng `if ($enabled) { ... }`; để truyền dữ liệu boolean cho cmdlet, dùng giá trị `$true`/`$false`. Tránh phụ thuộc parameter binder chuyển một chuỗi bất kỳ thành boolean theo quy tắc không rõ cho người đọc.

Một expression ở đầu statement có cú pháp riêng, còn word `true` không dấu dollar không phải một literal boolean PowerShell tương đương.

## 37. Toán tử dấu phẩy và object enumeration

Trong expression mode, dấu phẩy có vai trò xây array:

```powershell
$pair = 10, 20
$pair.Count
$pair[1]

$singleArray = ,42
$singleArray.Count
```

`,42` là **unary comma** tạo một array chứa một element. Điều này có ích khi cần giữ một object dưới dạng một collection một phần tử.

Khác với Bash command argument splitting, việc một PowerShell array có 2 phần tử không có nghĩa mỗi nơi nó xuất hiện sẽ luôn truyền đúng hai arguments. Hành vi còn tùy **cmdlet parameter binding**, **pipeline enumeration**, splatting và native argument passing.

## 38. Một statement có thể chứa nhiều ngữ cảnh parsing

```powershell
$threshold = 10

$values = @(3, 12, 5, 20)
$values |
    Where-Object { $_ -gt $threshold } |
    ForEach-Object { "Value=$($_ * 2)" }
```

Phân tích từng tầng:

1. `$threshold = 10`: phép gán trong expression context.
2. `@(...)`: array expression.
3. `Where-Object`: command name sau pipeline.
4. `{ $_ -gt $threshold }`: script block argument; biểu thức so sánh bên trong.
5. `ForEach-Object`: command name ở stage kế tiếp.
6. `"Value=$($_ * 2)"`: expandable string chứa subexpression.

Dữ liệu vẫn là PowerShell objects giữa các stage; chỉ ở chỗ tạo string cuối mới hình thành presentation text. **Không tìm một quy tắc phân tích duy nhất áp cho mọi token trong toàn pipeline.**

## 39. So sánh với Bash: đừng dịch từng dấu một

| Nhu cầu | Bash | PowerShell |
|---|---|---|
| Cộng hai số | `$((2 + 3))` | `2 + 3` |
| Truyền kết quả cho lệnh | `printf '%s\n' "$((2 + 3))"` | `Write-Output (2 + 3)` |
| Literal string có dấu dollar | `'$HOME'` | `'$HOME'` |
| Biến môi trường | `$PATH` | `$env:PATH` |
| Escape ngoài quote | Backslash thường được dùng | Backtick là escape character riêng |
| Command substitution | `$(command)` | `$(...)` subexpression, có object semantics |
| Command options | `-x`/`--long` do executable hiểu | Cmdlet named parameters do PowerShell binder hiểu |
| Array | `items=(a b)` | `$items = @('a','b')` |
| Gọi lệnh từ tên trong biến | `"$command" "$arg"` | `& $command $arg` |
| Truyền array arguments | `"${items[@]}"` | `@items` splatting khi gọi |
| Redirect output | `>`, `2>` | `>`, `2>` (stream semantics khác) |
| Phân tích wildcard | Shell có filename expansion | Tùy parameter/cmdlet hoặc native executable |
| Source thư viện | `source file` hoặc `. file` | `. ./file.ps1` (dot sourcing scope) |

Một số ký hiệu giống nhau nhưng semantics khác (như `$()` và `-Name`). Hãy hỏi **shell nào đang parse code**, rồi mới chuyển ví dụ.

## 40. Bảo mật: coi dữ liệu là dữ liệu, không “chạy thử” bằng eval

Sai lầm nguy hiểm:

```powershell
# Không làm vậy với dữ liệu do người dùng cung cấp:
# $cmdText = "Get-Item $untrustedPath"
# Invoke-Expression $cmdText
```

`Invoke-Expression` parse và thực thi text thành PowerShell code. Nếu input chứa dấu `;`, `|`, `$()` hoặc các construct khác, dữ liệu có thể biến thành câu lệnh. Không có chiến lược thêm dấu nháy tùy ý nào bảo đảm an toàn khi cứ liên tục xây command source từ text không tin cậy.

Cách đúng với những đường dẫn được phép đọc:

```powershell
# Chỉ minh họa; file phải là path được ứng dụng cho phép:
# Get-Item -LiteralPath $trustedFilePath -ErrorAction Stop
```

Cách đúng khi command phải được chọn động là **allowlist và argument values riêng**:

```powershell
$allowed = @{
    today = 'Get-Date'
}
$key = 'today'

if (-not $allowed.ContainsKey($key)) {
    throw 'Lệnh không được cho phép.'
}

& ($allowed[$key]) -Format 'yyyy-MM-dd'
```

Không dùng name/path của executable đến từ input chưa tin cậy để chạy `&`. Allowlist chỉ là một lớp; vẫn phải kiểm soát quyền truy cập của executable và các arguments có khả năng chọn file, script hoặc lệnh con.

## 41. Phân biệt parse error, binding error và lỗi lúc thực thi

Ba tầng lỗi có thể xuất hiện khác nhau:

| Tầng | Ví dụ minh họa | Điều cần tìm |
|---|---|---|
| **Parser** | Thiếu dấu ngoặc kép, ngoặc tròn hoặc script block chưa đóng | Lỗi `ParserError` trước khi statement hợp lệ được chạy |
| **Parameter binding** | Sai tên tham số, thiếu giá trị, không chuyển được kiểu | `ParameterBindingException` hoặc lỗi binder liên quan |
| **Runtime/command** | File không tồn tại, quyền bị từ chối, native exit nonzero | Exception/error record/`$LASTEXITCODE` theo loại command |

```powershell
# Cú pháp hợp lệ, nhưng file tùy môi trường có thể không tồn tại:
# Get-Item -LiteralPath './missing-file.txt' -ErrorAction Stop

# Cú pháp hợp lệ nhưng tên parameter không thuộc Write-Output:
# Write-Output -DefinitelyNotAParameter 1

# Sai cú pháp parse, chỉ để nhận diện:
# Write-Output "unfinished
```

Đừng kết luận mode parser sai chỉ vì một cmdlet báo `ParameterBindingException`: parser có thể đã phân tích câu lệnh hợp lệ, nhưng **cmdlet không có tham số đó**.

PowerShell cmdlets có thể phát **non-terminating errors**; khi cần fail-fast, dùng `-ErrorAction Stop` với cmdlet hỗ trợ. Với native executable, `$LASTEXITCODE` phản ánh mã thoát theo cơ chế gọi và phiên bản, không được tự đồng nhất với `$?` hoặc terminating exception trong mọi ngữ cảnh.

## 42. Quan sát parser mà không chạy lệnh

PowerShell cung cấp .NET API phân tích source code thành AST và tokens. Đây là **phương pháp quan sát**, không cần chạy lệnh nguồn được phân tích:

```powershell
$source = 'Write-Output 2+3'

$tokens = $null
$parseErrors = $null

$ast = [System.Management.Automation.Language.Parser]::ParseInput(
    $source,
    [ref]$tokens,
    [ref]$parseErrors
)

$tokens | Select-Object Kind, Text
Write-Output "Parser errors: $($parseErrors.Count)"
Write-Output "AST root: $($ast.GetType().Name)"
```

`Parser.ParseInput` chỉ **parse text**; nó không thực thi `Write-Output 2+3`. Có thể thay `$source` bằng chuỗi được phép phân tích rồi so sánh tokens/AST mà không chạy code ấy.

**Giới hạn:** một danh sách token không luôn giải thích toàn bộ semantics của runtime. Type conversion, dynamic parameters, command discovery, culture và native argv marshalling nằm ở các lớp khác. Với bài học, dùng parser API để kiểm tra **cú pháp**, sau đó dùng một cmdlet thuần không side effect để hiểu kết quả chạy thật.

## 43. Thực hành A — dự đoán kết quả trước khi chạy

Chạy trong PowerShell 5.1 hoặc 7+:

```powershell
2 + 3
Write-Output 2+3
Write-Output (2 + 3)

7 * 4
Write-Output 7*4
Write-Output (7 * 4)
```

**Nhiệm vụ:** ghi ra kiểu kết quả mong đợi (number hay string) trước khi chạy từng dòng.

| Biểu thức | Dự đoán |
|---|---|
| `2 + 3` | Number 5 |
| `Write-Output 2+3` | String `2+3` |
| `Write-Output (2 + 3)` | Number 5 |
| `7 * 4` | Number 28 |
| `Write-Output 7*4` | String `7*4` |
| `Write-Output (7 * 4)` | Number 28 |

**Giải thích:** có command invocation thì bareword argument thường được hiểu như expandable string; nhóm `(...)` tạo ngữ cảnh biểu thức để tính toán trước khi chuyển kết quả.

## 44. Thực hành B — quote và nội suy biến

```powershell
$name = 'Mai'

Write-Output 'Hi $name'
Write-Output "Hi $name"
Write-Output "Hi $($name.ToUpperInvariant())"
Write-Output "Literal: `$name"
```

**Kỳ vọng:** single-quoted string giữ nguyên `$name`; double-quoted string thay bằng `Mai`; subexpression gọi method tạo `MAI`; backtick trước dollar trong double quotes khiến `$name` được hiển thị literal.

**Bài mở rộng:** thay `$name` bằng string chứa dấu cách hoặc dấu quote. Vì sao dùng biến để giữ dữ liệu và truyền object trực tiếp an toàn/dễ kiểm thử hơn việc xây lại code bằng string?

## 45. Thực hành C — mảng, hashtable và parameter splatting

```powershell
$numbers = @(4, 7, 10)
Write-Output ($numbers.Count)
Write-Output ($numbers[1] * 2)

$options = @{
    Format = 'yyyy-MM-dd'
}
Get-Date @options
```

**Kỳ vọng:** ba phần tử, `7 * 2` thành 14, format date theo tham số được splat. Mảng có type và giá trị riêng; `@options` trong command position biến các entry trong hashtable thành named arguments.

**Câu hỏi:** nếu viết `Get-Date '$options'` có cùng kết quả không? Không; đó chỉ là một literal string. Nếu viết `Get-Date -Format 1+2`, `1+2` được nhìn như string, không là phép cộng để thành 3.

## 46. Thực hành D — gọi lệnh từ biến mà không eval

```powershell
$commands = @{
    date = 'Get-Date'
}
$selected = 'date'
$format = 'yyyy'

if (-not $commands.ContainsKey($selected)) {
    throw 'Unknown command key.'
}

& ($commands[$selected]) -Format $format
```

**Kỳ vọng:** in năm hiện tại dưới dạng chuỗi. Không có `Invoke-Expression`: code đã chọn sẵn cmdlet được phép và tham số được truyền riêng.

**Mở rộng:** cố tình đổi `$selected` thành một key không nằm trong map; script ném lỗi theo allowlist, **không** thử chạy giá trị đầu vào như một command name.

## 47. Thực hành E — object property so với text

```powershell
$item = [pscustomobject]@{
    Name = 'inventory'
    Count = 12
}

Write-Output ($item.Count)
Write-Output "Count=$($item.Count)"
Write-Output ('Count={0}' -f $item.Count)
```

Ba dòng hiển thị thông tin số lượng, nhưng **kiểu output** khác nhau:

- `($item.Count)` truyền integer object (12).
- `"Count=$($item.Count)"` là expandable string.
- `('Count={0}' -f $item.Count)` là kết quả string formatting trong expression.

Trong pipeline, kiểu object là quan trọng: một cmdlet cần tính tổng sẽ không coi chuỗi `Count=12` là số 12 nếu không có parse riêng.

## 48. Thực hành F — xem AST và token của hai cách viết

```powershell
$examples = @(
    '2 + 3'
    'Write-Output 2+3'
    'Write-Output (2 + 3)'
)

foreach ($source in $examples) {
    $tokens = $null
    $errors = $null

    $ast = [System.Management.Automation.Language.Parser]::ParseInput(
        $source,
        [ref]$tokens,
        [ref]$errors
    )

    Write-Output "SOURCE: $source"
    Write-Output "AST: $($ast.GetType().Name); Errors: $($errors.Count)"
    $tokens | Select-Object Kind, Text
}
```

**Quan sát:** các chuỗi được parse nhưng **không được chạy**. So sánh `Kind`/`Text` của token và cấu trúc AST để hiểu parser phân biệt vị trí command/argument và biểu thức.

Nếu một token nhìn “giống số” hay “giống toán tử”, đừng chỉ dựa vào nhãn token để suy kiểu cuối của cmdlet output: vẫn cần xét AST, parameter binder và runtime semantics.

## 49. Thực hành G — phân loại sự cố native argument passing

Đây là bài **phân tích**, không yêu cầu chạy một executable không có sẵn. Giả sử một công cụ native `trusted-tool` nhận arguments:

```text
argv[0] = --title
argv[1] = alpha beta
argv[2] = --tag
argv[3] = x"y
argv[4] = (empty string)
```

Một cấu trúc PowerShell để biểu diễn **ý định** ấy là:

```powershell
$nativeArgs = @(
    '--title'
    'alpha beta'
    '--tag'
    'x"y'
    ''
)

# Chỉ là khuôn mẫu, KHÔNG tự chạy executable chưa xác minh:
# & $trustedExecutable @nativeArgs
```

**Nhiệm vụ:**

1. Đếm các phần tử array và nhận diện phần tử có space, quote, empty string.
2. Giải thích tại sao ghép `$nativeArgs -join ' '` sẽ làm mất khả năng phân biệt argument boundaries.
3. Kiểm tra version với `$PSVersionTable.PSVersion`. Nếu là PowerShell 7.3+, xem `$PSNativeCommandArgumentPassing`; không mặc định có preference ở Windows PowerShell 5.1.
4. Nếu thay `trusted-tool` bằng `cmd.exe /c ...`, có thêm parser nào? Khi đó phải bảo vệ input như thế nào?

**Đáp án định hướng:** có 5 element; join thành một dòng text không giữ argv shape; cần kiểm thử marshalling trên OS/version; `cmd.exe` hoặc shell lồng trong native executable có thể parse text một lần nữa, nên tránh truyền command source từ dữ liệu không tin cậy.

## 50. Bảng xử lý lỗi parser và đối số PowerShell

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| `Write-Output 2+3` không trả 5 | Bareword trong argument mode | `Write-Output (2 + 3)` |
| `Write-Output 5 -gt 3` báo lỗi | `-gt` bị đặt ở argument/parameter context | `Write-Output (5 -gt 3)` |
| `'$name'` không thay bằng tên | Single-quoted string literal | Double quote hoặc truyền biến |
| `"$item.Name"` không in property đúng | Không tự evaluate member access trong interpolation | `"$($item.Name)"` |
| `-Format` bị hiểu sai | Name/value/positional binding không đúng | Dùng named parameters rõ |
| Đối số chứa space bị tách | Thiếu quoting hoặc native marshalling khác mong đợi | Quote/truyền array args, kiểm thử argv |
| `'Get-Date'` chỉ in chữ | Quoted string là biểu thức, không phải invocation | `& 'Get-Date'` |
| `& $commandLine` không chạy | String chứa cả command và args bị coi là tên lệnh | Tách command/arguments riêng |
| `@options` không được hiểu | Splatting chỉ có nghĩa ở command invocation phù hợp | Kiểm tra biến là hashtable/array |
| `@{...}` không giống `@options` | Hashtable literal vs splatting | Hiểu ngữ cảnh parse |
| `Write-Output $obj.Property` không như dự định | Member access/argument parsing khác ngữ cảnh | `Write-Output ($obj.Property)` |
| Output array bị tách thành nhiều item | Success stream enumeration | `-NoEnumerate` hoặc API nhận array object |
| `Get-Content 'name[1].txt'` sai file | Parameter `-Path` có wildcard semantics | `-LiteralPath` |
| Gọi native file có dấu quote hoặc arg rỗng lỗi | Legacy native argument passing | Test 5.1/7.3+, kiểm tra argv mode |
| `$PSNativeCommandArgumentPassing` không tồn tại | PowerShell quá cũ | Guard version, đừng phụ thuộc preference |
| `--%` gây lỗi trên Unix | Stop-parsing token có phạm vi Windows | Không dùng portable scripts như mặc định |
| `--` không giải quyết nested command parser | Native executable vẫn parse options/source | Dùng API/dữ liệu theo command contract |
| Truyền dấu `;` vào shell con gây chạy thêm lệnh | Shell con parse argument như source text | Không dùng command-text argument với input chưa kiểm tra |
| `Invoke-Expression` chạy cả đoạn không mong muốn | String được parse lại thành code | Dùng `&` + args/data và allowlist |
| Cú pháp hợp lệ nhưng cmdlet lỗi parameter | Parameter binder, không nhất thiết parser | Kiểm tra tên, kiểu và parameter sets |
| Code chạy trên 7.4 nhưng sai trên 5.1 | Syntax/host/native semantics khác | Test đúng version và fallback |
| String formatting `-f` bị hiểu sai | Operator đặt tại argument position | Bao `(...)` hoặc tính trước |
| Pipe làm dữ liệu đổi hình dạng | Object enumeration/formatting | Kiểm tra object type và stream |
| Ký tự dấu nháy trong filename hỏng | Sai tầng quoting/path literal | Truyền biến và `-LiteralPath` khi hỗ trợ |

**Quy trình chẩn đoán:** xác định version/OS → xem command hay expression tại vị trí lỗi → phân biệt token và argument boundaries → kiểm tra binder/type → nếu native thì kiểm tra argv của executable → chỉ sau đó mới xem lỗi runtime. Không chọn `Invoke-Expression` như cách “sửa” cú pháp.

## 51. Checklist khi viết PowerShell có nhiều arguments

1. **Xác định parser context** ở từng vị trí: expression hay command/argument.
2. **Dùng `(...)` cho phép tính/property**, thay vì trông đợi bareword được đánh giá.
3. **Quote dữ liệu văn bản có ký tự đặc biệt** và dùng biến cho giá trị động.
4. **Phân biệt single và double quote**: literal vs expansion.
5. **Dùng `$(...)` cho property/expression trong expandable strings**.
6. **Không dùng backslash làm escape chung** trong PowerShell; lưu ý backtick và lỗi line continuation.
7. **Phân biệt `-gt` operator với `-Format` cmdlet parameter**.
8. **Không nhầm `@(...)`, `@{...}` và `@options` splatting**.
9. **Dùng `&` để gọi command path/name từ biến**, không đánh giá một string có command text.
10. **Không dùng `Invoke-Expression` để ghép user input thành lệnh**.
11. **Splat named arguments khi có nhiều options**; allowlist key được phép.
12. **Dùng `-LiteralPath` nếu muốn filename literal**, không tin quoting tự vô hiệu wildcard parameter.
13. **Giữ object và type trong pipeline** tới bước serialization/presentation.
14. **Hiểu array enumeration**; dùng `-NoEnumerate` khi một array object cần được giữ nguyên.
15. **Chụp native exit code đúng lúc** và phân biệt parse/binder/runtime errors.
16. **Test đúng PowerShell version**: WinPS 5.1 vs PowerShell 7.3+ với native argv.
17. **Không coi `--%` là escape portable**; chỉ dùng khi hiểu giới hạn Windows/native.
18. **Không ghép argv array thành một string** nếu ranh giới đối số quan trọng.
19. **Tránh shell lồng nhau khi có thể**; mỗi `-c`, `/c`, `-Command` có grammar mới.
20. **Không tự chạy lệnh thử gây side effect** để chẩn đoán parser; dùng `ParseInput` hoặc cmdlets thuần.
21. **Kiểm tra empty arg, quotes, Unicode và whitespace** trên OS thực trước khi triển khai native calls.
22. **Dùng đường dẫn executable tin cậy** và tránh để input lựa chọn command tùy ý.
23. **Viết ví dụ có output mong đợi** để kiểm tra rõ khác biệt giữa string và number/object.
24. **Không đánh đồng successful parsing với successful command execution**.

## 52. Câu hỏi ôn tập

1. Vì sao `2 + 3` khác `Write-Output 2+3`?
2. Expression mode thường xuất hiện ở các vị trí nào?
3. Khi nào PowerShell chuyển sang argument mode?
4. PowerShell có thể chuyển lại sang expression context trong cùng một command không?
5. `Write-Output (2 + 3)` truyền number hay text literal `2 + 3`?
6. Vì sao `'Get-Date'` không chạy lệnh?
7. Call operator `&` có vai trò gì?
8. Vì sao `& 'Get-Date -Format yyyy'` không tương đương `Get-Date -Format yyyy`?
9. Khi nào `$name` và `'name'` cho kết quả khác nhau?
10. Single quote và double quote khác nhau ở interpolation thế nào?
11. Escape character thường gặp của PowerShell là ký tự nào?
12. Vì sao backtick ở cuối dòng có thể dễ lỗi?
13. Muốn nội suy `$obj.Name` trong double-quoted string phải làm sao?
14. `$(...)` là gì? Có phải luôn tạo text không?
15. `-eq` và `-Format` giống nhau vì cùng bắt đầu `-` không?
16. Dấu `;` có thể làm gì ngoài chuỗi?
17. `--` và `--%` giống nhau ở điểm nào và khác ở đâu?
18. Sự khác nhau giữa `@(...)` và `@{...}`?
19. Splatting `@params` có tác dụng gì?
20. Dấu phẩy trong expression mode tạo gì?
21. Một array object có luôn được giữ nguyên khi xuất qua pipeline không?
22. Dấu ngoặc nhọn `{...}` có phải tự chạy mọi nơi không?
23. Dot sourcing và call operator khác nhau về scope thế nào?
24. Vì sao `-LiteralPath` có ích với filename chứa `[` và `]`?
25. Wildcard expansion có luôn do PowerShell shell tự thực hiện không?
26. Sau parser, cmdlet parameter binder làm gì?
27. Native argument passing là tầng nào?
28. PowerShell 7.3+ có preference gì giúp xem/chọn native argument passing mode?
29. Điều gì khó ở empty-string args trên legacy Windows PowerShell?
30. Vì sao PowerShell array args không nên bị nối thành một string?
31. Nếu truyền text cho `cmd.exe /c`, còn parser nào tham gia?
32. `Invoke-Expression` có rủi ro gì khi nhận dữ liệu chưa tin cậy?
33. Làm thế nào parse PowerShell source mà không chạy nó?
34. Khi gặp `ParameterBindingException`, có chắc là parse error không?
35. Nêu một công thức an toàn để gọi command có trong allowlist với named arguments.
36. Một pipeline có `Where-Object { $_ -gt 4 }` chứa những ngữ cảnh parsing nào?

**Gợi ý:** (1) phép cộng so với bareword argument; (2) vế phải gán/điều kiện/ngoặc; (3) khi gặp invocation; (4) có, ngoặc và subexpression; (5) number; (6) literal string; (7) gọi tên lệnh/path/script block; (8) `&` không re-parse string thành command source; (9) variable vs literal/bareword; (10) single không nội suy, double có; (11) backtick; (12) space/comment sau escape; (13) `"$($obj.Name)"`; (14) subexpression, có thể trả object; (15) không, operator vs parameter; (16) tách statement; (17) đều liên quan arguments nhưng `--%` Windows/native-specific; (18) array vs hashtable; (19) mở rộng arguments; (20) array; (21) không; (22) không; (23) child scope vs current scope; (24) không wildcard; (25) không; (26) bind tên/vị trí/kiểu; (27) chuyển args cho executable; (28) `$PSNativeCommandArgumentPassing`; (29) có thể bị mất/diễn giải khác; (30) làm mất ranh giới; (31) parser của cmd.exe; (32) code injection; (33) Parser.ParseInput; (34) không; (35) `& ($allowlist[$key]) -Name $value` sau validate; (36) command invocation và script block expression.

## 53. Bốn nguyên tắc để code tự động hóa dễ kiểm chứng

1. **Biểu thức được đánh giá ở nơi cú pháp cho phép**, không theo ý định chủ quan của người viết. Hãy nhóm toán học và member access bằng `(...)` hoặc tính trước.
2. **Đối số của PowerShell command cần parameter binding**, còn đối số native cần cơ chế argv truyền cho process khác; chúng là hai tầng khác nhau.
3. **Command name, args và code source phải tách biệt**. Dùng `&` với command đáng tin cậy và argument values riêng; không biến data thành code bằng `Invoke-Expression`.
4. **Phiên bản và OS là một phần của hợp đồng** khi gọi native executable, đặc biệt với quote, empty strings, executable nhận command text và options.

Kiểm thử tối thiểu một CLI tự động hóa nên gồm: chuỗi có space, dấu nháy, dấu `$`, Unicode, argument rỗng, file path chứa `[`/`]` và mã lỗi native. Kết quả phải giữ object/argv boundaries đúng hợp đồng chứ không chỉ “trông đúng” khi nhìn terminal.

## 54. Kết luận

PowerShell không thể được hiểu chính xác bằng cách coi mọi thứ sau tên lệnh là text thuần hoặc bằng cách coi cả dòng là một biểu thức. **Expression mode** cho phép số, phép toán, member access và các cấu trúc dữ liệu được đánh giá. **Argument mode** phục vụ việc gọi lệnh với barewords, variables, quoted strings, parameters và những ranh giới mà parser nhận diện. Dấu ngoặc, subexpression, script block và pipeline có thể tạo những ngữ cảnh khác nhau ngay trong một statement.

Khi thiết kế script cho module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, hãy hỏi rõ: *PowerShell đang parse gì? Binder nhận kiểu nào? Native executable thật sự thấy những arguments nào?* Ba câu hỏi ấy giúp tránh lỗi quoting, nhầm toán tử với parameter, mất ranh giới đối số và injection. **Tách dữ liệu khỏi cú pháp thực thi, kiểm thử đúng phiên bản và giữ output có kiểu rõ ràng** là nền tảng để tự động hóa PowerShell an toàn, dễ đọc và có thể xác minh.
