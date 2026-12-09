# Lựa chọn JSON, CSV hoặc định dạng riêng theo kiểu truy cập

Định dạng tệp nên được chọn từ cách ứng dụng đọc, ghi và cập nhật dữ liệu. JSON thuận tiện cho dữ liệu có cấu trúc và lồng nhau; CSV phù hợp với bảng dữ liệu dạng hàng/cột và trao đổi với công cụ phân tích; định dạng riêng có thể tối ưu cho truy cập theo offset, kích thước cố định hoặc yêu cầu kiểm soát byte chính xác. Mỗi lựa chọn có chi phí về bộ nhớ, tốc độ phân tích, khả năng tương thích và độ phức tạp khi bảo trì.

Không có định dạng nào tự động làm cho dữ liệu bền vững. Độ bền vững còn phụ thuộc cách ghi, flush/force, công bố phiên bản, khóa đồng thời, kiểm tra toàn vẹn, backup và phục hồi. Một tệp JSON được ghi đè trực tiếp vẫn có thể bị cắt giữa chừng; một định dạng nhị phân nhanh vẫn có thể không đọc được sau khi schema thay đổi nếu thiếu version và quy tắc tương thích.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Các ví dụ Java dùng Java 11 trở lên. Java SE không cung cấp sẵn một API JSON hoặc CSV tổng quát; ví dụ với hai định dạng này cần thư viện parser/serializer phù hợp, còn phần nhị phân minh họa bằng API chuẩn Java.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân tích kiểu truy cập tuần tự, append, truy cập ngẫu nhiên và cập nhật tại chỗ trước khi chọn định dạng.
- So sánh JSON, CSV và định dạng riêng về cấu trúc, khả năng tương tác, bộ nhớ và chi phí xử lý.
- Chọn giữa một tài liệu JSON lớn và JSON Lines (NDJSON) cho các workload khác nhau.
- Nhận diện các vấn đề dialect, quoting, charset và kiểu dữ liệu khi dùng CSV.
- Thiết kế header, version, length prefix, record layout và index cho định dạng riêng.
- Xử lý schema evolution, validation, partial write, checksum và phục hồi.
- Lập tiêu chí và kiểm thử để xác nhận định dạng phù hợp với workload thực tế.

## 1. Bắt đầu từ kiểu truy cập

Trước khi chọn JSON, CSV hay định dạng riêng, hãy mô tả cách ứng dụng sử dụng dữ liệu. Cùng một tập dữ liệu có thể phù hợp với JSON khi trao đổi giữa dịch vụ, CSV khi xuất báo cáo và một định dạng nhị phân khi cần tra cứu bản ghi theo offset.

| Kiểu truy cập | Câu hỏi cần trả lời | Hệ quả đối với định dạng |
|---|---|---|
| Đọc toàn bộ (whole-file) | Tệp có nhỏ và có giới hạn kích thước không? | Một tài liệu JSON hoặc CSV có thể đơn giản; cần kiểm soát heap khi parse. |
| Tuần tự (sequential scan) | Ứng dụng có đọc từ đầu đến cuối một lần không? | JSON Lines, CSV hoặc record stream có thể xử lý theo từng bản ghi. |
| Ghi nối tiếp (append-only) | Có thường thêm bản ghi ở cuối không? | NDJSON, CSV có header một lần hoặc journal record-oriented có thể phù hợp. |
| Truy cập ngẫu nhiên (random access) | Có cần đọc bản ghi thứ N mà không quét từ đầu không? | Cần record có offset xác định, index phụ hoặc định dạng riêng. |
| Cập nhật tại chỗ (in-place update) | Có sửa một bản ghi mà không ghi lại toàn bộ tệp không? | Bản ghi kích thước cố định hoặc index/slot có thể phù hợp; JSON/CSV thường phải ghi lại hoặc tạo generation mới. |
| Trao đổi dữ liệu (interchange) | Có nhiều hệ thống/ngôn ngữ cần đọc dữ liệu không? | Ưu tiên định dạng phổ biến, tài liệu schema và quy tắc encoding rõ. |
| Lưu trữ dài hạn (archival) | Dữ liệu có cần đọc sau nhiều năm và qua nhiều phiên bản ứng dụng không? | Cần version, schema, tài liệu định dạng, checksum và chiến lược migration. |

Hãy ghi nhận thêm kích thước tệp điển hình và tối đa, số lượng bản ghi, độ dài bản ghi, tần suất cập nhật, số reader/writer đồng thời, yêu cầu tìm kiếm, thời gian khôi phục và khả năng mất dữ liệu được chấp nhận. Những yêu cầu này là cơ sở cho quyết định.

## 2. JSON: dữ liệu có cấu trúc và lồng nhau

JSON biểu diễn object, array, string, number, boolean và null. Nó phù hợp với dữ liệu có cấu trúc, trường tùy chọn và quan hệ lồng nhau. Tên trường giúp nội dung dễ đọc, dễ debug và dễ trao đổi giữa nhiều ngôn ngữ.

Ví dụ một tài liệu JSON:

```json
{
  "formatVersion": 2,
  "generatedAt": "2026-12-09T03:00:00Z",
  "customers": [
    {
      "id": "C-1001",
      "name": "Nguyen An",
      "active": true,
      "tags": ["priority", "online"]
    },
    {
      "id": "C-1002",
      "name": "Tran Binh",
      "active": false,
      "tags": []
    }
  ]
}
```

### Ưu điểm

- Thể hiện object, array và dữ liệu lồng nhau tự nhiên.
- Tên trường giúp nội dung tự mô tả hơn dữ liệu theo vị trí cột.
- Hệ sinh thái parser/serializer phong phú, hỗ trợ nhiều ngôn ngữ.
- Có thể thêm trường mới mà nhiều reader vẫn tiếp tục hoạt động nếu reader bỏ qua trường không biết và schema được quản lý tốt.
- Phù hợp với cấu hình, snapshot nhỏ/vừa, payload trao đổi và dữ liệu nghiệp vụ có cấu trúc.

### Hạn chế

- Tên trường và dấu phân cách làm nội dung thường lớn hơn định dạng nhị phân compact.
- Number trong JSON không quy định kiểu số nguyên/decimal chính xác theo schema; ứng dụng phải xác định cách ánh xạ và giới hạn.
- Một tài liệu JSON lớn thường cần parser streaming hoặc cấu trúc dữ liệu trong bộ nhớ; deserialize toàn bộ thành object graph có thể tiêu thụ nhiều heap hơn kích thước tệp.
- JSON không có comment theo chuẩn thông dụng; quy ước mở rộng riêng có thể làm giảm khả năng tương tác.
- Một tài liệu JSON đơn lẻ không thuận tiện cho append an toàn từng bản ghi, vì thêm phần tử vào array thường cần sửa dấu đóng và có thể phải viết lại tài liệu.

### Một tài liệu JSON hay JSON Lines?

JSON document thường chứa một giá trị JSON hoàn chỉnh, ví dụ object hoặc array. JSON Lines (thường gọi NDJSON) là quy ước lưu mỗi dòng là một JSON value độc lập. NDJSON không phải một tài liệu JSON array duy nhất.

```text
{"id":"E-001","type":"CREATED","amount":120}
{"id":"E-002","type":"PAID","amount":120}
{"id":"E-003","type":"REFUNDED","amount":30}
```

Một tệp NDJSON phù hợp với đọc tuần tự, xử lý từng sự kiện và append record. Mỗi dòng có thể parse độc lập, nên ứng dụng không cần nạp cả tệp vào heap. Tuy nhiên, bản ghi vẫn có thể bị ghi dở ở cuối tệp nếu tiến trình dừng giữa lúc ghi; khi khởi động phải xác định cách phát hiện và xử lý dòng cuối không hoàn chỉnh.

### Ví dụ đọc NDJSON theo dòng bằng Jackson

Java SE không có parser JSON tổng quát. Có thể dùng thư viện như Jackson Databind để parse từng dòng. Đoạn mã sau minh họa cách xử lý streaming theo dòng; lớp `Event` là POJO của ứng dụng:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

void readEvents(Path path, ObjectMapper mapper) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        long lineNumber = 0;
        while ((line = reader.readLine()) != null) {
            lineNumber++;
            if (line.isBlank()) {
                continue;
            }
            try {
                Event event = mapper.readValue(line, Event.class);
                validate(event);
                process(event);
            } catch (IOException | IllegalArgumentException ex) {
                throw new IOException("Invalid event at line " + lineNumber, ex);
            }
        }
    }
}
```

`Event`, `validate` và `process` do ứng dụng định nghĩa. Nếu cần tiếp tục sau một bản ghi sai, hãy xác định chính sách bỏ qua/cách ly và ghi nhận lỗi; không âm thầm bỏ dữ liệu. Với một JSON array lớn, dùng parser streaming của thư viện thay vì `readAllBytes` rồi deserialize toàn bộ nếu bộ nhớ là giới hạn.

## 3. CSV: dữ liệu dạng bảng

CSV (Comma-Separated Values) lưu dữ liệu theo hàng và cột. Mỗi hàng thường tương ứng một bản ghi, mỗi cột tương ứng một thuộc tính. CSV dễ mở bằng bảng tính, công cụ BI, ngôn ngữ phân tích và hệ thống ETL.

Ví dụ:

```csv
customer_id,display_name,active,credit_limit
C-1001,"Nguyen An",true,1200.50
C-1002,"Tran Binh",false,0
C-1003,"Pham, Chi",true,500.00
```

Trường `display_name` của hàng cuối có dấu phẩy bên trong nên được đặt trong dấu nháy kép. Nếu giá trị chứa dấu nháy kép, CSV thường biểu diễn dấu nháy đó bằng cách nhân đôi nó bên trong trường đã quote, ví dụ `"He said ""hello"""`.

### Ưu điểm

- Đơn giản cho dữ liệu phẳng, dạng bảng.
- Có thể đọc tuần tự từng hàng mà không cần nạp toàn bộ tệp.
- Dễ trao đổi với bảng tính, hệ thống báo cáo và công cụ dữ liệu.
- Có thể append một hàng mới ở cuối nếu writer phối hợp đúng và tuân thủ dialect.
- Người dùng có thể kiểm tra dữ liệu bằng trình soạn thảo văn bản.

### Hạn chế

- Không biểu diễn object lồng nhau tự nhiên; dữ liệu phức tạp cần nhiều tệp hoặc quy ước bổ sung.
- CSV không có một schema kiểu dữ liệu thống nhất. Giá trị thường là text và ứng dụng phải chuyển đổi, kiểm tra số, ngày, boolean và null.
- Các hệ thống khác nhau có thể dùng dấu phẩy, dấu chấm phẩy, tab, quy tắc quote, newline và header khác nhau.
- CSV không tự phân biệt chuỗi rỗng, giá trị null, trường bị thiếu và chuỗi ký tự `NULL` nếu không có quy ước riêng.
- Dữ liệu chứa newline, delimiter hoặc quote cần parser đúng chuẩn; tách dòng bằng `readLine()` rồi `split(",")` không phải parser CSV đầy đủ.

### Dialect và quoting

Trước khi trao đổi CSV, cần thống nhất:

- Delimiter: dấu phẩy, dấu chấm phẩy hay ký tự khác.
- Quote character và cách escape quote bên trong trường.
- Có header hay không; tên và thứ tự cột.
- Charset, thường chọn UTF-8 và ghi rõ quy ước BOM nếu có.
- Quy tắc newline và xử lý trường có newline bên trong dấu quote.
- Định dạng ngày giờ, timezone, decimal separator và boolean.
- Cách biểu diễn null, chuỗi rỗng và trường thiếu.

Đừng giả định mọi file `.csv` đều dùng cùng một dialect. Một file xuất từ bảng tính có thể dùng `;` làm delimiter tùy locale. Dùng thư viện CSV đã được kiểm chứng để parse và serialize; không tự tách bằng `String.split` cho dữ liệu có thể chứa quote hoặc delimiter trong trường.

### Ví dụ minh họa đọc CSV

Với thư viện Apache Commons CSV, có thể cấu hình delimiter, header và quote theo hợp đồng dữ liệu. Đoạn sau minh họa cách duyệt từng record; phiên bản thư viện cụ thể cần được chọn và khóa trong dependency management của dự án:

```java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Files;
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;

void importCustomers(Path path) throws IOException {
    CSVFormat format = CSVFormat.RFC4180.builder()
            .setHeader()
            .setSkipHeaderRecord(true)
            .build();

    try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
         CSVParser parser = CSVParser.parse(reader, format)) {
        for (CSVRecord row : parser) {
            String id = row.get("customer_id");
            String name = row.get("display_name");
            boolean active = Boolean.parseBoolean(row.get("active"));
            validateCustomer(id, name, active);
            saveCustomer(id, name, active);
        }
    }
}
```

`validateCustomer` và `saveCustomer` do ứng dụng định nghĩa. `Boolean.parseBoolean` chỉ trả `true` khi chuỗi bằng `true` không phân biệt hoa thường; dữ liệu sai như `yes` sẽ trở thành `false`, vì vậy nếu đầu vào không tin cậy hãy kiểm tra giá trị thuộc tập cho phép trước khi chuyển kiểu. Tương tự, cần parse số và ngày với locale/format được chỉ định, không dựa vào mặc định máy.

### Rủi ro CSV khi mở bằng bảng tính

Một số chương trình bảng tính diễn giải ô bắt đầu bằng `=`, `+`, `-` hoặc `@` như công thức. Nếu CSV chứa dữ liệu do người dùng nhập và được mở bằng bảng tính, có thể phát sinh CSV formula injection. Khi xuất cho người dùng, cần có chính sách trung hòa các giá trị nguy hiểm phù hợp với công cụ đích; không thay đổi dữ liệu lưu trữ gốc một cách âm thầm.

## 4. Định dạng riêng: kiểm soát cấu trúc byte

Định dạng riêng là cấu trúc dữ liệu do ứng dụng thiết kế, thường ở dạng nhị phân hoặc văn bản có grammar riêng. Nó phù hợp khi định dạng phổ biến không đáp ứng kiểu truy cập, kích thước, tốc độ, tính compact hoặc yêu cầu tương thích đặc thù.

Một định dạng nhị phân có thể bắt đầu bằng header:

```text
+----------------+----------------+----------------+----------------+
| Magic (4 byte) | Version (2 B)  | Flags (2 B)    | Record count   |
+----------------+----------------+----------------+----------------+
| Index offset / metadata                                            |
+--------------------------------------------------------------------+
| Record 0 | Record 1 | Record 2 | ...                               |
+--------------------------------------------------------------------+
```

Header giúp nhận diện file và chọn parser đúng phiên bản. Các trường có thể chứa version định dạng, byte order, số lượng bản ghi, vị trí index, checksum hoặc flags. Cần tài liệu hóa chính xác độ dài, kiểu số, signed/unsigned, byte order, encoding và quy tắc tương thích.

### Ưu điểm

- Kiểm soát được layout byte, offset, kích thước và cách mã hóa.
- Có thể tối ưu cho record cố định, positional I/O hoặc cập nhật một vùng cụ thể.
- Giảm overhead so với JSON/CSV trong một số workload.
- Có thể hỗ trợ checksum, sequence number, compression hoặc index ngay trong format.
- Phù hợp với dữ liệu lớn cần đọc một phần mà không parse toàn bộ.

### Hạn chế

- Phải tự thiết kế parser, serializer, validation, versioning và công cụ debug.
- Dễ tạo lỗi tương thích nếu thay đổi layout mà không có version.
- Khó kiểm tra bằng mắt và khó trao đổi với hệ thống không có thư viện tương ứng.
- Một parser lỗi có thể cấp phát quá lớn hoặc đọc sai offset nếu không kiểm tra dữ liệu đầu vào.
- Cần kiểm thử trên nhiều phiên bản ứng dụng và dữ liệu cũ.

### Bản ghi độ dài cố định

Nếu mỗi bản ghi có cùng kích thước, offset có thể tính trực tiếp:

\[
\text{offset}(i) = \text{headerSize} + i \times \text{recordSize}
\]

Ví dụ header dài 32 byte và mỗi record dài 64 byte: record thứ 0 bắt đầu ở offset 32, record thứ 1 ở offset 96, record thứ 2 ở offset 160. Có thể dùng `FileChannel.read(buffer, offset)` để đọc record cần thiết mà không quét những record trước đó.

Điểm mạnh là truy cập ngẫu nhiên đơn giản và ít metadata phụ. Hạn chế là trường có độ dài thay đổi phải được giới hạn hoặc đệm; thêm trường mới có thể làm thay đổi record size và cần migration/version mới.

### Bản ghi độ dài biến đổi

Với record có độ dài khác nhau, có thể dùng length prefix:

```text
+----------------+-----------------------------------------+
| Length (4 B)   | Payload (Length bytes)                 |
+----------------+-----------------------------------------+
| Length (4 B)   | Payload (Length bytes)                 |
+----------------+-----------------------------------------+
```

Length prefix cho phép parser biết ranh giới record và bỏ qua trường/payload chưa cần. Phải xác thực length trước khi cấp phát: giá trị không âm, không vượt giới hạn cấu hình, không vượt quá byte còn lại trong tệp và không gây tràn số khi tính offset.

Nếu cần truy cập ngẫu nhiên record biến độ dài, cần index ánh xạ record ID hoặc ordinal sang offset. Index có thể được xây dựng lại bằng cách quét file, nhưng nếu index lưu riêng thì phải công bố và backup nhất quán với payload.

## 5. Ví dụ record nhị phân có length prefix

Ví dụ sau ghi từng bản ghi dạng UTF-8, đặt độ dài byte trước payload. Dùng `DataOutputStream` để ghi số nguyên big-endian và payload; khi đọc, xác thực length trước khi cấp phát mảng.

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeRecords(Path path, Iterable<String> records) throws IOException {
    try (DataOutputStream out = new DataOutputStream(
            new BufferedOutputStream(Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE)))) {
        for (String record : records) {
            byte[] payload = record.getBytes(StandardCharsets.UTF_8);
            if (payload.length > 1_000_000) {
                throw new IOException("Record exceeds maximum size");
            }
            out.writeInt(payload.length);
            out.write(payload);
        }
    }
}

void readRecords(Path path) throws IOException {
    try (DataInputStream in = new DataInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        while (true) {
            int firstByte = in.read();
            if (firstByte == -1) {
                break; // EOF đúng tại ranh giới record
            }
            byte[] remainingHeader = new byte[3];
            try {
                in.readFully(remainingHeader);
            } catch (EOFException truncatedHeader) {
                throw new IOException("Truncated record length header", truncatedHeader);
            }
            int length = (firstByte << 24)
                    | ((remainingHeader[0] & 0xff) << 16)
                    | ((remainingHeader[1] & 0xff) << 8)
                    | (remainingHeader[2] & 0xff);

            if (length < 0 || length > 1_000_000) {
                throw new IOException("Invalid record length: " + length);
            }

            byte[] payload = new byte[length];
            try {
                in.readFully(payload);
            } catch (EOFException truncated) {
                throw new IOException("Truncated record payload", truncated);
            }

            String record = new String(payload, StandardCharsets.UTF_8);
            processRecord(record);
        }
    }
}
```

`processRecord` do ứng dụng định nghĩa. Ví dụ đọc byte đầu của header trước để phân biệt EOF sạch tại ranh giới record với trường hợp header bị cắt giữa chừng; ba byte còn lại phải được đọc đủ. Phép ghép byte ở đây diễn giải length theo big-endian, cùng thứ tự mà `DataOutputStream.writeInt()` sử dụng.

`new String(payload, UTF_8)` thay thế một số chuỗi byte UTF-8 không hợp lệ bằng ký tự thay thế. Nếu format yêu cầu từ chối encoding sai, hãy dùng `StandardCharsets.UTF_8.newDecoder()` với `CodingErrorAction.REPORT` cho cả malformed input và unmappable character, rồi xử lý `CharacterCodingException`.

Định dạng minh họa chưa có magic number, format version, checksum hoặc cơ chế commit. Không nên dùng nguyên mẫu này cho dữ liệu quan trọng nếu chưa bổ sung các phần đó. Nếu tiến trình dừng sau khi ghi length nhưng trước khi ghi đủ payload, reader sẽ phát hiện record bị cắt và phải áp dụng chính sách phục hồi.

## 6. Truy cập ngẫu nhiên và index

JSON và CSV thường được parse theo luồng từ đầu đến cuối. Có thể truy cập gần ngẫu nhiên bằng index phụ, nhưng cần thiết kế index và payload như một đơn vị nhất quán.

Các phương án thường gặp:

- **Fixed-size records**: tính offset trực tiếp từ ordinal; phù hợp khi mọi record có cùng kích thước.
- **Offset index**: lưu `recordId -> offset, length`; reader tra index rồi đọc payload tại offset.
- **Sparse index**: lưu offset mỗi N bản ghi; reader nhảy đến điểm gần nhất rồi quét một đoạn ngắn.
- **Partitioning**: chia dữ liệu theo ngày, tenant hoặc key; tìm đúng file trước khi scan.
- **Sidecar index**: lưu index riêng để có thể xây dựng lại; phải gắn version/checksum hoặc generation với payload.

Ví dụ positional read cho record cố định:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

byte[] readFixedRecord(FileChannel channel, long index,
                       int headerSize, int recordSize) throws IOException {
    if (index < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record coordinates");
    }

    long offset;
    try {
        offset = Math.addExact(headerSize,
                Math.multiplyExact(index, (long) recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }

    ByteBuffer buffer = ByteBuffer.allocate(recordSize)
            .order(ByteOrder.BIG_ENDIAN);
    long position = offset;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Record is outside the file");
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }
        position += count;
    }
    return buffer.array();
}
```

Ví dụ giả định `channel` đã được mở ở chế độ đọc và record layout đã được xác định. `Math.multiplyExact` và `Math.addExact` giúp phát hiện overflow khi tính offset. Trong ứng dụng thật, còn phải kiểm tra `index` nhỏ hơn số record đã công bố, xác minh header và bảo đảm tệp không bị thay đổi trong lúc đọc.

Nếu dùng JSON hoặc CSV và cần truy cập record nhanh, có thể xây dựng sidecar index chứa offset byte của từng record. Tuy nhiên, không được tính offset bằng số ký tự Java: UTF-8 dùng số byte biến đổi cho mỗi ký tự. Parser CSV còn phải hiểu quote và newline bên trong trường, nên không thể coi mỗi dòng vật lý luôn là một record CSV. Index phải được tạo bằng cùng quy tắc parser/encoding của format.

## 7. Append-only và cập nhật tại chỗ

Định dạng phù hợp với append-only khác với định dạng phù hợp cho cập nhật ngẫu nhiên.

| Định dạng | Append record | Sửa một record giữa tệp | Ghi chú |
|---|---|---|---|
| JSON document (object/array) | Không thuận tiện; thường phải viết lại cấu trúc | Thường phải parse và serialize lại | Tốt cho snapshot nhỏ/vừa. |
| NDJSON | Thuận tiện nếu ghi mỗi JSON value thành một dòng | Thường phải viết lại hoặc tạo generation mới | Hợp với event log tuần tự; cần xử lý dòng cuối bị cắt. |
| CSV | Thuận tiện khi append hàng theo đúng dialect | Thường phải rewrite file hoặc partition | Header chỉ ghi một lần; record có thể chứa newline trong quote. |
| Binary length-prefixed | Thuận tiện khi thêm record cuối | Không đơn giản nếu kích thước thay đổi | Có thể scan tuần tự và phát hiện record cuối bị cắt. |
| Binary fixed-size | Có thể append slot mới | Có thể ghi đè slot có offset cố định | Phù hợp positional I/O, nhưng cần khóa và commit. |

### Append không tự đảm bảo an toàn đồng thời

Hai tiến trình cùng append có thể ghi xen kẽ hoặc tạo record không hoàn chỉnh tùy cách mở, provider và kích thước thao tác. `StandardOpenOption.APPEND` không phải khóa liên tiến trình và không tự tạo giao dịch cho một record gồm nhiều lần write. Nếu nhiều writer, hãy dùng một writer duy nhất, một lock file ổn định hoặc một giao thức hàng đợi/điều phối.

### Cập nhật bằng generation mới

Với JSON document hoặc CSV lớn, cách an toàn thường là ghi phiên bản mới vào tệp tạm, kiểm tra nội dung, force theo yêu cầu rồi thay thế tệp hiện hành bằng atomic move nếu provider hỗ trợ. Với dữ liệu lớn, có thể ghi partition hoặc generation mới thay vì rewrite toàn bộ kho. Giữ bản trước để rollback và áp dụng retention sau khi reader cũ không còn sử dụng.

Với định dạng nhị phân cho phép ghi đè record tại offset, positional write vẫn có thể chỉ ghi một phần trước khi lỗi. Nếu một record gồm nhiều trường hoặc nhiều vùng, cần checksum, sequence/version, marker commit, journal hoặc copy-on-write để reader không chấp nhận trạng thái nửa cũ nửa mới.

## 8. Schema evolution và tương thích phiên bản

Dữ liệu trên đĩa có thể tồn tại lâu hơn phiên bản ứng dụng đã tạo ra nó. Vì vậy, format phải có cách nhận diện phiên bản và quy tắc khi schema thay đổi.

### JSON

- Thêm trường tùy chọn thường dễ tương thích nếu reader cũ bỏ qua trường không biết.
- Đổi tên hoặc đổi kiểu trường có thể làm reader cũ/new reader không tương thích.
- Cần quy định giá trị mặc định khi trường bị thiếu và cách phân biệt thiếu với `null`.
- Dùng `formatVersion` hoặc schema identifier nếu cần chọn migration/parser.

### CSV

- Thêm/xóa/đổi thứ tự cột ảnh hưởng reader dựa vào vị trí.
- Header giúp ánh xạ tên cột nhưng tên cột vẫn cần quy tắc version và alias.
- Giá trị ngày, decimal, boolean và null phải có format rõ ràng.
- Có thể đưa version vào tên file, metadata đi kèm hoặc một dòng metadata riêng theo dialect đã thống nhất.

### Định dạng riêng

- Dùng magic number để nhận diện file và version để chọn layout.
- Quy định byte order, độ rộng số, signedness, charset và alignment.
- Dành chỗ cho flags hoặc trường mở rộng nếu cần tiến hóa.
- Reader phải từ chối version không hỗ trợ với lỗi rõ ràng, không thử đoán layout.
- Có migration tạo generation mới và giữ bản cũ trong thời gian rollback.

Không tái sử dụng một version number cho hai layout khác nhau. Nếu thay đổi làm reader diễn giải byte theo cách khác, tăng format version hoặc tạo schema identifier mới.

## 9. Validation, integrity và an toàn đầu vào

Định dạng hợp lệ về cú pháp chưa chắc là dữ liệu hợp lệ về nghiệp vụ. Mỗi lần đọc nên có các lớp kiểm tra phù hợp:

1. **Giới hạn tài nguyên**: kích thước tệp, số bản ghi, độ dài chuỗi, độ sâu JSON, số cột và kích thước payload.
2. **Cấu trúc**: JSON parse thành công; CSV có đúng header/column count; binary có magic, version, length và offset hợp lệ.
3. **Kiểu dữ liệu**: số nằm trong range, ngày giờ đúng format, charset hợp lệ, enum thuộc tập cho phép.
4. **Nghiệp vụ**: ID duy nhất, tham chiếu tồn tại, trạng thái hợp lệ và các bất biến được thỏa mãn.
5. **Toàn vẹn**: kích thước và checksum/hash khớp với manifest hoặc header tin cậy.

Không tin length, offset hoặc số lượng bản ghi lấy từ file trước khi kiểm tra. Không cấp phát mảng theo length tùy ý. Với JSON, đặt giới hạn độ sâu và kích thước token nếu thư viện hỗ trợ. Với CSV, giới hạn độ dài trường và số cột. Với mọi định dạng, xử lý encoding lỗi theo chính sách rõ ràng.

Checksum như SHA-256 phát hiện byte khác với digest tham chiếu. Nếu người sửa payload cũng sửa được manifest chứa digest, hash không chứng minh nguồn gốc dữ liệu. Khi cần xác thực chống sửa đổi có chủ đích, dùng HMAC hoặc chữ ký số và bảo vệ khóa riêng biệt.

## 10. Ghi bền vững và phục hồi theo định dạng

Định dạng quyết định cách phát hiện record bị cắt và cách tiếp tục đọc sau sự cố:

| Định dạng | Dấu hiệu có thể dùng để phát hiện lỗi | Chiến lược phục hồi thường gặp |
|---|---|---|
| JSON document | Parser gặp EOF/syntax error; thiếu dấu đóng hoặc trường bắt buộc | Giữ snapshot cũ; ghi bản mới vào temp rồi công bố sau validation. |
| NDJSON | Dòng cuối không parse được hoặc không có newline kết thúc theo quy ước | Chỉ chấp nhận các dòng hoàn chỉnh; cách ly/cắt phần đuôi theo chính sách. |
| CSV | Hàng cuối thiếu cột, quote chưa đóng hoặc kiểu dữ liệu sai | Giữ hàng hợp lệ trước đó nếu định dạng cho phép; ghi lỗi hàng và nhập lại từ checkpoint. |
| Binary length-prefixed | Header length có nhưng payload không đủ byte | Dừng tại record hoàn chỉnh cuối cùng; kiểm tra checksum/commit marker. |
| Binary fixed-size | File length không khớp header/count hoặc record checksum sai | Bỏ qua record lỗi, phục hồi từ journal/backup hoặc generation trước. |

Với snapshot, nên ghi vào tệp tạm trong cùng filesystem, đóng/force, kiểm chứng rồi công bố bằng atomic move nếu có hỗ trợ. Với append log, cần record boundary, sequence number và cách nhận diện commit. Với nhiều tệp như payload và index, cần manifest/generation để công bố chúng như một bộ nhất quán; hai thao tác move riêng không tạo thành giao dịch nguyên tử.

## 11. Ma trận lựa chọn theo workload

| Workload | Lựa chọn khởi đầu | Vì sao | Cần bổ sung |
|---|---|---|---|
| Cấu hình ứng dụng nhỏ, lồng nhau | JSON document | Dễ đọc, dễ review và hỗ trợ cấu trúc lồng nhau | Schema/version, validation, ghi temp và publish. |
| Export báo cáo cho bảng tính | CSV | Phổ biến với dữ liệu dạng bảng | Dialect, UTF-8, quoting, null và formula injection policy. |
| Event log chỉ append, đọc tuần tự | NDJSON | Mỗi event độc lập, dễ xử lý theo dòng | Sequence ID, xử lý tail bị cắt, writer coordination và rotation. |
| Import/export dữ liệu tabular lớn | CSV streaming | Không cần giữ toàn bộ file trong heap | Parser đúng chuẩn, giới hạn trường, checkpoint và lỗi từng hàng. |
| Snapshot object nhỏ/vừa | JSON document | Tự mô tả, dễ debug | Atomic publish, checksum và backup. |
| Bản ghi cố định, truy cập theo index | Binary fixed-size | Tính offset trực tiếp, positional I/O | Header/version, bounds check, lock và commit protocol. |
| Record biến độ dài, scan tuần tự | Binary length-prefixed | Parser tìm ranh giới từng record | Length limit, checksum, version và tail recovery. |
| Dữ liệu lớn, tra cứu theo key | Binary hoặc container + index | Đọc đúng vùng dữ liệu thay vì parse toàn bộ | Index nhất quán, generation, checksum và rebuild strategy. |
| Trao đổi giữa hệ thống không kiểm soát được | JSON hoặc CSV theo hợp đồng | Hệ sinh thái hỗ trợ rộng | Schema contract, encoding, compatibility tests. |

Đây là lựa chọn khởi đầu. Nếu định dạng phổ biến đáp ứng workload với chi phí chấp nhận được, thường nên ưu tiên nó để giảm gánh nặng bảo trì. Chỉ tạo định dạng riêng khi có yêu cầu cụ thể mà định dạng phổ biến không đáp ứng tốt.

## 12. Quy trình ra quyết định

1. **Mô tả truy cập**: đọc toàn bộ, scan tuần tự, append, random access hay cập nhật tại chỗ.
2. **Đặt giới hạn**: kích thước tệp, số bản ghi, độ dài trường và bộ nhớ tối đa.
3. **Xác định người dùng dữ liệu**: chỉ Java hay nhiều hệ thống/ngôn ngữ/công cụ bảng tính.
4. **Chọn cấu trúc**: JSON document/NDJSON, CSV với dialect cụ thể hoặc binary/text format riêng.
5. **Định nghĩa schema**: tên trường, kiểu dữ liệu, encoding, version và quy tắc tương thích.
6. **Định nghĩa lỗi**: record bị cắt, trường sai, checksum lệch, version không hỗ trợ và hành vi phục hồi.
7. **Định nghĩa ghi**: truncate/append/positional update, atomic publish, force và khóa đồng thời.
8. **Đo trên workload thật**: throughput, latency, heap, CPU, dung lượng và thời gian phục hồi.
9. **Kiểm thử dữ liệu cũ và mới**: migration, rollback, reader/writer nhiều phiên bản và restore backup.

## 13. Những sai lầm thường gặp

### Dùng `split(",")` để parse CSV

Trường CSV có thể chứa delimiter, quote và newline. Dùng parser tuân thủ dialect thay vì tách chuỗi thủ công.

### Parse toàn bộ JSON lớn thành object graph

Với dữ liệu lớn, cách này có thể gây áp lực heap. Dùng parser streaming hoặc NDJSON nếu mô hình dữ liệu cho phép.

### Coi NDJSON là một JSON array

NDJSON gồm nhiều JSON value độc lập, mỗi value trên một dòng. Dùng parser từng dòng và quy định rõ xử lý dòng cuối.

### Dùng CSV cho dữ liệu lồng nhau mà không có hợp đồng

CSV không có cấu trúc object/array. Nếu phải mã hóa JSON trong một ô hoặc tạo nhiều file liên quan, cần tài liệu hóa schema và quan hệ rõ ràng.

### Tự thiết kế binary format chỉ để tiết kiệm vài byte

Định dạng riêng kéo theo parser, versioning, migration, debug tool và test tương thích. Chỉ chọn khi lợi ích đo được hoặc yêu cầu truy cập thực sự cần.

### Không version hóa định dạng

Ứng dụng mới có thể đọc sai byte cũ hoặc ngược lại. Đưa format version vào header/manifest và từ chối version không hỗ trợ.

### Coi append là atomic

Append không tự giải quyết nhiều writer, partial record hoặc crash. Cần lock/giao thức writer và cách phát hiện record chưa hoàn chỉnh.

### Tin checksum không được bảo vệ

Checksum lưu cạnh payload có thể bị thay cùng payload. Dùng nguồn digest tin cậy hoặc MAC/chữ ký nếu cần xác thực.

## 14. Kiểm thử định dạng và kiểu truy cập

Tạo bộ dữ liệu mẫu có kết quả mong đợi và kiểm thử các trường hợp:

- Tệp rỗng, một record, nhiều record và tệp gần giới hạn kích thước.
- Unicode tiếng Việt, ký tự ngoài BMP, dấu phẩy, quote, newline và chuỗi rỗng.
- JSON thiếu trường, trường thừa, kiểu sai, lồng nhau quá sâu và JSON bị cắt.
- CSV thiếu/thừa cột, quote không đóng, delimiter trong trường, newline trong trường và dialect khác nhau.
- Binary sai magic, version không hỗ trợ, length âm/quá lớn, offset overflow và payload bị cắt.
- Hai writer append đồng thời, crash giữa record và retry sau khi khởi động.
- Reader cũ đọc dữ liệu mới, reader mới đọc dữ liệu cũ và migration/rollback.
- Checksum sai, index lệch payload, backup/restore và phục hồi generation trước.

Benchmark phải dùng cùng dữ liệu và cùng thao tác nghiệp vụ. Đo cả thời gian parse/serialize, đọc/ghi, heap, CPU, dung lượng và chi phí force nếu có. Không so sánh JSON deserialize toàn bộ với binary chỉ đọc một trường rồi kết luận định dạng nhị phân luôn nhanh hơn; workload phải tương đương.

## Bài tập thực hành

Thiết kế một kho lưu sự kiện gồm các trường `eventId`, `eventType`, `occurredAt` và `payload`. Triển khai ba biến thể: JSON document chứa array, NDJSON một sự kiện mỗi dòng và CSV cho các trường phẳng. Đo khả năng đọc tuần tự, append và mức sử dụng bộ nhớ với cùng số lượng sự kiện.

Tiếp theo, thiết kế một định dạng nhị phân length-prefixed có magic number và format version. Viết writer/reader Java, kiểm tra length trước cấp phát, phát hiện record cuối bị cắt và tính checksum cho payload. Thêm index ánh xạ `eventId` sang offset để đọc một sự kiện mà không scan toàn bộ tệp.

Cuối cùng, mô phỏng crash giữa lúc append, thay đổi schema và restore từ backup. Viết bảng quyết định nêu rõ định dạng nào được chọn cho từng kiểu truy cập, giới hạn bộ nhớ, khả năng tương tác, chi phí bảo trì và quy trình phục hồi.
