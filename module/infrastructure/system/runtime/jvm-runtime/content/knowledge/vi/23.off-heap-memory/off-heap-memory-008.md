# Giới hạn direct memory và các phần native không thuộc giới hạn đó

Java heap không phải toàn bộ bộ nhớ mà một tiến trình Java sử dụng. Ngoài heap, JVM và thư viện còn có thể cấp phát bộ nhớ native cho direct buffer, metaspace, code cache, thread stack, cấu trúc nội bộ của garbage collector, JNI, native library và vùng ánh xạ file.

Một cấu hình như -XX:MaxDirectMemorySize chỉ giới hạn một nhóm cấp phát cụ thể: bộ nhớ của các NIO direct buffer được quản lý qua cơ chế direct-buffer của JDK. Nó không phải giới hạn tổng bộ nhớ ngoài heap và cũng không phải giới hạn RSS của tiến trình. Một ứng dụng có thể dùng ít Java heap nhưng vẫn vượt giới hạn bộ nhớ container do direct buffer, thread stack, metaspace, native allocation hoặc mapped file.

Để chẩn đoán đúng, cần phân biệt ít nhất bốn đại lượng:

- **Java heap:** bộ nhớ object Java được quản lý bởi GC và chịu giới hạn -Xmx.
- **Direct-buffer memory:** bộ nhớ native được cấp cho các direct ByteBuffer và chịu giới hạn direct-memory của HotSpot.
- **Các vùng native khác:** metaspace, code cache, thread stack, GC/JIT structures, JNI và thư viện native; mỗi nhóm có cơ chế quản lý riêng.
- **Process/container memory:** bộ nhớ resident và accounting của hệ điều hành hoặc cgroup; đây mới là nơi giới hạn triển khai thường được áp dụng.

Bài học này tập trung giải thích chính xác phạm vi của direct-memory cap, các vùng native nằm ngoài cap, cách đo từng nhóm và quy trình điều tra khi heap còn thấp nhưng tiến trình vẫn dùng nhiều bộ nhớ.

## 1. Java process dùng bộ nhớ ở đâu?

Một tiến trình Java có nhiều vùng bộ nhớ với vòng đời và cơ chế quản lý khác nhau. Không nên đồng nhất mọi vùng ngoài heap với direct memory.

| Vùng | Chứa gì? | Cơ chế quản lý hoặc giới hạn thường gặp |
|---|---|---|
| Java heap | Object, array và dữ liệu Java được GC quản lý | -Xms, -Xmx và collector |
| Direct buffers | Native storage của NIO direct ByteBuffer | -XX:MaxDirectMemorySize trong HotSpot |
| Metaspace | Class metadata và metadata liên quan class loader | -XX:MaxMetaspaceSize nếu đặt |
| Compressed class space | Một phần class metadata khi compressed class pointers được dùng | Cấu hình riêng như CompressedClassSpaceSize |
| Code cache | Mã máy được JIT biên dịch | -XX:ReservedCodeCacheSize |
| Platform thread stacks | Stack native cho từng platform/OS thread | -Xss và giới hạn hệ điều hành |
| GC/JIT native structures | Marking metadata, remembered sets, compiler data, worker structures | Nội bộ JVM; không do MaxDirectMemorySize quản lý |
| JNI/native libraries | Cấp phát qua malloc, mmap hoặc allocator riêng | Hợp đồng thư viện, allocator và giới hạn OS/container |
| Mapped files | Trang file được ánh xạ vào address space của tiến trình | Kích thước mapping, address space, file và OS |
| Foreign-memory segments | Vùng native được quản lý qua Foreign Function & Memory API | Arena/lifecycle và giới hạn native/OS, không phải direct-buffer cap |

Java heap thường được reserve/commit từ virtual address space của tiến trình, vì vậy nó cũng xuất hiện trong một số chỉ số bộ nhớ của OS. Nhưng heap vẫn là vùng do GC quản lý và chịu -Xmx. Thuật ngữ “off-heap” thường dùng để nói về vùng không thuộc Java heap, chứ không có nghĩa mọi vùng đó cùng chịu một giới hạn chung.

### 1.1. Sơ đồ các nhóm bộ nhớ

~~~mermaid
flowchart TD
    A["Java process"] --> B["Java heap"]
    A --> C["Native / off-heap"]
    A --> D["Memory-mapped regions"]
    B --> E["Objects và arrays"]
    E --> F["GC quản lý; -Xmx"]
    C --> G["Direct ByteBuffers"]
    C --> H["Metaspace / class space"]
    C --> I["Code cache"]
    C --> J["Platform thread stacks"]
    C --> K["GC, JIT, JNI, native libraries"]
    G --> L["Direct-buffer cap"]
    H --> M["Metaspace / class-space limits"]
    I --> N["Code-cache limit"]
    J --> O["-Xss và số thread"]
    K --> P["JVM, thư viện và OS"]
    D --> Q["Mapped files / address space"]
~~~

Sơ đồ cho thấy mỗi nhóm có cơ chế riêng. MaxDirectMemorySize chỉ nằm ở nhánh direct ByteBuffers.

## 2. Direct memory là gì?

Direct memory trong ngữ cảnh NIO thường chỉ native storage được sử dụng bởi các direct ByteBuffer. Khác với heap ByteBuffer, dữ liệu của direct buffer nằm ngoài Java heap, còn object ByteBuffer và metadata quản lý nó vẫn là object Java trên heap.

Ví dụ:

~~~java
import java.nio.ByteBuffer;

ByteBuffer heapBuffer = ByteBuffer.allocate(1024 * 1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(1024 * 1024);
~~~

- allocate tạo buffer có storage trong Java heap.
- allocateDirect yêu cầu storage native để có thể tương tác hiệu quả với một số thao tác I/O và native code.
- Cả hai đều trả về object ByteBuffer mà ứng dụng tham chiếu trên heap.
- Direct buffer có chi phí cấp phát và thu hồi cao hơn heap buffer trong nhiều trường hợp, nên không nên mặc định dùng direct cho mọi dữ liệu nhỏ.

Direct buffer hữu ích khi dữ liệu được truyền tới hoặc từ native I/O layer và cần tránh một số bước copy trung gian. Tuy nhiên, hiệu quả thực tế phụ thuộc API, hệ điều hành, driver, kích thước buffer và pattern truy cập.

### 2.1. Direct buffer vẫn có object trên heap

Một direct ByteBuffer không có nghĩa object Java biến mất khỏi heap. Object buffer vẫn giữ position, limit, capacity, attachment, cleaner hoặc metadata liên quan. Native storage là vùng dữ liệu riêng.

Do đó, heap dump có thể cho thấy nhiều object DirectByteBuffer nhưng không hiển thị toàn bộ byte native mà chúng quản lý như một mảng byte heap thông thường. Cần kết hợp heap analysis với BufferPoolMXBean và OS/native memory metrics.

### 2.2. Slice và duplicate có thể chia sẻ cùng storage

Các thao tác như slice, duplicate hoặc read-only view thường tạo object buffer mới nhưng chia sẻ vùng storage gốc. Không được cộng capacity của mọi view như thể mỗi view luôn có một vùng native độc lập.

Ngược lại, một view còn sống có thể giữ attachment tới buffer gốc và kéo dài vòng đời native storage. Khi điều tra direct memory, hãy xem object graph và buffer pool metrics, tránh chỉ đếm số object ByteBuffer trong heap dump.

## 3. -XX:MaxDirectMemorySize giới hạn điều gì?

Trên HotSpot, -XX:MaxDirectMemorySize đặt giới hạn cho lượng bộ nhớ mà cơ chế cấp phát NIO direct buffer được phép reserve. Đây là giới hạn tổng của direct-buffer pool trong JVM, không phải giới hạn cho từng buffer riêng lẻ.

Ví dụ:

~~~shell
java -XX:MaxDirectMemorySize=2g -jar service.jar
~~~

Trong ví dụ, ứng dụng có thể reserve tối đa khoảng 2 GiB direct-buffer capacity theo accounting của JDK. Nó không có nghĩa toàn bộ process chỉ được dùng 2 GiB native memory, cũng không bảo đảm OS sẽ cấp đủ 2 GiB physical memory.

### 3.1. Direct-memory cap không phải tổng off-heap cap

Các cấp phát sau không tự động bị giới hạn bởi MaxDirectMemorySize:

- Metaspace và compressed class space.
- Code cache.
- Native stack của platform threads.
- Nhiều cấu trúc nội bộ GC và JIT.
- JNI allocation qua malloc/new hoặc allocator riêng.
- Native allocation của thư viện bên thứ ba.
- Memory mapping của file.
- Native segment được cấp phát qua Foreign Function & Memory API.
- Các vùng native khác do runtime hoặc OS quản lý.

Một thư viện có thể gọi Unsafe hoặc JNI để cấp phát native memory mà không đi qua NIO direct-buffer accounting. Khi đó, tăng hoặc giảm MaxDirectMemorySize không trực tiếp giới hạn lượng memory đó.

### 3.2. Giới hạn theo JVM, không phải theo request

Direct-buffer cap áp dụng cho các allocation thuộc pool trong một JVM. Nếu ứng dụng có nhiều component hoặc thư viện cùng tạo direct buffer, chúng chia sẻ cùng ngân sách. Một component có thể tiêu thụ phần lớn cap và khiến component khác gặp lỗi dù bản thân component sau không cấp phát nhiều.

Cap cũng không phải quota theo tenant hoặc theo executor. Nếu cần giới hạn theo workload, ứng dụng phải xây dựng accounting, semaphore hoặc pool ở tầng phù hợp.

### 3.3. Giá trị mặc định cần kiểm tra theo runtime

Nếu không chỉ định rõ, HotSpot thường thiết lập direct-memory maximum dựa trên giới hạn heap tối đa. Giá trị thực tế và cách thể hiện trong flags phụ thuộc JDK/vendor. Không nên suy ra ngân sách direct memory chỉ từ một dòng PrintFlagsFinal mà không kiểm tra BufferPoolMXBean và hành vi runtime.

Kiểm tra flags:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Với tiến trình đang chạy:

~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
~~~

Nếu ứng dụng cần một ngân sách direct-memory rõ ràng, hãy cấu hình tường minh, ghi lại trong deployment config và xác minh startup flags của đúng tiến trình.

## 4. Direct-buffer accounting và OutOfMemoryError

Khi cấp phát direct buffer qua ByteBuffer.allocateDirect, JDK thực hiện accounting trước hoặc trong quá trình cấp phát native storage. Nếu lượng direct-buffer capacity đã reserve vượt giới hạn, allocation có thể thất bại với lỗi dạng:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

Thông báo thường bao gồm kích thước yêu cầu, tổng capacity đã dùng và giới hạn maximum. Nội dung chính xác có thể thay đổi theo JDK.

### 4.1. Direct-memory OOME không đồng nghĩa heap đầy

Có thể xảy ra tình huống:

- Heap used còn thấp hơn nhiều so với -Xmx.
- GC không có nhiều object heap cần thu hồi.
- Direct-buffer pool đã chạm MaxDirectMemorySize.
- Một lần allocateDirect mới thất bại.

Khi đó, tăng -Xmx không phải cách sửa trực tiếp. Cần kiểm tra direct-buffer pool, vòng đời buffer, số lượng buffer đang sống và giới hạn direct memory.

JDK có thể thử xử lý pending cleanup hoặc yêu cầu GC trước khi kết luận không thể cấp phát. Nhưng cleanup phụ thuộc buffer không còn reachable và cơ chế Cleaner/Reference processing; không có bảo đảm buffer sẽ được thu hồi ngay tại thời điểm ứng dụng cần.

### 4.2. Cap đạt ngưỡng và OS hết memory là hai lỗi khác nhau

Hai tình huống có thể xảy ra:

1. **Direct cap exhausted:** JDK từ chối allocation vì accounting của direct-buffer pool đã đạt maximum, dù OS vẫn còn memory.
2. **Native/OS allocation failure:** direct cap chưa đạt nhưng malloc/mmap hoặc OS không thể cung cấp vùng memory/address space cần thiết.

Tình huống thứ hai có thể tạo OutOfMemoryError khác, native allocation failure hoặc khiến tiến trình bị OS/container OOM killer kết thúc. Đừng gộp mọi lỗi memory thành “direct memory full”.

### 4.3. Buffer được giải phóng khi nào?

Direct buffer được giải phóng native storage khi vòng đời quản lý của nó kết thúc. Với direct buffer tạo bằng API phổ thông, cleanup thường dựa vào Cleaner và reachability của object/attachment.

Ứng dụng không nên gọi các API nội bộ như cleaner hoặc Unsafe để ép giải phóng. Chúng không phải hợp đồng Java SE ổn định và có thể thay đổi giữa các JDK.

Các nguyên tắc an toàn:

- Giữ buffer trong phạm vi cần thiết.
- Tránh cache direct buffer không có giới hạn.
- Không giữ slice/duplicate lâu hơn vùng storage cần dùng.
- Đóng resource sở hữu buffer nếu thư viện cung cấp lifecycle API.
- Dùng pool có giới hạn và quy trình trả buffer rõ ràng khi workload cần tái sử dụng.
- Không dựa vào System.gc() như một cơ chế giải phóng deterministic.

## 5. Direct buffer và mapped buffer là hai pool khác nhau

NIO có cả direct buffers và memory-mapped buffers. Chúng đều có thể dùng native memory/address space, nhưng được quản lý và quan sát qua các pool khác nhau.

### 5.1. Direct ByteBuffer

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(8 * 1024 * 1024);
~~~

Đây là direct-buffer allocation. Capacity của các buffer thuộc pool direct được accounting theo cơ chế direct-memory của JDK và chịu MaxDirectMemorySize trên HotSpot.

### 5.2. MappedByteBuffer

Ví dụ:

~~~java
try (var channel = java.nio.channels.FileChannel.open(
        java.nio.file.Path.of("data.bin"),
        java.nio.file.StandardOpenOption.READ)) {
    var mapped = channel.map(
        java.nio.channels.FileChannel.MapMode.READ_ONLY,
        0,
        channel.size());
    // Đọc dữ liệu từ vùng được ánh xạ.
}
~~~

MappedByteBuffer ánh xạ nội dung file vào address space của tiến trình. Nó có thể chiếm virtual address space lớn và các trang được truy cập có thể trở thành resident trong RAM hoặc được quản lý qua file-backed page cache.

Mapped buffer được theo dõi riêng trong BufferPoolMXBean với tên pool mapped hoặc mapped - 'non-volatile memory' tùy runtime. Nó không nên được cộng hoặc đồng nhất với direct pool. MaxDirectMemorySize không phải giới hạn tổng dung lượng file được memory-map.

Mapped file có những giới hạn khác:

- Kích thước file và vùng mapping.
- Virtual address space của tiến trình và kiến trúc 32/64-bit.
- Giới hạn OS về số mapping và tài nguyên file.
- Số trang thực sự được truy cập và memory pressure.
- Vòng đời mapping/unmapping và file handle.

### 5.3. File mapping không đồng nghĩa toàn bộ file nằm trong RAM

Một mapping lớn không nhất thiết khiến toàn bộ file lập tức resident trong physical memory. OS thường nạp các page khi truy cập và có thể đẩy chúng ra khi cần. Vì thế, dung lượng mapped capacity và process RSS là hai số khác nhau.

Mapped buffer vẫn có thể gây áp lực address space, page fault và memory accounting của container. Hãy quan sát mapped pool, process RSS, page faults và cgroup memory thay vì dựa riêng vào MaxDirectMemorySize.

## 6. Những vùng native nằm ngoài direct-memory cap

### 6.1. Metaspace và class metadata

Metaspace lưu class metadata trong native memory. Khi ứng dụng nạp nhiều class hoặc class loader sống lâu, metaspace có thể tăng. Class unloading có thể thu hồi metadata khi class loader và class không còn reachable theo điều kiện runtime.

Các cờ liên quan:

~~~shell
-XX:MetaspaceSize=256m
-XX:MaxMetaspaceSize=1g
~~~

MetaspaceSize là ngưỡng ban đầu có liên quan tới việc kích hoạt điều chỉnh/GC metadata; nó không phải hard maximum. MaxMetaspaceSize mới là giới hạn trên nếu được đặt.

Metaspace không bị MaxDirectMemorySize giới hạn. Nếu gặp lỗi Metaspace, hãy điều tra class loading, class loader leak, proxy generation và số lượng class thay vì tăng direct-memory cap.

### 6.2. Code cache

JIT compiler tạo mã máy và lưu trong code cache. Dung lượng này là native memory, được điều khiển bởi các cờ code-cache riêng như ReservedCodeCacheSize.

~~~shell
-XX:ReservedCodeCacheSize=256m
~~~

Code cache đầy có thể làm JVM hạn chế biên dịch thêm hoặc ảnh hưởng JIT behavior. Nó không phải direct-buffer exhaustion. Dùng lệnh phù hợp như:

~~~shell
jcmd <pid> Compiler.codecache
~~~

### 6.3. Platform thread stacks

Mỗi platform thread thường cần native stack. Tổng bộ nhớ stack phụ thuộc số thread và stack size.

Nếu có N platform threads và stack size tối đa cấu hình gần S, lượng virtual address space được dành cho stack có thể ở bậc N nhân S, nhưng committed/resident thực tế không nhất thiết bằng con số đó.

Cờ thường gặp:

~~~shell
-Xss1m
~~~

Giảm Xss có thể giảm stack reservation per thread nhưng cũng làm tăng nguy cơ StackOverflowError nếu stack quá nhỏ. Cần đo số thread, call depth và native frames trước khi điều chỉnh.

Virtual thread dùng stack chunks được quản lý bởi JVM và lưu trong heap khi unmounted; carrier platform threads vẫn có native stacks. Vì vậy, chuyển sang virtual threads có thể thay đổi profile native stack đáng kể, nhưng không làm mọi native memory biến mất.

### 6.4. GC và JIT native structures

Garbage collector cần metadata, mark bitmap, remembered-set data, region tables, worker state và các cấu trúc khác. JIT compiler cũng cần compiler thread stacks, intermediate representation và bộ nhớ tạm khi biên dịch.

Các vùng này không nằm trong MaxDirectMemorySize. Chúng phụ thuộc collector, heap layout, số worker, workload và phiên bản JVM.

### 6.5. JNI và native libraries

JNI code hoặc thư viện native có thể cấp phát bằng malloc, calloc, new, mmap hoặc allocator riêng. Chúng có thể giữ memory lâu hơn vòng đời object Java nếu lifecycle không được quản lý đúng.

MaxDirectMemorySize không phải quota cho các lời gọi native tùy ý. Một thư viện có thể tiêu thụ nhiều native memory dù direct-buffer pool gần như rỗng.

Nếu thư viện có API create/destroy hoặc allocate/free, phải bảo đảm các cặp lifecycle được cân bằng. Heap dump có thể không cho thấy native allocation không gắn với object Java.

### 6.6. Foreign Function & Memory API

Từ JDK 22, Foreign Function & Memory API được chuẩn hóa để quản lý native memory và tương tác native an toàn hơn so với nhiều API nội bộ cũ.

Ví dụ khái niệm:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Sử dụng segment trong phạm vi arena.
}
~~~

Arena xác định lifetime của vùng native. Khi arena được đóng, các segment thuộc arena được giải phóng theo hợp đồng API, miễn là không còn truy cập hợp lệ đang diễn ra.

Native segment được cấp phát qua FFM không phải NIO direct-buffer pool và không chịu MaxDirectMemorySize chỉ vì nó nằm ngoài heap. Nó vẫn tiêu thụ native memory của tiến trình và chịu giới hạn OS/container.

## 7. Bảng phân biệt các giới hạn

| Cờ/cơ chế | Phạm vi chính | Không giới hạn |
|---|---|---|
| -Xmx | Java heap tối đa | Direct buffers, metaspace, stacks, JNI, mapped files |
| -XX:MaxDirectMemorySize | Direct-buffer allocation pool | Mọi native allocation khác và mapped-file capacity |
| -XX:MaxMetaspaceSize | Metaspace | Direct buffers, code cache, stacks |
| -XX:CompressedClassSpaceSize | Compressed class space khi được dùng | Các vùng native khác |
| -XX:ReservedCodeCacheSize | Code cache | Direct buffers và JNI allocation |
| -Xss | Stack size của từng platform thread | Tổng bộ nhớ native khác |
| FFM Arena lifetime | Vùng native do arena sở hữu | Native memory cấp phát ngoài arena |
| Container memory limit | Memory accounting của container | Không bảo đảm JVM tự phân bổ hợp lý giữa các vùng |

Không có một cờ JVM duy nhất tương đương “max off-heap memory”. Muốn giới hạn tổng process/container memory, cần cấu hình container/OS và giữ headroom cho mọi vùng JVM cùng thư viện native.

## 8. BufferPoolMXBean: đo direct và mapped buffers

JDK cung cấp BufferPoolMXBean để quan sát các buffer pool. Có thể lấy qua ManagementFactory:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s count=%d capacity=%d memoryUsed=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed());
}
~~~

Các trường:

- getName: tên pool, thường có direct, mapped và có thể thêm mapped - 'non-volatile memory'.
- getCount: số buffer được pool ghi nhận.
- getTotalCapacity: tổng capacity của buffer trong pool.
- getMemoryUsed: ước lượng bộ nhớ mà pool đang dùng; có thể không bằng total capacity.

Đơn vị là byte. Số liệu có thể thay đổi khi buffer được tạo, view được quản lý hoặc storage được cleanup.

### 8.1. JMX ObjectName

Pool thường được công bố qua các MBean dạng:

~~~text
java.nio:type=BufferPool,name=direct
java.nio:type=BufferPool,name=mapped
~~~

Tên chính xác phụ thuộc pool hiện có trong runtime. Có thể đọc qua JConsole, VisualVM, JMX exporter hoặc code Java.

### 8.2. Capacity và memoryUsed không giống nhau

TotalCapacity mô tả capacity mà ứng dụng có thể dùng qua các buffer trong pool. MemoryUsed là số liệu bộ nhớ được pool báo cáo. Hai số có thể khác do alignment, page rounding, implementation và overhead.

Đừng dùng totalCapacity làm phép đo RSS chính xác. Cũng đừng cộng direct pool và mapped pool rồi coi kết quả là tổng native memory của process.

## 9. Native Memory Tracking (NMT)

Native Memory Tracking là tính năng HotSpot giúp theo dõi một số nhóm native memory mà JVM quản lý. NMT có thể phân loại reserved và committed memory theo nhóm như Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol, Native Memory Tracking và các nhóm khác tùy JDK.

NMT phải được bật khi JVM khởi động:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Hoặc mức chi tiết hơn:

~~~shell
-XX:NativeMemoryTracking=detail
~~~

Mức detail lưu thêm thông tin về call site và có overhead cao hơn summary. NMT không thể bật đầy đủ hồi tố cho một tiến trình đã chạy mà không được khởi động với NMT.

### 9.1. Xem summary

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

Có thể xem chi tiết:

~~~shell
jcmd <pid> VM.native_memory detail scale=MB
~~~

NMT thường phân biệt:

- **Reserved:** vùng address space JVM đã reserve.
- **Committed:** phần đã commit/được backing theo cách JVM quản lý.
- **Used:** mức sử dụng được báo cáo trong một số nhóm hoặc cấu trúc; semantics tùy category.

Reserved không đồng nghĩa RAM vật lý đã dùng. Committed cũng không nhất thiết bằng RSS. NMT và OS memory metrics đo các khía cạnh khác nhau.

### 9.2. Baseline và diff

Để tìm nhóm native memory tăng theo thời gian:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng tải:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff giúp thấy category nào tăng giữa hai snapshot. Nếu Class tăng, điều tra class loading/metaspace. Nếu Thread tăng, xem số thread và stack. Nếu Code tăng, xem JIT/code cache. Nếu Other hoặc Internal tăng, cần drill-down theo detail và kết hợp công cụ khác.

### 9.3. NMT không phải bản kê toàn bộ RSS

NMT theo dõi memory do JVM quản lý và instrumented. Nó không theo dõi mọi allocation của thư viện native bên thứ ba hoặc mọi vùng do code ngoài JVM tạo. Các allocation từ JNI/native library có thể không xuất hiện đầy đủ trong NMT.

Vì vậy:

- NMT thấp không chứng minh process không dùng native memory.
- NMT committed không bằng process RSS.
- Không cộng NMT và BufferPoolMXBean một cách máy móc vì các chỉ số có thể mô tả những góc nhìn chồng lấp.
- Khi RSS tăng nhưng NMT không giải thích được, kiểm tra JNI, allocator, mmap, file mapping và OS metrics.

## 10. Đo process memory ở cấp hệ điều hành

Để hiểu tổng memory của tiến trình, cần đọc số liệu OS/container.

### 10.1. Linux

Một số nguồn hữu ích:

~~~shell
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
~~~

Các trường có thể quan tâm:

- VmRSS: resident set size theo proc status.
- RssAnon: resident anonymous pages.
- RssFile: resident file-backed pages.
- RssShmem: resident shared pages.
- Private_Dirty/Shared_Clean trong smaps: phân biệt page private/shared và trạng thái dirty/clean.
- Mapping theo vùng: heap, stack, shared library, file mapping hoặc anonymous mmap.

Trong container, kiểm tra cgroup memory:

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Tên file thay đổi giữa cgroup v1 và v2. memory.current có thể bao gồm anonymous memory, file cache và một số kernel memory thuộc cgroup, nên không đồng nhất với RSS của một process.

### 10.2. Windows

Trên Windows có thể dùng:

- Task Manager để xem Memory/Working Set của tiến trình.
- Resource Monitor để xem commit và working set.
- Performance Monitor với các counter Process\Private Bytes, Working Set và Virtual Bytes.
- Windows Performance Recorder/Analyzer để phân tích allocation và memory commit sâu hơn.

Working Set là các trang đang resident; Private Bytes mô tả bộ nhớ private đã commit theo accounting của Windows; Virtual Bytes là không gian địa chỉ. Chúng không tương đương trực tiếp với Java heap used hoặc direct-buffer capacity.

### 10.3. Container limit

Container memory limit áp dụng ở tầng cgroup/container runtime. Một tiến trình có thể có heap dưới -Xmx nhưng vẫn bị OOM kill vì:

- Direct buffer tăng.
- Metaspace hoặc code cache tăng.
- Nhiều platform threads và stack.
- Native library cấp phát.
- File-backed page cache/mapping làm tăng cgroup memory.
- Các process khác trong cùng cgroup dùng memory.

Hãy giữ headroom giữa -Xmx và container limit. Tỷ lệ headroom phải dựa trên NMT, direct/mapped pools, thread count, native library và workload thực tế.

## 11. Chẩn đoán heap thấp nhưng process memory cao

Một tình huống thường gặp:

~~~text
Java heap used:       2.1 GiB
Java heap max:        8.0 GiB
Direct buffer pool:   3.0 GiB
Metaspace:            0.4 GiB
Process RSS:          7.2 GiB
Container limit:      8.0 GiB
~~~

Các số trên chỉ minh họa. Heap còn nhiều khoảng trống nhưng tiến trình gần memory limit vì các vùng khác. Tăng Xmx có thể làm rủi ro OOM container cao hơn.

### 11.1. Bước 1: xác nhận loại OOM hoặc memory pressure

Phân biệt:

- OutOfMemoryError: Java heap space.
- OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory.
- OutOfMemoryError: Metaspace.
- Native memory allocation failure.
- Container OOMKilled hoặc OS OOM killer.
- Tiến trình bị kill mà không có Java exception.

Loại lỗi chỉ ra allocator hoặc giới hạn nào có thể liên quan. Kiểm tra container events và system log khi process biến mất bất thường.

### 11.2. Bước 2: đọc heap metrics

Dùng JMX, GC log hoặc lệnh:

~~~shell
jcmd <pid> GC.heap_info
~~~

Nếu heap used và live set ổn định nhưng RSS tăng, chuyển trọng tâm sang native memory và mapping. Heap dump hữu ích để tìm object giữ direct buffer hoặc cache, nhưng không thể thay thế native memory metrics.

### 11.3. Bước 3: đọc direct và mapped pool

Dùng BufferPoolMXBean hoặc JMX exporter để lấy:

- Direct count, capacity, memoryUsed.
- Mapped count, capacity, memoryUsed.
- Xu hướng theo thời gian và theo request load.

Nếu direct pool tăng liên tục, tìm component giữ buffer hoặc pool không trả buffer. Nếu mapped pool tăng, kiểm tra mapping lifecycle và số file/vùng đang mở.

### 11.4. Bước 4: đọc NMT

Bật NMT từ lần khởi động tái hiện tiếp theo nếu chưa bật. Lấy baseline rồi diff trong lúc tải. So sánh Thread, Class, Code, GC, Compiler, Internal và Other.

Nếu NMT không giải thích phần RSS tăng, điều đó có thể chỉ ra allocation ngoài phạm vi NMT. Tiếp tục kiểm tra native libraries, JNI, mapped files và OS mapping.

### 11.5. Bước 5: đối chiếu OS/container

So sánh RSS, private bytes, cgroup memory và page mappings. Xác định phần tăng là anonymous, file-backed hay shared. Nếu cgroup memory tăng nhưng process RSS không tăng tương ứng, xem file cache hoặc process khác trong cùng cgroup.

## 12. Quy trình điều tra direct-buffer exhaustion

Khi gặp lỗi Cannot reserve direct buffer memory:

1. Ghi lại JDK vendor/version và toàn bộ VM flags.
2. Xác định MaxDirectMemorySize thực tế.
3. Thu BufferPoolMXBean direct count, total capacity và memoryUsed.
4. Xác định kích thước buffer và tần suất allocate.
5. Tìm buffer được giữ trong queue, cache, request context hoặc object graph.
6. Kiểm tra slice/duplicate/attachment có kéo dài storage lifetime không.
7. Kiểm tra pool có giới hạn và có trả buffer trong finally hay không.
8. Đối chiếu heap dump để tìm object direct buffer còn reachable.
9. Kiểm tra process RSS, NMT và container memory để xem native headroom.
10. Chỉ tăng MaxDirectMemorySize nếu container có đủ memory headroom và allocation thực sự cần thiết.
11. Đo lại direct capacity, allocation rate, GC/cleanup, RSS và error rate.

Nếu direct pool đã chạm cap nhưng buffer đều đang được sử dụng hợp lệ, có thể cần tăng cap hoặc giảm concurrency/buffer size. Nếu buffer bị giữ ngoài dự kiến, tăng cap chỉ trì hoãn lỗi và làm container dễ OOM hơn.

## 13. Thiết kế ngân sách memory cho container

Không đặt Xmx bằng memory limit của container. Cần dành ngân sách cho các vùng khác:

~~~text
Container memory limit
    |
    +-- Java heap (Xmx)
    +-- Direct buffers
    +-- Metaspace / class space
    +-- Code cache
    +-- Platform thread stacks
    +-- GC / JIT / JVM native structures
    +-- JNI / native libraries / FFM
    +-- Mapped pages và các vùng OS-accounted
    +-- Headroom cho burst và allocator overhead
~~~

Một cách lập kế hoạch:

1. Đo peak heap committed/used trong workload đại diện.
2. Đo peak direct và mapped buffer pools.
3. Đo NMT committed theo category.
4. Đo số platform threads và stack behavior.
5. Đo RSS/private bytes và cgroup memory ở giờ cao điểm.
6. Xác định native allocations ngoài NMT.
7. Dành headroom cho burst, deploy overlap và page/allocator overhead.
8. Chọn Xmx và direct cap sao cho tổng các nhóm có thể cùng tồn tại trong container limit.

Không nên cộng các metric khác semantics như NMT committed, BufferPool memoryUsed và RSS thành một tổng đơn giản. Chúng có thể overlap hoặc đo các khía cạnh khác nhau. Dùng chúng để phân rã xu hướng và đối chiếu với giới hạn OS.

### 13.1. Ví dụ ngân sách minh họa

Giả sử container có giới hạn 10 GiB. Một phép đo đại diện cho thấy:

| Nhóm | Peak dự kiến |
|---|---:|
| Java heap committed | 5.5 GiB |
| Direct buffer pool | 1.5 GiB |
| Metaspace và class space | 0.5 GiB |
| Code cache và JVM native | 0.5 GiB |
| Platform thread stacks | 0.4 GiB |
| JNI/native library và mapping | 0.7 GiB |
| Headroom | 0.9 GiB |
| Tổng kế hoạch | 10.0 GiB |

Đây là ví dụ lập ngân sách, không phải công thức mặc định. Cần xác minh số liệu thực tế và tránh cộng trùng các nhóm. Nếu heap committed tăng theo Xmx hoặc direct memory có burst, phải điều chỉnh dựa trên peak đồng thời chứ không chỉ từng peak riêng lẻ.

## 14. Các cách giảm native-memory pressure

### 14.1. Giới hạn direct buffer có chủ đích

Đặt MaxDirectMemorySize để bảo vệ tiến trình khỏi việc direct-buffer allocation tăng không kiểm soát. Tuy nhiên, cap quá thấp có thể gây lỗi ở tải hợp lệ. Chọn giá trị dựa trên peak direct capacity và headroom.

### 14.2. Giảm kích thước hoặc concurrency

Nếu mỗi request cấp phát buffer lớn, số request đồng thời nhân với capacity có thể tạo peak rất cao. Có thể:

- Giảm buffer size.
- Dùng streaming thay vì buffer toàn bộ payload.
- Giới hạn số request đang giữ buffer.
- Trả buffer về pool ngay khi hoàn tất.
- Tránh sao chép payload nhiều lần.
- Dùng backpressure khi downstream chậm.

### 14.3. Dùng buffer pool có giới hạn

Pool direct buffer có thể giảm chi phí cấp phát lặp lại nhưng phải có giới hạn rõ. Pool không giới hạn chỉ biến allocation churn thành retained native memory.

Theo dõi:
- Tổng capacity đang cho mượn.
- Capacity đang rảnh trong pool.
- Số lần allocate mới.
- Số lần chờ buffer.
- Thời gian giữ buffer.
- Buffer bị giữ sau timeout hoặc exception.

### 14.4. Quản lý native resource theo ownership

Với JNI, FFM hoặc native library, xác định rõ component nào sở hữu allocation và ai phải giải phóng. Dùng try/finally, AutoCloseable hoặc Arena khi API hỗ trợ.

Một vùng native không có object Java tham chiếu không có nghĩa OS sẽ tự giải phóng ngay; lifecycle phụ thuộc allocator và API sở hữu vùng đó.

### 14.5. Kiểm soát số platform thread

Số thread lớn làm tăng stack reservation và native runtime overhead. Dùng pool có giới hạn cho platform threads, kiểm tra thread leak và đặt Xss phù hợp. Không giảm Xss hàng loạt nếu chưa biết stack depth và native call requirements.

## 15. Các công cụ và lệnh nên biết

| Mục tiêu | Công cụ |
|---|---|
| Xác định JDK và flags | java -version, jcmd VM.version, jcmd VM.flags -all |
| Xem heap | jcmd GC.heap_info, GC log, JMX MemoryMXBean |
| Xem direct/mapped pools | BufferPoolMXBean, JMX |
| Xem native memory của JVM | NMT, jcmd VM.native_memory summary/detail |
| So sánh native memory theo thời gian | VM.native_memory baseline và summary.diff |
| Xem code cache | jcmd Compiler.codecache |
| Xem thread | jcmd Thread.print -l |
| Xem OS resident memory | /proc/<pid>/status, smaps_rollup, pmap, PerfMon |
| Xem container memory | cgroup memory.current, memory.max, memory.events |
| Xem allocation/GC timeline | JFR, GC unified logging |

Một số lệnh chỉ có trên HotSpot hoặc thay đổi theo JDK. Dùng help của tiến trình trước khi chạy lệnh chẩn đoán:

~~~shell
jcmd <pid> help
jcmd <pid> VM.native_memory
~~~

NMT phải được bật khi JVM khởi động. Thread dump, heap dump hoặc JFR có thể tạo overhead và file lớn; chọn thời điểm và giới hạn dung lượng phù hợp.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| MaxDirectMemorySize là giới hạn toàn bộ off-heap | Nó giới hạn NIO direct-buffer pool trong HotSpot |
| Tăng Xmx giải quyết direct-buffer OOME | Direct-buffer cap và heap cap là hai giới hạn khác nhau |
| Direct buffer không có object trên heap | ByteBuffer object và metadata vẫn nằm trên heap |
| Direct capacity bằng RSS | Capacity và memoryUsed là pool accounting; RSS do OS đo |
| MappedByteBuffer chịu cùng direct cap | Mapped buffers được theo dõi riêng; mapping có giới hạn OS/address-space khác |
| Metaspace nằm trong direct memory | Metaspace là native memory với giới hạn riêng |
| Thread stack được tính trong MaxDirectMemorySize | Platform thread stacks có cơ chế riêng như Xss |
| JNI malloc bị MaxDirectMemorySize giới hạn | Native allocation tùy ý không đi qua direct-buffer accounting |
| NMT bằng tổng native memory | NMT chỉ theo dõi các vùng JVM instrumented, không phải mọi native allocation |
| NMT committed bằng RSS | Reserved/committed và resident set là các cách đo khác nhau |
| System.gc giải phóng direct buffer ngay | Cleaner/Reference lifecycle không phải cơ chế deterministic cho ứng dụng |
| Tạo buffer view luôn tạo vùng native mới | Slice/duplicate thường chia sẻ storage gốc |
| Container OOM luôn là Java heap OOM | Container có thể OOM do direct, native, stack, mapping hoặc file cache |
| Direct cap càng lớn càng tốt | Cap phải nằm trong ngân sách container và không che giấu leak |

## 17. Ghi nhớ

- Java heap, direct buffers, mapped files và các native allocations khác là những nhóm khác nhau.
- -XX:MaxDirectMemorySize giới hạn NIO direct-buffer allocation pool, không phải tổng off-heap hay process RSS.
- Direct ByteBuffer object vẫn nằm trên heap; native storage nằm ngoài heap.
- Direct-buffer exhaustion có thể xảy ra khi heap còn nhiều dung lượng.
- MappedByteBuffer được theo dõi qua mapped pool và chịu giới hạn address space/OS; không đồng nhất với direct-buffer cap.
- Metaspace, code cache, platform thread stacks, GC/JIT structures, JNI và native libraries có giới hạn/lifecycle riêng.
- Foreign Function & Memory API dùng Arena để quản lý native segment; allocation đó không tự động thuộc direct-buffer pool.
- BufferPoolMXBean đo direct/mapped count, capacity và memoryUsed.
- NMT hữu ích để phân loại JVM native memory nhưng không phải bản kê toàn bộ process RSS hoặc JNI/native third-party allocations.
- Đối chiếu NMT, BufferPoolMXBean, heap metrics, OS RSS và container memory; không cộng số liệu có semantics khác nhau một cách máy móc.
- Khi thiết kế container budget, dành headroom cho native memory, thread stacks, mapping và burst.
- Muốn giảm native-memory pressure, kiểm soát lifecycle, buffer size, concurrency, pool và native ownership trước khi tăng giới hạn.

Khi heap còn thấp nhưng tiến trình Java tiến gần memory limit, hãy đo direct và mapped buffer pools, NMT categories, thread stacks, native libraries và OS/container accounting. MaxDirectMemorySize chỉ trả lời một phần câu hỏi; hiểu phạm vi từng giới hạn sẽ giúp phân biệt direct-buffer exhaustion với native-memory growth và tránh tăng heap hoặc direct cap sai chỗ.

## Tài liệu tham khảo

- Java launcher options, gồm MaxDirectMemorySize và các VM options: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- BufferPoolMXBean API: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- jcmd command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- JEP 454 — Foreign Function & Memory API: https://openjdk.org/jeps/454

