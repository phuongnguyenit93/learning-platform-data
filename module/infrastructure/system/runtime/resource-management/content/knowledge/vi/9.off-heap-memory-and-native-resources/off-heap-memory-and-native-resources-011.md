# Đối chiếu heap used, RSS, virtual memory và page cache

Một JVM có thể báo heap used chỉ 1,5 GiB nhưng tiến trình Java đã dùng 4 GiB RAM resident; container còn có thể bị OOM dù heap chưa gần Xmx. Nguyên nhân là heap chỉ là một phần bộ nhớ của tiến trình. Java còn dùng metaspace, code cache, thread stack, direct buffer, native allocation và các vùng memory-mapped. Hệ điều hành cũng giữ page cache cho file I/O, trong khi container có giới hạn bộ nhớ riêng bao gồm nhiều loại bộ nhớ mà metric heap không thể hiện.

Để chẩn đoán đúng, cần phân biệt bốn góc nhìn:

- **Heap used:** lượng heap mà JVM đang đánh dấu là đã dùng cho object.
- **RSS (Resident Set Size):** các trang bộ nhớ của tiến trình hiện đang resident trong RAM.
- **Virtual memory (VmSize/VSS):** không gian địa chỉ ảo mà tiến trình đã map hoặc reserve.
- **Page cache:** bộ nhớ kernel dùng để cache nội dung file, có thể được tính vào cgroup memory dù không nằm trong Java heap.

Các số liệu này có thể chồng lấp về phạm vi. Không cộng chúng thành một tổng RAM duy nhất. Bài học này trình bày cách hiểu từng metric, quan hệ giữa chúng và quy trình đối chiếu trong JVM chạy trên Linux/container.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là tìm ra bộ nhớ đang nằm ở heap, native/off-heap, mapping hay page cache; xác định vì sao RSS hoặc cgroup usage cao hơn heap; và đặt ngân sách bộ nhớ runtime phù hợp với giới hạn container.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt heap used, heap committed, heap max và live set.
- Giải thích RSS, PSS, virtual size và memory mapping.
- Nhận diện các thành phần native/off-heap làm RSS tăng.
- Giải thích page cache, file-backed mapping và shmem.
- Phân biệt metric của JVM, tiến trình, hệ điều hành và cgroup.
- Đọc các file /proc và cgroup v2 để đối chiếu bộ nhớ.
- Hiểu vì sao RSS, page cache và cgroup memory không thể cộng tùy tiện.
- Chẩn đoán container OOM khi heap used còn thấp.
- Xây dựng memory budget bao gồm heap, native memory và phần dự phòng.

## 1. Bốn góc nhìn bộ nhớ

| Metric | Phạm vi | Trả lời câu hỏi |
|---|---|---|
| Heap used | Java heap của JVM | Object đang chiếm bao nhiêu heap theo góc nhìn JVM? |
| RSS | Trang bộ nhớ resident của một process | Bao nhiêu trang của process đang nằm trong RAM? |
| Virtual memory / VmSize | Không gian địa chỉ ảo của process | Process đã map hoặc reserve bao nhiêu không gian địa chỉ? |
| Page cache | Bộ nhớ kernel dùng cho file data | Kernel đang giữ dữ liệu file trong RAM bao nhiêu? |

Các metric không đo cùng một tập byte:

- Heap used là một phần trong bộ nhớ JVM và có thể chưa phản ánh native memory.
- RSS có thể chứa các trang heap, native, stack, thư viện và file mapping đang resident.
- Virtual memory bao gồm cả mapping chưa được chạm tới và vùng địa chỉ được reserve.
- Page cache có thể không xuất hiện trong RSS của process nếu file chưa được map vào process, nhưng vẫn có thể được tính vào memory của cgroup.

Vì vậy, một câu hỏi như “Java đang dùng bao nhiêu RAM?” cần làm rõ đang hỏi heap, process resident memory, hay tổng memory được container tính phí.

## 2. Heap used, committed và max

Java heap là vùng bộ nhớ JVM dùng để lưu phần lớn object được cấp phát bằng new. Các metric heap thường được cung cấp qua MemoryMXBean, JMX hoặc metrics framework.

### 2.1. Heap used

**Heap used** là lượng heap JVM hiện xem là đã dùng. Giá trị này bao gồm object còn sống và có thể bao gồm object đã không còn reachable nhưng chưa được GC thu hồi. Vì vậy, heap used trước GC không đồng nghĩa với live set.

Sau một collection phù hợp, heap used có thể giảm và tiến gần hơn tới lượng object còn giữ lại. Tuy nhiên, giá trị sau GC vẫn không nhất thiết bằng chính xác live set vì collector có thể chưa thu gom mọi vùng, có floating garbage hoặc quản lý heap theo region.

### 2.2. Heap committed

**Heap committed** là lượng heap JVM đã cam kết có thể sử dụng theo trạng thái runtime hiện tại. Nó không đồng nghĩa với lượng RAM vật lý đang resident. Hệ điều hành có thể cấp phát hoặc đưa các trang vào RAM theo cơ chế demand paging khi JVM thực sự truy cập chúng.

Committed heap thường lớn hơn hoặc bằng used heap. JVM có thể tăng hoặc giảm mức committed trong giới hạn heap và chính sách collector.

### 2.3. Heap max

**Heap max** là giới hạn tối đa heap JVM có thể sử dụng theo cấu hình và runtime. Với HotSpot, tùy chọn -Xmx thường đặt mức tối đa này; -Xms đặt kích thước heap ban đầu.

Heap max không phải cam kết rằng toàn bộ lượng RAM tương ứng đã được dùng ngay. JVM có thể reserve vùng địa chỉ ảo lớn cho heap, commit từng phần và chỉ khiến một số trang trở thành resident khi chúng được chạm tới.

### 2.4. Ví dụ

Giả sử một JVM có:

| Metric | Giá trị minh họa |
|---|---:|
| Heap used | 1,6 GiB |
| Heap committed | 3,0 GiB |
| Heap max | 4,0 GiB |

Ta có thể nói JVM đang dùng 1,6 GiB heap theo metric used và đã commit 3,0 GiB. Không thể kết luận process RSS là 3,0 GiB hoặc 4,0 GiB từ các số này. RSS còn phụ thuộc trang heap nào đã được chạm, native memory, thread stack, mapping và các vùng khác.

### 2.5. Heap pool và collector

MemoryPoolMXBean có thể cung cấp số liệu theo pool như Eden, Survivor và Old Gen với collector có thế hệ. Tên pool và cách phân vùng thay đổi theo collector/JDK. Không giả định mọi JVM đều có các pool giống nhau.

Khi phân tích, nên xem:

- Heap used, committed và max toàn heap.
- Used/committed của từng pool nếu có.
- Heap sau GC hoặc live set ước lượng.
- Allocation rate và GC pause.
- Heap dump hoặc dominator tree khi cần tìm object retention.

## 3. RSS là gì?

**RSS (Resident Set Size)** là tổng dung lượng các trang bộ nhớ của process hiện đang resident trong RAM. Trên Linux, có thể xem RSS trong /proc/PID/status, ps, top hoặc smaps.

RSS có thể bao gồm:

- Các trang Java heap đã được chạm tới.
- Metaspace, code cache và cấu trúc nội bộ JVM.
- Thread stack và guard/mapping liên quan, trong đó chỉ phần resident được tính vào RSS.
- Direct ByteBuffer, allocator arena và native allocation.
- Thư viện native và shared library đang resident.
- Trang file-backed mapping như file được map bằng mmap.

RSS không phải “heap đang dùng”. Một tiến trình Java có heap used thấp vẫn có thể có RSS cao do native memory, direct buffer, nhiều thread hoặc file mapping.

### 3.1. RSS và shared pages

RSS của một process thường tính toàn bộ trang shared mà process đang map và resident. Nếu nhiều process cùng map một thư viện hoặc vùng shared memory, cộng RSS của từng process có thể đếm cùng một trang nhiều lần.

Để phân bổ bộ nhớ shared, Linux cung cấp **PSS (Proportional Set Size)**: mỗi trang shared được chia tỷ lệ giữa các process đang dùng trang đó. PSS thường hữu ích hơn RSS khi muốn ước lượng phần RAM vật lý thuộc về một process, nhưng việc tổng hợp vẫn cần cùng thời điểm và cùng phạm vi.

### 3.2. RSS có thể lớn hơn heap committed

Ví dụ:

- Heap committed: 2,5 GiB.
- Heap pages resident: 2,0 GiB.
- Metaspace, code cache, stack, direct buffer và native resident: 1,1 GiB.
- Shared/file-backed resident pages được process map: 0,4 GiB.

RSS có thể xấp xỉ 3,5 GiB trong ví dụ này. Các thành phần chỉ để minh họa và có thể chồng lấp tùy cách đo; không cộng các metric riêng biệt nếu chúng đã tính cùng một trang.

### 3.3. RSS không bằng tổng RAM mà container chịu trách nhiệm

RSS là metric theo process. Container có thể chứa nhiều process, sidecar và bộ nhớ kernel được tính vào cgroup. Page cache chưa map vào process cũng có thể được tính vào cgroup. Vì vậy, RSS của JVM không nhất thiết bằng memory.current của container.

## 4. Virtual memory: VmSize, VSS và mapping

**Virtual memory** là không gian địa chỉ ảo mà process sử dụng. VSS (Virtual Set Size) là tên gọi thường gặp trong công cụ hệ thống; trên Linux, VmSize trong /proc/PID/status thường biểu diễn tổng kích thước các vùng virtual memory đã map.

Virtual memory có thể gồm:

- Vùng heap JVM được reserve.
- Thread stack và guard pages.
- Shared libraries.
- Metaspace, code cache và các mapping nội bộ.
- Direct/native allocation.
- File được map bằng mmap.
- Vùng địa chỉ được reserve nhưng chưa commit hoặc chưa resident.

Virtual size lớn không có nghĩa process đang chiếm lượng RAM vật lý tương ứng. Một JVM reserve vùng địa chỉ cho heap max có thể có VmSize lớn hơn nhiều so với RSS.

### 4.1. Demand paging

Hệ điều hành quản lý mapping theo trang. Một vùng địa chỉ có thể đã được map nhưng trang vật lý chỉ được cấp hoặc nạp vào RAM khi process truy cập. Khi đó xảy ra page fault; page fault có thể chỉ là minor fault nếu trang đã có sẵn trong RAM hoặc major fault nếu cần đọc từ thiết bị lưu trữ.

Do đó:

- Virtual size có thể tăng trước RSS.
- RSS tăng khi process chạm vào thêm các trang.
- RSS có thể giảm khi trang được reclaim hoặc mapping bị bỏ.
- Một file mapping lớn không đồng nghĩa toàn bộ file đã được đọc vào RAM.

### 4.2. Reserve, commit và resident

Ba khái niệm thường bị nhầm:

- **Reserved:** JVM hoặc runtime giữ một khoảng địa chỉ ảo cho mục đích sử dụng.
- **Committed:** JVM xem một phần heap là sẵn sàng cho cấp phát object.
- **Resident:** các trang tương ứng đang thực sự nằm trong RAM tại thời điểm đo.

Các khái niệm này liên quan nhưng không có quan hệ một-một. Cách triển khai còn phụ thuộc JVM, hệ điều hành, page size, transparent huge pages và cấu hình runtime.

## 5. Page cache là gì?

**Page cache** là bộ nhớ kernel dùng để giữ dữ liệu file đã đọc hoặc chuẩn bị ghi, giúp các lần truy cập sau tránh phải đọc lại từ storage. Page cache không phải Java heap và thường không được phản ánh trong heap used.

Ví dụ, một service đọc nhiều file log hoặc dữ liệu tuần tự:

1. Process gọi read() hoặc truy cập file mapping.
2. Kernel đọc các block cần thiết từ storage.
3. Dữ liệu file được giữ trong page cache.
4. Lần đọc sau có thể lấy dữ liệu từ RAM thay vì storage.
5. Khi hệ thống cần RAM, các trang cache sạch có thể được reclaim và đọc lại khi cần.

Page cache là bộ nhớ hữu ích, không mặc nhiên là memory leak. Tuy nhiên, page cache vẫn có thể góp phần làm container chạm memory limit tùy cách kernel charge cgroup và khả năng reclaim tại thời điểm đó.

### 5.1. Page cache và RSS

Nếu file chỉ được đọc bằng read() và các trang cache không được map vào địa chỉ process, page cache không nhất thiết xuất hiện trong RSS của process. Nhưng cgroup có thể vẫn tính các trang cache này vào usage của container.

Nếu file được map bằng mmap, những trang file-backed mà process đã chạm và đang resident có thể xuất hiện trong RSS của process. Chúng đồng thời thuộc nhóm file-backed memory trong các thống kê kernel/cgroup. Không cộng RSS và page cache như hai phần độc lập nếu cùng một trang đã nằm trong cả hai số liệu.

### 5.2. Clean, dirty và writeback pages

- **Clean page:** dữ liệu cache khớp với file trên storage; kernel thường có thể reclaim và đọc lại khi cần.
- **Dirty page:** dữ liệu đã thay đổi nhưng chưa được ghi về storage.
- **Writeback:** kernel đang ghi dirty pages xuống storage.

Clean page thường dễ reclaim hơn. Dirty pages có thể cần writeback trước khi reclaim. Một workload ghi file lớn có thể làm tăng page cache và dirty/writeback memory; theo dõi file_dirty và file_writeback nếu cgroup/kernel cung cấp.

### 5.3. Page cache và shmem/tmpfs

tmpfs, shared memory và một số vùng memory-backed file có thể xuất hiện trong nhóm shmem. Shmem được thống kê cùng nhóm file trong một số counter cgroup v2 và là một phần cần chú ý riêng vì không có file backing thông thường để đọc lại từ disk. Không cộng shmem thêm vào file nếu metric file đã bao gồm nó theo định nghĩa kernel.

## 6. Bộ nhớ off-heap và native của JVM

Heap used chỉ đo Java heap. Nhiều thành phần khác có thể làm process RSS và container memory tăng.

| Thành phần | Ví dụ | Metric hoặc cách kiểm tra |
|---|---|---|
| Direct buffer | ByteBuffer.allocateDirect, NIO | BufferPoolMXBean, JMX |
| Native allocator | malloc, thư viện native, JNI | NMT trong phạm vi hỗ trợ, profiler/OS tools |
| Thread stack | Stack của platform thread | Thread count, -Xss, /proc/PID/smaps |
| Metaspace | Class metadata | MemoryPoolMXBean, NMT |
| Code cache | JIT compiled code | Code cache metrics, NMT |
| GC structures | Region tables, marking bitmap, remembered sets | GC logs, NMT, collector metrics |
| Memory mapping | FileChannel.map, thư viện mmap | smaps, pmap, file-backed RSS |
| Native library | TLS, compression, database driver | NMT nếu được theo dõi; OS profiler nếu không |

### 6.1. Direct ByteBuffer

ByteBuffer.allocateDirect() cấp phát vùng nhớ ngoài Java heap để hỗ trợ I/O hoặc chia sẻ dữ liệu với native code. Đối tượng wrapper vẫn nằm trên heap, nhưng phần payload được cấp phát ngoài heap.

Điều cần theo dõi:

- Tổng capacity của direct buffer.
- Memory used do buffer pool báo cáo.
- Số lượng buffer và vòng đời giữ tham chiếu.
- Giới hạn direct memory nếu được cấu hình.
- RSS/cgroup usage khi buffer được chạm tới.

BufferPoolMXBean có thể cung cấp count, totalCapacity và memoryUsed cho buffer pool như direct và mapped. totalCapacity và memoryUsed là hai metric khác nhau; không mặc định chúng bằng nhau.

### 6.2. Native Memory Tracking (NMT)

HotSpot có Native Memory Tracking để thống kê một số nhóm bộ nhớ nội bộ JVM. Có thể bật khi khởi động:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Sau đó dùng:

~~~shell
jcmd PID VM.native_memory summary scale=MB
~~~

Có thể dùng detail thay cho summary khi cần mức chi tiết cao hơn, nhưng cần cân nhắc overhead. NMT chỉ theo dõi các vùng mà HotSpot instrument; không phải công cụ đo toàn bộ native allocation của mọi thư viện bên thứ ba hoặc toàn bộ page cache. Đối chiếu NMT với RSS, BufferPoolMXBean và công cụ hệ điều hành.

### 6.3. Thread stack

Mỗi platform thread thường có stack riêng với kích thước chịu ảnh hưởng bởi -Xss và implementation. Tăng số thread có thể làm tăng virtual memory được reserve cho stack; phần stack thực sự chạm tới mới đóng góp vào RSS.

Không nhân số thread với -Xss rồi kết luận đó là RSS thực tế. Phép nhân này chỉ giúp ước lượng không gian stack tối đa/được cấu hình trong một số mô hình. Kiểm tra thread count, stack mapping và resident pages để hiểu mức sử dụng thực.

## 7. Nhìn từ Linux process: /proc

Các ví dụ dưới đây áp dụng cho Linux. Đường dẫn và quyền truy cập có thể khác trong container hoặc môi trường bị giới hạn.

### 7.1. /proc/PID/status

~~~shell
cat /proc/PID/status
~~~

Các trường thường hữu ích:

| Trường | Ý nghĩa |
|---|---|
| VmSize | Virtual memory size |
| VmPeak | Virtual memory peak |
| VmRSS | RSS hiện tại |
| VmHWM | RSS high-water mark |
| RssAnon | Resident anonymous memory |
| RssFile | Resident file-backed memory |
| RssShmem | Resident shared memory |
| VmData | Data segment/anonymous data mapping theo cách kernel báo cáo |
| VmStk | Stack mapping |
| VmSwap | Swap được dùng bởi process |

Các giá trị trong status có thể là số liệu gần đúng và cập nhật theo cơ chế kernel. Khi cần phân tích chi tiết, dùng smaps hoặc smaps_rollup.

### 7.2. /proc/PID/smaps_rollup

~~~shell
cat /proc/PID/smaps_rollup
~~~

File này tổng hợp thông tin các memory mapping, thường gồm RSS, PSS, shared/private clean/dirty, anonymous và swap. Nó hữu ích để phân biệt resident anonymous pages với file-backed/shared pages.

Nếu cần tìm mapping cụ thể, xem /proc/PID/smaps hoặc dùng pmap -x PID. Các thao tác này có thể tốn thời gian với process có rất nhiều mapping.

### 7.3. PSS và shared memory

Giả sử hai process cùng map một trang shared 4 MiB:

- RSS của mỗi process có thể tính đủ 4 MiB.
- Tổng RSS hai process có thể tính trang đó thành 8 MiB.
- PSS của mỗi process có thể phân bổ khoảng 2 MiB cho trang shared.

PSS không phải lúc nào cũng khớp hoàn toàn với cgroup usage, vì cgroup còn tính các loại memory khác và áp dụng quy tắc charge riêng.

## 8. Nhìn từ Linux host: page cache và memory pressure

Host-level metrics giúp biết kernel đang dùng RAM cho anonymous memory, file cache, slab và các mục đích khác.

### 8.1. /proc/meminfo

~~~shell
cat /proc/meminfo
~~~

Các trường thường được quan tâm:

- MemTotal, MemFree, MemAvailable.
- Cached, Buffers.
- Active(file), Inactive(file).
- Dirty, Writeback.
- Slab, SReclaimable, SUnreclaim.
- Shmem.

MemAvailable thường hữu ích hơn MemFree để ước lượng RAM còn có thể cấp phát mà không cần swap mạnh, vì kernel có thể reclaim một phần cache và slab. Không cộng Cached, Buffers và các trường liên quan như những phần hoàn toàn tách biệt nếu chúng chồng lấp theo định nghĩa kernel.

### 8.2. free

~~~shell
free -h
~~~

Cột available là ước lượng bộ nhớ có thể dùng cho workload mới mà không cần swap đáng kể. Cột buff/cache thể hiện phần RAM được dùng cho buffer/cache và có thể reclaim ở các mức độ khác nhau. Page cache là bộ nhớ đang được dùng có ích; không nên xem toàn bộ buff/cache là RAM bị mất.

### 8.3. Host memory và container memory khác nhau

Trong Kubernetes hoặc Docker, process nhìn thấy một phần host nhưng bị giới hạn bởi cgroup. Host có thể còn nhiều RAM trong khi một container đã chạm memory.max. Ngược lại, host page cache lớn không đồng nghĩa mọi container đều bị tính toàn bộ cache đó.

Luôn đọc số liệu ở đúng cgroup của container và xác định host/container namespace trước khi so sánh.

## 9. Nhìn từ cgroup v2: memory.current và memory.stat

Cgroup v2 là cơ chế Linux thường dùng để giới hạn và thống kê tài nguyên của container. Trong nhiều môi trường, cgroup được mount tại /sys/fs/cgroup, nhưng đường dẫn thực tế có thể lồng theo pod/container.

### 9.1. Các file quan trọng

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.swap.current
cat /sys/fs/cgroup/memory.swap.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure
~~~

| File | Ý nghĩa |
|---|---|
| memory.current | Tổng memory hiện đang được charge cho cgroup |
| memory.max | Giới hạn memory cứng; max nghĩa là không đặt giới hạn ở cấp này |
| memory.swap.current | Lượng swap hiện được charge cho cgroup |
| memory.swap.max | Giới hạn swap của cgroup; max nghĩa là không đặt giới hạn ở cấp này |
| memory.stat | Phân rã memory theo loại như anon, file, kernel và các trường chi tiết |
| memory.events | Bộ đếm sự kiện như high, max, oom và oom_kill |
| memory.pressure | Thông tin PSI về thời gian tác vụ bị trì hoãn do memory pressure |

memory.current theo dõi memory charge, còn swap được theo dõi riêng bằng memory.swap.current và memory.swap.max. Không cộng swap vào RSS hoặc memory.current nếu mục tiêu là tính resident/charged memory; hãy báo cáo riêng khi phân tích áp lực tổng thể. memory.pressure có thể không khả dụng nếu kernel hoặc cấu hình cgroup không bật PSI.

### 9.2. Các trường trong memory.stat

Các trường thường hữu ích, tùy kernel:

- anon: anonymous memory, thường bao gồm heap, stack và nhiều native allocation.
- file: file-backed memory/page cache được charge cho cgroup.
- shmem: phần shared memory/tmpfs, thường là tập con của file.
- file_mapped: file pages đang được map.
- file_dirty, file_writeback: file pages dirty hoặc đang writeback.
- inactive_file, active_file: file pages theo trạng thái hoạt động/reclaim.
- kernel, kernel_stack, pagetables, sock, slab: các nhóm kernel memory nếu kernel cung cấp.

Không cộng tất cả các trường memory.stat lại. Nhiều trường là breakdown hoặc tập con của trường khác. Ví dụ, shmem thường đã nằm trong file; file_mapped là một phần của file pages chứ không phải khoản độc lập để cộng thêm.

### 9.3. Vì sao memory.current khác RSS?

memory.current đo memory được charge cho toàn cgroup, có thể bao gồm:

- Anonymous pages của tất cả process trong cgroup.
- File cache được tạo hoặc sử dụng bởi cgroup.
- Kernel memory được tính charge như socket buffer, page tables hoặc slab theo kernel/configuration.
- Shared memory và các loại memory khác theo quy tắc cgroup.

RSS chỉ là resident pages của một process. Do đó, memory.current có thể cao hơn RSS của JVM khi container có sidecar, nhiều process, page cache chưa map hoặc kernel memory. Nó cũng có thể khác tổng RSS do shared pages và cách charge cgroup.

Nếu môi trường dùng cgroup v1, tên file và cách phân rã khác, thường nằm dưới memory controller như memory.usage_in_bytes và memory.stat. Không áp dụng đường dẫn hoặc ý nghĩa counter của v2 cho v1; trước tiên hãy xác định phiên bản cgroup đang mount.

### 9.4. Memory pressure và OOM

Nếu memory.current tiến gần memory.max, cgroup có thể reclaim cache hoặc các trang có thể reclaim. Nếu không đủ, cấp phát có thể bị chặn hoặc thất bại và kernel có thể kích hoạt OOM killer trong cgroup.

memory.events giúp kiểm tra các sự kiện max, oom và oom_kill. memory.pressure giúp phát hiện workload phải chờ vì memory pressure, ngay cả khi chưa xảy ra OOM.

## 10. Vì sao heap used thấp nhưng container vẫn OOM?

Một tình huống thường gặp:

| Chỉ số | Giá trị minh họa |
|---|---:|
| Heap used | 1,2 GiB |
| Heap committed | 2,0 GiB |
| Heap max | 4,0 GiB |
| JVM RSS | 3,6 GiB |
| Container memory.current | 4,7 GiB |
| Container memory.max | 4,8 GiB |

Có thể có nhiều nguyên nhân:

1. Direct buffer hoặc native allocator dùng nhiều anonymous memory.
2. Metaspace, code cache và thread stack làm RSS cao.
3. Process đọc hoặc ghi file lớn khiến page cache được charge vào cgroup.
4. Container có sidecar hoặc process phụ.
5. Kernel memory, socket buffer hoặc page table góp phần vào cgroup usage.

Các số liệu trên chỉ là ví dụ và không nên cộng RSS với page cache hoặc memory.stat một cách máy móc. Cần phân tích breakdown và xác định các tập byte có chồng lấp hay không.

## 11. Bảng đối chiếu để chẩn đoán

| Quan sát | Cách diễn giải có thể | Bước kiểm tra tiếp |
|---|---|---|
| Heap used tăng, RSS tăng tương ứng | Heap pages được chạm thêm hoặc object retention tăng | GC logs, live set, heap dump, smaps |
| Heap used ổn định, RSS tăng | Native/direct, thread, mapping hoặc allocator retention tăng | NMT, BufferPoolMXBean, thread count, smaps_rollup |
| Heap committed tăng, RSS tăng ít | JVM commit thêm vùng heap nhưng ít trang được chạm | Heap pool metrics, VmSize, page residency |
| VmSize tăng mạnh, RSS gần như ổn định | Reserve/map vùng địa chỉ lớn chưa resident | /proc/PID/maps, JVM heap reservation, mmap |
| RSS ổn định, memory.current tăng | Page cache, process phụ hoặc kernel memory tăng | memory.stat, memory.events, process list |
| file tăng, anon ổn định | File cache hoặc mmap file tăng | file_mapped, active/inactive file, workload file I/O |
| anon tăng, heap used ổn định | Native/direct, stack hoặc anonymous mapping tăng | NMT, BufferPoolMXBean, smaps, thread count |
| Heap used thấp nhưng OOMKilled | Container limit bị vượt bởi tổng memory được charge | memory.current, memory.stat, memory.events |
| RSS cao hơn PSS nhiều | Nhiều shared pages được process map | smaps_rollup, mapping và shared library |

Đây là các giả thuyết ban đầu, không phải kết luận tự động. Cần đo cùng thời điểm và xác minh bằng breakdown chi tiết.

## 12. Ví dụ phân tích một JVM trong container

Giả sử dashboard cho thấy:

- Heap used sau GC gần 1,4 GiB và khá ổn định.
- RSS của JVM tăng từ 2,8 lên 3,7 GiB.
- memory.current tăng từ 3,4 lên 4,5 GiB.
- memory.stat cho thấy anon tăng 700 MiB và file tăng 400 MiB.

Không nên kết luận heap leak vì heap sau GC không tăng tương ứng. Có thể tách điều tra:

**Nhánh anonymous memory:** kiểm tra direct buffer pool, NMT, số thread, native library, allocator arena và các mapping anonymous. Nếu BufferPoolMXBean tăng cùng anon, direct buffer là ứng viên cần kiểm tra.

**Nhánh file memory:** kiểm tra workload đọc/ghi file, file_mapped, file_dirty, file_writeback và page cache. Nếu service ghi nhiều file tạm hoặc log, file cache có thể tăng dù RSS của JVM không tăng tương ứng.

**Nhánh cgroup:** kiểm tra sidecar/process phụ, memory.events và memory pressure. Cần xác định memory.current tăng do JVM, file cache hay kernel memory trước khi thay đổi Xmx.

Khi đo lại sau khi tải giảm, quan sát file cache có được reclaim hay không, native allocator có trả trang về OS hay chỉ giữ lại trong arena, và RSS/cgroup có giảm theo hay không. Bộ nhớ được giải phóng ở cấp ứng dụng không nhất thiết lập tức làm RSS giảm.

## 13. Quy trình đo và đối chiếu

**1. Xác định phạm vi.** Ghi PID JVM, container/cgroup, host, thời điểm và phiên bản JDK. Đảm bảo đang đọc đúng process và đúng cgroup.

**2. Lấy metric JVM.** Thu heap used/committed/max, pool metrics, GC và BufferPoolMXBean.

**3. Lấy metric process.** Đọc /proc/PID/status và smaps_rollup để có VmSize, RSS, PSS, anonymous/file-backed và swap.

**4. Lấy metric cgroup.** Đọc memory.current, memory.max, memory.stat, memory.events và PSI.

**5. Lấy metric host.** Đọc /proc/meminfo, free -h và kiểm tra memory pressure toàn node.

**6. Lập bảng cùng thời điểm.** Ghi giá trị, đơn vị, phạm vi và timestamp; không cộng các metric có thể chồng lấp.

**7. Tách phần tăng.** Heap tăng thì kiểm tra object/GC; anon tăng thì kiểm tra native/direct/stack; file tăng thì kiểm tra page cache/mmap; VmSize tăng riêng thì kiểm tra reserve và mapping.

**8. Tạo giả thuyết và xác minh.** Dùng NMT, JFR, BufferPoolMXBean, heap dump hoặc smaps chi tiết theo nhánh cần điều tra.

**9. So sánh trước/sau.** Giữ workload, throughput, concurrency và file I/O tương đương; đo lại sau khi thay đổi.

**10. Lưu kết luận.** Ghi rõ metric nào tăng, phạm vi nào chịu charge, phần nào đã xác minh và phần nào còn chưa rõ.

## 14. Xây dựng memory budget cho JVM/container

Không đặt container memory limit chỉ bằng Xmx cộng một phần trăm tùy ý. Hãy đo các nhóm bộ nhớ ở tải đại diện và cộng phần dự phòng phù hợp:

**Container budget ≈ Java heap resident/working set + native/off-heap + thread stacks + metaspace/code cache + file cache được charge + kernel/sidecar + headroom**

Đây là mô hình ngân sách khái niệm. Các nhóm phải được tính theo tập byte không trùng lặp; không dùng RSS cộng với page cache nếu file-backed pages đã nằm trong RSS.

### 14.1. Heap

Chọn Xmx dựa trên live set, allocation burst, concurrency và collector headroom. Xmx phải để lại đủ khoảng trống cho non-heap/native và memory khác trong container.

### 14.2. Native và direct memory

Đặt giới hạn direct memory khi phù hợp, theo dõi direct buffer pool và các allocator. Nếu dùng JNI hoặc thư viện native, xác định cách chúng cấp phát và giải phóng memory. NMT chỉ là một nguồn quan sát, không thay thế số liệu OS.

### 14.3. Thread

Giới hạn thread concurrency và pool size. Tăng thread có thể làm tăng stack reservation, resident stack pages và các cấu trúc native liên quan.

### 14.4. File cache và I/O

Đặt giới hạn queue, kích thước file tạm và tốc độ ghi nếu workload có thể tạo page cache lớn. Tránh giả định page cache luôn được reclaim tức thời; dirty pages cần writeback và shmem có đặc tính khác clean file cache.

### 14.5. Headroom và OOM

Theo dõi memory.current / memory.max, memory pressure, memory.events và RSS theo thời gian. Cần có headroom cho burst, GC, rollout và các process phụ. Đặt alert trước khi container tiến sát hard limit thay vì chỉ cảnh báo khi OOM đã xảy ra.

## 15. Những sai lầm thường gặp

- **Đồng nhất heap used với RAM:** bỏ qua native/off-heap và file cache.
- **Đồng nhất heap committed với RSS:** committed không có nghĩa mọi trang đã resident.
- **Đồng nhất VmSize với RAM tiêu thụ:** virtual mapping có thể chưa được chạm tới.
- **Cộng RSS và page cache:** file-backed pages có thể xuất hiện trong cả hai góc nhìn.
- **Cộng RSS của nhiều process để ra RAM thật:** shared pages có thể bị đếm nhiều lần; dùng PSS để tham khảo phân bổ.
- **Chỉ nhìn JVM metrics khi container OOM:** cgroup còn tính file cache và kernel memory.
- **Xem toàn bộ page cache là leak:** cache có thể reclaim được và giúp I/O nhanh hơn.
- **Bỏ qua dirty/writeback và shmem:** không phải mọi file/shmem pages đều reclaim giống clean page cache.
- **Dùng NMT như bộ đo native memory đầy đủ:** NMT không theo dõi mọi allocation của thư viện bên thứ ba hoặc mọi loại kernel/page-cache memory.
- **Nhân số thread với Xss để kết luận RSS:** stack reservation khác resident stack pages.
- **So sánh metric khác thời điểm hoặc khác cgroup:** kết luận sai do phạm vi đo không đồng nhất.
- **Tăng Xmx khi RSS cao mà không xác định nguồn:** có thể làm container OOM sớm hơn.

## 16. Checklist đối chiếu bộ nhớ

- [ ] Đã xác định PID, container/cgroup và timestamp của phép đo.
- [ ] Đã ghi heap used, committed, max và live set sau GC.
- [ ] Đã đo RSS, PSS, VmSize và các loại mapping.
- [ ] Đã phân biệt anonymous pages với file-backed pages.
- [ ] Đã kiểm tra direct buffer và BufferPoolMXBean.
- [ ] Đã kiểm tra thread count, stack, metaspace và code cache.
- [ ] Đã xem NMT và ghi rõ giới hạn phạm vi theo dõi.
- [ ] Đã đọc memory.current, memory.max và memory.stat.
- [ ] Đã hiểu quan hệ giữa file, shmem, file_mapped và các trường con.
- [ ] Đã kiểm tra memory.events và memory pressure khi gần OOM.
- [ ] Đã đối chiếu page cache, dirty/writeback và file I/O.
- [ ] Đã tránh cộng các metric có phạm vi chồng lấp.
- [ ] Đã xây dựng budget cho heap, native, stack, file cache, kernel và headroom.
- [ ] Đã kiểm chứng dưới tải bình thường, burst và sau khi tải giảm.

Heap used cho biết object đang chiếm bao nhiêu Java heap; RSS cho biết các trang của process đang resident; virtual memory cho biết phạm vi địa chỉ đã map/reserve; page cache cho biết kernel đang giữ dữ liệu file. Đối chiếu các metric ở đúng phạm vi JVM, process, host và cgroup giúp tìm nguồn memory tăng, giải thích container OOM và đặt ngân sách runtime có căn cứ.
