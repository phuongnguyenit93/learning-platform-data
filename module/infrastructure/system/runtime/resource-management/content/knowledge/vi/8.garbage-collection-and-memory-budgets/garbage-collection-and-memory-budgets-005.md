# Đặt Xms, Xmx và dự phòng bộ nhớ ngoài heap

Java heap là nơi JVM cấp phát phần lớn object của ứng dụng và garbage collector (GC) thu hồi object không còn được tham chiếu. Tuy nhiên, bộ nhớ mà một JVM tiêu thụ không chỉ có heap. Metaspace, code cache, thread stack, direct buffer, vùng nhớ native của thư viện, cấu trúc nội bộ của GC/JIT và agent giám sát đều cần bộ nhớ ngoài heap. Khi chạy trong container, tất cả những vùng này cùng cạnh tranh với giới hạn memory của container.

Vì vậy, cấu hình `-Xms` và `-Xmx` cần được đặt trong một ngân sách bộ nhớ tổng thể. `-Xms` xác định kích thước heap ban đầu, còn `-Xmx` đặt trần heap tối đa. Nếu đặt `-Xmx` gần bằng memory limit của container, JVM có thể chưa dùng hết heap nhưng vẫn bị OOMKilled do bộ nhớ native, thread stack hoặc direct buffer làm tổng mức sử dụng vượt giới hạn.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; đặt timeout và giới hạn tải; theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Trọng tâm ở đây là chọn kích thước heap và dự trữ đủ bộ nhớ ngoài heap để JVM hoạt động ổn định dưới tải thực tế.

## 1. Phân biệt heap với tổng bộ nhớ tiến trình

Heap là vùng nhớ được JVM quản lý để chứa object Java thông thường. GC theo dõi object còn được tham chiếu, xác định object có thể thu hồi và tái sử dụng vùng heap. Các object như DTO, entity, collection, String và phần lớn cấu trúc dữ liệu ứng dụng thường nằm trong heap.

Một JVM còn sử dụng nhiều vùng bộ nhớ khác:

| Vùng bộ nhớ | Nội dung | Cách theo dõi/kiểm soát |
|---|---|---|
| Java heap | Object và array của ứng dụng | `-Xms`, `-Xmx`, heap metrics, GC logs |
| Metaspace | Metadata của class và một số cấu trúc liên quan đến class loading | Metaspace metrics, Native Memory Tracking; có thể đặt `-XX:MaxMetaspaceSize` |
| Code cache | Mã máy được JIT biên dịch và vùng lưu code runtime | Code cache metrics, `-XX:ReservedCodeCacheSize` |
| Thread stack | Stack của thread nền tảng và dữ liệu thực thi của từng thread | Số thread, `-Xss`, thread metrics |
| Direct buffer | Buffer ngoài heap, thường dùng cho I/O và networking | `BufferPoolMXBean`, `-XX:MaxDirectMemorySize` |
| Native memory | Cấp phát từ JNI, thư viện native, allocator và runtime | Native Memory Tracking, RSS/container metrics |
| GC/JIT/JVM internals | Bảng quản lý, cấu trúc GC, compiler và dữ liệu runtime | NMT, JVM metrics, GC logs |
| Agent và telemetry | Profiler, APM agent, tracing, logging và thư viện giám sát | Tài liệu agent, process/container metrics |

Các vùng này không phải lúc nào cũng được tính hoặc báo cáo giống nhau giữa JVM, hệ điều hành và container. Heap used không phải tổng RSS; heap committed cũng không đồng nghĩa với RSS; `-Xmx` là giới hạn heap chứ không phải giới hạn bộ nhớ tiến trình.

Một mô hình ngân sách tổng quát:

\[
\text{Container memory budget}
=
\text{Heap}
+
\text{Non-heap/native}
+
\text{Headroom}
\]

Trong đó:

- **Heap:** phần bộ nhớ tối đa dành cho object Java.
- **Non-heap/native:** metaspace, code cache, stack, direct buffer, GC/JIT, JNI, agent và các vùng native khác.
- **Headroom:** phần dự phòng cho biến động tải, cấp phát tạm, tăng thread, buffer, page cache hoặc khoản bộ nhớ mà công cụ đo chưa quy kết đầy đủ.

Không dùng toàn bộ memory limit làm heap. Cần để lại một khoảng đủ lớn cho các vùng còn lại và kiểm chứng bằng mức tiêu thụ thực tế.

## 2. Ý nghĩa của Xms và Xmx

Hai tùy chọn heap phổ biến của HotSpot JVM:

| Tùy chọn | Ý nghĩa | Ví dụ |
|---|---|---|
| `-Xms` | Kích thước heap ban đầu khi JVM khởi động | `-Xms512m` |
| `-Xmx` | Kích thước heap tối đa JVM có thể sử dụng | `-Xmx1200m` |

`-Xms` thường được hiểu là mức heap khởi đầu và là mức tối thiểu heap theo cách cấu hình HotSpot phổ biến. `-Xmx` là trần heap. JVM có thể điều chỉnh heap trong khoảng được cấu hình khi GC và ergonomics quyết định cần thêm hoặc có thể thu hẹp dung lượng.

Ví dụ:

~~~bash
java -Xms512m -Xmx1200m -jar service.jar
~~~

Trong ví dụ, heap bắt đầu ở mức 512 MiB và có thể tăng tối đa đến 1.200 MiB. Đây chỉ là cấu hình minh họa; giá trị phù hợp phải dựa trên memory limit, mức sử dụng heap sau GC, allocation rate, GC pause và ngân sách ngoài heap.

### 2.1. Heap used, committed và max

Khi đọc metric JVM, cần phân biệt:

- **Used:** lượng heap đang chứa object tại thời điểm lấy mẫu.
- **Committed:** dung lượng heap JVM đã cam kết có thể sử dụng.
- **Max:** giới hạn heap tối đa, thường tương ứng với `-Xmx` nếu được đặt rõ.

Ví dụ, heap có thể có:

| Đại lượng | Giá trị minh họa |
|---|---:|
| Used | 420 MiB |
| Committed | 768 MiB |
| Max | 1.200 MiB |

Điều này có nghĩa object đang dùng khoảng 420 MiB, JVM đã cam kết 768 MiB và còn khả năng mở rộng đến 1.200 MiB. Các con số này không cho biết chính xác RSS của tiến trình vì heap committed có thể chưa hoàn toàn resident trong RAM, còn tiến trình có thêm nhiều vùng native.

Sau GC, heap used có thể giảm nhưng committed không nhất thiết giảm ngay. GC có thể giữ lại vùng đã commit để tái sử dụng ở lần cấp phát tiếp theo. Do đó, không kết luận memory leak chỉ từ việc committed heap không giảm sau một lần GC.

### 2.2. Xms bằng Xmx hay để JVM co giãn?

Đặt `-Xms` bằng `-Xmx` làm kích thước heap ban đầu bằng trần heap. Cấu hình này có thể giúp mức heap ổn định hơn và giảm nhu cầu mở rộng heap trong lúc tải tăng. Một số workload nhạy với độ trễ có thể hưởng lợi khi heap không phải tăng dần trong giai đoạn xử lý.

Đổi lại, JVM ít có cơ hội bắt đầu với heap nhỏ hơn hoặc thu hẹp theo mức sử dụng. Nếu mỗi replica có memory limit chặt, đặt Xms quá cao có thể làm nhiều instance cùng giữ phần bộ nhớ lớn dù tải thấp. Điều này làm giảm mật độ triển khai và headroom cho native memory.

Không có quy tắc rằng Xms luôn phải bằng Xmx hoặc luôn phải nhỏ hơn Xmx. Hãy chọn dựa trên:

- Mức heap cần thiết ngay sau warm-up.
- Biến động tải và tốc độ tăng heap.
- Mục tiêu latency và hành vi GC.
- Memory limit của container và số replica.
- Khả năng co giãn heap của collector/JVM đang sử dụng.

Với dịch vụ có tải biến động, có thể bắt đầu bằng Xms thấp hơn Xmx rồi quan sát thời gian mở rộng heap và GC. Với dịch vụ có tải ổn định và yêu cầu latency chặt, có thể cân nhắc Xms gần Xmx nếu ngân sách tổng vẫn đủ. Mọi quyết định cần được load test.

## 3. Tính Xmx từ memory limit của container

Giả sử container có memory limit 2 GiB. Không nên đặt Xmx là 2 GiB vì heap không phải vùng duy nhất tiêu thụ memory. Cần ước lượng phần ngoài heap và headroom trước, sau đó mới xác định heap tối đa.

Một cách tính:

\[
\text{Xmx budget}
\le
\text{Container limit}
-
\text{Non-heap/native budget}
-
\text{Headroom}
\]

Ví dụ minh họa với container 2 GiB:

| Khoản ngân sách | Mức dự kiến |
|---|---:|
| Memory limit container | 2.048 MiB |
| Dự trữ non-heap/native đã đo/ước lượng | 500 MiB |
| Headroom cho biến động và khoản chưa quy kết | 348 MiB |
| Heap max mục tiêu | 1.200 MiB |
| **Tổng** | **2.048 MiB** |

Trong ví dụ, có thể bắt đầu thử nghiệm với `-Xmx1200m`. Mức 500 MiB non-heap/native và 348 MiB headroom chỉ là số minh họa; không phải tỷ lệ mặc định cho mọi JVM. Phải đo metaspace, code cache, thread stack, direct buffer, native allocation, agent và memory thực tế của container.

Nếu non-heap/native tăng lên 650 MiB trong tải đỉnh, heap max 1.200 MiB có thể không còn phù hợp. Cần giảm Xmx, giảm nguồn native memory hoặc tăng memory limit sau khi xác định nguyên nhân.

### 3.1. Không lấy heap used làm cơ sở duy nhất

Nếu heap used sau GC chỉ khoảng 400 MiB, điều đó không có nghĩa có thể đặt Xmx bằng 500 MiB. Tải cao có thể tạo nhiều object tạm trước lần GC tiếp theo; allocation burst, request đồng thời và dữ liệu cache có thể làm heap cần lớn hơn đáng kể.

Nên xem:

- Live heap sau GC ở tải bình thường và tải đỉnh.
- Peak heap used giữa các lần GC.
- Allocation rate theo thời gian.
- GC frequency, pause duration và concurrent GC activity.
- Số request/task đồng thời và kích thước payload.
- Heap dump hoặc allocation profile khi có nghi ngờ object bị giữ lâu.

Heap max cần đủ để ứng dụng xử lý peak workload mà không liên tục chạm ngưỡng GC, nhưng vẫn để lại bộ nhớ ngoài heap và headroom cho container.

### 3.2. Tính theo từng replica

Memory limit thường áp dụng cho từng container/replica. Nếu chạy 5 replica, mỗi replica có giới hạn 2 GiB thì tổng ngân sách cụm là 10 GiB, nhưng mỗi JVM vẫn phải tự nằm trong giới hạn 2 GiB của container riêng.

Không lấy tổng memory của cả cụm rồi chia Xmx cho một instance nếu các replica có tải lệch nhau. Một instance nhận nhiều request hơn có thể chạm giới hạn trước. Theo dõi mức sử dụng theo từng replica, phân phối traffic và hành vi autoscaling.

## 4. Lập ngân sách bộ nhớ ngoài heap

Sau khi chọn heap max, hãy dự trù các vùng ngoài heap theo cách ứng dụng thực sự hoạt động.

### 4.1. Metaspace

Metaspace lưu class metadata và sử dụng native memory. Mức sử dụng phụ thuộc số class được nạp, classloader, framework, proxy, dynamic generation và việc triển khai/redeploy trong cùng JVM.

Theo dõi:

- Metaspace used/committed.
- Class count và tốc độ class loading/unloading.
- Classloader còn được tham chiếu sau khi ứng dụng hoặc module được dỡ.
- Xu hướng metaspace qua nhiều chu kỳ deploy hoặc tải tương đương.

Có thể đặt `-XX:MaxMetaspaceSize` để giới hạn mức metaspace:

~~~bash
-XX:MaxMetaspaceSize=256m
~~~

Đây là trần cho metaspace theo cấu hình HotSpot, không phải phần dự trữ tự động. Nếu đặt quá thấp, ứng dụng có thể gặp `OutOfMemoryError: Metaspace` khi cần nạp thêm class. Không dùng giới hạn này để che giấu classloader leak; cần kiểm tra xu hướng class count và vòng đời classloader.

### 4.2. Code cache

JIT compiler biên dịch các method nóng thành mã máy và lưu trong code cache. Khi code cache thiếu chỗ, JVM có thể hạn chế hoặc ngừng một số hoạt động biên dịch, làm hiệu năng giảm.

Theo dõi code cache used/free và trạng thái compiler. Tùy nhu cầu, có thể cấu hình:

~~~bash
-XX:ReservedCodeCacheSize=128m
~~~

Giá trị này chỉ là ví dụ. Chọn dựa trên số method, framework, workload và metric code cache. Không giảm code cache quá thấp chỉ để dành thêm heap nếu ứng dụng phụ thuộc nhiều vào JIT.

### 4.3. Thread stack

Mỗi platform thread thường có stack riêng. Tổng ngân sách stack phụ thuộc số thread và kích thước stack cấu hình:

\[
\text{Thread stack budget}
\approx
\text{Platform thread count}
\times
\text{Stack size per thread}
\]

Ví dụ, 100 platform thread với cấu hình stack 1 MiB tạo ra ngân sách stack danh nghĩa khoảng 100 MiB. Đây là phép ước lượng capacity/reservation; lượng memory thực sự resident và committed có thể khác theo hệ điều hành và cách thread sử dụng stack.

Tùy chọn `-Xss` đặt kích thước stack cho mỗi thread nền tảng trên HotSpot:

~~~bash
-Xss1m
~~~

Giảm Xss có thể giảm ngân sách stack, nhưng stack quá nhỏ có thể gây `StackOverflowError`, đặc biệt với call chain sâu hoặc đệ quy. Tăng Xss làm tăng phần bộ nhớ tiềm năng cho mỗi thread. Hãy đo số thread thực tế, kể cả thread framework, GC, JIT, client và telemetry.

Virtual thread có mô hình stack khác platform thread và không nên nhân số virtual thread với Xss như thể mỗi virtual thread giữ một native stack cố định. Tuy vậy, virtual thread vẫn có thể giữ object, payload, context và tài nguyên trong lúc chờ; số lượng virtual thread lớn không loại bỏ nhu cầu giới hạn concurrency và heap.

### 4.4. Direct buffer

DirectByteBuffer thường cấp phát bộ nhớ ngoài heap để phục vụ I/O hoặc networking. Buffer ngoài heap có thể giảm một số lần copy nhưng vẫn tiêu thụ memory của tiến trình và có vòng đời cần quản lý.

Theo dõi bằng `BufferPoolMXBean`, đặc biệt:

- Count: số buffer.
- Total capacity: tổng dung lượng logic.
- Memory used: bộ nhớ được pool báo cáo đang dùng.

Có thể đặt trần direct memory trên HotSpot:

~~~bash
-XX:MaxDirectMemorySize=256m
~~~

Giá trị này là ví dụ, không phải mặc định khuyến nghị. Cần xác minh thư viện networking, NIO, driver và framework có dùng direct buffer hay không. Một số thư viện quản lý pool hoặc native allocation theo cơ chế riêng, vì vậy `MaxDirectMemorySize` không phải giới hạn cho toàn bộ native memory.

Nếu direct buffer tăng liên tục, kiểm tra buffer pool, thời gian giữ buffer, đường cleanup và cách thư viện release buffer. Không chỉ tăng giới hạn khi chưa hiểu vì sao buffer bị giữ.

### 4.5. JNI, thư viện native và agent

JNI, compression library, cryptography, database driver, networking library và APM agent có thể cấp phát native memory ngoài heap. Một số vùng không được thể hiện đầy đủ trong heap metrics hoặc BufferPoolMXBean.

Nên:

- Kiểm tra tài liệu của thư viện/agent về native memory.
- Theo dõi RSS hoặc container working set.
- Dùng Native Memory Tracking khi JVM hỗ trợ.
- So sánh baseline khi bật/tắt agent trong môi trường thử nghiệm nếu nghi ngờ overhead.
- Kiểm tra vòng đời native handle, buffer, direct memory và callback cleanup.

Không mặc định phần memory chênh lệch giữa RSS và heap là leak. Chênh lệch đó có thể gồm metaspace, code cache, stack, direct buffer, native allocator và page cache. Cần phân loại trước khi kết luận.

## 5. Headroom: phần dự phòng không nên bỏ qua

Headroom là phần memory chưa phân bổ cho heap hoặc một vùng native cụ thể. Nó giúp container chịu được biến động và các khoản cấp phát không thể dự đoán chính xác.

Headroom cần hấp thụ:

- Burst request và payload lớn hơn thông thường.
- Tăng concurrency hoặc số thread tạm thời.
- GC, JIT và cấu trúc runtime tăng theo workload.
- Buffer, native allocation hoặc agent tăng đột biến.
- Khác biệt giữa metric JVM và memory accounting của container.
- Page cache, kernel memory hoặc overhead được tính vào cgroup tùy môi trường.

Không có một tỷ lệ headroom cố định phù hợp với mọi dịch vụ. Hãy xác định từ tải thử, độ biến động, lịch sử peak và mức độ quan trọng của ứng dụng. Dịch vụ có payload lớn hoặc nhiều kết nối đồng thời thường cần dự trữ khác dịch vụ có heap ổn định và ít native I/O.

Một cách thực hành là bắt đầu bằng một headroom đủ rộng, sau đó giảm dần chỉ khi dữ liệu tải đỉnh chứng minh có thể làm vậy. Không dùng headroom làm nơi chứa một khoản native memory chưa được điều tra; hãy đo và phân loại khoản đó.

## 6. Chọn cấu hình heap cố định hoặc theo tỷ lệ container

Có hai cách thường gặp để đặt giới hạn heap.

### 6.1. Kích thước tuyệt đối

~~~bash
-Xms512m -Xmx1200m
~~~

Ưu điểm:

- Dễ đọc và dự đoán cho một cấu hình container cụ thể.
- Dễ so sánh giữa các môi trường nếu memory limit giống nhau.
- Dễ lập ngân sách phần heap và phần ngoài heap.

Hạn chế:

- Khi memory limit thay đổi, cần rà soát lại giá trị.
- Có nguy cơ cấu hình cũ không còn phù hợp sau khi thay đổi replica size.
- Có thể không tối ưu khi dùng chung image cho nhiều profile container.

### 6.2. Dùng phần trăm RAM JVM nhận diện

HotSpot có các tùy chọn ergonomics theo tỷ lệ như:

~~~bash
-XX:InitialRAMPercentage=25
-XX:MaxRAMPercentage=60
~~~

Khi không đặt `-Xms`, `InitialRAMPercentage` tham gia xác định heap ban đầu; khi không đặt `-Xmx`, `MaxRAMPercentage` xác định tỷ lệ heap tối đa trên lượng RAM mà JVM nhận diện là khả dụng cho nó. Giá trị `-Xms` hoặc `-Xmx` được chỉ định trực tiếp sẽ quyết định kích thước tương ứng thay vì phần trăm. Cần kiểm tra phiên bản JDK và container support để xác nhận JVM đang nhận diện đúng memory limit.

Ưu điểm là cấu hình có thể thích ứng khi container size thay đổi. Hạn chế là phần trăm không tự hiểu mọi yêu cầu non-heap riêng của ứng dụng. Nếu direct buffer, thread stack hoặc agent tăng nhiều, tỷ lệ heap vẫn có thể để lại headroom không đủ.

Không cộng đồng thời `-Xmx` và `MaxRAMPercentage` như hai ngân sách độc lập. Khi đặt kích thước heap tuyệt đối, Xmx là trần rõ ràng; khi dùng tỷ lệ, hãy hiểu cách JVM tính RAM khả dụng và kiểm tra giá trị thực tế lúc khởi động.

### 6.3. Xác minh JVM nhận diện container

Container-aware ergonomics phụ thuộc phiên bản JDK, vendor và tùy chọn runtime. Trên các JDK hiện đại, container support thường được bật mặc định, nhưng vẫn phải xác minh trong môi trường triển khai. Một JVM không nhận diện đúng memory limit có thể tính heap theo RAM của host và chọn Xmx quá lớn so với container.

Có thể xem cờ JVM đang dùng:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Tùy JDK, output và cờ khả dụng có thể khác. Kiểm tra log khởi động, `Runtime.getRuntime().maxMemory()`, container limit và metric heap max để xác nhận giá trị thực tế. Không chỉ dựa vào cấu hình YAML hoặc biến môi trường mà chưa kiểm tra tiến trình đang chạy.

## 7. Ví dụ lập ngân sách cho một container

Giả sử một dịch vụ Java chạy trong container có memory limit 2 GiB. Đội vận hành đo workload đại diện và ước lượng:

- Heap cần tối đa khoảng 1.200 MiB ở tải đỉnh.
- Metaspace, code cache, thread stack, direct buffer và native/agent cần khoảng 500 MiB.
- Cần để lại khoảng 348 MiB headroom.

Cấu hình ban đầu có thể là:

~~~bash
java -Xms512m -Xmx1200m -jar service.jar
~~~

Bảng ngân sách:

| Thành phần | Mức ngân sách minh họa | Cách kiểm chứng |
|---|---:|---|
| Heap max | 1.200 MiB | Heap max/committed/used, GC logs |
| Non-heap/native | 500 MiB | Metaspace, code cache, stack, direct buffer, NMT/RSS |
| Headroom | 348 MiB | Container memory peak và cgroup metrics |
| **Tổng** | **2.048 MiB** | Memory usage của container |

Trong tải thử, nếu RSS/container memory peak lên 1.95 GiB và thường xuyên tiến sát limit, headroom 348 MiB trên giấy có thể chưa đủ hoặc khoản non-heap/native đã bị ước lượng thiếu. Hãy xác định nguồn tăng và hiệu chỉnh Xmx hoặc giới hạn thành phần liên quan.

Nếu heap used sau GC chỉ 500 MiB nhưng container memory là 1.8 GiB, cần kiểm tra native memory, direct buffer, thread stack, metaspace, code cache, agent và memory accounting. Không tăng Xmx chỉ vì thấy heap còn dư; việc đó có thể làm giảm headroom và tăng nguy cơ OOMKilled.

## 8. Đo bộ nhớ bằng công cụ JVM

### 8.1. MemoryMXBean và MemoryPoolMXBean

`MemoryMXBean` cung cấp tổng quan heap và non-heap memory mà JVM quản lý. `MemoryPoolMXBean` cho phép xem từng pool như Eden, Survivor, Old Gen, Metaspace hoặc Code Cache tùy collector/JVM.

Ví dụ:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

MemoryUsage heap = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax()
);

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    if (usage == null) {
        continue;
    }
    System.out.printf(
            "%s used=%d committed=%d max=%d%n",
            pool.getName(),
            usage.getUsed(),
            usage.getCommitted(),
            usage.getMax()
    );
}
~~~

`max` có thể là giá trị không xác định (`-1`) với một số pool hoặc JVM. Không giả định mọi pool đều có giới hạn cố định. Tên và cách chia memory pool phụ thuộc collector và phiên bản JVM.

### 8.2. BufferPoolMXBean

`BufferPoolMXBean` giúp theo dõi các buffer pool, thường có pool `direct` và `mapped`:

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
            pool.getMemoryUsed()
    );
}
~~~

Các giá trị này hữu ích để thấy xu hướng direct/mapped buffer, nhưng không bao phủ mọi native allocation của tiến trình.

### 8.3. Native Memory Tracking

Native Memory Tracking (NMT) của HotSpot có thể phân loại một phần native memory theo nhóm như Java Heap, Class, Thread, Code, GC, Compiler và Internal. NMT cần được bật khi khởi động JVM:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể truy vấn:

~~~bash
jcmd <pid> VM.native_memory summary
~~~

Hoặc dùng chế độ detail khi cần thông tin sâu hơn, tùy chi phí và môi trường:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

NMT có overhead và không theo dõi mọi cấp phát của mọi thư viện native hoặc kernel. Hãy dùng nó để phân loại phần JVM biết được, sau đó đối chiếu với RSS/container metrics. Không coi tổng NMT là phép đo tuyệt đối của toàn bộ memory được container tính.

### 8.4. GC logs

GC log cho biết hoạt động thu gom, heap trước/sau GC, thời gian pause và các sự kiện liên quan. Với JDK hiện đại, unified logging thường được cấu hình bằng:

~~~bash
-Xlog:gc*,safepoint:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

Cú pháp và khả năng unified logging phụ thuộc phiên bản JDK; JDK 8 dùng các cờ GC logging khác. Log cần có timestamp để đối chiếu với request latency, CPU, container memory và sự kiện OOM.

Không bật log chi tiết mà không quản lý dung lượng file. Cấu hình rotation hoặc chuyển log theo cơ chế của môi trường triển khai để tránh tạo thêm áp lực disk.

## 9. Đọc tín hiệu GC và heap để điều chỉnh Xms/Xmx

Các số liệu cần được xem cùng nhau:

| Dấu hiệu | Ý nghĩa có thể có | Hướng xử lý |
|---|---|---|
| Heap used tăng nhưng giảm tốt sau GC | Allocation tăng theo tải, GC vẫn thu hồi được | Theo dõi allocation rate và pause; chưa đủ kết luận leak |
| Live heap sau GC tăng liên tục dưới tải tương đương | Object bị giữ lâu, cache/queue tăng hoặc leak | Heap dump, dominator tree, retained references |
| Heap thường xuyên tiến sát Xmx và GC dày | Heap budget thấp, allocation cao hoặc object sống lâu | Profiling, giới hạn payload/concurrency, xem lại Xmx theo container |
| GC pause tăng dù heap còn headroom | Collector, object promotion, allocation pattern hoặc CPU pressure | Xem GC log/JFR và CPU throttling |
| RSS tăng nhưng heap ổn định | Native/direct buffer, stack, metaspace, code cache hoặc agent | NMT, BufferPoolMXBean, thread count và native library |
| Metaspace tăng theo class count | Class loading tăng hoặc classloader giữ metadata | Kiểm tra classloader và dynamic class generation |
| Direct memory tăng cùng số connection | Buffer networking hoặc pool bị giữ | Kiểm tra buffer pool, connection lifecycle và giới hạn direct memory |
| OOMKilled khi heap chưa chạm Xmx | Tổng container memory vượt limit | Đối chiếu RSS/cgroup, native memory và headroom |

### 9.1. Khi nào tăng Xmx?

Tăng Xmx có thể hợp lý khi:

- Live heap sau GC và peak heap cho thấy workload hợp lệ cần nhiều heap hơn.
- Container còn headroom đã được xác minh.
- Non-heap/native memory đã được đo và không có xu hướng bất thường.
- GC logs cho thấy áp lực heap thực sự, không phải chủ yếu do CPU throttling hoặc I/O.

Tăng Xmx không giải quyết được memory leak. Nếu object tiếp tục được giữ tham chiếu, heap lớn hơn chỉ trì hoãn thời điểm cạn bộ nhớ và có thể làm full GC nặng hơn.

### 9.2. Khi nào giảm Xmx?

Giảm Xmx có thể phù hợp nếu heap max chiếm quá nhiều memory container trong khi live heap và peak workload có headroom lớn. Nhưng phải thử tải để bảo đảm GC không trở nên quá thường xuyên hoặc pause vượt SLA.

Không giảm Xmx chỉ vì heap used trung bình thấp. Cần xem peak allocation, live set, concurrency, batch và tải đỉnh.

### 9.3. Khi nào điều chỉnh Xms?

Nếu heap mở rộng thường xuyên trong giai đoạn tải tăng và gây biến động latency, có thể tăng Xms gần mức heap cần thiết sau warm-up. Nếu container cần tiết kiệm memory khi tải thấp, có thể giữ Xms thấp hơn Xmx để JVM có khoảng co giãn.

Xms không thay thế giới hạn concurrency hoặc giới hạn payload. Nếu một request giữ object graph quá lớn, tăng heap ban đầu chỉ cho phép vấn đề tồn tại lâu hơn.

## 10. Dự phòng ngoài heap gắn với thread, connection và buffer

Ngân sách non-heap không chỉ là một tỷ lệ phần trăm cố định. Nó cần liên hệ với cấu hình runtime:

- **Thread:** tăng số worker làm tăng stack và object context; giới hạn executor và thread count.
- **Connection:** nhiều kết nối có thể tạo socket buffer, direct buffer và object quản lý; đặt pool max và timeout.
- **Network buffer:** kiểm soát direct memory, buffer pool và thời gian giữ buffer.
- **Cache:** cache thường nằm trên heap hoặc off-heap; đặt maximum size/weight và eviction.
- **Telemetry:** agent có thể giữ buffer, queue và native allocation; giới hạn queue xuất dữ liệu và sampling.
- **GC/JIT:** chi phí phụ thuộc heap size, collector, workload và số thread; kiểm tra bằng GC log/JFR.

Một thay đổi ở một vùng có thể làm tăng vùng khác. Ví dụ tăng worker có thể làm giảm queue wait nhưng tăng stack, in-flight payload, connection và direct buffer. Vì vậy, khi tăng concurrency phải kiểm tra tổng bộ nhớ và container peak.

## 11. Kiểm tra khi chạy trong container

Container có memory limit và có thể bị kernel kết thúc khi memory accounting vượt ngưỡng. JVM metrics không phải lúc nào cũng khớp với memory usage mà container runtime báo cáo.

Nên theo dõi:

- Container memory current/working set và memory limit.
- RSS của tiến trình và xu hướng theo thời gian.
- Heap used, committed, max và live heap sau GC.
- Metaspace, code cache và direct buffer.
- Thread count và stack configuration.
- NMT summary nếu được bật.
- OOM events, restart count và exit reason.

Nếu container có nhiều tiến trình, sidecar hoặc agent ngoài JVM, memory limit là ngân sách chung của tất cả thành phần trong container. Cần cộng chúng vào kế hoạch hoặc tách container nếu yêu cầu cô lập.

Khi JVM chạy trong Kubernetes hoặc một môi trường container khác, xác minh memory request và memory limit được đặt đúng. Request ảnh hưởng đến scheduling; limit là trần memory mà container được phép sử dụng. Không nhầm hai giá trị này.

## 12. Quy trình chọn và xác minh Xms/Xmx

Có thể áp dụng quy trình sau cho mỗi profile triển khai:

1. **Xác định memory limit:** lấy giá trị container thực tế, tính theo từng replica và kiểm tra có sidecar/process khác cùng chịu limit hay không.
2. **Đo baseline:** thu thập heap used/committed/max, RSS, metaspace, code cache, direct buffer, thread count và GC logs ở tải bình thường.
3. **Chạy workload đại diện:** warm-up JVM, sau đó chạy tải mục tiêu, tải đỉnh, batch và request có payload lớn.
4. **Đo live set và allocation:** xem heap sau GC, peak usage, allocation rate và object bị giữ lâu.
5. **Lập ngân sách non-heap:** ước lượng thread stack, metaspace, code cache, direct buffer, native libraries, GC/JIT và telemetry.
6. **Chọn headroom:** dành phần dự phòng cho burst và sai số đo; không phân bổ hết memory limit.
7. **Chọn Xmx:** lấy phần còn lại sau non-heap/native và headroom, sau đó thử nghiệm để bảo đảm GC và latency đạt mục tiêu.
8. **Chọn Xms:** cân bằng thời gian mở rộng heap, latency và footprint khi tải thấp.
9. **Xác minh JVM/container:** kiểm tra cờ đang chạy, heap max thực tế, container memory và NMT/GC logs.
10. **Thử quá tải:** tăng concurrency, payload, direct buffer và số thread trong môi trường thử nghiệm để xác nhận vẫn còn headroom và không bị OOMKilled.
11. **Ghi cấu hình theo môi trường:** lưu lại Xms/Xmx, memory limit, JDK, collector, agent và kết quả benchmark để có thể tái lập.

Sau mỗi thay đổi JDK, GC, thư viện networking, APM agent, số worker hoặc memory limit, cần đánh giá lại ngân sách. Các thành phần ngoài heap có thể thay đổi dù code nghiệp vụ không đổi.

## 13. Những sai lầm thường gặp

1. **Đặt Xmx bằng memory limit:** không còn chỗ cho metaspace, stack, direct buffer, native và headroom.
2. **Coi Xms là bộ nhớ ứng dụng đang dùng:** Xms là kích thước heap ban đầu; used, committed và RSS là các đại lượng khác nhau.
3. **Đánh đồng heap committed với RSS:** memory accounting của JVM và container có phạm vi khác nhau.
4. **Tăng Xmx để chữa memory leak:** object bị giữ vẫn còn sống và cuối cùng có thể làm heap đầy.
5. **Giảm Xmx theo heap used trung bình:** bỏ qua peak allocation, live set và tải đỉnh.
6. **Đặt Xms bằng Xmx mà không tính footprint:** có thể làm giảm khả năng co giãn và headroom của container.
7. **Bỏ qua thread stack:** số thread lớn có thể tiêu thụ native memory đáng kể.
8. **Coi MaxDirectMemorySize là trần cho mọi native memory:** JNI và thư viện native có thể cấp phát ngoài phạm vi đó.
9. **Đặt MaxMetaspaceSize quá thấp:** gây OutOfMemoryError: Metaspace khi ứng dụng nạp class.
10. **Dùng MaxRAMPercentage mà không xác minh container support:** JVM có thể tính RAM khả dụng khác với dự kiến.
11. **Không tính sidecar/agent:** memory limit của container có thể được chia sẻ với tiến trình khác.
12. **Không giữ headroom:** biến động nhỏ cũng có thể khiến container chạm limit và bị OOMKilled.

## 14. Tiêu chí hoàn thành

Một cấu hình heap và ngân sách bộ nhớ đáng tin cậy cần đáp ứng:

- Xms và Xmx được hiểu đúng và có giá trị phù hợp với workload.
- Xmx nhỏ hơn memory limit đủ để dự trữ cho non-heap/native và headroom.
- Heap used, committed, max và RSS được phân biệt trong dashboard.
- Metaspace, code cache, thread stack và direct buffer có số liệu theo dõi.
- Native allocation, agent và sidecar được tính trong ngân sách container.
- Headroom được xác định từ tải đỉnh và biến động, không chỉ chọn theo cảm tính.
- Container-aware ergonomics và giá trị heap thực tế được xác minh trên JDK đang chạy.
- GC logs, NMT và JVM metrics đủ để điều tra khi RSS tăng hoặc GC bất thường.
- Load test kết hợp xác nhận không OOMKilled, GC pause và latency nằm trong mục tiêu.
- Cấu hình được đánh giá lại khi thay đổi JDK, collector, thư viện, agent hoặc container size.

`-Xms` và `-Xmx` là hai nút điều khiển quan trọng của Java heap, nhưng chỉ giải quyết một phần ngân sách runtime. Khi tính thêm metaspace, code cache, thread stack, direct buffer, native memory và headroom, đồng thời xác minh số liệu JVM với container, nhóm vận hành có thể chọn heap size phù hợp mà vẫn giữ đủ bộ nhớ cho các hoạt động ngoài heap và tránh sự cố OOM ở cấp tiến trình/container.
