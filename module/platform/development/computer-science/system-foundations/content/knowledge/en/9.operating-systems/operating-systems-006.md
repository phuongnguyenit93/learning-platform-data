# Nhân nguyên khối, vi nhân và mô-đun nhân

## Vì sao kiến trúc nhân quan trọng?

Hệ điều hành quản lý CPU, bộ nhớ, thiết bị, tiến trình, luồng, hệ thống tệp và giao tiếp mạng. Phần mềm ứng dụng cần dùng các tài nguyên này nhưng không nên tự điều khiển trực tiếp phần cứng hoặc đọc ghi tùy ý vào bộ nhớ của tiến trình khác. **Nhân hệ điều hành (kernel)** cung cấp cơ chế có đặc quyền để quản lý tài nguyên, thực thi các thao tác nhạy cảm và duy trì các quy tắc bảo vệ.

Cách tổ chức những chức năng đó ảnh hưởng đến hiệu năng, độ tin cậy, khả năng mở rộng, bảo mật và chi phí phát triển. Có hệ điều hành đặt phần lớn dịch vụ trong không gian nhân; có hệ điều hành giữ nhân nhỏ và chuyển nhiều dịch vụ sang tiến trình người dùng; một số hệ điều hành kết hợp các cách tổ chức này.

Ba khái niệm cần phân biệt:

- **Nhân nguyên khối (monolithic kernel):** nhiều thành phần cốt lõi như scheduler, quản lý bộ nhớ, hệ thống tệp, network stack và driver chạy trong không gian nhân, thường có quyền truy cập trực tiếp vào các cấu trúc và dịch vụ nội bộ của nhân.
- **Vi nhân (microkernel):** giữ trong nhân một tập cơ chế tối thiểu cần cho bảo vệ và giao tiếp, chẳng hạn lập lịch luồng, quản lý không gian địa chỉ, IPC và xử lý ngắt cơ bản; nhiều dịch vụ hệ điều hành chạy thành server ở user space.
- **Mô-đun nhân (kernel module):** thành phần mã có thể nạp vào hoặc gỡ khỏi nhân khi hệ thống đang chạy, để mở rộng chức năng như driver, filesystem hoặc tính năng khác. Mô-đun là cách tổ chức và triển khai mã nhân; nó không phải một kiến trúc đối lập với monolithic hay microkernel.

Một nhân nguyên khối có thể hỗ trợ module động. Linux là ví dụ tiêu biểu: nhiều chức năng được biên dịch vào nhân, còn driver và subsystem khác có thể được cung cấp dưới dạng loadable kernel modules. Do đó, khi so sánh kiến trúc nhân, cần tách câu hỏi “dịch vụ chạy ở đâu?” khỏi câu hỏi “mã nhân được đóng gói và nạp như thế nào?”.

## Nhân đứng ở đâu trong hệ thống?

Ứng dụng thông thường chạy trong **user mode**. CPU giới hạn các lệnh đặc quyền và vùng bộ nhớ mà mã này có thể truy cập. Nhân chạy trong **kernel mode** hoặc mức đặc quyền tương ứng, có quyền điều khiển phần cứng và quản lý bảng trang, ngắt, thiết bị, lịch chạy và các tài nguyên hệ thống.

Một lời gọi hệ thống (system call) là giao diện có kiểm soát để chương trình yêu cầu nhân thực hiện thao tác đặc quyền. Ví dụ, trên hệ thống kiểu Unix, open(), read(), write(), mmap(), fork() và socket() là các API thường dẫn đến system call. API thư viện có thể thực hiện thêm công việc ở user space trước khi vào kernel; không phải mọi lời gọi hàm trong thư viện đều là system call.

~~~mermaid
flowchart TB
    A["Ứng dụng và thư viện<br/>User space"] -->|"API / system call"| B["Ranh giới bảo vệ"]
    B --> C["Kernel space"]
    C --> D["Scheduler và quản lý tiến trình"]
    C --> E["Bộ nhớ ảo và quản lý trang"]
    C --> F["VFS, filesystem và block I/O"]
    C --> G["Network stack"]
    C --> H["Device drivers"]
    D --> I["CPU và phần cứng"]
    E --> I
    F --> I
    G --> I
    H --> I
~~~

Nhân thường đảm nhiệm các nhóm công việc sau:

| Nhóm chức năng | Trách nhiệm chính |
|---|---|
| Quản lý tiến trình và luồng | Tạo, hủy, lập lịch, chuyển ngữ cảnh, đồng bộ |
| Quản lý bộ nhớ | Không gian địa chỉ, page table, cấp phát trang, bảo vệ truy cập |
| Giao tiếp và system call | Cung cấp ABI và điểm vào có kiểm tra từ user space |
| Ngắt và thời gian | Xử lý interrupt, timer, deferred work |
| Lưu trữ và hệ thống tệp | VFS, filesystem, block layer, I/O |
| Mạng | Socket, protocol stack, routing và packet processing |
| Driver | Điều khiển thiết bị và phối hợp DMA/interrupt |
| Bảo vệ và phân quyền | Kiểm tra quyền, cô lập tài nguyên và thực thi chính sách |

Ranh giới user/kernel là ranh giới đặc quyền và bảo vệ, không nhất thiết là ranh giới của mọi dịch vụ. Một filesystem có thể có phần nằm trong kernel và một phần công cụ quản trị ở user space. Một ứng dụng gọi system call không đồng nghĩa toàn bộ công việc đều diễn ra trong kernel.

### Chuyển từ user mode sang kernel mode

Khi ứng dụng cần thao tác đặc quyền, CPU chuyển sang kernel mode thông qua cơ chế system call, exception hoặc interrupt. Nhân kiểm tra tham số, quyền truy cập và trạng thái tiến trình rồi thực hiện thao tác hoặc trả lỗi.

Ví dụ, read(fd, buffer, size) có thể cần:

1. xác minh file descriptor thuộc tiến trình và còn hợp lệ;
2. xác định đối tượng file và phương thức đọc;
3. kiểm tra vùng nhớ đích có thể ghi từ góc nhìn của tiến trình;
4. lấy dữ liệu từ page cache hoặc yêu cầu filesystem/block layer đọc thiết bị;
5. sao chép dữ liệu hoặc ánh xạ theo cơ chế phù hợp;
6. trả số byte đã đọc hoặc mã lỗi.

Một system call có thể hoàn tất mà không truy cập thiết bị vật lý nếu dữ liệu đã có trong cache. Ngược lại, nó có thể phải chờ I/O. Chi phí chuyển mode thường nhỏ hơn nhiều so với thời gian chờ thiết bị, nhưng các thao tác chuyển ngữ cảnh, sao chép dữ liệu và đồng bộ vẫn có thể quan trọng trong workload nhiều request nhỏ.

Cần phân biệt **mode switch** và **context switch**. Mode switch đổi mức đặc quyền trong cùng một luồng thực thi; context switch đổi luồng hoặc tiến trình đang được CPU thực thi. Một system call không nhất thiết gây context switch. Nếu thao tác chặn chờ I/O, scheduler có thể chạy luồng khác; khi đó context switch mới xảy ra.

## Nhân nguyên khối (monolithic kernel)

Trong kiến trúc monolithic, phần lớn dịch vụ hệ điều hành cốt lõi chạy trong cùng không gian địa chỉ đặc quyền. Scheduler, quản lý bộ nhớ, filesystem, network stack và nhiều driver có thể gọi trực tiếp các hàm nội bộ của nhau.

“Monolithic” không có nghĩa toàn bộ hệ điều hành là một file thực thi không thể thay đổi, cũng không có nghĩa không có module. Tên gọi nói về nơi các thành phần dịch vụ chạy và mức độ tích hợp trong kernel space.

### Đường đi của một thao tác

Giả sử một ứng dụng gửi dữ liệu qua socket. Trên một hệ thống Linux thông thường, lời gọi send() đi vào kernel, sau đó có thể đi qua socket layer, transport protocol, IP layer, qdisc và driver của card mạng. Những tầng này thường phối hợp bằng lời gọi hàm nội bộ và cấu trúc dữ liệu trong kernel.

~~~mermaid
flowchart TB
    A["Ứng dụng gọi send()"] --> B["System call entry"]
    B --> C["Socket layer"]
    C --> D["TCP / UDP và IP"]
    D --> E["Queueing discipline"]
    E --> F["Network driver"]
    F --> G["NIC gửi packet"]
~~~

Vì nhiều thành phần cùng chạy trong kernel space, một lời gọi nội bộ thường không cần gửi message qua ranh giới tiến trình và chuyển quyền qua lại giữa nhiều server. Cách tổ chức này có thể giảm chi phí giao tiếp và cho phép tối ưu đường đi dữ liệu.

### Ưu điểm

**Hiệu năng và đường đi dữ liệu ngắn.** Các subsystem có thể trao đổi trực tiếp bằng lời gọi hàm, chia sẻ cấu trúc dữ liệu và tránh một số lần chuyển IPC giữa các tiến trình. Điều này có lợi cho đường đi I/O có tần suất cao hoặc yêu cầu throughput lớn.

**Tích hợp sâu với phần cứng.** Driver và subsystem có thể truy cập các cơ chế kernel như DMA mapping, interrupt handling, memory management và scheduler thông qua API nội bộ. Nhân có thể phối hợp các lớp để tối ưu buffering, batching và xử lý bất đồng bộ.

**Mô hình triển khai phổ biến và trưởng thành.** Nhiều hệ điều hành đa dụng dùng kernel có cấu trúc monolithic hoặc monolithic có module. Hệ sinh thái driver, công cụ debug, tài liệu và kinh nghiệm vận hành phong phú.

**Linh hoạt trong nội bộ.** Các thành phần có thể dùng chung cache, lock, allocator và abstraction kernel. Khi thiết kế đúng, điều này giảm overhead và giúp triển khai các subsystem có liên hệ chặt chẽ.

### Nhược điểm và rủi ro

**Lỗi trong một thành phần có thể làm hỏng toàn nhân.** Driver ghi sai địa chỉ, use-after-free hoặc race condition có thể làm hỏng bộ nhớ kernel. Vì mọi thành phần có đặc quyền cao, lỗi ở driver có thể gây kernel panic, treo máy hoặc mở ra lỗ hổng bảo mật.

**Trusted Computing Base lớn.** Phần mã có quyền đặc quyền và phải được tin cậy để bảo vệ hệ thống lớn hơn. Nhiều dòng code chạy trong kernel làm tăng bề mặt cần kiểm tra, audit và cập nhật.

**Phụ thuộc nội bộ phức tạp.** Subsystem chia sẻ cấu trúc dữ liệu và lock có thể tạo coupling. Một thay đổi API nội bộ có thể ảnh hưởng nhiều driver hoặc module. Deadlock, lock contention và thứ tự khóa trở thành vấn đề khó quản lý.

**Cô lập lỗi hạn chế.** Một module hoặc driver lỗi có thể làm hỏng tiến trình kernel chung. Khởi động lại riêng dịch vụ user space thường dễ hơn khôi phục an toàn một kernel đã bị corrupt.

**Tính di động và bảo trì.** Driver phụ thuộc API nội bộ, cấu hình kernel và kiến trúc phần cứng. Khi ABI nội bộ thay đổi, module ngoài cây mã nguồn có thể cần build lại hoặc sửa tương thích.

### Ví dụ: Linux

Linux thường được mô tả là monolithic kernel có hỗ trợ module. Các chức năng như scheduler, virtual memory, VFS, networking và nhiều driver chạy trong kernel space. Một số driver và filesystem có thể được build thành module rồi nạp khi cần.

Linux module vẫn có quyền đặc quyền tương đương phần mã nhân. Việc một driver được nạp động không biến driver thành user-space service và không tạo ra một ranh giới cô lập lỗi giống microkernel. Nếu module dereference con trỏ sai hoặc phá hỏng cấu trúc kernel, toàn hệ thống vẫn có thể gặp lỗi nghiêm trọng.

## Vi nhân (microkernel)

Microkernel đưa nguyên tắc tối giản vào phần chạy với đặc quyền cao. Nhân chỉ giữ các cơ chế cần thiết để cô lập và điều phối tài nguyên; nhiều chính sách và dịch vụ được chuyển sang các tiến trình user space gọi là server.

Một microkernel thường giữ:

- cơ chế quản lý luồng và lập lịch;
- không gian địa chỉ và primitive quản lý bộ nhớ;
- IPC (inter-process communication) an toàn;
- xử lý interrupt hoặc chuyển thông báo ngắt;
- primitive cần thiết để kiểm soát quyền và tài nguyên.

Các dịch vụ có thể chạy ngoài kernel gồm filesystem server, network server, device driver, process manager hoặc dịch vụ thiết bị. Ranh giới cụ thể khác nhau giữa các thiết kế; không có danh sách cố định áp dụng cho mọi microkernel.

~~~mermaid
flowchart TB
    subgraph U["User space"]
      A["Ứng dụng"]
      F["Filesystem server"]
      N["Network server"]
      D["Driver server"]
      P["Process / service manager"]
    end
    subgraph K["Kernel space"]
      M["Microkernel<br/>threads, address spaces,<br/>IPC, interrupt primitives"]
    end
    A <-->|"IPC / request-reply"| F
    A <-->|"IPC / request-reply"| N
    F <-->|"IPC"| D
    N <-->|"IPC"| D
    P <-->|"system calls / control"| M
    A <-->|"system calls / protection"| M
    F <-->|"system calls / protection"| M
    N <-->|"system calls / protection"| M
    D <-->|"interrupts / kernel calls"| M
~~~

### IPC là nền tảng

Trong microkernel, client thường gửi request đến một server để yêu cầu dịch vụ. Kernel xác thực endpoint, chuyển message hoặc dữ liệu theo cơ chế IPC rồi đánh thức server. Server xử lý và trả lời client.

Ví dụ, khi ứng dụng đọc file, đường đi có thể gồm:

1. ứng dụng gửi request read đến filesystem server;
2. filesystem server kiểm tra metadata và xác định block cần đọc;
3. filesystem server gửi request đến driver server hoặc storage service;
4. driver điều khiển thiết bị và nhận thông báo hoàn tất;
5. filesystem server trả dữ liệu hoặc kết quả cho ứng dụng.

Một số thiết kế dùng message passing trực tiếp, một số dùng shared memory hoặc cơ chế chuyển trang để giảm sao chép. IPC không nhất thiết luôn sao chép toàn bộ message; đây là quyết định thiết kế và triển khai.

### Ưu điểm

**Cô lập lỗi tốt hơn.** Nếu filesystem server hoặc driver chạy ở user space bị crash, kernel và các server khác có thể vẫn hoạt động. Service manager có thể phát hiện và khởi động lại server nếu trạng thái và giao thức cho phép.

**Trusted Computing Base nhỏ hơn.** Ít mã chạy ở mức đặc quyền giúp giảm lượng code cần tin cậy. Một microkernel nhỏ vẫn có thể có lỗi, nhưng phạm vi mã kernel nhỏ giúp việc audit, kiểm chứng và lập luận bảo mật có cơ sở hơn.

**Phân quyền rõ ràng.** Server chỉ cần nhận capability hoặc quyền truy cập đến tài nguyên cụ thể. Ví dụ, một driver server có thể được cấp quyền với thiết bị của nó mà không cần quyền điều khiển toàn bộ hệ thống.

**Dịch vụ dễ thay thế và phát triển độc lập.** Filesystem server, network server hoặc driver server có thể được cập nhật hoặc khởi động lại riêng nếu giao thức ổn định và cơ chế quản lý trạng thái hỗ trợ.

**Phù hợp với yêu cầu độ tin cậy và kiểm chứng.** Các hệ thống nhúng, thiết bị công nghiệp, hàng không hoặc hệ thống cần phân tách miền lỗi có thể hưởng lợi từ kiến trúc microkernel, capability và thiết kế có thể kiểm chứng hình thức.

### Nhược điểm và thách thức

**Chi phí IPC và chuyển ngữ cảnh.** Một thao tác có thể phải đi qua nhiều server. Mỗi bước có thể tạo message, kiểm tra quyền, đánh thức tiến trình và chuyển CPU sang server khác. Với workload nhỏ nhưng tần suất cao, overhead này có thể đáng kể.

**Đường đi dữ liệu phức tạp.** Dữ liệu có thể qua nhiều tầng và ranh giới bảo vệ. Thiết kế zero-copy, shared memory, batching và asynchronous IPC có thể giảm chi phí nhưng làm tăng độ phức tạp đồng bộ và quản lý quyền.

**Khó thiết kế giao thức.** Các server cần giao thức IPC ổn định, xử lý timeout, lỗi server, request trùng lặp và phiên bản giao thức. Những vấn đề quen thuộc của hệ phân tán xuất hiện ngay trong một máy vì các thành phần là các tiến trình độc lập.

**Quản lý trạng thái khi server khởi động lại.** Một filesystem server crash có thể cần phục hồi cache, transaction hoặc trạng thái đang chờ. Khả năng restart không tự động đảm bảo dữ liệu nhất quán hoặc mọi request đang xử lý sẽ thành công.

**Tối ưu và debug nhiều thành phần.** Trace một thao tác cần theo dõi qua client, kernel và nhiều server. Nếu thiếu instrumentation, việc xác định bottleneck IPC hoặc deadlock liên tiến trình khó khăn.

### Microkernel không đồng nghĩa với “mọi thứ đều chậm”

IPC có chi phí, nhưng hiệu năng phụ thuộc thiết kế. IPC nhanh, register passing, shared memory, direct process switch, batching, mapping trang và tối ưu scheduler có thể giảm overhead. Ngược lại, một monolithic kernel có nhiều lock contention, cache miss hoặc đường đi code dài vẫn có thể chậm.

So sánh cần dùng workload thực tế: throughput, median và tail latency, số context switch, số message, số lần copy, cache behavior và chi phí bảo vệ. Chỉ đếm số system call hoặc số lần chuyển mode không đủ để kết luận.

### Ví dụ: MINIX 3, QNX và seL4

MINIX 3 minh họa kiến trúc microkernel với nhiều driver và dịch vụ chạy trong user space. QNX Neutrino dùng microkernel trong các hệ thống nhúng và thời gian thực, với dịch vụ hệ thống được tổ chức qua message passing. seL4 là microkernel hướng tới bảo đảm an toàn và có chứng minh hình thức cho các thuộc tính quan trọng của kernel theo các giả định và phạm vi chứng minh cụ thể.

Các hệ thống này khác nhau về API, IPC, quản lý capability, mức độ tối giản và mục tiêu sử dụng. Không nên suy rộng một đặc tính cụ thể của một microkernel thành đặc tính của tất cả microkernel.

## Kiến trúc lai (hybrid) và các biến thể

Ranh giới giữa monolithic và microkernel không phải lúc nào cũng tuyệt đối. Một hệ điều hành có thể giữ một số dịch vụ trong kernel space để đạt hiệu năng, đồng thời dùng một số cơ chế hoặc subsystem tách biệt để tăng tính mô-đun và cô lập.

**Kiến trúc lai (hybrid kernel)** thường kết hợp ý tưởng từ microkernel với cách triển khai nhiều thành phần trong kernel space. Các thành phần có thể được tổ chức theo module hoặc subsystem rõ ràng nhưng vẫn chạy với đặc quyền cao. Tên gọi “hybrid” được dùng theo nhiều cách, nên cần nhìn vào đường đi thực tế và ranh giới đặc quyền thay vì chỉ dựa vào nhãn kiến trúc.

### Ví dụ Windows NT

Windows NT có kiến trúc phân lớp với Hardware Abstraction Layer (HAL), kernel, Executive và các subsystem. Một số thành phần từng được thiết kế theo ý tưởng microkernel, nhưng phần lớn Executive services và nhiều driver chạy trong kernel mode. Vì vậy, Windows NT thường được mô tả là hybrid kernel hoặc modified microkernel tùy tài liệu và cách phân loại.

Các thành phần quan trọng gồm:

- **HAL:** che giấu một số khác biệt phần cứng và cung cấp giao diện cho phần còn lại của hệ thống.
- **Kernel:** xử lý lập lịch luồng, interrupt/trap dispatch, đồng bộ cấp thấp và một số cơ chế nền.
- **Executive:** cung cấp các dịch vụ như Object Manager, Memory Manager, I/O Manager, Process/Thread Manager, Security Reference Monitor và Cache Manager.
- **Device drivers:** xử lý thiết bị và tích hợp với I/O Manager.
- **User-mode subsystems và services:** cung cấp môi trường API, dịch vụ nền và chức năng hệ thống ở user mode.

### Ví dụ XNU của Apple

XNU là nhân được dùng trong các hệ điều hành Apple hiện đại. XNU kết hợp thành phần Mach, các thành phần BSD và I/O Kit. Mach cung cấp một số abstraction như task, thread, IPC và quản lý bộ nhớ; BSD cung cấp nhiều dịch vụ Unix như process semantics, network stack và filesystem interfaces; I/O Kit là framework driver. Nhiều phần trong các thành phần này chạy ở kernel space, vì vậy XNU thường được mô tả là hybrid kernel.

Không nên hiểu rằng Mach trong XNU có nghĩa toàn bộ driver và dịch vụ đều chạy ở user space như một microkernel thuần. Cần xem cụ thể thành phần nào ở kernel mode, thành phần nào ở user mode và ranh giới giao tiếp giữa chúng.

### Các kiến trúc khác

- **Exokernel:** hướng tới kernel tối giản tập trung bảo vệ và phân chia tài nguyên phần cứng; thư viện ở user space có thể triển khai abstraction cấp cao. Đây là hướng nghiên cứu và thiết kế chuyên biệt, không phải mô hình phổ biến trên desktop.
- **Nanokernel:** thuật ngữ được dùng cho lớp kernel cực nhỏ trong một số hệ thống hoặc hypervisor; định nghĩa thay đổi theo ngữ cảnh.
- **Modular kernel:** chia mã nhân thành các thành phần có giao diện rõ ràng. Module có thể được build-in hoặc loadable. Modular không nhất thiết có nghĩa các thành phần được cô lập bằng address space riêng.

## So sánh các kiến trúc

Bảng sau mô tả xu hướng chung. Mỗi hệ điều hành cụ thể có thể có tối ưu và ngoại lệ riêng.

| Tiêu chí | Monolithic | Microkernel | Hybrid |
|---|---|---|---|
| Vị trí dịch vụ cốt lõi | Phần lớn ở kernel space | Nhiều dịch vụ ở user space; kernel giữ cơ chế tối thiểu | Kết hợp; nhiều subsystem vẫn ở kernel |
| Giao tiếp nội bộ | Lời gọi hàm và cấu trúc kernel | IPC giữa client và server | Lời gọi nội bộ cùng IPC tùy thành phần |
| Chi phí đường đi | Thường ít ranh giới IPC hơn | Có thể nhiều IPC và context switch hơn | Phụ thuộc đường đi của từng dịch vụ |
| Cô lập lỗi driver/service | Thường hạn chế nếu chạy trong kernel | Có thể cô lập server user space tốt hơn | Khác nhau theo subsystem và driver |
| Trusted Computing Base | Thường lớn hơn | Có thể nhỏ hơn nếu kernel thực sự tối giản | Ở giữa hoặc gần monolithic tùy thiết kế |
| Khả năng restart dịch vụ | Dịch vụ kernel thường cần xử lý ở cấp kernel/reboot | Server user space có thể restart riêng nếu hỗ trợ phục hồi | Chỉ một số dịch vụ user space có thể restart |
| Độ phức tạp | Phức tạp trong chia sẻ trạng thái và lock | Phức tạp trong IPC, giao thức và phục hồi | Phức tạp ở cả tích hợp và ranh giới |
| Ví dụ thường được nêu | Linux, nhiều Unix truyền thống | MINIX 3, QNX, seL4 | Windows NT, XNU |

### Không có kiến trúc tốt nhất cho mọi mục tiêu

Một hệ điều hành máy chủ đa dụng có thể ưu tiên throughput, hỗ trợ phần cứng rộng và hệ sinh thái driver. Hệ thống điều khiển công nghiệp có thể ưu tiên cô lập lỗi, thời gian đáp ứng dự đoán được và chứng minh thuộc tính an toàn. Thiết bị di động cần cân bằng hiệu năng, năng lượng, bảo mật và khả năng bảo trì.

Khi chọn hoặc đánh giá kiến trúc, hãy xác định trước:

- workload chủ đạo: CPU, I/O, network, realtime hay hỗn hợp;
- hậu quả nếu một driver hoặc service bị crash;
- mức độ tin cậy cần thiết và yêu cầu phục hồi;
- bề mặt tấn công và yêu cầu cô lập;
- phạm vi phần cứng và driver cần hỗ trợ;
- khả năng debug, kiểm thử, cập nhật và duy trì ABI;
- giới hạn latency, throughput, memory và power.

## Mô-đun nhân: mở rộng nhân mà không cần biên dịch lại toàn bộ

**Mô-đun nhân (kernel module)** là phần mã có thể được liên kết vào nhân khi chạy hoặc được cấu hình để build cùng kernel. Module thường cung cấp driver thiết bị, filesystem, protocol hoặc tính năng mở rộng. Khi được nạp vào kernel, module chạy với quyền đặc quyền và chia sẻ không gian địa chỉ kernel.

Trên Linux, loadable kernel module thường là file có phần mở rộng .ko. Kernel có thể nạp module khi khởi động, theo yêu cầu của user space hoặc bằng lệnh quản trị. Việc hỗ trợ module phụ thuộc cấu hình và chính sách bảo mật của kernel.

### Built-in, loadable và không được biên dịch

Khi cấu hình Linux kernel, nhiều tùy chọn có ba trạng thái phổ biến:

| Cấu hình | Ý nghĩa | Đặc điểm |
|---|---|---|
| y | Build-in | Mã được liên kết vào kernel image; có sẵn khi kernel khởi động |
| m | Module | Mã được build thành module có thể nạp/gỡ nếu an toàn và được hỗ trợ |
| n | Disabled | Không build chức năng đó |

Ví dụ, driver storage cần thiết để mount root filesystem có thể phải build-in hoặc được nạp từ initramfs trước khi kernel truy cập root filesystem thật. Nếu driver chỉ nằm trên root filesystem nhưng kernel cần driver đó để đọc chính root filesystem, hệ thống rơi vào vòng phụ thuộc. initramfs giải quyết vấn đề bằng cách cung cấp môi trường tạm thời và module cần thiết trong giai đoạn đầu khởi động.

### Cấu trúc vòng đời module

Một module Linux thường khai báo hàm khởi tạo và hàm kết thúc. Hàm khởi tạo chạy khi module được nạp và phải trả về lỗi nếu không khởi tạo được tài nguyên cần thiết. Hàm kết thúc chạy khi module được gỡ, sau khi kernel xác định module có thể được tháo an toàn.

~~~c
#include <linux/init.h>
#include <linux/module.h>
#include <linux/kernel.h>

static int __init sample_init(void)
{
    pr_info("sample: module loaded\n");
    return 0;
}

static void __exit sample_exit(void)
{
    pr_info("sample: module unloaded\n");
}

module_init(sample_init);
module_exit(sample_exit);

MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Minimal illustrative kernel module");
MODULE_AUTHOR("Example");
~~~

Đây là ví dụ minh họa vòng đời, không phải driver hoàn chỉnh. Module thực tế phải đăng ký subsystem hoặc thiết bị phù hợp, quản lý tài nguyên, xử lý lỗi từng bước và giải phóng mọi tài nguyên khi init thất bại hoặc khi exit được gọi.

Một module có thể đăng ký device, tạo interface trong sysfs, đăng ký filesystem hoặc thêm protocol. Hàm init không nên giả định mọi thiết bị đều có mặt hoặc mọi thao tác cấp phát đều thành công. Khi init thất bại sau khi đã cấp phát một phần tài nguyên, mã phải unwind các bước đã hoàn thành.

### Dependency và symbol

Module có thể phụ thuộc symbol được export từ kernel hoặc từ module khác. Ví dụ, một driver bus có thể cung cấp symbol mà driver thiết bị con sử dụng. Module loader cần đảm bảo dependency được nạp trước và symbol tương thích.

Linux lưu module theo phiên bản kernel, thường trong cây thư mục:

~~~text
/lib/modules/<kernel-release>/
~~~

Lệnh depmod tạo hoặc cập nhật metadata dependency và symbol cho các module được cài đặt. modprobe dùng metadata này để tự động nạp module phụ thuộc theo cấu hình. Việc cài module cho kernel khác release thường không dùng được vì module phụ thuộc cấu hình, symbol và ABI của kernel tương ứng.

### Module không tạo ranh giới bảo vệ riêng

Một loadable module có thể được nạp sau khi hệ thống đã khởi động, nhưng sau khi nạp, mã module chạy trong kernel space. Nó có thể truy cập các API kernel và cấu trúc nội bộ mà quyền của module cho phép. Lỗi bộ nhớ trong module có thể làm hỏng toàn bộ kernel.

Điều này khác với driver chạy trong user space của một microkernel. User-space driver thường có address space riêng và phải thông qua IPC hoặc cơ chế được kernel cấp quyền để truy cập thiết bị. Một lỗi pointer trong server user space thường bị giới hạn vào tiến trình đó, dù nó vẫn có thể gây mất dịch vụ hoặc ảnh hưởng dữ liệu.

### Module động đem lại điều gì?

- Nạp driver khi thiết bị xuất hiện hoặc khi tính năng cần dùng.
- Giảm kích thước phần mã phải nằm sẵn trong kernel image.
- Cho phép đóng gói driver riêng theo thiết bị hoặc sản phẩm.
- Hỗ trợ cập nhật một số chức năng mà không cần build lại toàn bộ kernel image.
- Giúp nhà phát triển thử nghiệm driver hoặc subsystem trong chu kỳ phát triển.

Tuy nhiên, module động không tự động đảm bảo cập nhật không gián đoạn. Module có thể không tương thích với kernel đang chạy; thiết bị đang được sử dụng có thể không cho phép gỡ; việc nạp module vẫn cần quyền quản trị và phải tuân thủ chính sách ký mã của hệ thống.

## Nạp và gỡ mô-đun trên Linux

Quản trị module cần phân biệt tên module, file module và thiết bị mà module điều khiển. Tên module thường được viết theo tên nội bộ, còn tên file có thể kết thúc bằng .ko hoặc .ko.xz tùy cách đóng gói.

| Công cụ | Mục đích |
|---|---|
| lsmod | Hiển thị danh sách module hiện đang được nạp và thông tin sử dụng |
| modinfo | Xem metadata, description, author, license, alias, dependency và filename |
| modprobe | Nạp/gỡ module theo tên, xử lý dependency và cấu hình |
| insmod | Nạp một file module cụ thể; không tự giải quyết dependency |
| rmmod | Yêu cầu gỡ module theo tên |
| depmod | Tạo metadata dependency và symbol |
| dmesg | Đọc kernel ring buffer |
| journalctl -k | Xem log kernel qua systemd journal nếu có |

Ví dụ quan sát trước khi nạp:

~~~bash
uname -r
lsmod
modinfo e1000e
modprobe --show-depends e1000e
modprobe -n -v e1000e
~~~

Tên module thực tế tùy phần cứng và bản phân phối. Tùy chọn -n của modprobe chạy chế độ dry-run, giúp xem hành động dự kiến mà không nạp module.

Trong môi trường thử nghiệm, sau khi xác định đúng module:

~~~bash
sudo modprobe e1000e
lsmod
dmesg | tail -n 40
~~~

modprobe tìm module trong cây module tương ứng với kernel đang chạy, đọc metadata dependency và cấu hình. Nếu module phụ thuộc module khác, modprobe có thể nạp dependency trước. Module cũng có thể được nạp tự động khi hệ thống phát hiện thiết bị hoặc subsystem yêu cầu alias tương ứng.

Để gỡ một module không còn được sử dụng:

~~~bash
sudo modprobe -r e1000e
lsmod
~~~

Nếu module đang giữ thiết bị, đang được filesystem sử dụng hoặc có module khác phụ thuộc, kernel có thể từ chối gỡ. Không nên gỡ driver của root filesystem, mạng quản trị hoặc thiết bị lưu trữ đang hoạt động. Gỡ sai thời điểm có thể làm mất kết nối, lỗi I/O hoặc treo hệ thống.

### modprobe và insmod

modprobe làm việc theo tên module và sử dụng metadata dependency, alias cùng cấu hình. Nó phù hợp cho vận hành thông thường.

insmod nhận đường dẫn file module cụ thể và yêu cầu kernel nạp file đó. Công cụ này không tự nạp dependency cần thiết. Nếu module cần symbol từ module khác chưa được nạp, thao tác có thể thất bại với lỗi unresolved symbol.

rmmod gỡ module theo tên. modprobe -r có thể xử lý dependency liên quan và thường phù hợp hơn khi module được quản lý bằng metadata.

### Cây module và initramfs

Cây module được tổ chức theo kernel release. Sau khi cài module mới vào đúng cây, cần cập nhật metadata bằng depmod để modprobe tìm được module và dependency. Một số bản phân phối tự chạy bước này trong quy trình cài gói.

initramfs là filesystem tạm thời được nạp vào RAM trong giai đoạn đầu khởi động. Nó có thể chứa module storage, filesystem, mã hóa hoặc thiết bị cần thiết để kernel truy cập root filesystem thật. Nếu module cần thiết không có trong initramfs và cũng không build-in, quá trình khởi động có thể không tìm thấy root device.

### Tự động nạp và cấu hình

udev hoặc cơ chế hotplug có thể yêu cầu nạp module khi phát hiện thiết bị có modalias phù hợp. Cấu hình modprobe trong /etc/modprobe.d/ có thể định nghĩa option, alias, blacklist hoặc install rule tùy bản phân phối.

Blacklisting một module có thể ngăn cơ chế tự động nạp theo một số đường đi, nhưng không phải cơ chế bảo vệ tuyệt đối trước người quản trị có quyền đặc quyền. Khi điều tra vì sao module vẫn được nạp, cần xem initramfs, alias, dependency và chính sách bootloader.

## ABI, phiên bản kernel và khả năng tương thích module

Module được biên dịch dựa trên header, cấu hình và symbol của một kernel cụ thể. Kernel Linux không cam kết giữ ổn định ABI nội bộ cho các module ngoài cây mã nguồn qua mọi phiên bản. API nội bộ có thể thay đổi khi cấu trúc, kiểu dữ liệu hoặc hàm được chỉnh sửa.

Các điểm cần kiểm tra:

- module được build cho đúng kernel release đang chạy;
- header và cấu hình build khớp kernel mục tiêu;
- symbol cần thiết được export và có phiên bản phù hợp nếu bật symbol versioning;
- kiến trúc CPU, compiler và các tùy chọn build tương thích;
- chữ ký module đáp ứng chính sách của kernel;
- module được cài vào đúng thư mục và metadata dependency đã cập nhật.

Nếu lưu ví dụ C ở phần trước thành sample.c, một Makefile tối thiểu dùng Kbuild có thể viết như sau:

~~~makefile
obj-m += sample.o
~~~

~~~bash
make -C /lib/modules/$(uname -r)/build M=$PWD modules
~~~

Lệnh này yêu cầu build system của kernel đang chạy build module trong thư mục hiện tại. Để cài vào cây module, cần quyền quản trị và thực hiện theo quy trình của bản phân phối; sau khi cài có thể cần chạy depmod. Trong môi trường sản xuất, nên đóng gói và quản lý phiên bản module cùng kernel thay vì sao chép file thủ công không có kiểm soát.

**DKMS** là một cơ chế được một số bản phân phối dùng để tự động build lại module ngoài cây mã nguồn cho các phiên bản kernel được cài đặt. DKMS không làm cho ABI nội bộ trở nên ổn định; nó chỉ tự động hóa một phần quy trình build và cài đặt.

## Bảo mật và độ tin cậy của mô-đun nhân

Module là mã có đặc quyền cao. Một module độc hại hoặc bị lỗi có thể đọc/ghi bộ nhớ kernel, can thiệp dữ liệu tiến trình, thay đổi luồng xử lý hoặc làm hệ thống ngừng hoạt động. Vì vậy, kiểm soát nguồn gốc và tính tương thích của module là một phần quan trọng của bảo mật hệ điều hành.

### Ký số module

Linux có thể kiểm tra chữ ký số của module khi nạp. Tùy cấu hình kernel, Secure Boot, lockdown và chính sách phân phối, hệ thống có thể yêu cầu module được ký bằng khóa được tin cậy.

Chữ ký giúp xác minh module đến từ người giữ khóa tương ứng và nội dung không bị thay đổi sau khi ký. Chữ ký không chứng minh mã không có lỗi, không có lỗ hổng hoặc an toàn với mọi cấu hình. Khóa ký cần được bảo vệ; quy trình build, ký, phân phối và thu hồi khóa phải được kiểm soát.

### Quyền nạp module và bề mặt tấn công

Trên Linux, nạp module thường yêu cầu quyền quản trị hoặc capability tương ứng, chẳng hạn CAP_SYS_MODULE nếu chính sách cho phép. Một số hệ thống vô hiệu hóa nạp module động sau khi boot hoặc giới hạn module được phép nạp. Container thông thường không nên được cấp quyền nạp module của host vì kernel được chia sẻ với host và các container khác.

Các biện pháp giảm rủi ro gồm:

- chỉ cài module từ nguồn đáng tin cậy và kiểm soát quy trình build;
- bật xác minh chữ ký khi mô hình triển khai yêu cầu;
- giới hạn quyền quản trị và quyền nạp module;
- loại bỏ module không cần thiết khỏi image và hệ thống;
- cập nhật kernel và driver để nhận bản vá;
- theo dõi kernel log, module lạ và thay đổi cấu hình;
- thử nghiệm module trong máy ảo hoặc thiết bị lab trước khi triển khai.

### Kernel taint

Linux có thể đánh dấu kernel là tainted khi xảy ra một số tình huống như nạp module proprietary hoặc out-of-tree, gặp lỗi nghiêm trọng hay sử dụng một tính năng có thể ảnh hưởng khả năng hỗ trợ. Trạng thái taint được thể hiện qua các cờ trong kernel và có thể xem trong log hoặc /proc/sys/kernel/tainted.

Taint không tự động có nghĩa kernel bị xâm nhập hay đang lỗi. Nó là tín hiệu cho biết trạng thái kernel có yếu tố cần cân nhắc khi debug, phân tích crash dump hoặc nhận hỗ trợ. Cần đọc đúng cờ và ngữ cảnh thay vì diễn giải mọi trạng thái taint giống nhau.

## So sánh module nhân với server user space

Một module và một server user space có thể cung cấp chức năng tương tự, nhưng vị trí chạy tạo ra khác biệt lớn.

| Tiêu chí | Kernel module | User-space server |
|---|---|---|
| Mức đặc quyền | Kernel mode | User mode, theo quyền được cấp |
| Không gian địa chỉ | Chia sẻ kernel address space | Address space riêng |
| Giao tiếp | Gọi API kernel và thao tác cấu trúc kernel | IPC, system call, shared memory hoặc socket |
| Cô lập lỗi | Hạn chế; lỗi có thể làm hỏng kernel | Tiến trình có thể crash riêng |
| Chi phí giao tiếp | Thường thấp hơn khi thao tác nội bộ kernel | Có thể tốn IPC và chuyển ngữ cảnh |
| Quản lý vòng đời | Phụ thuộc trạng thái sử dụng và dependency kernel | Có thể restart qua service manager |
| Quyền truy cập thiết bị | Qua API và cơ chế driver kernel | Qua capability, device node, IPC hoặc framework được cấp quyền |
| Rủi ro bảo mật | Mã có đặc quyền rất cao | Có thể áp dụng sandbox và least privilege |

Ví dụ, một filesystem trong kernel có thể xử lý VFS và page cache bằng các API nội bộ. Một filesystem server user space có thể nhận request qua IPC và quản lý dữ liệu riêng. Cách thứ hai có thể tăng cô lập nhưng cần xử lý giao thức, cache coherence, concurrency và phục hồi server. Không có một lựa chọn tối ưu cho mọi filesystem hoặc workload.

## Ví dụ phân tích: driver mạng bị lỗi

Giả sử máy chủ thường xuyên mất kết nối sau khi cập nhật driver mạng.

Trong một thiết kế monolithic, driver chạy trong kernel space. Một lỗi use-after-free trong xử lý packet có thể làm corrupt bộ nhớ kernel, gây kernel panic hoặc treo hệ thống. Log có thể cho thấy stack trace trong driver, nhưng nguyên nhân gốc có thể là race condition giữa interrupt handler và đường gỡ thiết bị.

Trong một thiết kế microkernel, driver mạng có thể là server user space. Nếu server crash, kernel có thể tiếp tục chạy và service manager có thể khởi động lại driver. Tuy nhiên, kết nối đang xử lý có thể bị mất; request đang chờ cần timeout hoặc phục hồi; trạng thái thiết bị và queue cần được khởi tạo lại. Cô lập lỗi giúp giảm phạm vi ảnh hưởng, nhưng không đảm bảo người dùng không nhận thấy gián đoạn.

Khi điều tra, cần xác định:

1. lỗi xuất hiện trong driver, kernel core hay user-space server;
2. có stack trace, panic, watchdog event hoặc process crash không;
3. lỗi có liên quan đến thiết bị, firmware, interrupt, DMA hay tải packet;
4. phiên bản kernel, module, firmware và cấu hình có thay đổi không;
5. có thể tái hiện trong lab bằng workload và thiết bị tương đương không;
6. biện pháp rollback hoặc cập nhật driver có thể triển khai an toàn ra sao.

## Những hiểu lầm thường gặp

- **“Monolithic kernel là một khối không thể mở rộng.”** Nhân nguyên khối vẫn có thể chia subsystem và hỗ trợ module nạp động.
- **“Linux có module nên là microkernel.”** Linux vẫn là monolithic kernel; module được nạp vào kernel space.
- **“Module chạy riêng như một tiến trình.”** Loadable module chia sẻ không gian địa chỉ và đặc quyền của kernel.
- **“Microkernel không có driver trong kernel.”** Microkernel thường chuyển nhiều driver ra user space, nhưng vẫn có cơ chế và một số thành phần cần chạy với đặc quyền.
- **“Microkernel luôn chậm.”** IPC có chi phí, nhưng hiệu năng phụ thuộc thiết kế, đường đi dữ liệu và workload.
- **“Hybrid là một định nghĩa kỹ thuật duy nhất.”** Nhãn hybrid được dùng khác nhau; cần xem ranh giới đặc quyền thực tế.
- **“Driver user space không thể gây sự cố.”** Driver server crash có thể làm mất thiết bị, mất kết nối hoặc hỏng trạng thái dù kernel còn chạy.
- **“Ký module đồng nghĩa module an toàn.”** Chữ ký xác minh nguồn gốc và tính toàn vẹn, không chứng minh chất lượng hoặc không có lỗ hổng.
- **“Có thể gỡ mọi module khi hệ thống đang chạy.”** Module đang được sử dụng hoặc có dependency có thể không gỡ được; gỡ sai driver có thể làm mất thiết bị hoặc I/O.

## Ghi nhớ

Nhân hệ điều hành quản lý tài nguyên và cung cấp các thao tác đặc quyền qua system call. Kiến trúc monolithic đặt phần lớn dịch vụ cốt lõi trong kernel space, giúp các subsystem gọi trực tiếp nhau nhưng làm tăng phạm vi ảnh hưởng khi mã kernel bị lỗi. Microkernel giữ cơ chế tối thiểu trong kernel và chuyển nhiều dịch vụ sang user space, cải thiện cô lập và khả năng phục hồi nhưng đòi hỏi IPC, giao thức và quản lý trạng thái cẩn thận. Hybrid kết hợp các cách tổ chức tùy mục tiêu và đường đi thực tế.

Kernel module là cơ chế mở rộng mã nhân theo nhu cầu. Linux là monolithic kernel có hỗ trợ module; loadable module sau khi nạp vẫn chạy với đặc quyền kernel. Quản trị module cần hiểu dependency, symbol, kernel release, initramfs, chữ ký, quyền nạp và điều kiện gỡ an toàn. Khi đánh giá kiến trúc, hãy cân bằng hiệu năng, độ tin cậy, bảo mật, khả năng bảo trì và yêu cầu workload cụ thể.
