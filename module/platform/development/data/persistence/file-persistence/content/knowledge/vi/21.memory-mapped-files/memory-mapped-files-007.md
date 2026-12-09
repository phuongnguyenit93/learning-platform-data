# Quản lý vòng đời ánh xạ trong phạm vi Java 21

Memory-mapped file cho phép ứng dụng truy cập một vùng của tệp thông qua bộ đệm được ánh xạ vào không gian địa chỉ của process. Thay vì gọi read hoặc write cho từng thao tác, chương trình dùng các phép đọc/ghi trên ByteBuffer; hệ điều hành quản lý việc đưa các trang tệp vào bộ nhớ khi cần. Cách làm này hữu ích cho truy cập ngẫu nhiên, đọc các cấu trúc nhị phân lớn hoặc chia sẻ dữ liệu tệp giữa nhiều process theo một protocol được thiết kế rõ ràng.

Tuy nhiên, ánh xạ bộ nhớ có vòng đời khác với FileChannel. Trong Java 21, đóng FileChannel không đồng nghĩa vùng đã map được unmap ngay. MappedByteBuffer có thể tiếp tục giữ mapping cho tới khi buffer và các view liên quan không còn reachable và được garbage collector xử lý. Java 21 không cung cấp API public, portable để unmap một mapping tại thời điểm tùy ý. Vì vậy, thiết kế phải giới hạn kích thước cửa sổ, kiểm soát tham chiếu, tránh truncate hoặc thay thế tệp khi còn mapping, và không xem force như một transaction nhiều trường.

Bài học này tập trung vào quản lý vòng đời ánh xạ trong Java 21: tạo mapping, dùng các map mode, đọc/ghi theo cửa sổ, phối hợp channel và buffer, xử lý force, đồng bộ thread/process, tránh lỗi khi tệp bị thay đổi, và kiểm thử hành vi trên hệ điều hành triển khai.

## 1. Memory mapping hoạt động như thế nào?

Khi gọi FileChannel.map, JVM yêu cầu hệ điều hành ánh xạ một vùng của tệp vào không gian địa chỉ của process. MappedByteBuffer cung cấp API ByteBuffer để đọc hoặc ghi vùng đó. Các trang dữ liệu có thể được nạp khi ứng dụng truy cập; không nhất thiết toàn bộ tệp được đọc ngay vào heap.

~~~text
Java application
      |
      | FileChannel.map(mode, offset, length)
      v
MappedByteBuffer
      |
      v
Virtual address range của process
      |
      v
OS page cache / file-backed pages
      |
      v
File trên filesystem
~~~

Memory mapping không có nghĩa toàn bộ tệp được sao chép vào Java heap. Mapping thường dùng không gian địa chỉ ảo và các trang do hệ điều hành quản lý. Khi truy cập trang chưa resident, có thể phát sinh page fault và I/O. Vì vậy, hiệu năng phụ thuộc vào pattern truy cập, kích thước cửa sổ, cache của hệ điều hành và filesystem.

Đối với một số tác vụ đọc ngẫu nhiên, mapping có thể giảm chi phí gọi read lặp lại. Với đọc tuần tự nhỏ hoặc ghi đơn giản, FileChannel và buffer thông thường có thể dễ dự đoán hơn. Cần benchmark bằng dữ liệu và thiết bị thực tế.

## 2. API ánh xạ trong Java 21

API cơ bản nằm ở FileChannel:

~~~java
MappedByteBuffer map(
        FileChannel.MapMode mode,
        long position,
        long size) throws IOException;
~~~

Các tham số:

- mode: chế độ ánh xạ READ_ONLY, READ_WRITE hoặc PRIVATE.
- position: offset bắt đầu trong tệp, tính bằng byte.
- size: số byte cần ánh xạ.

Trong Java 21, kết quả là MappedByteBuffer, kế thừa ByteBuffer. Capacity và index của ByteBuffer dùng int, vì vậy một mapping đơn lẻ không thể đại diện vùng lớn hơn Integer.MAX_VALUE byte. Với tệp lớn, chia thành nhiều cửa sổ có offset long và kích thước mỗi cửa sổ nằm trong giới hạn int.

Không map tệp rỗng hoặc size bằng 0 theo cách mặc định của ứng dụng. Kiểm tra size, offset và overflow trước khi gọi map.

## 3. Ba chế độ ánh xạ

| MapMode | Có thể đọc | Có thể ghi qua buffer | Ý nghĩa |
|---|---|---|---|
| READ_ONLY | Có | Không | Ánh xạ chỉ đọc; thao tác ghi ném ReadOnlyBufferException |
| READ_WRITE | Có | Có | Thay đổi qua buffer được ghi vào vùng tệp được ánh xạ |
| PRIVATE | Có | Có | Copy-on-write; thay đổi riêng của process và không ghi ngược vào tệp |

READ_ONLY phù hợp cho reader không được phép sửa dữ liệu. READ_WRITE dùng khi ứng dụng cần cập nhật trực tiếp vùng tệp và chấp nhận quản lý đồng bộ cùng durability. PRIVATE phù hợp khi muốn sửa bản sao riêng để tính toán mà không thay đổi file gốc.

Không nhầm PRIVATE với transaction hoặc snapshot bền vững. Thay đổi PRIVATE không phải dữ liệu đã commit và không được dùng làm nguồn phục hồi.

## 4. Tạo mapping có kiểm tra phạm vi

Trước khi map, kiểm tra offset và length không âm, không tràn khi cộng, và vùng đọc nằm trong kích thước tệp. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static MappedByteBuffer mapReadOnly(
        Path path, long offset, int length) throws IOException {

    if (offset < 0 || length <= 0) {
        throw new IllegalArgumentException("Vùng map không hợp lệ");
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long end;
        try {
            end = Math.addExact(offset, (long) length);
        } catch (ArithmeticException e) {
            throw new IllegalArgumentException("Offset bị overflow", e);
        }

        if (end > channel.size()) {
            throw new IOException("Vùng map vượt kích thước tệp");
        }

        return channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                length);
    }
}
~~~

Mapping vẫn hợp lệ sau khi channel đã đóng; việc đóng channel giải phóng channel nhưng không bảo đảm unmap MappedByteBuffer. Buffer được trả về vẫn giữ mapping và phải được quản lý như một tài nguyên có vòng đời riêng.

Hàm trên cố ý nhận length kiểu int để thể hiện giới hạn của một mapping Java 21. Nếu ứng dụng nhận size từ metadata không tin cậy, phải kiểm tra giới hạn trước khi ép kiểu từ long sang int.

## 5. Đọc dữ liệu bằng absolute access

ByteBuffer có position, limit và mark. Các thao tác relative get/put thay đổi position; nếu nhiều hàm cùng dùng một buffer, trạng thái cursor có thể ảnh hưởng lẫn nhau.

Với record có offset cố định, absolute access thường dễ kiểm soát:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;

static long readSequence(MappedByteBuffer mapped, int offset) {
    ByteBuffer view = mapped.duplicate()
            .order(ByteOrder.BIG_ENDIAN);
    return view.getLong(offset);
}
~~~

duplicate tạo buffer view có position/limit riêng nhưng dùng chung bytes với mapping gốc. Nó không tạo bản sao dữ liệu. Nếu một thread ghi qua mapping, thread khác đọc view vẫn có thể thấy thay đổi theo semantics bộ nhớ và hệ điều hành; duplicate không phải snapshot.

Chọn byte order rõ ràng trong format. Không dựa vào byte order mặc định nếu file có thể được đọc trên JVM hoặc nền tảng khác.

## 6. Vòng đời của FileChannel và MappedByteBuffer

Hai đối tượng có vòng đời riêng:

~~~text
FileChannel.open
      |
      v
FileChannel.map
      |
      +----> FileChannel có thể close
      |
      v
MappedByteBuffer vẫn giữ mapping
      |
      v
Buffer và view không còn reachable
      |
      v
GC/cleaner có thể giải phóng mapping
~~~

Đóng FileChannel bằng try-with-resources là cần thiết để giải phóng channel, nhưng không phải thao tác unmap. MappedByteBuffer và mapping của nó tiếp tục hợp lệ cho tới khi buffer được garbage-collected theo hợp đồng API.

Java 21 không có phương thức public như close hoặc unmap trên MappedByteBuffer. Không viết wrapper AutoCloseable rồi tuyên bố close() đã unmap nếu wrapper chỉ đóng FileChannel hoặc xóa một reference.

Java 22 bổ sung overload FileChannel.map nhận Arena và trả về MemorySegment, cho phép gắn vòng đời mapping với Arena. API đó không có trong Java 21; không dùng ví dụ dựa trên Arena khi biên dịch hoặc triển khai với JDK 21.

## 7. Vì sao không nên dựa vào unmap bằng reflection hoặc Unsafe?

Một số giải pháp cũ gọi các API nội bộ như Cleaner hoặc Unsafe.invokeCleaner để ép unmap. Đây không phải API public, portable được Java 21 cam kết. Chúng có thể bị chặn bởi module encapsulation, thay đổi giữa các bản JDK hoặc gây lỗi nếu một thread vẫn đang dùng buffer.

Nếu buộc phải dùng cơ chế nội bộ trong một ứng dụng được kiểm soát chặt, đó là quyết định phụ thuộc JDK và phải có test riêng. Với thiết kế portable, hãy:

- Giữ số mapping đồng thời ở mức giới hạn.
- Chia tệp thành cửa sổ có kích thước phù hợp.
- Không giữ view hoặc slice lâu hơn nhu cầu.
- Đóng channel khi không cần thao tác channel nữa.
- Để buffer trở nên unreachable sau khi mọi reader kết thúc.
- Không yêu cầu xóa hoặc thay thế file ngay lập tức sau khi bỏ reference.

Garbage collection không có thời điểm chạy xác định. Không thể dùng việc gán null làm bằng chứng rằng file mapping đã được giải phóng.

## 8. Cẩn trọng với slice và duplicate

slice và duplicate tạo view mới trên cùng vùng dữ liệu. Chúng có cursor riêng nhưng chia sẻ nội dung:

~~~java
MappedByteBuffer root = channel.map(
        FileChannel.MapMode.READ_ONLY, offset, length);

ByteBuffer header = root.duplicate();
header.position(0);
header.limit(64);
ByteBuffer headerView = header.slice();

ByteBuffer payloadView = root.duplicate();
payloadView.position(64);
payloadView = payloadView.slice();
~~~

Khi một view còn được sử dụng, phải xem mapping gốc vẫn đang được giữ. Không giữ các view trong cache lâu dài nếu mục tiêu là giải phóng mapping. Cũng không giả định xóa reference của root sẽ giải phóng mapping khi các view vẫn còn.

Không chia sẻ cùng một ByteBuffer cursor cho nhiều thread mà không đồng bộ. Dù nội dung được ánh xạ, các trường position, limit và mark của một buffer không phải cơ chế điều phối thread.

## 9. Map tệp lớn bằng cửa sổ

Vì một MappedByteBuffer bị giới hạn bởi int capacity, tệp lớn cần chia cửa sổ. Ví dụ, dùng cửa sổ 64 MiB:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;

static void scan(FileChannel channel, long fileSize)
        throws IOException {
    final int windowSize = 64 * 1024 * 1024;
    long offset = 0;

    while (offset < fileSize) {
        long remaining = fileSize - offset;
        int length = (int) Math.min(remaining, windowSize);

        MappedByteBuffer window = channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                length);

        processWindow(window, offset);
        offset = Math.addExact(offset, length);
    }
}

static void processWindow(
        MappedByteBuffer window, long fileOffset) {
    // Parse record trong phạm vi window.
}
~~~

Kích thước 64 MiB chỉ là ví dụ, không phải giá trị tối ưu chung. Chọn theo pattern truy cập, số mapping đồng thời, address space, page cache và giới hạn vận hành. Trên hệ thống 32-bit, không gian địa chỉ còn hạn chế hơn nhiều; ứng dụng production hiện đại thường dùng JVM 64-bit.

Trong code thật, cần bảo đảm record không bị cắt ở ranh giới cửa sổ. Có thể:

- Chọn cửa sổ theo boundary record đã biết.
- Mang phần bytes cuối chưa đủ sang cửa sổ kế tiếp.
- Dùng header length để xác định record tiếp tục qua boundary.
- Tạo overlap nhỏ nếu format cho phép và parser có thể loại phần trùng.

Không bỏ qua phần cuối của cửa sổ chỉ vì record chưa đủ bytes; nếu không, dữ liệu hợp lệ có thể bị hiểu nhầm là thiếu.

## 10. Quản lý nhiều cửa sổ đang sống

Map từng cửa sổ rồi giữ tất cả trong List có thể làm số mapping và virtual address tăng không giới hạn. Một reader tuần tự nên xử lý xong cửa sổ trước khi tạo thêm nhiều cửa sổ mới.

Một số chính sách:

| Chính sách | Khi phù hợp | Giới hạn |
|---|---|---|
| Một cửa sổ tại một thời điểm | Scan tuần tự | Không phù hợp khi cần truy cập ngược |
| LRU window cache | Truy cập ngẫu nhiên theo vùng | Evict không đồng nghĩa unmap tức thì |
| Giới hạn số mapping | Dịch vụ chạy lâu | Cần xử lý khi cache đầy |
| Mapping theo request | Request có phạm vi nhỏ | Phải tránh giữ buffer trong object sống lâu |
| FileChannel read/write | Cần giải phóng tài nguyên xác định | Có thể có overhead I/O/copy khác |

LRU chỉ bỏ reference khỏi cache. Nó không bảo đảm mapping được unmap ngay. Nếu ứng dụng phải thay thế/xóa tệp theo thời điểm chính xác, cân nhắc không dùng memory mapping trong đường xử lý đó.

## 11. Ghi dữ liệu qua READ_WRITE mapping

READ_WRITE cho phép cập nhật bytes trong vùng được ánh xạ:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateCounter(Path path, long offset, long value)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        if (offset < 0) {
            throw new IOException("Offset counter không hợp lệ");
        }
        long end;
        try {
            end = Math.addExact(offset, (long) Long.BYTES);
        } catch (ArithmeticException e) {
            throw new IOException("Offset counter bị overflow", e);
        }
        if (end > channel.size()) {
            throw new IOException("Offset counter không hợp lệ");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_WRITE,
                offset,
                Long.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);
        mapped.putLong(0, value);
        mapped.force();
    }
}
~~~

Ví dụ minh họa cập nhật một trường đơn giản và dùng Math.addExact để phát hiện overflow của offset. Việc ghi một long không nên được xem là atomic transaction trên mọi filesystem hoặc kiến trúc. Nếu process khác đồng thời đọc/ghi, cần lock và protocol record riêng.

Sau force, mapping yêu cầu các thay đổi được ghi về storage theo semantics API. Điều đó không tự bảo đảm một cập nhật nhiều trường là nguyên tử hoặc mọi reader thấy các trường cùng thời điểm.

## 12. force và ý nghĩa durability

MappedByteBuffer.force() yêu cầu ghi các thay đổi đã thực hiện trong mapping ra thiết bị lưu trữ. Java 21 cũng có overload force(index, length) để yêu cầu force một vùng:

~~~java
mapped.force();
mapped.force(0, 4096);
~~~

Khi dùng overload theo vùng, index và length phải nằm trong capacity. Dùng overload không tham số khi cần force toàn bộ vùng mapping đã sửa.

Force có những giới hạn:

- Không tạo transaction cho nhiều trường hoặc nhiều record.
- Không bảo đảm một write nhiều byte không bị torn khi mất điện.
- Không thay thế checksum hoặc commit marker.
- Không tự đồng bộ directory entry sau rename/create.
- Không bảo đảm các process khác quan sát thay đổi ngay lập tức trên mọi filesystem.
- Không làm cho một mapping PRIVATE trở thành dữ liệu bền vững.

Với READ_ONLY, không có thay đổi cần ghi. Với PRIVATE, thay đổi copy-on-write không được ghi ngược vào file gốc.

## 13. Phân biệt force của mapping và force của channel

FileChannel.force(boolean metaData) áp dụng cho thay đổi qua channel. MappedByteBuffer.force áp dụng cho nội dung đã thay đổi qua mapping. Nếu một ứng dụng trộn hai cách ghi, cần xác định rõ vùng dữ liệu nào được cập nhật bằng API nào và force tương ứng.

Ví dụ:

~~~text
FileChannel.write(...)  -> FileChannel.force(...)
MappedByteBuffer.put()  -> MappedByteBuffer.force(...)
~~~

Không cho rằng FileChannel.force(true) là thay thế tự động cho MappedByteBuffer.force trên mọi mapping đang tồn tại, hoặc ngược lại. Thiết kế nên giữ một đường ghi thống nhất cho từng vùng dữ liệu.

Ngay cả khi force trả về thành công, mức bảo đảm qua power loss còn phụ thuộc filesystem, thiết bị, cache controller và nền tảng. Với yêu cầu durability mạnh, phải kiểm thử trên môi trường triển khai và mô tả chính xác giới hạn.

## 14. MappedByteBuffer không phải transaction

Một record có nhiều trường:

~~~text
balance
version
checksum
commit marker
~~~

Nếu writer cập nhật lần lượt balance, version, checksum và marker, process có thể dừng giữa các thao tác. Reader có thể thấy trạng thái trộn cũ/mới hoặc record có checksum không hợp lệ.

Memory mapping chỉ cung cấp cách truy cập bytes. Nó không cung cấp transaction, rollback, write-ahead log hay commit protocol. Với dữ liệu quan trọng, hãy dùng:

- Append-only record có length và checksum.
- Double-slot record có generation và checksum.
- Journal/redo log có commit record.
- Immutable generation và manifest pointer.
- Lock hoặc atomic protocol cho nhiều writer.

Reader chỉ chấp nhận record khi framing, version, checksum và commit state đều hợp lệ.

## 15. Mẫu record có checksum và commit marker

Một format minh họa:

~~~text
+-----------+----------+----------+----------+--------------+
| generation| length   | payload  | checksum | commit marker|
+-----------+----------+----------+----------+--------------+
~~~

Quy tắc:

1. Ghi payload và metadata.
2. Ghi checksum sau khi tính từ bytes thực tế.
3. Force vùng record theo protocol.
4. Ghi commit marker cuối cùng.
5. Force marker.
6. Reader chỉ chấp nhận record có marker hợp lệ và checksum đúng.

Đây là một protocol cần được thiết kế theo alignment, atomicity và semantics của nền tảng. Không giả định một marker byte đơn lẻ luôn được ghi nguyên tử trên mọi thiết bị. Nếu cần bảo đảm mạnh hơn, dùng hai slot hoặc journal có sequence và checksum, rồi kiểm thử crash ở từng bước.

## 16. Double-slot cho metadata nhỏ

Một cách tránh ghi đè metadata đang hoạt động là giữ hai slot:

~~~text
slot A: generation 41, checksum hợp lệ
slot B: generation 42, checksum hợp lệ
active pointer: B
~~~

Khi cập nhật:

1. Xác định slot không active.
2. Ghi generation mới vào slot đó.
3. Ghi checksum.
4. Force slot.
5. Công bố sequence/active marker theo protocol.
6. Reader xác minh cả slot và marker trước khi chọn.

Nếu process dừng trước bước công bố, slot active cũ vẫn hợp lệ. Nếu dừng sau công bố, reader xác minh slot mới. Cần quy định rõ cách xử lý hai slot cùng sequence nhưng khác nội dung.

Double-slot giảm phạm vi cập nhật nhưng không tự tạo atomicity tuyệt đối. Phải chọn trường commit marker, alignment và force ordering phù hợp với môi trường thực tế.

## 17. Đồng bộ nhiều thread

MappedByteBuffer không tự bảo vệ dữ liệu khỏi race condition. ByteBuffer position/limit không thread-safe; hai thread có thể cùng ghi vào một vùng hoặc một thread đọc khi thread khác đang cập nhật.

Các cách điều phối:

- Một writer thread sở hữu mapping.
- ReentrantLock bao quanh toàn bộ record update và validation.
- Chia vùng file để mỗi thread sở hữu vùng không overlap.
- Dùng sequence/version protocol để reader phát hiện record đang được cập nhật.
- Dùng immutable record và publish pointer sau khi ghi xong.

Không chỉ khóa từng put nếu một record gồm nhiều trường. Lock phải bao trùm toàn bộ thao tác logic mà reader cần thấy như một đơn vị.

## 18. Đồng bộ giữa nhiều process

Hai JVM cùng map một file có thể cùng truy cập vùng dữ liệu. FileLock có thể dùng để phối hợp process:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withExclusiveLock(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
                 lockPath,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

Lock file phải có đường dẫn ổn định và không được thay thế khi process đang giữ lock. Trong cùng JVM, cần local mutex để tránh các thread cùng cố lấy overlapping lock trên cùng file region.

FileLock không tự ngăn một process không tuân thủ protocol ghi vào mapped region. Trên nhiều nền tảng, lock có tính advisory. Mọi reader/writer liên quan phải tuân thủ cùng quy tắc và filesystem phải được kiểm thử. Không xem FileLock như cơ chế bảo vệ chống process độc hại.

## 19. File truncation khi còn mapping

Truncate một tệp khi vùng đó đang được map là tình huống nguy hiểm. MappedByteBuffer có thể trở nên không truy cập được một phần hoặc toàn bộ. Hành vi cụ thể và loại lỗi phụ thuộc hệ điều hành; có môi trường có thể ném exception khi truy cập, có môi trường có thể gây lỗi ở cấp process.

Quy tắc vận hành:

- Không truncate file khi còn reader/writer có mapping.
- Không shrink segment đã sealed.
- Dùng generation mới thay vì chỉnh kích thước file đang hoạt động.
- Dừng writer và thu hồi mọi reader lease trước khi truncate.
- Nếu không thể chứng minh mapping đã được giải phóng, không phụ thuộc vào thao tác truncate ngay lập tức trong Java 21.

Đặc biệt, không cắt file về kích thước nhỏ hơn vùng mapping rồi tiếp tục dùng buffer cũ.

## 20. Replace, rename và delete file đang được map

Hành vi khi rename hoặc delete file có mapping khác nhau giữa các hệ điều hành. Trên một số nền tảng, mapping vẫn hoạt động sau khi tên file bị thay thế; trên nền tảng khác, file handle hoặc mapping có thể ngăn việc xóa/replace. Không dựa vào một hành vi cụ thể nếu ứng dụng chạy đa nền tảng.

Thiết kế an toàn hơn:

1. Ghi dữ liệu vào file/generation mới.
2. Force và xác minh.
3. Công bố pointer hoặc manifest mới.
4. Đợi reader cũ kết thúc theo lease/pin.
5. Chỉ cleanup generation cũ khi không còn mapping liên quan và retention cho phép.

Nếu cần delete ngay, Java 21 không có API portable để yêu cầu unmap tức thì. Có thể phải thiết kế lại để dùng FileChannel read/write hoặc chuyển sang API phù hợp ở một JDK mới hơn sau khi đánh giá migration.

## 21. Tệp tăng kích thước sau khi map

Mapping chỉ bao phủ offset và size đã yêu cầu. Nếu file được append thêm bytes sau đó, mapping hiện tại không tự mở rộng capacity. Muốn truy cập vùng mới, tạo mapping mới cho range mới.

Nếu một process khác append file trong lúc reader đang map:

- Reader cần watermark hoặc committed length để biết vùng nào đã commit.
- Không đọc vùng đang được writer mở rộng nếu protocol không cho phép.
- Không dùng channel.size() tại một thời điểm làm bằng chứng mọi bytes tới đó đã được commit.
- Reader mới map cửa sổ sau khi xác minh manifest/journal.

Với append-only log, writer nên công bố committed length hoặc sequence sau khi record hoàn chỉnh và force theo policy. Reader chỉ scan tới watermark đã được công bố.

## 22. load và isLoaded

MappedByteBuffer có các phương thức load() và isLoaded():

- load() yêu cầu nạp các trang vào bộ nhớ chính.
- isLoaded() là kiểm tra mang tính ước lượng về việc các trang đang resident.

Đây không phải cơ chế khóa trang vĩnh viễn. Hệ điều hành vẫn có thể thu hồi trang sau đó. Không dùng isLoaded() làm điều kiện correctness hoặc durability. load() có thể gây I/O và tốn thời gian; chỉ dùng khi benchmark cho thấy preloading có lợi.

## 23. Giới hạn bộ nhớ và page cache

Mapped file không nằm hoàn toàn trong Java heap, nhưng vẫn tiêu thụ tài nguyên:

- Virtual address space của process.
- Page table entries.
- Page cache và bộ nhớ vật lý khi trang được truy cập.
- Kernel bookkeeping cho mapping.
- File descriptor/channel trong thời gian mở.
- Số mapping và chi phí page fault.

Vì vậy, một ứng dụng có thể không tăng heap nhưng vẫn gặp áp lực memory hoặc address space. Theo dõi RSS, virtual size, page faults, số mapping, số file descriptor và latency I/O.

Không map hàng nghìn file nhỏ hoặc hàng trăm cửa sổ lớn mà không có giới hạn. Chọn chiến lược cửa sổ và cache dựa trên đo đạc.

## 24. Lựa chọn giữa memory mapping và FileChannel

| Nhu cầu | Lựa chọn thường phù hợp |
|---|---|
| Đọc ngẫu nhiên trên file ổn định, lớn | Memory mapping có thể phù hợp |
| Đọc/ghi tuần tự theo batch | FileChannel với ByteBuffer |
| Cần đóng tài nguyên xác định | FileChannel read/write |
| Cần cập nhật nhiều trường nguyên tử | Transaction/journal protocol, không chỉ mapping |
| Cần thay/xóa file nhanh trên nhiều OS | Tránh mapping dài hạn |
| Cần truy cập file lớn hơn 2 GiB | Nhiều mapping windows trong Java 21 |
| Cần copy-on-write tạm thời | MapMode.PRIVATE |
| Cần durability mạnh có kiểm chứng | Protocol force/commit và test trên filesystem thật |

Không chọn memory mapping chỉ vì API trông giống truy cập mảng. Hãy đo hiệu năng và tính toán chi phí vòng đời.

## 25. Cách quản lý vòng đời theo request

Một request nên giữ mapping trong phạm vi ngắn:

~~~text
Request begins
    |
    v
Acquire reader lease / snapshot handle
    |
    v
Open FileChannel
    |
    v
Map bounded window
    |
    v
Read and validate records
    |
    v
Drop all buffer views
    |
    v
Close FileChannel
    |
    v
Release reader lease
~~~

Thứ tự drop reference trong Java chỉ làm buffer đủ điều kiện cho GC; không chứng minh mapping đã unmap trước khi request kết thúc. Reader lease giúp hệ thống biết generation nào còn được dùng ở mức ứng dụng, nhưng lease cũng không thay thế cơ chế giải phóng mapping của JVM.

Nếu cleanup cần chắc chắn file cũ không còn mapping, Java 21 portable API không cung cấp bằng chứng trực tiếp. Có thể dùng process lifecycle boundary, chờ GC theo chính sách không đảm bảo tức thì, hoặc tránh memory mapping cho những file cần replace/delete đúng hạn.

## 26. Tránh giữ mapping trong static cache

Static field, singleton, ThreadLocal, cache không giới hạn hoặc lambda giữ buffer có thể kéo dài vòng đời mapping:

~~~java
import java.nio.MappedByteBuffer;
import java.util.Map;

final class MappingCache {
    private static final Map<String, MappedByteBuffer> CACHE =
            new java.util.concurrent.ConcurrentHashMap<>();
}
~~~

Ví dụ này giữ buffer cho tới khi entry bị xóa và không còn reference nào khác. Nếu key tăng không giới hạn, mapping có thể tích tụ lâu dài.

Nếu cần cache:

- Giới hạn số entry và tổng kích thước mapping.
- Không giữ duplicate/slice ngoài cache mà không theo dõi.
- Có reader lease hoặc reference count cho logic ứng dụng.
- Evict buffer khi không còn reader.
- Không giả định evict đồng nghĩa unmap tức thì.
- Theo dõi số mapping và bộ nhớ native/virtual.

## 27. Kiểm tra alignment và cấu trúc nhị phân

FileChannel.map nhận byte offset. Không phải mọi định dạng record đều bắt đầu tại boundary phù hợp cho mọi kiểu truy cập. Với cấu trúc nhị phân:

- Quy định byte order.
- Quy định alignment của trường nhiều byte.
- Kiểm tra offset trước khi get/put.
- Không để record vượt capacity cửa sổ.
- Dùng duplicate/slice cho cursor riêng.
- Validate version và length trước khi đọc payload.

Nếu dùng VarHandle hoặc thao tác nguyên tử trên vùng ByteBuffer, cần kiểm tra alignment và memory ordering theo API cụ thể. Không giả định putLong thông thường là atomic giữa các thread hoặc process.

## 28. Mapped file và memory visibility

Khi một process thay đổi nội dung file hoặc mapping, thời điểm thay đổi được process khác quan sát có thể phụ thuộc hệ điều hành và filesystem. Java không đưa ra một cam kết portable rằng mọi thay đổi xuất hiện ngay lập tức cho mọi mapping khác.

Muốn chia sẻ dữ liệu giữa process:

1. Định nghĩa record format và commit marker.
2. Dùng lock/sequencer hoặc protocol không khóa đã được chứng minh.
3. Writer hoàn tất record rồi công bố watermark.
4. Reader đọc watermark và chỉ chấp nhận record đã commit.
5. Kiểm tra checksum và version.
6. Test trên filesystem và OS mục tiêu.

Không dùng sleep hoặc polling thời gian cố định để thay cho protocol visibility.

## 29. An toàn khi tệp có thể bị thay đổi bên ngoài

MappedByteBuffer giả định vùng file được quản lý ổn định. Nếu process khác truncate, overwrite hoặc thay thế file ngoài protocol, mapping có thể đọc nội dung không nhất quán hoặc trở nên inaccessible.

Đối với kho dữ liệu quan trọng:

- Giới hạn quyền ghi của thư mục.
- Chỉ một writer protocol được phép sửa file.
- Dùng immutable generation cho dữ liệu đã công bố.
- Dùng lock file ổn định cho coordination.
- Gắn checksum và generation vào metadata.
- Không tin file path hoặc length do manifest không xác minh.
- Chặn startup nếu file bị thay đổi ngoài commit protocol.

Lock chỉ bảo vệ các process hợp tác. Nếu có công cụ bên ngoài sửa file trực tiếp, cần quyền filesystem và quy trình vận hành để ngăn việc đó.

## 30. Kiểm thử vòng đời mapping

Các test nên bao gồm:

- Map READ_ONLY và xác minh put bị từ chối.
- Map READ_WRITE, ghi, force, đóng channel rồi đọc lại bằng channel mới.
- Map PRIVATE, ghi rồi xác minh file gốc không đổi.
- Map range đầu, giữa và cuối file.
- Từ chối offset âm, length bằng 0 và range overflow.
- Từ chối mapping vượt EOF theo policy reader.
- Scan file lớn bằng nhiều cửa sổ.
- Record đi qua ranh giới cửa sổ.
- Giữ slice sau khi bỏ root reference và kiểm tra vòng đời ở mức ứng dụng.
- Đóng channel nhưng tiếp tục đọc mapping còn reachable.
- Mô phỏng reader lease còn sống khi publisher tạo generation mới.
- Ngăn truncate khi reader mapping còn hoạt động.
- Kiểm tra replace/delete trên Windows và Linux triển khai.
- Kiểm tra force và reopen sau khi process kết thúc bình thường.
- Chạy crash test ở giữa record update và xác minh checksum/commit marker.
- Hai thread cùng cập nhật vùng record có và không có lock.
- Hai process cùng truy cập file theo lock protocol.

Không dùng một test unit trên một OS để kết luận mapping có cùng hành vi trên mọi nền tảng. Các tình huống truncate, rename, delete và visibility cần integration test trên từng môi trường hỗ trợ.

## 31. Những sai lầm thường gặp

- **Nghĩ đóng FileChannel sẽ unmap:** mapping vẫn tồn tại tới khi buffer được garbage-collected.
- **Gọi null là đã giải phóng mapping:** GC không chạy theo thời điểm xác định.
- **Dùng API nội bộ để unmap mà không đánh giá rủi ro:** có thể hỏng khi đổi JDK hoặc module policy.
- **Map toàn bộ file lớn:** vượt giới hạn capacity hoặc tạo áp lực address space. Chia cửa sổ.
- **Giữ mọi cửa sổ trong cache vô hạn:** mapping tích tụ dù heap không tăng nhiều.
- **Truncate file đang map:** vùng mapping có thể inaccessible và hành vi phụ thuộc OS.
- **Coi force là transaction:** nhiều trường vẫn có thể được cập nhật dở dang. Dùng journal/commit protocol.
- **Dùng PRIVATE như dữ liệu bền vững:** thay đổi không được ghi vào file gốc.
- **Chia sẻ cùng buffer cursor giữa thread:** position/limit có thể race. Dùng view riêng và đồng bộ nội dung.
- **Cho rằng FileLock tự chặn mọi mapped write:** process không tuân thủ protocol vẫn có thể sửa dữ liệu.
- **Dùng isLoaded làm điều kiện correctness:** đây chỉ là thông tin ước lượng về residency.
- **Giả định mọi OS xử lý delete/rename giống nhau:** cần kiểm thử trên nền tảng triển khai.

## 32. Quy trình vận hành đề xuất

Một quy trình quản lý mapping trong Java 21 có thể thực hiện:

1. Xác định file có ổn định trong suốt thời gian mapping hay không.
2. Chọn READ_ONLY, READ_WRITE hoặc PRIVATE theo mục đích.
3. Mở FileChannel với quyền tối thiểu cần thiết.
4. Kiểm tra file size, offset, length và overflow.
5. Chia file thành các cửa sổ nhỏ hơn hoặc bằng giới hạn ByteBuffer.
6. Map một cửa sổ và đặt byte order rõ ràng.
7. Đọc/ghi bằng absolute access hoặc buffer view có cursor riêng.
8. Xác minh framing, version, checksum và commit state.
9. Đồng bộ thread/process bằng lock hoặc protocol đã kiểm chứng.
10. Gọi force khi protocol yêu cầu ghi thay đổi mapping xuống storage.
11. Kết thúc mọi thao tác, bỏ các view không còn dùng và đóng FileChannel.
12. Giữ generation không bị truncate/replace cho tới khi reader lease kết thúc.
13. Theo dõi mapping, page fault, RSS, virtual size và file descriptor.
14. Cleanup theo retention; không phụ thuộc unmap tức thì trong Java 21.
15. Chạy integration test trên OS/filesystem thực tế.

Nếu yêu cầu bắt buộc là unmap có thời điểm xác định, Java 21 không cung cấp API public portable để đáp ứng. Hãy chọn FileChannel read/write hoặc điều chỉnh kiến trúc để không cần thay thế file khi mapping còn tồn tại.

## Kết luận

Trong Java 21, MappedByteBuffer là một view trên vùng file-backed memory có vòng đời riêng với FileChannel. Đóng channel không unmap mapping; mapping được giải phóng khi buffer không còn reachable và GC xử lý, nhưng thời điểm đó không xác định. Vì vậy, ứng dụng nên map theo cửa sổ có giới hạn, quản lý mọi view, không truncate hoặc thay thế file đang được map, và dùng lock/lease để phối hợp reader với writer. force giúp yêu cầu ghi thay đổi mapping xuống storage nhưng không tạo transaction hoặc bảo đảm atomicity cho nhiều trường. Với dữ liệu quan trọng, kết hợp checksum, generation, manifest và commit protocol; kiểm thử hành vi trên đúng OS/filesystem triển khai và tránh phụ thuộc vào unmap tức thì.
