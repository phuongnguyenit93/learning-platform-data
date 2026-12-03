# CPU, bộ nhớ, luồng, tệp mở, socket và dung lượng lưu trữ

Một chương trình có thể được viết đúng và vẫn không hoạt động được khi tài nguyên của môi trường bị cạn. CPU không còn thời gian xử lý, bộ nhớ vượt giới hạn, số luồng tăng quá nhiều, bảng file descriptor đầy, socket không thể mở thêm hoặc ổ đĩa hết dung lượng đều có thể làm request thất bại. Những giới hạn này không chỉ xuất hiện trên máy nhỏ; chúng cũng tồn tại trong server lớn, container, thiết bị nhúng và hệ thống chạy nhiều workload cạnh tranh.

Runtime cần sử dụng tài nguyên có kiểm soát: biết tài nguyên nào đang được giữ, giới hạn nằm ở process hay toàn host, khi nào phải từ chối công việc mới, cách thu hồi tài nguyên và cách phục hồi khi một thao tác thất bại giữa chừng. Chỉ theo dõi CPU hoặc RAM là chưa đủ, vì file handle, socket, thread, inode, quota và các buffer cũng có thể trở thành bottleneck.

Trong module **RUNTIME_FUNDAMENTALS**, bài này xem tài nguyên ở cấp chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các API cụ thể phụ thuộc hệ điều hành, runtime và môi trường triển khai; những nguyên tắc về ngân sách, giới hạn, vòng đời và kiểm soát tải có thể áp dụng rộng rãi.

## 1. Resource là gì?

### 1.1. Tài nguyên là thứ chương trình cần để thực hiện công việc

**Resource** (tài nguyên) là năng lực hoặc đối tượng hữu hạn mà chương trình sử dụng trong quá trình chạy. Ví dụ:

- CPU time để thực hiện instruction.
- Bộ nhớ để giữ code, dữ liệu, stack, heap và buffer.
- Thread hoặc execution slot để xử lý công việc đồng thời.
- File descriptor hoặc handle để truy cập file và đối tượng hệ điều hành.
- Socket và cổng mạng để giao tiếp.
- Dung lượng lưu trữ để giữ dữ liệu, log, cache và tệp tạm.
- Băng thông mạng và I/O throughput.
- Connection pool, queue slot hoặc thiết bị dùng chung.

Một tài nguyên có thể được chia sẻ giữa nhiều process hoặc chỉ thuộc một process. Một số tài nguyên được đo bằng số lượng, một số bằng dung lượng, thời gian hoặc tốc độ.

### 1.2. Tài nguyên luôn có giới hạn

Giới hạn có thể đến từ:

- Phần cứng vật lý.
- Hệ điều hành và kernel.
- Cấu hình của process.
- User/session limit.
- Container hoặc cgroup.
- Orchestrator hoặc service manager.
- Quota của filesystem hoặc dịch vụ.
- Chính sách của runtime hoặc ứng dụng.

Một máy có nhiều RAM vẫn có thể chạy một container bị giới hạn memory thấp. Một host có nhiều CPU core vẫn có thể cấp một quota CPU nhỏ cho một workload.

### 1.3. Resource limit và capacity

- **Capacity** là năng lực có thể cung cấp trong một phạm vi và thời điểm.
- **Limit** là ngưỡng tối đa hoặc chính sách giới hạn việc sử dụng.
- **Usage** là lượng tài nguyên đang được dùng.
- **Headroom** là phần năng lực còn lại trước khi chạm giới hạn.

Một ứng dụng có thể hoạt động tốt khi usage thấp nhưng mất ổn định khi headroom gần bằng không. Vì vậy, chỉ biết giới hạn tối đa mà không theo dõi mức sử dụng và xu hướng tăng là chưa đủ.

### 1.4. Scope của giới hạn

Giới hạn có thể áp dụng ở nhiều phạm vi:

| Scope | Ví dụ |
|---|---|
| Task/request | Deadline, memory budget hoặc số lần retry cho một thao tác |
| Worker/thread | Số công việc đồng thời hoặc stack size |
| Process | Address space, handle count, CPU/memory policy |
| User/session | Số process, file hoặc quota |
| Container/cgroup | CPU quota, memory limit, PID limit |
| Host | CPU core, RAM, file table, disk capacity |
| Cluster/service | Tổng replica, connection budget, storage quota |

Khi điều tra lỗi, cần xác định đúng scope. Process có thể còn tài nguyên nhưng container đã chạm quota; container có thể còn quota nhưng host đã quá tải.

## 2. Tài nguyên và vòng đời

### 2.1. Tài nguyên được acquire, sử dụng và release

Một vòng đời cơ bản:

~~~text
Request resource
      │
      ▼
Acquire / allocate
      │
      ▼
Use resource
      │
      ▼
Close / release
      │
      ▼
Resource trở lại pool hoặc hệ thống
~~~

Nếu không release đúng lúc, tài nguyên có thể bị giữ lâu hơn nhu cầu. Nếu release quá sớm, thành phần khác có thể truy cập tài nguyên đã đóng. Cần xác định owner và lifetime rõ ràng.

### 2.2. Leak và exhaustion

- **Resource leak:** tài nguyên được cấp phát hoặc mở nhưng không được giải phóng khi không còn cần.
- **Resource exhaustion:** tài nguyên khả dụng không đủ để đáp ứng yêu cầu mới.

Leak có thể dẫn đến exhaustion theo thời gian. Nhưng exhaustion cũng có thể xảy ra mà không có leak, ví dụ workload tăng đột biến hoặc cấu hình capacity quá thấp.

### 2.3. Tài nguyên tạm thời và tài nguyên lâu dài

Một số tài nguyên chỉ cần trong một request, ví dụ buffer hoặc file handle. Một số được giữ trong suốt vòng đời process, ví dụ listener socket hoặc connection pool. Một số cần tồn tại qua restart, ví dụ dữ liệu trên disk.

Vòng đời càng dài thì chi phí giữ tài nguyên càng lớn và nguy cơ tích lũy càng cao.

### 2.4. Ownership

Mỗi tài nguyên nên có owner hoặc quy tắc quản lý:

- Thành phần nào tạo hoặc mở?
- Thành phần nào được dùng?
- Ai chịu trách nhiệm đóng?
- Có thể chia sẻ đồng thời không?
- Điều gì xảy ra khi owner bị hủy?
- Nếu cleanup thất bại, ai xử lý?

Ownership rõ giúp tránh double close, use-after-close và resource leak.

## 3. CPU time và CPU capacity

### 3.1. CPU time

CPU time là thời gian processor thực sự thực thi công việc của một process hoặc thread. Nó khác wall-clock time, là thời gian trôi qua từ lúc bắt đầu đến lúc kết thúc.

Ví dụ, một request mất 2 giây wall-clock nhưng chỉ dùng 100 ms CPU; phần còn lại có thể là chờ database hoặc network.

### 3.2. CPU-bound workload

Workload CPU-bound chủ yếu tiêu tốn thời gian tính toán. Khi CPU capacity bão hòa, request mới phải chờ hoặc bị trì hoãn.

Triệu chứng có thể gồm:

- CPU utilization cao trong thời gian dài.
- Run queue tăng.
- Latency tăng khi concurrency tăng.
- Throughput không tăng thêm dù thêm worker.

### 3.3. CPU quota và throttling

Trong môi trường có quota, workload có thể được phép dùng một lượng CPU time trong một chu kỳ. Khi dùng hết quota, nó có thể bị throttled cho đến chu kỳ tiếp theo.

Do đó, số CPU core nhìn thấy bên trong container không nhất thiết phản ánh đầy đủ CPU time được cấp. Một workload có thể thấy nhiều logical CPU nhưng chỉ có quota tương đương một phần core.

### 3.4. CPU affinity và placement

Một số môi trường giới hạn CPU mà process hoặc thread có thể chạy trên. CPU affinity, NUMA placement và scheduler policy có thể ảnh hưởng locality và latency.

Tối ưu affinity chỉ có ích khi hiểu topology và workload. Cố định thread vào core không phù hợp có thể làm giảm khả năng cân bằng tải.

### 3.5. Context switching

Khi CPU chuyển từ một thread/process sang một thread/process khác, hệ thống phải lưu và khôi phục execution context. Context switching là cần thiết nhưng quá nhiều có thể tạo overhead.

Tạo quá nhiều thread không đồng nghĩa tăng năng lực tính toán. Nếu runnable thread vượt xa số CPU capacity, chúng có thể tranh chấp và làm latency tăng.

### 3.6. CPU budget

Ứng dụng có thể đặt budget ở cấp task hoặc request:

- Deadline tối đa.
- Instruction/time budget cho job.
- Giới hạn concurrency.
- Giới hạn số lần thử lại.
- Mức ưu tiên hoặc class workload.

Budget giúp một tác vụ không chiếm tài nguyên vô hạn và bảo vệ công việc khác.

## 4. Bộ nhớ

### 4.1. Bộ nhớ process gồm nhiều vùng

Memory của process không chỉ là heap. Nó có thể gồm:

- Code và dữ liệu tĩnh.
- Stack của các thread.
- Managed heap nếu runtime có quản lý object.
- Native heap và allocator arena.
- Memory-mapped file.
- Shared memory.
- JIT code cache.
- Buffer trực tiếp và vùng nhớ do thư viện native cấp.
- Metadata của runtime và thư viện.

Một dashboard chỉ hiển thị managed heap có thể bỏ sót native memory hoặc stack.

### 4.2. Virtual memory

Hệ điều hành thường cung cấp không gian địa chỉ ảo cho process. Virtual address không đồng nghĩa mỗi byte đều đang chiếm RAM vật lý. Một vùng có thể được reserve nhưng chưa commit hoặc chưa được truy cập.

Các khái niệm thường gặp:

- **Virtual size/address space:** phạm vi địa chỉ process đã ánh xạ hoặc dành trước theo cách đo của hệ thống.
- **Resident memory/RSS:** phần trang đang cư trú trong RAM theo định nghĩa của hệ điều hành.
- **Committed memory:** lượng bộ nhớ mà hệ thống đã cam kết cung cấp theo cơ chế quản lý của nó.
- **Working set:** tập trang đang được dùng tích cực theo một cách đo cụ thể.

Tên và semantics của các metric có thể khác nhau giữa OS và công cụ.

### 4.3. Heap và stack

- **Heap:** thường dùng cho dữ liệu có lifetime động hoặc chia sẻ giữa nhiều phần của chương trình.
- **Stack:** thường dùng cho call frame, local state và thông tin điều khiển của thread.

Heap có thể tăng do allocation hoặc object sống lâu. Stack có thể tăng do call depth hoặc stack size của nhiều thread. Một process có thể hết memory vì nhiều stack nhỏ cộng lại dù heap không lớn.

### 4.4. Managed và native memory

Runtime có thể quản lý một heap riêng nhưng thư viện native vẫn có thể cấp phát memory ngoài heap đó. Một process dùng managed runtime có thể gặp OOM dù metric heap còn thấp nếu native allocation, direct buffer, code cache hoặc memory mapping đã tăng cao.

### 4.5. Memory limit và OOM

Memory limit có thể được áp dụng cho process, container hoặc host. Khi vượt giới hạn:

- Allocation có thể thất bại.
- Runtime có thể ném lỗi hoặc báo trạng thái hết memory.
- Hệ điều hành có thể terminate process.
- Container có thể bị OOM-killed.
- Hệ thống có thể paging/swap và chậm nghiêm trọng trước khi bị kết thúc.

Không nên giả định mọi môi trường đều trả về một lỗi allocation có thể bắt và tiếp tục. OOM killer hoặc forced termination có thể không cho ứng dụng cleanup.

### 4.6. Memory pressure

Memory pressure xuất hiện khi nhu cầu bộ nhớ tiến gần hoặc vượt capacity. Hệ thống có thể phải thu hồi cache, paging, compact heap hoặc chạy GC thường xuyên hơn.

Biểu hiện:

- Latency tăng do GC hoặc page fault.
- Swap activity tăng.
- Allocation thất bại.
- Process bị kill.
- Throughput giảm dù CPU chưa bão hòa.

### 4.7. Memory leak và retention

Memory leak không chỉ là không free một vùng nhớ. Trong runtime có GC, object vẫn có thể được giữ reachable bởi cache, listener, callback, global collection hoặc reference cycle mà collector không thể thu hồi theo mô hình đó.

Cần phân biệt:

- Allocation rate cao nhưng object được thu hồi bình thường.
- Retained memory tăng vì object sống lâu.
- Native leak ngoài managed heap.
- Fragmentation làm giảm khả năng sử dụng vùng nhớ.

### 4.8. Memory budget

Memory budget nên tính cả:

- Heap hoặc managed object.
- Native allocation.
- Thread stack.
- Code cache và runtime metadata.
- Buffer và queue.
- Memory mapping/shared memory.
- Headroom cho burst và hoạt động cleanup.

Đặt heap bằng toàn bộ memory limit sẽ không chừa chỗ cho các thành phần ngoài heap.

## 5. Threads và execution slots

### 5.1. Thread là tài nguyên

Thread là đơn vị thực thi có trạng thái và chi phí quản lý. Mỗi thread có thể cần stack, kernel bookkeeping, scheduling và TLS. Số thread tăng có thể làm tăng memory và contention.

### 5.2. Thread count không đồng nghĩa concurrency hữu ích

Một ứng dụng có 1.000 thread không nhất thiết xử lý được 1.000 công việc hiệu quả. Nếu CPU chỉ có capacity cho vài thread chạy đồng thời, phần còn lại có thể chờ.

Với I/O-bound workload, nhiều thread có thể hữu ích nếu phần lớn đang chờ, nhưng vẫn cần giới hạn để tránh memory và scheduler overhead.

### 5.3. Thread pool

Thread pool tái sử dụng một nhóm thread thay vì tạo thread mới cho mỗi công việc. Pool có thể giới hạn số worker và điều phối queue.

Những thông số cần quản lý:

- Core/minimum worker count.
- Maximum worker count.
- Queue capacity.
- Idle timeout.
- Task deadline.
- Rejection/backpressure policy.

Pool không có queue limit có thể giữ số lượng task chờ không giới hạn và gây memory exhaustion.

### 5.4. Stack size

Mỗi thread thường cần stack riêng. Stack size quá lớn làm tăng virtual memory reservation hoặc committed memory; quá nhỏ có thể gây stack overflow khi call depth hoặc local allocation lớn.

Không nên thay đổi stack size tùy tiện nếu chưa hiểu runtime, OS và workload.

### 5.5. Thread leak

Thread leak xảy ra khi thread được tạo nhưng không kết thúc dù không còn công việc cần thiết. Thread có thể bị giữ bởi blocking I/O, deadlock, loop không có cancellation hoặc executor không được shutdown.

### 5.6. Process và thread limits

OS hoặc container có thể giới hạn số process/task. Một runtime tạo nhiều thread có thể chạm PID/task limit dù CPU và RAM vẫn còn.

Khi thread creation thất bại, ứng dụng cần xử lý như một resource exhaustion condition, không retry tạo thread vô hạn.

### 5.7. Concurrency budget

Concurrency budget nên dựa trên bottleneck:

- CPU-bound: số worker chạy CPU thường gần với CPU capacity hữu dụng.
- I/O-bound: có thể cần nhiều tác vụ đồng thời hơn, nhưng phải giới hạn connection, memory và downstream capacity.
- Mixed workload: có thể tách pool theo loại công việc để tránh một nhóm chiếm hết worker.

Không có một con số thread tối ưu cho mọi hệ thống.

## 6. File descriptors và handles

### 6.1. File descriptor/handle là gì?

Hệ điều hành cung cấp một định danh để process thao tác với file, socket, pipe, device hoặc một đối tượng hệ thống khác. Trên một số nền tảng gọi là file descriptor; nền tảng khác dùng handle hoặc object reference theo cơ chế riêng.

### 6.2. Mở nhiều đối tượng có giới hạn

Process hoặc user có thể bị giới hạn số file descriptor/handle. Nếu ứng dụng mở file hoặc socket liên tục mà không đóng, thao tác mở mới có thể thất bại.

Triệu chứng có thể gồm:

- Không mở được file mới.
- Không accept được kết nối mới.
- Không tạo được pipe hoặc process channel.
- Lỗi xuất hiện sau một thời gian chạy thay vì ngay khi khởi động.

### 6.3. File descriptor leak

Một đường lỗi phổ biến:

~~~text
Request đến
   │
   ▼
Open file
   │
   ▼
Đọc dữ liệu
   │
   ├─ đường thành công: close
   │
   └─ đường exception/timeout: quên close
~~~

Nếu lỗi chỉ xảy ra trên một nhánh, handle có thể bị rò rỉ dần. Cần bảo đảm close trên mọi đường thoát, kể cả cancellation và exception.

### 6.4. Handle sharing và ownership

Không phải handle nào cũng có thể dùng đồng thời hoặc đóng từ bất kỳ thread nào. Cần biết:

- Handle có thể chia sẻ không?
- API có thread-safe không?
- Một bản copy có tạo handle mới hay chỉ duplicate reference?
- Ai chịu trách nhiệm đóng?
- Đóng handle có hủy mọi thao tác đang chờ không?

### 6.5. Giới hạn hệ thống và process

Một số OS có giới hạn per-process, per-user hoặc toàn hệ thống. Container có thể có giới hạn bổ sung. Khi chẩn đoán, cần xem cả số handle hiện tại lẫn giới hạn thực tế trong scope của process.

## 7. Socket và tài nguyên mạng

### 7.1. Socket là resource có vòng đời

Socket cần được tạo, bind hoặc connect, sử dụng và close. Mỗi socket có thể tiêu thụ kernel memory, buffer, descriptor/handle và trạng thái giao thức.

### 7.2. Connection budget

Một service có thể bị giới hạn bởi:

- Số socket hoặc connection.
- Connection pool size.
- File descriptor limit.
- Kernel socket buffer.
- Số cổng ephemeral khả dụng.
- Connection tracking/NAT table.
- Giới hạn của peer hoặc load balancer.

Tăng connection count không luôn tăng throughput; nó có thể làm tăng memory, context switching và tải lên peer.

### 7.3. Port exhaustion

Client tạo nhiều kết nối ngắn có thể tiêu thụ cổng nguồn ephemeral hoặc gặp giới hạn trạng thái kết nối của hệ thống. Connection reuse, pooling và giới hạn tốc độ mở kết nối có thể giảm áp lực.

### 7.4. Socket buffer

Send/receive buffer ảnh hưởng khả năng hấp thụ burst và throughput. Buffer quá lớn có thể tăng memory footprint; quá nhỏ có thể làm giảm throughput hoặc tăng số lần xử lý.

Kernel và ứng dụng có thể có nhiều lớp buffering khác nhau, vì vậy cần phân biệt buffer của socket, buffer runtime và buffer nghiệp vụ.

### 7.5. Connection pool

Pool giúp tái sử dụng kết nối nhưng cần:

- Maximum connection count.
- Minimum/idle connection policy.
- Acquire timeout.
- Idle/lifetime timeout.
- Validation và reconnect.
- Giới hạn chờ trong pool.

Nếu pool đầy, request mới có thể chờ. Chờ vô hạn có thể làm cạn worker và tạo cascading failure.

### 7.6. Socket leak và half-open connection

Socket không được close hoặc connection không được phát hiện chết có thể giữ tài nguyên lâu. Keepalive, application heartbeat, idle timeout và connection validation có thể hỗ trợ, nhưng cần chọn theo protocol và workload.

### 7.7. Network resource budget

Budget nên tính tổng connection theo process, instance và service, không chỉ một pool. Nếu mỗi replica mở tối đa 100 connection và triển khai 20 replica, dependency có thể nhận đến 2.000 connection.

## 8. Dung lượng lưu trữ

### 8.1. Disk capacity

Dung lượng lưu trữ hữu hạn. Ứng dụng có thể tiêu thụ disk qua:

- Dữ liệu nghiệp vụ.
- Log và audit.
- Cache.
- Tệp upload/download.
- Temporary files.
- Database journal/WAL.
- Core dump và crash dump.
- Artifact hoặc package.

Một thư mục temp có thể đầy dù phân vùng khác còn trống.

### 8.2. Quota

Filesystem hoặc storage service có thể áp dụng quota theo user, project, container, volume hoặc tenant. Vì vậy, free space toàn ổ đĩa không đảm bảo ứng dụng có thể ghi thêm dữ liệu trong quota của nó.

### 8.3. Inode và metadata capacity

Một filesystem có thể hết inode hoặc giới hạn metadata dù còn nhiều byte trống. Điều này thường xảy ra khi tạo rất nhiều file nhỏ.

Triệu chứng có thể là không tạo được file mới dù lệnh xem dung lượng vẫn cho thấy còn trống.

### 8.4. Temporary storage và ephemeral storage

Thư mục tạm hoặc ephemeral volume có thể bị giới hạn dung lượng và có thể bị xóa khi container/instance bị thay thế. Không dùng chúng cho dữ liệu duy nhất cần giữ lâu dài.

### 8.5. Disk I/O capacity

Disk có thể còn dung lượng nhưng không đủ IOPS hoặc throughput. Queue I/O tăng, latency đọc/ghi cao và ứng dụng bị chậm dù không gặp lỗi “disk full”.

### 8.6. Storage budget

Storage budget nên tính:

- Dung lượng dữ liệu tăng theo thời gian.
- Tốc độ log và retention.
- Temporary files và cache.
- Database growth, WAL/journal và compaction.
- Backup/snapshot.
- Headroom cho update, migration và cleanup.

Không nên dùng hết dung lượng danh nghĩa; cần chừa chỗ cho filesystem metadata, journal và thao tác phục hồi.

## 9. Các giới hạn liên quan khác

### 9.1. Network bandwidth

Bandwidth giới hạn lượng dữ liệu truyền mỗi đơn vị thời gian. Một ứng dụng có thể bị giới hạn bởi network dù CPU và memory còn dư.

### 9.2. Queue capacity

Queue hữu hạn có thể đầy khi producer nhanh hơn consumer. Queue không giới hạn có thể tích lũy memory và làm latency tăng không kiểm soát.

### 9.3. Connection pool và database session

Database thường giới hạn số session/connection. Nếu mỗi request giữ connection trong khi chờ tác vụ không liên quan, pool có thể cạn dù query thực tế nhanh.

### 9.4. Process, PID và task limits

OS/container có thể giới hạn số process hoặc task. Subprocess, thread và helper process đều có thể tiêu thụ ngân sách này tùy nền tảng.

### 9.5. Kernel objects

Timer, event queue, shared memory segment, semaphore, pipe và các đối tượng kernel khác cũng có giới hạn. Chỉ theo dõi file descriptor hoặc thread count sẽ không phát hiện mọi loại exhaustion.

## 10. Resource exhaustion và cascading failure

### 10.1. Exhaustion có thể lan truyền

Ví dụ, database chậm làm request giữ connection lâu hơn. Connection pool đầy khiến request chờ. Worker bị giữ trong lúc chờ, queue tăng, memory tăng và client timeout. Client retry tạo thêm tải, khiến database càng khó phục hồi.

~~~text
Database chậm
     │
     ▼
Connection giữ lâu
     │
     ▼
Pool cạn
     │
     ▼
Worker chờ + queue tăng
     │
     ▼
Latency / timeout tăng
     │
     ▼
Client retry
     │
     └────────► Tải tăng thêm
~~~

### 10.2. Leak và burst khác nhau

- Leak làm usage tăng dần dù workload ổn định.
- Burst làm usage tăng nhanh trong một khoảng ngắn.
- Capacity mismatch làm hệ thống thường xuyên chạy sát giới hạn.
- Throttling làm tốc độ phục vụ giảm dù usage có thể không chạm số lượng tối đa.

Các tình huống có thể cần biện pháp khác nhau.

### 10.3. Fail fast khi không thể tiếp nhận thêm

Khi hết resource, từ chối hoặc trì hoãn công việc mới có thể an toàn hơn việc nhận mọi request rồi để queue tăng vô hạn.

Một hệ thống nên có policy rõ:

- Reject với mã lỗi phù hợp.
- Trả retry-after nếu có thể thử lại.
- Đưa vào durable queue nếu công việc cần giữ.
- Giảm mức dịch vụ nếu nghiệp vụ cho phép.
- Dừng nhận traffic để phục hồi.

### 10.4. Không retry allocation hoặc open vô hạn

Retry một thao tác hết resource mà không chờ điều kiện thay đổi có thể làm tình trạng tệ hơn. Retry cần deadline, backoff và giới hạn số lần; với resource exhaustion kéo dài, cần báo lỗi hoặc kích hoạt cơ chế shedding.

## 11. Resource budget và admission control

### 11.1. Budget theo workload

**Resource budget** xác định mức tài nguyên một task, request, tenant hoặc service được phép dùng. Ví dụ:

- CPU time tối đa cho một job.
- Memory tối đa cho một xử lý.
- Số file/socket được mở đồng thời.
- Số thread hoặc task active.
- Disk quota cho tệp tạm.
- Thời gian giữ connection.

Budget giúp giới hạn tác động của một công việc bất thường.

### 11.2. Admission control

**Admission control** quyết định có nhận công việc mới hay không dựa trên capacity và policy hiện tại.

~~~text
New work arrives
       │
       ▼
Check resource budget
       │
   ┌───┴────┐
   ▼        ▼
Capacity  No capacity
available
   │        │
   ▼        ▼
Accept    Reject / defer /
          shed / queue
~~~

Admission control có thể dựa trên queue depth, worker availability, memory headroom, connection pool hoặc deadline.

### 11.3. Backpressure

Backpressure truyền tín hiệu ngược cho producer rằng consumer không thể nhận thêm ở tốc độ hiện tại. Producer có thể giảm tốc, tạm dừng, batch hoặc từ chối công việc.

Backpressure giúp tránh việc queue tăng vô hạn và giữ latency trong giới hạn.

### 11.4. Load shedding

Load shedding chủ động loại bỏ hoặc từ chối một phần công việc khi hệ thống quá tải để bảo vệ phần còn lại.

Có thể ưu tiên:

- Request quan trọng hơn.
- Tenant trong quota.
- Công việc có deadline còn khả thi.
- Tác vụ thiết yếu cho correctness.

Không nên shed một bước audit hoặc durability bắt buộc nếu nó là phần của contract.

### 11.5. Bulkhead

Bulkhead tách resource pool hoặc concurrency budget giữa các nhóm workload. Nếu một nhóm bị chậm, nó không chiếm toàn bộ worker/connection của nhóm khác.

Ví dụ, tách pool cho request tương tác và background batch giúp batch job không làm cạn connection của request quan trọng.

### 11.6. Deadline propagation

Một request có deadline tổng thể nên truyền phần thời gian còn lại đến các dependency. Nếu mỗi tầng chờ timeout riêng mà không biết deadline chung, một thao tác có thể giữ tài nguyên lâu hơn thời gian người gọi còn chấp nhận.

## 12. Pooling và tái sử dụng tài nguyên

### 12.1. Vì sao dùng pool?

Pool tái sử dụng tài nguyên tốn chi phí tạo mới, ví dụ:

- Thread.
- Database connection.
- Buffer.
- Socket hoặc session theo contract.
- Object hoặc native context.

### 12.2. Pool cần giới hạn

Pool nên có:

- Maximum size.
- Queue hoặc wait capacity.
- Acquire timeout.
- Idle eviction.
- Validation.
- Leak detection nếu hỗ trợ.
- Shutdown policy.

Pool không có giới hạn có thể biến resource exhaustion thành memory exhaustion hoặc tạo quá nhiều connection đến dependency.

### 12.3. Pooling không phải lúc nào cũng nhanh hơn

Pool có thể gây:

- Contention khi lấy/trả resource.
- Giữ memory lâu.
- Reuse object ở trạng thái không sạch.
- Rò rỉ dữ liệu giữa các request.
- Chi phí reset và validation.

Chỉ dùng pool khi đo được chi phí tạo mới đáng kể và có thể quản lý lifetime an toàn.

### 12.4. Resource pool và fairness

Nếu một tenant giữ resource quá lâu, tenant khác có thể bị starvation. Có thể cần quota theo tenant, giới hạn thời gian lease hoặc scheduling công bằng.

## 13. Cleanup và phục hồi khi resource cạn

### 13.1. Release theo phạm vi

Tài nguyên nên được giải phóng ngay khi hết phạm vi sử dụng, thay vì chờ process exit. File handle, socket, connection và temporary buffer cần cleanup trên cả đường thành công, lỗi và cancellation.

### 13.2. Cleanup không phải lúc nào cũng thành công

Close/delete có thể thất bại do quyền, trạng thái thiết bị, I/O error hoặc handle đang được dùng. Cần ghi nhận lỗi cleanup và tránh giả định resource đã được giải phóng.

### 13.3. Recovery theo loại resource

| Resource | Hành động phục hồi có thể phù hợp |
|---|---|
| CPU saturation | Giảm concurrency, shed load, tối ưu bottleneck |
| Memory pressure | Giảm admission, thu hồi cache, giới hạn allocation, restart có kiểm soát nếu cần |
| Thread/task exhaustion | Dừng tạo task mới, tìm thread leak, xử lý blocking |
| File handle exhaustion | Đóng handle bị giữ, sửa ownership/leak |
| Socket/connection exhaustion | Giới hạn connection, reuse, close stale connection |
| Disk full/quota | Dọn dữ liệu có thể tái tạo, mở rộng quota, giảm log hoặc từ chối ghi |
| Queue full | Backpressure, reject hoặc durable spillover |

Không nên dọn dữ liệu người dùng hoặc dữ liệu duy nhất chỉ để giải phóng disk nếu chưa có policy rõ.

### 13.4. Không phục hồi bằng cách che giấu lỗi

Ví dụ, bỏ qua lỗi ghi file khi disk full có thể khiến ứng dụng báo thành công dù dữ liệu không được lưu. Một trạng thái degraded phải được công bố và xử lý theo contract.

## 14. Quan sát và chẩn đoán resource usage

### 14.1. Theo dõi usage cùng limit

Một metric chỉ có ý nghĩa khi biết giới hạn và scope tương ứng. Ví dụ:

- CPU usage so với CPU quota.
- Memory RSS/working set so với memory limit.
- Thread count so với PID/task limit.
- Open descriptor count so với process limit.
- Connection pool active/waiting so với max size.
- Disk usage và inode usage so với quota.

### 14.2. Metrics hữu ích

| Nhóm | Metric |
|---|---|
| CPU | CPU time, utilization, throttled time, run queue |
| Memory | RSS, heap/native usage, allocation rate, GC time, page fault |
| Threads | Active/runnable/blocked thread count, thread creation failure |
| File handles | Open descriptor/handle count, open failure |
| Sockets | Active connection, connection wait, socket error, ephemeral port usage |
| Storage | Free bytes, quota usage, inode usage, I/O latency/throughput |
| Queue | Depth, oldest item age, enqueue rejection, processing rate |
| Pool | Active, idle, pending acquire, timeout, eviction |

### 14.3. Trend quan trọng hơn snapshot đơn lẻ

Một snapshot cho biết trạng thái tại một thời điểm. Trend giúp nhận ra:

- Memory tăng dần dù traffic ổn định.
- Handle count không giảm sau mỗi batch.
- Queue depth liên tục tăng.
- Disk usage tăng theo log retention.
- Connection pool thường xuyên chạm max.

Các mẫu này giúp phân biệt leak, burst và capacity mismatch.

### 14.4. Correlation với workload

Đối chiếu resource metrics với:

- Request rate.
- Payload size.
- Concurrency.
- Error rate.
- Deployment/version.
- Background jobs.
- Dependency latency.

Resource tăng cùng traffic có thể là hành vi bình thường; resource tăng dù workload không đổi có thể gợi ý leak hoặc thay đổi trạng thái nội bộ.

### 14.5. Log resource exhaustion

Khi một thao tác thất bại, log nên có:

- Loại resource.
- Scope và giới hạn áp dụng.
- Requested amount.
- Current usage nếu lấy được.
- Operation/tenant ID phù hợp.
- Hành động được chọn: reject, retry, shed hoặc cleanup.

Không ghi dữ liệu nhạy cảm hoặc dump toàn bộ environment chỉ để chẩn đoán.

## 15. Capacity planning

### 15.1. Dự báo theo workload

Capacity planning ước lượng tài nguyên cần thiết theo:

- Request rate.
- Số lượng user/tenant.
- Payload và dữ liệu trung bình.
- Concurrency.
- Thời gian giữ resource.
- Tăng trưởng dữ liệu.
- Burst và seasonality.

### 15.2. Headroom

Không nên vận hành thường xuyên ở sát limit. Headroom cho phép hấp thụ burst, GC, rollout, background maintenance và sự cố tạm thời.

Mức headroom cần dựa trên đo lường và SLO, không chọn một tỷ lệ chung cho mọi hệ thống.

### 15.3. N+1 và rollout capacity

Khi triển khai phiên bản mới, hệ thống có thể chạy đồng thời instance cũ và mới. Capacity cần đủ cho giai đoạn overlap, warm-up và draining.

Nếu mỗi instance giữ connection pool lớn, rollout có thể làm tổng connection vượt giới hạn database dù từng instance riêng lẻ không vượt.

### 15.4. Resource budget theo tenant

Trong multi-tenant service, một tenant có thể tạo workload bất thường và chiếm tài nguyên của tenant khác. Quota, rate limit, concurrency cap và fairness policy giúp giới hạn noisy neighbor.

### 15.5. Kiểm thử dưới giới hạn

Test nên mô phỏng:

- CPU quota thấp.
- Memory limit thấp.
- Disk quota đầy.
- Handle/FD limit nhỏ.
- Thread/PID limit.
- Connection pool nhỏ.
- Queue capacity thấp.
- Dependency chậm.

Mục tiêu là kiểm tra hệ thống từ chối, backpressure và phục hồi đúng khi gần hoặc chạm giới hạn.

## 16. Ví dụ tổng hợp: dịch vụ xử lý upload

Một dịch vụ nhận upload, ghi tệp tạm, tạo worker để kiểm tra nội dung, lưu vào storage và ghi metadata vào database.

### 16.1. Resource cần dùng

- CPU cho checksum và xử lý nội dung.
- Memory cho buffer và parser.
- Thread/task slot cho worker.
- File descriptor cho tệp upload.
- Socket/connection đến client và storage.
- Disk quota cho temporary file.
- Database connection.

### 16.2. Các giới hạn

Giả sử service có memory limit, worker pool tối đa, connection pool hữu hạn và temporary volume có quota. Một upload lớn có thể chiếm nhiều memory/disk và giữ connection lâu.

### 16.3. Admission control

Trước khi nhận upload, service kiểm tra:

- Kích thước file tối đa.
- Số upload đồng thời.
- Disk headroom.
- Worker/queue capacity.
- Deadline và tenant quota.

Nếu không đủ capacity, service từ chối sớm hoặc trả hướng dẫn retry phù hợp thay vì nhận toàn bộ dữ liệu rồi thất bại ở cuối.

### 16.4. Streaming và backpressure

Service đọc upload theo chunk thay vì giữ toàn bộ file trong RAM. Nếu storage ghi chậm, consumer giảm tốc đọc hoặc dừng nhận thêm chunk theo protocol. Cách này giữ memory bounded.

### 16.5. Cleanup và recovery

Nếu upload bị hủy, service đóng socket/file, xóa temporary file theo ownership và trả worker/connection về pool. Nếu process crash, startup cleanup có thể dọn session temp stale sau khi xác minh không có worker còn sử dụng.

### 16.6. Observability

Theo dõi active upload, bytes đang buffer, temporary disk usage, worker queue depth, open handles, storage latency, database pool wait và upload rejection. Nhờ vậy có thể biết lỗi đến từ CPU, memory, disk, worker hay dependency.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Chỉ theo dõi RAM tổng | Bỏ sót native memory, stack hoặc quota | Theo dõi theo scope và loại memory |
| Nhầm CPU core với CPU quota | Workload bị throttled ngoài dự kiến | Đo CPU time và throttled time |
| Tạo thread cho mọi request | Thread/stack exhaustion và context switching | Bounded worker pool hoặc async model |
| Queue không giới hạn | Memory tăng và latency không kiểm soát | Bounded queue và backpressure |
| Quên đóng file/handle trên error path | FD/handle leak | Cleanup trên mọi đường thoát |
| Mở connection mới cho mỗi thao tác | Connection/port exhaustion | Reuse và pool có giới hạn |
| Pool không có acquire timeout | Worker bị giữ vô hạn | Deadline và timeout |
| Chỉ kiểm tra free disk bytes | Bỏ sót inode hoặc quota | Theo dõi bytes, inode và quota |
| Dùng temp storage cho dữ liệu lâu dài | Mất dữ liệu khi cleanup/replace instance | Dùng persistent storage phù hợp |
| Retry khi resource đã cạn | Tăng tải và làm exhaustion nặng hơn | Backoff, budget, reject hoặc shed |
| Cache không có giới hạn | Memory exhaustion | Max size, eviction và TTL |
| Pool object không reset trạng thái | Rò rỉ dữ liệu giữa request | Reset/validate trước khi reuse |
| Cleanup quá sớm | Use-after-close hoặc lỗi I/O | Ownership và lifetime rõ |
| Đặt heap bằng toàn bộ memory limit | Native/runtime overhead gây OOM | Chừa headroom cho toàn process |
| Không kiểm tra quota trong container | Chạy được trên host nhưng fail khi deploy | Test trong đúng resource limits |

## 18. Quy trình quản lý tài nguyên

1. **Liệt kê tài nguyên.** CPU, memory, thread, file, socket, storage, queue, pool và dependency.
2. **Xác định scope.** Task, process, user, container, host hay cluster?
3. **Đọc limit thực tế.** Không suy ra capacity từ cấu hình hoặc phần cứng nhìn thấy.
4. **Đặt budget.** Xác định mức tối đa cho request, tenant và service.
5. **Quản lý ownership.** Ai acquire, dùng, close và cleanup?
6. **Giới hạn concurrency.** Bounded worker, connection pool và queue.
7. **Áp dụng backpressure/admission control.** Không nhận công việc vượt capacity.
8. **Đặt deadline.** Không giữ worker, socket hoặc connection vô hạn.
9. **Theo dõi usage và trend.** Đo cả usage, limit, headroom và failure.
10. **Xử lý exhaustion có chủ đích.** Reject, defer, shed, degrade hoặc recover.
11. **Kiểm thử limit.** Mô phỏng OOM, disk full, FD exhaustion, CPU throttling và queue full.
12. **Capacity planning.** Chừa headroom cho burst, rollout và recovery.

## 19. Checklist kiểm tra trước khi triển khai

- CPU quota và affinity có đúng với workload?
- Memory limit có đủ cho heap, native memory, stack và code cache?
- Có headroom cho burst và GC/cleanup không?
- Thread pool và task queue có giới hạn?
- Task có deadline và cancellation?
- File descriptor/handle có được đóng trên mọi đường lỗi?
- Socket và connection pool có max size, acquire timeout và idle policy?
- Có nguy cơ ephemeral port hoặc connection tracking exhaustion?
- Disk bytes, inode và quota có được theo dõi?
- Temporary storage có thể bị xóa khi instance thay thế không?
- Log, cache, dump và temporary files có retention?
- Có admission control và backpressure?
- Một tenant có thể chiếm hết resource của tenant khác không?
- Có metric usage so với limit và trend?
- Có test trong container/resource limit giống production?
- Có quy trình cleanup và phục hồi khi process bị kill?

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Resource exhaustion khác resource leak thế nào?

**Trả lời:** Leak là tài nguyên không được giải phóng khi hết dùng; exhaustion là không còn đủ tài nguyên để đáp ứng yêu cầu. Leak có thể dẫn đến exhaustion, nhưng burst hoặc capacity thấp cũng gây exhaustion.

**Câu 2.** CPU time khác wall-clock time thế nào?

**Trả lời:** CPU time đo thời gian processor thực thi; wall-clock đo thời gian thực tế trôi qua, bao gồm cả thời gian chờ I/O hoặc scheduler.

**Câu 3.** Vì sao CPU quota quan trọng trong container?

**Trả lời:** Container có thể nhìn thấy nhiều CPU nhưng chỉ được cấp một phần CPU time; khi hết quota, workload bị throttled.

**Câu 4.** Vì sao process có thể OOM dù managed heap còn thấp?

**Trả lời:** Native memory, thread stack, direct buffer, code cache hoặc memory mapping cũng tiêu thụ memory của process/container.

**Câu 5.** Vì sao tăng thread count không luôn tăng throughput?

**Trả lời:** Thread tiêu thụ stack và scheduler overhead, có thể tranh CPU, lock hoặc dependency và làm contention tăng.

**Câu 6.** Thread pool cần giới hạn những gì?

**Trả lời:** Số worker, queue capacity, acquire/rejection policy, idle timeout và deadline của task.

**Câu 7.** File descriptor exhaustion có thể biểu hiện thế nào?

**Trả lời:** Process không mở được file, socket, pipe hoặc đối tượng hệ thống mới dù một số tài nguyên khác vẫn còn.

**Câu 8.** Vì sao socket pool cần acquire timeout?

**Trả lời:** Nếu pool đầy mà request chờ vô hạn, worker bị giữ và có thể tạo cascading failure.

**Câu 9.** Vì sao disk còn byte trống nhưng vẫn không tạo được file?

**Trả lời:** Filesystem có thể hết inode, quota hoặc một giới hạn metadata khác.

**Câu 10.** Backpressure có tác dụng gì?

**Trả lời:** Nó báo cho producer giảm tốc hoặc tạm dừng khi consumer không đủ capacity, giúp tránh queue tăng không giới hạn.

**Câu 11.** Admission control khác load shedding thế nào?

**Trả lời:** Admission control quyết định có nhận công việc mới hay không; load shedding chủ động từ chối/bỏ một phần tải khi hệ thống quá tải.

**Câu 12.** Vì sao không nên đặt heap bằng toàn bộ memory limit?

**Trả lời:** Process còn cần native memory, stack, runtime metadata, code cache và buffer; không chừa headroom có thể dẫn đến OOM.

**Câu 13.** Vì sao cần theo dõi resource usage cùng limit?

**Trả lời:** Một usage value không cho biết còn headroom bao nhiêu hoặc scope nào đang áp giới hạn.

**Câu 14.** Khi nào nên reject thay vì tiếp tục nhận request?

**Trả lời:** Khi không đủ capacity hoặc deadline không còn khả thi; reject sớm có kiểm soát thường an toàn hơn giữ công việc vô hạn và làm cạn hệ thống.

## 21. Tóm lược tư duy

CPU, memory, thread, file handle, socket và storage đều là tài nguyên hữu hạn. Giới hạn có thể áp dụng ở task, process, user, container, host hoặc toàn service. Vì vậy, cần biết cả usage, limit, scope và headroom thực tế. CPU quota khác số core nhìn thấy; process memory bao gồm nhiều vùng ngoài heap; thread, handle, connection, inode và queue đều có thể cạn độc lập.

Tài nguyên cần owner, lifetime và cleanup rõ ràng. Pool và cache phải có giới hạn; queue cần backpressure; request cần deadline; service cần admission control và load shedding khi không đủ capacity. Retry vô hạn hoặc nhận mọi công việc có thể biến một lỗi cục bộ thành cascading failure.

Vận hành đáng tin cậy cần theo dõi usage cùng limit, quan sát xu hướng, kiểm thử dưới điều kiện thiếu tài nguyên và chừa headroom cho burst, rollout và recovery. Khi resource exhaustion xảy ra, hãy chọn reject, defer, shed, degrade hoặc phục hồi theo contract và invariant dữ liệu. Đây là nền tảng để quản lý CPU, bộ nhớ, luồng, tệp mở, socket và dung lượng lưu trữ trong runtime của chương trình và phần mềm nói chung.
