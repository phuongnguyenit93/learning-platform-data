# Export encoding: bảo vệ dữ liệu khi xuất log, CSV và bảng tính

> **Chương:** Log và CSV injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Export encoding — áp dụng encoding/escaping theo định dạng đầu ra và ứng dụng sẽ mở tệp; đặc biệt phân biệt cấu trúc CSV với công thức bảng tính, xử lý log không tin cậy, xuất dữ liệu Unicode, kiểm soát quyền và kiểm thử vòng đời mở–lưu–mở lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao dữ liệu hợp lệ trong database hoặc log có thể trở thành **injection** khi được xuất ra CSV và mở bằng Excel, LibreOffice hoặc ứng dụng bảng tính khác.
2. Phân biệt **character encoding**, **CSV field quoting**, **spreadsheet formula neutralization**, **HTML/JSON encoding** và **authorization**; biết mỗi cơ chế giải quyết ranh giới nào.
3. Nhận diện những giá trị text có thể được spreadsheet hiểu là công thức, đặc biệt khi bắt đầu bằng `=`, `+`, `-`, `@` hoặc có ký tự điều khiển/khoảng trắng mở đầu.
4. Xuất CSV bằng thư viện chuẩn, giữ nguyên cột/hàng khi có dấu phẩy, dấu nháy, xuống dòng và các ký tự Unicode.
5. Thiết kế chính sách riêng cho **CSV dùng máy đọc** và **CSV mở bằng bảng tính**, không áp dụng mù quáng một cách “escape” làm sai dữ liệu.
6. Thực hiện export bằng **Python `csv`**, TypeScript/Node.js, và lựa chọn **XLSX với ô text được khai báo rõ kiểu**.
7. Xuất log an toàn mà không tạo **log forging**, CSV formula injection hoặc HTML injection trong log viewer.
8. Xây ma trận kiểm thử từ **giá trị thô → file bytes → parser → spreadsheet → save/reopen**, cùng kiểm soát quyền, giới hạn tài nguyên và integrity.

## 1. Vì sao export encoding thuộc nhóm injection prevention?

Một nguồn dữ liệu có thể chứa tên người dùng, comment, ticket subject, log message, dữ liệu nhập từ CSV, webhook hoặc nội dung trong database. Khi service xuất các giá trị đó, hệ thống đi qua **một ranh giới diễn giải mới**.

Ví dụ, dữ liệu trong database là một string:

```text
=1+1
```

Trong một API JSON, đó chỉ là chuỗi ký tự. Trong một file CSV được ứng dụng bảng tính mở theo chế độ tự động nhận diện giá trị, ô có thể được coi là **công thức** thay vì text. Đây là bản chất của **CSV/formula injection**.

Tương tự:

- Một log message chứa newline có thể làm **log dòng-thuần** trông như nhiều event khác nhau.
- Một comment xuất ra HTML không escape có thể trở thành **markup/script**.
- Một giá trị đưa vào JavaScript trong template có thể bị diễn giải như code.
- Một field CSV chứa dấu phân cách có thể làm lệch số cột nếu export sai quoting.

**Export encoding là một tập hợp biện pháp theo ngữ cảnh**, không phải một hàm duy nhất để “sanitize mọi chuỗi”.

### 1.1. Luồng dữ liệu

```mermaid
flowchart TD
    A["Request / DB / webhook / logs"] --> B["Dữ liệu chưa tin cậy tại sink mới"]
    B --> C["Schema + quyền + projection"]
    C --> D{"Định dạng export"}
    D --> E["CSV: quoting + policy spreadsheet"]
    D --> F["XLSX: ô text/number/date được typed"]
    D --> G["JSON/JSONL: serializer chuẩn"]
    D --> H["HTML: output encoding/sanitization"]
    D --> I["PDF: text API hoặc HTML renderer an toàn"]
    E --> J["Ứng dụng nhận: CSV parser hoặc spreadsheet"]
    F --> J
    G --> K["JSON parser/log pipeline"]
    H --> L["HTML/browser parser"]
    I --> M["PDF viewer/renderer"]
```

Mỗi mũi tên đến một **bộ phân tích cú pháp hoặc bộ thực thi khác** có thể làm thay đổi ý nghĩa của data. Chỉ bảo vệ an toàn ở tầng lưu trữ là chưa đủ.

### 1.2. Những mục tiêu khác nhau

| Mục tiêu | Ví dụ | Cách phòng vệ |
|---|---|---|
| Bảo toàn byte/ký tự | Tên tiếng Việt, emoji | Chọn Unicode encoding (thường UTF-8), khai báo rõ, kiểm thử round-trip. |
| Bảo toàn cấu trúc CSV | Field có dấu phẩy, quote, newline | CSV writer theo dialect, quoting/escaping đúng. |
| Không tạo công thức bảng tính | Text bắt đầu bằng `=`, `+`, `-`, `@` | Chính sách neutralization cho spreadsheet hoặc ô XLSX typed text. |
| Không giả mạo dòng log | Log message có CR/LF/control | Structured logging, serialization một record/một event. |
| Không tạo HTML/JS | Text đưa vào web export/preview | Contextual encoding, DOM text sink, không ghép code. |
| Không lộ dữ liệu | Export chứa dữ liệu tenant khác | Authentication, object authorization, projection theo quyền. |
| Không gây DoS | Export hàng triệu dòng | Row/byte/time quotas, streaming/backpressure và giới hạn tải. |

## 2. Phân biệt CSV escaping với CSV formula injection

**CSV (Comma-Separated Values)** biểu diễn bản ghi qua những ô được phân cách bằng delimiter như dấu phẩy. Các quy tắc kiểu RFC 4180 thông thường sử dụng dấu nháy kép để bao field và nhân đôi `"` bên trong field.

Ví dụ:

```csv
"customer","note"
"Mai","Hẹn lúc 14:00"
"Anh, Bình","Nói ""đã nhận"""
```

Một thư viện `csv.writer` sẽ biết cách trích xuất các ô khi có delimiter, quote hoặc newline. Nhưng **quote CSV chỉ bảo vệ cấu trúc bảng**, không buộc spreadsheet hiển thị cell như text.

Ví dụ file:

```csv
"name","note"
"Mai","=1+1"
```

Khi spreadsheet import file CSV, dấu nháy kép là **ký hiệu của định dạng file**, không phải một dấu quote tồn tại trong giá trị cell. Sau khi parse, giá trị vẫn bắt đầu bằng `=` và có thể được một ứng dụng bảng tính nhận diện là công thức.

**Kết luận:** bảo vệ đầy đủ cho CSV được người dùng mở bằng bảng tính gồm ít nhất hai lớp khác nhau:

1. **CSV quoting** để không phá ranh giới hàng/cột.
2. **Spreadsheet-safe cell policy** để giá trị text không bị hiểu thành công thức.

### 2.1. Bảng so sánh

| Kỹ thuật | Có bảo vệ dấu phẩy/quote/newline trong CSV? | Có ngăn formula interpretation? |
|---|---|---|
| Bao CSV field bằng `"..."` đúng quy tắc | Có | **Không** bảo đảm. |
| Nhân đôi dấu `"` trong field | Có | **Không** bảo đảm. |
| UTF-8 hoặc BOM | Giúp đúng encoding, không đủ cho cấu trúc | **Không**. |
| HTML escaping (`&lt;`, `&quot;`) | Không phải CSV quoting | **Không**. |
| URL encoding | Không phải CSV quoting | **Không**. |
| Prefix text để neutralize formula | Không thay CSV quoting | Có thể giảm nguy cơ **theo ứng dụng**, cần test. |
| XLSX ô có type text rõ | Không áp dụng CSV | Kiểm soát tốt hơn nếu thư viện ghi literal string đúng. |

Không được nói “đã dùng một thư viện CSV nên không còn CSV injection”: CSV writer làm đúng **định dạng CSV**, không tự quyết định chính sách chống công thức của spreadsheet.

## 3. Công thức bảng tính và bề mặt tấn công

Nhiều chương trình spreadsheet có cú pháp công thức. Một cell chứa công thức thường bắt đầu bằng `=`; các ký tự mở đầu khác như `+`, `-`, `@` cũng được nhắc đến trong threat model CSV/formula injection vì một số ứng dụng hoặc luồng import có thể diễn giải theo cách nguy hiểm.

Ví dụ kiểm thử **lành tính**:

```text
=1+1
+1+1
-1+1
@SUM(1,1)
```

Không suy luận rằng **mọi** chương trình bảng tính hoặc mọi phiên bản sẽ coi bốn chuỗi trên là công thức giống nhau. Chúng là **nhóm đầu vào cần kiểm tra/neutralize theo threat model**. Hành vi phụ thuộc spreadsheet, phiên bản, cài đặt, locale và cách nhập dữ liệu.

### 3.1. Những nguồn có thể chứa dữ liệu mở đầu nguy hiểm

- Tên khách hàng hoặc tên đối tác từ tài khoản tự đăng ký.
- Mô tả sản phẩm, ticket subject, feedback và free-text field.
- Địa chỉ liên hệ, tên tổ chức, tên file upload.
- Log message từ request path, user-agent hoặc event metadata.
- Comment trong báo cáo do nhiều bên đóng góp.
- Dữ liệu nhập từ CSV trước đó rồi xuất lại.

Đừng giả định “giá trị từ database” hoặc “log do server viết” là trusted: **chuỗi có thể bắt nguồn từ client và được lưu qua nhiều tầng**.

### 3.2. Prefix không hiển nhiên chỉ nằm ngay đầu string

Một số spreadsheet/import pipelines có thể bỏ qua hoặc xử lý riêng **space, tab, CR, LF, ký tự điều khiển hoặc ký tự vô hình** ở đầu cell. Vì vậy chỉ kiểm tra ký tự đầu tiên bằng `value[0]` có thể không bao phủ threat model.

Thử những chuỗi dạng:

```text
[space]=1+1
[tab]=1+1
[CR]=1+1
[LF]=1+1
[zero-width]=1+1
```

Các token trong ngoặc vuông ở trên **mô tả ký tự để test**, không phải literal payload. Không được giả định tất cả chúng sẽ được trim hay thực thi giống nhau trên mọi ứng dụng. Chính sách phải xác định rõ ký tự nào được phép trong data, cái nào bị từ chối hoặc escape, và **kiểm thử trên spreadsheet đích**.

### 3.3. Formula injection có tác động gì?

Tác động phụ thuộc những tính năng hiện có và chính sách bảo mật của ứng dụng bảng tính, có thể gồm:

- Thay đổi kết quả tính toán hoặc nội dung hiển thị.
- Tạo hyperlink/lời nhắc gây hiểu nhầm hoặc hướng người xem đến vị trí ngoài.
- Trong một số phiên bản/định dạng/cấu hình, tương tác với chức năng liên kết, kết nối dữ liệu hoặc các tính năng mở rộng.
- Rò dữ liệu hoặc thực thi hành động ngoài ý định **nếu** spreadsheet và môi trường thực sự hỗ trợ một đường như vậy.

Không nên khẳng định mọi formula injection đều dẫn đến thực thi OS command, và cũng không nên coi rủi ro chỉ là “ô hiện số 2”. Hãy xác định **khả năng của ứng dụng nhận** và mức tin cậy của người mở tệp.

## 4. Những định dạng/khách hàng khác nhau đòi chính sách khác nhau

Định dạng CSV **không có metadata kiểu cell đáng tin tương đương XLSX**. Khi mở bằng spreadsheet, ứng dụng có thể tự đoán kiểu number/date/formula; khi đọc bằng CSV parser trong một chương trình khác, tất cả giá trị vẫn có thể là string.

### 4.1. CSV dùng máy đọc (machine-readable)

Mục tiêu thường là **giữ nguyên giá trị gốc** theo schema, để hệ thống đối tác tự parse. Ví dụ các trường chứa ký tự `=` vẫn phải có nội dung nguyên vẹn vì đối tác cần giá trị đúng.

Nếu thay nội dung bằng prefix `'` để chống spreadsheet, downstream importer có thể nhận một giá trị **đã bị thay đổi**. Do đó:

- Dùng CSV writer đúng chuẩn để bảo toàn field.
- Ghi rõ contract và kiểu cột, charset, delimiter, quoting, newline.
- Đánh dấu export là **machine-data**, không cam kết an toàn nếu mở bằng spreadsheet tự suy kiểu.
- Nếu file có thể được người dùng tải rồi mở bằng Excel, cung cấp **export khác dành cho spreadsheet** hoặc lựa chọn XLSX typed text.

### 4.2. CSV dành cho spreadsheet

Mục tiêu là bảo vệ người mở file khỏi việc text bị diễn giải thành formula. Vì CSV không chứa cell types, ứng dụng có thể cần:

- **Neutralize/escape giá trị text có nguy cơ** theo chính sách phù hợp spreadsheet đích.
- Bao field bằng CSV quoting đúng thư viện.
- Giải thích dữ liệu hiển thị/canonical value có thể khác nếu dùng prefix.
- Test mở–lưu–mở lại trên Excel/LibreOffice/Google Sheets hoặc môi trường chính thức được hỗ trợ.
- Không đưa công thức/format do client chọn vào cell source.

Đừng gộp API machine export và spreadsheet download vào cùng một chính sách mà không công bố những thay đổi dữ liệu có thể xảy ra.

### 4.3. XLSX thay cho CSV khi cần kiểm soát kiểu

XLSX là định dạng có metadata kiểu cell. Có thể ghi giá trị **như literal string** dù chuỗi bắt đầu bằng `=`, miễn là thư viện và chương trình mở tệp tôn trọng kiểu được ghi.

Điều này thường rõ ràng hơn cách “thêm một ký tự ở đầu CSV”. Tuy nhiên, phải kiểm soát thêm:

- Thư viện có **tự suy công thức** từ string khi gán giá trị không?
- Cell có được ghi với type string đúng trong file output không?
- Có hyperlink, external references, macro hoặc embedded object nào ngoài chính sách không?
- Test bằng ứng dụng spreadsheet đích; không mặc định mọi XLSX writer đều cư xử như nhau.

### 4.4. JSON, HTML và PDF

- **JSON/JSONL:** dùng serializer chuẩn, content type phù hợp, không ghép chuỗi JSON bằng tay. JSON string là dữ liệu; nhưng khi đưa vào HTML/JavaScript, cần bảo vệ **ngữ cảnh HTML/script riêng**.
- **HTML preview:** dùng HTML text/attribute encoding hoặc DOM `textContent`; không dùng `innerHTML` cho raw log/CSV fields.
- **PDF:** đưa text vào API tạo PDF có hỗ trợ text hoặc dùng HTML renderer đã sanitize/encode; bản thân PDF output không làm đầu vào an toàn cho một HTML template được dùng để sinh nó.

Đây là minh họa cùng một giá trị có thể đi vào các **interpreter/sink khác nhau** và cần cơ chế phù hợp.

## 5. Character encoding: UTF-8 không phải công cụ chống injection

**Character encoding** là cách biểu diễn Unicode thành bytes, khác với việc escape những ký tự có ý nghĩa cú pháp trong CSV, HTML hoặc formula engine.

### 5.1. Chọn charset rõ ràng

Với CSV/JSON hiện đại, UTF-8 thường phù hợp. Khi tạo file, cần:

- Xác định source strings ở dạng Unicode đã validate.
- Ghi bytes theo UTF-8 và dùng charset trong metadata khi phù hợp.
- Không convert tùy tiện giữa encoding gây mất ký tự.
- Với import/export nhiều locale, test tên tiếng Việt có dấu, emoji và những ký tự ngoài ASCII.
- Chỉ dùng **UTF-8 BOM** nếu tương thích với ứng dụng mục tiêu yêu cầu; BOM không tự loại bỏ công thức hoặc bảo vệ CSV structure.

### 5.2. Một ký tự có thể có nhiều biểu diễn

Một tên có dấu có thể có dạng Unicode **composed** hoặc **decomposed**. Canonicalization có thể hữu ích cho so sánh/dedup, nhưng:

- Không normalize âm thầm khi export nếu hợp đồng cần giữ nguyên dữ liệu.
- Không gọi Unicode normalization là công cụ chống formula injection tổng quát.
- Nếu domain yêu cầu chuẩn hóa, thực hiện tại ranh giới được xác định rồi dùng **output protection theo sink**.

### 5.3. CSV newline và quy ước record

CSV thường dùng CRLF cho record separator theo dialect tương thích RFC 4180. Một field chứa newline bên trong phải được **quote**, nếu không có thể tách thành record giả.

```csv
"ticket_id","message"
"t-001","Dòng đầu
Dòng thứ hai"
```

Đó có thể là **một record hợp lệ có field nhiều dòng** theo CSV reader đúng chuẩn. Nhưng nếu file được xem bằng công cụ line-based đơn giản, nó có thể hiện ra nhiều dòng vật lý. Vì vậy cần phân biệt:

- **CSV structural correctness**: parser CSV hiểu đúng số record/field.
- **Line-oriented log correctness**: một record log cần được serialize thành một dòng vật lý (ví dụ JSON Lines với newline được escape trong JSON string).
- **Spreadsheet interpretation**: sau parse CSV, nội dung cell có thể tiếp tục bị kiểm tra công thức.

Không sửa bằng cách xóa hết newline trong mọi dữ liệu nếu nghiệp vụ cần giữ nguyên; lựa chọn normalization/redaction phải là policy có chủ đích.


## 6. Python: xuất CSV đúng cấu trúc bằng thư viện chuẩn

Trong Python, module `csv` thực hiện quoting, escaping và phân cách record theo một dialect đã chọn. Không nên tự ghép các field thành `",".join(values)` vì dữ liệu có thể chứa dấu phẩy, quote hoặc newline.

### 6.1. Export CSV giữ nguyên data cho máy đọc

```python
import csv
import io
from dataclasses import dataclass

@dataclass(frozen=True)
class TicketRow:
    ticket_id: str
    subject: str
    owner_name: str
    amount_cents: int

HEADERS = ("ticket_id", "subject", "owner_name", "amount_cents")

def machine_csv(rows: list[TicketRow]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(
        out,
        delimiter=",",
        quotechar='"',
        quoting=csv.QUOTE_ALL,
        lineterminator="\r\n",
    )
    writer.writerow(HEADERS)

    for row in rows:
        # Dữ liệu đã được validate và xác minh quyền ở service.
        writer.writerow([
            row.ticket_id,
            row.subject,
            row.owner_name,
            str(row.amount_cents),
        ])

    return out.getvalue()
```

Với `csv.QUOTE_ALL`, cả header và value đều được quote; dấu quote bên trong được nhân đôi theo cách writer triển khai. Một field `"Anh, Bình"` không bị tách thành hai cột. `\r\n` được dùng làm record separator; newline bên trong field vẫn được giữ khi có quoting.

**Điều mà mẫu trên không bảo đảm:** nếu `row.subject` bắt đầu bằng `=`, một spreadsheet có thể tự coi đó là công thức khi mở file. Mẫu phù hợp khi **hợp đồng machine import cần giữ nguyên text**, và người nhận không dùng spreadsheet ở chế độ tự động coi dữ liệu là lệnh.

### 6.2. Viết bytes UTF-8 và newline đúng

Nếu ghi ra file bằng `open`, dùng `newline=""` để module `csv` tự xử lý kết thúc dòng:

```python
with open(
    "machine-export.csv",
    "w",
    encoding="utf-8",
    newline="",
) as f:
    writer = csv.writer(
        f, quoting=csv.QUOTE_ALL, lineterminator="\r\n"
    )
    writer.writerow(HEADERS)
    # writer.writerow(...) cho từng record được phép xuất
```

Trong ứng dụng web, nên stream qua response writer/file-like object được framework hỗ trợ; không cần dựng toàn bộ file khổng lồ trong memory như `StringIO`. Nhưng streaming vẫn phải xử lý backpressure, hủy request, quota và authorization.

### 6.3. Quoting không thay type/validation

`csv.writer` nhận nhiều kiểu và thường sẽ chuyển sang string. Không nên truyền trực tiếp một ORM entity hoặc object phức tạp khiến dữ liệu bí mật bị xuất qua `__str__`. Hãy dựng các field export rõ ràng.

Đặc biệt, không nên coi string `"000123"` là numeric nếu đó là mã định danh có số 0 đầu. Spreadsheet có thể tự đổi `000123` thành số `123`; đây là **data-integrity issue** ngay cả khi không có công thức. Nếu ID cần giữ nguyên, dùng text-typed XLSX hoặc chính sách import xác định.

## 7. Spreadsheet-safe CSV: neutralize giá trị text có nguy cơ

Vì CSV không mang cell type, một chiến lược ứng dụng thường cân nhắc là **đánh dấu các string nguy cơ formula thành text** bằng cách thêm một ký tự prefix như **single quote (apostrophe)** trước khi đưa qua CSV writer.

Ví dụ về biến đổi dữ liệu có chủ đích:

```text
Giá trị gốc:           =1+1
Giá trị đưa vào CSV:   '=1+1
Giá trị gốc:           Mai
Giá trị đưa vào CSV:   Mai
```

**Cảnh báo:** prefix `'` là **quy ước ứng dụng bảng tính**, không phải một cơ chế được CSV chuẩn hóa để tuyên bố “mọi spreadsheet đều an toàn”. Có ứng dụng/import mode giữ nguyên apostrophe như dữ liệu, có ứng dụng dùng làm dấu text, và hành vi khi lưu–mở lại có thể khác. Phải kiểm thử trên các ứng dụng/vòng đời mà sản phẩm chính thức hỗ trợ. Nếu cần bảo đảm rõ kiểu string, nên cân nhắc **XLSX typed text**.

### 7.1. Hàm neutralize minh họa

```python
import csv
import io

FORMULA_PREFIXES = ("=", "+", "-", "@")

# Các ký tự mở đầu cần đưa vào thử nghiệm/policy.
# Không giả định mọi spreadsheet trim toàn bộ nhóm này.
LEADING_IGNORABLES = " \t\r\n\v\f\u200b\ufeff"

def spreadsheet_text(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Expected text field")

    # Có thể quyết định reject/giới hạn control chars ở schema.
    probe = value.lstrip(LEADING_IGNORABLES)

    if probe.startswith(FORMULA_PREFIXES):
        # Một lớp bảo vệ theo spreadsheet, không phải CSV escaping.
        return "'" + value

    return value

def spreadsheet_csv(rows: list[TicketRow]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(
        out,
        quoting=csv.QUOTE_ALL,
        delimiter=",",
        quotechar='"',
        lineterminator="\r\n",
    )
    writer.writerow(HEADERS)

    for row in rows:
        writer.writerow([
            spreadsheet_text(row.ticket_id),
            spreadsheet_text(row.subject),
            spreadsheet_text(row.owner_name),
            str(row.amount_cents),  # validated integer field
        ])

    return out.getvalue()
```

**Phân tích từng lớp:**

1. `spreadsheet_text` chỉ áp dụng cho các **text field chưa tin cậy** được phép đi vào spreadsheet.
2. `lstrip` ở đây chỉ dùng để **kiểm tra dấu hiệu rủi ro**, không xóa whitespace khỏi dữ liệu xuất. Tuy nhiên, các ký tự mở đầu này chỉ là một tập test/policy minh họa, **không bảo đảm phát hiện mọi chuỗi bị spreadsheet tự chuẩn hóa**.
3. Nếu chuỗi có nguy cơ, hàm thêm `'` vào đầu **giá trị**. Nó thay đổi bytes/ngữ nghĩa dữ liệu, nên không nên dùng để xuất machine-readable canonical data khi phải giữ nguyên.
4. `csv.writer` vẫn phải quote/escape **sau** bước neutralize để bảo toàn hàng/cột.
5. `amount_cents` chỉ xuất như number-like string vì schema đảm bảo nó là **integer do backend kiểm tra**. Nếu một trường có thể mang raw string và bắt đầu bằng `-`, không tự đưa nó vào luồng số chỉ vì có ký tự dấu trừ.
6. Hàm không ngăn application tái xử lý `'`, tự trim prefix, hoặc nhập lại file theo dialect khác. Cần test save/reopen và import mode thực tế.

### 7.2. Không coi danh sách prefix là đầy đủ

Spreadsheet/CSV import có các khác biệt theo:

- Version và settings của Excel/LibreOffice/Google Sheets.
- Locale, delimiter, character encoding, date/number detection.
- Ký tự mở đầu như tab, CR, LF, khoảng trắng, ký tự Unicode vô hình.
- Hành vi giữ/xóa một leading apostrophe.
- Cách người dùng mở file trực tiếp, import wizard hoặc copy/paste.
- Việc export lại, save-as CSV, sửa ô rồi mở lần nữa.

**Không nên đặt tên hàm `guaranteed_safe_excel` hoặc `sanitize_all` cho một heuristic**. Đặt tên phản ánh phạm vi, ghi policy, và ưu tiên một định dạng có cell type rõ nếu assurance cao là yêu cầu.

### 7.3. Có nên prefix mọi string?

Một hệ thống có thể chọn thêm prefix vào **mọi text field**, không chỉ string bắt đầu bằng các ký tự rủi ro, để giảm sai sót do detection heuristic. Nhưng điều đó:

- Làm thay đổi toàn bộ các giá trị CSV so với dữ liệu gốc.
- Có thể làm người dùng thấy dấu apostrophe tùy spreadsheet.
- Có thể ảnh hưởng dữ liệu khi file được import trở lại hệ thống.
- Vẫn cần test cách xử lý prefix trên spreadsheet đích.

Đây là quyết định **hợp đồng xuất dữ liệu**, không có một câu trả lời chung. Nếu cần giữ nguyên string và bảo vệ bằng type, **XLSX explicit text cells** thường dễ review hơn.

### 7.4. Giá trị bắt đầu bằng `-` có thể là số âm hợp lệ

Một amount như `-123` có thể là số âm hợp pháp, trong khi một text field bắt đầu bằng `-` lại nằm trong nhóm cần kiểm tra công thức. Không nên prefix mọi giá trị từ mọi cột chỉ vì `str(value).startswith("-")`.

Tách đường xử lý:

- **Number/date/boolean:** validate thành kiểu miền giá trị ở backend; xuất theo kiểu tương ứng hoặc ghi XLSX với number/date cell type.
- **Text chưa tin cậy:** đi qua spreadsheet text policy.
- **ID với số 0 đầu:** luôn là text, không để spreadsheet tự suy thành số.
- **Giá trị do admin viết nhưng chứa công thức thực sự:** chỉ chấp nhận trong tính năng riêng được cấp quyền, không thông qua free-text field.

### 7.5. Không thể bảo đảm an toàn bằng việc thêm dấu tab tùy tiện

Một số tài liệu thực hành đề cập prefix tab để làm spreadsheet coi cell là text, nhưng tab cũng là **delimiter trong TSV** và có cách diễn giải khác giữa các spreadsheet. Không áp dụng công thức “thêm tab là đủ” cho mọi CSV/TSV, cũng không dùng nó để thay quoting và schema validation.

**Lưu ý về save/reopen:** có client nhập giá trị text an toàn lúc đầu nhưng khi người dùng sửa ô, lưu CSV hoặc nhập lại bằng chế độ khác thì đặc tính dữ liệu có thể thay đổi. Nếu nguy cơ bảo mật đáng kể, hãy sử dụng phương án giảm phụ thuộc auto-detect như **XLSX typed text**, cùng kiểm thử ứng dụng đích.

## 8. Excel/XLSX: ghi cell text đúng kiểu, không vô tình tạo formula

Định dạng XLSX cho phép phân biệt ô text, number, boolean, date và formula. Đây là ưu điểm khi export các giá trị chứa ký tự formula-like mà vẫn cần giữ nguyên giá trị gốc.

### 8.1. Python `openpyxl`: chuỗi phải là string cell

Ví dụ **tạo báo cáo không có công thức được nhập từ user**:

```python
from openpyxl import Workbook

def build_ticket_workbook(rows: list[TicketRow]) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Tickets"

    ws.append(["ticket_id", "subject", "owner_name", "amount_cents"])

    for row in rows:
        index = ws.max_row + 1

        # Viết text dù giá trị bắt đầu bằng "=".
        for column, value in enumerate(
            (row.ticket_id, row.subject, row.owner_name), start=1
        ):
            cell = ws.cell(row=index, column=column)
            cell.value = value
            cell.data_type = "s"  # explicit string, not formula

        amount = ws.cell(row=index, column=4)
        amount.value = row.amount_cents  # integer already validated

    return wb

# Chỉ lưu output đã xác minh quyền/có quotas.
# wb = build_ticket_workbook(authorized_rows)
# wb.save("/approved/export/tickets.xlsx")
```

**Điểm quan trọng:** nhiều spreadsheet libraries có logic tự suy formula khi gán string bắt đầu bằng `=`. Nếu không kiểm soát kiểu cell, `cell.value = "=1+1"` có thể trở thành **formula cell**. Ví dụ gán `cell.data_type = "s"` **sau khi gán value** để yêu cầu openpyxl ghi literal string; behavior cần được xác minh trên đúng phiên bản thư viện và file output thực.

Không cho caller gửi workbook formula, hyperlink hoặc external link tùy ý vào một ô text. Cũng không nên gán `data_type = "s"` cho number field chỉ để “cho an toàn” vì sẽ làm sai kiểu dữ liệu.

### 8.2. Test file XLSX thật sau khi ghi

```python
from io import BytesIO
from openpyxl import load_workbook

row = TicketRow(
    ticket_id="000123",
    subject="=1+1",
    owner_name="Mai",
    amount_cents=20000,
)

wb = build_ticket_workbook([row])
buffer = BytesIO()
wb.save(buffer)
buffer.seek(0)

loaded = load_workbook(buffer, data_only=False)
ws = loaded.active

assert ws["A2"].value == "000123"
assert ws["A2"].data_type == "s"
assert ws["B2"].value == "=1+1"
assert ws["B2"].data_type == "s"
assert ws["D2"].value == 20000
assert ws["D2"].data_type == "n"
```

Kiểm thử này xác minh **file được tạo ra và đọc lại qua thư viện** có kiểu dữ liệu phù hợp. Nó vẫn nên được bổ sung bằng kiểm thử mở file trong spreadsheet thực tế, đặc biệt nếu sản phẩm hỗ trợ nhiều client hoặc một pipeline sau đó chuyển đổi XLSX ↔ CSV.

### 8.3. Không nhầm formula và hyperlink/external link

Ngay cả với text cell, một ứng dụng bảng tính có thể tự động phát hiện URL và hiển thị dạng link theo behavior của client. Vì vậy export cần quy định riêng:

- Có được tạo hyperlink object không?
- Chỉ cho URL scheme/host nào?
- Có cho workbook external references, data connections, macros hoặc embedded objects không?
- Có cho user thay đổi template workbook hoặc sheet name không?

Một ô string được đặt đúng type giải quyết **formula interpretation** tại điểm ghi, không phải policy tổng quát về mọi tính năng của XLSX/Office.


## 9. TypeScript/Node.js: tạo CSV theo pipeline đã định nghĩa

Trong Node.js, nên ưu tiên thư viện CSV writer được duy trì và hỗ trợ delimiter/quoting theo dialect yêu cầu. Ví dụ dưới đây **tự biểu diễn quy tắc quoting tối thiểu để giải thích**, không thay lời khuyên dùng thư viện đã được kiểm thử trong sản phẩm lớn.

### 9.1. Tách field validation, spreadsheet policy và CSV quoting

```ts
type TicketExportRow = {
  ticketId: string;
  subject: string;
  ownerName: string;
  amountCents: number;
};

const HEADERS = [
  "ticket_id",
  "subject",
  "owner_name",
  "amount_cents",
] as const;

function spreadsheetText(value: string): string {
  // Những ký tự mở đầu cần xét theo threat model;
  // phải kiểm thử trên ứng dụng spreadsheet mục tiêu.
  const probe = value.replace(/^[ \t\r\n\v\f\u200B\uFEFF]+/u, "");
  if (/^[=+\-@]/u.test(probe)) {
    return "'" + value;
  }
  return value;
}

function csvField(value: string): string {
  // RFC-style quoted field: double quote bên trong field.
  return '"' + value.replaceAll('"', '""') + '"';
}

function exportSpreadsheetCsv(rows: TicketExportRow[]): string {
  const records: string[][] = [[...HEADERS]];

  for (const row of rows) {
    if (!Number.isSafeInteger(row.amountCents) ||
        row.amountCents < 0 ||
        row.amountCents > 1_000_000_000) {
      throw new Error("Invalid amount");
    }
    if (typeof row.ticketId !== "string" ||
        typeof row.subject !== "string" ||
        typeof row.ownerName !== "string") {
      throw new Error("Invalid row");
    }

    records.push([
      spreadsheetText(row.ticketId),
      spreadsheetText(row.subject),
      spreadsheetText(row.ownerName),
      String(row.amountCents),
    ]);
  }

  return records
    .map((record) => record.map(csvField).join(","))
    .join("\r\n") + "\r\n";
}
```

Điều quan trọng trong ví dụ:

- **HEADERS cố định** và số cột cố định; không đưa key bất kỳ từ một object client vào vị trí tiêu đề cột.
- Number được validate bằng kiểu Number và miền nghiệp vụ; không lấy raw string từ request đưa vào cột số.
- Text được xử lý qua **spreadsheet-specific policy** trước khi quote.
- Quoting nhân đôi mọi `"`; dấu phẩy/newline trong text không làm lệch record khi được parse bằng CSV reader phù hợp.
- Cần bổ sung giới hạn **số hàng, độ dài mỗi field, tổng bytes, timeout** và cơ chế streaming phù hợp nếu xuất nhiều dữ liệu.
- `spreadsheetText` **không có nghĩa là mọi spreadsheet sẽ giữ an toàn sau save/reopen**; cần kiểm thử client đích.

### 9.2. HTTP headers khi tải CSV

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="tickets.csv"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Các headers trên chỉ là **mẫu cho một file chứa dữ liệu riêng tư**; policy cache/retention và content-disposition có thể khác theo sản phẩm.

**Lưu ý bảo mật:**

- `filename` nên được server kiểm soát hoặc sanitize theo quy tắc HTTP header nếu có động. Không chèn raw user input với newline/CR vào response header.
- `attachment` giúp trình duyệt tải file thay vì cố hiển thị inline, nhưng **không vô hiệu hóa công thức khi file được mở bằng spreadsheet**.
- `nosniff` giảm nguy cơ browser đoán sai MIME type trong một số tình huống, không phải giải pháp CSV formula injection.
- Nội dung CSV phải được bảo vệ bởi authentication/authorization của endpoint hoặc signed download URL phù hợp, không chỉ ẩn nút tải trên frontend.

### 9.3. Vì sao không nên tự ghép string bằng dấu phẩy?

```js
// KHÔNG AN TOÀN về cấu trúc CSV:
const line = row.ticketId + "," + row.subject + "," + row.ownerName;
```

Nếu `row.subject` chứa dấu phẩy hoặc CR/LF, dòng xuất bị thay cấu trúc. Điều đó không chỉ làm sai dữ liệu mà còn có thể **chuyển một phần giá trị sang ô đầu của một field mới**, khiến công thức nằm đầu ô sau khi parse.

Luồng đúng: áp dụng **typed field policy**, sau đó **CSV quoting**, rồi encode bytes. Không dựa vào “đã kiểm tra ký tự đầu chuỗi raw” nhưng lại dùng CSV writer sai khiến cell boundaries bị phá.

### 9.4. Không để user chọn delimiter tùy ý

Một số môi trường dùng dấu chấm phẩy `;` hoặc tab thay dấu phẩy, tùy locale/dialect. Nếu cho client tự chọn delimiter:

- Parser nhận có thể hiểu field boundaries khác với policy.
- Một file dùng `;` có thể được Excel import theo một dialect khác.
- Header hoặc directive đặc biệt có thể ảnh hưởng auto-detection ở một số spreadsheet.

Chỉ hỗ trợ một **enum dialect được định nghĩa trước**, và test trên mỗi lựa chọn. Không cho request cung cấp raw delimiter hoặc quotechar mà mọi thành phần tiếp theo tự đoán.

### 9.5. CSV directive và metadata không chuẩn

Một số ứng dụng bảng tính nhận dạng dòng mở đầu kiểu `sep=,` như một chỉ dẫn chọn delimiter. Đây **không phải nội dung CSV chuẩn áp dụng chung**. Không đặt một dòng “directive” lấy từ user vào trước header; với export chuẩn, header và dialect phải thuộc server.

Nếu ứng dụng bắt buộc hỗ trợ một biến thể vendor-specific, cần định nghĩa nó rõ trong format contract và test máy đọc/bảng tính. Không để user-controlled first row thay đổi cách nhận file.

## 10. TSV và các biến thể phân tách bằng ký tự khác

**TSV (Tab-Separated Values)** dùng tab làm delimiter. Một số ứng dụng export TSV theo dạng rất đơn giản mà không hỗ trợ quoted multiline fields nhất quán.

Ví dụ:

```text
ticket_id<TAB>subject<TAB>owner
t-001<TAB>Mai<TAB>Lan
```

Chuỗi `<TAB>` trong ví dụ chỉ là ký hiệu minh họa tab, không phải cú pháp được chuẩn hóa của TSV. Nếu dữ liệu chứa một tab hoặc newline thực, một TSV naïve có thể tạo field/record mới.

### 10.1. Hai lớp nguy cơ độc lập

1. **Structural injection:** tab/newline không được quote/escape làm lệch cột/dòng.
2. **Spreadsheet formula injection:** một cell sau khi parse bắt đầu bằng ký tự bị nhận diện như formula.

Không được cho rằng chỉ đổi `,` sang `\t` sẽ chữa CSV injection. Cũng không được dùng tab prefix như một kỹ thuật neutralization chung cho **tệp TSV**, vì tab chính là delimiter.

### 10.2. Chọn thư viện và dialect có hợp đồng

Nếu API cần TSV:

- Công bố rõ delimiter, cách quote/escape, newline và charset.
- Sử dụng writer/reader tương thích với chính dialect đó.
- Nếu không có quy tắc quote đáng tin, định nghĩa policy reject/encode tab và newline trong field.
- Test round-trip với dữ liệu chứa tab, CR/LF, quote và Unicode.
- Nếu TSV được mở trong spreadsheet, áp dụng **formula policy riêng** sau khi đã định nghĩa cell boundaries.

Không gọi một file `.tsv` là “safe CSV” chỉ vì một số ứng dụng ít tự nhận công thức hơn. Rủi ro phụ thuộc cách nhập/tự phát hiện của ứng dụng nhận.

## 11. Log export: phân biệt log forging và formula injection

Log có thể chứa dữ liệu từ client như IP do proxy cung cấp, URL path/query, user-agent, error message hoặc tên user. Nếu ứng dụng ghi log bằng cách nối raw text vào một dòng, ký tự `\r`/`\n` trong input có thể tạo **log forging**: một event bị trình bày thành nhiều dòng giống những event khác.

Khi sau đó người vận hành **xuất log ra CSV và mở Excel**, một field chứa chuỗi bắt đầu bằng `=` còn có thể tạo **CSV formula injection**. Đây là hai ranh giới riêng biệt.

### 11.1. Anti-pattern: ghi log dòng-thuần

```python
# KHÔNG NÊN: user_agent có thể chứa CR/LF.
logfile.write(
    timestamp + " " + user_id + " " + user_agent + "\n"
)
```

Nếu `user_agent` có newline, dữ liệu từ một request có thể được xem như một dòng log thứ hai. Một số log collectors hoặc dashboards còn diễn giải markup/ANSI sequences theo cách riêng.

### 11.2. Structured JSON Lines

```python
import json

def json_log_line(
    request_id: str,
    event_type: str,
    user_agent: str,
) -> str:
    event = {
        "requestId": request_id,
        "eventType": event_type,
        "userAgent": user_agent,
    }
    return json.dumps(
        event,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ) + "\n"
```

Khi một string chứa CR/LF, `json.dumps` biểu diễn chúng thành escape sequences nằm **bên trong JSON string**. Với log collector đọc JSONL đúng cách, mỗi lần gọi trả **một JSON record trên một dòng vật lý**.

**Giới hạn bảo đảm:**

- Cần xác minh logger/transport thật không tự chèn raw text trước hoặc sau JSON.
- Không log raw secret, session token, password hay toàn bộ request body; **redaction/data minimization** phải thực hiện trước serialization.
- Dữ liệu từ client vẫn là string chưa tin cậy sau khi log parser giải mã JSON, nên không gán thẳng vào `innerHTML` trong dashboard.
- Giới hạn field length, tổng event size và tần suất ghi để tránh log flooding.
- Nếu log provider tự chuyển `userAgent` thành search query, shell argument hoặc alert template source, tiếp tục áp dụng bảo vệ của **sink mới**.

### 11.3. Xuất JSONL log ra CSV

Giả sử dashboard cho phép chọn event rồi tải CSV. Pipeline nên là:

```mermaid
flowchart LR
    A["Request data"] --> B["Structured JSONL event"]
    B --> C["Authorized log query"]
    C --> D["Export DTO field projection"]
    D --> E["Spreadsheet text policy"]
    E --> F["CSV writer quoting"]
    F --> G["UTF-8 download"]
    G --> H["Spreadsheet import"]
```

Một `userAgent` an toàn để giữ làm **JSON string** chưa chắc an toàn để đưa thẳng vào **CSV cell**. Phải **neutralize tại bước export cho spreadsheet**, không giả định log đã được JSON-escape là công thức không thể chạy.

### 11.4. Không render log HTML trực tiếp

```js
// KHÔNG AN TOÀN khi logMessage bắt nguồn từ dữ liệu ngoài.
viewer.innerHTML = logMessage;

// Phù hợp khi chỉ cần hiển thị text.
viewer.textContent = logMessage;
```

Log viewer có thể dùng syntax highlighting hoặc rich formatting, nhưng nếu chuyển raw log text thành HTML, phải encode/sanitize đúng context và kiểm soát URL. Việc export một log thành CSV, HTML hoặc PDF cần **policy độc lập cho từng định dạng**.

### 11.5. Control characters và ANSI sequences

Một số log/terminal viewers diễn giải ANSI escape sequences hoặc control characters, làm nội dung hiển thị sai hoặc giả mạo màu/trạng thái. Structured logging và UI cần:

- Không để raw control characters điều khiển terminal trình bày log.
- Escape/hiển thị ký tự điều khiển dạng có thể đọc khi cần.
- Giới hạn length, số event/giây và không log raw binary bytes.
- Không biến log message thành command/HTML/template source.

Không nên xóa âm thầm mọi ký tự điều khiển khỏi dữ liệu nghiệp vụ nếu hệ thống cần giữ nguyên; nhưng tại **log presentation sink**, việc escape control chars theo policy là biện pháp thích hợp.


## 12. Export HTML, JSON và PDF: output encoding theo ngữ cảnh đích

Có những ứng dụng cho người dùng tải cùng một báo cáo dưới nhiều định dạng: CSV, XLSX, JSON, HTML, PDF hoặc email. Việc dữ liệu đã được neutralize cho CSV **không chứng minh** chúng an toàn ở các sink khác.

### 12.1. HTML export/preview

Ví dụ tên người gửi trong báo cáo HTML:

```html
<p>Người gửi: {{ owner_name }}</p>
```

Nếu dùng một template engine có **HTML autoescape** bật đúng cho text node, `owner_name` sẽ được xử lý như text, không tạo element hoặc event-handler attribute mới.

Trong Python, nếu sinh HTML theo cách programmatic, dùng `html.escape` cho **text/attribute value được quote** theo đúng ngữ cảnh:

```python
from html import escape

def render_name_as_html_text(name: str) -> str:
    if not isinstance(name, str):
        raise TypeError("Expected name")
    return "<p>Người gửi: " + escape(name, quote=True) + "</p>"
```

Cách này không thể được tái sử dụng nguyên xi khi value đặt vào:

- Nội dung JavaScript inline.
- URL scheme hoặc path/query fragment.
- CSS source.
- HTML attribute name hoặc event handler.
- Một template engine có source do client điều khiển.

Đừng ghép HTML `onclick="..."` từ giá trị CSV/log vì **HTML attribute parsing và JavaScript parsing là hai ranh giới khác nhau**. Với UI tương tác, hãy đặt JavaScript cố định và dùng `addEventListener`.

### 12.2. HTML table export với nhiều field

```python
from html import escape

def html_cell(value: str) -> str:
    return "<td>" + escape(value, quote=True) + "</td>"

def html_row(ticket_id: str, subject: str) -> str:
    return "<tr>" + html_cell(ticket_id) + html_cell(subject) + "</tr>"
```

Ở đây names và text được **escape khi xuất vào HTML**. Nếu bảng HTML có link động, URL phải được validate/encode riêng, không chỉ HTML-escape. Nếu file HTML được mở ở một origin có quyền, nguy cơ XSS có thể ảnh hưởng dữ liệu/tài nguyên cùng origin. Tùy sản phẩm, nên trả file dưới dạng download và có chính sách sandbox/origin phù hợp khi hiển thị bản preview.

### 12.3. JSON và JSON Lines

JSON exporter nên dùng serializer của runtime:

```python
import json

def json_export(rows: list[TicketRow]) -> str:
    data = [
        {
            "ticketId": row.ticket_id,
            "subject": row.subject,
            "ownerName": row.owner_name,
            "amountCents": row.amount_cents,
        }
        for row in rows
    ]
    return json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False,
    )
```

Các chuỗi bắt đầu bằng `=` trong JSON vẫn là string, không tự thực thi trong JSON parser bình thường. **Nhưng nếu hệ thống tiếp nhận JSON rồi ghi thành CSV/XLSX/HTML**, phải áp dụng export policy tương ứng ở bước sau.

Nếu **nhúng JSON vào HTML** `<script>` hoặc data island, `json.dumps`/`JSON.stringify` đơn lẻ không tự bảo đảm an toàn với HTML parser khi dữ liệu có `</script>`. Cần HTML-safe JSON serialization (ví dụ escape `<` thành `\u003c` trong source JSON hoặc dùng helper template chuyên dụng), rồi đọc bằng `JSON.parse` chứ không `eval`.

### 12.4. PDF report

PDF có thể được tạo trực tiếp từ text/drawing API hoặc bằng cách render HTML:

- Nếu dùng text API của PDF writer, **không biến user data thành lệnh PDF/JS tùy ý**, không tạo attachment hoặc action tự động từ data.
- Nếu dùng HTML-to-PDF engine, **HTML escaping, URL/resource loading, JavaScript execution và network/file access** của renderer cần policy riêng.
- Chỉ dùng template PDF/HTML đã được phát hành, không cho client sửa source template hoặc gọi OS command với raw filename.
- Không nhúng secret hoặc dữ liệu ngoài quyền chỉ vì PDF “không tương tác như web”.

Một report chỉ chứa text có thể dùng API vẽ text và font encoding phù hợp; nếu rich HTML là chức năng, cần sanitizer và giới hạn network/file resources trên renderer.

### 12.5. Export email

Trong email:

- Plain text body: không có HTML parser trong body text, nhưng có thể có **header injection** nếu ghép `To`/`Subject` với CR/LF bằng raw string.
- HTML body: encode theo HTML context và kiểm soát URL.
- CSV/XLSX attachment: vẫn cần formula policy cho người mở file.
- Không dùng user field làm template source, shell command hoặc filename header chưa kiểm tra.

Không nên gọi một `escapeEmail` chung rồi cho rằng tất cả các lớp trên được bảo vệ.

## 13. Thứ tự các bước bảo vệ và lỗi “escape sai tầng”

Một pipeline export có thể có các bước:

```text
Input / dữ liệu đã lưu
  -> Parse + type/schema validation
  -> Authentication + tenant/object authorization
  -> Field projection / DTO + data minimization
  -> Xác định format và các field typed
  -> Escape/neutralize theo sink cuối cùng
  -> Serialize theo định dạng (CSV writer / XLSX writer / JSON...)
  -> Encode bytes + MIME/Content-Disposition
  -> Trả cho người nhận đã được phép
```

### 13.1. Đừng double encode không chủ đích

Ví dụ, một string `A&B` đem HTML-escape rồi mới đưa vào CSV có thể trở thành `A&amp;B` trong spreadsheet. Việc này **làm thay đổi dữ liệu** mà không tạo bảo đảm formula safety.

Tương tự, nếu thêm prefix apostrophe cho CSV rồi lưu giá trị đã prefix ngược vào database, những export sau có thể lặp prefix hoặc làm sai business data.

**Thiết kế nên lưu canonical data** và thực hiện biến đổi export trên bản sao/view model ở đúng ranh giới. Đừng xem một field `alreadyEscaped` là trusted nếu nó được dùng ở format khác.

### 13.2. Vấn đề khi neutralize quá muộn

Nếu code ghi CSV record bằng phép nối chuỗi trước khi quote/escape, các delimiter hoặc newline có thể đã tạo **cell mới** trong bytes. Chỉ neutralize string trước đó mà để người dùng thay ranh giới cell vẫn có thể khiến một fragment bắt đầu bằng `=` xuất hiện ở vị trí đầu cell.

Vì vậy:

1. Parse/validate từng **field có schema**.
2. Áp dụng **formula policy trên từng giá trị cell** đối với spreadsheet export.
3. Dùng **CSV writer** bảo toàn ranh giới cell và record.
4. Test file **sau khi parse bằng một CSV reader thật**, không chỉ test function neutralize.

### 13.3. Vấn đề khi neutralize quá sớm

Nếu nhập dữ liệu vào database rồi ngay lập tức thêm `'` để phòng CSV injection, dữ liệu canonical đã bị sửa. Một machine-data consumer có thể nhận thêm prefix không mong muốn, hoặc lập trình viên tìm cách “remove prefix” rồi vô tình đưa công thức vào CSV sau đó.

**Chính sách nên ở output boundary**, đặc biệt nếu hệ thống phục vụ nhiều định dạng.

### 13.4. Không xử lý structural injection bằng blacklist ký tự

Một vài chuỗi như dấu phẩy, dấu nháy kép hoặc newline **là dữ liệu hợp lệ** trong tên, mô tả và log. Xóa tất cả chúng để tránh CSV sai cấu trúc có thể làm mất thông tin mà vẫn không giải quyết chuyện spreadsheet có thể suy công thức.

Dùng parser/writer chuẩn cho cấu trúc. Chỉ từ chối các ký tự điều khiển hoặc kiểu input ngoài hợp đồng theo **schema đã định nghĩa**, không vì chúng “trông nguy hiểm”.

### 13.5. Spreadsheet auto-conversion làm sai dữ liệu dù không injection

Ví dụ những giá trị cần test:

```text
000123
2026-11-30
1E10
+84901234567
12/05
=1+1
```

Tùy spreadsheet/locale/import mode:

- `000123` có thể mất số 0 đầu.
- Chuỗi giống ngày có thể bị đổi thành date.
- `1E10` có thể bị đổi thành scientific numeric.
- Số điện thoại bắt đầu bằng `+` có thể bị suy như number/formula hoặc mất định dạng.
- `=1+1` có thể được hiểu là công thức.

Những vấn đề này là một phần của **export integrity**. Khi giá trị phải được giữ nguyên text, XLSX typed string hoặc cơ chế import text rõ ràng có thể phù hợp hơn CSV tự suy kiểu.

## 14. Authorization, data minimization và vòng đời tải file

Một export được encode hoàn hảo vẫn có thể vi phạm bảo mật nếu chứa dữ liệu ngoài quyền. Vì vậy quyền xuất dữ liệu là một lớp độc lập với CSV/HTML encoding.

### 14.1. Xác minh đúng actor và object

Ví dụ endpoint:

```text
GET /api/tickets/export?format=csv&status=open
```

Backend phải:

1. Xác thực user/session/token.
2. Xác định tenant từ identity đã xác minh.
3. Kiểm tra user có quyền **export** loại dữ liệu/field đó không.
4. Áp filter tại **database query có tenant scope**.
5. Chỉ lấy field được phép, tránh export raw entity với secret/ghi chú nội bộ.
6. Validate `format` như enum `csv`/`xlsx`/`json`, không cho chọn template path hoặc shell renderer tùy ý.
7. Dùng đúng encoder theo format và giới hạn kích thước.
8. Xác thực lại quyền khi tải file được tạo bất đồng bộ.

**Đừng xem download button bị ẩn** như một biện pháp ủy quyền. Người dùng có thể gọi endpoint trực tiếp hoặc sửa query parameters.

### 14.2. Export jobs bất đồng bộ

Với file lớn, service có thể tạo job rồi cung cấp một download URL. Cần quy định:

- Job thuộc user/tenant nào, dữ liệu của thời điểm nào.
- File artifact ở storage private, không phải public bucket mặc định.
- Link tải có thời hạn, giới hạn scope và quyền phù hợp.
- Khi user bị thu hồi quyền trước lúc tải, policy xử lý thế nào.
- File được dọn sau retention, không để tồn tại vĩnh viễn.
- Logs/metrics chỉ ghi metadata cần thiết, không log URL có secret/token.
- Thao tác tạo/tải export có rate limit và audit.

Không đặt raw CSV output ở URL query, browser logs hoặc exception text. CSV chứa PII vẫn là dữ liệu cần phân loại và bảo vệ dù đã trung hòa công thức.

### 14.3. Header filename injection

Một thiết kế nguy hiểm là dùng tên báo cáo do client nhập thẳng vào `Content-Disposition`:

```js
// KHÔNG NÊN: rawTitle có thể chứa ký tự điều khiển.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + rawTitle + '.csv"'
);
```

Một số HTTP libraries từ chối newline trong header, nhưng không nên dựa vào một library tự sửa mọi tên file/format. Dùng **tên file do server tạo**, hoặc encoder đúng `filename`/`filename*`, giới hạn độ dài/ký tự và test behavior của framework.

Dấu phân cách trong URL, HTTP header, file path và CSV field có **các quy tắc khác nhau**. Không dùng `csvField` để encode HTTP header.

## 15. Giới hạn tài nguyên: export không được gây DoS

Một bảng dữ liệu hàng triệu dòng có thể gây quá tải nếu service truy vấn tất cả và giữ toàn bộ CSV/XLSX trong memory trước khi gửi.

### 15.1. Các quota nên xem xét

| Tài nguyên | Biện pháp |
|---|---|
| Số hàng | Giới hạn hoặc export job nền theo chính sách. |
| Độ dài field | Schema bound, truncate có nhãn hoặc reject theo nghiệp vụ. |
| Tổng bytes | Stream có counting/quota và hủy khi vượt ngưỡng. |
| Database | Cursor/pagination nhất quán, tenant filter, timeout và index phù hợp. |
| Memory | Stream CSV, write-only XLSX khi thư viện hỗ trợ và typed cells được xác minh. |
| CPU | Quota render/serialization, giới hạn concurrency. |
| Disk | Storage quota, encrypted temp files khi cần, cleanup. |
| Network | Rate limits, backpressure, signed URL/caching policy. |
| Retry | Idempotent export jobs, không tự tạo vô hạn file trùng. |

Một CSV writer có thể serializes rất nhanh, nhưng việc truy vấn dữ liệu hoặc chuyển đổi ra XLSX/PDF vẫn tốn tài nguyên. Đừng tạo một quy trình export đồng bộ không giới hạn chỉ vì định dạng “đơn giản”.

### 15.2. Streaming không được bỏ kiểm tra cuối

Khi stream response, HTTP headers có thể đã được gửi trước lúc writer phát hiện một row lỗi. Khi đó service **không thể đổi status từ 200 sang 4xx** như khi chưa gửi response.

Nếu sản phẩm yêu cầu **file đầy đủ hoặc không có file**, cân nhắc:

- Validate schema/permissions trước khi stream.
- Tạo tệp tạm trong storage private, theo quota và job state.
- Chỉ phát download URL khi file đã được hoàn tất và kiểm tra.
- Sử dụng checksum, row count, completion marker hoặc manifest nếu protocol yêu cầu.
- Dọn tệp tạm và báo lỗi job nếu gặp lỗi giữa chừng.

Với streaming trực tiếp, hợp đồng phải mô tả xử lý partial download; không coi một file có dòng cuối bị cắt là export thành công.

### 15.3. Rủi ro import lại từ file export

Một số hệ thống cho phép tải CSV, sửa trong spreadsheet rồi import lại. Export encoding có thể **biến đổi dữ liệu** qua các bước:

1. File được mở như spreadsheet.
2. Spreadsheet suy kiểu hoặc công thức.
3. Người dùng sửa giá trị.
4. File được save-as CSV bằng một dialect/encoding khác.
5. API import đọc dữ liệu và có thể gặp formula-looking text hoặc delimiter khác.

**Không xem file tự export là trusted khi import lại.** Import vẫn phải validate schema, kiểm tra quyền, hạn chế file size và dùng parser CSV đúng dialect. Bất kỳ chuỗi công thức nào sau import vẫn là **text không tin cậy**, không được đưa vào những sink thực thi khác.


## 16. Ma trận kiểm thử Export encoding

Đánh giá export cần bao phủ **bytes được tạo, parser đọc lại, spreadsheet thực tế và luồng mở–lưu–mở lại**. Kiểm thử `csv.writer` một mình không chứng minh Excel sẽ không tự nhận công thức.

| Nhóm | Đầu vào hoặc tình huống | Kỳ vọng |
|---|---|---|
| Text bình thường | `Mai` | Đúng string và cell. |
| Dấu phẩy | `Anh, Bình` | Không tạo thêm cột. |
| Dấu nháy kép | `Nói "đã nhận"` | Quote được nhân đôi; parse lại đúng. |
| CR/LF trong text | Hai dòng bên trong một field | CSV reader vẫn nhận đúng số record/cell. |
| Formula dấu bằng | `=1+1` | Spreadsheet export được neutralize/typed text; machine export giữ nguyên. |
| Formula dấu cộng/trừ | `+1+1`, `-1+1` | Kiểm thử theo spreadsheet đích; không nhầm số âm typed. |
| Formula ký tự `@` | `@SUM(1,1)` | Đi qua spreadsheet text policy. |
| Whitespace trước công thức | Space, tab, CR, LF | Policy phát hiện theo threat model; test import modes. |
| Unicode vô hình | BOM/zero-width trước `=` | Không bỏ qua kiểm thử cách spreadsheet chuẩn hóa. |
| Delimiter cạnh formula | Comma/quote/newline sát chuỗi công thức | Không bị đẩy sang một ô khác. |
| ID có số 0 đầu | `000123` | Giữ nguyên như text nếu contract yêu cầu. |
| Số điện thoại | `+84901234567` | Giữ dạng text; không bị suy công thức/number. |
| Ngày giống text | `2026-11-30` | Không auto-convert nếu là string ID. |
| Unicode | `Đặng`, emoji | UTF-8 round-trip đúng. |
| Save/reopen | Mở rồi save-as CSV và mở lại | Không biến đổi ngoài dự kiến hoặc phát sinh công thức. |
| XLSX typed text | `=1+1` | Kiểu string chứ không phải formula. |
| XLSX typed number | `20000` | Kiểu numeric, đúng miền giá trị. |
| Log có CR/LF | User-agent chứa newline | JSONL vẫn là một event vật lý, không log forging. |
| Log giống công thức | Message bắt đầu `=` | Khi xuất CSV mở bảng tính phải áp policy riêng. |
| HTML preview | Text chứa markup | Không tạo element/event handler lạ. |
| JSON export | Text bắt đầu `=` | JSON string, không được eval downstream. |
| HTTP download | Tên báo cáo có CR/LF | Không gây header injection. |
| Cross-tenant | User A yêu cầu data B | Không có dữ liệu ngoài quyền. |
| Export quá lớn | Nhiều row/field dài | Quota/streaming/cleanup hoạt động. |
| Import lại | File sau khi dùng spreadsheet | Import vẫn validate schema/authorization. |

### 16.1. Unit test round-trip CSV bằng Python

Dùng `TicketRow`, `machine_csv` và `spreadsheet_csv` ở các mục trước:

```python
import csv
import io

rows = [
    TicketRow(
        ticket_id="000123",
        subject="=1+1",
        owner_name='Anh, Bình "B"',
        amount_cents=20000,
    ),
    TicketRow(
        ticket_id="t-002",
        subject="Dòng một\nDòng hai",
        owner_name="Đặng",
        amount_cents=30000,
    ),
]

raw = machine_csv(rows)
machine_records = list(csv.reader(io.StringIO(raw, newline="")))

assert len(machine_records) == 3
assert len(machine_records[1]) == 4
assert machine_records[1][0] == "000123"
assert machine_records[1][1] == "=1+1"
assert machine_records[1][2] == 'Anh, Bình "B"'
assert machine_records[2][1] == "Dòng một\nDòng hai"

sheet_data = spreadsheet_csv(rows)
sheet_records = list(csv.reader(io.StringIO(sheet_data, newline="")))

assert sheet_records[1][1] == "'=1+1"
assert sheet_records[1][2] == 'Anh, Bình "B"'
assert sheet_records[2][1] == "Dòng một\nDòng hai"
```

Test này chứng minh writer/reader giữ đúng CSV structure và policy đã thêm apostrophe vào text có nguy cơ. **Nó không chứng minh spreadsheet nào cũng không đánh giá công thức sau khi file được mở hoặc lưu lại.** Điều đó cần kiểm thử riêng bằng ứng dụng mục tiêu.

### 16.2. Unit test detection theo nhóm prefix

```python
def test_formula_prefixes():
    values = [
        "=1+1",
        "+1+1",
        "-1+1",
        "@SUM(1,1)",
        " =1+1",
        "\t=1+1",
        "\n=1+1",
        "\r=1+1",
        "\ufeff=1+1",
        "\u200b=1+1",
    ]
    for value in values:
        transformed = spreadsheet_text(value)
        assert transformed.startswith("'")
        assert transformed[1:] == value

def test_ordinary_text():
    for value in ("Mai", "A&B", "Anh, Bình", "", "Đặng"):
        assert spreadsheet_text(value) == value
```

Tập test trên là **mẫu kiểm tra heuristic**, không phải danh sách exhaustively covers mọi Unicode normalization, import mode và bảng tính.

### 16.3. Unit test một record JSON Lines

```python
import json

message = "Mozilla/5.0\nINFO fake-event"
line = json_log_line("req-001", "request", message)

assert line.count("\n") == 1
parsed = json.loads(line)
assert parsed["userAgent"] == message
assert parsed["requestId"] == "req-001"
```

Log vẫn cần data minimization, rate/size limit, viewer output encoding và chính sách riêng khi xuất CSV.

### 16.4. Integration test với spreadsheet thật

Trong môi trường được cấp phép, với dữ liệu **lành tính**:

1. Gọi API export bằng user/tenant có quyền.
2. Kiểm tra HTTP headers, row count, UTF-8 và file bytes.
3. Parse CSV bằng reader chuẩn, xác minh ranh giới các field/record.
4. Mở file bằng ứng dụng bảng tính và import mode được sản phẩm hỗ trợ.
5. Kiểm tra cell type/value, đặc biệt field `=1+1`, ID số 0 đầu và value giống ngày.
6. Save-as CSV hoặc edit/save theo workflow thực, sau đó **mở lại**.
7. Kiểm tra không xuất hiện công thức ngoài ý định, không mất dữ liệu không được phép.
8. Thử từng locale/phiên bản được hỗ trợ, không dựa vào một máy duy nhất.
9. Test XLSX qua `load_workbook(data_only=False)` và kiểm tra kiểu cell.
10. Kiểm tra quyền chéo tenant, field nhạy cảm, giới hạn tài nguyên và import lại.

**Không dùng payload có tác dụng gửi network, đọc file hoặc thực thi command để test trên máy thật của nhân viên.** Các chuỗi phép tính vô hại đủ để quan sát cơ chế formula detection; test bảo mật nâng cao cần môi trường cách ly, quyền kiểm thử và giới hạn rõ.

## 17. Tình huống thực hành: export ticket và log cho vận hành

Một hệ thống có ticket:

```json
{
  "ticketId": "000123",
  "title": "=1+1",
  "description": "Hẹn, chuyển tiếp\nnhờ kiểm tra",
  "ownerName": "Mai",
  "amountCents": 20000
}
```

`title` và `description` có nguồn gốc từ người gửi ticket. Bộ phận vận hành cần tải file bằng Excel; một service khác cần nhập CSV như **machine data**.

### 17.1. Giải pháp sai

```js
const csv = tickets.map(t =>
  [t.ticketId, t.title, t.description, t.ownerName].join(",")
).join("\n");
```

Nó có ít nhất bốn vấn đề:

1. `title` có thể bị spreadsheet hiểu là công thức.
2. `description` có dấu phẩy/newline làm lệch cấu trúc file.
3. Text chứa quote không được xử lý theo dialect.
4. Nếu query không lọc tenant và quyền field, file có thể chứa dữ liệu ngoài scope.

### 17.2. Hướng xử lý

```mermaid
flowchart TD
    A["GET /tickets/export?format=..."] --> B["Authn/Authz + tenant scope"]
    B --> C["Typed DTO và field projection"]
    C --> D{"Format"}
    D -->|"Machine CSV"| E["CSV writer giữ nguyên text"]
    D -->|"Spreadsheet CSV"| F["Formula policy + CSV writer"]
    D -->|"XLSX"| G["Explicit text/numeric cell types"]
    E --> H["File bytes + headers + quota"]
    F --> H
    G --> H
    H --> I["Download có quyền/audit"]
```

**Machine CSV** giữ title `=1+1` là string để hệ thống đọc bằng CSV parser; **Spreadsheet CSV** áp neutralization, đồng thời công bố có thể thêm ký tự prefix; **XLSX** dùng explicit text type để tránh tự coi user text là formula.

Nếu cần giữ nguyên `000123` trong bảng tính, XLSX typed text thường kiểm soát tốt hơn CSV nhập tự suy số. Tất cả phương án vẫn phải giới hạn quyền và dữ liệu.

### 17.3. Log của ticket có rủi ro riêng

Một log event có `userAgent` chứa newline sẽ được ghi dưới dạng **JSONL structured record**, không nối thành log text thô. Khi vận hành tải log ra bảng tính, mỗi giá trị message trở thành một cell CSV và cần spreadsheet policy.

Khi dashboard hiển thị log, dùng DOM `textContent` hoặc template HTML escaping; không dùng `innerHTML` cho raw log body. Nếu log chứa URL, cần thêm policy riêng trước khi tạo link.

### 17.4. Export file rồi import trở lại

Nếu file được sửa/lưu lại bằng spreadsheet, importer phải coi file như **nguồn không tin cậy mới**. Không được bỏ schema, quyền, CSV parser validation hoặc parameterized database writes vì file “xuất từ chính hệ thống”.

## 18. Bài tập tự đánh giá

### Bài A — Quoted CSV có ngăn công thức không?

```csv
"ticket","subject"
"t-1","=1+1"
```

**Đáp án:** CSV quoting làm rõ ranh giới field; sau parse, cell có giá trị `=1+1` và một spreadsheet có thể suy là công thức. Cần spreadsheet text policy hoặc XLSX typed cells. Không coi dấu quote bao quanh cell trong CSV là dấu quote của công thức.

### Bài B — Nên dùng một export cho máy đọc và cho Excel?

Một API có đối tác cần chính xác canonical string, đồng thời nhân viên dùng Excel.

**Đáp án:** nên có hai **hợp đồng xuất** hoặc format rõ ràng. Machine CSV giữ nguyên data theo CSV structure; spreadsheet download có formula neutralization và test compatibility, hoặc XLSX typed text. Prefix apostrophe có thể làm sai máy đọc nếu dùng chung một file.

### Bài C — Log JSONL có CR/LF

Một user-agent chứa newline được ghi bằng `json.dumps` thành một JSONL event. Nhân viên mở dashboard rồi tải CSV.

**Đáp án:** JSON Lines giúp ngăn giả mạo nhiều dòng vật lý trong log; dashboard vẫn cần HTML escaping; CSV spreadsheet export vẫn cần formula policy nếu cell bắt đầu ký tự nguy cơ. An toàn ở một bước không được kế thừa sang sink khác.

### Bài D — Số điện thoại và ID

Giá trị `+84901234567` hoặc `000123` là thông tin định danh, không phải công thức hoặc số để tính toán.

**Đáp án:** model chúng như text, giữ nguyên trong dữ liệu canonical. Khi mở bằng spreadsheet, cần giữ string type; XLSX explicit text thường thích hợp hơn CSV tự suy.

### Bài E — Export report từ tenant khác

CSV đã được quote và neutralize hoàn chỉnh, nhưng route cho phép query mọi tenant ID.

**Đáp án:** đây là lỗi authorization độc lập. Phải kiểm tra identity, tenant, export permission, object-level access và field projection trước serialization.

### Bài F — Spreadsheet mở được nhưng save/reopen phát sinh công thức

Một cơ chế prefix cho CSV có vẻ hiệu quả ở lần import đầu, nhưng khi người dùng lưu rồi mở lại, một số giá trị đổi kiểu.

**Đáp án:** policy chưa đáp ứng workflow thực. Cần tái kiểm thử trên ứng dụng/locale đích, có thể chuyển sang XLSX typed text hoặc quy trình import do hệ thống kiểm soát. Không khẳng định một prefix heuristic đảm bảo mọi vòng đời của CSV.


## 19. Checklist code review: Export encoding

### Dữ liệu, định dạng và quyền

- [ ] Đã xác định nguồn gốc từng field: request, database, webhook, CSV import, log hay service khác.
- [ ] Dữ liệu từ DB và log vẫn được coi là **chưa tin cậy đối với sink export mới**.
- [ ] Có schema validation: kiểu, độ dài, miền giá trị, enum và field projection.
- [ ] Export query có authentication, tenant scope, object-level authorization và export-specific permissions.
- [ ] Không serializes trực tiếp ORM entity, request hoặc object chứa secret.
- [ ] `format`, delimiter và template được chọn từ các lựa chọn server cho phép; không cho client điều khiển mã thực thi.

### CSV và bảng tính

- [ ] Đã phân biệt **CSV dùng máy đọc** với **CSV tải về để mở bằng spreadsheet**.
- [ ] CSV được ghi bằng writer chuẩn cho dialect; không tự ghép field bằng dấu phẩy/tab.
- [ ] Dấu quote, delimiter, newline và Unicode giữ đúng giá trị khi CSV reader parse lại.
- [ ] Giá trị text có nguy cơ formula được xử lý bằng **chính sách spreadsheet đích**, tách biệt với CSV quoting.
- [ ] Đã xem xét các ký tự `=`, `+`, `-`, `@` và whitespace/control characters trước công thức.
- [ ] Không tuyên bố prefix apostrophe/tab hoặc BOM bảo vệ mọi Excel/LibreOffice/Sheets.
- [ ] Có kiểm thử **open → save → reopen** trên ứng dụng/locale/import mode thực sự được hỗ trợ.
- [ ] Cột số và ngày có validation/kiểu riêng; không biến số âm hợp lệ thành string tùy tiện.
- [ ] ID số 0 đầu, số điện thoại và dữ liệu giống ngày được giữ là text nếu contract yêu cầu.
- [ ] Với XLSX, các text field có **explicit string cell type** và không bị auto-convert thành formula.
- [ ] Không cho raw input tạo formula, hyperlink, external reference, macro hoặc embedded object ngoài policy.
- [ ] Nếu hỗ trợ TSV hoặc CSV dialect vendor-specific, đã test delimiter/quote/newline theo từng dialect.

### Log, HTML, JSON và tài nguyên

- [ ] Log dùng structured serialization, tránh CR/LF forging trong log dòng-thuần.
- [ ] Log có redaction, field/size/rate limit và không ghi token/PII thừa.
- [ ] Export log sang CSV vẫn áp spreadsheet formula policy trên các text cells.
- [ ] Log viewer và HTML report dùng output encoding/DOM `textContent`; không parse raw message thành HTML.
- [ ] JSON/JSONL dùng serializer chuẩn, không được `eval` khi nhận; JSON trong `<script>` được HTML-safe-serialize.
- [ ] PDF/HTML renderer kiểm soát file/network resource loading và không chạy template source do user gửi.
- [ ] Header download `filename` được tạo/sanitize riêng, không lấy raw CR/LF từ request.
- [ ] Có row/byte/time/concurrency quotas; export streaming có backpressure và xử lý lỗi giữa chừng.
- [ ] File job lớn nằm trong storage private, có owner/tenant, download permission và retention/cleanup.
- [ ] Không đánh dấu export thành công nếu file bị cắt cụt hoặc job chưa hoàn tất.
- [ ] File đã export rồi import lại vẫn qua parser, schema validation, quyền và các sink protection như input mới.

### Kiểm thử và bảo trì

- [ ] Có unit test CSV structure, formula-like prefixes, Unicode/newline/quote và round-trip.
- [ ] Có test XLSX cell type, giá trị số/text và file save/load.
- [ ] Có integration test mở và lưu lại trên spreadsheet đích.
- [ ] Có test HTTP content type, disposition, private cache policy và quyền chéo tenant.
- [ ] Có test log forging, HTML output encoding, formula injection trong log export và quota.
- [ ] Những giới hạn của formula neutralization heuristic được **ghi rõ**, không coi nó là bảo vệ tuyệt đối.
- [ ] Khi dữ liệu đi tiếp vào SQL, LDAP, XPath, shell, template, HTML hoặc AI, bảo vệ theo **ngữ cảnh sink mới**.

## 20. Hướng dẫn chọn phương án export

| Nhu cầu | Phương án phù hợp | Điều phải xác minh |
|---|---|---|
| Dữ liệu cho máy đọc | CSV/JSON theo schema | CSV quoting, UTF-8, giữ canonical text, phân quyền. |
| Báo cáo mở trong bảng tính có user text | XLSX typed text hoặc spreadsheet-safe CSV | Formula policy, app versions, save/reopen. |
| ID hoặc số điện thoại cần giữ nguyên | XLSX string cell hoặc explicit text import | Không auto-convert số/ngày. |
| Log cho SIEM | JSONL/structured logging | Một event/một record, CR/LF escaped, redaction. |
| Log cho nhân viên mở Excel | Structured logs → authorized CSV/XLSX export | Formula neutralization/type, CSV quoting và quyền dữ liệu. |
| Trang xem trước HTML | HTML template autoescape/DOM text | HTML/URL contexts, XSS prevention. |
| PDF report | PDF text API hoặc renderer được harden | Không chạy raw HTML/JS và không truy cập resource ngoài. |
| File lớn | Export job có quota và private download | Cleanup, audit, backpressure và file completeness. |

Không có một phương án duy nhất phù hợp mọi định dạng. **CSV là định dạng trao đổi dữ liệu**, không có type metadata cho cell, nên hành vi **tự đoán công thức và kiểu dữ liệu của spreadsheet** phải được xem như một ranh giới riêng. **XLSX** có cell type rõ nhưng thư viện xuất vẫn cần được kiểm tra. **JSONL** thuận tiện cho log nhưng không tự bảo vệ bước HTML/CSV export sau đó.

## Ghi nhớ

**Export encoding là cách giữ dữ liệu chưa tin cậy không trở thành cú pháp được diễn giải ở đích nhận.** Với CSV phải làm đúng **quoting/escaping để bảo toàn cột–hàng**, đồng thời đánh giá riêng **formula injection khi file được mở bằng bảng tính**. Dấu nháy kép của CSV không tự biến một giá trị `=1+1` thành text an toàn cho mọi spreadsheet.

Hãy **phân biệt machine export và spreadsheet export**. Machine CSV có thể cần giữ nguyên string; spreadsheet CSV có thể phải áp một neutralization policy và kiểm thử trên từng ứng dụng, còn XLSX **explicit string cell types** thường giúp kiểm soát kiểu dữ liệu rõ hơn. Apostrophe, tab hay UTF-8 BOM **không phải bảo đảm phổ quát**; test cả vòng đời mở–lưu–mở lại.

Với log, structured serialization ngăn giả mạo dòng trong log viewer/collector đúng chuẩn, nhưng **khi chuyển log sang CSV/HTML cần áp lại biện pháp của sink mới**. Cuối cùng, authorization, data minimization, giới hạn tài nguyên và kiểm thử end-to-end độc lập với encoding: **một file export đúng cấu trúc không được khiến dữ liệu trở thành công thức, mã thực thi, nội dung ngoài quyền hoặc bị biến đổi ngoài ý định.**










