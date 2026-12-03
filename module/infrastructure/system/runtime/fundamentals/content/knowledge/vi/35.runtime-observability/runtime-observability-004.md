# Bộ nhớ cấp phát, bộ nhớ còn sống và bộ nhớ thường trú

Khi quan sát bộ nhớ của một chương trình, có thể thấy ba con số rất khác nhau: lượng bộ nhớ chương trình đã cấp phát, lượng dữ liệu vẫn còn được giữ và lượng trang bộ nhớ hiện đang thường trú trong RAM. Chúng mô tả những khía cạnh khác nhau của vòng đời bộ nhớ.

**Bộ nhớ cấp phát (allocated memory)** nói về các vùng nhớ được yêu cầu từ allocator hoặc runtime. Cần phân biệt tổng lượng allocation đã diễn ra, tốc độ cấp phát và lượng allocation hiện còn outstanding. **Bộ nhớ còn sống (live memory)** mô tả dữ liệu hoặc allocation vẫn còn được giữ theo mô hình quản lý bộ nhớ của hệ thống. **Bộ nhớ thường trú (resident memory)** mô tả các trang địa chỉ ảo hiện đang có mặt trong bộ nhớ vật lý theo cách hệ điều hành đo lường.

Ba đại lượng này không nhất thiết tăng giảm cùng nhau. Một chương trình có thể cấp phát rất nhiều object ngắn hạn nhưng live memory vẫn ổn định. Một object nhỏ có thể giữ lại một cây object lớn. Một process có thể giải phóng object nhưng allocator vẫn giữ các trang đã lấy từ OS, khiến RSS không giảm ngay. Ngược lại, một vùng virtual memory lớn có thể chưa được chạm tới nên chưa chiếm lượng RAM tương ứng.

Bài học thuộc **RUNTIME_FUNDAMENTALS – Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc một language cụ thể. Các khái niệm áp dụng cho managed heap, native allocator, process, service, container và hệ điều hành; tên metric và cách tính cụ thể phụ thuộc runtime, allocator, OS và phiên bản nền tảng.

## 1. Ba góc nhìn về bộ nhớ

Ba khái niệm trong bài trả lời ba câu hỏi khác nhau:

| Đại lượng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Allocated memory | Chương trình đã yêu cầu bao nhiêu bộ nhớ? | Tổng allocation 2 GB trong một phút |
| Live memory | Bao nhiêu dữ liệu/allocation vẫn đang được giữ? | Heap live sau GC là 300 MB |
| Resident memory | Bao nhiêu trang của process đang hiện diện trong RAM? | RSS khoảng 500 MB |

Cần xác định rõ một metric “allocated” đang nói về tổng lượng đã cấp phát, allocation rate hay outstanding bytes tại thời điểm đo. Nếu không, các biểu đồ cùng tên có thể biểu diễn những đại lượng khác nhau.

~~~mermaid
flowchart TD
    A["Allocation requests"]
    A --> B["Allocated volume / rate"]
    A --> C["Outstanding allocations"]
    C --> D["Live / retained data"]
    D --> E["Virtual memory pages"]
    E --> F["Resident pages in RAM"]
    C --> G["Freed allocations"]
    G --> H["Allocator reuse / cache / release"]
    H --> F
~~~

Sơ đồ là mô hình khái niệm. Một allocation không ánh xạ một-một tới một page vật lý; allocator, runtime và OS có thể gom nhiều allocation vào cùng vùng nhớ hoặc giữ lại vùng đã giải phóng để tái sử dụng.

## 2. Allocation là một sự kiện trong vòng đời bộ nhớ

Một allocation xảy ra khi chương trình yêu cầu một vùng nhớ từ allocator, runtime hoặc hệ điều hành. Request có thể đến từ:

- Tạo object hoặc collection.
- Tạo buffer cho I/O hoặc network.
- Cấp phát native memory cho thư viện.
- Mở rộng arena hoặc heap segment.
- Map một vùng địa chỉ ảo.
- Tạo stack hoặc vùng dữ liệu riêng cho thread.
- Cấp phát memory cho GPU hoặc thiết bị qua API riêng.

Allocation có thể được phục vụ từ một free list hoặc arena có sẵn mà không cần gọi kernel. Khi allocator hết vùng phù hợp, nó có thể xin thêm memory từ OS hoặc mở rộng heap/mapping.

Vì vậy, số allocation call không bằng số lần OS cấp trang. Một chương trình có hàng triệu object nhỏ có thể chỉ dùng một số ít heap segments đã được allocator lấy trước.

## 3. Tổng lượng cấp phát, allocation rate và outstanding bytes

Ba metric allocation thường bị nhầm lẫn:

- **Cumulative allocated bytes:** tổng số byte đã được cấp phát trong một khoảng hoặc từ khi process bắt đầu. Thường tăng đơn điệu nếu counter không reset.
- **Allocation rate:** lượng byte cấp phát trên một đơn vị thời gian, ví dụ MB/s.
- **Outstanding allocated bytes:** lượng byte đã cấp phát nhưng chưa được giải phóng tại thời điểm đo, theo accounting của allocator/runtime.

Ví dụ, một worker cấp phát 100 MB mỗi giây rồi giải phóng gần như toàn bộ sau mỗi batch. Cumulative allocated bytes tăng nhanh, allocation rate cao, nhưng outstanding bytes có thể chỉ dao động quanh 20 MB.

~~~text
interval       allocated       freed       outstanding
t0             100 MB          80 MB       20 MB
t1             200 MB          180 MB      20 MB
t2             300 MB          280 MB      20 MB
~~~

Các số là ví dụ minh họa. Chúng cho thấy cumulative allocation có thể tăng liên tục trong khi lượng đang được giữ không tăng. Khi chẩn đoán memory leak, không thể chỉ nhìn tổng allocation tích lũy.

## 4. Allocation rate và áp lực lên runtime

Allocation rate cao có thể gây chi phí ngay cả khi mọi object cuối cùng đều được giải phóng.

Chi phí có thể gồm:

- Công việc của allocator để tìm block phù hợp.
- Khởi tạo và zero-fill theo contract của API.
- Memory bandwidth và cache pollution.
- Garbage collection thường xuyên hơn trong managed runtime.
- Tăng số lần resize/copy collection hoặc buffer.
- Tăng pressure lên native heap hoặc memory pool.
- Tăng số page fault khi chạm vùng nhớ mới.

Allocation rate cao không mặc nhiên là lỗi. Một workload xử lý nhiều request hoặc dữ liệu lớn có thể cần cấp phát nhiều. Câu hỏi quan trọng là chi phí allocation có tương xứng với throughput không, và object có được giải phóng/tái sử dụng đúng thời điểm không.

## 5. Bộ nhớ còn sống (live memory)

Live memory mô tả bộ nhớ vẫn còn được giữ theo mô hình của runtime hoặc allocator.

Trong managed runtime có garbage collector, live heap thường được ước lượng sau khi GC hoàn tất: các object còn reachable từ GC roots được xem là còn sống. Roots có thể gồm stack/register của thread, global/static references, handles và các vùng runtime quản lý.

Trong native memory, allocator có thể báo outstanding allocations: những block đã được cấp phát nhưng chưa được free. Điều này không hoàn toàn giống “reachable” theo nghĩa GC. Một allocation có thể bị mất pointer nhưng vẫn chưa free; nó là leak theo accounting dù chương trình không còn cách truy cập hợp lệ tới block đó.

Do đó, khi dùng từ live memory, cần ghi rõ đang nói về managed live objects, native outstanding allocations, live bytes theo profiler hay một định nghĩa khác.

## 6. Reachable, retained và memory leak

**Reachable object** là object có thể đi tới từ một root thông qua các reference theo mô hình quản lý bộ nhớ. **Retained memory** là lượng bộ nhớ sẽ có thể được giải phóng nếu một reference hoặc owner cụ thể không còn giữ nó, theo cách phân tích của công cụ.

Một object nhỏ có thể giữ một graph lớn:

~~~text
Global cache
    -> one cache entry
        -> response object
            -> large byte buffer
            -> parsed document
                -> many child objects
~~~

Nếu cache giữ entry lâu hơn dự kiến, một reference nhỏ có thể giữ lại hàng trăm MB dữ liệu. Đây là vấn đề retention dù không nhất thiết có allocation rate cao.

Trong managed runtime, object còn reachable sẽ không được GC thu hồi chỉ vì ứng dụng “không còn cần” nó theo ý định nghiệp vụ. Trong native code, object hoặc buffer cần được release theo ownership contract. Memory leak có thể biểu hiện là retained objects tăng, outstanding native allocations tăng hoặc resource không được trả.

## 7. Live heap sau garbage collection

Một heap snapshot trước GC có thể chứa object đã không còn reachable nhưng chưa được thu hồi. Vì vậy, live heap thường được phân tích sau một lần collection phù hợp hoặc theo metric runtime định nghĩa.

Cần lưu ý:

- Không phải mọi runtime đều cho phép ép full GC an toàn trong production.
- Full GC có thể gây pause và thay đổi trạng thái đang quan sát.
- Concurrent/incremental GC có thể khiến thời điểm snapshot và collection semantics phức tạp.
- Finalizer hoặc cleanup queue có thể trì hoãn việc giải phóng.
- Native memory gắn với object managed có thể được release muộn hơn.
- Weak reference, pinning và handle có semantics riêng.

Không nên gọi ép GC chỉ để làm biểu đồ heap giảm rồi kết luận vấn đề đã được giải quyết. Cần quan sát xu hướng live data, allocation rate, GC frequency và retention path.

## 8. Heap used, committed và reserved

Managed runtime thường phân biệt các khái niệm heap:

- **Used:** phần heap đang được runtime tính là đã sử dụng cho object hoặc allocation.
- **Committed:** vùng heap runtime đã cam kết sử dụng, thường tương ứng với vùng được backing theo cơ chế OS/runtime.
- **Reserved:** vùng địa chỉ ảo runtime giữ trước để có thể mở rộng heap.
- **Free within heap:** vùng trống bên trong heap đã được reserve/commit theo semantics của runtime.
- **Live after collection:** phần dữ liệu còn sống sau collection theo cách runtime đo.

Tên và semantics chính xác khác nhau giữa runtime. Không nên so sánh metric “heap used” của hai runtime như thể chúng có cùng cách tính.

Reserved virtual address space không đồng nghĩa đã chiếm RAM. Committed memory cũng không nhất thiết toàn bộ đang resident trong RAM tại thời điểm đọc.

## 9. Native memory và off-heap memory

Một process có thể dùng memory ngoài managed heap:

- Native library allocation.
- Direct/off-heap buffer.
- Memory-mapped file.
- Thread stack.
- JIT code cache.
- Runtime metadata và internal structures.
- GPU/device memory.
- Shared memory hoặc IPC region.

Heap profiler chỉ quan sát managed objects có thể bỏ sót phần lớn các vùng này. Ví dụ, một ứng dụng có managed heap ổn định nhưng direct buffer hoặc native library allocation tăng liên tục.

Cần xác định phạm vi từng công cụ: managed heap, native allocator, process address space, mapped file hay device memory. Không cộng các metric không cùng accounting domain mà không kiểm tra overlap.

## 10. Bộ nhớ ảo và bộ nhớ thường trú

Process làm việc với địa chỉ ảo. OS và phần cứng ánh xạ các trang địa chỉ ảo tới trang vật lý, file-backed page hoặc cơ chế backing khác.

- **Virtual address space:** phạm vi địa chỉ mà process có thể tham chiếu hoặc đã reserve/map.
- **Resident memory:** các trang đang resident trong RAM theo định nghĩa metric OS.
- **Non-resident pages:** trang chưa có trong RAM, có thể cần được nạp từ file/swap hoặc được cấp backing khi truy cập.
- **Committed/backed memory:** bộ nhớ có backing theo cơ chế quản lý của OS; không đồng nghĩa mọi byte đều đang resident.

Một vùng virtual memory 4 GB có thể chỉ có vài MB được chạm tới và resident. Ngược lại, một process có thể có RSS cao do page cache hoặc mapped file, dù live object heap thấp.

## 11. RSS, Working Set, PSS và USS

Các hệ điều hành và công cụ dùng những tên metric khác nhau.

| Metric | Ý nghĩa khái quát | Điểm cần lưu ý |
| --- | --- | --- |
| RSS (Resident Set Size) | Trang của process đang resident | Trang shared thường được tính đầy đủ vào RSS của từng process |
| Working Set | Tập trang resident theo định nghĩa OS, thường gặp trên Windows | Có thể gồm trang private và shareable; semantics phụ thuộc API |
| PSS (Proportional Set Size) | Phân bổ trang shared theo tỷ lệ số process cùng chia sẻ | Hữu ích khi ước lượng phần resident đóng góp của process |
| USS (Unique Set Size) | Trang resident chỉ thuộc riêng process | Không tính phần shared; tên và cách công cụ tính có thể khác |
| VMS/VSZ | Kích thước không gian địa chỉ ảo hoặc vùng mapping | Không phải RAM thực tế |

Không có một metric đơn lẻ trả lời mọi câu hỏi. RSS phù hợp để quan sát resident footprint của một process theo cách OS báo cáo; PSS có thể hữu ích khi nhiều process chia sẻ library/page; USS giúp ước lượng phần resident riêng. Trên nền tảng không cung cấp các metric đó, cần dùng metric tương đương và ghi rõ định nghĩa.

## 12. Shared pages và tránh cộng trùng bộ nhớ

Hai process có thể cùng map một shared library hoặc file-backed page. RSS của mỗi process có thể tính các trang shared đó vào số riêng của process. Nếu cộng RSS của tất cả process, có thể đếm trùng phần RAM vật lý dùng chung.

PSS chia phần trang shared theo số lượng process đang chia sẻ trang đó, theo semantics công cụ. USS chỉ tính phần trang riêng. Các metric này giúp trả lời những câu hỏi khác nhau:

- RSS: mỗi process đang có bao nhiêu trang resident được map?
- PSS: phần resident được phân bổ cho process theo tỷ lệ chia sẻ là bao nhiêu?
- USS: bao nhiêu resident memory chỉ thuộc process đó?

Copy-on-write có thể làm trang từng được chia sẻ trở thành private sau khi một process ghi vào. Khi đó RSS/PSS/USS có thể thay đổi dù ứng dụng không thực hiện allocation object mới.

## 13. File-backed memory và page cache

Memory-mapped file cho phép process truy cập nội dung file qua address space. Các trang file có thể được OS đưa vào RAM khi được truy cập. Một số hệ thống cũng tính page cache vào accounting bộ nhớ ở cấp host hoặc cgroup.

Điều này có thể làm resident footprint tăng khi ứng dụng đọc file lớn, dù managed heap không tăng tương ứng. Một số trang có thể được reclaim khi hệ thống cần RAM; điều đó không nhất thiết có nghĩa application đã giải phóng một object.

Khi phân tích memory, cần phân biệt anonymous memory, file-backed mapping, shared memory và page cache nếu OS cung cấp breakdown. Không nên coi mọi RSS tăng là heap leak.

## 14. Stack, thread và memory mapping khác

Process memory không chỉ gồm heap. Nó còn có:

- Stack của từng thread.
- Thread-local storage.
- Shared libraries và executable mappings.
- JIT code và runtime metadata.
- Memory-mapped file.
- Shared memory.
- Guard pages và vùng địa chỉ reserved.
- Kernel-accounted resource tùy cách đo.

Tăng thread count có thể làm virtual memory tăng do stack reservation, dù các stack chưa dùng hết và resident footprint tăng ít hơn. Ngược lại, thread hoạt động sâu hoặc dùng stack lớn có thể làm resident memory tăng.

Cần quan sát cả số thread, stack size, mapping và process memory thay vì chỉ nhìn heap.

## 15. Allocator có thể giữ memory sau khi free

Khi chương trình free một block, allocator có thể giữ block đó trong arena, cache hoặc free list để phục vụ allocation sau. Nó không nhất thiết trả trang đó ngay về OS.

Vì vậy:

- Outstanding allocations có thể giảm.
- Heap live có thể giảm.
- RSS có thể vẫn cao.
- Allocation tiếp theo có thể tái sử dụng block mà không cần xin thêm memory.
- Một số allocator chỉ release page khi đủ điều kiện hoặc theo policy riêng.

Đây không tự động là leak. Cần phân biệt memory còn được application giữ với memory allocator giữ để tái sử dụng. Tuy nhiên, retention quá lớn hoặc không được giới hạn vẫn có thể gây áp lực lên process/container.

## 16. Fragmentation và memory overhead

**Internal fragmentation** xảy ra khi block được cấp lớn hơn lượng dữ liệu thực dùng. **External fragmentation** xảy ra khi free memory bị chia thành các vùng rời rạc, khó đáp ứng một allocation lớn dù tổng dung lượng trống có thể đủ.

Ngoài payload, mỗi allocation có thể cần metadata, alignment padding, size class rounding hoặc guard region. Do đó tổng allocated bytes theo ứng dụng có thể thấp hơn memory mà allocator quản lý.

Fragmentation có thể khiến heap size hoặc RSS duy trì cao sau khi workload giảm. Cần xem allocator statistics và phân bố kích thước block nếu có; chỉ nhìn số object hoặc live bytes chưa đủ.

## 17. Allocation cao nhưng live memory ổn định

Một workload có thể tạo và hủy nhiều object ngắn hạn. Khi đó:

- Cumulative allocated bytes tăng đều.
- Allocation rate cao.
- Live heap sau GC ổn định.
- GC frequency hoặc allocator activity tăng.
- CPU và memory bandwidth có thể bị tiêu tốn.

Đây là vấn đề allocation churn, không nhất thiết là memory leak. Hướng điều tra là tìm call path tạo object ngắn hạn, kiểm tra buffer reuse/batching, giảm copy hoặc dùng representation gọn hơn. Cần benchmark trước/sau vì pooling object có thể tăng retained memory và lock contention.

## 18. Live memory tăng theo thời gian

Nếu live memory tăng qua nhiều chu kỳ workload tương đương và không trở về mức ổn định, có thể có retention hoặc leak.

Các giả thuyết:

- Cache không có giới hạn hoặc eviction sai.
- Collection giữ reference không cần thiết.
- Listener, callback hoặc subscription không được unregister.
- Queue backlog giữ payload.
- Request context bị lưu vào global state.
- Native allocation không được free.
- Handle hoặc buffer bị giữ qua cancellation/error path.
- Runtime finalizer/cleanup bị backlog.

Để xác nhận, so sánh heap snapshot ở nhiều thời điểm với workload tương đương, xem object count, retained size, dominator/retention path và native allocation tracker. Một snapshot đơn lẻ không đủ chứng minh leak.

## 19. RSS tăng nhưng live heap không tăng

Tình huống này thường gợi ý phần memory ngoài live managed heap hoặc cơ chế backing/allocator:

- Native/off-heap allocation tăng.
- Direct buffer hoặc memory mapping tăng.
- Allocator giữ free pages trong arena.
- File-backed pages hoặc page cache được chạm tới.
- Stack/thread count tăng.
- JIT code cache hoặc runtime metadata tăng.
- Copy-on-write làm shared page thành private.
- Heap committed/reserved thay đổi theo policy runtime.

Cần so sánh process maps, native allocator stats, thread count, mapped files, runtime heap metrics và OS memory breakdown. Không nên kết luận managed object leak chỉ từ RSS.

## 20. Heap tăng nhưng RSS không tăng tương ứng

Heap used hoặc committed có thể tăng trong khi RSS thay đổi ít nếu:

- Runtime reserve địa chỉ ảo trước.
- Trang chưa được chạm tới nên chưa resident.
- Heap metric tính vùng free/committed theo cách không đồng nghĩa resident.
- Trang vừa bị reclaim hoặc swap.
- Sampling của các metric diễn ra ở thời điểm khác nhau.

Điều này không có nghĩa heap growth vô hại. Nó chỉ cho thấy heap metric và resident metric đo những lớp khác nhau. Cần xem live data, committed/reserved, page faults và memory pressure để hiểu tác động thực tế.

## 21. Garbage collection, allocator và resident footprint

GC có thể thu hồi object unreachable nhưng không nhất thiết trả toàn bộ heap segment về OS ngay. Runtime có thể giữ heap committed để tái sử dụng, hoặc chỉ release trong điều kiện nhất định.

Tương tự, native allocator có thể giữ arena sau free. Vì vậy, đường biểu diễn live heap có thể giảm sau GC trong khi RSS chỉ giảm ít hoặc không giảm.

Không nên ép GC định kỳ chỉ để làm RSS thấp hơn nếu điều đó làm tăng pause hoặc CPU. Cần đánh giá toàn bộ trade-off: allocation rate, live heap, GC time, committed heap, RSS và throughput.

## 22. Container memory và giới hạn cgroup

Trong container, giới hạn memory có thể được áp dụng ở cấp cgroup hoặc cơ chế tương đương. Metric container có thể bao gồm nhiều thành phần ngoài RSS của một process, chẳng hạn anonymous memory, file cache và một số kernel-accounted memory tùy phiên bản/cấu hình.

Vì vậy, tổng RSS của các process trong container có thể không bằng memory usage mà container runtime hoặc cgroup báo cáo. Shared pages có thể bị cộng nhiều lần trong tổng RSS; page cache và kernel memory có thể được tính ở cgroup nhưng không xuất hiện như heap của process.

Khi điều tra container:

- Xác định memory limit và memory usage theo cgroup.
- Xem breakdown anonymous/file/kernel nếu nền tảng cung cấp.
- Kiểm tra OOM event và memory pressure.
- Xác định process nào tiêu thụ memory.
- Kiểm tra sidecar, helper và child process.
- Phân biệt memory limit với request/reservation.
- Ghi rõ cgroup version và nguồn metric.

Không nên tăng limit chỉ dựa trên một RSS snapshot nếu chưa xác định thành phần đang tiêu thụ memory.

## 23. Peak, high-water mark và xu hướng

Memory có thể dao động mạnh theo workload. Một snapshot tại thời điểm hiện tại không thể hiện peak trong quá khứ.

Các metric hữu ích:

- Current allocated/outstanding bytes.
- Current live heap.
- Current RSS/working set/PSS/USS.
- Peak RSS hoặc high-water mark.
- Heap committed/reserved.
- Allocation rate.
- GC count/time và pause duration.
- Native allocation bytes.
- Thread count và stack footprint.
- Container/cgroup memory current, peak và limit.

Cần ghi timestamp và window của mỗi metric. Peak có thể được reset khi process restart hoặc theo semantics OS. So sánh hai process cần biết tuổi process và giai đoạn workload.

## 24. Chụp snapshot và tác động của công cụ đo

Heap dump, memory snapshot và allocation tracing có thể tiêu tốn memory, CPU và thời gian. Một số runtime cần pause hoặc synchronize threads để tạo snapshot nhất quán; file dump có thể lớn gần bằng heap hoặc hơn tùy format.

Trước khi thu thập:

- Chọn process và thời điểm có ý nghĩa.
- Kiểm tra free disk và memory headroom.
- Ước lượng pause/overhead theo công cụ.
- Dùng sampling hoặc trigger khi có thể.
- Bảo vệ dump vì có thể chứa secret và dữ liệu người dùng.
- Giới hạn quyền truy cập và retention.
- Không tạo nhiều dump đồng thời trên toàn fleet khi hệ thống đang quá tải.

Một snapshot là ảnh chụp tại một thời điểm. Để xác định xu hướng hoặc leak, thường cần nhiều snapshot được thu thập trong điều kiện tương đương.

## 25. Công cụ và nguồn dữ liệu theo lớp memory

| Câu hỏi | Nguồn dữ liệu phù hợp |
| --- | --- |
| Allocation call path nào tạo nhiều byte? | Allocation profiler hoặc runtime allocation events |
| Object nào còn sống sau GC? | Managed heap snapshot/profile |
| Native allocation nào chưa được free? | Native allocator profiler, heap tracker |
| Process có bao nhiêu trang resident? | OS process memory metrics |
| Shared memory được phân bổ thế nào? | PSS/USS hoặc công cụ tương đương |
| Vùng memory nào đang được map? | Process memory map |
| Container gần chạm limit chưa? | Cgroup/container memory metrics |
| Có memory pressure hoặc paging không? | OS pressure, page fault, swap metrics |
| Thread/stack có tăng không? | Thread inventory và process mappings |

Trên Linux, **/proc/PID/status**, **smaps** hoặc **smaps_rollup** có thể cung cấp process memory details; công cụ **pmap** hiển thị mapping theo khả năng hệ thống. Trên Windows, Process/Performance counters và công cụ hệ thống có thể báo working set, private bytes hoặc commit. Trên macOS, công cụ như Activity Monitor và **vmmap** cung cấp những góc nhìn khác nhau. Tên, quyền truy cập và semantics thay đổi theo phiên bản OS.

Luôn ghi tên metric và nguồn thu thập. Không đổi nhãn RSS thành “heap” hoặc coi private bytes là live objects.

## 26. Quy trình điều tra memory growth

1. Xác định process, container/instance, build và runtime version.
2. Ghi workload, concurrency, uptime và thời điểm đo.
3. Thu thập allocation rate, outstanding bytes và live heap nếu có.
4. Thu thập RSS/working set, PSS/USS hoặc metric OS tương đương.
5. Ghi heap used/committed/reserved và native/off-heap usage.
6. Quan sát GC/allocator activity, thread count, stack và memory mapping.
7. So sánh snapshot ở nhiều thời điểm với workload tương đương.
8. Kiểm tra retention path, cache, queue, callback và resource lifecycle.
9. Kiểm tra file-backed memory, page cache và cgroup accounting.
10. Đo lại sau thay đổi và xác nhận cả live memory lẫn resident footprint.
11. Lưu build ID, profiler settings, symbol và metric definitions để tái phân tích.

## 27. Bảo mật và quyền riêng tư khi thu thập memory data

Heap dump và process memory snapshot có thể chứa:

- Password, token và private key.
- Request/response payload.
- Dữ liệu cá nhân hoặc thông tin tenant.
- Query, URL và credential.
- Internal path, topology và cấu hình.
- Nội dung file hoặc message đang xử lý.

Cần giới hạn ai có thể tạo và đọc dump, mã hóa khi lưu/truyền, lưu ở nơi có access control, đặt retention ngắn phù hợp và xóa an toàn theo policy. Không đưa dump lên ticket hoặc hệ thống chia sẻ công khai.

Profiler native hoặc công cụ đọc process memory có thể cần quyền cao. Chỉ cấp quyền cần thiết và ghi audit cho thao tác thu thập.

## 28. Những nhầm lẫn cần tránh

**“Allocated bytes tăng nghĩa là memory leak.”** Không. Cumulative allocation và allocation rate có thể tăng dù object được giải phóng đều đặn.

**“Live heap bằng RSS.”** Không. RSS còn có native memory, stack, mapped file, shared pages và nhiều vùng khác.

**“Object unreachable thì RSS giảm ngay.”** Không. GC, allocator và OS có thể giữ vùng memory để tái sử dụng.

**“Free nghĩa là trả RAM về OS.”** Không. Allocator có thể giữ block hoặc page trong arena/cache.

**“Vùng virtual memory lớn nghĩa là process đang dùng từng ấy RAM.”** Không. Nhiều vùng có thể chưa resident hoặc chỉ được reserve.

**“RSS của các process cộng lại bằng RAM thực dùng.”** Không nhất thiết. Shared pages có thể bị đếm lặp; cgroup còn có thể tính các loại memory khác.

**“Heap snapshot trước GC cho biết live objects chính xác.”** Không. Snapshot và GC semantics cần được hiểu; object chưa thu hồi có thể đã unreachable.

**“RSS tăng chắc chắn do managed heap.”** Không. Native allocation, mapping, stack, page cache hoặc thread count có thể là nguyên nhân.

**“GC thường xuyên luôn giải quyết memory growth.”** Không. Nếu object vẫn reachable hoặc native memory tăng, GC không giải quyết nguyên nhân.

**“Một snapshot đủ chứng minh leak.”** Không. Cần xu hướng qua nhiều thời điểm và workload tương đương.

**“Container memory bằng RSS của process chính.”** Không. Sidecar, page cache và accounting cgroup có thể làm số liệu khác nhau.

## 29. Ghi nhớ

Bộ nhớ cấp phát, bộ nhớ còn sống và bộ nhớ thường trú mô tả ba lớp khác nhau của hành vi memory:

1. **Allocated:** lượng allocation đã xảy ra, tốc độ cấp phát hoặc lượng allocation còn outstanding; phải nói rõ loại metric.
2. **Live:** object/allocation còn được giữ theo mô hình quản lý bộ nhớ; trong managed runtime thường xem reachability sau GC, còn native allocation dựa trên ownership/free accounting.
3. **Resident:** trang địa chỉ của process đang hiện diện trong RAM theo metric OS; có thể gồm heap, native memory, stack, mapping và shared pages.

Khi đọc số liệu, hãy phân biệt cumulative allocation với outstanding bytes, live heap với retained memory, reserved/committed với resident, RSS với PSS/USS và process metrics với cgroup accounting. Kết hợp profiler, heap snapshot, native allocator stats và OS memory metrics để tìm nguyên nhân.

Mục tiêu không phải làm một con số memory luôn thấp nhất. Mục tiêu là hiểu dữ liệu nào đang được giữ, vùng nhớ nào đang chiếm RAM, allocation nào tạo áp lực và thành phần nào chịu trách nhiệm. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
