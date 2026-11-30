# Cách ly, chia sẻ tài nguyên và ảnh hưởng của máy khách cùng hạ tầng

## 1. Vì sao cách ly và chia sẻ tài nguyên phải đi cùng nhau?

Ảo hóa cho phép nhiều máy ảo (VM), container hoặc workload cùng chạy trên một tập máy chủ vật lý. Mỗi workload có thể có hệ điều hành, tiến trình, bộ nhớ và cấu hình mạng riêng, nhưng phần cứng bên dưới thường vẫn được chia sẻ.

Thiết kế này đem lại hiệu quả sử dụng tài nguyên và khả năng mở rộng. Một máy chủ có thể chạy nhiều dịch vụ thay vì dành riêng toàn bộ CPU, RAM và thiết bị cho một ứng dụng. Tuy nhiên, việc chia sẻ tạo ra hai câu hỏi quan trọng:

- **Cách ly (isolation):** workload nào được phép nhìn thấy, truy cập hoặc tác động tới tài nguyên của workload khác?
- **Chia sẻ tài nguyên (resource sharing):** nhiều workload tranh cùng CPU, bộ nhớ, lưu trữ, mạng và thiết bị vật lý thì hệ thống phân phối năng lực như thế nào?

Một workload có thể được cách ly tốt về không gian thực thi nhưng vẫn bị chậm khi workload khác tiêu thụ CPU, I/O hoặc băng thông trên cùng hạ tầng. Ngược lại, một hệ thống có giới hạn tài nguyên chặt chẽ vẫn có thể có lỗ hổng cách ly nếu quyền truy cập kernel, hypervisor hoặc thiết bị được cấu hình sai.

Bài học này xem xét cách ly và chia sẻ từ máy chủ vật lý tới VM và container, ảnh hưởng của các máy khách cùng hạ tầng, hiện tượng noisy neighbor, đo lường tranh chấp và các cách thiết kế để bảo đảm hiệu năng lẫn an toàn.

## 2. Các lớp cách ly trong hạ tầng ảo hóa

### 2.1. Từ phần cứng tới workload

Một hạ tầng ảo hóa điển hình có thể gồm các lớp:

    Ứng dụng và tiến trình
             |
             v
    VM hoặc container
             |
             v
    Guest OS / container runtime
             |
             v
    Hypervisor / host kernel
             |
             v
    CPU, RAM, storage, NIC và thiết bị vật lý

Không phải mọi kiến trúc đều có đủ các lớp giống nhau. VM thường có guest OS riêng và được quản lý bởi hypervisor; container thường dùng chung kernel của host và được cô lập bằng các cơ chế của hệ điều hành.

### 2.2. Cách ly ở cấp máy ảo

Hypervisor cung cấp cho mỗi VM một tập tài nguyên ảo như vCPU, RAM, thiết bị lưu trữ và card mạng ảo. Guest OS hoạt động như thể đang chạy trên một máy riêng.

Hypervisor kiểm soát việc VM truy cập CPU, memory mapping và thiết bị. Bộ nhớ của một VM được ánh xạ vào vùng vật lý do host quản lý; VM này không được phép tùy ý đọc RAM của VM khác nếu cơ chế cách ly hoạt động đúng.

VM có ranh giới cách ly tương đối mạnh vì mỗi VM có kernel guest riêng. Tuy vậy, các VM vẫn chia sẻ hypervisor, CPU, RAM vật lý, storage controller, network interface và có thể cả firmware/thiết bị. Lỗi hypervisor, cấu hình passthrough sai hoặc lỗ hổng ở đường xử lý thiết bị vẫn có thể ảnh hưởng nhiều VM.

### 2.3. Cách ly ở cấp container

Container thường là một nhóm tiến trình chạy trên cùng kernel với host. Linux dùng nhiều cơ chế để tạo môi trường riêng:

- **Namespaces:** tạo góc nhìn riêng về process ID, network, mount, user, IPC và một số tài nguyên khác.
- **Control groups (cgroups):** theo dõi, giới hạn và phân phối mức sử dụng CPU, memory, I/O cùng một số tài nguyên.
- **Capabilities:** chia nhỏ quyền quản trị của tiến trình.
- **Seccomp:** giới hạn các system call mà tiến trình được phép gọi.
- **SELinux/AppArmor:** áp dụng chính sách kiểm soát truy cập bổ sung.

Namespace chủ yếu giới hạn những gì tiến trình nhìn thấy; cgroups điều khiển mức sử dụng tài nguyên. Hai nhóm cơ chế bổ sung cho nhau nhưng không tự động tạo ra ranh giới bảo mật tương đương VM trong mọi cấu hình.

Container dùng chung kernel nên lỗi kernel hoặc quyền quá rộng có thể ảnh hưởng các container khác và host. Cần chạy với quyền tối thiểu, giới hạn capabilities, dùng profile bảo mật và cập nhật kernel/runtime.

### 2.4. Cách ly không đồng nghĩa với hiệu năng độc lập

Một VM có RAM được cấp phát riêng vẫn có thể chậm vì CPU vật lý đang bận. Container có memory limit riêng vẫn có thể chịu I/O latency cao do container khác làm đầy hàng đợi storage.

Cần tách biệt:

- **Isolation boundary:** ranh giới truy cập và quyền tác động.
- **Resource limit:** giới hạn mức sử dụng tối đa hoặc mức ưu tiên.
- **Reservation/guarantee:** tài nguyên được giữ hoặc bảo đảm trong điều kiện xác định.
- **Performance isolation:** mức độ workload ít bị ảnh hưởng bởi tranh chấp của workload khác.

Không nên mặc định có một loại isolation thì ba loại còn lại tự động được bảo đảm.

## 3. Các tài nguyên được chia sẻ

### 3.1. CPU

Nhiều VM có vCPU và nhiều container có thể cùng được lập lịch trên các CPU logic của host. Khi tổng nhu cầu vượt năng lực CPU vật lý, workload phải chờ tới lượt chạy.

### 3.2. Bộ nhớ

VM có bộ nhớ guest được cấu hình, nhưng host vẫn phải cấp phát RAM vật lý. Container thường dùng chung memory pool của host và chịu các giới hạn cgroup. Cache, page table, kernel memory và bộ đệm I/O cũng tiêu thụ RAM.

### 3.3. Lưu trữ

Nhiều VM có thể dùng chung một storage array, SAN, NAS, NVMe pool hoặc thiết bị vật lý. Chúng có thể tranh IOPS, throughput, controller cache, queue depth và thời gian hoàn tất flush.

### 3.4. Mạng

Các workload có thể chia sẻ NIC vật lý, virtual switch, uplink, router, firewall và băng thông đường truyền. Một workload gửi nhiều packet hoặc burst lớn có thể làm tăng queueing latency cho workload khác.

### 3.5. Cache và thiết bị khác

Các workload còn có thể chia sẻ CPU cache, memory bandwidth, memory controller, PCIe link, GPU, accelerator, thiết bị mã hóa và các bộ đệm trong hypervisor. Những tài nguyên này đôi khi không được phản ánh đầy đủ trong các quota CPU/RAM thông thường.

| Tài nguyên | Điểm tranh chấp phổ biến | Dấu hiệu ảnh hưởng |
|---|---|---|
| CPU | Run queue, vCPU scheduling, CPU quota | Latency tăng, throttling, steal/ready time |
| RAM | Memory pressure, reclaim, swap, NUMA | Major fault, swap-in/out, OOM |
| Storage | IOPS, bandwidth, queue depth, flush | I/O latency, timeout, throughput giảm |
| Network | NIC queue, bandwidth, packet rate | Drop, retransmission, latency tăng |
| Cache/memory bus | Cache miss, bandwidth contention | CPI tăng, throughput giảm dù CPU chưa đạt 100% |
| GPU/accelerator | Compute queue, VRAM, device context | Job chờ, utilization và latency dao động |

## 4. CPU sharing và lập lịch vCPU

### 4.1. vCPU và pCPU

Một VM được cấu hình một hoặc nhiều **vCPU**. vCPU là CPU logic mà guest OS nhìn thấy; nó cần được hypervisor lập lịch lên một CPU logic vật lý (pCPU hoặc hardware thread) để thực sự chạy.

Nhiều vCPU có thể được cấu hình nhiều hơn số CPU logic vật lý. Đây là **CPU overcommit**. Overcommit có thể tăng mức sử dụng trung bình khi nhiều VM không hoạt động cùng lúc, nhưng nếu nhiều VM cùng cần CPU, chúng phải chờ.

Ví dụ: host có 16 CPU logic nhưng tổng cộng cấp 32 vCPU cho các VM. Tỷ lệ 2:1 không tự động gây vấn đề; ảnh hưởng phụ thuộc mức đồng thời và nhu cầu CPU thực tế. Một host có tỷ lệ thấp vẫn có thể quá tải nếu workload liên tục bão hòa CPU.

### 4.2. Scheduler phân phối CPU

Hypervisor hoặc host scheduler quyết định vCPU/tiến trình nào được chạy, trong bao lâu và trên CPU logic nào. Chính sách có thể xét:

- CPU shares/weight hoặc priority.
- CPU reservation.
- CPU limit/quota.
- Affinity và pinning.
- NUMA locality.
- SMT/hyper-threading topology.
- Tình trạng CPU ready và mức tải tổng thể.

Một VM có nhiều vCPU hơn nhu cầu không nhất thiết nhanh hơn. Nó còn có thể làm scheduler khó tìm đủ CPU đồng thời cho workload cần chạy song song, tùy kiến trúc và chính sách lập lịch.

### 4.3. Shares, reservation và limit

Ba khái niệm cần phân biệt:

- **Shares/weight:** mức ưu tiên tương đối khi nhiều workload cùng tranh tài nguyên.
- **Reservation:** lượng tài nguyên được giữ trước hoặc được bảo đảm theo điều kiện của nền tảng.
- **Limit/quota:** mức sử dụng tối đa mà workload không được vượt trong một khoảng hoặc theo chính sách.

Shares không phải lượng CPU cố định. Khi host rảnh, workload có thể dùng nhiều hơn tỷ lệ shares tương đối. Limit có thể khiến workload bị throttling dù host còn tài nguyên nếu limit được cấu hình thấp.

### 4.4. CPU quota và throttling trong container

Cgroups có thể giới hạn thời gian CPU mà một nhóm tiến trình được sử dụng trong một chu kỳ. Khi tiêu thụ hết quota trước khi chu kỳ mới bắt đầu, tiến trình bị throttled cho tới khi có quota tiếp theo.

Ví dụ minh họa trên Linux cgroup v2:

~~~text
cpu.max = 50000 100000
~~~

Hai số biểu thị quota 50.000 microsecond trong period 100.000 microsecond, tương đương tối đa khoảng 0,5 CPU trong dài hạn. Một tiến trình có thể chạy nhanh trên nhiều CPU trong một đoạn ngắn rồi bị throttled khi hết quota.

CPU throttling có thể làm p95/p99 latency tăng dù host vẫn còn CPU rảnh. Cần kiểm tra cả CPU usage, throttled time và quota cấu hình.

### 4.5. CPU steal time và CPU ready

Trong guest Linux, **steal time** thể hiện khoảng thời gian vCPU đáng lẽ có thể chạy nhưng hypervisor đã dùng CPU vật lý cho công việc khác. Một số hypervisor còn cung cấp metric **CPU ready time** để đo thời gian vCPU sẵn sàng chạy nhưng chưa được schedule.

Hai chỉ số có tên và cách thu thập khác nhau theo nền tảng. Khi CPU usage trong guest không cao nhưng ứng dụng vẫn chậm, steal/ready time có thể giúp phát hiện tranh chấp ở host.

### 4.6. SMT và tranh chấp tài nguyên CPU

SMT (Simultaneous Multithreading) cho phép một core vật lý chạy nhiều hardware thread. Hai hardware thread cùng core chia sẻ một số tài nguyên như execution unit, cache và bandwidth.

Vì vậy, hai workload chạy trên hai logical CPU không nhất thiết có năng lực tương đương hai core vật lý độc lập. Workload nặng cùng một loại execution resource có thể làm nhau chậm hơn.

## 5. Chia sẻ bộ nhớ và memory overcommit

### 5.1. RAM được cấp cho VM

Một VM có thể được cấu hình một dung lượng RAM nhất định. Tuy nhiên, host cần có RAM vật lý để hỗ trợ các VM đang hoạt động, cùng với memory của hypervisor, kernel, cache và tiến trình quản trị.

Một số nền tảng cho phép **memory overcommit**: tổng RAM cấu hình cho VM lớn hơn RAM vật lý, dựa trên giả định rằng các VM không đồng thời dùng hết mức đã khai báo. Khi nhiều VM cùng tăng working set, host phải reclaim hoặc tìm cách giải phóng bộ nhớ.

### 5.2. Ballooning

Một balloon driver chạy trong guest có thể được hypervisor yêu cầu lấy bớt memory từ guest. Guest OS xem các page đó như memory đang được sử dụng bởi balloon driver, nhờ vậy hypervisor có thể thu hồi các page vật lý phía host.

Ballooning có thể ít gây hại hơn host swap trong một số workload vì guest OS tự chọn page để reclaim theo chính sách của nó. Tuy nhiên, nếu guest đã chịu memory pressure, ballooning vẫn có thể làm ứng dụng tăng page fault hoặc swap.

### 5.3. Hypervisor swapping

Nếu host thiếu RAM, hypervisor có thể swap một phần memory của VM ra storage. Khi guest cần truy cập page đã bị swap, hệ thống phải đọc page đó trở lại. Điều này tạo thêm I/O và có thể làm latency tăng mạnh.

Host swapping khác với swap bên trong guest:

- Guest swap: guest OS chuyển page của ứng dụng ra swap space mà guest quản lý.
- Hypervisor/host swap: lớp host chuyển page backing của VM ra storage của host.

Nếu cả hai lớp cùng swap, một lần truy cập có thể chịu nhiều tầng paging và I/O.

### 5.4. Page sharing và deduplication

Một số nền tảng có thể chia sẻ các page giống hệt nhau giữa nhiều VM để tiết kiệm RAM. Cơ chế deduplication thường cần kiểm tra page giống nhau và áp dụng copy-on-write khi một VM thay đổi nội dung.

Chia sẻ page giữa các tenant có thể tạo rủi ro side-channel hoặc làm lộ thông tin về việc hai workload có dữ liệu giống nhau. Vì lý do bảo mật, nhiều nền tảng giới hạn hoặc tắt một số hình thức cross-tenant page sharing.

### 5.5. Memory limit và OOM trong container

Cgroups có thể giới hạn memory một nhóm tiến trình được dùng. Khi vượt giới hạn, kernel có thể reclaim page, từ chối allocation hoặc kích hoạt OOM killer để kết thúc một hay nhiều tiến trình trong cgroup.

Trên cgroup v2, các khái niệm như `memory.high` và `memory.max` có semantics khác nhau: `memory.high` tạo áp lực/reclaim khi vượt ngưỡng, còn `memory.max` là giới hạn cứng hơn và có thể dẫn tới OOM trong cgroup nếu không reclaim đủ.

Đặt memory limit quá thấp có thể làm ứng dụng bị OOM dù host vẫn còn RAM. Đặt quá cao mà không có capacity planning có thể khiến nhiều container cùng tranh memory của host.

### 5.6. NUMA locality

Máy chủ nhiều socket thường có kiến trúc NUMA (Non-Uniform Memory Access): mỗi CPU socket có memory controller và vùng RAM local; truy cập RAM của node khác có thể có latency cao hơn hoặc tiêu tốn interconnect bandwidth.

Nếu VM hoặc container được lập lịch trên CPU của một NUMA node nhưng memory lại nằm ở node khác, workload có thể chịu remote memory access. CPU pinning, memory binding và NUMA-aware placement có thể cải thiện locality, nhưng cấu hình cứng quá mức cũng làm giảm khả năng scheduler cân bằng tải.

## 6. Storage sharing và I/O contention

### 6.1. Nhiều workload dùng chung storage

VM và container có thể cùng dùng một pool lưu trữ. Các thao tác đọc/ghi cạnh tranh:

- IOPS (số thao tác I/O mỗi giây).
- Throughput (byte mỗi giây).
- Queue depth.
- Controller cache.
- Storage network bandwidth.
- Latency của flush/fsync.
- Metadata và filesystem lock.

Một workload batch scan hoặc backup có thể tạo I/O lớn, làm transaction nhỏ của workload khác bị tăng latency.

### 6.2. IOPS và throughput không giống nhau

IOPS quan trọng với workload có nhiều I/O nhỏ, ví dụ database random read/write. Throughput quan trọng với workload truyền các block lớn, ví dụ backup hoặc media processing.

Một storage pool có thể còn throughput nhưng đã đạt giới hạn IOPS, hoặc ngược lại. Chỉ xem MB/s không đủ để đánh giá khả năng đáp ứng.

### 6.3. Queueing và tail latency

Khi nhiều workload gửi I/O tới cùng thiết bị, request phải chờ trong queue. Thời gian chờ có thể tăng nhanh khi utilization tiến gần khả năng tối đa của thiết bị.

Độ trễ trung bình có thể trông chấp nhận được trong khi p99 latency đã tăng đáng kể. Với database, một vài lần fsync chậm cũng có thể kéo dài commit latency và ảnh hưởng request phía trên.

### 6.4. QoS và giới hạn I/O

Nền tảng có thể giới hạn IOPS hoặc bandwidth theo VM, volume, cgroup hoặc storage class. QoS giúp một workload không chiếm toàn bộ năng lực storage, nhưng limit quá thấp cũng làm ứng dụng không đạt SLA.

Nên đo theo từng volume/workload, không chỉ tổng storage array. Nếu nhiều volume cùng nằm trên một backend, giới hạn riêng từng volume vẫn có thể cộng dồn vượt năng lực vật lý.

## 7. Network sharing và contention

### 7.1. Đường đi của packet

Packet từ một VM/container có thể đi qua virtual NIC, virtual switch, host network stack, physical NIC, switch vật lý, router hoặc firewall. Mỗi tầng có queue, processing budget và giới hạn băng thông riêng.

Một workload tạo nhiều packet nhỏ có thể làm CPU network stack bận dù tổng bandwidth chưa cao. Một workload truyền bulk data có thể chiếm uplink và làm packet latency-sensitive bị xếp hàng.

### 7.2. Bandwidth và packet rate

Hai metric quan trọng:

- **Bandwidth:** lượng byte truyền trong một đơn vị thời gian.
- **Packet rate:** số packet mỗi giây.

NIC có thể đạt giới hạn packet processing trước khi đạt giới hạn bit rate, nhất là với packet nhỏ. Do đó, cần theo dõi cả byte/s, packet/s, drop và queue.

### 7.3. Network QoS

QoS có thể dùng traffic shaping, policing, priority queue hoặc bandwidth reservation để phân phối năng lực uplink. Cấu hình QoS phải thống nhất giữa virtual switch và network vật lý; chỉ đặt limit ở một tầng không bảo đảm toàn tuyến.

### 7.4. SR-IOV và passthrough

SR-IOV cho phép một thiết bị vật lý cung cấp nhiều virtual function để VM truy cập gần trực tiếp phần cứng hơn, giảm một phần overhead của virtual switch. Device passthrough cũng có thể cải thiện hiệu năng cho workload chuyên biệt.

Đánh đổi gồm khả năng di chuyển VM, visibility, filtering, QoS và quản trị tập trung. Không phải mọi chính sách mạng ảo đều được áp dụng giống nhau trên đường SR-IOV/passthrough; cần xác minh khả năng của NIC, hypervisor và switch.

## 8. Noisy neighbor: máy khách gây ảnh hưởng lẫn nhau

### 8.1. Khái niệm

**Noisy neighbor** là hiện tượng một workload dùng nhiều tài nguyên hoặc tạo tải đột biến khiến workload khác cùng chia sẻ hạ tầng bị giảm hiệu năng.

Ví dụ:

- VM A chạy batch job dùng hết CPU, làm VM B tăng CPU ready time.
- Container A ghi log lớn, làm storage queue tăng và database container B bị chậm fsync.
- VM C truyền backup qua uplink, làm dịch vụ realtime D tăng packet latency.
- Workload E tạo memory pressure khiến host reclaim page hoặc swap memory của VM F.

Noisy neighbor không nhất thiết là hành vi độc hại. Nó có thể là một workload hợp lệ nhưng không được giới hạn, dự báo hoặc bố trí tài nguyên phù hợp.

### 8.2. Vì sao ảnh hưởng lan truyền?

Tài nguyên thường phụ thuộc nhau. Một workload làm tăng I/O latency có thể khiến thread của workload khác chờ I/O lâu hơn, giữ connection hoặc lock lâu hơn, làm queue ứng dụng tăng. Khi queue tăng, số request đồng thời và memory sử dụng cũng tăng.

Chuỗi tác động có thể là:

    Storage contention
          |
          v
    Database I/O latency tăng
          |
          v
    Transaction và connection giữ lâu
          |
          v
    Application queue tăng
          |
          v
    Memory/CPU pressure tăng
          |
          v
    End-to-end latency và error rate tăng

Một điểm nghẽn nhỏ ở tầng hạ tầng có thể trở thành sự cố dịch vụ ở tầng ứng dụng nếu hệ thống không có backpressure và giới hạn concurrency.

### 8.3. Phân biệt noisy neighbor và ứng dụng tự quá tải

Nếu một dịch vụ chậm, chưa thể kết luận ngay có noisy neighbor. Nguyên nhân có thể là:

- Workload tự tăng request rate.
- Query hoặc thuật toán kém hiệu quả.
- Thiếu index hoặc cache miss.
- Resource limit của chính workload quá thấp.
- Host hoặc storage dùng chung đang tranh chấp.
- Network path hoặc dependency bên ngoài bị chậm.

Cần đối chiếu metric ở cả guest/container và host/hypervisor để phân biệt.

## 9. Isolation và bảo mật đa thuê (multi-tenancy)

### 9.1. Ranh giới giữa các tenant

Trong hạ tầng multi-tenant, nhiều khách hàng hoặc nhóm ứng dụng cùng dùng một cluster hoặc máy chủ. Cách ly cần bao phủ:

- Process và namespace.
- Memory mapping và page ownership.
- File, volume và thiết bị.
- Network namespace, routing và policy.
- Identity, secret và credential.
- API quản trị hypervisor/orchestrator.
- Quyền truy cập log, snapshot và backup.

Một lỗi cấp quyền hoặc mount volume sai có thể làm tenant nhìn thấy dữ liệu của tenant khác ngay cả khi CPU/RAM được giới hạn tốt.

### 9.2. VM và container có ranh giới khác nhau

VM có guest kernel riêng, nhưng vẫn phụ thuộc hypervisor và thiết bị ảo. Container dùng chung host kernel nên bề mặt tấn công qua system call và kernel interface khác.

Container không phải sandbox hoàn chỉnh chỉ vì có filesystem riêng hoặc PID namespace riêng. Mức bảo vệ phụ thuộc cấu hình user namespace, capabilities, seccomp, LSM, runtime, kernel và các cơ chế sandbox bổ sung.

### 9.3. Side-channel qua tài nguyên dùng chung

Một số tài nguyên chia sẻ có thể tạo kênh rò rỉ gián tiếp. Ví dụ, cache timing hoặc contention trên memory subsystem có thể tiết lộ thông tin về hoạt động của workload khác trong những điều kiện nhất định.

Các lớp giảm thiểu có thể gồm:

- Cập nhật CPU microcode, firmware, hypervisor và kernel.
- Dùng cơ chế mitigation do nhà cung cấp nền tảng khuyến nghị.
- Hạn chế co-location của workload có mức nhạy cảm cao.
- Phân vùng hoặc vô hiệu hóa một số tính năng chia sẻ khi phù hợp.
- Dùng dedicated host hoặc dedicated accelerator cho workload cần ranh giới mạnh hơn.

Không phải mọi workload đều chịu cùng rủi ro. Cần đánh giá threat model, CPU generation, hypervisor và mức nhạy cảm dữ liệu.

### 9.4. Thiết bị passthrough và DMA

Thiết bị có thể dùng DMA để truy cập RAM mà không cần CPU copy từng byte. IOMMU giúp giới hạn vùng memory mà thiết bị được phép DMA tới.

Khi passthrough thiết bị cho VM, cần cấu hình IOMMU và device assignment đúng. Một thiết bị hoặc nhóm thiết bị bị cô lập không đúng có thể làm suy yếu ranh giới giữa guest và host.

## 10. Overcommit, oversubscription và capacity planning

### 10.1. Overcommit là một quyết định có điều kiện

Overcommit nghĩa là tổng tài nguyên logic được hứa/cấp cấu hình lớn hơn tài nguyên vật lý hiện có. Nó có thể hợp lý nếu peak demand của các workload không trùng nhau. Nhưng nếu nhiều workload cùng đạt peak, hệ thống có thể thiếu tài nguyên.

Không có một tỷ lệ overcommit an toàn áp dụng cho mọi cluster. CPU, memory, storage và network có hành vi khác nhau; cần đo phân bố tải, peak, burst và yêu cầu latency.

### 10.2. Capacity headroom

Không nên lập kế hoạch ở mức sử dụng trung bình 100%. Hệ thống cần headroom cho:

- Burst workload.
- Background job và checkpoint.
- Failover khi node khác hỏng.
- Rolling upgrade và bảo trì.
- Rebalance hoặc reschedule workload.
- Tăng trưởng dữ liệu và traffic.

Một cluster có thể đủ tài nguyên trong trạng thái bình thường nhưng không đủ khi mất một host và phải dồn workload sang các host còn lại. Capacity planning cần xét failure scenario như N+1 hoặc mức dự phòng được yêu cầu.

### 10.3. Admission control

Admission control quyết định có cho workload mới vào cluster hay không dựa trên reservation, limit, headroom và policy. Nếu chỉ dựa vào số lượng VM hoặc tổng CPU đã khai báo, hệ thống có thể nhận quá nhiều workload dù physical capacity không đủ.

Cần kết hợp:

- Peak và percentile utilization.
- CPU ready/steal và throttling.
- Memory working set, reclaim và OOM.
- Storage IOPS/latency.
- Network bandwidth/packet rate.
- Dự phòng khi failover.
- SLA của từng workload.

### 10.4. Fairness và noisy neighbor protection

Fairness không nhất thiết là chia đều tài nguyên cho mọi workload. Một dịch vụ quan trọng có thể cần reservation hoặc priority cao hơn. Tuy nhiên, cần tránh để một tenant có thể chiếm tài nguyên không giới hạn.

Các biện pháp gồm quotas, weights, per-tenant limits, rate limiting, queue limits, admission control và phân lớp workload theo SLA.

## 11. Placement, affinity và NUMA-aware scheduling

### 11.1. Đặt workload trên host

Scheduler có thể chọn host dựa trên CPU, RAM, storage, network, NUMA topology, thiết bị và failure domain. Hai VM cùng workload nhạy latency có thể cần được đặt trên host khác nhau để tránh cùng chịu một sự cố hoặc tranh chấp.

### 11.2. Affinity và anti-affinity

- **Affinity:** ưu tiên đặt các workload gần nhau hoặc trên cùng host/zone để giảm latency hay tận dụng cache/data locality.
- **Anti-affinity:** yêu cầu hoặc ưu tiên đặt workload tách nhau để giảm tranh chấp hoặc tăng khả năng chịu lỗi.

Anti-affinity có thể giúp hai replica của một dịch vụ không cùng nằm trên một host. Nhưng nếu cluster thiếu host, policy cứng có thể làm workload không được schedule.

### 11.3. NUMA placement

Workload cần memory bandwidth cao có thể hưởng lợi khi vCPU và memory được đặt cùng NUMA node. Một VM có nhiều vCPU vượt quá một NUMA node có thể truy cập memory remote thường xuyên.

Cần quan sát NUMA locality và memory bandwidth trước khi pin CPU hoặc ép memory binding. Pinning sai có thể làm scheduler mất khả năng cân bằng và khiến một node quá tải trong khi node khác rảnh.

### 11.4. Failure domain

Placement cần xét các failure domain như:

- Process hoặc container runtime.
- VM/hypervisor host.
- Rack và nguồn điện.
- Top-of-rack switch.
- Storage array hoặc storage zone.
- Availability zone hoặc region.

Hai replica khác VM nhưng cùng host không bảo vệ được lỗi host. Hai replica khác host nhưng cùng storage array có thể vẫn bị ảnh hưởng khi array gặp sự cố.

## 12. Resource controls trong container orchestration

### 12.1. Requests và limits

Trong Kubernetes, resource requests và limits có vai trò khác nhau:

- **Request:** lượng tài nguyên scheduler dùng để quyết định đặt Pod trên node.
- **Limit:** mức tối đa runtime/kernel áp dụng cho container với tài nguyên hỗ trợ giới hạn.

CPU limit thường được thực thi bằng quota/throttling. Memory limit thường là giới hạn cứng; vượt mức có thể khiến tiến trình bị OOM-kill. Memory request ảnh hưởng scheduling nhưng không tự bảo đảm container luôn nhận đúng lượng RAM đó trong mọi tình huống.

### 12.2. QoS class

Kubernetes phân loại Pod theo cấu hình requests/limits, chẳng hạn Guaranteed, Burstable và BestEffort. QoS class ảnh hưởng thứ tự ưu tiên trong một số tình huống node thiếu tài nguyên, đặc biệt khi lựa chọn Pod để eviction.

QoS class không thay thế capacity planning và không bảo đảm latency tuyệt đối. Pod Guaranteed vẫn có thể chậm do CPU contention, storage hoặc network dùng chung.

### 12.3. Ephemeral storage và tài nguyên phụ

Container còn có thể tiêu thụ ephemeral storage qua writable layer, logs và emptyDir. Nếu không giới hạn/giám sát, log hoặc file tạm có thể làm node hết disk, ảnh hưởng Pod khác.

Các tài nguyên như PID count, file descriptor, conntrack table, GPU và local cache cũng có thể trở thành điểm tranh chấp. Không chỉ CPU và RAM mới cần quota.

## 13. Đo lường tranh chấp ở từng lớp

### 13.1. CPU

Theo dõi:

- Host CPU utilization theo core/socket.
- Guest CPU usage.
- CPU steal time hoặc hypervisor CPU ready.
- Run queue và scheduler latency.
- Cgroup throttled time/periods.
- Context switch và CPU pressure.
- CPU frequency, thermal throttling và SMT contention nếu có.

CPU usage thấp trong guest không đủ chứng minh host còn CPU. Guest có thể đang chờ được hypervisor schedule.

### 13.2. Memory

Theo dõi:

- Working set và resident memory.
- Host free/available memory.
- Ballooning và hypervisor swap.
- Guest swap-in/swap-out.
- Major page fault.
- Cgroup memory current/high/max events.
- OOM kill và memory pressure.
- NUMA local/remote memory access.

Metric memory “đã cấp phát” không luôn bằng memory đang hoạt động. Cần phân biệt reserved, committed, resident, cached và reclaimable.

### 13.3. Storage

Theo dõi:

- IOPS và throughput theo volume.
- Read/write latency, đặc biệt p95/p99.
- Queue depth và outstanding I/O.
- fsync/flush latency.
- Host datastore latency và guest device latency.
- Disk utilization, cache hit và backend saturation.

Nếu guest thấy I/O chậm, cần so sánh thời gian trong guest với metric storage backend để xác định độ trễ nằm ở filesystem, virtual controller, host queue hay storage array.

### 13.4. Network

Theo dõi:

- Bandwidth và packet rate.
- Queue length, drop và error.
- Retransmission, RTT và packet loss.
- NIC/virtual switch utilization.
- CPU softirq/network processing.
- Per-tenant traffic và QoS counters.

Một đường truyền có thể chưa đạt bandwidth tối đa nhưng vẫn có packet drop hoặc latency cao do packet rate, queue hoặc CPU xử lý mạng.

### 13.5. Correlation giữa host và guest

Khi điều tra noisy neighbor, cần đồng bộ timestamp và đối chiếu:

1. Metric ứng dụng: request rate, p95/p99 latency, error rate.
2. Metric guest/container: CPU, memory, I/O và network.
3. Metric host/hypervisor: CPU ready, memory reclaim, datastore và uplink.
4. Metric workload cùng host: workload nào tăng tải cùng thời điểm.
5. Event vận hành: deploy, backup, migration, checkpoint hoặc batch job.

Không nên kết luận từ một dashboard riêng lẻ. Correlation theo thời gian và host placement giúp tìm nguồn tranh chấp.

## 14. Quy trình điều tra noisy neighbor

Một quy trình thực tế:

1. Xác định thời điểm và phạm vi dịch vụ bị chậm.
2. Đối chiếu request rate với latency để biết tải tăng hay năng lực giảm.
3. Kiểm tra guest/container có chạm CPU quota, memory limit hoặc I/O limit không.
4. Kiểm tra host/hypervisor có CPU ready, memory reclaim, swap hoặc queue cao không.
5. Liệt kê workload cùng host, cùng datastore và cùng uplink.
6. Tìm workload có burst hoặc thay đổi tải trùng thời điểm.
7. Dùng benchmark/trace có kiểm soát để xác định resource bottleneck.
8. Thử giảm concurrency, áp QoS, chuyển workload hoặc tăng capacity.
9. Đo lại p95/p99 và mức sử dụng của cả workload bị ảnh hưởng lẫn workload gây tranh chấp.
10. Ghi nhận ngưỡng cảnh báo và policy để tránh tái diễn.

Nếu không có metric theo host hoặc theo tenant, có thể khó xác định workload gây ảnh hưởng. Cần bổ sung telemetry trước khi thay đổi hàng loạt cấu hình.

## 15. Các biện pháp giảm tác động giữa workload

### 15.1. Giới hạn và ưu tiên

- Đặt CPU/memory/I/O/network quota theo nhu cầu và SLA.
- Dùng shares/weights để ưu tiên workload quan trọng khi tranh chấp.
- Đặt reservation cho dịch vụ cần bảo đảm năng lực.
- Giới hạn burst hoặc concurrency của batch job.
- Dùng admission control để ngăn cluster nhận quá nhiều workload.

### 15.2. Tách workload theo đặc tính

- Tách batch và latency-sensitive workload.
- Tách database storage khỏi volume của backup hoặc log bulk.
- Dùng node pool riêng cho workload CPU-intensive hoặc memory-intensive.
- Đặt tenant nhạy cảm lên dedicated host khi threat model yêu cầu.
- Dùng replica chuyên cho báo cáo để không ảnh hưởng replica HA.

### 15.3. Giảm contention bên trong ứng dụng

- Dùng backpressure khi queue tăng.
- Giới hạn thread pool và connection pool.
- Batch I/O hợp lý.
- Cache dữ liệu nóng.
- Tránh tạo burst không cần thiết.
- Tối ưu query, index và memory allocation.
- Dùng timeout và retry có backoff để không khuếch đại sự cố.

### 15.4. Mở rộng năng lực

Nếu workload thực sự vượt năng lực vật lý, quota không thể tạo thêm CPU, RAM, IOPS hay bandwidth. Cần scale out, scale up, thêm storage/network capacity hoặc giảm tải. Sau mở rộng vẫn phải kiểm tra bottleneck mới có thể chuyển sang tầng khác.

## 16. Tình huống thực tế: database VM bị ảnh hưởng bởi batch job

Một database VM có latency commit tăng từ 8 ms lên 120 ms vào đầu mỗi giờ. CPU guest chỉ khoảng 45%, RAM còn trống và query plan không thay đổi.

Điều tra cho thấy một VM khác cùng datastore chạy batch export vào đúng thời điểm đó. Datastore có queue depth và write latency tăng mạnh; fsync của database phải chờ storage hoàn tất request trước đó.

Các bước xử lý:

1. Đối chiếu thời gian commit latency với datastore latency.
2. Xác định batch export là workload cùng storage pool.
3. Chuyển export sang cửa sổ thời gian ít tải hoặc volume riêng.
4. Áp QoS IOPS/throughput cho batch workload.
5. Giữ headroom cho database log flush.
6. Đo lại p95/p99 commit latency và export throughput.

Tình huống này cho thấy CPU/RAM guest chưa chắc phản ánh bottleneck. Workload có thể bị ảnh hưởng bởi storage dùng chung dù tài nguyên bên trong VM còn dư.

## 17. Những nhầm lẫn thường gặp

**“Mỗi VM có RAM riêng nên không ảnh hưởng nhau.”** Không. VM vẫn chia sẻ CPU, storage, network, memory controller và host capacity; memory overcommit còn có thể tạo reclaim/swap.

**“Container có filesystem riêng là sandbox bảo mật hoàn chỉnh.”** Không. Container dùng chung kernel host; cần namespaces, cgroups, capabilities, seccomp, LSM và cấu hình runtime phù hợp.

**“CPU overcommit 2:1 luôn an toàn.”** Không. Tác động phụ thuộc mức đồng thời và peak demand, không chỉ tỷ lệ vCPU/pCPU.

**“CPU usage thấp trong guest nghĩa host còn rảnh.”** Không. Guest có thể chờ hypervisor schedule; cần xem steal/ready time.

**“Memory limit là lượng RAM luôn được bảo đảm.”** Không. Limit là giới hạn trên; request/reservation mới liên quan tới scheduling hoặc guarantee theo nền tảng.

**“Tăng số vCPU luôn làm VM nhanh hơn.”** Không. Nhiều vCPU có thể làm tăng scheduling complexity và contention nếu host không đủ năng lực.

**“Thêm replica sẽ loại bỏ noisy neighbor.”** Không. Replica vẫn dùng chung storage, network hoặc host nếu placement không tách failure domain.

**“QoS ở virtual switch bảo đảm toàn tuyến mạng.”** Không. Uplink, switch vật lý và router vẫn có thể là bottleneck.

**“Noisy neighbor luôn là hành vi độc hại.”** Không. Batch job, backup hoặc workload burst hợp lệ cũng có thể gây tranh chấp.

**“Chỉ cần tăng quota là giải quyết được.”** Không. Quota cao hơn có thể làm workload khác thiếu tài nguyên; nếu tổng nhu cầu vượt capacity thì cần tăng năng lực hoặc điều chỉnh tải.

## 18. Nguyên tắc thiết kế hạ tầng cách ly và chia sẻ

Khi triển khai nhiều workload trên cùng hạ tầng:

1. Xác định threat model và ranh giới cách ly cần có.
2. Chọn VM, container hoặc sandbox theo mức tin cậy và yêu cầu bảo mật.
3. Cấp quyền tối thiểu cho process, volume, device và network.
4. Xác định request, limit, reservation và priority cho từng tài nguyên.
5. Đo peak demand và tương quan tải giữa các workload trước khi overcommit.
6. Duy trì headroom cho burst, bảo trì và failover.
7. Dùng placement/anti-affinity theo SLA và failure domain.
8. Theo dõi CPU ready/steal, memory reclaim, storage latency và network queue.
9. Tách workload noisy hoặc latency-sensitive khi cần.
10. Dùng backpressure, queue limit và retry có giới hạn trong ứng dụng.
11. Kiểm thử khi một host hoặc storage/network path bị mất.
12. Rà soát side-channel, hypervisor/runtime update và quyền truy cập quản trị.

Cách ly tốt giới hạn phạm vi tác động; resource control phân phối năng lực; telemetry giúp nhận ra khi các giới hạn đó chưa đủ. Ba yếu tố cần được thiết kế cùng nhau.

## 19. Kết nối với nền tảng hệ thống máy tính

Cách ly và chia sẻ tài nguyên kết nối trực tiếp với các lớp nền tảng:

- **CPU và lập lịch:** vCPU, pCPU, scheduler, SMT, quota và steal time quyết định thời gian thực thi.
- **Bộ nhớ:** page mapping, ballooning, swap, cgroups và NUMA quyết định workload có thể giữ và truy cập RAM như thế nào.
- **Lưu trữ:** queue, IOPS, flush và QoS quyết định latency của thao tác đọc/ghi.
- **Mạng:** virtual switch, NIC queue, packet rate và shaping ảnh hưởng đường truyền giữa workload.
- **Hệ điều hành:** namespaces, cgroups, capabilities và LSM tạo ranh giới tiến trình và tài nguyên.
- **Ảo hóa:** hypervisor, device emulation, passthrough và VM scheduling kết nối phần cứng với máy khách.
- **Bảo mật:** multi-tenancy, side-channel, IOMMU và least privilege bảo vệ tenant.
- **Độ tin cậy và hiệu năng:** capacity planning, monitoring, admission control và failover quyết định hệ thống giữ SLA khi tải thay đổi hoặc thành phần gặp lỗi.

Khi một VM hoặc container chậm trên hạ tầng dùng chung, hãy lần theo cả ranh giới cách ly lẫn đường đi tài nguyên: workload được cấp gì, đang dùng bao nhiêu, phải chờ ở tầng nào và workload nào cùng chia sẻ tầng đó. Cách nhìn xuyên suốt từ ứng dụng tới host và phần cứng giúp phân biệt lỗi ứng dụng, giới hạn cấu hình và tranh chấp giữa các máy khách.

