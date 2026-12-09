# Xây dựng kho khóa giá trị bằng nhật ký nối tiếp

Trong bài thực hành này, người học xây dựng một kho khóa giá trị nhỏ bằng Java. Mỗi thao tác ghi được nối vào một file journal theo thứ tự; một chỉ mục trong bộ nhớ giữ giá trị hiện hành để tra cứu nhanh. Khi ứng dụng khởi động lại, repository đọc journal từ đầu, xác minh từng record rồi dựng lại index.

Bài tập kết hợp các kỹ năng cốt lõi của module **DATA_PERSISTENCE_FILE_PERSISTENCE**: sử dụng Path và Files, thiết kế định dạng record, ghi nối tiếp, kiểm soát đồng thời, bảo đảm durability, phát hiện record bị truncate hoặc hỏng, phục hồi sau crash và kiểm thử trên filesystem thật.

Kết quả cần đạt là một kho có API đơn giản gồm get, put và delete; dữ liệu đã commit tồn tại qua restart; các writer được tuần tự hóa; index RAM luôn phản ánh journal đã commit; và recovery có quy tắc rõ ràng khi gặp phần đuôi ghi dở hoặc corruption.

## 1. Bài toán và yêu cầu

Xây dựng một kho key-value lưu dữ liệu trong một file append-only journal.

Ví dụ sử dụng:

~~~java
store.put("customer:100", "{\"name\":\"An\",\"tier\":\"gold\"}");

Optional<String> value = store.get("customer:100");

store.delete("customer:100");
~~~

Các yêu cầu chức năng:

- Key là chuỗi không rỗng.
- Value là chuỗi UTF-8; value rỗng vẫn được phép.
- PUT tạo mới hoặc thay giá trị hiện tại của key.
- DELETE tạo tombstone trong journal và loại key khỏi index hiện hành.
- GET tra cứu từ index RAM.
- Mỗi record có sequence tăng đơn điệu.
- Sau khi đóng và mở lại store, giá trị hiện hành phải giống trước khi đóng.
- Một key chỉ có một giá trị hiện hành trong index.

Các yêu cầu độ tin cậy:

- Mỗi record có length, magic, format version và CRC32C.
- Kiểm tra giới hạn kích thước trước khi cấp phát buffer.
- Writer trong cùng process phải được tuần tự hóa.
- Process khác không được mở cùng store để ghi nếu không lấy được exclusive lock.
- Chỉ cập nhật index sau khi journal append và force thành công.
- Recovery bỏ phần record cuối bị ghi dở theo quy tắc đã định nghĩa.
- Corruption của một record hoàn chỉnh phải làm store fail closed, không âm thầm bỏ qua.
- Lỗi ghi có kết quả commit chưa rõ phải đưa store vào trạng thái FAILED; cần mở lại và recovery trước khi tiếp tục.

## 2. Kiến trúc tổng thể

Kho có bốn phần chính:

~~~text
Application
    |
    v
KeyValueStore API
    |
    v
FileKeyValueStore
    |                 |
    v                 v
AppendOnlyJournal   InMemoryIndex
    |
    v
RecordCodec
    |
    v
FileChannel + FileLock
    |
    v
Filesystem
~~~

Trách nhiệm:

| Thành phần | Trách nhiệm |
|---|---|
| KeyValueStore | API get/put/delete/close |
| FileKeyValueStore | Điều phối operation, lock, sequence và state |
| AppendOnlyJournal | Append frame, force và đọc lại journal |
| RecordCodec | Encode/decode, version, length và checksum |
| InMemoryIndex | Ánh xạ key tới value hiện hành |
| FileLock | Ngăn process khác cùng mở writer |
| Recovery | Replay record đã commit và xử lý tail bị truncate |

Journal là nguồn dữ liệu chuẩn. Index chỉ là cấu trúc dẫn xuất trong RAM, có thể dựng lại.

## 3. Cấu trúc thư mục và file

Ví dụ data root:

~~~text
store/
  kv.journal
  kv.lock
~~~

- kv.journal chứa các frame được append liên tục.
- kv.lock là file ổn định dùng để lấy exclusive process lock.
- Index RAM không cần file riêng trong phiên bản đầu tiên.

Không xóa hoặc thay thế file lock trong lúc store đang hoạt động. Nếu các process lock những inode/file object khác nhau do lock file bị xóa rồi tạo lại, cơ chế phối hợp có thể bị phá vỡ.

Trong môi trường production, data root cần được provision và cấp quyền trước. Bài thực hành local có thể tạo thư mục test riêng bằng JUnit TempDir.

## 4. Mô hình record

Một journal có hai loại operation:

| Operation | Ý nghĩa | Payload |
|---|---|---|
| PUT | Gán giá trị mới cho key | Key và value |
| DELETE | Xóa giá trị hiện hành | Key, value length bằng 0 |

Mỗi operation có sequence. Ví dụ:

~~~text
seq=1 PUT    customer:100 -> {"name":"An"}
seq=2 PUT    customer:200 -> {"name":"Binh"}
seq=3 PUT    customer:100 -> {"name":"An","tier":"gold"}
seq=4 DELETE customer:200
~~~

Sau replay:
- customer:100 có giá trị ở sequence 3.
- customer:200 không tồn tại vì tombstone ở sequence 4.

Không sửa record cũ để cập nhật value. Mỗi thay đổi tạo record mới ở cuối journal. Điều này giúp recovery đơn giản và giữ lịch sử operation cho tới khi có cơ chế compaction.

## 5. Thiết kế binary frame

Một frame có layout:

~~~text
+---------------------------------------------------+
| Prefix: frame length (4B) + complement (4B)       |
+---------------------------------------------------+
| Body: magic, version, sequence, operation,        |
|       key length, value length, key, value        |
+---------------------------------------------------+
| CRC32C (4B): checksum của body                    |
+---------------------------------------------------+
~~~

Quy ước:
- Số nguyên dùng big-endian theo DataOutputStream.
- Charset là UTF-8.
- Prefix gồm frame length và bitwise complement của length; tổng prefix là 8 byte.
- Frame length không bao gồm 8 byte prefix.
- CRC32C tính từ Magic tới hết Value bytes.
- CRC32C không bao gồm prefix length và trường CRC.
- Complement giúp phát hiện lỗi đơn lẻ ở trường length; đây không phải cơ chế xác thực mật mã.
- DELETE yêu cầu value length bằng 0.
- Key không rỗng.
- Version hiện tại là 1.

Các giới hạn ví dụ:

~~~java
static final int MAX_KEY_BYTES = 1024;
static final int MAX_VALUE_BYTES = 1024 * 1024;
static final int MIN_FRAME_BYTES =
    4 + 2 + 8 + 1 + 4 + 4 + 1 + 4;
static final int MAX_FRAME_BYTES =
    4 + 2 + 8 + 1 + 4 + 4
    + MAX_KEY_BYTES + MAX_VALUE_BYTES + 4;
~~~

Giới hạn này giúp decoder từ chối length bất thường trước khi cấp phát mảng lớn. Trong hệ thống thực tế, chọn giới hạn theo domain và capacity đã kiểm thử.

## 6. Record model và operation code

Có thể biểu diễn record bằng immutable record:

~~~java
enum Operation {
    PUT((byte) 1),
    DELETE((byte) 2);

    private final byte code;

    Operation(byte code) {
        this.code = code;
    }

    byte code() {
        return code;
    }

    static Operation fromCode(byte code) throws IOException {
        return switch (code) {
            case 1 -> PUT;
            case 2 -> DELETE;
            default -> throw new IOException("Operation code không hợp lệ");
        };
    }
}

record JournalRecord(
    long sequence,
    Operation operation,
    String key,
    String value
) {
    JournalRecord {
        if (sequence <= 0) {
            throw new IllegalArgumentException("Sequence phải dương");
        }
        Objects.requireNonNull(operation);
        Objects.requireNonNull(key);
        if (key.isEmpty()) {
            throw new IllegalArgumentException("Key không được rỗng");
        }
        if (operation == Operation.PUT) {
            Objects.requireNonNull(value);
        } else if (value != null) {
            throw new IllegalArgumentException("DELETE không mang value");
        }
    }
}
~~~

Ví dụ dùng record và switch expression nên cần Java 17. Với Java 11, thay record bằng lớp bất biến và switch expression bằng switch statement.

Không lưu ordinal của enum. Operation code là giá trị format ổn định; không thay đổi code cũ khi thêm operation mới.

## 7. Strict UTF-8 encode và decode

Không dựa vào charset mặc định của máy. Với dữ liệu cần kiểm soát chặt, dùng CharsetEncoder và CharsetDecoder với CodingErrorAction.REPORT để từ chối chuỗi chứa surrogate không hợp lệ hoặc byte UTF-8 malformed.

~~~java
static byte[] encodeUtf8(String value) throws IOException {
    try {
        ByteBuffer buffer = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(value));

        byte[] bytes = new byte[buffer.remaining()];
        buffer.get(bytes);
        return bytes;
    } catch (CharacterCodingException ex) {
        throw new IOException("Chuỗi không phải Unicode hợp lệ", ex);
    }
}

static String decodeUtf8(byte[] bytes) throws IOException {
    try {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    } catch (CharacterCodingException ex) {
        throw new IOException("Dữ liệu UTF-8 không hợp lệ", ex);
    }
}
~~~

Kiểm tra giới hạn theo số byte sau encode, không theo String.length(). Một ký tự Unicode có thể chiếm nhiều byte UTF-8.

## 8. Cài đặt RecordCodec

Codec chịu trách nhiệm biến JournalRecord thành frame và ngược lại. Nó không mở file và không quản lý lock.

~~~java
final class JournalCodec {
    static final int MAGIC = 0x4B565231; // KVR1
    static final short VERSION = 1;

    static byte[] encode(JournalRecord record) throws IOException {
        byte[] key = encodeUtf8(record.key());
        byte[] value = record.operation() == Operation.PUT
            ? encodeUtf8(record.value())
            : new byte[0];

        if (key.length == 0 || key.length > MAX_KEY_BYTES) {
            throw new IOException("Key length ngoài giới hạn");
        }
        if (value.length > MAX_VALUE_BYTES) {
            throw new IOException("Value length ngoài giới hạn");
        }

        ByteArrayOutputStream bodyBytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bodyBytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);
            out.writeLong(record.sequence());
            out.writeByte(record.operation().code());
            out.writeInt(key.length);
            out.writeInt(value.length);
            out.write(key);
            out.write(value);
        }

        byte[] body = bodyBytes.toByteArray();
        CRC32C crc = new CRC32C();
        crc.update(body, 0, body.length);

        int frameLength = Math.addExact(body.length, Integer.BYTES);
        if (frameLength > MAX_FRAME_BYTES) {
            throw new IOException("Frame vượt giới hạn");
        }

        ByteArrayOutputStream frameBytes = new ByteArrayOutputStream();
        try (DataOutputStream frame = new DataOutputStream(frameBytes)) {
            frame.writeInt(frameLength);
            frame.writeInt(~frameLength);
            frame.write(body);
            frame.writeInt((int) crc.getValue());
        }
        return frameBytes.toByteArray();
    }

    static JournalRecord decode(byte[] frame) throws IOException {
        if (frame == null
                || frame.length < MIN_FRAME_BYTES
                || frame.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame length không hợp lệ");
        }

        int bodyLength = frame.length - Integer.BYTES;
        int storedCrc = ByteBuffer.wrap(
            frame, bodyLength, Integer.BYTES
        ).getInt();

        CRC32C crc = new CRC32C();
        crc.update(frame, 0, bodyLength);
        if ((int) crc.getValue() != storedCrc) {
            throw new IOException("CRC32C không khớp");
        }

        try (DataInputStream in = new DataInputStream(
                new ByteArrayInputStream(frame, 0, bodyLength))) {
            if (in.readInt() != MAGIC) {
                throw new IOException("Magic number không hợp lệ");
            }

            short version = in.readShort();
            if (version != VERSION) {
                throw new IOException("Không hỗ trợ version: " + version);
            }

            long sequence = in.readLong();
            Operation operation = Operation.fromCode(in.readByte());
            int keyLength = in.readInt();
            int valueLength = in.readInt();

            if (sequence <= 0
                    || keyLength <= 0 || keyLength > MAX_KEY_BYTES
                    || valueLength < 0 || valueLength > MAX_VALUE_BYTES) {
                throw new IOException("Record header không hợp lệ");
            }
            if (operation == Operation.DELETE && valueLength != 0) {
                throw new IOException("DELETE phải có value length bằng 0");
            }

            long expected = (long) keyLength + valueLength;
            if (expected != in.available()) {
                throw new IOException("Payload length không khớp header");
            }

            byte[] keyBytes = new byte[keyLength];
            byte[] valueBytes = new byte[valueLength];
            in.readFully(keyBytes);
            in.readFully(valueBytes);

            String key = decodeUtf8(keyBytes);
            String value = operation == Operation.PUT
                ? decodeUtf8(valueBytes)
                : null;

            return new JournalRecord(sequence, operation, key, value);
        } catch (EOFException ex) {
            throw new IOException("Frame bị truncate", ex);
        }
    }
}
~~~

Trong code trên, tham số frame là toàn bộ bytes sau prefix 8 byte, gồm body và CRC32C. Ở file journal, caller phải đọc cả length và complement, xác minh complement bằng phép NOT của length, kiểm tra giới hạn rồi mới đọc đúng số byte frame.

Codec phải từ chối:
- Magic hoặc version không đúng.
- Operation code không biết.
- Sequence không dương.
- Key/value length ngoài giới hạn.
- Payload length không khớp header.
- UTF-8 malformed.
- CRC32C sai.
- DELETE có value khác rỗng.

CRC32C phát hiện corruption ngẫu nhiên. Nó không chống người có chủ ý sửa nội dung và tính lại checksum; nếu cần authenticity, dùng MAC hoặc chữ ký với khóa được bảo vệ.

## 9. API của kho key-value

API nên độc lập với FileChannel và byte layout:

~~~java
public interface KeyValueStore extends AutoCloseable {
    Optional<String> get(String key) throws StoreException;

    void put(String key, String value) throws StoreException;

    boolean delete(String key) throws StoreException;

    @Override
    void close() throws StoreException;
}
~~~

Hợp đồng:
- get trả Optional.empty nếu key chưa tồn tại.
- put tạo record mới, kể cả khi key đã có; giá trị mới thay giá trị hiện hành.
- delete trả false nếu key không tồn tại; nếu tồn tại, append tombstone và trả true.
- put/delete chỉ trả thành công sau durability step đã cấu hình.
- Sau close, mọi operation khác phải báo store closed.
- Khi gặp lỗi ghi có kết quả không rõ, store chuyển FAILED và không nhận thêm write cho tới khi reopen/recovery.

## 10. In-memory index

Bản đầu tiên có thể lưu toàn bộ giá trị hiện hành:

~~~java
final class MemoryIndex {
    private final Map<String, String> values = new HashMap<>();

    Optional<String> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    void apply(JournalRecord record) {
        switch (record.operation()) {
            case PUT -> values.put(record.key(), record.value());
            case DELETE -> values.remove(record.key());
        }
    }
}
~~~

Trong triển khai thread-safe, không để MemoryIndex tự đồng bộ riêng nếu FileKeyValueStore đã có một writer lock bao quanh journal và index. Mọi thao tác đọc và ghi phải dùng cùng consistency protocol.

Nếu giá trị lớn hoặc tổng dung lượng vượt RAM, thay map key-to-value bằng key-to-location gồm journal segment, offset và length. GET khi đó đọc value từ file theo vị trí. Bài thực hành cơ bản dùng full value trong RAM để tập trung vào append/recovery.

## 11. Sequence và thứ tự operation

Sequence bắt đầu từ 1 và tăng đúng 1 cho mỗi record được append:

~~~text
1, 2, 3, 4, 5, ...
~~~

Trong runtime:
- lastSequence là sequence cuối đã commit.
- Sequence tiếp theo được tính bằng Math.incrementExact(lastSequence).
- Không tăng lastSequence trước khi commit.
- Không tái sử dụng sequence của record đã commit.
- Khi recovery, sequence phải liên tục theo policy của bài tập.

Nếu Math.incrementExact ném ArithmeticException do overflow, store phải từ chối ghi và chuyển sang trạng thái cần bảo trì. Không để long overflow thành sequence âm.

Với hệ thống có nhiều writer, sequence phải được cấp trong cùng critical section với append. Nếu cấp sequence bên ngoài lock, hai writer có thể cùng tạo một sequence.

## 12. Lấy exclusive lock giữa các process

Một JVM lock chỉ phối hợp thread trong cùng process. Để bài tập có một writer process duy nhất, mở file kv.lock và lấy exclusive FileLock trong toàn bộ thời gian store hoạt động.

~~~java
final class StoreProcessLock implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    StoreProcessLock(Path lockPath) throws IOException {
        this.channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE
        );

        FileLock acquired;
        try {
            acquired = channel.tryLock();
        } catch (OverlappingFileLockException ex) {
            channel.close();
            throw new IOException("Store đang được mở trong JVM này", ex);
        } catch (IOException | RuntimeException ex) {
            try {
                channel.close();
            } catch (IOException closeError) {
                ex.addSuppressed(closeError);
            }
            throw ex;
        }

        if (acquired == null) {
            channel.close();
            throw new IOException("Store đang được process khác sử dụng");
        }
        this.lock = acquired;
    }

    @Override
    public void close() throws IOException {
        try {
            lock.release();
        } finally {
            channel.close();
        }
    }
}
~~~

FileLock thường là advisory; process khác có thể bỏ qua protocol và sửa file trực tiếp. Bài tập yêu cầu mọi writer hợp tác dùng cùng lock file.

Trên network filesystem, semantics lock phụ thuộc provider và mount. Không suy ra rằng lock local hoạt động giống nhau trên mọi NFS/SMB hoặc storage gateway.

## 13. Đồng bộ thread trong cùng JVM

Ngoài process lock, store dùng ReentrantReadWriteLock hoặc một ReentrantLock để bảo vệ state:

- get lấy read lock.
- put/delete lấy write lock.
- Recovery chạy trước khi store được publish cho application.
- close lấy write lock, đánh dấu CLOSED rồi đóng channel và process lock.

Một writer lock duy nhất làm đơn giản thứ tự:
1. Kiểm tra state OPEN.
2. Kiểm tra key và value.
3. Tính sequence tiếp theo.
4. Encode frame.
5. Append và force journal.
6. Cập nhật MemoryIndex.
7. Cập nhật lastSequence.
8. Nhả lock.

Không giữ reference tới mutable map để caller tự sửa. Không trả collection nội bộ của index.

## 14. Append frame bằng FileChannel

Mở journal với CREATE, READ và WRITE. Khi append, đặt channel position ở cuối file bên trong writer lock.

~~~java
static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written < 0) {
            throw new EOFException("Không thể hoàn tất append");
        }
        if (written == 0) {
            throw new IOException("Append không tiến triển");
        }
    }
}

static void readFullyAt(
        FileChannel channel,
        ByteBuffer buffer,
        long position) throws IOException {
    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);
        if (read < 0) {
            throw new EOFException("EOF trước khi đọc đủ frame");
        }
        if (read == 0) {
            throw new IOException("Positional read không tiến triển");
        }
        position += read;
    }
}

static void appendFrame(FileChannel channel, byte[] frame)
        throws IOException {
    channel.position(channel.size());
    writeFully(channel, ByteBuffer.wrap(frame));
}
~~~

Không dùng hai writer channel cùng append mà không có lock chung. Việc mỗi writer tự đọc size rồi đặt position có thể khiến chúng ghi chồng hoặc xen kẽ.

Một write có thể chỉ ghi một phần buffer. Vì vậy phải lặp tới khi ByteBuffer hết. Nếu process crash giữa frame, recovery sẽ nhận diện phần đuôi chưa hoàn chỉnh.

## 15. Force và durability

Sau append, dùng:

~~~java
channel.force(true);
~~~

force(true) yêu cầu cập nhật nội dung và metadata file tới storage theo semantics của provider. Với file append, metadata kích thước file cũng quan trọng.

Đây là mức durability của bài thực hành: mỗi put/delete chỉ trả thành công sau khi append hoàn tất và force trả về thành công.

Cần hiểu giới hạn:
- Java API không thể bảo đảm mọi controller, thiết bị và filesystem đều thực hiện đúng kỳ vọng khi mất điện.
- Đồng bộ directory entry sau tạo/rename phụ thuộc nền tảng và provider.
- force(true) trên journal không tự đồng bộ mọi file khác trong transaction nhiều file.
- Nếu force lỗi sau khi bytes đã được ghi, không thể luôn biết operation có tồn tại bền vững hay không.

Khi write hoặc force ném IOException, đánh dấu store FAILED. Không tiếp tục dùng index cũ để nhận write mới; đóng/reopen và recovery để xác định record cuối đã commit.

## 16. Thứ tự append và cập nhật index

Thứ tự bắt buộc:

~~~text
Acquire write lock
       |
       v
Validate operation
       |
       v
Allocate next sequence
       |
       v
Encode complete frame
       |
       v
Append frame to journal
       |
       v
force(true)
       |
       v
Apply record to memory index
       |
       v
Update lastSequence
       |
       v
Return success
~~~

Nếu index được cập nhật trước khi force, GET có thể trả value mà journal chưa xác nhận bền vững. Nếu force thành công nhưng process crash trước index update, index mất khi process dừng và recovery sẽ replay record mới.

Không cập nhật index khi encode hoặc append thất bại. Nếu force trả lỗi, coi kết quả commit là không rõ và chuyển FAILED.

## 17. Recovery đọc journal từ đầu

Khi mở store:
1. Lấy exclusive process lock.
2. Mở journal.
3. Đọc tuần tự prefix length.
4. Kiểm tra frame length nằm trong giới hạn.
5. Đọc đúng frame bytes.
6. Decode và xác minh CRC.
7. Kiểm tra sequence kế tiếp.
8. Apply record vào index tạm.
9. Lưu offset cuối cùng của frame hợp lệ.
10. Sau khi scan hoàn tất, publish index và sequence.

Recovery không nên dùng Files.readAllBytes cho journal lớn. Dùng FileChannel và positional read theo offset để chỉ giữ một frame trong bộ nhớ.

## 18. Phân biệt tail bị truncate và corruption

Đây là quy tắc quan trọng của bài tập:

| Tình huống | Cách xử lý |
|---|---|
| EOF trước khi đọc đủ 8 byte length-complement prefix cuối | Tail chưa hoàn chỉnh; truncate về offset record cuối hợp lệ |
| Prefix đầy đủ, length hợp lệ nhưng file không còn đủ frame bytes | Tail bị truncate; truncate về offset record cuối hợp lệ |
| Frame đầy đủ nhưng CRC sai | Corruption; fail closed |
| Magic/version/operation sai trong frame đầy đủ | Corruption hoặc format không hỗ trợ; fail closed |
| Sequence lặp, nhảy hoặc lùi | Journal consistency error; fail closed |
| Length âm, quá nhỏ hoặc vượt max | Header corruption; fail closed |

Chỉ cắt phần đuôi khi có bằng chứng frame cuối chưa hoàn chỉnh. Không quét tìm magic tiếp theo rồi bỏ qua một record hỏng ở giữa, vì làm vậy có thể âm thầm bỏ mất operation đã commit.

Khi truncate tail, thực hiện dưới exclusive process lock, gọi channel.truncate(lastGoodOffset), force theo policy, rồi đặt channel position về cuối file.

## 19. Skeleton recovery với positional read

Đoạn sau minh họa thuật toán; readFullyAt được định nghĩa ở phần FileChannel, còn MemoryIndex.apply áp dụng operation vào index tạm:

~~~java
long recover(FileChannel channel, MemoryIndex index)
        throws IOException {
    long size = channel.size();
    long position = 0;
    long lastGoodOffset = 0;
    long lastSequence = 0;

    while (position < size) {
        long remaining = size - position;

        final int prefixBytes = Integer.BYTES * 2;
        if (remaining < prefixBytes) {
            break; // prefix cuối chưa đủ
        }

        ByteBuffer lengthBuffer = ByteBuffer.allocate(prefixBytes);
        readFullyAt(channel, lengthBuffer, position);
        lengthBuffer.flip();
        int frameLength = lengthBuffer.getInt();
        int lengthComplement = lengthBuffer.getInt();

        if (lengthComplement != ~frameLength) {
            throw new IOException("Length prefix bị hỏng tại " + position);
        }

        if (frameLength < MIN_FRAME_BYTES
                || frameLength > MAX_FRAME_BYTES) {
            throw new IOException("Frame length corruption tại " + position);
        }

        long totalLength = prefixBytes + (long) frameLength;
        if (remaining < totalLength) {
            break; // frame cuối bị truncate
        }

        byte[] frame = new byte[frameLength];
        readFullyAt(
            channel,
            ByteBuffer.wrap(frame),
            position + prefixBytes
        );

        JournalRecord record = JournalCodec.decode(frame);
        long expectedSequence = Math.incrementExact(lastSequence);
        if (record.sequence() != expectedSequence) {
            throw new IOException("Sequence không liên tục");
        }

        index.apply(record);
        lastSequence = record.sequence();
        position += totalLength;
        lastGoodOffset = position;
    }

    if (lastGoodOffset < size) {
        channel.truncate(lastGoodOffset);
        channel.force(true);
    }

    channel.position(channel.size());
    return lastSequence;
}
~~~

Trong triển khai hoàn chỉnh:
- MIN_FRAME_BYTES phải khớp kích thước header tối thiểu và CRC.
- readFullyAt phải lặp positional read cho tới khi buffer đầy hoặc EOF.
- readFullyAt phải báo lỗi nếu positional read không tiến triển; không lặp vô hạn khi nhận 0 byte.
- Prefix length-complement chỉ phát hiện lỗi đơn lẻ phổ biến; nếu cần bảo vệ mạnh hơn, đưa prefix vào checksum hoặc thêm header checksum riêng.
- Nếu EOF xảy ra sau khi đã xác định frame đầy đủ theo channel.size(), đó là lỗi I/O hoặc thay đổi file ngoài protocol, không tự coi là tail hợp lệ.
- Math.incrementExact overflow cần được chuyển thành corruption/sequence exhaustion error.
- Chỉ publish index sau khi toàn bộ recovery thành công.

## 20. Không publish index một phần khi recovery thất bại

Dùng một MemoryIndex tạm trong startup:

~~~text
Journal on disk
      |
      v
Recovery scanner
      |
      v
Temporary MemoryIndex
      |
      v
Validate all records
      |
      v
Publish store as READY
~~~

Nếu frame giữa journal có CRC sai, sequence sai hoặc version không hỗ trợ, recovery phải dừng. Không đưa index tạm vào application.

Có thể chuyển file lỗi sang quarantine hoặc chạy repair bằng công cụ chuyên dụng, nhưng phải có quyết định vận hành rõ. Không tự động xóa journal rồi tạo store trống.

## 21. State machine của store

Store cần có lifecycle:

~~~text
NEW -> RECOVERING -> OPEN
                       |
                       +----> FAILED
                       |
                       +----> CLOSED
~~~

- NEW: object vừa tạo, chưa nhận operation.
- RECOVERING: đang lấy lock và replay journal.
- OPEN: có thể nhận request.
- FAILED: lỗi I/O/commit không rõ; từ chối operation.
- CLOSED: đã đóng tài nguyên; không thể dùng lại.

Ví dụ:

~~~java
enum StoreState {
    NEW, RECOVERING, OPEN, FAILED, CLOSED
}
~~~

Mọi public method kiểm tra state bên trong lock. Khi close, nhả process lock và đóng channel theo thứ tự an toàn. Nếu close gặp lỗi, vẫn phải cố gắng giải phóng các tài nguyên còn lại và giữ cause.

Không tự chuyển FAILED về OPEN chỉ bằng cách reset biến. Cần đóng và mở lại để recovery từ file.

## 22. Xử lý PUT

PUT trong critical section:
1. Kiểm tra key/value không null và giới hạn byte.
2. Kiểm tra state OPEN.
3. Tính sequence tiếp theo.
4. Tạo JournalRecord(PUT).
5. Encode frame.
6. Append và force.
7. Cập nhật index key -> value.
8. Cập nhật lastSequence.

Nếu key đã tồn tại, PUT tạo record mới thay giá trị hiện hành. Journal giữ lịch sử các lần PUT cho tới compaction.

Có thể thêm return value là previous value nếu use case cần, nhưng phải lấy previous value trước append trong cùng lock.

## 23. Xử lý DELETE và tombstone

DELETE:
1. Kiểm tra key.
2. Lấy write lock.
3. Kiểm tra state.
4. Nếu key không tồn tại, trả false theo contract bài tập.
5. Tạo record DELETE với sequence tiếp theo.
6. Append và force.
7. Xóa key khỏi index.
8. Cập nhật lastSequence.
9. Trả true.

Tombstone là record DELETE trong journal. Không xóa record PUT cũ khỏi journal khi delete. Khi recovery replay từ đầu, DELETE sẽ loại key khỏi map.

Nếu sau này có snapshot hoặc backup, cần giữ deletion semantics để restore snapshot cũ không làm sống lại key đã xóa.

## 24. GET và visibility

GET lấy read lock:
1. Kiểm tra state OPEN.
2. Tra key trong index.
3. Trả Optional value.
4. Nhả lock.

Writer giữ write lock từ trước append tới sau khi index được cập nhật. Vì vậy reader trong cùng JVM không thể nhìn thấy khoảng giữa journal commit và index publication.

GET không cần đọc lại toàn journal. Nếu index chỉ lưu location thay vì value, GET sẽ đọc frame hoặc value từ file theo offset và xác minh metadata tương ứng.

Không trả mutable object hoặc mảng byte nội bộ. Với String, tính bất biến giúp đơn giản hóa.

## 25. Cấu trúc lớp FileKeyValueStore

Một cấu trúc tham khảo:

~~~java
final class FileKeyValueStore implements KeyValueStore {
    private final Path root;
    private final Path journalPath;
    private final StoreProcessLock processLock;
    private final FileChannel journal;
    private final ReentrantReadWriteLock gate =
        new ReentrantReadWriteLock();

    private final MemoryIndex index = new MemoryIndex();

    private StoreState state = StoreState.NEW;
    private long lastSequence;

    // open/recover, get, put, delete, close
}
~~~

Constructor không nên mở tài nguyên rồi để object ở trạng thái nửa khởi tạo. Có thể dùng static factory open(root) để:
- Validate root.
- Lấy process lock.
- Mở journal.
- Recovery.
- Chỉ trả object sau khi state OPEN.

Nếu một bước thất bại, factory phải đóng mọi resource đã mở trước đó.

## 26. Khởi tạo store an toàn

Factory open có thể thực hiện:

~~~text
Validate configured root
        |
        v
Acquire kv.lock exclusive
        |
        v
Open kv.journal
        |
        v
Recover trailing partial frame
        |
        v
Replay and validate all records
        |
        v
Publish index + lastSequence
        |
        v
Set state OPEN
~~~

Không tạo một journal mới nếu đường dẫn đang được cấu hình nhưng volume dự kiến chưa mount. Bài thực hành local có thể tạo file nếu root test đã được tạo rõ ràng. Production cần marker/store identity để tránh mở nhầm thư mục trống.

## 27. Bảo vệ path và data root

- Nhận root từ cấu hình tường minh.
- Chuẩn hóa path và xác minh nó là directory.
- Không nhận raw file path từ API caller.
- Tạo journal và lock file bên trong root đã xác minh.
- Cấp quyền chỉ cho service account cần thiết.
- Không follow symlink không tin cậy khi xác minh root và file metadata.
- Không xóa lock file khi store đang mở.
- Không cho external process sửa journal trực tiếp.

Không xem Base64 key hoặc storage filename là security boundary. Authorization phải được kiểm tra ở application layer.

## 28. Giới hạn bộ nhớ

Bản đơn giản giữ toàn bộ key và value trong RAM. Tổng bộ nhớ tăng theo tổng kích thước value hiện hành cộng overhead map/string/object.

Cần giới hạn:
- Key bytes.
- Value bytes.
- Tổng số key.
- Tổng logical bytes trong index.
- Journal growth.
- Số lượng record replay khi startup.

Nếu vượt giới hạn, từ chối write với capacity error rõ ràng. Không để OutOfMemoryError trở thành cơ chế backpressure.

Khi dữ liệu lớn hơn RAM:
- Index chỉ giữ key -> offset/length.
- Value được đọc lazy từ journal segment.
- Dùng snapshot để giảm số record cần replay.
- Dùng segment rotation và compaction.
- Cân nhắc embedded database nếu query và transaction phức tạp hơn.

## 29. Journal tăng vô hạn: hướng mở rộng snapshot và compaction

Append-only log dễ recovery nhưng file tăng mãi. Mở rộng có thể:
1. Tạo snapshot chứa toàn bộ key-value hiện hành tại sequence S.
2. Ghi snapshot vào file tạm.
3. Force snapshot và publish manifest.
4. Giữ journal record có sequence lớn hơn S.
5. Sau khi manifest mới commit, retire segment cũ theo retention protocol.

Snapshot cần chứa:
- Store ID.
- Format version.
- Snapshot sequence/high-water mark.
- Số entry.
- Checksum/digest.
- Dữ liệu key-value.

Không xóa journal cũ trước khi snapshot và manifest mới được commit, xác minh và có thể recovery. Đây là phần nâng cao, không bắt buộc cho phiên bản bài tập đầu tiên.

## 30. Error model

Phân biệt các lỗi:

| Lỗi | Ý nghĩa | Xử lý |
|---|---|---|
| Key/value invalid | Input không hợp lệ | Từ chối trước append |
| Store locked | Process khác đang sở hữu writer lock | Không mở writer thứ hai |
| Disk full | Không đủ dung lượng append | FAILED, cảnh báo capacity |
| Permission denied | Service account thiếu quyền | Sửa ACL/mount |
| Tail truncated | Record cuối ghi dở | Truncate về last good offset |
| CRC mismatch | Corruption của frame hoàn chỉnh | Fail closed, điều tra |
| Unsupported version | Reader không hiểu format | Nâng cấp/migration |
| Sequence gap | Journal không nhất quán | Fail closed |
| Force error | Commit outcome không rõ | FAILED, reopen/recovery |
| Closed | Store đã đóng | Từ chối operation |

Không chuyển corruption thành empty store. Không retry mù quáng một PUT sau force error vì operation đầu có thể đã được ghi và force một phần hoặc toàn bộ.

## 31. Kiểm thử codec

Unit test:
- Encode/decode PUT.
- Encode/decode DELETE.
- Key Unicode.
- Value Unicode và value rỗng.
- Key đúng max và vượt max.
- Value đúng max và vượt max.
- Magic sai.
- Version không hỗ trợ.
- Operation code lạ.
- Length âm/quá lớn.
- UTF-8 malformed.
- CRC sai.
- Byte dư.
- Frame truncate.

Kiểm tra round-trip:

~~~java
@Test
void putRecordRoundTrips() throws Exception {
    JournalRecord original = new JournalRecord(
        1L,
        Operation.PUT,
        "customer:100",
        "{\"name\":\"An\"}"
    );

    byte[] encoded = JournalCodec.encode(original);
    int frameLength = ByteBuffer.wrap(encoded).getInt();
    int lengthComplement = ByteBuffer.wrap(
        encoded, Integer.BYTES, Integer.BYTES
    ).getInt();
    assertEquals(~frameLength, lengthComplement);
    byte[] frame = Arrays.copyOfRange(
        encoded, Integer.BYTES * 2, Integer.BYTES * 2 + frameLength
    );

    assertEquals(original, JournalCodec.decode(frame));
}
~~~

Golden fixture nên được review độc lập với encoder hiện tại để tránh lỗi đối xứng encoder/decoder.

## 32. Kiểm thử repository và restart

Integration test trên thư mục tạm:
1. Open store.
2. PUT nhiều key.
3. Update một key.
4. DELETE một key.
5. Đóng store.
6. Mở store mới trên cùng root.
7. GET tất cả key.
8. So sánh kết quả với model mong đợi.
9. Kiểm tra lastSequence.

Không giữ hai FileKeyValueStore writer cùng lúc trên cùng root. Test process lock bằng cách thử mở store thứ hai khi store đầu vẫn giữ lock và xác minh lần mở thứ hai thất bại.

## 33. Kiểm thử crash và tail recovery

Tạo journal có:
- Nhiều frame hợp lệ.
- Một frame cuối bị cắt sau một phần prefix.
- Một frame cuối có prefix đầy đủ nhưng payload chưa đủ.
- Một prefix có length và complement không khớp.
- Một frame hoàn chỉnh có CRC sai ở giữa.
- Sequence bị lặp hoặc nhảy.

Kỳ vọng:
- Hai trường hợp tail chưa hoàn chỉnh được truncate về last good offset.
- Prefix có đủ hai trường nhưng complement không khớp làm recovery fail closed.
- CRC sai trong frame hoàn chỉnh làm recovery fail.
- Sequence không liên tục làm recovery fail.
- Index sau recovery chỉ chứa operation đã commit và hợp lệ.
- Journal sau truncate có kích thước đúng last good offset.

Có thể thêm fault injection sau append, sau force và trước index update. Để mô phỏng process crash thực tế, dùng process test riêng hoặc kết thúc JVM con; tạo exception rồi tiếp tục dùng object cũ không tương đương crash.

## 34. Kiểm thử concurrency

Trong cùng JVM:
- Nhiều thread PUT các key khác nhau.
- Nhiều thread update cùng key.
- GET đồng thời với PUT/DELETE.
- Kiểm tra sequence không trùng và tăng liên tục.
- Reopen và replay journal để so sánh index cuối.
- Xác minh không có frame bị xen kẽ.

Giữa các process:
- Process A mở store và giữ lock.
- Process B thử mở cùng root.
- B phải nhận lock failure.
- Khi A close, B có thể mở và recovery bình thường.

Không dùng Thread.sleep để giả định thứ tự. Dùng CountDownLatch, CyclicBarrier hoặc test coordination rõ ràng.

## 35. Kiểm thử disk full và lỗi I/O

Không làm đầy ổ production để test. Dùng volume test có quota hoặc fault-injecting channel/writer.

Kiểm tra:
- Write lỗi trước khi append không thay index.
- Partial append khiến store FAILED.
- Force error khiến store FAILED.
- Không nhận write tiếp theo khi FAILED.
- Reopen chạy recovery và xác định record cuối.
- Không trả success nếu durability step chưa hoàn tất.

Ghi nhận commit outcome unknown như một trạng thái vận hành cần recovery. Caller không được tự tạo operation ID mới và retry nếu chưa xác định kết quả operation cũ.

## 36. Đề xuất cấu trúc source code

Một project có thể tổ chức:

~~~text
src/main/java/
  kv/
    KeyValueStore.java
    FileKeyValueStore.java
    MemoryIndex.java
    StoreState.java
    StoreException.java
  journal/
    JournalRecord.java
    Operation.java
    JournalCodec.java
    AppendOnlyJournal.java
    StoreProcessLock.java
  recovery/
    JournalRecovery.java

src/test/java/
  kv/
    FileKeyValueStoreTest.java
    StoreProcessLockTest.java
  journal/
    JournalCodecTest.java
    JournalRecoveryTest.java
  support/
    JournalFixture.java
~~~

Tách package theo trách nhiệm giúp codec, journal và repository được kiểm thử độc lập. Không để codec phụ thuộc FileKeyValueStore hoặc ngược lại.

## 37. Trình tự triển khai bài thực hành

| Bước | Công việc | Kết quả cần có |
|---|---|---|
| 1 | Định nghĩa key/value và API | KeyValueStore contract |
| 2 | Định nghĩa JournalRecord và operation code | Record model bất biến |
| 3 | Viết JournalCodec | Frame có length, version và CRC |
| 4 | Viết StoreProcessLock | Một writer process |
| 5 | Viết AppendOnlyJournal | Append và force |
| 6 | Viết Recovery | Replay và truncate tail dở |
| 7 | Viết MemoryIndex | Lookup key-value |
| 8 | Tích hợp FileKeyValueStore | PUT/GET/DELETE |
| 9 | Thêm state machine và error mapping | FAILED/CLOSED rõ ràng |
| 10 | Viết test codec/recovery/concurrency | Bằng chứng hành vi |

Làm từng bước và giữ test cho lớp vừa hoàn thành. Không bắt đầu với compaction hoặc distributed writer trước khi append/recovery cơ bản đúng.

## 38. Tiêu chí hoàn thành

Bài thực hành được coi là đạt khi:

- PUT ghi được frame hợp lệ vào cuối journal.
- GET đọc được giá trị từ index RAM.
- DELETE append tombstone và làm key biến mất khỏi GET.
- Restart dựng lại đúng state từ journal.
- Sequence tăng liên tục.
- CRC và format header được kiểm tra.
- Tail partial được truncate về record hợp lệ cuối.
- Corruption ở frame hoàn chỉnh làm recovery fail.
- Writer thứ hai không thể mở cùng store.
- Concurrent thread không tạo record xen kẽ.
- Index chỉ được cập nhật sau khi force thành công.
- Store FAILED không tiếp tục nhận write.
- close giải phóng channel và process lock.
- Không dùng toàn bộ journal trong RAM để recovery.

## 39. Những nguyên tắc cần giữ trong mã nguồn

- Journal đã commit là nguồn sự thật; index RAM có thể rebuild.
- Append operation mới thay vì sửa record cũ.
- Dùng frame length, magic, version và CRC.
- Giới hạn kích thước trước khi cấp phát.
- Chỉ định UTF-8 và byte order.
- Sequence được cấp bên trong writer critical section.
- Tuần tự hóa thread và process writer.
- Append rồi force trước khi cập nhật index.
- Phân biệt tail chưa hoàn chỉnh với corruption của frame hoàn chỉnh.
- Không bỏ qua corruption ở giữa journal.
- Build index tạm và publish sau khi recovery thành công.
- Chuyển FAILED khi commit outcome không rõ.
- Không retry write mơ hồ nếu thiếu idempotency protocol.
- Đóng channel và lock đúng lifecycle.
- Kiểm thử restart, process lock, concurrency và crash trên filesystem phù hợp.
- Lập kế hoạch snapshot/compaction trước khi journal tăng quá lớn.

Kho khóa giá trị trong bài thực hành dùng journal nối tiếp làm nguồn dữ liệu chuẩn và index RAM để tra cứu nhanh. Mỗi operation được đóng khung, đánh sequence và kiểm tra checksum; writer append rồi force trước khi cập nhật index. Khi restart, recovery xác minh journal từ đầu, chỉ loại phần đuôi ghi dở theo quy tắc rõ ràng và dựng lại index trước khi store nhận request. Đây là nền tảng để mở rộng sang snapshot, compaction, transaction và kiểm thử độ bền vững ở quy mô lớn hơn.

