# Lựa chọn văn bản, nhị phân và định dạng có cấu trúc

Khi lưu dữ liệu vào tệp, ứng dụng phải chọn cách biểu diễn trạng thái trong byte. Có thể ghi văn bản để con người dễ đọc, ghi dữ liệu nhị phân để kiểm soát kích thước và cách mã hóa, hoặc dùng một định dạng có cấu trúc để mô tả trường, kiểu dữ liệu và ranh giới bản ghi. Mỗi lựa chọn ảnh hưởng đến khả năng trao đổi dữ liệu, tốc độ đọc ghi, truy cập theo vị trí, nâng cấp schema và phục hồi sau sự cố.

Không có một định dạng tốt nhất cho mọi loại dữ liệu. Một tệp cấu hình nhỏ thường cần dễ kiểm tra và chỉnh sửa; nhật ký sự kiện cần ghi nối tiếp và nhận biết phần cuối chưa hoàn chỉnh; kho dữ liệu lớn có thể cần bản ghi nhị phân có độ dài, sequence và checksum; dữ liệu trao đổi giữa nhiều hệ thống cần schema và quy tắc tương thích rõ ràng.

Trong Java, `Path` và `Files` quản lý vị trí và thao tác tệp; `InputStream`, `OutputStream`, `Reader`, `Writer`, `DataInputStream`, `DataOutputStream`, `ByteBuffer` và `FileChannel` cung cấp các cách chuyển đổi dữ liệu thành byte. Chúng không tự quyết định schema của ứng dụng. Schema, framing, versioning và quy tắc kiểm tra phải được thiết kế ở tầng định dạng.

## 1. Ba khái niệm cần tách biệt

Khi thiết kế một định dạng lưu trữ, hãy phân biệt ba khái niệm:

1. **Biểu diễn (*representation*):** giá trị được mã hóa thành byte ra sao, ví dụ số nguyên 32 bit big-endian, chuỗi UTF-8 hoặc số thập phân dưới dạng văn bản.
2. **Cấu trúc (*structure/schema*):** dữ liệu gồm những trường nào, kiểu gì, trường nào bắt buộc, trường nào có thể thiếu và các trường liên hệ với nhau thế nào.
3. **Đóng khung bản ghi (*framing*):** cách nhận biết nơi một bản ghi bắt đầu và kết thúc trong luồng byte, ví dụ một dòng, dấu phân cách, trường độ dài hoặc kích thước cố định.

Một tệp có thể chứa JSON nhưng vẫn cần quy tắc framing nếu chứa nhiều đối tượng. Một tệp nhị phân có thể dùng cấu trúc rõ ràng nhưng không thể phục hồi nếu không biết độ dài bản ghi. Ngược lại, có ranh giới dòng không có nghĩa dữ liệu đã có schema đủ chặt chẽ.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Representation | Giá trị thành byte như thế nào? | UTF-8, IEEE 754, big-endian |
| Schema | Một bản ghi có trường nào và quy tắc gì? | `id: long`, `balance: decimal`, `revision: long` |
| Framing | Đọc đến đâu thì kết thúc một bản ghi? | Newline, length prefix, fixed-size record |

Ba phần này cần được ghi thành đặc tả. Nếu chỉ dựa vào cách tuần tự hóa ngầm định của một phiên bản chương trình, dữ liệu có thể khó đọc hoặc không tương thích khi ứng dụng được nâng cấp.

## 2. So sánh văn bản, nhị phân và định dạng có cấu trúc

### Văn bản

Định dạng văn bản biểu diễn dữ liệu bằng ký tự theo một charset xác định, thường là UTF-8. Ví dụ gồm `.txt`, `.properties`, CSV, JSON, JSON Lines và XML. Con người có thể mở tệp bằng trình soạn thảo, tìm kiếm bằng công cụ dòng lệnh và so sánh các phiên bản bằng diff.

Ưu điểm:

- Dễ kiểm tra, chẩn đoán và chỉnh sửa khi cần.
- Thuận tiện trao đổi giữa ngôn ngữ lập trình và hệ điều hành.
- Có thể dùng công cụ phổ biến để lọc, tìm kiếm và xử lý.
- Thường dễ mở rộng trường tùy chọn nếu schema quy định rõ.

Hạn chế:

- Dữ liệu thường lớn hơn biểu diễn nhị phân tương đương.
- Cần parse chuỗi và chuyển kiểu; số thập phân, ngày giờ và giá trị null cần quy tắc thống nhất.
- Ký tự có độ dài byte thay đổi trong UTF-8, nên offset byte không thể suy ra trực tiếp từ số ký tự.
- Escape và delimiter có thể phức tạp, đặc biệt với CSV hoặc văn bản nhiều dòng.

### Nhị phân

Định dạng nhị phân biểu diễn dữ liệu trực tiếp bằng byte theo quy tắc đã định nghĩa. Ví dụ gồm các bản ghi dùng `ByteBuffer`, `DataOutputStream`, định dạng block tự thiết kế hoặc định dạng chuẩn như Protocol Buffers, Avro và CBOR.

Ưu điểm:

- Có thể kiểm soát kích thước và cách biểu diễn trường chính xác.
- Thường giảm chi phí parse văn bản và dung lượng lưu trữ.
- Có thể hỗ trợ truy cập theo vị trí với bản ghi cố định hoặc index.
- Có thể đóng khung rõ ràng bằng độ dài, sequence và checksum.

Hạn chế:

- Khó kiểm tra bằng mắt nếu không có công cụ giải mã.
- Phải quy định byte order, độ dài, signedness, encoding và version.
- Lỗi một trường độ dài có thể làm lệch vị trí đọc của các bản ghi phía sau.
- Thay đổi schema cần kế hoạch tương thích và migration.

### Định dạng có cấu trúc

Định dạng có cấu trúc mô tả dữ liệu thành trường, mảng, đối tượng hoặc thông điệp theo schema. Nó có thể là văn bản như JSON/XML hoặc nhị phân như Protocol Buffers/Avro. “Có cấu trúc” mô tả cách tổ chức dữ liệu, còn “văn bản/nhị phân” mô tả cách biểu diễn byte.

Định dạng có cấu trúc giúp chương trình biết trường nào thuộc về đối tượng nào, trường nào có kiểu số, chuỗi hoặc danh sách. Tuy nhiên, vẫn phải chọn schema, quy tắc versioning và framing ở cấp tệp hoặc bản ghi.

| Tiêu chí | Văn bản | Nhị phân | Có cấu trúc |
|---|---|---|---|
| Dễ đọc bằng mắt | Thường cao | Thấp | Tùy định dạng; JSON/XML cao |
| Kích thước | Thường lớn hơn | Có thể nhỏ gọn | Phụ thuộc encoding và schema |
| Parse | Chuyển đổi từ ký tự | Đọc byte theo layout | Parse trường theo schema |
| Tương thích | Có thể dễ nếu quy tắc trường rõ | Cần quản lý chặt | Có thể hỗ trợ tương thích nếu schema thiết kế tốt |
| Truy cập theo vị trí | Cần index hoặc framing | Có thể thuận tiện | Phụ thuộc định dạng và index |
| Chẩn đoán thủ công | Dễ hơn | Khó hơn | Dễ nếu là JSON/XML; khó nếu nhị phân |

## 3. Chọn định dạng theo mục đích sử dụng

Hãy chọn theo cách dữ liệu được tạo, đọc, trao đổi và phục hồi:

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Cấu hình nhỏ cần chỉnh sửa thủ công | Properties, JSON hoặc YAML nếu có parser phù hợp | Dễ xem và thay đổi |
| Trao đổi dữ liệu với dịch vụ khác | JSON hoặc schema nhị phân chuẩn | Có quy tắc liên vận và thư viện phổ biến |
| Xuất dữ liệu dạng bảng | CSV với quy tắc quoting rõ ràng | Dễ dùng với bảng tính và công cụ phân tích |
| Nhật ký chỉ ghi nối tiếp | JSON Lines hoặc framing nhị phân | Có thể đọc từng bản ghi và phát hiện phần đuôi lỗi |
| Snapshot toàn bộ trạng thái | JSON hoặc định dạng nhị phân có version | Đọc và xác minh như một đơn vị |
| Tệp lớn cần lookup theo ID | Bản ghi có cấu trúc và index | Tìm offset mà không quét toàn bộ |
| Dữ liệu số lượng lớn, schema ổn định | Định dạng nhị phân có schema | Giảm dung lượng và chi phí parse |
| Dữ liệu cần chẩn đoán trực tiếp | Văn bản có schema rõ | Dễ kiểm tra khi vận hành |

Không nên chọn nhị phân chỉ vì nghĩ rằng nó luôn nhanh hơn. Nếu ứng dụng phải giải mã phức tạp, cập nhật index và chuyển đổi schema, tổng chi phí có thể lớn hơn JSON. Tương tự, không nên chọn JSON cho mọi trường hợp nếu kích thước tệp, chi phí parse hoặc truy cập theo vị trí là giới hạn chính.

## 4. Văn bản cần charset và quy tắc giá trị rõ ràng

Tệp văn bản là một chuỗi byte được giải mã theo charset. Hãy chỉ định charset tường minh, thường là UTF-8, thay vì phụ thuộc charset mặc định của máy chạy.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeText(Path path, String text) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            path,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        writer.write(text);
    }
}

static String readText(Path path) throws IOException {
    StringBuilder result = new StringBuilder();
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        char[] buffer = new char[4096];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
    }
    return result.toString();
}
```

Ví dụ dùng UTF-8 rõ ràng cho cả đọc và ghi. Khi tệp lớn, không nên luôn ghép toàn bộ nội dung vào một `StringBuilder`; hãy xử lý từng dòng hoặc từng khối để giới hạn RAM.

Một đặc tả văn bản nên quy định:

- Charset, thường là UTF-8.
- Có hay không có BOM và cách xử lý nếu gặp BOM.
- Quy tắc xuống dòng: LF hoặc CRLF; parser có thể chấp nhận cả hai nếu cần.
- Quy tắc biểu diễn số, dấu thập phân và đơn vị.
- Cách biểu diễn ngày giờ, nên dùng định dạng chuẩn có timezone hoặc UTC.
- Cách phân biệt trường thiếu, chuỗi rỗng và `null`.
- Cách escape delimiter, dấu nháy và ký tự xuống dòng.

Không dùng locale mặc định để parse số hoặc ngày giờ trong định dạng lưu trữ. Ví dụ, `1,25` và `1.25` có thể được hiểu khác nhau tùy locale. Hãy dùng định dạng bất biến, chẳng hạn `BigDecimal` với chuỗi số có dấu chấm thập phân theo schema, và ISO-8601 cho thời điểm.

## 5. CSV: phù hợp dữ liệu dạng bảng nhưng cần parser đúng

CSV biểu diễn dữ liệu theo hàng và cột. Một hàng là một bản ghi, các trường được phân cách bằng delimiter, thường là dấu phẩy. CSV dễ trao đổi với bảng tính nhưng không tự mô tả kiểu dữ liệu, khóa chính, null hay phiên bản schema.

Ví dụ:

```csv
id,name,balance,active
101,"Nguyen, An",1250.50,true
102,"Tran ""Binh""",0.00,false
```

Trong CSV, trường chứa delimiter, dấu nháy hoặc xuống dòng cần được quote và escape theo quy tắc. Dùng `line.split(",")` không phải parser CSV đúng vì dấu phẩy có thể xuất hiện bên trong trường được quote. Một trường có thể chứa xuống dòng, vì vậy một dòng vật lý không phải lúc nào cũng là một bản ghi CSV hoàn chỉnh.

Nếu dùng CSV, hãy xác định:

- Header có bắt buộc không và tên cột có phân biệt hoa thường không.
- Thứ tự cột có cố định không; parser có được phép đọc cột không biết không.
- Dấu phân cách, quy tắc quote và escape.
- Cách biểu diễn null, chuỗi rỗng và giá trị thiếu.
- Kiểu dữ liệu, đơn vị, độ chính xác và timezone.
- Cách xử lý hàng sai số cột hoặc giá trị không hợp lệ.

Với Java, nên dùng thư viện CSV có hỗ trợ chuẩn quoting thay vì tự tách chuỗi. Nếu không muốn thêm thư viện, chỉ tự viết parser khi định dạng con được giới hạn rõ ràng và đã có kiểm thử cho delimiter, quote, CRLF, newline trong trường và dữ liệu lỗi.

## 6. JSON và JSON Lines

### JSON cho snapshot hoặc tài liệu đơn

JSON mô tả object, array, string, number, boolean và null. Nó dễ đọc, hỗ trợ lồng cấu trúc và được nhiều ngôn ngữ xử lý. Một snapshot có thể chứa phiên bản định dạng và sequence:

```json
{
  "formatVersion": 2,
  "sequence": 781,
  "accounts": [
    {
      "id": "acct-17",
      "balanceMinorUnits": 125050,
      "currency": "VND",
      "revision": 8
    }
  ]
}
```

Lưu tiền bằng đơn vị nhỏ nhất dưới dạng số nguyên giúp tránh sai số nhị phân của `float`/`double`. Nếu nghiệp vụ cần số thập phân tùy ý, hãy dùng `BigDecimal` và quy định cách mã hóa, scale, rounding và giới hạn độ chính xác.

JSON không tự quy định schema bắt buộc. Ứng dụng cần kiểm tra trường bắt buộc, kiểu, giới hạn kích thước, giá trị enum và bất biến nghiệp vụ sau khi parse. Không nên tin rằng parse thành công đồng nghĩa dữ liệu hợp lệ.

### JSON Lines cho nhật ký

JSON Lines lưu một JSON value trên mỗi dòng vật lý, thường có phần mở rộng `.jsonl`:

```text
{"type":"PUT","sequence":780,"key":"acct-17","revision":7}
{"type":"DELETE","sequence":781,"key":"acct-17","revision":8}
```

Định dạng này phù hợp với nhật ký append-only vì có thể đọc và xử lý từng bản ghi. Cần thống nhất rằng mỗi record kết thúc bằng newline và serializer không tạo newline vật lý bên trong record. Khi tiến trình dừng giữa lần ghi cuối, dòng cuối có thể thiếu newline hoặc không parse được; quy trình phục hồi cần nhận diện phần đuôi chưa hoàn chỉnh và dừng ở bản ghi hợp lệ cuối cùng.

Không nên bỏ qua một dòng lỗi nằm giữa tệp rồi tiếp tục áp dụng các dòng phía sau nếu các sự kiện có quan hệ thứ tự. Lỗi giữa nhật ký có thể khiến trạng thái phía sau không còn đáng tin cậy. Hãy giữ tệp để điều tra và áp dụng chính sách phục hồi đã định.

## 7. XML và các định dạng văn bản có schema

XML biểu diễn dữ liệu dạng cây bằng element và attribute. Nó có thể phù hợp khi cần namespace, schema validation hoặc tích hợp với hệ thống đã dùng XML. Tuy nhiên, cú pháp và parser phức tạp hơn JSON trong nhiều trường hợp. Khi đọc XML từ nguồn không tin cậy, cần cấu hình parser an toàn, tắt external entities và các tính năng truy cập tài nguyên ngoài theo chính sách phù hợp để tránh XXE và đọc tệp ngoài ý muốn.

Các định dạng như Java Properties phù hợp cho cấu hình key-value đơn giản. Chúng không thay thế schema cho dữ liệu nghiệp vụ phức tạp. Dù chọn định dạng nào, cần quy định cách xử lý khóa trùng, giá trị thiếu, ký tự escape và encoding.

## 8. Định dạng nhị phân: kiểm soát byte chính xác

Định dạng nhị phân cần mô tả layout một cách tường minh. Ví dụ, một header có thể gồm:

```text
+------------+---------+-------------+------------+
| magic (4B) | version | recordCount | flags      |
+------------+---------+-------------+------------+
```

Sau header là các bản ghi. Một đặc tả tốt cần quy định:

- Byte order: big-endian hoặc little-endian.
- Kích thước từng trường theo byte.
- Signed hay unsigned và miền giá trị hợp lệ.
- Cách biểu diễn chuỗi: charset và độ dài byte.
- Độ dài cố định hay biến đổi.
- Alignment/padding nếu có.
- Phiên bản, magic bytes, flags và checksum.
- Giới hạn độ dài và số lượng bản ghi để chống cấp phát quá mức.

Ví dụ ghi một bản ghi đơn giản bằng `ByteBuffer`:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

static byte[] encodeRecord(long id, long revision, int status) {
    ByteBuffer buffer = ByteBuffer.allocate(
            Long.BYTES + Long.BYTES + Integer.BYTES);
    buffer.order(ByteOrder.BIG_ENDIAN);
    buffer.putLong(id);
    buffer.putLong(revision);
    buffer.putInt(status);
    return buffer.array();
}
```

`ByteBuffer` mặc định dùng big-endian, nhưng đặt `order` tường minh giúp đặc tả dễ đọc và tránh phụ thuộc giả định. Khi giải mã, phải dùng cùng byte order và cùng thứ tự trường. Không ghi trực tiếp `hashCode()` của đối tượng làm định danh bền vững vì giá trị này không được thiết kế làm khóa lưu trữ ổn định.

### Dùng `DataOutputStream` và `DataInputStream`

Các lớp này thuận tiện cho trường primitive và chuỗi theo một số quy ước của Java:

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeRecord(Path path, long id, int state)
        throws IOException {
    try (DataOutputStream out = new DataOutputStream(
            Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING))) {
        out.writeLong(id);
        out.writeInt(state);
    }
}

static long[] readRecord(Path path) throws IOException {
    try (DataInputStream in = new DataInputStream(
            Files.newInputStream(path))) {
        long id = in.readLong();
        int state = in.readInt();
        return new long[] { id, state };
    }
}
```

Các phương thức `writeInt`, `writeLong` và các primitive tương ứng ghi theo thứ tự byte được quy định bởi API, là big-endian. `DataOutputStream.writeUTF()` dùng modified UTF-8 với trường độ dài 2 byte, không phải UTF-8 tiêu chuẩn cho mọi chuỗi; nó có giới hạn độ dài và khác cách mã hóa của `StandardCharsets.UTF_8`. Nếu định dạng cần UTF-8 tiêu chuẩn hoặc chuỗi dài tùy ý, hãy tự ghi độ dài byte rồi ghi byte UTF-8.

Ví dụ `readRecord` giả định tệp chứa đúng một bản ghi và đủ byte. Trong định dạng thật, cần header, version, kiểm tra EOF, giới hạn độ dài và xử lý trường hợp có thêm dữ liệu ngoài dự kiến.

## 9. Framing: xác định ranh giới bản ghi

Nếu một tệp chứa nhiều bản ghi, reader phải biết điểm bắt đầu và kết thúc của từng bản ghi. Một số cách đóng khung phổ biến:

### Bản ghi có kích thước cố định

Mọi bản ghi có cùng số byte, ví dụ 32 byte. Offset bản ghi thứ `n` có thể tính bằng `headerSize + n * recordSize`. Cách này dễ truy cập ngẫu nhiên nhưng khó mở rộng trường có độ dài biến đổi.

### Delimiter hoặc newline

Mỗi bản ghi kết thúc bằng ký tự phân cách, ví dụ newline trong JSON Lines. Cách này dễ đọc tuần tự, nhưng delimiter trong dữ liệu phải được escape hoặc xử lý theo quy tắc định dạng. Không thể dùng newline làm delimiter CSV một cách ngây thơ nếu trường được quote có thể chứa newline.

### Length-prefix

Mỗi bản ghi bắt đầu bằng trường độ dài, sau đó là payload:

```text
+----------------+--------------------+
| length (4 byte)| payload (length B) |
+----------------+--------------------+
```

Reader đọc đủ trường length, kiểm tra giá trị nằm trong giới hạn, sau đó đọc đúng số byte payload. Cần quy định length tính theo byte, byte order của trường length và có tính header/checksum vào length hay không.

### Length-prefix kết hợp checksum

Có thể thêm checksum để phát hiện payload bị hỏng:

```text
+----------+---------+----------------+----------+
| magic    | version | payload length | payload  |
+----------+---------+----------------+----------+
| checksum |
+----------+
```

Checksum giúp phát hiện lỗi ngẫu nhiên hoặc ghi thiếu. Nó không tự sửa dữ liệu và không chống được người cố ý sửa cả payload lẫn checksum. Nếu cần xác thực nguồn hoặc chống sửa đổi có chủ đích, cần HMAC hoặc chữ ký số với quản lý khóa phù hợp.

## 10. Độ dài, kiểu dữ liệu và giới hạn an toàn

Không tin trường độ dài trong tệp chỉ vì nó được đọc thành công. Một giá trị lỗi như vài gigabyte có thể khiến chương trình cấp phát quá nhiều RAM. Hãy đặt giới hạn theo đặc tả trước khi tạo mảng hoặc buffer.

```java
static int checkedLength(int length, int maxLength) throws IOException {
    if (length < 0 || length > maxLength) {
        throw new IOException("Invalid record length: " + length);
    }
    return length;
}
```

Khi kiểm tra offset và length, tránh cộng hai số có thể tràn. Nếu `fileSize` là kích thước tệp và `offset` đã được xác nhận không âm, hãy kiểm tra `offset <= fileSize` rồi `length <= fileSize - offset`. Cách này tránh phép cộng `offset + length` tràn số.

Với số nguyên, quy định rõ 32 hay 64 bit, signed hay unsigned. Java không có kiểu primitive unsigned tổng quát cho mọi kích thước; nếu định dạng chứa unsigned 32 bit, có thể đọc bằng `int` rồi chuyển sang `long` bằng `Integer.toUnsignedLong`. Với tiền tệ, tránh `float`/`double` nếu cần số thập phân chính xác; dùng đơn vị nhỏ nhất dạng số nguyên hoặc `BigDecimal` với quy tắc scale rõ ràng.

Với ngày giờ, phân biệt ngày lịch (`LocalDate`), thời điểm tuyệt đối (`Instant`) và thời gian địa phương có múi giờ (`ZonedDateTime`). Định dạng lưu trữ nên ghi timezone hoặc UTC khi lưu một thời điểm. Không lưu ngày giờ dưới dạng chuỗi phụ thuộc locale hoặc timezone mặc định của máy.

## 11. Schema và versioning

Schema mô tả cấu trúc và ý nghĩa dữ liệu. Nó cần có phiên bản vì chương trình sẽ thay đổi trong khi tệp cũ vẫn còn trên đĩa.

Một tệp snapshot có thể bắt đầu bằng:

```json
{
  "formatVersion": 3,
  "createdAt": "2026-12-09T03:00:00Z",
  "sequence": 781,
  "records": []
}
```

`formatVersion` cho biết parser cần dùng quy tắc nào. `sequence` cho biết trạng thái snapshot đã bao gồm các thay đổi đến đâu. Khi đọc, ứng dụng nên từ chối phiên bản không hỗ trợ với thông báo rõ ràng thay vì đoán cấu trúc gần giống.

### Thay đổi tương thích

Các thay đổi thường gặp:

- **Thêm trường tùy chọn:** reader cũ có thể bỏ qua nếu định dạng cho phép; reader mới cần giá trị mặc định khi đọc tệp cũ.
- **Thêm trường bắt buộc:** cần migration hoặc quy tắc mặc định để dữ liệu cũ vẫn đọc được.
- **Đổi tên trường:** thường là thay đổi không tương thích nếu không hỗ trợ tên cũ trong giai đoạn chuyển đổi.
- **Đổi kiểu hoặc đơn vị:** có thể làm thay đổi ý nghĩa dữ liệu dù tên trường giữ nguyên; cần version mới và migration.
- **Xóa trường:** chỉ an toàn khi không còn reader cần trường đó hoặc đã có quy trình nâng cấp dữ liệu.
- **Thay đổi byte order hoặc framing:** thường là thay đổi định dạng lớn; cần version hóa rõ ràng.

Một chiến lược migration an toàn là đọc định dạng cũ, chuyển sang mô hình hiện tại trong bộ nhớ, kiểm tra bất biến, ghi ra tệp mới theo định dạng mới, xác minh tệp mới rồi mới công bố. Giữ bản cũ hoặc backup cho đến khi quy trình hoàn tất theo chính sách.

### Tương thích khi đọc và ghi

Hãy xác định reader mới có thể đọc writer cũ hay không (*backward compatibility*), và reader cũ có thể đọc dữ liệu do writer mới tạo hay không (*forward compatibility*). Với nhiều phiên bản chương trình cùng chạy hoặc backup lâu năm, cả hai hướng có thể quan trọng.

Định dạng có schema như Protocol Buffers hoặc Avro cung cấp quy tắc cụ thể cho việc thêm/bỏ trường và đánh số field. Dù dùng thư viện chuẩn, không được tái sử dụng field number đã bị loại bỏ theo cách làm dữ liệu cũ bị diễn giải sai. Cần tuân theo hướng dẫn tương thích của đúng định dạng và phiên bản thư viện.

## 12. Java native serialization không phải lựa chọn mặc định

Java Object Serialization cho phép ghi object graph qua `ObjectOutputStream` và đọc lại bằng `ObjectInputStream`. Cách này có vẻ thuận tiện nhưng tạo phụ thuộc vào class, `serialVersionUID`, cấu trúc object và cách triển khai Java. Nó không phải định dạng trao đổi đa ngôn ngữ và có thể gây khó khăn khi thay đổi model.

Đặc biệt, không nên deserialize dữ liệu không tin cậy bằng `ObjectInputStream` mà không có biện pháp giới hạn. Quá trình deserialization có thể khởi tạo object và kích hoạt hành vi trong class; dữ liệu được chế tạo có thể dẫn đến rủi ro bảo mật. Nếu phải dùng, cần allowlist/filter lớp bằng `ObjectInputFilter`, giới hạn độ sâu, số tham chiếu, kích thước mảng và chỉ đọc dữ liệu từ nguồn được kiểm soát.

Với lưu trữ bền vững lâu dài, định dạng tường minh như JSON có schema hoặc nhị phân có version thường dễ quản lý và kiểm tra hơn việc serialize trực tiếp object graph của ứng dụng.

## 13. Toàn vẹn dữ liệu: checksum, hash và xác thực

Các cơ chế kiểm tra có mục tiêu khác nhau:

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| Độ dài và framing | Phát hiện bản ghi thiếu hoặc vượt phạm vi | Không phát hiện mọi thay đổi byte |
| CRC32/CRC32C | Phát hiện lỗi byte ngẫu nhiên | Không chống sửa đổi có chủ đích |
| SHA-256 | Nhận diện nội dung và kiểm tra bản sao | Không xác thực nguồn nếu hash có thể bị sửa cùng dữ liệu |
| HMAC | Kiểm tra toàn vẹn và xác thực bằng khóa bí mật | Cần quản lý, luân chuyển và bảo vệ khóa |
| Chữ ký số | Xác minh nguồn ký bằng khóa công khai | Cần quản lý chứng thư và vòng đời khóa |

Với một bản ghi nhị phân, checksum có thể tính trên header và payload theo quy tắc cụ thể. Đặc tả phải nói rõ byte nào được đưa vào phép tính, thuật toán nào được dùng và checksum nằm ở đâu. Nếu mỗi phiên bản dùng thuật toán khác nhau, cần ghi algorithm ID hoặc gắn thuật toán với `formatVersion`.

Nếu checksum được dùng để nhận diện chính xác tệp, hãy tính trên byte đã lưu hoặc quy định một dạng tuần tự hóa chuẩn hóa. Parse JSON rồi serialize lại có thể tạo byte khác vì thứ tự field, khoảng trắng hoặc cách biểu diễn số thay đổi dù dữ liệu logic giống nhau. Hai bên chỉ có thể so sánh hash sau khi thống nhất chính xác đầu vào của phép tính.

Không dùng `String.hashCode()` hoặc `Object.hashCode()` làm checksum lưu trữ. Chúng không phải thuật toán toàn vẹn mật mã và không được thiết kế để nhận diện byte của tệp ổn định qua các phiên bản.

## 14. Chọn định dạng theo khả năng phục hồi

Định dạng nên giúp ứng dụng phân biệt dữ liệu hợp lệ, bản ghi ghi dở và dữ liệu đã được xác nhận.

### Snapshot

Một snapshot thường là một tài liệu hoàn chỉnh. Có thể dùng JSON hoặc nhị phân có header, version, sequence và checksum. Khi cập nhật, ghi snapshot mới vào tệp tạm, đồng bộ, xác minh rồi công bố bằng thao tác đổi tên nguyên tử nếu hệ thống tệp hỗ trợ. Không ghi đè trực tiếp snapshot duy nhất nếu ứng dụng cần giữ trạng thái cũ khi tiến trình dừng giữa chừng.

### Journal append-only

Journal có thể dùng JSON Lines hoặc binary framing. Mỗi bản ghi nên có sequence và thông tin để xác định ranh giới. Nếu giao dịch gồm nhiều bản ghi, cần commit marker hoặc framing cấp giao dịch để phục hồi biết giao dịch nào đã hoàn tất.

Khi khởi động, reader kiểm tra từng bản ghi. Nếu phần cuối bị cắt cụt, có thể dừng tại bản ghi hợp lệ cuối cùng theo chính sách. Nếu lỗi xảy ra giữa journal, không nên bỏ qua rồi áp dụng các bản ghi sau nếu chúng phụ thuộc vào trạng thái bị mất.

### Index

Index có thể lưu key, offset, length, revision và sequence. Index phải được gắn với phiên bản dữ liệu hoặc watermark mà nó mô tả. Nếu index bị hỏng hoặc lệch journal, cần có cách tái tạo từ nguồn chuẩn.

## 15. Ghi tệp văn bản an toàn

Ngay cả khi chọn JSON hoặc văn bản, cách ghi vẫn quyết định khả năng phục hồi. Ghi trực tiếp vào tệp đang dùng có thể làm mất nội dung cũ nếu tiến trình dừng giữa lúc ghi. Một quy trình snapshot thường dùng tệp tạm:

1. Tạo nội dung mới và kiểm tra schema trong bộ nhớ.
2. Tạo tệp tạm trong cùng thư mục với tệp đích.
3. Ghi toàn bộ byte UTF-8 hoặc byte nhị phân.
4. Gọi `FileChannel.force(true)` nếu cần yêu cầu đồng bộ nội dung và metadata tệp.
5. Đóng tệp và di chuyển tệp tạm sang tên đích bằng `ATOMIC_MOVE` nếu được hỗ trợ.
6. Chỉ xác nhận snapshot mới sau khi công bố thành công.

Đoạn mã sau minh họa việc ghi byte đã được tuần tự hóa vào tệp tạm:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceFile(Path target, byte[] encoded)
        throws IOException {
    Path absolute = target.toAbsolutePath().normalize();
    Path parent = absolute.getParent();
    if (parent == null) {
        throw new IOException("Target must have a parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, "snapshot-", ".tmp");
    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, absolute,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (IOException | RuntimeException error) {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            error.addSuppressed(cleanupError);
        }
        throw error;
    }
}
```

Hàm nhận `encoded` đã được tạo theo schema và xác minh trước đó. `ATOMIC_MOVE` chỉ được bảo đảm khi provider hỗ trợ; nếu yêu cầu nguyên tử là bắt buộc, cần xử lý `AtomicMoveNotSupportedException` như một lỗi thay vì âm thầm sao chép rồi xóa. `force(true)` đồng bộ nội dung và metadata tệp theo hợp đồng Java, nhưng việc đồng bộ mục thư mục sau đổi tên là vấn đề riêng và phụ thuộc nền tảng. Mức bảo đảm cuối cùng còn phụ thuộc hệ điều hành, hệ thống tệp và thiết bị lưu trữ.

Khi kết hợp `ATOMIC_MOVE` với `REPLACE_EXISTING`, cách xử lý nếu đích đã tồn tại có thể phụ thuộc provider; cần kiểm thử trên hệ thống tệp triển khai. Nếu thay thế nguyên tử một tệp hiện có là yêu cầu bắt buộc, hãy xác minh hành vi đó trong môi trường mục tiêu trước khi cam kết với ứng dụng.

## 16. Bảo vệ parser và giới hạn đầu vào

Tệp có thể bị hỏng do sự cố hoặc được tạo bởi nguồn không tin cậy. Parser cần giới hạn:

- Kích thước tệp tối đa được chấp nhận.
- Số lượng bản ghi, số trường và độ sâu lồng nhau.
- Độ dài chuỗi và payload.
- Giá trị số, enum và miền dữ liệu hợp lệ.
- Thời gian xử lý hoặc tài nguyên được phép tiêu thụ.
- Phiên bản định dạng và thuật toán được hỗ trợ.

Không parse một JSON rất lớn vào một object graph nếu chỉ cần đọc từng bản ghi. Có thể dùng streaming parser hoặc JSON Lines. Với định dạng nhị phân, kiểm tra độ dài trước khi cấp phát. Với XML, cấu hình parser để không tải external entity. Với CSV, giới hạn kích thước trường và số cột.

Sau khi parse, kiểm tra bất biến nghiệp vụ. Ví dụ, `balance` không được âm nếu nghiệp vụ cấm, `revision` phải dương và ID phải duy nhất. Parse thành công chỉ cho biết cú pháp hợp lệ, không chứng minh trạng thái nghiệp vụ hợp lệ.

## 17. Quy trình chọn và đặc tả định dạng

Trước khi triển khai, hãy viết một đặc tả ngắn gồm:

1. **Mục đích:** cấu hình, snapshot, journal, export, index hay trao đổi liên hệ thống.
2. **Representation:** UTF-8 hay byte nhị phân; byte order và cách mã hóa số.
3. **Schema:** trường, kiểu, bắt buộc/tùy chọn, đơn vị và bất biến.
4. **Framing:** newline, delimiter, length-prefix hay kích thước cố định.
5. **Versioning:** cách đọc phiên bản cũ, từ chối phiên bản mới và migration.
6. **Integrity:** độ dài, checksum/hash và phạm vi byte được kiểm tra.
7. **Limits:** kích thước tối đa, số bản ghi và giới hạn parser.
8. **Recovery:** cách nhận biết bản ghi dở, commit, snapshot và nguồn khôi phục.
9. **Concurrency:** số writer, khóa và quy tắc cập nhật index.
10. **Retention:** thời hạn lưu, backup và cách xử lý dữ liệu đã xóa.

Đặc tả nên có ví dụ byte hoặc ví dụ văn bản hợp lệ, ví dụ lỗi và quy tắc tương thích. Với định dạng nhị phân, một sơ đồ offset và bảng kích thước trường giúp tránh cách hiểu khác nhau giữa các phiên bản chương trình.

## 18. Kiểm thử định dạng và migration

Kiểm thử cần bao phủ dữ liệu bình thường, dữ liệu biên và dữ liệu lỗi:

| Trường hợp | Điều cần xác minh |
|---|---|
| Tệp hợp lệ của phiên bản hiện tại | Đọc đúng mọi trường và bất biến |
| Tệp của phiên bản cũ | Migration hoặc giá trị mặc định hoạt động đúng |
| Phiên bản mới hơn không hỗ trợ | Báo lỗi rõ ràng, không ghi đè tệp |
| Trường tùy chọn bị thiếu | Áp dụng mặc định đúng theo schema |
| Trường bắt buộc bị thiếu hoặc sai kiểu | Từ chối dữ liệu |
| Chuỗi Unicode và UTF-8 nhiều byte | Round-trip không mất ký tự |
| Delimiter hoặc newline nằm trong trường CSV | Parser giải mã đúng |
| Length-prefix âm/quá lớn | Từ chối trước khi cấp phát |
| Bản ghi cuối bị cắt | Dừng ở ranh giới hợp lệ theo chính sách |
| Checksum sai | Phát hiện lỗi và không áp dụng dữ liệu |
| Dừng khi đang ghi snapshot | Snapshot cũ vẫn được chọn hoặc phục hồi theo giao thức |
| Migration thất bại | Bản gốc còn nguyên để thử lại |

Nên có kiểm thử round-trip: tạo dữ liệu, mã hóa, ghi, đọc lại, giải mã rồi so sánh mô hình nghiệp vụ. Với định dạng có nhiều phiên bản, giữ fixture của các phiên bản cũ để xác nhận reader mới vẫn đọc đúng. Với dữ liệu quan trọng, thử khôi phục từ backup thực tế thay vì chỉ kiểm tra tệp backup tồn tại.

## 19. Ví dụ quyết định cho một kho dữ liệu tệp

Giả sử một ứng dụng lưu tài khoản và cần ba thao tác: tải trạng thái khi khởi động, ghi các thay đổi liên tục và tra cứu tài khoản theo ID.

Một thiết kế hợp lý có thể gồm:

- **Snapshot JSON hoặc nhị phân có schema:** chứa trạng thái đầy đủ, `formatVersion` và sequence cuối cùng đã áp dụng.
- **Journal JSON Lines hoặc binary length-prefixed:** ghi các sự kiện `PUT`/`DELETE` theo sequence, có checksum và ranh giới commit.
- **Index:** ánh xạ account ID sang segment, offset, length và revision để tra cứu ngẫu nhiên.
- **Backup:** giữ snapshot đã xác minh cùng thông tin sequence và nhật ký cần thiết để phục hồi.

Khi khởi động, ứng dụng đọc snapshot, kiểm tra phiên bản và toàn vẹn, rồi phát lại journal sau sequence của snapshot. Khi tra cứu, ứng dụng dùng index để tìm offset và đọc bản ghi. Khi backup hoặc compaction, ứng dụng quét tuần tự các bản ghi hợp lệ. Index có thể được dựng lại từ journal nếu bị hỏng.

Thiết kế này có nhiều thành phần hơn một tệp JSON duy nhất. Chỉ nên dùng khi cần ghi nối tiếp, tra cứu theo ID và phục hồi theo sequence. Nếu dữ liệu ít, cập nhật hiếm và chỉ cần tải toàn bộ cấu hình, một snapshot JSON ghi nguyên tử có thể đơn giản và đáng tin cậy hơn.

## 20. Checklist cuối cùng

Trước khi chọn văn bản, nhị phân hoặc định dạng có cấu trúc, hãy tự hỏi:

- Người vận hành có cần đọc hoặc chỉnh sửa tệp bằng tay không?
- Dữ liệu có được trao đổi giữa nhiều ngôn ngữ hoặc hệ thống không?
- Kích thước và tốc độ parse có phải nút thắt không?
- Có cần tra cứu theo ID hoặc truy cập theo offset không?
- Schema có thể thay đổi trong vòng đời lưu trữ không?
- Ranh giới bản ghi có được xác định rõ không?
- Charset, byte order, số và ngày giờ đã được quy định chưa?
- Parser có giới hạn kích thước và kiểm tra dữ liệu không?
- Có checksum hoặc cơ chế xác thực phù hợp không?
- Có thể nhận biết bản ghi ghi dở và phục hồi sau sự cố không?
- Có fixture phiên bản cũ và kiểm thử migration không?

Văn bản phù hợp khi khả năng đọc, chẩn đoán và trao đổi là ưu tiên. Nhị phân phù hợp khi cần kiểm soát byte, dung lượng hoặc truy cập theo vị trí. Định dạng có cấu trúc phù hợp khi dữ liệu có schema và cần quy tắc trường rõ ràng; nó có thể được biểu diễn bằng văn bản hoặc nhị phân. Dù chọn loại nào, hãy đặc tả representation, schema và framing cùng versioning, integrity và recovery. Khi những quy tắc này được xác định rõ, dữ liệu có thể tồn tại lâu hơn phiên bản chương trình đã tạo ra nó mà vẫn đọc, kiểm tra và phục hồi một cách có kiểm soát.
