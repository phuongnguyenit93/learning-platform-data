# Các dịch vụ tùy chọn như quản lý bộ nhớ, lập lịch và bảo vệ

Máy ảo (virtual machine, VM) cung cấp một môi trường thực thi được mô tả bằng một mô hình tài nguyên hoặc một tập quy tắc nhất định. Tùy loại máy ảo và mục tiêu thiết kế, môi trường đó có thể chỉ cung cấp phần trừu tượng tối thiểu để chạy công việc, hoặc có thêm các dịch vụ như quản lý bộ nhớ, lập lịch, bảo vệ/isolation, quản lý thiết bị, snapshot, giám sát và giới hạn tài nguyên.

Không phải máy ảo nào cũng tự cung cấp tất cả các dịch vụ này. Một số dịch vụ thuộc hypervisor, một số thuộc hệ điều hành khách, một số thuộc runtime chạy bên trong process, và một số chỉ xuất hiện khi được bật hoặc cấu hình. Nếu gộp chúng thành một khối “VM làm tất cả”, ta dễ nhầm trách nhiệm, đặt sai kỳ vọng về an toàn hoặc hiệu năng, và khó tìm nguyên nhân khi một giới hạn tài nguyên được kích hoạt.

Bài học thuộc chương **Máy ảo** của **RUNTIME_FUNDAMENTALS**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Vì vậy, các dịch vụ được trình bày ở mức kiến trúc thực thi và quản lý tài nguyên; chúng có thể xuất hiện trong hypervisor, process VM, container runtime, hệ điều hành hoặc runtime ứng dụng tùy thiết kế.

## 1. Máy ảo có thể cung cấp nhiều hơn một môi trường thực thi

Một VM thường tạo ra một ranh giới trừu tượng giữa phần mềm đang chạy và tài nguyên bên dưới. Phần mềm nhìn thấy một tập CPU, bộ nhớ, thiết bị hoặc quy tắc thực thi do lớp ảo hóa trình bày.

Ngoài việc tạo môi trường thực thi, hệ thống có thể cung cấp các dịch vụ bổ sung:

- Cấp phát, ánh xạ, thu hồi hoặc theo dõi bộ nhớ.
- Lập lịch CPU ảo, thread, task hoặc công việc nền.
- Cô lập không gian địa chỉ và quyền truy cập.
- Giới hạn CPU, memory, I/O và số lượng tài nguyên.
- Quản lý thiết bị ảo, mạng và lưu trữ.
- Snapshot, checkpoint, restore hoặc live migration.
- Theo dõi trạng thái, metrics, tracing và debugging.
- Quản lý thời gian, timer và đồng hồ ảo.

Những dịch vụ này có thể là thành phần cốt lõi của một sản phẩm VM, phần mở rộng tùy chọn, cấu hình triển khai hoặc trách nhiệm của lớp khác.

## 2. Phân biệt các lớp thường được gọi là VM

Từ “máy ảo” được dùng cho nhiều loại môi trường. Trước khi nói dịch vụ nào là tùy chọn, cần xác định đang nói tới lớp nào.

### 2.1. System virtual machine và hypervisor

System VM mô phỏng hoặc ảo hóa một máy tính để chạy một hệ điều hành khách (guest OS). Hypervisor hoặc virtual machine monitor quản lý các tài nguyên được cấp cho VM:

- vCPU (virtual CPU).
- Bộ nhớ vật lý khách hoặc vùng RAM được ánh xạ.
- Thiết bị lưu trữ, mạng và thiết bị ảo.
- Quyền truy cập giữa các VM.
- Lịch chạy vCPU trên CPU vật lý.

Guest OS vẫn có thể tự quản lý process, thread, file system và bộ nhớ bên trong môi trường của nó.

### 2.2. Process VM hoặc execution VM

Process VM cung cấp một mô hình máy trừu tượng cho một process hoặc một workload. Nó có thể quản lý:

- Instruction hoặc operation được thực thi.
- Bộ nhớ của workload.
- Task/thread hoặc execution context.
- Kiểm tra quyền và giới hạn thao tác.
- Chuyển đổi giữa biểu diễn trung gian và lệnh máy.

Một process VM có thể có managed heap hoặc garbage collection, nhưng đó không phải yêu cầu bắt buộc của mọi VM. Một môi trường thực thi khác có thể dùng cấp phát tường minh hoặc giao phần lớn việc quản lý bộ nhớ cho hệ điều hành.

### 2.3. Runtime bên trong process và container runtime

Runtime ứng dụng có thể cung cấp scheduler cho task, memory manager, event loop hoặc sandbox API. Container runtime thường cấu hình namespace, cgroup, filesystem và network isolation dựa trên tính năng của kernel; nó không nhất thiết là một hypervisor hay một VM phần cứng.

### 2.4. Sơ đồ các lớp

```mermaid
flowchart TD
    A["Phần cứng / CPU / RAM / thiết bị"] --> B["Hypervisor hoặc lớp ảo hóa"]
    B --> C["System VM: vCPU, RAM và thiết bị ảo"]
    C --> D["Guest OS: process, thread, memory và file system"]
    D --> E["Process / ứng dụng"]
    E --> F["Runtime ứng dụng: task, heap, event loop nếu có"]
    B -. "Một số dịch vụ có thể do lớp này cung cấp" .-> G["Isolation, quota, snapshot, migration"]
    D -. "Một số dịch vụ có thể do lớp này cung cấp" .-> H["Virtual memory, scheduler, access control"]
    F -. "Một số dịch vụ có thể do lớp này cung cấp" .-> I["Managed memory, task scheduler, sandbox API"]
```

Sơ đồ cho thấy cùng một tên dịch vụ có thể có nhiều cách triển khai ở các lớp khác nhau. Ví dụ, hypervisor lập lịch vCPU, guest OS lập lịch thread và runtime ứng dụng lập lịch task. Chúng không phải cùng một scheduler.

## 3. Dịch vụ tùy chọn nghĩa là gì?

Một dịch vụ được xem là tùy chọn khi VM hoặc nền tảng không bắt buộc phải cung cấp nó trong mọi cấu hình, hoặc khi người triển khai có thể bật, tắt, thay thế hay giao trách nhiệm cho lớp khác.

“Tùy chọn” không có nghĩa dịch vụ đó không quan trọng. Nó có nghĩa:

- Mô hình thực thi cơ bản vẫn có thể tồn tại khi không có dịch vụ đó.
- Dịch vụ có thể chỉ được cung cấp bởi một loại VM hoặc một phiên bản.
- Dịch vụ có thể cần module, extension, driver hoặc policy riêng.
- Người vận hành có thể chọn implementation khác.
- Một số tính năng chỉ có trong cấu hình đặc biệt hoặc sản phẩm cụ thể.

Ví dụ, VM có thể cung cấp memory isolation nhưng không tự thu gom object; có thể cấp vCPU nhưng để guest OS lập lịch thread; có thể giới hạn RAM nhưng không cung cấp scheduler task cấp ứng dụng.

### 3.1. Phân biệt dịch vụ bắt buộc, tùy chọn và bên ngoài

| Loại | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Dịch vụ nền tảng bắt buộc | Cần để mô hình VM hoạt động theo hợp đồng | Cung cấp môi trường thực thi hoặc tài nguyên ảo đã cam kết |
| Dịch vụ tùy chọn | Có thể bật/tắt hoặc chỉ có ở một cấu hình | Snapshot, ballooning, managed heap, telemetry |
| Dịch vụ do lớp khác cung cấp | VM không trực tiếp thực hiện | Guest OS scheduling, ứng dụng tự quản lý pool |
| Dịch vụ mở rộng | Được thêm qua plugin, agent hoặc module | Backup agent, device passthrough, policy extension |

Ranh giới cụ thể phụ thuộc kiến trúc. Cần xem tài liệu sản phẩm và hợp đồng triển khai thay vì suy luận chỉ từ tên “VM”.

## 4. Quản lý bộ nhớ ở các lớp khác nhau

“Quản lý bộ nhớ” có thể chỉ nhiều công việc khác nhau:

- Cấp phát và giải phóng object trong heap của ứng dụng.
- Quản lý virtual address space và page mapping.
- Ánh xạ RAM khách vào RAM vật lý của host.
- Theo dõi mức sử dụng và áp dụng memory limit.
- Thu hồi trang, swapping hoặc ballooning.
- Chia sẻ trang hoặc copy-on-write.

Các chức năng này không nhất thiết cùng nằm trong một thành phần.

### 4.1. Memory management của hypervisor

Với system VM, hypervisor cần quản lý ánh xạ giữa bộ nhớ khách và bộ nhớ vật lý host. Một guest có thể nhìn thấy một vùng RAM ảo liên tục, trong khi host phân bổ các trang vật lý ở những vị trí khác nhau.

Hypervisor có thể cung cấp hoặc hỗ trợ:

- Cấp lượng RAM cho từng VM.
- Ánh xạ địa chỉ guest sang địa chỉ host.
- Theo dõi memory pressure.
- Reclaim hoặc ballooning nếu nền tảng hỗ trợ.
- Memory overcommit theo policy.
- Copy-on-write hoặc chia sẻ một số trang.

Các tính năng như overcommit, ballooning và page sharing phụ thuộc hypervisor, guest support và cấu hình; không phải mọi môi trường đều có hoặc bật chúng.

### 4.2. Memory management của guest OS

Guest OS nhìn thấy bộ nhớ được VM cung cấp và tiếp tục quản lý:

- Virtual memory của process.
- Page table và quyền truy cập trang.
- Kernel memory.
- Page cache và buffer.
- Swap hoặc memory reclaim bên trong guest.

Guest OS có thể nghĩ rằng nó có một lượng RAM nhất định, nhưng host/hypervisor vẫn có thể chịu áp lực bộ nhớ vật lý. Vì vậy, số RAM mà guest nhìn thấy và lượng RAM vật lý host đang dùng không phải lúc nào cũng tương đương.

### 4.3. Memory management của runtime ứng dụng

Một runtime trong process có thể cung cấp:

- Heap và allocator.
- Object lifetime hoặc garbage collection.
- Pool và arena.
- Theo dõi allocation.
- Giới hạn heap hoặc quota riêng.
- Kiểm tra handle và buffer.

Những dịch vụ này là lựa chọn thiết kế của runtime. Một runtime có thể quản lý object tự động; runtime khác có thể yêu cầu chương trình cấp phát/giải phóng rõ ràng.

### 4.4. Ba lớp không thay thế nhau

| Lớp | Đối tượng quản lý | Ví dụ |
| --- | --- | --- |
| Hypervisor | Bộ nhớ được cấp cho VM | Guest RAM mapping, ballooning |
| Guest OS | Address space, page và kernel memory | Virtual memory, page reclaim |
| Runtime ứng dụng | Heap/object/buffer của process | Allocator, GC, memory pool |

Giải phóng object trong runtime không nhất thiết làm RAM trả ngay về host. Ngược lại, host memory pressure có thể ảnh hưởng VM dù ứng dụng chưa chủ động giải phóng object.

## 5. Các dịch vụ bộ nhớ có thể tùy chọn

Tùy kiến trúc, nền tảng có thể cung cấp một số tính năng:

### 5.1. Garbage collection

Garbage collection tự động tìm và thu hồi một số object không còn được tham chiếu theo mô hình quản lý bộ nhớ của runtime. Nó thường thuộc process/runtime VM, không phải dịch vụ bắt buộc của hypervisor.

GC có thể giúp đơn giản hóa ownership nhưng không tự giải phóng mọi loại tài nguyên hệ điều hành như socket, file handle hoặc lock. Các tài nguyên đó vẫn cần cleanup theo hợp đồng.

### 5.2. Memory quota và limit

Nền tảng có thể giới hạn:

- Tổng RAM VM.
- Memory của container/process.
- Heap của runtime.
- Dung lượng pinned hoặc registered memory.
- Số lượng page hoặc buffer được cấp phát.

Quota có thể được áp dụng ở nhiều lớp. Khi một limit bị chạm, hệ thống có thể từ chối allocation, gây reclaim, throttle, kill process hoặc đưa VM vào trạng thái áp lực bộ nhớ theo policy.

### 5.3. Ballooning và overcommit

Trong một số system VM, balloon driver phối hợp với hypervisor để guest trả lại một phần trang nhớ đang giữ nhưng chưa cần dùng. Overcommit cho phép tổng lượng RAM ảo được cấp vượt RAM vật lý host, dựa trên giả định không phải mọi VM đều dùng tối đa cùng lúc.

Hai kỹ thuật này có thể cải thiện mức sử dụng tài nguyên nhưng cũng có thể làm tăng độ trễ khi workload cần lại RAM hoặc host bị memory pressure.

### 5.4. Snapshot và copy-on-write

Snapshot ghi nhận trạng thái của VM hoặc một phần tài nguyên tại một thời điểm. Copy-on-write cho phép chia sẻ trang ban đầu rồi tạo bản riêng khi có bên ghi.

Snapshot không phải backup ứng dụng hoàn chỉnh trong mọi trường hợp. Cần xét tính nhất quán của filesystem, database, thiết bị và các operation đang chạy.

## 6. Lập lịch ở các lớp khác nhau

Scheduler quyết định công việc nào được chạy và khi nào. Trong hệ thống có VM, có thể có nhiều tầng scheduler:

- Hypervisor lập lịch vCPU lên CPU vật lý.
- Guest OS lập lịch thread/process lên vCPU.
- Runtime ứng dụng lập lịch task/fiber/coroutine lên thread.
- Một scheduler chuyên biệt lập lịch job, request hoặc tác vụ theo policy riêng.

### 6.1. Hypervisor scheduler

Hypervisor quyết định vCPU nào được chạy trên CPU vật lý và trong khoảng thời gian nào. Nó có thể áp dụng:

- CPU share/weight.
- CPU limit hoặc quota.
- Reservation.
- Affinity hoặc pin vCPU.
- Priority và fairness policy.

Tên gọi và semantics thay đổi theo nền tảng. Một VM có nhiều vCPU không có nghĩa tất cả vCPU luôn được chạy song song ngay lập tức.

### 6.2. Guest OS scheduler

Guest OS nhìn thấy các vCPU như CPU có thể chạy và lập lịch process/thread của nó lên các vCPU đó. Guest có thể nghĩ một thread đang runnable nhưng hypervisor chưa cấp thời gian CPU vật lý cho vCPU chứa thread ấy.

Đây là nguyên nhân có thể tạo ra khác biệt giữa:

- Thời gian thread ở trạng thái runnable trong guest.
- Thời gian vCPU thực sự được host schedule.
- Thời gian CPU mà host ghi nhận cho VM.

### 6.3. Runtime scheduler

Runtime ứng dụng có thể lập lịch nhiều task lên một nhóm OS thread. Khi task chờ I/O, runtime có thể suspend task và chạy task khác. Scheduler này không thay thế scheduler của guest OS hoặc hypervisor.

### 6.4. Nested scheduling

```text
Task ứng dụng runnable
    -> Runtime chọn task lên OS thread
        -> Guest OS chọn thread lên vCPU
            -> Hypervisor chọn vCPU lên CPU vật lý
```

Một task có thể runnable ở runtime nhưng chưa được chạy vì OS thread chưa được schedule; thread có thể runnable trong guest nhưng vCPU chưa được host cấp CPU.

## 7. Dịch vụ lập lịch tùy chọn

Tùy sản phẩm và kiến trúc, nền tảng có thể cung cấp:

- Giới hạn CPU theo VM hoặc nhóm workload.
- CPU reservation để giữ năng lực tối thiểu.
- Priority hoặc weight giữa các VM.
- CPU affinity/pinning.
- NUMA placement.
- Scheduler policy theo latency hoặc throughput.
- Suspend/resume task hoặc VM.
- Live migration và phân phối workload.

Các dịch vụ này không đồng nghĩa với scheduler của ứng dụng. Ví dụ, CPU quota của VM giới hạn thời gian CPU ở lớp hypervisor nhưng không quyết định request nào trong ứng dụng được ưu tiên.

### 7.1. CPU share, quota và reservation

| Cơ chế | Mục đích | Giới hạn cần hiểu |
| --- | --- | --- |
| Share/weight | Chia CPU tương đối khi có tranh chấp | Không nhất thiết là mức CPU tuyệt đối |
| Quota/limit | Giới hạn lượng CPU trong một khoảng | Có thể gây throttling khi hết quota |
| Reservation | Giữ năng lực tối thiểu theo hợp đồng | Phụ thuộc capacity và policy của host |
| Affinity/pinning | Ràng buộc vCPU vào CPU/NUMA node | Có thể giảm linh hoạt và gây mất cân bằng |

Không nên diễn giải CPU share như phần trăm CPU cố định trong mọi tình huống. Khi host rảnh, VM có thể dùng nhiều hơn trọng số tương đối của nó nếu policy cho phép.

### 7.2. Scheduler không tạo ra CPU vật lý

Tăng số vCPU hoặc số worker không tự làm workload nhanh hơn. Nếu host đã quá tải, thêm vCPU có thể làm tăng contention và thời gian chờ. Cần đo CPU ready/wait, throttling, run queue và throughput thực tế.

## 8. Bảo vệ và cô lập (protection and isolation)

Bảo vệ là tập cơ chế ngăn một thành phần truy cập tài nguyên hoặc trạng thái mà nó không được phép dùng. Trong môi trường VM, bảo vệ có thể xuất hiện ở nhiều lớp:

- Hypervisor ngăn VM này truy cập RAM hoặc thiết bị của VM khác.
- Guest OS cô lập process bằng address space và quyền truy cập.
- Runtime kiểm tra thao tác hoặc giới hạn API mà workload được gọi.
- Sandbox giới hạn filesystem, network, device hoặc system call.
- Capability/permission model giới hạn quyền trên từng tài nguyên.

### 8.1. Memory isolation

Mỗi VM hoặc process có thể có không gian địa chỉ riêng. Cơ chế page table, privilege level và kiểm tra truy cập ngăn một vùng mã đọc/ghi tùy tiện bộ nhớ của vùng khác.

Isolation ở một lớp không tự bảo đảm mọi lớp đều an toàn. Ví dụ, hypervisor cách ly hai VM nhưng một service trong guest vẫn có thể cấp quyền quá rộng cho process khác trong cùng guest.

### 8.2. CPU privilege và device access

Hypervisor có thể kiểm soát thao tác nhạy cảm, thiết bị ảo và quyền truy cập tài nguyên host. Guest OS tiếp tục áp dụng user/kernel mode và quyền process. Runtime sandbox có thể giới hạn API hoặc operation được phép.

Device passthrough hoặc quyền truy cập trực tiếp có thể thay đổi ranh giới kiểm soát. Cần xác định chính xác thiết bị được giao cho VM nào và ai chịu trách nhiệm reset/cleanup.

### 8.3. Sandbox và API restriction

Một môi trường thực thi có thể giới hạn:

- Đọc/ghi filesystem.
- Mở kết nối mạng.
- Tạo process hoặc thread.
- Truy cập thiết bị.
- Gọi system call.
- Dùng CPU, memory và thời gian.

Sandbox có thể được triển khai bằng hypervisor, OS security primitive, syscall filter, capability system hoặc runtime API. Không nên giả định sandbox nào cũng có cùng mức bảo vệ.

## 9. Bảo vệ không đồng nghĩa an toàn tuyệt đối

Isolation giảm khả năng một workload ảnh hưởng tới workload khác, nhưng không loại bỏ mọi rủi ro:

- Lỗi hypervisor hoặc kernel có thể phá vỡ ranh giới.
- Cấu hình quyền quá rộng có thể mở đường truy cập.
- Shared folder, clipboard, device passthrough hoặc network bridge tạo kênh liên lạc giữa các miền.
- Side channel có thể rò rỉ thông tin qua cache, timing hoặc tài nguyên dùng chung.
- Credential hoặc secret có thể bị lộ qua log, image hoặc metadata.
- Một VM bị chiếm quyền vẫn có thể tấn công các dịch vụ mà nó được phép kết nối.

Mức bảo vệ phải được đánh giá theo threat model, cấu hình và lớp triển khai. “Chạy trong VM” không tự động có nghĩa workload an toàn.

### 9.1. Isolation và resource control

Isolation trả lời “thành phần nào được phép truy cập tài nguyên nào?”. Resource control trả lời “thành phần được phép tiêu thụ bao nhiêu?”. Hai vấn đề liên quan nhưng khác nhau.

Một VM có thể không truy cập được bộ nhớ VM khác nhưng vẫn tiêu thụ gần hết CPU hoặc I/O host nếu không có quota/fairness policy phù hợp.

## 10. Các dịch vụ quản lý tài nguyên khác

Ngoài memory, scheduling và protection, nền tảng VM có thể cung cấp:

### 10.1. Quản lý thiết bị ảo

VM có thể nhìn thấy disk controller, network interface, display adapter hoặc thiết bị ảo khác. Hypervisor/device model chuyển thao tác của guest tới thiết bị vật lý hoặc backend tương ứng.

Thiết bị ảo có thể hỗ trợ emulation, paravirtualization hoặc passthrough. Mỗi cách có trade-off về tương thích, hiệu năng và isolation.

### 10.2. Virtual networking

Nền tảng có thể tạo virtual switch, network interface, routing, firewall rule hoặc network namespace. Các dịch vụ này định nghĩa cách VM giao tiếp với VM khác, host và mạng bên ngoài.

### 10.3. Storage và filesystem

VM có thể dùng virtual disk, snapshot volume, thin provisioning, shared storage hoặc filesystem được mount từ host. Cần hiểu tính nhất quán, cache, durability và failure domain của từng lớp.

### 10.4. Timer và clock virtualization

Hypervisor có thể trình bày clock/timer cho guest. Guest OS và runtime vẫn có thể duy trì clock riêng cho timeout và scheduling. Pause, suspend, migration hoặc clock drift có thể ảnh hưởng cách thời gian được quan sát.

### 10.5. Snapshot, checkpoint và migration

Snapshot lưu một trạng thái để có thể quay lại hoặc tạo bản sao. Checkpoint có thể lưu tiến độ của workload. Migration chuyển VM hoặc workload sang host khác. Các dịch vụ này cần phối hợp CPU state, memory, device state, network và storage.

Không phải process VM nào cũng hỗ trợ snapshot toàn bộ trạng thái; một số chỉ hỗ trợ checkpoint ở cấp ứng dụng.

## 11. Khi dịch vụ là tùy chọn, ai chịu trách nhiệm?

Một dịch vụ có thể không được VM cung cấp vì trách nhiệm thuộc lớp khác hoặc vì workload không cần nó.

| Dịch vụ | Có thể do ai cung cấp? | Nếu không có ở VM |
| --- | --- | --- |
| Heap/allocator | Runtime ứng dụng hoặc thư viện | Ứng dụng dùng allocator khác hoặc quản lý tường minh |
| Garbage collection | Managed runtime | Ứng dụng/library tự quản lý lifetime |
| vCPU scheduling | Hypervisor | Chỉ có trong môi trường có lớp ảo hóa CPU tương ứng |
| Thread scheduling | Guest OS | Runtime cần một executor khác hoặc môi trường không có OS thread |
| Task scheduling | Runtime ứng dụng | Ứng dụng tự điều phối hoặc dùng scheduler bên ngoài |
| Memory isolation | Hypervisor, MMU, guest OS | Cần một cơ chế bảo vệ khác ở tầng triển khai |
| Sandbox API | Runtime, OS hoặc hypervisor | Phải cấu hình OS security hoặc không chạy workload không tin cậy |
| Resource quota | Hypervisor, cgroup, runtime | Cần giới hạn ở lớp khác hoặc chấp nhận không có quota |
| Snapshot | Hypervisor, storage hoặc ứng dụng | Dùng backup/checkpoint phù hợp khác |

Điều quan trọng là xác định owner và hợp đồng. Nếu VM không quản lý task scheduling, không thể mong nó tự ưu tiên request của ứng dụng. Nếu hypervisor không cung cấp snapshot nhất quán, cần cơ chế backup ở guest hoặc application.

## 12. Tương tác giữa các dịch vụ

Các dịch vụ thường tác động lẫn nhau:

- Memory limit thấp có thể kích hoạt reclaim hoặc làm allocation thất bại.
- GC chạy nhiều có thể làm task scheduler có ít thời gian hơn.
- CPU quota có thể khiến GC, I/O completion handler và request worker đều bị throttling.
- Snapshot có thể làm tăng copy-on-write và memory pressure.
- Live migration có thể tạo pause hoặc tăng network traffic.
- Protection policy có thể từ chối thao tác filesystem/network mà workload cần.
- Pinning bộ nhớ có thể làm giảm khả năng reclaim hoặc compaction.

Không nên điều chỉnh từng dịch vụ độc lập mà bỏ qua tác động tổng thể.

### 12.1. Ví dụ về CPU quota và latency

Một VM có quota CPU thấp có thể chạy ứng dụng bình thường khi tải thấp. Khi tải tăng, vCPU bị throttling; guest OS thấy thread runnable nhưng chúng không được chạy ngay. Event loop lag tăng, timer callback trễ và request timeout dù dependency mạng không thay đổi.

Nếu chỉ nhìn metric của ứng dụng, sự cố có thể bị nhầm thành network latency. Cần đối chiếu cả metric guest và hypervisor.

### 12.2. Ví dụ về memory pressure nhiều lớp

Runtime có thể giữ nhiều object chưa thu gom; guest OS còn page cache; hypervisor host lại overcommit RAM. Khi host thiếu RAM, guest có thể bị reclaim hoặc ballooning. Ứng dụng nhìn thấy latency tăng dù heap metric chưa chạm giới hạn riêng.

Để chẩn đoán, cần phân biệt heap usage, process RSS, guest available memory và host memory pressure.

## 13. Cấu hình dịch vụ và trade-off

Khi bật một dịch vụ tùy chọn, cần đánh giá:

- Mục tiêu mà dịch vụ giải quyết.
- Lớp nào thực sự cung cấp dịch vụ.
- Workload có cần dịch vụ đó không.
- Overhead CPU, memory, storage hoặc latency.
- Hành vi khi chạm giới hạn.
- Ảnh hưởng tới isolation và security.
- Khả năng quan sát và debug.
- Khả năng tương thích khi migrate hoặc restore.

Ví dụ, bật memory overcommit có thể tăng mật độ VM nhưng tăng rủi ro reclaim khi host chịu áp lực. Bật snapshot có thể cải thiện khả năng rollback nhưng tăng storage usage và write amplification. Bật CPU pinning có thể giảm một số biến thiên latency nhưng giảm khả năng cân bằng tải.

### 13.1. Không bật dịch vụ chỉ vì có sẵn

Một dịch vụ có ích trong workload này có thể gây chi phí ở workload khác. Hãy bật theo yêu cầu và đo kết quả trước/sau, đồng thời giữ phương án quay lại cấu hình ổn định.

## 14. Ví dụ: triển khai một worker không tin cậy trong VM

Một hệ thống cần chạy các job do người dùng gửi lên. Mỗi job được chạy trong một môi trường VM riêng hoặc một sandbox có ranh giới tương đương.

### 14.1. Dịch vụ có thể được bật

- Memory limit để một job không chiếm toàn bộ RAM.
- CPU quota để giới hạn thời gian xử lý.
- Filesystem isolation để job chỉ thấy thư mục được cấp.
- Network policy để hạn chế kết nối ra ngoài.
- Process/task limit để ngăn tạo quá nhiều worker.
- Timeout và cơ chế terminate khi job vượt deadline.
- Metrics để ghi nhận resource usage.

### 14.2. Phân công trách nhiệm

- Hypervisor hoặc lớp isolation cấp vCPU, memory và ranh giới VM.
- Guest OS quản lý process, thread, filesystem và quyền bên trong guest.
- Runtime job quản lý task, buffer và vòng đời operation.
- Control plane theo dõi quota, deadline, health và quyết định terminate/restart.

### 14.3. Khi job vượt giới hạn

Nếu job vượt CPU quota, nó có thể bị throttling. Nếu vượt memory limit, allocation có thể thất bại hoặc process/VM có thể bị kết thúc theo policy. Nếu job cố truy cập filesystem ngoài vùng được phép, thao tác bị từ chối. Nếu job bị treo, control plane có thể yêu cầu terminate sau deadline.

```mermaid
flowchart TD
    A["Control plane nhận job"] --> B["Tạo VM/sandbox"]
    B --> C["Cấp CPU, memory và quyền"]
    C --> D["Guest OS / runtime khởi tạo"]
    D --> E["Chạy job"]
    E --> F{"Vượt policy hoặc lỗi?"}
    F -->|Không| G["Thu kết quả"]
    F -->|CPU limit| H["Throttle hoặc dừng theo policy"]
    F -->|Memory limit| I["Reclaim / allocation error / terminate"]
    F -->|Access denied| J["Từ chối thao tác và ghi nhận"]
    F -->|Timeout| K["Cancel/terminate job"]
    H --> L["Cleanup và thu hồi tài nguyên"]
    I --> L
    J --> L
    K --> L
    G --> L
    L --> M["Đóng VM/sandbox hoặc trả về pool"]
```

VM tạo ranh giới và cung cấp cơ chế thực thi; policy cụ thể quyết định mức tài nguyên, quyền và hành động khi vi phạm.

## 15. Đo lường và chẩn đoán dịch vụ VM

Không nên chỉ nhìn một lớp metric. Cần thu thập số liệu tương ứng với nơi dịch vụ được cung cấp.

| Nhóm metric | Ví dụ | Lớp cần quan sát |
| --- | --- | --- |
| CPU | vCPU usage, ready/wait, throttling, quota usage | Hypervisor và guest |
| Memory | VM assigned/used, host pressure, ballooned pages, guest available, process RSS, heap | Hypervisor, guest OS và runtime |
| Scheduling | Run queue, runnable delay, task queue depth, event-loop lag | Guest OS và runtime |
| Protection | Denied access, policy violation, sandbox event | Hypervisor, OS và runtime |
| Device/I/O | Disk latency, network throughput, queue depth | Hypervisor, guest và backend |
| Snapshot/migration | Pause duration, copy volume, migration duration | Hypervisor/storage/control plane |
| Lifecycle | Startup time, restart count, health state | Control plane và guest |

### 15.1. Triệu chứng và nguyên nhân có thể

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Guest CPU thấp nhưng request chậm | vCPU ready/wait hoặc host contention | Hypervisor CPU scheduling metrics |
| Guest thấy RAM còn nhưng VM bị áp lực | Host overcommit hoặc memory reclaim | Host memory pressure và ballooning |
| Heap ổn định nhưng process RSS tăng | Native allocation, page cache hoặc memory mapping | Process memory breakdown |
| Task runnable nhưng không chạy | Guest OS hoặc runtime scheduler bị nghẽn | Run queue, worker queue và CPU throttling |
| Một VM ảnh hưởng VM khác | Thiếu quota/isolation hoặc host quá tải | Resource policy và shared host contention |
| Job không truy cập được file | Sandbox/permission policy | Access control ở đúng lớp |
| Snapshot restore không nhất quán | Ứng dụng chưa quiesce hoặc storage/device state không đồng bộ | Snapshot contract và application checkpoint |
| Migration làm request timeout | Pause, resource contention hoặc network state | Migration metrics và end-to-end latency |

### 15.2. Quy trình điều tra

1. Xác định loại VM và lớp đang cung cấp dịch vụ.
2. Ghi lại cấu hình vCPU, memory, quota, isolation và thiết bị.
3. Đo metric hypervisor/host, guest OS và runtime ứng dụng.
4. Xác định giới hạn nào đã chạm và policy khi chạm giới hạn.
5. Kiểm tra scheduler ở từng tầng, không chỉ thread/process trong guest.
6. Đối chiếu memory heap, process, guest và host.
7. Kiểm tra quyền truy cập và các đường chia sẻ với host.
8. Thử snapshot, restore, migration hoặc restart trong môi trường kiểm soát.
9. So sánh latency và throughput trước/sau khi thay đổi dịch vụ.

## 16. Những nhầm lẫn thường gặp

**“Máy ảo luôn có garbage collector.”** Không đúng. GC là một lựa chọn của runtime quản lý object; hypervisor không cần thu gom object của ứng dụng.

**“Hypervisor lập lịch mọi thread của ứng dụng.”** Không đúng. Hypervisor thường lập lịch vCPU; guest OS lập lịch thread và runtime có thể lập lịch task.

**“Có vCPU nghĩa là luôn có CPU vật lý ngay khi cần.”** Không đúng. vCPU vẫn có thể chờ hypervisor hoặc bị quota/throttling.

**“RAM cấp cho VM là RAM host đang dùng chính xác từng byte.”** Không nhất thiết. Mapping, overcommit, ballooning, page sharing và cache có thể làm hai số khác nhau.

**“VM isolation bảo đảm ứng dụng bên trong an toàn tuyệt đối.”** Không đúng. Guest OS, runtime, policy, shared device và cấu hình mạng vẫn có thể tạo rủi ro.

**“Resource quota và isolation là một.”** Không đúng. Isolation giới hạn truy cập; quota giới hạn mức tiêu thụ.

**“Dịch vụ tùy chọn không quan trọng.”** Không đúng. Một dịch vụ có thể tùy chọn trong kiến trúc nhưng thiết yếu với workload cụ thể.

**“Snapshot luôn là backup nhất quán của ứng dụng.”** Không đúng. Cần phối hợp trạng thái ứng dụng, filesystem, database và thiết bị.

**“Tăng vCPU luôn làm nhanh hơn.”** Không đúng. Có thể tăng contention, scheduler overhead hoặc vượt khả năng host.

## 17. Tự kiểm tra

**Câu 1.** Vì sao cần phân biệt hypervisor scheduler, guest OS scheduler và runtime scheduler?

**Trả lời:** Chúng lập lịch ở các đơn vị khác nhau: vCPU, OS thread/process và task ứng dụng. Một công việc runnable ở tầng dưới vẫn có thể chờ tầng trên cấp CPU.

**Câu 2.** Garbage collection thường thuộc lớp nào?

**Trả lời:** Thường thuộc runtime quản lý object bên trong process VM/ứng dụng; không phải dịch vụ bắt buộc của hypervisor.

**Câu 3.** Memory isolation khác memory quota thế nào?

**Trả lời:** Isolation ngăn truy cập trái phép vào vùng nhớ của thành phần khác; quota giới hạn lượng bộ nhớ được phép sử dụng.

**Câu 4.** CPU share có bảo đảm một VM luôn nhận đúng một tỷ lệ CPU tuyệt đối không?

**Trả lời:** Không. Share thường là trọng số tương đối khi có tranh chấp; quota và reservation có semantics khác.

**Câu 5.** Vì sao heap usage thấp vẫn có thể đi cùng host memory pressure?

**Trả lời:** Guest còn page cache, native allocation, memory mapping hoặc host đang overcommit/thu hồi trang. Heap chỉ là một phần bộ nhớ.

**Câu 6.** VM isolation có đủ để chạy workload không tin cậy an toàn không?

**Trả lời:** Không tự động. Cần threat model, cấu hình hypervisor/guest, sandbox, quyền, network policy, quota và cập nhật bảo mật.

**Câu 7.** Snapshot có luôn thay thế backup ứng dụng không?

**Trả lời:** Không. Snapshot có thể không nhất quán nếu ứng dụng/database đang ghi; cần quiesce hoặc application-level checkpoint/backup.

**Câu 8.** Nếu runtime không cung cấp task scheduler, ứng dụng có thể lấy scheduler ở đâu?

**Trả lời:** Có thể dùng scheduler của hệ điều hành, thư viện/executor bên ngoài hoặc tự điều phối công việc theo kiến trúc; phải xác định rõ owner và giới hạn.

**Ghi nhớ:** Máy ảo có thể cung cấp nhiều dịch vụ bổ sung nhưng không phải VM nào cũng làm mọi việc. Hypervisor thường quản lý vCPU, ánh xạ RAM và isolation giữa VM; guest OS quản lý process, thread và virtual memory; runtime ứng dụng có thể quản lý heap, task và API sandbox. Memory management, scheduling và protection có thể xuất hiện ở nhiều lớp với mục tiêu khác nhau. Cần xác định đúng owner, hợp đồng, quota và hành vi khi chạm giới hạn; đồng thời đo metric xuyên các lớp để hiểu latency, memory pressure và mức cô lập thực tế. Các nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
