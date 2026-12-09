# Xử lý đọc ghi một phần và vòng lặp hoàn tất thao tác

Khi dùng `FileChannel` để đọc hoặc ghi dữ liệu, không nên giả định một lần gọi `read` hay `write` sẽ xử lý hết số byte được yêu cầu. Một lần đọc có thể chỉ điền một phần `ByteBuffer`; một lần ghi có thể chỉ chuyển một phần byte từ buffer sang kênh. Nếu ứng dụng coi lần gọi đầu tiên là hoàn tất, bản ghi có thể bị thiếu dữ liệu hoặc bị cắt giữa chừng.

Vì vậy, code I/O cần kiểm tra trạng thái buffer và lặp cho tới khi hoàn tất thao tác. Vòng lặp phải phân biệt được ba trường hợp: đã có tiến triển, kết thúc luồng hợp lệ và không có tiến triển. Với dữ liệu lưu trữ bền vững, cần hiểu thêm rằng hoàn tất vòng lặp ghi chỉ có nghĩa các byte đã được chuyển cho kênh; muốn tăng bảo đảm sau sự cố còn phải thiết kế đồng bộ, định dạng bản ghi, khóa và quy trình khôi phục.

## 1. Vì sao đọc hoặc ghi có thể chỉ hoàn tất một phần?

`ByteBuffer` mô tả một vùng byte với các trạng thái vị trí. `FileChannel` đọc byte vào buffer hoặc lấy byte từ buffer để ghi. Số byte thực tế được xử lý được trả về từ mỗi lần gọi.

- `read(buffer)` trả về số byte đã đọc hoặc `-1` khi gặp EOF. Với `FileChannel` blocking và buffer còn chỗ, kết quả thường là số dương hoặc EOF; buffer không còn chỗ thì thao tác không đọc byte nào và trả về `0`.
- `write(buffer)` trả về số byte đã ghi. Kết quả có thể nhỏ hơn `buffer.remaining()`.
- Các overload có vị trí tuyệt đối như `read(buffer, position)` và `write(buffer, position)` thực hiện I/O tại offset chỉ định mà không thay đổi vị trí hiện tại của channel.
- Mỗi lần đọc/ghi làm thay đổi `position` của chính `ByteBuffer` theo số byte đã xử lý.

Ví dụ, buffer còn 1.000 byte nhưng `write` chỉ ghi 400 byte. Sau lần gọi đó, buffer còn 600 byte. Nếu code bỏ buffer và trả về thành công, 600 byte còn lại chưa được ghi.

```mermaid
flowchart TD
    A[Chuẩn bị ByteBuffer] --> B{buffer còn byte?}
    B -- Không --> F[Hoàn tất]
    B -- Có --> C[Gọi read hoặc write]
    C --> D{Kết quả}
    D -- Số byte lớn hơn 0 --> B
    D -- EOF khi đọc --> E[Kiểm tra EOF có hợp lệ không]
    D -- 0 byte --> G[Không có tiến triển]
    G --> H[Chờ readiness hoặc báo lỗi theo loại channel]
    H --> B
```

Với `FileChannel` làm việc trên tệp thông thường, channel ở chế độ blocking; khi buffer còn chỗ hoặc còn dữ liệu cần ghi, thao tác thường tạo tiến triển hoặc báo lỗi. Nếu một vòng lặp I/O tệp nhận `0` liên tục, không nên quay vô hạn và tiêu thụ CPU. Với channel không blocking như `SocketChannel`, kết quả `0` có thể là bình thường; khi đó cần chờ readiness bằng `Selector` hoặc cơ chế điều phối phù hợp.

## 2. Hiểu đúng trạng thái của `ByteBuffer`

Ba thuộc tính quan trọng của `ByteBuffer` là:

- `capacity`: tổng số byte buffer có thể chứa.
- `position`: vị trí tiếp theo sẽ đọc hoặc ghi.
- `limit`: ranh giới hiện tại; thao tác không đi qua limit.

`remaining()` bằng `limit - position`. Buffer thường có hai chu trình:

**Chuẩn bị dữ liệu để ghi:** đưa byte vào buffer, gọi `flip()` để chuyển từ chế độ ghi dữ liệu vào buffer sang chế độ đọc dữ liệu từ buffer, sau đó channel đọc byte từ buffer để ghi ra tệp.

**Đọc dữ liệu từ tệp:** channel ghi byte vào buffer, gọi `flip()` để ứng dụng đọc phần byte vừa nhận, rồi gọi `clear()` nếu bỏ phần còn lại hoặc `compact()` nếu cần giữ lại byte chưa xử lý.

| Phương thức | Tác dụng |
|---|---|
| `flip()` | Đặt limit bằng position hiện tại, rồi đưa position về 0 |
| `clear()` | Đưa position về 0 và limit về capacity; byte cũ chưa bị xóa |
| `compact()` | Dời byte còn lại từ position đến limit về đầu buffer, rồi chuẩn bị phần trống phía sau để đọc tiếp |
| `rewind()` | Đưa position về 0 nhưng giữ nguyên limit để đọc lại vùng hiện tại |

Ví dụ ghi toàn bộ nội dung của buffer:

```java
ByteBuffer buffer = ByteBuffer.allocate(16);
buffer.putInt(7);
buffer.putLong(1234L);
buffer.putInt(99);

buffer.flip();
writeFully(channel, buffer);
```

Sau `flip()`, buffer có 16 byte sẵn sàng để channel tiêu thụ. `writeFully` ở mục tiếp theo lặp qua các lần ghi cho tới khi `remaining()` bằng 0 và báo lỗi nếu một lần gọi không tạo tiến triển.

Một lỗi phổ biến là gọi `clear()` ngay sau một lần `read` trong khi buffer còn byte chưa được ứng dụng xử lý. Những byte đó sẽ bị bỏ qua về mặt logic. Với parser theo dòng hoặc theo bản ghi, `compact()` thường phù hợp hơn vì giữ phần đuôi chưa hoàn chỉnh để ghép với lần đọc tiếp theo.

## 3. Vòng lặp ghi hoàn tất với `FileChannel`

Một helper ghi buffer tuần tự nên tiếp tục cho đến khi buffer hết byte:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer source)
        throws IOException {
    while (source.hasRemaining()) {
        int written = channel.write(source);
        if (written == 0) {
            throw new IOException("FileChannel write made no progress");
        }
    }
}
```

`FileChannel.write` tiêu thụ byte từ vị trí hiện tại của buffer. Khi trả về `written`, buffer đã tự tăng position thêm đúng số byte đó. Không tự tăng position thêm lần nữa, nếu không sẽ bỏ qua dữ liệu.

Nếu đang dùng một `WritableByteChannel` không blocking, ném lỗi ngay khi nhận `0` có thể không phù hợp. Channel không blocking cần được đăng ký với `Selector` và chỉ thử ghi tiếp khi có readiness. Helper trên dành riêng cho `FileChannel` ghi tệp trong chế độ blocking.

### Ghi dữ liệu có cấu trúc

Khi ghi bản ghi nhị phân, cần quy định byte order trong định dạng. `ByteBuffer` mặc định dùng big-endian, nhưng nên đặt tường minh để code thể hiện hợp đồng:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

static ByteBuffer encodeRecord(int version, long id, int state) {
    ByteBuffer record = ByteBuffer.allocate(Integer.BYTES
            + Long.BYTES + Integer.BYTES)
        .order(ByteOrder.BIG_ENDIAN);

    record.putInt(version);
    record.putLong(id);
    record.putInt(state);
    record.flip();
    return record;
}
```

Sau khi mã hóa, gọi `writeFully` để bảo đảm vòng lặp đã chuyển hết byte của buffer cho channel. Nếu ghi tệp quan trọng, cần tiếp tục với `channel.force(true)` theo yêu cầu độ bền. `writeFully` tự nó không đồng bộ dữ liệu xuống thiết bị lưu trữ.

## 4. Vòng lặp đọc đủ số byte yêu cầu

Đọc một cấu trúc có kích thước cố định cần đủ byte trước khi giải mã. Nếu EOF xuất hiện khi buffer vẫn còn chỗ, dữ liệu bị thiếu so với cấu trúc mà caller mong đợi.

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void readFully(FileChannel channel, ByteBuffer destination)
        throws IOException {
    while (destination.hasRemaining()) {
        int read = channel.read(destination);
        if (read < 0) {
            throw new EOFException("Unexpected end of file");
        }
        if (read == 0) {
            throw new IOException("FileChannel read made no progress");
        }
    }
}
```

Khi hàm trả về bình thường, buffer đã nhận đủ byte và position nằm ở cuối vùng vừa đọc. Muốn đọc các trường trong buffer, gọi `flip()` trước:

```java
ByteBuffer header = ByteBuffer.allocate(16);
readFully(channel, header);
header.flip();

int version = header.getInt();
long recordId = header.getLong();
int flags = header.getInt();
```

Nếu `readFully` ném `EOFException`, buffer có thể đã chứa một phần dữ liệu. Caller phải coi phần đó là bản ghi không hoàn chỉnh và không parse hoặc commit nó như một bản ghi hợp lệ.

### Đọc đến EOF hợp lệ

Khi đọc một tệp có kích thước chưa biết, EOF có thể là điều kiện kết thúc bình thường. Không nên dùng `readFully` cho tới EOF nếu không biết chính xác số byte cần có. Thay vào đó, đọc theo từng chunk:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void consumeFile(FileChannel channel) throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(8192);

    while (true) {
        int count = channel.read(buffer);
        if (count < 0) {
            break; // EOF: đã đọc hết tệp
        }
        if (count == 0) {
            throw new IOException("FileChannel read made no progress");
        }

        buffer.flip();
        consumeAvailableBytes(buffer);
        buffer.compact(); // giữ byte cuối chưa tạo thành bản ghi hoàn chỉnh
    }

    buffer.flip();
    if (buffer.hasRemaining()) {
        throw new EOFException("Trailing incomplete record");
    }
}

static void consumeAvailableBytes(ByteBuffer buffer) {
    // Parser tiêu thụ các bản ghi hoàn chỉnh và để nguyên phần byte chưa đủ.
}
```

`consumeAvailableBytes` là điểm tích hợp parser của ứng dụng. Parser cần cập nhật position đúng số byte đã tiêu thụ; byte còn lại sẽ được `compact()` giữ lại. Sau EOF, phần còn lại phải được xử lý theo định dạng: có thể là bản ghi cuối không hoàn chỉnh, hoặc là dữ liệu đuôi hợp lệ nếu định dạng cho phép.

Nếu một bản ghi có kích thước tối đa lớn hơn capacity của buffer, parser cần cơ chế tăng buffer hoặc đọc payload riêng. Không thể giữ một bản ghi lớn vô hạn trong buffer cố định mà không có giới hạn kích thước.

## 5. Đọc và ghi theo vị trí tuyệt đối

`FileChannel` cung cấp overload nhận offset:

- `read(destination, position)` đọc từ byte offset `position`.
- `write(source, position)` ghi bắt đầu tại byte offset `position`.

Các thao tác này không thay đổi `channel.position()` hiện tại, nhưng vẫn thay đổi position của buffer. Khi thao tác có thể hoàn tất một phần, caller phải tăng offset theo số byte thực tế đã xử lý.

```java
static void readFullyAt(
        FileChannel channel,
        ByteBuffer destination,
        long startPosition) throws IOException {
    if (startPosition < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }

    long position = startPosition;
    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Record is truncated at offset " + position);
        }
        if (count == 0) {
            throw new IOException("Positional read made no progress");
        }
        position = Math.addExact(position, count);
    }
}

static void writeFullyAt(
        FileChannel channel,
        ByteBuffer source,
        long startPosition) throws IOException {
    if (startPosition < 0) {
        throw new IllegalArgumentException("position must be non-negative");
    }

    long position = startPosition;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Positional write made no progress");
        }
        position = Math.addExact(position, count);
    }
}
```

Điểm cần nhớ:

- Offset ban đầu là vị trí byte tuyệt đối trong tệp, không phải chỉ số phần tử hay số bản ghi.
- Sau mỗi lần gọi, `ByteBuffer.position()` tự tăng; offset cục bộ cũng phải tăng theo số byte trả về.
- Không tăng offset theo `buffer.remaining()` trước khi ghi, vì số byte thực tế có thể ít hơn.
- Kiểm tra offset âm và tính toán offset bằng phép toán có phát hiện tràn số khi offset được tạo từ ID hoặc kích thước bản ghi.
- `readFullyAt` coi EOF trước khi đủ byte là bản ghi thiếu; nếu caller đọc một vùng tùy chọn có thể ngắn, hãy dùng một API trả về số byte đã đọc thay vì biến mọi EOF thành lỗi.

### Ví dụ tính offset bản ghi cố định

Nếu mỗi bản ghi có kích thước cố định, vị trí bản ghi thứ `recordIndex` có thể tính bằng:

\[
offset = headerSize + recordIndex \times recordSize
\]

Trong Java, cần kiểm tra chỉ số và overflow:

```java
static long recordOffset(long headerSize, long recordIndex, long recordSize) {
    if (headerSize < 0 || recordIndex < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record layout");
    }
    return Math.addExact(
        headerSize,
        Math.multiplyExact(recordIndex, recordSize)
    );
}
```

Ví dụ lưu bản ghi 16 byte tại vị trí xác định:

```java
long offset = recordOffset(32, recordId, 16);
ByteBuffer record = encodeRecord(1, recordId, state);
writeFullyAt(channel, record, offset);
channel.force(true);
```

Ví dụ này giả định định dạng có header 32 byte và mỗi record 16 byte. Cần xác minh `recordId` thực sự là chỉ số bản ghi hợp lệ, không chỉ là ID nghiệp vụ tùy ý. Với file lớn, cũng cần kiểm tra giới hạn kích thước và offset mà hệ thống tệp/provider hỗ trợ.

Đọc lại record tại cùng offset:

```java
ByteBuffer stored = ByteBuffer.allocate(16).order(ByteOrder.BIG_ENDIAN);
readFullyAt(channel, stored, offset);
stored.flip();

int version = stored.getInt();
long id = stored.getLong();
int state = stored.getInt();
```

Nếu offset nằm sau EOF hoặc vùng record chưa được ghi đủ, `readFullyAt` báo `EOFException`. Khi ghi ở offset lớn hơn kích thước hiện tại, tệp có thể được mở rộng; nội dung vùng trống giữa EOF cũ và offset mới không nên được giả định là byte zero trên mọi hệ thống/provider. Hãy ghi rõ layout và khởi tạo vùng dữ liệu nếu định dạng yêu cầu giá trị xác định.

## 6. Phân biệt EOF, đọc một phần và không có tiến triển

Một vòng lặp đúng phải hiểu giá trị trả về trong ngữ cảnh của thao tác:

| Kết quả | `read` | `write` |
|---|---|---|
| Số dương | Có byte đã được đưa vào buffer | Có byte đã được lấy khỏi buffer và ghi qua channel |
| `0` | Không có byte được đọc; với buffer không rỗng trên FileChannel blocking đây là tình huống bất thường | Không có byte được ghi; với buffer không rỗng trên FileChannel blocking đây là tình huống bất thường |
| `-1` | EOF, không còn byte để đọc | Không phải giá trị kết quả thông thường của `WritableByteChannel.write` |
| Exception | Lỗi I/O, channel đóng hoặc lỗi khác | Lỗi I/O, channel đóng hoặc lỗi khác |

EOF không phải lúc nào cũng là lỗi. Khi đọc tệp đến hết, EOF là kết thúc bình thường. Khi đang đọc header hoặc payload mà định dạng yêu cầu đủ N byte, EOF trước khi đủ N byte là dữ liệu bị cắt cụt.

Giá trị `0` cũng không đồng nghĩa EOF. Với channel không blocking, `0` thường có nghĩa hiện chưa sẵn sàng. Với `FileChannel` đọc/ghi tệp trong chế độ blocking, buffer không rỗng mà vẫn nhận `0` là tình huống không có tiến triển cần xử lý rõ ràng; tránh vòng lặp vô hạn.

Không nên retry vô hạn mọi ngoại lệ. `ClosedByInterruptException`, `AsynchronousCloseException`, `AccessDeniedException` hoặc lỗi thiết bị có ý nghĩa khác nhau. Hãy truyền lỗi lên lớp quản lý giao dịch hoặc áp dụng chính sách retry có giới hạn với các lỗi được xác định là tạm thời.

## 7. Một lần ghi hoàn tất không phải là một giao dịch nguyên tử

Vòng lặp `writeFully` chỉ đảm bảo buffer đã được tiêu thụ hết qua các lần gọi `write`. Nó không đảm bảo:

- Tệp không thể bị cắt cụt nếu tiến trình dừng giữa vòng lặp.
- Người đọc không nhìn thấy một bản ghi mới chỉ có một phần byte.
- Hai writer không ghi đè hoặc xen kẽ dữ liệu trên cùng vùng offset.
- Byte đã được đẩy khỏi buffer Java đã nằm bền vững trên thiết bị.
- Metadata thư mục hoặc tên tệp đã bền vững sau mất điện.

Đối với một bản ghi quan trọng, định dạng có thể thêm version, length và checksum. Reader chỉ chấp nhận bản ghi khi đã đọc đủ độ dài, xác minh checksum và kiểm tra ngữ nghĩa. Tuy nhiên, checksum chỉ phát hiện lỗi; nó không tự phục hồi bản ghi.

Các chiến lược bảo vệ thường dùng:

1. Ghi phiên bản mới vào tệp tạm, gọi `force(true)` và thay thế tệp đích bằng `ATOMIC_MOVE` nếu provider hỗ trợ.
2. Ghi bản ghi mới vào vùng append hoặc slot mới, xác minh đầy đủ rồi ghi dấu commit theo một giao thức đã định nghĩa.
3. Dùng journal/write-ahead log để xác định giao dịch nào đã commit và phục hồi sau crash.
4. Giữ khóa hoặc cơ chế điều phối writer để tránh hai thao tác cùng cập nhật một vùng dữ liệu.
5. Giữ phiên bản cũ hoặc backup đủ lâu để phục hồi khi phát hiện bản ghi mới không hợp lệ.

`FileChannel.force(true)` yêu cầu đồng bộ nội dung và metadata của tệp qua hệ điều hành. Mức bảo đảm cuối cùng vẫn phụ thuộc hệ điều hành, hệ thống tệp, thiết bị và phần cứng. Nó không biến nhiều lần ghi thành giao dịch nguyên tử và không tự đồng bộ metadata thư mục trên mọi nền tảng.

## 8. Đồng thời khi dùng positional I/O

Positional I/O hữu ích khi đọc hoặc ghi các vùng độc lập mà không phải thay đổi vị trí chung của channel. Nhiều thread có thể dùng offset khác nhau, nhưng điều đó không tự làm thao tác cập nhật một record trở thành nguyên tử.

Ví dụ, hai thread cùng ghi record tại offset 128. Cả hai có thể ghi một phần, rồi tiếp tục ghi phần còn lại. Kết quả cuối có thể là byte trộn từ hai phiên bản. Nếu hai thread cập nhật các vùng khác nhau nhưng vùng dữ liệu có chung index hoặc checksum, chúng vẫn có thể làm hỏng bất biến ở cấp ứng dụng.

Các lựa chọn phối hợp:

- Dùng `synchronized` hoặc `Lock` trong JVM nếu chỉ có một tiến trình và các writer cùng tuân thủ một đối tượng khóa.
- Dùng `FileLock` khi cần phối hợp giữa các tiến trình, đồng thời kiểm thử trên file store triển khai. Khóa có ngữ nghĩa phụ thuộc nền tảng và có thể mang tính advisory.
- Chia vùng offset để mỗi writer sở hữu vùng riêng, sau đó có một bước commit/index cập nhật được bảo vệ.
- Dùng immutable generation hoặc journal nếu reader cần thấy một snapshot nhất quán.

`FileChannel` cho phép positional read/write không làm thay đổi vị trí channel hiện tại, nhưng buffer vẫn là mutable object. Không chia sẻ cùng một `ByteBuffer` cho nhiều thread nếu không có đồng bộ phù hợp.

## 9. Kiểm thử vòng lặp hoàn tất thao tác

Kiểm thử nên bao phủ cả đường đi thành công và các trường hợp dừng giữa chừng:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Ghi buffer nhỏ hơn một lần ghi | Buffer hết byte, dữ liệu trên tệp đúng |
| Ghi qua nhiều lần gọi | Offset và byte sequence không bị bỏ hoặc lặp |
| Đọc đủ record | Buffer có đủ byte và parser đọc đúng trường |
| EOF trước khi đủ record | Báo record truncated; không trả record một phần như hợp lệ |
| EOF tại ranh giới record | Xử lý theo quy tắc kết thúc tệp |
| Buffer có phần đuôi chưa hoàn chỉnh | `compact()` giữ byte đuôi để ghép với lần đọc sau |
| Offset âm hoặc phép tính tràn | Từ chối trước khi I/O |
| Writer bị ngắt giữa record | Recovery không công bố record thiếu |
| Hai writer cùng vùng offset | Khóa hoặc quy tắc xung đột ngăn dữ liệu trộn |
| Channel đóng hoặc thread bị interrupt | Lỗi được truyền đúng, không retry vô hạn |

Để kiểm tra partial I/O có chủ đích, có thể bọc một channel giả lập chỉ nhận tối đa một số byte nhỏ trong mỗi lần gọi. Nhờ vậy, bài test không phụ thuộc vào việc hệ điều hành có tình cờ trả về kết quả partial trên một tệp nhỏ hay không. Với `FileChannel` thật, cần thêm kiểm thử tích hợp cho offset, EOF, force và hành vi của file store.

## 10. Checklist khi viết vòng lặp đọc/ghi

- Buffer đã ở đúng trạng thái `flip`, `clear` hoặc `compact` chưa?
- Điều kiện dừng có dựa trên `hasRemaining()` hoặc EOF đúng ngữ cảnh không?
- Code có xử lý kết quả partial bằng cách lặp lại không?
- Có phát hiện trường hợp `0` byte để tránh busy loop không?
- Khi đọc record cố định, EOF trước khi đủ byte có bị coi là dữ liệu thiếu không?
- Khi positional I/O, offset có tăng đúng số byte thực tế đã đọc/ghi không?
- Có kiểm tra offset âm, độ dài và overflow trước khi truy cập không?
- Có quy định byte order, version và framing của định dạng không?
- Có khóa khi nhiều writer có thể cập nhật cùng vùng dữ liệu không?
- Có phân biệt hoàn tất vòng lặp ghi với đồng bộ bền vững và commit giao dịch không?
- Có kiểm thử partial I/O, EOF, crash và retry trên nền tảng triển khai không?

## Kết luận

`FileChannel.read` và `write` có thể xử lý ít byte hơn số byte buffer còn lại. Cách triển khai đúng là theo dõi `ByteBuffer.hasRemaining()`, lặp cho đến khi đủ dữ liệu, phân biệt EOF với dữ liệu thiếu và tránh vòng lặp không có tiến triển. Với positional I/O, caller phải tự tăng offset theo số byte thực tế; vị trí channel hiện tại không bị thay đổi nhưng buffer vẫn tiến lên. Sau cùng, vòng lặp hoàn tất chỉ giải quyết việc chuyển đủ byte qua API. Tính nguyên tử, đồng thời, độ bền và phục hồi vẫn cần giao thức lưu trữ riêng.
