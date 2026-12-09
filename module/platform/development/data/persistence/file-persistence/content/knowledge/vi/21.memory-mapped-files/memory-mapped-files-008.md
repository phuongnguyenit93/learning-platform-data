# Xử lý giới hạn tài nguyên và lỗi khi truy cập vùng ánh xạ

Memory-mapped file cho phép ứng dụng truy cập byte trong tệp thông qua vùng nhớ được ánh xạ vào không gian địa chỉ của tiến trình. Cách này thuận tiện cho đọc ngẫu nhiên, truy cập cấu trúc dữ liệu lớn và chia sẻ dữ liệu giữa các tiến trình. Tuy nhiên, ánh xạ không biến toàn bộ tệp thành RAM và cũng không loại bỏ giới hạn của JVM, hệ điều hành hay filesystem.

Một lệnh map thành công chỉ cho biết hệ điều hành đã thiết lập vùng ánh xạ. Các trang dữ liệu có thể chỉ được nạp khi ứng dụng chạm tới chúng. Vì vậy, lỗi có thể xuất hiện lúc tạo mapping, lúc truy cập một trang, khi tệp bị truncate, khi thiết bị lưu trữ gặp lỗi hoặc khi tiến trình đã dùng quá nhiều không gian địa chỉ và tài nguyên mapping.

Khi dùng Java, cần phân biệt giới hạn của MappedByteBuffer với giới hạn thực tế của hệ điều hành. MappedByteBuffer có capacity kiểu int nên một mapping đơn lẻ bị giới hạn bởi Integer.MAX_VALUE byte. FileChannel vẫn dùng vị trí và kích thước kiểu long, vì vậy tệp lớn cần được chia thành các cửa sổ nhỏ hoặc dùng API MemorySegment/Arena trên JDK mới. Ngoài ra, mapping còn phụ thuộc vào không gian địa chỉ ảo, số lượng mapping, bộ nhớ khả dụng, giới hạn file, quyền truy cập và cách hệ điều hành xử lý file đang bị thay đổi.

Bài học này trình bày các giới hạn đó, cách nhận diện lỗi, thiết kế windowed mapping, quản lý vòng đời mapping, phối hợp writer/reader và kiểm tra durability. Mục tiêu là truy cập vùng ánh xạ có giới hạn rõ ràng, có thể phục hồi và không làm hỏng dữ liệu khi hệ thống cạn tài nguyên hoặc gặp lỗi I/O.

## 1. Mapping hoạt động như thế nào?

Khi gọi FileChannel.map(), JVM yêu cầu hệ điều hành ánh xạ một vùng của file vào không gian địa chỉ ảo của tiến trình. Ứng dụng đọc/ghi vùng đó qua buffer hoặc memory segment:

~~~text
Java application
      |
      | FileChannel.map(...)
      v
JVM / Java NIO
      |
      | request mapping
      v
Operating system virtual memory manager
      |
      +---- virtual address range
      |
      +---- page table entries
      |
      +---- file-backed pages / page cache
                    |
                    v
               filesystem
                    |
                    v
               storage device
~~~

Mapping chủ yếu tạo một vùng địa chỉ ảo có liên hệ với byte range của file. Không nhất thiết mọi byte đều được đọc vào RAM ngay lúc map. Khi ứng dụng truy cập trang chưa resident, CPU phát sinh page fault để hệ điều hành nạp trang từ page cache hoặc thiết bị lưu trữ.

Điều này tạo ra hai thời điểm có thể phát sinh lỗi:

- **Lúc tạo mapping:** hệ điều hành hoặc JVM không thể cấp vùng địa chỉ, file không hợp lệ, channel không có quyền phù hợp hoặc kích thước mapping vượt giới hạn API.
- **Lúc truy cập mapping:** page fault cần đọc dữ liệu nhưng filesystem/thiết bị gặp lỗi, file đã bị truncate hoặc vùng nhớ không còn hợp lệ theo vòng đời mapping.

Do đó, map thành công không đồng nghĩa toàn bộ file đã được đọc, kiểm tra hoặc bảo đảm truy cập được.

## 2. Phân biệt kích thước file, vùng ánh xạ và RAM

Ba đại lượng thường bị nhầm lẫn:

| Đại lượng | Ý nghĩa | Điều cần nhớ |
|---|---|---|
| File size | Số byte logic của tệp | Có thể lớn hơn RAM và lớn hơn giới hạn một buffer |
| Mapping size | Số byte trong một vùng địa chỉ được ánh xạ | Tiêu thụ không gian địa chỉ ảo và metadata của hệ điều hành |
| Resident set / RSS | Các trang hiện đang nằm trong RAM của tiến trình | Thay đổi theo page fault, eviction và workload |

Một file 40 GB không nhất thiết cần 40 GB RAM để map. Nhưng nó vẫn cần một vùng địa chỉ đủ lớn, các page table entry và tài nguyên kernel. Nếu ứng dụng truy cập toàn bộ file, nhiều trang có thể trở thành resident hoặc cạnh tranh với page cache của các workload khác.

Mapping không phải cách “né” giới hạn bộ nhớ. Nó thay đổi cách quản lý và nạp dữ liệu; tổng tài nguyên hệ thống vẫn hữu hạn.

## 3. Các giới hạn tài nguyên cần theo dõi

### Không gian địa chỉ ảo

Mỗi tiến trình có không gian địa chỉ ảo hữu hạn. JVM heap, metaspace, thread stack, direct buffer, native library, shared library và file mapping đều cần vùng địa chỉ. Một JVM 32-bit có không gian địa chỉ hạn chế hơn đáng kể; nhiều mapping nhỏ hoặc heap lớn có thể làm vùng liên tục còn trống bị phân mảnh.

### Số lượng mapping và metadata kernel

Mỗi mapping cần metadata của hệ điều hành. Một ứng dụng tạo hàng chục nghìn mapping nhỏ có thể gặp giới hạn kernel hoặc chi phí quản lý lớn dù tổng dung lượng mapping không cao.

### Bộ nhớ vật lý và page cache

Truy cập ngẫu nhiên trên một file lớn có thể tạo nhiều page fault. Nếu working set vượt RAM, hệ điều hành phải liên tục nạp và đẩy trang, gây latency tăng và I/O amplification.

### File descriptor và handle

FileChannel thường gắn với file descriptor/handle. Mở nhiều channel cùng lúc có thể chạm giới hạn process hoặc hệ điều hành. Đóng channel là cần thiết, nhưng với MappedByteBuffer, đóng channel không đồng nghĩa mapping đã được unmap.

### Giới hạn filesystem và storage

File có thể bị giới hạn bởi quota, dung lượng volume, kích thước tối đa của filesystem hoặc quyền truy cập. Tạo mapping không bảo đảm thiết bị còn đủ chỗ cho các lần ghi dirty page sau đó.

### Giới hạn container

Trong container, giới hạn memory, file descriptor và cgroup có thể thấp hơn giới hạn của host. Theo dõi host RAM đơn thuần có thể không phản ánh tài nguyên mà process thực sự được phép sử dụng.

## 4. Giới hạn của MappedByteBuffer

MappedByteBuffer kế thừa ByteBuffer, có capacity kiểu int. Với API truyền thống FileChannel.map(MapMode, position, size), một vùng mapping đơn lẻ không thể lớn hơn Integer.MAX_VALUE byte.

Điều này không có nghĩa toàn bộ file phải nhỏ hơn 2 GB. FileChannel dùng long cho position và size; ứng dụng có thể ánh xạ nhiều cửa sổ nhỏ, mỗi cửa sổ nằm trong giới hạn của buffer.

Các điểm cần nhớ:

- Không ép kích thước file long thành int trước khi kiểm tra.
- Không map toàn bộ file lớn chỉ vì channel.size() trả về long.
- Không giả định mapping nhỏ luôn thành công; hệ điều hành vẫn có thể hết address space hoặc mapping resource.
- Không giữ mọi MappedByteBuffer của mọi cửa sổ trong một collection nếu không cần.
- Không dựa vào GC để giải phóng mapping đúng thời điểm.

## 5. Kiểm tra range trước khi map

Trước khi map, xác minh position, size, end offset và kích thước file. Phép cộng position + size có thể overflow long, vì vậy cần dùng Math.addExact hoặc phép kiểm tra tương đương.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.MappedByteBuffer;

static MappedByteBuffer mapReadOnly(
        FileChannel channel, long position, long size) throws IOException {
    if (position < 0 || size < 0) {
        throw new IllegalArgumentException("Negative mapping range");
    }
    if (size == 0) {
        throw new IllegalArgumentException(
                "Handle an empty range without creating a mapping");
    }
    if (size > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
                "A single MappedByteBuffer cannot exceed Integer.MAX_VALUE");
    }

    final long end;
    try {
        end = Math.addExact(position, size);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Mapping range overflows long", overflow);
    }

    long fileSize = channel.size();
    if (end > fileSize) {
        throw new EOFException("Mapping range extends beyond current file size");
    }

    return channel.map(FileChannel.MapMode.READ_ONLY, position, size);
}
~~~

Đoạn mã là ví dụ validation cho một file không bị writer thay đổi trong lúc kiểm tra. Nếu file có thể bị truncate sau channel.size(), kiểm tra trước không loại bỏ race; cần immutable file, lock hoặc generation protocol.

File rỗng nên được xử lý như một trạng thái riêng của ứng dụng. Không cần tạo mapping zero-length chỉ để biểu diễn empty data; trả về empty result hoặc không có window thường rõ ràng hơn.

## 6. Chia file lớn thành cửa sổ

Với MappedByteBuffer, kỹ thuật phổ biến là windowed mapping: ánh xạ một đoạn, xử lý đoạn đó, rồi chuyển sang đoạn tiếp theo. Chọn window size nhỏ hơn Integer.MAX_VALUE để còn khoảng an toàn cho metadata và thao tác của ứng dụng. Ví dụ 256 MiB hoặc 512 MiB có thể là điểm khởi đầu, không phải con số tối ưu cho mọi hệ thống.

~~~text
File: 5 GiB

Window 0: [0 MiB       .. 256 MiB)
Window 1: [256 MiB     .. 512 MiB)
Window 2: [512 MiB     .. 768 MiB)
...
Window N: [last offset .. file end)

Mỗi lần chỉ xử lý một window.
~~~

Ví dụ đọc tuần tự:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static final long WINDOW_BYTES = 256L * 1024 * 1024;

static void scanFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long offset = 0;

        while (offset < fileSize) {
            long length = Math.min(WINDOW_BYTES, fileSize - offset);
            MappedByteBuffer window = channel.map(
                    FileChannel.MapMode.READ_ONLY, offset, length);

            for (int index = 0; index < window.limit(); index++) {
                byte value = window.get(index);
                processByte(offset + index, value);
            }

            offset = Math.addExact(offset, length);
            // Không giữ window trong collection sau khi xử lý xong.
        }
    }
}
~~~

Ví dụ dùng absolute get(index) để không phụ thuộc buffer position. Trong ứng dụng thật, thường xử lý theo record hoặc block lớn thay vì gọi processByte cho từng byte. Nếu nhiều thread cần cursor riêng, duplicate() hoặc slice() tạo view với position/limit riêng, nhưng các view vẫn trỏ đến cùng vùng byte và không tự đồng bộ nội dung.

Vòng lặp trên giới hạn kích thước từng window, nhưng với MappedByteBuffer truyền thống nó không bảo đảm window trước đã được unmap trước khi map window kế tiếp. Buffer cũ chỉ có thể được thu hồi sau khi không còn reference và implementation xử lý cleanup. Nếu cần giới hạn số mapping sống một cách xác định, dùng MemorySegment/Arena trên JDK 22+ hoặc FileChannel.read với buffer tái sử dụng.

File phải được giữ ổn định trong suốt quá trình scan. Nếu writer có thể append, truncate hoặc replace file, cần snapshot/lock và quy tắc xử lý phần thay đổi sau khi chụp fileSize.

## 7. Quản lý vòng đời mapping trên JDK truyền thống

MappedByteBuffer không cung cấp phương thức close/unmap công khai, portable trong API truyền thống. Đóng FileChannel không unmap buffer. Mapping thường được giải phóng khi đối tượng buffer và các view liên quan không còn reachable và implementation thu hồi tài nguyên.

Hệ quả:

- Không tạo mapping mới liên tục với giả định mapping cũ được giải phóng ngay khi ra khỏi block.
- Không gọi System.gc() như cơ chế quản lý vòng đời.
- Không dựa vào API nội bộ hoặc Unsafe để unmap trong code production portable.
- Tránh giữ reference đến MappedByteBuffer, slice hoặc duplicate lâu hơn cần thiết.
- Nếu cần giải phóng mapping xác định được theo thời điểm, cân nhắc API MemorySegment/Arena trên JDK mới hoặc dùng FileChannel.read với buffer có vòng đời rõ ràng.

Việc close channel sau khi map không làm buffer mất hiệu lực ngay; mapping có thể tiếp tục truy cập theo semantics của hệ điều hành. Nhưng giữ mapping sau khi đóng channel không giải quyết được bài toán release deterministic.

## 8. MemorySegment và Arena trên JDK 22 trở lên

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa và FileChannel có overload map trả về MemorySegment gắn với Arena. Cách này cho phép quản lý lifetime rõ ràng: khi đóng Arena, vùng mapping được giải phóng và MemorySegment không còn được phép truy cập.

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte firstByte(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ);
         Arena arena = Arena.ofConfined()) {
        long size = channel.size();
        if (size == 0) {
            throw new IOException("File is empty");
        }

        MemorySegment mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size, arena);
        return mapped.get(ValueLayout.JAVA_BYTE, 0);
    }
}
~~~

Ví dụ yêu cầu JDK 22 trở lên. Arena.ofConfined phù hợp khi thread tạo và dùng mapping là cùng một thread. Nếu nhiều thread cần truy cập segment, dùng shared arena và đồng bộ việc đóng arena; sau khi arena đóng, mọi truy cập qua segment hoặc view liên quan đều không còn hợp lệ.

API mới loại bỏ giới hạn capacity int của ByteBuffer cho mapping trả về MemorySegment, nhưng không loại bỏ giới hạn address space, memory, page table, file size, filesystem hay giới hạn của hệ điều hành. Một mapping rất lớn vẫn có thể thất bại hoặc tạo áp lực tài nguyên lớn.

Với file rất lớn, windowed MemorySegment trong Arena riêng cho từng window có thể giúp release xác định:

~~~java
static void scanLargeFile(Path path) throws IOException {
    final long windowBytes = 512L * 1024 * 1024;
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long size = channel.size();
        for (long offset = 0; offset < size; ) {
            long length = Math.min(windowBytes, size - offset);
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment window = channel.map(
                        FileChannel.MapMode.READ_ONLY,
                        offset, length, arena);
                processSegment(window, offset);
            }
            offset = Math.addExact(offset, length);
        }
    }
}
~~~

processSegment phải hoàn tất trước khi Arena đóng và không được giữ segment/view để dùng về sau. Không truyền MemorySegment ra ngoài lifetime của Arena.

## 9. Page fault và latency khi truy cập

Mapping thường nạp trang theo nhu cầu. Lần đầu truy cập một vùng có thể chậm hơn nhiều so với các lần đọc tiếp theo vì hệ điều hành cần:

- Tra page table.
- Đọc trang từ page cache hoặc storage.
- Chờ I/O nếu trang chưa resident.
- Xử lý lỗi filesystem hoặc thiết bị.

Mẫu truy cập ảnh hưởng mạnh đến hiệu năng:

| Mẫu truy cập | Đặc điểm |
|---|---|
| Tuần tự | Có locality; hệ điều hành có thể prefetch hiệu quả |
| Ngẫu nhiên | Nhiều page fault rời rạc; dễ tạo I/O ngẫu nhiên |
| Lặp trên working set nhỏ | Có thể tận dụng page cache |
| Quét file lớn hơn RAM | Có thể đẩy trang hữu ích của workload khác ra khỏi cache |

load() là gợi ý nạp trang vào RAM, không phải cam kết rằng mọi trang sẽ luôn resident. isLoaded() chỉ là thông tin ước lượng, không nên dùng làm điều kiện đúng/sai của logic ứng dụng.

Không dùng memory mapping chỉ vì nó có vẻ nhanh hơn read(). Với truy cập tuần tự, FileChannel.read bằng buffer lớn có thể đơn giản và dễ kiểm soát hơn. Hãy benchmark bằng workload thực tế, bao gồm cold cache, warm cache, random access và áp lực bộ nhớ.

## 10. File bị truncate trong lúc đang được map

Đây là tình huống đặc biệt nguy hiểm. Mapping gắn với một vùng file tại thời điểm map. Nếu process khác truncate file để kích thước nhỏ hơn vùng đang ánh xạ, một phần mapping có thể trở nên không truy cập được.

Hành vi khi truy cập vùng bị mất phụ thuộc hệ điều hành và filesystem. Trên một số hệ thống, truy cập trang không còn backing file có thể dẫn đến lỗi native như SIGBUS; không thể dựa vào việc Java sẽ luôn ném IOException có thể bắt được. Trong một số tình huống, tiến trình có thể bị kết thúc trước khi application recovery code chạy.

Quy tắc an toàn:

- Không truncate file đang có reader mapping.
- Không sửa file immutable generation mà reader khác đang pin.
- Dùng generation mới để thay thế nội dung thay vì rewrite tại chỗ.
- Reader giữ reference/lease đến generation trong suốt thao tác.
- Cleanup generation cũ chỉ sau khi mọi reader đã nhả pin.
- Writer và migration phải dùng cùng protocol lock/coordinator.

Đừng cố xử lý truncate bằng cách catch một exception quanh từng buffer.get(). Một số lỗi mapping xảy ra ở native memory access và không có đường phục hồi an toàn trong cùng process.

## 11. File tăng kích thước sau khi map

Nếu file được append sau khi mapping được tạo, vùng mapping cũ không tự mở rộng. Reader không thể truy cập byte mới chỉ vì file size đã tăng.

Nếu cần đọc dữ liệu append liên tục:

1. Dùng append-only log và ghi nhận committed offset.
2. Reader map đến committed offset đã chụp.
3. Khi cần dữ liệu mới, xác định offset mới và tạo mapping/window mới.
4. Không thay đổi hoặc truncate vùng cũ trong lúc reader đang dùng.

Một reader có thể thấy file size mới nhưng mapping cũ vẫn chỉ bao phủ range cũ. Hãy tách metadata của file hiện hành khỏi lifetime của từng mapping.

## 12. Mapping file bị replace bằng atomic move

Trên một số filesystem, atomic replacement làm path trỏ sang file object mới trong khi mapping hiện tại vẫn tham chiếu file object cũ. Trên nền tảng khác, việc replace có thể thất bại khi file đang được map hoặc đang mở.

Vì vậy không nên giả định atomic move đồng nghĩa mapping cũ tự chuyển sang nội dung mới. Một thiết kế generation rõ ràng:

~~~text
CURRENT -> generation-42
                  |
                  +-- data-42.seg  (reader A đang map)

Writer tạo generation-43:
  data-43.seg
  index-43.idx
  manifest-43

Publish CURRENT -> generation-43

Reader A hoàn tất rồi nhả pin generation-42.
Cleanup generation-42 sau retention.
~~~

Reader đọc manifest một lần, mở đúng data/index thuộc generation đó và giữ pin cho đến khi xong. Reader mới đọc CURRENT sau publish sẽ dùng generation mới. Không đọc data từ generation cũ và index từ generation mới trong cùng một query.

## 13. Mở channel và chọn MapMode

MapMode quyết định cách mapping tương tác với file:

| MapMode | Quyền truy cập | Hành vi ghi |
|---|---|---|
| READ_ONLY | Chỉ đọc | Không cho phép ghi qua buffer |
| READ_WRITE | Đọc và ghi | Thay đổi vùng map có thể được ghi lại file |
| PRIVATE | Đọc và ghi bản copy riêng | Thay đổi không được ghi vào file gốc |

Chọn READ_ONLY nếu chỉ cần đọc. READ_WRITE cần channel có quyền đọc/ghi và storage protocol cho phép writer. PRIVATE không phải cơ chế transaction hoặc backup; thay đổi chỉ ở copy-on-write view và không phải cập nhật bền vững vào file.

Không map READ_WRITE cho file mà nhiều process có thể sửa cùng lúc nếu chưa có quy tắc khóa, record ownership và durability. Mapping không tự cung cấp atomic record update.

## 14. Các exception và lỗi thường gặp

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| NonReadableChannelException | Map READ_ONLY/READ_WRITE trên channel không đọc được | Mở channel với quyền đọc phù hợp |
| NonWritableChannelException | Map READ_WRITE trên channel không ghi được | Kiểm tra open options và file permission |
| ClosedChannelException | Channel đã đóng trước khi gọi map | Quản lý lifetime channel rõ ràng |
| IllegalArgumentException | Position/size âm, range không hợp lệ hoặc size vượt giới hạn buffer | Validate trước map, chia window |
| IOException | Lỗi filesystem, file không hỗ trợ mapping hoặc lỗi I/O | Ghi nhận nguyên nhân, retry có giới hạn nếu phù hợp |
| SecurityException | Security policy/provider từ chối truy cập | Kiểm tra quyền và môi trường chạy |
| OutOfMemoryError | Thiếu vùng địa chỉ hoặc native resource cho mapping | Giảm window/concurrency, giải phóng mapping, xem xét API khác |
| Lỗi khi truy cập trang | File bị truncate, I/O error hoặc backing storage lỗi | Ngăn writer thay đổi file; recovery ở process/generation boundary |

Không phải mọi lỗi thiếu tài nguyên đều xuất hiện dưới cùng một exception trên mọi JDK/OS. Một số lỗi xảy ra ở native layer. Không bắt Throwable rồi tiếp tục đọc cùng mapping như thể dữ liệu vẫn hợp lệ.

## 15. Đừng nhầm OutOfMemoryError với heap exhaustion

MappedByteBuffer dùng vùng nhớ ánh xạ do hệ điều hành quản lý; tài nguyên mapping không nhất thiết nằm trong Java heap. Vì vậy:

- Heap còn trống không chứng minh có đủ virtual address space để map.
- RSS thấp không chứng minh còn đủ mapping resource.
- OutOfMemoryError không nhất thiết là Java heap space.
- Giảm -Xmx có thể giải phóng address space cho mapping trong một số môi trường, nhưng không phải giải pháp phổ quát.
- Tạo nhiều buffer view không tạo mapping mới, nhưng giữ nhiều mapping gốc vẫn tiêu thụ tài nguyên.

Theo dõi loại lỗi, số mapping đang mở, kích thước window, process virtual size, RSS, direct/native memory và file descriptor. Chẩn đoán dựa trên metric của JVM lẫn hệ điều hành.

## 16. Giới hạn số mapping đồng thời

Không nên mở mapping cho mọi partition rồi giữ chúng suốt vòng đời ứng dụng nếu số partition không bị giới hạn. Thay vào đó:

- Dùng cache có giới hạn số mapping và tổng dung lượng.
- Có lease/reference count để không evict mapping đang được dùng.
- Chọn eviction policy theo workload.
- Không đóng hoặc thay file khi mapping vẫn được tham chiếu.
- Với API cũ, tính đến việc unmap không deterministic; giới hạn số mapping mới theo ngân sách bảo thủ.
- Với JDK 22+, dùng Arena theo window hoặc theo tác vụ để đóng mapping rõ ràng.

Một cache mapping cần tránh race: thread A lấy mapping, thread B evict và đóng Arena, sau đó A truy cập segment đã hết lifetime. Lease phải giữ mapping sống cho đến khi thao tác của A hoàn tất.

## 17. Đồng bộ reader và writer

MappedByteBuffer không tự đồng bộ truy cập đồng thời. Hai thread ghi cùng vùng byte có thể ghi đè nhau hoặc tạo record nửa cũ nửa mới. duplicate() chỉ tách position/limit, không tạo bản sao độc lập của nội dung.

Các lựa chọn:

- Read-only mapping cho reader; writer append vào vùng mới.
- Immutable segment và publish generation mới.
- Lock theo record/page khi cập nhật vùng dùng chung.
- FileLock cho phối hợp liên tiến trình, với điều kiện mọi process tuân thủ protocol.
- Atomic field protocol nếu format và memory ordering được thiết kế rõ ràng; không giả định một chuỗi byte lớn được ghi nguyên tử.

FileLock thường là advisory và semantics phụ thuộc nền tảng. Lock file ổn định nên nằm riêng, không phải file đang được truncate hoặc replace. Trong cùng JVM, yêu cầu lock chồng lấn có thể phát sinh OverlappingFileLockException thay vì chờ như một process khác.

## 18. FileLock không bảo vệ khỏi mọi thay đổi

FileLock chỉ có ích khi tất cả writer liên quan cùng tuân thủ protocol. Một chương trình khác có thể không dùng lock và vẫn sửa/truncate file trên một số nền tảng. Vì vậy:

- Kết hợp quyền filesystem với lock.
- Dùng coordinator để điều phối writer và migration.
- Không cho phép external tool rewrite active file.
- Dùng immutable generations cho reader dài hạn.
- Kiểm tra generation/identity trước khi publish.

Không giữ lock file trên đường dẫn có thể bị atomic replace trong khi process khác đang giữ lock. Nếu lock file bị thay, hai process có thể khóa hai file object khác nhau và tưởng rằng mình đã độc quyền.

## 19. force() và durability

Với READ_WRITE mapping, thay đổi qua buffer có thể được ghi lại file theo cơ chế của hệ điều hành. MappedByteBuffer.force() yêu cầu ghi các thay đổi của vùng mapping xuống storage. Tuy nhiên:

- force() không tạo transaction giữa nhiều record.
- force() không làm một lần cập nhật nhiều byte trở thành atomic.
- force() không thay thế checksum, commit marker hoặc recovery log.
- force() không tự đồng bộ metadata thư mục sau atomic move.
- Với storage không phải local, guarantee có thể khác.

Nếu cần durability cho record, hãy định nghĩa commit protocol: ghi payload và checksum, force theo policy, sau đó ghi commit marker hoặc cập nhật manifest theo thứ tự. Reader chỉ chấp nhận record có commit state hợp lệ.

Đừng ACK write trước khi đạt durability level đã cam kết. Nếu ứng dụng chỉ force theo batch, hãy nói rõ cửa sổ dữ liệu có thể mất khi crash.

## 20. Không dùng mapping như cách ghi atomic replacement

Map trực tiếp file hiện hành rồi sửa byte tại chỗ có thể để lại nội dung hỗn hợp nếu process crash giữa nhiều lần store. Mapping không cung cấp atomic replacement.

Với snapshot hoặc index được thay toàn bộ:

1. Tạo temp file trong cùng filesystem.
2. Đặt kích thước và ghi nội dung mới.
3. Tạo mapping trên temp nếu cần thao tác ngẫu nhiên.
4. Kiểm tra checksum và invariant.
5. Force nội dung.
6. Đóng/nhả mapping theo API đang dùng.
7. Publish bằng atomic move nếu provider hỗ trợ.
8. Giữ generation cũ cho reader đang pin.

Với MappedByteBuffer truyền thống, bước 6 không có unmap portable xác định; có thể phải dùng chiến lược thiết kế tránh replace file đang map hoặc chuyển sang API Arena. Trên Windows, mapping còn mở có thể khiến rename/delete bị từ chối tùy cách mở và provider.

## 21. Xử lý file rỗng và file chưa đủ kích thước

File size bằng 0 không phải lỗi mapping cần retry. Xác định format có cho phép empty hay không. Nếu file phải có header, báo trạng thái invalid/incomplete và chạy recovery theo format.

Với file cần map vùng [position, position + size), file phải có đủ byte theo contract. FileChannel.truncate(newSize) chỉ rút ngắn file khi newSize nhỏ hơn kích thước hiện tại; nó không phải API portable để mở rộng file. Nếu cần pre-size file, writer phải tạo kích thước bằng thao tác ghi/extension được thiết kế rõ và xác minh kết quả trước khi map.

Không map range vượt EOF với hy vọng file sẽ tự mở rộng. Không để writer truncate file trong khi reader đang truy cập mapping.

## 22. Quản lý cửa sổ mapping an toàn

Một window manager cần giữ các invariant:

- Window size dương và nằm dưới giới hạn API.
- position và end offset không overflow.
- Range nằm trong file snapshot đã chụp.
- Không map vượt committed length.
- Mapping được giữ sống trong suốt thao tác.
- Không đóng Arena/evict mapping khi còn reader dùng.
- Writer không truncate hoặc rewrite file đang được pin.

Nếu mapping bắt đầu ở offset bất kỳ, FileChannel.map xử lý yêu cầu mapping theo API. Khi tự quản lý raw native mapping hoặc làm việc với API native, cần tính đến allocation granularity/page alignment của hệ điều hành; Java không cung cấp một API portable chung để lấy mọi loại mapping granularity.

## 23. Chọn window size

Window nhỏ:

- Giảm lượng virtual address cần cho mỗi mapping.
- Giảm phạm vi dữ liệu bị giữ cùng lúc.
- Tăng số lần map/unmap và chi phí điều phối.

Window lớn:

- Giảm số lần map.
- Có thể tăng locality cho workload tuần tự.
- Tăng áp lực address space và lifetime mapping.
- Có thể làm cache/working set lớn hơn dự kiến.

Hãy benchmark nhiều kích thước theo workload thực. Đo throughput, p95/p99 latency, page fault, RSS, virtual size, số mapping và thời gian map. Chọn giá trị có khoảng dự phòng cho nhiều process cùng chạy, không tối ưu riêng một lần chạy cô lập.

## 24. Khi nào nên dùng FileChannel.read thay vì map?

FileChannel.read với ByteBuffer thường phù hợp khi:

- Cần giới hạn memory rõ ràng.
- Dữ liệu được đọc tuần tự.
- Muốn đóng tài nguyên theo scope.
- File có thể bị thay đổi hoặc truncate theo protocol mà mapping không phù hợp.
- Cần xử lý lỗi I/O qua IOException trong luồng đọc thông thường.
- Số lượng file nhỏ hoặc mapping lifetime phức tạp hơn lợi ích đạt được.

Memory mapping phù hợp hơn khi:

- Truy cập ngẫu nhiên nhiều lần trên vùng dữ liệu ổn định.
- Có thể pin immutable generation.
- Có ngân sách mapping và lifecycle rõ.
- Workload tận dụng page cache tốt.
- Đã benchmark cho thấy có lợi trên filesystem/OS mục tiêu.

Không coi memory mapping là mặc định nhanh hơn. Chi phí page fault và cache miss có thể khiến nó chậm hơn buffered I/O trong workload cụ thể.

## 25. Quan sát vận hành

Theo dõi tối thiểu:

- Số mapping đang mở và tổng kích thước mapping.
- Số window tạo mỗi giây.
- Lỗi map theo exception/error type.
- OutOfMemoryError và nguyên nhân chi tiết nếu có.
- Process virtual size, RSS và memory pressure.
- Page fault và I/O latency.
- File descriptor/handle count.
- File size, committed length và generation.
- Số reader đang pin từng generation.
- Thời gian mapping còn sống và thời gian chờ cleanup.
- Số lần force và lỗi force.

Khi có lỗi, log path hoặc logical file ID, generation, position, size, mode, channel state và loại lỗi. Không log dữ liệu nhạy cảm trong vùng map.

## 26. Kiểm thử giới hạn và lỗi mapping

Test cần bao gồm:

| Tình huống | Kết quả cần xác minh |
|---|---|
| File rỗng | Xử lý empty theo schema, không phụ thuộc mapping zero-length |
| File nhỏ hơn range yêu cầu | Validation từ chối trước khi map |
| position âm hoặc size âm | IllegalArgumentException từ validation |
| position + size overflow | Bị phát hiện trước khi map |
| size vượt Integer.MAX_VALUE với MappedByteBuffer | Chuyển sang windowed mapping |
| Nhiều window tuần tự | Đọc đủ byte, không bỏ/đọc lặp offset |
| Nhiều mapping đồng thời | Giới hạn cache và release hoạt động |
| Channel không có quyền đọc/ghi | Exception đúng theo mode |
| Channel đóng trước map | ClosedChannelException được xử lý |
| File append sau map | Mapping cũ không đọc nhầm phần append |
| File truncate trong lúc map | Protocol ngăn thao tác; test failure ở môi trường cô lập |
| Atomic replace khi reader pin generation cũ | Reader cũ hoàn tất trên generation cũ; reader mới thấy generation mới |
| Arena đóng khi còn reader | Test xác minh lifetime contract và không để reference thoát scope |
| Storage hết dung lượng khi force | Lỗi được truyền về commit/recovery layer |
| Crash khi ghi mapped region | Recovery kiểm tra checksum/commit marker, không giả định atomic write |

Không chạy test truncate mapping trên môi trường production. Tùy OS, truy cập vùng đã mất backing file có thể gây lỗi native nghiêm trọng. Dùng VM hoặc môi trường thử nghiệm cô lập.

## 27. Checklist trước khi triển khai

- Đã xác định JDK version và mapping API sử dụng.
- Không map một vùng MappedByteBuffer lớn hơn Integer.MAX_VALUE.
- File lớn được chia window hoặc dùng MemorySegment/Arena.
- Range được kiểm tra, bao gồm overflow và EOF.
- File rỗng có semantics rõ ràng.
- Có ngân sách cho address space, RSS, page table, mapping count và file handle.
- Mapping lifetime được quản lý; không giả định close channel sẽ unmap.
- Không dựa vào GC hoặc System.gc() để release đúng hạn.
- Reader pin immutable generation.
- Writer không truncate/rewrite file đang map.
- Lock/coordinator được mọi writer tuân thủ.
- READ_ONLY được ưu tiên nếu không cần ghi.
- force() được dùng theo commit protocol, không coi là transaction.
- Atomic replacement được kiểm thử trên provider/OS mục tiêu.
- Có fallback FileChannel.read khi mapping không phù hợp.
- Có metric và test cho resource exhaustion, page fault, crash và concurrent access.

Memory mapping hữu ích khi file ổn định và workload cần truy cập vùng dữ liệu lặp lại hoặc ngẫu nhiên, nhưng nó tiêu thụ tài nguyên hệ điều hành và có vòng đời riêng. MappedByteBuffer giới hạn một vùng ở kích thước int nên file lớn cần window; JDK 22 trở lên có MemorySegment/Arena giúp quản lý mapping xác định hơn. Rủi ro lớn nhất thường đến từ file bị truncate/replace trong khi reader còn map, số mapping tăng không kiểm soát và hiểu nhầm force() là transaction. Hãy xác thực range, giới hạn concurrency, pin immutable generation, quản lý lifetime và có đường đọc dự phòng để xử lý lỗi tài nguyên một cách có kiểm soát.
