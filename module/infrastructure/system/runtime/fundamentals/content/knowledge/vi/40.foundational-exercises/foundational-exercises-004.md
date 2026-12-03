# Khảo sát vùng nhớ, mức cấp phát và bộ nhớ thường trú của tiến trình mẫu

Khi một tiến trình sử dụng nhiều memory, chỉ nhìn một con số mang tên “Memory” thường chưa đủ để hiểu điều gì đang diễn ra. Tiến trình có thể đã reserve một vùng địa chỉ rất lớn nhưng chỉ chạm tới một phần nhỏ; runtime có thể đã cấp phát nhiều object rồi giải phóng chúng nhưng allocator vẫn giữ các page để tái sử dụng; một file lớn có thể được map vào address space nhưng chỉ một phần nhỏ đang nằm trong RAM. Vì vậy, **virtual address space, allocated memory và resident memory là những đại lượng khác nhau**.

Bài thực hành này hướng dẫn khảo sát vùng nhớ của một tiến trình mẫu, thu thập các chỉ số cấp phát và bộ nhớ thường trú, so sánh trạng thái trước và sau workload, rồi giải thích những thay đổi quan sát được. Mục tiêu là biết đặt câu hỏi đúng khi thấy memory tăng, giảm hoặc không giảm sau khi chương trình giải phóng dữ liệu.

Bài học thuộc chương **Thực hành nền tảng** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các khái niệm áp dụng cho process, thread, allocator, memory manager, module và hệ điều hành. Tên metric và cách lấy số liệu cụ thể khác nhau giữa Windows, Linux, macOS và các môi trường triển khai.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Phân biệt virtual address space, reserved memory, committed memory, allocated memory và resident memory.
- Nhận diện các vùng thường có trong address space của process.
- Đọc các chỉ số RSS, VSZ/VSS, Working Set, Private Bytes, PSS và USS khi nền tảng hỗ trợ.
- Thu thập snapshot memory trước, trong và sau một workload.
- So sánh số liệu ở góc nhìn runtime/allocator với số liệu do hệ điều hành báo cáo.
- Giải thích vì sao giải phóng object không nhất thiết làm RSS giảm ngay.
- Phân biệt dấu hiệu memory leak, cache retention, allocator retention và memory mapping.
- Ghi lại điều kiện đo để người khác có thể tái hiện.

## 2. Mô hình khảo sát

Ta sẽ quan sát một process mẫu tên **sample-worker**. Process này khởi động, nạp executable và thư viện, tạo một số worker, xử lý một tập dữ liệu, giữ một phần kết quả trong cache, sau đó giải phóng batch tạm và trở về trạng thái idle.

~~~mermaid
flowchart TD
    A["Khởi động sample-worker"] --> B["Ghi snapshot ban đầu"]
    B --> C["Nạp dữ liệu và tạo workload"]
    C --> D["Ghi snapshot khi tải cao"]
    D --> E["Giải phóng batch tạm"]
    E --> F["Chờ process ổn định"]
    F --> G["Ghi snapshot sau cleanup"]
    G --> H["So sánh và giải thích chênh lệch"]
~~~

Các giá trị trong bài là **dữ liệu minh họa**, không phải kết quả đo trên máy của người học. Khi thực hành, hãy thay chúng bằng số liệu từ process thật và ghi rõ hệ điều hành, công cụ, thời điểm và đơn vị.

## 3. Phân biệt các khái niệm memory trước khi đo

Một process có thể được nhìn từ nhiều lớp:

1. **Virtual address space:** không gian địa chỉ ảo mà process có thể sử dụng.
2. **Reserved memory:** vùng địa chỉ đã được dành chỗ cho mục đích sử dụng sau này.
3. **Committed memory:** vùng mà hệ điều hành đã ghi nhận nghĩa vụ cung cấp backing theo cơ chế quản lý memory của nền tảng.
4. **Allocated memory:** memory allocator hoặc runtime đã cấp phát cho chương trình.
5. **Live/retained memory:** phần allocation vẫn còn được chương trình giữ hoặc còn reachable theo cách quản lý của runtime.
6. **Resident memory:** các page hiện đang có mặt trong RAM vật lý cho process.

Các khái niệm này có liên quan nhưng không thể thay thế cho nhau. Một vùng virtual lớn có thể chưa có page resident; allocator có thể giữ page đã cấp phát trước đó dù object bên trong đã được giải phóng; shared page có thể được tính vào RSS của nhiều process.

### 3.1. Virtual address space

Virtual address space là không gian địa chỉ mà process nhìn thấy. Mỗi process thường có address space riêng, được ánh xạ qua cơ chế virtual memory của hệ điều hành.

Address space có thể chứa:

- Executable code.
- Static/global data.
- Shared libraries hoặc shared modules.
- Heap và các vùng do allocator quản lý.
- Thread stacks.
- Memory-mapped files.
- Shared memory.
- JIT-generated code nếu runtime có cơ chế này.
- Guard pages và vùng reserved.
- Runtime metadata và các mapping khác.

Một vùng địa chỉ đã tồn tại không có nghĩa mọi byte trong vùng đều đang chiếm RAM vật lý.

### 3.2. Reserved memory

Reserved memory là vùng địa chỉ được dành trước. Runtime hoặc allocator có thể reserve một vùng lớn để tránh phải xin thêm address range liên tục.

Reserve thường chỉ xác lập phạm vi địa chỉ; nó không nhất thiết làm toàn bộ vùng được commit hoặc resident. Ý nghĩa chính xác phụ thuộc API và hệ điều hành.

### 3.3. Committed memory

Committed memory mô tả memory mà hệ điều hành đã ghi nhận backing commitment theo mô hình của nó. Trên Windows, commit charge gắn với cam kết backing từ RAM/pagefile; trên Linux, overcommit policy khiến ý nghĩa của commit và khả năng cấp phát khác nhau; các nền tảng khác có accounting riêng.

Vì vậy, không nên so sánh một counter mang tên committed giữa hai hệ điều hành mà không kiểm tra semantics.

### 3.4. Allocated memory

Allocated memory là lượng memory mà allocator hoặc runtime báo đã cấp phát cho các request của chương trình. Nó có thể bao gồm:

- Object hoặc buffer đang được sử dụng.
- Allocation còn được giữ để tái sử dụng.
- Allocator metadata.
- Alignment và padding.
- Fragmentation hoặc arena slack, tùy counter.

Một API có thể báo bytes được request; API khác báo usable size hoặc tổng arena. Cần đọc định nghĩa của metric.

### 3.5. Resident memory

Resident memory là các page của process đang nằm trong RAM tại thời điểm đo. Nó thường được biểu diễn bằng RSS trên Unix-like systems hoặc Working Set trên Windows.

Resident memory có thể bao gồm page riêng và page dùng chung. Khi nhiều process cùng map một thư viện, RSS của từng process có thể cùng tính page dùng chung; cộng RSS của tất cả process vì thế có thể đếm trùng physical page.

## 4. Các chỉ số thường gặp

| Chỉ số | Ý nghĩa khái quát | Điều cần lưu ý |
| --- | --- | --- |
| VSZ/VSS | Kích thước virtual address space hoặc virtual memory mappings | Không đồng nghĩa RAM đang dùng |
| RSS | Resident Set Size, page đang resident của process | Có thể tính cả shared pages |
| PSS | Proportional Set Size | Chia phần shared page theo tỷ lệ giữa các process |
| USS | Unique Set Size | Phần resident chỉ thuộc riêng process theo công cụ |
| Working Set | Page của process đang resident trên Windows | Có thể gồm shared và private pages |
| Private Working Set | Phần Working Set riêng của process | Không bao gồm shared pages theo định nghĩa công cụ |
| Private Bytes | Committed private virtual memory trên Windows | Không đồng nghĩa resident memory hoặc live objects |
| Allocated/live bytes | Counter từ allocator/runtime | Phụ thuộc cách runtime định nghĩa |
| Peak RSS/Working Set | Mức resident cao nhất được ghi nhận | Có thể là high-water mark từ khi process chạy |

Tên và định nghĩa có thể khác giữa công cụ. Hãy ghi tên counter gốc thay vì đổi nhãn tùy ý.

### 4.1. RSS

RSS thường là tổng kích thước các page của process hiện đang resident. Nó có thể bao gồm:

- Anonymous/private pages.
- File-backed pages đang resident.
- Shared memory pages.
- Shared library pages.

RSS hữu ích để theo dõi footprint resident của một process, nhưng cộng RSS của nhiều process có thể đếm lặp các page chia sẻ.

### 4.2. PSS

PSS chia sẻ chi phí của page dùng chung theo tỷ lệ. Nếu một page 4 KiB được map bởi hai process, mỗi process có thể được tính khoảng 2 KiB trong PSS, tùy accounting và công cụ.

PSS hữu ích hơn RSS khi muốn ước lượng phần memory vật lý mà một process chịu trách nhiệm trong môi trường nhiều process cùng dùng library hoặc shared mapping.

### 4.3. USS

USS thường là tổng page resident chỉ thuộc riêng process. Nó hữu ích để ước lượng phần memory có thể được giải phóng nếu process đó kết thúc, nhưng định nghĩa và cách công cụ tính có thể khác nhau.

Không nên coi USS là toàn bộ memory mà process sở hữu theo nghĩa application-level; nó chỉ là một góc nhìn về page residency và sharing.

### 4.4. Working Set và Private Bytes trên Windows

Working Set phản ánh các page hiện có trong RAM cho process. Một số page có thể được chia sẻ với process khác.

Private Bytes thường phản ánh lượng private committed memory. Nó có thể tăng trong khi Working Set không tăng tương ứng, ví dụ page đã commit nhưng chưa resident.

Private Working Set tách phần resident riêng. Cần phân biệt ba counter này khi đọc Task Manager, Process Explorer hoặc Performance Monitor.

## 5. Vùng nhớ trong address space của process

Các vùng phổ biến gồm:

| Vùng | Vai trò | Hành vi thường gặp |
| --- | --- | --- |
| Code/text | Instruction của executable/module | Thường file-backed và có thể share |
| Read-only data | Constant hoặc metadata bất biến | Có thể được share |
| Static/global data | Dữ liệu có lifetime dài | Thường tồn tại suốt process |
| Heap/allocator arenas | Allocation động | Có thể tăng, giữ lại hoặc trả page |
| Thread stack | Call frame và local state | Có reserve/commit/resident khác nhau |
| Memory-mapped file | Ánh xạ nội dung file vào address space | Page chỉ resident khi được chạm tới |
| Shared memory | Trao đổi dữ liệu giữa process | Có thể được map ở nhiều process |
| JIT/code cache | Code được tạo lúc chạy | Chỉ có ở một số runtime |
| Guard/reserved region | Bảo vệ hoặc dành vùng địa chỉ | Không nhất thiết resident |

~~~mermaid
flowchart TD
    A["Process virtual address space"] --> B["Executable / shared libraries"]
    A --> C["Static and global data"]
    A --> D["Heap / allocator arenas"]
    A --> E["Thread stacks"]
    A --> F["Memory-mapped files"]
    A --> G["Shared memory"]
    A --> H["Runtime / JIT / guard mappings"]
~~~

Sơ đồ là mô hình khái niệm. Layout thực tế có thể xen kẽ nhiều mapping và thay đổi theo hệ điều hành, kiến trúc, ASLR, loader và runtime.

## 6. Heap và mức cấp phát

Heap là vùng memory thường được dùng cho allocation có lifetime linh hoạt. Runtime hoặc allocator có thể quản lý heap theo nhiều cách:

- Một heap chung.
- Nhiều arena hoặc region.
- Pool theo kích thước.
- Thread-local cache.
- Slab hoặc page allocator.
- Segregated free lists.

Không có một heap duy nhất hoặc một metric heap size portable cho mọi chương trình.

### 6.1. Request size và allocator size

Chương trình có thể request 100 bytes, nhưng allocator cấp một block lớn hơn do alignment, size class hoặc metadata. Tổng bytes được cấp phát vì thế có thể lớn hơn tổng request size.

Cần phân biệt:

- Requested bytes.
- Usable/allocated block bytes.
- Arena committed bytes.
- Arena reserved bytes.
- Live allocation bytes.

Các counter có thể khác nhau dù đều được gọi là heap usage.

### 6.2. Allocation, free và release về OS

Khi chương trình free một block, allocator thường đánh dấu block có thể tái sử dụng. Nó không nhất thiết trả ngay page về hệ điều hành.

Allocator có thể giữ page vì:

- Tái sử dụng cho allocation tiếp theo.
- Giảm số lần gọi system call.
- Giữ arena/thread cache.
- Không thể trả page do fragmentation.
- Page chứa block khác vẫn đang live.

Do đó, allocated/live bytes có thể giảm trong khi RSS hoặc private committed memory gần như không đổi.

### 6.3. Fragmentation

Fragmentation xảy ra khi free space bị chia thành các mảnh không phù hợp với allocation tiếp theo hoặc không thể trả lại OS theo đơn vị page.

Có thể gặp:

- Internal fragmentation: block lớn hơn request.
- External fragmentation: free regions rời rạc, không tạo được vùng liên tục đủ lớn.
- Heap/arena fragmentation: memory trống nằm trong arena nhưng khó release.

Fragmentation có thể khiến process giữ footprint cao dù tổng live bytes không lớn.

## 7. Stack và thread

Mỗi thread thường có stack riêng hoặc một cơ chế stack tương đương do runtime quản lý. Stack dùng cho:

- Call frames.
- Return address.
- Local state.
- Saved registers.
- Runtime bookkeeping.
- Exception/unwind metadata.

Stack có thể có một vùng reserve lớn nhưng chỉ một phần được commit hoặc resident. Tạo nhiều thread có thể làm virtual address space tăng đáng kể ngay cả khi mỗi thread chỉ dùng một phần stack.

Khi khảo sát, hãy phân biệt:

- Số thread.
- Stack reservation.
- Stack committed/guard region.
- Stack resident pages.

Không nên suy ra stack đang dùng hết chỉ từ kích thước stack reserve.

## 8. Memory-mapped file và shared pages

Memory-mapped file ánh xạ nội dung file vào virtual address space. Process có thể truy cập dữ liệu qua memory mapping thay vì tự đọc từng buffer.

Mapping một file 1 GiB không có nghĩa 1 GiB lập tức resident. Page có thể chỉ được nạp khi process truy cập; một số page có thể bị reclaim khi memory pressure tăng.

File-backed page có thể được share giữa process. RSS có thể tính page đó trong từng process; PSS phân bổ chi phí theo tỷ lệ; USS thường không tính phần shared.

### 8.1. Copy-on-write

Một số mapping ban đầu có thể được chia sẻ. Khi process ghi vào page theo cơ chế copy-on-write, hệ điều hành tạo bản riêng cho process đó.

Hệ quả:

- Shared memory có thể chuyển thành private memory.
- USS hoặc private working set có thể tăng.
- RSS có thể thay đổi ít hơn vì page vẫn resident.
- Hai process có cùng virtual mapping ban đầu nhưng physical ownership khác nhau sau khi ghi.

### 8.2. Page fault

Khi process truy cập page chưa có mapping resident phù hợp, CPU/hệ điều hành có thể phát sinh page fault để xử lý. Minor/soft fault thường không cần đọc dữ liệu từ storage; major/hard fault thường cần I/O để lấy page, theo cách phân loại của nền tảng.

Page fault không mặc định là lỗi. Nó là một phần bình thường của virtual memory. Tuy nhiên, nhiều major fault hoặc page-in liên tục có thể làm latency tăng.

## 9. Thiết lập bài thực hành

Chọn một process mẫu mà bạn có quyền quan sát. Có thể dùng:

- Một service hoặc worker đang chạy trong môi trường development.
- Một ứng dụng desktop do bạn khởi động.
- Một chương trình xử lý file test.
- Một process mẫu được cung cấp trong môi trường lab.

Không attach debugger, đọc memory hoặc thay đổi process của người khác nếu không có quyền. Không chạy workload lớn trên production chỉ để thực hiện bài thực hành.

Ghi lại:

- Hệ điều hành và phiên bản.
- Kiến trúc 32-bit/64-bit nếu biết.
- Tên process.
- PID.
- Thời điểm bắt đầu.
- Runtime/application version nếu biết.
- Giới hạn memory/container nếu có.
- Công cụ lấy số liệu.

### 9.1. Workload mẫu

Dùng một workload có ba giai đoạn:

1. **Idle:** process vừa khởi động và chưa xử lý batch lớn.
2. **Load:** process đọc hoặc tạo một dataset, xử lý bằng một số worker và giữ một phần kết quả.
3. **Release:** process bỏ batch tạm, đóng resource không còn dùng và trở về trạng thái idle.

Để phép đo có thể lặp lại, giữ dataset, số worker, thời gian chạy và cấu hình giống nhau giữa các lần thử.

### 9.2. Không dùng dữ liệu nhạy cảm

Nếu workload dựa trên dữ liệu thật, hãy dùng bản test đã ẩn danh hoặc dữ liệu tổng hợp. Memory snapshot và dump có thể chứa nội dung file, token, credential hoặc dữ liệu người dùng.

## 10. Lấy snapshot trên Linux

Trên Linux, trước hết xác định PID và đọc thông tin process tổng quát:

~~~bash
ps -o pid,comm,vsz,rss,%mem -p PID
~~~

Trong đó:

- VSZ thường biểu diễn virtual size.
- RSS biểu diễn resident set.
- Đơn vị của ps thường là KiB, tùy option và hệ thống.

Đọc một số field từ proc status:

~~~bash
grep -E 'VmSize|VmRSS|VmData|VmStk|VmExe|VmLib|VmSwap|RssAnon|RssFile|RssShmem' /proc/PID/status
~~~

Các field có thể gồm:

- VmSize: virtual memory size.
- VmRSS: resident set.
- VmData: vùng data/heap theo accounting của kernel.
- VmStk: stack.
- VmExe: executable mapping.
- VmLib: library mappings.
- VmSwap: lượng memory đã swap.
- RssAnon/RssFile/RssShmem: các nhóm resident page.

### 10.1. Đọc smaps_rollup

Nếu hệ thống và quyền truy cập cho phép:

~~~bash
cat /proc/PID/smaps_rollup
~~~

Các field hữu ích:

- Rss.
- Pss.
- Pss_Anon/Pss_File/Pss_Shmem nếu kernel cung cấp.
- Shared_Clean và Shared_Dirty.
- Private_Clean và Private_Dirty.
- Anonymous.
- Swap.

smaps_rollup tổng hợp thông tin mapping. Việc đọc có thể tốn chi phí hơn một counter đơn giản và kết quả là snapshot tại thời điểm đọc; không nên polling quá dày trong benchmark latency thấp.

### 10.2. Xem từng mapping

~~~bash
pmap -x PID
~~~

Mapping view giúp tìm:

- Mapping lớn bất thường.
- Anonymous regions.
- Shared libraries.
- File-backed mappings.
- Heap/stack.
- Vùng có RSS hoặc dirty pages cao.

Tên vùng và cách hiển thị phụ thuộc kernel và công cụ. Không nên dựa vào tên mapping đơn lẻ để kết luận chính xác allocation owner.

## 11. Lấy snapshot trên Windows

Có thể dùng Task Manager để xem nhanh process memory, nhưng cần biết cột đang hiển thị là Working Set hay một khái niệm khác.

Với PowerShell, có thể đọc một số thuộc tính process:

~~~powershell
Get-Process -Id PID |
    Select-Object Id, ProcessName, WorkingSet64,
                  PrivateMemorySize64, VirtualMemorySize64
~~~

Các thuộc tính này thường được biểu diễn bằng bytes:

- WorkingSet64: working set.
- PrivateMemorySize64: private memory counter tương ứng.
- VirtualMemorySize64: virtual memory size.

Tên thuộc tính .NET không hoàn toàn thay thế được toàn bộ counters của Windows Performance Monitor.

### 11.1. Performance Monitor

Có thể theo dõi các counter trong nhóm Process:

- Working Set.
- Working Set - Private.
- Private Bytes.
- Virtual Bytes.
- Page Faults/sec.

Chọn đúng instance của process, nhất là khi có nhiều process cùng tên. PID giúp phân biệt instance trong thời gian quan sát; PID có thể được tái sử dụng sau khi process kết thúc.

### 11.2. VMMap hoặc Process Explorer

Các công cụ như VMMap hoặc Process Explorer có thể phân rã memory theo loại mapping, private/shared, committed/reserved và working set tùy công cụ.

Dùng chúng để xem vùng nào chiếm address space hoặc resident pages. Cách phân loại và thuật ngữ có thể khác phiên bản công cụ.

## 12. Lấy snapshot trên macOS

Có thể bắt đầu với process summary:

~~~bash
ps -o pid,comm,vsz,rss -p PID
~~~

Dùng Activity Monitor để xem memory pressure và thông tin memory của process. Để phân tích mapping chi tiết hơn, có thể dùng công cụ hệ thống như:

~~~bash
vmmap -summary PID
~~~

vmmap cung cấp các nhóm vùng memory theo cách accounting của macOS. Không nên đối chiếu trực tiếp từng trường của nó với RSS/PSS trên Linux hoặc Working Set trên Windows nếu chưa hiểu semantics.

## 13. Chu kỳ thu thập dữ liệu

Thu thập ít nhất ba snapshot theo cùng một quy trình:

| Mốc | Trạng thái | Cần ghi |
| --- | --- | --- |
| T0 | Sau startup, trước workload | VSS/VSZ, RSS/Working Set, private/allocated counters, thread count |
| T1 | Khi workload đạt tải cao | Các chỉ số trên, peak nếu có, mapping thay đổi |
| T2 | Sau release và khi process idle | Các chỉ số trên, thời gian chờ sau release, resource còn giữ |

Có thể thêm T3, T4 để lặp workload nhiều lần. Điều này giúp phân biệt một lần tăng do warmup với xu hướng memory tăng dần qua mỗi cycle.

### 13.1. Ghi metadata cùng snapshot

Mỗi snapshot nên có:

- Timestamp.
- PID và process start time nếu có.
- Workload phase.
- Dataset size/seed.
- Worker/thread count.
- Tool và counter names.
- Unit.
- Container/VM memory limit.
- Background load đáng kể.

Nếu PID thay đổi do process restart, không ghép snapshot của process mới vào chuỗi của process cũ.

## 14. Bảng số liệu minh họa của sample-worker

Giả sử ta quan sát được:

| Chỉ số | T0: Idle | T1: Load | T2: Sau release |
| --- | ---: | ---: | ---: |
| Virtual size (MiB) | 900 | 1.024 | 1.024 |
| RSS (MiB) | 120 | 220 | 188 |
| PSS (MiB) | 92 | 154 | 132 |
| USS (MiB) | 46 | 88 | 72 |
| Private committed (MiB) | 110 | 180 | 178 |
| Live allocation theo runtime (MiB) | 28 | 96 | 34 |
| Thread count | 6 | 10 | 10 |

Đây là dữ liệu tổng hợp giả định để luyện cách diễn giải. Private committed chỉ có trên một số nền tảng/công cụ với semantics riêng; live allocation là counter giả định từ runtime/allocator.

### 14.1. Nhận xét ban đầu

Từ T0 tới T1:

- Virtual size tăng 124 MiB.
- RSS tăng 100 MiB.
- PSS tăng 62 MiB.
- USS tăng 42 MiB.
- Private committed tăng 70 MiB.
- Live allocation tăng 68 MiB.
- Thread count tăng từ 6 lên 10.

Các chỉ số tăng cùng lúc với workload. Điều này phù hợp với việc process tạo worker, cấp phát dữ liệu và chạm vào các page mới. Tuy nhiên, chưa thể kết luận toàn bộ phần tăng RSS là heap; cần xem mapping breakdown và runtime counters.

Từ T1 tới T2:

- Live allocation giảm 62 MiB.
- RSS chỉ giảm 32 MiB.
- PSS giảm 22 MiB.
- USS giảm 16 MiB.
- Private committed gần như không giảm.
- Virtual size giữ nguyên.
- Thread count giữ nguyên.

Điều này có thể xảy ra khi object tạm đã được giải phóng nhưng allocator giữ arena để tái sử dụng, page chưa được trả về OS hoặc cache vẫn còn. Đây chưa phải bằng chứng đủ để kết luận memory leak.

## 15. Phân tích mapping của snapshot T1

Một bảng mapping giả định:

| Nhóm mapping | Virtual size (MiB) | Resident (MiB) | Ghi chú |
| --- | ---: | ---: | --- |
| Executable và shared libraries | 192 | 78 | Có thể có page dùng chung |
| Heap/allocator arenas | 256 | 72 | Có allocation và free blocks |
| Thread stacks | 32 | 5 | Nhiều phần reserve chưa resident |
| File-backed mappings | 448 | 8 | Chỉ một phần page được chạm tới |
| Runtime/JIT/other mappings | 64 | 57 | Tùy runtime và cấu hình |
| Guard/other reserved regions | 32 | 0 | Chủ yếu là address reservation |
| **Tổng** | **1.024** | **220** | RSS là resident của các mapping |

Các nhóm trên được chia ranh giới để minh họa; công cụ thật có thể phân loại hoặc gộp mapping khác nhau. Tổng virtual size là 1.024 MiB nhưng chỉ 220 MiB resident trong snapshot này.

### 15.1. Điều gì đáng chú ý?

- File-backed mapping lớn nhưng resident nhỏ: phần lớn file chưa được chạm tới hoặc page đã bị reclaim.
- Stack reserve lớn hơn stack resident: không có nghĩa thread đã sử dụng hết stack.
- Heap virtual lớn hơn live allocation: allocator có thể giữ vùng cho lần cấp phát sau.
- Shared library pages có thể được tính trong RSS của process nhưng chia sẻ với process khác.
- Guard/reserved regions chiếm address space nhưng không nhất thiết có backing vật lý.

## 16. Tính chênh lệch và tỷ lệ

Một phép tính đơn giản:

~~~text
RSS growth = RSS_T1 - RSS_T0
           = 220 MiB - 120 MiB
           = 100 MiB

Live allocation growth = 96 MiB - 28 MiB
                       = 68 MiB

RSS after release delta = RSS_T2 - RSS_T0
                        = 188 MiB - 120 MiB
                        = 68 MiB
~~~

RSS còn cao hơn baseline 68 MiB sau release. Điều này có thể phản ánh allocator retention, cache, mapping đã chạm tới hoặc một lượng state vẫn còn được giữ.

Không nên suy ra RSS tăng 100 MiB nghĩa là có đúng 100 MiB object mới. RSS còn chịu ảnh hưởng của code pages, shared libraries, stacks, file mappings, page residency và runtime metadata.

## 17. Đọc các mẫu hình thường gặp

| Quan sát | Cách diễn giải có thể | Bước kiểm tra tiếp |
| --- | --- | --- |
| Live allocation tăng, RSS tăng | Workload giữ thêm object/page | Kiểm tra allocation profile và ownership |
| Live allocation giảm, RSS gần như giữ nguyên | Allocator giữ page/arena hoặc cache | Lặp cycle, xem allocator stats và mapping |
| VSS tăng, RSS không tăng nhiều | Reserve/mapping tăng nhưng chưa resident | Xem mapping type và committed counters |
| RSS tăng, live allocation ổn định | File mapping, shared pages, stack hoặc runtime overhead | Xem mapping breakdown và page type |
| USS tăng nhanh | Private resident pages tăng | Tìm private allocation, copy-on-write hoặc heap growth |
| PSS thấp hơn RSS đáng kể | Nhiều page được share | Xác định shared libraries/mappings |
| Swap tăng và latency tăng | Memory pressure hoặc paging | Kiểm tra host/container pressure và page faults |
| Sau mỗi cycle RSS tăng dần | Retention, cache growth hoặc leak | So sánh live bytes, heap profile và mapping qua nhiều cycle |

Đây là giả thuyết điều tra, không phải kết luận tự động. Một chỉ số đơn lẻ hiếm khi xác định được nguyên nhân.

## 18. Phân biệt memory leak và allocator retention

**Memory leak** xảy ra khi chương trình giữ memory không còn cần thiết hoặc không thể thu hồi do reference/ownership bị giữ sai. Với GC runtime, object có thể vẫn reachable qua cache, global reference, callback hoặc task; với manual allocator, block có thể không được free.

**Allocator retention** xảy ra khi application đã free allocation nhưng allocator giữ page/arena để tái sử dụng thay vì trả ngay cho OS.

Một số dấu hiệu:

### 18.1. Nghi ngờ leak

- Live allocation tăng qua nhiều cycle giống nhau.
- Số object/handle/resource giữ lại tăng liên tục.
- Heap profile cho thấy cùng allocation site tích lũy.
- Sau khi workload kết thúc và state được reset, retained bytes không quay về plateau cũ.
- Tăng trưởng tiếp diễn khi không có lý do nghiệp vụ.

### 18.2. Nghi ngờ allocator retention/cache

- Live allocation giảm sau cleanup.
- RSS giảm một phần rồi ổn định ở plateau.
- Các cycle sau tái sử dụng memory mà RSS không tăng tương ứng.
- Allocator stats cho thấy free blocks hoặc cached arenas tăng.
- Không có xu hướng tăng không giới hạn theo thời gian.

### 18.3. Không kết luận từ một cycle

Hãy chạy nhiều cycle giống nhau và quan sát:

- Baseline trước mỗi cycle.
- Peak trong workload.
- Live bytes sau release.
- RSS/PSS/USS sau cùng một khoảng idle.
- Cache size và worker count.

Một plateau ổn định khác với tăng trưởng không giới hạn. Nhưng cache retention cũng có thể gây memory pressure nếu policy không có giới hạn.

## 19. Page residency, page fault và swap

Resident memory có thể thay đổi dù virtual mappings không đổi.

- Page được truy cập có thể trở thành resident.
- Page ít dùng có thể bị reclaim.
- Anonymous page có thể bị swap.
- File-backed page có thể được đọc lại từ storage.
- Copy-on-write có thể tạo private page mới.

### 19.1. Minor và major page fault

Minor fault thường được xử lý mà không cần đọc page từ storage, ví dụ page đã có trong memory nhưng cần mapping cập nhật. Major fault thường cần I/O để nạp page.

Các công cụ có thể báo page faults hoặc page faults/sec. Hãy xem định nghĩa của nền tảng; không phải mọi page fault đều biểu thị vấn đề.

### 19.2. Swap

Nếu page được đưa ra swap, RSS có thể giảm nhưng virtual/committed memory vẫn tồn tại. Khi process truy cập lại, page-in có thể làm latency tăng.

Không nên xem RSS giảm do swap là dấu hiệu memory usage đã được giải quyết. Cần kiểm tra swap, page fault, latency và memory pressure của toàn host.

## 20. Container và memory limit

Trong container, process có thể có memory limit thấp hơn RAM vật lý của host. Một process nhìn thấy address space lớn không có nghĩa container có thể resident toàn bộ lượng đó.

Cần theo dõi:

- Container memory limit.
- Current usage theo cgroup/runtime.
- Memory pressure.
- OOM event hoặc OOM kill.
- Page cache accounting.
- Swap limit/policy nếu có.
- Các process khác trong cùng container.

Metric cấp process và metric cấp container có thể khác nhau vì cách accounting page cache, shared memory và kernel memory. Không nên cộng hoặc so sánh chúng mà không hiểu phạm vi.

## 21. Những yếu tố làm sai lệch phép đo

- Đọc snapshot ở các thời điểm khác nhau trong workload.
- PID đã được tái sử dụng sau process restart.
- Dùng đơn vị bytes, KiB và MiB lẫn nhau.
- So sánh RSS với Private Bytes như thể cùng một đại lượng.
- Đếm trùng shared pages khi cộng RSS của nhiều process.
- Chạy profiler hoặc heap dump làm tăng overhead.
- Workload thay đổi dataset, seed hoặc concurrency.
- Background load của host thay đổi.
- Cache chưa ở cùng trạng thái.
- Chỉ đọc một snapshot rồi kết luận leak.
- Dùng peak counter từ toàn bộ lifetime để so với current counter.
- Không phân biệt process memory với container/host memory.

### 21.1. Observer effect trong memory inspection

Một số công cụ có thể:

- Dừng hoặc suspend process.
- Đọc nhiều mapping.
- Tạo snapshot hoặc dump.
- Ghi file lớn ra disk.
- Tạo allocation trong agent hoặc diagnostic runtime.

Vì vậy, khi đo chính xác workload, hãy dùng counter nhẹ trước; chỉ dùng heap dump hoặc memory profiler trong một lượt chẩn đoán riêng nếu cần.

## 22. Bài thực hành từng bước

Thực hiện trên một process test mà bạn có quyền truy cập.

### Bước 1: Chọn process và ghi baseline

- Khởi động sample-worker hoặc ứng dụng test.
- Xác định PID và process start time.
- Ghi hệ điều hành, phiên bản, giới hạn memory và runtime version nếu biết.
- Đợi process ở trạng thái idle ổn định.
- Thu thập VSZ/VSS, RSS/Working Set, private counters và thread count.

### Bước 2: Chạy workload có kiểm soát

- Dùng dataset cố định.
- Ghi kích thước dữ liệu.
- Giữ số worker/concurrency cố định.
- Ghi thời gian chạy.
- Tránh chạy tác vụ nặng không liên quan trên host nếu mục tiêu là đo isolated behavior.
- Thu thập snapshot khi workload đạt tải cao.

### Bước 3: Giải phóng batch tạm

- Kết thúc operation.
- Đóng resource theo contract.
- Xóa reference hoặc giải phóng allocation theo cơ chế của ứng dụng.
- Đợi runtime/allocator và background maintenance có thời gian xử lý.
- Không ép GC hoặc trim working set trừ khi đó là một thí nghiệm riêng đã được ghi rõ.

### Bước 4: Thu thập snapshot sau cleanup

- Chụp số liệu ngay sau release nếu muốn quan sát phản ứng tức thời.
- Chụp thêm sau một khoảng idle cố định.
- Ghi live allocation nếu runtime cung cấp.
- So sánh RSS, PSS/USS hoặc Working Set với baseline.
- Kiểm tra thread count và mapping mới.

### Bước 5: Lặp lại

Chạy tối thiểu vài cycle cùng điều kiện. Xem baseline có tăng qua từng cycle hay trở về plateau ổn định. Nếu memory tăng, xác định nhóm mapping hoặc allocation site tăng trước khi kết luận.

## 23. Phiếu ghi kết quả

Dùng bảng sau cho mỗi lần chạy:

| Thuộc tính | Giá trị |
| --- | --- |
| OS / version | |
| Process / PID / start time | |
| Runtime / application version | |
| Dataset size / seed | |
| Worker/thread count | |
| Memory limit | |
| Tool / version | |
| Counter / unit | |
| T0 idle | |
| T1 peak/workload | |
| T2 after release | |
| T3 after idle delay | |
| Background load | |
| Notes / anomalies | |

Với mỗi counter, hãy ghi rõ đó là current value, peak value hay delta. Không đặt một con số vào cột “Memory” nếu không biết nó đại diện cho đại lượng nào.

## 24. Câu hỏi phân tích sau khi đo

Sau khi có số liệu, trả lời lần lượt:

1. Virtual size có tăng không? Mapping mới nào xuất hiện?
2. RSS hoặc Working Set tăng bao nhiêu?
3. PSS/USS có cho thấy thay đổi về shared/private pages không?
4. Allocated/live bytes của runtime thay đổi thế nào?
5. Sau release, live bytes có giảm không?
6. RSS có giảm cùng tỷ lệ không?
7. Thread count và stack mappings có thay đổi không?
8. Có file-backed mapping hoặc shared memory mới không?
9. Có swap/page fault hoặc memory pressure không?
10. Sau nhiều cycle, memory trở về plateau hay tiếp tục tăng?
11. Công cụ đo có thể đã làm thay đổi trạng thái process không?
12. Có đủ bằng chứng để nói leak, hay mới chỉ có dấu hiệu cần điều tra?

Không cần ép mọi câu trả lời thành một kết luận duy nhất. Có thể ghi rõ phần đã xác minh và giả thuyết cần thêm heap profile hoặc mapping detail.

## 25. Troubleshooting khi số liệu khó hiểu

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| VSZ rất lớn nhưng RSS nhỏ | Reserved region hoặc mapping chưa được chạm tới | Xem mapping và committed counters |
| RSS không giảm sau free | Allocator giữ arena, cache hoặc page vẫn resident | Xem live bytes và lặp workload |
| Private Bytes tăng nhưng Working Set ổn định | Private committed pages chưa resident hoặc bị trim | Kiểm tra page residency và memory pressure |
| RSS lớn hơn PSS nhiều | Nhiều shared pages | Xem shared clean/dirty và process cùng map |
| USS tăng nhưng live bytes không tăng | Copy-on-write, private mapping hoặc runtime overhead | Xem mapping/private dirty pages |
| Heap counter tăng nhưng RSS ổn định | Allocation nằm trong page đã resident hoặc counter khác semantics | Kiểm tra allocator stats và unit |
| RSS tăng khi đọc file lớn | File-backed pages trở thành resident | Xem mapping và page cache |
| RSS giảm nhưng latency tăng | Page reclaim/swap có thể gây page-in | Theo dõi page faults, swap và I/O |
| Thread count tăng kéo VSS tăng | Stack reservation hoặc runtime thread metadata | Xem thread stacks và worker lifecycle |
| Memory tăng mỗi cycle | Leak, cache không giới hạn hoặc resource retention | So sánh live bytes, object ownership và cache size |
| Kết quả mỗi lần khác nhau | Background load, cache state hoặc sampling time khác | Chuẩn hóa workload và thời điểm snapshot |
| Công cụ báo số khác nhau | Khác semantics, scope hoặc thời điểm đo | Ghi tên counter, unit và nguồn |

## 26. Những ngộ nhận thường gặp

**“VSZ là lượng RAM process đang dùng.”** Không. VSZ/VSS mô tả virtual address space hoặc mappings; nhiều vùng chưa resident.

**“RSS là toàn bộ memory mà process sở hữu riêng.”** Không. RSS có thể gồm shared pages được nhiều process cùng tính.

**“PSS và USS có thể cộng để ra RSS.”** Không nên. Chúng là các cách accounting khác nhau; cần hiểu định nghĩa và phạm vi.

**“Private Bytes bằng heap live bytes.”** Không. Private Bytes là counter committed của nền tảng; live bytes là counter allocator/runtime.

**“Free allocation thì RSS phải giảm ngay.”** Không. Allocator có thể giữ page để tái sử dụng hoặc không thể release do fragmentation.

**“Map file 1 GiB nghĩa là chiếm 1 GiB RAM.”** Không. Mapping mở rộng address space; chỉ page được truy cập và resident mới đóng góp vào resident accounting.

**“Tăng RSS luôn có nghĩa memory leak.”** Không. Có thể do cache, file mapping, shared pages, warmup, JIT, thread stack hoặc workload hợp lệ.

**“RSS giảm nghĩa là memory pressure đã hết.”** Không. Page có thể bị swap hoặc reclaim; cần xem host/container pressure và latency.

**“Một snapshot đủ để chẩn đoán leak.”** Không. Cần theo dõi nhiều cycle, live allocation và xu hướng sau cleanup.

**“Mọi runtime đều có cùng cách đo heap.”** Không. Allocator và runtime có semantics riêng; so sánh counter cần chuẩn hóa định nghĩa.

**“Memory profiler không ảnh hưởng process.”** Không. Snapshot, instrumentation và dump có thể tiêu thụ tài nguyên hoặc làm thay đổi timing.

**“OS thu hồi handle khi process exit nên cleanup ứng dụng không cần thiết.”** Không. OS không thể thay ứng dụng commit transaction, requeue job, release lease đúng nghiệp vụ hoặc bảo đảm dữ liệu bền vững.

## 27. Câu hỏi tự kiểm tra

**Tình huống 1.** Một process có VSZ 2 GiB nhưng RSS 180 MiB. Có thể kết luận process đang dùng 2 GiB RAM không?

Không. VSZ là virtual size; nhiều vùng có thể chỉ được reserve hoặc map mà chưa resident. Cần xem RSS/Working Set và mapping detail.

**Tình huống 2.** Sau khi giải phóng batch, runtime live allocation giảm từ 900 MiB xuống 200 MiB nhưng RSS chỉ giảm từ 1.1 GiB xuống 950 MiB. Điều gì có thể giải thích chênh lệch?

Allocator có thể giữ arena/page để tái sử dụng, cache còn giữ dữ liệu, hoặc các mapping khác vẫn resident. Cần xem allocator stats và mapping breakdown qua nhiều cycle.

**Tình huống 3.** Hai process cùng dùng một shared library. Cộng RSS của chúng có thể làm tổng memory bị đếm trùng không?

Có. RSS thường tính shared page trong từng process. PSS phân bổ chi phí shared pages theo tỷ lệ để ước lượng phần đóng góp.

**Tình huống 4.** Một file 500 MiB được memory-map nhưng process chỉ đọc vài vùng nhỏ. Có thể RSS tăng đủ 500 MiB không?

Không nhất thiết. Mapping có thể chiếm address space 500 MiB nhưng chỉ các page đã được truy cập và còn resident mới xuất hiện trong RSS.

**Tình huống 5.** Private Bytes tăng nhưng Working Set gần như không đổi. Có thể xảy ra không?

Có. Private committed memory có thể tăng trong khi các page mới chưa resident hoặc working set chưa giữ chúng. Cần xem page residency và counter semantics.

**Tình huống 6.** RSS tăng sau mỗi cycle, nhưng live allocation trở về cùng một mức sau release. Nên nghi ngờ điều gì?

Có thể là allocator retention, cache, fragmentation hoặc mapping được giữ. Cần xem xu hướng có đạt plateau không và allocator có tái sử dụng memory ở cycle sau không.

**Tình huống 7.** RSS giảm nhưng process bắt đầu phản hồi chậm hơn và swap tăng. Điều gì có thể đang xảy ra?

Một phần page có thể đã bị swap/reclaim. RSS thấp hơn không đồng nghĩa ít áp lực hơn; page fault và I/O khi truy cập lại có thể làm latency tăng.

**Tình huống 8.** Một memory dump được tạo để tìm leak. Cần lưu ý điều gì?

Dump có thể chứa nội dung memory nhạy cảm và có chi phí lớn. Cần quyền truy cập phù hợp, bảo vệ file, kiểm soát retention và hiểu rằng dump là snapshot chứ không tự chứng minh nguyên nhân.

## Tổng kết

Khảo sát memory cần phân biệt address space, reserve, commit, allocation và residency. VSZ/VSS cho biết phạm vi virtual; RSS/Working Set phản ánh page resident; PSS/USS giúp phân tích chia sẻ; private committed và runtime allocation counters mô tả những lớp accounting khác. Không thể dùng một chỉ số để đại diện cho toàn bộ memory của process.

Hãy chụp snapshot ở trạng thái idle, khi workload hoạt động và sau cleanup; giữ input và điều kiện đo ổn định; xem mapping breakdown và lặp nhiều cycle. Nếu live allocation giảm nhưng RSS giữ lại một phần, allocator retention hoặc cache có thể là lời giải thích; nếu live bytes và resource count tiếp tục tăng qua các cycle, cần điều tra ownership và allocation sites. **Mục tiêu của bài thực hành là đọc đúng từng đại lượng và dùng sự thay đổi giữa các snapshot để hình thành giả thuyết có thể kiểm chứng, thay vì kết luận memory leak từ một con số đơn lẻ.**
