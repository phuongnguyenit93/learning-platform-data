# CSV formula injection: Khi dữ liệu xuất báo cáo bị bảng tính hiểu thành công thức

## 1. Vì sao xuất CSV cũng có thể dẫn đến injection?

CSV (*Comma-Separated Values*) thường được xem là định dạng dữ liệu đơn giản: một dòng là một bản ghi, các trường được ngăn bằng dấu phân cách, dấu nháy kép giúp chứa dấu phẩy hoặc xuống dòng trong một trường. Ứng dụng dùng CSV để xuất đơn hàng, khách hàng, báo cáo tài chính, audit logs, danh sách hỗ trợ và dữ liệu phân tích.

Tuy nhiên, **CSV không định nghĩa kiểu dữ liệu ô theo cách các định dạng bảng tính có kiểu làm được**. Khi một tệp CSV được mở trong phần mềm bảng tính, chương trình có thể **tự suy luận kiểu ô**, bao gồm việc diễn giải chuỗi bắt đầu bằng một số ký tự nhất định là **công thức**.

Ví dụ dữ liệu mà ứng dụng muốn ghi dưới dạng **văn bản nguyên vẹn**:

```text
=1+1
```

Một chương trình bảng tính có thể coi chuỗi này là **formula** và hiển thị kết quả tính toán thay vì chữ `=1+1`. Đây là một ví dụ vô hại để hiểu cơ chế, không phải payload tấn công.

Nếu người bên ngoài có thể ghi dữ liệu vào trường `customer_name`, `ticket_subject`, `product_title` hoặc `log_message`, rồi ứng dụng xuất trường đó ra CSV cho nhân viên mở trong Excel, LibreOffice Calc hoặc phần mềm tương tự, dữ liệu có thể **vượt ranh giới từ text sang công thức của spreadsheet**. Tùy ứng dụng, phiên bản, thiết lập bảo mật và quyền người dùng, công thức có thể ảnh hưởng nội dung hiển thị, liên kết ngoài, hành vi tương tác hoặc những khả năng khác.

**CSV formula injection** (còn gọi là **formula injection** hoặc **spreadsheet injection**) là lỗ hổng do **dữ liệu không đáng tin được spreadsheet interpreter diễn giải như cú pháp công thức**, trong khi ứng dụng xuất dữ liệu chỉ định nó là văn bản.

**Điều quan trọng nhất: CSV quoting đúng không đồng nghĩa chống formula injection.** Một trường CSV được bao trong dấu nháy kép vẫn có thể được phần mềm bảng tính diễn giải thành công thức khi nhập.

Bài thuộc chương **Log và CSV injection** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module giải thích những lỗ hổng xảy ra khi dữ liệu không tin cậy bị hiểu thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **cú pháp công thức spreadsheet khi xuất CSV**, đồng thời giải thích một luồng thường gặp: dữ liệu trong logs/DB/CSV exports được sử dụng lại ở một sink có ngữ nghĩa khác.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích sự khác nhau giữa **CSV syntax**, **spreadsheet cell type**, **formula evaluation** và **output encoding**.
2. Nhận diện nguồn dữ liệu dẫn tới CSV formula injection và giải thích cơ chế **second-order injection**.
3. Biết các nhóm ký tự thường cần kiểm tra như `=`, `+`, `-`, `@`, cùng whitespace và control characters; không xem chúng là danh sách đầy đủ cho mọi spreadsheet.
4. Phân biệt CSV escaping, tiền tố dấu nháy đơn, giới hạn field, cách xuất **XLSX text cell** và giới hạn riêng của từng biện pháp.
5. Lựa chọn chiến lược xuất phù hợp: CSV dành cho pipeline dữ liệu, CSV mở bằng spreadsheet hay XLSX có kiểu rõ ràng.
6. Viết mã xuất CSV với writer chuẩn, schema field, bảo vệ text và giới hạn tài nguyên.
7. Kiểm thử trên **phần mềm bảng tính đích**, gồm mở tệp, import, lưu lại và mở lại; phân biệt việc giữ nguyên dữ liệu với ngăn evaluation.
8. Kết hợp quyền truy cập, logging, formula policy, secret hygiene và giám sát mà không hứa một mẹo escape phổ quát.

## 2. CSV là gì, và nó không bảo đảm điều gì?

Một tệp CSV có thể có nội dung:

```csv
order_id,customer_name,amount
O-100,Lan,120000
O-101,Minh,150000
```

Theo quy ước CSV phổ biến, một field chứa dấu phẩy hoặc dấu xuống dòng có thể được bao bằng **double quotes**; dấu nháy kép nằm bên trong field được nhân đôi:

```csv
order_id,customer_name,notes
O-100,"Nguyễn, Lan","Ghi chú ""giao sớm"""
```

Một CSV writer như `csv.writer` của Python hoặc thư viện tương đương có thể xử lý quoting và delimiter theo dialect được chọn. Nhưng quy tắc CSV chủ yếu định nghĩa cách đọc **các trường văn bản**.

CSV **không thể tự cưỡng chế**:
- Một field phải mang kiểu **plain text** khi được mở bằng phần mềm bảng tính.
- Một field bắt đầu bằng `=` phải được hiển thị như chuỗi, không phải formula.
- Một field là số điện thoại phải giữ số 0 đầu.
- Một số dài phải giữ chính xác mọi chữ số.
- Một timestamp phải giữ nguyên timezone và format.
- Một ô có nội dung giống URL, công thức hoặc kiểu ngày phải được hiểu thế nào khi import.

Đây là những quyết định **của spreadsheet importer và cấu hình**. Vì vậy một dữ liệu đã được phân cột đúng sau CSV parsing vẫn có thể **thay đổi ngữ nghĩa ở bước suy luận kiểu ô**.

### 2.1. Hai tầng parsing độc lập

```mermaid
flowchart TD
    A["Input từ user, webhook, ticket, log, DB"] --> B["Backend chọn trường và dữ liệu"]
    B --> C["CSV writer: delimiter + quoting"]
    C --> D["Tệp CSV trên đĩa hoặc HTTP download"]
    D --> E["Spreadsheet CSV importer"]
    E --> F["Type inference: text / number / date / formula"]
    F --> G["Formula engine hoặc text cell"]
    G --> H["Người xem, workbook, linked data hoặc hệ thống ngoài"]
```

Một lập trình viên có thể đã làm đúng bước C nhưng bỏ sót bước F. Đây là **điểm nhạy cảm của CSV formula injection**.

## 3. Từ chuỗi dữ liệu sang biểu thức công thức

Ví dụ giả định một hệ thống hỗ trợ cho người dùng tạo tiêu đề ticket:

```text
title = "=1+1"
```

Backend lưu trường `title` an toàn vào database bằng prepared statement. Khi xuất:

```csv
ticket_id,title
T-42,=1+1
```

Phần mềm bảng tính có thể diễn giải ô thứ hai trên dòng dữ liệu là công thức. Việc dữ liệu được nhập từ một **database đáng tin cậy ở bước export** không xóa nguồn gốc ban đầu: **một chủ thể ít tin cậy đã quyết định nội dung chuỗi**.

Đây là dạng **stored/second-order injection**:

1. Dữ liệu được người dùng tạo ở thời điểm A.
2. Dữ liệu được lưu vào DB/log/queue qua một sink an toàn.
3. Một tác vụ xuất báo cáo đọc lại dữ liệu ở thời điểm B.
4. CSV được sinh đúng delimiter và quoting.
5. Nhân viên mở tệp trong spreadsheet ở thời điểm C.
6. Spreadsheet có thể đánh giá giá trị như formula.

**Sink quyết định cách bảo vệ.** SQL parameterization ở bước lưu chống SQL injection, nhưng không kiểm soát cách bảng tính hiểu các ô ở bước mở.

## 4. Những ký tự đầu ô thường phải xem xét

Các tài liệu phòng ngừa CSV formula injection thường nêu những **nhóm ký tự mở đầu đáng chú ý**:

- `=`: dấu mở đầu công thức phổ biến.
- `+`: có thể khiến spreadsheet hiểu một biểu thức hoặc dấu số.
- `-`: có thể là dấu số âm hoặc phần bắt đầu biểu thức theo chương trình import.
- `@`: có ý nghĩa công thức/implicit intersection trong một số hệ sinh thái spreadsheet.
- Tab, CR và LF: có thể ảnh hưởng parser hoặc làm sai điểm bắt đầu dữ liệu khi ghép CSV sai.
- Khoảng trắng và một số Unicode/control characters: có thể bị importer trim/normalize hoặc xử lý khác nhau, làm thay đổi ký tự đầu tiên được nhìn thấy.

**Đây là danh sách cảnh báo, không phải một regex bảo đảm an toàn cho mọi Excel/Calc/Google Sheets và mọi phiên bản.** Mỗi chương trình có cách import text, delimiters, locale, numbers và formulas khác nhau.

| Chuỗi ví dụ trong field | Ý nghĩa nghiệp vụ có thể có | Cần kiểm thử |
| --- | --- | --- |
| `=1+1` | Ghi chú chứa công thức ở dạng text | Có trở thành formula không? |
| `+1+1` | Mã nội bộ hoặc văn bản biểu thức | Có bị tính/diễn giải khác không? |
| `-10` | Số âm hợp lệ | Có giữ type numeric được mong muốn? |
| `-1+2` | Văn bản có biểu thức | Parser có coi như formula không? |
| `@SUM(1,2)` | Text mô tả cú pháp spreadsheet | Chương trình đích có ý nghĩa formula không? |
| `  =1+1` | Text bắt đầu bằng khoảng trắng | Importer có trim trước suy luận formula không? |
| `\t=1+1` | Text có tab đầu | Importer có bỏ tab hoặc tách trường không? |
| `\r\n=1+1` | Text chứa newline | CSV parser giữ trong ô hay tạo bản ghi/ô mới? |
| `+84123456789` | Số điện thoại có prefix `+` | Có bị đổi thành số, mất ký tự hoặc formula không? |
| `001234` | Mã có số 0 đầu | Có giữ nguyên text không? |

Một số chuỗi giống công thức có thể **không** được đánh giá thành công thức ở một chương trình cụ thể. Điều đó không làm chúng an toàn vĩnh viễn khi file được mở bằng một importer khác. Ngược lại, không phải mọi giá trị bắt đầu bằng `-` đều nguy hiểm: nhiều giá trị là số âm hợp lệ và cần được xuất thành **số có kiểu**.

### 4.1. Ô đầu tiên không phải là vị trí duy nhất có rủi ro

Input có thể nằm ở **bất kỳ cột nào**: tên, địa chỉ, mô tả, thông tin sản phẩm, số điện thoại hoặc ghi chú. Nếu CSV writer sai, dấu phẩy/dấu chấm phẩy/xuống dòng có thể **tách một field thành nhiều ô**, đưa chuỗi có ký tự mở đầu formula vào một cột mới.

Vì thế có hai câu hỏi độc lập:
1. CSV serialization có giữ đúng **số cột và giá trị trường** không?
2. Spreadsheet có hiểu trường đó là **plain text** hay **formula**?

Cần bảo vệ cả hai.

## 5. Phân biệt lỗi CSV delimiter injection với CSV formula injection

Nếu backend nối dữ liệu trực tiếp:

```python
# KHÔNG NÊN: tự ghép CSV.
line = order_id + "," + customer_name + "," + notes + "\n"
```

thì một `customer_name` chứa dấu phẩy hoặc xuống dòng có thể gây lệch cột/hàng. Việc này làm **CSV structure** bị sai, kể cả khi không có công thức.

Ví dụ một field:

```text
Nguyễn, Lan
```

cần được CSV writer đặt trong dấu nháy kép nếu dấu phẩy là delimiter. Tương tự, một field chứa dấu nháy kép cần escape đúng cú pháp CSV. **Không sửa vấn đề cấu trúc bằng cách tự thay dấu phẩy thành dấu cách** nếu nghiệp vụ cần giữ nguyên dữ liệu.

Sử dụng CSV writer:

```python
import csv
import io

buf = io.StringIO(newline="")
writer = csv.writer(buf, dialect="excel")
writer.writerow(["order_id", "customer_name", "notes"])
writer.writerow(["O-100", "Nguyễn, Lan", 'Ghi chú "giao sớm"'])

content = buf.getvalue()
```

Kết quả có cấu trúc CSV hợp lệ và có thể được parse lại thành đúng các trường. **Nhưng** nếu `notes` là `=1+1`, việc CSV writer quote hay không quote field **không tự gán ô loại text trong spreadsheet**.

### 5.1. “Bọc tất cả field bằng dấu nháy kép” chưa đủ

```csv
ticket_id,title
"T-42","=1+1"
```

Dấu nháy kép ở đây giúp CSV parser xác định **field boundaries**. Khi đưa vào bảng tính, nội dung cell có thể là `=1+1` sau khi CSV quoting được loại bỏ, nên công cụ có thể diễn giải nó thành formula.

Do vậy:
- **CSV quoting** bảo vệ cấu trúc CSV.
- **Spreadsheet text handling** bảo vệ kiểu ô khi import.
- **Authorization/data policy** bảo vệ quyền xem và xuất dữ liệu.

Không có một lớp nào thay thế hai lớp còn lại.

## 6. Hậu quả có thể xảy ra và giới hạn thực tế

Tác động phụ thuộc phần mềm bảng tính, phiên bản và các chính sách như Protected View, cảnh báo liên kết ngoài, chế độ mở, quyền macro hoặc network. Không thể khẳng định chỉ từ tên trường hoặc ký tự `=` rằng mã hệ điều hành sẽ được thực thi.

Các nhóm rủi ro có thể gồm:

### 6.1. Thay đổi dữ liệu hiển thị

Một công thức có thể làm nội dung ô được tính toán/thay đổi khi người nhận mong đợi một chuỗi nguyên vẹn. Điều này gây sai dữ liệu hiển thị, nhầm lẫn trong báo cáo hoặc ảnh hưởng thao tác xử lý tiếp.

### 6.2. Liên kết và tham chiếu dữ liệu ngoài

Một số spreadsheet hỗ trợ những công thức liên quan hyperlink, dữ liệu ngoài hoặc workbook references. Cách các tính năng này tương tác với mạng, cảnh báo và quyền truy cập phụ thuộc phiên bản/cấu hình. Nguy cơ chung là **người xem mở file chứa nội dung do bên ngoài viết** mà không biết nó có thể được coi là công thức.

### 6.3. Quy trình nhập/xuất tự động

Một tổ chức có thể dùng automation mở CSV, chuyển thành workbook hoặc xử lý công thức. Hậu quả phụ thuộc cách automation xử lý workbook, external links và việc nó có quyền mạng/tệp nào.

### 6.4. Social engineering và quy trình nghiệp vụ

Một ô được hiểu thành hyperlink hoặc nội dung động có thể khiến người dùng tin/nhấp vào một vị trí không mong muốn. Tuy nhiên, **hyperlink text không tự đồng nghĩa code execution**, và các bản Excel hiện đại thường có nhiều cơ chế cảnh báo/giới hạn.

### 6.5. Tác động sau khi tái xuất

Một file sau khi mở/lưu lại có thể thay đổi kiểu ô, value hoặc cách biểu diễn trường. Nếu người nhận sau đó tái xuất CSV và đưa vào một công cụ khác, dữ liệu có thể được **tái diễn giải**.

**Tổng quát:** CSV formula injection là một dạng **ngữ cảnh dữ liệu bị chuyển thành công thức**, không nên mô tả mặc định là RCE. Báo cáo bảo mật cần xác minh phần mềm đích và cơ chế dẫn đến hậu quả cụ thể.

## 7. Trust boundary từ nguồn dữ liệu tới spreadsheet

```mermaid
flowchart LR
    A["External input: ticket/CRM/product/log"] --> B["Validation đầu vào"]
    B --> C["Database/queue"]
    C --> D["Export service"]
    D --> E["CSV writer"]
    E --> F["Download/Email/Object storage"]
    F --> G["Spreadsheet importer"]
    G --> H{"Cell là text hay formula?"}
    H -->|"Text"| I["Hiển thị nguyên văn"]
    H -->|"Formula"| J["Formula interpreter"]
    K["Field policy + cell type + test importer"] --> D
    L["Access control + file permissions"] --> F
```

**Điểm bảo mật quan trọng:** tác giả một ticket/CRM record có thể có quyền **viết văn bản vào một trường**, nhưng **không được ủy quyền tạo công thức chạy trong bảng tính của người nhận**. Đây là khác biệt giữa quyền ghi data và quyền ghi code/formula.

### 7.1. Source không tự tin cậy vì đã lưu DB

Dữ liệu lấy từ database hoặc hệ thống báo cáo có thể bắt nguồn từ request, webhook, import, OCR hoặc hệ thống đối tác. Khi xuất báo cáo, vẫn phải xem xét **nguồn gốc và trường** của dữ liệu, không dùng “đã trong DB” làm tiêu chí an toàn.

### 7.2. Sink thay đổi theo cách dùng file

Cùng một CSV có thể được:
- Đọc bằng `csv.reader` như plain text.
- Import vào Excel với suy luận type.
- Import vào Calc theo cấu hình import dialog.
- Đưa vào Google Sheets qua UI hoặc một API.
- Chuyển thành XLSX bằng automation.
- Mở lại sau khi sửa và lưu.

Một policy có thể phù hợp với consumer A nhưng không giữ được cùng tính chất ở consumer B. **Phải xác định người dùng và công cụ tiêu thụ thực tế**.

## 8. Phòng vệ mức kiến trúc: chọn đúng định dạng xuất

Nếu mục tiêu là **người dùng mở bảng tính để đọc**, một định dạng **XLSX với kiểu ô text rõ ràng** thường dễ kiểm soát hơn CSV thuần, vì ứng dụng xuất có thể xác định mỗi cell là số, text, ngày hoặc công thức.

Nếu mục tiêu là **data interchange giữa chương trình**, CSV có thể hợp lý, nhưng phải có **schema và quy trình import** cụ thể. Nếu file có khả năng được mở thủ công trong spreadsheet, rủi ro formula injection vẫn cần đánh giá.

| Mục đích | Định dạng/biện pháp gợi ý | Điều cần lưu ý |
| --- | --- | --- |
| Báo cáo mở bằng Excel | XLSX, các trường chưa tin cậy ghi thành **text cells** | Tránh API tự nhận công thức, test thư viện/phiên bản |
| Data pipeline máy–máy | CSV + schema kiểu dữ liệu + importer cấu hình rõ | Không tự suy rằng mọi người sẽ không mở file bằng spreadsheet |
| Văn bản tự do dài | XLSX text cell hoặc báo cáo HTML/PDF có encoding phù hợp | Những định dạng khác có sink và rủi ro riêng |
| Bắt buộc xuất CSV cho người dùng | CSV writer + field policy + chiến lược tương thích với app đích | Không có giải pháp escape phổ quát bảo toàn mọi app |
| Mã số/tài khoản có số 0 đầu | Text cell/column import type text | Auto type inference có thể đổi dữ liệu |
| Amount/date đã được validate | Numeric/date cells với kiểu thực | Không biến numeric policy thành text prefix bừa bãi |

**Quy tắc thiết kế:** một giá trị mà user có thể sửa chỉ được hiển thị như **text** nếu nghiệp vụ không cho phép user tạo công thức. Đừng để formula engine quyết định thay chỉ vì file mang đuôi `.csv`.

## 9. Phòng vệ mạnh cho XLSX: ghi text cell, không tự nhận công thức

Với Python và thư viện **XlsxWriter**, `worksheet.write_string` cho phép ghi một chuỗi dưới dạng text cell.

```python
import xlsxwriter

def export_tickets_xlsx(path, tickets):
    workbook = xlsxwriter.Workbook(path, {
        "strings_to_formulas": False,
        "strings_to_urls": False,
    })

    try:
        worksheet = workbook.add_worksheet("Tickets")
        worksheet.write_string(0, 0, "Ticket ID")
        worksheet.write_string(0, 1, "Title")
        worksheet.write_string(0, 2, "Priority")

        for row_number, ticket in enumerate(tickets, start=1):
            # Dữ liệu trong các cột này phải hiển thị như text.
            worksheet.write_string(row_number, 0, ticket["id"])
            worksheet.write_string(row_number, 1, ticket["title"])

            # Nếu priority là số đã validate, dùng numeric cell.
            priority = ticket["priority"]
            if type(priority) is not int or not 1 <= priority <= 5:
                raise ValueError("Invalid priority")
            worksheet.write_number(row_number, 2, priority)
    finally:
        workbook.close()
```

Các điểm cần nhớ:

- `write_string` là API **xác định kiểu cell text** thay vì tự động nhận formula.
- `strings_to_formulas=False` giảm nguy cơ API ghi chuỗi tự nhận công thức; `write_string` vẫn là lựa chọn rõ ràng nhất ở callsite.
- `strings_to_urls=False` tránh việc một chuỗi URL tự bị chuyển thành hyperlink ở các API có hỗ trợ nhận URL.
- `write_number` dành cho dữ liệu numeric **đã validate**; không ép một chuỗi tự do từ user thành number.
- Tên sheet/header cũng cần được kiểm soát về kiểu, chiều dài, ký tự và định dạng.
- Giới hạn số dòng/cột, độ dài text, file size và tài nguyên khi xuất.
- Không mở rộng quyền xuất dữ liệu qua một workbook có vẻ an toàn: dữ liệu vẫn cần authorization.

**Quan trọng:** định dạng XLSX **không tự bảo vệ** nếu code dùng `write_formula`, formula cells hoặc công thức do user điều khiển. Tính an toàn đến từ **quyết định cell type** và pipeline, không phải chỉ từ đuôi file.

### 9.1. Test cell type, không chỉ so sánh text hiển thị

Khi xuất XLSX, hãy kiểm tra:
1. Cell nguồn dữ liệu user có kiểu **string**, không phải formula.
2. Công cụ đích khi mở file hiển thị đúng nguyên văn `=1+1`.
3. Không có formula tự sinh do một helper hoặc thư viện auto-detect.
4. Các trường số/tiền tệ vẫn giữ kiểu và precision như hợp đồng.
5. Sau khi người dùng lưu lại tệp, các text cells vẫn giữ nội dung mong muốn.

## 10. CSV cho spreadsheet: vì sao không có “escape một lần, an toàn mãi mãi”?

CSV **không mang thông tin cell type tin cậy**. Các phần mềm bảng tính khác nhau có thể:
- Tự suy luận formula theo ký tự đầu.
- Trim hoặc normalize một số whitespace/control characters.
- Dùng locale khác cho delimiter, decimal separator hoặc công thức.
- Xử lý dấu nháy đơn/text marker theo cách khác nhau.
- Thay đổi cách biểu diễn sau khi Save As CSV.
- Dùng import wizard cho phép chọn **Text** hoặc **General**.
- Tái diễn giải dữ liệu khi mở lại.

Vì vậy cần phân biệt **bảo đảm có thể kiểm chứng** và **mẹo giảm nguy cơ**.

### 10.1. Tiền tố dấu nháy đơn (`'`)

Một cách giảm nguy cơ thường được thảo luận là thêm **apostrophe** trước chuỗi có khả năng bị xem là formula:

```text
Dữ liệu gốc: =1+1
Giá trị xuất: '=1+1
```

Trong một số trường hợp, spreadsheet coi dấu nháy đơn là dấu báo **text** và hiển thị công thức như chữ. Nhưng:

- Cách dấu nháy đơn được hiển thị/lưu có thể khác giữa các công cụ.
- CSV import không có kiểu cell riêng; dấu nháy có thể là **ký tự dữ liệu thực** trong một công cụ khác.
- Dấu nháy đơn có thể bị thay đổi hoặc không được giữ nguyên qua **save/reopen/re-export**.
- Người dùng có thể mất data fidelity (nội dung đã bị thêm ký tự).
- Không nên dựa vào một phép thêm dấu nháy đơn mà không test các phần mềm và đường nhập/xuất mục tiêu.

**Đây không phải cơ chế bảo mật phổ quát của CSV.** Nếu cần cam kết ngăn formula evaluation độc lập với cách người dùng mở file, ưu tiên **XLSX text cells** hoặc quy trình import buộc chọn kiểu Text.

### 10.2. Tiền tố tab, space hoặc ký tự khác

Có tài liệu/kinh nghiệm triển khai dùng tab hoặc dấu cách để làm spreadsheet hiểu text. Nhưng một số importers có thể **trim/normalize** những ký tự đó, và chúng làm thay đổi dữ liệu. Tab còn có nghĩa phân cách trong TSV.

Không mặc định “prefix tab” là giải pháp an toàn cho mọi CSV; cần thử trên consumer cụ thể, và không dùng như biện pháp thay thế cho **type-aware export**.

### 10.3. Đặt field trong double quotes

CSV quoting chỉ giúp giữ **đúng trường CSV**. Nó không ngăn một chuỗi sau parsing bắt đầu bằng `=` được spreadsheet suy thành công thức.

### 10.4. BOM, encoding và tên tệp

UTF-8 BOM có thể giúp một số ứng dụng nhận đúng encoding, nhưng **không phải formula-injection mitigation**. Tương tự đổi extension, Content-Type hoặc dùng `Content-Disposition: attachment` không đảm bảo người dùng sẽ không mở nội dung trong spreadsheet.

## 11. Lựa chọn chính sách theo loại trường

Một schema xuất nên chia field theo **nguồn tin cậy, kiểu và mục đích**:

### 11.1. Text không tin cậy: title, note, customer name

Đây là các trường có thể bắt đầu bằng bất kỳ ký tự nào theo nhu cầu nghiệp vụ. Nếu xuất CSV để người dùng mở spreadsheet, phải chọn một trong những chiến lược đã được review:
- **Ưu tiên XLSX text cell.**
- Nếu bắt buộc CSV, chọn một cơ chế escape/text marker được kiểm chứng cho phần mềm đích và **ghi rõ việc dữ liệu có thể bị thay đổi**.
- Với field có schema hạn chế, từ chối nội dung ngoài domain hợp lệ.
- Với field tự do cần toàn vẹn, cung cấp **một định dạng text/data export khác** hoặc hướng dẫn import cột đó là Text.

### 11.2. Số và tài chính

Đừng luôn thêm apostrophe vào số âm hợp lệ như `-100`, vì nó có thể biến số thành text và làm báo cáo không còn tính toán được. Thay vào đó:
1. Parse number ở backend bằng loại dữ liệu phù hợp.
2. Validate range, precision, currency và locale.
3. Đưa ra typed numeric cell trong XLSX hoặc serialization numeric canonical ở CSV.
4. Không nhận một chuỗi tùy ý như `=...` rồi “thử parse là số” bằng spreadsheet.

### 11.3. Mã định danh và số điện thoại

`+84901234567` là văn bản liên hệ, không nên được suy thành số có thể mất dấu `+` hoặc chữ số đầu. `001234` là mã định danh có số 0 đầu, nên cũng cần **text semantics**.

Với những field này, XLSX text cell hoặc CSV import chọn Text rất có ích **ngay cả khi không có attacker**. Độ chính xác dữ liệu và bảo mật formula thường cùng đòi hỏi **kiểm soát kiểu**.

### 11.4. Cột do người dùng đặt tên

Nếu sản phẩm cho người dùng đổi tên cột hoặc tạo báo cáo tùy biến, **header row cũng có thể chứa nội dung chưa tin cậy**. Không chỉ kiểm tra các data rows. Tên cột nên dùng allowlist hoặc hiển thị text theo đúng chính sách cell.

## 12. Python: xuất CSV bằng writer và áp dụng policy field

Ví dụ một ứng dụng bắt buộc xuất CSV để người dùng có thể mở trong spreadsheet. Ta tách:

1. **CSV serialization**: `csv.writer` xử lý cấu trúc.
2. **Field validation**: ID và số theo schema.
3. **Spreadsheet text policy**: xử lý text có thể được suy là formula.

Hàm dưới đây minh họa **chiến lược thận trọng chỉ dành cho một consumer đã được kiểm thử**: thêm apostrophe cho các text fields có dấu mở đầu giống công thức. Nó **không tạo bảo đảm đa ứng dụng** và **làm biến đổi dữ liệu**.

```python
import csv
import io
import re

ID_RE = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

FORMULA_STARTS = ("=", "+", "-", "@")
LEADING_IGNORABLE = " \t\r\n\u00a0\u200b\ufeff"
MAX_TEXT_CHARS = 2048

def spreadsheet_text_for_tested_importer(value: object) -> str:
    if type(value) is not str:
        raise TypeError("Text required")
    if len(value) > MAX_TEXT_CHARS:
        raise ValueError("Text too long")
    if "\x00" in value:
        raise ValueError("NUL not allowed")

    # Quy tắc minh họa cho một loại báo cáo single-line.
    # Không áp dụng cho notes đa dòng khi nghiệp vụ cần giữ nguyên.
    if "\r" in value or "\n" in value or "\t" in value:
        raise ValueError("Control characters not allowed")

    # Chú ý: tập LEADING_IGNORABLE chỉ là ví dụ policy,
    # không là danh sách Unicode/parser hoàn chỉnh.
    candidate = value.lstrip(LEADING_IGNORABLE)

    if candidate.startswith(FORMULA_STARTS):
        return "'" + value

    return value

def export_ticket_csv(rows: list[dict]) -> str:
    buffer = io.StringIO(newline="")
    writer = csv.writer(
        buffer,
        dialect="excel",
        quoting=csv.QUOTE_MINIMAL,
    )

    writer.writerow(["ticket_id", "title", "priority"])

    for row in rows:
        ticket_id = row["ticket_id"]
        priority = row["priority"]

        if (
            type(ticket_id) is not str or
            ID_RE.fullmatch(ticket_id) is None
        ):
            raise ValueError("Invalid ticket ID")
        if type(priority) is not int or not 1 <= priority <= 5:
            raise ValueError("Invalid priority")

        writer.writerow([
            ticket_id,
            spreadsheet_text_for_tested_importer(row["title"]),
            priority,
        ])

    return buffer.getvalue()
```

**Cách đọc đúng ví dụ:**

- `csv.writer` làm đúng escaping delimiter, double quotes và record boundaries.
- `ticket_id` có schema nghiêm nên không thể tự biến thành formula.
- `priority` là số đã validate và được xuất thành giá trị numeric canonical.
- `title` là text chưa tin cậy, được xử lý bằng một **quy tắc ứng dụng cụ thể** trước CSV serialization.
- Dấu nháy đơn được thêm là một **biện pháp tương thích có giới hạn**, cần test trên importer đích và các bước lưu lại.
- `lstrip(...)` ở đây chỉ phục vụ **phát hiện candidate**; code không cắt whitespace khỏi giá trị hiển thị.
- Bộ ký tự mở đầu/whitespace này **không bao phủ tất cả hành vi có thể có** của mọi spreadsheet.

**Nếu yêu cầu bảo mật là không có formula evaluation trong bất kỳ spreadsheet nào**, đừng coi đoạn CSV helper này đủ; chọn định dạng có cell type hoặc ràng buộc import nghiêm hơn. Nếu ứng dụng yêu cầu giữ toàn vẹn text tuyệt đối, thêm apostrophe có thể không đáp ứng hợp đồng và cần chọn định dạng khác.

### 12.1. Dùng quota khi xuất báo cáo

Code minh họa tạo toàn bộ CSV trong memory. Với sản phẩm thực:
- Giới hạn số dòng/cột và text length.
- Stream kết quả khi hợp lý, nhưng xử lý lỗi validation **trước khi commit response** nếu chính sách cần.
- Chỉ export những records mà principal có quyền xem.
- Đặt timeout, byte quota, rate limit và background job budget.
- Không log đầy đủ nội dung báo cáo.
- Tránh CSV dùng làm vector công khai cho tài liệu riêng tư.

## 13. Một chính sách fail-closed khi không chấp nhận biến đổi dữ liệu

Nếu một API xuất CSV chỉ hỗ trợ **mã ID** và những field có schema chặt, ứng dụng có thể **từ chối những giá trị không phù hợp**, thay vì thêm apostrophe.

Ví dụ mã đơn hàng:

```python
import re

ORDER_ID = re.compile(r"O-[A-Z0-9]{1,20}\Z")

def parse_export_order_id(value: object) -> str:
    if type(value) is not str or ORDER_ID.fullmatch(value) is None:
        raise ValueError("Invalid order ID")
    return value
```

Đây là phòng vệ mạnh vì **ngữ pháp dữ liệu nghiệp vụ tự nó không cho formula-like syntax**. Nhưng không thể áp cùng regex lên tên người, địa chỉ hay ghi chú đa ngôn ngữ. **Không giới hạn dữ liệu người dùng vô cớ chỉ để dễ export**; chọn hợp đồng phù hợp.

### 13.1. Mặc định không có công thức do user tạo

Nếu một field được thiết kế để lưu **công thức hợp lệ** như tính toán giá, đừng xử lý nó như text tự do:
- Chỉ cho phép chức năng công thức trong một sandbox/DSL đã review.
- Phân quyền ai có thể tạo/chỉnh công thức.
- Không trộn formula từ user vào workbook đặc quyền nếu không có threat model.
- Đánh dấu rõ khi export là formula, không để importer tự suy từ chuỗi.

**Quyền nhập ghi chú không đồng nghĩa quyền tạo công thức spreadsheet.**

## 14. Node.js: escaping CSV structure khác formula policy

Node.js không có một CSV writer trong core giống `csv.writer` của Python. Ứng dụng thường dùng một thư viện CSV có khả năng encode delimiters, quotes và multiline fields.

Nếu cần minh họa tối giản cấu trúc CSV:

```javascript
function quoteCsvField(value) {
  const text = String(value);
  return '"' + text.replaceAll('"', '""') + '"';
}

function csvRow(fields) {
  return fields.map(quoteCsvField).join(",") + "\r\n";
}

const row = csvRow(["T-42", "=1+1", "new issue"]);
```

Kết quả field chứa `=1+1` sẽ được quote đúng, nhưng **nguy cơ formula evaluation vẫn còn**.

Với sản phẩm thật nên dùng **thư viện CSV maintained** và cấu hình dialect, encoding, newline phù hợp. Đồng thời phải có **field-specific formula policy** độc lập với writer.

### 14.1. Minh họa policy cho một consumer đã kiểm thử

```javascript
const FORMULA_PREFIX = /^[=+\-@]/u;
const LEADING = /^[ \t\r\n\u00a0\u200b\ufeff]+/u;

function guardedSpreadsheetText(value) {
  if (typeof value !== "string" || value.length > 2048) {
    throw new TypeError("Invalid text");
  }
  if (/[\u0000-\u001f\u007f]/u.test(value)) {
    throw new TypeError("Control character not allowed");
  }

  const candidate = value.replace(LEADING, "");
  return FORMULA_PREFIX.test(candidate)
    ? "'" + value
    : value;
}

// Sau đó dùng thư viện CSV để serialize cả hàng.
```

Cũng như Python, **apostrophe policy này không có bảo đảm đa importer và có thể thay đổi dữ liệu**. Mục tiêu của ví dụ là cho thấy **formula policy chạy trước CSV serialization**, không giới thiệu một sanitizer vạn năng.

### 14.2. Cần lưu ý khi chuyển CSV sang XLSX trong pipeline

Nếu Node service xuất CSV rồi một worker khác chuyển sang XLSX bằng thư viện có auto type inference, text protection có thể bị thay đổi. Hãy xử lý theo **cell types trong workbook writer** tại bước tạo XLSX, không giả định chuỗi CSV đã an toàn qua mọi lần chuyển đổi.

## 15. Java/.NET: đừng để CSV serializer thay trách nhiệm spreadsheet

Bất kể ngôn ngữ, một CSV serializer thường đảm nhiệm:
- Escape delimiters.
- Quote/escape double quotes.
- Giữ multiline fields theo dialect.
- Serialize records và encoding.

Nó **không có trách nhiệm đương nhiên**:
- Biến input thành text-only spreadsheet cells.
- Chặn tất cả formula-like strings theo mọi locale.
- Kiểm soát external formula links.
- Phân quyền dữ liệu được export.

Trong Java, .NET, Go, Ruby hoặc PHP, khi dùng CSV library, hãy hỏi rõ **thư viện có formula injection mitigation hay không, chính sách cụ thể là gì và nó có được bật không**. Tên API như `Escape` hay `Quote` không phải bằng chứng đã xử lý formula semantics.

Khi xuất XLSX, dùng workbook API có khả năng **gán cell là string hoặc number** thay vì một API tự nhận formulas. Những tính năng auto-detect formula/hyperlink nếu không cần nên được tắt hoặc tránh.

## 16. Locale, separators và import options

CSV không có một locale duy nhất:
- Một số file dùng dấu phẩy.
- Một số dùng dấu chấm phẩy.
- TSV dùng tab.
- Decimal separator và date formats khác nhau.
- Spreadsheet có import dialog chọn encoding, delimiter, column type.
- Phần mềm có thể dùng chế độ tự động khi mở bằng double-click, khác với import thủ công.

Ví dụ:

```text
name;price;note
Lan;12,50;=1+1
```

Nếu một exporter dùng dấu chấm phẩy nhưng importer mặc định dùng dấu phẩy, số cột và nội dung có thể thay đổi. **Delimiter parsing không đúng có thể tạo điều kiện cho text trông khác với điều backend kiểm tra**, đặc biệt khi một field bị tách hoặc nối sai.

### 16.1. Tab, CR và LF

Tab có thể được hiểu như field separator trong TSV. CR/LF có thể phân bản ghi; CSV quoted field hợp lệ có thể chứa newline. Nhưng cách mở/import những chuỗi ấy trong từng ứng dụng có thể khác.

Nếu ứng dụng chỉ cho ghi chú **một dòng**, chính sách phù hợp là từ chối CR/LF/tabs. Nếu nghiệp vụ cần multiline notes, phải giữ cấu trúc CSV đúng và **kiểm thử dữ liệu đa dòng** trong spreadsheet đích. Đừng dùng cách tự xóa newline rồi làm hỏng nội dung hoặc chứng cứ audit.

### 16.2. Text import column type

Một phương án vận hành là yêu cầu người dùng:
1. Mở **Import/Text to Columns** thay vì double-click mở CSV.
2. Chọn đúng encoding/delimiter.
3. Chọn **Text** cho các cột có dữ liệu chưa tin cậy.
4. Kiểm tra kết quả và không cho công thức tự kích hoạt khi import.

Tuy nhiên, **hướng dẫn người dùng không là một kiểm soát phía server đáng tin cậy** nếu họ có thể bỏ qua nó. Đối với báo cáo sản phẩm phải an toàn khi mở thường xuyên, nên ưu tiên **xuất XLSX text cells**.

## 17. Leading whitespace, Unicode và normalization

Một kiểm tra đơn giản:

```python
if value.startswith(("=", "+", "-", "@")):
    # ...
```

có thể bỏ sót trường hợp **importer thay đổi cách nhìn ký tự đầu**. Ví dụ:
- Chuỗi có dấu cách hoặc tab trước ký tự `=`.
- CR/LF trong field.
- Một số non-breaking/zero-width characters.
- Ký tự Unicode được normalize hoặc bị xóa bởi bước làm sạch ở hệ thống khác.
- BOM được consumer xử lý đặc biệt ở đầu file.
- Dữ liệu được quote hoặc decode lại qua export/import.

Ngược lại, **không nên kết luận mọi Unicode whitespace đều bị mọi spreadsheet loại bỏ**. Việc nào được normalize phải được kiểm thử bằng importer mục tiêu.

### 17.1. Kiểm tra sau canonicalization thích hợp

Với chuỗi phải là một ID ASCII, tốt nhất là **không có các ký tự đó theo schema**. Với free text:
- Xác định có cho multiline/leading whitespace không.
- Định nghĩa normalization nếu nghiệp vụ cần (ví dụ Unicode NFC), tránh vô tình thay đổi tên riêng.
- Áp dụng formula policy trên **giá trị cuối** mà exporter sẽ ghi.
- Không thêm bước trim/normalize **sau** formula policy mà làm lộ lại ký tự công thức ở đầu.
- Không dựa vào một whitelist Unicode tự tạo như bảo đảm đa spreadsheet.
- Test trên app đích và round-trip save/reopen.

**Dữ liệu chỉ an toàn khi phù hợp với ngữ nghĩa cuối cùng của consumer**, không phải vì một regex chạy ở một tầng trước đó.

## 18. CSV formula injection và log injection liên quan nhau thế nào?

Trong chương **Log và CSV injection**, hai kiểu rủi ro có thể xuất hiện trên cùng một đường dữ liệu:

1. Người dùng đưa text chứa newline vào một trường.
2. Backend ghi text vào log dòng một cách không an toàn.
3. Log parser/SIEM có thể hiểu thành nhiều records (**log forging**).
4. Nhân viên xuất logs ra CSV để phân tích.
5. Một field text từ logs bắt đầu bằng ký tự công thức.
6. Spreadsheet có thể đánh giá field đó khi mở CSV (**CSV formula injection**).

```mermaid
flowchart TD
    A["Untrusted message"] --> B["Logger/collector"]
    B --> C{"Log serializer có giữ record boundary?"}
    C -->|"Không"| D["Log forging / fake records"]
    C -->|"Có"| E["Structured log"]
    D --> F["Export CSV"]
    E --> F
    F --> G{"Spreadsheet text policy?"}
    G -->|"Không"| H["Formula-like field có thể được evaluate"]
    G -->|"Có"| I["Text-only import hoặc XLSX text cells"]
```

**Bảo vệ log records và bảo vệ spreadsheet formula là hai nhiệm vụ riêng.** Structured JSON logging giúp giữ newline trong một string field nhưng **không tự làm chuỗi `=1+1` an toàn khi xuất CSV**. Ngược lại, thêm apostrophe lúc export CSV không khắc phục log forging nếu raw newlines đã phá record boundaries từ trước.

### 18.1. Dữ liệu audit là dữ liệu nhạy cảm

Logs có thể chứa IP, User-Agent, email, thông tin hoạt động hoặc mã lỗi nội bộ. Không vì export an toàn với formula mà được phép cho mọi nhân viên tải logs. Cần access control, retention, redaction, hạn byte/row, audit người tải và storage access.

## 19. Khi CSV được mở bằng spreadsheet thì quyền gì đang được trao?

Tác giả một trường ticket có quyền cung cấp text, nhưng spreadsheet thường chạy trong **môi trường của người mở file**, không phải trong context của người nhập dữ liệu. Đây là **trust boundary** cần được hiểu:

- **Nguồn:** user, khách hàng, webhook, imported files.
- **Bộ xử lý trung gian:** backend, DB, queue, CSV exporter.
- **Người nhận:** support staff, analyst, kế toán, quản trị viên.
- **Interpreter:** Excel/Calc/Sheets hoặc ứng dụng khác.
- **Authority:** các tính năng spreadsheet, hệ thống file, network và các quyền được cấp/giới hạn bởi ứng dụng và OS.

Không thể suy từ một công thức rằng mọi quyền đều sẵn có; công cụ hiện đại có cơ chế cảnh báo, disable hoặc hạn chế external links và hành vi nguy hiểm. Nhưng hệ thống xuất báo cáo **không nên chủ động cung cấp cú pháp formula do bên ngoài kiểm soát** khi nghiệp vụ chỉ muốn hiển thị text.

### 19.1. Macro, DDE và external links

Macro/VBA, DDE, external workbook references và spreadsheet formulas là **những tính năng khác nhau**. Các phiên bản Microsoft Excel và bộ công cụ khác có những chính sách bảo vệ/khả năng thực thi khác nhau.

Vì vậy:
- Không coi một formula-like text là **macro tự chạy**.
- Không dựa vào các tính năng legacy như DDE sẽ hoạt động ở mọi bản hiện đại.
- Khi đánh giá impact, ghi rõ **ứng dụng, phiên bản, chế độ mở, cảnh báo, sự đồng ý của người dùng và quyền**.
- Không dùng sự xuất hiện của dấu `=` như bằng chứng exfiltration hoặc RCE.
- Trên hệ thống phòng vệ, ưu tiên **ngăn dữ liệu thành formula** thay vì dự đoán tất cả hành vi của formula engine.

## 20. Export HTTP headers, tên tệp và quyền tải

Một endpoint export CSV có thể trả:

```http
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="tickets.csv"
X-Content-Type-Options: nosniff
```

Đây là header minh họa. Những trường này giúp trình duyệt xử lý file tải xuống theo chính sách, nhưng **không kiểm soát cách Excel hay Calc suy luận một cell khi mở file**.

Cần thêm:
1. Xác thực và phân quyền ai có quyền export dữ liệu gì.
2. Kiểm tra tenant/owner/role/field-level access.
3. Chọn tập cột được phép, không dump toàn bộ database record.
4. Dùng CSV writer và formula policy/typed workbook writer.
5. Không để user quyết định raw `Content-Disposition` hoặc HTTP header names.
6. Filename nên được server tạo hoặc đưa qua filename builder.
7. Không phục vụ private exports từ cache công khai.
8. Giới hạn số dòng/bytes và vòng đời file.
9. Nếu có signed download URL, scope/TTL/recipient phải được review.
10. Không log raw toàn bộ file hoặc dữ liệu nhạy cảm.

**CSV formula mitigation không thay thế quyền truy cập báo cáo.**

## 21. Những anti-patterns thường gặp

| Anti-pattern | Vấn đề | Phương án tốt hơn |
| --- | --- | --- |
| “CSV đã quote field nên không thể có formula” | Quote chỉ bảo vệ CSV boundaries | Text cell policy và test importer |
| “Chỉ cấm dấu bằng” | `+`, `-`, `@` và normalization khác nhau | Chính sách dựa trên consumer và schema |
| “Prefix tab luôn an toàn” | Tab có thể bị trim/diễn giải khác | XLSX text hoặc policy đã test |
| “Thêm apostrophe chắc chắn an toàn mọi app” | Hành vi import/save có thể khác | Chứng minh trên app đích; ưu tiên typed text |
| “BOM làm CSV an toàn” | BOM không gán kiểu cell | Dùng encoding phù hợp nhưng bảo vệ formula riêng |
| Nối CSV bằng chuỗi | Input có thể phá cột/hàng | CSV writer chuẩn |
| Dùng CSV writer nhưng không quan tâm formula | Không kiểm soát cell type | Formula policy riêng |
| Tắt macro là đủ | Formula và macro là cơ chế khác | Giữ text-only semantics |
| Kiểm tra chỉ data rows | Column titles cũng có thể chưa tin | Kiểm soát tất cả cells |
| Blacklist mọi dấu trừ | Phá số âm hợp lệ | Typed numeric field |
| Từ chối mọi dấu cộng | Làm hỏng số điện thoại | Text cell có kiểu rõ |
| “Dữ liệu từ DB là trusted” | Có thể từ user ở thời điểm trước | Kiểm tra tại export sink |
| Chuyển CSV sang XLSX tự động | Converter có thể tự suy formula | Workbook writer ghi kiểu cell |
| Test chỉ xem raw CSV text | Không kiểm tra spreadsheet importer | Mở/import/round-trip trong app đích |
| Tin rằng Excel luôn chạy mọi formula | Bỏ qua cấu hình và cảnh báo | Đánh giá đúng impact theo phiên bản |
| Log hoặc email file export công khai | Lộ PII dù không có formula | ACL, secret hygiene, retention |

## 22. Unit tests: cả CSV structure lẫn formula policy

### 22.1. Test CSV vẫn giữ đúng cột

Với `export_ticket_csv` ở mục 12:

```python
import csv
import io

def test_csv_writer_keeps_columns():
    output = export_ticket_csv([
        {
            "ticket_id": "T-42",
            "title": 'Lan, "khẩn"',
            "priority": 3,
        }
    ])

    parsed = list(csv.reader(io.StringIO(output)))

    assert parsed[0] == ["ticket_id", "title", "priority"]
    assert parsed[1] == ["T-42", 'Lan, "khẩn"', "3"]
    assert all(len(row) == 3 for row in parsed)
```

Test này chứng minh **CSV quoting/structure**, chưa chứng minh formula không được evaluate khi mở file.

### 22.2. Test formula candidates

```python
import pytest

@pytest.mark.parametrize("raw", [
    "=1+1",
    "+1+1",
    "-1+2",
    "@SUM(1,2)",
    "  =1+1",
    "\u00a0=1+1",
    "\u200b=1+1",
])
def test_formula_like_text_gets_marker_for_target_importer(raw):
    exported = spreadsheet_text_for_tested_importer(raw)
    assert exported.startswith("'")

@pytest.mark.parametrize("raw", [
    "\t=1+1",
    "\r=1+1",
    "\n=1+1",
    "hello\x00world",
])
def test_control_characters_are_rejected(raw):
    with pytest.raises(ValueError):
        spreadsheet_text_for_tested_importer(raw)

def test_plain_text_does_not_change():
    assert spreadsheet_text_for_tested_importer("Lan") == "Lan"
```

**Không diễn giải quá mức kết quả:** test này chứng minh **hàm Python thực hiện đúng policy nội bộ**, không chứng minh Excel/Calc sẽ giữ marker qua mọi lần save/import. Cần test thực tế như mục tiếp theo.

### 22.3. Test sau CSV serialize

```python
def test_formula_candidate_survives_csv_as_marked_text():
    output = export_ticket_csv([
        {
            "ticket_id": "T-42",
            "title": "=1+1",
            "priority": 2,
        }
    ])

    rows = list(csv.reader(io.StringIO(output)))
    assert rows[1][1] == "'=1+1"
```

Test này cũng xác nhận **text marker được ghi vào field dự kiến**, không làm số cột thay đổi.

### 22.4. Test numeric field không bị xử lý như text

```python
def test_numeric_priority_keeps_int_schema():
    output = export_ticket_csv([
        {
            "ticket_id": "T-42",
            "title": "Ưu tiên cao",
            "priority": 4,
        }
    ])
    rows = list(csv.reader(io.StringIO(output)))
    assert rows[1][2] == "4"
```

Để bảo đảm XLSX numeric type, cần test workbook writer ở mức cell metadata, không chỉ so sánh chuỗi trong CSV.

## 23. Integration tests: mở trong ứng dụng đích

Một kiểm thử đầy đủ phải xác định ít nhất:

1. **Phần mềm:** Excel, LibreOffice Calc, Google Sheets hay importer khác.
2. **Phiên bản:** tính năng, cảnh báo và suy luận type có thể thay đổi.
3. **Cách nhập:** mở bằng double-click, File → Open, Import wizard hoặc API.
4. **Encoding/delimiter:** UTF-8/BOM, dấu phẩy hoặc chấm phẩy, locale và line endings.
5. **Kiểu cột:** Text, General, Number hoặc kiểu do importer đoán.
6. **Formula mode:** có sinh formula cell không, hay giữ text cell?
7. **Màn hình:** dữ liệu được hiển thị nguyên văn hay kết quả tính?
8. **Sau chỉnh sửa:** Save, Save As CSV/XLSX, đóng file và mở lại.
9. **Kết quả round-trip:** formula-like values còn là text không?
10. **Đường automation:** nếu file đi qua converter/ETL rồi mở lại.
11. **Cảnh báo/link:** external references hoặc hyperlinks có bị xử lý khác không?
12. **Quyền:** file được mở trong môi trường test không có dữ liệu/credential thật.

### 23.1. Trường hợp kiểm tra vô hại

Có thể dùng chuỗi `=1+1` làm canary: nếu spreadsheet hiển thị kết quả phép cộng, đó là dấu hiệu **formula evaluation đã xảy ra**. Dùng dữ liệu giả và workbook test biệt lập, **không cần công thức truy cập network, file hoặc secret** để kiểm tra ranh giới text-versus-formula.

Một test tốt không cần khẳng định rằng một công thức cụ thể có thể thực thi lệnh hệ điều hành. Mục tiêu chính là **không cho attacker text biến thành spreadsheet formula**.

### 23.2. Kiểm tra XLSX text cells

Khi xuất XLSX:
- Đọc cell metadata qua thư viện spreadsheet trong test.
- Assert các cột nhập từ user có **string cell type**, không phải formula.
- Mở workbook trong ứng dụng đích với payload canary `=1+1`.
- Xác nhận hiển thị đúng chữ và không có formula evaluation.
- Lưu lại và mở lần nữa để kiểm tra data fidelity.

## 24. Ma trận kiểm thử theo boundary

| Dữ liệu hoặc tình huống | Lớp kiểm tra | Kỳ vọng |
| --- | --- | --- |
| Title bình thường | CSV export | Giữ nguyên nội dung |
| Title `=1+1` | Formula policy | Không bị evaluate trong target importer |
| Title `+1+1` | Formula policy | Kiểm tra theo ứng dụng đích |
| Title `-1+2` | Formula policy | Không suy nhầm với numeric data |
| Title `@SUM(1,2)` | Formula policy | Xử lý theo target spreadsheet |
| Title có dấu cách trước `=` | Normalization | Không bypass qua trim |
| Title có tab/CR/LF | CSV structure/import | Giữ đúng schema hoặc từ chối theo policy |
| Title có Unicode whitespace | Consumer-specific | Test normalize/import thực tế |
| Title có dấu phẩy | CSV delimiter | Một field, không tách cột |
| Title có double quotes | CSV quoting | Escaping đúng |
| Title đa dòng hợp lệ | CSV writer/import | Giữ field boundary khi nghiệp vụ cho phép |
| Numeric amount âm | Typed numeric data | Vẫn là số hợp lệ |
| Số điện thoại bắt đầu `+` | Text semantics | Giữ dấu `+` và mọi chữ số |
| Mã có số 0 đầu | Text semantics | Không bị mất số 0 |
| Header column do user đặt tên | CSV/XLSX header cells | Không được tự evaluate |
| CSV có BOM | Encoding | Không coi BOM là formula mitigation |
| CSV mở bằng double-click | Spreadsheet importer | Test thực tế |
| CSV nhập qua import wizard | Column type | Kiểm tra kiểu text |
| File đã lưu rồi mở lại | Round-trip | Không biến lại thành formula |
| CSV chuyển thành XLSX | Converter | Text cells vẫn là text |
| XLSX dùng write_string | Workbook writer | Cell type string |
| XLSX vô tình dùng write_formula | Workbook writer | Bị review/test phát hiện |
| Title từ database | Second-order injection | Vẫn áp dụng policy |
| Logs xuất sang CSV | Cross-sink flow | Structured logging và formula policy riêng |
| User A xuất data tenant B | Authorization | Từ chối |
| Export quá nhiều dòng | Availability | Giới hạn tài nguyên |
| CSV response có Content-Disposition | HTTP output | Header hợp lệ, không phải formula policy |
| Spreadsheet khác phiên bản | Regression | Chạy lại consumer-specific tests |

## 25. Tình huống vận dụng: báo cáo ticket hỗ trợ khách hàng

Một hệ thống hỗ trợ khách hàng cho phép người gửi tự đặt `subject` và `description`. Nhân viên nội bộ xuất toàn bộ ticket thành CSV để phân tích.

### 25.1. Thiết kế ban đầu

```python
# Chỉ minh họa anti-pattern.
def export_bad(tickets):
    result = "id,subject,description\n"
    for ticket in tickets:
        result += (
            ticket.id + "," +
            ticket.subject + "," +
            ticket.description + "\n"
        )
    return result
```

Có ít nhất ba lỗi:
- Không dùng CSV writer; dấu phẩy/xuống dòng có thể phá cấu trúc.
- Không có formula policy cho `subject` và `description`.
- Có thể không kiểm tra người xuất được xem những tickets nào.

### 25.2. Thiết kế đề xuất

1. **Xác thực:** người xuất là nhân viên/role được cấp quyền.
2. **Phân quyền:** chỉ export ticket thuộc tenant/nhóm và phạm vi cho phép.
3. **Chọn trường:** không dump secrets, tokens, internal notes hoặc PII vượt quyền.
4. **Typed schema:** `ticket_id` là ID, `created_at` là timestamp theo format, `subject` là text.
5. **Chọn định dạng:** nếu mở Excel, ưu tiên XLSX text cells; nếu bắt buộc CSV, dùng consumer-specific text policy.
6. **CSV writer:** quote/escape chính xác delimiter, newline, double quote.
7. **Formula policy:** không để text tùy ý tự thành formula; kiểm tra theo app đích.
8. **Giới hạn:** row/field/byte quotas, background export jobs, rate limit.
9. **HTTP/download:** header builder, filename cố định, private cache, ACL tệp.
10. **Audit:** ghi export job ID và số dòng, không log nguyên nội dung.
11. **Regression:** test trường hợp formula canary và round-trip trên tool mà support staff sử dụng.
12. **Training:** hướng dẫn người nhận không bật các tính năng liên kết/macro ngoài chính sách, nhưng không lấy training thay cho export mitigation.

### 25.3. Những câu hỏi code review

- Chủ thể nào có thể tạo hoặc sửa `subject`? Nhân viên mở báo cáo có tin chủ thể đó không?
- Vì sao CSV writer chuẩn vẫn có thể tạo file chứa formula-like cells?
- Nếu một cột chứa số điện thoại `+84...`, có nên xem là số hay text?
- Nếu hệ thống thêm apostrophe, có làm thay đổi dữ liệu và có survive save/reopen không?
- Nếu báo cáo được chuyển CSV → XLSX ở service khác, ai quyết định cell type?
- Tên cột được đặt bởi tenant có được kiểm tra không?
- Nếu mở file bằng hai ứng dụng spreadsheet khác nhau, cần test gì?
- Nếu log của hệ thống được export thành CSV, còn phải chống loại injection nào trước đó?
- Tại sao authorization và secret redaction vẫn cần khi đã xử lý formula?
- Nếu không thể cam kết CSV an toàn cho mọi importer, nên điều chỉnh định dạng và UX thế nào?

## 26. Checklist code review: CSV formula injection

Trước khi triển khai một tính năng export:

1. **Ai kiểm soát dữ liệu:** request, CRM, webhook, ticket, log, partner import hay server?
2. **Consumer:** máy đọc CSV như dữ liệu hay nhân viên mở trong spreadsheet?
3. **Spreadsheet/version/locale:** đã xác định và test ứng dụng đích?
4. **CSV writer:** có dùng serializer chuẩn, đúng dialect, delimiter, newline và encoding?
5. **Tập cột:** đã xác định schema và loại data cho từng field?
6. **Text tự do:** có thể bắt đầu bằng `=`, `+`, `-`, `@` hoặc những ký tự normalization ảnh hưởng import?
7. **Tab/CR/LF:** xử lý theo hợp đồng, không để raw concatenation tách records?
8. **Header row:** column names có đến từ input không?
9. **CSV quoting:** có bị hiểu nhầm là ngăn công thức không?
10. **Apostrophe/tab policy:** đã ghi rõ giới hạn, thay đổi dữ liệu và test target importer?
11. **XLSX:** có thể ghi user strings thành text cells thay vì nhận formula không?
12. **Numeric/date:** đã validate kiểu và precision, không coi text là số theo ý importer?
13. **Số điện thoại/mã:** đã giữ text semantics, số 0 đầu và dấu `+`?
14. **Round-trip:** đã kiểm tra mở, lưu, đóng và mở lại?
15. **Conversion:** có converter/ETL tự suy types hoặc tạo formulas sau export không?
16. **Stored input:** dữ liệu lấy từ DB/queue/log có được đánh giá lại ở export sink không?
17. **Log flow:** log forging và formula injection đã được xử lý tách biệt?
18. **Quyền truy cập:** user được phép xuất/nhận đúng bản ghi và field không?
19. **HTTP delivery:** Content-Disposition, content type, cache và filename có policy riêng?
20. **Sensitive data:** có loại bỏ secret, tokens và PII vượt quyền trước export không?
21. **Limits:** số hàng, cột, bytes, độ dài trường, concurrency và retention có giới hạn?
22. **Tests:** unit tests writer/schema, integration tests importer và regression sau nâng cấp?
23. **Tài liệu vận hành:** có ghi rõ những trường bị thay đổi khi áp text marker và phương án nhập dữ liệu chính xác?
24. **Không suy diễn impact:** báo cáo có phân biệt formula evaluation với macro/RCE/exfiltration chưa?

Checklist không thể trả lời bằng một ô đánh dấu **“CSV escaped”**. Cần xác minh **dữ liệu đã trở thành kiểu gì trong spreadsheet**.

## 27. Những hiểu lầm cần tránh

**“CSV là plain text nên không thể thực thi gì.”** — CSV bản thân là text, nhưng **phần mềm nhập** có thể tự coi giá trị là formula. Sink mới tạo ngữ nghĩa thực thi.

**“Có double quotes bao quanh là an toàn.”** — Double quotes giải quyết dấu phân cách CSV, không gán text cell type.

**“Một chuỗi bắt đầu bằng dấu bằng chắc chắn chạy mã OS.”** — Không đúng. Cần phân biệt nhận công thức, hành vi công thức, cảnh báo của app và quyền thực tế.

**“Thêm tab hoặc apostrophe là giải pháp chuẩn cho mọi tool.”** — Không có bảo đảm phổ quát; đặc biệt cần test sau save/reopen.

**“Chặn mọi số âm thì hết nguy cơ.”** — Làm hỏng dữ liệu hợp lệ và vẫn bỏ sót các bề mặt khác. Dùng typed schema.

**“Dữ liệu từ database đã được sanitize.”** — Dữ liệu có thể bắt nguồn từ user và chỉ được bảo vệ ở SQL sink trước đó. Export sink cần chính sách riêng.

**“Đổi sang XLSX tự động an toàn.”** — Chỉ an toàn khi **ghi đúng cell type** và không chấp nhận formula tùy ý qua API khác.

**“Security warning của Excel là đủ.”** — Cảnh báo và default thay đổi theo phiên bản, môi trường và lựa chọn người dùng. Phòng vệ chính nên nằm trong output pipeline.

## 28. Tổng kết

**CSV formula injection** xảy ra khi dữ liệu text từ nguồn ít tin cậy được **phần mềm bảng tính diễn giải như công thức** sau khi được xuất vào CSV. Đây là một dạng **second-order injection** phổ biến: dữ liệu được lưu hợp lệ trong DB hoặc logs, được serialize đúng thành CSV, nhưng trở nên có ngữ nghĩa mới khi người dùng mở bằng spreadsheet.

Phải phân biệt **CSV quoting/escaping** (bảo vệ cột và hàng) với **spreadsheet cell-type policy** (bảo vệ text khỏi bị diễn giải thành formula). Các dấu mở đầu như `=`, `+`, `-`, `@` và những biến thể whitespace/control nên được cân nhắc, nhưng **không có một danh sách ký tự hay dấu nháy đơn bảo đảm an toàn cho mọi Excel/Calc/Sheets và mọi vòng save/reopen**.

Khi mục đích là xem dữ liệu trong Excel, ưu tiên **XLSX với các trường chưa tin cậy được ghi thành text cells**. Khi bắt buộc dùng CSV, xác định rõ **consumer và dialect**, dùng CSV writer chuẩn, validation theo schema, một chiến lược text handling đã test, cùng integration/round-trip tests. Đừng để một công thức xuất hiện chỉ vì người dùng có quyền sửa một trường mô tả.

Cuối cùng, bảo vệ formula không thay thế **authorization, log record safety, xử lý secret, quyền tải báo cáo và giới hạn tài nguyên**. Một báo cáo có cell types đúng vẫn có thể lộ dữ liệu nếu export sai phạm vi.

Câu hỏi quan trọng nhất khi code review: **“Khi trường text do người dùng điều khiển đi qua CSV export và được mở trong spreadsheet thực tế, nó còn là *văn bản*, hay đã bị nâng thành *công thức* — và chúng ta đã kiểm chứng điều đó sau cả lần lưu/mở lại chưa?”**
