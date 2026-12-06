# DirectByteBuffer, ánh xạ tệp và vòng đời vùng nhớ ngoài heap

Java heap không phải vùng nhớ duy nhất mà một ứng dụng JVM sử dụng. NIO direct buffers, memory-mapped files, native libraries và Foreign Function & Memory API có thể sử dụng vùng nhớ nằm ngoài heap được quản lý trực tiếp bởi garbage collector. Bộ nhớ ngoài heap hữu ích khi cần trao đổi dữ liệu với native code, thực hiện I/O hoặc truy cập tệp lớn, nhưng vòng đời của nó khác object Java thông thường.

Một DirectByteBuffer có wrapper object nằm trên Java heap, trong khi vùng byte backing có thể nằm trong native memory. Khi wrapper không còn reachable, runtime có thể thu hồi vùng native qua cơ chế cleanup của implementation; thời điểm thu hồi không được bảo đảm tức thì. Một memory mapping lại gắn với vùng địa chỉ ảo ánh xạ tới file và chịu ảnh hưởng của page cache, page fault, hệ điều hành và vòng đời mapping.

Để quản lý đúng, cần phân biệt:

1. **Direct buffer:** vùng byte ngoài heap được truy cập qua ByteBuffer.
2. **Mapped file:** vùng địa chỉ ảo của tiến trình ánh xạ tới một phần file.
3. **Native memory:** vùng nhớ do JVM, thư viện native hoặc ứng dụng cấp phát ngoài Java heap.
4. **Wrapper/reference:** object Java giữ metadata và quyền truy cập tới vùng nhớ ngoài heap.
5. **Lifetime:** thời điểm vùng nhớ được giải phóng hoặc mapping bị đóng, có thể khác thời điểm object wrapper không còn được sử dụng.

Bài học thuộc chương **Bộ nhớ ngoài heap** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào DirectByteBuffer, ánh xạ tệp, vòng đời vùng nhớ, giới hạn bộ nhớ, chẩn đoán áp lực native memory và cách chọn API phù hợp.

## 1. Heap và off-heap khác nhau như thế nào?

### 1.1 Java heap

Java heap chứa các object được tạo bằng cơ chế cấp phát Java thông thường. Garbage collector theo dõi reachability của object và có thể thu hồi vùng nhớ khi object không còn reachable theo quy tắc GC.

Ví dụ:

~~~java
byte[] payload = new byte[1024 * 1024];
~~~

Mảng byte này là object trên heap. Nó được quản lý cùng vòng đời của object graph Java đang giữ reference tới nó.

### 1.2 Off-heap/native memory

Off-heap là cách gọi thực tế cho vùng nhớ không nằm trong Java heap. Nguồn cấp phát có thể là:

- DirectByteBuffer.
- MappedByteBuffer hoặc memory-mapped segment.
- Foreign Function & Memory API.
- JNI/native library.
- Direct/native buffers do framework hoặc driver quản lý.
- Cấu trúc runtime như thread stack, code cache và một số metadata.

Không phải mọi vùng nhớ ngoài heap đều có cùng cách quản lý. Direct buffer, mapped file và native allocation có thể có giới hạn, công cụ quan sát và cơ chế giải phóng khác nhau.

### 1.3 Wrapper trên heap, payload ngoài heap

Một DirectByteBuffer vẫn là object Java. Object wrapper giữ thông tin như capacity, position, limit, mark và tham chiếu tới backing memory. Dữ liệu byte có thể nằm ngoài heap.

~~~text
Java heap
  DirectByteBuffer wrapper
       |  position / limit / capacity
       |  reference / attachment / cleanup state
       v
Native memory
  [ byte ][ byte ][ byte ][ ... ]
~~~

Điều này có hai hệ quả:

- Garbage collector nhìn thấy wrapper và các reference Java liên quan, nhưng không quét toàn bộ byte backing như một mảng byte trên heap.
- Giải phóng wrapper và giải phóng backing memory là hai bước có liên quan nhưng không nhất thiết xảy ra cùng thời điểm.

## 2. DirectByteBuffer là gì?

### 2.1 Tạo direct buffer

NIO cung cấp ByteBuffer.allocateDirect() để tạo direct buffer:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
System.out.println(buffer.isDirect()); // true
~~~

ByteBuffer.allocate() tạo heap buffer; allocateDirect() tạo direct buffer. Cả hai đều dùng API ByteBuffer nên có các thao tác position, limit, mark, get, put, flip, clear và compact tương tự.

### 2.2 Khi nào direct buffer hữu ích?

Direct buffer có thể hữu ích khi:

- Dữ liệu được truyền trực tiếp tới native I/O operation.
- Một channel hoặc native API có thể làm việc với vùng nhớ ngoài heap.
- Cần tránh một số bước copy trung gian từ heap buffer sang native buffer.
- Buffer được tái sử dụng đủ nhiều để bù chi phí cấp phát và quản lý native memory.

Direct buffer không tự động nhanh hơn heap buffer. Cấp phát direct buffer thường đắt hơn cấp phát object/mảng nhỏ trên heap. Với dữ liệu nhỏ, dùng một lần, chi phí native allocation và cleanup có thể lớn hơn lợi ích giảm copy. Hiệu quả phụ thuộc API, provider, hệ điều hành, kích thước buffer và cách workload sử dụng.

### 2.3 Direct không đồng nghĩa zero-copy

Direct buffer có thể giúp một số đường I/O tránh copy giữa heap và native memory, nhưng không bảo đảm toàn bộ đường truyền là zero-copy. Dữ liệu vẫn có thể được copy trong thư viện, kernel, network stack, filesystem hoặc thiết bị.

Hãy đo bằng JFR, profiler, allocation metrics và benchmark thực tế. Không suy luận rằng chỉ cần đổi byte[] thành DirectByteBuffer là throughput sẽ tăng.

## 3. Sử dụng ByteBuffer đúng cách

### 3.1 Position, limit và capacity

Ba thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| Capacity | Số byte tối đa của buffer backing view. |
| Position | Vị trí đọc/ghi tiếp theo. |
| Limit | Ranh giới hiện tại của dữ liệu có thể đọc/ghi. |

Ví dụ ghi dữ liệu rồi chuẩn bị đọc:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(4096);
buffer.putInt(42);
buffer.put((byte) 7);

buffer.flip(); // limit = position, position = 0

int value = buffer.getInt();
byte marker = buffer.get();
~~~

flip() chuyển buffer từ chế độ ghi sang chế độ đọc. clear() đặt position về 0 và limit về capacity để ghi lại; clear() không xóa byte và không giải phóng backing memory.

### 3.2 Ghi qua channel có thể chỉ ghi một phần

Một lần gọi WritableByteChannel.write() không bảo đảm ghi hết nội dung buffer. Cần lặp cho tới khi buffer cạn:

~~~java
buffer.flip();
while (buffer.hasRemaining()) {
    channel.write(buffer);
}
buffer.clear();
~~~

Với non-blocking channel, write() có thể trả về 0 khi chưa thể ghi thêm. Không spin vô hạn; hãy quay lại selector/event loop theo protocol của channel.

### 3.3 Byte order

ByteBuffer có byte order. Nếu dữ liệu trao đổi với native code hoặc định dạng nhị phân, hãy đặt byte order theo protocol:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(1024)
        .order(ByteOrder.LITTLE_ENDIAN);
~~~

Không giả định byte order của native platform giống định dạng file/network. Protocol nên quy định rõ endian.

### 3.4 Direct buffer không tự thread-safe

ByteBuffer không phải cấu trúc dữ liệu thread-safe. position, limit và mark là trạng thái mutable của từng buffer object. Nhiều thread cùng đọc/ghi một buffer có thể tranh chấp và làm sai cursor hoặc nội dung.

duplicate() và slice() tạo view có cursor riêng nhưng chia sẻ vùng byte backing. Read-only view chặn thao tác ghi qua view đó, nhưng không ngăn một view khác thay đổi nội dung. Cần quy định ownership, đồng bộ hoặc chia vùng dữ liệu rõ ràng.

## 4. Vòng đời DirectByteBuffer

### 4.1 Từ cấp phát tới cleanup

Một direct buffer thường trải qua các bước:

1. Java tạo wrapper object.
2. JVM/JDK cấp phát backing memory ngoài heap.
3. Ứng dụng đọc/ghi buffer qua API ByteBuffer.
4. Buffer có thể được truyền cho channel hoặc native code.
5. Khi ứng dụng không còn giữ reference tới wrapper và các view liên quan, buffer đủ điều kiện cleanup.
6. Runtime/implementation thực hiện cleanup backing memory theo cơ chế nội bộ.

Với HotSpot, direct buffer thường dùng Cleaner/cleanup mechanism để giải phóng native memory khi buffer không còn reachable. Đây là chi tiết implementation, không phải một lời hứa rằng native memory được giải phóng ngay khi một biến local ra khỏi scope.

### 4.2 Garbage collection không phải API close của DirectByteBuffer

ByteBuffer không triển khai AutoCloseable và API công khai không cung cấp close() để giải phóng backing memory theo thời điểm xác định. Khi wrapper không còn reachable, GC/cleanup có thể thu hồi vùng nhớ sau đó.

Điều này có nghĩa:

- Đặt buffer vào một field hoặc cache sẽ giữ backing memory sống.
- Một view slice/duplicate còn reachable có thể tiếp tục giữ backing memory.
- Gọi clear() hoặc compact() không giải phóng native memory.
- Gán một biến local thành null không bảo đảm memory được trả ngay.
- System.gc() chỉ là request/hint, không phải cơ chế cleanup xác định.

Không dùng internal API hoặc reflective access tới Unsafe/Cleaner để ép giải phóng trong code ứng dụng thông thường. Những cách này phụ thuộc implementation, có thể bị module access chặn và dễ gây use-after-free nếu một view hoặc native operation vẫn đang sử dụng vùng nhớ.

### 4.3 Slice và duplicate có thể kéo dài lifetime

~~~java
ByteBuffer parent = ByteBuffer.allocateDirect(1024 * 1024);
ByteBuffer slice = parent.slice();
ByteBuffer duplicate = parent.duplicate();
~~~

Slice và duplicate có cursor riêng nhưng chia sẻ nội dung với buffer gốc. Implementation giữ quan hệ attachment/backing để bảo đảm vùng nhớ không bị giải phóng khi một view còn sử dụng.

Nếu pool chỉ xóa reference tới parent nhưng ứng dụng vẫn giữ slice, backing memory vẫn cần được giữ. Khi phân tích direct memory tăng, hãy tìm cả view, wrapper và object graph giữ chúng.

### 4.4 Pooling direct buffer

Vì cấp phát và cleanup direct memory có chi phí, ứng dụng có thể tái sử dụng buffer qua pool. Pool cần:

- Giới hạn tổng dung lượng và số buffer.
- Giới hạn kích thước buffer tối đa.
- Trả buffer đúng lúc sau khi I/O hoặc native operation hoàn tất.
- Không cho hai tác vụ dùng đồng thời cùng vùng nhớ nếu không có protocol rõ ràng.
- Xử lý exception/cancel/timeout để buffer luôn được trả hoặc loại bỏ.
- Có chính sách loại buffer quá lớn hoặc idle quá lâu.

Pool không giới hạn có thể biến garbage churn thành memory retention. Một pool giữ hàng nghìn buffer lớn sau peak traffic có thể khiến direct memory luôn cao dù workload đã giảm.

~~~java
final class DirectBufferPool {
    private final ArrayBlockingQueue<ByteBuffer> buffers;

    DirectBufferPool(int count, int bufferSize) {
        buffers = new ArrayBlockingQueue<>(count);
        for (int i = 0; i < count; i++) {
            buffers.add(ByteBuffer.allocateDirect(bufferSize));
        }
    }

    ByteBuffer acquire() throws InterruptedException {
        ByteBuffer buffer = buffers.take();
        buffer.clear();
        return buffer;
    }

    void release(ByteBuffer buffer) {
        buffer.clear();
        if (!buffers.offer(buffer)) {
            // Pool đầy: buffer không được giữ lại trong pool.
            // Wrapper sẽ đủ điều kiện cleanup khi không còn reference.
        }
    }
}
~~~

Đây là ví dụ tối giản về ownership; code production cần xử lý việc release đúng một lần, không trả buffer khi I/O vẫn đang dùng, và có chính sách timeout/backpressure. Không gọi release() hai lần cho cùng một buffer vì có thể khiến hai consumer nhận cùng vùng nhớ.

## 5. Giới hạn direct memory và lỗi cấp phát

### 5.1 MaxDirectMemorySize

HotSpot hỗ trợ flag:

~~~bash
java -XX:MaxDirectMemorySize=512m -jar service.jar
~~~

Flag này đặt giới hạn cho nhóm direct-buffer allocations do NIO quản lý theo implementation. Nó không phải giới hạn tổng cho mọi native allocation trong tiến trình. Native library, thread stack, Metaspace, code cache, memory mapping và nhiều vùng runtime khác có thể có cơ chế riêng.

Giá trị mặc định và cách JVM chọn mức tối đa phụ thuộc phiên bản/vendor. Hãy kiểm tra flag thực tế bằng:

~~~bash
java -XX:+PrintFlagsFinal -version
jcmd <pid> VM.flags
~~~

### 5.2 Direct buffer memory exhaustion

Khi không thể dự trữ thêm direct-buffer memory trong giới hạn, ứng dụng có thể gặp lỗi dạng:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

Đây không nhất thiết là Java heap đã đầy. Heap có thể còn nhiều chỗ trong khi direct memory limit đã chạm ngưỡng hoặc hệ điều hành không cấp phát được vùng nhớ cần thiết.

Nguyên nhân thường gặp:

- Direct buffer được giữ reference quá lâu.
- Slice/duplicate hoặc cache giữ backing memory sống.
- Pool không có giới hạn.
- Allocation rate direct buffer quá cao và cleanup không theo kịp.
- MaxDirectMemorySize quá thấp so với workload.
- Tiến trình thiếu native memory hoặc address space.

### 5.3 Tăng giới hạn không thay thế quản lý lifetime

Tăng MaxDirectMemorySize có thể giúp ứng dụng chịu workload lớn hơn nếu ngân sách container còn đủ. Nhưng nếu buffer bị leak hoặc pool tăng không giới hạn, tăng limit chỉ trì hoãn lỗi và làm RSS/container pressure nặng hơn.

Trước khi tăng, đo direct pool usage, allocation rate, lifetime và số buffer đang giữ. Đối chiếu heap dump để tìm wrapper references và JFR để tìm allocation sites.

## 6. Quan sát direct và mapped buffer bằng BufferPoolMXBean

JDK cung cấp BufferPoolMXBean để quan sát các buffer pool do NIO quản lý. Có thể lấy các pool như direct và mapped:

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
            pool.getMemoryUsed());
}
~~~

Các trường có ý nghĩa:

| Metric | Ý nghĩa |
|---|---|
| getCount() | Số buffer trong pool được theo dõi. |
| getTotalCapacity() | Tổng capacity của các buffer trong pool. |
| getMemoryUsed() | Ước lượng memory mà pool sử dụng; có thể khác tổng capacity. |

Tên pool thường là direct và mapped trong HotSpot, nhưng cần kiểm tra runtime thực tế. Số liệu có thể có overhead/alignment và không đại diện cho toàn bộ native memory của tiến trình.

### 6.1 Đối chiếu với heap và process memory

Để điều tra đầy đủ, theo dõi cùng lúc:

- Heap used/committed/max.
- Direct buffer pool count/capacity/memoryUsed.
- Mapped buffer pool metrics.
- Process RSS và container memory.
- Thread count và stack footprint.
- Metaspace và code cache.
- Native memory tracking nếu đã bật.

Nếu heap ổn định nhưng direct pool tăng, tìm DirectByteBuffer wrappers và pool retention. Nếu direct/mapped pool ổn định nhưng RSS tăng, điều tra native libraries, mappings, thread stacks và các vùng NMT khác.

## 7. Memory-mapped file là gì?

### 7.1 Ánh xạ file vào không gian địa chỉ tiến trình

Memory mapping liên kết một vùng địa chỉ ảo của tiến trình với một phần file. Ứng dụng đọc/ghi vùng mapping như truy cập memory; hệ điều hành quản lý việc đưa các page của file vào RAM khi cần.

Mapped file có thể hữu ích khi:

- Truy cập file lớn theo vùng.
- Đọc dữ liệu có cấu trúc ở offset cụ thể.
- Chia sẻ dữ liệu file giữa các tiến trình theo semantics của OS.
- Tránh một số thao tác read/write copy tường minh.

Mapping không có nghĩa toàn bộ file được nạp ngay vào RAM. Page có thể được đưa vào khi truy cập; page fault và page cache vẫn có chi phí. Một workload truy cập ngẫu nhiên trên file lớn có thể gây nhiều page fault và I/O.

### 7.2 MapMode

FileChannel cung cấp các mode chính:

| Mode | Hành vi |
|---|---|
| READ_ONLY | Mapping chỉ đọc; không thể ghi qua buffer/segment. |
| READ_WRITE | Thay đổi vùng mapping có thể được ghi trở lại file. |
| PRIVATE | Copy-on-write; thay đổi không được công bố như cập nhật file gốc. |

Chọn mode theo mục đích. Không dùng PRIVATE nếu mong muốn cập nhật file được chia sẻ với tiến trình khác.

### 7.3 MappedByteBuffer

API truyền thống:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE, 0, channel.size());

    byte first = mapped.get(0);
    mapped.put(0, (byte) (first + 1));
    mapped.force();
}
~~~

MappedByteBuffer là một loại ByteBuffer. Nó có thể được đọc/ghi bằng các thao tác buffer, nhưng backing memory đại diện cho vùng file mapping thay vì một mảng byte heap thông thường.

### 7.4 Đóng FileChannel không unmap mapping

Sau khi tạo mapping, việc đóng FileChannel không nhất thiết giải phóng vùng mapping. Mapping có lifetime riêng và có thể tiếp tục truy cập sau khi channel đã đóng.

MappedByteBuffer truyền thống không cung cấp close() công khai để unmap đúng thời điểm. Việc thu hồi mapping thường phụ thuộc cleanup khi buffer không còn reachable và implementation/runtime. Điều này có thể gây khó khăn khi:

- Ứng dụng cần map/unmap file lặp lại.
- File cần được xóa hoặc thay thế ngay.
- Tiến trình chạy trên Windows, nơi mapping còn sống có thể cản trở thao tác xóa/đổi file.
- Một mapping lớn được giữ bởi cache hoặc view.

Không giả định channel.close() đồng nghĩa mapping đã biến mất.

## 8. force(), persistence và tính nhất quán của file

### 8.1 Ghi thay đổi của mapping

Với READ_WRITE mapping, MappedByteBuffer.force() yêu cầu ghi các thay đổi được thực hiện qua mapping ra storage theo hợp đồng API. Có overload force(index, length) trên các JDK hỗ trợ để giới hạn vùng cần force.

Force có thể gây I/O và latency đáng kể. Không gọi sau mỗi byte update nếu workload không cần mức đồng bộ đó.

### 8.2 force không thay thế protocol lưu trữ

Force không tự tạo transaction cho nhiều field hoặc record. Nếu ứng dụng cập nhật một cấu trúc dữ liệu gồm nhiều vùng byte, crash giữa các lần ghi vẫn có thể để lại trạng thái không nhất quán.

Thiết kế file format cần xem xét:

- Header/version và checksum.
- Ghi dữ liệu rồi cập nhật commit marker.
- Journal hoặc copy-on-write.
- Đồng bộ metadata và thứ tự cập nhật.
- Cách khôi phục sau crash.

Đảm bảo về durability cuối cùng còn phụ thuộc filesystem, thiết bị lưu trữ và hệ điều hành. Nếu cần đảm bảo file content/metadata theo protocol cụ thể, đọc tài liệu FileChannel.force() và quy tắc của nền tảng.

### 8.3 PRIVATE mapping

Thay đổi qua PRIVATE mapping là copy-on-write và không được dùng như cách ghi file gốc. Không kỳ vọng force() biến các thay đổi PRIVATE thành cập nhật cho file được chia sẻ.

## 9. Vòng đời mapped memory và MemorySegment

### 9.1 Vấn đề của MappedByteBuffer truyền thống

MappedByteBuffer không có API close/unmap công khai. Mapping có thể tồn tại sau khi channel đóng và được cleanup khi buffer không còn reachable. Nếu cần lifetime xác định, cách này khó quản lý, đặc biệt khi map nhiều file hoặc vùng lớn liên tục.

### 9.2 Foreign Function & Memory API

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa. API này cung cấp MemorySegment và Arena để quản lý vùng nhớ ngoài heap với lifetime rõ ràng hơn.

Arena xác định phạm vi sống của native memory hoặc mapped segment. Khi đóng Arena, segment thuộc scope đó không còn được truy cập hợp lệ và tài nguyên gắn với arena được giải phóng theo hợp đồng API.

### 9.3 Ánh xạ file thành MemorySegment trên JDK 22+

FileChannel có overload map nhận Arena và trả về MemorySegment:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (Arena arena = Arena.ofConfined();
     FileChannel channel = FileChannel.open(
             Path.of("records.bin"),
             StandardOpenOption.READ,
             StandardOpenOption.WRITE)) {

    MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_WRITE,
            0,
            channel.size(),
            arena);

    byte first = mapped.get(ValueLayout.JAVA_BYTE, 0);
    mapped.set(ValueLayout.JAVA_BYTE, 0, (byte) (first + 1));
    mapped.force();
}
~~~

Ví dụ giả định file có ít nhất một byte; production code cần kiểm tra size trước khi truy cập offset 0. Khi block try kết thúc, Arena được đóng và mapping gắn với arena hết lifetime. Channel cũng được đóng theo try-with-resources.

JDK 21 cung cấp FFM API ở dạng preview; từ JDK 22 API được chuẩn hóa. Hãy kiểm tra đúng JDK baseline và module/API có sẵn trước khi dùng.

### 9.4 Confined và shared Arena

- Arena.ofConfined() tạo arena gắn với thread sở hữu; chỉ thread đó được truy cập segment theo quy tắc scope.
- Arena.ofShared() cho phép nhiều thread truy cập segment, nhưng ứng dụng vẫn phải đồng bộ dữ liệu mutable và phối hợp việc đóng arena.

Đóng arena trong khi thread khác còn truy cập segment là lỗi lifetime. Trước khi close, phải bảo đảm mọi consumer đã hoàn tất hoặc đã dừng truy cập.

### 9.5 MemorySegment và kiểm tra bounds/lifetime

MemorySegment cung cấp access theo offset, bounds checking và kiểm tra segment còn sống. Nó hỗ trợ kích thước long, phù hợp với vùng lớn hơn giới hạn capacity int của ByteBuffer.

Các thao tác như asSlice() tạo view của cùng vùng nhớ. View vẫn chịu lifetime của scope/arena gốc. Đóng arena làm các view thuộc scope đó mất hiệu lực.

MemorySegment không tự làm dữ liệu thread-safe. Bounds/lifetime checks giúp tránh một số lỗi truy cập, nhưng không thay thế synchronization hoặc ownership protocol.

## 10. DirectByteBuffer và MemorySegment: chọn API nào?

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| API NIO/channel yêu cầu ByteBuffer | DirectByteBuffer hoặc heap ByteBuffer theo hiệu năng đã đo. |
| Cần buffer direct có thể tái sử dụng | DirectByteBuffer cùng pool có giới hạn và ownership rõ. |
| Map file theo API truyền thống, tương thích JDK cũ | FileChannel.map() trả MappedByteBuffer, quản lý lifetime cẩn thận. |
| Map file với lifetime xác định trên JDK 22+ | FileChannel.map(..., Arena) trả MemorySegment. |
| Cấp phát native memory có scope | Arena.allocate() và MemorySegment. |
| Gọi native function với layout/ownership rõ | FFM API hoặc JNI theo yêu cầu tương thích. |
| Buffer nhỏ, dùng một lần | Heap ByteBuffer/byte[] thường là lựa chọn đơn giản; benchmark trước khi đổi sang direct. |

Không có API nào luôn nhanh nhất. Hãy chọn theo lifetime, API tích hợp, yêu cầu tương thích, khả năng kiểm soát native resource và số liệu đo.

## 11. Những lỗi vòng đời thường gặp

### 11.1 Giữ buffer trong cache không giới hạn

Cache giữ DirectByteBuffer wrappers sống thì backing memory cũng tiếp tục được giữ. Một cache có giới hạn entry nhưng không tính tổng capacity vẫn có thể giữ quá nhiều native memory nếu mỗi buffer có kích thước lớn.

Giải pháp:

- Giới hạn theo tổng byte, không chỉ số lượng entry.
- Đặt maximum buffer size.
- Evict buffer idle hoặc vượt ngân sách.
- Theo dõi direct pool capacity và memoryUsed.
- Xem xét tái sử dụng buffer theo size class.

### 11.2 Tạo direct buffer cho mọi request

~~~java
Response handle(Request request) {
    ByteBuffer buffer = ByteBuffer.allocateDirect(request.size());
    // Encode, send, wait, parse...
    return response;
}
~~~

Nếu request rate cao, cấp phát direct memory cho từng request có thể tạo allocation pressure, cleanup delay và native memory spikes. Cân nhắc heap buffer, pool có giới hạn hoặc buffer dùng chung theo ownership protocol.

### 11.3 Trả buffer về pool khi I/O chưa hoàn tất

Với asynchronous I/O, native layer có thể vẫn đang đọc buffer sau khi method submit đã trả về. Nếu pool cấp buffer đó cho request khác quá sớm, dữ liệu bị ghi đè trong lúc operation cũ còn sử dụng.

Chỉ release khi completion/cancellation protocol xác nhận operation không còn truy cập vùng nhớ. Nếu cancellation không bảo đảm native operation đã dừng, cần giữ buffer tới khi completion thật sự xảy ra.

### 11.4 Dùng slice rồi quên reference

Một slice nhỏ có thể giữ backing memory của một buffer rất lớn. Ví dụ, lấy 1 KiB slice từ buffer 64 MiB rồi lưu slice trong cache có thể giữ toàn bộ backing allocation sống theo attachment.

Nếu cần giữ một phần nhỏ lâu dài, cân nhắc copy phần đó sang buffer nhỏ phù hợp thay vì giữ view của vùng lớn.

### 11.5 Map file nhiều lần mà không quản lý lifetime

Nếu ứng dụng tạo mapping liên tục rồi giữ MappedByteBuffer trong collection hoặc view, mapped memory có thể tăng. Đóng FileChannel không đủ để unmap.

Trên JDK 22+, cân nhắc MemorySegment gắn với Arena để đóng mapping có chủ đích. Với API cũ, quản lý reference và số mapping đang mở; thiết kế giới hạn mapping đồng thời và kiểm tra hành vi trên OS mục tiêu.

## 12. Chẩn đoán off-heap memory pressure

### 12.1 Dấu hiệu

- Heap used ổn định nhưng process RSS tăng.
- Direct buffer pool memoryUsed tăng liên tục.
- Mapped buffer count/capacity tăng.
- Lỗi Cannot reserve direct buffer memory.
- Container OOMKilled dù không có Java heap OutOfMemoryError.
- Native allocation thất bại hoặc tiến trình không thể map thêm vùng địa chỉ.
- File không thể xóa/replace trên Windows do mapping còn sống.

### 12.2 Đọc BufferPoolMXBean

Ghi định kỳ count, totalCapacity và memoryUsed của direct/mapped pools. Quan sát xu hướng trước, trong và sau peak:

- Nếu count và capacity tăng rồi giảm, cleanup/pool có thể đang theo workload.
- Nếu count tăng liên tục, có thể wrapper hoặc mapping bị giữ.
- Nếu capacity cao và không giảm sau khi traffic hạ, pool có thể giữ buffer để tái sử dụng hoặc reference chưa được giải phóng.
- Nếu heap dump cho thấy nhiều DirectByteBuffer wrappers, tìm dominator/path to GC roots.

### 12.3 Native Memory Tracking

Trên HotSpot, có thể bật Native Memory Tracking lúc khởi động:

~~~bash
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT giúp phân loại một số nhóm native memory do HotSpot theo dõi. Nó không phải bộ đếm hoàn chỉnh cho mọi allocation của thư viện native bên ngoài hoặc mọi mapping của OS. Dùng cùng RSS, BufferPoolMXBean và metrics ứng dụng.

### 12.4 JFR

JFR hỗ trợ phân tích allocation, GC, thread, I/O và một số event liên quan buffer/runtime tùy JDK. Recording:

~~~bash
java -XX:StartFlightRecording=filename=offheap.jfr,settings=profile,duration=120s -jar service.jar
~~~

Hoặc attach:

~~~bash
jcmd <pid> JFR.start name=offheap settings=profile duration=120s filename=offheap.jfr
~~~

Đối chiếu allocation stack, GC, thread activity và thời điểm RSS/direct pool tăng. JFR sampling không nhất thiết ghi mọi lần cấp phát; dùng nó để tìm nguồn và pattern.

### 12.5 Heap dump tìm wrapper, không tìm toàn bộ payload

Heap dump có thể cho thấy DirectByteBuffer object, view, attachment và object graph đang giữ chúng. Nó không hiển thị toàn bộ byte content của native backing như một byte[] heap thông thường.

Dùng dominator tree và path to GC roots để xác định:

- Cache/pool nào giữ buffer.
- ThreadLocal hoặc task nào giữ reference.
- Slice/duplicate nào còn sống.
- Mapping wrapper nào còn được tham chiếu.
- Lifecycle nào không release reference sau completion.

## 13. Quy trình thiết kế và vận hành

1. **Xác định loại vùng nhớ:** DirectByteBuffer, mapped file, FFM segment hay native library allocation.
2. **Chọn API theo nhu cầu:** NIO ByteBuffer, FileChannel mapping hoặc MemorySegment/Arena.
3. **Định nghĩa owner:** component nào chịu trách nhiệm cấp phát, sử dụng, trả pool hoặc đóng arena?
4. **Định nghĩa lifetime:** khi nào operation bắt đầu dùng vùng nhớ và sự kiện nào chứng minh không còn consumer?
5. **Đặt giới hạn:** tổng direct bytes, mapping count, buffer size, pool size và concurrency.
6. **Tránh giữ qua thời gian không cần:** không lưu view nhỏ của backing lớn nếu không cần.
7. **Bảo vệ truy cập đồng thời:** cursor state, nội dung buffer và close/unmap phải có protocol.
8. **Đo metrics:** BufferPoolMXBean, RSS, NMT, JFR và container memory.
9. **Kiểm tra lỗi:** direct memory exhaustion, map failure, native allocation failure và OOMKilled.
10. **Test vòng đời:** success, exception, timeout, cancellation, retry và shutdown đều phải release đúng.
11. **Test trên OS mục tiêu:** đặc biệt file mapping, unmap, delete/replace và page behavior.
12. **Benchmark:** so sánh heap buffer, direct buffer, mapping và streaming với payload/concurrency thực tế.

## 14. Ví dụ: chọn direct buffer cho network pipeline

Một pipeline đọc dữ liệu từ socket, parse header và chuyển payload tới native library. Có ba lựa chọn:

| Phương án | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| Heap ByteBuffer | Cấp phát đơn giản, GC quản lý; phù hợp dữ liệu nhỏ. | Một số native I/O path có thể cần staging/copy. |
| DirectByteBuffer theo request | Có thể phù hợp native I/O. | Allocation/cleanup đắt, dễ tạo direct memory pressure. |
| Pool direct buffer | Tái sử dụng backing memory và giảm allocation churn. | Cần giới hạn pool, ownership và completion lifecycle chính xác. |

Nếu chọn pool:

1. Chọn một số size class theo payload distribution.
2. Đặt tổng byte tối đa cho tất cả pool.
3. Acquire buffer trước khi đọc.
4. Ghi/đọc đúng position/limit.
5. Chỉ release sau khi native/I/O completion xác nhận không còn dùng.
6. Clear cursor khi trả về pool; không nhầm clear với zeroing.
7. Ghi metric cho buffer đang mượn, buffer rảnh và bytes được giữ.

Nếu native library giữ pointer bất đồng bộ, cần một completion handle/reference count để buffer không bị tái sử dụng sớm. Một lời gọi Java trả về không nhất thiết đồng nghĩa native code đã xong.

## 15. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| DirectByteBuffer không có object trên heap. | Wrapper vẫn là object Java; backing bytes nằm ngoài heap. |
| Direct buffer luôn nhanh hơn heap buffer. | Lợi ích phụ thuộc I/O path, kích thước, reuse và chi phí allocation. |
| Direct buffer là zero-copy. | Nó chỉ có thể tránh một số copy; toàn bộ đường I/O vẫn có thể copy. |
| Gọi clear() sẽ giải phóng direct memory. | clear() chỉ reset position/limit; backing memory vẫn còn. |
| Đặt biến buffer thành null sẽ giải phóng ngay native memory. | Wrapper đủ điều kiện GC; cleanup timing không xác định. |
| Đóng FileChannel sẽ unmap MappedByteBuffer. | Mapping có lifetime riêng và có thể tồn tại sau khi channel đóng. |
| MaxDirectMemorySize giới hạn toàn bộ off-heap. | Flag này không phải giới hạn tổng cho mọi native/mapped memory. |
| Heap còn trống thì direct allocation luôn thành công. | Direct memory, native address space hoặc container budget có thể cạn riêng. |
| Mapped file luôn nằm toàn bộ trong RAM. | Mapping dùng virtual address; page được nạp theo truy cập và chịu page fault. |
| force() tạo transaction cho file. | force() yêu cầu ghi thay đổi mapping; transaction/recovery cần protocol riêng. |
| slice() tạo một vùng nhớ độc lập. | Slice chia sẻ backing memory và có thể kéo dài lifetime của vùng gốc. |
| JDK 24 hoặc FFM tự động giải quyết mọi leak. | API có lifetime rõ giúp quản lý; ứng dụng vẫn phải đóng đúng lúc và không giữ reference thừa. |

## 16. Checklist trước khi đưa off-heap vào production

- Đã chứng minh direct/mapped memory có lợi bằng benchmark đại diện.
- Đã xác định API nào cần direct buffer và API nào chấp nhận heap buffer.
- Đã phân biệt wrapper object với backing memory.
- Đã có owner/lifetime cho từng buffer hoặc mapping.
- Đã giới hạn tổng byte trong pool và số mapping đồng thời.
- Đã xác nhận asynchronous/native operation hoàn tất trước khi release/reuse.
- Đã tính slice/duplicate/read-only view trong lifetime.
- Đã đo direct và mapped pool qua BufferPoolMXBean.
- Đã đặt MaxDirectMemorySize phù hợp nếu dùng HotSpot NIO direct buffers.
- Đã tính native/mapped memory trong container RSS budget.
- Đã bật NMT/JFR khi cần và hiểu giới hạn coverage.
- Đã xử lý exception, cancellation, timeout và shutdown để không rò vùng nhớ.
- Đã kiểm tra mapping/unmap trên OS mục tiêu.
- Đã có protocol persistence/recovery nếu dùng mapping để cập nhật file.
- Đã đánh giá FFM MemorySegment/Arena nếu cần lifetime xác định trên JDK 22+.

## 17. Những điểm cần ghi nhớ

- DirectByteBuffer là wrapper trên heap trỏ tới backing memory ngoài heap; wrapper và backing memory có vòng đời liên quan nhưng cleanup không nhất thiết xảy ra ngay.
- Direct buffer có thể giảm một số bước copy trong native I/O, nhưng không bảo đảm zero-copy hoặc nhanh hơn heap buffer.
- clear(), flip(), compact(), slice() và duplicate() không tự giải phóng backing memory; view có thể giữ vùng nhớ gốc sống.
- DirectByteBuffer không có close() công khai; tránh dùng internal Unsafe/Cleaner để ép cleanup.
- Pool direct buffer phải giới hạn tổng byte, kích thước, concurrency và có ownership/completion protocol rõ.
- MaxDirectMemorySize áp dụng cho nhóm direct-buffer allocations do NIO quản lý theo implementation, không phải giới hạn tổng native memory.
- BufferPoolMXBean cung cấp count, totalCapacity và memoryUsed cho các pool được runtime công bố; đối chiếu cùng RSS/NMT.
- MappedByteBuffer ánh xạ file vào virtual address space; đóng FileChannel không đồng nghĩa mapping đã được unmap.
- force() yêu cầu ghi thay đổi mapping theo API nhưng không tạo transaction hoặc protocol phục hồi crash.
- FFM MemorySegment/Arena từ JDK 22 cho phép quản lý lifetime native/mapped memory rõ ràng hơn; phải phối hợp thread access và close.
- Off-heap pressure có thể xảy ra dù Java heap còn trống; cần theo dõi direct/mapped pools, native allocations và container memory.
- Chỉ dùng off-heap khi workload chứng minh lợi ích và ứng dụng có thể quản lý lifetime, giới hạn, cleanup và chẩn đoán đầy đủ.
