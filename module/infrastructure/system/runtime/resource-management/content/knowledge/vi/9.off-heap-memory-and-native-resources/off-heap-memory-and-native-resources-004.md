# Đặt giới hạn và theo dõi áp lực direct memory

## Mục tiêu

Heap không phải là toàn bộ bộ nhớ mà một ứng dụng Java sử dụng. Các direct buffer, vùng nhớ native, memory-mapped file, thread stack, metaspace, code cache và thư viện native đều có thể làm mức sử dụng bộ nhớ của tiến trình tăng. Vì vậy, một JVM có thể còn nhiều heap trống nhưng tiến trình hoặc container vẫn gần chạm giới hạn bộ nhớ.

Direct memory thường được dùng khi ứng dụng cần trao đổi dữ liệu với I/O hoặc thư viện native mà không muốn giữ toàn bộ dữ liệu trong heap. Lợi ích này đi kèm một trách nhiệm: phải đặt giới hạn, quản lý lifetime của buffer và theo dõi cả bộ nhớ ngoài heap.

Trong module quản lý tài nguyên runtime, bài học này giúp người học:

- Phân biệt Java heap, direct buffer memory, mapped memory và native memory.
- Hiểu phạm vi tác dụng của tùy chọn -XX:MaxDirectMemorySize.
- Theo dõi direct và mapped buffer bằng BufferPoolMXBean và JMX.
- Dùng Native Memory Tracking (NMT) để điều tra một phần bộ nhớ native của HotSpot.
- Đối chiếu heap, process RSS và cgroup/container memory để lập ngân sách phù hợp.
- Nhận diện direct-buffer exhaustion và phân biệt với heap OOM hoặc container OOM kill.
- Giới hạn buffer, pool, payload và concurrency để tránh tăng bộ nhớ ngoài kiểm soát.

## 1. Heap, direct memory và native memory

**Java heap** là vùng nhớ JVM dùng cho các object và array được quản lý bởi garbage collector. Tùy chọn -Xmx đặt giới hạn heap tối đa của JVM.

**Direct buffer memory** là bộ nhớ được cấp phát ngoài heap cho các direct buffer, thường được tạo bằng ByteBuffer.allocateDirect() hoặc các API NIO liên quan. Object ByteBuffer vẫn tồn tại trên heap, nhưng vùng dữ liệu mà nó đại diện nằm ngoài heap.

**Mapped memory** là vùng địa chỉ tiến trình ánh xạ từ file hoặc vùng lưu trữ. MappedByteBuffer cho phép truy cập dữ liệu đã ánh xạ như buffer. Phần trang file thực sự resident trong RAM phụ thuộc cách hệ điều hành sử dụng và quản lý page cache; kích thước file được ánh xạ không đồng nghĩa toàn bộ dung lượng đó luôn nằm trong RSS.

**Native memory** là khái niệm rộng hơn, gồm các vùng do JVM, thư viện native hoặc mã ứng dụng cấp phát ngoài heap. Ví dụ:

- Thread stack và vùng dữ liệu native của thread.
- Metaspace và class metadata.
- JIT code cache.
- Cấu trúc nội bộ của GC và JVM.
- Direct buffer và các allocation native khác.
- JNI hoặc thư viện native bên thứ ba.
- Memory mapping và một số vùng dùng chung của hệ điều hành.

Các nhóm này có thể được theo dõi bằng công cụ khác nhau. Không cộng hoặc đối chiếu chúng như các vùng hoàn toàn độc lập nếu công cụ đã tính chồng lấp hoặc dùng khái niệm reserved/committed khác nhau.

### Sơ đồ bộ nhớ tiến trình

~~~text
Process / Container memory
|
+-- Java heap                 <- -Xms / -Xmx, GC quản lý object
|
+-- Direct buffer memory      <- NIO direct buffers
|
+-- Mapped files              <- file-backed mappings
|
+-- JVM native memory
|   +-- Metaspace
|   +-- Thread stacks
|   +-- Code cache
|   +-- GC / compiler / runtime structures
|
+-- Native libraries / JNI / allocator
|
+-- Runtime, OS and other process overhead
~~~

Sơ đồ chỉ mô tả các nhóm cần xem xét khi lập ngân sách. Cách phân loại cụ thể phụ thuộc JVM, hệ điều hành, container runtime và công cụ đo.

## 2. DirectByteBuffer hoạt động như thế nào?

NIO cung cấp ByteBuffer.allocateDirect() để tạo direct buffer:

~~~java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
~~~

Trong ví dụ, buffer có capacity 1 MiB. Object Java dùng để thao tác với buffer nằm trên heap; vùng dữ liệu backing được cấp phát ngoài heap.

Direct buffer có thể hữu ích khi:

- Dữ liệu được truyền trực tiếp tới hoặc nhận từ I/O channel.
- Thư viện native cần truy cập vùng nhớ ngoài heap.
- Ứng dụng xử lý các khối dữ liệu lớn và có thể tái sử dụng buffer.
- Việc tránh copy giữa heap và vùng native mang lại lợi ích đã được đo kiểm.

Direct buffer không mặc định nhanh hơn heap buffer trong mọi tình huống. Cấp phát direct memory thường đắt hơn cấp phát object thông thường, việc thu hồi có vòng đời riêng và thao tác với buffer vẫn có chi phí. Với dữ liệu nhỏ hoặc buffer chỉ dùng một lần, heap buffer có thể phù hợp hơn.

### Capacity, limit và position không phải dung lượng đã cấp phát

Các thuộc tính của ByteBuffer có ý nghĩa khác nhau:

- capacity() là số byte tối đa mà buffer được tạo để chứa.
- limit() là ranh giới đọc/ghi hiện tại.
- position() là vị trí đọc/ghi hiện tại.
- remaining() là số byte còn có thể đọc hoặc ghi theo trạng thái hiện tại.

Thay đổi position, limit hoặc gọi clear() không làm giảm dung lượng direct memory đã cấp phát. clear() chỉ đặt lại trạng thái đọc/ghi của buffer.

### Slice và duplicate chia sẻ vùng nhớ

slice() và duplicate() tạo view buffer mới nhưng thường dùng chung vùng dữ liệu backing với buffer gốc. Chúng không đồng nghĩa với việc cấp phát một bản sao vùng nhớ có cùng kích thước.

~~~java
ByteBuffer original = ByteBuffer.allocateDirect(4096);
ByteBuffer view = original.slice();
ByteBuffer duplicate = original.duplicate();
~~~

Trong ví dụ, view và duplicate có object wrapper riêng trên heap nhưng chia sẻ dữ liệu backing của original. Nếu một view còn được giữ, vùng nhớ backing có thể tiếp tục tồn tại. Không cộng capacity của mọi view như thể mỗi view là một allocation direct độc lập.

## 3. Đặt giới hạn bằng MaxDirectMemorySize

Trên HotSpot JVM, tùy chọn:

~~~text
-XX:MaxDirectMemorySize=<size>
~~~

đặt giới hạn cho tổng dung lượng allocation của NIO direct buffers mà JVM quản lý theo cơ chế này. Ví dụ cú pháp:

~~~bash
java -XX:MaxDirectMemorySize=512m -jar app.jar
~~~

512m chỉ là giá trị minh họa. Không sao chép giá trị này sang production khi chưa lập ngân sách và đo workload.

### Giới hạn này áp dụng cho điều gì?

Đây không phải giới hạn cho toàn bộ native memory của tiến trình. Nó không thay thế giới hạn heap, metaspace, thread stack, code cache, native library hoặc memory mapping. Mã JNI hay thư viện native tự cấp phát có thể tiêu thụ bộ nhớ ngoài giới hạn direct buffer này.

Mapped buffer có pool và hành vi bộ nhớ riêng; không giả định mọi vùng file mapping đều được tính vào cùng một ngân sách MaxDirectMemorySize. Theo dõi direct và mapped pool riêng bằng BufferPoolMXBean.

Nếu không đặt rõ tùy chọn, giá trị mặc định được JVM quyết định. Trên HotSpot, giá trị 0 có nghĩa JVM tự chọn mức tối đa cho direct-buffer allocation; không nên giả định mặc định giống nhau ở mọi JVM hoặc mọi cấu hình. Hãy kiểm tra runtime thực tế và đo mức sử dụng.

### Chọn giới hạn như thế nào?

Đặt giới hạn quá thấp có thể làm ứng dụng gặp OutOfMemoryError khi direct buffer còn cần thiết. Đặt quá cao có thể khiến direct memory cạnh tranh với heap và các vùng native khác, dẫn tới container bị OOM kill.

Quy trình lựa chọn:

1. Đo direct buffer memory trong workload bình thường và lúc tải đỉnh.
2. Xác định phần nào là buffer đang được sử dụng, phần nào nằm trong pool chờ tái sử dụng.
3. Tính dung lượng buffer tối đa theo request, connection và concurrency.
4. Dành headroom cho heap, metaspace, thread stack, GC, code cache, native library và page cache.
5. Đặt giới hạn direct memory phù hợp với giới hạn container và mục tiêu vận hành.
6. Kiểm thử tải đỉnh, burst và tình huống buffer chưa được thu hồi kịp.

Không coi MaxDirectMemorySize là cách sửa leak. Nếu ứng dụng giữ buffer sau khi công việc hoàn tất, tăng giới hạn chỉ trì hoãn thời điểm cạn bộ nhớ.

## 4. Theo dõi direct và mapped buffer bằng BufferPoolMXBean

Java cung cấp BufferPoolMXBean trong package java.lang.management để quan sát các buffer pool mà JVM công bố. Trên HotSpot, thường có pool tên direct và mapped; phiên bản mới có thể có thêm pool cho mapped non-volatile memory.

Ba chỉ số quan trọng:

- getCount(): số buffer trong pool.
- getTotalCapacity(): tổng capacity của các buffer trong pool.
- getMemoryUsed(): ước lượng bộ nhớ được pool sử dụng.

memoryUsed và totalCapacity không nhất thiết bằng nhau. Alignment, allocator overhead và cách triển khai có thể làm hai số khác nhau. Nếu JVM không xác định được một giá trị, API có thể trả về -1; hãy xử lý trường hợp này khi xuất metric.

### Đọc chỉ số từ Java

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.util.List;

public class BufferPoolMetrics {
    public static void main(String[] args) {
        List<BufferPoolMXBean> pools =
            ManagementFactory.getPlatformMXBeans(
                BufferPoolMXBean.class
            );

        for (BufferPoolMXBean pool : pools) {
            System.out.printf(
                "%s count=%d capacity=%d memoryUsed=%d%n",
                pool.getName(),
                pool.getCount(),
                pool.getTotalCapacity(),
                pool.getMemoryUsed()
            );
        }
    }
}
~~~

Các giá trị được trả về theo byte. Có thể chuyển sang MiB để hiển thị:

~~~java
double usedMiB = pool.getMemoryUsed() / (1024.0 * 1024.0);
~~~

Đoạn code chỉ đọc số liệu tại thời điểm gọi. Để theo dõi xu hướng, hãy xuất metric định kỳ qua hệ thống metrics/JMX của ứng dụng.

### Đọc qua JMX

Các BufferPoolMXBean được đăng ký thành MBean trong platform MBean server. Tên object name thường có dạng:

~~~text
java.nio:type=BufferPool,name=direct
java.nio:type=BufferPool,name=mapped
~~~

Có thể dùng JConsole, VisualVM hoặc hệ thống giám sát JMX để đọc các thuộc tính Count, TotalCapacity và MemoryUsed. Tên pool và MBean cần được kiểm tra trên JVM đang chạy; không giả định mọi bản phân phối đều công bố chính xác cùng một tập pool.

JMX remote cần được cấu hình và bảo vệ phù hợp. Không mở cổng quản trị JMX không xác thực ra mạng công cộng. Ưu tiên cơ chế quản trị nội bộ có xác thực, giới hạn mạng và quyền truy cập tối thiểu.

### Metric cần quan sát theo thời gian

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Direct buffer count | Số buffer direct đang được pool ghi nhận | Tăng liên tục sau khi tải kết thúc |
| Direct total capacity | Tổng capacity của buffer direct | Tiệm cận giới hạn direct memory |
| Direct memory used | Ước lượng bộ nhớ direct pool đang sử dụng | Tăng nhanh hoặc không giảm qua chu kỳ tải |
| Mapped count/capacity/used | Số lượng và dung lượng mapped buffer | Mapping tồn tại lâu hơn vòng đời dự kiến |
| Heap used | Mức sử dụng heap | Heap ổn định nhưng process memory vẫn tăng |
| Process RSS | Bộ nhớ resident của tiến trình | Tăng vượt xa heap và buffer pool đã biết |
| Container memory | Bộ nhớ bị tính vào cgroup/container | Tiệm cận memory limit hoặc bị OOM kill |

Không kết luận leak chỉ từ một lần đo. Hãy quan sát khi tải tăng, khi tải giảm và sau khi các request/task đã hoàn tất.

## 5. Theo dõi native memory bằng Native Memory Tracking

Native Memory Tracking (NMT) là cơ chế của HotSpot để theo dõi một số nhóm bộ nhớ nội bộ JVM. NMT hữu ích khi cần biết metaspace, thread, code, GC và các nhóm runtime khác thay đổi ra sao.

NMT phải được bật khi khởi động JVM. Ví dụ:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Nếu cần chi tiết theo call site và có thể chấp nhận overhead cao hơn, có thể dùng:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

summary cung cấp thống kê theo nhóm; detail cung cấp thông tin chi tiết hơn và thường tốn thêm tài nguyên. Chọn chế độ dựa trên mục tiêu điều tra và đo overhead trong môi trường phù hợp.

### Xem tổng quan

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Có thể yêu cầu đơn vị hiển thị:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT thường hiển thị reserved và committed:

- **Reserved** là vùng địa chỉ được dành trước.
- **Committed** là phần bộ nhớ đã được commit để JVM sử dụng theo mô hình quản lý của nó.

Committed không đồng nghĩa hoàn toàn với RSS; hệ điều hành có thể chưa đưa mọi trang committed vào RAM resident. Reserved cũng không có nghĩa toàn bộ vùng đó đã chiếm RAM vật lý.

### So sánh theo thời gian bằng baseline

Đặt baseline sau khi ứng dụng đã khởi động và ổn định:

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

Sau một khoảng tải hoặc sau khi tái hiện vấn đề:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff giúp thấy nhóm native memory nào tăng kể từ baseline. Có thể xem chi tiết nếu JVM được khởi động với NMT detail:

~~~bash
jcmd <pid> VM.native_memory detail
~~~

Tùy JDK, cú pháp và khả năng hỗ trợ có thể khác; kiểm tra jcmd <pid> help VM.native_memory trên JVM thực tế.

### Giới hạn của NMT

NMT theo dõi các allocation thuộc phạm vi mà HotSpot instrument. Nó không phải công cụ đo toàn bộ bộ nhớ tiến trình và không bao phủ mọi allocation của thư viện native bên thứ ba hoặc mọi vùng do hệ điều hành quản lý. Không dùng NMT một mình để kết luận direct buffer, JNI hoặc memory-mapped file không có vấn đề.

Hãy đối chiếu NMT với BufferPoolMXBean, process RSS, cgroup metrics và công cụ native phù hợp. Nếu NMT không giải thích được phần chênh lệch RSS, cần điều tra allocator, JNI, thư viện native và mapping.

## 6. Lập ngân sách bộ nhớ cho JVM và container

-Xmx chỉ giới hạn Java heap tối đa. Container memory limit phải bao quát cả heap và các vùng ngoài heap có thể resident.

Một mô hình ngân sách khái quát:

~~~text
Container memory budget
  >= Heap usage / headroom
   + Direct buffer budget
   + Metaspace
   + Thread stacks
   + Code cache
   + GC / JVM native structures
   + JNI / native libraries
   + Mapped pages and other process memory
   + Safety headroom
~~~

Đây là checklist thành phần, không phải công thức cộng chính xác cho RSS. Một số vùng được reserve nhưng chưa resident; page cache và mapped memory có cách tính theo cgroup; các metric có thể chồng lấp. Hãy dùng số liệu vận hành thực tế để chọn headroom.

### Ví dụ ngân sách minh họa

Giả sử container có memory limit 4 GiB. Một cấu hình thử nghiệm có thể dành:

| Thành phần | Ngân sách giả định |
| --- | ---: |
| Java heap tối đa (-Xmx) | 2.5 GiB |
| Direct buffer | 512 MiB |
| Metaspace, code cache, GC và JVM native | 350 MiB |
| Thread stacks và native libraries | 250 MiB |
| Headroom cho peak, mapping và sai số đo | 400 MiB |
| Tổng kế hoạch | 4 GiB |

Các con số chỉ để minh họa cách phân bổ. Không suy ra mức phù hợp cho production nếu chưa đo heap live set, direct pool, số thread, native allocation và RSS dưới tải đỉnh. -Xmx là giới hạn heap, không có nghĩa heap luôn commit đủ 2.5 GiB.

### Thread stack cũng tiêu thụ native memory

Mỗi platform thread có stack riêng. Có thể cấu hình kích thước stack bằng -Xss, nhưng tổng memory thực tế phụ thuộc số thread, phần stack đã commit và cách hệ điều hành quản lý.

Nếu ứng dụng tạo quá nhiều thread, native memory có thể tăng dù heap không tăng tương ứng. Đếm thread, giới hạn executor và tránh tạo thread theo từng request là một phần của ngân sách native.

### Container metrics

Với cgroup v2, các file thường dùng gồm:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
~~~

memory.current cho biết mức memory đang bị tính vào cgroup; memory.max cho biết giới hạn; memory.stat cung cấp phân rã theo nhóm; memory.events giúp phát hiện sự kiện như high hoặc OOM. Đường dẫn có thể khác khi process nằm trong cgroup con hoặc runtime mount filesystem theo cách riêng.

Với container runtime, có thể đối chiếu bằng docker stats hoặc metric của nền tảng điều phối. Trên Kubernetes, xem memory usage, memory limit, trạng thái OOMKilled và metric của node/container.

## 7. Nhận diện direct memory exhaustion

Khi direct buffer allocation không thể được đáp ứng trong giới hạn cho phép, ứng dụng có thể gặp lỗi dạng:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

Thông báo chi tiết phụ thuộc JDK. Nguyên nhân có thể gồm:

- Tổng direct buffer đang được giữ gần chạm MaxDirectMemorySize.
- Buffer không còn cần thiết nhưng object wrapper vẫn reachable.
- Buffer đã không còn reachable nhưng quá trình cleanup/reclamation chưa diễn ra kịp thời.
- Pool giữ quá nhiều buffer idle hoặc không có giới hạn.
- Burst concurrency tạo nhiều buffer cùng lúc.
- Mỗi request tạo nhiều bản sao direct buffer hoặc view làm kéo dài lifetime của backing buffer.

### Phân biệt các loại OOM

| Triệu chứng | Khu vực cần xem trước |
| --- | --- |
| OutOfMemoryError: Java heap space | Heap, retained objects, -Xmx, GC và object graph |
| OutOfMemoryError: Cannot reserve ... direct buffer memory | Direct buffer pool, direct memory limit và buffer lifetime |
| OutOfMemoryError: Metaspace | Class metadata, classloader lifecycle và metaspace limit |
| OutOfMemoryError: unable to create native thread | Số thread, stack size, process/thread limits và native memory |
| Container bị OOMKilled nhưng JVM không ghi Java OOME | Cgroup/container memory, RSS, native allocation và kernel events |

Tăng -Xmx khi lỗi nằm ở direct memory có thể làm tình hình tệ hơn vì heap chiếm thêm phần ngân sách container. Cần xác định đúng vùng cạn trước khi điều chỉnh giới hạn.

### Vì sao buffer đã hết dùng nhưng memory chưa giảm ngay?

ByteBuffer.allocateDirect() trả về một object Java đại diện cho vùng nhớ native. Trong các triển khai HotSpot thông dụng, vùng nhớ direct buffer được giải phóng thông qua cơ chế cleanup gắn với khả năng reachable của object. API ByteBuffer công khai không cung cấp close() để giải phóng trực tiếp theo thời điểm xác định như file stream.

Vì vậy:

- Bỏ một biến local không bảo đảm buffer đã hết tham chiếu.
- Một slice hoặc duplicate còn sống có thể tiếp tục giữ backing memory.
- Cleanup có thể diễn ra sau khi object không còn reachable và JVM xử lý cơ chế cleaner.
- Không nên gọi các API nội bộ hoặc reflection vào Cleaner để ép giải phóng; chúng không phải hợp đồng công khai ổn định.

Không dùng System.gc() làm cơ chế quản lý direct memory thường xuyên. GC có thể không chạy ngay theo yêu cầu và việc ép GC có thể tạo pause, làm giảm throughput.

## 8. Quản lý lifetime và pool của direct buffer

Direct buffer nên có owner và phạm vi sử dụng rõ ràng. Nếu buffer được dùng cho một request, hãy trả buffer về pool hoặc bỏ tham chiếu khi request hoàn tất. Nếu được chuyển cho task bất đồng bộ, task phải hoàn tất trước khi buffer được tái sử dụng.

### Pool cần có giới hạn

Một direct buffer pool nên xác định:

- Tổng dung lượng tối đa được giữ trong pool.
- Kích thước buffer được hỗ trợ và chính sách xử lý buffer lớn.
- Số buffer tối đa hoặc tổng byte tối đa đang được lease.
- Thời gian giữ buffer và chính sách loại bỏ buffer idle.
- Cách reset position/limit và xóa dữ liệu nhạy cảm trước khi tái sử dụng.
- Hành vi khi pool cạn: chờ có timeout, backpressure hoặc từ chối công việc.

Giới hạn theo tổng byte thường hữu ích hơn chỉ giới hạn số buffer, vì một buffer có thể lớn hơn buffer khác hàng trăm lần.

### Mô hình lease

Ví dụ dưới đây minh họa hợp đồng mượn/trả buffer. DirectBufferPool là abstraction giả định của ứng dụng; không phải lớp có sẵn trong JDK.
BufferLease trong ví dụ cần triển khai AutoCloseable để có thể dùng với try-with-resources.

~~~java
try (BufferLease lease = directBufferPool.acquire(64 * 1024)) {
    ByteBuffer buffer = lease.buffer();
    buffer.clear();
    readInto(buffer);
    process(buffer);
}
~~~

Khi block kết thúc, lease được đóng để trả buffer về pool. Nếu process() chuyển buffer sang task bất đồng bộ và task còn sử dụng sau khi block kết thúc, ví dụ này trả buffer quá sớm. Khi đó phải chuyển lease sang task và chỉ trả sau khi task hoàn tất hoặc bị hủy an toàn.

Pool phải ngăn việc sử dụng buffer sau khi lease đã trả. Cần xác định ai sở hữu lease, ai được phép đóng và cách xử lý double release.

### Không pool vô hạn

Pool không giới hạn có thể làm direct memory luôn ở mức cao ngay cả khi không có request đang chạy. Một pool được thiết kế tốt có thể giữ một lượng idle memory để giảm chi phí cấp phát, nhưng phải có max capacity và chính sách trim/eviction.

Đánh giá pool bằng:

- In-use bytes và idle bytes.
- Số lease đang hoạt động.
- Thời gian acquire và thời gian giữ lease.
- Số lần pool cạn hoặc acquire timeout.
- Tổng dung lượng pool sau khi tải giảm.

Nếu idle bytes không giảm, hãy xác định đó là chính sách giữ buffer có chủ đích hay pool đang giữ quá nhiều.

## 9. Giới hạn theo request và concurrency

Một request có thể dùng nhiều direct buffer cùng lúc. Khi số request tăng, tổng nhu cầu có thể vượt ngân sách dù từng request riêng lẻ không lớn.

Ví dụ, mỗi request dùng bốn buffer 8 MiB:

~~~text
Direct bytes per request = 4 x 8 MiB = 32 MiB
At 20 concurrent requests = 640 MiB
~~~

Phép tính chưa gồm pool idle, alignment, buffer khác và các allocation native. Nó cho thấy concurrency có thể nhân mức sử dụng direct memory lên nhanh chóng.

Các biện pháp kiểm soát:

- Giới hạn tổng byte buffer đang lease.
- Giới hạn số request xử lý payload lớn đồng thời.
- Đặt timeout acquire và deadline cho công việc.
- Dùng bounded queue và backpressure thay vì nhận vô hạn.
- Đặt giới hạn kích thước request và chunk.
- Tránh giữ buffer trong queue lâu hơn cần thiết.
- Trả buffer ngay sau khi tác vụ cuối cùng sử dụng xong.

Nếu request có kích thước khác nhau, cân nhắc semaphore theo đơn vị byte hoặc weighted permit thay vì chỉ giới hạn số request. Ví dụ, request 1 MiB và request 200 MiB không nên được tính là cùng một đơn vị tải nếu chúng có mức tiêu thụ direct memory rất khác nhau.

## 10. Memory-mapped file và áp lực bộ nhớ

FileChannel.map() có thể tạo MappedByteBuffer để truy cập một vùng file. Mapping cho phép truy cập dữ liệu theo kiểu bộ nhớ, nhưng không có nghĩa file được đọc toàn bộ vào heap.

Một mapping lớn có thể:

- Tăng virtual address space của process.
- Làm các trang file được đưa vào RAM khi ứng dụng truy cập.
- Tăng page cache hoặc file-backed memory được tính vào cgroup.
- Giữ file hoặc mapping lâu hơn dự kiến nếu buffer còn reachable.

Theo dõi mapped buffer pool riêng với direct pool. BufferPoolMXBean có thể cung cấp count, total capacity và memory used cho pool mapped nếu JVM hỗ trợ.

Vòng đời của mapping phụ thuộc JDK và API. Một số phiên bản mới cung cấp API hoặc cơ chế quản lý mapping rõ hơn; không giả định mọi MappedByteBuffer có phương thức close công khai. Nếu ứng dụng cần giải phóng mapping theo thời điểm xác định, hãy chọn API phù hợp với baseline JDK và đọc đúng hợp đồng của nó.

Không xóa hoặc thay thế file đang được mapping khi chưa hiểu hành vi hệ điều hành và nền tảng triển khai. Trên một số hệ điều hành, mapping còn hoạt động có thể cản trở thao tác file hoặc tạo hành vi khác mong đợi.

## 11. Foreign Function & Memory API và Arena

Với JDK 22 trở lên, Foreign Function & Memory API đã được chuẩn hóa và cung cấp MemorySegment cùng Arena để quản lý vùng nhớ ngoài heap với lifetime rõ ràng. Đây là một lựa chọn cho ứng dụng cần tương tác native memory trực tiếp, nhưng không thay thế tự động mọi direct ByteBuffer.

Ví dụ khái quát:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Truy cập vùng nhớ trong lifetime của arena.
}
~~~

Khi arena đóng, các segment gắn với arena đó không còn được phép sử dụng. Arena.ofConfined() giới hạn quyền truy cập theo thread; nếu cần chia sẻ giữa nhiều thread, phải chọn arena và đồng bộ phù hợp.

API Foreign Function & Memory từng xuất hiện ở dạng incubator/preview trong các JDK cũ. Chỉ dùng cú pháp và hành vi phù hợp với baseline JDK của dự án; không giả định ví dụ JDK 22+ chạy trên JDK 17 hoặc 21 mà không điều chỉnh.

Arena giúp quản lý lifetime rõ ràng hơn cho một số native allocation, nhưng vẫn cần giới hạn tổng dung lượng, concurrency và xử lý khi cấp phát thất bại.

## 12. Quy trình điều tra direct memory tăng bất thường

Khi direct memory hoặc container memory tăng, thực hiện theo thứ tự:

1. **Xác định triệu chứng**: direct buffer used tăng, OOM direct memory, RSS tăng hay container OOMKilled.
2. **Ghi baseline**: JDK, JVM flags, -Xmx, MaxDirectMemorySize, container memory limit và số thread.
3. **Đọc BufferPoolMXBean**: so sánh direct/mapped count, total capacity và memory used.
4. **Đọc heap**: kiểm tra object wrapper, byte array và collection đang giữ buffer hoặc lease.
5. **Đọc NMT**: xem nhóm native memory tăng nếu NMT đã bật từ lúc JVM khởi động.
6. **Đọc process/container metrics**: đối chiếu RSS, cgroup memory và OOM events.
7. **Tái hiện tải có kiểm soát**: đo khi tải tăng, tải giảm và sau khi request/task hoàn tất.
8. **Kiểm tra ownership**: tìm nơi acquire, giữ, chuyển giao và trả buffer.
9. **Sửa giới hạn/lifetime**: bounded pool, timeout, backpressure, chunking hoặc cleanup đúng lúc.
10. **Đo lại**: xác minh direct usage trở về mức nền và throughput/latency vẫn đạt yêu cầu.

### Câu hỏi chẩn đoán

- Direct memory tăng cùng số request hay vẫn tăng sau khi tải đã dừng?
- Count tăng hay capacity của từng buffer tăng?
- Direct pool tăng hay mapped pool tăng?
- Heap có giữ nhiều DirectByteBuffer, view hoặc lease không?
- Pool có giữ nhiều buffer idle không?
- Số thread và native library allocation có tăng không?
- RSS tăng có được giải thích bởi direct pool và NMT không?
- Cgroup memory có tính thêm file cache hoặc vùng khác không?

Nếu direct pool ổn định nhưng RSS tiếp tục tăng, mở rộng điều tra sang JNI/native libraries, allocator, memory mapping, thread stack và các nhóm không được NMT theo dõi.

## 13. Các lỗi và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Direct buffer memory OOM | Direct allocations vượt giới hạn hoặc buffer chưa được thu hồi | Xem BufferPoolMXBean, MaxDirectMemorySize, wrapper references và pool |
| Direct memory tăng sau mỗi batch | Buffer/lease không được trả hoặc view còn sống | Kiểm tra ownership, task async và cleanup |
| Direct pool cao nhưng request đã hết | Pool giữ idle buffer hoặc cleanup chưa hoàn tất | Đo in-use/idle của pool ứng dụng và đặt max capacity/trim |
| Heap thấp nhưng RSS cao | Native, mapped, thread stack hoặc direct memory | Đối chiếu JMX, NMT, RSS và cgroup |
| Container OOMKilled mà không có Java OOME | Cgroup vượt memory limit | Kiểm tra memory.current/events, headroom và native allocations |
| Tăng MaxDirectMemorySize nhưng lỗi chuyển sang OOMKilled | Direct budget quá lớn so với container | Lập lại ngân sách toàn tiến trình và giảm concurrency/buffer |
| Buffer pool count thấp nhưng capacity lớn | Một số buffer rất lớn | Theo dõi bytes và kích thước buffer, không chỉ số lượng |
| Mapped memory tăng | Mapping tồn tại lâu hoặc nhiều file/vùng lớn được map | Kiểm tra mapped pool, mapping lifecycle và page residency |

Không gọi System.gc() định kỳ để cố ép direct buffer được thu hồi. Không dùng reflection hoặc API nội bộ để gọi Cleaner. Hãy sửa tham chiếu, ownership, pool và lifetime theo API được hỗ trợ.

## 14. Ví dụ lập giới hạn cho một dịch vụ I/O

Giả sử một dịch vụ xử lý file theo chunk và dùng direct buffer pool. Mỗi worker mượn một buffer 1 MiB; dịch vụ cho phép tối đa 64 worker hoạt động cùng lúc. Ngân sách buffer đang lease tối đa theo thiết kế là:

~~~text
1 MiB x 64 workers = 64 MiB
~~~

Nếu pool giữ thêm tối đa 32 MiB buffer idle, direct pool dự kiến có thể đạt khoảng 96 MiB, chưa kể overhead và buffer khác của framework. Con số này phải được xác minh bằng BufferPoolMXBean và metric pool thực tế.

Các giới hạn nên được cấu hình và theo dõi:

- Tối đa 64 lease hoạt động hoặc giới hạn tổng byte tương đương.
- Pool idle tối đa 32 MiB.
- Acquire timeout hữu hạn.
- File/request size tối đa được công bố.
- Chunk size cố định hoặc có giới hạn.
- Task có deadline và trả lease khi hoàn tất.
- Metric in-use, idle, acquire timeout và direct memory used.

Nếu workload cần xử lý file lớn hơn, có thể tăng thời gian xử lý theo chunk mà không cần giữ toàn bộ file trong direct memory. Nếu throughput không đủ, đo CPU, I/O và số worker trước khi tăng số buffer đồng thời.

## 15. Checklist giới hạn và theo dõi direct memory

- [ ] Đã phân biệt heap, direct buffer, mapped memory và native memory.
- [ ] Đã xác định phạm vi thực tế của MaxDirectMemorySize.
- [ ] Đã đo direct/mapped count, total capacity và memory used bằng BufferPoolMXBean.
- [ ] Đã xuất metric theo thời gian và đặt cảnh báo gần giới hạn.
- [ ] Đã bật NMT từ lúc khởi động nếu cần phân tích JVM native memory.
- [ ] Đã hiểu reserved, committed và RSS là các khái niệm khác nhau.
- [ ] Đã lập ngân sách gồm heap, direct, metaspace, thread, code cache, native và headroom.
- [ ] Đã đối chiếu process RSS với cgroup/container memory.
- [ ] Đã phân biệt direct-buffer OOM, heap OOM, native-thread OOM và container OOM kill.
- [ ] Buffer pool có giới hạn tổng byte và chính sách xử lý khi cạn.
- [ ] Mọi lease có owner, timeout và thao tác trả tương ứng.
- [ ] Không tái sử dụng buffer khi task khác vẫn còn truy cập.
- [ ] Đã kiểm tra slice/duplicate có giữ backing memory lâu hơn dự kiến không.
- [ ] Đã dùng streaming/chunking và giới hạn payload khi phù hợp.
- [ ] Không dựa vào System.gc() hoặc API Cleaner nội bộ để quản lý lifetime.
- [ ] Đã kiểm thử tải đỉnh và xác nhận memory trở về mức nền sau khi tải kết thúc.

Direct memory là một phần của ngân sách bộ nhớ tiến trình, không phải vùng độc lập với giới hạn container. MaxDirectMemorySize giúp giới hạn một nhóm NIO direct-buffer allocation; BufferPoolMXBean cho biết xu hướng direct và mapped buffers; NMT bổ sung góc nhìn về một số nhóm native của HotSpot. Kết hợp các số liệu này với RSS, cgroup metrics và ownership của buffer giúp kiểm soát áp lực off-heap mà không đánh đổi tính ổn định của dịch vụ.
