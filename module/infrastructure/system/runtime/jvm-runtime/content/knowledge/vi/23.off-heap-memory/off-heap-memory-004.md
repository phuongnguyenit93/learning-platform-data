# Reserved, committed, resident và số liệu RSS của hệ điều hành

Khi vận hành một ứng dụng Java, dashboard có thể hiển thị heap used chỉ vài gigabyte nhưng RSS của process lại cao gấp nhiều lần. Một trường hợp khác, heap used giảm mạnh sau GC nhưng RSS gần như không đổi. Những quan sát này không nhất thiết mâu thuẫn: chúng đo các khía cạnh khác nhau của bộ nhớ.

Để hiểu đúng, cần phân biệt bốn khái niệm:

- **Reserved:** JVM hoặc một thành phần runtime đã giữ một vùng địa chỉ ảo để có thể sử dụng về sau.
- **Committed:** một phần vùng đã reserve được JVM hoặc subsystem đánh dấu là sẵn sàng cho mục đích sử dụng theo mô hình quản lý của nó.
- **Resident:** các trang bộ nhớ hiện đang có mặt trong RAM vật lý.
- **RSS (Resident Set Size):** tổng kích thước các trang resident được ánh xạ vào không gian địa chỉ của một process theo cách hệ điều hành báo cáo.

Các khái niệm này có liên quan nhưng không thể thay thế nhau. Reserved không có nghĩa đã chiếm cùng lượng RAM vật lý. Committed không bảo đảm toàn bộ trang đã resident. RSS cũng không chỉ chứa Java heap: nó có thể bao gồm metaspace, code cache, thread stack, direct buffer, native allocation, memory-mapped file và các trang thư viện.

Bài học thuộc chương **Bộ nhớ ngoài heap** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt virtual address space, reserved, committed, resident và RSS.
- Hiểu vì sao heap used, heap committed và process RSS có thể khác nhau.
- Nhận diện những vùng ngoài heap góp phần vào RSS.
- Đọc các số liệu JMX MemoryUsage và BufferPoolMXBean.
- Bật và diễn giải Native Memory Tracking (NMT).
- Đối chiếu NMT với số liệu /proc, smaps và cgroup trên Linux.
- Phân biệt RSS, PSS, private memory và shared memory.
- Hiểu vì sao GC không nhất thiết làm RSS giảm ngay.
- Điều tra trường hợp RSS tăng nhưng Java heap ổn định.
- Lập budget bộ nhớ cho JVM trong container và thiết kế quy trình chẩn đoán.

## 1. Bộ nhớ process bắt đầu từ không gian địa chỉ ảo

Mỗi process có một không gian địa chỉ ảo riêng. Địa chỉ mà JVM sử dụng trong code không nhất thiết tương ứng trực tiếp với một vị trí RAM vật lý cố định.

Hệ điều hành và phần cứng bộ nhớ ảo ánh xạ địa chỉ ảo sang trang vật lý hoặc trạng thái backing khác. Việc ánh xạ có thể được tạo khi process khởi động, khi cấp phát, hoặc khi process lần đầu truy cập một trang.

~~~text
Process virtual address space
+--------------------------------------+
| Reserved range for Java heap         |
| Reserved range for metaspace         |
| Code cache                           |
| Thread stack mappings                |
| Direct/native allocations            |
| Shared libraries and mapped files    |
+--------------------------------------+
                 |
                 v
        OS virtual memory mappings
                 |
                 v
       Physical pages / file-backed pages
                 |
                 v
              RAM
~~~

Sơ đồ là mô hình khái niệm. Layout thực tế phụ thuộc OS, architecture, JVM build, allocator và cấu hình.

### Vì sao cần virtual address space?

JVM có thể cần một vùng địa chỉ liên tục đủ lớn cho heap hoặc một vùng có thể mở rộng. Reserve vùng địa chỉ trước giúp runtime quản lý không gian và bảo đảm các địa chỉ nằm trong một phạm vi dự kiến.

Một vùng địa chỉ đã reserve có thể chưa có trang vật lý tương ứng. Khi ứng dụng truy cập trang, hệ điều hành mới có thể cấp backing page hoặc đưa page vào RAM theo cơ chế demand paging.

### Virtual size không phải RAM đang dùng

Trên Linux, VmSize trong /proc/<pid>/status phản ánh kích thước không gian địa chỉ ảo được ánh xạ/ghi nhận cho process. Nó có thể lớn hơn nhiều so với RSS.

Một JVM reserve heap lớn có thể có virtual size rất cao dù chỉ một phần heap đã commit hoặc resident. Vì vậy, không dùng VmSize như số RAM vật lý mà process đang tiêu thụ.

## 2. Reserved: giữ chỗ trong không gian địa chỉ

**Reserved memory** là vùng địa chỉ ảo mà JVM hoặc subsystem đã dành riêng để sử dụng. Việc reserve chủ yếu nói về phạm vi địa chỉ, không phải lượng dữ liệu thực tế đang nằm trong RAM.

Ví dụ, JVM được khởi động với heap tối đa 8 GiB. Tùy collector và cách triển khai, JVM có thể reserve một vùng địa chỉ ảo đủ lớn cho heap ngay từ đầu, dù heap hiện tại mới dùng một phần nhỏ.

~~~text
Reserved heap address range: 8 GiB
+--------------------------------------------------+
|                                                  |
|                                                  |
+--------------------------------------------------+

Only part of the range is currently committed.
Only touched pages may be resident in RAM.
~~~

### Reserved có thể lớn hơn committed

Một vùng đã reserve có thể chưa được commit toàn bộ. JVM giữ chỗ để sau này mở rộng mà không phải tìm một vùng địa chỉ khác hoặc thay đổi layout.

### Reserved không phải cam kết về RAM vật lý

Không nên đọc số Reserved trong NMT và kết luận process đang chiếm lượng RAM tương đương. Nó mô tả vùng địa chỉ mà JVM quản lý. Việc OS cấp physical pages còn phụ thuộc commit, page fault, memory mapping, overcommit policy và cách runtime sử dụng vùng đó.

### Reserved của native subsystem

Không chỉ heap mới có vùng reserved. Code cache, metaspace hoặc một số vùng nội bộ của JVM cũng có thể reserve virtual address ranges. Cách hiển thị phụ thuộc phiên bản HotSpot và NMT detail.

## 3. Committed: vùng đã sẵn sàng cho JVM sử dụng

**Committed memory** trong báo cáo JVM thường là phần bộ nhớ đã được subsystem đưa vào trạng thái có thể sử dụng cho mục đích của nó. Với Java heap, đây là phần heap JVM đã commit để cấp phát object.

Ví dụ minh họa:

~~~text
Maximum / reserved heap: 8 GiB
Committed heap:           4 GiB
Used heap:                2.5 GiB
Resident heap pages:      2.1 GiB
~~~

Các số liệu trên chỉ minh họa quan hệ có thể gặp; không phải công thức bắt buộc giữa các đại lượng.

### Committed không đồng nghĩa resident

Committed cho biết JVM đã mở rộng vùng có thể sử dụng theo cơ chế quản lý của runtime. Một số trang trong vùng đó có thể chưa được chạm tới, có thể đã bị reclaim hoặc swap tùy OS, hoặc có thể không hiện thành resident ở thời điểm đo.

Trên Linux, committed của JVM không phải một thuật ngữ đồng nhất với toàn bộ khái niệm commit accounting của kernel. NMT committed là cách HotSpot phân loại vùng bộ nhớ mà JVM đã commit cho subsystem. Hãy đọc nó trong ngữ cảnh NMT/JVM.

### Committed không đồng nghĩa used

Heap committed có thể lớn hơn heap used. Phần chênh là headroom hiện có trong vùng heap committed để JVM tiếp tục cấp phát object trước khi cần mở rộng heap hoặc chạy GC.

### Committed có thể thay đổi theo thời gian

JVM có thể commit thêm heap khi cần. Một số collector/runtime có thể uncommit một phần vùng heap khi điều kiện cho phép. Hành vi này phụ thuộc collector, JDK, flags và trạng thái workload.

## 4. Resident và RSS là gì?

**Resident memory** là các trang hiện đang có mặt trong RAM vật lý. **RSS** là tổng kích thước trang resident được tính cho process theo quy tắc của OS.

RSS thường bao gồm:

- Trang Java heap đã được chạm tới và đang resident.
- Metaspace và compressed class space pages.
- JIT code cache.
- Platform thread stacks đã commit/chạm tới.
- Direct byte buffers và native allocations.
- Các mapping của thư viện native.
- Memory-mapped files và file-backed pages.
- Các vùng shared mapping được tính theo quy tắc RSS của OS.

### RSS không phải Java heap

Một process JVM có thể có RSS lớn dù heap used thấp vì memory ngoài heap đang chiếm nhiều trang resident.

Ngược lại, heap used cao không bảo đảm toàn bộ heap used được phản ánh một-một vào RSS tại thời điểm đo, vì page residency, swap và cách OS thống kê mapping có thể khác.

### RSS là snapshot theo thời điểm

RSS thay đổi khi:

- Ứng dụng chạm tới trang mới.
- Allocator yêu cầu thêm memory.
- GC giải phóng object nhưng JVM giữ lại vùng committed.
- OS reclaim hoặc swap trang.
- File mapping được đọc.
- Thread được tạo hoặc kết thúc.
- Native library cấp phát hoặc giải phóng bộ nhớ.

Vì vậy, hãy xem RSS theo chuỗi thời gian cùng workload và các metric JVM, không kết luận từ một snapshot.

## 5. So sánh Reserved, Committed, Used và RSS

Các từ này thường xuất hiện gần nhau nhưng thuộc những góc nhìn khác nhau.

| Số liệu | Nguồn/ý nghĩa | Trả lời câu hỏi |
|---|---|---|
| Reserved | Virtual address range JVM đã giữ | Runtime đã giữ phạm vi địa chỉ nào? |
| Committed | Vùng JVM/subsystem đã đưa vào trạng thái sử dụng | JVM đã chuẩn bị bao nhiêu bộ nhớ cho subsystem? |
| Used | Dữ liệu/object đang được subsystem sử dụng theo metric của nó | Bao nhiêu dung lượng đang được sử dụng? |
| Resident | Trang hiện đang ở RAM | Trang nào đang nằm trong RAM lúc đo? |
| RSS | Tổng resident pages của process theo OS | Process đang có bao nhiêu trang resident được tính vào RSS? |
| PSS | Shared pages được chia theo tỷ lệ giữa các process | Phần resident quy đổi của process là bao nhiêu? |
| Virtual size | Không gian địa chỉ ảo của process | Process có bao nhiêu vùng địa chỉ được ánh xạ/ghi nhận? |

### Không cộng các cột tùy tiện

NMT, JMX và OS có phạm vi đo khác nhau. Một số category có thể được phân cấp hoặc biểu diễn theo cách không tương đương với mapping OS. Không cộng tất cả Reserved, Committed, heap used và RSS thành một tổng memory duy nhất.

Hãy xác định nguồn, định nghĩa, đơn vị và phạm vi trước khi đưa metric lên dashboard.

## 6. Heap used, heap committed và process RSS

JMX MemoryUsage của một heap memory pool thường cung cấp:

- **init:** dung lượng ban đầu mà JVM yêu cầu hoặc sử dụng cho pool, nếu xác định được.
- **used:** lượng bộ nhớ hiện đang được sử dụng trong pool theo định nghĩa của JVM.
- **committed:** dung lượng mà JVM bảo đảm có thể sử dụng cho pool.
- **max:** giới hạn tối đa nếu xác định được; có thể là -1 nếu không xác định.

Các giá trị này mô tả memory pool, không phải toàn bộ RSS process.

### Ví dụ đọc số liệu

Giả sử dashboard ghi:

| Metric | Giá trị minh họa |
|---|---:|
| Heap used | 2.4 GiB |
| Heap committed | 4.0 GiB |
| Heap max | 8.0 GiB |
| Process RSS | 6.2 GiB |

Không thể kết luận 1.8 GiB chênh giữa RSS và heap committed là một loại memory cụ thể. RSS có thể bao gồm metaspace, code cache, thread stacks, direct buffers, native allocator, mapped files và shared libraries; một số trang heap resident cũng không nhất thiết bằng heap committed.

### Heap sau GC

Sau GC, heap used có thể giảm nhưng heap committed không giảm. JVM có thể giữ heap committed để phục vụ allocation tiếp theo, tránh phải xin lại memory từ OS.

RSS có thể giữ nguyên vì các trang vẫn resident, allocator giữ lại arenas, hoặc các vùng ngoài heap không thay đổi.

## 7. Những vùng ngoài heap góp phần vào RSS

Một JVM process sử dụng nhiều loại bộ nhớ ngoài object heap.

| Thành phần | Công dụng | Nguồn quan sát |
|---|---|---|
| Metaspace | Class metadata | JMX memory pools, NMT |
| Compressed class space | Class metadata pointers/space trong cấu hình hỗ trợ | JMX/NMT |
| Code cache | JIT compiled code và runtime stubs | Code cache metrics, NMT |
| Thread stacks | Stack cho platform/native threads | Thread count, NMT, OS mappings |
| Direct buffers | Buffer nằm ngoài Java heap | BufferPoolMXBean, NMT nếu được theo dõi |
| JNI/native allocations | Bộ nhớ do native code yêu cầu | NMT một phần, OS tools |
| Memory-mapped files | Ánh xạ file vào không gian địa chỉ | smaps, pmap, application metrics |
| GC/JIT structures | Metadata và cấu trúc nội bộ JVM | NMT |
| Shared libraries | Code/data của thư viện được map | OS mapping tools |

### Metaspace

Metaspace lưu class metadata ngoài Java heap. Class loader bị giữ lại hoặc ứng dụng liên tục tạo class có thể làm Metaspace tăng. RSS có thể tăng cùng với các trang metaspace đã được chạm tới.

### Code cache

JIT compiler lưu machine code trong code cache. Ứng dụng có nhiều hot method hoặc code cache sizing khác có thể làm committed/resident code cache thay đổi.

### Thread stacks

Mỗi platform thread thường cần native stack. Số thread tăng có thể làm reserved/committed/resident memory tăng. Không lấy Xss nhân số thread rồi coi đó là RSS chính xác: stack có thể được reserve theo kích thước cấu hình nhưng chỉ một phần trang được chạm tới, và OS/JVM có cách quản lý khác nhau.

### Direct buffers

DirectByteBuffer giữ metadata object trên heap nhưng backing memory nằm ngoài heap. Heap histogram có thể chỉ cho thấy wrapper object, không cho thấy đầy đủ dung lượng native backing store.

### Memory-mapped files

MappedByteBuffer hoặc mapping native có thể làm virtual size và RSS thay đổi khi các trang file được truy cập. File-backed pages có thể được tính vào RSS; một phần cũng có thể được chia sẻ với process khác.

## 8. BufferPoolMXBean: theo dõi direct và mapped buffers

Java cung cấp BufferPoolMXBean để quan sát các buffer pool như direct và mapped khi JVM implementation hỗ trợ.

Các thuộc tính thường gặp:

- **name:** tên buffer pool.
- **count:** số buffer đang được quản lý.
- **totalCapacity:** tổng capacity của các buffer trong pool.
- **memoryUsed:** ước tính bộ nhớ được pool sử dụng.

### Capacity không nhất thiết bằng memoryUsed

Capacity là tổng dung lượng buffer mà ứng dụng có thể truy cập. MemoryUsed là lượng memory được pool báo cáo là đã dùng. Hai giá trị có thể khác vì alignment, allocation granularity và cách implementation quản lý backing memory.

### Ví dụ đọc pool

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s count=%d capacity=%d used=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed()
    );
}
~~~

Đây là ví dụ quan sát metric, không phải công cụ giải phóng buffer.

### Direct memory limit

Tùy JDK, direct buffer allocation có thể chịu giới hạn liên quan tới MaxDirectMemorySize và chính sách của runtime. Giới hạn này không phải tổng giới hạn cho mọi native allocation trong process. JNI library, thread stacks, metaspace và memory mapping có thể tiêu thụ native memory ngoài giới hạn direct buffer đó.

### Lifecycle của direct buffer

Backing memory được quản lý theo lifecycle của direct buffer và cơ chế cleanup của implementation. Không nên giữ buffer lâu hơn cần thiết hoặc tạo allocation không giới hạn. Cleaner/GC có thể tham gia giải phóng trong một số implementation, nên áp lực direct memory có thể xuất hiện trước khi cleanup hoàn tất.

## 9. NMT: Native Memory Tracking

Native Memory Tracking là tính năng của HotSpot giúp theo dõi một phần native memory allocation do JVM quản lý. Nó phân loại bộ nhớ theo nhóm như Java heap, class, thread, code, GC, compiler, internal và một số category khác.

NMT hữu ích khi cần hiểu vì sao native memory JVM tăng dù Java heap không tăng tương ứng.

### Bật NMT khi JVM khởi động

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Hoặc mức chi tiết hơn:

~~~bash
-XX:NativeMemoryTracking=detail
~~~

NMT cần được bật khi JVM khởi động; không thể bật đầy đủ cho một process đã chạy nếu nó không được khởi tạo với tùy chọn phù hợp.

### Xem summary

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

### Tạo baseline và xem delta

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Có thể dùng detail.diff khi cần truy vết sâu hơn và JDK hỗ trợ. Chi tiết output và cú pháp cần kiểm tra theo phiên bản JDK.

### Đọc Reserved và Committed trong NMT

Một category có thể hiển thị Reserved và Committed:

- Reserved mô tả vùng địa chỉ ảo category đã giữ.
- Committed mô tả phần category đã commit theo cách HotSpot theo dõi.
- Các con số này không phải RSS.
- Category total và subcategory có quan hệ phân cấp; tránh cộng trùng.

### Giới hạn của NMT

NMT theo dõi các allocation mà HotSpot biết và instrument. Nó không bảo đảm bao phủ mọi allocation của thư viện native bên thứ ba, custom allocator, driver hoặc memory mapping do ứng dụng/native code tạo. NMT cũng có overhead; mức overhead tùy chế độ và workload.

Do đó, NMT cần được đối chiếu với OS metrics thay vì dùng như một bản sao chính xác của RSS.

## 10. Đọc RSS trên Linux qua /proc

Trên Linux, một số thông tin process có thể đọc từ /proc.

~~~bash
cat /proc/<pid>/status
~~~

Các trường đáng chú ý:

- **VmSize:** virtual memory size.
- **VmRSS:** resident set size.
- **RssAnon:** resident anonymous memory.
- **RssFile:** resident file-backed memory.
- **RssShmem:** resident shared memory.

Các trường và cách tính có thể thay đổi theo kernel version; /proc/status cung cấp snapshot thuận tiện nhưng một số giá trị là ước tính.

### smaps và smaps_rollup

~~~bash
cat /proc/<pid>/smaps_rollup
~~~

smaps_rollup tổng hợp thông tin mapping, thường gồm RSS, PSS, shared/private clean/dirty và swap. File /proc/<pid>/smaps cung cấp chi tiết từng mapping nhưng lớn hơn.

### pmap

~~~bash
pmap -x <pid>
~~~

pmap có thể giúp nhận diện mapping lớn, shared library, anonymous mapping và file-backed mapping. Output phụ thuộc distro/tool version.

### Không đọc /proc bằng quyền không phù hợp

Process có thể bị giới hạn khả năng đọc thông tin của process khác bởi user permission, ptrace policy hoặc container namespace. Hãy chạy công cụ trong đúng host/container context và với quyền tối thiểu cần thiết.

## 11. RSS, PSS, USS và shared pages

RSS có một hạn chế quan trọng: trang shared có thể được tính đầy đủ vào RSS của từng process đang map trang đó. Nếu cộng RSS của nhiều process, có thể đếm trùng shared pages.

### PSS

Proportional Set Size chia chi phí của shared pages theo số process cùng chia sẻ mapping. PSS thường hữu ích hơn khi muốn phân bổ memory footprint giữa nhiều process.

### USS / Private memory

USS thường được dùng để mô tả phần memory private của process, tức vùng không được chia sẻ với process khác theo cách đo của công cụ. Thuật ngữ và cách tổng hợp phụ thuộc tool.

| Metric | Ý nghĩa khái quát | Lưu ý |
|---|---|---|
| RSS | Tổng resident pages được map vào process | Shared pages thường được tính đầy đủ |
| PSS | Chia phần shared pages theo tỷ lệ | Hữu ích khi phân bổ giữa nhiều process |
| USS | Phần resident/private riêng của process | Định nghĩa tùy công cụ |
| Private Dirty | Trang private đã bị ghi và cần backing riêng | Có thể là anonymous memory |
| Shared Clean | Trang shared không dirty | Thường có thể được chia sẻ/reclaim tùy mapping |
| Swap | Trang process đã swap ra ngoài RAM | Không nằm trong RSS hiện tại |

### Khi nào dùng PSS?

Khi nhiều JVM hoặc process dùng chung thư viện và file mapping, PSS giúp tránh quy toàn bộ shared page cho từng process. Nhưng nếu cần biết memory limit của container, vẫn phải xem cgroup accounting vì cgroup có thể tính cả file cache và kernel memory.

## 12. Cgroup memory và container limit

Trong container, memory limit thường được áp dụng ở cấp cgroup. RSS của một process không phải lúc nào cũng bằng lượng memory bị tính vào cgroup.

Cgroup accounting có thể bao gồm:

- Anonymous memory của process.
- File-backed pages và page cache được charge vào cgroup.
- Shared memory/tmpfs.
- Một số loại kernel memory và cấu trúc liên quan.
- Các process khác cùng nằm trong cgroup.

### Cgroup v2

Các file thường dùng:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
~~~

- memory.current: mức sử dụng hiện tại của cgroup.
- memory.max: giới hạn cgroup, hoặc giá trị max nếu không đặt giới hạn hữu hạn.
- memory.stat: phân rã một số loại memory.
- memory.events: số lần xảy ra sự kiện như high/max/oom/oom_kill.
- memory.pressure: thông tin pressure stall nếu kernel hỗ trợ.

Đường dẫn có thể khác khi process nằm trong nested cgroup hoặc container runtime dùng hierarchy riêng. Xác định cgroup path thực tế trước khi đọc.

### Cgroup v1

Cgroup v1 dùng các file và controller khác, ví dụ memory.usage_in_bytes, memory.limit_in_bytes và memory.stat. Không áp dụng cú pháp v2 cho môi trường v1.

### Vì sao container memory cao hơn process RSS?

Có thể có nhiều process trong cùng cgroup, file cache, tmpfs hoặc kernel memory được tính vào cgroup. Hãy so sánh đúng phạm vi: process với process, cgroup với cgroup.

### OOM kill

Container có thể bị OOM-killed khi cgroup vượt giới hạn hoặc host gặp memory pressure theo policy. JVM có thể không ném Java OutOfMemoryError và không có heap dump. Kiểm tra memory.events, container termination reason và kernel/runtime logs.

## 13. Windows: Working Set và Private Bytes

Trên Windows, các tên metric khác Linux:

- **Working Set:** các trang hiện đang resident trong RAM của process, bao gồm cả trang shared.
- **Private Bytes:** virtual memory được commit riêng cho process theo cách Windows báo cáo.
- **Virtual Size:** vùng địa chỉ ảo của process.

Working Set gần với khái niệm resident footprint nhưng không phải bản sao hoàn hảo của RSS Linux. Private Bytes cũng không đồng nghĩa Java heap committed.

Có thể quan sát qua Task Manager, Resource Monitor, Performance Monitor hoặc công cụ như VMMap. Hãy đọc định nghĩa metric trong đúng công cụ/version.

### Vì sao Working Set giảm?

Windows có thể trim working set khi memory pressure tăng. Một process có thể vẫn giữ committed virtual memory nhưng working set giảm vì các trang bị loại khỏi resident set. Khi truy cập lại, page fault có thể đưa trang trở lại RAM.

### Đối chiếu JVM với OS

JMX/NMT mô tả JVM/subsystem; Working Set/Private Bytes mô tả process theo Windows memory manager. Dùng cả hai để xác định vùng bộ nhớ nào đang tăng, thay vì so hai con số như thể cùng một đơn vị khái niệm.

## 14. Vì sao GC giảm heap used nhưng RSS không giảm?

GC thu hồi object không còn reachable trong Java heap. Điều đó không đồng nghĩa JVM lập tức trả các trang heap về OS.

Có một số lý do:

- Heap committed vẫn được giữ để tái sử dụng.
- Trang vẫn resident dù object đã bị thu hồi.
- Collector chỉ uncommit vùng heap trong một số điều kiện.
- Native memory ngoài heap không thay đổi.
- Thread stacks, code cache, metaspace hoặc direct buffers vẫn còn.
- Native allocator giữ lại arenas để phục vụ allocation tương lai.
- File-backed pages vẫn được OS cache.

### Heap used, committed và RSS theo thời gian

~~~text
Time ---------------------------------------------------->

Heap used:       /\____/\____
Heap committed:  _________\___   (may remain high)
Process RSS:     _________\___   (may remain high)
~~~

Sơ đồ chỉ minh họa một trường hợp: used giảm sau GC nhưng committed/RSS không giảm tương ứng. Hành vi thực tế phụ thuộc collector, JDK và OS.

### Có phải RSS không giảm là memory leak?

Không nhất thiết. Một process có thể giữ committed pages để tái sử dụng, allocator có thể giữ arenas, hoặc OS vẫn tính file cache. Để xác định leak, xem xu hướng tăng theo thời gian và bằng chứng object/native allocation còn được giữ.

### Không gọi System.gc() để ép RSS giảm

System.gc() không bảo đảm heap được uncommit hoặc RSS giảm. Nó cũng không giải phóng direct/native memory đang được giữ bởi reference hoặc thư viện native. Dùng nó như một cách ép OS trả RAM là một giả định sai.

## 15. Các nguyên nhân phổ biến khiến RSS tăng ngoài heap

| Nguyên nhân | Dấu hiệu | Bằng chứng cần xem |
|---|---|---|
| Direct buffer growth | Buffer pool memoryUsed/capacity tăng | BufferPoolMXBean, NMT, app metrics |
| Thread growth | Thread count và stack mapping tăng | ThreadMXBean, thread dump, NMT |
| Metaspace growth | Metaspace committed tăng | JMX, NMT class category, class loader stats |
| Code cache growth | Code cache used/committed tăng | Code cache metrics, NMT |
| JNI/native leak | RSS tăng nhưng heap ổn định; NMT có thể không giải thích hết | Native library metrics, ASAN/Valgrind ở môi trường phù hợp, OS maps |
| Memory-mapped files | File-backed RSS tăng theo truy cập file | smaps, pmap, application mapping lifecycle |
| Allocator fragmentation/retention | Native committed/arenas cao sau khi free | NMT, allocator stats, smaps |
| Page cache/tmpfs | Cgroup memory tăng nhưng process RSS không giải thích hết | cgroup memory.stat |
| Shared libraries/shared mappings | RSS cộng nhiều process có vẻ rất lớn | PSS, smaps |

### Native allocator giữ memory sau free

Một native allocator có thể giữ arena hoặc page đã nhận từ OS để phục vụ allocation tiếp theo thay vì trả ngay về kernel. RSS có thể giữ ở mức cao sau khi ứng dụng đã giải phóng object/native block.

### Memory leak và high-water mark

- **Leak:** memory tiếp tục tăng vì object/page/resource vẫn bị giữ ngoài ý muốn.
- **High-water mark:** process đã từng dùng nhiều memory và allocator/runtime giữ vùng đó để tái sử dụng.
- **Fragmentation:** có free space nhưng khó tái sử dụng hiệu quả do cách phân bố block.

Ba hiện tượng có thể tạo biểu đồ RSS giống nhau trong ngắn hạn; cần trend, snapshot và phân tích allocation lifecycle để phân biệt.

## 16. Đọc NMT cùng JMX và OS metrics

Không có một công cụ đơn lẻ bao quát toàn bộ process memory.

### JMX cho Java-managed pools

Dùng MemoryMXBean/MemoryPoolMXBean để xem heap và non-heap pools như metaspace, code cache nếu implementation cung cấp.

Dùng BufferPoolMXBean để xem direct/mapped buffer pools.

Dùng ThreadMXBean hoặc thread dump để kiểm tra thread count và trạng thái.

### NMT cho HotSpot native categories

Bật NMT từ startup, lấy baseline và so diff sau một khoảng workload. Nếu Thread hoặc Class category tăng, đó là manh mối để điều tra sâu hơn.

### OS cho resident mapping

Trên Linux, dùng /proc/<pid>/status, smaps_rollup, smaps hoặc pmap. Trên Windows, dùng Working Set/Private Bytes và công cụ memory map phù hợp.

### Cgroup cho container budget

Dùng memory.current, memory.stat và memory.events để xác định memory limit đang bị tiêu thụ bởi process, page cache hay thành phần khác trong cgroup.

### Một ma trận đối chiếu

| Quan sát | Khả năng cần kiểm tra tiếp |
|---|---|
| Heap used tăng, RSS tăng | Heap retention/allocation pressure |
| Heap used ổn định, direct pool tăng, RSS tăng | Direct buffer growth |
| Heap ổn định, thread count và NMT Thread tăng | Thread/stack growth |
| Heap ổn định, NMT không giải thích RSS | Native library, allocator, mapping, shared/file pages |
| RSS ổn định, cgroup memory tăng | File cache, tmpfs, process khác, kernel memory |
| Heap used giảm sau GC, RSS không đổi | Heap committed retained, allocator, native/mapped memory |
| VmSize tăng mạnh nhưng RSS thấp | Virtual address reservation/mapping chưa resident |

## 17. Quy trình điều tra: RSS cao nhưng heap không cao

Giả sử process JVM có RSS 7 GiB, heap used 2 GiB và heap committed 3 GiB. Đừng vội kết luận leak trong heap.

### Bước 1: xác nhận đúng process và phạm vi

- PID/container đúng không?
- RSS lấy từ host hay container namespace?
- Cgroup có nhiều process không?
- Đơn vị MiB/GiB có nhất quán không?
- Snapshot được lấy cùng thời điểm không?

### Bước 2: lấy JVM metrics

Thu thập:

- Heap used/committed/max.
- Non-heap memory pools.
- Direct/mapped buffer pools.
- Thread count.
- Code cache và metaspace.
- GC activity và allocation rate.

### Bước 3: lấy NMT

Nếu NMT đã bật, ghi baseline hoặc summary/diff. Tìm category có Reserved/Committed tăng.

Nếu NMT chưa bật, không giả định có thể bật nó hoàn chỉnh cho process hiện tại. Ghi nhận giới hạn và cân nhắc bật trong lần khởi động tiếp theo nếu cần điều tra.

### Bước 4: lấy OS mappings

Trên Linux, kiểm tra status, smaps_rollup và pmap. Tìm anonymous mappings lớn, file-backed mappings, stack mappings và private dirty pages.

### Bước 5: đối chiếu cgroup

Kiểm tra memory.current, memory.stat và memory.events. Xác định page cache, anon, shmem và kernel accounting có góp phần không.

### Bước 6: quan sát xu hướng

Lặp lại snapshot trong cùng workload. Nếu Thread count tăng cùng RSS, kiểm tra thread leak. Nếu BufferPool memory tăng, tìm nơi cấp phát direct buffer. Nếu mapping file tăng, kiểm tra lifecycle unmap/close.

### Bước 7: kết luận theo bằng chứng

Chỉ gọi là leak khi có bằng chứng resource/object không được giải phóng hoặc memory tiếp tục tăng theo workload mà không có cơ chế tái sử dụng/giảm. Nếu dữ liệu chưa đủ, ghi rõ giả thuyết còn mở.

## 18. Một ví dụ đối chiếu số liệu

Giả sử trong một lần đo, dashboard ghi:

| Nguồn | Metric | Giá trị minh họa |
|---|---|---:|
| JMX | Heap used | 2.0 GiB |
| JMX | Heap committed | 3.0 GiB |
| JMX | Metaspace used | 180 MiB |
| BufferPoolMXBean | Direct memory used | 900 MiB |
| NMT | Thread committed | 420 MiB |
| NMT | Code committed | 120 MiB |
| Linux | RSS | 5.6 GiB |
| Cgroup v2 | memory.current | 6.4 GiB |

Không nên cộng các dòng JMX/NMT để mong khớp chính xác RSS. Chúng khác phạm vi và có thể có category phân cấp; RSS còn có shared/file-backed pages và native allocation không được NMT theo dõi. Cgroup memory.current còn có thể tính file cache, tmpfs và kernel memory.

### Các giả thuyết hợp lý

- Direct buffers có thể góp phần đáng kể vào RSS.
- Thread stacks hoặc số lượng thread tăng có thể giải thích một phần.
- Có native allocator hoặc thư viện không được NMT theo dõi.
- File cache hoặc shared memory có thể giải thích chênh lệch cgroup với RSS.
- Heap committed có thể lớn hơn used nhưng không thể tự giải thích toàn bộ RSS.

### Bước tiếp theo

Đối chiếu xu hướng BufferPoolMXBean, ThreadMXBean, NMT diff và smaps. Nếu direct pool tăng theo request nhưng không giảm sau khi request kết thúc, kiểm tra ownership/cleanup của buffer. Nếu NMT Thread tăng cùng thread count, kiểm tra thread lifecycle và executor.

## 19. Budget bộ nhớ cho JVM trong container

Khi đặt memory limit cho container, heap không phải toàn bộ ngân sách.

~~~text
Container memory budget
+------------------------------------------+
| Java heap                                |
| Metaspace + compressed class space       |
| Code cache + compiler/GC native data     |
| Platform thread stacks                   |
| Direct buffers                           |
| JNI / native libraries / allocators      |
| Memory-mapped files / shared memory      |
| File cache / tmpfs / kernel accounting   |
| Safety headroom                          |
+------------------------------------------+
~~~

Không phải tất cả hạng mục đều thuộc cùng một loại accounting hoặc được tính giống nhau ở mọi cgroup/OS. Sơ đồ nhắc rằng Xmx phải để lại headroom cho phần ngoài heap và memory accounting của container.

### Chọn Xmx

Đừng đặt Xmx bằng memory.max. Heap cần chia sẻ giới hạn với metaspace, code cache, thread stacks, direct memory, native libraries và các thành phần khác.

### Theo dõi peak, không chỉ average

OOM kill thường xảy ra khi peak vượt giới hạn, không phải khi average vượt. Theo dõi high-water mark, burst allocation, thread creation và file cache trong workload đỉnh.

### Headroom

Giữ headroom cho GC, JIT, request burst, class loading và native allocation. Tỷ lệ headroom cần dựa trên đo lường của ứng dụng và môi trường, không có một phần trăm chung phù hợp mọi JVM.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Reserved là RAM đã chiếm | Reserved chủ yếu là virtual address space đã giữ |
| Committed luôn resident | Committed của JVM không bảo đảm mọi trang đang ở RAM |
| Heap committed bằng RSS | RSS gồm heap resident và nhiều vùng ngoài heap/shared/file mappings |
| Heap used thấp nghĩa process dùng ít memory | Direct buffer, metaspace, stacks, native libraries và mapping có thể lớn |
| GC xong RSS phải giảm | JVM/allocator có thể giữ vùng memory để tái sử dụng |
| RSS cộng giữa các process là tổng RAM chính xác | Shared pages có thể bị đếm trùng; xem PSS/cgroup |
| NMT bằng RSS | NMT theo dõi một phần native memory JVM, phạm vi khác OS |
| MaxDirectMemorySize là giới hạn toàn bộ native memory | Nó không bao trùm mọi JNI/native/mapped allocations |
| Xss nhân thread count bằng RSS stacks | Stack reserve/commit/residency khác nhau; đây chỉ có thể là ước lượng thô |
| Container memory.current phải bằng RSS của Java PID | Cgroup có thể gồm file cache, kernel memory và process khác |
| RSS cao luôn là leak | Có thể là high-water mark, allocator retention, shared/file pages hoặc mapping |
| System.gc() ép OS trả RAM | Không có bảo đảm uncommit hoặc RSS giảm |

## 21. Checklist vận hành và giám sát

### Khi triển khai JVM

- [ ] Ghi JDK vendor/version, collector và JVM flags.
- [ ] Ghi Xms/Xmx, MaxDirectMemorySize và Xss nếu có cấu hình.
- [ ] Xác định container memory.max/limit và PID limit.
- [ ] Quyết định có bật NMT summary/detail hay không.
- [ ] Thiết lập JMX metrics cho heap/non-heap pools.
- [ ] Theo dõi BufferPoolMXBean.
- [ ] Ghi thread count và code cache/metaspace metrics.
- [ ] Thiết lập dashboard RSS/PSS và cgroup memory.

### Khi RSS tăng

- [ ] Xác nhận PID, container, namespace, đơn vị và thời điểm đo.
- [ ] Đối chiếu heap used/committed/max.
- [ ] Kiểm tra metaspace, code cache và thread count.
- [ ] Kiểm tra direct/mapped buffer pools.
- [ ] Xem NMT summary/diff nếu đã bật.
- [ ] Xem /proc status, smaps_rollup hoặc pmap.
- [ ] Kiểm tra cgroup memory.stat và memory.events.
- [ ] Phân biệt anonymous, file-backed, shared và private pages.
- [ ] Theo dõi trend trước khi kết luận leak.
- [ ] Lưu artifact và điều kiện workload để có thể tái lập.

## 22. Bài tập tự kiểm tra

### Bài 1: Heap thấp, RSS cao

Một JVM có heap used 1.8 GiB, heap committed 3 GiB nhưng RSS 6 GiB.

**Câu hỏi:** Liệt kê ít nhất năm vùng có thể góp phần vào RSS. Bạn sẽ dùng metric nào để phân biệt chúng?

**Gợi ý:** Metaspace, code cache, thread stacks, direct buffers, JNI/native, mapped files và shared libraries.

### Bài 2: Reserved lớn nhưng RSS thấp

NMT cho thấy heap Reserved 12 GiB, Committed 3 GiB; OS báo RSS 2.4 GiB.

**Câu hỏi:** Vì sao các số liệu không mâu thuẫn? Reserved và committed đang mô tả điều gì?

**Gợi ý:** Reserved là vùng địa chỉ; committed là vùng JVM đã chuẩn bị; resident là trang hiện có trong RAM.

### Bài 3: GC xong RSS không giảm

Heap used giảm từ 5 GiB xuống 2 GiB sau Full GC, RSS vẫn gần như không đổi.

**Câu hỏi:** Có thể kết luận leak không? Hãy nêu các nguyên nhân khác và dữ liệu cần xem.

**Gợi ý:** Heap committed retained, allocator arenas, native memory và page residency.

### Bài 4: Direct buffer tăng

BufferPoolMXBean cho thấy direct memoryUsed tăng liên tục, heap used ổn định.

**Câu hỏi:** Nguồn allocation và lifecycle nào cần kiểm tra? Vì sao heap dump có thể không cho thấy đầy đủ backing memory?

**Gợi ý:** DirectByteBuffer wrapper, ownership, cleanup, MaxDirectMemorySize và native backing allocation.

### Bài 5: RSS process thấp hơn cgroup memory

Java PID có RSS 4 GiB nhưng cgroup memory.current là 5.5 GiB.

**Câu hỏi:** Phần chênh có thể đến từ đâu? Bạn sẽ đọc file nào trong cgroup v2?

**Gợi ý:** File cache, tmpfs, kernel memory, process khác; xem memory.stat và memory.events.

### Bài 6: NMT không giải thích RSS

NMT summary gần như ổn định nhưng RSS tăng 1 GiB trong một giờ.

**Câu hỏi:** Những nguồn nào NMT có thể không bao phủ? Hãy kết hợp smaps, allocator/native library metrics và workload timeline.

**Gợi ý:** Third-party native allocations, custom allocator, file mappings và shared/file-backed pages.

### Bài 7: Xác định leak hay high-water mark

RSS tăng nhanh khi warm-up rồi ổn định ở mức cao. Heap used dao động theo GC, NMT không tiếp tục tăng.

**Câu hỏi:** Dữ liệu nào giúp phân biệt memory leak với allocator/runtime giữ vùng memory để tái sử dụng?

**Gợi ý:** Trend dài hạn, allocation/release lifecycle, NMT diff, PSS, smaps và repeated workload.

## 23. Ghi nhớ khi đọc số liệu bộ nhớ

Khi nhìn một dashboard JVM, hãy luôn hỏi:

1. **Nguồn đo là gì?** JMX, NMT, /proc, Windows Working Set hay cgroup?
2. **Metric mô tả điều gì?** Virtual address, committed capacity, used object memory hay resident pages?
3. **Phạm vi nào được tính?** Heap pool, JVM native categories, một process hay toàn cgroup?
4. **Trang shared/file-backed được tính ra sao?** RSS, PSS và cgroup accounting có quy tắc khác nhau.
5. **Xu hướng nói lên điều gì?** Tăng liên tục, tăng rồi ổn định, hay giảm sau khi workload kết thúc?

Reserved, committed, resident và RSS là những góc nhìn bổ sung cho nhau. Reserved cho biết JVM đã giữ vùng địa chỉ nào; committed cho biết subsystem đã chuẩn bị bao nhiêu vùng để sử dụng; resident/RSS cho biết trang nào hiện có trong RAM theo cách OS thống kê. Hãy kết hợp JMX, NMT, OS mappings và cgroup metrics theo cùng thời điểm và workload. Chỉ khi hiểu rõ phạm vi từng nguồn đo, bạn mới có thể giải thích vì sao heap nhỏ nhưng RSS lớn, vì sao GC không làm RSS giảm, và liệu process đang leak memory hay chỉ giữ vùng đã cấp phát để tái sử dụng.
