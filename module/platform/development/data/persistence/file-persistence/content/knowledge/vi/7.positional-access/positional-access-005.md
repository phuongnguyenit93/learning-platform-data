# Phân biệt vị trí của kênh và vị trí đọc ghi được chỉ định

Khi làm việc với `FileChannel`, Java cung cấp hai cách đọc/ghi dữ liệu: thao tác tương đối dựa trên **vị trí hiện tại của kênh** và thao tác theo vị trí tuyệt đối được truyền trực tiếp vào phương thức. Hai cách này đều dùng `ByteBuffer`, nhưng ảnh hưởng đến trạng thái của channel khác nhau.

Nếu dùng `read(buffer)` hoặc `write(buffer)`, channel đọc/ghi tại vị trí hiện tại rồi tự cập nhật vị trí đó theo số byte đã xử lý. Nếu dùng `read(buffer, offset)` hoặc `write(buffer, offset)`, thao tác bắt đầu tại offset được chỉ định và không thay đổi vị trí hiện tại của channel. Phân biệt đúng hai loại vị trí giúp tránh lỗi khi truy cập ngẫu nhiên, xử lý nhiều bản ghi hoặc cho nhiều thread dùng chung một channel.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, nơi người học thiết kế lưu trữ dữ liệu bền vững bằng `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Các ví dụ dùng Java 11 trở lên; phần API `FileChannel` và thao tác theo vị trí đã có từ các phiên bản NIO trước đó.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vị trí hiện tại (current position) thuộc về từng `FileChannel`.
- Phân biệt thao tác đọc/ghi tương đối với thao tác đọc/ghi tại vị trí tuyệt đối.
- Dự đoán cách vị trí channel thay đổi sau mỗi thao tác.
- Viết vòng lặp xử lý partial read và partial write tại một offset cụ thể.
- Dùng positional I/O để truy cập nhiều vùng dữ liệu mà không phải thay đổi con trỏ chung.
- Nhận diện rủi ro khi nhiều thread dùng chung channel, buffer hoặc ghi vào các vùng chồng lấn.

## 1. Vị trí hiện tại thuộc về channel

`FileChannel` giữ một vị trí hiện tại biểu diễn offset mà thao tác tương đối tiếp theo sẽ sử dụng. Vị trí được tính bằng byte từ đầu tệp, bắt đầu tại `0`.

Hai phương thức quản lý vị trí là:

- `position()`: đọc vị trí hiện tại của channel.
- `position(long newPosition)`: thay đổi vị trí hiện tại.

Ví dụ:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "records.bin");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    long current = channel.position();
    System.out.println("Current position: " + current);

    channel.position(128);
    System.out.println("New position: " + channel.position());
}
```

`position(128)` chỉ thay đổi trạng thái vị trí của channel. Nó không đọc byte, không ghi byte và không làm thay đổi nội dung tệp. Có thể đặt vị trí lớn hơn kích thước hiện tại của tệp; khi đó thao tác đọc tương đối tiếp theo sẽ ở cuối tệp, còn thao tác ghi tương đối có thể mở rộng tệp.

Mỗi lần mở `FileChannel` tạo một channel với trạng thái vị trí riêng. Nếu hai channel cùng mở một đường dẫn, việc thay đổi `position()` của channel thứ nhất không thay đổi vị trí của channel thứ hai.

## 2. Đọc và ghi tương đối theo vị trí hiện tại

Các overload không nhận offset dùng vị trí hiện tại của channel:

```java
int read(ByteBuffer destination)
int write(ByteBuffer source)
```

Đọc tương đối lấy byte tại vị trí hiện tại và cập nhật vị trí theo số byte thực tế đã đọc. Ghi tương đối ghi byte tại vị trí hiện tại và cập nhật vị trí theo số byte thực tế đã ghi.

Ví dụ ghi nối tiếp hai phần dữ liệu:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "message.bin");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer header = ByteBuffer.wrap(new byte[] { 1, 2, 3, 4 });
    while (header.hasRemaining()) {
        channel.write(header);
    }

    ByteBuffer payload = ByteBuffer.wrap(new byte[] { 10, 20, 30 });
    while (payload.hasRemaining()) {
        channel.write(payload);
    }

    System.out.println(channel.position()); // 7 sau khi ghi đủ byte
}
```

Sau khi ghi header bốn byte, vị trí channel ở byte `4`; phần payload tiếp tục ghi từ vị trí đó. Sau khi ghi đủ ba byte, vị trí channel ở byte `7`.

Một lần `read` hoặc `write` không nhất thiết xử lý hết buffer. `ByteBuffer` giữ trạng thái `position` và `limit` riêng; mỗi thao tác cập nhật trạng thái buffer theo số byte đã đọc/ghi. Vì vậy, phải kiểm tra `hasRemaining()` và lặp đến khi hoàn tất hoặc xử lý EOF/lỗi.

## 3. Đọc và ghi tại vị trí tuyệt đối

`FileChannel` có các overload nhận vị trí tệp trực tiếp:

```java
int read(ByteBuffer destination, long filePosition)
int write(ByteBuffer source, long filePosition)
```

Tham số `filePosition` là offset tuyệt đối tính từ đầu tệp, không phải vị trí tương đối với vị trí hiện tại của channel. Các thao tác này không thay đổi vị trí hiện tại của channel.

Ví dụ đọc header tại offset `0`, rồi đọc một bản ghi tại offset `128`:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("data", "records.bin");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer header = ByteBuffer.allocate(16);
    readFullyAt(channel, header, 0);

    ByteBuffer record = ByteBuffer.allocate(32);
    readFullyAt(channel, record, 128);

    System.out.println("Channel position remains: " + channel.position());
}

void readFullyAt(FileChannel channel, ByteBuffer destination, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("offset must be non-negative");
    }

    long position = offset;
    while (destination.hasRemaining()) {
        int count = channel.read(destination, position);
        if (count < 0) {
            throw new EOFException("Unexpected end of file at offset " + position);
        }
        if (count == 0) {
            throw new IOException("Read made no progress at offset " + position);
        }
        position += count;
    }
    destination.flip();
}
```

`readFullyAt` là helper minh họa: nó đọc đủ số byte mà buffer yêu cầu, tăng offset cục bộ sau mỗi lần đọc và gọi `flip()` để chuẩn bị buffer cho thao tác đọc dữ liệu. Nếu tệp không còn đủ byte, helper ném `EOFException`. Channel không cần di chuyển vị trí hiện tại trong suốt quá trình này.

Tương tự, có thể ghi một cấu trúc vào offset đã biết:

```java
void writeFullyAt(FileChannel channel, ByteBuffer source, long offset)
        throws IOException {
    if (offset < 0) {
        throw new IllegalArgumentException("offset must be non-negative");
    }

    long position = offset;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Write made no progress at offset " + position);
        }
        position += count;
    }
}
```

Helper này không tự gọi `force`; việc đồng bộ dữ liệu xuống thiết bị phải được quyết định theo yêu cầu durability của ứng dụng. Nếu ghi nhiều trường hoặc nhiều vùng thành một bản ghi logic, cần có giao thức commit/kiểm tra riêng để xử lý trường hợp chương trình dừng giữa chừng.

## 4. So sánh hai loại vị trí

| Thao tác | Offset bắt đầu | Có thay đổi vị trí hiện tại của channel? | Có thể thay đổi kích thước tệp? |
|---|---|---|---|
| `read(dst)` | Vị trí hiện tại | Có, theo số byte đọc | Không |
| `write(src)` | Vị trí hiện tại | Có, theo số byte ghi | Có |
| `read(dst, offset)` | Offset được truyền vào | Không | Không |
| `write(src, offset)` | Offset được truyền vào | Không | Có |
| `position(offset)` | Không đọc/ghi | Đặt vị trí hiện tại thành offset | Không |

Ví dụ: nếu channel đang ở vị trí `20`, gọi `read(buffer, 100)` đọc từ byte `100`, nhưng sau thao tác `channel.position()` vẫn là `20`. Gọi `read(buffer)` tiếp theo sẽ đọc từ byte `20`, không phải byte ngay sau vùng vừa đọc tại offset `100`.

Điểm này đặc biệt hữu ích khi một thuật toán cần đọc metadata ở đầu tệp, truy cập các bản ghi ở nhiều offset khác nhau, nhưng vẫn muốn giữ vị trí tuần tự hiện tại cho một luồng xử lý khác.

## 5. Tệp và offset khi ghi vượt quá cuối tệp

Offset của positional write được tính từ đầu tệp. Nếu offset lớn hơn kích thước hiện tại, thao tác ghi có thể mở rộng tệp đến vị trí mới cộng số byte đã ghi. Phần khoảng trống giữa cuối tệp cũ và offset bắt đầu không được ghi bởi thao tác đó; giá trị của vùng này không được xác định theo hợp đồng của API.

Ví dụ, tệp đang có 100 byte và chương trình ghi 4 byte tại offset `200`. Sau khi ghi đủ, kích thước tệp ít nhất là 204 byte. Không được giả định byte từ `100` đến `199` có giá trị bằng `0` trên mọi filesystem. Nếu định dạng yêu cầu vùng đệm có giá trị xác định, hãy chủ động ghi byte đệm hoặc dùng định dạng có bảng offset rõ ràng.

Với positional read, nếu offset bắt đầu ở hoặc vượt quá cuối tệp, thao tác thường trả về `-1` để báo EOF. Nếu chỉ còn một phần dữ liệu so với kích thước buffer, một lần đọc có thể trả về số byte nhỏ hơn yêu cầu; cần lặp hoặc chấp nhận bản ghi không đầy đủ theo giao thức định dạng.

## 6. Vì sao positional I/O hữu ích khi có nhiều thread?

`FileChannel` được thiết kế để có thể sử dụng bởi nhiều thread đồng thời. Tuy nhiên, các thao tác dựa trên vị trí hiện tại dùng một trạng thái mutable chung. Nếu nhiều thread thực hiện chuỗi `position(offset)` rồi `read(buffer)`, một thread khác có thể thay đổi vị trí ở giữa hai lời gọi. Kết quả là thao tác đọc có thể xảy ra tại offset không mong đợi.

Ví dụ minh họa ý tưởng về race condition:

```java
// Thread A
channel.position(100);
channel.read(bufferA);

// Thread B có thể chạy xen giữa hai lời gọi của Thread A:
channel.position(500);
channel.read(bufferB);
```

Nếu Thread B đổi vị trí sau khi Thread A đặt `100` nhưng trước khi Thread A gọi `read`, Thread A có thể đọc từ `500`. Các lời gọi `position` và `read` riêng lẻ không tạo thành một giao dịch nguyên tử.

Có thể đồng bộ toàn bộ chuỗi thao tác tương đối bằng cùng một lock trong JVM, nhưng cách này giới hạn khả năng chạy song song và không phối hợp được với tiến trình khác. Với các vùng dữ liệu có offset đã biết, positional I/O tránh việc sửa đổi vị trí hiện tại và thường phù hợp hơn cho nhiều thread đọc/ghi độc lập.

Tài liệu `FileChannel` cho phép nhiều thao tác đồng thời; chỉ một thao tác liên quan đến hoặc thay đổi vị trí channel, hoặc có thể thay đổi kích thước tệp, được tiến hành tại một thời điểm theo cơ chế đồng bộ của channel. Các thao tác có offset tường minh có thể tiến hành đồng thời, nhưng mức song song thực tế phụ thuộc implementation và hệ điều hành. Không nên suy ra rằng positional I/O luôn chạy song song hoặc luôn nhanh hơn.

### Buffer không tự an toàn khi chia sẻ

Ngay cả khi dùng positional I/O, không chia sẻ cùng một `ByteBuffer` đang được đọc/ghi giữa nhiều thread nếu không đồng bộ. `ByteBuffer` có trạng thái `position`, `limit` và `mark` mutable; hai thread cùng cập nhật trạng thái này sẽ gây lỗi dữ liệu hoặc lỗi trạng thái.

Mỗi thao tác đồng thời nên dùng buffer riêng. Có thể tạo buffer view bằng `duplicate()` hoặc `slice()` khi cần chia sẻ vùng byte nền, nhưng mỗi view vẫn có trạng thái riêng và cần bảo đảm vùng byte được các thread truy cập không xung đột.

## 7. Ghi vào các vùng dữ liệu độc lập

Một định dạng tệp có thể đặt header ở đầu tệp và các bản ghi có kích thước cố định ở những offset xác định. Positional write cho phép cập nhật từng bản ghi mà không cần di chuyển vị trí channel:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateRecord(Path path, long recordOffset, byte[] encodedRecord)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        ByteBuffer record = ByteBuffer.wrap(encodedRecord);
        writeFullyAt(channel, record, recordOffset);
        channel.force(false);
    }
}
```

Đoạn mã giả định `recordOffset` đã được tính và kiểm tra theo định dạng tệp. Trong ứng dụng thực tế, cần xác minh bản ghi không vượt khỏi vùng được cấp phát, dữ liệu có đúng độ dài, và không có writer khác cập nhật cùng vùng.

Nếu hai thread ghi các vùng offset không chồng lấn, chúng có thể thực hiện positional write trên cùng channel mà không tranh chấp vị trí hiện tại. Nếu vùng ghi chồng lấn, kết quả cuối cùng phụ thuộc thứ tự ghi và có thể tạo bản ghi hỏng. Positional I/O không cung cấp khóa vùng dữ liệu hoặc giao dịch cho nhiều thao tác.

Để cập nhật một bản ghi logic gồm nhiều trường, có thể dùng một buffer đã mã hóa hoàn chỉnh rồi ghi toàn bộ buffer tại offset. Tuy nhiên, thao tác ghi vẫn có thể hoàn thành một phần trước khi lỗi xảy ra. Nếu cần khả năng phục hồi sau crash, hãy thêm checksum, sequence/version, marker commit, journal hoặc ghi generation mới rồi công bố theo quy trình an toàn.

## 8. Kết hợp đọc tuần tự và đọc theo offset

Một số định dạng lưu trữ cần đọc tuần tự để quét bản ghi nhưng cũng cần nhảy đến offset để lấy nội dung chi tiết. Có thể dùng positional read để tra cứu một bản ghi mà không làm thay đổi vị trí tuần tự của channel:

```java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer nextHeader = ByteBuffer.allocate(8);
    int headerBytes = channel.read(nextHeader); // đọc tại current position
    if (headerBytes > 0) {
        nextHeader.flip();
        long detailOffset = decodeDetailOffset(nextHeader);

        ByteBuffer detail = ByteBuffer.allocate(64);
        readFullyAt(channel, detail, detailOffset); // không đổi current position

        // Tiếp tục quét từ vị trí tuần tự sau header.
        ByteBuffer nextRecord = ByteBuffer.allocate(32);
        channel.read(nextRecord);
    }
}
```

Ví dụ chỉ minh họa sự độc lập giữa hai loại vị trí; trong mã thực tế cần xử lý header đọc thiếu, kiểm tra offset lấy từ dữ liệu, giới hạn độ dài và xử lý EOF. Không tin offset từ tệp nếu chưa kiểm tra nó nằm trong phạm vi hợp lệ của định dạng.

## 9. Một số giới hạn và điều cần tránh

### Không dùng `position(offset)` như positional read

Hai lời gọi `position(offset)` và `read(buffer)` dùng trạng thái chung của channel. Nếu có nhiều thread, chúng có thể xen kẽ. Khi cần thao tác tại offset cụ thể, dùng overload `read(buffer, offset)`.

### Không quên rằng positional write vẫn thay đổi nội dung và kích thước tệp

Nó không thay đổi current position, nhưng có thể ghi đè byte hiện có hoặc mở rộng tệp. Kiểm tra offset và vùng ghi trước khi thao tác.

### Không giả định positional write là atomic

Một lần gọi có thể ghi ít byte hơn buffer còn lại. Vòng lặp hoàn tất buffer có thể gồm nhiều lần ghi; tiến trình khác hoặc crash có thể xảy ra giữa các lần đó. Dùng giao thức commit và đồng bộ khi cần.

### Không dùng chung buffer mutable giữa các thread

Channel có thể hỗ trợ thao tác đồng thời, nhưng `ByteBuffer` không tự đồng bộ. Mỗi thao tác nên có buffer riêng hoặc dùng đồng bộ thích hợp.

### Không nhầm vị trí channel với vị trí của buffer

`ByteBuffer.position()` là chỉ số đọc/ghi bên trong vùng nhớ buffer. `FileChannel.position()` là offset hiện tại trong tệp. Positional I/O có thêm tham số offset tệp; nó không đặt lại `ByteBuffer.position()` về 0. Dùng `flip()`, `clear()` hoặc `rewind()` theo trạng thái buffer mong muốn.

## 10. Quy trình chọn cách truy cập

| Nhu cầu | Cách dùng phù hợp |
|---|---|
| Đọc tuần tự từ vị trí hiện tại | `channel.read(buffer)` |
| Ghi tuần tự từ vị trí hiện tại | `channel.write(buffer)` |
| Chuyển con trỏ cho lần đọc/ghi tiếp theo | `channel.position(offset)` rồi thao tác tương đối, khi không có cạnh tranh vị trí |
| Đọc tại offset độc lập | `channel.read(buffer, offset)` |
| Ghi tại offset độc lập | `channel.write(buffer, offset)` |
| Nhiều thread truy cập vùng khác nhau | Ưu tiên positional I/O, buffer riêng và kiểm soát vùng ghi |
| Cập nhật cùng vùng hoặc bản ghi nhiều bước | Thêm khóa/giao thức commit; positional I/O đơn thuần chưa đủ |

Trước khi dùng positional I/O, hãy xác định offset đến từ đâu, độ dài vùng dữ liệu là bao nhiêu, có thể chồng lấn hay không và ai chịu trách nhiệm đồng bộ. Với tệp có định dạng, nên có hàm tính offset duy nhất để tránh mỗi phần của ứng dụng tự tính theo công thức khác nhau.

## 11. Bài tập thực hành

Tạo một tệp nhị phân gồm header 16 byte và 10 bản ghi cố định 32 byte. Viết chương trình dùng `FileChannel` để ghi header và từng bản ghi bằng positional write. Sau đó đọc bản ghi thứ 7 bằng positional read và xác minh rằng `channel.position()` không thay đổi.

Tiếp theo, mở cùng tệp bằng một channel khác và chứng minh vị trí hiện tại của hai channel độc lập. Dùng một channel đọc tuần tự, channel còn lại đọc các offset tùy ý; so sánh kết quả và theo dõi vị trí sau từng thao tác.

Cuối cùng, tạo hai thread đọc các bản ghi ở offset khác nhau trên cùng channel bằng positional read và buffer riêng. Thử thay bằng chuỗi `position(offset)` rồi `read(buffer)` để quan sát vì sao cần đồng bộ. Bổ sung kiểm thử cho offset âm, offset vượt EOF, buffer đọc thiếu, positional write mở rộng tệp và hai vùng ghi chồng lấn.
