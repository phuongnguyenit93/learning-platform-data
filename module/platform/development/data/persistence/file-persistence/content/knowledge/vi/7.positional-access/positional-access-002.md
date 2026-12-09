# Đọc ghi với RandomAccessFile và con trỏ tệp

`RandomAccessFile` cho phép Java đọc và ghi dữ liệu tại nhiều vị trí trong cùng một tệp. Thay vì chỉ đọc từ đầu đến cuối, ứng dụng có thể di chuyển con trỏ đến một offset, đọc bản ghi cần thiết, sửa một vùng dữ liệu hoặc nối thêm nội dung. Cách truy cập này hữu ích với tệp có bản ghi độ dài cố định, bảng dữ liệu đơn giản, chỉ mục offset hoặc định dạng nhị phân cần truy cập ngẫu nhiên.

Khả năng nhảy đến vị trí bất kỳ không tự làm cho dữ liệu an toàn. Ứng dụng phải tự xác định cấu trúc bản ghi, tính offset chính xác, kiểm tra EOF, phối hợp các luồng/tiến trình và bảo vệ dữ liệu khi thao tác ghi bị gián đoạn. Một lần ghi nhiều trường liên tiếp không phải giao dịch nguyên tử; nếu tiến trình dừng giữa chừng, bản ghi có thể chỉ được cập nhật một phần.

## RandomAccessFile là gì?

`java.io.RandomAccessFile` cung cấp giao diện đọc và ghi dữ liệu theo vị trí trong tệp. Lớp này triển khai `DataInput` và `DataOutput`, vì vậy có thể đọc/ghi các kiểu nguyên thủy như `int`, `long`, `double`, `boolean`, chuỗi theo định dạng của API và mảng byte.

Một đối tượng `RandomAccessFile` có **con trỏ tệp** (*file pointer*). Con trỏ là vị trí byte mà thao tác đọc hoặc ghi tiếp theo sẽ bắt đầu. Sau khi đọc hoặc ghi thành công, con trỏ thường tiến về phía trước theo số byte đã xử lý.

```java
Path path = Path.of("data", "orders.dat");
Files.createDirectories(path.getParent());

try (RandomAccessFile file = new RandomAccessFile(path.toFile(), "rw")) {
    System.out.println("Độ dài: " + file.length());
    System.out.println("Con trỏ: " + file.getFilePointer());
}
```

`RandomAccessFile` nhận một `File` trong constructor, vì vậy ví dụ chuyển `Path` thành `File` bằng `toFile()`. Cách này phù hợp với default file system; `Path` đến từ một provider tùy chỉnh như ZIP hoặc bộ nhớ ảo có thể không hỗ trợ `toFile()`.

## Các chế độ mở tệp

Constructor `RandomAccessFile(File, String)` hỗ trợ bốn chế độ chính:

| Chế độ | Quyền và hành vi | Trường hợp sử dụng |
|---|---|---|
| `"r"` | Chỉ đọc; tệp phải tồn tại | Đọc dữ liệu, tra cứu và phân tích |
| `"rw"` | Đọc và ghi; tạo tệp nếu chưa tồn tại | Cập nhật bản ghi hoặc tạo tệp dữ liệu |
| `"rwd"` | Đọc và ghi; cập nhật nội dung được yêu cầu đồng bộ xuống thiết bị lưu trữ | Khi cần đồng bộ nội dung sau mỗi lần cập nhật theo semantics của chế độ |
| `"rws"` | Đọc và ghi; cập nhật nội dung và metadata được yêu cầu đồng bộ | Khi cần đồng bộ cả nội dung lẫn metadata |

`"rwd"` và `"rws"` có thể làm thao tác ghi chậm hơn đáng kể. Chúng không biến một chuỗi nhiều lần `writeInt`, `writeLong` thành giao dịch nguyên tử và không thay thế thiết kế journal, checksum hay quy trình phục hồi. Mức bảo đảm cuối cùng phụ thuộc hệ điều hành, hệ thống tệp và thiết bị lưu trữ.

```java
try (RandomAccessFile reader = new RandomAccessFile("orders.dat", "r")) {
    // Chỉ đọc.
}

try (RandomAccessFile writer = new RandomAccessFile("orders.dat", "rw")) {
    // Đọc và ghi.
}
```

Nên dùng try-with-resources để đóng tệp kể cả khi đọc/ghi phát sinh ngoại lệ. Đóng tệp giải phóng tài nguyên hệ thống; nó không tự đảm bảo nội dung nhiều bản ghi đã được ghi theo một giao dịch logic.

## Con trỏ tệp và các thao tác định vị

Ba phương thức cơ bản:

- `getFilePointer()` trả về offset byte hiện tại dưới dạng `long`.
- `seek(long position)` di chuyển con trỏ đến offset byte không âm.
- `length()` trả về kích thước tệp tính bằng byte.

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    long current = file.getFilePointer();
    long size = file.length();

    file.seek(128);                 // Đến byte thứ 128.
    System.out.println(file.getFilePointer());

    file.seek(size);                // Đến cuối tệp để nối thêm.
    System.out.println(current);
}
```

Offset bắt đầu từ 0. `seek(0)` đưa con trỏ về đầu tệp; `seek(file.length())` đưa con trỏ đến EOF để ghi nối tiếp. `seek()` cho phép đặt con trỏ vượt quá EOF. Nếu đọc ở vị trí không có dữ liệu, thao tác đọc sẽ gặp EOF; nếu ghi tại vị trí vượt EOF, tệp sẽ được mở rộng và vùng trống ở giữa có nội dung không xác định theo hợp đồng của API/hệ thống tệp.

Con trỏ là vị trí byte, không phải vị trí ký tự. Nếu tệp chứa UTF-8, một ký tự có thể chiếm nhiều byte. Không dùng số ký tự của `String` để tính offset byte.

### `skipBytes()` và `seek()`

`skipBytes(n)` cố gắng bỏ qua một số byte từ vị trí hiện tại, nhưng có thể bỏ qua ít hơn yêu cầu nếu gặp EOF. Khi cần đến một offset xác định, `seek()` rõ ràng hơn.

```java
file.seek(recordOffset);
```

Khi offset được tính từ dữ liệu bên ngoài, hãy kiểm tra nó không âm, không tràn số và không vượt giới hạn tệp trước khi đọc hoặc ghi.

## Đọc dữ liệu

`RandomAccessFile` hỗ trợ đọc các kiểu dữ liệu nguyên thủy và byte:

```java
try (RandomAccessFile file = new RandomAccessFile("record.bin", "r")) {
    int id = file.readInt();
    long createdAt = file.readLong();
    double amount = file.readDouble();
    boolean active = file.readBoolean();
}
```

Các phương thức như `readInt()`, `readLong()` và `readDouble()` đọc đúng số byte theo định dạng `DataInput`, theo thứ tự byte big-endian. Tệp được tạo bởi ứng dụng khác dùng little-endian cần được giải mã phù hợp; không thể giả định mọi định dạng nhị phân đều dùng cùng byte order.

### Đọc đủ một vùng byte bằng `readFully()`

`readFully(byte[])` cố gắng lấp đầy toàn bộ mảng. Nếu không đủ byte trước EOF, phương thức ném `EOFException`. Đây là lựa chọn phù hợp khi bản ghi yêu cầu một payload có kích thước đã biết.

```java
byte[] payload = new byte[256];
file.readFully(payload);
```

Khác với `read(byte[])`, phương thức `readFully()` không trả về số byte ngắn hơn để caller tự xử lý; nó hoặc đọc đủ, hoặc báo EOF. Với dữ liệu có độ dài thay đổi, trước hết phải đọc trường độ dài, kiểm tra giới hạn, sau đó mới cấp phát mảng.

### Phát hiện EOF

Một số phương thức đọc đơn byte như `read()` trả về `-1` khi đã hết dữ liệu. Các phương thức đọc kiểu nguyên thủy như `readInt()` hoặc `readLong()` ném `EOFException` nếu không đủ byte để hoàn thành giá trị.

```java
try {
    int value = file.readInt();
} catch (EOFException endOfFile) {
    // Không đủ 4 byte cho một int.
}
```

Không nên dùng `file.length() > file.getFilePointer()` làm bằng chứng chắc chắn rằng lần đọc tiếp theo sẽ thành công. Một tiến trình khác có thể thay đổi tệp sau khi kiểm tra; hãy xử lý `EOFException` hoặc kết quả đọc trực tiếp.

## Ghi dữ liệu

Các phương thức `writeInt`, `writeLong`, `writeDouble`, `writeBoolean`, `write(byte[])` ghi dữ liệu tại con trỏ hiện tại rồi đẩy con trỏ tiến lên.

```java
try (RandomAccessFile file = new RandomAccessFile("record.bin", "rw")) {
    file.seek(0);
    file.writeInt(42);
    file.writeLong(System.currentTimeMillis());
    file.writeDouble(125.75);
}
```

Ghi tại một vị trí bên trong tệp sẽ ghi đè các byte tương ứng. Nếu ghi dài hơn phần dữ liệu hiện có, tệp được mở rộng. Nếu ghi ngắn hơn bản ghi cũ, phần byte còn dư phía sau không tự bị xóa; định dạng phải có trường độ dài hoặc quy tắc đánh dấu phần còn lại để tránh đọc nhầm dữ liệu cũ.

### Ghi chuỗi: `writeUTF()` và `readUTF()`

`writeUTF()` ghi chuỗi theo **Modified UTF-8** của Java, có tiền tố độ dài 2 byte. `readUTF()` đọc đúng định dạng này. Đây không phải định dạng UTF-8 chuẩn mà mọi công cụ bên ngoài đều có thể đọc trực tiếp.

```java
file.writeUTF("Đơn hàng số 42");
file.seek(0);
String text = file.readUTF();
```

Độ dài được mã hóa trong trường 2 byte, vì vậy phương thức có giới hạn kích thước dữ liệu chuỗi. Nếu cần định dạng trao đổi phổ biến, hãy tự quy định encoding, ví dụ UTF-8, cùng một trường độ dài rõ ràng:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
file.writeInt(bytes.length);
file.write(bytes);
```

Khi đọc, kiểm tra độ dài không âm và không vượt giới hạn ứng dụng trước khi cấp phát mảng; sau đó dùng `readFully()` để lấy đủ byte và giải mã bằng `StandardCharsets.UTF_8`.

Tránh dùng `readLine()` cho dữ liệu văn bản Unicode hiện đại. Phương thức này đọc byte theo cách không giải mã charset UTF-8 như mong đợi, nên có thể làm sai ký tự có byte cao. Với văn bản, dùng encoding được chỉ định rõ ràng và một API đọc văn bản phù hợp.

## Thay đổi kích thước bằng `setLength()`

`setLength(long newLength)` thay đổi kích thước tệp:

- Nếu độ dài mới nhỏ hơn hiện tại, phần cuối tệp bị cắt bỏ.
- Nếu độ dài mới lớn hơn hiện tại, tệp được mở rộng; nội dung vùng mới không được xác định.
- Nếu con trỏ nằm sau EOF mới do tệp bị cắt, vị trí con trỏ không tự động được đưa về EOF; thao tác đọc tiếp theo có thể gặp EOF cho đến khi con trỏ được di chuyển.

```java
try (RandomAccessFile file = new RandomAccessFile("cache.bin", "rw")) {
    file.setLength(0); // Xóa nội dung bằng cách cắt tệp về 0 byte.
    file.seek(0);
}
```

`setLength(0)` là thao tác phá hủy toàn bộ nội dung hiện có. Chỉ sử dụng khi ứng dụng thực sự muốn làm rỗng tệp và đã phối hợp writer/reader. Không dùng `setLength()` như cách xóa một bản ghi giữa tệp nếu chưa thiết kế lại offset và cấu trúc các bản ghi còn lại.

## Tổ chức bản ghi độ dài cố định

Truy cập theo vị trí đơn giản nhất khi mọi bản ghi có cùng kích thước. Nếu mỗi bản ghi chiếm `RECORD_SIZE` byte và không có header, offset của bản ghi thứ `index` là:

\[
\text{offset} = \text{index} \times \text{RECORD\_SIZE}
\]

Nếu có header dài `HEADER_SIZE` byte, cộng thêm kích thước header. `index` bắt đầu từ 0. Công thức phải được thống nhất giữa tất cả phiên bản ứng dụng đọc/ghi tệp.

Ví dụ một bản ghi đơn giản gồm:

| Trường | Kiểu | Kích thước |
|---|---|---:|
| `id` | `int` | 4 byte |
| `createdAt` | `long` | 8 byte |
| `amount` | `double` | 8 byte |
| **Tổng** | | **20 byte** |

Mã minh họa dưới đây dùng Java record (Java 16 trở lên). Các phương thức `writeInt`, `writeLong` và `writeDouble` đều ghi big-endian, tổng cộng 20 byte:

```java
record OrderRecord(int id, long createdAt, double amount) {}

static final int RECORD_SIZE = Integer.BYTES + Long.BYTES + Double.BYTES;

static long offsetOf(long index) {
    if (index < 0) {
        throw new IllegalArgumentException("index phải không âm");
    }
    return Math.multiplyExact(index, RECORD_SIZE);
}

static void writeRecord(
        RandomAccessFile file,
        long index,
        OrderRecord record) throws IOException {
    file.seek(offsetOf(index));
    file.writeInt(record.id());
    file.writeLong(record.createdAt());
    file.writeDouble(record.amount());
}

static OrderRecord readRecord(
        RandomAccessFile file,
        long index) throws IOException {
    long offset = offsetOf(index);
    long end = Math.addExact(offset, RECORD_SIZE);
    if (file.length() < end) {
        throw new EOFException("Bản ghi không đầy đủ");
    }

    file.seek(offset);
    return new OrderRecord(
        file.readInt(),
        file.readLong(),
        file.readDouble()
    );
}
```

`Math.multiplyExact()` và `Math.addExact()` phát hiện tràn số thay vì để offset âm hoặc quay vòng. Trong một định dạng thực tế, cần thêm kiểm tra giới hạn số bản ghi, header, magic bytes và version. `file.length()` giúp phát hiện tệp ngắn trước khi đọc nhưng không ngăn một tiến trình khác cắt tệp ngay sau lần kiểm tra; vẫn phải xử lý `EOFException` khi đọc.

Có thể cập nhật bản ghi ở giữa mà không ghi lại toàn bộ tệp:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    writeRecord(file, 25, new OrderRecord(10025, 1_800_000_000L, 250.0));
}
```

Ví dụ này ghi đè đúng vùng byte của bản ghi thứ 25. Nó giả định tệp đã có đủ chỗ cho bản ghi đó và cấu trúc tệp đang đúng phiên bản. Nếu tệp chưa có bản ghi này, thao tác có thể tạo khoảng trống và mở rộng tệp; ứng dụng nên kiểm tra vị trí append hoặc quy tắc cấp phát trước khi ghi.

## Ghi nối thêm và kiểm tra cấu trúc tệp

Để nối bản ghi mới vào cuối tệp, có thể dùng `length()` làm vị trí bắt đầu. Với tệp bản ghi cố định, trước khi nối cần xác minh kích thước tệp chia hết cho `RECORD_SIZE`:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    long length = file.length();
    if (length % RECORD_SIZE != 0) {
        throw new IOException("Tệp có bản ghi cuối không hoàn chỉnh");
    }

    long nextIndex = length / RECORD_SIZE;
    writeRecord(file, nextIndex,
        new OrderRecord(10026, 1_800_000_100L, 175.0));
}
```

Đây là kiểm tra cấu trúc trước khi nối, không phải giao thức an toàn khi nhiều tiến trình cùng ghi. Hai writer có thể cùng đọc một `length`, tính ra cùng `nextIndex` rồi ghi đè lên nhau. Cần khóa hoặc một cơ chế cấp phát vị trí nguyên tử do ứng dụng quản lý.

## Bản ghi độ dài thay đổi

Nếu bản ghi có độ dài khác nhau, offset của bản ghi sau phụ thuộc vào kích thước của tất cả bản ghi đứng trước. Một cách phổ biến là ghi tiền tố độ dài trước payload:

```text
[4 byte length][payload bytes]
[4 byte length][payload bytes]
[4 byte length][payload bytes]
```

Khi đọc tuần tự, ứng dụng đọc độ dài, kiểm tra giới hạn rồi đọc payload. Khi muốn truy cập ngẫu nhiên theo ID, cần thêm chỉ mục ánh xạ ID đến offset và độ dài. Nếu một bản ghi được sửa thành payload dài hơn, các offset phía sau có thể thay đổi nếu ghi đè tại chỗ; có thể append phiên bản mới và cập nhật chỉ mục hoặc compact lại tệp theo một quy trình snapshot.

Ví dụ ghi một payload có độ dài tiền tố:

```java
static void appendPayload(
        RandomAccessFile file,
        byte[] payload) throws IOException {
    if (payload.length > 1_000_000) {
        throw new IllegalArgumentException("Payload quá lớn");
    }

    file.seek(file.length());
    file.writeInt(payload.length);
    file.write(payload);
}

static byte[] readPayload(RandomAccessFile file) throws IOException {
    int length = file.readInt();
    if (length < 0 || length > 1_000_000) {
        throw new IOException("Độ dài payload không hợp lệ");
    }

    byte[] payload = new byte[length];
    file.readFully(payload);
    return payload;
}
```

Ví dụ minh họa đọc từ vị trí hiện tại và giả định caller đã xác định đúng ranh giới bản ghi. Trong định dạng bền vững, nên thêm checksum, version và giới hạn tổng kích thước tệp; khi dữ liệu cuối bị cắt cụt, cần xác định rõ bỏ bản ghi dở dang, khôi phục từ journal hay báo lỗi.

## Con trỏ tệp và `FileChannel`

`RandomAccessFile.getChannel()` trả về `FileChannel` liên kết với cùng tệp. Vị trí của channel và con trỏ của `RandomAccessFile` được chia sẻ: thay đổi vị trí qua một bên ảnh hưởng đến bên còn lại.

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    FileChannel channel = file.getChannel();

    file.seek(128);
    System.out.println(channel.position()); // Vị trí được chia sẻ.

    channel.position(256);
    System.out.println(file.getFilePointer());
}
```

`FileChannel` còn cung cấp thao tác đọc/ghi tại vị trí chỉ định, ví dụ `read(buffer, position)` và `write(buffer, position)`. Các thao tác positional này không thay đổi vị trí hiện tại của channel. Chúng hữu ích khi nhiều tác vụ cần đọc các vùng khác nhau mà không tranh chấp một con trỏ chung, nhưng vẫn cần xử lý cập nhật đồng thời và tính nhất quán của dữ liệu.

`RandomAccessFile` không phải lớp đồng bộ tự động cho nhiều luồng. Nếu nhiều luồng cùng dùng một instance, các thao tác `seek()` và `read()`/`write()` có thể xen kẽ khiến con trỏ bị thay đổi ngoài dự kiến. Hãy dùng khóa trong JVM cho mỗi vùng thao tác hoặc thiết kế truy cập positional qua `FileChannel` với vùng dữ liệu không chồng lấn.

## Đồng thời giữa nhiều tiến trình

Nhiều tiến trình cùng đọc/ghi một tệp cần một giao thức phối hợp. `RandomAccessFile` không tự khóa tệp khi mở ở chế độ `"rw"`. Có thể lấy khóa qua channel:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw");
     FileLock lock = file.getChannel().lock()) {

    // Đọc, tính toán và cập nhật trong vùng được khóa.
}
```

Tất cả tiến trình cần tuân thủ cùng giao thức và khóa cùng một tệp khóa/đối tượng khóa. `FileLock` có thể là advisory trên hệ thống, không ngăn tiến trình không hợp tác sửa dữ liệu. Khóa chồng lấn trong cùng JVM có thể gây `OverlappingFileLockException`; cần thêm `synchronized`, `ReentrantLock` hoặc cơ chế đồng bộ trong JVM khi nhiều luồng dùng chung tài nguyên.

Khóa toàn bộ tệp đơn giản nhưng giảm khả năng song song. Khóa vùng (`lock(position, size, shared)`) cho phép phối hợp theo vùng byte khi hệ thống tệp hỗ trợ, nhưng ứng dụng phải bảo đảm các vùng bản ghi không chồng lấn và mọi tiến trình dùng cùng quy ước. Khóa không biến nhiều lần ghi thành giao dịch; nếu tiến trình chết giữa lúc ghi bản ghi, dữ liệu vẫn có thể dở dang.

## Độ bền dữ liệu và ghi an toàn

`RandomAccessFile` ghi trực tiếp vào tệp. Nếu cập nhật một bản ghi gồm nhiều trường, hệ điều hành hoặc tiến trình có thể dừng sau khi chỉ một phần byte đã được ghi. Ví dụ `writeInt(id)` thành công nhưng `writeLong(timestamp)` chưa hoàn tất, khiến bản ghi chứa một phần giá trị mới và một phần dữ liệu cũ.

Các biện pháp cần cân nhắc:

- **Định dạng có thể phát hiện lỗi:** thêm magic bytes, version, chiều dài, checksum hoặc sequence number.
- **Ghi log trước khi áp dụng:** ghi một journal mô tả thay đổi, xác nhận log bền vững, rồi mới cập nhật vùng dữ liệu chính; khi khởi động có thể phát lại hoặc hoàn tác theo giao thức.
- **Dùng bản ghi copy-on-write:** ghi phiên bản mới vào vùng khác, xác minh rồi cập nhật chỉ mục hoặc con trỏ phiên bản.
- **Đồng bộ khi cần:** dùng chế độ `"rwd"`/`"rws"` hoặc `file.getFD().sync()` để yêu cầu đồng bộ dữ liệu; cân nhắc chi phí và bảo đảm của nền tảng.
- **Khóa writer:** ngăn các tiến trình hợp tác cùng cập nhật một vùng byte.
- **Kiểm thử crash:** dừng tiến trình ở các điểm khác nhau trong quá trình ghi, sau đó xác minh khả năng phát hiện và phục hồi bản ghi dở dang.

Ví dụ gọi đồng bộ tệp sau một loạt ghi:

```java
try (RandomAccessFile file = new RandomAccessFile("orders.dat", "rw")) {
    file.seek(0);
    file.writeInt(42);
    file.writeLong(System.currentTimeMillis());
    file.getFD().sync();
}
```

`FileDescriptor.sync()` yêu cầu đồng bộ các cập nhật dữ liệu và thuộc tính của tệp xuống thiết bị lưu trữ. Nó không làm cho ba thao tác ghi ở trên trở thành nguyên tử. Để khôi phục chính xác nếu dừng giữa các thao tác, vẫn cần định dạng có thể phát hiện bản ghi chưa hoàn chỉnh hoặc một giao thức journal/snapshot.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nhầm con trỏ byte với vị trí ký tự | Tính offset sai khi dùng UTF-8 | Tính theo byte đã encode |
| Không kiểm tra offset và phép nhân | Tràn số hoặc đọc/ghi ngoài vùng bản ghi | Dùng `long`, `Math.multiplyExact()` và kiểm tra giới hạn |
| Giả định `readInt()` luôn đủ dữ liệu | Có thể gặp EOF giữa bản ghi | Xử lý `EOFException`, xác thực độ dài trước khi đọc |
| Ghi bản ghi nhiều trường mà không có phục hồi | Bản ghi có thể bị cập nhật một phần | Checksum, journal, copy-on-write hoặc snapshot |
| Dùng `writeUTF()` như UTF-8 tiêu chuẩn | Công cụ khác giải mã sai | Ghi byte UTF-8 với độ dài rõ ràng |
| Dùng chung một `RandomAccessFile` cho nhiều luồng | Con trỏ bị thay đổi xen kẽ | Đồng bộ hoặc dùng positional I/O |
| Nhiều tiến trình cùng append dựa trên `length()` | Hai writer có thể ghi cùng offset | Khóa hoặc cấp phát offset có điều phối |
| Nghĩ `"rws"` là giao dịch | Nhiều trường vẫn có thể ghi dở dang | Thiết kế journal và điểm commit |

## Khi nào nên dùng RandomAccessFile?

`RandomAccessFile` phù hợp khi ứng dụng cần định dạng nhị phân có cấu trúc đơn giản, bản ghi cố định hoặc thao tác tại offset cụ thể. Nó dễ hiểu và thuận tiện cho công cụ nhỏ, dữ liệu cục bộ hoặc bài học về cách tổ chức tệp.

Khi cần truy cập positional hiệu quả hơn, nhiều vùng đọc/ghi độc lập hoặc tích hợp với buffer, `FileChannel` có thể phù hợp hơn. Khi cần truy vấn phức tạp, giao dịch nhiều bản ghi, chỉ mục động và nhiều writer, hãy cân nhắc cơ sở dữ liệu nhúng hoặc hệ quản trị cơ sở dữ liệu thay vì tự xây dựng nhiều cơ chế trên một tệp.

## Quy trình thiết kế truy cập theo vị trí

1. **Chọn định dạng:** bản ghi cố định hay biến độ dài; quy định byte order, encoding và version.
2. **Tính offset:** xác định header, kích thước bản ghi và quy tắc đánh số; dùng phép tính có kiểm tra tràn.
3. **Kiểm tra đầu vào:** xác thực index, offset, độ dài và kích thước tối đa trước khi cấp phát hoặc thao tác.
4. **Đọc đủ:** dùng `readFully()` cho payload có độ dài đã biết và xử lý EOF cho mọi kiểu đọc.
5. **Ghi có kiểm soát:** quyết định ghi đè, nối thêm hay copy-on-write; không dựa vào con trỏ ngầm nếu thao tác phức tạp.
6. **Phối hợp writer:** dùng khóa trong JVM và liên tiến trình theo giao thức ổn định.
7. **Bảo vệ tính toàn vẹn:** thêm checksum, sequence hoặc journal để phát hiện và phục hồi bản ghi dở dang.
8. **Kiểm thử sự cố:** thử tệp rỗng, bản ghi cuối bị cắt cụt, offset sai, writer đồng thời và dừng tiến trình giữa lúc ghi.

## Kết luận

`RandomAccessFile` cung cấp truy cập theo vị trí thông qua con trỏ byte, `seek()`, `getFilePointer()` và `length()`. Với bản ghi cố định, có thể tính offset trực tiếp để đọc hoặc sửa một bản ghi mà không quét toàn bộ tệp. Với bản ghi biến độ dài, cần trường length và thường cần chỉ mục offset. Để dữ liệu bền vững, hãy kiểm tra offset/EOF, xác định encoding, phối hợp writer, đồng bộ khi cần và thiết kế cơ chế phát hiện/khôi phục ghi dở dang; chế độ đồng bộ của tệp không thay thế giao dịch nguyên tử.
