# Sử dụng MappedByteBuffer để truy cập dữ liệu

Khi cần đọc dữ liệu nhị phân ở nhiều vị trí trong một tệp, ứng dụng Java có thể dùng `FileChannel.map()` để ánh xạ một vùng tệp vào không gian địa chỉ của tiến trình. Kết quả là một `MappedByteBuffer`, cho phép đọc byte và các kiểu dữ liệu nguyên thủy bằng những thao tác tương tự `ByteBuffer`. Hệ điều hành nạp các trang dữ liệu khi chúng được truy cập; ứng dụng không cần tự viết vòng lặp đọc từng khối chỉ để truy cập một offset.

Memory mapping hữu ích cho index lớn, bảng tra cứu cố định, file dữ liệu có record định vị được bằng offset và workload đọc ngẫu nhiên. Nó không tự tạo transaction, không bảo đảm một lần ghi nhiều field là nguyên tử, và không thay thế kiểm tra checksum, khóa hay quy trình recovery. Cần hiểu rõ mode ánh xạ, vòng đời mapping, giới hạn kích thước, đồng bộ dữ liệu và hành vi khi file bị thay đổi trong lúc đang map.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ chính dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích memory mapping và vai trò của `MappedByteBuffer`.
- Chọn `READ_ONLY`, `READ_WRITE` hoặc `PRIVATE` đúng mục đích.
- Ánh xạ toàn bộ tệp nhỏ hoặc một vùng tệp theo offset.
- Đọc header và record bằng absolute access, byte order tường minh.
- Kiểm tra kích thước, offset và giới hạn trước khi map.
- Cập nhật vùng dữ liệu được map và gọi `force()` đúng lúc.
- Phân biệt visibility, durability và atomicity.
- Phối hợp reader/writer bằng immutable generation và file lock.
- Xử lý giới hạn 2 GB, memory pressure và vòng đời mapping.
- Kiểm thử dữ liệu hỏng, crash và truy cập đồng thời.

## 1. Memory mapping là gì?

Với cách đọc thông thường, ứng dụng yêu cầu hệ điều hành đọc các byte vào buffer do ứng dụng quản lý. Với memory mapping, ứng dụng ánh xạ một vùng của tệp vào không gian địa chỉ ảo. Khi code truy cập một vị trí trong buffer, hệ điều hành xử lý page fault nếu trang tương ứng chưa ở bộ nhớ và nạp dữ liệu cần thiết.

~~~text
Java application
      |
      | FileChannel.map(position, size)
      v
MappedByteBuffer
      |
      | get(index), getLong(offset), ...
      v
Virtual address space của process
      |
      | page fault / page cache
      v
File system và storage device
~~~

Mapping không có nghĩa toàn bộ file lập tức được đọc vào RAM. Các trang thường được nạp theo nhu cầu và có thể bị hệ điều hành đẩy khỏi bộ nhớ. Mapping cũng không biến file thành một object Java có thể truy cập không giới hạn: buffer vẫn có capacity và index hữu hạn, còn mỗi lần truy cập có chi phí page fault, page cache và I/O riêng.

### Khi nào mapping hữu ích?

- Đọc ngẫu nhiên nhiều record theo offset.
- Tra cứu index hoặc bảng ánh xạ có layout nhị phân ổn định.
- Nhiều thành phần cần truy cập cùng một vùng file mà không muốn tự quản lý buffer đọc lặp lại.
- Đọc file lớn theo cửa sổ, trong đó mỗi cửa sổ vừa giới hạn buffer.
- Truy cập dữ liệu read-mostly, ít thay đổi trong thời gian reader hoạt động.

### Khi nào không nên chọn mapping?

- File rất nhỏ và chỉ đọc tuần tự một lần; buffered stream có thể đơn giản hơn.
- Dữ liệu cần transaction nhiều tệp hoặc cập nhật có rollback.
- File thường xuyên resize, truncate hoặc thay thế trong khi reader đang dùng.
- Ứng dụng cần giải phóng mapping ngay tại một thời điểm xác định nhưng vẫn dùng API Java 11.
- Workload ghi nhỏ, ngẫu nhiên và cần đồng bộ/khóa phức tạp; lợi ích mapping có thể không bù được chi phí quản lý.

Không có quy tắc rằng memory mapping luôn nhanh hơn I/O thông thường. Hãy benchmark với kích thước file, mẫu truy cập, filesystem, OS và concurrency thực tế.

## 2. Các mode ánh xạ

`FileChannel.map()` nhận một `MapMode`:

| Mode | Đọc | Ghi qua buffer | Thay đổi file gốc |
|---|---|---|---|
| `READ_ONLY` | Có | Không; thao tác put ném `ReadOnlyBufferException` | Không. |
| `READ_WRITE` | Có | Có | Thay đổi được ghi vào file theo cơ chế mapping; dùng `force()` để yêu cầu đồng bộ. |
| `PRIVATE` | Có | Có | Ghi theo copy-on-write, thay đổi của buffer không được ghi vào file gốc. |

Chọn mode theo quyền sở hữu dữ liệu:

- Dùng `READ_ONLY` cho reader, parser, index scan và validation.
- Dùng `READ_WRITE` khi ứng dụng thực sự cần sửa vùng file tại chỗ và đã có giao thức đồng bộ/khóa.
- Dùng `PRIVATE` khi cần thay đổi bản nhìn riêng trong bộ nhớ, chẳng hạn thử biến đổi hoặc phân tích mà không ghi lại file.

`PRIVATE` không phải cơ chế transaction hay rollback bền vững. Nó chỉ tạo các thay đổi riêng tư của mapping; khi mapping kết thúc, các thay đổi đó không trở thành nội dung file.

## 3. Ánh xạ một tệp chỉ đọc

Ví dụ sau mở file chỉ đọc, xử lý file rỗng riêng và từ chối kích thước vượt giới hạn của `MappedByteBuffer` trong Java 11:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void inspectMappedFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (size == 0) {
            System.out.println("File is empty");
            return;
        }
        if (size > Integer.MAX_VALUE) {
            throw new IOException(
                    "Use windowed mapping for files larger than 2 GB");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size);
        mapped.order(ByteOrder.BIG_ENDIAN);

        byte firstByte = mapped.get(0);
        int firstUnsigned = Byte.toUnsignedInt(firstByte);
        System.out.println("First byte = " + firstUnsigned);
    }
}
~~~

`FileChannel.map()` nhận offset và size kiểu long, nhưng kết quả trong Java 11 là `MappedByteBuffer` có capacity kiểu int. Vì vậy, không thể dùng một mapping duy nhất để đại diện tùy ý một file lớn hơn giới hạn của `ByteBuffer`. Phần sau trình bày cách ánh xạ theo cửa sổ.

Đóng `FileChannel` không đồng nghĩa mapping được unmap ngay. Mapping có vòng đời riêng và thường được giải phóng khi buffer không còn được tham chiếu và cleaner xử lý. Vì vậy, ví dụ trên chỉ đóng channel; không được hiểu rằng vùng ánh xạ chắc chắn đã được giải phóng ngay khi rời khỏi try-with-resources.

## 4. Kiểm tra header trước khi đọc record

Không nên truy cập payload ngay khi map thành công. Tệp vẫn là dữ liệu đầu vào có thể bị hỏng hoặc được tạo bởi phiên bản khác. Hãy xác minh:

1. Kích thước tệp đủ chứa header tối thiểu.
2. Magic bytes đúng loại file.
3. Format major/minor được reader hỗ trợ.
4. Header length nằm trong giới hạn.
5. Checksum header hợp lệ.
6. Byte order, flags và record framing được hiểu.
7. Generation trong header khớp manifest hoặc snapshot đang mở.

Ví dụ layout header 32 byte:

| Offset | Size | Trường |
|---:|---:|---|
| 0 | 8 | Magic ASCII. |
| 8 | 2 | Format major. |
| 10 | 2 | Format minor. |
| 12 | 4 | Header length. |
| 16 | 8 | Generation. |
| 24 | 4 | Record count. |
| 28 | 4 | CRC32C của 28 byte trước. |

Đây là layout minh họa. Format thực tế cần định nghĩa unsigned/signed, endian, checksum range và quy tắc extension ngay từ đầu.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.zip.CRC32C;

final class MappedHeader {
    static final int SIZE = 32;
    static final byte[] MAGIC =
            "ORDIDX01".getBytes(StandardCharsets.US_ASCII);

    final int major;
    final int minor;
    final int headerLength;
    final long generation;
    final long recordCount;

    MappedHeader(int major, int minor, int headerLength,
                 long generation, long recordCount) {
        this.major = major;
        this.minor = minor;
        this.headerLength = headerLength;
        this.generation = generation;
        this.recordCount = recordCount;
    }
}

MappedHeader readMappedHeader(FileChannel channel) throws IOException {
    long size = channel.size();
    if (size < MappedHeader.SIZE) {
        throw new IOException("Truncated header");
    }

    MappedByteBuffer header = channel.map(
            FileChannel.MapMode.READ_ONLY, 0, MappedHeader.SIZE);
    header.order(ByteOrder.BIG_ENDIAN);

    byte[] magic = new byte[MappedHeader.MAGIC.length];
    ByteBuffer magicView = header.duplicate();
    magicView.position(0);
    magicView.get(magic);
    if (!Arrays.equals(magic, MappedHeader.MAGIC)) {
        throw new IOException("Invalid file magic");
    }

    int major = Short.toUnsignedInt(header.getShort(8));
    int minor = Short.toUnsignedInt(header.getShort(10));
    long headerLengthValue = Integer.toUnsignedLong(header.getInt(12));
    long generation = header.getLong(16);
    long recordCount = Integer.toUnsignedLong(header.getInt(24));
    long expectedCrc = Integer.toUnsignedLong(header.getInt(28));

    if (headerLengthValue != MappedHeader.SIZE) {
        throw new IOException("Unsupported header length");
    }
    if (generation < 0) {
        throw new IOException("Invalid generation");
    }

    byte[] checked = new byte[28];
    ByteBuffer checkedView = header.duplicate();
    checkedView.position(0);
    checkedView.limit(checked.length);
    checkedView.get(checked);
    CRC32C crc = new CRC32C();
    crc.update(checked, 0, checked.length);
    if (crc.getValue() != expectedCrc) {
        throw new IOException("Header CRC32C mismatch");
    }

    if (major != 1 || minor > 0) {
        throw new IOException("Unsupported file format version");
    }

    return new MappedHeader(major, minor,
            Math.toIntExact(headerLengthValue), generation, recordCount);
}
~~~

Ví dụ cố ý dùng header length cố định để tập trung vào cách đọc mapping. Nếu format hỗ trợ extension, cần map prefix cố định trước, kiểm tra header length, rồi map/đọc phần mở rộng với giới hạn tối đa. Không cấp phát hoặc map một vùng lớn chỉ dựa trên length chưa được xác minh.

## 5. Truy cập record theo offset

Một ưu điểm của mapping là có thể nhảy trực tiếp đến record nếu format cho phép tính offset. Giả sử file có header 32 byte và record cố định 32 byte:

~~~text
record:
  id        : 8 byte
  status    : 1 byte
  flags     : 1 byte
  reserved  : 6 byte
  amount    : 8 byte
  updatedAt : 8 byte
~~~

Offset record thứ n:

\[
offset(n) = HEADER\_SIZE + n \times RECORD\_SIZE
\]

Luôn kiểm tra overflow và giới hạn file trước khi map:

~~~java
long recordOffset(long index, long headerSize, long recordSize)
        throws IOException {
    if (index < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IOException("Invalid record coordinates");
    }
    try {
        return Math.addExact(headerSize,
                Math.multiplyExact(index, recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }
}

void readOrder(FileChannel channel, long index) throws IOException {
    long offset = recordOffset(index, 32, 32);
    long end;
    try {
        end = Math.addExact(offset, 32);
    } catch (ArithmeticException overflow) {
        throw new IOException("Record end overflow", overflow);
    }
    if (end > channel.size()) {
        throw new IOException("Record is outside the file");
    }

    MappedByteBuffer record = channel.map(
            FileChannel.MapMode.READ_ONLY, offset, 32);
    record.order(ByteOrder.BIG_ENDIAN);

    long id = record.getLong(0);
    byte status = record.get(8);
    long amountMinorUnits = record.getLong(16);
    long updatedAtEpochMillis = record.getLong(24);

    System.out.printf("id=%d status=%d amount=%d updatedAt=%d%n",
            id, Byte.toUnsignedInt(status),
            amountMinorUnits, updatedAtEpochMillis);
}
~~~

Absolute access như `getLong(offset)` và `get(offset)` không thay đổi position của buffer. Nó hữu ích khi nhiều đoạn code cần đọc field theo offset cố định. Tuy nhiên, `MappedByteBuffer`/`ByteBuffer` không phải cấu trúc thread-safe; absolute access không tự cung cấp khóa, atomicity hay memory ordering cho nhiều writer.

Nếu record có chiều dài thay đổi, không nhân index với record size. Hãy đọc offset từ index đã xác minh hoặc duyệt record framing theo length prefix. Kiểm tra offset và record length trước khi map vùng record.

## 6. Ánh xạ một vùng tệp thay vì toàn bộ tệp

`map(mode, position, size)` ánh xạ một vùng bắt đầu tại byte `position` và dài `size`. Đây là cách phù hợp để đọc một record hoặc một partition nhỏ.

Quy trình:

1. Mở channel với quyền tương ứng.
2. Đọc file size.
3. Tính offset bằng phép toán có kiểm tra overflow.
4. Xác minh `position + size` không vượt file size.
5. Map đúng vùng cần thiết.
6. Đọc/ghi bằng offset tương đối trong buffer.
7. Giữ mapping trong phạm vi thao tác ngắn và không để file bị truncate trong lúc sử dụng.

Offset truyền cho API không cần tự căn chỉnh theo page size của hệ điều hành. Provider xử lý chi tiết căn chỉnh bên dưới. Ứng dụng vẫn phải tính đúng offset logic của record.

Mapping vùng nhỏ giảm footprint address space và tránh tạo một buffer khổng lồ. Tuy nhiên, tạo quá nhiều mapping nhỏ liên tục cũng có overhead và làm phức tạp vòng đời. Có thể gom các record lân cận thành một window để amortize chi phí map.

## 7. Đọc file lớn theo cửa sổ

Trong Java 11, capacity của một `ByteBuffer` là int. Vì vậy, với file lớn, chia file thành các cửa sổ có size nhỏ hơn giới hạn buffer:

~~~text
File: 12 GB
  window 0: [0, 256 MB)
  window 1: [256 MB, 512 MB)
  window 2: [512 MB, 768 MB)
  ...
  window N: vùng cuối cùng
~~~

Ví dụ đọc tuần tự theo cửa sổ 256 MiB:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void scanInWindows(Path path) throws IOException {
    final long windowSize = 256L * 1024 * 1024;

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long position = 0;

        while (position < fileSize) {
            long remaining = fileSize - position;
            long length = Math.min(windowSize, remaining);

            MappedByteBuffer window = channel.map(
                    FileChannel.MapMode.READ_ONLY, position, length);
            processWindow(window, position);

            position = Math.addExact(position, length);
        }
    }
}

void processWindow(MappedByteBuffer window, long fileOffset)
        throws IOException {
    // Parse các record hoàn chỉnh trong window.
    // Nếu record băng qua ranh giới window, giữ phần tail cần thiết
    // hoặc map một vùng lớn hơn cho record đó.
}
~~~

Đoạn code minh họa cách chia vùng, không tự xử lý record cắt ngang ranh giới. Parser production cần một trong các cách:

- Chọn window boundary trùng record boundary nếu có index offset.
- Giữ lại tail chưa đủ record và nối với byte từ window kế tiếp.
- Khi biết record length, map một vùng riêng cho record vượt ranh giới.
- Dùng format block/segment để record không vượt block boundary.

Không tăng `position` bằng phép cộng không kiểm tra; dùng `Math.addExact` hoặc chứng minh từ các giới hạn đã xác minh. Với file bị thay đổi kích thước trong lúc scan, snapshot consistency không còn được bảo đảm.

## 8. Đọc ngẫu nhiên và locality

Memory mapping phù hợp khi chương trình biết offset cần truy cập, nhưng hiệu năng phụ thuộc locality:

- Truy cập các record gần nhau có thể tái sử dụng cùng page.
- Nhảy ngẫu nhiên trên file lớn có thể gây nhiều page fault và I/O nhỏ.
- Scan tuần tự có thể tận dụng readahead của OS.
- Nhiều process truy cập cùng vùng có thể chia sẻ page cache của hệ điều hành, nhưng không nên suy ra mọi chi phí được chia sẻ miễn phí.
- Một mapping lớn không có nghĩa tất cả trang được pin trong RAM.

Thiết kế index nên nhóm các lookup có locality, tránh map/unmap quá thường xuyên và đo page fault, throughput, latency p95/p99 cùng memory pressure. Nếu dữ liệu chỉ được đọc tuần tự, buffered channel/stream có thể nhanh và dễ quản lý hơn.

## 9. Dùng READ_WRITE để cập nhật một record

Mapping writable cho phép sửa byte trong vùng được map. Ví dụ sau minh họa cập nhật status của một record cố định. Giả định:

- File đã được tạo và có kích thước đầy đủ.
- Record layout/version đã được kiểm tra.
- Mọi writer tuân theo cùng file lock protocol.
- Status byte không yêu cầu cập nhật nhiều field như một transaction.

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateStatus(Path path, long recordIndex, byte newStatus)
        throws IOException {
    final int headerSize = 32;
    final int recordSize = 32;
    final int statusOffset = 8;

    try (FileChannel channel = FileChannel.open(path,
            StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        long offset = recordOffset(recordIndex, headerSize, recordSize);
        long end;
        try {
            end = Math.addExact(offset, recordSize);
        } catch (ArithmeticException overflow) {
            throw new IOException("Record end overflow", overflow);
        }
        if (end > channel.size()) {
            throw new IOException("Record is outside the file");
        }

        try (FileLock ignored = channel.lock(offset, recordSize, false)) {
            MappedByteBuffer record = channel.map(
                    FileChannel.MapMode.READ_WRITE, offset, recordSize);
            record.order(ByteOrder.BIG_ENDIAN);

            validateRecordBeforeUpdate(record);
            record.put(statusOffset, newStatus);
            record.force();
        }
    }
}
~~~

`validateRecordBeforeUpdate` phải kiểm tra record type/schema, trạng thái hợp lệ và checksum theo format thực tế. Ví dụ minh họa cách map một record và yêu cầu đồng bộ; nó không tự làm cho việc thay đổi record trở thành atomic transaction.

Nếu record có CRC/checksum, phải tính lại checksum trên toàn bộ byte được bảo vệ. Khi crash giữa lúc ghi status và checksum, record có thể không hợp lệ. Để bảo vệ dữ liệu quan trọng, dùng WAL/undo record hoặc ghi một record/generation mới rồi công bố bằng pointer. Không dựa vào việc một byte thường được ghi nguyên tử trên một kiến trúc CPU nào đó như một bảo đảm portable cho filesystem.

## 10. READ_ONLY, READ_WRITE và PRIVATE trong thực tế

### READ_ONLY

- Reader không thể thay đổi file qua buffer.
- Phù hợp cho parser, scan và nhiều reader.
- File vẫn có thể bị một process khác sửa/truncate nếu protocol không ngăn; read-only mapping không tạo snapshot tự động.

### READ_WRITE

- Ghi qua buffer thay đổi vùng file được map.
- Cần `force()` để yêu cầu ghi các thay đổi của mapping xuống storage.
- Cần khóa và transaction protocol nếu có writer đồng thời hoặc record nhiều field.
- Không tự động đồng bộ các metadata khác như manifest, directory entry hay index liên quan.

### PRIVATE

- Ghi vào mapping tạo thay đổi copy-on-write riêng tư.
- File gốc không nhận những thay đổi này.
- Dùng cho thử nghiệm hoặc biến đổi tạm; không dùng để lưu kết quả bền vững.

Không chọn `PRIVATE` rồi mong `force()` ghi dữ liệu riêng tư về file. Không chọn `READ_WRITE` chỉ vì muốn tránh code ghi file; mode này tăng trách nhiệm về concurrency và durability.

## 11. force(): visibility và durability

Sau khi sửa một vùng `READ_WRITE`, gọi `MappedByteBuffer.force()` để yêu cầu đồng bộ các thay đổi của mapping xuống thiết bị lưu trữ theo hợp đồng của provider/OS.

~~~java
MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_WRITE, offset, length);

mapped.putLong(0, newValue);
mapped.force();
~~~

Phân biệt ba khái niệm:

| Khái niệm | Câu hỏi |
|---|---|
| Visibility | Reader khác có thể quan sát byte mới khi nào? |
| Durability | Thay đổi đã được yêu cầu đồng bộ xuống storage chưa? |
| Atomicity | Reader/crash có thể thấy một phần cập nhật hay không? |

`force()` liên quan đến durability của vùng mapping. Nó không tạo transaction, không bảo đảm một nhóm field được thay đổi nguyên tử và không đồng bộ các file liên quan. Visibility giữa các thread/process cần giao thức đồng bộ riêng; không suy ra từ lời gọi force.

Độ bền thực tế còn phụ thuộc filesystem, OS, thiết bị lưu trữ, controller và cấu hình cache. Với dữ liệu quan trọng, cần kiểm thử crash trên môi trường triển khai và thiết kế recovery từ journal/backup.

### force() và FileChannel.force()

- `MappedByteBuffer.force()` yêu cầu ghi các thay đổi của vùng mapped buffer.
- `FileChannel.force(boolean metaData)` yêu cầu đồng bộ các thay đổi được thực hiện qua channel; tham số metadata điều khiển việc đồng bộ metadata của file theo API.
- Không xem hai lời gọi là transaction hoặc thay thế lẫn nhau trong mọi tình huống.
- Việc tạo/rename file và durability của directory entry có yêu cầu riêng; Java NIO không cung cấp một hợp đồng portable để force mọi directory entry trên mọi filesystem.

## 12. Mapping không tạo atomic update

Giả sử record gồm:

~~~text
balance | status | checksum
~~~

Writer cập nhật balance, status và checksum bằng ba lệnh put. Nếu process hoặc máy dừng giữa các lệnh, file có thể chứa:

- Balance mới, status cũ.
- Balance mới, status mới nhưng checksum cũ.
- Một phần byte của field nhiều byte.

Gọi `force()` sau từng field cũng không biến toàn bộ record thành một transaction; reader có thể nhìn thấy trạng thái trung gian. Với dữ liệu cần tính nhất quán:

1. Dùng lock để ngăn writer/reader vi phạm giao thức.
2. Ghi intent/undo information vào WAL trước khi sửa in-place.
3. Ghi và force các byte theo thứ tự recovery yêu cầu.
4. Xác minh checksum và invariant.
5. Ghi commit marker bền vững.
6. Recovery phải có khả năng hoàn tác hoặc áp dụng lại.

Một thiết kế thường đơn giản hơn là ghi generation bất biến mới, force và validate toàn bộ, sau đó atomic publish một pointer. Mapping vẫn hữu ích để đọc generation đó.

## 13. Khóa khi truy cập mapping

`MappedByteBuffer` không tự khóa. Nếu nhiều thread hoặc process cùng ghi một vùng, các thao tác có thể xen kẽ và tạo dữ liệu hỏng.

Các lựa chọn:

- Khóa trong JVM như `ReentrantReadWriteLock` để điều phối thread.
- `FileLock` để phối hợp process cùng tuân thủ protocol.
- Partition/record ownership để các writer không cùng sửa một vùng.
- Immutable generation để reader chỉ đọc dữ liệu đã công bố.

Ví dụ khóa vùng:

~~~java
try (FileLock lock = channel.lock(offset, length, false)) {
    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE, offset, length);
    updateAndValidate(mapped);
    mapped.force();
}
~~~

`FileLock` thường là advisory: process không lấy khóa vẫn có thể truy cập file. Các channel trong cùng JVM cố lấy vùng khóa chồng lấp có thể nhận `OverlappingFileLockException` thay vì chờ như một mutex thread thông thường. Cần lớp khóa JVM và quy tắc timeout/retry riêng.

Shared lock chỉ phù hợp khi provider hỗ trợ và channel được mở với quyền đọc. Không giả định mọi filesystem mạng có semantics khóa giống local filesystem. Mọi writer, recovery và công cụ bảo trì phải dùng cùng protocol.

## 14. Reader consistency khi file có thể thay đổi

Read-only mapping không có nghĩa dữ liệu bất biến. Nếu process khác ghi vào file, thay đổi có thể được quan sát tùy hệ điều hành và filesystem; không nên dựa vào một hành vi visibility cụ thể như hợp đồng portable.

Nếu file bị truncate trong lúc đang map, việc truy cập vùng không còn được hỗ trợ có hành vi phụ thuộc nền tảng và có thể gây lỗi nghiêm trọng. Tránh truncate hoặc thay đổi kích thước file khi mapping còn hoạt động.

Mẫu an toàn cho dữ liệu snapshot:

1. Writer tạo generation mới trong thư mục riêng.
2. Ghi, force và validate generation.
3. Công bố pointer đến generation mới.
4. Reader đọc pointer một lần và pin generation đó.
5. Reader chỉ map file trong generation đã pin.
6. Garbage collector giữ generation cũ đến khi reader không còn dùng.

Không ghi đè/truncate file đang được reader map. Thay thế nguyên tử một path có thể có hành vi khác nhau giữa OS khi file đang mapped; hãy thiết kế vòng đời generation và kiểm thử trên platform mục tiêu.

## 15. Vòng đời MappedByteBuffer

Trong Java 11, `MappedByteBuffer` không có phương thức `close()` hoặc `unmap()` công khai. Đóng channel không giải phóng mapping ngay. Mapping thường được thu hồi khi buffer không còn reachable và cleaner thực hiện unmap, nhưng thời điểm không xác định.

Hệ quả:

- Không tạo vô hạn mapping nhỏ trong vòng lặp dài.
- Không giữ mapping trong cache không giới hạn.
- Giới hạn số mapping và thời gian giữ reference.
- Tránh phụ thuộc vào việc xóa/rename ngay file còn mapped; Windows thường có ràng buộc chia sẻ file khác Unix.
- Không dùng API nội bộ như `Unsafe.invokeCleaner` làm giải pháp portable.

Nếu cần lifetime xác định và truy cập vùng lớn hơn giới hạn `ByteBuffer`, các JDK mới có API Foreign Function & Memory với `MemorySegment` và `Arena`. Đó là API khác với ví dụ Java 11 trong bài học; chọn theo JDK mục tiêu và kiểm tra compatibility trước khi áp dụng.

## 16. load(), isLoaded() và page residency

`MappedByteBuffer.load()` yêu cầu nạp các trang của vùng mapping vào bộ nhớ. Nó có thể hữu ích khi ứng dụng biết sắp truy cập một vùng và muốn chủ động pre-touch, nhưng có thể gây I/O lớn và tăng memory pressure.

`isLoaded()` chỉ là gợi ý về việc các trang đang resident; kết quả không phải bảo đảm rằng lần đọc tiếp theo không page fault. Trang có thể bị đẩy khỏi RAM ngay sau khi kiểm tra.

Không dùng `isLoaded()` làm điều kiện đúng/sai của nghiệp vụ. Đây là thông tin hiệu năng, không phải trạng thái dữ liệu.

## 17. Kích thước file, resize và sparse file

Trước khi map:

- Kiểm tra file tồn tại, đúng loại và quyền truy cập.
- Kiểm tra vùng `position + size` không overflow.
- Kiểm tra vùng cần map nằm trong file đã được chuẩn bị.
- Không phụ thuộc vào hành vi mở rộng file ngầm khi mapping vượt EOF.
- Không truncate/resize file khi mapping đang được sử dụng.

Nếu cần tạo file đủ lớn, hãy mở channel writable và ghi/extend file theo protocol rõ ràng trước khi map. Việc mở rộng file và đồng bộ metadata phải hoàn tất trước khi reader sử dụng mapping.

Sparse file có thể có vùng đọc ra byte zero dù không chiếm dung lượng vật lý tương ứng. Không nhầm logical size với dung lượng đã cấp phát trên storage. Nếu cần bảo đảm allocation, dùng cơ chế riêng của filesystem/OS và xác minh trong môi trường triển khai.

## 18. Giới hạn 2 GB và windowed mapping

Trong Java 11, một `MappedByteBuffer` không thể biểu diễn vùng có capacity vượt `Integer.MAX_VALUE`. Với file lớn:

- Map các cửa sổ nhỏ.
- Giữ offset toàn cục bằng long.
- Chuyển offset toàn cục thành offset tương đối trong window bằng phép toán có kiểm tra.
- Không để record cắt qua cửa sổ mà parser không xử lý.
- Giới hạn số mapping đang sống.

Kích thước window không nhất thiết phải là 2 GB. Chọn nhỏ hơn để giảm address-space pressure và giúp cleanup. Benchmark theo page size, locality và số reader thực tế.

## 19. Ghi và force mapping: ví dụ khởi tạo file

Ví dụ tạo file record cố định trước, force file ban đầu, sau đó map một record để sửa:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void createOrderFile(Path path, int recordCount) throws IOException {
    final int headerSize = 32;
    final int recordSize = 32;
    if (recordCount < 0) {
        throw new IllegalArgumentException("recordCount must be non-negative");
    }

    long totalSize;
    try {
        totalSize = Math.addExact(headerSize,
                Math.multiplyExact((long) recordCount, recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("File size overflow", overflow);
    }

    try (FileChannel channel = FileChannel.open(path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        ByteBuffer zeros = ByteBuffer.allocate(64 * 1024);
        long remaining = totalSize;
        while (remaining > 0) {
            zeros.clear();
            zeros.limit((int) Math.min(zeros.capacity(), remaining));
            while (zeros.hasRemaining()) {
                channel.write(zeros);
            }
            remaining -= zeros.limit();
        }
        channel.force(true);
    }
}
~~~

Đoạn code khởi tạo vùng zero để minh họa việc chuẩn bị kích thước trước mapping; nó chưa ghi header/record hợp lệ. Trong ứng dụng thực tế, writer phải ghi header và từng record đúng format, tính checksum, force, rồi mới cho reader map. Không dùng file zero này như dữ liệu nghiệp vụ.

## 20. Checksum và record validation khi map

Mapping chỉ cung cấp cách truy cập byte. Nó không xác minh:

- Record có đúng type/schema không.
- Checksum có khớp không.
- Offset có nằm trong generation đã công bố không.
- Field có giá trị hợp lệ không.
- Reference có trỏ đến record tồn tại không.

Với record cố định, có thể đọc byte vào vùng nhỏ rồi tính CRC32C. Với record lớn, tính checksum theo từng chunk để tránh tạo thêm một mảng byte lớn. Kiểm tra header và length trước khi map payload.

Nếu file mutable, checksum có thể thay đổi trong khi reader đang tính. Dùng lock, immutable generation hoặc snapshot protocol để đảm bảo checker đọc một trạng thái ổn định.

## 21. Xử lý lỗi và crash

Các tình huống cần phân biệt:

| Tình huống | Hướng xử lý |
|---|---|
| File rỗng hoặc ngắn hơn header | Không map payload; báo file thiếu/truncated. |
| Magic/version không hỗ trợ | Từ chối parse và giữ nguyên file cho migration phù hợp. |
| Record length vượt giới hạn | Từ chối trước khi map/cấp phát. |
| Checksum sai | Cách ly record/generation theo recovery policy. |
| Crash sau mapped put nhưng trước force | Nội dung sau restart không được giả định; xác minh checksum/journal và recovery. |
| Crash sau force nhưng trước commit marker | Dữ liệu có thể đã ghi nhưng transaction chưa commit; áp dụng WAL protocol. |
| File bị truncate khi mapping còn sống | Hành vi phụ thuộc nền tảng; tránh thao tác này bằng generation bất biến và lock. |
| Mapping còn giữ file sau khi channel đóng | Quản lý reference/lifecycle; không giả định unmap tức thì. |

Nếu mapping được dùng để cập nhật dữ liệu quan trọng, WAL phải lưu intent hoặc before-image bền vững trước khi sửa. Recovery đọc journal, xác định quyết định commit/abort và kiểm tra checksum/trạng thái file. Không suy ra commit chỉ vì byte mới đang xuất hiện trong mapping.

## 22. Hiệu năng và giới hạn vận hành

Đo các chỉ số:

- Throughput và latency theo mẫu truy cập tuần tự/ngẫu nhiên.
- Page fault và thời gian chờ I/O.
- Số mapping đồng thời và thời gian giữ mapping.
- Resident memory/page cache pressure.
- Số lần force và thời gian force.
- Lock contention và thời gian chờ writer.
- Tỷ lệ cache hit của index.

Các điểm cần cân nhắc:

- Mapping lớn có thể chiếm address space dù mọi trang chưa resident.
- Random access có thể tạo page fault dày đặc.
- Nhiều mapping nhỏ làm tăng overhead quản lý.
- Force quá thường xuyên có thể giảm throughput.
- Không force đủ có thể vi phạm durability contract.
- Nhiều writer trên cùng page có thể gây false sharing và tranh chấp.

Tối ưu chỉ sau khi đã xác định durability, consistency và recovery semantics. Không bỏ force hoặc lock chỉ để đạt benchmark tốt hơn.

## 23. Lỗi thường gặp

### Cho rằng map đồng nghĩa đọc toàn bộ file vào RAM

Mapping dùng không gian địa chỉ ảo và page fault. Trang được nạp theo nhu cầu; memory pressure vẫn có thể xảy ra.

### Map file rỗng

Không có vùng byte để truy cập. Xử lý size bằng 0 trước khi gọi map.

### Map một file lớn hơn giới hạn ByteBuffer

Trong Java 11, dùng windowed mapping với offset long và capacity mỗi window trong giới hạn int.

### Không kiểm tra offset/length

Tính toán overflow hoặc vùng vượt EOF có thể làm reader truy cập sai dữ liệu. Dùng `Math.addExact`, `Math.multiplyExact` và kiểm tra file size.

### Nghĩ đóng FileChannel sẽ unmap buffer

Mapping có vòng đời riêng. Không phụ thuộc vào unmap tức thì khi channel đóng.

### Gọi force và nghĩ rằng đã có transaction

Force liên quan đến durability của vùng mapping, không tạo atomicity cho nhiều field/file. Dùng WAL hoặc immutable generation.

### Cho nhiều writer cập nhật cùng buffer

ByteBuffer không thread-safe. Dùng khóa JVM, FileLock và protocol writer duy nhất cho mỗi vùng.

### Truncate file khi reader đang map

Hành vi phụ thuộc nền tảng và có thể gây lỗi nghiêm trọng. Dùng immutable generation và giữ file đến khi reader hoàn tất.

### Dùng PRIVATE để lưu thay đổi

PRIVATE là copy-on-write riêng tư; thay đổi không ghi lại file gốc.

## 24. Quy trình sử dụng MappedByteBuffer

1. Xác định workload có lợi từ truy cập ngẫu nhiên hoặc vùng dữ liệu lớn.
2. Định nghĩa file format, header, record framing, endian và checksum.
3. Mở FileChannel với quyền tối thiểu cần thiết.
4. Kiểm tra file size, offset, length và version trước khi map.
5. Chọn READ_ONLY, READ_WRITE hoặc PRIVATE theo mục đích.
6. Đặt byte order và dùng absolute access khi phù hợp.
7. Xác minh checksum/invariants trước khi tin payload.
8. Với write, lấy khóa và dùng force theo durability contract.
9. Không resize/truncate file khi mapping còn được dùng.
10. Giới hạn mapping lifetime/count và dùng window cho file lớn.
11. Kiểm thử crash, concurrency và behavior trên filesystem mục tiêu.
12. Chỉ tối ưu sau khi đo latency, page fault, memory và force cost.

## Bài tập thực hành

Tạo một file index nhị phân có header chứa magic, format version, header length, generation, record count và CRC32C. Mỗi record có ID, status, amount và timestamp với kích thước cố định. Dùng big-endian và định nghĩa rõ offset từng field.

Viết chương trình Java dùng `FileChannel.map(READ_ONLY, ...)` để đọc header, xác minh checksum và truy cập record theo index. Thử record index âm, offset overflow, file bị cắt, magic sai và generation không khớp. Chương trình phải từ chối dữ liệu lỗi trước khi đọc payload.

Tiếp theo, dùng READ_WRITE để cập nhật một status byte trên file thử nghiệm. Lấy FileLock cho vùng record, kiểm tra record, cập nhật, tính lại checksum và gọi force(). Chèn điểm dừng trước/sau put và force; khởi động lại để quan sát vì sao mapping không thay thế WAL/transaction.

Cuối cùng, tạo file lớn hơn 2 GB trong môi trường thử nghiệm và đọc theo cửa sổ nhỏ. Xử lý record ở ranh giới window, giới hạn số mapping đang sống và đo sequential scan so với random lookup. Ghi lại throughput, latency, page fault, memory pressure và thời gian force trên filesystem triển khai.
