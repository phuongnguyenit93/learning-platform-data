# Vòng đời direct buffer và thời điểm bộ nhớ native được thu hồi

Direct buffer trong Java cho phép thao tác dữ liệu qua vùng nhớ nằm ngoài heap Java. Chúng hữu ích cho một số đường I/O, đặc biệt khi thư viện hoặc hệ điều hành có thể làm việc trực tiếp với vùng nhớ native. Tuy nhiên, bộ nhớ này không được quản lý giống object thông thường trên heap. Một đối tượng ByteBuffer có thể đã không còn được ứng dụng sử dụng nhưng vùng nhớ native bên dưới chưa chắc được thu hồi ngay.

Đây là điểm quan trọng khi quản lý tài nguyên runtime. Heap có thể vẫn ổn định trong khi direct memory, mapped memory hoặc native allocation tăng dần. Nếu chỉ theo dõi heap usage, ứng dụng có thể không nhận ra container đang tiến gần memory limit. Ngược lại, gọi GC thường xuyên hoặc cố giải phóng buffer bằng API nội bộ có thể làm hệ thống kém ổn định hơn.

Bài học này giải thích vòng đời của direct buffer, ownership giữa buffer và các view như slice/duplicate, cách pool quản lý lease, thời điểm Cleaner/GC thu hồi bộ nhớ, sự khác nhau giữa direct memory và native memory nói chung, cùng các công cụ theo dõi và cách thiết kế vòng đời có thể kiểm soát.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt heap buffer, direct buffer, mapped buffer và các vùng native memory khác.
- Mô tả vòng đời của ByteBuffer.allocateDirect và lý do thời điểm thu hồi không xác định.
- Giải thích vì sao slice, duplicate và attachment có thể giữ vùng nhớ gốc sống lâu hơn.
- Phân biệt owner của vùng nhớ, borrower của buffer và lease do pool cấp.
- Thiết kế buffer pool có giới hạn, trả buffer đúng một lần và không dùng sau khi trả.
- Dùng BufferPoolMXBean, Native Memory Tracking, process RSS và container metrics để theo dõi.
- Nhận biết giới hạn của MaxDirectMemorySize và quan hệ giữa direct memory với memory limit của container.
- Chọn API có vòng đời tường minh như Foreign Function & Memory API/Arena khi cần quản lý native allocation xác định.

## 1. Heap buffer và direct buffer

ByteBuffer là API NIO dùng để đọc, ghi và thao tác dữ liệu dạng byte. Có hai cách cấp phát phổ biến:

~~~java
ByteBuffer heapBuffer = ByteBuffer.allocate(1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(1024);
~~~

Heap buffer sử dụng mảng byte nằm trong heap Java. Direct buffer thường lưu dữ liệu trong vùng nhớ ngoài heap và giữ một object Java đại diện cho vùng nhớ đó. Object ByteBuffer vẫn nằm trên heap; phần dữ liệu mà nó quản lý nằm ngoài heap.

| Đặc điểm | Heap buffer | Direct buffer |
|---|---|---|
| Vị trí dữ liệu | Heap Java, thường là byte array | Vùng nhớ ngoài heap do runtime/native allocator quản lý |
| Thu hồi | Theo reachability và GC của object/array | Vùng native được giải phóng theo cơ chế quản lý direct buffer, thường gắn với Cleaner và GC |
| Cấp phát | Thường nhẹ hơn | Có thể tốn chi phí cấp phát native và thiết lập metadata |
| Phù hợp | Xử lý dữ liệu trong Java, buffer nhỏ hoặc ngắn hạn | Một số đường I/O và thư viện có thể tận dụng vùng nhớ native |
| Giám sát | Heap metrics và GC | Direct BufferPoolMXBean, native memory và process/container metrics |
| Giải phóng tường minh | Không cần close cho byte array | ByteBuffer.allocateDirect không cung cấp public close/free trực tiếp |

Direct buffer không mặc định nhanh hơn heap buffer trong mọi tình huống. Việc sử dụng nó phụ thuộc kích thước dữ liệu, pattern I/O, số lần copy, chi phí cấp phát, thời gian giữ và khả năng tái sử dụng. Với buffer nhỏ, ngắn hạn hoặc workload chủ yếu thao tác trong Java, chi phí native allocation và quản lý vòng đời có thể lớn hơn lợi ích.

Nên benchmark trên workload thực tế trước khi chuyển heap buffer sang direct buffer.

Direct buffer cũng không tự động có nghĩa là zero-copy. Một API I/O hoặc thư viện có thể vẫn phải copy dữ liệu vì yêu cầu định dạng, alignment, buffering hoặc cách triển khai của provider. Lợi ích chỉ xuất hiện khi đường xử lý thực sự tận dụng vùng nhớ direct để giảm copy hoặc tương tác hiệu quả hơn với native I/O.

## 2. Vòng đời của ByteBuffer.allocateDirect

Khi gọi allocateDirect, JVM tạo object ByteBuffer và cấp phát vùng nhớ native để chứa dữ liệu. Object buffer giữ thông tin về capacity, position, limit, mark và thông tin quản lý vùng nhớ.

Vòng đời khái quát:

1. **Allocate:** ứng dụng gọi ByteBuffer.allocateDirect; JVM cấp phát vùng nhớ native và tạo object đại diện.
2. **Use:** ứng dụng đọc/ghi dữ liệu qua buffer.
3. **Reference retention:** các biến, collection, task, view hoặc callback có thể tiếp tục giữ object buffer.
4. **Unreachable:** khi không còn đường tham chiếu mạnh từ GC root đến buffer và các object giữ nó, buffer trở thành eligible for reclamation.
5. **Cleanup processing:** cơ chế Cleaner/cleanup của runtime được xử lý khi GC phát hiện object liên quan không còn reachable.
6. **Native memory release:** vùng nhớ native được giải phóng bởi cleanup action sau đó.

~~~mermaid
flowchart TD
    A[allocateDirect] --> B[Object ByteBuffer và vùng nhớ native]
    B --> C[Đọc hoặc ghi dữ liệu]
    C --> D{Còn strong reference?}
    D -- Có --> C
    D -- Không --> E[Eligible for GC]
    E --> F[GC phát hiện object không còn reachable]
    F --> G[Cleaner/cleanup được xử lý]
    G --> H[Giải phóng vùng nhớ native]
~~~

Sơ đồ thể hiện nguyên tắc tổng quát. Thời điểm GC chạy và thời điểm cleanup hoàn tất không được ứng dụng kiểm soát chính xác.

### Object wrapper và native allocation

Direct buffer không phải là một vùng native memory hoàn toàn độc lập với Java object. Object wrapper giữ metadata và liên kết đến vùng nhớ native. Nếu wrapper còn reachable, runtime phải giữ vùng nhớ mà nó đại diện.

Ngược lại, việc một biến cục bộ ra khỏi scope không bảo đảm wrapper lập tức unreachable. Tham chiếu có thể còn trong field, collection, task queue, lambda, thread stack hoặc view được tạo từ buffer.

Vì vậy, việc quản lý vòng đời direct buffer cần xem cả object graph Java và vùng native được cấp phát.

## 3. Khi nào direct memory thực sự được thu hồi?

Đối với ByteBuffer được tạo bằng ByteBuffer.allocateDirect, Java SE không cung cấp phương thức close/free công khai để ứng dụng giải phóng native memory ngay tại một thời điểm tùy ý.

Trong các triển khai HotSpot, direct buffer thường gắn với cơ chế Cleaner. Khi object quản lý vùng nhớ không còn reachable, GC có thể phát hiện điều đó và cleanup action được thực hiện để giải phóng native memory.

Cần phân biệt ba thời điểm:

- **Không còn được dùng về mặt nghiệp vụ:** code không còn cần buffer.
- **Không còn reachable:** không còn strong reference từ GC root đến object quản lý buffer hoặc object giữ nó.
- **Native memory đã được giải phóng:** cleanup action đã thực sự chạy và trả vùng nhớ cho allocator/hệ điều hành theo cơ chế tương ứng.

Ba thời điểm này không nhất thiết trùng nhau.

Một buffer có thể đã hết ý nghĩa nghiệp vụ nhưng vẫn reachable do bị giữ trong collection hoặc callback. Một buffer đã unreachable có thể vẫn chờ GC phát hiện. Sau khi Cleaner được kích hoạt, cleanup còn có thể diễn ra bất đồng bộ so với thời điểm ứng dụng bỏ tham chiếu.

Do đó:

- Không giả định native memory được giải phóng ngay khi biến buffer ra khỏi scope.
- Không dựa vào System.gc() để giải phóng buffer đúng thời điểm; đây chỉ là yêu cầu/gợi ý GC và JVM có thể không thực hiện như mong muốn.
- Không dùng finalization làm cơ chế quản lý direct memory; finalization không có thời điểm chạy xác định và đã bị deprecated.
- Không dùng reflection hoặc internal API để gọi Cleaner/Unsafe giải phóng buffer trong code ứng dụng thông thường. Các API này không phải hợp đồng Java SE ổn định, có thể bị giới hạn bởi module encapsulation và có thể gây use-after-free nếu còn view hoặc thread đang truy cập.
- Nếu cần thu hồi native memory xác định, chọn API có lifecycle tường minh hoặc một abstraction pool/lease do ứng dụng kiểm soát.

Ngay cả khi cleanup đã trả allocation về native allocator, RSS của process cũng không nhất thiết giảm ngay. Allocator có thể giữ page để tái sử dụng, và OS có thể tiếp tục tính một số page vào working set cho đến khi có áp lực bộ nhớ hoặc cơ chế reclaim phù hợp. Vì vậy, cần phân biệt allocation đã được giải phóng ở tầng ứng dụng với RSS mà hệ điều hành đang báo cáo.

### Direct memory có thể gây OutOfMemoryError dù heap còn trống

Một ứng dụng có thể có heap usage thấp nhưng vẫn gặp lỗi cấp phát direct buffer, ví dụ lỗi thường được báo với thông điệp Direct buffer memory. Nguyên nhân là giới hạn direct memory hoặc native memory đã bị chạm trong khi heap vẫn còn dung lượng.

Heap Xmx không phải tổng ngân sách bộ nhớ của tiến trình. Direct buffer, mapped memory, metaspace, code cache, thread stack, JNI/native allocation và các thư viện native đều có thể tiêu thụ bộ nhớ ngoài heap.

## 4. View như slice và duplicate có thể giữ buffer gốc

ByteBuffer hỗ trợ các phương thức tạo view như:

- slice(): tạo view bắt đầu tại vị trí hiện tại của buffer.
- duplicate(): tạo view có position/limit/mark độc lập nhưng chia sẻ dữ liệu.
- asReadOnlyBuffer(): tạo view chỉ đọc nhưng vẫn chia sẻ dữ liệu nền.

Các view không nhất thiết cấp phát một vùng nhớ dữ liệu mới. Chúng có thể chia sẻ vùng nhớ nền với buffer gốc. Trong các triển khai direct buffer của JVM, view thường giữ attachment hoặc tham chiếu liên quan đến buffer gốc để bảo đảm vùng nhớ nền còn sống.

Ví dụ:

~~~java
ByteBuffer root = ByteBuffer.allocateDirect(1024);
ByteBuffer view = root.slice();

// view vẫn có thể truy cập cùng vùng dữ liệu nền.
view.put(0, (byte) 42);

root = null;
// Không thể kết luận native memory đã được thu hồi:
// view vẫn giữ liên kết đến vùng nhớ gốc.
~~~

Việc gán root = null không giải phóng vùng nhớ nếu view vẫn còn reachable. Đây là nguyên nhân khiến một buffer lớn có thể sống lâu hơn dự kiến khi chỉ một slice nhỏ được lưu lại.

### Giữ một view nhỏ có thể giữ toàn bộ allocation lớn

Giả sử ứng dụng cấp phát direct buffer 64 MiB, sau đó tạo một slice 4 KiB và lưu slice trong cache. Nếu slice giữ vùng nhớ gốc, cả allocation 64 MiB vẫn cần tồn tại dù ứng dụng chỉ truy cập một phần nhỏ.

Nếu cần giữ dữ liệu nhỏ lâu dài, có thể copy phần cần thiết sang heap buffer hoặc một allocation nhỏ riêng, rồi bỏ toàn bộ các tham chiếu đến buffer lớn. Chi phí copy phải được cân nhắc, nhưng có thể giảm retained native memory đáng kể.

Không được trả buffer gốc về pool trong khi view/slice vẫn còn được consumer sử dụng. Khi pool tái sử dụng vùng nhớ, view cũ có thể đọc dữ liệu của borrower mới hoặc ghi đè dữ liệu của họ.

## 5. Ownership: ai sở hữu direct buffer?

Ownership quyết định ai chịu trách nhiệm quản lý vòng đời. Với direct buffer, cần phân biệt:

- **Allocator/owner:** thành phần tạo allocation hoặc quản lý pool chứa allocation.
- **Borrower:** thành phần được cấp quyền sử dụng buffer trong một phạm vi.
- **View holder:** thành phần giữ slice/duplicate/read-only view; view vẫn có thể giữ vùng nhớ nền sống.
- **Pool:** quản lý số allocation, trạng thái available/leased, giới hạn dung lượng và thời điểm loại bỏ allocation.

Với buffer tạo trực tiếp bằng allocateDirect, object Java không có close công khai. Ứng dụng thường quản lý vòng đời bằng cách giới hạn phạm vi tham chiếu và để runtime thu hồi sau khi object không còn reachable.

Với buffer pool, pool sở hữu các allocation; consumer chỉ mượn một lease. Consumer phải trả lease đúng một lần và không dùng buffer sau khi trả. Pool chỉ được tái sử dụng hoặc giải phóng allocation khi không còn borrower hợp lệ.

Một hợp đồng lease có thể được biểu diễn như sau:

~~~java
public interface BufferLease extends AutoCloseable {
    ByteBuffer buffer();

    @Override
    void close();
}
~~~

Consumer dùng lease trong scope:

~~~java
try (BufferLease lease = bufferPool.acquire()) {
    ByteBuffer buffer = lease.buffer();
    buffer.clear();

    readData(buffer);
    buffer.flip();

    process(buffer);
}
// close trả buffer về pool theo hợp đồng.
~~~

Ví dụ giả định bufferPool có API acquire và close của lease trả allocation về pool. Buffer không được sử dụng sau khi lease đóng. Nếu process giữ lại slice hoặc duplicate, lease không nên được trả cho đến khi mọi view đã hết sử dụng.

### Quy tắc của pool

Một pool an toàn cần có:

- Giới hạn số buffer và tổng dung lượng native memory.
- Trạng thái rõ ràng: AVAILABLE, LEASED, RETURNED, DESTROYED.
- Kiểm soát release đúng một lần.
- Chính sách khi borrower giữ buffer quá lâu.
- Xử lý exception, cancellation và timeout.
- Cơ chế từ chối hoặc chờ có giới hạn khi pool cạn.
- Shutdown chỉ sau khi lease đang hoạt động đã được trả hoặc bị thu hồi theo hợp đồng.
- Metrics về available, leased, pending, allocation bytes và lease duration.

Không nên để pool phát triển vô hạn khi tải tăng. Nếu pool cạn, cần quyết định chờ trong giới hạn, từ chối sớm hoặc tạo allocation mới trong một ngân sách đã định.

## 6. Buffer pooling và trade-off

Cấp phát direct buffer có thể tốn kém hơn cấp phát heap buffer vì phải cấp phát native memory và quản lý metadata. Với workload có nhiều buffer cùng kích thước được dùng lặp lại, pooling có thể giảm số lần cấp phát/thu hồi và làm latency ổn định hơn.

Tuy nhiên, pool cũng có chi phí:

- Giữ buffer rảnh vẫn tiêu thụ native memory.
- Buffer pool không giới hạn có thể giữ bộ nhớ lâu dài.
- Pool phức tạp cần quản lý concurrency, ownership và shutdown.
- Buffer quá lớn hoặc không phù hợp kích thước request làm tăng internal fragmentation.
- Borrower quên trả buffer gây pool starvation.
- Trả buffer quá sớm khi view còn sống gây lỗi dữ liệu.

Cần đo cả allocation rate và retained pool capacity. Một pool có ít allocation mới nhưng giữ hàng trăm MiB rảnh vẫn có thể gây áp lực lên container.

### Chọn kích thước và số lượng buffer

Nếu mỗi buffer có capacity B và pool giữ tối đa N buffer, ngân sách payload xấp xỉ:

**Pool payload budget = B × N**

Ví dụ, pool có 128 buffer, mỗi buffer 256 KiB:

**128 × 256 KiB = 32 MiB**

Con số này chưa tính metadata, alignment, allocator overhead và các allocation native khác. Cần cộng vào ngân sách bộ nhớ của tiến trình/container.

Với buffer kích thước thay đổi, nên cân nhắc pool theo các lớp kích thước hoặc giới hạn theo tổng byte thay vì chỉ số lượng object.

## 7. Direct memory, mapped memory và native memory không giống nhau

Các thuật ngữ này thường bị dùng lẫn nhau nhưng có phạm vi khác nhau.

| Loại | Ý nghĩa | Cách theo dõi/thu hồi |
|---|---|---|
| Direct buffer memory | Vùng nhớ ngoài heap gắn với NIO direct buffer | BufferPoolMXBean pool direct; cleanup theo lifecycle của direct buffer/Cleaner hoặc pool |
| Mapped buffer memory | Vùng file được ánh xạ vào không gian địa chỉ tiến trình | BufferPoolMXBean pool mapped; vòng đời mapping phụ thuộc buffer/API và OS |
| JNI/native allocation | Bộ nhớ cấp phát từ thư viện native hoặc JNI, ví dụ malloc/free | Theo dõi bằng công cụ native, NMT nếu được instrument, process RSS; phải tuân theo API owner |
| Thread stack | Bộ nhớ stack của platform thread | Phụ thuộc số thread và cấu hình stack; giải phóng khi thread kết thúc |
| Metaspace | Metadata class của JVM | Theo dõi MemoryPoolMXBean/NMT; classloader cần được thu hồi |
| Code cache | Bộ nhớ chứa mã máy JIT | Theo dõi qua JVM metrics/NMT |
| Native library buffers | Buffer riêng của thư viện như compression, TLS hoặc networking | Theo dõi theo công cụ và tài liệu thư viện |

Direct memory chỉ là một phần của native memory. Một process có thể tiêu thụ native memory lớn hơn nhiều so với direct buffer pool.

Mapped buffer cũng khác direct buffer thông thường. File mapping ánh xạ nội dung file vào không gian địa chỉ tiến trình và thường dựa vào page cache của hệ điều hành. Nó không đơn giản là một vùng direct buffer được malloc giống nhau. Dung lượng mapping, resident pages và memory accounting phụ thuộc OS/container.

Với FileChannel.map kiểu cũ trả về MappedByteBuffer, ứng dụng không có phương thức public unmap chung trong Java SE để giải phóng mapping ngay lập tức. Mapping thường được thu hồi theo vòng đời object và cơ chế runtime/OS. Trên JDK 22 trở lên, API FileChannel.map có overload nhận Arena và trả về MemorySegment, cho phép gắn mapping với scope có thể đóng tường minh.

## 8. Giải phóng native memory có kiểm soát bằng Foreign Function & Memory API

Nếu ứng dụng tự quản lý native allocation và cần xác định rõ thời điểm giải phóng, Foreign Function & Memory API (FFM) cung cấp MemorySegment và Arena. API này được hoàn thiện trong JDK 22.

Arena quản lý lifetime của các MemorySegment được cấp phát trong arena. Khi arena đóng, các segment thuộc scope đó không còn được truy cập hợp lệ và vùng native memory do arena quản lý được giải phóng theo hợp đồng.

Ví dụ:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);

    segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 7);
    byte value = segment.get(ValueLayout.JAVA_BYTE, 0);

    System.out.println(value);
}
// Arena đóng và vùng nhớ được quản lý bởi arena được giải phóng.
~~~

Ví dụ dùng confined arena: chỉ thread sở hữu arena được truy cập segment trong scope đó. Đây là lựa chọn phù hợp khi một thread quản lý toàn bộ thao tác native trong một phạm vi ngắn.

Nếu nhiều thread cần truy cập segment, có thể cân nhắc Arena.ofShared(), nhưng cần quản lý đồng thời và thời điểm đóng. Không được đóng arena khi thread khác còn sử dụng segment.

### Arena không làm mọi native allocation tự động an toàn

FFM quản lý lifetime của các allocation được tạo trong arena. Nó không tự động quản lý bộ nhớ mà thư viện native khác tự malloc nếu thư viện không cung cấp hợp đồng tích hợp. Khi gọi native function, cần bảo đảm:

- Segment còn alive trong suốt thời gian native code truy cập.
- Không đóng arena trước khi native call hoàn tất.
- Không để native code giữ pointer sau khi scope kết thúc nếu API không cho phép.
- Xác định rõ ai sở hữu pointer và ai giải phóng nó.
- Chuyển dữ liệu hoặc dùng shared arena khi cần lifetime vượt qua thread hiện tại.

Với API C/native, một pointer có thể được giữ bên trong thư viện sau khi hàm Java trả về. Khi đó, chỉ dùng try-with-resources quanh lời gọi là chưa đủ nếu native code tiếp tục dùng pointer bất đồng bộ.

### Mapped file với Arena trên JDK 22+

FileChannel cung cấp overload map nhận Arena trong các JDK có FFM API hoàn thiện. Mapping trả về MemorySegment và lifetime gắn với arena:

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ);
     Arena arena = Arena.ofConfined()) {

    MemorySegment mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        0,
        channel.size(),
        arena
    );

    process(mapped);
}
// Arena đóng, mapping gắn với segment được kết thúc theo scope.
~~~

Đây là ví dụ cho JDK 22 trở lên. Cần kiểm tra kích thước file, quyền truy cập, giới hạn segment và việc không để segment thoát khỏi scope. Không dùng segment sau khi arena đã đóng.

## 9. BufferPoolMXBean để theo dõi direct và mapped buffer

JVM cung cấp BufferPoolMXBean trong java.lang.management để theo dõi các buffer pool mà JVM công bố, thường gồm direct và mapped.

Các giá trị quan trọng:

- getCount(): số buffer trong pool.
- getTotalCapacity(): tổng capacity của buffer.
- getMemoryUsed(): lượng memory được pool báo cáo đang sử dụng; có thể trả về -1 nếu không xác định được.

Ví dụ:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s: count=%d, capacity=%d, memoryUsed=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
~~~

Tên pool thường có direct và mapped trong HotSpot, nhưng không nên hardcode rằng mọi JVM đều phải công bố đúng hai pool đó. Hãy đọc tên và giá trị thực tế từ runtime.

### Diễn giải số liệu

- Count tăng liên tục có thể cho thấy ứng dụng tạo nhiều buffer hoặc giữ nhiều buffer sống.
- MemoryUsed tăng nhưng heap ổn định có thể cho thấy direct/mapped memory tăng.
- TotalCapacity cho biết tổng dung lượng logic của buffer, không nhất thiết bằng chính xác resident memory trên OS.
- MemoryUsed và RSS không nhất thiết bằng nhau do allocator, page mapping, committed/resident pages và các nguồn native khác.

BufferPoolMXBean chỉ theo dõi các pool mà JVM công bố. Nó không phải công cụ đo toàn bộ native memory của process.

## 10. Native Memory Tracking và container memory

Native Memory Tracking (NMT) của HotSpot giúp phân loại một phần bộ nhớ native JVM quản lý, ví dụ Java heap, class metadata, thread, code, GC và compiler. NMT phải được bật khi khởi động JVM.

Ví dụ bật chế độ summary:

~~~bash
java -XX:NativeMemoryTracking=summary -jar application.jar
~~~

Sau khi JVM chạy, có thể xem báo cáo:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

Nếu cần chi tiết hơn, có thể bật detail nhưng overhead và lượng dữ liệu theo dõi sẽ cao hơn. NMT không nhất thiết bao quát mọi allocation của thư viện native bên thứ ba nếu chúng không được JVM theo dõi.

Để hiểu tổng bộ nhớ tiến trình, cần kết hợp:

- Heap used/committed/max.
- BufferPoolMXBean direct và mapped.
- NMT categories.
- Process RSS hoặc working set.
- Container memory current/limit.
- Số thread và stack.
- Các metrics riêng của native library hoặc buffer pool.

### Vì sao container có thể OOM dù heap còn thấp?

Giả sử container có memory limit 1 GiB. JVM dùng 400 MiB heap, 120 MiB direct buffer, 80 MiB metaspace/code cache, 100 MiB thread stack và 200 MiB native/library/mapped resident memory. Tổng đã gần 900 MiB, chưa kể overhead khác và dao động tải.

Nếu chỉ nhìn heap 400 MiB và Xmx 600 MiB, có thể nghĩ ứng dụng còn nhiều headroom. Nhưng container tính tổng bộ nhớ được charge theo cơ chế của cgroup; khi chạm limit, process có thể bị OOM kill dù heap chưa đạt Xmx.

Do đó, heap sizing và direct memory sizing phải nằm trong một memory budget tổng thể.

## 11. MaxDirectMemorySize và giới hạn cấp phát

HotSpot có tùy chọn:

~~~bash
-XX:MaxDirectMemorySize=256m
~~~

Tùy chọn này đặt giới hạn cho lượng memory được quản lý bởi cơ chế NIO direct buffer của JVM. Khi vượt giới hạn, việc cấp phát direct buffer có thể thất bại sau khi runtime thực hiện các bước thu hồi/thử lại phù hợp.

Cần nhớ:

- Đây không phải giới hạn tổng native memory của process.
- Không bao gồm mọi JNI/native allocation hoặc mọi thư viện bên thứ ba.
- Không thay thế memory limit của container.
- Không phải giá trị nên đặt bằng toàn bộ phần RAM còn lại.
- Pool giữ direct buffer rảnh vẫn có thể tiêu thụ phần ngân sách này.
- Một số thư viện có allocator/pool native riêng và có thể có cấu hình giới hạn khác.

Ví dụ container có 1 GiB memory limit không nên mặc định đặt MaxDirectMemorySize=1g. Cần dự trữ cho heap, metaspace, code cache, thread stack, GC/native runtime, thư viện và headroom.

## 12. Xử lý lỗi và các tình huống vòng đời

### Direct buffer được cấp phát nhưng không còn tham chiếu rõ ràng

Nếu buffer trở thành unreachable, runtime có thể thu hồi sau GC và cleanup. Không có thời điểm xác định để ứng dụng dựa vào. Nếu ứng dụng cần quản lý dung lượng chặt, dùng pool có giới hạn hoặc API có lifetime rõ ràng.

### Buffer được giữ trong collection hoặc callback

Tìm đường tham chiếu từ GC root. Static field, listener, task queue, ThreadLocal hoặc cache có thể giữ buffer. Xóa tham chiếu đúng vòng đời và kiểm tra view/slice.

### Buffer pool bị cạn

Đo leased count, pending acquire và lease duration. Xác định borrower nào giữ lâu. Đặt acquisition timeout, giới hạn concurrency và từ chối/backpressure khi pool đầy. Không tăng pool vô hạn để che giấu việc borrower không trả buffer.

### Buffer bị trả hai lần

Dùng lease handle có trạng thái để bảo đảm release một lần. Release hai lần có thể khiến cùng vùng nhớ được cấp cho nhiều borrower đồng thời, gây ghi đè dữ liệu hoặc lỗi khó tái hiện.

### Buffer bị trả khi view vẫn còn được dùng

Không trả buffer cho pool khi slice/duplicate còn được consumer sử dụng. Xác định ownership của view và bảo đảm tất cả tác vụ bất đồng bộ hoàn tất trước release.

### Native memory tăng nhưng direct pool ổn định

Điều tra JNI, thư viện compression/TLS/networking, mapped files, thread stack, metaspace, code cache và allocator native. BufferPoolMXBean chỉ là một phần bức tranh.

## 13. Quy trình chẩn đoán direct memory tăng

1. Ghi nhận heap used/committed/max, direct/mapped pool count, capacity và memoryUsed.
2. Ghi nhận process RSS và container memory current/limit cùng mốc thời gian.
3. Kiểm tra số direct buffer đang sống và số buffer trong pool.
4. Kiểm tra cấu hình MaxDirectMemorySize và các giới hạn riêng của thư viện.
5. Bật NMT khi cần phân tích native memory JVM; so sánh baseline và diff sau một khoảng tải.
6. Lấy heap dump nếu nghi ngờ Java wrapper hoặc object graph giữ direct buffer.
7. Dùng path to GC roots để tìm collection, callback, thread, cache hoặc view đang giữ buffer.
8. Kiểm tra pool lease duration, acquire pending, release count và buffer bị giữ lâu.
9. Đối chiếu thời điểm allocation tăng với request rate, concurrency, task queue và dependency latency.
10. Sau khi sửa, chạy lại cùng workload và xác nhận direct memory/RSS ổn định sau khi tải giảm.

Không nên kết luận có direct buffer leak chỉ từ một lần memoryUsed tăng. Một pool có thể giữ buffer để tái sử dụng; allocator có thể giữ vùng nhớ đã giải phóng để dùng lại; mapped pages có thể vẫn resident hoặc được OS reclaim theo nhu cầu. Cần quan sát xu hướng và ownership.

## 14. Ví dụ tổng hợp: buffer pool cho xử lý network

Giả sử một service nhận dữ liệu qua socket, dùng direct buffer để đọc payload và chuyển dữ liệu cho worker xử lý.

Một thiết kế cần:

1. Pool sở hữu các direct buffer với tổng dung lượng tối đa.
2. Handler acquire lease với timeout.
3. Handler đọc dữ liệu vào buffer và chuyển trạng thái buffer sang đọc.
4. Nếu worker xử lý đồng bộ, handler giữ lease đến khi xử lý xong rồi trả.
5. Nếu chuyển cho worker bất đồng bộ, ownership của lease được chuyển cho task; handler không được trả buffer ngay sau submit.
6. Nếu submit bị từ chối, handler vẫn giữ ownership và phải release.
7. Worker release lease trong finally sau khi mọi thao tác và view đã kết thúc.
8. Shutdown dừng nhận request mới, chờ lease đang hoạt động, rồi đóng pool.
9. Metrics theo dõi pool capacity, leased count, pending acquire, lease duration và native memory.

~~~mermaid
flowchart TD
    A[Socket handler] --> B[Acquire buffer lease]
    B --> C{Lease sẵn sàng?}
    C -- Không --> D[Timeout hoặc từ chối]
    C -- Có --> E[Đọc dữ liệu vào direct buffer]
    E --> F[Submit worker]
    F --> G{Submit thành công?}
    G -- Không --> H[Handler release lease]
    G -- Có --> I[Worker sở hữu lease]
    I --> J[Process payload]
    J --> K[Hoàn tất mọi view/task]
    K --> L[Worker release lease]
    L --> M[Pool tái sử dụng hoặc loại bỏ]
~~~

Nếu handler trả buffer ngay sau khi submit, worker có thể đọc dữ liệu đã bị ghi đè bởi request khác. Nếu worker không release khi exception, pool sẽ cạn. Nếu pool không giới hạn, native memory có thể tăng theo burst tải.

## 15. Checklist thiết kế và vận hành

- [ ] Đã xác định buffer là heap, direct, mapped hay native allocation từ thư viện.
- [ ] Đã benchmark lợi ích của direct buffer trên đúng workload.
- [ ] Đã xác định owner của từng allocation hoặc pool.
- [ ] Consumer chỉ sử dụng buffer trong thời gian giữ lease.
- [ ] Không dùng buffer hoặc view sau khi trả lease.
- [ ] Slice/duplicate/read-only view không làm kéo dài allocation ngoài ý muốn.
- [ ] Pool có giới hạn theo count và/hoặc tổng byte.
- [ ] Pool có acquisition timeout và chính sách khi cạn.
- [ ] Release đúng một lần trong thành công, exception, cancellation và submit rejection.
- [ ] Shutdown đợi borrower hoàn tất trước khi loại bỏ allocation.
- [ ] Không dựa vào System.gc() để giải phóng native memory đúng thời điểm.
- [ ] Không dùng internal Cleaner/Unsafe API như hợp đồng cleanup thông thường.
- [ ] MaxDirectMemorySize được tính trong memory budget, không coi là giới hạn toàn process.
- [ ] BufferPoolMXBean được theo dõi cùng RSS, NMT và container memory.
- [ ] Có quy trình heap dump/path to GC roots khi nghi ngờ object wrapper bị giữ.
- [ ] FFM Arena chỉ được đóng sau khi mọi truy cập native đã kết thúc.
- [ ] Đã kiểm tra tải đỉnh, pool exhaustion, timeout, cancellation và shutdown.

## Kết luận

Direct buffer lưu payload ngoài heap nhưng vẫn có object Java quản lý và liên kết đến vùng nhớ native. Với ByteBuffer.allocateDirect, Java SE không cung cấp public close/free trực tiếp; vùng native thường được thu hồi sau khi object không còn reachable, GC phát hiện và Cleaner cleanup được xử lý. Vì vậy, thời điểm giải phóng không xác định và có thể trễ hơn thời điểm ứng dụng ngừng sử dụng.

Slice, duplicate và callback có thể giữ vùng nhớ gốc sống lâu hơn. Pool giúp tái sử dụng allocation nhưng phải quản lý lease, giới hạn dung lượng và release đúng một lần. Khi cần lifetime native xác định, FFM Arena từ JDK 22 trở lên cung cấp scope có thể đóng tường minh cho các allocation do arena quản lý.

Để vận hành ổn định, hãy theo dõi BufferPoolMXBean, native memory, process RSS và container limit cùng nhau. Heap ổn định không bảo đảm tiến trình còn đủ bộ nhớ. Ownership rõ ràng, pool có giới hạn, cleanup theo scope và đo lường native memory giúp tránh direct buffer leak, pool starvation và container OOM.

