# Ràng buộc công việc với luồng hoặc bộ xử lý cụ thể

## Mục tiêu học tập

Trong chương **Luồng thực thi** của **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt việc **gắn một công việc với một luồng thực thi** và việc **giới hạn luồng chạy trên một hoặc một nhóm bộ xử lý**.
2. Hiểu vai trò của scheduler, thread, worker pool, CPU affinity và các cơ chế giữ tính liên tục của trạng thái.
3. Nhận biết khi nào ràng buộc giúp giảm chuyển ngữ cảnh, tăng locality hoặc đáp ứng yêu cầu của API; khi nào nó làm giảm khả năng cân bằng tải.
4. Phân tích khác biệt giữa lõi vật lý, CPU logic, socket và nút NUMA trước khi chọn bộ xử lý.
5. Đánh giá ràng buộc bằng phép đo và chọn mức ràng buộc nhỏ nhất đáp ứng yêu cầu của hệ thống.

> **Phạm vi:** Runtime trong bài là môi trường thực thi của **chương trình và phần mềm nói chung**, không phải runtime của một ngôn ngữ cụ thể. Các khái niệm thread, task, worker, processor và scheduler được giải thích ở mức hệ thống. Tên API minh họa theo nền tảng; không giả định mọi runtime đều có thread, CPU affinity hoặc một mô hình lập lịch giống nhau.

## 1. Ràng buộc công việc nghĩa là gì?

Một chương trình có thể chia việc thành nhiều đơn vị nhỏ. Mỗi đơn vị cần được thực hiện bởi một cơ chế thực thi: một luồng của hệ điều hành, một worker trong runtime, một bộ xử lý hoặc một thiết bị chuyên dụng. **Ràng buộc công việc (binding/affinity)** là cách quy định nơi công việc được phép hoặc được ưu tiên thực hiện, hoặc giữ cho công việc tiếp tục gắn với một ngữ cảnh thực thi cụ thể.

Ví dụ:

- Một tác vụ giao diện phải chạy trên **luồng UI** vì chỉ luồng đó được phép cập nhật trạng thái giao diện.
- Một coroutine cần tiếp tục trên **cùng worker thread** vì nó đang sử dụng trạng thái thread-local hoặc một API gắn với luồng.
- Một worker tính toán được giới hạn chạy trên **một nhóm CPU logic** để tăng locality hoặc tránh một số CPU khác.
- Một tác vụ xử lý tín hiệu cần được gửi đến **bộ xử lý chuyên dụng** như DSP hoặc GPU theo mô hình của thiết bị.

Các ví dụ này đều liên quan đến “nơi chạy”, nhưng ràng buộc ở **những tầng khác nhau**. Nếu gộp chúng thành một khái niệm duy nhất, rất dễ hiểu sai tác dụng của cấu hình.

## 2. Phân biệt task-to-thread và thread-to-processor

Trước tiên, hãy tách ba thực thể:

| Thực thể | Vai trò | Câu hỏi |
| --- | --- | --- |
| **Task / công việc** | Đơn vị logic cần hoàn thành; có thể là một yêu cầu, job, coroutine hoặc bước tính toán | Việc nào cần được thực hiện? |
| **Thread / luồng** | Ngữ cảnh thực thi có trạng thái riêng, được scheduler lập lịch; có thể là OS thread hoặc worker thread theo mô hình runtime | Ai đang thực thi việc đó? |
| **Processor / bộ xử lý** | Tài nguyên phần cứng thực hiện lệnh; trong ngữ cảnh CPU affinity thường là CPU logic mà OS nhìn thấy | Luồng được phép hoặc được ưu tiên chạy trên CPU nào? |

Hai kiểu ràng buộc chính:

### A. Gắn task với một thread

**Task-to-thread binding** quy định một công việc phải chạy trên một thread cụ thể hoặc trên một nhóm thread được xác định. Mục tiêu thường là giữ ngữ cảnh, trạng thái hoặc thứ tự thao tác.

Ví dụ: một API chỉ được gọi từ thread đã tạo đối tượng; một task giao diện phải quay lại main/UI thread; một coroutine được giữ trên một executor/thread nhất định.

### B. Gắn thread với processor

**Thread-to-processor affinity** giới hạn một thread vào một hoặc một nhóm CPU logic được phép chạy. Scheduler vẫn quyết định thời điểm thread được chạy; affinity chỉ giới hạn tập CPU hợp lệ.

Ví dụ: worker thread T chỉ được chạy trên CPU logic 2 và 3. Nó có thể luân phiên giữa hai CPU này; cấu hình đó **không đồng nghĩa** T bị khóa cứng vào CPU 2.

### Sơ đồ hai tầng

~~~mermaid
flowchart TB
    A["Task A"] -->|"được dispatch tới"| T1["Thread 1"]
    B["Task B"] -->|"được dispatch tới"| T2["Thread 2"]
    C["Task C"] -->|"gắn với cùng worker"| T1
    T1 -->|"CPU affinity: {CPU 2, CPU 3}"| P23["CPU logic 2 hoặc 3"]
    T2 -->|"CPU affinity: {CPU 0}"| P0["CPU logic 0"]
    P23 --> H["Phần cứng CPU"]
    P0 --> H
~~~

Sơ đồ thể hiện hai quyết định độc lập: runtime hoặc ứng dụng chọn thread thực hiện task; OS scheduler chọn CPU logic cho thread trong tập CPU được phép. Nếu task được gắn với thread 1, điều đó **không tự động** có nghĩa thread 1 chỉ chạy trên một CPU cụ thể.

## 3. Bộ xử lý có nhiều cấp độ

Trong trao đổi thông thường, “CPU”, “core” và “processor” đôi khi được dùng thay thế nhau. Khi cấu hình affinity, phải xác định chính xác đối tượng mà hệ điều hành đánh số.

| Khái niệm | Ý nghĩa | Điều cần lưu ý |
| --- | --- | --- |
| **CPU package / socket** | Gói bộ xử lý vật lý gắn trên bo mạch | Một hệ thống có thể có một hoặc nhiều socket. |
| **Physical core / lõi vật lý** | Đơn vị phần cứng có khả năng thực thi độc lập trong package | Một lõi có thể cung cấp nhiều CPU logic nếu hỗ trợ SMT. |
| **Logical CPU / CPU logic** | Đơn vị thực thi mà OS scheduler thường nhìn thấy và lập lịch thread lên | Một core có thể có nhiều logical CPU; hai logical CPU cùng core chia sẻ một số tài nguyên. |
| **NUMA node** | Nhóm CPU và bộ nhớ có đặc tính truy cập cục bộ tương đối | Truy cập bộ nhớ ở node khác có thể có độ trễ/băng thông khác. |
| **Accelerator** | Thiết bị xử lý chuyên dụng như GPU, DSP hoặc NPU | Thường có runtime, queue và mô hình bộ nhớ riêng; không phải CPU logic trong affinity mask thông thường. |

Ví dụ minh họa một máy có 2 socket, mỗi socket 4 lõi vật lý, mỗi lõi 2 CPU logic:

~~~text
Socket 0                         Socket 1
  Core 0: CPU 0, CPU 1             Core 4: CPU 8, CPU 9
  Core 1: CPU 2, CPU 3             Core 5: CPU 10, CPU 11
  Core 2: CPU 4, CPU 5             Core 6: CPU 12, CPU 13
  Core 3: CPU 6, CPU 7             Core 7: CPU 14, CPU 15

  NUMA node 0                      NUMA node 1
  Bộ nhớ cục bộ                    Bộ nhớ cục bộ
~~~

Đây chỉ là sơ đồ giả định. Thứ tự CPU ID, cách đánh số core, NUMA node và socket **không có quy luật cố định** giữa các máy. Cần đọc topology do OS cung cấp thay vì suy từ số CPU hoặc thứ tự ID.

## 4. Scheduler quyết định việc gì?

Trong hệ thống đa luồng, task thường không trực tiếp “chiếm CPU”. Một runtime có thể chọn task để đưa vào worker thread; scheduler của hệ điều hành sau đó chọn thread nào được chạy trên CPU logic nào.

~~~mermaid
flowchart TD
    Q["Hàng đợi task của ứng dụng/runtime"] --> R["Scheduler của runtime"]
    R --> W["Worker / OS thread"]
    W --> S["Scheduler của hệ điều hành"]
    S --> C{"CPU logic hợp lệ<br/>theo affinity và topology"}
    C --> P["CPU logic được chọn"]
    P --> X["Thực thi lệnh"]
    X -->|hoàn thành / chờ / bị preempt| W
~~~

Ở một hệ thống đơn giản, ứng dụng có thể chạy một thread trực tiếp và không có scheduler task riêng. Trong runtime có worker pool, scheduler của runtime quản lý task còn kernel quản lý OS thread. Hai tầng lập lịch có thể cùng tồn tại.

### Ràng buộc không thay thế scheduler

- Affinity không quyết định thread được chạy **khi nào**; nó giới hạn hoặc gợi ý **chạy ở đâu**.
- Một thread có affinity với CPU đang bận vẫn phải chờ.
- Một task được gắn với thread không có nghĩa thread đó được dành riêng CPU.
- CPU affinity không tự tạo ưu tiên cao, deadline hay bảo đảm thời gian thực.
- Scheduler có thể chuyển thread giữa các CPU được phép khi cần cân bằng tải.

## 5. Gắn task với thread cụ thể

Một task có thể phải ở lại một thread vì thread đó sở hữu trạng thái hoặc tài nguyên không thể dùng tùy ý từ thread khác.

### Những lý do thường gặp

| Lý do | Ví dụ | Vì sao cần gắn với thread |
| --- | --- | --- |
| **Thread-local state** | Thư viện giữ trạng thái phiên làm việc trong thread-local storage | Task cần đọc/ghi đúng trạng thái gắn với thread đã thiết lập nó. |
| **Thread-affine API** | UI toolkit, một số API đồ họa hoặc đối tượng chỉ được gọi từ thread tạo ra | Gọi từ thread khác có thể sai hợp đồng hoặc không an toàn. |
| **Event loop cụ thể** | Task cần đăng ký callback vào event loop của một thread | Callback phải được thực hiện trong loop sở hữu sự kiện. |
| **Thứ tự thao tác** | Một chuỗi thao tác trên thiết bị hoặc session yêu cầu tuần tự | Giữ cùng executor giúp bảo toàn thứ tự và trạng thái cục bộ. |
| **Tránh chuyển ngữ cảnh logic** | Một tác vụ dài có state gắn với worker | Giảm việc chuyển state giữa worker, nếu chi phí thực sự đáng kể. |

### Ví dụ: thread UI

Một ứng dụng có luồng giao diện và nhiều task nền:

~~~mermaid
flowchart LR
    U["UI thread"] -->|"cập nhật widget"| G["Giao diện"]
    W["Worker thread"] -->|"tính toán / đọc tệp"| D["Kết quả nền"]
    D -->|"gửi thông điệp / dispatch"| U
~~~

Worker có thể tính toán và đọc tệp, nhưng khi cần cập nhật widget thì phải gửi một thông điệp về UI thread. Đây là ràng buộc ở **task-to-thread**: thao tác cập nhật được dispatch đến thread sở hữu giao diện.

Nếu worker trực tiếp sửa UI từ thread nền, kết quả có thể là race condition, lỗi assertion hoặc crash tùy framework. Gắn thao tác đúng thread giúp tuân thủ hợp đồng của API; nó không phải một thủ thuật tối ưu CPU.

### Task bất đồng bộ và worker thread

Một coroutine hoặc task async không nhất thiết sở hữu OS thread trong toàn bộ thời gian sống. Nó có thể:

- Bắt đầu trên worker A.
- Tạm dừng để chờ I/O.
- Được scheduler tiếp tục trên worker B.

Điều này thường hợp lệ nếu task không phụ thuộc trạng thái gắn với thread. Nếu task giữ một tài nguyên thread-affine, runtime phải cung cấp cơ chế **thread confinement**, executor cụ thể hoặc vùng không được phép migrate.

~~~text
Task không bị pin:
    chạy trên worker A -> await I/O -> chạy tiếp trên worker B

Task bị pin vào worker A:
    chạy trên worker A -> await I/O -> được đưa lại worker A
~~~

Task bị pin có thể làm giảm tính linh hoạt của scheduler. Nếu worker A bị chặn lâu, task có thể chờ dù worker B đang rảnh. Chỉ nên dùng khi hợp đồng của tài nguyên hoặc phép đo cho thấy cần thiết.

## 6. Gắn thread với CPU cụ thể: CPU affinity

**CPU affinity** xác định tập CPU logic mà một thread hoặc tiến trình được phép chạy trên. Trong nhiều OS, affinity có thể được đặt ở cấp thread; một số API cũng cho phép đặt ở cấp process hoặc áp dụng giới hạn từ bên ngoài.

Ví dụ:

~~~text
Worker A: allowed CPUs = {2}
Worker B: allowed CPUs = {3}
Worker C: allowed CPUs = {2, 3}
~~~

Worker A chỉ có thể được scheduler chạy trên CPU logic 2. Worker C được phép chạy trên CPU 2 hoặc 3; scheduler có quyền chọn một trong hai theo trạng thái hệ thống.

### Affinity mask không phải reservation

Một mask {2, 3} nói rằng thread được phép chạy ở CPU 2 và 3. Nó **không** nói:

- CPU 2 và 3 chỉ phục vụ thread đó.
- Thread luôn chạy ngay khi có việc.
- Hai CPU không chạy thread khác.
- Thread có ưu tiên cao hơn.
- Thread sẽ không bị preempt hoặc chờ I/O.
- CPU logic 2 và 3 là hai lõi vật lý riêng.

Muốn dành riêng CPU hoặc kiểm soát nhiễu, cần xem thêm cpuset/cgroup, processor set, chính sách lập lịch, cấu hình hệ thống, IRQ và các tiến trình khác. Ngay cả khi giới hạn một thread vào một CPU logic, CPU đó vẫn có thể chia sẻ tài nguyên phần cứng với logical CPU sibling hoặc chịu ngắt hệ thống.

### Affinity cứng và vị trí ưu tiên

Một số nền tảng phân biệt:

- **Hard affinity / allowed CPU set:** thread chỉ được chạy trên tập CPU đã chỉ định.
- **Preferred/ideal processor:** gợi ý scheduler ưu tiên một CPU hoặc nhóm CPU, nhưng scheduler vẫn có thể chọn nơi khác.

Không nên nhầm “ưu tiên chạy ở CPU X” với “cấm chạy ở tất cả CPU khác”. Tên gọi và hành vi của API thay đổi theo OS.

## 7. NUMA và locality bộ nhớ

Trên máy nhiều socket hoặc nhiều NUMA node, CPU truy cập bộ nhớ cục bộ thường có đặc tính khác truy cập bộ nhớ ở node khác. Nếu một worker liên tục xử lý dữ liệu đã được cấp phát gần một node, việc giữ worker gần node đó có thể cải thiện locality.

~~~mermaid
flowchart LR
    subgraph N0["NUMA node 0"]
        C0["CPU 0-3"]
        M0["Memory 0"]
        C0 <-->|"truy cập cục bộ"| M0
    end
    subgraph N1["NUMA node 1"]
        C1["CPU 4-7"]
        M1["Memory 1"]
        C1 <-->|"truy cập cục bộ"| M1
    end
    C0 <-->|"interconnect<br/>truy cập từ xa"| M1
    C1 <-->|"interconnect<br/>truy cập từ xa"| M0
~~~

Ràng buộc thread vào CPU mà không xét nơi cấp phát bộ nhớ có thể **không đạt mục tiêu**. Ví dụ, worker được pin vào node 1 nhưng dữ liệu lớn đã được cấp phát và chạm trang đầu tiên trên node 0; worker vẫn phải truy cập bộ nhớ từ xa.

Một chiến lược NUMA-aware thường phối hợp:

1. Chọn nhóm CPU phù hợp với dữ liệu hoặc thiết bị.
2. Cấp phát/chạm trang bộ nhớ theo chính sách NUMA phù hợp.
3. Đưa worker thực hiện dữ liệu đó vào cùng node khi có thể.
4. Đo remote memory access, băng thông, cache miss và độ trễ.

Đây là tối ưu phụ thuộc topology và tải. Nếu dữ liệu được chia sẻ rộng, thread di chuyển giữa node có thể không gây vấn đề đáng kể; nếu workload thay đổi liên tục, pinning quá chặt có thể làm mất cân bằng tải.

## 8. Lợi ích và chi phí của việc ràng buộc

| Mục tiêu | Lợi ích có thể đạt | Chi phí/rủi ro |
| --- | --- | --- |
| Giữ trạng thái thread-local | Không phải chuyển hoặc tái thiết lập trạng thái | Ít worker hơn có thể xử lý task; task dễ bị nghẽn trên thread đã chọn |
| Tuân thủ API thread-affine | Tránh gọi API sai thread, bảo toàn thứ tự | Phải dispatch qua hàng đợi; thread đích có thể trở thành nút thắt |
| Cache locality | Có thể tái sử dụng cache CPU khi thread ở cùng CPU | Giới hạn scheduler có thể tăng thời gian chờ nếu CPU bận |
| NUMA locality | Có thể giảm truy cập bộ nhớ từ xa | Phải phối hợp CPU và memory placement; dữ liệu có thể đổi node |
| Tránh CPU cụ thể | Giảm cạnh tranh với CPU dành cho tác vụ khác | Có thể dồn tải lên số CPU còn lại |
| Tính ổn định của workload | Giúp giới hạn phạm vi chạy và điều tra hành vi | Không tự đảm bảo deadline, tính công bằng hoặc hiệu năng tốt hơn |

**Pinning không mặc nhiên nhanh hơn.** Nó có thể giảm migration và tăng locality trong workload phù hợp, nhưng cũng có thể gây hot spot, làm CPU khác rảnh trong khi CPU bị pin quá tải, hoặc làm giảm hiệu quả work stealing.

### Ví dụ mất cân bằng tải

Giả sử có 4 worker và 4 CPU logic. Nếu mọi worker đều bị pin vào CPU 0:

~~~text
CPU 0: W1 + W2 + W3 + W4  -> hàng đợi dài
CPU 1: rảnh
CPU 2: rảnh
CPU 3: rảnh
~~~

Ràng buộc đã loại bỏ khả năng scheduler phân phối các worker lên CPU khác. Nếu mục tiêu chỉ là giảm migration, cấu hình này có thể phản tác dụng. Một affinity mask gồm nhiều CPU hoặc để scheduler tự quyết định có thể hợp lý hơn.

## 9. Những mô hình triển khai thường gặp

### Mô hình A — Một task gắn với thread chuyên dụng

Một thread được tạo để phục vụ một loại công việc có trạng thái riêng, chẳng hạn xử lý giao diện hoặc giao tiếp với thiết bị:

~~~text
Producer -> queue -> Dedicated thread -> Device/API
~~~

Ưu điểm là dễ kiểm soát thứ tự và trạng thái. Chi phí là thread có thể rảnh trong thời gian dài, và một lỗi/chờ vô hạn có thể chặn toàn bộ công việc phía sau. Nếu API cho phép nhiều thread, worker pool có thể hiệu quả hơn.

### Mô hình B — Worker pool với task không gắn cố định

Nhiều task được đưa vào hàng đợi chung; worker rảnh lấy task tiếp theo:

~~~mermaid
flowchart TB
    Q["Task queue"] --> S["Scheduler"]
    S --> W1["Worker 1"]
    S --> W2["Worker 2"]
    S --> W3["Worker 3"]
    W1 --> Q
    W2 --> Q
    W3 --> Q
~~~

Mô hình này giúp cân bằng tải và tránh tạo thread cho từng task. Task có thể chạy trên worker khác sau khi tạm dừng, tùy runtime. Nó phù hợp với công việc độc lập, không dựa vào trạng thái thread cụ thể.

### Mô hình C — Worker pool có affinity

Pool vẫn có nhiều worker nhưng mỗi worker bị giới hạn trong một nhóm CPU:

~~~text
Task queue
   |                 |
Pool A               Pool B
   |                 |
Worker 1, 2          Worker 3, 4
CPUs {0, 1}          CPUs {2, 3}
   |                 |
NUMA node 0          NUMA node 1
~~~

Mô hình này có thể phù hợp khi dữ liệu hoặc thiết bị được phân vùng theo node. Tuy nhiên, cần có chiến lược định tuyến task đến pool đúng; nếu task gửi nhầm pool, affinity có thể làm giảm locality thay vì tăng.

### Mô hình D — Tác vụ gửi đến accelerator

Một tác vụ tính toán có thể được gửi tới GPU/DSP/NPU thay vì CPU:

~~~text
CPU task
   -> chuẩn bị dữ liệu / command
   -> accelerator queue
   -> GPU/DSP thực thi
   -> đồng bộ / nhận kết quả
~~~

Đây là **lựa chọn thiết bị thực thi**, không phải CPU affinity. Accelerator có bộ nhớ, queue, driver và quy tắc đồng bộ riêng. CPU thread gửi công việc vẫn được scheduler chạy trên CPU logic; công việc thiết bị được thực hiện theo mô hình của accelerator.

## 10. Ví dụ cấu hình và API theo nền tảng

Các ví dụ dưới đây minh họa hướng tiếp cận. API cụ thể, quyền cần thiết và ngữ nghĩa có thể khác theo phiên bản OS, kiến trúc và runtime.

### Linux / POSIX

- Linux có thể đặt affinity cho thread bằng API như **pthread_setaffinity_np** hoặc cho task/process bằng **sched_setaffinity**.
- Các API này dùng CPU set/mask; CPU ID là logical CPU theo hệ thống.
- Trong môi trường container, cpuset/cgroup có thể giới hạn tập CPU mà tiến trình được phép sử dụng. Tập CPU hiệu lực có thể là giao của giới hạn từ container và affinity của thread.
- API có hậu tố **np** là non-portable; không nên coi là POSIX portable API.

Ví dụ khái niệm:

~~~c
// Minh họa Linux; kiểm tra lỗi và giới hạn CPU trong chương trình thật.
cpu_set_t allowed;
CPU_ZERO(&allowed);
CPU_SET(2, &allowed);
CPU_SET(3, &allowed);

pthread_setaffinity_np(thread, sizeof(allowed), &allowed);
~~~

Đoạn mã giới hạn thread vào CPU logic 2 và 3, không chọn một core vật lý theo tên. Cần kiểm tra CPU 2/3 thực sự tồn tại và được cpuset của môi trường cho phép.

### Windows

- **SetThreadAffinityMask** đặt affinity mask cho thread trong phạm vi processor group phù hợp.
- **SetThreadGroupAffinity** xác định group và mask khi cần làm việc với processor groups.
- **SetThreadIdealProcessorEx** đặt CPU lý tưởng/gợi ý cho scheduler, không tương đương giới hạn cứng như affinity mask.
- Trên hệ thống có nhiều hơn 64 logical processors, cần chú ý **processor groups** và API group-aware; không giả định một mask 64-bit bao phủ toàn bộ máy.

### macOS và các hệ thống khác

Không phải nền tảng nào cũng cung cấp cơ chế pin thread vào CPU logic theo cách giống Linux hoặc Windows. Một số API cung cấp affinity tag, QoS hoặc gợi ý lập lịch theo nhóm tài nguyên; chúng không nhất thiết là hard CPU affinity. Cần dùng cơ chế được hệ điều hành công bố và tránh suy diễn từ tên “affinity”.

### Accelerator

GPU/DSP/NPU thường được chọn qua API hoặc runtime thiết bị. Việc chọn device, queue hoặc stream không phải là việc đặt CPU affinity cho thread gọi. Cần quản lý thời gian sống buffer, đồng bộ, chuyển dữ liệu và lỗi thiết bị theo hợp đồng riêng.

## 11. Cách đo trước và sau khi pinning

Không nên bật affinity chỉ vì thấy nó là một tùy chọn. Hãy xác định hiện tượng cần cải thiện rồi đo trên cùng workload.

| Chỉ số | Câu hỏi trả lời |
| --- | --- |
| **Throughput** | Số công việc hoàn tất trong một đơn vị thời gian có tăng không? |
| **Latency p50/p95/p99** | Độ trễ điển hình và đuôi độ trễ thay đổi thế nào? |
| **CPU utilization theo logical CPU** | Có CPU bị quá tải trong khi CPU khác rảnh không? |
| **Context switches / CPU migrations** | Thread có chuyển CPU hoặc đổi ngữ cảnh nhiều không? |
| **Cache misses / cache hit rate** | Locality có cải thiện hay suy giảm? |
| **NUMA local/remote access** | Thread có truy cập bộ nhớ từ xa nhiều không? |
| **Queue depth / run queue** | Công việc đang chờ ở scheduler ứng dụng hay scheduler OS? |
| **Power / nhiệt độ / throttling** | Pinning có tạo tải nóng cục bộ hoặc giảm xung không? |

### Quy trình thử nghiệm

1. Đo baseline với scheduler mặc định, ghi lại topology và giới hạn CPU thực tế.
2. Xác định ràng buộc ở tầng nào: task-to-thread, thread-to-CPU hay task-to-accelerator.
3. Thay đổi một yếu tố tại một thời điểm; bắt đầu bằng tập CPU rộng hoặc preferred processor nếu mục tiêu chỉ là locality.
4. Chạy cùng dữ liệu, cùng mức tải, cùng thời gian warm-up và nhiều lần lặp.
5. So sánh throughput, latency, phân bố tải CPU và các chỉ số locality.
6. Kiểm tra tình huống CPU bị bận, thread bị chặn, task tăng đột biến và node bộ nhớ thay đổi.
7. Giữ cấu hình chỉ khi kết quả có lợi ổn định và không vi phạm yêu cầu công bằng/độ trễ của workload khác.

Nếu hiệu năng tăng trong một benchmark nhỏ nhưng giảm khi có nhiều tiến trình cùng chạy, cấu hình có thể đang tối ưu cục bộ và làm xấu toàn hệ thống.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Pin tất cả worker vào cùng một CPU | Một CPU thành nút thắt, CPU khác rảnh | Phân bố worker, nới affinity hoặc bỏ pinning |
| Nhầm logical CPU với physical core | Hai worker tưởng độc lập nhưng dùng chung core/SMT resources | Đọc topology trước khi phân nhóm |
| Gắn task với thread nhưng task lại chờ vô hạn trên thread đó | Các task cùng thread bị chặn | Tránh blocking, dùng async đúng cách hoặc tách dedicated thread |
| Pin thread vào node CPU nhưng dữ liệu nằm ở NUMA node khác | Truy cập bộ nhớ từ xa | Phối hợp CPU affinity và memory placement |
| Dùng preferred processor như hard guarantee | Thread vẫn có thể chạy ở CPU khác | Dùng đúng API hard affinity nếu thực sự cần và nền tảng hỗ trợ |
| Giả định affinity là CPU reservation | Cạnh tranh với thread/process khác vẫn xảy ra | Dùng cơ chế cô lập/quota/reservation phù hợp nếu cần |
| Chọn CPU ID cố định trên mọi máy | CPU không tồn tại hoặc nằm ở node khác | Phát hiện topology và cấu hình theo môi trường |
| Pinning làm giảm work stealing | Mất cân bằng hàng đợi và tăng latency | Phân vùng task hợp lý, dùng affinity mềm hoặc scheduler phù hợp |
| Cho rằng CPU affinity bảo đảm real-time | Deadline vẫn có thể trễ do preemption, IRQ, I/O hoặc priority | Thiết kế toàn bộ chính sách real-time và đo worst-case latency |

## 13. Phương pháp quyết định mức ràng buộc

Hãy trả lời các câu hỏi theo thứ tự:

1. **Có yêu cầu chức năng bắt buộc không?** Nếu API chỉ được gọi từ một thread, phải tuân thủ thread affinity trước khi tối ưu hiệu năng.
2. **Trạng thái nào phụ thuộc vào thread?** Thread-local data, lock ownership, event loop, context hoặc tài nguyên thiết bị?
3. **Có thể tách trạng thái khỏi thread không?** Nếu chuyển sang message passing hoặc explicit context được, task có thể linh hoạt hơn.
4. **Có bằng chứng về CPU migration hoặc locality là nút thắt không?** Nếu chưa đo, chưa có cơ sở pin CPU.
5. **Topology nào đang chạy?** Logical CPU, physical core, SMT sibling, socket và NUMA node có quan hệ gì?
6. **Tập CPU hiệu lực là gì?** Xét affinity, cpuset/container, processor group và chính sách hệ thống.
7. **Ràng buộc ảnh hưởng task khác ra sao?** Một worker bị pin có thể làm queue khác đói CPU.
8. **Có thể dùng ràng buộc mềm không?** Preferred processor, NUMA-aware scheduling hoặc phân vùng worker có thể đủ.
9. **Làm sao đo kết quả và rollback?** Ghi lại cấu hình baseline, latency, throughput và tải từng CPU.

Một quy tắc thực hành: **dùng task-to-thread binding khi cần bảo toàn hợp đồng của thread; dùng CPU affinity khi có lý do về topology/locality hoặc cô lập đã được đo; tránh ràng buộc cứng chỉ để “thử xem có nhanh hơn không”.**

## 14. Bài tập tự kiểm tra

**Câu 1.** Một task được gắn với UI thread. Điều đó có nghĩa UI thread chỉ chạy trên CPU logic 0 không?

**Gợi ý trả lời:** Không. Task-to-thread binding chọn thread thực thi; OS vẫn có thể lập lịch UI thread trên bất kỳ CPU nào trong tập CPU được phép.

**Câu 2.** Một worker thread có affinity mask {2, 3}. Nó có thể chạy đồng thời trên cả CPU 2 và CPU 3 không?

**Gợi ý trả lời:** Không. Một thread tại một thời điểm chỉ được thực thi trên một CPU logic; mask cho phép scheduler chọn CPU 2 hoặc 3 ở các thời điểm khác nhau.

**Câu 3.** CPU affinity có đảm bảo thread được chạy ngay khi có công việc không?

**Gợi ý trả lời:** Không. Thread vẫn phải chờ scheduler, CPU rảnh, độ ưu tiên và các điều kiện khác. Affinity chỉ giới hạn hoặc gợi ý nơi chạy.

**Câu 4.** Một coroutine tiếp tục trên worker khác sau khi await. Điều này có luôn là lỗi không?

**Gợi ý trả lời:** Không. Nếu coroutine không phụ thuộc thread-local state hoặc API thread-affine, migration có thể hoàn toàn hợp lệ. Nếu có phụ thuộc, cần executor hoặc cơ chế pin phù hợp.

**Câu 5.** Vì sao pin worker vào CPU thuộc NUMA node 1 nhưng cấp phát dữ liệu trên node 0 có thể làm hiệu năng xấu?

**Gợi ý trả lời:** Worker có thể truy cập bộ nhớ từ xa qua interconnect, làm tăng độ trễ hoặc giảm băng thông. Cần phối hợp memory placement và CPU affinity.

**Câu 6.** Có hai logical CPU trên cùng physical core. Pin hai worker vào hai logical CPU đó có tương đương dùng hai core độc lập không?

**Gợi ý trả lời:** Không. Hai logical CPU có thể chia sẻ tài nguyên thực thi/cache của core; hiệu năng phụ thuộc workload và SMT.

**Câu 7.** Một API Windows đặt ideal processor có bảo đảm thread không chạy ở CPU khác không?

**Gợi ý trả lời:** Không. Ideal processor là gợi ý cho scheduler; cần phân biệt với affinity mask/group affinity có giới hạn cho phép chạy.

**Câu 8.** Khi nào nên bỏ CPU pinning?

**Gợi ý trả lời:** Khi không có cải thiện đo được, workload thay đổi nhiều, pinning gây mất cân bằng tải, giảm throughput hoặc làm tăng latency của task khác.

## 15. Ghi nhớ

**Gắn task với thread** và **gắn thread với processor** là hai quyết định ở hai tầng khác nhau. Quyết định thứ nhất thường nhằm bảo toàn trạng thái hoặc hợp đồng của API; quyết định thứ hai giới hạn hoặc gợi ý nơi scheduler chạy thread. CPU affinity không phải reservation, không đảm bảo thread được chạy ngay và không tự tạo bảo đảm real-time.

Trước khi ràng buộc, hãy hiểu topology CPU, NUMA và scheduler, rồi đo migration, locality, throughput và latency. Giữ ràng buộc ở mức nhỏ nhất đáp ứng yêu cầu: **bảo toàn đúng ngữ cảnh thực thi khi cần, nhưng vẫn để scheduler có đủ tự do để phân phối tải khi có thể**.
