# Page cache, mapped memory và cách tính bộ nhớ của môi trường

Một Java process có thể giữ heap gần như ổn định nhưng container vẫn tăng memory usage và bị OOM. Một nguyên nhân thường bị bỏ sót là page cache của hệ điều hành và các file được memory-map. Khi ứng dụng đọc file, Linux có thể giữ các trang file trong page cache để lần đọc sau nhanh hơn. Khi ứng dụng dùng mmap, những trang file được truy cập có thể đồng thời xuất hiện trong working set của process và trong phần file-backed memory mà cgroup tính phí.

Muốn hiểu đúng tình huống này, phải tách ba góc nhìn:

- **JVM:** heap, metaspace, code cache, direct buffer, thread stack và native allocation mà JVM theo dõi được.
- **Process:** vùng nhớ ảo, resident memory, private/shared pages và các mapping của process.
- **Container/cgroup:** tổng memory được tính cho cgroup, bao gồm anonymous memory, file cache và một phần kernel memory theo cấu hình/kernel.

Các số liệu này có phần giao nhau. Không cộng RSS với heap, hoặc RSS với page cache, rồi coi kết quả là tổng bộ nhớ. Cần hiểu metric nào là tập con, metric nào là phần dùng chung và metric nào là giới hạn thực tế của container.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU và bộ nhớ, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là phân biệt heap với file-backed memory, hiểu cách page cache và mapped memory được tính trong process/container, rồi đặt ngân sách bộ nhớ đúng theo môi trường chạy.

## 1. Ba lớp bộ nhớ cần phân biệt

~~~text
Container / cgroup memory
|
+-- Anonymous memory
|   +-- Java heap pages
|   +-- Thread stacks
|   +-- Native malloc / runtime allocations
|   +-- Private copy-on-write pages
|
+-- File-backed memory
|   +-- Page cache for ordinary file I/O
|   +-- Pages touched through mmap
|   +-- Shared memory / tmpfs (accounting details vary)
|
+-- Kernel memory
    +-- Page tables
    +-- Socket buffers
    +-- Kernel stacks and slab

Process RSS/PSS: resident pages mapped into that process
JVM metrics: only selected JVM-managed or JVM-observed regions
~~~

Đây là sơ đồ khái niệm, không phải phép cộng chính xác. Một trang file được map vào process có thể vừa nằm trong RSS của process vừa được tính trong file memory của cgroup. Heap resident cũng nằm trong RSS. Vì vậy phải tránh cộng các metric chồng lấp.

### 1.1. JVM memory

JVM metrics thường cho biết:

- Heap used: phần heap đang được object sử dụng.
- Heap committed: vùng heap JVM đã commit để sử dụng.
- Heap max: giới hạn heap tối đa.
- Metaspace và compressed class space.
- Code cache.
- Direct buffer pool nếu ứng dụng dùng NIO.
- Số thread và một số thống kê runtime.

Những số này không đại diện cho toàn bộ process hoặc container. Ví dụ, page cache không phải Java heap; socket buffer và nhiều kernel allocation cũng không nằm trong heap.

Heap committed cũng không đồng nghĩa mọi byte đều đang resident trong RAM. Một phần trang có thể chưa được chạm, đã bị reclaim hoặc được quản lý theo cách phụ thuộc JVM/OS. Heap used là số object đang dùng theo JVM, không phải RSS.

### 1.2. Process memory

Process có không gian địa chỉ ảo (virtual address space). Nó gồm các vùng đã map hoặc reserve, nhưng không phải tất cả đều đang nằm trong RAM.

- **VSZ/VIRT:** kích thước không gian địa chỉ ảo.
- **RSS:** số trang hiện đang resident và được map vào process.
- **PSS:** RSS được chia theo tỷ lệ giữa các process cùng map trang shared.
- **USS:** phần resident private của process, thường được suy ra từ private clean + private dirty.

RSS có thể tính toàn bộ trang shared cho từng process. Nếu ba process cùng map một file page 100 MiB, mỗi process có thể có RSS chứa 100 MiB đó; cộng RSS của ba process sẽ đếm trang dùng chung ba lần. PSS chia phần shared theo số mapping/process để ước lượng phần resident quy trách nhiệm cho từng process.

PSS hữu ích khi phân tích process share memory, nhưng vẫn không phải tổng cgroup usage. Nó không thay thế memory.current.

### 1.3. Container/cgroup memory

Container bị giới hạn theo cgroup, không theo heap của một JVM riêng lẻ. Trên Linux cgroup v2:

- `memory.current`: memory hiện đang được tính cho cgroup và các descendant.
- `memory.max`: hard limit; giá trị `max` nghĩa là không đặt hard limit tại cấp đó.
- `memory.high`: ngưỡng áp lực; vượt ngưỡng có thể khiến task bị throttle/reclaim.
- `memory.stat`: phân loại các nhóm memory như anon, file, kernel và một số chỉ số chi tiết.
- `memory.events`: bộ đếm sự kiện như high, max, oom và oom_kill.
- `memory.swap.current` / `memory.swap.max`: swap đang dùng và giới hạn swap nếu controller được bật.

Cgroup tính cả một số memory không nằm trong heap, bao gồm file cache và kernel memory theo memory controller. Cách charge trang dùng chung và chi tiết các trường phụ thuộc kernel/cgroup configuration; dùng số liệu cgroup thực tế của môi trường thay vì suy ra từ RSS của từng process.

## 2. Page cache là gì?

Page cache là vùng cache của kernel giữ nội dung file đã đọc hoặc được ghi qua filesystem. Khi ứng dụng đọc file, kernel có thể lấy dữ liệu từ storage vào page cache rồi copy vào user buffer. Lần đọc sau có thể lấy từ RAM thay vì truy cập storage.

~~~text
Application read()
       |
       v
Kernel filesystem
       |
       +---- page cache hit ----> copy data to user buffer
       |
       +---- page cache miss ---> storage read
                                  |
                                  v
                              page cache
                                  |
                                  v
                           copy to user buffer
~~~

Page cache giúp tăng hiệu năng I/O và giảm số lần đọc storage. Nó không phải memory leak chỉ vì tăng lên sau khi ứng dụng đọc file. Linux thường tận dụng RAM nhàn rỗi để cache dữ liệu và có thể reclaim nhiều trang sạch khi cần.

Tuy nhiên, trong container có memory limit, file cache vẫn có thể được tính vào cgroup usage. Nếu cache tăng cùng anonymous memory hoặc kernel memory, cgroup có thể chạm memory.max. Khi đó kernel phải reclaim; nếu không thu hồi đủ hoặc áp lực tăng quá nhanh, process có thể bị OOM kill.

### 2.1. Clean page và dirty page

- **Clean page:** nội dung trong RAM khớp với file backing store; có thể loại khỏi cache và đọc lại từ storage khi cần.
- **Dirty page:** đã bị ghi sửa và chưa write back hoàn tất; kernel phải ghi dữ liệu về storage trước khi loại bỏ an toàn.

Clean file cache thường dễ reclaim hơn. Dirty cache cần writeback; nếu storage chậm, writeback backlog có thể khiến memory bị giữ lâu hơn và làm I/O latency tăng.

Một số trang có thể không reclaim ngay vì đang được pin, lock hoặc thuộc vùng memory có trạng thái đặc biệt. mlock, native pinning và các API I/O đặc biệt cần được tính vào ngân sách riêng.

### 2.2. Page cache có thể tăng mà heap không tăng

Ví dụ ứng dụng streaming một file log 4 GiB:

1. Java đọc từng chunk qua `FileChannel` hoặc `InputStream`.
2. Kernel đưa các trang file vào page cache.
3. Ứng dụng xử lý xong chunk và giải phóng byte array.
4. Heap có thể trở về baseline, nhưng cgroup file memory vẫn cao vì kernel giữ cache.
5. Khi có áp lực memory, các trang clean có thể được reclaim.

Do đó, heap ổn định không đủ để kết luận container memory ổn định. Cần xem memory.stat và memory.current.

## 3. Memory-mapped file hoạt động thế nào?

Memory mapping gắn một vùng file vào virtual address space của process. Ứng dụng truy cập nội dung file như truy cập memory; kernel nạp trang khi cần thông qua page fault.

~~~text
Process virtual address space
       |
       +---- VMA: file mapping
                    |
                    | first access -> page fault
                    v
               file page
                    |
                    v
                page cache
                    |
                    v
             physical RAM page
~~~

Chỉ tạo mapping không có nghĩa toàn bộ file lập tức được đọc vào RAM. Khi process chạm vào từng vùng, page fault có thể khiến kernel đọc trang tương ứng. Trang resident đó xuất hiện trong RSS/PSS của process và được memory controller tính theo quy tắc cgroup.

### 3.1. Virtual size khác resident size

Giả sử ứng dụng map file 8 GiB nhưng chỉ đọc 100 MiB đầu:

- Vùng virtual address có thể thể hiện mapping gần 8 GiB.
- RSS tăng chủ yếu theo các trang thực sự resident và đang được map.
- Page cache có thể giữ các trang file đã đọc sau khi process ngừng dùng một vùng.
- Cgroup file memory có thể tăng theo các trang cache được charge vào cgroup.

Không kết luận process đã tiêu thụ 8 GiB RAM chỉ vì VSZ/VIRT tăng 8 GiB. Cũng không kết luận mapping miễn phí chỉ vì heap không tăng.

### 3.2. MAP_SHARED và MAP_PRIVATE

| Kiểu mapping | Khi ghi vào vùng map | Hệ quả memory |
|---|---|---|
| Shared | Thay đổi được phản ánh vào file-backed mapping theo semantics filesystem | Trang có thể trở thành dirty file cache và cần writeback |
| Private | Ghi tạo copy-on-write private page | Có thể tăng anonymous/private memory của process |

Với mapping private, đọc ban đầu có thể dùng trang file-backed chung. Khi ghi, kernel tạo trang private cho process; phần copy-on-write có thể làm anonymous memory tăng. Điều này giải thích vì sao một chương trình map file nhưng sau đó sửa dữ liệu có thể làm RSS/private dirty tăng mạnh.

Không dùng mapping private như một cách miễn phí để tạo bản sao có thể sửa. Nếu cần sửa dữ liệu lớn, hãy tính ngân sách cho các trang copy-on-write.

## 4. Mapped pages được tính ở đâu?

Một trang file-backed được process map và truy cập có thể được nhìn thấy ở nhiều lớp:

- Process RSS: trang resident đang map vào process.
- Process PSS: phần trang được chia theo tỷ lệ shared/private.
- Cgroup memory.stat: file/file_mapped và các trường liên quan tùy kernel.
- Cgroup memory.current: tổng memory được charge cho cgroup.

Các số này mô tả những góc nhìn khác nhau của cùng một trang vật lý. Không cộng RSS + file_mapped + memory.current.

### 4.1. Ví dụ hai process cùng map file

Giả sử hai process cùng đọc một vùng file 64 MiB:

| Metric minh họa | Process A | Process B |
|---|---:|---:|
| Shared mapped resident pages | 64 MiB | 64 MiB |
| RSS có tính shared pages | +64 MiB | +64 MiB |
| PSS phần shared được chia đôi | +32 MiB | +32 MiB |

Tổng RSS của hai process thể hiện 128 MiB cho vùng shared đó, dù vật lý chỉ có khoảng 64 MiB trang dùng chung. Tổng PSS của hai process phân bổ khoảng 64 MiB.

Đây là ví dụ đơn giản giả định hai process cùng chia sẻ toàn bộ trang và không có private copy. Cách charge vào cgroup vẫn cần đọc memory.current/memory.stat; PSS không phải bộ đếm cgroup.

### 4.2. Đừng cộng các metric chồng lấp

Ví dụ sai:

\[
\text{Total}=\text{RSS}+\text{Heap used}+\text{Page cache}
\]

Heap resident đã nằm trong RSS. File page được map có thể nằm trong RSS và file cache. Cộng các số đó sẽ đếm lặp.

Hãy dùng:

- JVM metrics để hiểu heap và các vùng JVM quản lý.
- PSS/RSS để hiểu process resident mapping.
- Cgroup memory.current để so với container limit.
- memory.stat để tìm nhóm memory đang tăng.

## 5. Java MappedByteBuffer và vòng đời mapping

Java `FileChannel.map()` tạo `MappedByteBuffer` cho một vùng file. Nội dung file được truy cập qua mapping; byte của file không được copy toàn bộ vào Java heap chỉ vì gọi map().

~~~java
Path path = Path.of("/data/index.bin");

try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    long size = channel.size();
    if (size > 0) {
        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size);

        byte first = mapped.get(0);
        processHeader(first);
    }
}
~~~

Ví dụ chỉ đọc byte đầu để minh họa; trong ứng dụng thật, phải kiểm soát kích thước file, offset/length và cách xử lý file bị thay đổi đồng thời. MappedByteBuffer là wrapper object trên heap, còn mapping và các trang file nằm ngoài heap.

### 5.1. Đóng FileChannel không đồng nghĩa unmap ngay

Vùng mapping có lifetime riêng. Đóng FileChannel không nhất thiết unmap ngay vùng MappedByteBuffer. Với API mapping truyền thống, việc unmap có thể phụ thuộc việc buffer không còn reachable và cleanup của JVM/GC; thời điểm GC không được bảo đảm.

Điều này có thể gây:

- Mapping cũ còn chiếm virtual address space.
- File handle hoặc file mapping giữ tài nguyên lâu hơn dự kiến tùy OS/JDK.
- Khó thay thế hoặc xóa file trên một số hệ điều hành.
- Mapped pages tiếp tục resident/page-cached cho tới khi được reclaim.

Không dùng reflection vào internal cleaner API như một giải pháp mặc định; đó là implementation detail và có thể thay đổi giữa JDK. Nếu cần lifetime xác định, chọn API/JDK có cơ chế scope/unmap được hỗ trợ công khai và kiểm tra đúng contract của phiên bản triển khai.

### 5.2. Không map file lớn chỉ vì mapping tiện

Trước khi dùng memory mapping, cân nhắc:

- File size tối đa và số file map đồng thời.
- Số vùng mapping và giới hạn virtual address/VMA.
- Access pattern tuần tự hay ngẫu nhiên.
- Số process cùng map file.
- Lifetime và cách đóng mapping.
- Memory limit của container và file cache.
- Hành vi khi file truncate hoặc thay đổi trong lúc mapping.

Với streaming tuần tự, FileChannel/InputStream theo chunk có thể dễ kiểm soát memory hơn. Mapping phù hợp với access pattern và workload đã được đo, không phải lựa chọn mặc định cho mọi file lớn.

## 6. Cách đọc cgroup v2 memory metrics

Trong container Linux dùng cgroup v2, các file sau thường được mount dưới /sys/fs/cgroup hoặc cgroup path của process:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.high
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.pressure
~~~

Nếu process nằm trong cgroup con, cần tìm đúng cgroup path từ /proc/<pid>/cgroup và đọc các file ở path tương ứng. Trong một số môi trường container, mount namespace đã đặt cgroup hiện tại ở root /sys/fs/cgroup.

### 6.1. memory.current, memory.high và memory.max

| File | Ý nghĩa |
|---|---|
| memory.current | Tổng memory hiện được charge vào cgroup và descendant |
| memory.high | Ngưỡng pressure/throttling; vượt ngưỡng có thể khiến task bị reclaim/throttle |
| memory.max | Hard memory limit; khi không reclaim đủ có thể kích hoạt cgroup OOM |
| memory.swap.current | Swap hiện được dùng bởi cgroup nếu có |
| memory.swap.max | Giới hạn swap của cgroup nếu được cấu hình |

memory.high không phải một hard cap giống memory.max. Vượt high thường tạo áp lực reclaim và có thể làm latency tăng; vượt max có thể dẫn tới OOM nếu kernel không thể thu hồi đủ.

### 6.2. Các trường quan trọng trong memory.stat

Một số trường phổ biến trên cgroup v2:

| Trường | Cách hiểu |
|---|---|
| anon | Anonymous memory, ví dụ heap resident, stack và anonymous allocation |
| file | File-backed cache, bao gồm một số loại shmem/tmpfs theo accounting của kernel |
| kernel | Kernel memory được tính cho cgroup |
| kernel_stack | Kernel stack memory |
| pagetables | Page table memory |
| sock | Socket buffer memory |
| file_mapped | File-backed pages đang được map |
| file_dirty | File-backed dirty pages |
| file_writeback | File pages đang writeback |
| inactive_file | File pages trên inactive LRU list |
| active_file | File pages trên active LRU list |
| shmem | Shared memory/tmpfs-related pages; thường là một phần của file accounting |

Danh sách trường có thể thay đổi theo kernel. Một số trường là tập con hoặc phân loại chi tiết của trường khác; không cộng tất cả dòng trong memory.stat để tạo tổng. file_mapped cũng không phải phần memory độc lập cần cộng thêm vào file.

inactive_file thường hữu ích khi xem khả năng reclaim file cache, nhưng không nên mặc định toàn bộ inactive_file có thể được thu hồi ngay lập tức. Trang đang dirty, pinned, mapped/active hoặc bị ràng buộc bởi trạng thái hệ thống có thể làm quá trình reclaim phức tạp hơn.

### 6.3. memory.events và memory.pressure

memory.events cung cấp bộ đếm sự kiện theo cgroup, thường gồm:

- low: số lần cgroup bị reclaim khi vượt qua ngưỡng bảo vệ memory.low.
- high: task bị throttle hoặc direct reclaim do vượt high.
- max: số lần usage sắp vượt memory.max.
- oom: số lần allocation đi tới tình huống cgroup có nguy cơ OOM.
- oom_kill: số process thuộc cgroup bị một OOM killer kết thúc.

memory.pressure cung cấp Pressure Stall Information (PSI) cho memory. PSI cho biết thời gian task bị stall vì thiếu memory/reclaim. Cần xem xu hướng và cửa sổ thời gian; một lần đọc số counter tuyệt đối không đủ kết luận mức độ nghiêm trọng.

Nếu memory.events tăng high liên tục nhưng chưa có oom_kill, container có thể đã bị chậm vì reclaim. Đây vẫn là dấu hiệu cần điều tra, không nên đợi tới khi process bị kill.

### 6.4. Nếu môi trường dùng cgroup v1

Một số hệ thống cũ dùng cgroup v1. Các file thường gặp trong memory controller gồm:

- `memory.usage_in_bytes`: usage hiện tại theo controller.
- `memory.limit_in_bytes`: giới hạn memory.
- `memory.stat`: thống kê các trường như cache, rss, mapped_file, dirty và writeback tùy kernel.
- `memory.failcnt`: số lần chạm giới hạn theo semantics controller.

Tên trường và cách tính khác cgroup v2; không áp dụng trực tiếp công thức/diễn giải v2 cho v1. Trước khi viết dashboard hoặc alert, xác nhận version cgroup và kernel đang chạy.

## 7. Cách đọc process memory trên Linux

Với process Java có PID là PID, có thể xem:

~~~bash
cat /proc/$PID/status
cat /proc/$PID/smaps_rollup
~~~

Trong smaps_rollup, các trường thường hữu ích:

~~~text
Rss
Pss
Shared_Clean
Shared_Dirty
Private_Clean
Private_Dirty
Anonymous
Swap
~~~

Ý nghĩa:

- Rss: tổng trang resident map vào process.
- Pss: phần resident được chia theo tỷ lệ shared.
- Shared_Clean/Shared_Dirty: trang shared clean/dirty.
- Private_Clean/Private_Dirty: trang private clean/dirty.
- Anonymous: resident anonymous memory.
- Swap: trang process đã swap ra nếu hệ thống bật swap accounting tương ứng.

/proc/<pid>/status có VmRSS, VmSize và một số trường tổng quát. VmRSS có thể là số liệu xấp xỉ; khi cần phân tích chi tiết, xem smaps/smaps_rollup và công cụ hệ thống phù hợp.

### 7.1. Tìm mapping nào đang chiếm resident memory

/proc/<pid>/smaps liệt kê từng memory mapping cùng kích thước, RSS, PSS và trạng thái trang. Có thể dùng để phân biệt:

- Anonymous mapping.
- Java heap mapping.
- Shared library.
- File-backed mapping của ứng dụng.
- Direct/native allocation mapping.

Đọc smaps có thể tốn chi phí trên process lớn; dùng smaps_rollup trước để có số tổng hợp, rồi mới đọc chi tiết khi cần. Không poll quá thường xuyên trong production nếu việc thu thập gây overhead đáng kể.

## 8. Kết hợp JVM, process và cgroup metrics

Không có một metric duy nhất giải thích toàn bộ memory. Ghép các nguồn:

| Nguồn | Câu hỏi |
|---|---|
| JVM heap used/committed/max | Object heap có tăng không? |
| Direct buffer pool | NIO direct buffer có tăng không? |
| NMT summary | JVM native categories nào tăng? |
| Process RSS/PSS | Process đang giữ bao nhiêu resident mapping? |
| smaps_rollup | Resident memory là private hay shared? |
| Cgroup memory.current | Container đang tiêu thụ bao nhiêu theo memory controller? |
| Cgroup memory.stat | Anon, file cache, kernel hay socket đang tăng? |
| memory.events/PSI | Có reclaim pressure hoặc OOM event không? |

### 8.1. Native Memory Tracking

Nếu JVM khởi động với Native Memory Tracking (NMT), có thể dùng:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT giúp phân loại một số native memory do JVM quản lý như thread, class, code, GC và internal. NMT cần được bật khi JVM khởi động, có overhead và không theo dõi mọi allocation của thư viện native bên thứ ba hoặc kernel page cache. Không dùng NMT như tổng container memory.

### 8.2. Direct buffer

Java NIO direct buffer dùng memory ngoài heap. Direct buffer pool metrics có thể giúp phát hiện tăng trưởng, nhưng native memory của ứng dụng còn nhiều nguồn khác. Giới hạn direct memory phù hợp không tự giới hạn page cache, socket buffer hoặc mọi native allocation.

Nếu heap ổn định, direct buffer ổn định nhưng cgroup file memory tăng, hãy điều tra file I/O, memory mapping, tmpfs và cache của filesystem.

## 9. Ví dụ tính ngân sách container

Giả sử container có hard limit 4 GiB. Một ngân sách ban đầu minh họa có thể gồm:

| Hạng mục | Budget tham khảo |
|---|---:|
| JVM heap resident working set mục tiêu | 2.0 GiB |
| Metaspace, code cache và JVM native (không tính direct buffer) | 350 MiB |
| Thread stacks và runtime native khác | 300 MiB |
| Direct buffer và native library bên thứ ba | 350 MiB |
| File cache/mapped working set | 500 MiB |
| Kernel/socket/page tables và overhead | 200 MiB |
| Safety headroom | khoảng 348 MiB |

Đây là ví dụ chia ngân sách theo nhóm chi phí dự kiến, không phải phép cộng trực tiếp các metric JVM/RSS/cgroup. Các nhóm trong capacity plan cần được định nghĩa không trùng nhau; heap resident và file-backed pages vẫn có thể xuất hiện trong RSS, còn file cache được phản ánh trong cgroup. Không cộng RSS hoặc heap metric thêm lần nữa vào bảng. Cần đo actual working set và headroom qua load test.

### 9.1. Xmx không nên bằng memory.max

Nếu Xmx đặt bằng toàn bộ container memory limit, JVM có thể còn cần:

- Metaspace và code cache.
- GC structures và native runtime.
- Thread stack.
- Direct buffer.
- Native library allocation.
- File-backed working set/page cache.
- Kernel memory và socket buffer.

Khi đó container có thể OOM dù heap chưa đạt Xmx. MaxRAMPercentage giúp JVM tính heap target dựa trên memory khả dụng theo container awareness của JDK, nhưng không tự biết chính xác workload cần bao nhiêu direct memory, mapping, thread stack hoặc page cache. Vẫn phải để headroom và đo thực tế.

### 9.2. Tmpfs cũng tiêu thụ memory

File trong tmpfs hoặc memory-backed volume có thể được tính vào memory cgroup thay vì chỉ dùng disk. Các trang tmpfs/shmem là dữ liệu memory-backed; chúng không thể bị bỏ như clean cache của file thường mà không làm mất nội dung. Nếu swap được bật, một số trang có thể được swap theo policy của kernel, nhưng chúng vẫn có chi phí và giới hạn riêng. Nếu ứng dụng ghi file tạm, upload buffer hoặc cache vào tmpfs, memory usage có thể tăng dù heap không đổi.

Kiểm tra mount type và dung lượng tmpfs. Giới hạn kích thước, số file và lifetime; xóa file tạm khi hoàn tất. Không giả định /tmp luôn nằm trên disk vật lý.

## 10. Khi nào page cache được reclaim?

Kernel quản lý cache theo trạng thái trang và áp lực memory. Một số nguyên tắc:

- Clean file cache thường có thể drop và đọc lại khi cần.
- Dirty file cache cần writeback trước khi reclaim.
- Trang được map nhưng clean vẫn có thể bị reclaim; lần truy cập sau có thể phát sinh page fault và đọc lại.
- Trang pinned/locked hoặc trạng thái không thể reclaim sẽ khó thu hồi.
- Anonymous memory có thể cần swap hoặc OOM handling nếu không đủ RAM.

Không dựa vào việc page cache “có thể reclaim” để bỏ qua container limit. Reclaim có chi phí I/O và CPU; direct reclaim có thể làm thread request bị stall. Nếu working set file lớn và truy cập liên tục, reclaim rồi fault lại có thể tạo thrashing.

### 10.1. Reclaim pressure và thrashing

Khi cgroup liên tục vượt memory.high, kernel có thể reclaim file cache và/hoặc xử lý anonymous memory theo policy. Nếu ứng dụng lại truy cập ngay các trang vừa bị reclaim, page fault và I/O tăng. Hệ thống có thể có memory usage không vượt hard limit nhưng latency vẫn tăng mạnh.

Quan sát:

- memory.events high tăng.
- PSI memory some/full tăng.
- Major page fault hoặc storage read tăng.
- Request latency tăng dù heap tương đối ổn định.
- File cache dao động mạnh và queue I/O tăng.

Đây là dấu hiệu working set không vừa memory budget hoặc truy cập file quá ngẫu nhiên so với cache capacity.

## 11. Phân biệt memory leak với page cache growth

Page cache có thể tăng theo lượng file đọc và giảm khi có áp lực; đó thường là cache behavior. Memory leak thường thể hiện allocation hoặc reference không được giải phóng theo lifetime mong muốn.

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Heap used tăng qua nhiều chu kỳ GC | Heap retention/leak hoặc workload giữ object lâu |
| Heap ổn định, anon tăng | Native allocation, thread stack, private COW hoặc heap resident change |
| Heap ổn định, file tăng | Page cache, mmap, tmpfs hoặc file-backed workload |
| file_mapped tăng | Nhiều file-backed pages đang được map |
| file_dirty/file_writeback tăng | Write-heavy workload hoặc storage chậm |
| RSS tăng, PSS tăng tương ứng | Process đang giữ thêm resident pages |
| RSS tổng nhiều process tăng nhưng PSS ít đổi | Shared mapping có thể bị đếm lặp trong RSS |
| memory.current tăng nhưng process RSS ổn định | File cache/kernel memory hoặc process khác trong cùng cgroup |

Không chẩn đoán chỉ từ một snapshot. Thu thập chuỗi thời gian trước, trong và sau workload; so sánh sau khi dừng đọc/ghi file và sau khi có memory pressure.

## 12. Quy trình điều tra container memory tăng nhưng heap ổn định

1. Xác nhận đúng cgroup và hard limit của container.
2. Ghi lại memory.current, memory.max, memory.high và memory.events.
3. Đọc memory.stat, so sánh anon, file, kernel, file_mapped, file_dirty và file_writeback.
4. Đo JVM heap used/committed/max và direct buffer pool.
5. Đo process RSS/PSS bằng smaps_rollup.
6. Nếu RSS tăng, xem smaps để tìm file mapping, anonymous mapping hoặc shared library.
7. Kiểm tra ứng dụng có đọc file lớn, mmap index/database, ghi tmpfs hoặc tạo nhiều file tạm không.
8. Kiểm tra file descriptor, số mapping và lifetime của MappedByteBuffer.
9. Xem PSI, page fault và disk I/O để xác định reclaim pressure/thrashing.
10. So sánh memory sau khi workload dừng và sau một khoảng thời gian reclaim.
11. Điều chỉnh Xmx, direct memory, mapping window, concurrency và file cache working set.
12. Xác nhận cgroup usage còn headroom và memory.events không tăng bất thường trong load test.

Nếu memory.current tăng nhưng file không tăng, mở rộng kiểm tra anon, kernel, sock, page tables, process khác cùng cgroup và native allocations. Nếu file tăng mạnh, xác định file cache nào thuộc workload thay vì xóa cache thủ công ngay lập tức.

## 13. Lệnh chẩn đoán mẫu trên Linux

### 13.1. Cgroup v2

~~~bash
printf 'current: '; cat /sys/fs/cgroup/memory.current
printf 'high:    '; cat /sys/fs/cgroup/memory.high
printf 'max:     '; cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
grep -E '^(anon|file|kernel|sock|pagetables|file_mapped|file_dirty|file_writeback|inactive_file|active_file|shmem) ' /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.pressure
~~~

Lệnh giả định cgroup hiện tại được mount tại /sys/fs/cgroup. Nếu process nằm trong cgroup con, hãy đọc đúng path từ /proc/<pid>/cgroup.

### 13.2. Process

~~~bash
grep -E '^(VmSize|VmRSS|VmData|VmStk|VmSwap):' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

Để xem từng mapping:

~~~bash
less /proc/<pid>/smaps
~~~

Tìm vùng có pathname của file, Rss, Pss, Private_Dirty, Shared_Clean, Anonymous và VmFlags. Không kết luận một mapping chiếm toàn bộ size chỉ từ Size; đối chiếu resident pages.

### 13.3. JVM

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
~~~

Lệnh NMT chỉ có dữ liệu hữu ích nếu JVM đã được khởi động với Native Memory Tracking. Nếu không bật, đừng suy ra native memory bằng cách lấy RSS trừ heap; phần chênh lệch còn chứa nhiều loại mapping và shared memory.

### 13.4. Docker và container runtime

docker stats hữu ích để xem xu hướng nhanh, nhưng cách trình bày cache/working set có thể khác giữa CLI, API và runtime. Khi điều tra sát hard limit, đối chiếu số liệu cgroup thô và xác nhận đúng cgroup path. Không so trực tiếp hai dashboard nếu chúng dùng định nghĩa khác nhau.

## 14. Quản lý mapped memory và page cache trong ứng dụng

Các nguyên tắc vận hành:

- Chọn streaming theo chunk nếu không cần truy cập ngẫu nhiên toàn file.
- Giới hạn số file mapping đồng thời và kích thước vùng map.
- Giữ lifetime mapping ngắn và rõ; dùng API có cleanup scope xác định nếu nền tảng/JDK hỗ trợ.
- Không giữ MappedByteBuffer trong static cache vô thời hạn.
- Tránh copy-on-write trên vùng file lớn nếu không có byte budget.
- Giới hạn file tạm, tmpfs và upload buffer.
- Xử lý backpressure để không đọc nhanh hơn khả năng xử lý/ghi.
- Đo file cache và mapped resident trong cùng workload với heap/direct memory.
- Để headroom cho kernel, socket buffer, page table và native allocation.

Không dùng drop_caches như biện pháp chữa memory leak trong production. Thao tác này ảnh hưởng toàn host, làm mất cache hữu ích và có thể khiến workload chậm do đọc storage lại. Chỉ dùng trong môi trường kiểm thử có kiểm soát khi cần so sánh cold-cache và warm-cache behavior.

## 15. Load test và fault test

Thiết kế bài test để tách heap, page cache và mapping:

1. Đọc file tuần tự bằng buffer heap nhỏ, đo heap/RSS/cgroup file.
2. Đọc cùng file lần thứ hai để quan sát cache hit.
3. Map file lớn nhưng chỉ chạm một vùng nhỏ, so sánh VIRT và RSS.
4. Quét toàn bộ mapped file, đo file cache và PSS.
5. Map cùng file từ hai process, so sánh tổng RSS với PSS.
6. Ghi qua shared mapping và theo dõi dirty/writeback pages.
7. Ghi private mapping để quan sát copy-on-write/anonymous memory.
8. Ghi file tạm vào tmpfs và theo dõi cgroup usage.
9. Chạy dưới memory.high để quan sát reclaim/throttling.
10. Đặt memory.max gần working set để kiểm tra OOM behavior trong môi trường test.
11. Dừng workload và quan sát cache reclaim/lifetime mapping.
12. Chạy lại với Xmx, mapping window và concurrency khác nhau.

Đo heap used/committed, direct buffer, RSS/PSS, memory.current, memory.stat, PSI, major page faults, storage I/O và request latency. Sau test, xác nhận không có mapping hoặc buffer bị giữ ngoài lifetime dự kiến và container có headroom phù hợp.

## 16. Những sai lầm thường gặp

1. **Coi heap là toàn bộ memory:** page cache, native, thread stack và kernel memory vẫn tiêu thụ container.
2. **Coi VSZ là RAM đang dùng:** virtual mapping không đồng nghĩa resident pages.
3. **Cộng RSS với heap used:** heap resident đã là một phần của RSS.
4. **Cộng RSS với file cache:** file-backed mapped pages có thể nằm trong cả hai góc nhìn.
5. **Cộng RSS của nhiều process:** shared pages có thể bị đếm lặp; dùng PSS để phân bổ.
6. **Coi page cache là leak:** cache có thể tăng để tận dụng RAM và reclaim khi cần, nhưng vẫn tính vào cgroup.
7. **Coi mọi file cache reclaim ngay được:** dirty, pinned hoặc trạng thái đặc biệt làm reclaim chậm/khó.
8. **Coi mmap là đọc file miễn phí:** page fault, I/O, resident pages và virtual mapping đều có chi phí.
9. **Coi đóng FileChannel là unmap ngay:** mapping có lifetime riêng.
10. **Bỏ qua tmpfs:** file tạm trên tmpfs có thể dùng memory cgroup.
11. **Đặt Xmx bằng memory.max:** không còn headroom cho native, cache và kernel.
12. **Dựa vào NMT làm tổng container memory:** NMT không bao gồm mọi native library/kernel/page cache.
13. **Chỉ nhìn docker stats:** cần kiểm tra định nghĩa và đối chiếu cgroup raw metrics.
14. **Chờ OOM mới điều tra:** memory.high, PSI và reclaim stall đã báo pressure sớm.
15. **Xóa cache thủ công để chữa leak:** làm giảm hiệu năng và không sửa nguồn allocation.

## 17. Checklist tính memory của JVM trong container

- Biết container đang dùng cgroup v1 hay v2 và đọc đúng cgroup path.
- Theo dõi memory.current, memory.high, memory.max và memory.events.
- Phân biệt heap used/committed/max.
- Theo dõi direct buffer, thread và JVM native categories.
- Đọc RSS/PSS để hiểu resident private/shared pages.
- Dùng memory.stat để tách anon, file, kernel, socket và mapped file pages.
- Không cộng các metric có vùng nhớ chồng lấp.
- Hiểu clean/dirty page cache và khả năng reclaim.
- Kiểm soát số lượng, kích thước và lifetime của file mapping.
- Kiểm soát tmpfs, file tạm và file descriptor.
- Đặt Xmx và direct memory có headroom cho các nhóm memory khác.
- Theo dõi PSI, page fault, I/O và latency khi có memory pressure.
- Load test với cold/warm cache, mmap, shared mapping và memory.high/max.
- Xác nhận container còn headroom và không tăng OOM/reclaim events bất thường.

Page cache và mapped memory là một phần của working set thực tế, dù không nằm trong Java heap. Khi đọc đúng JVM metrics, process RSS/PSS và cgroup memory.current/memory.stat, đội vận hành có thể phân biệt heap retention với file cache, mapping và kernel memory. Ngân sách container vì vậy phải tính cả anonymous memory, file-backed working set, native allocation và headroom, thay vì đặt heap sát giới hạn container.
