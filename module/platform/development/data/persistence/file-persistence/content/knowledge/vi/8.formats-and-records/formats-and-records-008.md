# Giới hạn độ dài bản ghi và kiểm tra tràn khi tính kích thước

Khi lưu nhiều bản ghi trong một tệp, ứng dụng thường cần biết mỗi bản ghi chiếm bao nhiêu byte để đọc đúng ranh giới và tìm bản ghi tiếp theo. Một định dạng phổ biến là ghi độ dài ở đầu bản ghi (length prefix), sau đó ghi payload. Cách này linh hoạt, nhưng trường độ dài cũng là dữ liệu đầu vào: nó có thể bị hỏng, bị cắt cụt hoặc cố ý chứa giá trị rất lớn.

Nếu ứng dụng tin trực tiếp vào độ dài rồi cấp phát bộ nhớ hoặc tính offset, một giá trị bất thường có thể gây `OutOfMemoryError`, tràn số nguyên, đọc nhầm ranh giới, bỏ qua dữ liệu hoặc ghi ra ngoài vùng dự kiến. Vì vậy, thiết kế định dạng bản ghi cần quy định giới hạn kích thước và kiểm tra mọi phép tính trước khi cấp phát hay thực hiện I/O.

## 1. Độ dài bản ghi là một phần của hợp đồng định dạng

Một bản ghi có thể được tổ chức như sau:

```text
+----------------+----------------------+------------------+
| Length (4 byte)| Payload (N byte)     | Checksum (4 byte)|
+----------------+----------------------+------------------+
```

Trường `Length` mô tả số byte payload, không nhất thiết là số ký tự hoặc số phần tử. Định dạng cần xác định rõ:

- Độ rộng trường độ dài: 2, 4 hay 8 byte.
- Byte order: big-endian hay little-endian.
- Trường độ dài có dấu hay không dấu.
- Độ dài tính payload, header, checksum hay toàn bộ bản ghi.
- Bản ghi rỗng có hợp lệ không.
- Giá trị tối đa được phép theo phiên bản định dạng và cấu hình ứng dụng.
- Cách xử lý khi độ dài vượt giới hạn hoặc payload không đủ byte.

Không có hợp đồng rõ ràng thì hai phiên bản chương trình có thể diễn giải cùng một tệp theo cách khác nhau. Ví dụ, một bên coi `Length` là số byte payload, bên kia lại tính cả checksum; offset của mọi bản ghi tiếp theo sẽ bị lệch.

### Độ dài byte khác độ dài ký tự

Với văn bản UTF-8, số byte không bằng `String.length()`. `String.length()` đếm đơn vị mã UTF-16, còn trường length trong định dạng tệp thường phải đếm byte sau khi mã hóa.

```java
import java.nio.charset.StandardCharsets;

String value = "Tiếng Việt";
int characterUnits = value.length();
int encodedBytes = value.getBytes(StandardCharsets.UTF_8).length;
```

Khi ghi, hãy mã hóa trước rồi dùng độ dài của mảng byte làm length prefix. Khi đọc, hãy lấy đúng số byte theo trường length rồi mới giải mã bằng charset đã quy định. Không dùng số ký tự để cắt một vùng byte UTF-8.

## 2. Vì sao phép tính kích thước có thể bị tràn?

Các kiểu số nguyên Java có miền giá trị hữu hạn:

| Kiểu | Miền giá trị |
|---|---|
| `int` | -2.147.483.648 đến 2.147.483.647 |
| `long` | -9.223.372.036.854.775.808 đến 9.223.372.036.854.775.807 |

Phép cộng hoặc nhân số nguyên thông thường không tự báo lỗi khi tràn. Kết quả có thể quay vòng thành số âm hoặc một số nhỏ hơn dự kiến.

Ví dụ:

```java
int headerBytes = 16;
int payloadBytes = Integer.MAX_VALUE - 8;
int totalBytes = headerBytes + payloadBytes; // tràn int
```

Nếu `totalBytes` được dùng để cấp phát buffer hoặc tính offset, chương trình có thể nhận giá trị sai. Tương tự, phép nhân `recordCount * recordSize` có thể tràn dù từng toán hạng đều dương.

Các tình huống cần kiểm tra gồm:

- `headerLength + payloadLength + checksumLength`.
- `recordIndex * recordSize`.
- `filePosition + recordLength`.
- `elementCount * bytesPerElement` cho mảng hoặc bảng có kích thước cố định.
- Chuyển `long` sang `int` để gọi `ByteBuffer.allocate` hoặc tạo mảng.
- Cộng thêm padding, alignment hoặc metadata vào kích thước payload.

## 3. Dùng phép toán có kiểm tra tràn

Java cung cấp `Math.addExact`, `Math.subtractExact` và `Math.multiplyExact`. Các phương thức này ném `ArithmeticException` khi kết quả vượt miền của kiểu số.

```java
final class RecordLayout {
    static long checkedRecordSize(
            long headerBytes,
            long payloadBytes,
            long checksumBytes) {
        if (headerBytes < 0 || payloadBytes < 0 || checksumBytes < 0) {
            throw new IllegalArgumentException("Lengths must be non-negative");
        }

        long withPayload = Math.addExact(headerBytes, payloadBytes);
        return Math.addExact(withPayload, checksumBytes);
    }
}
```

Với số lượng bản ghi có kích thước cố định:

```java
static long checkedRegionSize(long recordCount, long recordSize) {
    if (recordCount < 0 || recordSize < 0) {
        throw new IllegalArgumentException("Values must be non-negative");
    }
    return Math.multiplyExact(recordCount, recordSize);
}
```

`Math.*Exact` giúp phát hiện overflow, nhưng không thay thế kiểm tra giới hạn nghiệp vụ. Một kết quả vẫn nằm trong miền `long` có thể quá lớn để cấp phát bộ nhớ hoặc vượt dung lượng mà ứng dụng cho phép. Vì vậy cần hai bước: kiểm tra phép tính không tràn, sau đó kiểm tra kết quả nằm trong giới hạn cấu hình.

Nếu muốn chuyển kết quả sang `int`, dùng `Math.toIntExact` thay vì ép kiểu:

```java
import java.nio.ByteBuffer;

long payloadLength = 100;
long totalBytes = RecordLayout.checkedRecordSize(8, payloadLength, 4);
int bufferSize = Math.toIntExact(totalBytes);
ByteBuffer buffer = ByteBuffer.allocate(bufferSize);
```

`Math.toIntExact` ném `ArithmeticException` nếu giá trị không biểu diễn được bằng `int`. Ép `(int) totalBytes` có thể làm mất các bit cao và tạo ra kích thước hoàn toàn khác.

## 4. Đặt giới hạn kích thước trước khi cấp phát

Không nên dùng giá trị length đọc từ tệp làm kích thước cấp phát trực tiếp. Hãy đặt giới hạn tối đa theo nhu cầu nghiệp vụ và tài nguyên của ứng dụng.

```java
import java.io.IOException;

static int validatePayloadLength(long payloadLength, int maxPayloadBytes)
        throws IOException {
    if (maxPayloadBytes < 0) {
        throw new IllegalArgumentException("maxPayloadBytes must be non-negative");
    }
    if (payloadLength < 0) {
        throw new IOException("Negative payload length");
    }
    if (payloadLength > maxPayloadBytes) {
        throw new IOException("Payload exceeds configured limit");
    }
    return Math.toIntExact(payloadLength);
}
```

Giới hạn nên đủ nhỏ để bảo vệ heap, nhưng đủ lớn cho dữ liệu hợp lệ. Không có một con số tối đa phù hợp cho mọi ứng dụng. Hãy dựa trên kích thước bản ghi thực tế, số lượng reader đồng thời, dung lượng heap và cách parser xử lý dữ liệu.

Với bản ghi lớn, tránh bắt buộc phải cấp phát một mảng bằng toàn bộ payload. Có thể đọc theo chunk, xử lý theo luồng hoặc ghi payload vào tệp tạm. Dù dùng streaming, vẫn cần giới hạn tổng số byte để tránh một bản ghi kéo dài vô hạn.

### Tổng giới hạn quan trọng hơn giới hạn từng bản ghi

Một tệp có thể chứa hàng triệu bản ghi nhỏ. Dù mỗi record nằm dưới `maxRecordBytes`, tổng số bản ghi hoặc tổng kích thước vẫn có thể vượt quá tài nguyên.

Nên có các giới hạn riêng:

- `maxRecordBytes`: tối đa byte của một bản ghi.
- `maxRecords`: tối đa số bản ghi được chấp nhận trong một lần đọc hoặc một tệp.
- `maxFileBytes`: tối đa kích thước tệp theo nghiệp vụ.
- `maxTotalPayloadBytes`: tổng payload tối đa của một batch hoặc snapshot.
- `maxNestingDepth`: độ sâu tối đa nếu payload chứa cấu trúc lồng nhau.

Các giới hạn này cần được kiểm tra tăng dần trong quá trình đọc, không chờ đến khi đã cấp phát hoặc parse toàn bộ dữ liệu.

## 5. Đọc length prefix an toàn

Giả sử định dạng dùng header 4 byte big-endian biểu diễn độ dài payload dưới dạng số nguyên có dấu. Đầu tiên phải đọc đủ header, xác thực độ dài, kiểm tra giới hạn rồi mới cấp phát payload.

```java
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;

static byte[] readRecord(DataInputStream input, int maxPayloadBytes)
        throws IOException {
    if (maxPayloadBytes < 0) {
        throw new IllegalArgumentException("maxPayloadBytes must be non-negative");
    }

    int first = input.read();
    if (first == -1) {
        return null; // EOF đúng ranh giới bản ghi
    }

    byte[] tail = new byte[3];
    input.readFully(tail); // EOF ở đây nghĩa header bị cắt cụt
    int length = (first << 24)
        | ((tail[0] & 0xff) << 16)
        | ((tail[1] & 0xff) << 8)
        | (tail[2] & 0xff);

    if (length < 0 || length > maxPayloadBytes) {
        throw new IOException("Invalid payload length: " + length);
    }

    byte[] payload = new byte[length];
    input.readFully(payload); // EOF ở đây nghĩa payload bị cắt cụt
    return payload;
}
```

Ở đây, EOF trước byte đầu tiên là hết luồng bình thường; EOF sau khi đã bắt đầu header hoặc payload là bản ghi thiếu. Ví dụ dùng `readFully` để bảo đảm không trả về payload ngắn hơn length đã khai báo.

Nếu định dạng dùng trường độ dài 4 byte **không dấu**, không thể diễn giải trực tiếp bằng `int` có dấu rồi coi số âm là độ dài âm. Dùng `Integer.toUnsignedLong` để chuyển sang `long`, sau đó kiểm tra giới hạn trước khi chuyển về `int`:

```java
static int checkedUnsignedLength(int rawLength, int maxPayloadBytes)
        throws IOException {
    if (maxPayloadBytes < 0) {
        throw new IllegalArgumentException("maxPayloadBytes must be non-negative");
    }
    long length = Integer.toUnsignedLong(rawLength);
    if (length > maxPayloadBytes) {
        throw new IOException("Unsigned payload length exceeds limit: " + length);
    }
    return Math.toIntExact(length);
}
```

Không cấp phát dựa trên giá trị unsigned trước khi kiểm tra. Một trường 32-bit không dấu có thể biểu diễn giá trị lớn hơn nhiều so với kích thước một mảng Java có thể chứa.

## 6. Kiểm tra offset và kích thước còn lại của tệp

Khi đọc bản ghi theo vị trí, ngoài việc kiểm tra độ dài, cần xác minh vùng dữ liệu nằm trong kích thước tệp.

```java
import java.io.EOFException;
import java.io.IOException;

static long checkedRecordEnd(
        long fileSize,
        long recordPosition,
        long headerBytes,
        long payloadBytes,
        long trailerBytes) throws IOException {
    if (fileSize < 0 || recordPosition < 0
            || headerBytes < 0 || payloadBytes < 0 || trailerBytes < 0) {
        throw new IOException("Negative size or position");
    }
    if (recordPosition > fileSize) {
        throw new EOFException("Record starts beyond end of file");
    }

    final long totalBytes;
    final long end;
    try {
        totalBytes = Math.addExact(
            Math.addExact(headerBytes, payloadBytes), trailerBytes);
        end = Math.addExact(recordPosition, totalBytes);
    } catch (ArithmeticException overflow) {
        throw new IOException("Record size or end offset overflow", overflow);
    }

    if (end > fileSize) {
        throw new EOFException("Record extends beyond end of file");
    }
    return end;
}
```

Một cách kiểm tra tương đương là tính `remaining = fileSize - recordPosition` sau khi đã xác nhận `recordPosition <= fileSize`, rồi so sánh tổng kích thước bản ghi với `remaining`. Không tính `recordPosition + length` bằng phép cộng thông thường vì nó có thể tràn trước khi so sánh.

Kích thước tệp có thể thay đổi nếu một tiến trình khác đang ghi. Kiểm tra `channel.size()` chỉ là ảnh chụp tại thời điểm gọi. Nếu có concurrent writer, cần khóa hoặc giao thức snapshot để bảo đảm dữ liệu không đổi giữa lúc kiểm tra và lúc đọc payload.

## 7. Tính kích thước vùng dữ liệu và offset bản ghi

Với định dạng có header tệp và bản ghi kích thước cố định:

\[
recordOffset = fileHeaderSize + recordIndex \times recordSize
\]

Hãy kiểm tra từng toán hạng và dùng phép toán exact:

```java
static long recordOffset(
        long fileHeaderSize,
        long recordIndex,
        long recordSize) {
    if (fileHeaderSize < 0 || recordIndex < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record layout");
    }

    long relative = Math.multiplyExact(recordIndex, recordSize);
    return Math.addExact(fileHeaderSize, relative);
}
```

Nếu cần tính tổng dung lượng của `count` bản ghi:

```java
static long expectedFileSize(long headerSize, long count, long recordSize) {
    if (headerSize < 0 || count < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid file layout");
    }
    return Math.addExact(headerSize, Math.multiplyExact(count, recordSize));
}
```

Sau khi tính được kích thước, so sánh với giới hạn tệp và khả năng lưu trữ. `long` có miền rất lớn nhưng không có nghĩa mọi file store hoặc API đều hỗ trợ kích thước tới giới hạn đó.

## 8. Mã hóa payload và tính độ dài chính xác

Khi payload là văn bản, phải mã hóa trước khi ghi length prefix. Ví dụ UTF-8:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

static byte[] encodeText(String value, int maxPayloadBytes) throws IOException {
    if (value == null || maxPayloadBytes < 0) {
        throw new IllegalArgumentException("Value and payload limit are required");
    }
    byte[] payload = value.getBytes(StandardCharsets.UTF_8);
    if (payload.length > maxPayloadBytes) {
        throw new IOException("Encoded text exceeds payload limit");
    }
    return payload;
}
```

`String.getBytes(Charset)` là cách đơn giản để tạo byte array, nhưng với một số charset, ký tự không ánh xạ được có thể bị thay thế. Nếu định dạng yêu cầu không mất dữ liệu, hãy dùng `CharsetEncoder` cấu hình `CodingErrorAction.REPORT`, rồi lấy số byte thực tế được mã hóa.

Ví dụ strict encoding:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static ByteBuffer encodeUtf8Strict(String value) throws CharacterCodingException {
    var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
    return encoder.encode(CharBuffer.wrap(value));
}
```

Sau khi encode, `ByteBuffer.remaining()` là số byte payload sẵn sàng ghi. Hãy kiểm tra số byte này với giới hạn trước khi tạo header. Đừng dùng `value.length()` làm length prefix.

Ví dụ ghi một payload đã mã hóa vào tệp với header 4 byte:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static void writeRecordAt(
        FileChannel channel,
        long position,
        byte[] payload,
        int maxRecordBytes) throws IOException {
    if (position < 0 || payload == null || maxRecordBytes < Integer.BYTES) {
        throw new IllegalArgumentException("Invalid position or record limit");
    }

    long totalBytes = Math.addExact((long) Integer.BYTES, payload.length);
    if (totalBytes > maxRecordBytes) {
        throw new IOException("Record exceeds configured limit");
    }
    // Kiểm tra end offset trước khi ghi để tránh tràn giữa thao tác.
    Math.addExact(position, totalBytes);

    ByteBuffer header = ByteBuffer.allocate(Integer.BYTES)
        .order(ByteOrder.BIG_ENDIAN);
    header.putInt(payload.length).flip();
    writeFullyAt(channel, header, position);

    long payloadPosition = Math.addExact(position, Integer.BYTES);
    writeFullyAt(channel, ByteBuffer.wrap(payload), payloadPosition);
}

static void writeFullyAt(FileChannel channel, ByteBuffer source, long position)
        throws IOException {
    if (position < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Positional write made no progress");
        }
        position = Math.addExact(position, count);
    }
}
```

Đoạn mã dùng length có dấu 4 byte và giới hạn tổng kích thước record, bao gồm header. Nó kiểm tra overflow trước khi ghi nhưng hai lần ghi header và payload vẫn có thể dừng giữa chừng. Nếu cần công bố record nguyên tử, hãy ghi vào vùng/tệp tạm và dùng giao thức commit phù hợp; kiểm tra kích thước không thay thế tính nguyên tử.

Lưu ý `DataOutputStream.writeUTF` sử dụng Modified UTF-8 và một trường độ dài riêng có giới hạn 65.535 byte. Nó không tương đương với một định dạng UTF-8 length-prefixed tùy ý. Nếu dùng `writeUTF`, cần tuân thủ đúng định dạng Modified UTF-8 của Java; nếu cần tương thích đa ngôn ngữ, hãy định nghĩa encoding và length prefix của riêng định dạng.

## 9. Tính kích thước cho mảng và cấu trúc lồng nhau

Tràn số không chỉ xuất hiện ở length prefix. Ví dụ một bản ghi có `itemCount` phần tử, mỗi phần tử gồm 12 byte:

```java
static long checkedItemsBytes(long itemCount, long bytesPerItem) {
    if (itemCount < 0 || bytesPerItem < 0) {
        throw new IllegalArgumentException("Negative count or element size");
    }
    return Math.multiplyExact(itemCount, bytesPerItem);
}
```

Nếu mỗi item còn chứa chuỗi hoặc mảng con, tổng kích thước phải được cộng dồn bằng `Math.addExact`. Kiểm tra số phần tử trước khi tạo collection hoặc mảng; một count quá lớn có thể gây cạn bộ nhớ ngay cả khi từng phần tử rất nhỏ.

Với cấu trúc lồng nhau, nên có giới hạn độ sâu và tổng byte tích lũy. Chỉ kiểm tra từng trường riêng lẻ là chưa đủ: một payload có hàng nghìn trường, mỗi trường dưới giới hạn, vẫn có thể có tổng kích thước quá lớn.

## 10. Xử lý lỗi độ dài và khôi phục

Khi gặp độ dài không hợp lệ, không nên cố đọc tiếp bằng cách đoán vị trí bản ghi kế tiếp. Nếu length prefix bị sai, ranh giới payload không còn đáng tin cậy. Việc bỏ qua một số byte tùy ý có thể khiến parser diễn giải dữ liệu payload như header mới.

Một chính sách xử lý phù hợp có thể gồm:

1. Từ chối bản ghi nếu length âm, vượt giới hạn hoặc phép tính offset bị tràn.
2. Giữ nguyên tệp nguồn để điều tra; không ghi đè dữ liệu gốc bằng phiên bản đã parse dở.
3. Ghi log offset, giá trị length, version định dạng và nguyên nhân từ chối; tránh log toàn bộ payload nhạy cảm.
4. Nếu định dạng có checksum hoặc magic number ở từng record, dùng chúng để xác minh ranh giới trước khi tiếp tục.
5. Nếu bản ghi thuộc snapshot quan trọng, giữ phiên bản trước hoặc phục hồi từ backup đã xác minh.
6. Chỉ tiếp tục đọc sau lỗi khi định dạng có cơ chế resynchronization được thiết kế rõ ràng và đã kiểm thử.

Một bản ghi có checksum đúng vẫn có thể chứa giá trị length không hợp lệ về mặt nghiệp vụ. Ngược lại, checksum sai không cho biết chính xác byte nào bị hỏng. Checksum, giới hạn kích thước và validation ngữ nghĩa bổ sung cho nhau; không cơ chế nào thay thế hoàn toàn các cơ chế còn lại.

## 11. Kiểm thử biên và tràn số

Hãy kiểm thử giá trị ở sát ranh giới, không chỉ các trường hợp thông thường:

| Đầu vào | Kết quả mong đợi |
|---|---|
| Length bằng 0 | Chấp nhận hoặc từ chối theo định dạng đã công bố |
| Length bằng giới hạn tối đa | Được xử lý nếu các giới hạn tổng cũng cho phép |
| Length lớn hơn giới hạn một byte | Từ chối trước khi cấp phát |
| Length âm trong định dạng signed | Từ chối |
| Trường unsigned 32-bit có bit cao được đặt | Chuyển sang `long`, so sánh giới hạn rồi mới ép kiểu |
| Header mới có một phần byte | Báo header bị cắt cụt |
| Payload ngắn hơn length khai báo | Báo bản ghi bị cắt cụt |
| `header + payload + trailer` tràn | `Math.addExact` phát hiện overflow |
| `count * recordSize` tràn | `Math.multiplyExact` phát hiện overflow |
| Offset + total length tràn | Từ chối trước khi đọc/ghi |
| Kích thước hợp lệ với `long` nhưng vượt `int` | `Math.toIntExact` từ chối trước khi cấp phát buffer |
| Tổng batch vượt giới hạn dù từng record hợp lệ | Từ chối batch hoặc dừng trước khi cạn tài nguyên |

Ví dụ kiểm thử JUnit cho phép cộng và nhân:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class RecordSizeTest {
    @Test
    void calculatesNormalRecordSize() {
        assertEquals(116, RecordLayout.checkedRecordSize(8, 100, 8));
    }

    @Test
    void rejectsAdditionOverflow() {
        assertThrows(ArithmeticException.class,
            () -> Math.addExact(Long.MAX_VALUE, 1));
    }

    @Test
    void rejectsMultiplicationOverflow() {
        assertThrows(ArithmeticException.class,
            () -> Math.multiplyExact(Long.MAX_VALUE, 2));
    }

    @Test
    void rejectsLongToIntOverflow() {
        assertThrows(ArithmeticException.class,
            () -> Math.toIntExact((long) Integer.MAX_VALUE + 1));
    }
}
```

Các kiểm thử này xác nhận hành vi của phép toán. Ngoài ra cần kiểm thử tích hợp với tệp thực: ghi record, đọc lại, cắt cụt header/payload, sửa length, sửa checksum và khởi động lại sau khi ghi dở.

## 12. Checklist thiết kế kích thước bản ghi

- Định dạng đã quy định length tính theo byte hay ký tự chưa?
- Độ rộng, signedness và byte order của trường length đã rõ chưa?
- Có giới hạn tối đa cho một bản ghi, một tệp và một batch không?
- Đã xác thực length trước khi cấp phát bộ nhớ chưa?
- Mọi phép cộng, nhân và tính offset có dùng phép toán phát hiện overflow không?
- Có kiểm tra `long` sang `int` trước khi tạo mảng hoặc `ByteBuffer` không?
- Có xác minh `recordPosition + recordSize` nằm trong file size mà không bị tràn không?
- Có phân biệt EOF tại ranh giới record với EOF giữa header hoặc payload không?
- Có kiểm tra tổng tài nguyên cho collection và cấu trúc lồng nhau không?
- Khi phát hiện length sai, ứng dụng có giữ nguyên dữ liệu nguồn và dừng resync theo quy tắc rõ ràng không?
- Có kiểm thử boundary values, overflow và crash giữa record không?

## Kết luận

Độ dài bản ghi quyết định cách parser tìm ranh giới, cấp phát bộ nhớ và tính offset. Mọi trường length phải được kiểm tra về signedness, giới hạn và tính đầy đủ trước khi dùng. Dùng `Math.addExact`, `Math.multiplyExact` và `Math.toIntExact` để phát hiện tràn, sau đó áp dụng giới hạn tài nguyên của ứng dụng. Khi đọc, xác minh vùng bản ghi nằm trong kích thước tệp và phân biệt EOF hợp lệ với dữ liệu bị cắt cụt. Những kiểm tra này giúp định dạng tệp chống được dữ liệu hỏng, đầu vào bất thường và lỗi tính toán trước khi chúng ảnh hưởng đến dữ liệu bền vững.
