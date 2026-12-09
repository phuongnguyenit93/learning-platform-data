# Phân tách bản ghi bằng dấu kết thúc, độ dài hoặc kích thước cố định

Một tệp có thể chứa một đối tượng duy nhất hoặc nhiều bản ghi được nối liên tiếp. Khi đọc tệp có nhiều bản ghi, chương trình cần biết chính xác byte nào thuộc bản ghi hiện tại và vị trí bắt đầu của bản ghi tiếp theo. Quy tắc xác định ranh giới này được gọi là **cách đóng khung bản ghi** (record framing).

Ba cách phổ biến là dùng dấu kết thúc (delimiter hoặc terminator), ghi độ dài trước nội dung (length-prefixed) hoặc quy định mọi bản ghi có cùng kích thước (fixed-size). Mỗi cách có ưu điểm và giới hạn riêng. Chọn sai cách có thể khiến dữ liệu bị ghép nhầm, khó khôi phục khi tệp bị cắt cụt, hoặc không thể truy cập nhanh một bản ghi theo offset.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, bản ghi được lưu qua `Path`, `Files`, stream hoặc `FileChannel`. Cách đóng khung phải phù hợp với định dạng dữ liệu, nhu cầu append, truy cập tuần tự hay truy cập theo vị trí, đồng thời hỗ trợ phát hiện bản ghi chưa ghi xong khi ứng dụng gặp sự cố.

## 1. Vì sao cần quy tắc phân tách bản ghi?

Giả sử tệp chứa ba bản ghi văn bản:

```text
customer-01
customer-02
customer-03
```

Người đọc có thể hiểu mỗi dòng là một bản ghi vì ký tự xuống dòng phân tách chúng. Nhưng nếu tệp chứa byte nhị phân hoặc các trường có thể chứa ký tự xuống dòng, ranh giới không còn hiển nhiên.

Ví dụ, nếu nối trực tiếp hai payload:

```text
payload A = 01 02 03
payload B = 04 05
file      = 01 02 03 04 05
```

Khi đọc lại, chương trình không thể biết ba byte đầu là một bản ghi và hai byte sau là bản ghi tiếp theo nếu không có quy tắc bổ sung. Kích thước tệp cũng không cho biết số bản ghi hoặc vị trí từng bản ghi.

Một định dạng bản ghi cần trả lời ít nhất ba câu hỏi:

1. **Bản ghi bắt đầu ở đâu?** Có thể là ngay sau dấu kết thúc trước đó, sau trường độ dài, hoặc tại bội số của kích thước cố định.
2. **Bản ghi kết thúc ở đâu?** Dựa vào delimiter, số byte đã khai báo hoặc kích thước cố định.
3. **Làm sao phát hiện bản ghi chưa hoàn chỉnh?** Cần quy tắc xử lý EOF, độ dài không hợp lệ, checksum sai hoặc phần dữ liệu còn thiếu.

## 2. Phương pháp 1: phân tách bằng dấu kết thúc

Với cách này, mỗi bản ghi kết thúc bằng một ký hiệu được quy định trước. Ký hiệu có thể là newline trong tệp văn bản, byte `0x00` trong một định dạng nhị phân, hoặc một chuỗi đặc biệt như `END`.

Ví dụ tệp văn bản dùng LF:

```text
record-001\n
record-002\n
record-003\n
```

Ưu điểm:

- Dễ đọc và kiểm tra bằng công cụ văn bản khi payload là văn bản.
- Không cần tính trước kích thước bản ghi.
- Có thể append bản ghi mới bằng cách ghi nội dung rồi thêm delimiter.
- Reader có thể xử lý tuần tự mà không cần nạp toàn bộ tệp vào bộ nhớ.

Hạn chế:

- Delimiter không được xuất hiện tự do trong payload, trừ khi có quy tắc escape hoặc quoting.
- Reader phải xác định cách xử lý bản ghi cuối nếu tệp không kết thúc bằng delimiter.
- Nếu dữ liệu có kích thước lớn, parser vẫn cần giới hạn kích thước bản ghi để tránh một delimiter bị thiếu làm bộ nhớ tăng không giới hạn.
- Không hỗ trợ truy cập trực tiếp bản ghi thứ N nếu không có chỉ mục hoặc phải quét từ đầu.

### Delimiter phải được bảo vệ khỏi nội dung

Nếu dùng newline làm dấu kết thúc nhưng trường dữ liệu cũng có thể chứa newline, việc tách bằng `readLine()` sẽ làm vỡ một bản ghi thành nhiều phần. Có thể giải quyết bằng một trong các cách:

- Escape delimiter trong nội dung, đồng thời định nghĩa cách escape chính ký tự escape.
- Dùng quy tắc quoting như CSV, trong đó newline bên trong trường được đặt trong dấu nháy và parser phải hiểu đầy đủ quy tắc quote.
- Mã hóa payload thành dạng không chứa delimiter, ví dụ Base64 URL-safe, trước khi ghép thành dòng.
- Chọn framing theo độ dài nếu payload có thể chứa mọi byte và không muốn escape.

Không nên dùng `String.split(",")` để phân tích CSV tổng quát vì dấu phẩy có thể xuất hiện bên trong trường được quote, và quote có thể được escape theo quy tắc của định dạng.

### Ví dụ: một bản ghi trên một dòng với payload Base64

Ví dụ dưới đây dùng tab để ngăn cách ID với payload, LF để kết thúc bản ghi và Base64 URL-safe để payload không chứa tab hoặc newline. ID được giới hạn thành các ký tự ASCII an toàn.

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Base64;

static void appendRecord(Path file, String id, byte[] payload) throws IOException {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("ID không hợp lệ");
    }

    String encoded = Base64.getUrlEncoder().withoutPadding().encodeToString(payload);
    String line = id + "\t" + encoded + "\n";
    Files.writeString(
            file,
            line,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND);
}

static void readRecords(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            String[] fields = line.split("\\t", 2);
            if (fields.length != 2 || !fields[0].matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IOException("Bản ghi sai định dạng");
            }
            byte[] payload;
            try {
                payload = Base64.getUrlDecoder().decode(fields[1]);
            } catch (IllegalArgumentException exception) {
                throw new IOException("Payload Base64 không hợp lệ", exception);
            }
            // Xử lý fields[0] và payload tại đây.
        }
    }
}
```

Ví dụ này minh họa framing và append đơn giản. Nó giả định mọi dòng là một bản ghi hoàn chỉnh. Nếu định dạng yêu cầu mỗi bản ghi phải có LF cuối, reader cần kiểm tra byte cuối tệp thay vì chỉ dùng `readLine()`, vì `readLine()` không cho biết dòng cuối có terminator hay không. Trong ứng dụng thực tế, cần giới hạn độ dài dòng, xử lý ID trùng lặp, khóa khi có nhiều writer và áp dụng quy trình ghi bền vững phù hợp.

### Bản ghi cuối không có delimiter

Giả sử ứng dụng dừng khi đang append:

```text
record-001\n
record-002-partial
```

Nếu delimiter cuối là bắt buộc, `record-002-partial` phải được xem là bản ghi chưa hoàn chỉnh. Reader có thể từ chối toàn bộ tệp, bỏ qua phần cuối hoặc khôi phục bằng cách cắt bỏ phần chưa hoàn chỉnh, tùy định dạng và chính sách lưu trữ. Không nên tự coi mọi dòng cuối là hợp lệ nếu delimiter là dấu xác nhận hoàn tất.

Nếu định dạng cho phép bản ghi cuối không có delimiter, reader có thể chấp nhận EOF như dấu kết thúc. Khi đó, không thể chỉ dựa vào việc thiếu delimiter để kết luận bản ghi bị cắt cụt; cần checksum, độ dài trường, cấu trúc payload hoặc một cơ chế xác minh khác.

## 3. Phương pháp 2: phân tách bằng trường độ dài

Với cách length-prefixed, mỗi bản ghi bắt đầu bằng một trường chứa số byte của payload theo sau. Reader đọc trường độ dài trước, sau đó lấy đúng số byte đã khai báo.

Ví dụ định dạng dùng số nguyên 32-bit big-endian:

```text
+----------------------+---------------------------+
| length: 4 bytes      | payload: length bytes     |
+----------------------+---------------------------+
```

Nếu payload có 5 byte, bản ghi sẽ có 4 + 5 = 9 byte. Bản ghi kế tiếp bắt đầu ngay sau byte thứ 9.

Ưu điểm:

- Payload có thể chứa bất kỳ byte nào, kể cả `0x00`, CR hoặc LF.
- Reader biết cần đọc chính xác bao nhiêu byte cho một bản ghi.
- Có thể bỏ qua một bản ghi bằng cách di chuyển đến offset tiếp theo nếu độ dài đã được xác minh.
- Phù hợp với payload nhị phân hoặc dữ liệu văn bản có thể chứa delimiter.

Hạn chế:

- Header độ dài có thể bị hỏng; một con số sai có thể khiến reader cấp phát quá lớn hoặc lệch toàn bộ phần còn lại.
- Bản ghi cuối bị cắt cụt cần được phát hiện bằng cách so sánh số byte thực đọc với độ dài khai báo.
- Reader phải đặt giới hạn kích thước trước khi cấp phát bộ nhớ.
- Truy cập bản ghi thứ N vẫn cần quét các độ dài trước đó hoặc có index lưu offset.

### Độ dài phải tính theo byte

Với dữ liệu văn bản UTF-8, `String.length()` trả số đơn vị UTF-16 code unit, không phải số byte UTF-8. Vì vậy, không được ghi `text.length()` làm length prefix cho nội dung đã mã hóa UTF-8.

```java
byte[] payload = text.getBytes(StandardCharsets.UTF_8);
int lengthInBytes = payload.length;
```

Length prefix luôn phải định nghĩa rõ đơn vị: byte, ký tự, phần tử hay một đơn vị khác. Với file byte-oriented và `ByteBuffer`, lựa chọn thông dụng là số byte.

### Ví dụ: ghi và đọc bản ghi có length prefix

Ví dụ dùng `DataOutputStream.writeInt(...)` để ghi độ dài 4 byte big-endian, tiếp theo là payload. Reader dùng `readNBytes(...)` để phân biệt EOF sạch ở đầu bản ghi với header hoặc payload bị cắt cụt.

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static final int MAX_RECORD_BYTES = 16 * 1024 * 1024;

static void appendLengthPrefixed(Path file, byte[] payload) throws IOException {
    if (payload.length > MAX_RECORD_BYTES) {
        throw new IOException("Bản ghi vượt giới hạn cho phép");
    }

    try (DataOutputStream out = new DataOutputStream(Files.newOutputStream(
            file,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND))) {
        out.writeInt(payload.length); // 4 byte, big-endian
        out.write(payload);
    }
}

static byte[] readNextRecord(DataInputStream in) throws IOException {
    byte[] header = in.readNBytes(Integer.BYTES);
    if (header.length == 0) {
        return null; // EOF đúng tại ranh giới bản ghi
    }
    if (header.length != Integer.BYTES) {
        throw new EOFException("Header độ dài bị cắt cụt");
    }

    int length = ByteBuffer.wrap(header)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();
    if (length < 0 || length > MAX_RECORD_BYTES) {
        throw new IOException("Độ dài bản ghi không hợp lệ: " + length);
    }

    byte[] payload = in.readNBytes(length);
    if (payload.length != length) {
        throw new EOFException("Payload bị cắt cụt: cần " + length
                + " byte, chỉ đọc được " + payload.length);
    }
    return payload;
}
```

`readNBytes(int)` có từ Java 9. Khi gọi `readNextRecord` lặp đến khi trả về `null`, reader chỉ chấp nhận EOF sạch khi không còn byte nào của header mới. Header ngắn hơn 4 byte hoặc payload ngắn hơn độ dài khai báo đều là dữ liệu không hoàn chỉnh.

Ví dụ dùng `MAX_RECORD_BYTES` để ngăn độ dài không tin cậy gây cấp phát lớn. Giới hạn phải phù hợp với định dạng và tài nguyên của ứng dụng. Với payload rất lớn, nên đọc theo từng buffer và ghi vào đích tạm thay vì cấp phát một mảng có kích thước toàn bản ghi.

### Thêm checksum vào bản ghi length-prefixed

Độ dài chỉ cho biết cần đọc bao nhiêu byte; nó không chứng minh payload đúng. Có thể thêm checksum sau payload:

```text
+----------------+----------------------+------------------+
| length: 4 bytes| payload: length bytes| CRC32C: 4 bytes  |
+----------------+----------------------+------------------+
```

Reader kiểm tra độ dài, đọc đủ payload, đọc checksum và tính lại CRC32C. Nếu không khớp, bản ghi bị lỗi toàn vẹn. CRC phát hiện tốt lỗi ngẫu nhiên, nhưng không phải cơ chế chống sửa đổi có chủ ý; nếu cần xác thực, dùng MAC hoặc chữ ký số với quản lý khóa phù hợp.

## 4. Phương pháp 3: bản ghi có kích thước cố định

Với fixed-size framing, mọi bản ghi có cùng số byte. Nếu kích thước bản ghi là `R`, bản ghi có chỉ số `i` bắt đầu tại offset:

\[
offset(i) = baseOffset + i \times R
\]

Ví dụ mỗi bản ghi có 32 byte, bản ghi thứ 0 bắt đầu ở offset 0, bản ghi thứ 1 ở offset 32, bản ghi thứ 2 ở offset 64. Reader có thể tính offset trực tiếp mà không cần quét bản ghi trước đó.

Ưu điểm:

- Truy cập ngẫu nhiên bản ghi thứ N đơn giản và nhanh.
- Không cần delimiter hoặc trường length ở mỗi bản ghi.
- Dễ tính kích thước tối thiểu của tệp theo số bản ghi.
- Phù hợp với bảng dữ liệu có schema cố định, slot lưu trữ hoặc index có kích thước xác định.

Hạn chế:

- Nội dung có độ dài thay đổi cần padding, giới hạn trường hoặc tham chiếu đến vùng dữ liệu ngoài.
- Thay đổi schema có thể làm thay đổi kích thước bản ghi và ảnh hưởng tương thích.
- Dữ liệu bị cắt cụt thường để lại phần cuối có kích thước không chia hết cho record size.
- Dung lượng có thể bị lãng phí nếu nhiều trường thường ngắn hơn giới hạn cố định.

### Ví dụ cấu trúc bản ghi 28 byte

Giả sử mỗi bản ghi gồm:

| Trường | Kích thước | Quy tắc |
|---|---:|---|
| `id` | 16 byte | ASCII, phần còn lại đệm bằng `0x00` |
| `createdAt` | 8 byte | Số nguyên 64-bit big-endian |
| `status` | 4 byte | Số nguyên 32-bit big-endian |
| **Tổng** | **28 byte** | Cố định |

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

static final int ID_BYTES = 16;
static final int RECORD_SIZE = 28;

static ByteBuffer encodeFixedRecord(String id, long createdAt, int status) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,16}")) {
        throw new IllegalArgumentException("ID phải có 1-16 ký tự ASCII an toàn");
    }

    byte[] idBytes = id.getBytes(StandardCharsets.US_ASCII);
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE).order(ByteOrder.BIG_ENDIAN);
    buffer.put(idBytes);
    while (buffer.position() < ID_BYTES) {
        buffer.put((byte) 0);
    }
    buffer.putLong(createdAt);
    buffer.putInt(status);
    buffer.flip();
    return buffer;
}

record FixedRecord(String id, long createdAt, int status) {}

static FixedRecord decodeFixedRecord(ByteBuffer buffer) {
    if (buffer.remaining() != RECORD_SIZE) {
        throw new IllegalArgumentException("Buffer không chứa đúng một bản ghi");
    }

    buffer.order(ByteOrder.BIG_ENDIAN);
    byte[] idField = new byte[ID_BYTES];
    buffer.get(idField);

    int idLength = 0;
    while (idLength < idField.length && idField[idLength] != 0) {
        idLength++;
    }
    String id = new String(idField, 0, idLength, StandardCharsets.US_ASCII);
    long createdAt = buffer.getLong();
    int status = buffer.getInt();
    return new FixedRecord(id, createdAt, status);
}
```

Ví dụ yêu cầu Java 16 trở lên vì dùng `record`. Padding bằng `0x00` chỉ phù hợp vì ID bị giới hạn không chứa ký tự NUL. Nếu trường văn bản dùng UTF-8, phải giới hạn theo số byte sau mã hóa, không theo `String.length()`, và cần một quy tắc phân biệt phần nội dung với padding.

### Đọc bản ghi cố định theo offset

`FileChannel` cho phép đọc tại một vị trí cụ thể. Ví dụ dưới đây đọc đúng một bản ghi 28 byte:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static ByteBuffer readFixedRecord(FileChannel channel, long index)
        throws IOException {
    if (index < 0) {
        throw new IllegalArgumentException("index phải không âm");
    }

    long offset = Math.multiplyExact(index, (long) RECORD_SIZE);
    ByteBuffer buffer = ByteBuffer.allocate(RECORD_SIZE);
    int totalRead = 0;

    while (buffer.hasRemaining()) {
        long position = Math.addExact(offset, totalRead);
        int count = channel.read(buffer, position);
        if (count < 0) {
            break;
        }
        if (count == 0) {
            throw new IOException("Đọc không tiến triển tại offset " + position);
        }
        totalRead += count;
    }

    if (totalRead == 0) {
        return null; // Không còn bản ghi tại index này
    }
    if (totalRead != RECORD_SIZE) {
        throw new EOFException("Bản ghi cố định cuối tệp bị cắt cụt");
    }

    buffer.flip();
    return buffer;
}
```

`Math.multiplyExact` và `Math.addExact` giúp phát hiện tràn số khi tính offset. Nếu `totalRead` bằng 0, offset nằm tại hoặc sau EOF. Nếu đọc được một phần nhưng chưa đủ 28 byte, tệp có phần cuối không hoàn chỉnh và không nên giải mã như một bản ghi hợp lệ.

## 5. So sánh ba phương pháp

| Tiêu chí | Dấu kết thúc | Trường độ dài | Kích thước cố định |
|---|---|---|---|
| Xác định ranh giới | Tìm delimiter | Đọc length prefix | Tính từ index và record size |
| Payload chứa byte bất kỳ | Cần escape hoặc mã hóa | Có | Có, trong giới hạn schema |
| Kích thước bản ghi | Thay đổi | Thay đổi | Không đổi |
| Đọc tuần tự | Tự nhiên | Tự nhiên | Tự nhiên |
| Truy cập bản ghi thứ N | Cần quét hoặc index | Cần quét hoặc index | Tính offset trực tiếp |
| Chi phí framing | Delimiter/escape | Header độ dài | Không cần header riêng |
| Phát hiện bản ghi cuối bị cắt cụt | Dựa vào delimiter bắt buộc hoặc checksum | So sánh byte thực với length | Kiểm tra phần dư theo record size |
| Trường hợp phù hợp | Log văn bản, dòng dữ liệu | Payload biến độ dài, dữ liệu nhị phân | Bảng bản ghi cố định, slot, index |

Không có phương pháp tốt nhất cho mọi kho. Hãy chọn theo đặc điểm payload và cách ứng dụng cần truy cập dữ liệu.

## 6. Chọn phương pháp theo nhu cầu

### Chọn dấu kết thúc khi

- Dữ liệu là văn bản hoặc có thể mã hóa thành nội dung không chứa delimiter.
- Người vận hành cần đọc tệp bằng công cụ văn bản.
- Ứng dụng chủ yếu quét tuần tự và append.
- Có quy tắc rõ ràng cho escape, delimiter cuối và bản ghi cuối không hoàn chỉnh.

Ví dụ: nhật ký sự kiện dạng một JSON object trên mỗi dòng, nếu payload không chứa newline thô và định dạng quy định newline làm ranh giới bản ghi.

### Chọn length prefix khi

- Payload có độ dài thay đổi và có thể chứa mọi byte.
- Tệp chứa nội dung nhị phân hoặc chuỗi đã mã hóa.
- Reader cần biết kích thước bản ghi trước khi cấp phát hoặc đọc payload.
- Có thể đặt giới hạn kích thước và xác minh header trước khi xử lý.

Ví dụ: kho đối tượng nhỏ, mỗi object được ghi bằng length prefix rồi đến payload, có thể thêm checksum phía sau.

### Chọn fixed-size khi

- Các trường có kích thước cố định hoặc có thể giới hạn/padding hợp lý.
- Ứng dụng cần truy cập ngẫu nhiên theo chỉ số.
- Schema ít thay đổi hoặc có cơ chế versioning rõ ràng.
- Chấp nhận dung lượng padding để đổi lấy việc tính offset đơn giản.

Ví dụ: tệp chứa các slot trạng thái thiết bị, mỗi slot có ID, timestamp và cờ trạng thái với kích thước cố định.

## 7. Kết hợp framing với phiên bản và kiểm tra toàn vẹn

Ranh giới bản ghi cho biết nơi payload bắt đầu và kết thúc, nhưng chưa cho biết payload thuộc schema nào hoặc có bị thay đổi hay không. Một định dạng bền vững thường bổ sung một số trường:

- **Magic number:** nhận diện loại tệp hoặc định dạng.
- **Format version:** xác định schema và cách giải mã.
- **Record type:** phân biệt các loại bản ghi trong cùng một tệp.
- **Length:** giới hạn payload hoặc vùng dữ liệu mở rộng.
- **Checksum:** phát hiện dữ liệu bị hỏng.
- **Sequence/generation:** phát hiện thiếu, lặp hoặc ghi sai thứ tự bản ghi.

Ví dụ một frame nhị phân:

```text
+----------+---------+----------+----------------+----------+
| magic    | version | type     | length         | payload  |
| 4 bytes  | 2 bytes | 2 bytes  | 4 bytes        | N bytes  |
+----------+---------+----------+----------------+----------+
```

Mọi trường nhiều byte cần quy định byte order. Reader phải xác minh magic, version, type và length trước khi cấp phát payload. Nếu có checksum, phải quy định checksum bao phủ những byte nào: header, payload hay cả hai.

## 8. Khôi phục khi bản ghi bị ghi dở

Khi tiến trình dừng đột ngột, bản ghi cuối có thể chỉ được ghi một phần. Cách phát hiện phụ thuộc framing:

| Framing | Dấu hiệu có thể phát hiện | Hành động khôi phục thường gặp |
|---|---|---|
| Delimiter | Bản ghi cuối thiếu delimiter bắt buộc | Bỏ phần cuối chưa hoàn chỉnh hoặc từ chối tệp theo chính sách |
| Length prefix | Header thiếu byte hoặc payload ngắn hơn length | Đánh dấu bản ghi cuối bị cắt cụt; không đọc vượt EOF |
| Fixed-size | Kích thước tệp sau header không chia hết cho record size | Cách ly hoặc cắt phần dư nếu định dạng append-only cho phép |

Chỉ nên tự động cắt phần cuối khi định dạng bảo đảm các bản ghi trước đó độc lập và đã được xác minh. Với tệp có cập nhật tại chỗ hoặc nhiều writer, phần dữ liệu cuối không hợp lệ chưa chắc là phần duy nhất bị ảnh hưởng.

Một quy trình phục hồi có thể:

1. Mở tệp ở chế độ chỉ đọc và xác định header/phiên bản định dạng.
2. Quét tuần tự các bản ghi, xác minh framing, length và checksum.
3. Ghi nhận offset cuối cùng của bản ghi hợp lệ.
4. Nếu chính sách cho phép, tạo bản sao trước khi sửa tệp.
5. Cắt phần đuôi không hoàn chỉnh bằng `FileChannel.truncate(validEndOffset)`.
6. Đồng bộ thay đổi theo yêu cầu durability và ghi log kết quả phục hồi.

Không nên sửa tệp gốc ngay khi chưa xác định định dạng và chưa có bản sao an toàn. Nếu có manifest hoặc chỉ mục, phải cập nhật hoặc tái tạo chúng theo cùng generation sau phục hồi.

## 9. Append và nhiều tiến trình ghi

Append một bản ghi không chỉ là ghi byte vào cuối tệp. Writer cần tuân theo framing và phối hợp với writer khác. Nếu hai tiến trình cùng tính offset cuối rồi ghi đồng thời, bản ghi có thể xen kẽ hoặc header và payload không còn liền nhau.

Các lựa chọn thiết kế:

- Dùng một tiến trình/luồng duy nhất chịu trách nhiệm ghi (single writer).
- Dùng khóa liên tiến trình qua `FileLock` và yêu cầu mọi writer tuân theo cùng giao thức.
- Ghi từng generation hoặc segment mới rồi công bố qua manifest/marker.
- Dùng một journal có sequence number và quy tắc recovery rõ ràng.

`FileLock` không tự tạo giao dịch cho một chuỗi thao tác gồm tính offset, ghi header, ghi payload và cập nhật index. Khóa phải bao trùm toàn bộ vùng thao tác cần nguyên tử ở cấp ứng dụng. Hành vi khóa còn phụ thuộc hệ điều hành và filesystem.

## 10. Khi nào cần chỉ mục?

Delimiter và length prefix thuận tiện cho quét tuần tự, nhưng muốn truy cập nhanh bản ghi theo ID hoặc chỉ số có thể cần index. Index lưu ánh xạ từ khóa hoặc số thứ tự sang offset trong tệp.

Ví dụ:

```text
records.dat:
  [length][payload][length][payload][length][payload]...

index:
  record-001 -> offset 0
  record-002 -> offset 148
  record-003 -> offset 291
```

Khi đọc theo index, ứng dụng phải xác minh offset nằm trong phạm vi tệp và trỏ đúng ranh giới bản ghi. Index có thể hỏng hoặc lỗi thời sau khi append, truncate hoặc compact; vì vậy cần generation/version để ghép index với đúng phiên bản tệp. Nếu index có thể tái tạo bằng cách quét tệp, hãy xem nó là dữ liệu dẫn xuất và quy định quy trình rebuild.

Fixed-size records có thể tính offset trực tiếp theo index mà không cần bảng offset riêng, nhưng vẫn có thể cần index theo ID nghiệp vụ.

## 11. Kiểm thử framing

Một bộ kiểm thử tốt phải xác minh cả dữ liệu hợp lệ và các trường hợp biên:

1. Tệp rỗng và tệp chỉ có header.
2. Một bản ghi và nhiều bản ghi nối tiếp.
3. Payload rỗng nếu định dạng cho phép.
4. Payload chứa delimiter, byte 0, CR/LF hoặc dữ liệu Unicode.
5. Length bằng 0, length âm, length vượt giới hạn và length gây tràn khi tính offset.
6. Header length bị cắt cụt ở từng vị trí byte.
7. Payload bị cắt cụt trước khi đủ số byte khai báo.
8. Bản ghi delimiter cuối thiếu terminator khi terminator là bắt buộc.
9. Fixed-size file có phần dư nhỏ hơn một record.
10. Byte order sai hoặc format version không được hỗ trợ.
11. Checksum không khớp và index trỏ sai offset.
12. Hai writer append đồng thời và tiến trình dừng giữa header/payload.
13. Khôi phục phần đuôi chưa hoàn chỉnh và xác minh các bản ghi hợp lệ trước đó vẫn đọc được.

Với test tệp nhỏ, có thể tạo byte mong đợi và so sánh trực tiếp. Với test sự cố, hãy tạo tệp ở từng trạng thái trung gian thay vì chỉ kiểm tra trường hợp ghi hoàn tất. Kiểm thử dừng tiến trình không thay thế thử nghiệm mất điện hoặc xác minh bảo đảm của filesystem và thiết bị.

## 12. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng delimiter có thể xuất hiện trong payload mà không escape | Một bản ghi bị tách thành nhiều bản ghi giả | Escape, quoting hoặc chuyển sang length prefix |
| Dùng `split()` cho định dạng có quote lồng | Phân tích sai trường chứa delimiter | Dùng parser đúng đặc tả |
| Dùng `String.length()` làm length prefix UTF-8 | Reader đọc thiếu hoặc thừa byte | Dùng `payload.length` sau mã hóa |
| Tin length prefix không giới hạn | Có thể cấp phát quá lớn hoặc gây lỗi tài nguyên | Kiểm tra length và giới hạn trước cấp phát |
| Coi EOF giữa payload là EOF bình thường | Âm thầm chấp nhận bản ghi hỏng | Ném lỗi truncated record |
| Ghi fixed-size theo số ký tự | Record có độ dài byte không cố định | Quy định kích thước theo byte sau encoding |
| Tính offset bằng phép nhân không kiểm tra | Tràn số và đọc/ghi sai vị trí | Dùng `Math.multiplyExact`/`addExact` |
| Không xử lý partial read/write | Bản ghi thiếu byte | Lặp đến đủ, EOF hoặc lỗi không tiến triển |
| Cập nhật index khác thời điểm với dữ liệu | Index trỏ sai generation | Dùng generation/commit protocol và rebuild |
| Cho nhiều writer append không khóa | Header/payload có thể xen kẽ | Single writer hoặc giao thức khóa |

## 13. Checklist lựa chọn framing

- [ ] Xác định dữ liệu là văn bản, nhị phân hay hỗn hợp.
- [ ] Chọn delimiter chỉ khi có thể bảo vệ delimiter khỏi payload.
- [ ] Quy định rõ final delimiter có bắt buộc không.
- [ ] Với length prefix, quy định số byte, byte order và giới hạn payload.
- [ ] Tính length theo byte sau khi mã hóa.
- [ ] Với fixed-size, quy định chính xác kích thước từng trường và padding theo byte.
- [ ] Kiểm tra overflow khi tính offset.
- [ ] Có quy tắc phát hiện header/payload/record bị cắt cụt.
- [ ] Bổ sung checksum hoặc cơ chế xác minh khi dữ liệu cần kiểm soát toàn vẹn.
- [ ] Xác định cách versioning khi schema thay đổi.
- [ ] Thiết kế khóa hoặc single-writer cho append đồng thời.
- [ ] Quy định cách rebuild index và phục hồi phần cuối chưa hoàn chỉnh.
- [ ] Kiểm thử cả byte hợp lệ lẫn trạng thái ghi dở.

## 14. Tự kiểm tra

1. Vì sao nối nhiều payload nhị phân mà không có framing khiến reader không thể tìm ranh giới bản ghi?
2. Khi nào delimiter framing cần escape hoặc quoting?
3. Vì sao length prefix phải chứa số byte thay vì `String.length()`?
4. Reader cần làm gì nếu header length chỉ đọc được 2 trong 4 byte?
5. Lợi ích chính của fixed-size record đối với truy cập ngẫu nhiên là gì?
6. Vì sao fixed-size record cần quy định kích thước theo byte và byte order?
7. Có thể tự động cắt phần cuối tệp bị hỏng trong mọi định dạng không? Vì sao?
8. Khi dùng length prefix, index giúp ích gì và cần ghép index với generation như thế nào?

Ba cách phân tách bản ghi giải quyết cùng một vấn đề bằng những hợp đồng khác nhau. Dấu kết thúc phù hợp với dữ liệu tuần tự khi delimiter được bảo vệ; length prefix phù hợp với payload biến độ dài và có thể chứa mọi byte; fixed-size phù hợp khi cần tính offset trực tiếp. Một định dạng bền vững cần quy định rõ byte order, giới hạn kích thước, cách phát hiện bản ghi bị cắt cụt và quy trình phục hồi. Khi các quy tắc này được triển khai nhất quán ở reader, writer, index và kiểm thử, ứng dụng có thể đọc lại dữ liệu chính xác ngay cả sau khi lần ghi trước bị gián đoạn.
