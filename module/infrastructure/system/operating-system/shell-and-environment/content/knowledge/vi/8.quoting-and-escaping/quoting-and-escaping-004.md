# Chuỗi nguyên văn và chuỗi mở rộng trong PowerShell

Hai dòng `'Xin chào, $name'` và `"Xin chào, $name"` rất giống nhau nhưng không có cùng ý nghĩa trong PowerShell. Dòng đầu giữ nguyên các ký tự `$name`. Dòng sau tìm biến có tên `name` rồi thay tham chiếu bằng giá trị của biến. Nếu không phân biệt được hai cách tạo chuỗi này, bạn có thể in sai thông báo, ghép sai đường dẫn, làm hỏng mẫu regex hoặc gửi đối số ngoài dự định cho chương trình.

Trong chương **Trích dẫn và ký tự** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này đi sâu vào **chuỗi nguyên văn** (*literal string*) và **chuỗi mở rộng** (*expandable string*) của PowerShell. Đây là nền tảng để sử dụng quoting, biến môi trường, đường dẫn, pipeline và script một cách an toàn, có thể kiểm tra. Những phần cuối sẽ so sánh với Bash vì hai shell có quy tắc escape khác nhau.

Sau bài học, bạn có thể:

- Chọn đúng nháy đơn, nháy kép hoặc here-string cho từng loại dữ liệu.
- Phân biệt ký tự nguyên văn, tham chiếu biến, nội suy biểu thức và ký tự escape.
- Dùng dấu nháy lặp, backtick, `$(...)` và `${name}` đúng ngữ cảnh.
- Giữ nguyên đường dẫn Windows, regex, JSON hay mẫu văn bản nhiều dòng khi cần.
- Truyền chuỗi thành đối số cho cmdlet và chương trình ngoài mà không phân tích lại dữ liệu như lệnh.
- Chẩn đoán lỗi quoting và kiểm chứng ký tự thực tế chương trình nhận được.

## 1. Thử nghiệm mở đầu: cùng một chuỗi nguồn, hai kết quả

Mở một phiên PowerShell và chạy:

```powershell
$name = 'Linh'

Write-Output 'Xin chào, $name'
Write-Output "Xin chào, $name"
```

Kết quả:

```text
Xin chào, $name
Xin chào, Linh
```

PowerShell có các kiểu tạo chuỗi quan trọng sau:

| Cú pháp | Loại chuỗi | Hành vi chính |
| --- | --- | --- |
| `'nội dung'` | Chuỗi nguyên văn, single-quoted | Giữ dấu `$` và phần lớn nội dung như dữ liệu |
| `"nội dung"` | Chuỗi mở rộng, double-quoted | Có thể nội suy biến và biểu thức |
| `@' ... '@` | Here-string nguyên văn | Nội dung nhiều dòng, không nội suy |
| `@" ... "@` | Here-string mở rộng | Nội dung nhiều dòng, có thể nội suy |

Nháy đơn hay nháy kép là một phần của **cú pháp mã nguồn**. Khi chuỗi đã được tạo, bản thân cặp dấu bao chuỗi thông thường **không** nằm trong giá trị chuỗi cuối cùng.

Điều quan trọng hơn: **“nguyên văn” chỉ nói về bước PowerShell tạo chuỗi**. Khi giá trị được chuyển cho parser JSON, regex engine, một cmdlet hỗ trợ wildcard hoặc chương trình ngoài, tầng xử lý tiếp theo vẫn có thể diễn giải các ký tự bên trong.

## 2. Chuỗi nháy đơn: giữ nguyên biến, dấu gạch chéo và mẫu ký tự

Nháy đơn phù hợp khi bạn muốn nội dung không thay đổi vì các tham chiếu PowerShell:

```powershell
$fileName = 'Báo cáo tháng 12.txt'
$priceText = 'Giá: $100'
$pattern = '^\d{4}-\d{2}$'

Write-Output $fileName
Write-Output $priceText
Write-Output $pattern
```

Kết quả:

```text
Báo cáo tháng 12.txt
Giá: $100
^\d{4}-\d{2}$
```

PowerShell không thử đọc một biến tên `100` và không tự chuyển `\d` thành cú pháp PowerShell. Khi `$pattern` được đưa cho regex engine, **regex engine** có thể diễn giải `\d` và `$` theo quy tắc regex riêng.

Muốn đặt một dấu nháy đơn **bên trong** chuỗi nháy đơn, dùng hai dấu nháy đơn liên tiếp:

```powershell
$author = 'O''Reilly'
Write-Output $author
```

Kết quả:

```text
O'Reilly
```

PowerShell coi `''` bên trong chuỗi nháy đơn là một ký tự `'`. Không dùng `\'` theo thói quen từ một số ngôn ngữ khác: backslash không phải dấu escape chung của chuỗi PowerShell.

## 3. Chuỗi nháy kép: nội suy biến

Với nháy kép, PowerShell tìm các tham chiếu biến và thay chúng bằng giá trị khi tạo chuỗi:

```powershell
$project = 'Atlas'
$build = 42

Write-Output "Dự án $project đang ở bản build $build"
```

Kết quả:

```text
Dự án Atlas đang ở bản build 42
```

Với các biến đơn, cú pháp `$variable` thường đủ. Tuy nhiên, PowerShell không tự tính mọi phép toán hoặc truy cập mọi thuộc tính chỉ vì chúng xuất hiện ngay sau tên biến:

```powershell
$count = 2
Write-Output "Số lượng: $count"
Write-Output "Số lượng tiếp theo: $($count + 1)"
```

Kết quả:

```text
Số lượng: 2
Số lượng tiếp theo: 3
```

Trong ví dụ trên, `$($count + 1)` là **subexpression**: PowerShell đánh giá biểu thức ở trong dấu ngoặc rồi đưa kết quả vào chuỗi. Đó là cách rõ ràng khi cần tính toán trong một thông báo.

## 4. Thuộc tính của đối tượng cần `$(...)`

PowerShell thường làm việc với **đối tượng**, không chỉ các chuỗi đơn giản. Giả sử:

```powershell
$item = [pscustomobject]@{
    Name = 'report.txt'
    Count = 3
}
```

So sánh:

```powershell
Write-Output 'Nguyên văn: $item.Name'
Write-Output "Chỉ biến đơn: $item.Name"
Write-Output "Thuộc tính: $($item.Name)"
Write-Output "Tính toán: $($item.Count + 1)"
```

Hai lệnh cuối in:

```text
Thuộc tính: report.txt
Tính toán: 4
```

Trong chuỗi `"Chỉ biến đơn: $item.Name"`, PowerShell có thể chỉ mở rộng `$item` và giữ nguyên `.Name`, rồi chuyển giá trị đối tượng thành chuỗi theo cơ chế của nó. Để **đọc thuộc tính**, viết `$($item.Name)`.

Có thể dùng cú pháp này với biểu thức phức tạp hơn:

```powershell
Write-Output "Tên tệp: $($item.Name.ToUpperInvariant())"
Write-Output "Tổng: $($item.Count * 2)"
```

Subexpression có thể chứa lệnh, phép tính hoặc lời gọi phương thức. Nó được **thực sự đánh giá**, không đơn thuần là thay ký tự. Tránh đặt các lệnh thay đổi trạng thái hệ thống trong subexpression chỉ để tạo thông báo.

## 5. Tên biến sát ký tự khác: dùng `${name}`

Đôi khi PowerShell cần biết tên biến kết thúc tại đâu. Với biến:

```powershell
$name = 'Linh'
```

Nếu muốn đặt dấu hai chấm ngay sau tên, cách viết rõ ràng là:

```powershell
Write-Output "${name}: sẵn sàng"
```

Kết quả:

```text
Linh: sẵn sàng
```

Viết `"$name: sẵn sàng"` có thể tạo lỗi phân tích cú pháp vì PowerShell cố hiểu dấu hai chấm như một phần của cú pháp biến có phạm vi hoặc ổ. Dấu ngoặc nhọn trong `${name}` phân định rõ **tên biến**.

Tương tự, nếu ký tự ở bên phải có thể bị xem là một phần của tên:

```powershell
$version = 'v2'
Write-Output "${version}_final"
```

Kết quả là `v2_final`. Khi chỉ cần một biến đơn với ranh giới rõ, dùng `${name}`; khi cần truy cập thuộc tính hay biểu thức, dùng `$(...)`.

## 6. Nội suy biến môi trường

Trong PowerShell, biến thông thường `$name` và biến môi trường `$env:NAME` là các phạm vi khác nhau:

```powershell
$mode = 'local'
$env:APP_MODE = 'development'

Write-Output "Biến PowerShell: $mode"
Write-Output "Biến môi trường: $env:APP_MODE"
```

Kết quả:

```text
Biến PowerShell: local
Biến môi trường: development
```

Nếu thay nháy kép bằng nháy đơn:

```powershell
Write-Output 'Biến môi trường: $env:APP_MODE'
```

PowerShell giữ nguyên các ký tự `$env:APP_MODE` thay vì đọc môi trường. Khi cần gọi phương thức trên giá trị biến môi trường trong chuỗi, dùng subexpression:

```powershell
Write-Output "Chế độ viết hoa: $($env:APP_MODE.ToUpperInvariant())"
```

Trong script đa nền tảng, lưu ý rằng tên biến môi trường thường **không phân biệt hoa thường trên Windows**, nhưng **phân biệt hoa thường trên Linux/macOS**. Quy tắc quoting không thay đổi điều đó.

## 7. Backtick là dấu escape của PowerShell

Khác với Bash, PowerShell dùng **backtick** để biểu diễn nhiều ký tự escape. Trong chuỗi nháy kép, backtick có thể bảo vệ ký tự `$`, dấu nháy kép và tạo ký tự điều khiển:

```powershell
$name = 'Linh'

Write-Output "Có nội suy: $name"
Write-Output "Không nội suy: `$name"
Write-Output "Có dấu nháy: `"PowerShell`""
Write-Output "Dòng một`nDòng hai"
Write-Output "Cột A`tCột B"
```

Đầu ra minh họa:

```text
Có nội suy: Linh
Không nội suy: $name
Có dấu nháy: "PowerShell"
Dòng một
Dòng hai
Cột A    Cột B
```

Một số escape thường dùng trong chuỗi mở rộng:

| Cú pháp PowerShell | Tác dụng |
| --- | --- |
| ``"` | Chèn dấu nháy kép |
| ``$` | Chèn dấu `$` mà không bắt đầu nội suy |
| ```` | Chèn một ký tự backtick |
| ``n` | Xuống dòng (*line feed*) |
| ``r` | Carriage return |
| ``t` | Tab |
| ``0` | Ký tự NUL |

Điểm dễ nhầm: `\n` và `\t` **không** phải các escape xuống dòng và tab của chuỗi PowerShell. Dấu backslash trong chuỗi PowerShell thường được giữ như dữ liệu. Để xuống dòng trong chuỗi mở rộng, dùng backtick theo sau bằng chữ `n`.

Backtick cũng xuất hiện trong cú pháp **tiếp tục dòng** của PowerShell khi đặt cuối dòng theo điều kiện nhất định. Cách viết đó dễ lỗi nếu có khoảng trắng sau backtick hoặc cú pháp bị chỉnh sửa. Với lệnh dài, nên ưu tiên cấu trúc nhiều dòng rõ ràng khi cú pháp cho phép, thay vì lạm dụng nối dòng bằng backtick.

## 8. Trong chuỗi nháy đơn, backtick thường không kích hoạt escape

So sánh:

```powershell
Write-Output 'A`nB'
Write-Output "A`nB"
```

Lệnh đầu tạo một dòng gồm bốn ký tự: chữ `A`, backtick, chữ `n`, chữ `B`. Lệnh sau tạo chữ `A`, dấu xuống dòng thật, rồi chữ `B`.

Tương tự:

```powershell
Write-Output 'Giá $10'
Write-Output "Giá `$10"
```

Cả hai cách đều tạo giá trị `Giá $10`. Nếu phần lớn văn bản **không cần nội suy**, nháy đơn thường đơn giản hơn vì không phải escape nhiều ký tự `$`.

**Không nên dựa vào hình thức hiển thị trên terminal** để phân biệt tab thật, dấu xuống dòng thật hay chuỗi chứa hai ký tự. Phần sau sẽ dùng độ dài và mã ký tự để kiểm chứng.

## 9. Đặt dấu nháy bên trong một chuỗi

Một chuỗi nháy đơn có thể chứa dấu nháy kép mà không cần escape:

```powershell
$message = 'Cô ấy nói "Xin chào"'
```

Một chuỗi nháy kép có thể chứa dấu nháy đơn:

```powershell
$author = "O'Reilly"
```

Nếu phải dùng **cùng loại dấu nháy** ở bên trong, dùng quy tắc của PowerShell:

```powershell
# Lặp hai nháy đơn
$author = 'O''Reilly'

# Backtick trước nháy kép
$message = "Cô ấy nói `"Xin chào`""
```

Trong cả hai trường hợp, ký tự escape thuộc **mã PowerShell** chứ không phải chuỗi cuối cùng.

Một lỗi thường gặp là sao chép thói quen `\"` từ JavaScript, Python hay JSON vào PowerShell. Trong chuỗi PowerShell, backslash không phải dấu escape chung cho nháy kép. Nếu không cần nội suy, việc dùng nháy đơn để bao văn bản chứa nháy kép thường dễ đọc hơn.

## 10. Đường dẫn Windows và dấu backslash

Một đường dẫn Windows điển hình không cần nhân đôi dấu `\` chỉ vì nó xuất hiện trong chuỗi PowerShell:

```powershell
$folder = 'C:\Work Files\Reports'
$fileName = 'Báo cáo cuối kỳ.txt'
$filePath = Join-Path -Path $folder -ChildPath $fileName

Write-Output $filePath
```

Trong PowerShell trên Windows, kết quả thường là:

```text
C:\Work Files\Reports\Báo cáo cuối kỳ.txt
```

Chuỗi mở rộng cũng giữ backslash:

```powershell
$folderName = 'Reports'
Write-Output "C:\Work Files\$folderName\2026"
```

Kết quả là `C:\Work Files\Reports\2026`. PowerShell nội suy biến `$folderName`, nhưng các dấu backslash không phải escape của chuỗi.

Tuy nhiên, **quá trình tạo chuỗi** khác với **cách cmdlet xử lý đường dẫn**:

```powershell
$file = '.\report[1].txt'

# Có thể hiểu [1] là wildcard
Get-Item -Path $file

# Xử lý chính xác tên có dấu ngoặc
Get-Item -LiteralPath $file
```

`-LiteralPath` yêu cầu cmdlet không diễn giải wildcard ở tham số đường dẫn đó. Nháy đơn tự nó **không thay thế được** `-LiteralPath` khi cmdlet còn áp dụng quy tắc wildcard.

## 11. Here-string nguyên văn cho văn bản nhiều dòng

Khi dữ liệu dài và có nhiều dấu nháy, PowerShell có dạng **here-string**. Here-string nguyên văn dùng cặp dấu `@'` và `'@`:

```powershell
$template = @'
Xin chào, $name
Đường dẫn: C:\Reports\report[1].txt
Văn bản này chứa "nháy kép" và $schema.
'@

Write-Output $template
```

Các phần `$name` và `$schema` được giữ nguyên, không nội suy. Đây là lựa chọn phù hợp khi bạn muốn lưu một mẫu để xử lý ở bước sau hoặc hiển thị văn bản nguyên trạng.

Những điểm cần nhớ:

1. Dấu mở `@'` phải được theo sau bởi **xuống dòng**.
2. Nội dung được viết trên những dòng tiếp theo; dấu nháy thông thường trong nội dung không cần escape.
3. Đặt dấu kết `'@` trên một dòng riêng, thường tại đầu dòng để tương thích rộng với các phiên bản PowerShell.
4. Khoảng trắng và các dòng trong nội dung là **dữ liệu chuỗi**; cần kiểm tra nếu định dạng đích yêu cầu sự chính xác tuyệt đối.

Here-string chỉ tạo một giá trị chuỗi. Nó không tự chạy những lệnh PowerShell xuất hiện dưới dạng văn bản trong nội dung.

## 12. Here-string mở rộng cho mẫu có biến

Nếu cần đưa giá trị động vào đoạn nhiều dòng, dùng dạng `@"` ... `"@`:

```powershell
$name = 'Linh'
$project = 'Atlas'

$message = @"
Xin chào, $name!
Dự án: $project
Ngày tạo: $(Get-Date -Format 'yyyy-MM-dd')
"@

Write-Output $message
```

Biến và subexpression được đánh giá khi here-string mở rộng được tạo. Ngày thực tế phụ thuộc thời điểm chạy.

| Dạng | Có mở rộng `$name`? | Tình huống điển hình |
| --- | --- | --- |
| `@' ... '@` | Không | Template nguyên trạng, JSON có khóa `$schema`, mẫu regex |
| `@" ... "@` | Có | Email/báo cáo nhiều dòng chứa dữ liệu động |

Trong here-string mở rộng, nếu cần nội suy **thuộc tính**, vẫn dùng `$($object.Property)` thay vì mặc định `$object.Property` sẽ được hiểu trọn vẹn. Khi khối văn bản chứa nhiều dấu `$` không nhằm nội suy, chọn dạng nguyên văn để giảm lỗi.

## 13. Một chuỗi có thể đi qua nhiều tầng cú pháp

Chuỗi PowerShell thường không phải nơi kết thúc xử lý. Nó có thể được đưa sang parser JSON, bộ máy regex hoặc chương trình ngoài:

```mermaid
flowchart TD
    A[Mã PowerShell] --> B[PowerShell tạo giá trị chuỗi]
    B --> C[Cmdlet hoặc chương trình nhận chuỗi]
    C --> D[Parser JSON / regex / CLI / đường dẫn]
    D --> E[Kết quả]
```

Ví dụ, JSON có quy tắc escape **backslash** của riêng nó:

```powershell
$json = @'
{
  "price": "$100",
  "folder": "C:\\Work Files\\Reports"
}
'@

$data = $json | ConvertFrom-Json
Write-Output $data.price
Write-Output $data.folder
```

Here-string nguyên văn giữ chính xác các ký tự `$100` và `\\` mà bạn viết. Khi parser JSON xử lý chuỗi, `\\` trong giá trị JSON tạo một backslash, nên thuộc tính `folder` trở thành đường dẫn `C:\Work Files\Reports`. Hai dấu backslash trong mã JSON là yêu cầu của **JSON**, không phải PowerShell.

Với biểu thức chính quy:

```powershell
$pattern = '^\d{4}-\d{2}$'
'2026-12' -match $pattern
```

Lệnh trả `True`. Nháy đơn giữ nguyên cú pháp regex; sau đó **regex engine** mới hiểu `\d`, `{4}` và ký tự neo `$`. Nếu dùng nháy kép một cách vô ý, nội suy của PowerShell có thể làm thay đổi mẫu.

**Quy tắc:** phải biết **tầng nào** đang diễn giải từng ký tự. Một chuỗi được tạo đúng trong PowerShell vẫn có thể bị parser kế tiếp hiểu khác mục đích.

## 14. Truyền chuỗi cho chương trình ngoài

Giả sử bạn cần chạy công cụ có đường dẫn chứa dấu cách và truyền tệp đầu vào cũng có dấu cách:

```powershell
$tool = 'C:\Tools Folder\tool.exe'
$inputFile = 'C:\Work Files\Báo cáo cuối kỳ.txt'

& $tool '--input' $inputFile
```

`&` là toán tử **gọi lệnh** của PowerShell; `$tool` là đường dẫn chương trình và `$inputFile` là giá trị đối số. Đường dẫn ở đây chỉ minh họa và phải thay bằng tệp thực tế có trên máy.

Nếu cần tạo danh sách đối số linh hoạt:

```powershell
$arguments = @('--input', 'C:\Work Files\Báo cáo cuối kỳ.txt')
& $tool @arguments
```

`@arguments` tại vị trí gọi lệnh là cú pháp **splatting** để truyền các phần tử mảng. Nó khác với việc ghép toàn bộ thành một chuỗi lệnh để phân tích lại.

Không nên làm điều này với dữ liệu không tin cậy:

```powershell
# Không dùng Invoke-Expression để chạy chuỗi ghép từ đường dẫn/đối số
$commandText = "$tool --input $inputFile"
```

Việc đưa chuỗi ghép từ dữ liệu vào `Invoke-Expression` có thể khiến ký tự đặc biệt bị diễn giải lại thành **mã lệnh**. Ưu tiên chọn chương trình rõ ràng và truyền đối số như dữ liệu.

Lưu ý thêm: cách PowerShell chuyển đối số cho **chương trình native** trên Windows có khác biệt giữa Windows PowerShell 5.1 và PowerShell phiên bản mới, nhất là với đối số rỗng hoặc dấu nháy bên trong. Khi nghi có lỗi quoting ở tầng này, hãy kiểm tra phiên bản PowerShell và những đối số mà chương trình thật sự nhận được; không xem đầu ra của `Write-Output` là bằng chứng duy nhất.

## 15. Đối chiếu với Bash: đừng sao chép quy tắc escape

Bash và PowerShell đều hỗ trợ nháy đơn/nháy kép nhưng khác nhau ở nhiều điểm:

| Nhu cầu | PowerShell | Bash |
| --- | --- | --- |
| Giữ nguyên ký tự `$name` | `'$name'` | `'$name'` |
| Nội suy biến `name` | `"$name"` | `"$name"` |
| Nháy đơn bên trong chuỗi nháy đơn | `'I''m ready'` | Có thể dùng `"I'm ready"` khi phù hợp |
| Chèn xuống dòng vào chuỗi | `"A`nB"` | `$'A\nB'` |
| Đọc thuộc tính đối tượng trong chuỗi | `"$($item.Name)"` | Không có cách nội suy thuộc tính đối tượng tương đương |
| Escape thường dùng | Backtick | Backslash trong các ngữ cảnh phù hợp |

Đặc biệt, `$(...)` không cùng nghĩa:

- Trong **PowerShell**, đây là **subexpression** để đánh giá biểu thức/pipeline.
- Trong **Bash**, đây là **command substitution**, lấy đầu ra của lệnh.

Ngoài ra, trong Bash `"$path"` thường cần thiết để giữ giá trị biến thành một đối số và tránh word splitting/globbing; trong PowerShell, cơ chế tách từ và truyền đối số khác nên không thể sao chép máy móc cú pháp Bash.

## 16. Các lỗi thường gặp và cách sửa

| Hiện tượng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| In nguyên văn `$name` thay vì giá trị | Dùng nháy đơn | Dùng nháy kép khi cần nội suy |
| Ký tự `$` bị hiểu thành biến | Dùng nháy kép khi cần nguyên văn | Dùng nháy đơn hoặc escape bằng backtick |
| `"$item.Name"` không in thuộc tính | Chỉ `$item` được mở rộng | Dùng `"$($item.Name)"` |
| `"$name: ..."` gây lỗi | Ranh giới tên biến không rõ | Dùng `"${name}: ..."` |
| `\n` không tạo xuống dòng | Dùng escape của ngôn ngữ khác | Dùng backtick + `n` trong chuỗi mở rộng |
| `-Path` xử lý `[1]` như wildcard | Cmdlet phân tích mẫu sau khi tạo chuỗi | Dùng `-LiteralPath` nếu được hỗ trợ |
| JSON chứa đường dẫn Windows không hợp lệ | JSON có quy tắc escape riêng | Escape backslash theo cú pháp JSON |
| Chuỗi lệnh ghép bị phân tích sai | Đánh giá lại chuỗi như lệnh | Dùng `&` và các đối số riêng |
| Here-string không đóng được | Dấu mở/kết không đúng dòng | Đặt marker đúng cú pháp trên dòng riêng |

Nhiều lỗi trong bảng không thể sửa chỉ bằng thêm dấu nháy. Cần xác định nguyên nhân nằm ở **PowerShell parser**, cmdlet, chương trình native hay định dạng dữ liệu tiếp theo.

## 17. Quan sát chuỗi để kiểm chứng ký tự thật

Với dấu tab và xuống dòng, đầu ra hiển thị đôi khi không đủ rõ. Có thể dùng độ dài và mã ký tự:

```powershell
$text = "A`tB"

Write-Output "Độ dài: $($text.Length)"
$text.ToCharArray() |
    ForEach-Object { [int][char]$_ }
```

Ví dụ tạo một chuỗi có ba ký tự: `A`, tab và `B`. Độ dài là **3**; các mã ký tự tương ứng là `65`, `9`, `66`.

Khi cần kiểm chứng nội suy:

```powershell
$name = 'Linh'
$literal = 'Xin chào, $name'
$expanded = "Xin chào, $name"

$literal -eq 'Xin chào, $name'
$expanded -eq 'Xin chào, Linh'
```

Hai phép so sánh trả `True`. Toán tử `-eq` của PowerShell thường không phân biệt hoa thường khi so sánh chuỗi; nếu cần kiểm tra **đúng cả hoa/thường**, sử dụng `-ceq`.

Đừng in toàn bộ môi trường hoặc token để gỡ lỗi quoting. Có thể kiểm tra **độ dài**, loại dữ liệu và các giá trị thử không nhạy cảm thay vì hiển thị bí mật.

## 18. Quy trình chẩn đoán lỗi nội suy

Khi một lệnh tạo chuỗi sai, hãy lần theo từng bước:

1. **Xác định đúng shell và phiên bản:** PowerShell, Windows PowerShell cũ hay Bash?
2. **Nhìn dấu bao chuỗi:** nháy đơn, nháy kép, here-string nguyên văn hay mở rộng?
3. **Xác định chỗ cần nội suy:** đâu là văn bản có dấu `$` nguyên vẹn, đâu là biến cần thay?
4. **Kiểm tra biểu thức:** dùng `$(...)` cho thuộc tính/phép tính; dùng `${name}` nếu cần tách tên biến khỏi ký tự theo sau.
5. **Kiểm tra escape:** backtick trong PowerShell khác backslash của Bash, JSON và nhiều ngôn ngữ khác.
6. **Xác định tầng tiếp theo:** cmdlet có hỗ trợ wildcard không, chuỗi có đi vào regex/JSON/parser khác không?
7. **Quan sát giá trị cuối:** in giá trị thử, đo độ dài hoặc mã ký tự nếu có tab/xuống dòng.
8. **Kiểm tra truyền đối số native:** tránh `Invoke-Expression`; truyền từng đối số và kiểm tra giá trị chương trình nhận.

Nếu chỉ lỗi khi chạy trong terminal tích hợp IDE hoặc Run/Debug, kiểm tra thêm **CWD**, môi trường tiến trình và phiên bản PowerShell của chính cách chạy đó. Quoting đúng không thể thay thế một biến chưa được truyền vào tiến trình hoặc một đường dẫn tương đối sai vị trí.

## 19. Bài tập thực hành

**Bài 1 — Dự đoán đầu ra.** Gán `$name = 'Minh'`. Dự đoán kết quả của `'Hello $name'` và `"Hello $name"` trước khi chạy.

**Bài 2 — Dấu nháy bên trong.** Tạo chính xác chuỗi `O'Reilly nói "Hello"` theo hai cách: dùng nháy đơn bên ngoài và dùng nháy kép bên ngoài. Giải thích các ký tự phải escape.

**Bài 3 — Thuộc tính.** Tạo một đối tượng có `Name = 'report.txt'`. So sánh `"$item.Name"` và `"$($item.Name)"`.

**Bài 4 — Ranh giới tên biến.** Với `$name = 'An'`, tạo đúng chuỗi `An: sẵn sàng` bằng cách sử dụng `${name}`.

**Bài 5 — Dấu đô la nguyên văn.** Tạo chuỗi có nội dung `Giá $10` bằng cả nháy đơn và nháy kép; giải thích vì sao cách nháy kép cần escape.

**Bài 6 — Kiểm tra tab.** So sánh `'A`tB'` với `"A`tB"` bằng cách quan sát độ dài và mã ký tự.

**Bài 7 — Here-string.** Tạo khối JSON nhiều dòng chứa `"$schema"` và một đường dẫn Windows. Giải thích vì sao here-string nguyên văn tránh nội suy ngoài ý muốn, nhưng JSON vẫn cần escape backslash.

**Bài 8 — Đường dẫn có ngoặc vuông.** Nếu tồn tại `.\report[1].txt`, viết lệnh đọc đúng tệp này bằng `Get-Content` mà không để `[1]` biến thành wildcard.

**Bài 9 — Gọi chương trình ngoài.** Với công cụ ở `C:\Tools Folder\tool.exe` và dữ liệu ở `C:\Work Files\report.txt`, dùng `&` để truyền hai đối số `--input` và đường dẫn tệp; giải thích tại sao không nên dùng `Invoke-Expression`.

**Bài 10 — So sánh hai shell.** Nêu ba khác biệt về escaping giữa Bash và PowerShell, bao gồm ý nghĩa của `$(...)`.

## 20. Ghi nhớ

- **Nháy đơn tạo chuỗi nguyên văn**: giữ `$name` và backslash; lặp `''` để chứa dấu nháy đơn.
- **Nháy kép tạo chuỗi mở rộng**: nội suy biến, hỗ trợ `$(...)` và escape bằng backtick.
- **Thuộc tính/phép tính cần `$(...)`**; ranh giới biến liền kề ký tự có thể viết `${name}`.
- **Backtick là escape của PowerShell**: `\n` không tương đương cú pháp xuống dòng PowerShell.
- **Here-string nguyên văn** `@' ... '@` thích hợp khi không cần nội suy; **here-string mở rộng** `@" ... "@` dùng cho mẫu nhiều dòng có biến.
- **Quote không vô hiệu hóa các parser khác**: cmdlet `-Path`, JSON, regex và chương trình native có quy tắc riêng.
- **Truyền đối số như dữ liệu**, không dùng `Invoke-Expression` với chuỗi ghép từ đầu vào không tin cậy.
- **Kiểm tra giá trị thực tế** bằng kết quả thử nghiệm, độ dài và mã ký tự khi nội dung chứa tab, xuống dòng hoặc ký tự đặc biệt.

Nắm vững chuỗi nguyên văn và chuỗi mở rộng giúp bạn viết PowerShell rõ ràng, truyền đúng biến và đường dẫn, giảm lỗi quoting, đồng thời giữ script tự động hóa an toàn và dễ chẩn đoán khi phối hợp với Bash hoặc chương trình ngoài.
