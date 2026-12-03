# Chi phí trừu tượng hóa và các cơ hội tối ưu

> **Chương:** Máy ảo
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học xem máy ảo (virtual machine, VM) như một môi trường thực thi được tạo bởi lớp ảo hóa phần cứng, hệ điều hành khách và hạ tầng quản lý. Trọng tâm là chi phí do lớp trừu tượng hóa tạo ra, cách đo overhead và những cơ hội tối ưu có thể áp dụng.

## 1. Vì sao máy ảo có chi phí trừu tượng hóa?

Máy ảo cung cấp cho hệ điều hành khách một tập tài nguyên phần cứng ảo: CPU, bộ nhớ, thiết bị lưu trữ, card mạng và các thiết bị khác. Guest OS nhìn thấy một máy tính có cấu hình riêng, trong khi hypervisor hoặc virtual machine monitor (VMM) phân phối tài nguyên từ máy vật lý cho một hay nhiều VM.

Lớp trừu tượng hóa giúp cô lập workload, hợp nhất nhiều máy logic trên một máy vật lý, di chuyển workload và quản lý hạ tầng linh hoạt. Đổi lại, một số thao tác phải đi qua thêm lớp ánh xạ, kiểm tra, lập lịch hoặc mô phỏng thiết bị.

Chi phí này không phải lúc nào cũng là một tỷ lệ overhead cố định. Một workload tính toán thuần CPU có thể chạy gần hiệu năng native khi CPU virtualization được hỗ trợ tốt; workload nhiều I/O, nhiều page fault hoặc cạnh tranh tài nguyên có thể chịu overhead lớn hơn. Trong một số trường hợp, hợp nhất workload còn cải thiện tổng hiệu suất sử dụng phần cứng so với nhiều máy vật lý chạy rời rạc.

Sau bài học, bạn cần có khả năng:

1. Giải thích nguồn overhead của CPU, memory, storage, network và quản lý VM.
2. Phân biệt chi phí virtualization trực tiếp với chi phí do contention hoặc cấu hình.
3. Hiểu hardware-assisted virtualization, paravirtualization và passthrough.
4. Chọn kỹ thuật tối ưu dựa trên đặc điểm workload và số liệu đo.
5. Nhận diện các đánh đổi giữa hiệu năng, isolation, portability và khả năng vận hành.
6. Thiết kế quy trình đo, thử nghiệm và xác minh tối ưu.

## 2. Mô hình các lớp khi một VM chạy

Một VM thường gồm guest application, guest runtime, guest OS và thiết bị ảo. Hypervisor điều phối quyền truy cập vào CPU, memory và thiết bị vật lý. Một số hệ thống có lớp quản lý hoặc host OS bổ sung.

~~~mermaid
flowchart TD
    A[Ứng dụng trong guest] --> B[Runtime và thư viện guest]
    B --> C[Guest operating system]
    C --> D[Thiết bị ảo và giao diện hypervisor]
    D --> E[Hypervisor / VMM]
    E --> F[CPU, RAM, storage và network vật lý]
    G[Control plane / VM manager] --> E
~~~

Lệnh ứng dụng thông thường vẫn được CPU thực thi trực tiếp ở mức đặc quyền được cấp cho guest. Khi guest cần thao tác đặc quyền hoặc truy cập thiết bị theo cách cần hypervisor can thiệp, quyền điều khiển có thể chuyển sang hypervisor. Tùy kỹ thuật và phần cứng, chuyển đổi này có thể phát sinh chi phí.

### 2.1. Hypervisor type 1 và type 2

Type 1 thường chạy trực tiếp trên phần cứng hoặc là lớp nền tảng của hệ thống ảo hóa. Type 2 chạy trên một host OS như một ứng dụng hoặc dịch vụ. Ranh giới thực tế có thể phức tạp hơn tên gọi, nhưng khác biệt này ảnh hưởng đường đi I/O, quản lý thiết bị, scheduling và chi phí của host.

Không thể kết luận type 1 luôn nhanh hơn trong mọi workload. Cần đo trên nền tảng, driver, cấu hình và đường I/O thực tế.

### 2.2. Virtualization overhead và contention

**Virtualization overhead** là công việc bổ sung do ánh xạ hoặc điều phối tài nguyên ảo. **Contention** là cạnh tranh khi nhiều VM hoặc host workload cùng cần CPU, RAM, cache, băng thông storage hay network.

Hai hiện tượng có thể xuất hiện cùng lúc nhưng cách xử lý khác nhau. Tối ưu hypervisor không giải quyết được tình trạng host thiếu RAM; tăng vCPU cũng không sửa được một workload đang bị giới hạn bởi storage latency.

## 3. Các nhóm chi phí chính

| Tài nguyên hoặc hoạt động | Nguồn chi phí có thể gặp | Dấu hiệu quan sát |
|---|---|---|
| CPU | VM exit, trap, vCPU scheduling, context switch | CPU time tăng, ready time, latency dao động |
| Memory | Nested page translation, TLB miss, ballooning, swapping | Page fault, memory pressure, latency tăng |
| Storage | Virtual controller, emulation, queueing, copy và cache | IOPS thấp, throughput giảm, tail latency cao |
| Network | Virtual switch, packet processing, copy và interrupt | CPU per packet cao, packet drop, latency |
| Device | Emulation, interrupt routing, driver translation | Chi phí xử lý mỗi I/O hoặc mỗi interrupt cao |
| Vòng đời VM | Boot, snapshot, migration, image management | Thời gian sẵn sàng và chi phí control plane |
| Vận hành | Monitoring, backup, orchestration, security boundary | Tài nguyên quản lý và độ phức tạp tăng |

Không phải mọi workload đều chịu tất cả các chi phí như nhau. Cần xác định đường đi nóng (hot path) trước khi chọn biện pháp tối ưu.

## 4. Chi phí CPU virtualization

CPU virtualization cho phép guest chạy lệnh trong một môi trường có trạng thái CPU riêng. Hypervisor phải duy trì ranh giới đặc quyền và kiểm soát các thao tác ảnh hưởng đến máy vật lý hoặc VM khác.

### 4.1. VM exit và VM entry

Khi guest thực hiện một thao tác cần hypervisor xử lý, CPU có thể phát sinh VM exit: lưu trạng thái guest cần thiết và chuyển sang hypervisor. Sau khi xử lý, hypervisor có thể thực hiện VM entry để tiếp tục guest.

Các lần chuyển này có chi phí lưu/khôi phục trạng thái, kiểm tra và xử lý. Tần suất exit cao có thể ảnh hưởng workload có nhiều thao tác nhạy cảm, truy cập thiết bị hoặc hoạt động đặc quyền.

### 4.2. Hardware-assisted virtualization

Các phần mở rộng ảo hóa của CPU hỗ trợ guest chạy với trạng thái và mức đặc quyền được kiểm soát bởi phần cứng. Chúng giảm nhu cầu một số kỹ thuật binary translation hoặc trap-and-emulate cũ, nhưng không làm mọi thao tác trở nên miễn phí.

VM exit, nested translation, interrupt virtualization và scheduling vẫn có thể tạo overhead. Hiệu quả phụ thuộc thế hệ CPU, hypervisor và cấu hình.

### 4.3. vCPU scheduling

vCPU là CPU logic mà guest nhìn thấy. Hypervisor ánh xạ vCPU lên logical CPU hoặc core vật lý theo lịch. Khi một VM có nhiều vCPU hơn số CPU host có thể phục vụ cùng lúc, vCPU có thể phải chờ.

Một guest có nhiều vCPU không đồng nghĩa có nhiều năng lực CPU vật lý hơn. Overprovision vCPU có thể tăng scheduling delay, làm latency xấu đi, nhất là với workload nhạy với thời gian hoặc nhiều thread đồng bộ.

### 4.4. CPU overcommit và ready time

CPU overcommit cho phép tổng vCPU đã cấp lớn hơn số CPU vật lý. Điều này có thể tăng mức sử dụng trung bình khi các VM không đồng thời bận, nhưng khi nhiều VM cùng đạt đỉnh, chúng cạnh tranh CPU.

Ready time hoặc chỉ số tương đương cho biết vCPU đã sẵn sàng chạy nhưng chưa được cấp CPU. Cần đọc cùng host utilization, co-stop hoặc chỉ số scheduling khác do hypervisor cung cấp; tên và cách tính khác nhau giữa nền tảng.

### 4.5. Cơ hội tối ưu CPU

- Cấp vCPU theo mức song song thực tế của workload, không chỉ theo số core host có.
- Theo dõi CPU ready/steal time và độ trễ p95/p99 để phát hiện vCPU phải chờ.
- Giảm VM exit không cần thiết bằng driver ảo hóa và thiết bị ảo phù hợp.
- Đặt workload có độ trễ nhạy cảm trên host còn headroom và hạn chế overcommit quá mức.
- Dùng CPU pinning hoặc affinity khi cần tính ổn định, nhưng đo tác động tới tính linh hoạt và khả năng cân bằng tải.
- Kiểm tra NUMA placement và topology CPU để vCPU không thường xuyên truy cập tài nguyên từ node xa.

## 5. Chi phí bộ nhớ ảo hóa

Guest OS quản lý địa chỉ ảo của chính nó, còn hypervisor phải ánh xạ bộ nhớ guest tới bộ nhớ vật lý của host. Vì vậy, một lần dịch địa chỉ có thể cần nhiều bước hơn so với môi trường không ảo hóa.

### 5.1. Nested page translation

Trong mô hình hai tầng, guest page table ánh xạ guest virtual address sang guest physical address; bảng ánh xạ của hypervisor tiếp tục ánh xạ guest physical address sang host physical address. Phần cứng hỗ trợ như EPT hoặc NPT có thể thực hiện quá trình dịch nhiều tầng hiệu quả hơn, nhưng vẫn có thể làm tăng độ trễ khi TLB không có bản dịch phù hợp.

### 5.2. TLB miss và page walk

TLB lưu cache các bản dịch địa chỉ. Khi TLB miss, CPU phải thực hiện page walk qua các bảng trang. Với nested paging, việc này có thể cần đọc nhiều cấp bảng hơn. Workload truy cập bộ nhớ ngẫu nhiên trên working set lớn có thể chịu ảnh hưởng rõ hơn workload có locality tốt.

### 5.3. Memory overcommit

Hypervisor có thể cấp tổng memory logic lớn hơn RAM vật lý dựa trên giả định các VM không dùng toàn bộ cùng lúc. Khi giả định này không còn đúng, host có thể phải reclaim memory, balloon hoặc swap; hiệu năng có thể giảm mạnh và khó dự đoán.

### 5.4. Ballooning và swapping

Balloon driver trong guest có thể phối hợp với hypervisor để thu hồi các trang mà guest ít cần, giúp host phân phối lại RAM. Nếu áp lực bộ nhớ vượt quá khả năng reclaim, host hoặc guest có thể swap ra storage. Swap thường có độ trễ cao hơn RAM và có thể gây hiện tượng paging liên tục (thrashing).

Ballooning không phải lúc nào cũng tốt: guest có thể cần vùng nhớ mà host đang thu hồi, dẫn đến guest paging và latency tăng. Cần xem cả host memory pressure lẫn guest memory pressure.

### 5.5. NUMA và locality

Máy chủ nhiều socket thường có nhiều NUMA node với RAM gắn gần từng nhóm CPU. Truy cập RAM ở node xa có thể chậm hơn và tiêu tốn băng thông liên kết. VM có vCPU và memory placement không hợp lý có thể thường xuyên truy cập remote memory.

### 5.6. Cơ hội tối ưu memory

- Cấp RAM đủ cho working set và giữ headroom cho host.
- Tránh memory overcommit quá mức với workload latency-sensitive hoặc database.
- Theo dõi ballooning, host swapping, guest swapping, major page fault và memory pressure.
- Dùng huge pages khi workload và hypervisor hưởng lợi từ giảm page-table/TLB overhead; kiểm tra chi phí cấp phát và fragmentation.
- Căn chỉnh vCPU và memory theo NUMA topology khi workload có locality rõ.
- Không vô hiệu hóa ballooning hoặc swapping theo cảm tính; đánh giá tác động tới toàn host và các VM khác.

## 6. Chi phí thiết bị và I/O virtualization

Guest thường nhìn thấy controller, disk, network adapter hoặc thiết bị ảo. Hypervisor phải chuyển yêu cầu từ thiết bị ảo sang thiết bị vật lý hoặc backend tương ứng.

### 6.1. Device emulation

Emulation mô phỏng hành vi của một thiết bị phần cứng mà guest OS có driver. Cách này tăng khả năng tương thích với hệ điều hành khách cũ, nhưng một thao tác có thể đi qua nhiều lớp xử lý và tạo VM exit, interrupt hoặc copy dữ liệu.

Thiết bị emulated có thể phù hợp với boot, tương thích hoặc workload nhẹ. Với đường I/O nóng, driver paravirtualized thường giảm được một phần chi phí.

### 6.2. Paravirtualized driver

Paravirtualization cho phép guest biết mình đang chạy trong môi trường ảo hóa và giao tiếp với hypervisor qua giao diện được thiết kế cho VM. Driver có thể dùng shared queue, descriptor ring, batching và interrupt coalescing thay cho việc mô phỏng toàn bộ hành vi của thiết bị vật lý.

Ví dụ khái niệm là virtio cho storage và network. Hiệu quả phụ thuộc driver guest, backend host, cấu hình queue và phiên bản hypervisor.

### 6.3. Device passthrough và SR-IOV

Passthrough cho phép VM truy cập trực tiếp hoặc gần trực tiếp một thiết bị vật lý thông qua cơ chế IOMMU và ánh xạ thiết bị. SR-IOV cho phép một thiết bị hỗ trợ phần cứng cung cấp nhiều virtual function để chia sẻ giữa các VM.

Cách này có thể giảm chi phí xử lý đường I/O, nhưng đánh đổi khả năng chia sẻ linh hoạt, live migration, snapshot, tính tương thích và mức độ phụ thuộc phần cứng. Không phải mọi thiết bị hay workload đều phù hợp với passthrough.

### 6.4. Interrupt và batching

Mỗi interrupt hoặc lần chuyển dữ liệu nhỏ có thể tạo chi phí cố định đáng kể. Batching gom nhiều request hoặc packet vào một lượt xử lý; interrupt coalescing giảm tần suất interrupt bằng cách xử lý theo nhóm hoặc theo ngưỡng.

Đổi lại, batching có thể tăng latency của từng request vì phải chờ gom đủ nhóm. Cần cân bằng throughput với latency, đặc biệt khi tail latency quan trọng.

## 7. Storage virtualization

Storage ảo có thể được xây từ file image, block device, volume logic, network storage hoặc tổ hợp các backend. Guest gửi I/O tới virtual controller; hypervisor hoặc host storage stack chuyển yêu cầu tới backend.

### 7.1. Nguồn overhead của storage

- Nhiều lớp queue và scheduler giữa guest, hypervisor, host và thiết bị.
- Copy dữ liệu giữa buffer của guest, host và backend.
- Snapshot hoặc copy-on-write làm tăng metadata lookup và write amplification.
- Cache ở nhiều tầng khiến latency và độ bền dữ liệu khó diễn giải.
- Contention khi nhiều VM dùng chung volume hoặc thiết bị vật lý.
- I/O nhỏ, ngẫu nhiên hoặc queue depth không phù hợp với backend.

### 7.2. Cơ hội tối ưu storage

- Dùng virtual storage controller và driver được hypervisor khuyến nghị cho workload.
- Chọn queue depth và số queue theo khả năng backend; quá nhiều queue có thể làm tăng contention.
- Dùng batching hoặc asynchronous I/O để giảm chi phí mỗi request khi workload phù hợp.
- Đặt file image và volume trên storage có latency/IOPS đáp ứng yêu cầu thực tế.
- Theo dõi latency p95/p99, queue length, IOPS, throughput và host storage contention.
- Hạn chế snapshot tồn tại lâu nếu backend phải giữ nhiều lớp copy-on-write; hợp nhất snapshot theo quy trình an toàn.

### 7.3. Cache và durability

Cache có thể cải thiện hiệu năng đọc/ghi nhưng phải hiểu rõ dữ liệu đang được cache ở guest, host hay thiết bị. Nếu guest báo write hoàn tất trước khi dữ liệu bền vững, crash hoặc mất điện có thể làm mất dữ liệu tùy semantics và cấu hình cache.

Không nên tắt flush hoặc barrier chỉ để tăng benchmark nếu chưa xác định rõ yêu cầu durability. Hiệu năng đo được không có ý nghĩa nếu hệ thống không còn đáp ứng mức an toàn dữ liệu cần thiết.

## 8. Network virtualization

Gói tin từ guest có thể đi qua virtual NIC, virtual switch, host networking stack, physical NIC và mạng bên ngoài. Chi phí phụ thuộc số lớp xử lý, số lần copy, interrupt, packet size, queue và chính sách lọc.

### 8.1. Nguồn overhead mạng

- Virtual switch xử lý forwarding, VLAN, firewall hoặc overlay encapsulation.
- Copy packet giữa guest memory và host/backend buffer.
- Interrupt và context switch khi packet rate cao.
- Segmentation, checksum hoặc encapsulation xử lý bằng CPU thay vì offload phần cứng.
- Contention trên queue hoặc physical NIC dùng chung.

### 8.2. Cơ hội tối ưu network

- Dùng paravirtualized NIC driver phù hợp và bật các offload được hỗ trợ.
- Chọn số queue và RSS phù hợp với số vCPU, tránh tạo nhiều queue hơn khả năng xử lý.
- Dùng batching hoặc interrupt moderation khi throughput quan trọng hơn latency tối thiểu.
- Cân bằng VM và vNIC trên NUMA node gần physical NIC nếu nền tảng hỗ trợ.
- Đo packet rate, throughput, drops, retransmission, CPU per packet và latency p95/p99.
- Giảm lớp encapsulation hoặc lọc không cần thiết trên đường dữ liệu nóng, nhưng giữ chính sách phân đoạn và bảo mật cần thiết.

### 8.3. SR-IOV và network passthrough

SR-IOV hoặc passthrough có thể giảm đường đi qua virtual switch và host networking stack. Tuy nhiên, nó có thể giới hạn khả năng quan sát, lọc, migration và chia sẻ thiết bị. Cần đánh giá yêu cầu bảo mật và vận hành cùng với throughput.

## 9. Timekeeping và clock virtualization

VM cần đồng hồ thời gian để lập lịch, timeout, log và đồng bộ giao thức. Hypervisor phải cung cấp cho guest nguồn thời gian nhất quán dù VM có thể bị pause, migrate hoặc bị scheduling delay.

Clock virtualization có thể phát sinh chi phí hoặc sai lệch nếu guest dùng nguồn clock không phù hợp. Khi VM bị pause hoặc migrate, guest có thể quan sát bước nhảy thời gian hoặc clock drift nếu cơ chế đồng bộ không được thiết kế đúng.

### 9.1. Tối ưu và kiểm tra thời gian

- Dùng clock source và guest tools được nền tảng hỗ trợ.
- Phân biệt wall-clock với monotonic clock; timeout và đo duration thường cần monotonic time.
- Kiểm tra NTP/time synchronization trong guest và chính sách đồng bộ của host.
- Theo dõi clock drift sau pause, snapshot restore hoặc live migration.
- Tránh giả định timer callback luôn chạy đúng thời điểm khi VM bị host scheduling delay.

## 10. Chi phí vòng đời VM

Ngoài đường chạy của ứng dụng, VM còn có chi phí tạo, boot, snapshot, backup, clone, migrate và shutdown. Các hoạt động này có thể tiêu thụ CPU, memory, storage bandwidth và network bandwidth của host.

### 10.1. Boot và guest initialization

Khởi động VM cần tạo hoặc khôi phục trạng thái thiết bị ảo, boot firmware, kernel guest, service và ứng dụng. Nhiều VM khởi động đồng thời có thể tạo boot storm, cạnh tranh IOPS, CPU và network tới image repository.

Tối ưu có thể gồm staggered startup, pre-warm cache, tối ưu service startup và giữ pool worker đã sẵn sàng khi yêu cầu latency khởi động thấp. Giữ VM luôn chạy lại tiêu tốn RAM và CPU nền, nên cần so sánh với nhu cầu thực tế.

### 10.2. Snapshot và copy-on-write

Snapshot lưu trạng thái hoặc mốc của disk và đôi khi cả memory/device state. Snapshot thường tạo thêm lớp metadata hoặc chuỗi delta. Khi ghi, backend có thể phải tra cứu nhiều lớp hoặc ghi vào delta mới, làm tăng latency và write amplification.

Snapshot hữu ích cho backup, kiểm thử và rollback ngắn hạn, nhưng không nên xem như bản backup độc lập hoặc giữ chuỗi snapshot lâu dài mà không hiểu tác động. Cần kiểm tra consistency của guest filesystem và ứng dụng trước khi chụp snapshot.

### 10.3. Live migration

Live migration chuyển VM đang chạy từ host này sang host khác. Một cách làm phổ biến là copy memory trước, theo dõi các trang bị thay đổi và copy lại các trang dirty; sau đó pause VM trong một khoảng ngắn để chuyển phần trạng thái còn lại và resume ở host đích.

Migration tiêu thụ network bandwidth và CPU trên cả hai host. Workload ghi memory với tốc độ cao có thể làm dirty page rate gần bằng tốc độ truyền, khiến migration kéo dài hoặc khó hội tụ.

### 10.4. Điều kiện và đánh đổi của migration

- Host đích phải có CPU feature, device model, network và storage tương thích.
- Shared storage hoặc cơ chế copy storage cần đáp ứng yêu cầu của nền tảng.
- Passthrough device có thể hạn chế hoặc ngăn live migration.
- CPU compatibility mode có thể giảm tập instruction khả dụng để hỗ trợ di chuyển giữa các host khác nhau.
- Migration đồng thời quá nhiều VM có thể làm nghẽn network và storage.

### 10.5. Cơ hội tối ưu vòng đời

- Lập lịch boot, backup và migration để tránh đỉnh tải trùng nhau.
- Chỉ giữ snapshot trong thời gian và số lớp cần thiết; có chính sách consolidate rõ ràng.
- Chọn network path và bandwidth riêng cho migration khi cần.
- Đo thời gian pause, dirty page rate, migration duration và tác động tới workload.
- Kiểm tra tương thích host trước khi migration thay vì chỉ dựa vào trạng thái VM đang chạy.

## 11. Consolidation, overcommit và noisy neighbor

Một lợi ích lớn của VM là hợp nhất nhiều workload trên một máy vật lý. Consolidation có thể cải thiện utilization và giảm chi phí phần cứng, nhưng cũng làm nhiều workload chia sẻ cùng tài nguyên.

### 11.1. Noisy neighbor

Noisy neighbor là tình huống một VM hoặc workload tiêu thụ nhiều tài nguyên dùng chung, làm các VM khác bị chậm. Ví dụ, một VM chạy batch I/O lớn có thể chiếm queue storage; một VM network packet rate cao có thể chiếm CPU xử lý interrupt.

### 11.2. Resource reservation, limit và share

Hypervisor có thể cung cấp reservation, limit, share hoặc cơ chế QoS tương đương. Reservation bảo đảm một mức tài nguyên theo điều kiện nền tảng; limit đặt trần sử dụng; share quyết định mức ưu tiên tương đối khi có contention.

Đặt limit quá thấp có thể làm VM tự bị throttling dù host còn tài nguyên. Không đặt giới hạn nào có thể khiến workload burst ảnh hưởng hàng xóm. Cần hiểu chính sách cụ thể và quan sát thời điểm contention.

### 11.3. Right-sizing

Right-sizing là cấp CPU và memory theo nhu cầu đo được, có tính tới burst, growth và headroom. Cấp quá ít gây queueing hoặc swapping trong guest; cấp quá nhiều có thể làm scheduling, NUMA placement và khả năng hợp nhất kém hiệu quả.

### 11.4. Capacity planning

Không nên chỉ dựa vào mức sử dụng trung bình. Capacity planning cần xem peak, p95/p99, tương quan giữa workload, dự phòng cho host failure, maintenance và migration. Tổng tài nguyên cấu hình cho VM không thể được xem như tổng năng lực vật lý chắc chắn có sẵn cùng lúc.

## 12. Đo overhead và xác định bottleneck

Không nên tối ưu chỉ dựa trên cảm giác rằng VM chậm hơn máy vật lý. Cần đo cùng workload, cùng dữ liệu, cùng mức tải và cùng điều kiện so sánh.

### 12.1. Xây dựng baseline

Một baseline hữu ích có thể gồm:

- Kết quả workload trên môi trường hiện tại trước khi thay đổi.
- Kết quả trên cấu hình VM tối thiểu hoặc môi trường tham chiếu nếu có thể so sánh công bằng.
- CPU time, throughput, latency p50/p95/p99 và mức biến thiên.
- Memory working set, page fault, swap và memory pressure.
- Storage IOPS, throughput, queue depth và latency.
- Network packet rate, throughput, drop và retransmission.
- Host utilization, contention và các chỉ số scheduling của hypervisor.

Không phải lúc nào cũng có thể chạy cùng một workload trên bare metal và VM với cấu hình hoàn toàn tương đương. Khi đó cần ghi rõ khác biệt phần cứng, firmware, driver, cache, power policy và môi trường đo.

### 12.2. Đo cả host và guest

Guest có thể báo CPU usage thấp nhưng vCPU đang chờ hypervisor cấp CPU. Guest có thể thấy memory còn trống trong khi host đang reclaim hoặc swap. Chỉ đo trong guest sẽ bỏ qua một phần nguyên nhân.

Hãy ghép số liệu hai phía:

| Trong guest | Trên host/hypervisor | Điều cần đối chiếu |
|---|---|---|
| CPU utilization và steal time | CPU utilization, ready/scheduling delay | vCPU có phải chờ host không? |
| Free memory, page fault, swap | Ballooning, host reclaim, host swap | Áp lực RAM xuất hiện ở tầng nào? |
| Disk latency và queue | Backend latency và host storage queue | Độ trễ đến từ guest, virtual controller hay backend? |
| Network throughput và drops | vSwitch, physical NIC, queue và CPU | Gói tin bị giới hạn ở tầng nào? |
| Clock drift và timer delay | Pause, migration và host scheduling | Thời gian bị ảnh hưởng bởi sự kiện nào? |

### 12.3. Đo đúng loại latency

Throughput cao không bảo đảm request đơn lẻ phản hồi nhanh. Batching, queueing hoặc cache có thể tăng throughput nhưng làm tail latency xấu hơn. Với workload tương tác, cần quan sát p95/p99 và phân bố latency thay vì chỉ nhìn trung bình.

### 12.4. Benchmark phải ổn định và có thể lặp lại

- Chạy đủ lâu để loại bỏ ảnh hưởng của startup và warm-up.
- Kiểm soát cache state, dữ liệu đầu vào và mức concurrency.
- Ghi nhận host neighbor và hoạt động nền trong thời gian đo.
- Lặp lại nhiều lần và báo độ biến thiên.
- Chỉ thay đổi một nhóm cấu hình mỗi lần.
- Kiểm tra correctness cùng lúc với hiệu năng.

### 12.5. Đừng nhầm correlation với nguyên nhân

CPU usage cao có thể là nguyên nhân hoặc hệ quả của I/O chậm, retry hay interrupt nhiều. Tăng vCPU có thể làm CPU usage nhìn thấp hơn trong một khoảng nhưng không giải quyết contention. Dùng tracing, profiling, hypervisor metrics và kiểm tra từng đường dữ liệu để xác định nguyên nhân.

## 13. Chọn tối ưu theo bottleneck

| Dấu hiệu | Hướng kiểm tra | Cơ hội tối ưu |
|---|---|---|
| CPU ready/steal cao | Host overcommit, vCPU sizing, affinity | Right-size vCPU, phân bố workload, giảm contention |
| VM exit hoặc interrupt cao | Driver và thiết bị emulated | Paravirtual driver, batching, interrupt coalescing |
| TLB/page-walk overhead cao | Working set, locality, page size | Huge pages, NUMA placement, cải thiện locality |
| Ballooning hoặc swap | Host/guest memory pressure | Cấp RAM hợp lý, giảm overcommit, điều chỉnh reclaim |
| Storage tail latency cao | Backend queue, snapshot chain, shared volume | Controller/driver phù hợp, queue tuning, consolidate snapshot |
| Network CPU per packet cao | vNIC, vSwitch, offload và queue | Paravirtual NIC, RSS/offload, batching hoặc SR-IOV |
| Boot time tăng | Image repository, boot storm, guest services | Staggered startup, pre-warm, giảm service không cần |
| Migration kéo dài | Dirty page rate, bandwidth, compatibility | Chọn cửa sổ phù hợp, giới hạn concurrent migration |
| Latency dao động giữa VM | Noisy neighbor, shared resource | QoS, reservation, placement và isolation phù hợp |

Không áp dụng mọi kỹ thuật cùng lúc. Chọn một thay đổi có giả thuyết rõ, dự đoán chỉ số sẽ cải thiện và tiêu chí rollback nếu kết quả xấu.

## 14. Các đánh đổi khi tối ưu

Tối ưu hiệu năng thường thay đổi một thuộc tính khác của hệ thống:

| Kỹ thuật | Lợi ích có thể có | Đánh đổi hoặc rủi ro |
|---|---|---|
| CPU pinning | Giảm scheduling variance, cải thiện locality | Giảm linh hoạt placement và khả năng cân bằng tải |
| Huge pages | Giảm page-table walk và áp lực TLB | Khó cấp phát, tăng fragmentation hoặc memory reservation |
| Memory reservation | Giảm rủi ro host reclaim cho VM quan trọng | Giảm khả năng overcommit và consolidation |
| Device passthrough | Đường I/O ngắn và hiệu năng cao | Giảm portability, sharing và live migration |
| SR-IOV | Giảm một số bước virtual networking | Phụ thuộc NIC, hạn chế một số tính năng vSwitch |
| Batching | Tăng throughput, giảm chi phí mỗi thao tác | Có thể tăng latency do chờ gom nhóm |
| Aggressive caching | Giảm I/O backend | Cần kiểm soát consistency và durability |
| CPU/memory overcommit | Tăng utilization trung bình | Tăng contention và tail latency khi tải đồng thời |
| Giảm isolation hoặc dùng shared device | Giảm overhead trong một số đường xử lý | Tăng phạm vi ảnh hưởng và yêu cầu tin cậy |

### 14.1. Hiệu năng không phải mục tiêu duy nhất

Một cấu hình tối ưu cho benchmark có thể không phù hợp production nếu làm giảm isolation, khả năng phục hồi, observability hoặc khả năng di chuyển VM. Nên xác định SLO, yêu cầu bảo mật, durability và vận hành trước khi chọn cấu hình.

### 14.2. Nested virtualization

Nested virtualization chạy một hypervisor bên trong guest VM để tạo các VM cấp sâu hơn. Nó hữu ích cho phát triển, kiểm thử và hạ tầng cần ảo hóa lồng nhau, nhưng thêm lớp quản lý CPU, memory và thiết bị. Hiệu năng phụ thuộc khả năng nested virtualization của CPU/hypervisor và thường cần đo riêng; không nên lấy kết quả từ VM một tầng để suy ra.

## 15. Chọn đúng mức trừu tượng hóa

Không phải workload nào cũng cần cùng một ranh giới cô lập. VM cung cấp môi trường phần cứng ảo và có thể chạy guest OS riêng; container thường chia sẻ kernel host nhưng cô lập process, filesystem, network và resource theo cơ chế OS; bare metal chạy trực tiếp trên máy vật lý.

| Mô hình | Lợi ích chính | Chi phí hoặc giới hạn cần cân nhắc |
|---|---|---|
| Bare metal | Đường truy cập phần cứng trực tiếp, ít lớp ảo hóa | Cô lập và portability phụ thuộc cách triển khai; cấp phát máy kém linh hoạt |
| Virtual machine | Cô lập ở mức máy, guest OS riêng, portability và snapshot | Có overhead hypervisor, guest OS và thiết bị ảo |
| Container | Khởi động nhanh, footprint nhỏ, mật độ triển khai cao | Chia sẻ kernel host; không thay thế mọi ranh giới bảo mật của VM |
| VM chứa container | Kết hợp ranh giới VM với quản lý workload container | Có thêm lớp điều phối và resource accounting cần quan sát |

### 15.1. Khi VM là lựa chọn hợp lý

- Workload cần kernel hoặc hệ điều hành riêng.
- Cần ranh giới cô lập giữa tenant hoặc nhóm workload không cùng mức tin cậy.
- Cần snapshot, clone hoặc di chuyển một môi trường máy hoàn chỉnh.
- Cần chạy phần mềm cũ phụ thuộc OS hoặc cấu hình máy cụ thể.
- Cần phân tách vòng đời của guest khỏi host.

### 15.2. Khi cần cân nhắc lựa chọn khác

Nếu workload chỉ cần cô lập process và chia sẻ kernel là chấp nhận được, container có thể giảm chi phí khởi động và memory footprint. Nếu workload cần thiết bị đặc thù, độ trễ rất thấp hoặc kiểm soát phần cứng trực tiếp, bare metal hoặc passthrough có thể phù hợp hơn.

Quyết định phải xét cả security boundary, portability, quản lý, chi phí vận hành và khả năng phục hồi. Không nên chọn mô hình chỉ từ một benchmark CPU.

## 16. Tối ưu bên trong guest

Một phần overhead có thể giảm bằng cách cấu hình guest hợp lý, ngay cả khi hypervisor không thay đổi:

- Cài và cập nhật guest tools cùng paravirtualized drivers được nền tảng hỗ trợ.
- Loại bỏ service, daemon và agent không cần thiết để giảm CPU/RAM nền.
- Dùng filesystem, I/O scheduler và queue settings phù hợp với loại virtual disk.
- Cấu hình application concurrency theo số vCPU và giới hạn tài nguyên thực tế.
- Tránh tạo quá nhiều thread chỉ vì guest nhìn thấy nhiều vCPU.
- Dùng asynchronous I/O và batching khi có thể cải thiện throughput mà không vi phạm latency SLO.
- Giữ working set phù hợp với RAM được cấp để tránh guest swapping.
- Kiểm tra timer, power management và clock source theo hướng dẫn của nền tảng.

### 16.1. Guest tools không phải lúc nào cũng tăng tốc mọi thứ

Guest tools có thể hỗ trợ driver, time synchronization, shutdown coordination, heartbeat hoặc thông tin quản lý. Chỉ bật những thành phần cần thiết và kiểm tra compatibility. Một agent quản lý chạy nền hoặc một driver không phù hợp cũng có thể tiêu tốn tài nguyên hoặc gây vấn đề.

### 16.2. Tránh tối ưu chồng lấn

Guest OS, hypervisor và storage backend đều có thể thực hiện caching, scheduling hoặc queueing. Khi nhiều lớp cùng áp dụng chính sách không phối hợp, latency và fairness có thể xấu đi. Cần xác định lớp nào đang chịu trách nhiệm và đo hiệu quả sau từng thay đổi.

## 17. Ước lượng chi phí tương đối

Khi có môi trường tham chiếu phù hợp, có thể tính chênh lệch tương đối để mô tả một workload cụ thể.

Với thời gian hoàn thành:

~~~text
Overhead_time = (T_VM - T_ref) / T_ref * 100%
~~~

Với throughput:

~~~text
Throughput_loss = (R_ref - R_VM) / R_ref * 100%
~~~

Trong đó T_VM và R_VM là thời gian/throughput đo trong VM; T_ref và R_ref là kết quả từ môi trường tham chiếu.

### 17.1. Ví dụ minh họa

Giả sử một workload hoàn thành trong 110 giây trên VM và 100 giây trên môi trường tham chiếu. Chênh lệch thời gian là 10%. Nếu throughput lần lượt là 900 và 1.000 request mỗi giây, throughput loss là 10%.

Đây chỉ là chênh lệch quan sát của phép đo, không chứng minh toàn bộ 10% đến từ hypervisor. Khác biệt CPU, firmware, cache, driver, host contention hoặc cấu hình workload đều có thể góp phần.

### 17.2. Tách chi phí cố định và chi phí theo tải

Một số overhead xuất hiện mỗi lần thực hiện thao tác, như VM exit hoặc interrupt; số khác phụ thuộc lượng dữ liệu, số packet, working set hoặc mức contention. Khi tăng kích thước batch, throughput có thể tăng vì chi phí cố định được chia cho nhiều phần việc, nhưng latency mỗi phần việc có thể tăng.

### 17.3. Đánh giá tổng chi phí hệ thống

Khi consolidation, không chỉ so sánh một VM với một máy vật lý. Hãy xem tổng workload hoàn thành trên mỗi host, chi phí điện/nhiệt, tài nguyên dự phòng, license, vận hành, backup và khả năng phục hồi. VM có thể giảm chi phí tổng thể dù một workload riêng lẻ có overhead đo được.

## 18. Tình huống thực tế: tối ưu VM cho dịch vụ lưu trữ

Một dịch vụ lưu trữ chạy trong VM có throughput thấp và latency p99 tăng vào giờ cao điểm. Nhóm vận hành ban đầu định tăng gấp đôi vCPU và RAM, nhưng cần xác định bottleneck trước khi thay cấu hình.

### 18.1. Đọc số liệu hai phía

- Guest cho thấy CPU usage trung bình chưa cao, nhưng một số request chờ lâu.
- Host cho thấy vCPU ready time tăng khi nhiều VM cùng chạy batch job.
- Guest disk latency tăng đồng thời với host storage queue.
- Memory pressure tăng và balloon driver bắt đầu thu hồi RAM.

Các dấu hiệu này cho thấy có ít nhất ba nguồn contention: CPU scheduling, storage queue và memory reclaim. Tăng vCPU/RAM của một VM có thể làm host contention nặng hơn nếu host đã thiếu headroom.

### 18.2. Thử nghiệm từng thay đổi

1. Dời batch job ra khỏi giờ cao điểm và phân bố lại VM để giảm CPU ready time.
2. Kiểm tra virtual storage controller và driver; đo lại queue depth cùng backend latency.
3. Right-size RAM và giảm memory overcommit để tránh ballooning/swap trong thời gian tải cao.
4. Chạy lại workload với cùng dữ liệu và concurrency, theo dõi p95/p99 và throughput.

### 18.3. Đánh giá kết quả

Nếu CPU ready time và disk latency cùng giảm, latency p99 cải thiện mà correctness giữ nguyên, thay đổi có bằng chứng hỗ trợ. Nếu chỉ tăng throughput nhưng p99 xấu hơn, cần xem lại batching hoặc queue depth. Mọi cấu hình mới phải được kiểm tra trong giờ cao điểm và trong tình huống host failover hoặc migration.

### 18.4. Bài học

Hiệu năng VM phụ thuộc cả guest lẫn host. Chỉ nhìn CPU/RAM cấu hình hoặc mức sử dụng trong guest không đủ để kết luận. Tối ưu cần ghép số liệu, thay đổi có kiểm soát và kiểm tra lại các mục tiêu vận hành.

## 19. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| VM luôn chậm hơn bare metal theo một tỷ lệ cố định. | Overhead phụ thuộc workload, phần cứng, hypervisor và cấu hình. |
| Hardware virtualization làm virtualization miễn phí. | VM exit, scheduling, memory translation và I/O vẫn có chi phí. |
| Cấp nhiều vCPU luôn làm VM nhanh hơn. | vCPU có thể phải chờ host; overprovision làm tăng scheduling delay. |
| Guest còn RAM nghĩa là host không thiếu RAM. | Host có thể reclaim hoặc swap dù guest báo còn bộ nhớ. |
| Page fault trong guest luôn là lỗi. | Demand paging và copy-on-write có thể là hoạt động bình thường. |
| Paravirtual driver và passthrough giống nhau. | Paravirtual driver dùng giao diện tối ưu cho VM; passthrough cấp đường truy cập thiết bị trực tiếp hơn. |
| Snapshot là bản backup đầy đủ. | Snapshot có thể phụ thuộc disk gốc và chuỗi delta; cần quy trình backup nhất quán. |
| Live migration không ảnh hưởng workload. | Migration dùng CPU/network và có thể tạo pause hoặc contention. |
| CPU pinning luôn tăng hiệu năng. | Pinning có thể giảm linh hoạt và làm placement kém hiệu quả. |
| Batching luôn tốt. | Batching thường tăng throughput nhưng có thể tăng latency mỗi request. |
| Lockfile hoặc cấu hình VM bảo đảm hiệu năng ổn định. | Host neighbor, backend và thời điểm tải vẫn làm hiệu năng biến động. |
| Tối ưu VM chỉ cần xem guest metrics. | Cần ghép guest, host, hypervisor và thiết bị backend. |

## 20. Checklist tối ưu máy ảo

Trước khi thay đổi cấu hình VM hoặc hypervisor, hãy hỏi:

1. Workload có SLO về throughput, latency p95/p99 và availability rõ ràng không?
2. Bottleneck nằm ở CPU, memory, storage, network hay một thành phần ứng dụng?
3. Đã có baseline và phép đo lặp lại với cùng dữ liệu/tải chưa?
4. Đã đo cả guest lẫn host/hypervisor chưa?
5. vCPU sizing có phù hợp mức song song thực tế không?
6. CPU ready/steal time và host overcommit có đang cao không?
7. CPU pinning hoặc NUMA placement có lợi ích đo được không?
8. Memory working set có phù hợp RAM được cấp không?
9. Ballooning, host reclaim hoặc guest/host swapping có xảy ra không?
10. Huge pages có phù hợp workload và khả năng cấp phát của host không?
11. Guest đang dùng device emulation hay paravirtualized driver?
12. Passthrough hoặc SR-IOV có đáng đổi lấy hạn chế migration và sharing không?
13. Storage queue, snapshot chain và backend latency có được đo không?
14. Cache và flush có giữ đúng yêu cầu durability không?
15. vNIC, virtual switch, offload và network queue có phù hợp packet rate không?
16. Timekeeping có ổn định sau pause, snapshot restore hoặc migration không?
17. Boot, backup và migration có tạo tải nền trùng giờ cao điểm không?
18. Noisy neighbor và QoS/reservation/limit/share đã được xem xét chưa?
19. Thay đổi có làm giảm isolation, portability hoặc khả năng phục hồi không?
20. Có kế hoạch rollback và tiêu chí dừng rõ ràng nếu hiệu năng hoặc correctness xấu đi không?

## 21. Bài tập vận dụng

### Bài 1 — Phân biệt overhead và contention

Một VM chạy chậm hơn sau khi thêm nhiều VM khác lên cùng host. Hãy nêu các chỉ số host và guest cần xem để phân biệt VM exit overhead với CPU contention.

### Bài 2 — vCPU overprovision

Một VM có 16 vCPU nhưng workload chỉ duy trì 3 đến 4 thread hoạt động. Hãy giải thích vì sao giảm vCPU có thể cải thiện scheduling hoặc latency trên host đang overcommit.

### Bài 3 — Memory pressure

Guest báo còn free memory nhưng ứng dụng có latency tăng và host đang ballooning. Hãy mô tả các tầng reclaim và các chỉ số cần kiểm tra.

### Bài 4 — Chọn driver I/O

Một VM chạy workload storage nhiều I/O nhỏ. So sánh device emulation, paravirtualized driver và passthrough theo overhead, tương thích, sharing và migration.

### Bài 5 — Throughput và latency

Một thay đổi batching tăng throughput 20% nhưng làm latency p99 tăng. Hãy giải thích nguyên nhân và nêu cách quyết định có giữ thay đổi hay không.

### Bài 6 — Snapshot và live migration

Một VM có chuỗi snapshot dài và dirty page rate cao. Hãy giải thích vì sao storage I/O và live migration có thể chậm, rồi đề xuất thứ tự kiểm tra.

### Bài 7 — Noisy neighbor

Một VM network packet rate cao làm các VM khác tăng latency. Hãy đề xuất cách dùng queue, QoS, placement, offload hoặc SR-IOV và nêu đánh đổi.

### Bài 8 — Chọn mức trừu tượng hóa

Một workload cần kernel riêng, isolation giữa tenant và live migration. So sánh VM, container và bare metal theo yêu cầu này; nêu vì sao một kỹ thuật passthrough có thể xung đột với migration.

## 22. Kết luận

Máy ảo tạo ra một lớp trừu tượng hóa để guest sử dụng CPU, memory, storage, network và thiết bị theo một mô hình máy riêng. Lớp này mang lại isolation, consolidation, portability và khả năng quản lý, nhưng có thể thêm chi phí do VM exit, scheduling, nested memory translation, thiết bị ảo, queueing và hoạt động vòng đời.

Tối ưu hiệu quả bắt đầu bằng việc đo cả guest lẫn host, xác định bottleneck và thay đổi từng yếu tố có giả thuyết rõ. Hardware assistance, paravirtual drivers, right-sizing, NUMA placement, huge pages, batching, offload, QoS và migration scheduling là các công cụ có thể hữu ích tùy workload. Mỗi lựa chọn đều có đánh đổi về latency, throughput, isolation, durability, portability và khả năng vận hành. Mục tiêu là đáp ứng SLO với tổng chi phí hệ thống phù hợp, không phải loại bỏ mọi lớp trừu tượng hóa bằng mọi giá.
