# Đánh giá khi ánh xạ bộ nhớ phù hợp hơn đọc ghi qua kênh

Java NIO cung cấp hai cách phổ biến để truy cập dữ liệu trong tệp: đọc/ghi qua `FileChannel` bằng các buffer, và ánh xạ một vùng tệp vào không gian địa chỉ của process bằng memory mapping. Cả hai đều dùng hệ điều hành để truy cập thiết bị lưu trữ, nhưng cách chúng đưa dữ liệu đến ứng dụng và cách quản lý vòng đời khác nhau.

Memory mapping có thể phù hợp khi ứng dụng cần truy cập ngẫu nhiên lặp lại vào một tệp lớn, cấu trúc record có offset ổn định và dữ liệu ít thay đổi. Khi đó, code có thể đọc trực tiếp từ vùng được ánh xạ mà không phải gọi `read()` cho từng lần tra cứu. Tuy nhiên, ánh xạ không có nghĩa toàn bộ tệp đã nằm trong RAM, không loại bỏ page fault hoặc chi phí I/O, và cũng không tự cung cấp transaction, locking hay durability.

Đọc ghi qua `FileChannel` thường phù hợp hơn với luồng tuần tự, append journal, tệp nhỏ, dữ liệu thay đổi kích thước thường xuyên hoặc khi ứng dụng cần kiểm soát rõ vị trí đọc/ghi và vòng đời buffer. Bài viết này đưa ra tiêu chí lựa chọn dựa trên workload, giới hạn của `MappedByteBuffer`, cách phối hợp với `FileChannel`, và các yêu cầu về tính nhất quán, an toàn dữ liệu trong ứng dụng Java lưu trữ bền vững bằng tệp.

## 1. Memory mapping hoạt động như thế nào?

Khi gọi `FileChannel.map(...)`, ứng dụng yêu cầu hệ điều hành ánh xạ một vùng byte của tệp vào không gian địa chỉ ảo của process. Sau khi ánh xạ, ứng dụng truy cập byte bằng các thao tác trên `MappedByteBuffer`, tương tự thao tác trên `ByteBuffer`.

Hệ điều hành quản lý việc đưa các trang dữ liệu từ tệp vào bộ nhớ vật lý. Khi code chạm đến một trang chưa resident, có thể xảy ra page fault; hệ điều hành nạp trang từ page cache hoặc thiết bị lưu trữ rồi tiếp tục thực thi. Những lần truy cập sau vào trang còn trong bộ nhớ có thể nhanh hơn vì không cần gọi một thao tác đọc tệp riêng cho mỗi record.

Điều này không có nghĩa mapping luôn nhanh hơn. Nếu workload quét toàn bộ tệp đúng một lần, page fault, cache miss và truy cập bộ nhớ có thể khiến hiệu năng tương đương hoặc kém hơn đọc tuần tự bằng buffer lớn. Nếu workload truy cập ngẫu nhiên phân tán trên một file lớn hơn RAM, page fault và áp lực bộ nhớ có thể chi phối thời gian.

### 1.1. Mô hình truy cập

~~~text
Ứng dụng Java
    |
    | getInt(), getLong(), slice(), position()
    v
MappedByteBuffer / MemorySegment
    |
    | địa chỉ ảo của process
    v
Virtual memory + page table
    |
    | page fault khi trang chưa resident
    v
OS page cache / filesystem
    |
    v
Thiết bị lưu trữ
~~~

Với `FileChannel.read(buffer)`, ứng dụng yêu cầu channel chuyển byte vào buffer. Với memory mapping, ứng dụng truy cập vùng địa chỉ được gắn với file mapping; hệ điều hành vẫn có thể phải đọc trang từ storage. Khác biệt chính là cách ứng dụng nhìn thấy vùng dữ liệu và cách quản lý lần truy cập, không phải việc một bên dùng disk còn bên kia không.

### 1.2. Mapping không đồng nghĩa nạp toàn bộ file vào heap

`MappedByteBuffer` không tạo một `byte[]` chứa toàn bộ tệp trong Java heap. Nó đại diện cho một vùng bộ nhớ được ánh xạ. Các trang có thể chỉ được nạp khi được truy cập, có thể bị hệ điều hành thu hồi khỏi RAM khi cần và được nạp lại khi truy cập lần sau.

Vì vậy:

- Kích thước file lớn không đồng nghĩa toàn bộ dữ liệu chiếm cùng lượng heap.
- Vùng địa chỉ ảo và tài nguyên mapping vẫn bị giới hạn bởi JVM, hệ điều hành và kiến trúc process.
- Truy cập một trang chưa resident có thể gây page fault và I/O.
- Nhiều mapping lớn có thể gây áp lực lên address space, page tables và tài nguyên kernel.

Không coi memory mapping là cách bỏ qua giới hạn bộ nhớ.

## 2. Khi nào memory mapping phù hợp?

Memory mapping thường đáng cân nhắc khi các điều kiện sau cùng xuất hiện:

- Dữ liệu đã có kích thước ổn định trong suốt vòng đời mapping.
- Record có offset xác định, ví dụ record fixed-width hoặc index page có cấu trúc rõ.
- Ứng dụng thực hiện nhiều lần lookup ngẫu nhiên trên cùng một file.
- Dữ liệu chủ yếu read-only hoặc được publish theo generation bất biến.
- Có thể quản lý thời điểm mở, giữ và giải phóng mapping.
- Workload được benchmark cho thấy mapping có lợi so với `FileChannel` với buffer phù hợp.

Ví dụ thực tế:

1. Index tra cứu key sang offset trong một segment bất biến.
2. Bảng metadata fixed-width được đọc nhiều lần sau khi load.
3. Snapshot lớn có cấu trúc page ổn định, nhiều reader cùng tra cứu.
4. File dictionary hoặc lookup table chỉ đọc trong một generation.
5. File dữ liệu đã được build/validate xong và chỉ được thay thế bằng generation mới.

### 2.1. Nhiều lần tra cứu ngẫu nhiên trên cùng vùng dữ liệu

Giả sử một index có hàng triệu entry fixed-width. Mỗi request tìm một ID, tính offset từ slot hoặc đọc offset đã lưu trong một index khác. Nếu cùng một vùng file được truy cập nhiều lần, mapping cho phép code đọc trực tiếp các trường tại vị trí cần thiết.

Với `FileChannel`, mỗi lần lookup cần chuẩn bị buffer và thực hiện positioned read. Có thể giảm chi phí bằng cách tái sử dụng buffer, batch nhiều lần đọc hoặc cache page trong ứng dụng. Do đó, cần so sánh với một implementation channel đã được tối ưu, không so mapping với vòng lặp tạo `ByteBuffer` mới cho mỗi record.

### 2.2. Read-only data và immutable generation

Mapping read-only trên file không bị sửa tại chỗ là một trường hợp dễ quản lý. Writer tạo generation mới, xác minh snapshot/index rồi publish manifest/pointer. Reader pin generation và ánh xạ file thuộc generation đó. Khi reader hoàn tất, generation cũ mới được cleanup.

Mô hình này tránh việc một process đang đọc mapping trong khi process khác truncate hoặc rewrite cùng file. Nó cũng làm rõ nguồn dữ liệu mà mapping đại diện.

### 2.3. Access pattern có locality

Nếu lookup thường truy cập các record gần nhau hoặc lặp lại cùng nhóm page, page cache có thể tận dụng locality. Ngược lại, truy cập ngẫu nhiên hoàn toàn trên file rất lớn có thể gây nhiều page fault rời rạc. Hãy đo phân bố offset thực tế, không chỉ số lượng record.

## 3. Khi nào đọc ghi qua FileChannel phù hợp hơn?

`FileChannel` thường là lựa chọn rõ ràng hơn khi:

- Đọc tuần tự từ đầu đến cuối.
- Append journal hoặc log.
- File thường xuyên tăng, truncate hoặc được thay thế.
- Mỗi thao tác chỉ đọc một lượng byte nhỏ một lần.
- Cần positioned I/O và kiểm soát chính xác buffer.
- Muốn tránh quản lý lifetime của mapped region.
- Cần code dễ xử lý EOF, partial read/write và retry.
- Workload có dữ liệu nhỏ hoặc medium-size mà mapping không đem lại lợi ích đo được.

Ví dụ:

- Đọc từng transaction trong append-only log.
- Ghi record theo batch và force tại commit boundary.
- Copy hoặc transform file tuần tự.
- Đọc header rồi quyết định chỉ cần một vài block.
- Ghi metadata tạm trước khi atomic replace.

### 3.1. Sequential scan

Với scan tuần tự, một buffer lớn hoặc direct buffer có thể đọc nhiều record trong một lần. Code chủ động điều khiển kích thước batch, xử lý record boundary và backpressure. Nếu cần xử lý từng record rồi bỏ buffer, `FileChannel` có vòng đời rõ ràng và dễ ghép với stream parser.

Memory mapping vẫn có thể chạy tốt với sequential scan, nhưng không mặc nhiên tốt hơn. Nếu file vượt RAM, scan có thể đẩy các trang khác ra khỏi page cache. Nếu chỉ đọc một lần, chi phí mapping và page fault có thể không được bù lại bằng lợi ích truy cập trực tiếp.

### 3.2. Append và file thay đổi kích thước

Journal append-only thường được ghi bởi một writer có lock/commit protocol. `FileChannel` hỗ trợ append hoặc positioned write theo cách rõ ràng hơn. Mapping một journal đang tăng kích thước đòi hỏi quản lý vùng mapping, ranh giới committed tail và cách mở rộng mapping.

Một mapping đã tạo không tự động mở rộng để bao phủ phần byte được append sau đó. Nếu cần truy cập phần mới, ứng dụng thường phải tạo mapping khác cho vùng mới hoặc remap theo chiến lược đã định. Việc remap trong khi reader đang dùng buffer cũ làm vòng đời phức tạp hơn.

### 3.3. Dữ liệu cần ghi theo transaction

Mapping read-write không biến các lần ghi nhiều field hoặc nhiều record thành một transaction nguyên tử. Nếu cần write-ahead journal, commit record, atomic generation publish hoặc recovery, `FileChannel` thường giúp kiểm soát thứ tự ghi/force dễ hiểu hơn.

Mapping vẫn có thể được dùng trong một thiết kế ghi chuyên biệt, nhưng phải tự xây dựng locking, versioning, commit marker, checksum, ordering và recovery. Không chọn mapping chỉ vì muốn tránh gọi `write()`.

## 4. So sánh memory mapping và FileChannel

| Tiêu chí | Memory mapping | FileChannel với buffer |
|---|---|---|
| Truy cập ngẫu nhiên lặp lại | Có thể thuận lợi khi file và offset ổn định. | Cần positioned read hoặc cache/batch phù hợp. |
| Đọc tuần tự | Có thể tốt, nhưng phụ thuộc page fault và cache. | Dễ tối ưu bằng buffer lớn và đọc theo batch. |
| Append | Mapping cũ không tự mở rộng. | Phù hợp hơn với append và quản lý committed tail. |
| File resize/truncate | Nhạy cảm; mapping cũ có thể không còn an toàn. | Dễ điều khiển phạm vi đọc/ghi theo kích thước mới. |
| Lifetime | `MappedByteBuffer` không có API unmap portable trực tiếp. | Đóng channel giải phóng channel resource theo quy tắc rõ. |
| Buffer copy | Truy cập trực tiếp vùng mapping, giảm bước copy vào buffer do ứng dụng quản lý. | Dữ liệu được đọc vào buffer do ứng dụng cung cấp. |
| Page fault | Có thể xảy ra khi chạm trang chưa resident. | I/O xảy ra qua thao tác read/write. |
| Durability | Có `force()` trên mapping, nhưng không cung cấp transaction atomicity. | Có `force()` trên channel và thứ tự ghi rõ ràng hơn. |
| Concurrency | Cần lock/version protocol riêng. | Cũng cần lock/version protocol; positioned I/O dễ tổ chức theo vùng. |
| File rất lớn | `MappedByteBuffer` có giới hạn kích thước int; có thể chia window hoặc dùng API khác. | Có thể đọc file lớn bằng offset `long` và buffer nhỏ. |
| Độ phức tạp vận hành | Cao hơn về mapping lifetime, resize và cleanup. | Thường dễ dự đoán hơn. |

Không có lựa chọn luôn thắng. Quyết định phải dựa trên access pattern, thời gian giữ file, kích thước dữ liệu, mức đồng thời và yêu cầu durability.

## 5. Ví dụ: đọc record fixed-width bằng MappedByteBuffer

Giả sử file index có record fixed-width:

~~~text
record:
  int    keyId
  long   dataOffset
  int    dataLength

record size = 16 bytes
byte order  = BIG_ENDIAN
~~~

Nếu file bất biến và có nhiều lookup ngẫu nhiên, có thể map read-only:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class IndexEntry {
    final int keyId;
    final long dataOffset;
    final int dataLength;

    IndexEntry(int keyId, long dataOffset, int dataLength) {
        this.keyId = keyId;
        this.dataOffset = dataOffset;
        this.dataLength = dataLength;
    }
}

final class MappedIndex implements AutoCloseable {
    private static final int RECORD_BYTES = 16;
    private final FileChannel channel;
    private final MappedByteBuffer mapped;
    private final int entryCount;

    MappedIndex(Path path) throws IOException {
        this.channel = FileChannel.open(path, StandardOpenOption.READ);
        try {
            long size = channel.size();
            if (size == 0) {
                this.mapped = null;
                this.entryCount = 0;
                return;
            }
            if (size > Integer.MAX_VALUE) {
                throw new IOException(
                        "Use windowed mapping or MemorySegment for large index");
            }
            if (size % RECORD_BYTES != 0) {
                throw new IOException("Index length is not record aligned");
            }
            this.mapped = channel.map(
                    FileChannel.MapMode.READ_ONLY, 0, size);
            this.mapped.order(ByteOrder.BIG_ENDIAN);
            this.entryCount = Math.toIntExact(size / RECORD_BYTES);
        } catch (IOException | RuntimeException failure) {
            try {
                channel.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    IndexEntry get(int slot) {
        if (slot < 0 || slot >= entryCount) {
            throw new IndexOutOfBoundsException("Invalid index slot");
        }
        int offset = Math.multiplyExact(slot, RECORD_BYTES);
        ByteBuffer view = mapped.duplicate().order(ByteOrder.BIG_ENDIAN);
        view.position(offset);
        int keyId = view.getInt();
        long dataOffset = view.getLong();
        int dataLength = view.getInt();
        return new IndexEntry(keyId, dataOffset, dataLength);
    }

    int size() {
        return entryCount;
    }

    @Override
    public void close() throws IOException {
        // Đóng channel; MappedByteBuffer không được unmap tường minh
        // bằng API portable ở các JDK truyền thống.
        channel.close();
    }
}
~~~

Ví dụ giả định file đã được xác minh và không bị truncate hoặc sửa trong khi `MappedIndex` còn được dùng. `MappedByteBuffer` có capacity kiểu `int`, vì vậy ví dụ từ chối file lớn hơn `Integer.MAX_VALUE`. File rỗng được xử lý riêng vì không cần tạo mapping zero-length.

### 5.1. Vì sao dùng duplicate cho mỗi lookup?

`ByteBuffer` giữ `position`, `limit` và `mark`. Nếu nhiều thread cùng dùng một buffer và thay đổi `position`, thao tác có thể tranh chấp dù vùng byte underlying chỉ đọc. Tạo `duplicate()` cho mỗi lookup cho phép mỗi caller có cursor riêng trong khi chia sẻ cùng vùng dữ liệu.

`duplicate()` không sao chép toàn bộ payload; nó tạo view buffer mới cùng nội dung. Các thao tác đọc qua view không thay đổi nội dung mapping. Nếu mapping read-write, thay đổi byte vẫn được chia sẻ giữa các view; do đó duplicate không phải cơ chế isolation.

### 5.2. Kiểm tra offset trước khi đọc

Ví dụ trên kiểm tra slot nằm trong entry count và record width cố định. Với index lưu offset sang data file khác, trước khi truy cập cần kiểm tra:

- Offset không âm.
- Length nằm trong giới hạn record.
- `offset + length` không overflow.
- End offset không vượt file size đã pin.
- Data file thuộc cùng source generation mà index tham chiếu.
- Checksum/record framing của target record hợp lệ.

Không tin offset chỉ vì nó đến từ một index đã parse thành công.

## 6. Đọc cùng record qua FileChannel

Với `FileChannel`, có thể dùng positioned read để lấy đúng vùng byte mà không thay đổi vị trí chung của channel:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static IndexEntry readEntry(FileChannel channel, long slot)
        throws IOException {
    final int RECORD_BYTES = 16;
    long offset = Math.multiplyExact(slot, (long) RECORD_BYTES);
    long end = Math.addExact(offset, RECORD_BYTES);
    if (slot < 0 || end > channel.size()) {
        throw new IOException("Index slot is outside file");
    }

    ByteBuffer buffer = ByteBuffer.allocate(RECORD_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    long position = offset;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Truncated index entry");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        position += count;
    }
    buffer.flip();

    return new IndexEntry(
            buffer.getInt(),
            buffer.getLong(),
            buffer.getInt());
}
~~~

Đoạn code tạo buffer mới cho dễ đọc. Trong production, có thể tái sử dụng buffer theo thread hoặc đọc một batch entry liên tiếp để giảm allocation và số lần I/O. So sánh memory mapping với `FileChannel` đã tối ưu buffer/batching sẽ công bằng hơn.

Nếu file có thể thay đổi giữa `channel.size()` và `read()`, kiểm tra size riêng lẻ không tạo snapshot. Dùng immutable generation hoặc lock protocol để cố định source view trong suốt lookup.

## 7. MappedByteBuffer có những giới hạn quan trọng nào?

### 7.1. Giới hạn kích thước và không gian địa chỉ

`MappedByteBuffer` kế thừa `ByteBuffer`, có capacity và index kiểu `int`. Một mapping đơn không thể biểu diễn tùy ý một vùng lớn hơn giới hạn này. Ngoài ra, process cần một vùng địa chỉ ảo đủ lớn và hệ điều hành có thể từ chối mapping vì thiếu tài nguyên.

Với file lớn hơn, các lựa chọn gồm:

- Chia file thành các window nhỏ và map từng vùng.
- Chỉ map những segment cần truy cập.
- Dùng `FileChannel` positioned read với offset kiểu `long`.
- Trên JDK hỗ trợ Foreign Function & Memory API, cân nhắc mapping thành `MemorySegment` có lifetime gắn với `Arena`.

Chia window cần xử lý record nằm qua ranh giới window. Có thể đảm bảo record không vượt window, map overlap đủ lớn hoặc đọc phần còn lại qua channel. Không tính offset bằng `int` khi file position là `long`.

### 7.2. Mapping không tự theo kịp file được append

Mapping hiện tại đại diện cho vùng đã yêu cầu lúc map. Nếu writer append thêm byte sau đó, buffer cũ không tự tăng capacity. Reader cần map vùng mới hoặc chuyển sang một generation mới theo protocol.

Với journal, phải phân biệt:

- File size vật lý.
- Byte cuối cùng đã ghi.
- Byte cuối cùng đã force theo durability policy.
- Sequence cuối cùng đã commit.

Reader không được coi mọi byte nhìn thấy trong mapping là transaction đã commit. Commit boundary phải đến từ journal protocol.

### 7.3. Truncate hoặc thay đổi file khi đang map

Không truncate file trong khi có mapping đang được truy cập. Hành vi khi một vùng mapping bị co ngắn phụ thuộc hệ điều hành; trên một số hệ thống, truy cập trang nằm ngoài EOF có thể gây lỗi nghiêm trọng ở cấp process. Thay thế file hoặc ghi đè vùng đang map cũng có thể khiến các reader nhìn thấy dữ liệu thay đổi không theo snapshot mà họ kỳ vọng.

Thiết kế an toàn thường là:

1. Tạo file generation mới.
2. Ghi và validate file mới.
3. Publish manifest/pointer.
4. Reader mới map generation mới.
5. Giữ generation cũ cho đến khi mọi reader đã đóng mapping.
6. Cleanup generation cũ sau grace period/reference protocol.

### 7.4. Mapping không tự giải phóng ngay khi đóng FileChannel

Với API truyền thống trả về `MappedByteBuffer`, `FileChannel.close()` đóng channel nhưng không cung cấp cam kết unmap vùng nhớ ngay lập tức. Mapping thường được giải phóng khi buffer không còn reachable và JVM thu hồi nó; thời điểm đó không xác định.

Hệ quả:

- Không nên dựa vào `close()` của channel để xóa/replace file ngay trên mọi nền tảng.
- Trên Windows, mapping còn sống có thể khiến thao tác xóa hoặc thay thế file gặp lỗi.
- Tạo mapping liên tục trong thời gian dài có thể giữ nhiều mapping và tài nguyên native.
- Không dùng reflection/`Unsafe` để gọi internal cleaner như một API portable.

Nếu cần lifetime xác định, hãy cân nhắc API mapping bằng `MemorySegment` và `Arena` trên JDK hỗ trợ, hoặc dùng `FileChannel` để đơn giản hóa vòng đời.

## 8. Mapping bằng MemorySegment trên JDK mới

Foreign Function & Memory API được chuẩn hóa từ JDK 22. Các JDK hỗ trợ API này cung cấp overload `FileChannel.map` nhận `Arena` và trả `MemorySegment`. Vùng mapping được gắn với lifetime của arena; đóng arena giải phóng segment và mapping theo contract của API.

Ví dụ khái niệm trên JDK 22 trở lên:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long readFirstLong(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ);
         Arena arena = Arena.ofConfined()) {
        long size = channel.size();
        if (size < Long.BYTES) {
            throw new IOException("File is too small");
        }

        MemorySegment segment = channel.map(
                FileChannel.MapMode.READ_ONLY,
                0,
                size,
                arena);
        return segment.get(
                ValueLayout.JAVA_LONG.withOrder(ByteOrder.BIG_ENDIAN), 0);
    }
}
~~~

Ví dụ dùng `Arena.ofConfined()` vì segment chỉ được truy cập trong thread sở hữu arena. Nếu cần chia sẻ segment giữa nhiều thread, phải chọn arena có sharing phù hợp và đồng bộ truy cập; không chỉ đổi sang shared arena rồi bỏ qua race condition.

`MemorySegment` dùng offset kiểu `long`, giúp biểu diễn vùng lớn hơn giới hạn index của `ByteBuffer`, nhưng vẫn phụ thuộc giới hạn address space, hệ điều hành, provider và tài nguyên native. Không nên hiểu API mới là khả năng map vô hạn.

Với JDK thấp hơn 22, không có overload `FileChannel.map(..., Arena)` chuẩn hóa này. Dùng `MappedByteBuffer` theo giới hạn của nó, windowed mapping hoặc `FileChannel`.

## 9. Consistency và concurrency khi nhiều thread/process truy cập mapping

Memory mapping không tự tạo lock hay snapshot isolation. Nhiều thread có thể cùng đọc vùng mapping read-only, nhưng nếu dùng buffer chung có cursor mutable thì cần tách view hoặc đồng bộ position. Với mapping read-write, nhiều thread/process có thể cùng sửa byte; nếu không có protocol, các lần ghi có thể ghi đè hoặc tạo record nửa chừng.

### 9.1. Read-only mapping

Read-only mapping phù hợp với file generation bất biến. Mọi reader có thể dùng mapping mà không sửa byte. Writer không sửa file đó tại chỗ; writer tạo generation mới rồi publish pointer.

Đây là mô hình dễ chứng minh consistency nhất:

- Manifest xác định generation và checksum.
- Reader đọc pointer một lần.
- Reader map file của generation đó.
- Reader giữ mapping đến hết request/lifetime.
- Cleanup đợi reader cũ hoàn tất.

### 9.2. Read-write mapping

`MapMode.READ_WRITE` cho phép thay đổi byte qua mapping và các thay đổi được ghi về file theo semantics của hệ điều hành/JDK. Nhưng nó không cung cấp:

- Atomic update cho nhiều field.
- Transaction nhiều record.
- Isolation giữa process.
- Ordering giữa payload và commit marker.
- Recovery sau partial write.

Nếu cần cập nhật dữ liệu, vẫn phải dùng lock, version, checksum, commit protocol và recovery. Với journal append-only, `FileChannel` thường dễ kiểm soát hơn.

### 9.3. PRIVATE mapping

`MapMode.PRIVATE` là copy-on-write: thay đổi qua mapping không được ghi trở lại file gốc. Nó hữu ích khi cần sửa dữ liệu trong một vùng riêng cho process, ví dụ phân tích hoặc biến đổi tạm. Không dùng PRIVATE nếu kỳ vọng các thay đổi được lưu bền vững.

### 9.4. FileLock không tự khóa thao tác trên buffer

`FileLock` có thể phối hợp process nếu mọi process tuân thủ cùng protocol, nhưng việc có mapping không tự lấy lock. Ứng dụng phải giữ lock trong lúc đọc/sửa vùng được bảo vệ và định nghĩa lock granularity/range. Lock file ổn định thường dễ quản lý hơn lock trên chính file dữ liệu khi file được thay thế theo generation.

Trong cùng JVM, phối hợp thread bằng `ReentrantLock` trước khi lấy `FileLock` để tránh vùng lock chồng lấn gây `OverlappingFileLockException`. Mọi process phải dùng cùng thứ tự lock.

## 10. Durability và integrity của dữ liệu được map

Với mapping read-write, `MappedByteBuffer.force()` yêu cầu ghi các thay đổi trong mapping về storage. Tuy nhiên, force không biến nhiều lần ghi thành một transaction và không thay thế commit protocol.

Các nguyên tắc:

- Ghi payload hoàn chỉnh trước khi công bố commit marker.
- Dùng checksum hoặc record framing để phát hiện partial/corrupt record.
- Đồng bộ theo durability contract trước khi báo transaction thành công.
- Kiểm tra hành vi trên filesystem/OS triển khai thực tế.
- Nếu publish file generation mới, vẫn cần commit manifest/pointer theo protocol riêng.

### 10.1. Force không phải atomic commit

Giả sử một record có `balance`, `version` và checksum. Nếu process ghi balance mới rồi crash trước khi ghi version/checksum, mapping có thể để lại record không nhất quán. Gọi force sau mỗi field không làm ba field trở thành một đơn vị nguyên tử.

Muốn đạt atomicity, có thể:

- Ghi record mới vào vùng append-only, force rồi ghi commit marker.
- Dùng double-buffer/two-slot với version và checksum, rồi publish active slot theo protocol.
- Tạo immutable generation mới và chuyển manifest pointer.

Các chiến lược này cần được thiết kế để recovery xác định rõ phiên bản nào đã commit.

### 10.2. Checksum và version trong mapped record

Record có thể gồm sequence/version, payload length, payload và checksum. Reader xác minh checksum trước khi sử dụng. Nếu dữ liệu có thể được ghi đồng thời, reader cũng cần xác minh commit state hoặc đọc một version ổn định; checksum một mình không ngăn reader nhìn thấy record đang được sửa.

### 10.3. Backup và restore

Không sao chép một file đang bị mutate qua mapping rồi giả định bản sao là snapshot nhất quán. Pin immutable generation hoặc lấy lock phù hợp trước khi backup. Backup manifest phải tham chiếu đúng file và checksum; sau khi sao lưu, chạy verify/restore test trên bản sao.

Khi restore, đóng các mapping đang dùng generation cũ theo lifecycle protocol, xác minh manifest và toàn bộ file, rồi mới publish generation được restore. Không ghi đè file đang map.

## 11. Mapping theo window cho file lớn

Với `MappedByteBuffer`, một mapping đơn bị giới hạn bởi capacity kiểu `int`. Có thể map file theo các window nhỏ:

~~~text
File: 0 -------------------------------------------------------- N

Window 0: [0 ---------------- W)
Window 1:             [W ---------------- 2W)
Window 2:                               [2W ----------- 3W)
~~~

Một reader windowed cần:

1. Dùng offset file kiểu `long`.
2. Tính window bắt đầu bằng phép toán không overflow.
3. Map vùng có size không vượt giới hạn buffer.
4. Tính offset local trong window.
5. Xử lý record crossing boundary.
6. Không unmap/cleanup window khi thread khác còn giữ view.

Ví dụ tính vị trí:

~~~java
static long windowStart(long fileOffset, long windowBytes) {
    if (fileOffset < 0 || windowBytes <= 0) {
        throw new IllegalArgumentException();
    }
    return (fileOffset / windowBytes) * windowBytes;
}

static int localOffset(long fileOffset, long start) {
    long local = fileOffset - start;
    return Math.toIntExact(local);
}
~~~

Nếu record có thể dài hơn phần còn lại của window, reader phải map thêm vùng overlap hoặc đọc phần đuôi bằng channel. Cần xác định maximum record size để chọn overlap. Với file thay đổi kích thước, window cache phải gắn với file generation và không được tiếp tục dùng sau truncate/replace.

### 11.1. Window cache

Một window cache có thể giữ mapping gần đây để giảm số lần map/unmap. Nhưng cache cần:

- Giới hạn tổng số window và dung lượng address space.
- Eviction chỉ khi không còn reader giữ window.
- Key bao gồm generation/file identity và window offset.
- Không reuse mapping của generation cũ cho file mới cùng tên.
- Metric về page fault, cache hit/miss và số mapping đang mở.

Không xây cache bằng cách chỉ giữ `MappedByteBuffer` trong map không giới hạn. Mapping có lifetime native và không được giải phóng ngay khi xóa reference.

## 12. Các yếu tố ảnh hưởng hiệu năng

Memory mapping có thể giảm chi phí copy và lời gọi I/O ở cấp ứng dụng, nhưng hiệu năng tổng thể còn phụ thuộc:

- Random hay sequential access.
- Kích thước working set so với RAM.
- Page size và locality.
- Tốc độ thiết bị và filesystem.
- Mức cạnh tranh giữa các process.
- Số mapping và vùng address space.
- Số lần parse/deserialize sau khi đọc byte.
- Cách buffer được tái sử dụng trong giải pháp FileChannel.
- Warm cache hay cold cache.

### 12.1. Page fault

Page fault xảy ra khi process truy cập trang chưa được ánh xạ vào page table hoặc chưa resident. Minor fault có thể được xử lý từ page cache mà không cần đọc storage; major fault thường cần I/O. Đo latency của memory mapping cần xem cả phân bố page fault, không chỉ thời gian gọi `getLong()`.

### 12.2. `load()` và `isLoaded()`

`MappedByteBuffer.load()` yêu cầu nạp các trang vào bộ nhớ; nó có thể hữu ích khi chuẩn bị một vùng sắp được truy cập. `isLoaded()` chỉ là ước lượng trạng thái resident, không phải bảo đảm trang sẽ còn trong RAM khi truy cập tiếp theo.

Không gọi `load()` cho toàn bộ file lớn một cách mặc định. Nó có thể tạo áp lực RAM và làm các working set khác bị đẩy ra khỏi cache. Không dùng `isLoaded()` để quyết định tính đúng đắn của dữ liệu.

### 12.3. Locality và access order

Nếu workload có locality, sắp xếp hoặc batch lookup theo offset có thể giảm nhảy trang. Tuy nhiên, không thay đổi semantics kết quả chỉ để tăng locality; giữ thứ tự output hoặc map kết quả về request ID ban đầu.

### 12.4. Cache của ứng dụng và page cache của OS

Một channel implementation có thể cache block trong heap/direct buffer. Memory mapping tận dụng page cache của OS. Cần tránh so sánh một giải pháp mapping có warm page cache với một giải pháp channel luôn đọc cold cache, hoặc ngược lại. Benchmark phải kiểm soát trạng thái cache hoặc ghi rõ đó là workload warm/cold.

## 13. Benchmark công bằng trước khi chọn

Đừng chọn memory mapping chỉ dựa trên một microbenchmark đơn giản. Hãy benchmark bằng dataset và access pattern gần với production.

So sánh tối thiểu:

1. `FileChannel` với heap `ByteBuffer`.
2. `FileChannel` với direct buffer nếu phù hợp.
3. `FileChannel` positioned read có tái sử dụng buffer.
4. `MappedByteBuffer` read-only.
5. Windowed mapping nếu file lớn.
6. `MemorySegment` mapping trên JDK hỗ trợ nếu cần lifetime xác định hoặc vùng lớn.

Đo các chỉ số:

- Throughput (lookup/second hoặc MB/second).
- p50, p95, p99 latency.
- CPU time và allocation rate.
- GC activity.
- Page faults và I/O bytes.
- Peak heap, native memory và số mapping.
- Thời gian mở/đóng file và setup mapping.
- Thời gian cold start so với steady state.

### 13.1. Workload cần có

| Workload | Mục đích |
|---|---|
| Sequential scan một lượt | Đánh giá streaming throughput. |
| Random lookup lặp lại | Đánh giá lợi ích mapping và locality. |
| Random lookup trên working set lớn hơn RAM | Đo page fault và tail latency. |
| Hot-set lookup | Đo trường hợp page cache giữ phần lớn dữ liệu. |
| Concurrent readers | Đo contention và cache sharing. |
| Reader trong lúc generation switch | Xác minh lifecycle/consistency. |
| File tăng kích thước | Xem chi phí remap/window update. |

### 13.2. Tránh benchmark sai

- Không tạo `ByteBuffer.allocate()` mới cho mỗi lần đọc trong channel baseline nếu production sẽ tái sử dụng buffer.
- Không chỉ chạy mapping lần đầu rồi kết luận từ warm cache.
- Không bỏ qua thời gian mở file/map khi ứng dụng thường xuyên mở ngắn hạn.
- Không đo duy nhất average latency; page fault có thể làm p99 tăng mạnh.
- Không chạy hai phương án trong điều kiện cache khác nhau mà không ghi rõ.
- Không benchmark trên file nhỏ hơn RAM rồi suy rộng cho dataset production lớn.
- Không bỏ qua chi phí cleanup/unmap và giới hạn số mapping.

Với Java, dùng JMH cho phần benchmark trong process, nhưng kiểm thử I/O thực tế cũng cần chạy trên filesystem và thiết bị gần môi trường triển khai. JMH không tự kiểm soát trạng thái page cache của hệ điều hành.

## 14. Quyết định theo tình huống

| Tình huống | Lựa chọn khởi đầu | Lý do |
|---|---|---|
| Journal append-only, đọc tuần tự khi recovery | `FileChannel` | Dễ kiểm soát append, framing, committed tail và force. |
| Index fixed-width, immutable, lookup ngẫu nhiên nhiều lần | Memory mapping | Truy cập trực tiếp offset ổn định có thể giảm overhead. |
| Snapshot nhỏ chỉ đọc một lần lúc startup | `FileChannel` | Đơn giản, không cần giữ mapping lâu. |
| File thường xuyên truncate/replace | `FileChannel` hoặc immutable generations | Tránh mapping cũ tham chiếu vùng đã thay đổi. |
| File lớn hơn 2 GiB trên JDK cũ | `FileChannel` hoặc windowed mapping | `MappedByteBuffer` đơn lẻ có giới hạn int. |
| Cần lifetime mapping xác định trên JDK mới | `MemorySegment` + `Arena` | Vòng đời mapping gắn với arena. |
| Dữ liệu nhiều writer cập nhật tại chỗ | Thường ưu tiên `FileChannel` + journal/locks | Mapping không giải quyết transaction/concurrency. |
| Lookup table read-only, working set ổn định | Benchmark mapping và channel | Có thể hưởng lợi từ page cache và locality. |

Một quy tắc thực dụng là bắt đầu với `FileChannel` khi workload chưa rõ. Chỉ chuyển một vùng dữ liệu sang mapping sau khi đã đo được bottleneck và có mô hình lifetime/consistency phù hợp.

## 15. Checklist trước khi dùng memory mapping

- [ ] Workload chủ yếu là random access lặp lại hoặc có locality rõ.
- [ ] File có kích thước ổn định trong suốt lifetime của mapping.
- [ ] Record/page có offset và framing xác định.
- [ ] Đã pin immutable generation hoặc có lock protocol bảo vệ file.
- [ ] Không có writer truncate/replace file khi mapping còn được sử dụng.
- [ ] Đã xác định giới hạn `MappedByteBuffer` và chiến lược window/segment cho file lớn.
- [ ] Có kế hoạch lifetime và cleanup mapping, đặc biệt trên Windows.
- [ ] Không nhầm `FileChannel.close()` với unmap ngay lập tức.
- [ ] Read-write mapping có locking, versioning, checksum và commit protocol.
- [ ] Không coi `force()` là transaction atomicity.
- [ ] Reader kiểm tra generation, file size, record bounds và checksum.
- [ ] Backup/restore pin cùng generation và không copy file đang mutate tùy tiện.
- [ ] Benchmark so với FileChannel đã tối ưu trên workload đại diện.
- [ ] Theo dõi p95/p99, page faults, I/O, native memory và số mapping.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Nghĩ mapping nạp toàn bộ file vào RAM | Đánh giá sai bộ nhớ và page fault. | Hiểu mapping là vùng địa chỉ ảo do OS quản lý. |
| Nghĩ mapping không có I/O | Lookup có thể chậm vì major page fault. | Đo page fault và storage I/O. |
| Cho rằng mapping luôn nhanh hơn channel | Sequential scan hoặc cold random access có thể chậm hơn. | Benchmark access pattern thực tế. |
| Dùng mapping cho journal đang append | Mapping cũ không tự mở rộng; dễ đọc sai tail. | Dùng FileChannel hoặc window protocol rõ ràng. |
| Truncate file khi mapping còn hoạt động | Reader có thể gặp lỗi truy cập vùng đã vượt EOF. | Immutable generation và reader lifetime. |
| Nghĩ đóng channel sẽ unmap buffer | Mapping có thể còn sống đến khi GC. | Quản lý lifetime, dùng Arena trên JDK phù hợp hoặc chọn channel. |
| Dùng `PRIVATE` rồi mong dữ liệu được lưu | Thay đổi chỉ là copy-on-write. | Dùng mode phù hợp với persistence requirement. |
| Dùng `force()` thay transaction | Crash có thể để record nhiều field không nhất quán. | Commit marker/journal/manifest protocol. |
| Chia sẻ một ByteBuffer mutable giữa thread | Position/limit có thể tranh chấp. | Duplicate view hoặc đồng bộ cursor. |
| Chỉ kiểm tra file size khi mở | File có thể đổi sau đó. | Pin generation hoặc giữ lock. |

## Kết luận

Memory mapping phù hợp nhất với dữ liệu có kích thước ổn định, offset xác định, được truy cập ngẫu nhiên nhiều lần và thường là read-only hoặc thuộc generation bất biến. Nó cho phép ứng dụng truy cập byte qua vùng địa chỉ được ánh xạ, tận dụng page cache và giảm một số bước copy/đọc buffer ở cấp ứng dụng. Nhưng page fault, I/O, giới hạn address space và lifetime mapping vẫn tồn tại.

`FileChannel` thường dễ kiểm soát hơn cho đọc tuần tự, append journal, file thường xuyên thay đổi và thao tác cần quản lý buffer/position rõ ràng. Dù chọn cách nào, ứng dụng vẫn phải tự thiết kế locking, versioning, checksum, commit protocol, durability và recovery. `force()` không tạo transaction; mapping không tạo snapshot; đóng channel không bảo đảm unmap `MappedByteBuffer` ngay lập tức. Hãy chọn dựa trên workload đã benchmark và mô hình vòng đời file mà ứng dụng có thể bảo đảm.
