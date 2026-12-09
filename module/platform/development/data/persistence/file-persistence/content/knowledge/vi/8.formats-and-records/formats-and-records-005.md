# Thiết kế bản ghi nhiều dòng và quy tắc thoát ký tự

Một tệp lưu trữ dạng văn bản thường chứa nhiều bản ghi, mỗi bản ghi gồm nhiều trường. Khó khăn xuất hiện khi giá trị của một trường chứa chính ký tự đang được dùng để phân tách trường hoặc bản ghi: dấu phẩy trong CSV, dấu gạch đứng trong định dạng tùy chỉnh, dấu ngoặc kép, dấu gạch chéo ngược hoặc ký tự xuống dòng. Nếu parser không phân biệt được ký tự dữ liệu với ký tự cấu trúc, nó có thể tách sai trường, ghép hai bản ghi hoặc làm mất nội dung.

Thiết kế định dạng cần xác định rõ ba việc: ranh giới của bản ghi (framing), ranh giới của trường (delimiter) và cách biểu diễn ký tự đặc biệt bên trong giá trị (escaping hoặc quoting). Với lưu trữ bền vững, các quy tắc đó còn phải có tính đảo ngược, có version, có giới hạn kích thước và có hành vi xác định khi gặp dữ liệu lỗi hoặc bản ghi bị cắt.

## 1. Bản ghi logic và dòng vật lý

Một dòng vật lý là đoạn byte hoặc ký tự kết thúc bằng dấu xuống dòng trong tệp. Một bản ghi logic là một đơn vị dữ liệu mà ứng dụng muốn đọc và xử lý cùng nhau. Hai khái niệm này không nhất thiết trùng nhau.

Ví dụ một bản ghi CSV có trường ghi chú chứa xuống dòng:

```csv
transactionId,accountId,note,amount
tx-001,acct-7,"Khách hàng yêu cầu
gửi biên nhận qua email",250000
```

Bản ghi thứ hai chiếm hai dòng vật lý nhưng vẫn là một bản ghi logic. Nếu ứng dụng gọi `BufferedReader.readLine()` rồi coi mỗi kết quả là một record, nội dung sẽ bị chia sai.

Ngược lại, một định dạng có thể quy định mỗi bản ghi logic luôn nằm trên một dòng vật lý bằng cách mã hóa ký tự xuống dòng bên trong trường thành chuỗi escape, ví dụ `\n`. Khi đó parser có thể đọc từng dòng để lấy một record.

Trước khi chọn định dạng, hãy xác định:

- Một record có thể chứa nhiều dòng vật lý hay không?
- Ký tự nào phân tách các trường?
- Ký tự nào kết thúc record?
- Giá trị có thể chứa delimiter, quote, backslash, CR hoặc LF không?
- Giá trị rỗng, giá trị null và trường thiếu có ý nghĩa khác nhau không?
- Dữ liệu có được trao đổi với công cụ ngoài Java hay chỉ dùng nội bộ?

## 2. Ba cơ chế cần phân biệt

### 2.1. Framing: xác định ranh giới bản ghi

Framing trả lời câu hỏi “một bản ghi bắt đầu và kết thúc ở đâu?”. Các cách thường gặp:

| Cơ chế | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Dấu kết thúc dòng | Một record kết thúc bằng LF hoặc CRLF. | Nội dung record không chứa newline thô hoặc parser hiểu quoting. |
| Quoting có trạng thái | Dấu xuống dòng chỉ kết thúc record khi parser không ở trong quoted field. | CSV hoặc định dạng văn bản có multiline field. |
| Length-prefix | Header khai báo số byte của payload tiếp theo. | Dữ liệu nhị phân, payload tùy ý hoặc cần framing không phụ thuộc ký tự. |
| Marker bắt đầu/kết thúc | Record được bao bởi marker riêng. | Định dạng log hoặc giao thức có marker được escape rõ ràng. |
| Độ dài cố định | Mỗi record chiếm số byte đã định. | Index hoặc record nhị phân có schema cố định. |

Không nên chọn newline làm framing rồi cho phép newline thô trong giá trị mà không có quy tắc quoting hoặc escaping. Parser sẽ không biết newline đó là dữ liệu hay điểm kết thúc record.

### 2.2. Delimiter: phân tách trường

Delimiter là ký tự hoặc chuỗi ký tự dùng để ngăn cách các trường, chẳng hạn dấu phẩy, tab hoặc `|`. Nếu giá trị được phép chứa delimiter, định dạng phải quy định cách biểu diễn delimiter đó trong trường.

### 2.3. Escaping và quoting

- **Escaping:** thay ký tự đặc biệt bằng một chuỗi biểu diễn khác. Ví dụ newline thành hai ký tự `\` và `n`.
- **Quoting:** bao toàn bộ trường bằng một ký tự quote; delimiter và newline bên trong quote được xem là dữ liệu. Ví dụ CSV dùng dấu `"` và biểu diễn quote bên trong bằng `""`.

Escaping và quoting là quy tắc của từng định dạng. Không được trộn cú pháp của CSV, JSON và một định dạng tùy chỉnh. Ví dụ CSV chuẩn không dùng backslash làm escape mặc định; JSON dùng backslash escapes; một định dạng `|` tự thiết kế có thể định nghĩa `\|`.

## 3. Các nguyên tắc của một quy tắc escape tốt

Một quy tắc escape dùng cho lưu trữ cần đáp ứng:

1. **Không mơ hồ:** mỗi chuỗi byte hợp lệ chỉ có một cách diễn giải theo grammar đã định.
2. **Có thể đảo ngược:** decode(encode(value)) phải trả lại đúng giá trị ban đầu theo hợp đồng.
3. **Escape chính escape character:** nếu dùng backslash làm escape, backslash trong dữ liệu cũng phải được escape.
4. **Không bỏ qua escape lạ:** escape không được định nghĩa phải gây lỗi hoặc được xử lý theo version rõ ràng.
5. **Kiểm tra kết thúc:** backslash hoặc quote còn dang dở ở cuối tệp phải được nhận diện là dữ liệu không hoàn chỉnh.
6. **Có giới hạn:** giới hạn kích thước record, số trường, độ dài trường và độ sâu cấu trúc trước khi cấp phát bộ nhớ.
7. **Ổn định qua phiên bản:** thay đổi grammar phải có version hoặc quy tắc tương thích.

Ví dụ, nếu định nghĩa `\n` là newline nhưng không định nghĩa cách biểu diễn backslash thật, giá trị gốc gồm hai ký tự `\n` sẽ không thể phân biệt với một newline đã escape. Vì vậy, backslash phải được biểu diễn thành `\\` trước khi các escape khác được giải mã.

## 4. CSV và bản ghi có trường nhiều dòng

CSV là định dạng văn bản dạng bảng phổ biến. RFC 4180 mô tả quy tắc thông dụng: trường được phân tách bằng dấu phẩy; trường có dấu phẩy, dấu quote hoặc dấu xuống dòng được bao trong dấu quote; dấu quote bên trong trường được viết thành hai dấu quote liên tiếp.

Ví dụ:

```csv
id,name,note,amount
tx-001,"Nguyễn, An","Gọi lại lúc 9 giờ",250000
tx-002,"Trần Bình","Dòng 1
Dòng 2 có dấu ""quote""",125000
```

Trong record `tx-002`, newline bên trong trường `note` không kết thúc record vì parser đang ở trạng thái quoted field. Hai dấu quote liên tiếp biểu diễn một dấu quote dữ liệu.

### 4.1. Quy tắc quoting CSV

- Dấu phẩy phân tách trường khi nằm ngoài quoted field.
- Dấu quote `"` bắt đầu quoted field khi ở đầu trường.
- Dấu quote bên trong quoted field được biểu diễn bằng `""`.
- CR hoặc LF bên trong quoted field là nội dung trường.
- CRLF bên ngoài quoted field kết thúc record theo quy ước phổ biến của RFC 4180.
- Khoảng trắng là dữ liệu; parser không nên tự động trim nếu schema không yêu cầu.
- Backslash không có ý nghĩa escape đặc biệt trong CSV chuẩn.

Một số hệ thống CSV cho phép biến thể như delimiter khác, quote khác hoặc line ending LF. Hãy công bố cấu hình thực tế thay vì chỉ ghi chung chung “file CSV”.

### 4.2. Ghi một trường CSV

Ví dụ hàm tạo một trường theo quy tắc quote phổ biến:

```java
static String csvField(String value) {
    if (value == null) {
        throw new IllegalArgumentException(
                "Null handling must be defined by the schema");
    }

    boolean needsQuotes = value.indexOf(',') >= 0
            || value.indexOf('"') >= 0
            || value.indexOf('\r') >= 0
            || value.indexOf('\n') >= 0
            || value.startsWith(" ")
            || value.endsWith(" ");

    if (!needsQuotes) {
        return value;
    }

    return "\"" + value.replace("\"", "\"\"") + "\"";
}
```

Hàm này minh họa việc quote một trường; serializer đầy đủ còn phải ghép các trường bằng delimiter và kết thúc record theo line ending đã chọn. Nếu định dạng cần tương thích nghiêm ngặt với RFC 4180 hoặc các ứng dụng bảng tính, hãy dùng thư viện CSV đã được kiểm thử thay vì tự viết parser/serializer cho mọi biến thể.

### 4.3. Vì sao không thể parse CSV bằng split

Đoạn mã sau không phải parser CSV hợp lệ:

```java
String[] fields = line.split(",");
```

Nó sẽ tách cả dấu phẩy bên trong quoted field, không xử lý quote kép và không thể xử lý trường chứa newline. Tương tự, `readLine()` rồi `split(",")` không thể ghép lại một record có quoted field trải qua nhiều dòng.

Parser CSV phải duy trì trạng thái qua các ký tự và qua các dòng vật lý. Tối thiểu cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Đầu trường | Chưa đọc ký tự dữ liệu của trường hiện tại. |
| Trường không quote | Delimiter kết thúc trường; newline kết thúc record. |
| Trong quoted field | Delimiter và newline là dữ liệu. |
| Sau quote đóng | Chỉ cho phép delimiter, record terminator hoặc kết thúc input theo grammar. |

Nếu EOF xảy ra khi vẫn ở trong quoted field, record cuối chưa hoàn chỉnh và phải báo lỗi. Không nên tự thêm quote hoặc âm thầm coi EOF là quote đóng.

### 4.4. CSV và null

CSV không có một quy ước null duy nhất áp dụng cho mọi hệ thống. Trường rỗng có thể mang nghĩa chuỗi rỗng, giá trị không biết hoặc null tùy schema. Nếu cần phân biệt:

- Dùng một marker null được escape/quote rõ ràng và không thể nhầm với dữ liệu thật.
- Hoặc thêm cột cờ null riêng.
- Hoặc chọn định dạng có kiểu dữ liệu rõ ràng như JSON hoặc binary schema.

Không mặc định `,,` là null và `""` là chuỗi rỗng trong mọi công cụ. Hãy định nghĩa quy tắc và kiểm thử với parser thực tế.

## 5. JSON và quy tắc escape trong chuỗi

JSON dùng dấu quote kép để bao chuỗi và backslash để escape ký tự đặc biệt. Các escape chuẩn gồm:

| Ký tự trong giá trị | Cách viết trong JSON string |
|---|---|
| Dấu quote `"` | `\"` |
| Backslash `\` | `\\` |
| Backspace | `\b` |
| Form feed | `\f` |
| Newline | `\n` |
| Carriage return | `\r` |
| Tab | `\t` |
| Control character khác | `\uXXXX` |

Một JSON string không được chứa trực tiếp các control character U+0000 đến U+001F. Newline trong giá trị phải được escape thành `\n`, không được chèn newline thô vào giữa dấu quote.

Ví dụ JSON có thể được pretty-print trên nhiều dòng:

```json
{
  "id": "tx-002",
  "note": "Dòng 1\nDòng 2 có dấu \"quote\"",
  "amount": 125000
}
```

Các newline định dạng giữa `{`, field và `}` là whitespace cấu trúc của JSON. Newline thuộc giá trị `note` được escape bên trong string. Parser JSON phải hiểu grammar JSON; không nên tự tách object bằng cách đếm dòng.

### 5.1. JSON Lines (NDJSON)

JSON Lines quy định mỗi dòng vật lý là một JSON value hoàn chỉnh. Newline nằm trong string phải được escape thành `\n`. Ví dụ:

```text
{"id":"tx-001","note":"Đã nhận"}
{"id":"tx-002","note":"Dòng 1\nDòng 2"}
```

Với định dạng này, `BufferedReader.readLine()` có thể lấy từng JSON text rồi chuyển cho JSON parser. Mỗi dòng phải được kiểm tra độc lập; dòng rỗng, dòng bị cắt và JSON lỗi cần có chính sách rõ ràng.

JSON Lines không giống một tài liệu JSON pretty-printed gồm nhiều object trong một array. Chọn một framing duy nhất và ghi rõ trong schema.

## 6. Định dạng delimiter tùy chỉnh với backslash escaping

Nếu ứng dụng nội bộ cần một record trên mỗi dòng và muốn định dạng đơn giản, có thể định nghĩa delimiter `|` và một bộ escape nhỏ. Ví dụ:

```text
tx-001|acct-7|Ghi chú bình thường|250000
tx-002|acct-8|Dòng 1\nDòng 2 có dấu \| và backslash \\ cùng tab \t|125000
```

Quy ước ví dụ:

| Dữ liệu | Biểu diễn |
|---|---|
| Backslash `\` | `\\` |
| Delimiter `|` | `\|` |
| Line feed | `\n` |
| Carriage return | `\r` |
| Tab | `\t` |

Mỗi record được kết thúc bằng một newline vật lý. Newline hoặc CR bên trong giá trị được encode thành hai ký tự escape nên không làm record bị tách. Quy tắc này là định dạng riêng của ứng dụng, không phải CSV hay JSON.

### 6.1. Mã hóa trường

```java
static String escapeField(String value) {
    if (value == null) {
        throw new IllegalArgumentException(
                "Null handling must be defined by the schema");
    }

    StringBuilder out = new StringBuilder(value.length());
    for (int i = 0; i < value.length(); i++) {
        char ch = value.charAt(i);
        switch (ch) {
            case '\\' -> out.append("\\\\");
            case '|'  -> out.append("\\|");
            case '\n' -> out.append("\\n");
            case '\r' -> out.append("\\r");
            case '\t' -> out.append("\\t");
            default -> {
                if (Character.isISOControl(ch)) {
                    throw new IllegalArgumentException(
                            "Unsupported control character");
                }
                out.append(ch);
            }
        }
    }
    return out.toString();
}
```

Ví dụ dùng switch expression/arrow syntax cần Java 14 trở lên. Nếu module phải chạy Java 8 hoặc 11, thay `case ... ->` bằng cú pháp `case ...: ...; break;` tương ứng.

`List.copyOf` trong ví dụ parser cần Java 10 trở lên. Nếu cần Java 8, có thể trả về `Collections.unmodifiableList(new ArrayList<>(fields))`. Đoạn writer/reader dùng `var` cũng cần Java 10 trở lên; có thể thay bằng `BufferedWriter` và `BufferedReader` tường minh.

Hàm escape chỉ xử lý cú pháp của record, không xác thực toàn bộ chuỗi Unicode. `String` có thể chứa surrogate đơn lẻ; nếu dữ liệu phải được bảo toàn khi ghi UTF-8, hãy dùng `CharsetEncoder` với `CodingErrorAction.REPORT` để từ chối chuỗi không hợp lệ thay vì để encoder thay thế âm thầm.

### 6.2. Giải mã một record

Parser phải xử lý escape trước khi coi `|` là delimiter. Không thể dùng `split("\\|")`, vì cách đó không biết dấu `|` nào đã được escape.

```java
import java.util.ArrayList;
import java.util.List;

static List<String> parseEscapedRecord(String line) {
    List<String> fields = new ArrayList<>();
    StringBuilder field = new StringBuilder();

    for (int i = 0; i < line.length(); i++) {
        char ch = line.charAt(i);

        if (ch == '|') {
            fields.add(field.toString());
            field.setLength(0);
            continue;
        }

        if (ch == '\\') {
            if (i + 1 >= line.length()) {
                throw new IllegalArgumentException(
                        "Trailing escape character");
            }
            char escaped = line.charAt(++i);
            switch (escaped) {
                case '\\' -> field.append('\\');
                case '|'  -> field.append('|');
                case 'n'  -> field.append('\n');
                case 'r'  -> field.append('\r');
                case 't'  -> field.append('\t');
                default -> throw new IllegalArgumentException(
                        "Unknown escape: \\" + escaped);
            }
            continue;
        }

        if (Character.isISOControl(ch)) {
            throw new IllegalArgumentException(
                    "Unescaped control character");
        }
        field.append(ch);
    }

    fields.add(field.toString());
    return List.copyOf(fields);
}
```

Parser này bảo toàn trường rỗng ở đầu, giữa và cuối record. Ví dụ `a||c|` tạo bốn trường: `a`, chuỗi rỗng, `c`, chuỗi rỗng. Escape không hợp lệ hoặc backslash cuối dòng làm record bị từ chối thay vì được diễn giải theo phỏng đoán.

### 6.3. Serialize toàn bộ record

```java
import java.util.List;

static String serializeRecord(List<String> fields) {
    StringBuilder line = new StringBuilder();
    for (int i = 0; i < fields.size(); i++) {
        if (i > 0) {
            line.append('|');
        }
        line.append(escapeField(fields.get(i)));
    }
    return line.toString();
}
```

Khi ghi tệp, dùng UTF-8 tường minh và ghi đúng một newline vật lý sau mỗi record:

```java
try (var writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND,
        StandardOpenOption.WRITE)) {
    writer.write(serializeRecord(fields));
    writer.write('\n');
}
```

Đoạn ví dụ giả định tệp đã kết thúc ở ranh giới record trước khi append. Sau crash, nếu record cuối bị cắt, phải quét và cắt phần đuôi không hợp lệ hoặc phục hồi theo giao thức trước khi ghi record tiếp theo; nếu không, record mới có thể nối vào phần đuôi cũ.

Đoạn mã append trên minh họa framing, chưa phải một giao thức commit bền vững hoàn chỉnh. Nó không tự khóa nhiều writer, không gọi `force` và không bảo đảm record được ghi toàn bộ trong một thao tác. Với journal quan trọng, cần khóa, ghi byte đầy đủ, checksum/sequence và đồng bộ theo chính sách durability.

### 6.4. Đọc từng record vật lý

```java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        List<String> fields = parseEscapedRecord(line);
        // Kiểm tra số trường, kiểu dữ liệu và bất biến nghiệp vụ.
    }
}
```

`BufferedReader.readLine()` nhận LF, CRLF và CR làm dấu kết thúc dòng rồi loại bỏ dấu kết thúc. Writer ở ví dụ dùng LF. Nếu định dạng bắt buộc chỉ chấp nhận LF hoặc CRLF và phải từ chối CR đơn, cần parser ở mức byte hoặc reader giữ lại dấu kết thúc để xác thực.

## 7. Chọn định dạng theo cách dữ liệu được sử dụng

| Nhu cầu | Lựa chọn thường phù hợp | Điểm cần chú ý |
|---|---|---|
| Bảng dữ liệu trao đổi với spreadsheet | CSV | Multiline quoted fields, quote doubling, null và công thức spreadsheet. |
| Cấu trúc lồng nhau, kiểu dữ liệu rõ | JSON | Dùng parser chuẩn, escape string đúng đặc tả, quản lý schema/version. |
| Một JSON record trên mỗi dòng | JSON Lines/NDJSON | Không pretty-print từng object thành nhiều dòng vật lý. |
| Tệp nội bộ đơn giản, record một dòng | Delimiter + escape tùy chỉnh | Grammar phải được tài liệu hóa và parser phải từ chối escape lạ. |
| Payload tùy ý hoặc nhị phân | Length-prefix hoặc binary framing | Kiểm tra length trước cấp phát, version và checksum. |

Không có định dạng nào tốt nhất cho mọi tình huống. Ưu tiên định dạng đã có đặc tả và thư viện đáng tin cậy nếu cần trao đổi với hệ thống khác. Chỉ tự định nghĩa format khi có lý do cụ thể và có thể duy trì parser qua nhiều phiên bản.

## 8. Quy tắc null, empty và missing

Ba trạng thái này thường bị nhập làm một:

- **Missing:** trường không xuất hiện hoặc record thiếu số trường.
- **Null:** trường có mặt nhưng không có giá trị theo schema.
- **Empty:** trường có mặt với chuỗi độ dài 0.

Ví dụ trong một schema có ba trường:

```text
id|comment_is_null|comment|status
1|false||ACTIVE
2|true||ACTIVE
3|false|0|ACTIVE
```

Ví dụ dùng cột `comment_is_null` để phân biệt null với chuỗi rỗng. Cách này tránh phải dành riêng một chuỗi marker có thể trùng với dữ liệu người dùng; nếu dùng marker, grammar phải định nghĩa cách parser phân biệt marker với cùng chuỗi được nhập như giá trị.

Parser cần kiểm tra chính xác số trường mong đợi. Không tự động điền trường thiếu bằng chuỗi rỗng trừ khi schema nói rõ như vậy. Với dữ liệu quan trọng, thiếu trường có thể là record lỗi hoặc phiên bản schema cũ cần migration.

## 9. Versioning và khả năng tương thích

Một định dạng record nên xác định cách nhận biết version. Có thể dùng:

- Header chung của tệp: magic bytes, format version, charset, record framing.
- Trường version ở đầu mỗi record.
- Manifest chỉ rõ version và generation của tệp dữ liệu.

Khi thêm trường mới, phải quyết định parser cũ sẽ xử lý ra sao:

- Từ chối version không hỗ trợ.
- Bỏ qua trường mở rộng nếu format cho phép và tên trường không ảnh hưởng ngữ nghĩa.
- Dùng default được quy định cho trường mới khi đọc version cũ.
- Chuyển đổi qua migration có kiểm tra và có backup.

Không tự ý đổi delimiter, escape character, quy tắc null hoặc line ending trong cùng một version. Ví dụ nếu version 1 dùng `\n` để biểu diễn newline và version 2 đổi thành `\\n`, dữ liệu cũ có thể được giải mã khác hoàn toàn.

## 10. Giới hạn kích thước và kiểm tra đầu vào

Tệp có thể chứa record rất dài hoặc escape sequence được tạo có chủ ý để tiêu thụ bộ nhớ và CPU. Parser cần giới hạn:

- Kích thước tối đa của tệp.
- Số byte hoặc ký tự tối đa của một record.
- Số trường tối đa trong record.
- Độ dài tối đa của mỗi trường.
- Độ dài payload khai báo trong length-prefix.
- Số lần lặp hoặc độ sâu lồng nhau nếu định dạng có cấu trúc.

Không đọc một record không giới hạn bằng `readLine()` nếu dữ liệu đầu vào không đáng tin cậy; một dòng cực dài có thể làm heap tăng mạnh. Với CSV multiline, giới hạn phải tính trên toàn bộ record logic, không chỉ từng dòng vật lý.

Kiểm tra byte length và character length là hai việc khác nhau. Nếu giới hạn lưu trữ được tính theo byte, hãy đo sau khi encode bằng charset đã quy định. Nếu giới hạn nghiệp vụ tính theo code point, hãy đếm code point thay vì `String.length()`.

## 11. Lỗi parser và chiến lược phục hồi

Parser không nên “sửa giúp” dữ liệu lỗi theo phỏng đoán. Một số lỗi thường gặp:

| Lỗi | Ví dụ | Xử lý phù hợp |
|---|---|---|
| Quote chưa đóng | CSV kết thúc khi còn ở quoted field. | Đánh dấu record cuối không hoàn chỉnh; không áp dụng. |
| Escape dang dở | Record kết thúc bằng `\`. | Từ chối record; không bỏ backslash. |
| Escape không biết | `\x` khi grammar không định nghĩa `x`. | Báo format error hoặc dùng version khác đã biết. |
| Sai số trường | Schema yêu cầu 4 trường nhưng record có 3. | Từ chối hoặc migration theo version; không tự đoán. |
| Record bị cắt | EOF giữa payload hoặc trước newline commit. | Chỉ phục hồi đến record hoàn chỉnh trước đó nếu framing cho phép. |
| Charset lỗi | Byte không hợp lệ theo UTF-8. | Cách ly và giữ byte gốc để điều tra. |
| Checksum sai | Nội dung record thay đổi hoặc bị ghi dở. | Không áp dụng record; dừng hoặc phục hồi theo chính sách. |

Với append-only journal, parser có thể chấp nhận prefix các record hoàn chỉnh và hợp lệ, nhưng phải phân biệt lỗi ở phần đuôi cuối với lỗi nằm giữa tệp. Một record lỗi ở giữa, sau đó còn record khác, có thể biểu thị mất hoặc hỏng dữ liệu; không nên bỏ qua rồi tiếp tục phát lại như thể không có khoảng trống.

## 12. Ghi record bền vững

Định dạng tốt không tự bảo vệ khỏi partial write hoặc crash. Với journal văn bản, một record chỉ nên được xem là hợp lệ khi đã có framing hoàn chỉnh và các kiểm tra cần thiết đều đạt.

Một envelope có thể gồm:

```text
sequence|recordLength|escapedPayload|checksum
```

Hoặc với format nhị phân:

```text
magic | version | payloadLength | payload | checksum
```

Quy trình ghi cần:

1. Xác thực dữ liệu nghiệp vụ và serialize theo đúng version.
2. Escape hoặc quote bằng serializer duy nhất của định dạng.
3. Encode bằng charset cố định, thường là UTF-8.
4. Ghi toàn bộ byte; xử lý partial write.
5. Gọi `FileChannel.force(true)` theo hợp đồng durability.
6. Chỉ xác nhận commit khi framing và các bước đồng bộ bắt buộc đã hoàn tất.
7. Khi khởi động, parse lại, kiểm tra checksum, sequence và bất biến nghiệp vụ.

Nếu dùng newline làm điểm kết thúc record, một lần crash có thể để lại phần đuôi chưa có newline. Parser có thể bỏ phần đuôi đó nếu định dạng quy định newline là dấu commit của record. Nếu newline đã được ghi nhưng checksum hoặc nội dung chưa hoàn chỉnh theo format, vẫn phải kiểm tra các trường khác trước khi áp dụng.

Với snapshot thay thế toàn bộ nội dung, dùng tệp tạm, `force`, atomic move và đồng bộ metadata thư mục theo nền tảng. Với journal append, cần khóa writer, sequence/idempotency và chính sách xử lý record cuối bị cắt.

## 13. Bảo mật khi serialize dữ liệu không tin cậy

Escaping ngăn dữ liệu làm thay đổi cấu trúc record nếu parser và serializer tuân thủ cùng grammar. Tuy nhiên, escaping không thay thế validation hoặc kiểm soát đầu ra theo ngữ cảnh.

- **CSV injection:** trường bắt đầu bằng `=`, `+`, `-` hoặc `@` có thể bị spreadsheet diễn giải như công thức. Quote CSV không nhất thiết ngăn được điều này. Nếu tạo file cho người dùng mở bằng spreadsheet, cần chính sách xuất an toàn riêng; không làm biến đổi bản dữ liệu chuẩn trong kho lưu trữ.
- **Log injection:** newline trong giá trị log có thể tạo dòng giả hoặc giả mạo sự kiện. Hãy encode/escape theo format log hoặc dùng structured logging.
- **Delimiter injection:** không ghép chuỗi bằng phép nối thủ công; luôn dùng serializer của định dạng.
- **Unicode control characters:** ký tự điều khiển hướng văn bản hoặc zero-width có thể gây nhầm lẫn khi hiển thị. Có thể escape khi hiển thị hoặc log.
- **Resource exhaustion:** giới hạn record và field trước khi cấp phát hoặc xử lý regex phức tạp.
- **Path confusion:** không dùng trực tiếp trường dữ liệu đã parse làm đường dẫn nếu chưa áp dụng chính sách tên và kiểm tra phạm vi.

Không dùng regex đơn giản để parse CSV hoặc format có quote lồng/trạng thái. Một parser trạng thái tuyến tính dễ kiểm soát hơn và tránh nhiều trường hợp backtracking tốn tài nguyên.

## 14. Kiểm thử quy tắc escaping và framing

Kiểm thử cần bao phủ cả encode, decode và lỗi:

| Dữ liệu đầu vào | Kỳ vọng sau encode/decode |
|---|---|
| Chuỗi thông thường | Giữ nguyên. |
| Chuỗi rỗng | Phân biệt được với missing/null theo schema. |
| Chứa delimiter | Không tạo thêm trường. |
| Chứa escape character | Không bị giải mã nhầm thành escape khác. |
| Chứa quote | Quote được nhân đôi hoặc escape theo grammar. |
| Chứa LF và CRLF | Giữ nguyên giá trị hoặc chuẩn hóa theo hợp đồng. |
| Chứa tab | Không làm thay đổi cột hoặc layout. |
| Chứa Unicode ngoài ASCII | Round-trip đúng qua UTF-8. |
| Escape lạ hoặc dangling escape | Parser báo lỗi. |
| Quote chưa đóng | Parser báo record chưa hoàn chỉnh. |
| Record vượt giới hạn | Bị từ chối trước khi dùng quá nhiều bộ nhớ. |

Các thuộc tính nên kiểm tra:

- `decode(encode(value)) == value` với mọi giá trị hợp lệ.
- Mỗi record serialize có thể parse lại đúng số trường và đúng nội dung.
- Một giá trị chứa delimiter không làm tăng số trường.
- Một giá trị chứa newline không làm tăng số record trong format line-oriented.
- Parser từ chối mọi escape không được định nghĩa.
- Record lỗi không làm thay đổi trạng thái nghiệp vụ đã commit.
- Sau khi cắt tệp tại mọi vị trí byte có thể, recovery chỉ chấp nhận prefix record hoàn chỉnh theo format.

Nên dùng property-based testing để sinh ngẫu nhiên chuỗi chứa delimiter, quote, backslash, CR, LF, tab và Unicode. Thêm test crash/fault injection tại các điểm ghi header, payload, checksum, newline, force và publish.

## 15. Checklist thiết kế bản ghi nhiều dòng

- [ ] Đã phân biệt bản ghi logic với dòng vật lý.
- [ ] Framing, delimiter và escape/quote được định nghĩa riêng.
- [ ] Quy tắc escape có thể đảo ngược và escape chính escape character.
- [ ] Parser từ chối escape lạ, quote dang dở và record sai cấu trúc.
- [ ] Đã chọn rõ CSV, JSON, JSON Lines hay format tùy chỉnh.
- [ ] Không dùng `split` hoặc `readLine` như parser CSV multiline.
- [ ] Đã xác định ý nghĩa của null, empty và missing.
- [ ] Charset, line ending và format version được công bố.
- [ ] Có giới hạn byte, ký tự, trường và record.
- [ ] Serializer duy nhất được dùng cho mọi đường ghi.
- [ ] Có checksum/sequence và quy tắc phục hồi record cuối bị cắt.
- [ ] Ghi append được khóa và đồng bộ theo hợp đồng durability.
- [ ] Đã kiểm thử round-trip, malformed input, crash và nhiều writer.
- [ ] Có chính sách xuất an toàn cho CSV/spreadsheet và log.

## Kết luận

Bản ghi nhiều dòng cần một grammar đủ rõ để parser biết khi nào newline, delimiter hoặc quote là cấu trúc và khi nào chúng là dữ liệu. CSV dùng quoted field và quote doubling; JSON dùng backslash escape trong string; JSON Lines giữ một JSON value trên mỗi dòng; định dạng tùy chỉnh có thể dùng delimiter cùng escape riêng nhưng phải tài liệu hóa đầy đủ.

Với lưu trữ bền vững, hãy thiết kế framing, escaping, charset, version và giới hạn như một phần của schema. Parser phải từ chối dữ liệu mơ hồ hoặc chưa hoàn chỉnh, serializer phải bảo đảm round-trip, và giao thức ghi phải kết hợp khóa, checksum, sequence, `force` cùng phục hồi. Nhờ đó, nội dung nhiều dòng và ký tự đặc biệt được giữ nguyên mà không làm sai ranh giới bản ghi hoặc trạng thái nghiệp vụ.
