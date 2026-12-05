# Vòng đời MappedByteBuffer và ràng buộc giải phóng mapping

Memory mapping cho phép chương trình truy cập nội dung file qua vùng nhớ được ánh xạ vào không gian địa chỉ của process. Với Java, FileChannel.map() có thể tạo MappedByteBuffer để đọc hoặc cập nhật file mà không phải tự quản lý một vòng lặp read/write truyền thống. Cách này hữu ích với file lớn, truy cập ngẫu nhiên hoặc định dạng dữ liệu cần thao tác theo offset.

Tuy nhiên, MappedByteBuffer có vòng đời khác với FileChannel và object Java thông thường. Đóng channel không đồng nghĩa mapping đã được giải phóng. Mapping có thể giữ vùng địa chỉ ảo, page cache và file backing lâu hơn dự kiến; API MappedByteBuffer truyền thống cũng không cung cấp phương thức close/unmap công khai. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần hiểu rõ giới hạn này để kiểm soát heap, bộ nhớ ngoài heap, dung lượng đĩa và vòng đời file.

## 1. Memory mapping hoạt động như thế nào?

Khi map một vùng file, hệ điều hành tạo mapping giữa một vùng địa chỉ ảo của process và các offset tương ứng trong file. Khi ứng dụng đọc hoặc ghi vào vùng địa chỉ đó, hệ điều hành quản lý việc đưa các trang dữ liệu vào bộ nhớ, đồng bộ thay đổi và xử lý page fault.

Memory mapping có một số đặc điểm:

- Dữ liệu file không nhất thiết được đọc hết vào RAM ngay lúc gọi map().
- Trang dữ liệu thường được nạp khi chương trình truy cập tới chúng.
- Nhiều process có thể map cùng một file; hệ điều hành có thể chia sẻ page cache.
- Vùng mapping không nằm trong Java heap như một byte array thông thường.
- Truy cập file qua mapping vẫn có thể gặp page fault và I/O chậm.

Mapping giúp truy cập dữ liệu qua load/store memory, nhưng không biến ổ đĩa thành RAM. Một lần đọc chạm vào trang chưa có trong memory có thể khiến thread phải chờ I/O. Vì vậy, memory mapping không tự loại bỏ latency hoặc contention.

## 2. MappedByteBuffer được tạo từ FileChannel

API truyền thống của Java NIO dùng **FileChannel.map()**:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ)) {

    long size = channel.size();
    if (size == 0) {
        return;
    }
    if (size > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
                "MappedByteBuffer region is too large");
    }

    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size
    );

    process(mapped);
}
~~~

Ví dụ minh họa mapping một file không rỗng. Các import và hàm process do ứng dụng cung cấp. MappedByteBuffer có capacity kiểu int, vì vậy API truyền thống này không thể biểu diễn một vùng mapping lớn hơn giới hạn của ByteBuffer. Với file lớn, cần chia vùng, dùng I/O theo buffer hoặc cân nhắc API MemorySegment có quản lý lifetime.

FileChannel.map() nhận mode, offset bắt đầu và kích thước vùng. Offset và size phải hợp lệ đối với file và filesystem. Khi cần map một phần file, không cần ánh xạ toàn bộ file.

## 3. Ba chế độ mapping

FileChannel.MapMode cung cấp ba chế độ phổ biến:

| Mode | Hành vi | Thay đổi có ghi vào file? |
|---|---|---|
| READ_ONLY | Chỉ đọc vùng file | Không |
| READ_WRITE | Đọc và ghi trực tiếp vùng file được ánh xạ | Có, theo cơ chế ghi của mapping |
| PRIVATE | Copy-on-write; thay đổi chỉ thuộc mapping riêng | Không ghi các thay đổi riêng đó vào file |

READ_ONLY phù hợp khi dữ liệu chỉ cần đọc. READ_WRITE dùng khi ứng dụng cần sửa nội dung file qua mapping. PRIVATE hữu ích khi cần sửa dữ liệu trong vùng mapping cho riêng process mà không muốn ghi những thay đổi đó trở lại file.

Với READ_WRITE hoặc PRIVATE, channel cần được mở với quyền đọc và ghi theo yêu cầu API. Không nên chọn PRIVATE với kỳ vọng nó là transaction hoặc snapshot bất biến của file: các trang chưa được copy có thể vẫn phản ánh nội dung file backing theo semantics của hệ điều hành.

## 4. Đóng FileChannel không giải phóng MappedByteBuffer

Đây là quy tắc vòng đời quan trọng nhất:

**Mapping vẫn còn hiệu lực sau khi FileChannel dùng để tạo nó đã đóng.**

Ví dụ ở mục trước, khối try-with-resources đóng channel khi rời khỏi khối, nhưng biến mapped vẫn có thể được sử dụng. FileChannel quản lý descriptor/handle dùng để thực hiện thao tác channel; MappedByteBuffer đại diện cho vùng nhớ đã được map. Hai resource có quan hệ tạo mapping nhưng không có cùng thời điểm kết thúc.

Do đó:

- Đóng channel giúp giải phóng file descriptor/handle của channel.
- Đóng channel không phải lệnh unmap.
- Mapping có thể tiếp tục tồn tại khi MappedByteBuffer còn reachable.
- Bộ nhớ mapping có thể chỉ được giải phóng sau khi buffer không còn được tham chiếu và cơ chế runtime thu hồi nó chạy.

Không nên dùng channel.close() như bằng chứng rằng native mapping đã được thu hồi. Khi điều tra file handle leak và mapped-memory growth, cần quan sát hai nhóm tài nguyên riêng.

## 5. MappedByteBuffer không có close() công khai

MappedByteBuffer không triển khai AutoCloseable và không có phương thức close() hoặc unmap() công khai trong API truyền thống. Không thể đặt nó trực tiếp vào try-with-resources như FileChannel.

Trong các JDK truyền thống, mapping thường được runtime giải phóng khi buffer và các view liên quan không còn reachable, thông qua cơ chế cleanup nội bộ. Thời điểm GC chạy không được bảo đảm theo một deadline cụ thể.

Điều này tạo ra một ràng buộc quan trọng: nếu ứng dụng tạo mapping liên tục, việc bỏ tham chiếu tới buffer không có nghĩa mapping được unmap ngay. Trong khoảng chờ GC, vùng địa chỉ ảo và tài nguyên liên quan có thể vẫn được giữ.

Vì vậy, không thiết kế hệ thống dựa trên giả định "method return là mapping đã được giải phóng".

## 6. Vì sao không nên dựa vào API unmap nội bộ?

Một số giải pháp cũ sử dụng sun.misc.Unsafe.invokeCleaner() hoặc reflection để gọi cơ chế unmap nội bộ. Đây không phải API quản lý vòng đời mapping ổn định, được bảo đảm như một phần public contract của Java SE.

Các rủi ro gồm:

- API nội bộ có thể thay đổi hoặc bị giới hạn bởi module access.
- Cách gọi phụ thuộc JDK và implementation.
- Unmap khi thread khác còn giữ buffer/view có thể gây lỗi truy cập nghiêm trọng.
- Code khó chạy nhất quán trên nhiều JDK và nền tảng.
- Việc ép unmap không sửa được ownership/lifetime sai ở tầng ứng dụng.

Không nên xây thư viện nền tảng dựa trên reflection hoặc internal API nếu có thể chọn API có lifetime xác định. Nếu buộc phải dùng một giải pháp phụ thuộc implementation, cần cô lập nó, kiểm tra JDK cụ thể và có kiểm thử đa nền tảng; không coi đó là bảo đảm portable.

## 7. View, slice và duplicate cũng giữ mapping sống

Các thao tác như duplicate(), slice() và asReadOnlyBuffer() tạo view hoặc buffer mới chia sẻ nội dung vùng nhớ với buffer gốc. Chúng có position, limit hoặc quyền ghi riêng, nhưng không tạo bản sao độc lập của dữ liệu.

~~~java
MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        offset,
        length
);

ByteBuffer view = mapped.asReadOnlyBuffer();
ByteBuffer slice = view.slice();
~~~

Nếu ứng dụng giữ view hoặc slice, vùng mapping vẫn cần còn hợp lệ. Bỏ tham chiếu biến mapped ban đầu không có nghĩa mapping có thể được giải phóng nếu view khác còn reachable.

Khi quản lý lifetime, cần tính toàn bộ object graph có thể giữ mapping: buffer gốc, duplicate, slice, read-only view, callback closure, cache và task đang chờ. Không lưu view vào cache dài hạn nếu dữ liệu chỉ cần trong một thao tác.

## 8. Phân biệt heap, mapped memory và direct memory

Memory mapping không làm tăng Java heap theo cùng cách như tạo một byte[] lớn. Tuy nhiên, nó vẫn tiêu thụ tài nguyên ngoài heap và không gian địa chỉ ảo.

| Vùng tài nguyên | Ví dụ | Cách theo dõi |
|---|---|---|
| Java heap | byte[], object wrapper, metadata ứng dụng | Heap used, live set, heap dump |
| Direct buffer | ByteBuffer.allocateDirect() | Direct buffer pool, native memory |
| Mapped buffer | MappedByteBuffer từ file mapping | Mapped buffer pool, virtual memory, RSS và chỉ số OS |
| File descriptor | FileChannel đang mở | Số descriptor/handle của process |
| Disk blocks | File backing và file tạm | Dung lượng filesystem, quota và dung lượng còn trống |

Một MappedByteBuffer object trên heap có thể tương đối nhỏ so với vùng file được map. Vì thế, chỉ xem heap usage sẽ không cho thấy toàn bộ chi phí của mapping.

Mapped pages thường được quản lý cùng page cache của hệ điều hành. Số trang đang resident, RSS và memory accounting của container phụ thuộc hệ điều hành, kernel và cấu hình cgroup. Không cộng máy móc mapped capacity vào heap hoặc coi toàn bộ capacity là RAM đã resident.

## 9. Quan sát mapped buffer bằng BufferPoolMXBean

JVM có thể công bố thông tin về các buffer pool thông qua BufferPoolMXBean. Thường có pool tên direct và mapped:

~~~java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {

    logger.info(
            "bufferPool name={}, count={}, capacity={}, memoryUsed={}",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
    );
}
~~~

Các giá trị có ý nghĩa:

- getCount(): số buffer được JVM ghi nhận trong pool.
- getTotalCapacity(): tổng capacity của các buffer.
- getMemoryUsed(): ước lượng bộ nhớ được pool sử dụng; có thể trả về -1 nếu không xác định.

Các số liệu này hữu ích để theo dõi xu hướng mapped buffer, nhưng không phải phép đo trực tiếp RSS hoặc số trang đang resident. Hãy ghép chúng với OS metrics, process RSS, container memory và số file descriptor.

Tên pool và mức chi tiết phụ thuộc implementation JVM. Không giả định mọi runtime công bố metric giống hệt nhau.

## 10. Mapping file lớn và giới hạn kích thước

MappedByteBuffer kế thừa ByteBuffer, nên capacity và index của nó bị giới hạn bởi kiểu int. Một mapping truyền thống không thể đại diện một vùng lớn hơn Integer.MAX_VALUE.

Với file lớn hơn, có ba hướng:

1. Map từng vùng nhỏ theo offset.
2. Dùng FileChannel.read() với buffer có kích thước giới hạn.
3. Dùng API MemorySegment có lifetime được quản lý rõ ràng trên JDK hỗ trợ.

Mapping theo chunk giúp giảm kích thước mỗi vùng, nhưng không tự giải quyết việc unmap. Nếu ứng dụng tạo hàng nghìn MappedByteBuffer liên tiếp rồi bỏ tham chiếu, mapping cũ vẫn có thể tồn tại cho đến khi runtime cleanup. Vì vậy, chunking với MappedByteBuffer truyền thống vẫn cần giới hạn số mapping sống đồng thời.

Nếu workload tuần tự, FileChannel đọc từng chunk có thể đơn giản hơn và dễ kiểm soát bộ nhớ hơn. Nếu workload cần random access lớn và cần lifetime xác định, xem xét MemorySegment/Arena.

## 11. MemorySegment và Arena trên JDK 22 trở lên

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa và FileChannel có overload map nhận Arena, trả về MemorySegment. Arena cho phép xác định lifetime của vùng nhớ và giải phóng mapping khi arena đóng.

Ví dụ:

~~~java
try (Arena arena = Arena.ofConfined();
     FileChannel channel = FileChannel.open(
             path,
             StandardOpenOption.READ)) {

    long size = channel.size();
    if (size == 0) {
        return;
    }

    MemorySegment segment = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size,
            arena
    );

    process(segment);
}
~~~

Ví dụ yêu cầu JDK 22 trở lên và lược bỏ import. process phải hoàn tất mọi truy cập tới segment trước khi khối try kết thúc. Tài nguyên được đóng theo thứ tự ngược: channel đóng trước, sau đó arena đóng và kết thúc lifetime của mapping.

Arena.ofConfined() giới hạn quyền truy cập segment cho thread sở hữu arena. Nếu nhiều thread cần truy cập segment đồng thời, dùng Arena.ofShared() và vẫn phải phối hợp truy cập dữ liệu đúng cách. Không giữ segment hoặc view của nó sau khi arena đã đóng.

API này giúp quản lý lifetime rõ ràng hơn MappedByteBuffer truyền thống, nhưng cần xác nhận phiên bản JDK và tương thích thư viện trước khi chuyển đổi.

## 12. Chọn confined hay shared Arena

Arena quyết định phạm vi thread có thể truy cập vùng nhớ:

- **Confined arena:** chỉ thread tạo arena được truy cập segment; phù hợp xử lý trong một task/thread.
- **Shared arena:** nhiều thread có thể truy cập segment trong thời gian arena còn sống; phù hợp khi cần chia sẻ mapping.

Shared arena không tự làm dữ liệu thread-safe. Nếu nhiều thread cùng ghi các offset chồng lấn, ứng dụng vẫn cần lock, atomic protocol hoặc partitioning. Khi đóng shared arena, tất cả hoạt động truy cập phải kết thúc trước đó; đóng khi thread khác đang dùng segment có thể làm thao tác thất bại do lifetime đã kết thúc.

Có thể gắn arena với một request hoặc một batch xử lý, nhưng không nên tạo shared arena toàn ứng dụng rồi giữ mapping mãi nếu không có chính sách giới hạn số mapping và thời gian giữ.

## 13. READ_WRITE và việc ghi dữ liệu qua mapping

Với READ_WRITE, thay đổi buffer được ánh xạ vào nội dung file:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE)) {

    long size = channel.size();
    if (size < Integer.BYTES) {
        throw new IOException("File is too small");
    }

    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE,
            0,
            size
    );

    mapped.putInt(0, 42);
    mapped.force();
}
~~~

Ví dụ ghi một integer tại offset 0 trong file đã có ít nhất 4 byte. force() yêu cầu ghi các thay đổi của mapping xuống storage theo contract của API. Nó không biến nhiều thao tác ghi thành một transaction và không thay thế lock khi nhiều writer có thể cùng cập nhật.

Khi dùng mapping ghi, cần xác định byte order, định dạng record, version và quy tắc commit. Nếu process dừng giữa lúc cập nhật nhiều field, file có thể ở trạng thái cập nhật dở dang. Dùng checksum, version marker, journal hoặc file tạm/atomic replacement nếu dữ liệu cần khả năng phục hồi.

## 14. force() không phải transaction

MappedByteBuffer.force() yêu cầu ghi các thay đổi của mapping xuống thiết bị lưu trữ chứa file. Nhưng cần phân biệt:

- Atomicity: người đọc không thấy một cập nhật logic ở trạng thái dở dang.
- Durability: dữ liệu đã commit được lưu bền vững theo yêu cầu.
- Consistency: cấu trúc file thỏa invariant sau cập nhật.
- Isolation: các writer không can thiệp vào cùng vùng dữ liệu trái giao thức.

force() hỗ trợ việc đẩy thay đổi xuống storage; nó không cung cấp transaction, rollback hay isolation. Nếu cần nhiều field được cập nhật như một đơn vị, hãy thiết kế commit protocol và phối hợp writer bằng lock hoặc cơ chế phù hợp.

Với mode READ_ONLY hoặc PRIVATE, force không có tác dụng ghi các thay đổi riêng vào file. Với PRIVATE, thay đổi là copy-on-write và không được ghi ngược vào file backing.

## 15. load() và isLoaded() không phải cam kết residency

MappedByteBuffer.load() yêu cầu nạp nội dung mapping vào memory. Với vùng lớn, thao tác này có thể tạo nhiều I/O và áp lực RAM. Không gọi load() cho toàn bộ file chỉ để tránh page fault nếu ứng dụng không thực sự cần toàn bộ dữ liệu.

isLoaded() chỉ là gợi ý về trạng thái residency tại thời điểm kiểm tra. Trạng thái trang có thể thay đổi ngay sau đó do memory pressure, reclaim hoặc hoạt động của hệ điều hành. Không dùng isLoaded() như một bảo đảm rằng lần truy cập tiếp theo sẽ không block.

Với workload random access, cần đo page fault, I/O latency và working set. Với workload tuần tự, prefetch hoặc đọc theo chunk có thể phù hợp hơn tùy filesystem và hệ điều hành.

## 16. Không truncate hoặc thay thế file khi mapping còn được dùng

Mapping gắn với file object và vùng file tại thời điểm map. Nếu một process khác truncate hoặc thay thế file trong lúc mapping còn sống, hành vi truy cập tới vùng không còn hợp lệ phụ thuộc nền tảng và filesystem. Trên một số hệ thống, truy cập trang sau EOF có thể gây lỗi ở cấp hệ điều hành thay vì một exception Java dễ dự đoán.

Một số điểm cần tuân thủ:

- Không truncate file trong khi mapping có thể còn được truy cập.
- Không thay thế file backing mà không có giao thức phối hợp với các reader.
- Dùng version hoặc generation ID để reader biết mapping thuộc phiên bản nào.
- Chờ mọi reader hoàn tất trước khi rotate hoặc compact file.
- Kiểm thử trên filesystem và OS production.

Trên một số hệ thống, rename file mới vào cùng pathname không làm mapping cũ tự chuyển sang file mới; mapping cũ có thể vẫn tham chiếu file object trước đó. Trên hệ điều hành khác, quy tắc xóa/rename file đang map có thể khác. Không dùng pathname làm bằng chứng duy nhất cho identity của mapping.

## 17. Đồng bộ nhiều thread truy cập cùng mapping

MappedByteBuffer không phải một cấu trúc dữ liệu thread-safe cho các thao tác nghiệp vụ. Nhiều thread có thể đọc cùng vùng nếu dữ liệu không thay đổi, nhưng các thao tác cập nhật cần giao thức rõ.

duplicate() và slice() tạo buffer view có position/limit riêng nhưng chia sẻ nội dung. Điều này hữu ích để mỗi thread có cursor riêng, nhưng không ngăn hai thread ghi cùng byte.

Nếu nhiều thread ghi vào mapping:

- Chia vùng file theo partition không chồng lấn nếu có thể.
- Dùng lock cho record hoặc vùng dữ liệu cần cập nhật chung.
- Thiết kế commit marker/version để phát hiện ghi dở.
- Không giả định putInt() hoặc chuỗi nhiều lần put() là một transaction nguyên tử.
- Dùng file lock khi cần phối hợp với process khác và mọi bên tuân thủ giao thức.

Read-only view chỉ ngăn code thông qua view đó ghi dữ liệu; nó không ngăn một mapping khác hoặc process khác sửa file backing.

## 18. Mapping và file descriptor có lifetime khác nhau

Sau khi map thành công, channel có thể được đóng mà mapping vẫn còn. Điều này có nghĩa:

- File descriptor của FileChannel có thể đã được giải phóng.
- Mapping vẫn chiếm vùng địa chỉ ảo.
- Buffer và view còn reachable vẫn có thể giữ mapping.
- OS có thể giữ page cache hoặc backing file object theo lifetime của mapping.

Khi điều tra Too many open files, kiểm tra channel/descriptor. Khi điều tra mapped memory tăng, kiểm tra buffer pool, mapping count, references và OS memory. Hai vấn đề có thể xuất hiện cùng lúc nhưng không phải cùng một loại leak.

Trên một số nền tảng, mapping còn sống có thể cản trở xóa hoặc thay thế file. Trên nền tảng khác, file có thể được unlink nhưng block lưu trữ chỉ được thu hồi khi mapping/handle cuối cùng được đóng. Cần kiểm tra hành vi cụ thể trên OS/filesystem đang chạy.

## 19. Mapping file tạm và dung lượng đĩa

File tạm được map vẫn chiếm dung lượng filesystem. Việc mapping không làm nội dung file trở thành dữ liệu chỉ nằm trong RAM.

Một số rủi ro thường gặp:

- File tạm được tạo nhưng không bị xóa sau exception hoặc crash.
- File bị xóa khỏi directory nhưng mapping/handle vẫn giữ file object.
- Nhiều file lớn được tạo trong cùng temp directory và vượt quota.
- File READ_WRITE mapping có thể mở rộng file theo vùng được map.
- Buffer mapping cũ còn sống trong khi ứng dụng tạo mapping mới cho file thay thế.

Quản lý temp file cần có owner, tên hoặc ID theo operation, thư mục có quota, chính sách cleanup và cơ chế phục hồi file mồ côi sau restart. Không xóa file đang được mapping/reader sử dụng nếu contract của ứng dụng không cho phép.

## 20. Theo dõi mapping và memory pressure

Nên kết hợp nhiều nguồn metric:

| Metric | Nguồn | Mục đích |
|---|---|---|
| Mapped buffer count | BufferPoolMXBean | Số buffer mapping JVM ghi nhận |
| Mapped capacity | BufferPoolMXBean | Tổng capacity đã map |
| Mapped memory used | BufferPoolMXBean | Ước lượng bộ nhớ pool sử dụng |
| Process RSS | OS/container | Bộ nhớ resident của process |
| Virtual size/address space | OS | Không gian địa chỉ process |
| Container memory | cgroup/runtime | Mức sử dụng theo giới hạn container |
| Open file descriptors | OS/process | Phát hiện channel/handle leak |
| Filesystem free space | filesystem/quota | Phát hiện temp file/disk exhaustion |
| Page fault/I/O latency | OS/JFR phù hợp | Xác định truy cập mapping bị chậm |

Đặt cảnh báo khi mapped capacity tăng liên tục mà workload đã kết thúc, RSS/container memory tiến gần giới hạn, số file descriptor không trở về baseline hoặc temp directory tăng dung lượng không giảm.

Không đặt ngưỡng chỉ dựa trên tổng capacity mapping. Mapping lớn nhưng ít trang được truy cập có thể có RSS thấp; ngược lại, working set nhỏ nhưng bị truy cập dày có thể gây page fault và I/O latency đáng kể.

## 21. Chọn MappedByteBuffer hay FileChannel read/write?

Memory mapping không phải lúc nào cũng nhanh hơn I/O thông thường.

| Tiêu chí | Memory mapping | FileChannel read/write |
|---|---|---|
| Random access | Thuận tiện qua offset và buffer | Cần position/read hoặc quản lý buffer |
| Lifetime | Mapping có thể sống lâu hơn channel | Buffer/channel có scope rõ hơn |
| Giải phóng | MappedByteBuffer truyền thống phụ thuộc cleanup runtime | Đóng channel và bỏ buffer theo scope |
| File lớn | Bị giới hạn capacity int cho một MappedByteBuffer | Có thể đọc theo chunk với offset long |
| Page fault | Có thể phát sinh khi chạm trang | I/O được thể hiện qua read/write |
| Ghi dữ liệu | Qua mapping và force | Qua write và force của channel |
| Phù hợp | Random access, file-backed data lớn với lifetime kiểm soát | Streaming, xử lý tuần tự, cần scope resource rõ |

Hãy benchmark trên workload thực tế. Mapping có thể giảm chi phí copy trong một số tình huống, nhưng page fault, memory pressure, filesystem và truy cập ngẫu nhiên có thể làm hiệu năng khác dự đoán.

## 22. Quy trình thiết kế lifetime cho mapping

1. **Xác định use case:** đọc tuần tự, random access, ghi tại chỗ hay chia sẻ file giữa process.
2. **Chọn API:** MappedByteBuffer truyền thống, MemorySegment/Arena trên JDK 22+, hoặc FileChannel read/write.
3. **Giới hạn vùng map:** không map toàn file nếu chỉ cần một phần.
4. **Xác định owner:** một component chịu trách nhiệm quản lý mapping và mọi view.
5. **Đặt lifetime:** xác định mapping được dùng trong một task, batch hay cache có giới hạn.
6. **Phối hợp reader/writer:** lock, partition hoặc version protocol.
7. **Bảo vệ file backing:** không truncate/replace khi mapping còn được sử dụng.
8. **Force khi cần:** xác định commit và durability contract cho dữ liệu ghi.
9. **Giới hạn tài nguyên:** số mapping đồng thời, mapped capacity, RSS và temp disk usage.
10. **Cleanup:** với MappedByteBuffer, bỏ mọi reference và không giả định unmap tức thời; với Arena, đóng đúng scope sau khi mọi access kết thúc.
11. **Instrument:** BufferPoolMXBean, RSS, page fault, descriptor và filesystem free space.
12. **Kiểm thử:** file rỗng/lớn, mapping nhiều lần, concurrent access, truncate/rotate, crash và memory pressure.

## 23. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nghĩ đóng FileChannel sẽ unmap buffer | Mapping vẫn còn sống | Quản lý riêng lifetime của mapping |
| Giữ MappedByteBuffer trong cache không giới hạn | Mapped capacity và virtual memory tăng | Giới hạn cache và thời gian giữ |
| Dùng reflection/Unsafe để unmap | Phụ thuộc JDK, rủi ro use-after-unmap | Dùng API có lifetime xác định nếu có thể |
| Quên view/slice còn giữ mapping | Mapping không được thu hồi như dự kiến | Quản lý mọi reference và callback |
| Map file lớn hơn capacity ByteBuffer | Không biểu diễn được vùng mapping | Chia chunk, I/O theo buffer hoặc MemorySegment |
| Gọi load() cho file lớn | Tăng memory pressure và I/O | Chỉ nạp working set cần thiết |
| Tin isLoaded() là bảo đảm | Trang có thể bị reclaim sau đó | Dùng như hint, đo page fault |
| Truncate file khi mapping còn sống | Lỗi truy cập phụ thuộc nền tảng | Phối hợp lifetime và rotate |
| Coi force() là transaction | File có thể vẫn ở trạng thái logic dở dang | Thiết kế commit/version/journal |
| Chỉ xem heap usage | Bỏ sót mapped/native memory và disk usage | Ghép JVM, OS và filesystem metrics |

## 24. Checklist review

- [ ] Đã xác định mapping mode: READ_ONLY, READ_WRITE hay PRIVATE.
- [ ] Đã xác định offset, size và giới hạn capacity của MappedByteBuffer.
- [ ] Không nhầm lifetime của FileChannel với mapping.
- [ ] Đã kiểm tra mọi duplicate, slice và read-only view có thể giữ mapping.
- [ ] Không dựa vào GC để đáp ứng deadline giải phóng mapping.
- [ ] Không dựa vào Unsafe/reflection như API unmap portable.
- [ ] Đã cân nhắc MemorySegment/Arena nếu dùng JDK 22 trở lên và cần lifetime xác định.
- [ ] Không truy cập MemorySegment sau khi Arena đóng.
- [ ] Có giao thức đồng bộ khi nhiều thread/process đọc ghi mapping.
- [ ] Không truncate hoặc replace file khi mapping còn được dùng.
- [ ] Có chính sách force/commit phù hợp với yêu cầu durability.
- [ ] Đo mapped buffer pool, RSS, container memory, file descriptor và disk free space.
- [ ] Có giới hạn số mapping và dung lượng temp file.
- [ ] Đã kiểm thử trên đúng OS và filesystem production.

MappedByteBuffer giúp truy cập file qua vùng nhớ, nhưng mapping là tài nguyên có lifetime riêng. Đóng FileChannel chỉ giải phóng channel; nó không unmap buffer. Với API truyền thống, cần kiểm soát reference và không dựa vào GC để giải phóng đúng thời điểm. Khi cần lifetime xác định, API MemorySegment/Arena trên JDK 22 trở lên là lựa chọn đáng cân nhắc. Kết hợp ownership rõ, giới hạn mapping, đồng bộ file backing và quan sát cả JVM lẫn hệ điều hành sẽ giúp tránh mapped-memory growth, lỗi file rotation và áp lực dung lượng đĩa.

