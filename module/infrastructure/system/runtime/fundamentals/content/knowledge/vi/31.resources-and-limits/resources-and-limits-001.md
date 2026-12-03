# Phân biệt tài nguyên do runtime quản lý với tài nguyên hệ điều hành

## 1. Vì sao cần phân biệt hai loại tài nguyên?

Một chương trình dùng nhiều tài nguyên để hoạt động: bộ nhớ, thread, task, file, socket, timer, thiết bị, process con và kết nối tới dịch vụ bên ngoài. Một phần được runtime tạo ra và quản lý; phần khác được hệ điều hành cấp phát hoặc kiểm soát. Nhiều đối tượng runtime chỉ là lớp đại diện cho một tài nguyên OS bên dưới.

Nếu nhầm lẫn hai tầng, chương trình có thể:

- Nghĩ rằng thu hồi object là đã đóng file hoặc socket.
- Nghĩ rằng giải phóng object khỏi managed heap sẽ lập tức trả RAM cho hệ điều hành.
- Tạo quá nhiều task dù số OS thread có vẻ nhỏ.
- Đóng wrapper trong khi I/O bất đồng bộ vẫn đang dùng handle.
- Chỉ kiểm tra heap limit mà bỏ qua native memory, file descriptor hoặc process limit.
- Không hiểu vì sao container hết memory dù runtime heap vẫn còn dung lượng.

Bài học thuộc chương **Tài nguyên và giới hạn** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Theo phạm vi module, runtime ở đây là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** tài nguyên runtime là tài nguyên logic hoặc đối tượng mà runtime quản lý; tài nguyên hệ điều hành là tài nguyên được kernel/OS cấp phát và áp giới hạn. Hai nhóm liên hệ với nhau nhưng không đồng nhất. Cần theo dõi cả ownership, vòng đời và giới hạn ở từng tầng.

## 2. Tài nguyên là gì?

**Resource (tài nguyên)** là một năng lực, vùng lưu trữ hoặc đối tượng có giới hạn mà chương trình cần sử dụng. Tài nguyên có thể tiêu thụ dung lượng, thời gian, quyền truy cập hoặc một slot hữu hạn.

Ví dụ:

- Bộ nhớ và vùng địa chỉ.
- CPU time và khả năng lập lịch.
- Thread, task và worker.
- File, socket, pipe và handle.
- Timer, event registration và callback.
- Process con và thiết bị.
- Connection pool, queue slot và buffer.
- GPU context, GPU memory hoặc thiết bị chuyên dụng.

Một số tài nguyên có thể chia sẻ hoặc tái sử dụng; một số tài nguyên cần được giải phóng rõ ràng; một số khác được hệ điều hành tự thu hồi khi process kết thúc.

## 3. Tài nguyên runtime là gì?

**Runtime-managed resource** là tài nguyên logic hoặc đối tượng mà runtime tạo, theo dõi, lập lịch, quản lý vòng đời hoặc cung cấp API để chương trình sử dụng.

Ví dụ:

- Object trên managed heap.
- Task, coroutine, fiber hoặc continuation.
- Thread pool và worker slot do runtime quản lý.
- Timer registration và scheduled callback.
- Stream, connection wrapper hoặc resource object.
- Runtime module, loaded class/type metadata hoặc execution context.
- Buffer và object reference được runtime theo dõi.
- GC roots, finalization queue hoặc runtime handle table.

Runtime có thể quản lý trực tiếp một tài nguyên, hoặc quản lý một wrapper đại diện cho tài nguyên do OS cấp. Vì vậy, tên gọi runtime-managed không có nghĩa tài nguyên đó hoàn toàn nằm trong bộ nhớ riêng của runtime.

## 4. Tài nguyên hệ điều hành là gì?

**OS-managed resource** là tài nguyên được hệ điều hành hoặc kernel cấp phát, quản lý, bảo vệ và áp giới hạn.

Ví dụ:

- Process và kernel thread.
- Virtual address space, physical page và page mapping.
- File descriptor hoặc OS handle.
- Kernel file object, socket và pipe.
- Kernel timer, event object hoặc synchronization object.
- Process con, device handle và shared memory mapping.
- CPU scheduling, memory quota và I/O resource.
- Network buffer, socket buffer và trạng thái kết nối.

Ứng dụng thường truy cập chúng qua system API hoặc system library. Runtime có thể bọc các API này bằng object, task hoặc abstraction cấp cao hơn.

## 5. Phân biệt theo chủ thể quản lý

| Câu hỏi | Runtime-managed resource | OS-managed resource |
| --- | --- | --- |
| Ai tạo/quản lý? | Runtime, framework hoặc thành phần thực thi | Kernel hoặc dịch vụ hệ điều hành |
| Hình dạng thường gặp | Object, task, wrapper, queue, pool entry | Process, thread, handle, page, socket, kernel object |
| Vòng đời | Theo runtime API, scope hoặc lifecycle của object/task | Theo OS API, handle ownership và trạng thái kernel |
| Giới hạn | Runtime configuration, pool/queue limit, heap policy | Process/OS quota, kernel limit, container/host capacity |
| Thu hồi | Runtime cleanup, GC hoặc explicit dispose tùy loại | Close/release OS handle, unmap, terminate hoặc kernel cleanup |
| Quan sát | Runtime metrics, heap/task/queue diagnostics | OS metrics, process counters, handle/thread/page counters |

Đây là phân biệt theo quyền quản lý chính. Một tài nguyên có thể có nhiều lớp quản lý cùng lúc.

## 6. Một đối tượng runtime có thể đại diện cho tài nguyên OS

Ví dụ, một object FileStream có thể giữ một file descriptor hoặc OS handle:

~~~text
Application
    |
    v
Runtime file object / stream wrapper
    |
    v
OS file descriptor or handle
    |
    v
Kernel file object / filesystem
    |
    v
Storage device
~~~

Object runtime và handle OS có vòng đời liên quan nhưng không giống nhau:

- Object runtime có thể còn tồn tại sau khi handle đã đóng.
- Handle có thể còn mở dù ứng dụng không còn giữ reference dễ thấy tới wrapper.
- Một wrapper có thể chia sẻ hoặc duplicate handle theo contract.
- Garbage collection có thể thu hồi wrapper muộn hơn thời điểm ứng dụng ngừng dùng nó.

Vì vậy, cần biết chính xác thao tác nào đóng object runtime và thao tác nào giải phóng tài nguyên OS.

## 7. Bộ nhớ: nhiều tầng cùng tồn tại

Bộ nhớ là ví dụ rõ nhất về sự khác nhau giữa runtime và OS.

Một process có thể có:

- **Managed heap:** vùng runtime dùng cho object được runtime theo dõi.
- **Native heap:** vùng cấp phát qua allocator native hoặc thư viện hệ thống.
- **Thread stacks:** stack của OS thread hoặc stack/task do runtime quản lý.
- **Virtual memory mappings:** vùng địa chỉ được map từ file, shared memory hoặc anonymous memory.
- **Direct/off-heap buffers:** buffer nằm ngoài managed heap hoặc được cấp phát qua API native.
- **Code/JIT memory:** vùng chứa mã máy và metadata thực thi.
- **Memory-mapped files:** vùng địa chỉ ánh xạ tới file.

Các vùng này cuối cùng vẫn nằm trong address space của process hoặc được map vào nó, nhưng được quản lý qua các cơ chế khác nhau.

## 8. Managed heap và bộ nhớ do OS cấp

Managed heap thường được runtime yêu cầu từ OS dưới dạng vùng địa chỉ hoặc page backing. Runtime sau đó chia vùng đó thành các object và tự quản lý allocation/free ở cấp object.

~~~text
Operating system
    |
    +--> Virtual address space / pages
              |
              v
        Runtime memory manager
              |
              +--> Managed heap regions
              |       +--> object A
              |       +--> object B
              |       +--> free space
              |
              +--> GC metadata / allocation metadata
~~~

Khi một object không còn được sử dụng, runtime có thể đánh dấu vùng đó là có thể tái sử dụng. Điều này không có nghĩa OS lập tức nhận lại cùng số byte RAM.

Runtime có thể giữ heap region để phục vụ allocation tiếp theo, hoặc chỉ trả một số page về OS khi chính sách và trạng thái heap cho phép.

## 9. Garbage collection không đồng nghĩa trả bộ nhớ về OS

Garbage collector (GC) xác định và thu hồi object không còn reachable theo mô hình quản lý bộ nhớ của runtime. Sau GC:

- Object có thể bị thu hồi về mặt logic.
- Vùng nhớ của object có thể được tái sử dụng cho object mới.
- Heap có thể compact hoặc thay đổi region.
- Runtime có thể giữ lại heap đã commit để tránh cấp phát lại thường xuyên.
- Một số page có thể được decommit hoặc trả về OS tùy implementation.

Do đó, ba con số có thể khác nhau:

1. Dung lượng object đang sống.
2. Dung lượng heap runtime đã giữ hoặc commit.
3. Bộ nhớ process đang resident trong RAM (RSS/working set).

Không nên kết luận memory leak chỉ từ việc RSS không giảm ngay sau GC. Cũng không nên kết luận không có leak chỉ vì managed heap còn nhiều free space; native memory hoặc OS resources vẫn có thể bị rò rỉ.

## 10. Native memory và off-heap allocation

Native memory có thể được cấp phát ngoài managed heap:

- Native allocator.
- Direct buffer hoặc I/O buffer.
- Memory mapping.
- Thư viện codec, database hoặc graphics.
- GPU/accelerator allocation.
- Runtime/JIT code cache.

Những vùng này có thể không được GC nhìn thấy như object payload thông thường. Runtime wrapper có thể giữ một con trỏ tới vùng native, nhưng việc thu hồi native allocation cần cơ chế riêng.

### Rủi ro

- Managed heap nhỏ nhưng process vẫn vượt memory limit.
- Native allocation không được giải phóng khi wrapper mất reference.
- Buffer bị giải phóng trong khi native code vẫn đang sử dụng.
- Một allocator giữ lại arena/cache khiến RSS không giảm ngay.

Cần theo dõi cả managed heap, native allocation, mapped memory và process memory.

## 11. Virtual memory, resident memory và memory limit

Các chỉ số bộ nhớ không thể dùng thay thế cho nhau:

| Chỉ số | Ý nghĩa khái quát |
| --- | --- |
| Virtual address space | Tổng vùng địa chỉ process đã reserve/map |
| Committed memory | Bộ nhớ mà hệ thống/runtime đã cam kết backing theo semantics nền tảng |
| Resident memory (RSS/working set) | Các page hiện đang resident trong RAM |
| Managed heap used | Phần heap runtime đang dùng cho object sống/được cấp phát |
| Managed heap committed/reserved | Heap runtime đã commit hoặc reserve |
| Native memory | Bộ nhớ cấp qua native allocator, mapping hoặc thư viện ngoài |
| Container memory usage | Mức sử dụng được accounting theo cơ chế container/cgroup hoặc nền tảng tương đương |

Một process có thể reserve address space lớn nhưng chỉ dùng ít RAM resident. Ngược lại, một ứng dụng có managed heap vừa phải vẫn có thể dùng nhiều native memory.

## 12. Thread runtime và kernel thread

Thread là ví dụ khác về tài nguyên nhiều tầng:

- Runtime có thể quản lý logical task, fiber hoặc user-level thread.
- Runtime có thể duy trì thread pool gồm các worker.
- OS quản lý kernel thread và lập lịch chúng trên CPU.
- Một runtime task có thể chạy trên một kernel thread rồi chuyển sang worker khác tùy mô hình.

### Mô hình một-một

Mỗi thread runtime tương ứng với một kernel thread. Số lượng thread ứng dụng tăng thường kéo theo số kernel thread tăng.

### Mô hình nhiều-một hoặc nhiều-nhiều

Nhiều task/fiber có thể được multiplex lên một hoặc một nhóm kernel thread. Điều này giúp tạo nhiều đơn vị công việc nhẹ hơn, nhưng runtime phải quản lý scheduler, stack/context và blocking behavior.

Một task count lớn không nhất thiết đồng nghĩa cùng số kernel thread; ngược lại, số thread OS có thể lớn do thư viện hoặc runtime tạo thêm worker.

## 13. Task, coroutine và worker slot

Task/coroutine thường biểu diễn một đơn vị công việc logic. Nó có thể:

- Chờ I/O mà không chiếm kernel thread trong suốt thời gian chờ.
- Yield để runtime chạy task khác.
- Tiếp tục trên worker thread khác.
- Giữ continuation, local state và context.

Runtime có thể quản lý hàng nghìn hoặc nhiều task nhưng giới hạn số worker thread. Các giới hạn này khác với OS process/thread limit.

### Task không miễn phí

Task vẫn tiêu thụ memory cho state/continuation, queue slot, timer registration và bookkeeping. Nếu tạo task không giới hạn, runtime có thể cạn bộ nhớ hoặc queue dù số kernel thread thấp.

## 14. Thread stack và task stack

OS thread thường có stack với kích thước reserve/commit theo chính sách nền tảng. Runtime task có thể dùng:

- Stack riêng.
- Segmented/growable stack.
- Heap-allocated continuation thay vì stack truyền thống.
- Shared worker stack với trạng thái task được lưu riêng.

Các mô hình có chi phí và giới hạn khác nhau. Không nên suy ra stack size của task từ stack size của kernel thread.

Stack overflow có thể xuất hiện ở tầng OS thread hoặc do giới hạn stack/task của runtime. Cần xác định tầng phát sinh và cách runtime chuyển lỗi.

## 15. File object runtime và file handle OS

Một file API cấp cao có thể cung cấp stream, reader/writer hoặc buffered file object. Bên dưới, OS có thể cấp file descriptor hoặc handle.

Hai tầng có trách nhiệm khác nhau:

- Runtime wrapper quản lý buffer, encoding, trạng thái đọc/ghi và API.
- OS handle đại diện quyền truy cập tới file/kernel object.
- Kernel quản lý file operation, cache, permission và tương tác filesystem.

Đóng wrapper thường phải flush/cleanup theo contract và đóng handle mà nó sở hữu. Nhưng wrapper không nên đóng handle dùng chung nếu ownership không thuộc về nó.

### Mở nhiều file

Ứng dụng có thể hết file descriptor/handle dù heap vẫn còn dung lượng. Đây là giới hạn OS/process, không phải managed heap limit.

## 16. Socket và network resource

Một socket runtime object thường bọc socket handle do OS cấp. Ngoài object wrapper, kết nối còn có:

- Kernel socket state.
- Send/receive buffers.
- TCP control block hoặc protocol state.
- Timer và retransmission state.
- NAT/firewall/load balancer state bên ngoài host.
- Connection pool entry và request state ở runtime/application.

Đóng object wrapper, shutdown một hướng và đóng socket handle có semantics khác nhau. Connection pool có thể giữ socket mở sau khi request hoàn tất để tái sử dụng.

### Vì sao connection count có thể khác nhau?

Runtime có thể có nhiều connection wrapper, logical request hoặc pool entry; OS chỉ đếm socket handle thực tế theo cách accounting của nó. Cần phân biệt active request, pooled idle connection, half-closed socket và kernel socket.

## 17. Timer và event registration

Runtime có thể quản lý timer object, scheduled callback hoặc deadline queue. OS có thể cung cấp timer primitive, waitable object, event notification hoặc timer queue.

Một timer runtime có thể:

- Chỉ là entry trong priority queue của event loop.
- Dùng một OS timer chung cho nhiều callback.
- Tạo timer handle riêng ở OS.
- Dựa trên scheduler tick hoặc clock API.

Hủy timer runtime không nhất thiết tương đương giải phóng ngay một OS timer object riêng, vì implementation có thể dùng một timer dùng chung. Ngược lại, một event registration bị bỏ quên có thể giữ kernel handle hoặc callback reference.

## 18. Process con và process object

Runtime hoặc application framework có thể cung cấp Process object để khởi chạy và theo dõi process con. Object này là abstraction runtime; process thật được OS tạo và quản lý.

Các tài nguyên liên quan:

- PID hoặc process identifier.
- Kernel process object.
- Kernel thread trong process con.
- Pipe, socket hoặc handle được kế thừa/chia sẻ.
- Exit status và process notification.
- Buffer/reader/writer của runtime dùng để giao tiếp.

Nếu ứng dụng chỉ bỏ reference tới Process wrapper mà không chờ hoặc quản lý process con theo contract, process con có thể vẫn tiếp tục chạy và giữ tài nguyên OS.

## 19. Device, GPU và accelerator resources

Một runtime đồ họa hoặc tính toán có thể cung cấp object đại diện cho:

- GPU context.
- Command queue.
- Buffer/texture.
- Shader/program object.
- Accelerator stream/event.
- Device memory allocation.

Driver và OS quản lý device context, mapping, DMA buffer, kernel queue và quyền truy cập thiết bị. Object runtime có thể chỉ là handle cấp cao tới các resource đó.

Một object được thu hồi ở managed heap chưa chắc đã giải phóng GPU memory nếu native/device resource chưa được destroy theo contract.

## 20. Resource ownership và lifetime

Mỗi tài nguyên cần có owner rõ ràng:

- Thành phần nào tạo tài nguyên?
- Ai được phép sử dụng?
- Ai chịu trách nhiệm đóng hoặc giải phóng?
- Có thể chia sẻ giữa nhiều consumer không?
- Tài nguyên có được transfer ownership không?
- Điều gì xảy ra khi owner bị hủy hoặc task bị cancel?

### Ownership không đồng nghĩa reference

Nhiều object có thể giữ reference tới cùng một tài nguyên, nhưng chỉ một thành phần có quyền đóng hoặc hủy nó. Nếu mỗi consumer đều tự close, có thể xảy ra double-close hoặc use-after-close.

Một thiết kế tốt phân biệt rõ owner, borrower và shared reference.

## 21. Garbage collection không thay thế explicit cleanup

GC phù hợp để thu hồi object memory không còn reachable. Nó không bảo đảm giải phóng kịp thời mọi tài nguyên OS hoặc tài nguyên ngoài heap.

Các tài nguyên cần cleanup rõ ràng thường gồm:

- File và socket handle.
- Database connection.
- Lock và synchronization handle.
- Native memory và GPU resource.
- Process con.
- Subscription, event registration và timer.
- Transaction hoặc lease bên ngoài.

Finalizer hoặc cleanup hook do GC kích hoạt có thể chạy không đúng thời điểm, chạy trễ hoặc không chạy trước khi process kết thúc. Không nên dựa vào finalization để giữ giới hạn file/socket hoặc đảm bảo transaction.

## 22. Explicit close, dispose và scope

Một API có thể cung cấp thao tác close/dispose/release hoặc một scope tự động cleanup khi ra khỏi phạm vi.

Nguyên tắc:

- Đóng tài nguyên ngay khi công việc kết thúc.
- Đảm bảo cleanup cả khi exception hoặc cancellation xảy ra.
- Chỉ owner thực hiện close cuối cùng.
- Không dùng tài nguyên sau khi đã close.
- Nếu nhiều bên chia sẻ, dùng reference counting hoặc ownership protocol rõ.
- Cleanup phải idempotent nếu API cho phép gọi nhiều lần.

### Cleanup theo thứ tự phụ thuộc

Nếu stream phụ thuộc socket, hãy đóng stream trước hoặc theo đúng contract wrapper. Nếu task đang dùng buffer, phải chờ/cancel operation hoàn tất trước khi giải phóng buffer. Thứ tự cleanup cần theo quan hệ phụ thuộc.

## 23. Resource limit ở nhiều tầng

Một ứng dụng có thể chịu nhiều lớp giới hạn đồng thời:

~~~text
Application policy
    - maximum concurrent requests
    - queue capacity
    - connection pool size
          |
          v
Runtime limits
    - heap/GC policy
    - task and worker limits
    - runtime handle/buffer limits
          |
          v
Process limits
    - address space
    - open handles
    - process/thread count
          |
          v
OS / container limits
    - memory and CPU quota
    - file/process limits
    - device and I/O policy
          |
          v
Host / infrastructure capacity
    - physical RAM and CPU
    - storage and network
    - external service quotas
~~~

Một request có thể bị từ chối ở bất kỳ tầng nào. Giới hạn gần ứng dụng giúp kiểm soát tải; giới hạn OS/container bảo vệ host và các workload khác.

## 24. Runtime limit và OS limit khác nhau thế nào?

| Loại giới hạn | Ví dụ | Hậu quả khi chạm ngưỡng |
| --- | --- | --- |
| Application policy | Max concurrent request, queue length | Backpressure, reject hoặc queue wait |
| Runtime memory | Heap maximum, allocation budget | Allocation failure, GC pressure hoặc runtime error |
| Runtime scheduler | Worker count, task queue capacity | Task chờ, reject hoặc starvation |
| Process/OS | Handle, descriptor, thread, address-space limit | System call thất bại hoặc không tạo được tài nguyên |
| Container/cgroup | Memory limit, CPU quota, PID limit | Throttle, allocation failure hoặc process bị kill tùy cơ chế |
| Host/infrastructure | RAM, CPU, storage, network capacity | Contention, latency tăng hoặc service unavailable |
| External service | Database connection quota, API rate limit | Request bị từ chối hoặc throttled từ dependency |

Một limit có thể được triển khai ở nhiều tầng. Ví dụ connection pool giới hạn số connection ở application; OS cũng có giới hạn handle; database server có giới hạn session riêng.

## 25. Memory limit và heap maximum

Heap maximum là giới hạn của vùng heap mà runtime quản lý theo cấu hình hoặc implementation. Nó không nhất thiết bằng memory limit của process/container.

Ví dụ:

- Heap tối đa 2 GB.
- Native library dùng 700 MB.
- Thread stacks và code cache dùng thêm 300 MB.
- Memory mapping và shared buffers dùng thêm 400 MB.

Tổng process memory có thể vượt container limit 3 GB dù managed heap chưa chạm 2 GB.

Ngược lại, heap maximum có thể lớn hơn memory limit của container. Runtime có thể khởi động được nhưng gặp allocation failure hoặc bị OS/container terminate khi tổng memory tăng.

## 26. CPU quota và scheduler

Runtime scheduler có thể quản lý worker count hoặc mức concurrency logic. OS/container scheduler quyết định thời gian CPU thực tế được cấp.

Các khái niệm cần phân biệt:

- **Worker limit:** số worker runtime được tạo.
- **Thread limit:** số kernel thread process được phép dùng.
- **CPU affinity:** tập CPU mà process/thread được phép chạy.
- **CPU quota:** lượng CPU time được phép dùng trong một chu kỳ.
- **CPU shares/weight:** trọng số tương đối khi cạnh tranh CPU.
- **Host capacity:** năng lực CPU vật lý thực có.

Một runtime có 16 worker không có nghĩa process luôn nhận được 16 CPU core. Container quota có thể chỉ cho phép một phần CPU, dẫn tới queue delay và timer lateness.

## 27. Handle, descriptor và giới hạn kernel

File descriptor trên Unix-like hoặc HANDLE trên Windows là ví dụ về tài nguyên OS. Chúng có thể đại diện cho file, socket, pipe, event, process hoặc object khác tùy nền tảng.

Process có thể cạn handle vì:

- Không close file/socket.
- Mở kết nối trong vòng lặp nhưng không trả về pool.
- Event registration hoặc timer bị giữ.
- Process con và pipe không được cleanup.
- Handle bị duplicate mà không đóng bản sao.

Triệu chứng thường không phải heap out-of-memory. System call tạo tài nguyên mới có thể trả lỗi; ứng dụng cần ghi nhận loại tài nguyên và nơi tạo.

## 28. Connection pool, queue và backpressure

Pool và queue thường là runtime/application-managed resources, nhưng chúng giữ hoặc điều phối OS resources:

- Connection pool giữ socket/database connection.
- Worker pool giữ kernel thread.
- I/O queue giữ buffer, request và event registration.
- Message queue giữ memory và có thể giữ file/socket handle.

Nếu queue không có giới hạn, hệ thống có thể nhận nhiều công việc hơn khả năng xử lý, làm memory và latency tăng.

### Backpressure

Backpressure giới hạn tốc độ nhận công việc theo năng lực xử lý:

- Giới hạn queue capacity.
- Giới hạn số request in-flight.
- Từ chối hoặc trả trạng thái retryable khi quá tải.
- Tạm dừng producer nếu protocol hỗ trợ.
- Dùng timeout/deadline và cancellation.
- Điều chỉnh pool size theo quota và latency quan sát được.

Giới hạn ở application giúp bảo vệ cả runtime lẫn OS khỏi cạn tài nguyên dây chuyền.

## 29. Resource exhaustion và biểu hiện

| Tài nguyên cạn | Biểu hiện có thể gặp | Nơi cần kiểm tra |
| --- | --- | --- |
| Managed heap | Allocation failure, GC liên tục, pause tăng | Heap usage, allocation rate, live object |
| Native memory | Process memory tăng dù heap ổn định | Native allocator, direct buffer, mapping, library |
| OS handles/descriptors | Open/create socket/file thất bại | Handle count, close path, leak |
| Kernel threads | Tạo thread thất bại, scheduling overhead | Thread count, stack reservation, process limit |
| Runtime task slots/queue | Task chờ lâu, queue full | Task count, queue depth, worker saturation |
| CPU quota | Latency tăng, throttling | CPU usage, throttled time, runnable queue |
| File/socket quota | I/O setup thất bại | Process/OS limit, pool, cleanup |
| GPU/device memory | Allocation hoặc command submission thất bại | Driver/device counters, context lifetime |
| External connection quota | Dependency từ chối connection | Pool, server quota, retry rate |

Không nên chẩn đoán mọi lỗi cấp phát là heap leak. Cần xác định chính xác resource class và tầng limit.

## 30. Rò rỉ tài nguyên khác rò rỉ bộ nhớ

**Memory leak** là bộ nhớ không còn cần thiết nhưng vẫn bị giữ hoặc không thể tái sử dụng/thu hồi theo mong đợi.

**Resource leak** là tài nguyên như handle, socket, timer, connection, lock hoặc process con không được giải phóng đúng lúc.

Hai loại có thể cùng xảy ra nhưng không bắt buộc:

- Một chương trình có thể heap nhỏ nhưng rò rỉ file descriptor.
- Một chương trình có thể close mọi socket nhưng giữ nhiều object trong heap.
- Một wrapper có thể bị GC nhưng native handle vẫn bị leak nếu cleanup không được gắn đúng.
- Một process có thể giữ nhiều idle connection có chủ đích, không phải leak nếu pool có giới hạn và lifecycle rõ.

## 31. Ownership và giới hạn khi chia sẻ tài nguyên

Chia sẻ tài nguyên giúp tiết kiệm nhưng cần kiểm soát:

- Reference count hoặc lease.
- Exclusive/shared access.
- Lock và synchronization.
- Pool capacity.
- Timeout khi mượn resource.
- Cleanup khi consumer crash hoặc cancel.
- Quy tắc trả resource về pool.

Một lock bị giữ mãi có thể không làm tăng memory nhưng làm hệ thống mất khả năng tiến triển. Một connection bị giữ bởi request treo có thể làm pool cạn dù OS còn đủ socket quota.

## 32. Quản lý tài nguyên trong môi trường container

Container thường chia sẻ kernel host nhưng có thể bị giới hạn qua cgroup hoặc cơ chế tương đương:

- Memory limit và memory accounting.
- CPU quota/weight.
- PID/thread limit.
- I/O bandwidth hoặc IOPS.
- Device access.

Runtime trong container có thể nhìn thấy một số giới hạn qua cgroup hoặc API nền tảng, nhưng behavior phụ thuộc phiên bản kernel, runtime/container engine và cấu hình.

### Vì sao runtime cần nhận biết container limit?

Nếu runtime chỉ dựa vào tổng tài nguyên host, nó có thể tạo quá nhiều worker hoặc đặt heap maximum quá lớn so với quota container. Kết quả là workload bị throttle, OOM kill hoặc mất ổn định.

Nên cấu hình heap, worker, connection pool và concurrency theo quota thực tế của workload.

## 33. Cleanup khi exception, cancellation hoặc process shutdown

Resource lifecycle phải xử lý mọi đường thoát:

- Thành công bình thường.
- Exception giữa thao tác.
- Timeout.
- Cancellation.
- Worker/thread bị dừng.
- Process shutdown.
- Host hoặc container bị terminate đột ngột.

Không phải mọi trường hợp đều có cơ hội chạy cleanup code. Khi process bị kill hoặc host mất nguồn, OS sẽ thu hồi một số process-owned resources, nhưng external transaction, remote lease hoặc side effect có thể vẫn tồn tại.

### Graceful shutdown

Một quy trình shutdown có thể:

1. Ngừng nhận request mới.
2. Ngừng tạo task mới.
3. Chờ hoặc cancel task đang chạy theo deadline.
4. Flush dữ liệu và hoàn tất transaction phù hợp.
5. Đóng connection, file, device handle và event registration.
6. Dừng worker/thread pool.
7. Ghi nhận resource còn dang dở trước khi kết thúc.

Force termination cần được xem như crash path, không giả định cleanup của runtime/application đã chạy.

## 34. Quan sát tài nguyên ở cả runtime và OS

Để chẩn đoán đầy đủ, cần ghép metrics của runtime với metrics của process/OS:

| Runtime metrics | OS/process metrics |
| --- | --- |
| Live object/heap usage | RSS/working set, committed memory |
| Allocation rate và GC pause | Page fault, paging, memory pressure |
| Task count và queue depth | Kernel thread/process count |
| Worker utilization | CPU usage, throttling, run queue |
| Runtime connection pool | Open socket/handle count |
| Timer/callback queue | Kernel timer/event resource nếu quan sát được |
| Native buffer counters nếu có | Process memory map/native memory |
| Runtime exception/cancellation | Process exit, OS error và resource-limit event |

### Correlation

Khi heap giảm nhưng RSS không giảm, có thể runtime giữ heap region hoặc process còn native/mapped memory. Khi task count ổn định nhưng latency tăng, có thể OS CPU quota bị throttle hoặc worker bị block. Cần đối chiếu thời gian và resource class thay vì nhìn một metric đơn lẻ.

## 35. Quy trình chẩn đoán resource limit

1. **Xác định triệu chứng:** allocation failure, thread creation failure, handle exhaustion, queue full hay throttling?
2. **Xác định resource class:** memory, CPU, thread, file/socket, timer, device hay external quota?
3. **Xác định owner:** runtime object, application pool hay OS handle?
4. **Đo ở runtime:** heap, task, queue, worker, pool và native allocation.
5. **Đo ở OS/container:** process memory, handles, threads, CPU quota, cgroup và kernel errors.
6. **Tìm nơi tạo:** call site nào mở, cấp phát hoặc đăng ký resource?
7. **Kiểm tra cleanup:** close/dispose, cancellation, finalization và shutdown có chạy đúng không?
8. **Kiểm tra chia sẻ:** pool, lock, reference count hoặc lease có bị giữ quá lâu?
9. **Kiểm tra limit:** runtime config, process limit, container quota, host capacity và external service quota.
10. **Thử nghiệm có kiểm soát:** tải tăng dần, fault injection và quan sát resource sau khi workload kết thúc.
11. **Đặt guardrail:** bounded queue, concurrency limit, timeout, backpressure và alert.

## 36. Thiết kế giới hạn và chính sách sử dụng tài nguyên

Một hệ thống bền vững không chỉ phát hiện cạn tài nguyên mà cần giới hạn từ trước:

- Đặt heap/native memory budget phù hợp với process/container.
- Giới hạn worker, task, queue và request in-flight.
- Giới hạn connection pool và thời gian giữ connection.
- Đóng file/socket/timer theo ownership rõ ràng.
- Dùng timeout và cancellation cho thao tác có thể treo.
- Áp dụng backpressure khi producer nhanh hơn consumer.
- Dành capacity cho shutdown, health check và recovery.
- Theo dõi headroom và cảnh báo trước khi chạm quota.

Không nên đặt mọi giới hạn bằng một con số cố định cho mọi môi trường. Cần dựa trên workload, quota, latency mục tiêu và khả năng phục hồi.

## 37. Ví dụ tổng hợp: service xử lý request

Một service nhận request qua socket, tạo task, đọc file và truy vấn database:

| Tài nguyên | Tầng quản lý chính | Cần kiểm soát |
| --- | --- | --- |
| Request task | Runtime/application | Task count, deadline, cancellation |
| Worker thread | Runtime + OS | Worker limit, kernel thread count, CPU quota |
| Request buffer | Runtime hoặc native allocator | Byte budget, lifetime, release |
| Socket | OS, được runtime wrapper quản lý | Handle ownership, pool size, close |
| File stream | Runtime wrapper + OS handle | Explicit close, buffering, descriptor limit |
| Database connection | Application pool + OS/network + database server | Pool capacity, lease, timeout, remote quota |
| Managed objects | Runtime memory manager | Allocation rate, live heap, GC pressure |
| Native library buffer | Native allocator/driver | Native memory budget, explicit release |

Nếu service nhận tải nhanh hơn tốc độ xử lý, task queue và buffer có thể tăng. Nếu chỉ giới hạn worker mà không giới hạn queue, hệ thống vẫn có thể cạn memory. Nếu chỉ giới hạn heap, native buffer và socket handle vẫn có thể vượt quota.

Thiết kế cần giới hạn đồng thời số request, queue capacity, memory budget và pool size; khi quá tải, trả backpressure hoặc từ chối có kiểm soát.

## 38. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Runtime object chính là tài nguyên OS.» | Object có thể chỉ là wrapper quản lý một OS handle hoặc tài nguyên logic. |
| «GC chạy là mọi tài nguyên được giải phóng.» | GC thu hồi object memory; file, socket, native memory và device resource cần cleanup theo contract. |
| «Heap còn trống nghĩa process còn đủ memory.» | Native memory, stacks, mappings và container limit vẫn có thể cạn. |
| «RSS không giảm sau GC chứng minh memory leak.» | Runtime/allocator có thể giữ page để tái sử dụng; cần xem live heap và native memory. |
| «Task count bằng kernel thread count.» | Nhiều task có thể multiplex lên một nhóm worker thread. |
| «Đóng wrapper luôn đóng handle bên dưới.» | Phụ thuộc ownership và contract; wrapper có thể không sở hữu handle hoặc handle được chia sẻ. |
| «Bỏ reference tới process object sẽ dừng process con.» | Process OS có thể vẫn chạy nếu không được terminate/wait theo contract. |
| «Timer runtime luôn tương ứng một kernel timer.» | Runtime có thể multiplex nhiều timer trên một OS timer hoặc event loop. |
| «Chỉ cần theo dõi heap maximum.» | Cần theo dõi native memory, handles, threads, queues, CPU và external quotas. |
| «Container có toàn bộ tài nguyên của host.» | Container có thể bị quota và policy giới hạn. |
| «Resource leak và memory leak là một.» | Có thể xảy ra độc lập; handle, lock, connection hoặc process cũng có thể bị leak. |
| «Process bị kill thì mọi side effect được rollback.» | OS thu hồi process-owned resources nhưng remote transaction hoặc external side effect có thể vẫn tồn tại. |

## 39. Tự kiểm tra

**Câu 1.** Runtime-managed resource khác OS-managed resource ở điểm nào?

**Câu 2.** Vì sao một FileStream object và file handle bên dưới không phải cùng một tài nguyên?

**Câu 3.** Vì sao GC thu hồi object không đồng nghĩa RSS giảm ngay?

**Câu 4.** Vì sao process có thể hết memory limit dù managed heap chưa đạt maximum?

**Câu 5.** Task/coroutine khác kernel thread thế nào?

**Câu 6.** Vì sao bỏ reference tới Process wrapper không bảo đảm process con đã kết thúc?

**Câu 7.** Vì sao resource limit cần được kiểm tra ở runtime, process, container và host?

**Câu 8.** Backpressure giúp ngăn loại resource exhaustion nào?

**Câu 9.** Resource leak có thể xảy ra mà không có memory leak không? Hãy nêu ví dụ.

**Câu 10.** Khi service bị lỗi tạo socket mới, cần đo những thông tin nào trước khi kết luận heap đã cạn?

### Gợi ý đáp án

1. Runtime resource là object/tác vụ/tài nguyên logic do runtime quản lý; OS resource là process, thread, page, handle, socket hoặc kernel object do hệ điều hành quản lý.
2. FileStream quản lý API/buffer/lifecycle ở runtime; handle là tài nguyên OS đại diện quyền truy cập file. Ownership và vòng đời có liên quan nhưng không đồng nhất.
3. GC có thể chỉ tái sử dụng vùng heap; runtime hoặc allocator giữ page, nên RSS có thể không giảm ngay.
4. Native allocation, thread stacks, mapped memory, code cache, shared buffers hoặc OS accounting có thể làm tổng process/container memory vượt limit.
5. Task là đơn vị công việc logic do runtime schedule; kernel thread là execution resource do OS lập lịch. Nhiều task có thể chạy luân phiên trên một nhóm kernel thread.
6. Wrapper chỉ đại diện/quan sát process; process thật do OS quản lý và có thể tiếp tục chạy nếu chưa terminate hoặc chờ theo contract.
7. Mỗi tầng có quota và cơ chế accounting riêng; một tài nguyên có thể bị chặn ở runtime, process, cgroup, host hoặc dịch vụ ngoài.
8. Backpressure giới hạn queue, in-flight work và buffer growth, tránh memory exhaustion, worker saturation và latency tăng dây chuyền.
9. Có. Ví dụ ứng dụng mở socket nhưng không close, trong khi heap vẫn ổn định; handle quota có thể cạn.
10. Open handle/socket count, process/OS descriptor limit, container PID/resource policy, socket errors, pool usage và cleanup path; đồng thời xem memory nhưng không mặc định heap là nguyên nhân.

## 40. Ghi nhớ

Khi phân tích một tài nguyên, hãy hỏi:

1. **Ai quản lý nó?** Runtime, application pool, OS/kernel, driver hay dịch vụ bên ngoài?
2. **Nó đại diện cho điều gì?** Object logic, wrapper, handle, page, thread, socket hay quota?
3. **Ai sở hữu vòng đời?** Ai tạo, ai dùng, ai close/release và điều gì xảy ra khi cancel?
4. **Giới hạn nằm ở tầng nào?** Runtime, process, container, host hay dependency ngoài?
5. **Đang đo chỉ số nào?** Heap used, RSS, native memory, task count, kernel thread, handle hay queue?
6. **Có guardrail nào?** Pool/queue bounded, timeout, backpressure, cleanup và alert đã được thiết kế chưa?

Tài nguyên runtime và tài nguyên hệ điều hành liên hệ chặt chẽ nhưng không đồng nhất. Runtime có thể quản lý object, task, heap, timer và wrapper; OS quản lý process, kernel thread, page, file descriptor, socket, device và quota nền tảng. Một object runtime có thể giữ một OS handle, trong khi GC chỉ thu hồi object memory và không bảo đảm đóng kịp thời mọi tài nguyên bên dưới. Giới hạn thực tế có thể đến từ runtime, process, container, host hoặc dịch vụ ngoài; vì vậy cần đo đúng tầng, xác định ownership, cleanup rõ ràng và áp dụng bounded pool/queue, timeout cùng backpressure.

Đối với **runtime của chương trình và phần mềm nói chung**, phân biệt đúng hai tầng giúp tránh resource leak, hiểu chính xác memory usage, thiết kế scheduler và pool hợp lý, chẩn đoán resource exhaustion và vận hành ổn định trong môi trường có quota.
