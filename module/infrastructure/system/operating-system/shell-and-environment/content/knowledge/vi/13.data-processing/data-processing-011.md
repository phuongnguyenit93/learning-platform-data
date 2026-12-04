# Giữ kết quả ổn định khi locale hoặc nền tảng thay đổi

## 1. “Chạy được” khác với “cho kết quả ổn định”

Một script có thể chạy thành công trên máy phát triển nhưng tạo output khác khi chuyển sang container Linux, máy macOS, Windows hoặc CI. Hai lần chạy đều trả mã thoát `0` nhưng thứ tự dòng, dấu thập phân, ngày giờ, byte mở đầu file hoặc cách diễn giải tên đường dẫn có thể không giống nhau.

Ví dụ, hai lệnh cùng tên:

```bash
printf 'z\nA\ná\na\n' | sort
```

`sort` áp dụng quy tắc sắp xếp theo **locale** của tiến trình. Khi `LC_COLLATE` thay đổi, thứ tự có thể khác. Trong một trường hợp khác, lệnh PowerShell ghi CSV thành công nhưng file có BOM trên môi trường này và không có BOM trên môi trường khác; chương trình đọc file sau đó có thể xử lý khác dù nội dung nhìn trên terminal tương tự.

Bài thuộc chương **Xử lý dữ liệu** trong module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, gắn với năng lực dùng shell, đường dẫn, quoting, biến môi trường, các luồng vào/ra, pipeline, mã thoát và script Bash/PowerShell để tự động hóa công việc an toàn, dễ kiểm tra.

Sau bài, bạn có thể:

- Nhận diện các nguồn gây sai khác: locale, time zone, encoding, newline, shell, phiên bản công cụ, filesystem và thứ tự dữ liệu.
- Dùng `LC_ALL=C` đúng phạm vi để tạo quy tắc phân loại/sắp xếp theo byte khi đó là yêu cầu.
- Dùng định dạng số, ngày và múi giờ rõ ràng thay vì phụ thuộc thiết lập người dùng.
- Giải thích vì sao PowerShell `Sort-Object`, định dạng số/ngày và `-Encoding UTF8` có thể khác giữa phiên bản.
- Phân biệt đầu ra **tương đương về ý nghĩa** với đầu ra **giống hệt từng byte**.
- Thiết kế CSV/JSON, danh sách file, pipeline và mã thoát có hợp đồng rõ ràng.
- Xây bộ kiểm tra tái hiện được trên Linux, macOS và Windows mà không sửa cấu hình hệ thống.

## 2. Hai mức ổn định cần phân biệt

| Mức kiểm tra | Ví dụ | Khi nào quan trọng |
|---|---|---|
| **Tương đương ngữ nghĩa** | Hai file JSON có cùng thuộc tính/giá trị nhưng khoảng trắng hoặc thứ tự thuộc tính khác | Dữ liệu chỉ được một JSON parser đọc |
| **Giống từng byte** | Hai file có cùng SHA-256, cùng BOM, encoding, newline, thứ tự record | Cache, artifact ký số, checksum, golden file, giao thức nhạy với bytes |

Hai file CSV có thể biểu diễn cùng các hàng nhưng khác dấu xuống dòng `LF`/`CRLF`; hai JSON có thể biểu diễn cùng object nhưng khác cách thụt lề. Với kiểm thử theo ngữ nghĩa, nên parse rồi so sánh cấu trúc. Với artifact cần hash giống nhau, phải kiểm soát **mọi byte**, kể cả BOM, thứ tự, escape và LF cuối.

```mermaid
flowchart TD
    A["Input + môi trường"] --> B["Locale / Culture / timezone"]
    B --> C["Bộ lọc, sắp xếp, tính toán"]
    C --> D["Serialization + encoding"]
    D --> E["Line ending / BOM / ghi file"]
    E --> F{"Yêu cầu ổn định?"}
    F -->|"Ngữ nghĩa"| G["Parse và so sánh dữ liệu"]
    F -->|"Từng byte"| H["So sánh bytes và SHA-256"]
    G --> I["Kiểm tra status và schema"]
    H --> I
```

**Bước đầu tiên của thiết kế:** ghi rõ output cần **ổn định về ý nghĩa** hay **bất biến từng byte**. Không nhất thiết ép một đầu ra cho người đọc vào định dạng byte máy móc, nhưng với file trao đổi giữa chương trình phải có hợp đồng kiểm tra được.

## 3. Những biến môi trường làm kết quả khác nhau

Trên hệ Unix/POSIX, locale là tập quy tắc về cách phân loại chữ, sắp xếp, số, ngày giờ và thông báo. Những tên thường gặp:

| Biến / nhóm | Chủ yếu ảnh hưởng | Ví dụ |
|---|---|---|
| `LANG` | Locale mặc định nếu không có thiết lập ưu tiên hơn | `en_US.UTF-8`, `vi_VN.UTF-8`, `C` |
| `LC_ALL` | Ghi đè các nhóm locale còn lại khi được đặt hợp lệ | `LC_ALL=C` cho công cụ cần quy tắc C |
| `LC_COLLATE` | Thứ tự so sánh và sắp xếp chữ | `sort`, một số biểu thức mẫu |
| `LC_CTYPE` | Phân loại và chuyển đổi ký tự | `[[:alpha:]]`, Unicode/text processing |
| `LC_NUMERIC` | Dấu thập phân, định dạng số theo locale | Một số `printf`, `awk`, trình phân tích số |
| `LC_TIME` | Tên tháng, thứ và một số định dạng ngày giờ | `date` với định dạng theo locale |
| `LC_MESSAGES` | Ngôn ngữ thông báo của nhiều chương trình | Văn bản lỗi/chẩn đoán |
| `TZ` | Quy tắc múi giờ của nhiều chương trình Unix | `date`, thời gian hiển thị |
| `LANGUAGE` | Tùy chọn ưu tiên ngôn ngữ của một số hệ gettext | Không phải biến chuẩn thay thế `LC_ALL` |

Trong mô hình POSIX điển hình, **`LC_ALL` có ưu tiên cao nhất**, sau đó nhóm `LC_*` cụ thể, cuối cùng là `LANG`. Tuy nhiên, **giá trị locale phải thực sự được hệ điều hành và runtime hỗ trợ**; việc đặt một tên locale không tồn tại có thể tạo cảnh báo hoặc fallback.

`C` và `POSIX` là những locale chuẩn cơ bản. `C.UTF-8` thường hữu ích cho môi trường xử lý UTF-8 theo quy tắc trung tính, nhưng **không được bảo đảm có trên mọi máy hoặc hệ POSIX**. Không mặc định `vi_VN.UTF-8` hay `en_US.UTF-8` luôn được cài.

**Quan trọng:** locale không quyết định mọi thứ. Phiên bản tool, dữ liệu Unicode, timezone database, filesystem và thuật toán có thể thay đổi kết quả dù tên locale giống nhau.

## 4. Kiểm tra locale thực tế, không chỉ xem thiết lập hệ thống

Trên Unix/Linux/macOS có tiện ích `locale`, hãy quan sát:

```bash
printf 'LANG=<%s>\n' "${LANG-}"
printf 'LC_ALL=<%s>\n' "${LC_ALL-}"
printf 'LC_COLLATE=<%s>\n' "${LC_COLLATE-}"
printf 'LC_NUMERIC=<%s>\n' "${LC_NUMERIC-}"
printf 'TZ=<%s>\n' "${TZ-}"

locale
locale -a
```

`locale -a` cho biết những tên locale được hệ thống công bố. Tập locale và cách viết có thể khác Linux/macos; nếu lệnh `locale` không được cài trong môi trường tối giản, cần dựa vào môi trường và tài liệu hệ thống.

Trên PowerShell:

```powershell
Get-Culture
Get-UICulture
[System.Globalization.CultureInfo]::CurrentCulture.Name
[System.TimeZoneInfo]::Local.Id
$PSVersionTable.PSVersion.ToString()
```

`Get-Culture` phản ánh culture của phiên PowerShell; `Get-UICulture` liên quan ngôn ngữ giao diện/thông báo. Chúng **không phải** bản sao một-một của `LC_ALL` trên Bash. Trên Windows, việc đặt `$env:LANG` không bảo đảm tự thay đổi `CurrentCulture` của .NET như trên Unix.

Để debug, ghi nhận **giá trị thực tế tại tiến trình đang chạy**, không suy từ language của terminal hoặc vùng địa lý của máy.

## 5. Phạm vi thay đổi locale: giới hạn ở đúng một lệnh

Khi muốn quy tắc sắp xếp byte không phụ thuộc locale người dùng, trên Bash có thể viết:

```bash
printf 'z\nA\ná\na\n' | LC_ALL=C sort
```

Biến môi trường `LC_ALL=C` được cấp cho **tiến trình `sort` đó**. Nó không cần sửa profile và không yêu cầu đổi `LANG` cho toàn bộ phiên shell.

Để thử một chuỗi lệnh trong môi trường C:

```bash
(
  export LC_ALL=C
  printf 'z\nA\ná\na\n' | sort
)
```

Subshell `(...)` giới hạn tác động lên môi trường phía ngoài.

**Không nên làm theo phản xạ:**

```bash
# Không chọn khi ứng dụng cần phân loại tiếng Việt hoặc Unicode đúng:
# export LC_ALL=C
```

`LC_ALL=C` có thể khiến những công cụ xử lý ký tự theo byte hoặc xem ký tự UTF-8 ngoài ASCII theo cách khác kỳ vọng. Nó phù hợp khi **quy ước bài toán là thứ tự byte, token ASCII hoặc dữ liệu nhị phân**; không phải giải pháp sắp xếp tên người theo tiếng Việt.

### Locale C không phải locale UTF-8 trung tính ở mọi hệ

Nếu cần xử lý Unicode thực sự, chọn một locale UTF-8 **có sẵn** và định nghĩa cách sắp xếp phù hợp. `C.UTF-8` có thể khả dụng nhưng không phải chuẩn portable tuyệt đối. Khi cần kết quả byte-for-byte giống nhau trên các nền tảng, thuật toán Unicode versioned/collator cụ thể thường đáng tin cậy hơn việc chỉ chọn tên locale.

## 6. Ổn định thứ tự bằng một quy tắc so sánh cụ thể

Hai câu hỏi quan trọng:

1. Đầu ra cần thứ tự **theo byte**, **theo ký tự Unicode** hay **theo quy tắc ngôn ngữ tự nhiên**?
2. Nếu hai record có **cùng khóa sắp xếp**, thứ tự tương đối của chúng được xác định như thế nào?

Trong Bash/Unix:

```bash
printf 'b\na\nc\n' | LC_ALL=C sort
```

Kết quả:

```text
a
b
c
```

Với locale C, sort các chuỗi này theo quy tắc byte thường ổn định giữa những công cụ tuân theo quy tắc tương ứng. Đây là ví dụ có ký tự ASCII nên tránh tranh cãi về collation tiếng Việt.

### Sắp xếp key và điều kiện hòa

Dữ liệu minh họa: hai cột TSV `name` và `score`, khóa score số tăng dần rồi tên chữ:

```bash
printf 'Lan\t9\nMinh\t7\nAn\t9\n' |
  LC_ALL=C sort -t "$(printf '\t')" -k2,2n -k1,1
```

Kết quả dự kiến:

```text
Minh    7
An      9
Lan     9
```

(Trong output thực tế, ký tự ngăn cột là **tab**, không phải các dấu cách biểu diễn ở bảng trên.)

`-t` đặt delimiter tab, `-k2,2n` sắp xếp cột thứ hai như số và `-k1,1` giải quyết khi điểm bằng nhau bằng tên. Khi muốn byte reproducibility, cần quy định cả **tie-breaker**. `sort -s` trên nhiều hệ ngăn áp dụng một lần so sánh cả dòng cuối cùng ở trường hợp khóa bằng nhau, nhưng thứ tự đầu vào khi đó cũng phải ổn định nếu muốn kết quả lặp lại.

### Đừng dùng thứ tự duyệt thư mục làm thứ tự chuẩn

`ls`, `find`, `Get-ChildItem` và API filesystem không bảo đảm cùng thứ tự trên mọi OS/FS. Hãy thu danh sách, chuẩn hóa tên theo hợp đồng và sort có chủ đích. Với tên file POSIX chứa LF, không dùng danh sách phân cách theo dòng (`ls | sort`) vì mất ranh giới; dùng argv hoặc giao thức phân cách NUL phù hợp.

## 7. So sánh theo byte không đồng nghĩa sắp xếp tiếng Việt đúng

Có nhiều định nghĩa về “cùng thứ tự”:

- **Byte UTF-8:** so sánh dãy byte; `LC_ALL=C sort` thường hữu ích.
- **Ordinal Unicode/UTF-16:** so sánh đơn vị mã; `[StringComparer]::Ordinal` của .NET là một lựa chọn rõ ràng.
- **Culture-aware:** ví dụ so sánh theo tiếng Việt, tiếng Anh hoặc quy tắc collation riêng; có thể phụ thuộc runtime/Unicode tables và phiên bản.
- **Khóa nghiệp vụ:** sắp xếp theo mã định danh chuẩn hóa hoặc trường timestamp/số, thường phù hợp cho dữ liệu máy đọc.

Ordinal UTF-16 **không được bảo đảm cùng thứ tự** với so sánh byte UTF-8 trên mọi dãy Unicode. Nếu cần so sánh kết quả giữa Bash và PowerShell theo từng byte, phải thống nhất **chính thuật toán/ký hiệu sắp xếp**, không chỉ gán nhãn “ordinal”.

Tên có dấu còn có thể được Unicode biểu diễn theo các cách khác nhau: ký tự đã dựng sẵn (`é`) và tổ hợp ký tự (`e` + combining acute) có thể trông giống nhau nhưng khác code point và byte. Nếu định dạng đòi so sánh “cùng nội dung Unicode”, hãy xác định chính sách normalization, chẳng hạn NFC, trước khi sắp xếp.

## 8. Locale và biểu thức mẫu: `[[:alpha:]]` không phải lúc nào giống nhau

Một pipeline có regex hoặc phân loại chữ thường phụ thuộc `LC_CTYPE`:

```bash
printf 'ABC\nabc\nTếng\n123\n' |
  LC_ALL=C grep -E '^[[:alpha:]]+$'
```

Trong locale C, `[:alpha:]` thường phân loại các chữ cái ASCII. Dòng chứa ký tự ngoài ASCII có thể không khớp, dù người đọc coi đó là chữ cái. Với locale UTF-8 được hỗ trợ, hành vi phân loại có thể khác.

**Hai bài toán không giống nhau:**

- Chỉ cho phép mã ASCII như `[A-Za-z0-9_-]`: có thể quy định bằng tập ký tự ASCII.
- Cho phép tên người/tên sản phẩm Unicode: cần quy tắc Unicode và validation riêng; `LC_ALL=C` không phù hợp để kết luận chữ tiếng Việt là hợp lệ hay không.

Cũng phải phân biệt regex của `grep`/`sed`/`awk` với pattern của PowerShell `-match` và Bash glob. Một pattern có cùng ký tự nhưng khác engine vẫn có thể cho kết quả khác nhau.

## 9. Định dạng số: dấu chấm và dấu phẩy

Trong một số culture, số thập phân được hiển thị là `3,14`; trong culture khác là `3.14`. Dữ liệu máy đọc thường nên có **một quy tắc bất biến**, ví dụ:

```text
amount=3.14
```

Nếu tiêu chuẩn nội bộ quy định dấu chấm là separator thập phân, hãy đảm bảo cả bước **parse** lẫn **format** tuân theo quy tắc đó.

Trên Unix, với các công cụ hỗ trợ đúng locale C:

```bash
LC_ALL=C awk 'BEGIN { printf "%.2f\n", 3.5 }'
```

Kết quả dự kiến:

```text
3.50
```

Ở đây `LC_ALL=C` áp dụng cho tiến trình `awk`. Nếu đang parse input có dấu phẩy thập phân, không được chỉ đổi locale rồi kỳ vọng chuỗi `3,5` tự biến thành số `3.5`; phải xác định định dạng đầu vào trước.

### Tại sao không chỉ xóa dấu phẩy?

Một chuỗi `1,234` có thể nghĩa là **một phẩy hai ba bốn** hoặc **một nghìn hai trăm ba mươi bốn** tùy văn hóa. Thay ký tự bằng phép `replace` thiếu quy tắc có thể làm sai dữ liệu số. Với dữ liệu quan trọng, yêu cầu schema và culture của nguồn, validate rồi parse theo quy tắc cụ thể.

Số tiền nên cân nhắc decimal thay vì floating point nhị phân khi cần chính xác; việc định dạng giống nhau không tự bảo đảm phép tính bên trong cho cùng kết quả nếu dùng kiểu số khác nhau.

## 10. PowerShell: dùng `InvariantCulture` cho số trao đổi

PowerShell sử dụng .NET. Để tạo string số không phụ thuộc culture hiện hành:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$value = [decimal]1.25

$formatted = $value.ToString('0.00', $culture)
Write-Output $formatted
```

Kết quả:

```text
1.25
```

Parse một chuỗi theo hợp đồng bất biến:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$number = [decimal]::Parse('1234.50', $culture)
Write-Output $number.ToString('0.00', $culture)
```

Đoạn này không phải phép tự động nhận dạng mọi định dạng người dùng. Nếu chuỗi đầu vào được cung cấp theo culture `vi-VN` hoặc culture khác, phải biết dấu thập phân và separator hàng nghìn của nguồn.

Đừng phụ thuộc vào lệnh hiển thị `"$value"` trong mọi trường hợp có yêu cầu byte-for-byte; khi tạo dữ liệu trao đổi, nên gọi định dạng có culture và độ chính xác chỉ định.

### Kiểm tra culture của process và định dạng nguồn

```powershell
Get-Culture
[System.Globalization.CultureInfo]::CurrentCulture.Name
[System.Globalization.CultureInfo]::InvariantCulture.Name
```

`InvariantCulture.Name` thường là chuỗi rỗng, không phải một tên locale như `en-US`. “Invariant” không có nghĩa đồng nhất với locale tiếng Anh của quốc gia cụ thể, càng không bảo đảm mọi thư viện sử dụng invariant nếu bạn không yêu cầu tường minh.

## 11. Thời gian: timezone và định dạng phải được cố định riêng

Một timestamp có thể thể hiện:

- **Thời điểm thực tế** trên trục thời gian, có thể đưa về UTC.
- **Giờ địa phương** gắn với một timezone và quy tắc DST.
- **Chuỗi hiển thị** theo culture, với tên tháng hoặc thứ.

Ví dụ:

```text
2026-05-10T01:30:00Z
2026-05-10T08:30:00+07:00
```

Hai chuỗi này thể hiện **cùng một thời điểm** nếu offset được áp dụng đúng, nhưng byte không giống nhau. Nếu output dùng để kiểm tra hash, hãy chọn canonical representation, chẳng hạn UTC và một kiểu ISO 8601 được quy định cụ thể.

Trên Unix, ngày giờ hiện tại ở UTC với định dạng số rõ ràng:

```bash
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Lệnh có định dạng và timezone ổn định nhưng **thời gian hiện tại sẽ thay đổi giữa các lần chạy**. Để một build byte-for-byte tái hiện được, không nhúng `date now` vào nội dung artifact, hoặc dùng một timestamp được cung cấp từ input và đã cố định.

`TZ` ảnh hưởng nhiều chương trình Unix, nhưng định dạng `TZ`, dữ liệu timezone và cách runtime đọc giá trị có thể khác. `date -u` rõ ràng hơn cho mục tiêu hiển thị UTC của lệnh `date`.

## 12. PowerShell: định dạng thời điểm bằng UTC và InvariantCulture

Dùng một input có offset rõ ràng để tạo đầu ra **xác định**:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$source = [DateTimeOffset]::Parse('2026-05-10T08:30:00+07:00', $culture)

$utcText = $source.ToUniversalTime().ToString(
    "yyyy-MM-dd'T'HH:mm:ss'Z'",
    $culture
)

Write-Output $utcText
```

Kết quả:

```text
2026-05-10T01:30:00Z
```

`DateTimeOffset` giữ thông tin offset của thời điểm nguồn. `ToUniversalTime()` đưa thời điểm về UTC, còn chuỗi format có `'T'` và `'Z'` literal nên định dạng không phụ thuộc tên tháng hoặc giờ địa phương.

Nếu yêu cầu độ chính xác đến millisecond hoặc microsecond, schema phải quy định số chữ số phần lẻ, chính sách làm tròn và việc luôn có/không có phần lẻ. Đừng chọn một mẫu định dạng chung rồi giả định mọi nguồn thời gian có cùng độ chính xác.

### Nguy cơ từ parse ngày không có offset

Chuỗi `05/06/2026` có thể hiểu thành ngày 5 tháng 6 hoặc 6 tháng 5. Chuỗi ngày không có timezone cũng có thể bị hiểu theo giờ địa phương. Khi trao đổi giữa hệ thống, ưu tiên ISO 8601 với offset/UTC rõ ràng và parse với format/culture được xác định.

## 13. Encoding: cùng chữ hiển thị không có nghĩa cùng byte

Xem ba cách biểu diễn:

| Kiểu dữ liệu | Ví dụ | Ý nghĩa |
|---|---|---|
| Unicode string | `'Tiếng Việt'` trong PowerShell | Chuỗi .NET; không phải một file UTF-8 sẵn có |
| UTF-8 bytes | Dãy byte mã hóa chuỗi | Định dạng trên file/pipe |
| UTF-16LE bytes | Dãy byte mã hóa cùng chuỗi | Khác UTF-8 về từng byte |

Hai tệp được editor hiển thị cùng chữ nhưng mã hóa khác nhau sẽ cho checksum khác. Ngoài ra, byte order mark (**BOM**) có thể xuất hiện ở đầu file UTF-8 (`EF BB BF`) hoặc UTF-16LE (`FF FE`), làm thay đổi nội dung byte và cách parser nhận file.

Cách xem bytes trên Unix:

```bash
printf 'ABC\n' | od -An -tx1
```

Kết quả dự kiến:

```text
41 42 43 0a
```

Đây là ASCII subset của UTF-8; nếu có BOM UTF-8 thì đầu file có thêm `ef bb bf`. Một parser không xử lý BOM đúng cách có thể coi BOM là một phần tên cột đầu tiên.

**Không dựa vào terminal để suy encoding file.** Terminal tự giải mã và hiển thị; nếu cần byte reproducibility, dùng công cụ kiểm tra byte (`od`, hex viewer hoặc API byte).

## 14. PowerShell 5.1 và PowerShell 7+: encoding mặc định khác nhau

Các phiên bản PowerShell có **mặc định ghi văn bản khác nhau**:

| Thao tác | Windows PowerShell 5.1 | PowerShell 7+ |
|---|---|---|
| `Out-File` và toán tử `>` thông thường | Thường ghi UTF-16LE có BOM | Thường dùng UTF-8 không BOM |
| `Set-Content` không chỉ rõ encoding | Có thể dùng code page hệ thống tùy provider/đường đi | Thường dùng UTF-8 không BOM |
| `Export-Csv` không chỉ rõ encoding | Có mặc định khác UTF-8 no BOM; cần kiểm tra cmdlet | Thường dùng UTF-8 không BOM |
| `-Encoding UTF8` | Thường tạo UTF-8 **có BOM** | Trong các cmdlet thông thường tạo UTF-8 **không BOM** |

Bảng phản ánh hành vi thường gặp, không phải hợp đồng bất biến cho mọi lệnh/phương án redirect và mọi phiên bản phụ. Đặc biệt, PowerShell 7.4 đã bổ sung bảo toàn byte trong một số trường hợp redirect stdout **native command** trực tiếp sang file; không suy rằng tất cả object pipelines đều copy byte nguyên dạng.

**Vì vậy:** viết `... | Out-File file.txt` rồi kỳ vọng hai file có cùng bytes trên PS5.1 và PS7 là không đủ. Hãy chỉ định format, encoding/BOM và newline theo yêu cầu, rồi kiểm tra bytes.

### Khi nào dùng `-Encoding UTF8`?

Nếu mục tiêu chỉ là nội dung UTF-8 mà parser chấp nhận cả có/không BOM, `-Encoding UTF8` có thể đủ. Nếu mục tiêu **byte-for-byte giống nhau**, phải kiểm soát BOM rõ ràng. Trong đoạn ví dụ sau dùng .NET với `UTF8Encoding($false)` để viết UTF-8 **không BOM** trên cả Windows PowerShell 5.1 và PowerShell 7+.

## 15. Ghi UTF-8 không BOM và LF một cách tường minh

Ví dụ PowerShell tạo bytes xác định trong bộ nhớ, rồi ghi vào **file tạm do script tạo**:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$encoding = [System.Text.UTF8Encoding]::new($false)

$lines = @(
    'name,score'
    'Lan,8'
    'Minh,7'
)

$text = ($lines -join "`n") + "`n"
$bytes = $encoding.GetBytes($text)

$hexPrefix = ([BitConverter]::ToString($bytes)).Substring(0, 17)
Write-Output "Dau byte hex: $hexPrefix"
```

Dữ liệu trên là **CSV đơn giản đã biết trước**; ví dụ chỉ tạo bytes trong bộ nhớ, chưa ghi file. `$false` ở constructor `UTF8Encoding` nghĩa là **không phát BOM khi lấy preamble/ghi file**, không phải “tắt UTF-8”.

Khi dữ liệu đến từ người dùng và có thể chứa dấu phẩy, dấu nháy hoặc xuống dòng trong trường, **không tự ghép CSV bằng dấu phẩy**. Hãy dùng `ConvertTo-Csv`/`Export-Csv` để escape trường đúng cách, sau đó quyết định encoding và newline khi ghi.

Một API ghi file rõ encoding:

```powershell
$path = Join-Path ([IO.Path]::GetTempPath()) (
    'stable-text-' + [guid]::NewGuid().ToString('N') + '.txt'
)

try {
    [IO.File]::WriteAllText($path, $text, $encoding)
    $reloaded = [IO.File]::ReadAllBytes($path)
    Write-Output "So byte: $($reloaded.Length)"
}
finally {
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path
    }
}
```

Ví dụ giả định `$text` và `$encoding` đã được định nghĩa ở khối code ngay trước đó. File được tạo với tên ngẫu nhiên trong thư mục tạm, rồi xóa đúng đường dẫn. Bài này không sửa các file cấu hình của người dùng.

## 16. LF, CRLF và dòng cuối: nguyên nhân golden file thất bại

Trên Unix, văn bản thường dùng LF (`0x0A`). Trên Windows, CRLF (`0x0D 0x0A`) thường xuất hiện ở file text. Một nội dung hiển thị giống nhau có thể có số byte khác:

```text
LF:    41 0A
CRLF:  41 0D 0A
```

`printf` của Bash có thể tạo LF rõ ràng:

```bash
printf 'alpha\nbeta\n' | od -An -tx1
```

PowerShell có thể tạo LF bằng escape backtick:

```powershell
$text = "alpha`nbeta`n"
[BitConverter]::ToString([Text.Encoding]::UTF8.GetBytes($text))
```

Kết quả byte hex tương ứng có `0A` giữa và cuối các dòng. Nếu dùng `Out-File` hoặc cmdlet văn bản khác, còn phải xét encoding và việc lệnh thêm newline như thế nào.

### Đừng chuẩn hóa newline cho mọi dữ liệu

Một số giao thức, file CSV với trường nhiều dòng hoặc file nhị phân có quy định byte riêng. Không thay mọi `\r\n` bằng `\n` trên tất cả file trước khi phân tích loại dữ liệu. Hãy quyết định **tầng text** cần chuẩn hóa gì, chọn parser phù hợp, và chỉ chuyển định dạng khi dữ liệu cho phép.

Dòng cuối có LF hay không cũng phải được quy định. `wc -l` đếm ký tự LF, nên file `'a\nb'` thường có số dòng theo `wc -l` là `1`, dù người đọc coi là hai dòng.

## 17. PowerShell: sắp xếp theo ordinal khi cần quy tắc kỹ thuật

`Sort-Object` thuận tiện cho người dùng, nhưng cách so sánh chuỗi có thể chịu ảnh hưởng culture, tham số và phiên bản. Khi hệ thống yêu cầu **thứ tự ordinal .NET có chủ đích**, có thể dùng `StringComparer.Ordinal`:

```powershell
[string[]]$names = @('beta', 'Alpha', 'alpha')

[Array]::Sort($names, [StringComparer]::Ordinal)

$names | ForEach-Object { "Name=<$_>" }
```

Thứ tự dự kiến:

```text
Name=<Alpha>
Name=<alpha>
Name=<beta>
```

`Ordinal` so sánh theo đơn vị mã UTF-16, không phải collation tiếng Việt. Nếu cần không phân biệt hoa thường, `OrdinalIgnoreCase` có thể hữu ích nhưng phải định nghĩa **tie-breaker** vì hai chuỗi khác nhau có thể được coi là tương đương theo phép so sánh bỏ qua case.

### Vì sao vẫn phải cảnh giác khi so với Bash?

`LC_ALL=C sort` thường so sánh theo byte; `StringComparer.Ordinal` so sánh chuỗi .NET theo UTF-16. Với một tập ASCII hạn chế, thứ tự tương thích dễ đạt; với toàn bộ Unicode, không bảo đảm giống nhau. Nếu cần output byte-identical xuyên ngôn ngữ, hãy dùng một thuật toán so sánh được đặc tả chung hoặc chuyển khóa về biểu diễn byte có quy tắc cố định trước khi sort.

## 18. CSV: quy định schema, thứ tự trường và delimiter

CSV dễ đọc nhưng có nhiều biến thể. Với một báo cáo ổn định, nên chỉ định:

- Encoding và BOM: ví dụ UTF-8 không BOM.
- Delimiter: ví dụ dấu phẩy ASCII, không tự dùng delimiter của culture.
- Quoting: có hỗ trợ dấu phẩy, quote và newline bên trong trường.
- Header: thứ tự và tên cột phải được cố định.
- Numeric/date: chuyển trước sang chuỗi theo chuẩn bất biến.
- Newline và LF cuối: quy định tường minh.
- Row order: sort bằng khóa chính và tie-breaker cụ thể.

Một ví dụ tạo object với thứ tự trường rõ ràng:

```powershell
$rows = @(
    [pscustomobject][ordered]@{ Id = 'A01'; Score = '7.50' }
    [pscustomobject][ordered]@{ Id = 'A02'; Score = '8.25' }
)

$csvLines = $rows | ConvertTo-Csv -NoTypeInformation -Delimiter ','
$csvLines
```

`ConvertTo-Csv` chịu trách nhiệm escape các trường CSV. Ở đây `Score` được biểu diễn như **chuỗi invariant đã xác định trước**, giúp tránh việc format decimal thay đổi theo CurrentCulture.

Nếu xuất file byte-identical:

```powershell
$encoding = [Text.UTF8Encoding]::new($false)
$csvText = ($csvLines -join "`n") + "`n"
$csvBytes = $encoding.GetBytes($csvText)

Write-Output "CSV bytes: $($csvBytes.Length)"
```

Ví dụ mới tạo byte array; bạn có thể ghi qua `[IO.File]::WriteAllBytes` đến file tạm phù hợp. Với chương trình thực tế, cần kiểm thử cách `ConvertTo-Csv` escape dữ liệu trên những **phiên bản PowerShell mục tiêu**, không mặc định mọi phiên bản serializer cho từng byte giống hệt nhau. Nếu cần canonical CSV tuyệt đối, chốt thêm quy tắc quote, schema và serializer/phiên bản.

## 19. JSON: tương đương nội dung chưa chắc tương đương chuỗi

Hai chuỗi:

```json
{"a":1,"b":2}
```

và

```json
{
  "b": 2,
  "a": 1
}
```

có thể đại diện những object có cùng thuộc tính và giá trị, nhưng không có cùng bytes. JSON object không mang ý nghĩa thứ tự thuộc tính như một danh sách; nếu cần hash ổn định, phải dùng một quy trình **canonicalization** đã được thỏa thuận.

Trong PowerShell:

```powershell
$data = [ordered]@{
    Name = 'Lan'
    Score = 8
}

$json = $data | ConvertTo-Json -Depth 4 -Compress
Write-Output $json
```

`[ordered]` giúp bảo toàn thứ tự chèn của hashtable trong nhiều thao tác PowerShell, nhưng **không biến output thành JSON canonical chung cho mọi runtime**. Những khác biệt như thứ tự thuộc tính bên trong object phức tạp, escape Unicode, định dạng số hoặc depth có thể còn tồn tại.

**Quy tắc:** nếu chỉ cần đúng dữ liệu, parse JSON và so sánh các giá trị theo schema; nếu phải so sánh checksum, dùng chuẩn canonicalization được đặc tả đầy đủ, không chỉ bật `-Compress`.

## 20. GNU/Linux và BSD/macOS: tên tool giống, option có thể khác

Một script Unix có thể thất bại trên macOS dù có đủ `sort`, `date`, `stat`, `sed` vì nhiều lệnh thuộc **GNU coreutils** trên Linux nhưng thuộc **BSD utilities** trên macOS.

| Nhiệm vụ | GNU/Linux thường gặp | macOS/BSD thường gặp | Hướng portable |
|---|---|---|---|
| Xem timestamp/file metadata bằng `stat` | `stat -c ...` | `stat -f ...` | Xác định hệ đích hoặc dùng runtime API |
| Chỉnh trực tiếp file với `sed -i` | Nhiều bản GNU nhận `-i` | BSD/macOS thường yêu cầu cú pháp backup extension khác | Ghi file mới rồi thay có kiểm soát |
| Parse ngày theo văn bản | GNU `date -d` | BSD `date` có cú pháp `-j -f` và khác biệt | Dùng datetime library với format xác định |
| Sắp xếp version | GNU `sort -V` | Không phải option POSIX portable | Dùng semantic-version parser nếu đó là yêu cầu |
| Grep PCRE | GNU `grep -P` ở một số bản | Không bảo đảm có | Dùng regex portable hoặc ngôn ngữ có thư viện PCRE |
| In số dạng bytes | `od -An -tx1` | Thường có `od` POSIX | Giữ format POSIX phù hợp |
| Hàm băm SHA-256 file | `sha256sum` rất phổ biến | `shasum -a 256` hoặc tool khác | Gọi API hash hoặc phát hiện tool có sẵn |

Không chọn option chỉ dựa trên tên lệnh. Nếu cần **POSIX portability**, tránh các cờ chỉ có ở GNU và kiểm tra tài liệu đích. Nếu workflow quản lý một phiên bản công cụ cụ thể trong container, ghi rõ phiên bản và cố định môi trường ấy thay vì tuyên bố script portable tuyệt đối.

### Đừng dùng `sed -i` bừa bãi cho dữ liệu quan trọng

Ngoài khác biệt cú pháp, chỉnh sửa tại chỗ có thể tạo file tạm, ảnh hưởng metadata/permission và làm hỏng dữ liệu nếu thay chuỗi không đúng định dạng. Với file quan trọng, ưu tiên đọc có parser, ghi file mới đã xác minh rồi thay thế một cách có kiểm soát.

## 21. Tên file, thứ tự thư mục và ký tự đặc biệt

Tên file kiểu POSIX có thể chứa space, tab và LF; Windows có nhiều ký tự cấm và quy tắc đường dẫn khác. Không nên dựa vào:

```bash
# Sai với tên file tùy ý:
# for file in $(ls); do ...; done
```

Cách Bash tránh làm vỡ tên:

```bash
files=(./*.txt)

for path in "${files[@]}"; do
  [[ -e "$path" || -L "$path" ]] || continue
  printf 'Path: <%q>\n' "$path"
done
```

Mảng Bash giữ nguyên ranh giới từng đường dẫn. Nếu cần duyệt bằng `find`, có thể dùng `-print0` rồi đọc NUL với Bash khi nền tảng hỗ trợ:

```bash
find . -type f -print0 |
while IFS= read -r -d '' path; do
  printf 'Path: <%q>\n' "$path"
done
```

Lưu ý `printf '%q'` tạo biểu diễn phục vụ debug Bash, **không phải encoding chung** có thể được nạp lại bằng `eval`. Nếu cần lưu danh sách file giữa các hệ thống, dùng định dạng cấu trúc phù hợp hoặc API đường dẫn có serializer rõ ràng.

### PowerShell dùng `-LiteralPath` khi tên chứa wildcard

```powershell
$path = './report[final].txt'
# Ví dụ chỉ minh họa, không xóa hay mở file:
Test-Path -LiteralPath $path
```

Trong PowerShell, `-Path` thường cho phép wildcard ở các cmdlet tương ứng, còn `-LiteralPath` xử lý chính xác đường dẫn. Việc truyền đường dẫn đúng vẫn cần kiểm tra quyền, loại file, working directory và đặc điểm filesystem đích.

## 22. Dùng đường dẫn gốc cố định thay vì phụ thuộc working directory

`./result.csv` phụ thuộc **current working directory**. CI, service, scheduler hoặc IDE có thể khởi chạy script từ một thư mục khác terminal. Vì vậy, cùng lệnh ghi file có thể tạo output ở hai nơi.

Trong Bash, với script Bash chạy qua file, thường có thể bắt đầu từ thư mục chứa script:

```bash
# Chỉ dùng trong script Bash, không giả định cú pháp này là POSIX sh:
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)" || exit 1
printf 'Script directory: %s\n' "$script_dir"
```

Đoạn này phù hợp nhiều script đơn giản, nhưng với symlink phức tạp hoặc đường dẫn chứa newline/trường hợp đặc biệt còn cần thiết kế phù hợp. Không dùng command substitution để sao chép đường dẫn byte-tùy-ý mà không hiểu quy tắc cắt LF cuối.

Trong PowerShell:

```powershell
# Trong một file .ps1:
$scriptDir = $PSScriptRoot
Write-Output "Script directory: $scriptDir"
```

`$PSScriptRoot` phản ánh thư mục script được thực thi trong ngữ cảnh thích hợp; tại terminal tương tác nó có thể rỗng. Với file đầu ra, xây path bằng `Join-Path` và dùng API đường dẫn thay cho phép ghép chuỗi tùy ý.

**Ghi nhớ:** “đúng nội dung file” chưa đủ nếu mỗi nền tảng lại ghi ra **một đường dẫn khác** hoặc tạo/ghi đè tệp sai nơi.

## 23. Kiểm tra mã thoát, không coi file có dữ liệu là thành công

Pipeline có thể tạo file output nhưng một bước ở đầu pipeline thất bại. Trong Bash:

```bash
false | true
pipeline_status=$?
printf 'Status mac dinh: %s\n' "$pipeline_status"
```

Bash mặc định thường lấy status của lệnh cuối, nên pipeline trên trả `0` dù `false` thất bại. Có thể chụp từng status:

```bash
false | true
parts=("${PIPESTATUS[@]}")
printf 'false=%s; true=%s\n' "${parts[0]}" "${parts[1]}"
```

Hoặc bật `pipefail` trong phạm vi được kiểm soát:

```bash
(
  set -o pipefail
  false | true
  status=$?
  printf 'Status voi pipefail: %s\n' "$status"
)
```

`pipefail` không phải POSIX `sh` portable trên mọi môi trường. Cũng không nên coi mọi status khác 0 là lỗi nghiêm trọng: ví dụ `grep` thường dùng status 1 để báo không tìm thấy, có thể là kết quả bình thường.

Trong PowerShell, cần phân biệt `$?` (trạng thái lệnh PowerShell gần nhất) với `$LASTEXITCODE` (mã thoát chương trình native gần nhất trong những ngữ cảnh tương ứng). Cmdlet có thể phát **non-terminating error**, cần `-ErrorAction Stop` khi muốn xử lý bằng `try/catch`.

**Đầu ra ổn định không chỉ là bytes**: một workflow tái hiện được phải có chính sách rõ về lỗi, partial output và điều kiện cho phép publish artifact.

## 24. Hash và kiểm thử golden file: biết đang so sánh gì

Để kiểm tra byte-identical, SHA-256 là một checksum thường dùng. Cách gọi tool khác theo nền tảng:

```bash
# GNU/Linux thường có:
# sha256sum ./report.csv

# macOS thường có:
# shasum -a 256 ./report.csv
```

Với PowerShell 5.1 và 7+, khi có file:

```powershell
Get-FileHash -LiteralPath './report.csv' -Algorithm SHA256
```

Lệnh hash không chứng minh nội dung “đúng nghiệp vụ”, chỉ xác nhận các byte được so sánh theo cùng thuật toán. Nếu test giữa các OS sai checksum, điều tra:

1. BOM và encoding.
2. LF/CRLF và newline cuối.
3. Thứ tự hàng/thuộc tính.
4. Định dạng số và timestamp.
5. Khoảng trắng/thụt lề/escape serialization.
6. Tool và phiên bản library.
7. Dữ liệu thay đổi thực tế, thay vì chỉ format.

Với JSON, có thể parse rồi so sánh schema/ngữ nghĩa trước khi áp yêu cầu canonical bytes. Với CSV, đừng dùng so sánh raw line nếu trong trường có quoted newline hoặc thứ tự hàng không được định nghĩa.

## 25. Bài thực hành A: Bash cố định locale đúng nơi cần

Bài tập chỉ in ra stdout, không sửa file:

```bash
printf '%s\n' '--- Sap xep chuoi ASCII ---'
printf 'b\na\nc\n' | LC_ALL=C sort

printf '%s\n' '--- Sap xep TSV theo diem, roi ten ---'
printf 'Lan\t9\nMinh\t7\nAn\t9\n' |
  LC_ALL=C sort -t "$(printf '\t')" -k2,2n -k1,1

printf '%s\n' '--- Dinh dang so ---'
LC_ALL=C awk 'BEGIN { printf "%.2f\n", 3.5 }'

printf '%s\n' '--- Quan sat bytes ---'
printf 'alpha\nbeta\n' | od -An -tx1
```

Kết quả dự kiến:

- Phần đầu in `a`, `b`, `c` theo thứ tự.
- Phần TSV in `Minh` trước vì điểm 7, sau đó `An` trước `Lan` khi cùng điểm 9 theo khóa phụ.
- `awk` in `3.50`.
- `od` thể hiện các byte ASCII của `alpha`/`beta` và các byte LF `0a`.

**Tự kiểm tra:** bỏ `LC_ALL=C` trước `sort` khi máy có locale khác, so sánh nếu kết quả thay đổi. Nếu không thay đổi với tập ASCII đơn giản, điều đó không chứng minh locale không ảnh hưởng; hãy thử tập có chữ hoa, chữ thường và ký tự Unicode theo quyền locale có sẵn.

## 26. Bài thực hành B: PowerShell tạo bytes ổn định trong thư mục tạm

Đoạn này dùng `InvariantCulture`, UTF-8 không BOM, LF và tên file ngẫu nhiên; không sửa cấu hình người dùng:

```powershell
$culture = [System.Globalization.CultureInfo]::InvariantCulture
$encoding = [System.Text.UTF8Encoding]::new($false)

[string[]]$names = @('beta', 'Alpha', 'alpha')
[Array]::Sort($names, [StringComparer]::Ordinal)

$numberText = ([decimal]1.25).ToString('0.00', $culture)
$timestamp = [DateTimeOffset]::Parse(
    '2026-05-10T08:30:00+07:00',
    $culture
).ToUniversalTime().ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $culture)

$lines = @('name') + $names + @("amount=$numberText", "time=$timestamp")
$text = ($lines -join "`n") + "`n"

$file = Join-Path ([IO.Path]::GetTempPath()) (
    'locale-stable-' + [guid]::NewGuid().ToString('N') + '.txt'
)

try {
    [IO.File]::WriteAllText($file, $text, $encoding)
    $bytes = [IO.File]::ReadAllBytes($file)
    $hex = [BitConverter]::ToString($bytes)

    Write-Output "Byte count: $($bytes.Length)"
    Write-Output "Has UTF-8 BOM: $($hex.StartsWith('EF-BB-BF'))"
    Write-Output "Has CRLF: $($hex.Contains('0D-0A'))"
    Write-Output "Amount: $numberText"
    Write-Output "Timestamp: $timestamp"
}
finally {
    if (Test-Path -LiteralPath $file) {
        Remove-Item -LiteralPath $file -Force
    }
}
```

Dự kiến không có UTF-8 BOM, không có CRLF, amount là `1.25` và timestamp là `2026-05-10T01:30:00Z`. Tổng số bytes phụ thuộc đúng chuỗi cố định trong bài, không phụ thuộc ngày giờ hiện tại.

**Chú ý:** cách kiểm tra byte bằng chuỗi hex `Contains('0D-0A')` là ví dụ minh họa đơn giản với định dạng hex do `BitConverter` tạo; với file nhị phân tùy ý, nên duyệt byte array để xác minh CRLF thay vì tìm chuỗi hiển thị.

## 27. Bài thực hành C: kiểm tra Unicode normalization

Trong PowerShell, hai chuỗi có thể hiển thị gần giống nhau:

```powershell
$composed = [string][char]0x00E9
$decomposed = 'e' + [char]0x0301

$composedBytes = [Text.Encoding]::UTF8.GetBytes($composed)
$decomposedBytes = [Text.Encoding]::UTF8.GetBytes($decomposed)

Write-Output ("Composed: " + [BitConverter]::ToString($composedBytes))
Write-Output ("Decomposed: " + [BitConverter]::ToString($decomposedBytes))
Write-Output ("Ordinal equal: " + [string]::Equals(
    $composed,
    $decomposed,
    [StringComparison]::Ordinal
))

$normalized = $decomposed.Normalize([Text.NormalizationForm]::FormC)
Write-Output ("NFC equal: " + [string]::Equals(
    $composed,
    $normalized,
    [StringComparison]::Ordinal
))
```

Dự kiến:

- Bytes khác nhau trước normalize.
- Ordinal comparison trước normalize trả `False`.
- Sau chuẩn hóa NFC về Form C, so sánh ordinal có thể trả `True` cho cặp ký tự này.

Điều đó giải thích vì sao hai tên/giá trị nhìn giống nhau có thể có checksum khác. **Không tự normalize tên file trên ổ đĩa nếu không hiểu quy tắc filesystem**; xử lý trên dữ liệu ứng dụng hoặc khóa so sánh theo contract, không thay đổi đường dẫn vật lý một cách mù quáng.

## 28. Ma trận kiểm thử đa nền tảng

Một bài test “đã chạy trên máy tôi” không đủ. Tạo ma trận có chủ đích:

| Biến thay đổi | Trường hợp tối thiểu | Điều cần đo |
|---|---|---|
| Locale Unix | `C` và một locale UTF-8 khả dụng | Sort, regex, numeric parse |
| Culture PowerShell | `InvariantCulture` và CurrentCulture | Format/parse decimal, ngày |
| Timezone | UTC và một offset khác | Timestamp canonical |
| OS | Linux, macOS, Windows (nếu hỗ trợ) | Path, newline, tool options |
| Shell | Bash, POSIX `sh`, PS5.1, PS7+ (theo support) | Cú pháp hợp lệ, object vs bytes |
| Encoding | UTF-8 không BOM, có BOM, UTF-16LE | File bytes, parser, header |
| Newline | LF, CRLF, file thiếu LF cuối | Đếm dòng và golden file |
| Unicode | ASCII, tiếng Việt, ký tự combining | Collation, normalization, byte count |
| Dữ liệu biên | Rỗng, dấu phẩy, dấu nháy, newline trong field | CSV/JSON parser và quoting |
| Filesystem | Tên có khoảng trắng, ký tự wildcard, khác case | Thứ tự duyệt, path resolution |
| Pipeline | Producer thất bại, consumer thành công | Status, partial output |

Không nhất thiết mọi dự án phải chạy tất cả tổ hợp. Hãy chọn những chiều ảnh hưởng trực tiếp đến hợp đồng dữ liệu. Với CI, ghi lại **runtime, phiên bản tool, locale/culture, TZ, encoding và hash hoặc kết quả parse** đủ để tái hiện lỗi.

Đối với output byte-stable, nên có cả test schema/ngữ nghĩa và test bytes. Một golden file chỉ kiểm tra byte có thể phát hiện sai khác nhưng không chỉ ra nguyên nhân nghiệp vụ.

## 29. Những rủi ro bảo mật và vận hành đi cùng reproducibility

1. **Locale cố định không sanitize input.** `LC_ALL=C` không loại bỏ shell metacharacter, không chặn path traversal và không biến CSV tùy ý thành dữ liệu an toàn.
2. **Quoting vẫn bắt buộc.** Với Bash, `"$path"` giữ ranh giới đối số; PowerShell dùng `-LiteralPath` khi cần tránh wildcard.
3. **Không parse đầu ra dành cho người đọc.** `ls`, bảng `Format-Table`, thông báo lỗi và text format theo culture không phải API ổn định cho dữ liệu máy đọc.
4. **Không cho secret vào artifact hoặc log.** Kết quả deterministic nhưng tiết lộ token vẫn là rủi ro.
5. **Không ghi đè file thật khi thử encoding.** `>` có thể truncate file; dùng file tạm mới có tên ngẫu nhiên.
6. **Không cố định timezone rồi bỏ qua ý nghĩa lịch.** Lịch hẹn địa phương có thể cần timezone cụ thể và quy tắc DST; UTC chỉ phù hợp khi dữ liệu là instant cần chuẩn hóa.
7. **Không giả định mọi bước đều thuần hàm.** Tên file ngẫu nhiên, thời gian hiện tại, thứ tự process, dữ liệu mạng hoặc tiến trình song song có thể khiến output thay đổi dù locale đã cố định.
8. **Không chạy lại nội dung đầu vào như lệnh shell.** Dữ liệu từ file, API hoặc người dùng không nên đi qua `eval`, `Invoke-Expression` hoặc `shell=True` nếu không có lý do kỹ thuật và cơ chế bảo vệ phù hợp.
9. **Kiểm tra mã thoát lẫn output.** File chứa vài dòng không chứng minh pipeline hoàn thành nếu producer đã lỗi giữa chừng.
10. **Cố định những phụ thuộc có ảnh hưởng.** Khi yêu cầu byte reproducibility nghiêm ngặt, phiên bản serializer, thuật toán sort, runtime và dữ liệu timezone/Unicode có thể cần được pin cùng với input.

## 30. Checklist xử lý sự cố khi hai môi trường cho kết quả khác

| Hiện tượng | Nguyên nhân khả dĩ | Bước xác minh |
|---|---|---|
| Hàng CSV khác thứ tự | Locale/culture, input order hoặc tie-breaker thiếu | Ghi khóa sort, culture và thứ tự record gốc |
| `3.5` thành `3,5` | Culture/`LC_NUMERIC` | Parse/format bằng invariant contract |
| Tên tháng đổi ngôn ngữ | `LC_TIME` hoặc CurrentCulture | Dùng timestamp UTC ISO format có chủ đích |
| Cùng JSON nhưng hash khác | Whitespace, property order, numeric/escape format | So sánh parsed JSON trước, rồi bytes |
| Đầu file có byte lạ `EF BB BF` | UTF-8 BOM | Xem bytes đầu file, chỉ rõ writer |
| File có `FF FE` đầu | UTF-16LE BOM thường gặp | Kiểm tra encoding trước khi parser đọc |
| Chỉ khác `0D` tại cuối mỗi dòng | CRLF so với LF | Xem hex và newline policy |
| `sed -i` lỗi trên macOS | GNU/BSD syntax khác | Dùng lệnh tương thích hoặc runtime API |
| `sort -V` không tồn tại | Option không portable | Dùng parser phiên bản thật |
| Filename bị tách thành nhiều phần | `ls`/word splitting, LF trong tên file | Dùng mảng và NUL-delimited stream |
| Đường dẫn output khác vị trí | Working directory khác | Dùng thư mục gốc xác định |
| Regex khác kết quả | `LC_CTYPE`/regex engine/Unicode | Xác định tập ký tự và engine |
| Hash khác dù text nhìn giống | Unicode normalization hoặc encoding | Kiểm tra code points và byte stream |
| Pipeline báo thành công dù có lỗi ở đầu | Mã thoát theo lệnh cuối | `PIPESTATUS`/`pipefail` hoặc cơ chế tương ứng |
| PowerShell 5.1 và 7+ ghi khác byte | Encoding/BOM/newline/cmdlet behavior | Ghi bytes tường minh, test hai phiên bản |

**Quy trình chẩn đoán:** trước hết xác định **khác dữ liệu hay khác biểu diễn**, rồi kiểm tra **locale/culture → quy tắc sort/parse → timezone → encoding/BOM → newline → công cụ/runtime → status pipeline**. Chỉ thay một yếu tố mỗi lần thử nghiệm để biết nguyên nhân chính xác.

## 31. Câu hỏi tự kiểm tra và đáp án định hướng

1. Hai file JSON có cùng dữ liệu nhưng thứ tự thuộc tính khác nhau có nhất thiết có cùng SHA-256 không?
2. `LC_ALL`, `LC_COLLATE` và `LANG` thường ưu tiên thế nào trong POSIX locale?
3. Khi nào `LC_ALL=C sort` là lựa chọn phù hợp? Khi nào nó không thể thay cho collation tiếng Việt?
4. `C.UTF-8` có chắc chắn được cài trên mọi máy POSIX không?
5. Vì sao `sort` có hai record cùng khóa cần một tie-breaker rõ?
6. `[StringComparer]::Ordinal` của PowerShell có bảo đảm cùng thứ tự Unicode với `LC_ALL=C sort` trong Bash không?
7. `3,14` có chắc nghĩa là ba phẩy mười bốn trong mọi culture không?
8. Vì sao dùng `InvariantCulture` với số xuất cho dữ liệu máy đọc?
9. Hai timestamp có offset khác nhau có thể biểu diễn cùng một instant không?
10. Tại sao `date -u` với format cố định vẫn không cho artifact byte-identical nếu dữ liệu là thời gian hiện tại?
11. BOM UTF-8 có những byte nào? Vì sao có thể ảnh hưởng tên cột CSV?
12. `-Encoding UTF8` có mặc nhiên cho cùng BOM trên Windows PowerShell 5.1 và PowerShell 7+ không?
13. LF và CRLF khác nhau ở byte nào?
14. Vì sao `Format-Table` không nên là định dạng trao đổi dữ liệu với ứng dụng khác?
15. `ConvertTo-Json -Compress` có bảo đảm JSON canonical trên mọi runtime không?
16. Vì sao `date -d`, `sort -V` và `sed -i` cần được xem xét khi chạy trên macOS?
17. Tại sao `files=($(ls))` không an toàn cho danh sách tên file POSIX?
18. Vì sao UTF-8 byte comparison và .NET ordinal comparison có thể không đồng nhất?
19. Có thể dùng `Get-FileHash` để chứng minh dữ liệu nghiệp vụ đúng mà không cần parser/validation không?
20. Vì sao phải kiểm tra status pipeline ngay cả khi file output tồn tại?
21. Trong PowerShell, `$LASTEXITCODE` có luôn phản ánh lỗi của cmdlet gần nhất không?
22. Khi chạy CI đa nền tảng, nên ghi lại ít nhất những thông số môi trường nào?

**Gợi ý đáp án:** (1) không; (2) `LC_ALL` ưu tiên cao, rồi nhóm cụ thể, rồi `LANG`; (3) phù hợp thứ tự byte, không thay thế sắp chữ theo ngôn ngữ; (4) không; (5) bảo đảm thứ tự record cùng khóa xác định; (6) không, UTF-16 ordinal khác UTF-8 byte ở một số ký tự; (7) không, còn tùy quy tắc nguồn; (8) giữ dấu thập phân và format đã định; (9) có, sau quy đổi offset; (10) giá trị thời gian thực thay đổi; (11) `EF BB BF`, parser có thể xem là dữ liệu; (12) không; (13) CRLF có thêm `0D`; (14) đó là presentation; (15) không; (16) chúng có thể là GNU-specific hoặc có cú pháp BSD khác; (17) tên file có thể chứa space/LF; (18) dùng đơn vị so sánh khác nhau; (19) không, hash chỉ xác nhận byte; (20) producer có thể thất bại; (21) không; (22) shell, runtime/tool version, locale/culture, timezone, encoding/newline policy, cwd và status.

**Ghi nhớ:** để kết quả xử lý dữ liệu ổn định khi locale hoặc nền tảng thay đổi, hãy xác định **hợp đồng đầu ra** trước: thứ tự so sánh, số, thời gian, encoding, BOM, newline, định dạng serialization và chính sách lỗi. Dùng Bash/POSIX tools hay PowerShell theo đúng phạm vi, cố định điều kiện có ảnh hưởng và kiểm tra **cả ngữ nghĩa lẫn bytes** khi cần. Reproducibility là kết quả của một chuỗi quyết định tường minh, không phải chỉ đặt một biến môi trường rồi kỳ vọng mọi thứ giống nhau.
