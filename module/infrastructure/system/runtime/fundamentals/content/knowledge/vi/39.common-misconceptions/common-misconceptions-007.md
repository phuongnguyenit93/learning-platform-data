# Đã giải phóng dữ liệu không có nghĩa bộ nhớ thường trú giảm ngay

## 1. Vì sao bộ nhớ không giảm ngay sau khi giải phóng dữ liệu?

Một chương trình vừa xử lý xong một lượng dữ liệu lớn. Nó đã bỏ tham chiếu tới các object, gọi hàm giải phóng, hoặc kết thúc một batch. Tuy nhiên, số bộ nhớ thường trú mà hệ điều hành báo cáo (RSS hoặc working set) vẫn gần như không đổi. Điều này thường khiến người vận hành nghĩ rằng chương trình bị memory leak.

Nhận định đó có thể đúng, nhưng không thể kết luận chỉ từ RSS. Việc giải phóng dữ liệu ở tầng ứng dụng, thu hồi vùng nhớ ở allocator/runtime và trả trang nhớ cho hệ điều hành là các bước khác nhau. Một block có thể đã được đánh dấu là không còn được sử dụng nhưng vẫn nằm trong arena hoặc heap segment để lần cấp phát tiếp theo tái sử dụng. Một runtime có garbage collector có thể đã thu hồi object nhưng giữ lại heap segment. Hệ điều hành cũng có thể tiếp tục giữ các trang đang resident cho đến khi có áp lực bộ nhớ hoặc một cơ chế reclaim phù hợp.

Vì vậy, **đã giải phóng dữ liệu không đồng nghĩa RSS phải giảm ngay**. Cần phân biệt:

- Dữ liệu/object còn được chương trình sử dụng hay không.
- Allocator/runtime có thể tái sử dụng vùng nhớ đó hay chưa.
- Vùng địa chỉ ảo đã được decommit/unmap hay chưa.
- Các trang vật lý còn resident trong working set/RSS hay đã được reclaim.
- Bộ nhớ được báo cáo thuộc riêng process, được chia sẻ hay được tính vào container/cgroup.

Bài thuộc chương **Ngộ nhận thường gặp** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các ví dụ áp dụng cho native process, managed runtime, interpreter, VM, service, worker và ứng dụng đa nền tảng.

Sau bài này, người học có thể:

- Phân biệt logical release, allocator free, decommit/unmap và OS page reclaim.
- Hiểu virtual address space, committed memory, resident memory, RSS và working set.
- Giải thích vì sao allocator giữ vùng nhớ để tái sử dụng.
- Phân biệt GC đã thu hồi object với runtime trả heap segment cho OS.
- Nhận diện fragmentation, cache, pool và high-water mark.
- Hiểu ảnh hưởng của memory mapping, shared pages và file-backed pages.
- Phân biệt memory leak với memory retention hoặc allocator caching.
- Đọc các chỉ số memory theo đúng phạm vi và semantics.
- Thiết kế phép đo trước/sau khi workload kết thúc để xác định memory có thực sự bị giữ lại hay không.

## 2. Bốn tầng của một thao tác giải phóng

Khi chương trình bỏ một vùng nhớ, cần xem ít nhất bốn tầng:

1. **Application/object lifetime:** chương trình không còn cần dữ liệu hoặc object đó.
2. **Allocator/runtime ownership:** allocator hoặc runtime đánh dấu block là free/unreachable và có thể tái sử dụng.
3. **Virtual memory management:** allocator có thể giữ mapping, decommit một phần hoặc unmap vùng địa chỉ.
4. **Physical residency:** hệ điều hành quản lý trang vật lý đang resident, có thể giữ, reclaim, page out hoặc loại khỏi working set.

~~~mermaid
flowchart TD
    A["Application no longer needs data"]
    B["Allocator / runtime reclaims block"]
    C["Block may be reused internally"]
    D["Allocator may decommit / unmap pages"]
    E["OS updates resident working set"]
    F["RSS / working set may decrease"]
    A --> B
    B --> C
    B --> D --> E --> F
    C -.-> G["RSS can remain unchanged"]
~~~

Nhánh tái sử dụng giải thích vì sao RSS có thể giữ nguyên dù chương trình đã giải phóng nhiều block. Lần cấp phát sau có thể dùng lại vùng nhớ cũ mà không cần xin thêm trang từ hệ điều hành.

## 3. Logical release không phải physical release

**Logical release** có nghĩa chương trình không còn xem dữ liệu là đang được sử dụng. Ví dụ, object không còn reference sống, block được trả về allocator, hoặc một buffer được đánh dấu có thể tái sử dụng.

**Physical release** trong ngữ cảnh vận hành thường ám chỉ trang nhớ không còn resident trong working set/RSS hoặc đã được trả về hệ điều hành. Đây là kết quả ở tầng khác và có thể diễn ra muộn hơn, theo policy riêng.

Một block đã free có thể:

- Nằm trong free list của allocator.
- Được giữ trong thread cache hoặc arena.
- Thuộc một heap segment vẫn còn block đang dùng.
- Có virtual address mapping vẫn tồn tại.
- Có trang vật lý vẫn resident.

Các trạng thái này không mâu thuẫn. Allocator giữ memory thường là một chiến lược hiệu năng: tái sử dụng block nhanh hơn việc gọi OS để unmap rồi map lại.

## 4. Phân biệt virtual memory, committed memory và resident memory

Các công cụ hệ điều hành báo nhiều đại lượng khác nhau:

| Đại lượng | Ý nghĩa khái quát | Không nên hiểu là |
| --- | --- | --- |
| Virtual address space / VAS | Phạm vi địa chỉ ảo process có mapping hoặc reservation. | Lượng RAM vật lý đang dùng. |
| Committed memory | Lượng memory mà OS/runtime đã cam kết backing theo semantics nền tảng. | Toàn bộ trang đang resident. |
| RSS / resident set | Các trang đang resident và được tính vào process theo cách OS báo cáo. | Tổng lượng object còn sống. |
| Working set | Tập trang hiện resident trong working set của process trên Windows. | Toàn bộ memory đã reserve/commit. |
| Private bytes / private commit | Bộ nhớ commit riêng của process theo định nghĩa nền tảng/công cụ. | RSS hoặc heap live size. |
| Heap live bytes | Ước lượng dữ liệu/object còn sống trong heap runtime/allocator. | Tổng memory process hoặc RSS. |

Tên gọi và cách tính khác nhau giữa Linux, Windows, macOS, runtime và công cụ. Khi đọc dashboard, phải xem metric được lấy từ đâu và định nghĩa chính xác của nó.

## 5. Vì sao RSS có thể giữ nguyên?

Một số nguyên nhân phổ biến:

- Allocator giữ các block free để tái sử dụng.
- Heap segment vẫn chứa một số block đang dùng nên không thể trả cả segment.
- Runtime giữ các GC heap segment sau collection.
- Trang free nằm xen kẽ với trang còn live, khiến allocator không thể unmap vùng liên tục.
- Cache hoặc object pool chủ động giữ dữ liệu.
- Thread cache/arena chưa trả block về allocator trung tâm.
- Memory mapping hoặc file-backed page vẫn còn trong working set.
- OS chưa có nhu cầu reclaim trang.
- Metric RSS có độ trễ, cách lấy mẫu hoặc semantics riêng.

RSS ổn định sau một đợt tải không tự chứng minh có leak. Cần xem xu hướng qua nhiều chu kỳ workload và đối chiếu live heap, allocator statistics, mapping cùng memory pressure.

## 6. Allocator giữ vùng nhớ để tái sử dụng

Allocator là thành phần cấp phát và thu hồi block memory cho chương trình. Khi một block được free, allocator thường không cần trả ngay page đó cho OS. Nó có thể:

- Đưa block vào free list hoặc bin theo kích thước.
- Giữ block trong cache riêng của thread.
- Giữ một arena để giảm contention giữa các thread.
- Gộp các block liền kề khi có thể.
- Dùng block cho lần allocation tiếp theo.
- Trả page/segment về OS khi đạt điều kiện hoặc khi được yêu cầu.

Giữ memory có thể giúp giảm syscall, giảm chi phí map/unmap và tăng tốc allocation. Đổi lại, RSS hoặc committed memory có thể cao hơn lượng dữ liệu ứng dụng đang dùng.

## 7. Heap segment và arena

Allocator thường quản lý memory theo vùng lớn (segment, arena, slab, page run hoặc tên tương tự), sau đó chia thành các block nhỏ.

Nếu một segment chứa 1.000 block và chỉ còn 1 block đang live, allocator có thể không trả toàn bộ segment về OS. Nó cần giữ block live hợp lệ; các block free còn lại có thể được tái sử dụng.

Nhiều allocator dùng nhiều arena hoặc per-thread cache để tăng khả năng mở rộng khi có nhiều thread. Điều này giảm lock contention nhưng có thể làm memory phân tán ở nhiều nơi và khó thu hồi ngay sau burst.

## 8. Fragmentation: đã free nhưng khó trả page

**Fragmentation** là tình trạng vùng nhớ rảnh bị chia thành các mảnh hoặc không nằm ở vị trí thuận lợi để đáp ứng yêu cầu cấp phát/thu hồi.

Hai dạng thường được phân biệt:

- **Internal fragmentation:** block được cấp lớn hơn nhu cầu thực, phần dư bên trong block không dùng được cho allocation khác.
- **External fragmentation:** tổng memory free đủ lớn nhưng bị chia thành nhiều khoảng nhỏ, không tạo thành vùng liên tục phù hợp.

Ví dụ, một heap segment có các page xen kẽ block live và free. Các block free có thể được allocator dùng lại, nhưng page không thể unmap vì vẫn chứa dữ liệu live.

~~~mermaid
flowchart TD
    A["Heap segment"]
    B["Live block"]
    C["Free block"]
    D["Live block"]
    E["Free block"]
    F["Segment still contains live data"]
    G["Whole pages cannot be returned yet"]
    A --> B
    A --> C
    A --> D
    A --> E
    B --> F
    D --> F
    F --> G
~~~

Fragmentation có thể làm RSS cao dù tổng free bytes trong allocator cũng cao. Chỉ số heap free bytes và RSS trả lời hai câu hỏi khác nhau.

## 9. Tại sao allocator không trả memory sau mỗi free?

Trả memory về OS có chi phí:

- Cần gọi API quản lý virtual memory.
- Có thể phải thay đổi page table/mapping.
- Lần allocation sau có thể phải xin page lại.
- Có thể tăng system call và lock contention.
- Có thể làm heap phân mảnh hoặc locality kém.
- Có thể gây biến động latency.

Allocator thường cân bằng giữa giữ memory để tái sử dụng và trả memory để giảm footprint. Chính sách phụ thuộc kích thước block, layout page, mức phân mảnh, số thread, thời gian idle và implementation.

Vì vậy, việc RSS giảm ngay sau mỗi thao tác free không phải một hợp đồng chung của mọi allocator.

## 10. Garbage collection đã thu hồi object nhưng heap vẫn giữ memory

Trong managed runtime, garbage collector xác định object không còn reachable theo mô hình reference/liveness của runtime và thu hồi vùng heap mà object chiếm.

Sau collection:

- Object đã chết có thể không còn được tính vào live heap.
- Khoảng trống có thể được dùng cho object mới.
- Runtime có thể giữ các heap segment để tránh cấp phát lại từ OS.
- Một số segment có thể được trả/decommit khi đủ điều kiện.
- RSS có thể giảm, giữ nguyên hoặc thay đổi theo hướng khác.

Do đó, “GC đã chạy” không đồng nghĩa “RSS phải giảm”. Hãy phân biệt live bytes, heap committed/reserved, heap capacity và process resident memory.

## 11. GC có thể thu hồi logical object mà chưa trả page

GC thường hoạt động theo vùng hoặc segment. Một collection có thể làm nhiều object trở thành garbage, nhưng segment vẫn chứa object sống hoặc vùng trống được giữ để phục vụ allocation tiếp theo.

Một số collector ưu tiên throughput và giữ heap đã mở rộng để tránh phải mở rộng lại ở chu kỳ sau. Một số collector có thể decommit hoặc unmap các vùng trống khi memory pressure tăng hoặc theo policy. Hành vi cụ thể phụ thuộc runtime, collector, cấu hình và workload.

## 12. Finalizer, resource cleanup và object lifetime

Một object không còn được ứng dụng tham chiếu chưa chắc tài nguyên bên ngoài được giải phóng ngay. Runtime có thể xử lý finalization hoặc cleanup bất đồng bộ.

Cần phân biệt:

- Object không còn reachable.
- Finalizer/cleanup callback đã chạy.
- Native allocation hoặc OS handle đã được release.
- Allocator đã tái sử dụng block.
- OS đã reclaim page.

File handle, socket, GPU buffer, memory mapping hoặc native allocation có thể có vòng đời riêng. Không nên dựa vào thời điểm GC để giải phóng tài nguyên cần được đóng một cách xác định.

## 13. Reference còn sống khiến object chưa được thu hồi

Nếu object vẫn reachable qua một root, GC phải xem nó còn sống. Root có thể là:

- Stack/local variable còn được runtime xem là live.
- Static/global reference.
- Cache hoặc registry.
- Callback/subscription.
- Task/future đang chờ.
- Thread-local storage.
- Native handle/reference được giữ qua interop.

Một cache không có giới hạn, event subscription không được hủy hoặc closure giữ object lớn có thể khiến memory tăng thật sự. Đây là retention ở tầng object, khác với allocator giữ block đã free.

## 14. Native allocation nằm ngoài managed heap

Một process dùng managed runtime có thể còn memory từ:

- Native library.
- Direct/off-heap buffer.
- Memory-mapped file.
- GPU/accelerator resource.
- Thread stack.
- JIT code cache.
- Runtime metadata và internal allocator.
- Shared library và shared memory.

GC heap giảm không bảo đảm RSS giảm nếu native allocation hoặc các vùng memory khác vẫn tăng. Cần đo cả managed heap lẫn native/process memory.

## 15. Cache và object pool chủ động giữ memory

Cache giữ dữ liệu để giảm truy cập chậm; object pool giữ object/buffer để tái sử dụng và tránh allocation lặp lại.

Các cơ chế này có thể làm memory ổn định ở mức cao sau khi tải giảm. Đó có thể là hành vi có chủ đích nếu có:

- Capacity limit.
- Eviction/expiration policy.
- Pool maximum size.
- Idle cleanup.
- Metrics về entry count và retained bytes.

Nếu không có giới hạn hoặc cleanup, cache/pool có thể trở thành nguồn memory growth. “Đang được giữ để tái sử dụng” chỉ là giải thích hợp lý khi có policy và số liệu chứng minh.

## 16. High-water mark và memory plateau

**High-water mark** là mức sử dụng memory cao nhất đã đạt trong một giai đoạn. Sau khi workload lớn kết thúc, allocator/runtime có thể giữ vùng nhớ đã xin để phục vụ lần sau.

Nếu workload lặp lại:

- Lần đầu memory tăng mạnh.
- Sau khi dữ liệu được giải phóng, RSS giảm một phần hoặc giữ nguyên.
- Các lần workload tương tự tiếp theo không làm RSS tăng thêm đáng kể.
- Live heap trở về gần mức nền.

Đây có thể là memory plateau do allocator/cache/runtime giữ capacity, không nhất thiết là leak.

Ngược lại, nếu mỗi chu kỳ workload làm live bytes hoặc retained memory tăng đều và không ổn định, cần điều tra retention/leak.

## 17. Phân biệt leak, retention, fragmentation và caching

| Hiện tượng | Dấu hiệu chính | Cần kiểm tra |
| --- | --- | --- |
| **Memory leak** | Bộ nhớ không còn cần thiết vẫn bị giữ/mất khả năng thu hồi; xu hướng tăng qua workload lặp. | Retaining references, native allocation, ownership/lifetime. |
| **Memory retention** | Object vẫn reachable do cache, registry, callback hoặc root. | Reference path, cache policy, subscription/task lifetime. |
| **Allocator caching** | Block đã free nhưng allocator giữ để reuse; live bytes giảm nhưng RSS có thể giữ. | Allocator stats, free bytes, arena/thread cache. |
| **Fragmentation** | Có nhiều free bytes nhưng page/segment khó trả hoặc block lớn khó cấp. | Heap layout, size classes, page occupancy. |
| **High-water mark** | RSS tăng tới một mức rồi plateau khi workload lặp lại. | Live heap và RSS sau nhiều chu kỳ tương đương. |
| **Cache growth** | Entry/retained bytes tăng theo traffic hoặc key diversity. | Entry count, eviction, TTL và size limit. |

Những hiện tượng này có thể cùng xuất hiện. Một memory leak thật có thể bị che bởi allocator caching; một cache có chủ đích có thể giữ memory nhưng không phải leak nếu có giới hạn rõ.

## 18. Virtual address space không phải RAM

Process có thể reserve một vùng địa chỉ ảo lớn mà chưa sử dụng hoặc chưa có trang vật lý tương ứng. Address space cho phép process có một layout thuận tiện; nó không đồng nghĩa mọi byte đã chiếm RAM.

Tương tự, một mapping có thể có virtual address nhưng các page chỉ được materialize khi truy cập (demand paging). Vì vậy:

- VAS lớn không đồng nghĩa RSS lớn.
- RSS lớn không cho biết toàn bộ heap live bytes.
- Commit lớn không đồng nghĩa mọi page đang resident.
- Unmap một vùng có thể giảm VAS/commit và làm resident pages được giải phóng, nhưng semantics tùy OS/API.

## 19. OS page reclaim và working set

Hệ điều hành quản lý trang nhớ resident và có thể thay đổi working set của process. Khi memory pressure tăng, OS có thể:

- Loại trang file-backed sạch khỏi RAM vì có thể đọc lại từ file.
- Page out hoặc swap một số trang anonymous theo policy.
- Thu hồi trang được chia sẻ hoặc cache khi phù hợp.
- Giảm working set mà không thay đổi toàn bộ virtual mapping của process.

Vì vậy, RSS/working set có thể giảm dù ứng dụng không gọi free thêm. Ngược lại, RSS có thể chưa giảm ngay sau free vì OS chưa cần reclaim hoặc allocator vẫn giữ mapping.

## 20. File-backed pages, page cache và shared memory

Memory mapping file hoặc shared library có thể làm một phần RSS được tính vào process khi các page được truy cập. Các page này có thể được chia sẻ với process khác hoặc được backing bởi file.

Điều cần nhớ:

- RSS có thể tính cả shared pages theo cách riêng của OS.
- Tổng RSS của nhiều process có thể đếm lặp shared pages.
- PSS (proportional set size) phân bổ một phần shared page cho mỗi process trên các công cụ hỗ trợ.
- File-backed clean pages có thể được reclaim và đọc lại từ file.
- Shared memory có thể còn resident vì process khác vẫn sử dụng.

Không nên cộng RSS của mọi process rồi coi đó là lượng RAM vật lý duy nhất đã dùng; shared memory có thể bị đếm nhiều lần.

## 21. Linux: RSS, PSS, VSS và cgroup memory

Trên Linux, các công cụ có thể cung cấp:

- **VmSize/VSS:** kích thước address space được báo theo cách của procfs/tool.
- **VmRSS/RSS:** resident pages được tính cho process.
- **PSS:** chia tỷ lệ shared pages giữa các mapping/process.
- **Private clean/dirty:** trang private theo trạng thái clean/dirty trong một số báo cáo.
- **cgroup memory.current:** mức memory được tính cho cgroup theo cấu hình/kernel, có thể bao gồm anonymous memory, page cache và một số kernel memory.

`/proc/<pid>/status`, `smaps`/`smaps_rollup`, `pmap` và cgroup files cung cấp các góc nhìn khác nhau. Không nên coi một field là “tổng memory thật” cho mọi mục tiêu.

## 22. Windows: Working Set, Private Bytes và Commit

Trên Windows, các công cụ thường hiển thị:

- **Working Set:** các trang hiện đang resident trong working set của process.
- **Private Working Set:** phần working set riêng, không được chia sẻ theo cách tính của công cụ.
- **Private Bytes:** committed memory riêng của process theo bộ đếm phổ biến.
- **Virtual Size:** phạm vi địa chỉ ảo được báo.
- **Commit Size:** lượng commit liên quan theo semantics hệ thống.

Working set có thể giảm do OS trim process working set, trong khi Private Bytes vẫn giữ nguyên. Điều này không nhất thiết có nghĩa allocator đã trả virtual memory; trang có thể chỉ bị loại khỏi working set và được page-in lại khi truy cập.

Tên cột trong Task Manager, Process Explorer, Performance Monitor và API có thể khác nhau. Cần xem định nghĩa metric thay vì so sánh các số có tên gần giống.

## 23. macOS và các chỉ số memory

macOS cung cấp nhiều góc nhìn như resident size, physical footprint, compressed memory, virtual size và memory pressure. Các chỉ số không thể thay thế nhau.

Memory compression có thể giữ nội dung trang trong RAM ở dạng nén, làm thay đổi quan hệ giữa lượng dữ liệu logic và physical footprint. Memory pressure thể hiện trạng thái hệ thống tổng thể tốt hơn việc chỉ nhìn một con số RSS của process.

Khi so sánh giữa các OS, hãy dùng metric có semantics gần tương đương và ghi rõ công cụ/phiên bản.

## 24. Decommit, unmap và release-to-OS

Allocator/runtime có thể dùng các thao tác khác nhau:

- **Free block:** trả block về allocator để reuse.
- **Decommit:** giữ/reserve địa chỉ ảo nhưng bỏ backing/commit của một vùng theo semantics OS.
- **Unmap/release:** gỡ mapping hoặc trả vùng địa chỉ ảo.
- **Advise/reclaim hint:** báo OS rằng một số page có thể được discard/reclaim hoặc không cần giữ resident.

Các thao tác này không giống nhau và không phải allocator nào cũng thực hiện sau mỗi free. Một allocator có thể chỉ trả page khi segment đủ trống, khi vượt ngưỡng cache hoặc khi nhận memory pressure.

## 25. Ví dụ API ở các nền tảng

Tên API và semantics khác nhau:

- Trên POSIX, `free()` trả block về allocator; `munmap()` gỡ mapping; `madvise()` đưa ra hint hoặc yêu cầu liên quan tới page theo loại advice và OS.
- Trên Windows, `HeapFree()` trả block về heap manager; `VirtualFree()` với flags phù hợp có thể decommit hoặc release vùng virtual memory.
- Managed runtime có thể cung cấp API GC/heap policy riêng, nhưng không phải lúc nào cũng có API đảm bảo RSS giảm tức thì.

Không nên gọi API low-level để ép RSS giảm khi chưa hiểu heap ownership, mapping và tác động tới latency. Một thao tác trim có thể làm lần allocation sau chậm hơn hoặc gây fragmentation/commit churn.

## 26. Ví dụ Linux allocator giữ memory

Một allocator native có thể lấy page từ OS, chia thành block, rồi giữ các block free trong arena hoặc thread cache. Khi chương trình gọi `free()`, block trở thành khả dụng cho lần allocation sau.

Một số allocator có cơ chế trim hoặc trả page khi vùng đủ trống; ví dụ glibc có cơ chế như `malloc_trim()` trong một số trường hợp. Đây là chi tiết implementation, không phải hợp đồng chung của `free()` và không bảo đảm mọi RSS sẽ giảm theo đúng số byte đã free.

Các allocator khác có chiến lược arena, span, slab hoặc decay khác nhau. Kết quả phụ thuộc allocator version, allocation size pattern, thread count và workload.

## 27. Memory pressure và hành vi trả memory

Allocator/runtime có thể giữ memory khi hệ thống còn dư tài nguyên để tái sử dụng nhanh. Khi nhận tín hiệu memory pressure hoặc đạt ngưỡng nội bộ, nó có thể:

- Giảm cache hoặc pool.
- Trả một số page/segment.
- Decommit hoặc unmap vùng trống.
- Chạy GC/compaction theo policy.
- Giảm kích thước heap target.

Không phải runtime nào cũng phản ứng giống nhau. Một số runtime có policy tự động; một số cần cấu hình; một số chỉ trả một phần memory; một số không thể compact một số vùng do pinning hoặc native pointer.

## 28. Container memory accounting

Trong container, số memory được báo có thể không chỉ là heap của một process. Cgroup/container accounting có thể tính:

- Anonymous memory của process.
- File cache/page cache liên quan.
- Shared memory.
- Một phần kernel memory hoặc socket buffer tùy kernel/configuration.
- Memory của tất cả process trong cgroup.

Do đó, RSS của process chính có thể giảm nhưng container memory vẫn cao vì page cache hoặc process con. Ngược lại, cgroup memory không nhất thiết bằng tổng RSS của các process.

Khi container chạm limit, cần xem memory.current, memory.stat, process RSS/PSS, page cache và OOM events theo kernel/cgroup version.

## 29. Khi process kết thúc, memory được xử lý ra sao?

Khi process kết thúc bình thường hoặc bị kill, OS thu hồi address space và các resource gắn với process theo cơ chế hệ thống. Điều này không có nghĩa mọi dữ liệu đã được ghi ra disk hoặc mọi shared resource đã biến mất:

- File đã ghi cần được flush theo semantics phù hợp.
- Shared memory có thể còn được process khác sử dụng.
- File mapping được process khác giữ vẫn tồn tại.
- External resource có thể cần protocol cleanup riêng.
- Data trong remote service không bị xóa chỉ vì client process kết thúc.

Với process con, daemon hoặc service worker, cần xem vòng đời của từng process thay vì chỉ nhìn process cha.

## 30. Đo memory theo nhiều lớp

Một phép đo có ích nên thu thập ít nhất một số lớp sau:

| Lớp | Chỉ số ví dụ | Câu hỏi |
| --- | --- | --- |
| Application | Số record/object, cache entries, buffer capacity | Ứng dụng còn giữ dữ liệu nào? |
| Managed heap | Live bytes, heap size, GC count/pause | Object nào còn reachable? |
| Native allocator | Allocated/free bytes, arena, fragmentation | Block đã free có được allocator giữ không? |
| Process/OS | RSS, PSS, working set, private bytes, commit | Process đang map/commit/resident bao nhiêu? |
| Container/host | cgroup memory, page cache, memory pressure | Workload chiếm tài nguyên hệ thống ra sao? |

Không phải runtime/OS nào cũng cung cấp mọi metric. Ghi nguồn và semantics của từng chỉ số.

## 31. Quy trình kiểm tra sau khi workload kết thúc

Để biết memory có thực sự được thu hồi hay không:

1. Đo baseline khi process ở trạng thái idle.
2. Chạy workload có kích thước và thời lượng đã xác định.
3. Ghi live heap, allocator stats và process/OS memory.
4. Kết thúc workload và chờ cleanup/GC theo policy được định nghĩa.
5. Đo lại nhiều lần theo cùng khoảng thời gian.
6. Lặp workload tương tự để xem RSS tăng tiếp hay plateau.
7. So sánh live bytes, retained objects, free allocator bytes và RSS.
8. Kiểm tra cache/pool, thread, mapping và native allocation.

~~~mermaid
flowchart TD
    A["Measure idle baseline"]
    B["Run representative workload"]
    C["Measure peak memory"]
    D["Release workload data / cleanup"]
    E["Wait for defined GC / allocator settling"]
    F["Measure live heap + allocator + RSS"]
    G{"Memory grows on repeated cycles?"}
    H["Plateau: inspect caches / allocator retention"]
    I["Growth: inspect retained objects / native leaks"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"No, stabilizes"| H
    G -->|"Yes, keeps rising"| I
~~~

Không ép GC hoặc trim allocator ngay từ đầu nếu mục tiêu là hiểu hành vi production tự nhiên. Có thể thực hiện một phép đo bổ sung với explicit collection/trim để phân biệt nguyên nhân, nhưng phải ghi rõ đây là một điều kiện thí nghiệm khác.

## 32. Phân biệt memory leak với high-water mark

Một số dấu hiệu nghiêng về high-water mark/allocator reuse:

- Live heap giảm sau workload.
- Allocator báo nhiều free/reusable bytes.
- RSS giữ mức cao nhưng ổn định qua các chu kỳ giống nhau.
- Workload kế tiếp tái sử dụng memory mà không tăng RSS đáng kể.
- Cache/pool có capacity rõ ràng.

Một số dấu hiệu nghiêng về leak/retention:

- Live object hoặc retained bytes tăng qua mỗi chu kỳ tương đương.
- Reference path dẫn tới cache/registry/task không được giải phóng.
- Native allocated bytes tăng nhưng không có free tương ứng.
- RSS hoặc private commit tiếp tục tăng mà không plateau.
- Sau khi workload dừng và cleanup hoàn tất, memory không trở về mức nền theo xu hướng dài hạn.

Không có một ngưỡng đơn lẻ đủ kết luận. Hãy kết hợp heap profile, allocation/free tracking, allocator stats và OS metrics.

## 33. Heap snapshot và allocation profile

Heap snapshot giúp trả lời object nào còn sống và vì sao nó còn reachable. Allocation profile cho biết nơi cấp phát tạo nhiều memory hoặc object.

Đối với native allocator, cần công cụ có thể theo dõi allocation/free site hoặc allocator statistics. Đối với managed runtime, dùng heap profiler hoặc runtime diagnostics tương ứng.

Một snapshot đơn lẻ không cho biết object đã tồn tại bao lâu hoặc có tăng qua thời gian không. So sánh snapshot ở các mốc tương đương và xem retaining path.

## 34. Object pooling và buffer reuse

Object pool hoặc buffer pool có thể giữ object sau khi request kết thúc để tái sử dụng. Điều này giảm allocation churn nhưng tăng retained memory.

Một pool an toàn cần:

- Maximum item count/bytes.
- Giới hạn kích thước từng item.
- Idle expiration hoặc trimming policy.
- Xóa dữ liệu nhạy cảm trước khi reuse nếu cần.
- Metric về in-use, available và evicted items.
- Xử lý khi pool bị quá tải.

Pool không có giới hạn có thể tăng mãi theo peak concurrency hoặc kích thước request lớn nhất từng gặp.

## 35. Caches và eviction

Cache giữ dữ liệu có giá trị tái sử dụng. Nếu không có eviction hoặc size limit, memory có thể tăng theo số key khác nhau.

Các policy thường gặp:

- LRU/LFU hoặc policy dựa trên frequency.
- TTL/expiration.
- Maximum entry count.
- Maximum byte size.
- Per-tenant quota.
- Admission policy để tránh cache dữ liệu ít được dùng.

Khi điều tra memory, hãy đo cache size/bytes và eviction rate. RSS cao do cache có thể là thiết kế có chủ đích, nhưng cần đánh giá hit ratio và memory budget.

## 36. Thread stack, code cache và runtime metadata

Không phải memory của process đều là application heap. Một số vùng khác:

- Stack của mỗi thread.
- JIT code cache và executable pages.
- Runtime metadata, type tables và symbol structures.
- Native library heaps.
- Thread-local buffers.
- Direct I/O/network buffers.
- Memory mapping và shared memory.

Tăng số thread có thể làm stack reservation/commit tăng. JIT có thể giữ code cache sau khi method đã hết hotness. Một runtime có thể giữ metadata để tránh load/compile lại. Hãy xem memory map và runtime-specific counters khi heap live bytes không giải thích được RSS.

## 37. Explicit GC hoặc trim có nên dùng không?

Gọi explicit GC hoặc allocator trim có thể hữu ích trong một số tình huống đặc biệt, nhưng không nên xem là giải pháp mặc định cho RSS cao.

Trade-off có thể gồm:

- Pause hoặc CPU spike.
- Allocation chậm hơn ở workload tiếp theo.
- Tăng system call và page fault.
- Phân mảnh hoặc thay đổi locality.
- Chỉ giải phóng được một số vùng đủ điều kiện.
- Không tác động tới native leak hoặc memory mapping khác.

Trước khi dùng, cần xác định mục tiêu là giảm live object, giảm allocator retained bytes, giảm commit hay giảm RSS. Mỗi mục tiêu có cơ chế khác nhau.

## 38. Ví dụ: batch worker sau khi xử lý file lớn

Một worker đọc file 2 GB, parse thành nhiều object, xử lý xong rồi bỏ danh sách object:

1. Application không còn giữ danh sách.
2. GC thu hồi các object không reachable.
3. Heap có nhiều vùng free nhưng runtime giữ segment để reuse.
4. RSS vẫn cao gần mức peak.
5. Batch tiếp theo dùng lại heap segment và RSS không tăng đáng kể.

Nếu live heap trở về mức nền và RSS plateau qua nhiều batch tương tự, đây có thể là high-water mark. Nếu retained object tăng qua từng batch do cache giữ kết quả hoặc callback còn tham chiếu, cần tìm retaining path.

## 39. Ví dụ: native service gọi free nhưng RSS không giảm

Một service native cấp phát nhiều buffer, sau đó gọi `free()`:

- Block được trả về allocator.
- Allocator giữ block trong arena hoặc cache.
- Segment vẫn có block khác đang live.
- Page không đủ điều kiện để decommit/unmap.
- RSS vẫn cao, nhưng lần cấp phát sau có thể tái sử dụng block.

Để điều tra, cần so sánh allocator allocated/free stats, heap mapping và RSS. Không nên kết luận `free()` không hoạt động chỉ vì RSS không đổi.

## 40. Ví dụ: managed heap giảm nhưng container memory vẫn cao

Một service trong container chạy GC và live heap giảm rõ. Tuy nhiên, `memory.current` của cgroup vẫn cao.

Có thể do:

- Native buffers vẫn tồn tại.
- File/page cache được tính vào cgroup.
- Process phụ hoặc sidecar cùng cgroup còn dùng memory.
- Thread stack hoặc JIT code cache vẫn resident.
- Allocator giữ native heap segment.

Cần kiểm tra process RSS/PSS, runtime heap metrics và cgroup `memory.stat`; không thể suy luận từ GC heap đơn lẻ.

## 41. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng điều tra |
| --- | --- |
| Live heap giảm, RSS giữ nguyên | Allocator caching, GC segment retention, fragmentation, mappings. |
| Live heap tăng đều | Retaining references, cache growth, task/callback lifetime. |
| Managed heap ổn định, RSS tăng | Native allocations, thread stacks, JIT code, mappings, page cache. |
| Allocator free bytes cao, RSS cao | Arena/segment retention hoặc fragmentation. |
| RSS giảm khi OS memory pressure tăng | Working set trim/page reclaim; không nhất thiết allocator free thêm. |
| Container memory cao, process RSS thấp | Page cache, shared memory, child/sidecar hoặc cgroup accounting. |
| Peak cao nhưng plateau | High-water mark, pool/cache capacity hoặc allocator retention. |
| Mỗi batch xong RSS vẫn tăng | Kiểm tra retained objects, native allocations, cache và fragmentation. |

## 42. Những nhầm lẫn thường gặp

**“Gọi free() thì RSS phải giảm ngay.”** Không. Block có thể được allocator giữ để tái sử dụng.

**“GC chạy xong thì OS nhận lại toàn bộ memory.”** Không. GC thu hồi object theo mô hình runtime; heap segment có thể vẫn được giữ.

**“RSS bằng lượng object còn sống.”** Không. RSS phản ánh trang resident, bao gồm nhiều loại mapping và không chỉ live heap.

**“Virtual size lớn nghĩa là RAM đang dùng lớn.”** Không. Address space có thể được reserve/map mà chưa resident.

**“Memory free trong allocator là memory đã trả OS.”** Không. Free block có thể vẫn nằm trong arena/segment.

**“RSS không giảm nghĩa là memory leak.”** Không. Có thể là allocator cache, fragmentation, high-water mark hoặc OS chưa reclaim.

**“RSS giảm nghĩa là ứng dụng đã giải phóng object.”** Không. OS có thể trim working set hoặc page out trang dù object vẫn còn logic live.

**“Managed heap là toàn bộ memory process.”** Không. Native heap, stacks, mappings, code cache và runtime metadata còn nằm ngoài managed heap.

**“Container memory bằng RSS của process chính.”** Không. Cgroup có thể tính nhiều process và một số loại page/kernel memory.

**“Ép GC/trim luôn giải quyết memory pressure.”** Không. Có thể tăng pause, CPU và allocation latency; cũng không sửa leak hoặc mapping khác.

**“Cache giữ memory luôn là leak.”** Không. Cache có thể chủ động giữ memory nếu có capacity/eviction policy và đáp ứng budget.

## 43. Tình huống tự kiểm tra

**Tình huống A — RSS không giảm.** Ứng dụng bỏ tham chiếu tới nhiều object, GC thu hồi chúng nhưng RSS giữ nguyên. Có thể giải thích thế nào? **Runtime có thể giữ heap segment để tái sử dụng; cần xem live heap và committed/resident metrics riêng.**

**Tình huống B — Allocator free.** Native code gọi `free()` cho một block 100 MB nhưng RSS gần như không đổi. Có thể `free()` đã hoạt động không? **Có.** Block có thể đã về allocator nhưng page/segment vẫn được giữ.

**Tình huống C — Repeated workload.** Batch đầu làm RSS tăng mạnh; các batch sau không làm RSS tăng thêm, live heap trở về baseline. Dấu hiệu này gợi ý gì? **High-water mark hoặc allocator/runtime reuse; chưa có bằng chứng leak chỉ từ RSS.**

**Tình huống D — Live heap tăng.** Sau mỗi batch giống nhau, live bytes tăng liên tục. Nên kiểm tra gì? **Retaining paths, cache, registry, task/callback và object lifetime.**

**Tình huống E — Native memory.** Managed heap ổn định nhưng RSS tăng. Những vùng nào cần xem? **Native allocation, direct buffer, thread stack, JIT code, memory mapping và shared memory.**

**Tình huống F — Fragmentation.** Allocator báo nhiều free bytes nhưng vẫn cần xin thêm page. Vì sao? **Free blocks có thể phân tán; page chứa block live nên không thể trả nguyên vùng.**

**Tình huống G — Working set trim.** Windows working set giảm nhưng Private Bytes gần như không đổi. Điều gì có thể xảy ra? **OS đã trim resident pages; committed private memory vẫn được giữ và có thể page-in lại.**

**Tình huống H — Container.** Process RSS giảm nhưng cgroup memory vẫn cao. Cần kiểm tra gì? **Page cache, shared memory, process khác, kernel accounting và memory.stat.**

**Tình huống I — Cache.** RSS plateau ở mức cao và cache có giới hạn 4 GB. Có thể chấp nhận không? **Có thể**, nếu cache policy rõ, hit ratio có ích và tổng memory nằm trong budget; vẫn cần theo dõi eviction và pressure.

**Tình huống J — Explicit GC.** Gọi GC làm heap live giảm nhưng RSS không đổi. Có phải GC thất bại? **Không.** GC có thể đã thu hồi object; runtime chưa trả segment về OS.

**Tình huống K — File mapping.** Process bỏ object nhưng RSS vẫn có page file-backed. Vì sao? **Mapping/page cache có vòng đời và reclaim policy riêng; object lifetime không quyết định toàn bộ mapping.**

**Tình huống L — Kết luận leak.** Một ảnh chụp RSS duy nhất cho thấy 8 GB. Đủ để kết luận memory leak không? **Không.** Cần baseline, xu hướng theo workload, live/retained heap, allocator và OS metrics.

## 44. Ghi nhớ

Giải phóng dữ liệu ở tầng ứng dụng, trả block về allocator, decommit/unmap virtual memory và OS reclaim trang resident là các thao tác khác nhau. Allocator có thể giữ block free trong arena/cache để tái sử dụng; managed runtime có thể thu hồi object nhưng giữ heap segment; fragmentation có thể ngăn trả page; cache và pool có thể chủ động giữ dữ liệu. Vì vậy, RSS/working set không bắt buộc giảm ngay sau `free()`, cleanup hoặc garbage collection.

Muốn phân biệt leak với high-water mark, hãy đo nhiều lớp: live/retained heap, allocator allocated/free bytes, virtual/committed memory, RSS/PSS/working set và container accounting. Lặp workload tương đương để xem memory có plateau hay tiếp tục tăng; kiểm tra reference path, native allocation, cache, thread stack, JIT code và memory mapping. Luôn đọc metric theo semantics của OS/runtime. Chỉ kết luận leak khi có bằng chứng về memory không còn cần thiết nhưng tiếp tục bị giữ hoặc tăng theo thời gian, không chỉ vì một con số RSS còn cao.
