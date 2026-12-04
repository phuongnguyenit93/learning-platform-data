# Định dạng số, ngày giờ và dữ liệu cần phân tích tự động

## 1. Một chuỗi nhìn giống nhau có thể mang nhiều nghĩa

Bạn nhận được báo cáo từ hai máy:

```text
Máy A: amount=1,234.50; date=12/04/2026
Máy B: amount=1.234,50; date=04/12/2026
```

Nếu đọc bằng mắt, bạn có thể đoán cả hai đều nói về **một nghìn hai trăm ba mươi tư phẩy năm** và **ngày 4 tháng 12 năm 2026**. Nhưng phần mềm không có quyền đoán như vậy. Chuỗi `1,234` có thể là một nghìn hai trăm ba mươi tư hoặc một phẩy hai ba bốn, còn `12/04/2026` có thể là ngày 12 tháng 4 hoặc ngày 4 tháng 12. Hai cách hiểu đều hợp lý trong những ngữ cảnh khác nhau.

Trong shell và script tự động hóa, lỗi này không chỉ làm hiển thị xấu: nó có thể dẫn tới **tính sai tiền, phân tích sai số đo, chọn nhầm ngày, sắp xếp sai dữ liệu hoặc tạo tên file không nhất quán**.

Bài thuộc chương **Ngôn ngữ và mã hóa** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** — học cách làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào ra, pipeline và mã thoát, phân biệt Bash với PowerShell để tự động hóa công việc an toàn và dễ kiểm tra. Trọng tâm ở đây là **phân biệt định dạng cho người đọc với định dạng làm giao thức cho máy**, không giới hạn ở ngôn ngữ lập trình cụ thể.

### 1.1. Sau bài học, bạn có thể

- Giải thích `locale`, `culture` và `time zone` ảnh hưởng gì đến số, ngày giờ và văn bản.
- Phân biệt **giá trị số**, **chuỗi số đã định dạng** và **định dạng wire/storage**.
- Chọn cách biểu diễn không nhập nhằng: số thập phân dùng dấu chấm và ngày giờ ISO 8601/RFC 3339 kèm offset/UTC khi thích hợp.
- Nhận biết vấn đề của dấu phân cách hàng nghìn, dấu phẩy thập phân, khoảng trắng Unicode, ngày kiểu `dd/MM/yyyy`/`MM/dd/yyyy`, múi giờ và DST.
- Điều khiển ảnh hưởng của `LANG`, `LC_NUMERIC`, `LC_TIME`, `LC_ALL` và `TZ` trong lệnh Bash/POSIX khi môi trường hỗ trợ.
- Dùng PowerShell/.NET với `CultureInfo.InvariantCulture` và `DateTimeOffset` cho dữ liệu trao đổi ổn định.
- Hiểu vì sao `%DATE%`/`%TIME%` của CMD không phải timestamp chuẩn cho máy.
- Thiết kế CSV/JSON và luồng stdout đủ rõ về delimiter, encoding, schema và lỗi.
- Viết bước kiểm tra dữ liệu, phân tích thất bại minh bạch thay vì âm thầm đoán định dạng.

### 1.2. Sơ đồ nguyên tắc

```mermaid
flowchart TD
    A["Giá trị nghiệp vụ: số, ngày, thời điểm"] --> B{"Dùng để làm gì?"}
    B -->|"Hiển thị cho người"| C["Locale / culture của người đọc"]
    B -->|"Trao đổi / lưu / phân tích tự động"| D["Hợp đồng định dạng cố định"]
    C --> E["Ví dụ: 1.234,50 và 04/12/2026"]
    D --> F["Ví dụ: 1234.50 và 2026-12-04T07:00:00Z"]
    F --> G["Validate, parse exact, giữ đúng kiểu dữ liệu"]
    G --> H["Tính toán / lọc / so sánh / xuất dữ liệu"]
    H --> I["Chỉ format theo locale ở lớp hiển thị"]
```

**Quy tắc cốt lõi:** định dạng **địa phương hóa để người dùng đọc** khác với định dạng **bất biến để máy phân tích**. Đừng lấy text trình bày từ màn hình terminal rồi coi đó là giao thức dữ liệu vĩnh viễn.

## 2. Phân biệt locale, culture, encoding và time zone

Những khái niệm này có liên quan nhưng giải quyết các câu hỏi khác nhau:

| Khái niệm | Nó quyết định điều gì? | Ví dụ |
| --- | --- | --- |
| **Locale / culture** | Quy ước hiển thị, phân tích số/ngày, ngôn ngữ tên tháng, đôi khi sắp xếp | `vi-VN`, `en-US`, `de-DE` |
| **Number format** | Dấu thập phân, phân nhóm chữ số, dấu âm, ký hiệu tiền tệ | `1,234.50` so với `1.234,50` |
| **Date/time format** | Thứ tự ngày-tháng-năm, tên tháng, 12/24 giờ | `12/04/2026`, `04.12.2026` |
| **Time zone** | Quy tắc ánh xạ thời điểm UTC thành giờ địa phương tại một vùng | `Asia/Ho_Chi_Minh`, `Europe/Berlin` |
| **UTC offset** | Độ lệch UTC tại **một thời điểm** | `+07:00`, `-05:00` |
| **Encoding** | Cách ký tự Unicode được mã hóa thành byte | UTF-8, UTF-16LE |
| **Collation** | Quy tắc so sánh/sắp xếp chuỗi | Thứ tự chữ có dấu, chữ hoa/thường |
| **Schema / protocol** | Kiểu dữ liệu, trường bắt buộc, quy tắc parse | JSON number, CSV cột amount, RFC 3339 timestamp |

### 2.1. Locale không tự là time zone

Một tiến trình dùng culture `vi-VN` **không có nghĩa** đồng hồ phải là UTC+07:00. Người dùng có thể chọn giao diện tiếng Việt khi ở châu Âu; một server tại Việt Nam có thể ghi log theo UTC; một tiến trình container có thể dùng locale cố định nhưng timezone khác.

Ví dụ: `2026-12-04T14:00:00+07:00` và `2026-12-04T07:00:00Z` mô tả **cùng một thời điểm**, bất kể ngôn ngữ giao diện. Chữ `Z` biểu thị offset UTC bằng 0 trong ngữ cảnh chuẩn timestamp.

### 2.2. UTF-8 không giải quyết sự nhập nhằng của ngày/số

UTF-8 giúp chuyển các ký tự như `đ`, `é` hoặc dấu phân cách Unicode thành byte nhất quán khi cả hai bên **đồng ý cách giải mã**. Tuy nhiên, hai chuỗi `1,234` và `1.234` đều có thể được mã hóa hoàn toàn hợp lệ bằng UTF-8 nhưng vẫn không thống nhất **ý nghĩa số**.

Ngược lại, một bản ghi số/ngày đúng schema nhưng bị đọc nhầm encoding có thể làm mất tên cột, tên tháng hoặc dấu phân cách không phải ASCII. Vì vậy phải quản lý **cả encoding lẫn format/schema**.

### 2.3. Cùng tên “locale” nhưng hệ thống dùng cách đặt khác

Trên hệ POSIX, bạn thường gặp tên như:

```text
vi_VN.UTF-8
en_US.UTF-8
C
C.UTF-8
```

Trong .NET/PowerShell, culture thường có dạng:

```text
vi-VN
en-US
de-DE
```

Đây không phải các chuỗi **luôn đổi qua lại được bằng cách thay dấu gạch dưới thành dấu gạch ngang**. Locale POSIX phụ thuộc danh sách locale đã cài và C library; culture .NET phụ thuộc nền tảng/runtime và dữ liệu toàn cầu hóa. `C.UTF-8` cũng không có trên mọi hệ thống. Luôn thử trên môi trường triển khai thực.

## 3. Số để hiển thị khác số để tính toán

Giá trị số `1234.5` không chứa “dấu phẩy hay dấu chấm hàng nghìn” theo bản chất toán học. Những ký tự đó thường xuất hiện khi **format thành chuỗi**. Cùng một giá trị có thể có nhiều hình thức hiển thị:

| Mục đích trình bày | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| Dạng máy, thập phân dùng dấu chấm | `1234.50` | Dễ đưa vào một protocol đã quy định decimal point |
| Thói quen Mỹ | `1,234.50` | Dấu phẩy nhóm nghìn, chấm thập phân |
| Thói quen ở một số nước châu Âu | `1.234,50` | Dấu chấm nhóm nghìn, phẩy thập phân |
| Dạng có khoảng trắng nhóm | `1 234,50` | Khoảng trắng thường hoặc Unicode space tùy locale |
| Tỷ lệ phần trăm | `12.5%` hoặc `12,5 %` | Cách format còn gồm tỷ lệ và khoảng cách |

Ví dụ là các **quy ước có thể gặp**, không cam kết mỗi culture ở mọi phiên bản runtime sẽ xuất đúng ký tự/hình thức đó.

### 3.1. Dấu phân cách hàng nghìn không phải dữ liệu số

Nếu API yêu cầu số thực decimal point theo schema:

```text
1234.50
```

thì đừng đưa `1,234.50` hoặc `1.234,50` chỉ vì người dùng đọc quen như vậy. Bộ parse dùng invariant format có thể từ chối, cắt chuỗi hoặc hiểu thành số khác tùy chính sách parser.

Các thông tin định dạng nên được áp dụng **khi hiển thị cho con người**, sau khi giá trị đã được lưu và tính theo kiểu số thích hợp.

### 3.2. Dấu thập phân và dấu phân cách trường là hai lớp khác nhau

Trong CSV:

```csv
id,amount
A,1234.50
```

đây là dấu phẩy **phân cách trường** và dấu chấm **phân cách phần nguyên/thập phân** theo schema đã chọn.

Nếu dữ liệu số được trình bày là `1234,50` mà vẫn dùng dấu phẩy làm delimiter, hàng dữ liệu:

```text
A,1234,50
```

có thể trở thành **ba cột** đối với parser CSV, thay vì hai cột. Quote trường hoặc chọn delimiter khác có thể giải quyết phân tách cột, **nhưng parser còn cần biết format số**. Không có chuyện chỉ đổi delimiter là đủ để xác định nghĩa decimal.

### 3.3. Ký tự khoảng trắng có thể không phải ASCII space

Một số culture dùng **non-breaking space** hoặc **narrow no-break space** để nhóm chữ số. Chúng trông rất giống dấu cách thông thường nhưng khác code point và byte:

| Ký tự | Unicode | Vai trò có thể gặp |
| --- | --- | --- |
| Space | `U+0020` | Khoảng trắng thông thường |
| No-break space | `U+00A0` | Khoảng trắng không ngắt dòng |
| Narrow no-break space | `U+202F` | Khoảng trắng hẹp không ngắt dòng |

Không viết một parser bằng cách đơn giản “xóa mọi dấu cách” rồi ép kiểu số: nó có thể biến đổi dữ liệu ngoài ý định, kể cả khi phía phát dùng một quy tắc nhóm khác. Nếu nhận số theo locale, hãy sử dụng **parser đúng locale và bộ quy tắc chặt chẽ**.

### 3.4. So sánh và sắp xếp theo chuỗi có thể sai số học

```text
Text:  "10" < "2" (so sánh từ điển, trong nhiều kiểu sort)
Number: 10 > 2
```

Đừng `sort` các chuỗi số theo quy tắc ký tự rồi coi thứ tự là tăng dần giá trị. Cần parse về **kiểu numeric**, sau đó so sánh numeric. Tương tự, việc dùng `grep` trên ngày đã locale-format chỉ có thể khớp chuỗi, không tự hiểu thứ tự thời gian.

## 4. Thiết kế một định dạng số bất biến cho máy

Một giao thức đơn giản có thể quy định trường `amount` là **số thập phân không có dấu phân nhóm hàng nghìn**, dùng dấu chấm `.`, ký hiệu âm `-` và không có ký hiệu tiền tệ:

```text
0
1234.50
-24.75
0.125
```

Đây là **hợp đồng định dạng do ứng dụng quy định**, không phải kết quả bắt buộc của mọi locale. Với số tiền, schema còn phải có **đơn vị tiền tệ** và quy tắc làm tròn/chính xác, chẳng hạn `amount_minor_units` là số nguyên đếm đơn vị nhỏ nhất hoặc một decimal có scale cố định.

### 4.1. Số hữu tỉ thập phân và số thực nhị phân

Nhiều ngôn ngữ dùng floating-point nhị phân (IEEE 754) cho số có phần lẻ. Giá trị như `0.1` không biểu diễn chính xác bằng hữu hạn bit nhị phân trong các định dạng phổ biến; tổng nhiều phép toán có thể cho sai số nhỏ khi xuất đầy đủ.

Không dùng “đổi dấu phẩy thành dấu chấm” như giải pháp cho **độ chính xác của kiểu số**. Đây là hai vấn đề độc lập:

- **Locale/format:** chuỗi nào đại diện cho số?
- **Numeric representation:** số được lưu/tính bằng kiểu gì và có sai số/overflow không?

Với tiền hoặc đại lượng yêu cầu thập phân chính xác, cân nhắc kiểu `decimal` theo nền tảng hoặc số nguyên đơn vị nhỏ nhất; xác định quy tắc làm tròn trước khi export.

### 4.2. Cố định số chữ số sau dấu chấm có thể làm tròn

Ví dụ một giá trị đầu vào `1.235` khi format chỉ hai chữ số sau dấu thập phân sẽ cần quy tắc làm tròn. Không nên ngầm giả định mọi thư viện dùng cùng midpoint rounding, cùng kiểu số và cùng precision.

Nếu giao thức cần **bảo toàn độ chính xác**, hãy xác định scale, giới hạn số chữ số, cách làm tròn và xử lý số vượt khoảng. Nếu chỉ cần hiển thị `1,24` cho người đọc, đó là vấn đề trình bày.

### 4.3. Không trộn số và đơn vị vào một trường numeric

Tránh dùng một trường cần parse số chứa:

```text
1.234,50 đ
12,5 %
24 °C
```

Một mô hình tốt hơn:

```json
{
  "amount": 1234.50,
  "currency": "VND",
  "ratio": 0.125,
  "temperature": 24,
  "temperature_unit": "C"
}
```

Giá trị `1234.50` ở đây là **JSON number** (không có dấu phẩy nhóm nghìn), còn mã tiền tệ và đơn vị là các trường khác. Đây chỉ là mô hình minh họa; thực tế tiền VND có thể được lưu theo **minor units/số nguyên** và phải tuân theo hợp đồng chính xác của hệ thống.

### 4.4. Biểu thức khoa học, NaN và Infinity cần hợp đồng riêng

Một số format chấp nhận `1.23e4`, một số từ chối; có thư viện thể hiện giá trị đặc biệt như `NaN` hoặc `Infinity` nhưng **JSON chuẩn không có literal numeric NaN/Infinity**. Nếu trường cần tiếp nhận số rất lớn, số rất nhỏ hoặc giá trị thiếu, hãy quy định cách biểu diễn cụ thể (number, string, null hoặc object trạng thái) và kiểm tra ngay khi nhận.

Đừng coi mọi kết quả của `ToString()` trên một object numeric đều là một JSON number hợp lệ.

## 5. PowerShell: culture của người dùng và invariant cho máy

PowerShell tận dụng .NET, nơi `System.Globalization.CultureInfo` điều khiển nhiều quy tắc chuyển đổi/định dạng. Bạn có thể xem culture của phiên và **chọn rõ culture khi format**, thay vì thay toàn bộ cài đặt của hệ thống chỉ để xuất một báo cáo.

### 5.1. Quan sát culture đang hoạt động

```powershell
# Chi doc; chay tren Windows PowerShell 5.1 hoac PowerShell 7+.
Get-Culture
Get-UICulture
[System.Globalization.CultureInfo]::CurrentCulture.Name
[System.Globalization.CultureInfo]::InvariantCulture.Name
```

`Get-Culture` thường phản ánh culture dùng cho quy tắc định dạng; `Get-UICulture` liên quan ngôn ngữ giao diện/thông điệp tài nguyên. Chúng **có thể khác nhau**, và có thể chịu ảnh hưởng host, thread, phiên bản PowerShell hoặc cài đặt môi trường.

`InvariantCulture.Name` thường là chuỗi rỗng, **không** có nghĩa là một locale người dùng bị thiếu. Nó là culture đặc biệt phục vụ kết quả ổn định giữa các culture thông thường.

### 5.2. Cùng một `decimal` hiển thị theo culture khác nhau

```powershell
$value = [decimal]1234.5
$us = [Globalization.CultureInfo]::GetCultureInfo('en-US')
$de = [Globalization.CultureInfo]::GetCultureInfo('de-DE')
$inv = [Globalization.CultureInfo]::InvariantCulture

[string]::Format($us,  '{0:N2}', $value)
[string]::Format($de,  '{0:N2}', $value)
[string]::Format($inv, '{0:F2}', $value)
```

Ở các môi trường globalization phổ biến, có thể thấy:

```text
1,234.50
1.234,50
1234.50
```

Ý nghĩa của định dạng:

- `N2`: hiển thị số với **hai chữ số thập phân và nhóm hàng nghìn** theo culture.
- `F2`: định dạng fixed-point với **hai chữ số thập phân**, thông thường không nhóm nghìn.
- `InvariantCulture`: chọn quy tắc cố định cho định dạng máy đơn giản, thay vì lệ thuộc máy của người chạy.

Các ví dụ là giá trị minh họa, không phải khẳng định mọi nền tảng luôn dùng cùng Unicode space hoặc cùng dữ liệu globalization cho mọi culture.

### 5.3. Format thành chuỗi làm mất kiểu số

```powershell
$number = [decimal]1234.5
$display = [string]::Format(
    [Globalization.CultureInfo]::GetCultureInfo('de-DE'),
    '{0:N2}',
    $number
)

$number.GetType().Name
$display.GetType().Name
```

Kết quả kiểu dự kiến là `Decimal` và `String`. Sau `Format()`, bạn có chuỗi cho người đọc, không phải một giá trị số giữ nguyên kiểu. Nếu muốn tiếp tục cộng/trừ/so sánh, giữ `$number` ở dạng numeric và chỉ format **ở lớp hiển thị cuối**.

### 5.4. Parser numeric phải biết culture hoặc invariant rõ ràng

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$styles = [Globalization.NumberStyles]::AllowLeadingSign -bor
          [Globalization.NumberStyles]::AllowDecimalPoint

$parsed = [decimal]::Parse('1234.50', $styles, $inv)
$parsed.GetType().Name
```

Đoạn này chỉ chấp nhận những thành phần phù hợp với `NumberStyles` đã chọn (ngoài các ràng buộc của parser). Nó **không bật cho phép dấu phân nhóm nghìn**, vì schema ví dụ quy định không có dấu phân nhóm.

Đừng dùng `[decimal]::Parse('1,234.50')` không có culture rồi mặc nhiên hiểu giá trị đó theo mọi máy như nhau. Hãy chọn **đúng parser culture của nguồn** hoặc hợp đồng invariant của giao thức.

### 5.5. Dữ liệu chưa tin cậy: thử parse và báo lỗi

```powershell
function Convert-InvariantAmount {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Text)

    $culture = [Globalization.CultureInfo]::InvariantCulture
    $styles = [Globalization.NumberStyles]::AllowLeadingSign -bor
              [Globalization.NumberStyles]::AllowDecimalPoint
    $value = [decimal]0

    $ok = [decimal]::TryParse($Text, $styles, $culture, [ref]$value)
    if (-not $ok) {
        throw "Invalid invariant decimal amount."
    }

    $value
}

Convert-InvariantAmount -Text '1234.50'
```

Function trả kiểu `Decimal` qua Success pipeline khi hợp lệ và tạo terminating error khi không parse được. Trong ứng dụng thật, có thể thêm quy tắc **không cho giá trị âm**, giới hạn max/min, scale, độ dài và cách xử lý dấu cộng. Tránh ghi nguyên text nhạy cảm của người dùng vào error log.

**Lưu ý giới hạn:** `TryParse` với `NumberStyles` là một **parser có quy tắc**, không phải regex chứng minh chuỗi khớp từng byte với một grammar tự định nghĩa. Nếu API yêu cầu nghiêm ngặt đúng `[+-]?[0-9]+(\.[0-9]+)?`, hãy kiểm tra grammar trước và mới parse, đồng thời xác định có cho phép khoảng trắng/leading zeros hay không.

## 6. POSIX/Bash: locale từ biến môi trường

Trên nhiều hệ POSIX, locale có thể được chọn bằng các biến môi trường như `LANG`, `LC_NUMERIC`, `LC_TIME`, `LC_COLLATE` và `LC_ALL`. Chương trình dùng thư viện locale của hệ có thể áp dụng những thiết lập đó, nhưng **không phải mọi chương trình đều sử dụng locale theo cách giống nhau**.

### 6.1. Quan sát mà không sửa gì

```sh
printf 'LANG=%s\n' "${LANG-}"
printf 'LC_ALL=%s\n' "${LC_ALL-}"
printf 'LC_NUMERIC=%s\n' "${LC_NUMERIC-}"
printf 'LC_TIME=%s\n' "${LC_TIME-}"
printf 'TZ=%s\n' "${TZ-}"
locale
```

Các ví dụ chạy được trong nhiều POSIX-compatible shells với lệnh `locale` có sẵn. Dùng `${VAR-}` để tránh lỗi khi biến chưa được đặt trong shell bật chế độ kiểm tra biến chưa khai báo.

Không suy `LANG=vi_VN.UTF-8` chắc chắn đã hoạt động chỉ vì biến có chuỗi ấy: một locale **chưa được cài trên OS/container** có thể khiến ứng dụng fallback hoặc phát cảnh báo. Dùng `locale -a` khi được hỗ trợ để quan sát các locale khả dụng.

### 6.2. Phân biệt các biến theo phạm vi ảnh hưởng

| Biến | Thông thường tác động tới |
| --- | --- |
| `LANG` | Giá trị mặc định cho các nhóm locale chưa được ghi đè |
| `LC_NUMERIC` | Định dạng/parse numeric của ứng dụng dùng locale |
| `LC_TIME` | Cách format tên ngày, tháng và thời gian |
| `LC_COLLATE` | Quy tắc sort/so sánh chuỗi trong các công cụ có hỗ trợ |
| `LC_CTYPE` | Phân loại ký tự, xử lý multibyte/character classes |
| `LC_MESSAGES` | Ngôn ngữ thông báo của công cụ có hỗ trợ |
| `LC_ALL` | Khi được đặt, ghi đè những nhóm `LC_*` và `LANG` tương ứng |
| `TZ` | Cấu hình timezone của nhiều công cụ theo thư viện/nền tảng; **không phải** nhóm `LC_*` |

Không nhầm `LC_ALL` với `TZ`: chọn số/thông điệp theo locale và chọn quy tắc múi giờ là hai quyết định độc lập.

### 6.3. Cố định locale chỉ cho một lệnh

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Với `date` kiểu POSIX thông dụng, lệnh in thời điểm hiện tại theo UTC với trường số và dấu phân cách cố định. Cú pháp `LC_ALL=C command` áp biến cho **lời gọi lệnh đó** trong ngữ cảnh shell thông thường, thay vì sửa hẳn cấu hình locale của tài khoản.

Với report số:

```sh
LC_ALL=C awk 'BEGIN { printf "%.2f\n", 1234.5 }'
```

Mục tiêu là một chuỗi ASCII decimal point từ một giá trị numeric do code kiểm soát. Nếu môi trường không có `awk`, chọn công cụ tương đương có hợp đồng format invariant rõ. **Đừng** suy nó sẽ parse đúng text `1.234,5` chỉ vì đã đặt `LC_ALL=C`.

### 6.4. Khi `LC_ALL` đã đặt, thay `LC_NUMERIC` có thể không đủ

Ví dụ môi trường có `LC_ALL=de_DE.UTF-8`. Một tiến trình con được truyền `LC_NUMERIC=C` nhưng vẫn còn `LC_ALL` sẽ thường tiếp tục chịu ưu tiên của `LC_ALL`.

Nếu mục tiêu là định dạng máy cho **một lệnh**, có thể chủ động dùng `LC_ALL=C command`. Nếu chỉ muốn thay numeric mà vẫn giữ thông báo tiếng Việt, cần xác định và xử lý đúng thứ tự ưu tiên biến locale, không tuyên bố rằng một `LC_NUMERIC=C` luôn thắng bất kỳ `LC_ALL` hiện có.

### 6.5. C locale không phải giải pháp cho tất cả text Unicode

`LC_ALL=C` hữu ích khi muốn decimal point, quy tắc sort bytewise và nhiều thành phần ASCII dự đoán được, nhưng nó cũng có thể thay đổi xử lý ký tự Unicode hoặc thông báo của ứng dụng.

Nếu script cần đọc dữ liệu tiếng Việt UTF-8 và đồng thời xuất numeric theo invariant, nên dùng **API/format option cụ thể cho dữ liệu máy** hoặc chọn locale UTF-8 đã được kiểm tra. Không buộc toàn bộ chương trình xử lý Unicode sang C locale rồi kỳ vọng mọi hành vi Unicode vẫn y nguyên.

## 7. Ngày, giờ và thời điểm: ba kiểu dữ liệu khác nhau

Trong tự động hóa, cần tách ít nhất ba nhu cầu:

| Nhu cầu | Giá trị minh họa | Cần biết thêm? |
| --- | --- | --- |
| **Ngày lịch** (*calendar date*) | `2026-12-04` | Lịch/ngữ nghĩa nghiệp vụ; chưa có giờ hay múi giờ |
| **Giờ trên đồng hồ** (*local time of day*) | `14:30:00` | Chưa đủ để biết thời điểm thực, vì thiếu ngày/zone |
| **Thời điểm tuyệt đối** (*instant*) | `2026-12-04T07:30:00Z` | Có mốc UTC, so sánh được với timestamp cùng quy tắc |
| **Ngày giờ địa phương + offset** | `2026-12-04T14:30:00+07:00` | Xác định instant đó, nhưng chưa mô tả toàn bộ quy tắc timezone |
| **Ngày giờ địa phương + zone** | `2026-12-04 14:30 Asia/Ho_Chi_Minh` | Cần quy tắc vùng giờ và cách xử lý nhập nhằng nếu có DST |

Ví dụ một hệ thống đặt lịch họp cho “09:00 sáng mỗi thứ Hai ở Berlin”. Đó là **giờ địa phương kèm time zone rule**, không phải một offset `+01:00` cố định cho cả năm. Ngược lại, log sự kiện xảy ra đã có thể được lưu bằng **instant UTC**.

### 7.1. Vì sao `04/12/2026` nguy hiểm khi đưa cho máy?

Chuỗi ấy có thể là:

- **4 December 2026** nếu theo kiểu ngày/tháng/năm.
- **12 April 2026** nếu theo kiểu tháng/ngày/năm.

Không có thông tin locale/schema, một parser không thể biết chắc ý định. Ngay cả khi nhiều người trong tổ chức quen một cách viết, môi trường build, hệ quản trị và service vẫn có thể chạy với culture khác.

**Giải pháp:** dùng `2026-12-04` cho *calendar date* theo schema Gregorian cụ thể; nếu có thời gian xảy ra, lưu timestamp có offset/UTC hoặc một mô hình ngày giờ + zone được định nghĩa rõ.

### 7.2. Giờ 12h/24h và tên tháng cũng phụ thuộc culture

```text
2:30 PM
14:30
04 Dec 2026
04 thg 12, 2026
```

Đó đều có thể là những chuỗi phục vụ người đọc trong các culture khác nhau. Parser máy không nên dựa vào các từ ngữ tên tháng hoặc AM/PM trừ khi đã quy định rõ culture, language data và grammar.

Đối với output tự động, ưu tiên **thành phần số cố định** thay vì tên tháng đã dịch.

### 7.3. Calendar date không tự là midnight UTC

Một ngày sinh `2026-12-04` hoặc hạn thanh toán “ngày 4/12” thường là **ngày lịch** theo quy tắc nghiệp vụ. Nếu ép nó thành `2026-12-04T00:00:00Z`, bạn đã tự gán **múi giờ UTC và thời điểm nửa đêm** không hề có trong dữ liệu ban đầu.

Khi cần deadline theo địa phương, phải biết timezone hoặc quy tắc tổ chức trước khi chuyển thành instant. Đừng tự dùng UTC lúc nửa đêm cho mọi date-only input.

## 8. Dạng ISO 8601 và RFC 3339: dùng chuẩn nào cho giao thức?

**ISO 8601** bao trùm nhiều cách biểu diễn ngày/giờ. **RFC 3339** định nghĩa một profile timestamp phù hợp trao đổi qua Internet, với cấu trúc rõ về ngày, giờ và timezone offset. Trong API/log, lựa chọn một **subset cụ thể** quan trọng hơn việc chỉ nói “dùng ISO”.

### 8.1. Một số dạng thường dùng

```text
2026-12-04
2026-12-04T14:30:00+07:00
2026-12-04T07:30:00Z
2026-12-04T07:30:00.123Z
```

Giải thích:

- `YYYY-MM-DD`: ngày lịch theo năm-tháng-ngày.
- `T`: ký tự phân cách phần ngày và giờ.
- `HH:mm:ss`: giờ 24h, phút, giây.
- `.123`: phần giây lẻ; số chữ số cần được schema chỉ định nếu muốn cố định.
- `Z`: chỉ thời gian UTC.
- `+07:00`: offset cộng bảy giờ so với UTC tại thời điểm ghi.

Chỉ định dạng trông giống ISO chưa đủ: `2026-02-30` không phải ngày hợp lệ; `2026-12-04T25:00:00Z` không phải giờ hợp lệ. Cần **parse và validate giá trị thật**, không chỉ nhìn dấu gạch nối và `T`.

### 8.2. Cùng một instant, hai cách ghi

```text
2026-12-04T14:30:00+07:00
2026-12-04T07:30:00Z
```

Hai timestamp này biểu diễn cùng một thời điểm. Nếu muốn so sánh/sắp xếp theo thời gian, hãy parse chúng thành kiểu **instant/DateTimeOffset** hoặc chuẩn hóa về UTC trước.

**Đừng sắp xếp từ điển các timestamp có offset khác nhau** rồi giả định thứ tự chữ là thứ tự instant. Chẳng hạn một chuỗi có `+14:00` có thể có ngày địa phương lớn hơn nhưng instant UTC lại sớm hơn chuỗi ở `-10:00`.

### 8.3. Timestamp không có offset là dữ liệu chưa đủ để xác định instant

```text
2026-12-04T14:30:00
```

Chuỗi này có ngày và giờ nhưng **không kèm offset/timezone**. Một parser có thể coi nó là local time của máy, UTC, hoặc giá trị “unspecified” tùy API/option.

Trừ khi schema đã quy định rõ, không nên đưa nó vào hệ thống phân tán để ghi nhận sự kiện đã xảy ra. Nếu cần hiện diện của “14:30 theo giờ một địa phương”, lưu **zone identifier** và xử lý DST theo hợp đồng.

### 8.4. Offset không phải tên time zone

`+07:00` là offset của một timestamp. `Asia/Ho_Chi_Minh` là định danh vùng timezone trong cơ sở dữ liệu IANA; nó được dùng để tìm quy tắc offset theo thời điểm trong hệ thống hỗ trợ.

Offset **không mô tả toàn bộ lịch sử hoặc quy tắc thay đổi trong tương lai** của vùng. Khi lên lịch “8 giờ sáng thứ Hai hằng tuần” cho vùng có daylight saving time, offset của một lần họp không đủ để suy ra offset mọi lần khác.

### 8.5. RFC 3339 không có nghĩa mọi chuỗi ISO 8601 đều được chấp nhận

ISO 8601 còn có các dạng cơ bản, tuần trong năm, ordinal date, biểu diễn rút gọn và các trường hợp mở rộng. Một API theo RFC 3339 **không nhất thiết hỗ trợ hết** chúng.

Hãy công bố grammar/số chữ số precision, bắt buộc offset hay UTC, có cho phép `Z` và `+00:00` hay không, có chấp nhận fractional seconds hay không, giới hạn năm và leap second theo hệ thống. Không chỉ ghi “field timestamp là ISO8601” rồi để mỗi client tự đoán.

### 8.6. Nhu cầu lưu log thường đơn giản hơn lịch hẹn

Với sự kiện đã xảy ra, lưu:

```json
{
  "event": "import_completed",
  "occurred_at": "2026-12-04T07:30:00Z"
}
```

Khi cần hiển thị cho người ở Việt Nam, hệ thống có thể chuyển instant đó sang múi giờ và culture của người đọc. Với lịch hẹn tương lai cần giữ giờ địa phương, schema có thể cần thêm **zone id**, kiểu ngày lịch và quy tắc giải quyết thời điểm không tồn tại/trùng lặp do DST.

## 9. UTC offset, DST và khoảng thời gian: lỗi không chỉ do định dạng

Ở những vùng áp dụng **daylight saving time**, đồng hồ địa phương có thể **nhảy qua** một khoảng hoặc **lặp lại** một khoảng khi đổi mùa.

### 9.1. Thời gian địa phương có thể không tồn tại

Giả sử một vùng chuyển đồng hồ từ `01:59:59` sang `03:00:00`. Giá trị địa phương `02:30` trong ngày chuyển đó **không tương ứng một instant hợp lệ** tại vùng ấy.

Nếu parser chỉ nhận string `2026-... 02:30` mà không biết timezone rule, nó có thể âm thầm điều chỉnh, từ chối hoặc chọn cách suy đoán. Đây là quyết định nghiệp vụ cần công bố.

### 9.2. Thời gian địa phương có thể lặp lại

Khi đồng hồ lùi từ `03:00` về `02:00`, một số giờ địa phương như `02:30` có thể xảy ra **hai lần** với offset khác nhau. Thêm offset vào timestamp giúp phân biệt hai instant đã biết.

Đừng nhầm một chuỗi `02:30` với một instant duy nhất nếu không có ngày và timezone rule.

### 9.3. Cộng 24 giờ và cộng một ngày lịch không giống nhau

Một quy trình muốn chạy “mỗi ngày 9 giờ sáng địa phương” cần tính toán theo **ngày lịch và zone**. Nếu luôn cộng đúng **24 giờ** vào instant UTC, giờ địa phương sau ngày đổi DST có thể trở thành 8 giờ hoặc 10 giờ.

Ngược lại, nếu nhiệm vụ yêu cầu timeout đúng 24 giờ, nó phải dùng **duration** chứ không chỉ cộng một ngày theo lịch địa phương.

### 9.4. Timestamp dạng epoch cần chỉ rõ đơn vị

```text
1764833400
1764833400000
```

Những số như trên có thể tượng trưng **giây** hoặc **mili-giây** kể từ Unix epoch, hoặc đơn vị khác theo schema. Không thể xác định đáng tin chỉ bằng độ dài chuỗi. Nếu muốn dùng epoch, ghi rõ:

- Epoch gốc nào (thường 1970-01-01T00:00:00Z).
- Đơn vị (seconds, milliseconds, microseconds, nanoseconds).
- Kiểu số và giới hạn overflow.
- Cách xử lý phân giây, leap seconds và timestamps ngoài khoảng hỗ trợ.

Một tên trường `timestamp` không đủ. Tên như `timestamp_ms` hoặc metadata units rõ giúp giảm lỗi gấp 1.000 lần.

### 9.5. Độ chính xác ghi nhận không đồng nghĩa độ chính xác đồng hồ

Một timestamp in đến **7 chữ số phần giây** không có nghĩa đồng hồ đo sự kiện chính xác tới 100 ns. Precision của chuỗi, độ phân giải của clock, độ đồng bộ NTP và độ trễ ghi log là những khái niệm khác nhau.

Đừng sử dụng số chữ số phần giây như bằng chứng tuyệt đối về thứ tự giữa hai máy phân tán. Với sự kiện cần ordering chặt, có thể cần sequence number, logical clock hoặc thông tin thứ tự từ nguồn đáng tin.

## 10. PowerShell: tạo và parse timestamp không phụ thuộc culture

PowerShell có các kiểu .NET như `DateTime`, `DateTimeOffset` và `TimeZoneInfo`. Khi cần lưu **thời điểm xảy ra một sự kiện**, `DateTimeOffset` thường giúp giữ rõ offset trong giá trị. Khi định dạng cho giao thức, hãy **chỉ định format và InvariantCulture**.

### 10.1. UTC timestamp dạng round-trip

```powershell
$culture = [Globalization.CultureInfo]::InvariantCulture
$now = [DateTimeOffset]::UtcNow
$wire = $now.ToString('o', $culture)

$wire
```

Một kết quả có thể trông như:

```text
2026-12-04T07:30:00.1234567+00:00
```

Đây là ví dụ **hình thức**, không phải timestamp bạn sẽ nhận ở thời điểm chạy. Định dạng chuẩn .NET `o`/`O` là *round-trip*, hữu ích khi muốn bảo toàn phần giây và offset của `DateTimeOffset`. `+00:00` cũng biểu thị UTC; không bắt buộc timestamp UTC nào cũng phải kết thúc bằng `Z`.

### 10.2. Timestamp UTC ngắn ở độ chính xác giây

Nếu hợp đồng chỉ cần số giây và muốn hậu tố `Z`:

```powershell
$culture = [Globalization.CultureInfo]::InvariantCulture
$utc = [DateTimeOffset]::UtcNow
$timestamp = $utc.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", $culture)
$timestamp
```

Khi tạo chuỗi dạng này, chúng ta **cố ý dùng UtcNow trước khi thêm `Z`**. Không viết `'Z'` cứng vào một giờ địa phương chưa được chuyển sang UTC, vì như vậy metadata thời gian sẽ sai.

Nếu cần mili-giây, định dạng có thể là:

```powershell
$utc.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", $culture)
```

Đây là lựa chọn precision cho file/log. Nó không chứng minh clock vật lý có độ chính xác mili-giây.

### 10.3. ParseExact với offset đã biết

```powershell
$text = '2026-12-04T14:30:00+07:00'
$culture = [Globalization.CultureInfo]::InvariantCulture
$style = [Globalization.DateTimeStyles]::None

$instant = [DateTimeOffset]::ParseExact(
    $text,
    "yyyy-MM-dd'T'HH:mm:sszzz",
    $culture,
    $style
)

$instant.ToUniversalTime().ToString('o', $culture)
```

Điểm quan trọng:

- `yyyy-MM-dd`: năm, tháng, ngày theo thứ tự cố định.
- `'T'`: ký tự T literal trong .NET custom format string.
- `HH:mm:ss`: thời gian 24h có giây.
- `zzz`: offset gồm dấu và giờ:phút, như `+07:00`.
- `DateTimeOffset` giữ thông tin offset; `ToUniversalTime()` đổi cùng instant sang UTC.

Nếu text là `04/12/2026`, `ParseExact` ở ví dụ này **không chấp nhận**; đó là điều tốt khi API đã công bố chỉ nhận một grammar rõ ràng.

### 10.4. Kiểm tra input lỗi không làm hỏng toàn bộ pipeline

```powershell
function Convert-ExactTimestamp {
    [CmdletBinding()]
    param([Parameter(Mandatory)][string]$Text)

    $culture = [Globalization.CultureInfo]::InvariantCulture
    $style = [Globalization.DateTimeStyles]::None
    $result = [DateTimeOffset]::MinValue

    $valid = [DateTimeOffset]::TryParseExact(
        $Text,
        "yyyy-MM-dd'T'HH:mm:sszzz",
        $culture,
        $style,
        [ref]$result
    )

    if (-not $valid) {
        throw 'Invalid timestamp: expected yyyy-MM-ddTHH:mm:ss+HH:mm.'
    }
    $result
}

$dt = Convert-ExactTimestamp '2026-12-04T14:30:00+07:00'
$dt.ToUniversalTime().ToString('o')
```

Function này cố ý chấp nhận **dạng có numeric offset**, không phải mọi biến thể RFC 3339; ví dụ `2026-12-04T07:30:00Z` cần thêm một format phù hợp hoặc parse theo hợp đồng mở rộng. Nếu muốn chấp nhận nhiều format, **liệt kê rõ từng format** và kiểm tra tính hợp lệ, không mặc định mọi string đều “gần đúng”.

### 10.5. Tại sao không chỉ dùng `[datetime]::Parse($text)`?

`DateTime.Parse` có các overload dùng culture/timezone hoặc các quy tắc mặc định, và kết quả `DateTime.Kind` có thể là `Local`, `Utc` hoặc `Unspecified` tùy input/cách parse. Nếu dữ liệu nguồn thiếu offset, việc tự coi nó là UTC hoặc local time có thể dẫn tới sai nhiều giờ.

**Không có một hàm Parse mặc định phù hợp cho mọi giao thức.** Với dữ liệu máy, hãy chọn **kiểu dữ liệu đúng**, format exact/allowlist rõ, culture rõ và chính sách xử lý thiếu offset.

### 10.6. `Get-Date -Format` tiện cho trình bày, chưa đủ để mô tả hợp đồng

```powershell
Get-Date -Format 'yyyy-MM-dd'
Get-Date -Format 'o'
```

Hai lệnh thường cho kết quả dễ đọc và dễ đưa vào log. Nhưng:

- Dòng đầu chỉ có **ngày theo đồng hồ của môi trường**, không tự là instant UTC.
- Dòng thứ hai có dạng round-trip của giá trị DateTime trả về, nhưng offset/Kind phụ thuộc kiểu và ngữ cảnh.
- Muốn **chắc chắn UTC**, dùng `[DateTimeOffset]::UtcNow` hoặc biến đổi rõ về UTC, rồi format.
- Nếu nhiệm vụ chỉ cần ngày lịch theo một vùng xác định, cần **chuyển instant sang vùng đó trước** khi format `yyyy-MM-dd`.

### 10.7. Tên file ổn định trên Windows

Tên file không nên chứa dấu `:` vì đây là ký tự không hợp lệ trong nhiều ngữ cảnh tên file Windows. Timestamp ISO có phần `HH:mm:ss` thích hợp làm **giá trị metadata**, nhưng không nhất thiết phù hợp làm **tên file**.

```powershell
$nameStamp = [DateTimeOffset]::UtcNow.ToString(
    "yyyyMMdd'T'HHmmss'Z'",
    [Globalization.CultureInfo]::InvariantCulture
)

$fileName = "report-$nameStamp.json"
$fileName
```

Ví dụ tên `report-20261204T073000Z.json` cho thứ tự từ điển tương ứng thời gian **nếu đều UTC, cùng precision và width**. Trong script thực tế, có thể cần thêm sequence/ID để tránh trùng tên khi hai lần chạy xảy ra trong cùng một giây.

## 11. Bash/POSIX: định dạng ngày giờ cố định trong script

Một số công cụ Unix phổ biến cho phép format thời gian theo directive. Dưới đây là những ví dụ **không phụ thuộc locale để đặt tên tháng**, nhưng vẫn phải hiểu **time zone** và khả năng hỗ trợ của công cụ `date`.

### 11.1. Timestamp UTC dùng `date -u`

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Giải thích:

| Directive | Ý nghĩa thông dụng |
| --- | --- |
| `%Y` | Năm bốn chữ số trong phạm vi thường gặp |
| `%m` | Tháng dạng 01–12 |
| `%d` | Ngày trong tháng dạng 01–31 |
| `%H` | Giờ 24h |
| `%M` | Phút |
| `%S` | Giây |
| `-u` | Yêu cầu lệnh date dùng UTC |

Các ký tự `-`, `T`, `:`, `Z` trong format trên là text định sẵn. Vì `date -u` tạo output theo UTC, hậu tố `Z` không nói sai múi giờ.

**Lưu ý:** với nhiều hệ thống, `date` hỗ trợ những directive chung, nhưng các tùy chọn nâng cao như `-d`, `-Iseconds` hay độ chính xác nano khác giữa GNU coreutils, BSD/macOS và BusyBox. Đừng lấy một tùy chọn chỉ có trên Linux GNU làm chuẩn POSIX cho tất cả máy.

### 11.2. Tạo tên file không có dấu hai chấm

```sh
LC_ALL=C date -u '+report-%Y%m%dT%H%M%SZ.json'
```

Kết quả dự kiến có dạng `report-20261204T073000Z.json`. Độ chính xác theo giây vẫn có thể trùng khi nhiều job chạy đồng thời. Dùng suffix ID/sequence nếu đầu ra có thể ghi cùng thư mục và không được overwrite.

### 11.3. Chọn time zone và chọn locale là hai biến riêng

```sh
TZ=UTC0 LC_ALL=C date '+%Y-%m-%d %H:%M:%S %z'
```

Trên các môi trường POSIX hỗ trợ `TZ=UTC0`, lệnh chọn quy tắc UTC và đặt locale C trong **một lời gọi**. Dấu offset với directive `%z` thường có dạng `+0000`, **không có dấu hai chấm**. Vì vậy output này phù hợp để quan sát, nhưng **không được mặc định đã là RFC 3339** nếu format yêu cầu offset `+00:00`.

Không thêm một dấu `:` vào `%z` bằng phép cắt chuỗi nếu chưa hiểu có thể xuất hiện offset không theo độ dài dự kiến trong môi trường đích. Với giao thức cần nghiêm ngặt, dùng hàm date/time từ runtime có khả năng format RFC 3339 trực tiếp.

### 11.4. Tên ngày/tháng phải bị loại khỏi dữ liệu máy

```sh
date '+%a %b %d %Y'
```

Các directive `%a`/`%b` có thể tạo **tên thứ/tháng phụ thuộc `LC_TIME`**. Dạng này phù hợp để hiển thị, không nên là một grammar duy nhất của API tự động nếu hai phía không quản lý locale phiên bản.

### 11.5. Không dùng parser ngày giờ phụ thuộc GNU mà giả định có trên macOS

Trên GNU coreutils, có thể gặp:

```sh
# GNU date only, KHONG la cu phap chung cua moi Unix:
date -d '2026-12-04T07:30:00Z' '+%s'
```

Trên BSD/macOS, `date -d` có thể không được hỗ trợ với nghĩa này. Với hệ thống đa nền tảng, lựa chọn thư viện DateTime có parser exact hoặc viết nhánh **phụ thuộc nền tảng đã được kiểm thử**. Không sửa lệnh thành một chuỗi `sed`/`awk` cắt theo vị trí tháng-ngày rồi gọi đó là parse thời điểm tin cậy.

### 11.6. Bash arithmetic không tự là decimal parser

```bash
value=1234
total=$((value + 6))
printf '%s\n' "$total"
```

Shell arithmetic trong Bash chủ yếu làm việc với **số nguyên**, có quy tắc literal/base và overflow theo runtime. Không đưa chuỗi `1234,50` vào `$((...))` rồi mong shell hiểu decimal comma. Đối với số thập phân, chọn công cụ hoặc runtime có kiểu numeric và parser theo **schema invariant** rõ ràng.

## 12. CMD/batch trên Windows: `%DATE%` và `%TIME%` không phải API timestamp ổn định

Trong `cmd.exe`, các biến động thường gặp:

```bat
echo %DATE%
echo %TIME%
```

chỉ phù hợp để **quan sát nhanh** trong một phiên. Hình thức output có thể phụ thuộc cấu hình vùng, phiên bản Windows và định dạng ngày/giờ của người dùng, ví dụ có/không có tên thứ, thứ tự ngày-tháng-năm và cách thể hiện giờ.

### 12.1. Vì sao cắt chuỗi `%DATE:~...%` dễ vỡ?

Một thủ thuật batch thường lấy vị trí ký tự:

```text
%DATE:~0,4%
%DATE:~5,2%
```

Đây là **cắt substring ở vị trí cố định**, không phải parse ngày đúng schema. Nếu máy khác in `Fri 12/04/2026` thay cho `2026-12-04`, các vị trí ấy trả **dữ liệu khác hoàn toàn**.

Không dùng công thức cắt `%DATE%` để tạo tên file/log có yêu cầu ổn định giữa máy hoặc người dùng. Dạng output có thể còn chứa ký tự `/` hoặc `:` không dùng được trong tên file Windows.

### 12.2. Từ CMD gọi PowerShell để tạo timestamp cố định

Ở máy Windows có Windows PowerShell:

```bat
powershell.exe -NoProfile -Command "[DateTimeOffset]::UtcNow.ToString('o', [Globalization.CultureInfo]::InvariantCulture)"
```

Lệnh này tạo một chuỗi UTC dạng round-trip (có thể dùng offset `+00:00`). Nó không cần biết định dạng `%DATE%` của tài khoản hiện tại.

**Chú ý ranh giới shell:** `cmd.exe` phân tích quote bên ngoài trước; PowerShell phân tích nội dung `-Command` bên trong. Đừng mở rộng ví dụ thành một chuỗi lệnh mới có dữ liệu chưa tin cậy mà không phân tích đúng cả hai lớp quoting.

### 12.3. Nếu cần tên file qua CMD

Trong một file batch, có thể lấy output của lệnh PowerShell (đã chọn format không có dấu hai chấm):

```bat
@echo off
setlocal

for /f "delims=" %%T in ('powershell.exe -NoProfile -Command "[DateTimeOffset]::UtcNow.ToString('yyyyMMddTHHmmssZ', [Globalization.CultureInfo]::InvariantCulture)"') do (
    set "STAMP=%%T"
)

if not defined STAMP (
    echo Could not generate timestamp 1>&2
    exit /b 2
)

echo File label: report-%STAMP%.json
endlocal
```

Đây là ví dụ **chỉ in tên file**, không tạo/xóa tệp. Format chỉ dùng các ký tự phù hợp tên file Windows, và `FOR /F` giúp đọc một dòng output. Tuy nhiên:

- `FOR /F` có cơ chế xử lý/loại dòng và cách gọi command processor con; nó không phải API binary-safe.
- Nếu PowerShell phát warning/error hoặc profile can thiệp output, script cần xử lý thêm. `-NoProfile` giúp giảm phụ thuộc profile nhưng không phải sandbox bảo mật.
- Ví dụ chỉ kiểm tra `STAMP` có được gán, chưa kiểm tra schema đầy đủ hoặc mã thoát của PowerShell. Khi đưa vào sản xuất, kiểm tra code và input output nghiêm ngặt.
- **Không** dùng `wmic os get LocalDateTime` như giải pháp lâu dài mặc định; WMIC đã bị ngừng phát triển/loại dần khỏi một số bản Windows.

### 12.4. Code page của CMD khác quy tắc culture

`chcp` là công cụ liên quan **console code page** trong Windows. Đổi code page có thể ảnh hưởng việc byte được giải mã/hiển thị trong một số chương trình console, nhưng **không biến `%DATE%` thành timestamp ISO**, không bắt mọi ứng dụng dùng dấu chấm thập phân và không sửa mọi lỗi Unicode.

Đừng nhầm `chcp 65001` với “chọn locale invariant”. Nó chủ yếu là vấn đề **encoding console** và vẫn có khác biệt giữa ứng dụng, API, phiên bản và loại stdout.

## 13. CSV: delimiter, số theo locale và ngày giờ là ba hợp đồng riêng

CSV phổ biến vì dễ nhìn, nhưng nếu không định nghĩa dialect/schema, nó là nguồn nhập nhằng lớn trong tự động hóa.

### 13.1. Một CSV nhất quán cho máy

```csv
id,amount,occurred_at
A,1234.50,2026-12-04T07:30:00Z
B,-24.75,2026-12-04T08:15:00Z
```

Hợp đồng nên nói rõ:

- Encoding: **UTF-8**.
- Delimiter: dấu phẩy `,`.
- Quote character: dấu nháy kép `"` theo CSV dialect đã chọn.
- Decimal: dấu chấm `.`, **không có grouping separator**.
- Timestamp: UTC RFC 3339 subset với `Z`, precision và offset policy rõ.
- Header: tên cột cố định, case và thứ tự cột có ý nghĩa hay không.
- Missing value: dùng trường rỗng, `null` hay sentinel nào theo hợp đồng.

Không gộp mọi quy tắc này vào câu “file CSV” rồi để mỗi máy áp thiết lập Excel của riêng mình.

### 13.2. CSV dùng dấu chấm phẩy là một dialect khác

Trong một số môi trường dùng dấu phẩy thập phân, file có thể như:

```csv
id;amount;date
A;1234,50;04/12/2026
```

Một chương trình parse file này phải biết **delimiter `;`**, numeric locale phù hợp và ý nghĩa ngày kiểu `dd/MM/yyyy`. Nếu đưa thẳng vào parser CSV mặc định dấu phẩy, kết quả có thể chia cột sai.

CSV delimiter **không tự quyết định decimal separator**. Có thể dùng delimiter `;` nhưng số vẫn dùng `1234.50`; ngược lại, giá trị số text có dấu phẩy có thể được quote theo CSV nếu schema quy định.

### 13.3. Quote trường CSV có dấu delimiter

```csv
id,description,amount
A,"Contains, a comma",1234.50
B,"He said ""hello""",24.75
```

Trong dialect CSV phổ biến dựa theo RFC 4180, dấu phẩy trong trường có thể được bao bằng nháy kép; dấu quote bên trong trường thường được nhân đôi. Không viết một parser CSV bằng cách **split tất cả dòng theo dấu phẩy**, vì như thế phá trường hợp quote hợp lệ.

Tương tự, không dùng một lệnh `cut -d,` trên một CSV tùy ý rồi kỳ vọng nó hiểu quoted fields. Hãy dùng thư viện/parser CSV phù hợp dialect.

### 13.4. Newline trong một trường và line endings

Một trường CSV được quote có thể chứa ký tự xuống dòng theo dialect hỗ trợ. Khi đó **một record logic không nhất thiết là một dòng text vật lý**. Các tệp Windows có thể dùng CRLF, trong khi Unix thường có LF; parser cần xử lý theo hợp đồng, không dùng `read line` rồi coi mỗi line là một record CSV hoàn chỉnh trong mọi trường hợp.

### 13.5. PowerShell xuất CSV cần kiểm soát culture

```powershell
$rows = @(
    [pscustomobject]@{
        Id = 'A'
        Amount = [decimal]1234.5
        OccurredAt = '2026-12-04T07:30:00Z'
    }
)

$rows | Export-Csv -LiteralPath './report.csv' -NoTypeInformation -Encoding utf8
```

Đây là cách tạo file **trong thư mục bài tập**; nó có thể ghi đè file có sẵn nên cần chọn đường dẫn an toàn. Lưu ý:

- Cmdlet CSV chuyển giá trị object sang **text**; việc format `Decimal`, `DateTime` và delimiter có thể chịu tác động của phiên bản/culture.
- Tham số `-UseCulture` của CSV trong những nơi có hỗ trợ **chọn dấu phân cách danh sách của culture**, không tự đảm bảo mọi giá trị decimal/date được invariant.
- Để có CSV thực sự máy đọc độc lập, hãy **chuẩn hóa giá trị từng cột thành chuỗi theo schema bất biến trước khi xuất**, chọn delimiter/quote policy rõ và kiểm thử trên PowerShell 5.1/7 khi cần.

Ví dụ tạo các trường text đã kiểm soát:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$row = [pscustomobject]@{
    Id = 'A'
    Amount = [string]::Format($inv, '{0:F2}', [decimal]1234.5)
    OccurredAt = [DateTimeOffset]::UtcNow.ToString('o', $inv)
}

$row | Export-Csv -LiteralPath './report-invariant.csv' -NoTypeInformation -Encoding utf8
```

Đầu ra chứa **text theo schema đã chọn**, không còn phụ thuộc parser ngày giờ mặc định của người nhận. Lưu ý tên `invariant` ở file chỉ là ví dụ; schema còn cần nói rõ scale, offset, BOM, delimiter và cách quote.

### 13.6. CSV injection là vấn đề khác locale

Nếu xuất dữ liệu người dùng vào CSV rồi mở bằng spreadsheet, một ô bắt đầu bằng ký tự như `=`, `+`, `-` hoặc `@` có thể bị một số ứng dụng diễn giải như công thức, tùy phiên bản/cấu hình. Quote CSV thông thường **không phải bảo vệ hoàn chỉnh chống formula injection**.

Với file dùng cho spreadsheet, cần chính sách xuất dữ liệu không tin cậy phù hợp ứng dụng nhận. Không xử lý bằng cách thay mọi dấu trừ numeric bằng ký tự khác: sẽ làm sai số âm hợp lệ. Tách bạch **schema numeric** với **text người dùng**.

## 14. JSON: number là invariant, date/time thường là string

JSON có grammar numeric riêng: dấu thập phân là `.`, không dùng dấu phẩy nhóm nghìn và không có các literal `NaN`/`Infinity`. JSON cũng **không định nghĩa kiểu DateTime riêng**: nhiều API biểu diễn thời gian bằng string theo hợp đồng.

```json
{
  "id": "A",
  "amount": 1234.50,
  "occurred_at": "2026-12-04T07:30:00Z",
  "currency": "VND"
}
```

### 14.1. Không quote numeric chỉ vì dữ liệu đã được locale-format

Hai cách sau có ý nghĩa khác nhau:

```json
{"amount": 1234.50}
{"amount": "1.234,50"}
```

Dòng đầu có JSON number. Dòng sau có **JSON string** được format cho người dùng của một locale cụ thể. Nếu API yêu cầu numeric mà nhận string, nó nên báo lỗi schema hoặc dùng quy tắc chuyển đổi đã công bố, không âm thầm parse theo culture của server.

### 14.2. Dùng serializer, không ghép JSON bằng lệnh `echo`

Trong PowerShell:

```powershell
$payload = [pscustomobject]@{
    Id = 'A'
    Amount = [decimal]1234.5
    OccurredAt = [DateTimeOffset]::UtcNow.ToString(
        'o', [Globalization.CultureInfo]::InvariantCulture
    )
}

$payload | ConvertTo-Json -Compress -Depth 4
```

Serializer JSON xử lý dấu quote, escape và cấu trúc object tốt hơn việc nối chuỗi `'{"amount": ' + ...`. Tuy nhiên, **kiểm thử định dạng số đặc biệt, số nguyên rất lớn, decimal precision và DateTimeOffset** trên runtime đích vẫn cần thiết; serializer nào cũng có hợp đồng phiên bản và kiểu dữ liệu riêng.

Không dùng `Format-Table` rồi mới `ConvertTo-Json`: bảng hiển thị không phải dữ liệu object nghiệp vụ ban đầu.

### 14.3. JSON number không có một độ chính xác vô hạn

Grammar JSON cho phép nhiều dạng chữ số, nhưng **ứng dụng nhận** có thể parse thành double và mất precision với số nguyên lớn hoặc số thập phân dài. Nếu cần giữ chính xác tiền/mã định danh dài, có thể dùng:

- Số nguyên đơn vị nhỏ nhất trong phạm vi kiểu được các bên hỗ trợ.
- Decimal với hợp đồng serializer/parser tương thích.
- Chuỗi numeric chuẩn có grammar rõ, rồi parse sang kiểu chính xác ở bên nhận.

Không mặc định “JSON number” bảo toàn mọi decimal đến bất kỳ số chữ số nào.

### 14.4. JSON Lines và log máy đọc

Đối với một chương trình phát nhiều sự kiện qua stdout, có thể chọn **JSON Lines**: mỗi dòng một JSON object hoàn chỉnh, mã hóa UTF-8, schema nhất quán:

```jsonl
{"event":"started","at":"2026-12-04T07:30:00Z"}
{"event":"completed","at":"2026-12-04T07:30:03Z","rows":12}
```

Khi stdout được một parser JSON Lines đọc, một dòng banner như `Starting...` hoặc một ngày đã locale-format ngoài JSON có thể làm toàn bộ pipeline lỗi. Hãy chuyển diagnostic sang **stderr/log stream riêng** và dành stdout cho dữ liệu giao thức.

## 15. Encoding và định dạng là hai điều kiện cùng phải đúng

Giả sử file CSV dùng số invariant và timestamp RFC 3339, nhưng dòng header chứa tiếng Việt:

```csv
mã_hồ_sơ,số_lượng,thời_điểm
A,12,2026-12-04T07:30:00Z
```

Nếu bên ghi dùng UTF-8 còn bên đọc lại mặc định một code page khác, **tên cột có thể hỏng** dù phần số và timestamp là ASCII hợp lệ. Ngược lại, nếu encoding đúng UTF-8 nhưng schema ngày sử dụng `04/12/2026` không định nghĩa thứ tự ngày/tháng, parser vẫn không thể phân tích chắc chắn.

### 15.1. Ba tầng cần kiểm tra riêng

1. **Bytes → characters:** file/log được mã hóa bằng UTF-8, UTF-16LE hay code page nào?
2. **Characters → fields:** delimiter và quy tắc quote/escape của CSV/JSON là gì?
3. **Fields → typed values:** numeric grammar, timestamp grammar, timezone và kiểu dữ liệu được quy định ra sao?

Một file có thể vượt qua hai tầng đầu nhưng hỏng ở tầng ba. Đừng kết luận “lỗi encoding” chỉ vì thấy ngày bị đảo hoặc số nhân 1.000 lần.

### 15.2. UTF-8 có BOM và không BOM

UTF-8 có thể được ghi **không BOM** hoặc bắt đầu bằng ba byte BOM `EF BB BF`. Cả hai đều có thể được các ứng dụng hỗ trợ, nhưng một số công cụ đơn giản sẽ coi BOM là ký tự U+FEFF đứng đầu tên cột đầu tiên.

Do đó schema file nên quy định rõ **UTF-8 BOM policy**. Không chỉ nói “file UTF-8” rồi giả định mọi parser xử lý BOM giống nhau.

### 15.3. Windows PowerShell 5.1 và PowerShell 7 có mặc định khác nhau

Trong các trường hợp xuất text thường gặp:

| Công cụ/phiên bản | Đặc điểm cần xác minh |
| --- | --- |
| Windows PowerShell 5.1 `>`/`Out-File` | Thường xuất UTF-16LE theo mặc định cho PowerShell object output |
| Windows PowerShell 5.1 `-Encoding utf8` | Thường tạo UTF-8 **có BOM** |
| PowerShell 7+ nhiều cmdlet text | Thường mặc định UTF-8 **không BOM** |
| PowerShell 7.4+ redirect stdout native trực tiếp | Có hỗ trợ bảo toàn luồng byte của stdout native theo trường hợp tương ứng |
| `cmd.exe`/ứng dụng console | Có thể phụ thuộc console code page, cách ứng dụng xử lý stream và phiên bản |

Không coi một lệnh export giống nhau chạy trên PS5.1 và PS7 là bảo đảm byte đầu ra giống nhau. Khi cần một định dạng ổn định, chỉ định encoding và **kiểm thử byte đầu/cuối tệp** trên runtime thực tế.

### 15.4. Ghi UTF-8 không BOM rõ ràng bằng .NET từ PowerShell

Ví dụ dưới đây **tạo/ghi đè file trong thư mục làm việc**; chỉ chạy ở thư mục thử nghiệm:

```powershell
$text = "id,amount,occurred_at`nA,1234.50,2026-12-04T07:30:00Z`n"
$utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText('./machine-data.csv', $text, $utf8NoBom)
```

Ở ví dụ PowerShell, chuỗi ``n` tạo newline. `UTF8Encoding($false)` yêu cầu encoder **không phát BOM**. Dữ liệu đã được chuẩn hóa về số/datetime cố định trước khi ghi; encoding không tự sửa bất kỳ trường nào trong CSV.

**Lưu ý:** `WriteAllText` **ghi đè toàn bộ tệp**; khi cần thêm dữ liệu hoặc ghi một cách an toàn trước crash, thiết kế quy trình file riêng (tệp tạm, atomic rename nếu có hỗ trợ, flush, rollback) theo yêu cầu của hệ thống.

### 15.5. Terminal đúng chữ không đồng nghĩa tệp đúng byte

Một terminal có thể hiển thị tiếng Việt đúng nhờ bộ giải mã của host, nhưng file redirected `>` vẫn có encoding khác. Một chương trình có thể in ra console bằng một API khác cách nó ghi ra pipe; Windows Console/Terminal, ConPTY và native tools có nhiều đường I/O.

Để xác minh giao thức dữ liệu, kiểm tra **tệp hoặc luồng byte thực sự được gửi cho chương trình nhận**, không chỉ nhìn màu sắc/chữ trên màn hình.

### 15.6. Unicode normalization và chữ số Unicode

Hai chuỗi Unicode có thể nhìn giống nhau nhưng có cách mã hóa code point khác nhau (ví dụ chữ có dấu dạng precomposed so với base character + combining mark). Một số hệ còn có **chữ số Unicode** ngoài ASCII `0-9`.

Nếu giao thức numeric yêu cầu `0-9` ASCII, hãy **validate đúng tập ký tự**, không mặc định mọi ký tự trông giống số đều hợp lệ. Nếu cần chấp nhận nhiều dạng Unicode, công bố quy tắc normalization và parser cụ thể; đừng tự thay thế toàn bộ ký tự nhìn giống nhau vì có thể đổi ý nghĩa dữ liệu.

## 16. Pipeline và stdout: không để dữ liệu machine-readable phụ thuộc terminal

Trong shell, **stdout** thường được pipe sang chương trình khác, redirect vào file hoặc được CI bắt lại. Nếu stdout được xác định là một giao thức dữ liệu, đừng trộn:

- Lời chào hoặc banner của profile.
- Tên tháng/ngày đã dịch theo locale của máy.
- Số có grouping separator của culture người vận hành.
- Thông báo cập nhật tiến độ.
- Warning/Debug không cùng schema.

### 16.1. Mẫu PowerShell trả object rồi serialize

```powershell
function Get-MachineRecord {
    [CmdletBinding()]
    param()

    Write-Verbose 'Collecting a demo record'

    [pscustomobject]@{
        Id = 'A'
        Amount = [decimal]1234.5
        OccurredAt = [DateTimeOffset]::UtcNow.ToString(
            'o', [Globalization.CultureInfo]::InvariantCulture
        )
    }
}

Get-MachineRecord | ConvertTo-Json -Compress -Depth 4
```

Ở đây `Write-Verbose` dùng luồng chẩn đoán, không xen chuỗi “Collecting...” vào Success pipeline. `ConvertTo-Json` nhận object có cấu trúc; thời điểm đã chuyển thành string offset rõ theo hợp đồng của ví dụ.

**Không** dùng `Write-Output 'Started'` trước object nếu caller kỳ vọng **chỉ một JSON object** từ stdout.

### 16.2. Trong Bash, dành stdout cho dữ liệu và stderr cho lỗi

```sh
#!/bin/sh
set -eu

printf 'Starting export\n' >&2
printf 'id,amount,occurred_at\n'
printf 'A,1234.50,2026-12-04T07:30:00Z\n'
```

Đoạn script ví dụ có output CSV cố định trên stdout; thông báo tiến độ đi stderr. Khi pipe stdout vào parser, dòng `Starting export` không trở thành một record CSV.

Điều này **không đủ** để gọi một script hoàn chỉnh: producer thật cần kiểm tra input, thời gian, quyền, exit status và encoding. `set -e` cũng có ngoại lệ theo ngữ cảnh shell, không thay thế xử lý lỗi có chủ đích.

### 16.3. Locale của producer và consumer phải phù hợp với hợp đồng

Ví dụ producer xuất `1234.50` như schema invariant, nhưng consumer gọi parser theo locale có decimal comma mà không được hướng dẫn đúng. Một chương trình có thể từ chối hoặc hiểu sai giá trị.

Giải pháp không phải “đặt mọi máy về cùng regional settings” mà là:

1. Producer thực hiện **format theo schema**, không theo locale UI.
2. Consumer thực hiện **parse theo schema**, không theo culture máy.
3. Dữ liệu sau parse giữ kiểu số/ngày phù hợp.
4. Lớp UI format theo locale người xem khi cần.

Nếu cần nhập dữ liệu **địa phương hóa** do con người tạo, đặt tên culture nguồn rõ và chuyển đổi ở **biên hệ thống**, sau đó lưu dạng canonical.

### 16.4. Log có thể cần cả timestamp, offset và timezone identifier

Với một hệ thống phân tán, nhiều log dùng timestamp UTC để so sánh sự kiện. Nhưng ứng dụng cần biết **lịch trình địa phương** có thể phải lưu thêm timezone ID và phiên bản quy tắc timezone khi việc tái dựng lịch sử hoặc dự đoán tương lai quan trọng.

Không lấy một chuỗi `UTC+7` tự viết làm time zone ID đáng tin cho mọi lịch hẹn. Với scheduler, dùng API zone dữ liệu phù hợp, không chỉ cộng trừ số giờ bằng tay.

### 16.5. Mã thoát quan trọng như định dạng

Một producer có thể in một vài dòng CSV/JSON hợp lệ rồi thất bại ở giữa. Nếu consumer chỉ nhìn thấy các dòng đã có và không kiểm tra exit status, nó có thể lưu **dữ liệu thiếu** mà tưởng thành công.

Với pipeline Bash, có thể cần `pipefail` nếu shell hỗ trợ để phát hiện lỗi ở công đoạn trước; POSIX `sh` không bảo đảm có `pipefail`. Trong PowerShell, cần phân biệt lỗi cmdlet, lỗi terminating/non-terminating và `$LASTEXITCODE` của native executable. Schema đúng **không thay kiểm tra trạng thái thực thi**.

## 17. Thiết kế điểm biên: parse một lần, validate chặt, xử lý bằng kiểu dữ liệu

Để tránh locale vô tình quyết định kết quả, hãy tổ chức một luồng xử lý:

1. **Khai báo hợp đồng đầu vào**: encoding, trường, grammar số/ngày, timezone và giới hạn giá trị.
2. **Validate** xem chuỗi có đúng grammar và khoảng giá trị.
3. **Parse chính xác** thành kiểu numeric/date/time phù hợp.
4. **Xử lý bằng kiểu dữ liệu**, không bằng chuỗi đã locale-format.
5. **Serialize bằng hợp đồng đầu ra bất biến**; chỉ dùng culture của người đọc ở bước UI cuối cùng.
6. **Báo lỗi có cấu trúc**, không tự đoán hoặc âm thầm thay giá trị không hợp lệ.

### 17.1. Parser số có grammar ASCII, tối đa hai chữ số thập phân

Ví dụ PowerShell nhận lượng tiền dương/âm có dấu chấm thập phân, không nhóm nghìn:

```powershell
function Convert-Amount2 {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$Text
    )

    if ($Text -cnotmatch '^[+-]?[0-9]+(?:\.[0-9]{1,2})?$') {
        throw 'Invalid amount grammar: expected digits and optional .dd.'
    }

    $inv = [Globalization.CultureInfo]::InvariantCulture
    $styles = [Globalization.NumberStyles]::AllowLeadingSign -bor
              [Globalization.NumberStyles]::AllowDecimalPoint

    $result = [decimal]0
    if (-not [decimal]::TryParse($Text, $styles, $inv, [ref]$result)) {
        throw 'Amount out of Decimal range or otherwise invalid.'
    }

    $result
}

Convert-Amount2 -Text '1234.50'
```

Hàm tách **kiểm tra định dạng chữ** khỏi **kiểm tra numeric range**. Nó từ chối `1,234.50`, `1234,50`, ký tự số Unicode ngoài ASCII và quá hai chữ số sau decimal point.

Nhưng chính sách **cho phép giá trị âm hay không, max amount, số lượng leading zeros hoặc giá trị 0** vẫn là quyết định nghiệp vụ cần ghi rõ. Ví dụ chỉ cung cấp một grammar chặt, chưa là validator tài chính đầy đủ.

### 17.2. Parse ngày lịch nhưng không tự thêm timezone

```powershell
$culture = [Globalization.CultureInfo]::InvariantCulture
$style = [Globalization.DateTimeStyles]::None

$day = [datetime]::ParseExact(
    '04/12/2026',
    'dd/MM/yyyy',
    $culture,
    $style
)

$day.ToString('yyyy-MM-dd', $culture)
$day.Kind
```

Đoạn này thể hiện chủ đích: input người dùng **được quy định trước là day/month/year**, parser không đoán theo culture của máy; sau đó chỉ lấy **calendar date**. Giá trị `DateTime.Kind` ở bối cảnh không có timezone thường là `Unspecified`. Không được tự coi nó là instant UTC từ duy nhất chuỗi ngày lịch.

Nếu user thực sự chọn ngày ở một khu vực và muốn timestamp deadline, bạn phải biết **timezone và giờ kết thúc/nguyên tắc deadline** rồi mới chuyển date sang instant.

### 17.3. Không tự sửa input không hợp lệ bằng các phép thay thế toàn cục

Mẫu gây rủi ro:

```powershell
# KHONG DUNG de parse so tu input khong ro schema:
# $number = [decimal]($text.Replace(',', '.'))
```

Nó có thể biến `1,234` thành `1.234` dù nguồn muốn nói một nghìn hai trăm ba mươi tư, hoặc làm hỏng `1,234.50` thành string có hai dấu chấm. Tương tự, cắt `04/12/2026` thành tháng/ngày dựa trên vị trí mà không xác định schema có thể đảo ngày và tháng.

Nếu nguồn thực sự là locale `de-DE`, hãy parse đúng culture đó, kiểm tra grammar/hàng nghìn theo hợp đồng nguồn, rồi mới chuyển thành numeric. **Đừng phỏng đoán culture từ một vài dấu phân cách đơn lẻ**.

### 17.4. Phân biệt `invalid` với `missing`

Một ô CSV rỗng có thể biểu diễn dữ liệu thiếu; một ô `N/A` có thể là sentinel, và `1234,50` có thể là số hợp lệ theo culture của file hoặc **lỗi định dạng** của file invariant. Không nên gộp cả ba thành numeric 0.

Hợp đồng nên nói rõ:

- Trường có bắt buộc không?
- Empty string được phép không?
- `null` có ý nghĩa gì?
- Dữ liệu sai format làm bỏ record, fail cả file hay đưa vào vùng cách ly?
- Làm thế nào log lỗi mà không lộ thông tin nhạy cảm?

Một bộ import tốt thường ghi **record id, trường lỗi, loại lỗi và số dòng logic** (nếu xác định được), không chỉ “parse failed”.

### 17.5. Kiểm tra idempotency và round-trip

Với số đã parse và serialize, một kiểm tra hữu ích là:

```text
parse(serialize(value)) == value
```

Tuy nhiên, phép so sánh phải hiểu **precision, scale và timezone**. Chuyển một giá trị decimal nhiều chữ số sang `F2` có thể làm tròn, nên không round-trip bằng giá trị ban đầu. Chuyển timestamp `+07:00` sang `Z` thay representation nhưng giữ instant, vì thế so sánh nên dựa vào **instant**, không chỉ chuỗi gốc.

### 17.6. Chuỗi chuẩn giúp cache và chữ ký số nhưng không đủ một mình

Khi cần hash, ký dữ liệu hoặc so sánh file byte-for-byte, mọi thành phần phải thống nhất:

- Thứ tự trường và tên trường.
- Dạng canonical của số (scale, dấu âm, leading zeros, exponent).
- Dạng timestamp (UTC/offset, precision, hậu tố).
- Encoding và BOM.
- Unicode normalization, newline, whitespace.

Chỉ chọn `InvariantCulture` chưa biến một object JSON tùy ý thành một **canonical serialization** được tiêu chuẩn hóa. Nếu chữ ký số là yêu cầu, chọn cơ chế canonicalization và thuật toán đã được quy định rõ.

## 18. Bảng xử lý sự cố trong môi trường thực tế

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `1,234` được hiểu là 1.234 thay vì 1234 | Decimal separator và grouping separator bị nhầm | Xác định culture nguồn, parse exact theo schema |
| Report đúng trên máy A nhưng lệch trên máy B | Process dùng culture mặc định khác | Format/parse invariant cho dữ liệu máy |
| Một số tiền bị làm tròn ngoài dự kiến | Dùng binary floating-point hoặc format thiếu precision | Dùng Decimal/minor units; quy tắc rounding rõ |
| CSV từ Excel chia sai số cột | Delimiter khác (comma/semicolon), có quoted fields | Xác định CSV dialect, dùng CSV parser thực |
| Số âm bị xem thành text | Dấu âm hoặc ký hiệu âm khác grammar | Quy định ASCII minus hoặc parser culture phù hợp |
| Tên cột tiếng Việt bị lỗi chữ | UTF-8 bị giải mã bằng code page khác | Xác định byte encoding, BOM và decoder |
| Tên cột đầu có ký tự lạ `U+FEFF` | BOM bị parser giữ như dữ liệu | Xử lý BOM theo hợp đồng file |
| `12/04/2026` ra tháng sai | Ngày/tháng chưa được công bố | Dùng `yyyy-MM-dd` hoặc ParseExact theo source format |
| Timestamp bị lệch bảy giờ | Local time bị hiểu thành UTC hoặc ngược lại | Lưu offset/zone, chuyển instant có chủ đích |
| `2026-12-04T14:30:00` cho kết quả khác giữa máy | Thiếu timezone | Bắt offset/UTC hoặc mô hình local date/time + zone |
| Tác vụ 9 giờ sáng bị lệch khi đổi DST | Cộng 24h thay vì tính giờ lịch theo zone | Dùng thư viện timezone và local schedule |
| Một local time bị parser từ chối | Thời gian không tồn tại trong DST transition | Định nghĩa chính sách xử lý gap |
| Một local time ánh xạ hai instant | Overlap khi đồng hồ lùi | Yêu cầu offset hoặc chính sách disambiguation |
| Timestamp có `+07:00` sort sai | So sánh chuỗi có offset khác nhau | Parse thành instant hoặc normalize về UTC |
| `date -d` chạy Linux nhưng lỗi macOS | Tùy chọn GNU-specific | Dùng API/tùy chọn đúng nền tảng |
| `LC_NUMERIC=C` không có tác dụng | `LC_ALL` đang override | Kiểm tra ưu tiên locale; đặt môi trường đúng lệnh |
| Chỉ đổi `LANG` nhưng tên tháng không đổi | `LC_TIME`/`LC_ALL` ưu tiên hoặc locale chưa cài | Dùng `locale`, xem locale khả dụng |
| `Get-Culture` khác `Get-UICulture` | Culture định dạng và giao diện tách nhau | Chọn đúng culture cho tác vụ |
| CMD dùng `%DATE:~...%` sai vị trí | Regional settings thay định dạng ngày | Không cắt chuỗi local date để tạo timestamp máy |
| Log có ngày Việt hóa giữa JSON | Banner/debug đi vào stdout data | Dành stdout cho schema, stderr/Verbose cho diagnostic |
| PowerShell 5.1 ghi UTF-16LE ngoài ý muốn | `Out-File`/redirect encoding mặc định | Ghi encoding tường minh, kiểm thử phiên |
| File UTF-8 vẫn không parse được số | Encoding đúng nhưng decimal grammar sai | Kiểm tra tầng typed parse, không chỉ byte |
| Epoch timestamp lệch x1000 | Nhầm seconds với milliseconds | Đặt units trong schema, validate range |
| Cùng một ngày khi chuyển UTC ra ngày khác | Timezone chuyển qua ranh giới midnight | Xác định business zone trước khi lấy calendar date |
| Sort theo `"10"` trước `"2"` | Sort chuỗi thay vì số | Parse numeric rồi sort bằng kiểu numeric |
| `1234.50` thành `1234.5` khi JSON round-trip | Serializer đổi cách biểu diễn scale | Phân biệt giá trị numeric với textual canonicalization |
| Parser chấp nhận `NaN` nhưng JSON báo lỗi | JSON number grammar không cho NaN | Quy định null/status hoặc giới hạn domain numeric |

### 18.1. Chẩn đoán theo trình tự, tránh sửa mò

1. **Tái hiện dữ liệu đầu vào chính xác**: giữ file gốc, encoding, newline và ví dụ record lỗi.
2. **Xác nhận schema**: có quy định locale nguồn hay invariant chưa?
3. **Xem môi trường chạy**: shell nào, locale/culture, timezone, PowerShell/runtime version, tool version?
4. **Tách ba tầng**: bytes → fields → typed values; lỗi nằm ở đâu?
5. **Dùng parser exact** cho một record nhỏ để xác nhận giả thuyết.
6. **Sửa tại đúng biên** producer hoặc consumer, không thay regional settings toàn máy một cách tùy tiện.
7. **Chạy regression tests** với dữ liệu tương tự ở hai culture và hai timezone khác nhau.

Không sửa đồng thời cả delimiter CSV, locale, timezone, encoding và bộ parse khi chưa phân lập nguyên nhân; như vậy rất khó xác định thay đổi nào thực sự giúp.

### 18.2. Quy tắc an toàn khi ghi dữ liệu lỗi vào log

Log nên ghi lý do như `Invalid decimal format in amount field`, record identifier và tên bước xử lý. Đừng ghi trực tiếp password, token, dữ liệu định danh hoặc toàn bộ dòng CSV nhạy cảm vào log chỉ để điều tra locale. Bản chất của dữ liệu sai format **không làm nó bớt nhạy cảm**.

## 19. Phòng thực hành: kiểm tra số và ngày mà không đổi regional settings

Các bài thực hành được thiết kế **không chỉnh locale toàn hệ thống, không sửa registry và không đòi quyền administrator**. Chọn PowerShell trên Windows hoặc Bash trên POSIX theo môi trường có sẵn. Ví dụ nào có ghi file sẽ ghi rõ đường dẫn và cần chạy trong **thư mục bài tập không có dữ liệu cần giữ**.

### 19.1. Thí nghiệm A — hai culture, một numeric value

Trong PowerShell:

```powershell
$v = [decimal]1234.5
$a = [Globalization.CultureInfo]::GetCultureInfo('en-US')
$b = [Globalization.CultureInfo]::GetCultureInfo('de-DE')
$inv = [Globalization.CultureInfo]::InvariantCulture

[pscustomobject]@{
    US      = [string]::Format($a, '{0:N2}', $v)
    Germany = [string]::Format($b, '{0:N2}', $v)
    Machine = [string]::Format($inv, '{0:F2}', $v)
}
```

Điều cần quan sát:

1. **Giá trị `$v` không đổi** giữa ba lần format.
2. Dấu phân cách nhóm và dấu thập phân có thể khác.
3. Chuỗi machine được chọn từ culture bất biến và **không nhóm nghìn**.
4. Nếu muốn tính toán tiếp, dùng `$v`, không dùng những chuỗi đã format.

### 19.2. Thí nghiệm B — parse đúng và sai dưới cùng một grammar

Trong PowerShell, chạy:

```powershell
$inputCases = @(
    '1234.50',
    '1,234.50',
    '1234,50',
    '-24.75',
    '12.345',
    'NaN',
    ''
)

foreach ($inputText in $inputCases) {
    try {
        $value = Convert-Amount2 -Text $inputText -ErrorAction Stop
        "{0}: OK -> {1}" -f $inputText, $value.ToString(
            'F2', [Globalization.CultureInfo]::InvariantCulture
        )
    }
    catch {
        "{0}: INVALID" -f $inputText
    }
}
```

**Điều kiện:** function `Convert-Amount2` ở phần 17.1 phải đã được định nghĩa trong **cùng phiên**, vì ví dụ dùng lại nó. Đây là bộ input do bài tập tạo, không xử lý dữ liệu cá nhân.

Kết quả mong đợi: `1234.50`, `-24.75` hợp lệ; `1,234.50`, `1234,50`, `12.345`, `NaN` và chuỗi trống không phù hợp grammar/scale đã chọn. Nếu muốn cho phép ba chữ số thập phân, phải **đổi hợp đồng và test**, không sửa parser theo từng record bất thường.

### 19.3. Thí nghiệm C — một instant, hai offset

Trong PowerShell:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$style = [Globalization.DateTimeStyles]::None
$pattern = "yyyy-MM-dd'T'HH:mm:sszzz"

$a = [DateTimeOffset]::ParseExact(
    '2026-12-04T14:30:00+07:00', $pattern, $inv, $style
)
$b = [DateTimeOffset]::ParseExact(
    '2026-12-04T07:30:00+00:00', $pattern, $inv, $style
)

"Same instant: $($a.Equals($b))"
"A in UTC: $($a.ToUniversalTime().ToString('o', $inv))"
```

Kết quả **Same instant: True** vì hai timestamp chỉ khác cách biểu diễn offset nhưng cùng một instant. Thử đổi `07:30:00` thành `08:30:00` trong `$b` để xem kết quả khác.

### 19.4. Thí nghiệm D — ngày nhập nhằng không có định dạng

Trong PowerShell:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$styles = [Globalization.DateTimeStyles]::None
$raw = '04/12/2026'

$dayFirst = [datetime]::ParseExact($raw, 'dd/MM/yyyy', $inv, $styles)
$monthFirst = [datetime]::ParseExact($raw, 'MM/dd/yyyy', $inv, $styles)

"Day-first:   $($dayFirst.ToString('yyyy-MM-dd', $inv))"
"Month-first: $($monthFirst.ToString('yyyy-MM-dd', $inv))"
```

Kết quả dự kiến:

```text
Day-first:   2026-12-04
Month-first: 2026-04-12
```

Đây là bằng chứng thực hành rằng **cùng một chuỗi text có thể chỉ hai ngày khác nhau**. Nếu nguồn không định nghĩa thứ tự, không có thuật toán đoán nào có thể luôn đúng.

### 19.5. Thí nghiệm E — Bash chỉ áp locale cho một lệnh

Trong Bash/POSIX shell có `date` và `locale`:

```sh
printf 'Active locale:\n'
locale

printf 'UTC timestamp for a machine:\n'
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'

printf 'Human-oriented date in current locale:\n'
date '+%a %b %d %Y'
```

Không thay biến `LANG` hay `LC_ALL` toàn phiên. Dòng UTC dùng format numeric cố định; dòng human-oriented có thể khác ngôn ngữ tùy hệ thống và locale khả dụng. Nếu `date` tối giản không hỗ trợ một directive, ghi nhận giới hạn công cụ thay vì ép output sai.

### 19.6. Thí nghiệm F — kiểm tra stdout không bị log xen vào

Lưu đoạn sau vào một script `.sh` trong thư mục bài tập khi có POSIX sh:

```sh
#!/bin/sh
printf 'Diagnostic: producing one record\n' >&2
printf 'id,amount\nA,1234.50\n'
```

Khi redirect stdout của script sang một file CSV riêng, thông báo Diagnostic thông thường vẫn tới stderr/terminal chứ **không lọt vào CSV**. Lệnh chạy thực tế phụ thuộc vị trí script và quyền thực thi; không cần cấp quyền nâng cao hoặc thay cấu hình hệ thống.

Trong PowerShell, áp dụng cùng nguyên tắc bằng cách đặt object ở Success stream và thông điệp chẩn đoán ở `Write-Verbose`/`Write-Warning` hoặc luồng phù hợp, không phát log string trước JSON.

### 19.7. Thí nghiệm G — tên file timestamp không phụ thuộc ngôn ngữ máy

Trong PowerShell:

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
$stamp = [DateTimeOffset]::UtcNow.ToString(
    "yyyyMMdd'T'HHmmss'Z'", $inv
)

"report-$stamp.json"
```

Lệnh này **chỉ in một chuỗi tên file**, không tạo tệp. Nó không dựa vào `%DATE%` hoặc ngôn ngữ tên tháng. Độ chính xác giây có thể không đủ để tạo tên file duy nhất cho các job đồng thời.

### 19.8. Sau mỗi thí nghiệm, tự trả lời

- Giá trị nào là numeric/date/time object, giá trị nào đã thành string?
- Có thành phần nào phụ thuộc culture hiện tại không?
- Timestamp có offset/zone không; có thực sự mô tả instant không?
- Bản ghi stdout có đủ schema cho parser máy không?
- Có thao tác nào ghi file, thay environment bền vững hoặc che lỗi không?
- Nếu chạy dưới locale khác hoặc trong CI không có TTY, kết quả máy đọc có còn ổn định không?

## 20. Bài tập tự kiểm tra có đáp án

### Bài tập A — `1,234` là số bao nhiêu?

**Câu hỏi:** một service nhận chuỗi `1,234` từ hệ thống bên ngoài, nhưng không biết locale nguồn. Nó nên hiểu là 1234 hay 1.234?

**Đáp án:** **không được tự đoán**. Cả hai cách hiểu đều có thể xuất hiện trong quy ước khác nhau. Phải làm rõ format nguồn, hoặc từ chối input nhập nhằng và yêu cầu producer dùng một grammar invariant đã thỏa thuận.

### Bài tập B — Decimal point cho dữ liệu máy

Bạn có một giá trị `[decimal]1234.5` trong PowerShell. Muốn xuất text `1234.50` cố định, không nhóm nghìn, dùng gì?

**Đáp án mẫu:**

```powershell
$inv = [Globalization.CultureInfo]::InvariantCulture
[string]::Format($inv, '{0:F2}', [decimal]1234.5)
```

Lưu ý `F2` có thể làm tròn số có nhiều hơn hai chữ số thập phân; chỉ áp dụng khi schema thật sự quy định scale và rounding phù hợp.

### Bài tập C — Culture của giao diện có tự là timezone?

Một người dùng chọn culture `vi-VN` trên máy chạy ở châu Âu. Có thể suy giờ của máy phải là UTC+07:00 không?

**Đáp án:** không. **Culture** liên quan định dạng/ngôn ngữ, còn **timezone** quyết định offset theo vùng và thời điểm. Cần đọc timezone từ hệ thống hoặc từ dữ liệu nghiệp vụ đã định nghĩa, không suy từ culture.

### Bài tập D — `04/12/2026` có phải ngày bất biến?

**Câu hỏi:** `04/12/2026` có an toàn để đưa vào API liên vùng nếu không có thêm metadata không?

**Đáp án:** không. Nó có thể là **4 tháng 12** hoặc **12 tháng 4**. Với ngày lịch theo Gregorian, dùng `2026-12-04`; với thời điểm, dùng timestamp có offset/UTC hoặc schema local time + zone phù hợp.

### Bài tập E — Ngày lịch có tự chỉ một instant?

Một API nhận date-only `2026-12-04` để đặt ngày sinh. Có nên chuyển ngay thành `2026-12-04T00:00:00Z` rồi coi dữ liệu đó tương đương?

**Đáp án:** không. Ngày sinh là **calendar date**, không tự có giờ hay timezone. Thêm `00:00Z` là đưa vào thông tin mới có thể gây đổi ngày khi hiển thị ở múi giờ khác. Nên giữ kiểu ngày lịch.

### Bài tập F — Hai timestamp có cùng thời điểm?

```text
2026-12-04T14:30:00+07:00
2026-12-04T07:30:00Z
```

**Đáp án:** có. Cả hai cùng biểu diễn một instant; offset khác làm giờ trên đồng hồ khác. Parse thành `DateTimeOffset`/instant để so sánh, không chỉ so chuỗi ký tự.

### Bài tập G — Sort timestamp bằng text có an toàn?

Bạn có log chứa timestamp với cả `Z`, `+07:00` và `-05:00`. Có nên dùng sort từ điển để xác định sự kiện xảy ra trước?

**Đáp án:** không mặc định. Nếu offset khác nhau, **thứ tự chữ không bảo đảm thứ tự instant**. Hãy parse, chuẩn hóa về UTC và so sánh giá trị thời điểm. Sort text chỉ đáng tin theo điều kiện định dạng đã chuẩn hóa đầy đủ (cùng timezone/precision/width).

### Bài tập H — Offset khác timezone rule

Hệ thống cần lịch chạy “8:00 sáng ở Berlin mỗi ngày”. Có thể lưu `+01:00` cố định thay cho một timezone identifier không?

**Đáp án:** không phù hợp nếu lịch phải theo giờ địa phương qua các lần đổi DST. Offset mô tả một độ lệch tại thời điểm; hệ thống cần **timezone rules** cùng chính sách cho gap/overlap để lên lịch đúng.

### Bài tập I — Tại sao cộng 24 giờ không phải luôn cộng một ngày?

**Đáp án:** vùng có daylight saving time có ngày lịch dài **23 hoặc 25 giờ** khi đồng hồ thay đổi. Timeout sau 24 giờ là duration; tác vụ 9 giờ sáng ngày hôm sau là bài toán local calendar/timezone.

### Bài tập J — Kiểm tra timestamp UTC ở Bash

**Câu hỏi:** viết một lệnh thông dụng trên POSIX/Bash để tạo timestamp UTC kiểu `yyyy-MM-ddTHH:mm:ssZ` theo số, không tên tháng.

**Đáp án:**

```sh
LC_ALL=C date -u '+%Y-%m-%dT%H:%M:%SZ'
```

Lệnh có thời gian **thực tế lúc chạy**, không phải ví dụ ngày cố định. Kiểm tra tiện ích `date` trên nền tảng đích; đừng tự suy mọi tùy chọn GNU đều khả dụng trên BSD/macOS.

### Bài tập K — `LC_NUMERIC=C` có luôn thắng `LC_ALL` không?

Giả sử một job có `LC_ALL=de_DE.UTF-8`, rồi chỉ thay `LC_NUMERIC=C` cho một lệnh. Numeric locale có chắc chuyển sang C không?

**Đáp án:** không. Trong quy tắc POSIX thông thường, `LC_ALL` khi được đặt có **ưu tiên cao hơn** các `LC_*` khác. Nếu muốn toàn bộ lệnh dùng locale bất biến phù hợp, dùng `LC_ALL=C command`; nếu chỉ muốn numeric, phải kiểm soát đúng các biến khác và môi trường thực.

### Bài tập L — C locale giải quyết luôn Unicode?

Một script đọc dữ liệu tiếng Việt UTF-8. Có nên đặt `LC_ALL=C` cho toàn bộ chương trình rồi tin rằng không có ảnh hưởng khác?

**Đáp án:** không. C locale có thể thay đổi quy tắc xử lý multibyte, collation và thông báo. Nếu chỉ cần format số bất biến, ưu tiên chức năng định dạng/parsing có culture rõ hoặc lựa chọn locale UTF-8 phù hợp đã được kiểm tra.

### Bài tập M — Dùng `%DATE:~...%` làm tên file

Bạn thấy một batch tạo tên file từ các vị trí ký tự cố định của `%DATE%`. Nó chạy được trên máy tác giả, nhưng sai trên máy khác.

**Đáp án:** `%DATE%` là **chuỗi hiển thị phụ thuộc thiết lập vùng**, không có grammar ổn định cho mọi máy. Hãy dùng một API ngày giờ, ví dụ PowerShell `DateTimeOffset.UtcNow`, rồi format tên file theo mẫu invariant, tránh các ký tự không hợp lệ như dấu `:`.

### Bài tập N — CSV dấu phẩy và decimal comma

File chứa dòng:

```text
A,1234,50
```

**Câu hỏi:** nếu schema CSV có hai cột `id` và `amount`, dữ liệu này có chắc parse đúng không?

**Đáp án:** không. Parser comma-delimited đơn giản có thể nhận **ba trường**. Hãy cố định delimiter và cách quote, đồng thời xác định grammar numeric. Nếu số cần dùng decimal comma, có thể chọn dialect semicolon với parser/locale rõ hoặc quote theo quy tắc CSV và parse numeric culture nguồn.

### Bài tập O — CSV quote trường có dấu phẩy

Đọc dòng:

```csv
A,"Hello, world",1234.50
```

**Đáp án:** đây là **ba trường** trong một dialect CSV phổ biến, vì dấu phẩy bên trong cặp quote thuộc trường description. Không dùng phép split chuỗi theo mọi dấu phẩy để parse CSV tùy ý.

### Bài tập P — JSON number và JSON string

Phân biệt:

```json
{"value": 1234.50}
{"value": "1.234,50"}
```

**Đáp án:** dòng đầu chứa một **JSON number**, dòng sau chứa một **JSON string**. Một parser tự động không nên tự ép string địa phương hóa thành số nếu hợp đồng API chỉ chấp nhận number.

### Bài tập Q — UTF-8 có tự bảo đảm số đúng?

Một CSV được chứng minh là UTF-8 hợp lệ nhưng số `1.234,50` bị ứng dụng đọc thành giá trị khác. Có chắc nguyên nhân do encoding?

**Đáp án:** không. Đây có thể là lỗi **locale/number grammar**, mặc dù encoding hợp lệ. Cần kiểm tra riêng ba tầng bytes → CSV fields → typed numeric values.

### Bài tập R — UTF-8 BOM ở tên header đầu tiên

Một parser coi tên cột đầu là `U+FEFFid` thay vì `id`. Có thể do điều gì?

**Đáp án:** file có **UTF-8 BOM** và parser không loại bỏ/nhận biết BOM theo chính sách. Hãy thống nhất BOM policy và parser phù hợp; không sửa tên cột bằng cách xóa ngẫu nhiên tất cả ký tự Unicode không nhìn thấy.

### Bài tập S — Timestamp epoch không có unit

Một API gửi `1764833400000` ở trường `timestamp`. Caller có chắc đây là Unix milliseconds không?

**Đáp án:** không. Nhiều hệ dùng seconds, milliseconds, microseconds hoặc định nghĩa epoch riêng. Phải đọc **đơn vị và epoch từ schema**, có thể đặt tên trường `timestamp_ms`. Đoán đơn vị từ số chữ số có thể cho kết quả sai hoặc overflow.

### Bài tập T — Log làm hỏng JSON Lines

Một script viết:

```text
Starting report...
{"id":"A","amount":1234.50}
```

vào **stdout**, nhưng caller mong mỗi dòng là một JSON object. Điều gì sai?

**Đáp án:** dòng `Starting report...` **không phải JSON**, phá hợp đồng JSON Lines. Chuyển thông điệp phụ sang stderr/Verbose/Information stream phù hợp và để stdout chỉ chứa record JSON được serialize đúng schema. Ngoài ra, caller vẫn cần kiểm tra exit code khi producer thất bại giữa chừng.

## 21. Checklist định dạng số, ngày giờ và dữ liệu tự động

### 21.1. Trước khi nhận dữ liệu

- **Nguồn dữ liệu:** số/ngày do người dùng nhập hay từ một hệ thống đã có hợp đồng schema?
- **Culture:** có biết locale/culture của dữ liệu **nguồn** không, thay vì đoán từ máy đang chạy?
- **Numeric grammar:** dấu thập phân là gì, có grouping separator không, có cho dấu âm, exponent, phần trăm hoặc đơn vị không?
- **Kiểu số:** có cần `decimal`, integer minor units hay floating-point? Có giới hạn precision, range, rounding và scale rõ không?
- **Date-only:** nếu chỉ là ngày lịch, có tránh ép thành timestamp UTC tùy tiện không?
- **DateTime:** có bắt buộc offset/UTC hoặc timezone identifier theo mô hình nghiệp vụ không?
- **DST:** với local time, có chính sách cho thời gian không tồn tại/trùng lặp ở vùng đổi giờ không?
- **Epoch:** nếu dùng timestamp dạng số nguyên, có định nghĩa epoch và units rõ không?
- **Encoding:** file/stream dùng UTF-8 hay encoding khác, BOM có được chấp nhận không?
- **CSV dialect:** delimiter, quote, escaped quote, newline trong field và header đã được xác định chưa?

### 21.2. Trong quá trình parse và tính toán

- **Không suy từ UI:** có tránh phụ thuộc định dạng được `Get-Date`, `%DATE%` hoặc ứng dụng trình bày in ra không?
- **Parse exact:** có dùng culture/grammar rõ thay cho parser mặc định trên machine?
- **Validate:** có từ chối ngày không tồn tại, số quá giới hạn, precision sai và chuỗi nhập nhằng không?
- **Không sửa mù:** có tránh thay mọi dấu phẩy bằng dấu chấm hoặc xóa mọi khoảng trắng không?
- **Numeric sort:** có chuyển kiểu trước khi sắp xếp/so sánh thay vì sort chuỗi không?
- **Timestamp compare:** có normalize theo instant khi các offset khác nhau không?
- **Time zone:** có dùng quy tắc vùng giờ thay vì cộng cứng offset khi tính lịch tương lai không?
- **Giá trị thiếu:** có phân biệt missing, invalid, 0 và null không?
- **Bí mật dữ liệu:** khi parse lỗi, log có tránh in nguyên nội dung nhạy cảm không?
- **Không ghép shell command:** có giữ dữ liệu bên ngoài là tham số/record thay vì dựng chuỗi lệnh để `eval`/`cmd /c` parse lại không?

### 21.3. Khi xuất dữ liệu cho hệ thống khác

- **Machine format:** numeric không grouping, decimal grammar cố định, timestamp có dạng thống nhất?
- **UTC/offset:** nếu timestamp mô tả một instant, có quy định offset/UTC bắt buộc không?
- **Precision:** độ chính xác phần giây, kiểu rounding, scale của số đã được ghi rõ chưa?
- **Serialize:** có dùng JSON/CSV serializer thật thay cho nối chuỗi/bảng hiển thị không?
- **Dữ liệu object:** có tránh `Format-Table`/`Write-Host` làm thay schema của pipeline PowerShell không?
- **stdout:** có giữ đúng record theo giao thức và tách warning/progress ra kênh chẩn đoán không?
- **Exit status:** nếu producer thất bại sau khi in một phần dữ liệu, caller có phát hiện không?
- **Encoding byte:** có kiểm tra BOM, newline và các ký tự Unicode theo yêu cầu bên nhận?
- **Phiên bản:** nếu chạy trên PowerShell 5.1/7 hoặc GNU/BSD, đã xác minh khác biệt hành vi chưa?
- **Tương thích:** có test với ít nhất một culture dùng decimal comma và một culture dùng decimal point không?
- **Đồng nhất:** trường cùng tên có dùng đúng đơn vị/format trong mọi file và phiên bản API không?

### 21.4. Sơ đồ kiểm tra định dạng ở biên hệ thống

```mermaid
flowchart TD
    A["Nhận bytes từ file / pipe / API"] --> B{"Encoding rõ và giải mã hợp lệ?"}
    B -->|"Không"| X["Báo lỗi encoding; không đoán"]
    B -->|"Có"| C{"Delimiter / JSON / schema hợp lệ?"}
    C -->|"Không"| Y["Báo lỗi định dạng record"]
    C -->|"Có"| D{"Numeric và DateTime grammar hợp lệ?"}
    D -->|"Không"| Z["Báo lỗi typed parse + field"]
    D -->|"Có"| E["Giữ giá trị theo kiểu Decimal / Date / Instant"]
    E --> F["Xử lý, so sánh, tính toán"]
    F --> G{"Đích là UI hay máy?"}
    G -->|"UI"| H["Format bằng culture và zone người dùng"]
    G -->|"Máy"| I["Serialize invariant + timezone/encoding cố định"]
    I --> J["Kiểm tra schema và exit status"]
```

Sơ đồ nêu **các ranh giới trách nhiệm**. Một ứng dụng có thể dùng thư viện/format khác miễn hợp đồng thống nhất và có test. Vấn đề không phải bắt mọi hệ thống dùng đúng một câu lệnh, mà là **tách rõ dữ liệu kiểu số/ngày, định dạng hiển thị, serialization và môi trường thực thi**.

**Kết luận:** định dạng số và ngày giờ dùng cho con người có thể phụ thuộc mạnh vào locale/culture, còn dữ liệu dùng cho chương trình khác phải có **hợp đồng bất biến, rõ ngữ nghĩa và được kiểm tra**. Số cần grammar thập phân/độ chính xác xác định; ngày lịch không tự có timezone; timestamp mô tả instant nên có offset/UTC; lịch địa phương cần time zone rule khi có DST. CSV/JSON phải quy định delimiter, quote, numeric/date schema và encoding; PowerShell, CMD và Bash cần tránh dựa vào output mặc định phụ thuộc máy. Khi **parse ở biên, giữ đúng kiểu dữ liệu, format khi hiển thị và serialize cố định cho máy**, script và pipeline đa nền tảng sẽ giảm lỗi nhập nhằng, dễ kiểm thử và dễ bảo trì.
