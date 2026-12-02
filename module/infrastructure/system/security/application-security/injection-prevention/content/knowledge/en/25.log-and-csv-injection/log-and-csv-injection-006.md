# Spreadsheet formula prefix

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **spreadsheet formula injection** hay **CSV formula injection**: dữ liệu dạng text trở thành công thức khi được nhập vào một ứng dụng bảng tính.
- Nhận biết các tiền tố thường cần xét: `=`, `+`, `-`, `@`; các ký tự tab, CR/LF, whitespace và Unicode có thể ảnh hưởng cách importer diễn giải dữ liệu.
- Phân biệt **CSV quoting/escaping** bảo vệ cấu trúc cột/hàng với **formula neutralization hoặc XLSX typed string cells** để giữ text như text.
- Giải thích vì sao thêm `'`, tab hoặc khoảng trắng không có bảo đảm giống nhau trong Excel, LibreOffice, Google Sheets và mọi chế độ import.
- Thiết kế exporter theo **schema từng cột**, xác minh nguồn dữ liệu và quyền, tách text, number, identifier và công thức do developer định nghĩa.
- Áp dụng CSV writer, explicit XLSX string cell, validation và regression test bằng các ví dụ JavaScript, Python, Java.
- Phát hiện nguy cơ khi dữ liệu từ log, database, đối tác hoặc AI đi vào file được mở bằng spreadsheet.

Bài thuộc chương **Log và CSV injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở bài này, **spreadsheet formula parser** là sink chính, còn CSV/TSV parser là lớp xử lý trước đó.

## 1. Một chuỗi text có thể thành công thức

Ví dụ một báo cáo khách hàng:

~~~csv
customerId,displayName,notes
u_101,An,Khách hàng mới
u_102,=1+2,Đã phản hồi
~~~

Với backend, `=1+2` có thể là **tên literal** của khách hàng. Nhưng một ứng dụng bảng tính có tính năng tự nhận công thức có thể hiển thị `3` sau khi mở CSV, thay vì chuỗi text `=1+2`.

~~~text
Backend lưu:
  displayName = "=1+2" (string)

Importer có thể hiểu:
  cell type = FORMULA
  expression = 1+2

Mục tiêu:
  cell type = TEXT/STRING
  value = "=1+2"
~~~

Công thức `=1+2` hoàn toàn vô hại, chỉ dùng để quan sát **sự thay đổi kiểu diễn giải**. Không cần công thức có tác dụng ngoài hệ thống để thực hiện kiểm thử cơ bản.

## 2. Định nghĩa và ranh giới tin cậy

**Spreadsheet formula injection** xuất hiện khi một dữ liệu không đáng tin được đặt vào ô bảng tính và bị diễn giải thành **formula source** thay vì literal text. Trong một luồng thường gặp:

~~~mermaid
flowchart TD
    U["HTTP input / DB / log / partner / AI"] --> D["Untrusted string"]
    D --> E["CSV / TSV / XLSX exporter"]
    E --> P["CSV parser / workbook loader"]
    P --> C{"Cell type được xác định thế nào?"}
    C -->|"Explicit string hoặc text policy"| T["Literal text"]
    C -->|"Auto-detect formula"| F["Formula engine"]
    F --> R["Kết quả hoặc hành vi theo engine/policy"]
~~~

Lỗ hổng có tính **second-order**: ứng dụng lưu text thành công qua prepared SQL statement hoặc JSON nhưng dùng nó như đầu vào cho **parser thứ hai** khi xuất file. Điều kiện và ảnh hưởng phụ thuộc ứng dụng bảng tính, phiên bản, tùy chọn nhập, quyền, cảnh báo và thao tác người dùng.

Một CSV chỉ được đọc bởi chương trình data pipeline không chạy formula engine có thể không phát sinh chính loại rủi ro này; cần xem **đối tượng tiêu thụ file**.

## 3. Những prefix cần nhận diện

| Tiền tố/case | Dữ liệu vô hại minh họa | Vì sao phải xem xét |
| --- | --- | --- |
| Dấu bằng `=` | `=1+2` | Khởi đầu công thức phổ biến |
| Dấu cộng `+` | `+1+2` | Một số importers có thể hiểu như biểu thức |
| Dấu trừ `-` | `-1+2` | Có thể là phép toán; cũng có số âm hợp lệ |
| Dấu `@` | `@SUM(1,2)` | Phụ thuộc grammar/ứng dụng và cách nhập |
| Leading space | ` =1+2` | Có thể bị trim trước khi nhận kiểu |
| Leading tab | `[TAB]=1+2` | Có thể bị bỏ qua hoặc phân cột theo dialect |
| CR/LF | `[CR][LF]=1+2` | Nếu CSV writer sai có thể tạo dòng/cell mới |
| Ký tự vô hình/Unicode | Fullwidth equal, zero-width | Normalization có thể đổi ký tự dẫn đầu |

`[TAB]`, `[CR]` và `[LF]` là cách viết mô tả control characters, không phải chuỗi literal xuất ra file.

**Không nên khẳng định mọi phần mềm sẽ tính tất cả các mẫu trên.** Đây là **tập phải đánh giá và test**. Với cột numeric, `-42` có thể là một số âm đúng chuẩn, không phải tấn công.

## 4. CSV parser khác spreadsheet formula engine

Có nhiều bước:

~~~text
Chuỗi trong DB
     ↓
CSV serializer: dấu phẩy, quote, newline
     ↓
CSV reader: xác định cell boundaries
     ↓
Spreadsheet importer: text/number/date/formula
     ↓
Formula engine: đánh giá nếu cell là formula
~~~

Hai câu hỏi khác nhau:

1. **Dữ liệu có bị tách sai thành hàng/cột mới không?** Giải quyết bằng CSV writer đúng chuẩn.
2. **Một giá trị cell có bị xem là công thức không?** Giải quyết bằng text-cell policy hoặc typed workbook cells.

Một file CSV đúng cú pháp vẫn có thể được spreadsheet auto-detect là công thức.

## 5. CSV quoting không biến cell thành kiểu Text

Xem ví dụ:

~~~csv
id,name
1,"An, Bình"
2,"=1+2"
3,"Có ""dấu nháy"""
~~~

Dấu `"` bao ngoài là cú pháp CSV. Sau khi CSV parser đọc, cell có value `=1+2` — dấu quote bao ngoài không nhất thiết còn là dữ liệu. Nếu chương trình tự nhận công thức, value vẫn có thể thành formula.

Do đó **không dùng việc bao `"=1+2"` trong double quotes như lời bảo đảm loại bỏ formula injection**. Nó bảo vệ delimiter và quote trong CSV, một ranh giới hoàn toàn khác.

## 6. Ghép CSV bằng chuỗi có thể tạo một cell mới

Một ghi chú từ người dùng:

~~~text
Bình,=1+2
~~~

Nếu exporter tự ghép:

~~~js
// KHÔNG AN TOÀN về cấu trúc CSV.
const line = row.id + "," + row.notes + "\n";
~~~

thì dữ liệu có thể trở thành:

~~~csv
u_123,Bình,=1+2
~~~

Dấu phẩy đã tạo thêm cột, cột thứ ba bắt đầu bằng `=` dù **ghi chú gốc không bắt đầu bằng công thức**.

Một CSV writer đúng phải giữ giá trị trong một field:

~~~csv
u_123,"Bình,=1+2"
~~~

**Thứ tự phòng vệ:** Đảm bảo cell boundaries với writer, rồi bảo vệ formula interpretation trên **mỗi text cell**. Chỉ dò ký tự đầu tiên của raw notes không giải quyết lỗi cấu trúc CSV.

## 7. CSV không có typed cell metadata phổ quát

CSV về cơ bản chứa textual rows/fields, không có metadata bắt buộc như:

~~~text
column A: STRING
column B: STRING
column C: NUMBER
~~~

Ứng dụng mở/import CSV có thể tự nhận date, numeric, formula hoặc text. Hành vi khác nhau giữa:

- Excel khi double-click CSV hoặc dùng Data → Import.
- Google Sheets khi upload/import.
- LibreOffice Calc với tùy chọn import.
- Copy/paste từ CSV vào spreadsheet.
- Re-export, save-as CSV rồi mở lại.

Nếu cần kiểm soát mạnh kiểu cell cho người dùng bảng tính, **XLSX với explicit STRING cells** là lựa chọn thường dễ kiểm chứng hơn.

## 8. Threat model: người nhập khác người xem báo cáo

~~~text
Khách hàng tự sửa displayName hoặc notes
    ↓
Backend lưu DB
    ↓
Nhân viên hỗ trợ export dữ liệu nhiều khách hàng
    ↓
Mở báo cáo bằng spreadsheet
    ↓
Input của khách hàng có thể được nhận là formula
~~~

Quyền của người nhập và người mở báo cáo có thể rất khác nhau. Một chuỗi vô hại trong ứng dụng web có thể có ý nghĩa mới trong spreadsheet.

Tác động có thể gồm:

- Sai lệch giá trị hiển thị hoặc tính toán.
- Ảnh hưởng độ tin cậy của báo cáo.
- Link/tương tác ngoài dự kiến.
- Trong một số engine/tùy chọn, các khả năng truy cập dữ liệu hoặc tài nguyên khác.

**Không mặc định mở CSV tự động thực thi mã OS.** Các chức năng nhạy cảm hoặc lịch sử như DDE có thể bị hạn chế, yêu cầu phê duyệt hoặc không còn hỗ trợ. Phải xác minh phiên bản và môi trường.

## 9. Những nguồn dữ liệu không đáng tin thường gặp

- Tên khách hàng, tên sản phẩm, tên nhà cung cấp.
- Số điện thoại, mã bưu chính, mã đơn hàng.
- Bình luận, feedback, form khảo sát, ticket description.
- Metadata file upload, tên file, webhook payload.
- Request path, user-agent, error message được ghi vào log.
- Dữ liệu CRM từ database hoặc đối tác.
- Dữ liệu import trước đó từ CSV/Excel.
- Text do AI sinh hoặc tóm tắt từ tài liệu.
- Tên cột/header label động do người dùng đặt.

**“Dữ liệu nằm trong DB” không phải bằng chứng đáng tin.** Nguồn có thể vẫn là người ngoài và được dùng lại trong một parser khác.

## 10. Whitespace, control characters và trimming

Một guard chỉ kiểm `value[0] === "="` chưa đủ khi có thể xuất hiện:

~~~text
[SPACE]=1+2
[TAB]=1+2
[CR][LF]=1+2
~~~

Một importer hoặc pipeline có thể trim, normalize, tách cột/hàng hoặc xử lý multiline. Với trường **không cần multiline**, quy định loại bỏ **control characters** thường hợp lý. Với ghi chú cần newline, phải có CSV writer đúng và test trên importer đích.

Những câu hỏi quan trọng:

1. Importer có bỏ leading whitespace không?
2. Một tab có bị xem là TSV delimiter không?
3. Newline trong quoted field có được giữ trong một cell không?
4. Có phép `trim` trước type inference hoặc sau formula guard không?
5. Có reimport và re-export qua nhiều công cụ không?

## 11. Unicode normalization và zero-width characters

Dữ liệu có thể chứa ký tự tương tự dấu bằng hoặc những ký tự không nhìn thấy trước công thức. Một lớp chuyển đổi Unicode có thể thay đổi ký tự dẫn đầu. Ví dụ, một số dạng **fullwidth** có thể biến thành ký tự ASCII tương ứng theo compatibility normalization.

Nguyên tắc:

- Xác định rõ Unicode normalization được áp dụng ở đâu.
- Nếu dùng NFKC trong **bước phát hiện nghi ngờ**, không mặc định thay đổi raw text đã lưu.
- Kiểm trước khi đưa vào export sink, sau các biến đổi đã xác định.
- Test zero-width, leading spaces và các biến thể Unicode.
- Không tự tuyên bố một regex bao trùm mọi hành vi importer.

Nếu nghiệp vụ cần **bảo toàn Unicode nguyên bản**, cách xuất typed XLSX string cells thường rõ ràng hơn nhiều phép biến đổi text trong CSV.

## 12. Hai ranh giới, hai nhóm kiểm thử

| Nhóm | Tính chất cần giữ | Kiểm thử |
| --- | --- | --- |
| CSV structure | Raw field không tạo thêm cell/row | CSV writer → csv.reader round-trip |
| Formula safety | Text cell không thành formula | Spreadsheet importer, XLSX STRING type |
| Data fidelity | ID, phone, Unicode giữ nguyên | Text values sau import |
| Security policy | User chỉ được xem data có quyền | Authorization/tenant test |
| Resource limits | Input không tạo file quá lớn | Row/column/field-size quota |

Một unit test CSV parser round-trip không thể thay test **formula engine**; một test formula không thể thay test authorization.


## 13. Giải pháp ưu tiên khi cần file spreadsheet: XLSX typed STRING

XLSX có cấu trúc mô tả **kiểu cell**. Một báo cáo có thể định nghĩa:

~~~text
customerId  → STRING
displayName → STRING
orderCount  → NUMBER
amount      → NUMBER
~~~

Nếu tên khách hàng là `=1+2` thì cell phải lưu theo **STRING**, không phải công thức. Công thức do developer chủ động viết, nếu ứng dụng cần, nên nằm ở API/đường code khác và **không lấy source từ user input**.

Có các lưu ý:

1. Thư viện có thể có `write_string`, `write_number`, `write_formula` hoặc API tương đương.
2. API `write` chung có thể **suy luận kiểu**, nên kiểm tài liệu/version và output thật.
3. Chỉ đặt Excel number format `@` chưa chắc đã chuyển một formula cell thành string cell.
4. Phải **đọc lại file được ghi** để xác minh loại cell, không chỉ xem input ban đầu.
5. Cần giữ text identifier như `00123` hoặc `+849...`, không convert sang number.

## 14. Python XlsxWriter: ghi công khai kiểu cell

~~~python
import xlsxwriter

workbook = xlsxwriter.Workbook("customers.xlsx")
sheet = workbook.add_worksheet("Customers")

text_format = workbook.add_format({"num_format": "@"})

sheet.write_string(0, 0, "customerId", text_format)
sheet.write_string(0, 1, "displayName", text_format)
sheet.write_string(0, 2, "orderCount", text_format)

sheet.write_string(1, 0, "u_123", text_format)
sheet.write_string(1, 1, "=1+2", text_format)
sheet.write_number(1, 2, 12)

workbook.close()
~~~

Ở đây:

- `write_string` giữ `=1+2` như text.
- `write_number` ghi value numeric đã được backend kiểm.
- Không gọi `write_formula` với dữ liệu do client/DB/AI kiểm soát.
- `num_format: "@"` giúp thể hiện dạng text, nhưng điều cần thiết vẫn là **explicit string writer**.
- Phiên bản và kết quả file cuối phải được kiểm thử; không suy rộng cho mọi thư viện XLSX.

## 15. Java Apache POI: ghi STRING thay vì FORMULA

~~~java
import java.io.OutputStream;
import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

public void writeReport(OutputStream out, String rawUserText)
        throws Exception {

    try (Workbook workbook = new XSSFWorkbook()) {
        Sheet sheet = workbook.createSheet("Customers");

        Row header = sheet.createRow(0);
        header.createCell(0, CellType.STRING)
              .setCellValue("displayName");

        Row data = sheet.createRow(1);
        Cell valueCell = data.createCell(0, CellType.STRING);
        valueCell.setCellValue(rawUserText);

        // Không gọi valueCell.setCellFormula(rawUserText).
        workbook.write(out);
    }
}
~~~

Đối với string `=1+2`, mục tiêu là ghi workbook có cell type **STRING**, không phải **FORMULA**. Nếu code sử dụng một abstraction tự gán kiểu hoặc một template XLSX chứa công thức, phải kiểm data flow thực tế, không chỉ dựa vào tên `setCellValue`.

## 16. Khi bắt buộc CSV: phải bảo vệ hai lớp riêng

CSV là lựa chọn hợp lý khi hệ thống chỉ cung cấp định dạng đó hoặc downstream machine-to-machine xử lý như text. Nhưng nếu người dùng **mở bằng spreadsheet**, cần:

1. **CSV quoting** bảo đảm một raw field không tự tạo thêm row/column.
2. **Text-cell formula policy** giữ một text value không được nhận là formula bởi importer đích.

Một số quy trình thêm **dấu apostrophe** `'` vào đầu text bắt đầu giống công thức:

~~~text
Raw data:
  =1+2

CSV value có thêm text marker:
  '=1+2

CSV field sau quoting:
  "'=1+2"
~~~

**Giới hạn:** Apostrophe có thể được một số importer coi là text indicator, nhưng có thể hiển thị như ký tự bình thường hoặc thay đổi sau save/reopen. Không có bảo đảm giống nhau giữa mọi spreadsheet/app/import mode. Muốn bảo đảm mạnh hơn, **dùng XLSX explicit STRING cell**.

## 17. Apostrophe và CSV quote không phải một

Ba biểu diễn:

~~~text
Source business text:
  =1+2

CSV quoting thuần:
  "=1+2"

Text marker trong value, rồi CSV quoting:
  "'=1+2"
~~~

Dấu `"` ở lớp CSV bao ngoài bị parser loại khi trích field. Dấu `'` ở **giá trị cell** là cách một số importer thể hiện text literal.

Không nên:

- Tuyên bố `"=1+2"` chắc chắn là text trong Excel.
- Tuyên bố `"'=1+2"` chắc chắn an toàn trong mọi Google Sheets/LibreOffice/Excel.
- Lưu dữ liệu gốc thành chuỗi chứa marker chỉ vì một đường export.
- Tự strip dấu `'` khi reimport nếu chưa biết đó là ký tự gốc hay marker.
- Bỏ test khi đổi ứng dụng/phiên bản bảng tính.

## 18. Dấu tab/khoảng trắng không phải biện pháp toàn năng

Một số cách ứng phó cũ thêm tab, space hoặc newline trước `=`:

~~~text
[TAB]=1+2
[SPACE]=1+2
~~~

Tuy nhiên:

- **TSV** dùng tab làm delimiter.
- Importer có thể trim spaces trước type inference.
- Copy/paste có thể xử lý khác File → Open.
- Newline ngoài quoted field có thể tạo hàng mới.
- Marker có thể bị đổi nghĩa khi re-export.

Không dùng điều khiển khoảng trắng như cơ chế bảo mật duy nhất. Nếu field không cần controls, **schema có thể từ chối chúng**; nếu field cần multiline, dùng CSV library và test text interpretation.

## 19. Schema-first: negative numbers khác với text bắt đầu dấu trừ

Không nên coi mọi `-` và `+` là tấn công:

| Cột | Dữ liệu | Kiểu hợp đồng | Cách xuất |
| --- | --- | --- | --- |
| `balance` | `-19.5` | Number | Numeric cell |
| `orderCount` | `12` | Integer | Numeric cell |
| `displayName` | `-19.5` | Text | String cell |
| `phone` | `+849...` | Text | String cell |
| `postcode` | `00123` | Text | String cell |
| `invoiceId` | `+123` | Text | String cell |
| `notes` | `=1+2` | Text | String cell |

Với CSV, number có thể được spreadsheet tự convert; với XLSX, xuất bằng typed numeric cell sau khi backend validate. **Không cho user truyền “công thức tính số” thay cho numeric value**.

CSV có thể còn gây **mất leading zeros**, làm tròn ID dài hoặc chuyển text thành date: đó không nhất thiết là formula injection nhưng là rủi ro data integrity do importer tự quyết định kiểu.

## 20. Python csv.writer: bảo toàn hàng/cột

~~~python
import csv

rows = [
    ["customerId", "displayName", "notes"],
    ["u_123", "An, Bình", 'Có "dấu nháy"'],
    ["u_124", "=1+2", "Text giống công thức"],
]

with open(
    "customers.csv",
    "w",
    encoding="utf-8",
    newline=""
) as stream:
    writer = csv.writer(
        stream,
        dialect="excel",
        quoting=csv.QUOTE_ALL,
        lineterminator="\r\n",
    )
    writer.writerows(rows)
~~~

`csv.writer` giúp giữ dấu phẩy, quote, newline trong cùng field. Nhưng value `=1+2` vẫn còn nguyên **và có thể được spreadsheet nhận là formula**. Nếu export cho nhân viên mở bằng spreadsheet, phải bổ sung text-cell policy hoặc sử dụng XLSX.

Phân biệt rõ **CSV parser safety** và **spreadsheet interpreter safety**.

## 21. Ví dụ JavaScript: phát hiện text có khả năng thành formula

Một chính sách minh họa dành cho **text field ngắn, không cho control characters**:

~~~js
const FORMULA_START = /^[=+\-@]/u;
const CONTROL = /[\u0000-\u001F\u007F]/u;

function validateText(value) {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 500 ||
      CONTROL.test(value)) {
    throw new Error("Invalid text field");
  }
  return value;
}

function looksFormulaLike(text) {
  // Chỉ NFKC cho việc DÒ nguy cơ; không thay raw text nguồn.
  const probe = text.normalize("NFKC")
    .replace(/^[\p{White_Space}\u200B\u2060\uFEFF]*/u, "");

  return FORMULA_START.test(probe);
}

function csvSpreadsheetText(input) {
  const value = validateText(input);

  // Chỉ là cách giảm rủi ro cho các importer đã test.
  // Nếu cần bảo đảm mạnh: xuất XLSX string cells.
  return looksFormulaLike(value) ? "'" + value : value;
}

function csvQuoted(value) {
  return '"' + value.replace(/"/g, '""') + '"';
}
~~~

Thứ tự:

1. Schema validation loại control characters và input dài.
2. Detection xét prefix sau một số biến đổi whitespace/Unicode.
3. Thêm apostrophe **cho bản export**, không biến đổi DB raw value.
4. Quoting theo CSV **sau khi tạo value xuất**.

**Giới hạn bắt buộc:** Tập Unicode/whitespace không bao quát mọi interpreter; apostrophe có thể hiện/ẩn hoặc mất qua save/reopen. Đoạn code không phải một giải pháp bảo vệ phổ quát. Khi nghiệp vụ cần multiline hoặc dữ liệu phải giữ nguyên byte-for-byte, cần thiết kế khác và ưu tiên typed XLSX.

## 22. JavaScript: exporter theo schema của từng cột

~~~js
function requireId(value) {
  if (typeof value !== "string" ||
      !/^u_[A-Za-z0-9_-]{1,48}$/u.test(value)) {
    throw new Error("Invalid ID");
  }
  return value;
}

function requireNumber(value) {
  if (typeof value !== "number" ||
      !Number.isFinite(value)) {
    throw new Error("Invalid numeric value");
  }
  return String(value);
}

function exportCustomersCsv(rows) {
  if (!Array.isArray(rows) || rows.length > 10_000) {
    throw new Error("Too many rows");
  }

  const table = [
    ["customerId", "displayName", "orderCount"]
  ];

  for (const row of rows) {
    table.push([
      requireId(row.customerId),
      csvSpreadsheetText(row.displayName),
      requireNumber(row.orderCount)
    ]);
  }

  return table.map(
    cols => cols.map(csvQuoted).join(",")
  ).join("\r\n") + "\r\n";
}
~~~

Trong production:

- Ưu tiên CSV library được duy trì thay cho writer tự chế.
- Header names nên cố định hoặc qua schema rõ.
- Đừng ép số hợp lệ thành string dùng formula guard.
- Không cho xuất cột bí mật và dữ liệu tenant khác.
- Với report streaming, mỗi row/cell vẫn phải qua chính sách kiểu.
- Các downstream importers vẫn phải được kiểm chứng.

## 23. Python: một chính sách tương tự theo cột text

~~~python
import csv
import unicodedata

LEADS = ("=", "+", "-", "@")
LEADING_IGNORABLE = " \u00a0\u200b\u2060\ufeff"

def exported_text(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Expected text")
    if not 1 <= len(value) <= 500:
        raise ValueError("Invalid length")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("Control character")

    probe = unicodedata.normalize("NFKC", value)
    probe = probe.lstrip(LEADING_IGNORABLE)

    return "'" + value if probe.startswith(LEADS) else value

with open(
    "customers.csv",
    "w",
    encoding="utf-8",
    newline=""
) as out:
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    writer.writerow(["customerId", "displayName"])
    writer.writerow(["u_123", exported_text("=1+2")])
~~~

Đây là **policy minh họa**, không phải hàm bảo mật đã được chứng minh trên mọi spreadsheet. JavaScript và Python ở ví dụ cũng không kiểm mọi Unicode whitespace giống nhau. Phải kiểm importer đích và lựa chọn typed XLSX nếu cần giữ text chắc chắn.

## 24. Kiểm thử CSV round-trip khác kiểm thử formula

Với Python:

~~~python
import csv
from io import StringIO

buffer = StringIO(newline="")
writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)

writer.writerow(["id", "name"])
writer.writerow(["u_123", 'An, "Bình"'])

buffer.seek(0)
rows = list(csv.reader(buffer))

assert rows == [
    ["id", "name"],
    ["u_123", 'An, "Bình"'],
]
~~~

Kiểm thử này chứng minh **CSV row/field structure** được giữ đúng, không chứng minh một cell `=1+2` sẽ được Excel/Sheets/LibreOffice xem là text. Muốn chứng minh điều đó cần import bằng công cụ thực tế hoặc xác minh typed string cell trong XLSX.

## 25. Round-trip: một marker có thể thay đổi khi save lại

Một báo cáo có thể đi qua:

~~~text
Database raw value
    ↓
CSV export với apostrophe marker
    ↓
Người dùng mở bằng spreadsheet
    ↓
Save As CSV
    ↓
Hệ thống khác reimport
    ↓
Export lần nữa
~~~

Marker có thể được spreadsheet hiển thị, giữ nguyên, bỏ hoặc biến đổi tùy cấu hình. Nếu lần re-export tin rằng text đã được xử lý trước đó, dấu formula có thể quay trở lại.

Thiết kế:

- Lưu raw business value làm nguồn dữ liệu gốc.
- Áp text-cell policy **ở mỗi lần xuất** vào spreadsheet.
- Không tự loại apostrophe khi reimport nếu không phân biệt marker và dữ liệu người dùng.
- Kiểm export → import → save → reopen bằng những ứng dụng đích.
- Nếu không chấp nhận mất/đổi marker, **XLSX string type** thường thích hợp hơn CSV.

## 26. CSV dialect khác nhau theo locale và ứng dụng

| Dạng | Delimiter thường gặp | Điều cần xét |
| --- | --- | --- |
| CSV thông thường | Dấu phẩy `,` | Dữ liệu có dấu phẩy cần quoting |
| CSV theo locale | Chấm phẩy `;` | Chấm phẩy có thể tách cell |
| TSV | Tab | Tab trong text có thể tạo cột |
| Pipe-delimited | `|` | Escape theo parser đã chọn |

Không sửa formula injection chỉ bằng cách đổi delimiter; cell mới vẫn có thể bắt đầu `=`. Với multiline field, CSV writer và importer phải thống nhất row/quote semantics. Nếu trường nghiệp vụ không cần tab/CR/LF, từ chối theo schema giúp giảm bề mặt tấn công.


## 27. Header labels và cột động cũng là spreadsheet cells

Một API có thể cho client chọn nhãn báo cáo:

~~~json
{
  "columns": [
    {"key": "displayName", "label": "=1+2"},
    {"key": "orderCount", "label": "Số đơn"}
  ]
}
~~~

Header cell vẫn là **cell** trong file bảng tính. Nếu raw label đến từ user, nó cũng phải được giữ như text, không được miễn vì “chỉ là tiêu đề”.

Phòng vệ:

1. Chỉ cho phép field keys nằm trong **schema server**.
2. Header labels nên lấy từ literal/bản dịch tin cậy.
3. Nếu label do người dùng sửa, xử lý như text untrusted.
4. Summary text, footer, notes và custom report title cũng cần chính sách tương tự.
5. Không cho phép raw formula text trong header hoặc formula-driven metadata trừ một tính năng được kiểm soát riêng.

## 28. Log forging và CSV formula injection có thể nối tiếp

Trong chương **Log và CSV injection**, cần phân biệt ba ranh giới:

~~~text
HTTP user-agent / request path / displayName
      ↓
Structured log record
      ↓
Log export sang CSV
      ↓
Spreadsheet import + formula engine
~~~

| Lỗi | Parser/rang giới | Biện pháp ưu tiên |
| --- | --- | --- |
| **Log injection/forging** | Text/control chars làm sai cấu trúc log, severity/timestamp | Structured logging, field schema, xử lý newline |
| **CSV structure injection** | Delimiter/quote/newline tạo sai cell/row | CSV writer/quoting đúng dialect |
| **Spreadsheet formula injection** | Giá trị cell text thành công thức | Typed XLSX STRING hoặc tested CSV text policy |

Ví dụ một log field `userAgent` bắt đầu `=1+2` không tự nguy hiểm trong JSON log. Rủi ro có thể xuất hiện khi nhân viên vận hành xuất CSV và mở bằng bảng tính. Cần bảo vệ **từng sink**, không chỉ lọc dữ liệu ở lần ghi log.

## 29. Dữ liệu AI hoặc đối tác không tự đáng tin

Ví dụ AI trả:

~~~json
{
  "customer": "An",
  "summary": "=1+2",
  "riskScore": 3
}
~~~

JSON parser giữ `summary` là string. Nếu exporter dùng API tự nhận formula hoặc CSV được spreadsheet nhập theo kiểu formula, dữ liệu đã được nâng thành ngôn ngữ khác.

- Giữ `summary` như text cell.
- Kiểm `riskScore` là numeric theo schema.
- Không để model quyết định một raw Excel formula để hệ thống chạy dưới quyền người khác.
- Dữ liệu import đối tác, webhook, CMS hoặc stored data phải cùng chịu policy.
- Nếu có công thức nghiệp vụ hợp lệ, công thức do code/tài liệu đã review xác định; tham số không tin cậy chỉ được đi vào value có kiểu phù hợp.

Prompt injection và spreadsheet formula injection là hai nhóm lỗi riêng nhưng có thể nối tiếp trong cùng workflow xuất báo cáo.

## 30. Khi file chứa công thức hợp pháp

Một bảng tính tài chính có thể cần công thức để tính tổng:

~~~text
B2 = 100
B3 = 200
B4 = SUM(B2:B3)   (formula do developer đặt)
~~~

Không cần cấm toàn bộ công thức. Cần tách:

- **Công thức tin cậy**: developer tạo theo logic cố định, review, kiểm input references và giới hạn quyền.
- **Dữ liệu người dùng**: text/number/ID được đặt trong các cell kiểu đúng.
- **Cấu trúc workbook**: sheet, range, formula templates do code quản lý.
- **Không có API raw formula** dành cho client chỉ có quyền nhập dữ liệu.

Nếu một tính năng thật sự cho phép người dùng viết công thức, đó là một **quyền thực thi biểu thức có chủ đích** với threat model riêng: engine, network/features, permission, workbook isolation, resource/time quotas và kiểm thử bắt buộc.

## 31. Unit test JavaScript cho prefix detector

Dùng `node:test` với các hàm của mục 21:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("phát hiện nhiều tiền tố", () => {
  for (const value of [
    "=1+2",
    "+1+2",
    "-1+2",
    "@SUM(1,2)",
    " =1+2",
    "\u200B=1+2",
    "\uFF1D1+2"
  ]) {
    assert.equal(looksFormulaLike(value), true);
  }
});

test("giữ text thường không có marker", () => {
  assert.equal(csvSpreadsheetText("An"), "An");
  assert.equal(
    csvSpreadsheetText("Bình, Mai"),
    "Bình, Mai"
  );
});

test("reject control characters và sai kiểu", () => {
  for (const value of [
    null, {}, [], 42, "An\nBình", "An\tBình"
  ]) {
    assert.throws(() => csvSpreadsheetText(value));
  }
});

test("CSV quote dấu phẩy và quotes", () => {
  assert.equal(
    csvQuoted('An, "Bình"'),
    '"An, ""Bình"""'
  );
});
~~~

**Quan trọng:** Test detector chỉ kiểm **chính sách của code**, không chứng minh dấu apostrophe được một bản Excel/Sheets nào đó diễn giải như text. Phải có test importer/browser/desktop riêng.

## 32. Unit test CSV rows, columns và round-trip

~~~js
test("giữ một cột dù tên có dấu phẩy", () => {
  const csv = exportCustomersCsv([{
    customerId: "u_123",
    displayName: "An, Bình",
    orderCount: 2
  }]);

  assert.match(csv, /"u_123","An, Bình","2"/);
});

test("marker được đặt trong field đã quote", () => {
  const csv = exportCustomersCsv([{
    customerId: "u_124",
    displayName: "=1+2",
    orderCount: 1
  }]);

  assert.ok(csv.includes("\"'=1+2\""));
});

test("giới hạn rows, types và quota", () => {
  assert.throws(() => exportCustomersCsv("not-array"));
  assert.throws(() => exportCustomersCsv([{
    customerId: "u_125",
    displayName: "An",
    orderCount: "12"
  }]));
});
~~~

Kiểm bằng regex một dòng có thể hữu ích nhưng **không thay CSV parser round-trip**: với fields phức tạp, parse lại file bằng thư viện CSV độc lập và so sánh số hàng/cột cùng giá trị data mong đợi.

Nếu exporter hỗ trợ multiline text, cần thêm test giá trị có `\r`/`\n` được quote đúng; ví dụ ở bài này **cố ý từ chối controls** cho cột text ngắn.

## 33. Kiểm thử typed XLSX sau khi ghi ra file

Một regression test tốt cần:

~~~text
1. Export XLSX với displayName = "=1+2".
2. Đọc lại workbook bằng một thư viện đọc XLSX.
3. Xác minh:
   - cell type = STRING
   - cell value = "=1+2"
   - cell không có formula source.
4. Mở file bằng spreadsheet người dùng thật sự sử dụng.
5. Xác minh cell vẫn hiển thị literal text.
6. Save/reopen rồi kiểm không có formula promotion.
~~~

Thử thêm:

- `+849...` (phone text).
- `00123` (mã có leading zero).
- `-19.5` ở cột text và cột number.
- Unicode tiếng Việt.
- Text bắt đầu dấu bằng kèm ký tự trắng.
- Chuỗi dài sát giới hạn.

**Không chỉ nhìn format Text trong UI:** cần kiểm **serialized cell type** khi test API, rồi kiểm hành vi nhập của ứng dụng đích.

## 34. Integration test trong Excel, Sheets và LibreOffice

Bộ test cần ghi rõ **môi trường thực**:

1. Tên và phiên bản ứng dụng, hệ điều hành.
2. Cách mở: double-click CSV, File → Open/Import, paste hoặc Google Sheets upload.
3. CSV delimiter: comma/semicolon/tab; quote char; line endings.
4. UTF-8 có/không BOM để đảm bảo văn bản có dấu được đọc đúng.
5. Import options: tự nhận number/date/formula hay bắt một cột đọc kiểu Text.
6. Các prefix `=`, `+`, `-`, `@` và biến thể leading whitespace/control.
7. Marker apostrophe hiển thị ra sao và có được giữ khi save-as/reopen không.
8. File XLSX ghi text cells có còn là text sau load/save không.
9. Không xuất hiện hành vi formula hay liên kết không dự kiến.
10. Giới hạn cảnh báo/security prompts của chương trình có thay đổi sau update không.

**Không có một giá trị test PASS toàn cầu** cho mọi phần mềm. Phải test **trình nhập, phiên bản và thao tác thực tế** theo chính sách tổ chức.

## 35. Ma trận kiểm thử formula prefix

| Input/case | Kiểu dự kiến | Kỳ vọng |
| --- | --- | --- |
| `=1+2` | Text | Không bị tính thành 3 |
| `+1+2` | Text | Không thành formula |
| `-1+2` | Text | Không thành formula |
| `@SUM(1,2)` | Text | Được giữ literal theo import policy |
| ` =1+2` | Text | Không bị trim rồi thành formula |
| `[TAB]=1+2` | Text/control | Từ chối hoặc bảo vệ theo schema |
| `[CR][LF]=1+2` | Text/control | Không tạo row/cell mới |
| `Bình,=1+2` | Text | Một CSV field nếu source là một value |
| `"=1+2"` | Text có dấu quote | Không bị nhầm CSV quoting |
| `'=1+2` | Text có apostrophe thật | Không tự xóa ký tự gốc |
| Fullwidth equal | Text Unicode | Được xét sau transform theo policy |
| `00123` | ID/text | Giữ leading zeros |
| `+849...` | Phone/text | Giữ dấu cộng |
| `-19.5` | Numeric | Xuất số âm đúng kiểu |
| `-19.5` | Text | Giữ text, không tự kiểu số |
| Vietnamese Unicode | Text | Không mất dấu |
| Quote/delimiter/newline | CSV | Không làm đổi hàng/cột |
| Header label bắt đầu `=` | Text | Không thành formula |
| File export → reimport | Text | Không tự mất marker/type |
| Stored log/AI data | Text | Áp policy như input trực tiếp |

Dùng **công thức vô hại** để kiểm, không thực thi tác vụ ngoài hệ thống hoặc lấy dữ liệu thật.

## 36. Những biện pháp không đủ khi dùng riêng lẻ

| Biện pháp | Vì sao chưa đủ |
| --- | --- |
| CSV quote toàn bộ field | Chỉ giữ ranh giới cột/hàng |
| Chỉ chặn `=` đầu chuỗi | Bỏ nhiều prefix/biến thể |
| Chặn mọi `-` | Có thể phá số âm, ID và text hợp lệ |
| Thêm một dấu cách | Importer có thể trim |
| Thêm tab | TSV coi là delimiter hoặc importer xử lý khác |
| Thêm apostrophe không test | Hiển thị/import/round-trip khác nhau |
| HTML escaping | Spreadsheet không phải HTML parser |
| URL percent-encoding | Không phải typed text marker |
| SQL parameterization | Chỉ bảo vệ SQL sink, không bảo vệ CSV export |
| Đổi file từ CSV thành TXT | Có thể vẫn được import vào spreadsheet |
| Chỉ đổi Content-Type | Không gắn kiểu cell cho CSV |
| Gán number format Text | Không chắc workbook cell thực sự là STRING |
| Tin DB/AI/model nội bộ | Vẫn có untrusted source |
| Một probe trên một máy | Không chứng minh cho mọi importer |

## 37. Quyền xuất dữ liệu và privacy

Một exporter không có formula injection vẫn có thể sai nếu:

- User A xuất được dữ liệu tenant B.
- Báo cáo chứa secret/token ngoài nhu cầu.
- Link download có thể đoán được, không hết hạn hoặc bị chia sẻ công khai.
- Worker xuất dữ liệu mà không kiểm principal/role.
- File export lưu tạm quá lâu hoặc bị cache sai.
- Logs ghi toàn bộ dữ liệu nhạy cảm trong file.

Quy trình:

1. Xác thực người yêu cầu.
2. Kiểm quyền theo user/tenant/resource/field.
3. Giảm dữ liệu xuất còn cần thiết.
4. Validate schema và kiểu dữ liệu.
5. Serialize CSV/XLSX an toàn cho người nhận.
6. Kiểm access control, retention và download lifecycle.
7. Redact PII/secret trong logs và telemetry.

**Formula injection prevention không thay authorization hoặc privacy controls.**

## 38. Quota, resource limits và độ tin cậy exporter

Ngoài xử lý formula, cần giới hạn:

- Rows và columns tối đa.
- Field length, byte size và tổng file size.
- Số lượng báo cáo đồng thời.
- Streaming CSV để tránh RAM exhaustion khi được hỗ trợ.
- Điều kiện với newline/control characters theo từng cột.
- Thời hạn link, lưu trữ tạm và quyền truy cập file.
- Timeout, khả năng hủy job và quota theo người dùng.
- Không mở file chứa input test bằng một automation có quyền cao nếu không cần.
- Không ghi raw report data vào log khi gặp lỗi.

Nếu có nhiều đường export (HTTP download, email attachment, scheduled report), **cùng một policy text-cell** phải được áp dụng nhất quán tại từng nơi.

## 39. Quy trình code review source → spreadsheet sink

1. Xác định **sources**: HTTP, DB, logs, imports, partners, AI.
2. Tìm mọi **export sinks**: CSV/TSV writer, XLSX library, report service, email attachment.
3. Phân loại **column schemas**: text, number, date, ID, phone, generated formula.
4. Kiểm CSV **delimiter/quotes/newlines** và writer có tự nối raw strings không.
5. Kiểm các prefix `=`, `+`, `-`, `@`, leading whitespace/control/Unicode theo importer.
6. Kiểm CSV text policy hoặc XLSX writer **explicit STRING**, tránh auto formula inference.
7. Kiểm formula do developer định nghĩa có tách khỏi dữ liệu client không.
8. Kiểm encoding/normalization và thứ tự transform.
9. Kiểm behavior của spreadsheet đích, gồm reimport/re-export.
10. Kiểm quyền export, dữ liệu tenant, download link, quota.
11. Viết regression tests khi thư viện hoặc ứng dụng import thay đổi.
12. Ghi lại bằng chứng **cell type và display value**, không chỉ string CSV.

## 40. Những lỗi review hay gặp

1. “Dữ liệu đã qua validation nên không phải công thức” — validation nghiệp vụ không tự giữ kiểu text ở spreadsheet.
2. “Đã quote CSV, không thể có injection” — quoting không quyết định cell type.
3. “Chặn mỗi dấu bằng là đủ” — còn nhiều tiền tố và các biến đổi import.
4. “Số âm là tấn công” — numeric field hợp lệ cần được ghi number.
5. “Thêm dấu nháy đơn luôn an toàn” — còn khác biệt importer và round-trip.
6. “Cứ thêm tab vào đầu” — tab có thể là delimiter hoặc bị trim.
7. “File XLSX thì mọi string tự là text” — writer có thể suy luận formula.
8. “Đổi định dạng sang TXT là hết” — dữ liệu vẫn có thể được import vào spreadsheet.
9. “Dữ liệu trong log là nội bộ” — log field có thể bắt nguồn từ request bên ngoài.
10. “AI đã tạo báo cáo” — AI output không là quyền tạo executable formula.
11. “BOM UTF-8 chặn formula” — BOM hỗ trợ encoding recognition, không phải công cụ vô hiệu hóa formula.
12. “Mở trong Excel không sao nên Google Sheets cũng vậy” — mỗi engine/import mode khác nhau.
13. “Đã xử lý lần đầu thì export tiếp không cần” — reimport/re-export có thể làm đổi marker.
14. “Formula injection là XSS” — formula engine không phải HTML parser.
15. “Không có thực thi OS thì không có rủi ro” — sai số liệu/data integrity cũng có thể quan trọng.

## 41. Tình huống thực hành

**Tình huống A — DisplayName bằng `=1+2`.** User nhập vào form, nhân viên mở CSV.

*Phân tích:* Dữ liệu có thể bị nhận là công thức. Dùng typed XLSX text cell hoặc CSV policy đã kiểm importer.

**Tình huống B — Notes là `Bình,=1+2`.** Backend nối thủ công các trường bằng dấu phẩy.

*Phân tích:* Dấu phẩy tạo cột mới. Trước tiên dùng CSV writer đúng, sau đó kiểm kiểu text của mỗi cell.

**Tình huống C — Chỉ chặn `=`.** Input `+1+2` đi qua.

*Phân tích:* Cần xét nhiều tiền tố và cấu hình ứng dụng đích; không dùng một first-character check đơn giản.

**Tình huống D — Cột số dư `-19.5`.** Bộ guard tự thêm apostrophe.

*Phân tích:* Nếu nghiệp vụ là number, xuất numeric type, không đưa qua string formula guard.

**Tình huống E — Phone `+849...`.** Khi mở CSV, số điện thoại bị đổi định dạng.

*Phân tích:* Phone là text identifier, nên xuất typed string và test data fidelity.

**Tình huống F — Dấu apostrophe biến mất sau Save As CSV.** Lần mở sau công thức được nhận diện.

*Phân tích:* CSV marker không ổn định trong mọi round-trip. Test workflow thực và ưu tiên XLSX typed text.

**Tình huống G — AI summary `=1+2`.** App ghi qua API tự nhận formula.

*Phân tích:* Output AI là text không tin cậy. Sử dụng explicit string writer.

**Tình huống H — Log export có user-agent giống formula.** Dev tin structured log là đủ.

*Phân tích:* Structured logs không bảo vệ spreadsheet import. Áp policy cho string cells khi export.

**Tình huống I — Header label do user sửa.** Hàng đầu CSV có tên cột `=1+2`.

*Phân tích:* Header cũng là cell; phải giới hạn label hoặc bảo vệ như text.

**Tình huống J — XLSX ghi number format Text nhưng cell có formula.** Dev tưởng format là đủ.

*Phân tích:* Cần kiểm cell type sau serialize. API string khác API formula.

**Tình huống K — CSV được dùng làm API máy-máy.** Bên nhận parse raw strings và không mở spreadsheet.

*Phân tích:* Formula engine có thể không xuất hiện trong luồng này. Xác định rõ hợp đồng consumer; tránh biến đổi raw data không cần thiết, nhưng khi có tính năng tải/mở spreadsheet phải áp chính sách phù hợp.

**Tình huống L — Báo cáo chứa dữ liệu tenant khác.** File có kiểu cell chuẩn nhưng quyền sai.

*Phân tích:* Authorization/privacy failure vẫn tồn tại, độc lập với formula injection.

## 42. Checklist cuối bài

- [ ] Đã xác định file CSV/TSV/XLSX được tiêu thụ bởi **spreadsheets hay machine parser**.
- [ ] Đã phân biệt **CSV quoting** với **cell type/formula prevention**.
- [ ] Kiểm các prefix `=`, `+`, `-`, `@` và biến thể theo importer.
- [ ] Đã xét whitespace, tab, CR/LF, Unicode normalization và transformations.
- [ ] Không nối raw dữ liệu thành CSV rows bằng dấu phân cách thủ công.
- [ ] CSV writer xử lý quote, delimiters và newline theo dialect thống nhất.
- [ ] Text fields, number fields và identifiers có schema riêng.
- [ ] Phone/ZIP/invoice ID giữ nguyên kiểu text, không mất dấu hoặc leading zeros.
- [ ] Với XLSX, dùng **explicit STRING writer** cho untrusted text; không tạo formula từ string.
- [ ] Với CSV, công thức neutralization và text marker đã được **test trên importer đích**.
- [ ] Không xem apostrophe/tab/space là biện pháp toàn năng.
- [ ] Không sử dụng HTML/URL/SQL encoding làm biện pháp thay cell typing.
- [ ] Header/footer, metadata, logs, DB và AI content cũng được coi là text input.
- [ ] Công thức nghiệp vụ được tách khỏi raw data, do code quản lý và review.
- [ ] Có unit tests cho delimiter, quotes, Unicode, controls, type và quota.
- [ ] Có tests CSV parser round-trip để xác minh không tạo thêm cell/row.
- [ ] Có tests XLSX stored cell types và bảng tính thật.
- [ ] Có tests export → open → save → reimport → re-export.
- [ ] Có tests Excel, Google Sheets, LibreOffice hoặc chính apps người dùng sử dụng.
- [ ] Export kiểm quyền user/tenant/resource/field và data minimization.
- [ ] File download/storage, temporary files và logs có kiểm quyền/retention.
- [ ] Có giới hạn rows, columns, field length, file size, runtime.
- [ ] Khi đổi CSV/XLSX library, import mode hoặc spreadsheet version, chạy regression tests.

## 43. Ghi nhớ

- **Spreadsheet formula prefix** là những ký tự khiến **text** có thể bị phần mềm bảng tính nhận là **công thức**, nhất là `=`, và theo môi trường có thể bao gồm `+`, `-`, `@` cùng các biến thể ở đầu cell.
- **CSV quoting bảo toàn ranh giới hàng/cột, không tự đảm bảo cell là text.** Hai parser khác nhau cần hai lớp bảo vệ.
- **Typed XLSX STRING cells** là giải pháp dễ kiểm chứng hơn khi người dùng chủ yếu cần mở dữ liệu bằng spreadsheet.
- Nếu bắt buộc CSV, dùng **CSV writer đúng + công thức neutralization/tested text import policy** cho mỗi text column; biết rõ giới hạn của apostrophe, tab và round-trip.
- **Schema-first:** số âm là number khi trường numeric; số điện thoại, ID và ghi chú phải được giữ kiểu text khi nghiệp vụ yêu cầu.
- **Database, logs, partner data và AI output** vẫn không đáng tin ở spreadsheet export sink, dù đã an toàn ở những parser trước.
- Test cần xác minh **CSV shape, cell type, ứng dụng importer, reimport/re-export, resource limits và quyền truy cập báo cáo**.
