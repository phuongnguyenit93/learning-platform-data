# Cơ chế, chính sách và các đánh đổi khi thiết kế hệ điều hành

Một hệ điều hành phải chia sẻ CPU, bộ nhớ, thiết bị lưu trữ và thiết bị vào/ra cho nhiều chương trình cùng lúc. Nó cần cho phép ứng dụng sử dụng tài nguyên thuận tiện, đồng thời ngăn một chương trình làm hỏng dữ liệu của chương trình khác hoặc chiếm dụng toàn bộ máy. Để thực hiện điều đó, hệ điều hành cung cấp các **cơ chế (mechanisms)**: những công cụ nền tảng để thực hiện một chức năng. Trên các cơ chế ấy, hệ điều hành áp dụng **chính sách (policies)**: các quy tắc quyết định ai được dùng tài nguyên, dùng khi nào và dùng bao nhiêu.

Ví dụ, bộ lập lịch có cơ chế chuyển ngữ cảnh, timer interrupt và hàng đợi runnable. Chính sách lập lịch quyết định luồng nào chạy tiếp theo, theo độ ưu tiên, thời hạn hay mức công bằng. Cơ chế và chính sách thường được tách riêng để có thể thay đổi cách phân bổ tài nguyên mà không phải viết lại phần thực thi cơ bản.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối tiến trình, luồng, CPU, bộ nhớ, hệ thống tệp, thiết bị, mạng và bảo vệ tài nguyên. Ta sẽ xem cách các quyết định thiết kế tạo ra những đánh đổi giữa hiệu năng, công bằng, độ trễ, độ tin cậy, bảo mật, tính linh hoạt và chi phí triển khai.

## 1. Cơ chế và chính sách: hai câu hỏi khác nhau

**Cơ chế** trả lời câu hỏi: *Hệ điều hành có khả năng thực hiện điều gì và thực hiện bằng cách nào?* Cơ chế gồm các thao tác và cấu trúc dữ liệu cho phép kernel kiểm soát tài nguyên.

**Chính sách** trả lời câu hỏi: *Hệ điều hành nên chọn phương án nào trong những phương án có thể thực hiện?* Chính sách thể hiện mục tiêu và quy tắc phân bổ.

| Thành phần | Cơ chế | Chính sách |
|---|---|---|
| CPU | Timer interrupt, context switch, run queue | Round-robin, ưu tiên, fair scheduling, deadline |
| Bộ nhớ | Page table, TLB, page fault handler, allocator | Trang nào được giữ, trang nào bị thay thế, mức overcommit |
| Lưu trữ | Block I/O, cache, queue, filesystem interface | Thứ tự I/O, cache eviction, quota và cách phân bổ dung lượng |
| Bảo vệ | User/kernel mode, privilege check, page permission | Ai được đọc, ghi, thực thi hoặc quản trị tài nguyên nào |
| Mạng | Socket, packet queue, routing hook | Chính sách firewall, QoS, giới hạn tốc độ và ưu tiên traffic |

Ví dụ: timer interrupt cho phép kernel lấy lại quyền điều khiển CPU sau một khoảng thời gian. Đó là cơ chế. Chọn luồng nào được chạy tiếp theo là chính sách. Nếu thay Round-robin bằng một chính sách ưu tiên, cơ chế timer và context switch vẫn có thể được tái sử dụng.

### Vì sao cần tách hai phần?

- **Dễ thay đổi:** có thể thử chính sách mới mà không viết lại cơ chế quản lý ngắt hoặc chuyển ngữ cảnh.
- **Dễ kiểm chứng:** cơ chế có thể được kiểm tra về tính đúng đắn và an toàn; chính sách được đánh giá theo mục tiêu như công bằng hoặc độ trễ.
- **Tái sử dụng:** cùng một cơ chế có thể hỗ trợ nhiều chính sách hoặc nhiều lớp ứng dụng.
- **Dễ mở rộng:** hệ điều hành có thể bổ sung chính sách theo loại workload, phần cứng hoặc yêu cầu triển khai.

Tuy vậy, ranh giới không phải lúc nào cũng tuyệt đối. Một chính sách có thể cần hỗ trợ từ cơ chế mới; một cơ chế được thiết kế với giả định nhất định có thể giới hạn các chính sách có thể triển khai. Tách lớp là nguyên tắc thiết kế để quản lý sự phụ thuộc, không phải quy tắc rằng hai phần không bao giờ ảnh hưởng nhau.

## 2. Các mục tiêu nền tảng của hệ điều hành

Thiết kế hệ điều hành thường phải cân bằng nhiều mục tiêu:

1. **Trừu tượng hóa (abstraction):** cung cấp giao diện thống nhất để ứng dụng không cần điều khiển trực tiếp từng chi tiết phần cứng.
2. **Quản lý tài nguyên:** phân bổ và thu hồi CPU, RAM, thiết bị và dung lượng lưu trữ.
3. **Bảo vệ và cô lập:** ngăn tiến trình truy cập trái phép hoặc ảnh hưởng ngoài phạm vi được phép.
4. **Chia sẻ có kiểm soát:** cho phép các tiến trình trao đổi dữ liệu và dùng chung tài nguyên khi có quyền.
5. **Hiệu năng:** giảm chi phí hệ thống, tận dụng phần cứng và giữ thông lượng cao.
6. **Khả năng đáp ứng:** giới hạn thời gian chờ và giữ độ trễ trong phạm vi chấp nhận được.
7. **Độ tin cậy và khả năng phục hồi:** xử lý lỗi thiết bị, lỗi tiến trình và lỗi phần mềm mà không làm hỏng toàn bộ hệ thống.
8. **Tính di động và tương thích:** hỗ trợ nhiều nền tảng, ứng dụng và giao diện đã tồn tại.
9. **Khả năng quản trị:** cho phép quan sát, cấu hình, cập nhật và chẩn đoán hệ thống.

Không có một thiết kế tối ưu cho mọi workload. Hệ điều hành máy chủ ưu tiên thông lượng và khả năng phục vụ nhiều kết nối; hệ điều hành nhúng có thể ưu tiên kích thước nhỏ và thời gian đáp ứng xác định; hệ điều hành desktop cần phản hồi tốt cho tương tác người dùng; hệ điều hành thời gian thực chú trọng deadline.

## 3. Abstraction và ranh giới giữa ứng dụng với kernel

Hệ điều hành che giấu nhiều chi tiết phần cứng sau các đối tượng và giao diện ổn định:

- Tiến trình và luồng đại diện cho đơn vị thực thi.
- Không gian địa chỉ ảo đại diện cho bộ nhớ mà chương trình có thể sử dụng.
- File và file descriptor đại diện cho dữ liệu và nhiều loại tài nguyên vào/ra.
- Socket đại diện cho endpoint giao tiếp mạng.
- System call cung cấp điểm vào kernel để yêu cầu dịch vụ đặc quyền.

Ứng dụng thường chạy ở **user mode** với quyền hạn hạn chế. Kernel chạy ở **kernel mode** với quyền truy cập đặc quyền hơn. Khi ứng dụng cần thao tác như tạo tiến trình, đọc file hoặc gửi dữ liệu qua socket, nó gọi API thư viện; thư viện có thể thực hiện một system call để chuyển quyền điều khiển vào kernel.

```mermaid
flowchart TD
    A["Ứng dụng: user mode"] --> B["API thư viện / runtime"]
    B --> C["System call instruction"]
    C --> D["Kernel entry: kiểm tra tham số và quyền"]
    D --> E["Kernel subsystem / driver"]
    E --> F["Thiết bị hoặc tài nguyên hệ thống"]
    F --> G["Kết quả / trạng thái lỗi"]
    G --> H["Trả về user mode"]
```

System call là ranh giới bảo vệ và dịch vụ. Kernel phải kiểm tra con trỏ, kích thước, quyền truy cập và trạng thái tài nguyên trước khi thao tác. Không thể tin rằng tham số do ứng dụng gửi luôn hợp lệ, vì ứng dụng có thể có lỗi hoặc cố ý gửi dữ liệu độc hại.

### Đánh đổi của abstraction

Abstraction giúp ứng dụng dễ viết và dễ chuyển giữa phần cứng, nhưng lớp trừu tượng có thể che mất đặc tính hiệu năng hoặc giới hạn của thiết bị. Ví dụ, `read()` cung cấp giao diện đọc file thống nhất, nhưng thời gian thực hiện có thể khác rất nhiều giữa dữ liệu đã có trong page cache, dữ liệu trên SSD và dữ liệu từ filesystem mạng.

Thiết kế tốt cần giao diện đủ ổn định để ứng dụng dùng được, đồng thời cung cấp công cụ quan sát hoặc API chuyên biệt khi ứng dụng cần kiểm soát hiệu năng sâu hơn.

## 4. Bảo vệ, đặc quyền và cô lập

Một hệ điều hành đa nhiệm cần bảo vệ tiến trình khỏi nhau và bảo vệ kernel khỏi mã ứng dụng. Một số cơ chế cốt lõi:

- **Privilege levels:** phân biệt chế độ thực thi user và kernel; một số kiến trúc có nhiều mức đặc quyền hơn.
- **Memory protection:** page table và quyền trang giới hạn vùng nhớ tiến trình có thể đọc, ghi hoặc thực thi.
- **Process isolation:** mỗi tiến trình có không gian địa chỉ riêng; việc chia sẻ phải thông qua cơ chế được kiểm soát.
- **Access control:** kiểm tra danh tính, quyền sở hữu, nhóm, ACL hoặc capability trước khi cấp quyền.
- **Privilege separation:** chia thành phần đặc quyền và không đặc quyền để giảm tác động khi một thành phần bị xâm nhập.

### Cơ chế kiểm tra quyền và chính sách cấp quyền

Kernel có thể cung cấp cơ chế kiểm tra quyền đọc/ghi file. Chính sách xác định người dùng hoặc nhóm nào được đọc, ghi, thực thi file đó. Trong mô hình capability, tiến trình nhận một capability đại diện quyền trên một đối tượng; quyền được giới hạn bởi capability mà tiến trình đang sở hữu.

Một thiết kế bảo vệ cần xét cả tính đúng đắn lẫn khả năng sử dụng. Kiểm tra quyền quá lỏng tạo lỗ hổng; kiểm tra quá phức tạp có thể tăng chi phí, gây khó cấu hình hoặc làm ứng dụng khó vận hành. Nguyên tắc **least privilege** (đặc quyền tối thiểu) giảm quyền được cấp xuống mức cần thiết cho nhiệm vụ.

## 5. CPU scheduling: cơ chế lập lịch và chính sách phân bổ

Scheduler chọn task runnable tiếp theo để chạy trên CPU. Cơ chế thường gồm run queue, timer interrupt, context switch, trạng thái task, đồng hồ và bộ theo dõi CPU affinity. Chính sách quyết định thứ tự và thời lượng CPU dành cho từng task.

Các mục tiêu lập lịch có thể xung đột:

- **Throughput:** số công việc hoàn thành trong một đơn vị thời gian.
- **Turnaround time:** thời gian từ lúc công việc được nhận đến khi hoàn thành.
- **Response time:** thời gian từ lúc có yêu cầu đến khi có phản hồi đầu tiên.
- **Waiting time:** tổng thời gian task chờ trong hàng đợi runnable.
- **Fairness:** mức công bằng khi chia CPU giữa các task.
- **Deadline:** thời điểm công việc cần hoàn thành.

### Một số chính sách lập lịch

| Chính sách | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| First-Come, First-Served (FCFS) | Chạy theo thứ tự đến, thường đến khi hoàn tất hoặc chờ I/O | Đơn giản, ít overhead | Công việc dài có thể làm công việc ngắn phải chờ lâu |
| Shortest Job First (SJF) | Chọn công việc có burst CPU dự kiến ngắn nhất | Tối ưu waiting time trung bình trong mô hình lý tưởng không preemptive khi các job cùng sẵn sàng và thời gian burst đã biết | Khó biết trước burst; có thể gây starvation cho job dài |
| Round-Robin (RR) | Mỗi task nhận một time quantum rồi nhường lượt nếu chưa xong | Phản hồi tốt cho chia sẻ thời gian | Quantum quá ngắn tăng context switch; quá dài gần FCFS |
| Priority scheduling | Chọn task theo mức ưu tiên | Phù hợp phân biệt mức quan trọng | Task ưu tiên thấp có thể starvation |
| Multilevel feedback queue | Task di chuyển giữa các queue theo hành vi và lịch sử CPU | Linh hoạt cho workload hỗn hợp | Nhiều tham số, khó dự đoán và tinh chỉnh |
| Fair scheduling | Phân chia CPU theo trọng số và mức sử dụng tích lũy | Cân bằng tài nguyên giữa nhóm/task | Không tự bảo đảm deadline cứng |
| Real-time scheduling | Lập lịch theo deadline hoặc mức ưu tiên thời gian thực | Hỗ trợ yêu cầu thời gian xác định | Cần admission control và phân tích khả năng đáp ứng |

### Time quantum và overhead

Round-Robin minh họa một đánh đổi rõ ràng. Quantum ngắn giúp task tương tác được phục vụ thường xuyên, nhưng làm tăng số lần context switch. Quantum dài giảm overhead nhưng task mới có thể chờ lâu hơn.

Nếu quantum là \(q\), thời gian context switch là \(c\), tỷ lệ thời gian overhead do chuyển ngữ cảnh trong một chu kỳ chạy gần đúng có thể được hình dung là:

\[
Overhead\ ratio \approx \frac{c}{q+c}
\]

Đây là mô hình đơn giản, không tính các yếu tố khác như cache miss sau chuyển ngữ cảnh hoặc chi phí scheduler. Nó cho thấy khi \(q\) quá nhỏ so với \(c\), phần thời gian dành cho công việc hữu ích giảm.

### Starvation và priority inversion

**Starvation** xảy ra khi task liên tục không được cấp tài nguyên vì các task khác luôn được ưu tiên. Một cách giảm starvation là aging: tăng dần ưu tiên của task chờ lâu.

**Priority inversion** xảy ra khi task ưu tiên cao phải chờ khóa do task ưu tiên thấp đang giữ, trong khi task ưu tiên trung bình liên tục chiếm CPU khiến task thấp không thể chạy để nhả khóa. Priority inheritance cho phép tạm nâng ưu tiên của task đang giữ khóa để nó hoàn thành critical section và giải phóng khóa.

## 6. Quản lý bộ nhớ: cơ chế ánh xạ và chính sách sử dụng

Memory management cung cấp không gian địa chỉ ảo, cấp phát trang, ánh xạ đến RAM hoặc storage, bảo vệ quyền truy cập và thu hồi bộ nhớ.

### Cơ chế

- Page table ánh xạ địa chỉ ảo sang địa chỉ vật lý và lưu quyền truy cập.
- TLB cache các bản dịch gần đây để giảm chi phí page-table walk.
- Page fault đưa quyền điều khiển vào kernel khi mapping không thể đáp ứng ngay.
- Allocator quản lý vùng nhớ và cấp phát/thu hồi các block hoặc page.
- Copy-on-write trì hoãn sao chép trang cho đến khi có thao tác ghi cần bản sao riêng.

### Chính sách

- Quyết định trang nào được giữ trong RAM và trang nào bị reclaim.
- Chọn trang thay thế khi thiếu khung trang.
- Điều chỉnh mức overcommit và giới hạn bộ nhớ.
- Cân bằng bộ nhớ giữa NUMA nodes hoặc giữa các nhóm cgroup.
- Chọn hành vi khi áp lực bộ nhớ tăng: reclaim, swap, throttling hoặc OOM handling.

Ví dụ, page fault handler là cơ chế. Chọn trang nào bị đẩy khỏi RAM theo một chính sách gần LRU là quyết định chính sách. Cùng cơ chế page table có thể hỗ trợ nhiều chiến lược reclaim khác nhau.

### Đánh đổi khi quản lý bộ nhớ

- Cấp phát nhanh có thể làm phân mảnh hoặc tăng bộ nhớ dư thừa.
- Giữ nhiều trang trong RAM cải thiện cache hit nhưng làm giảm phần RAM còn lại cho workload khác.
- Swap giúp duy trì hệ thống khi thiếu RAM nhưng có thể tăng độ trễ rất lớn.
- Overcommit tăng khả năng tận dụng bộ nhớ nhưng có rủi ro OOM khi nhiều tiến trình cùng chạm đến vùng đã cấp phát ảo.
- NUMA locality cải thiện độ trễ nếu task truy cập bộ nhớ gần CPU, nhưng cân bằng bộ nhớ có thể làm phức tạp chính sách phân bổ.

## 7. File system và lưu trữ: tính nhất quán so với hiệu năng

Hệ điều hành cung cấp file, directory, permission, file descriptor và thao tác đọc/ghi như một abstraction cho nhiều loại thiết bị lưu trữ. Filesystem quản lý metadata, block dữ liệu, cấp phát không gian và phục hồi sau crash.

### Cơ chế

- VFS cung cấp giao diện thống nhất cho nhiều filesystem.
- Inode hoặc cấu trúc tương đương lưu metadata của file.
- Buffer/page cache giữ dữ liệu gần CPU để giảm truy cập thiết bị.
- I/O scheduler và block layer xếp hàng yêu cầu đọc/ghi.
- Journal hoặc copy-on-write metadata hỗ trợ phục hồi sau crash theo thiết kế filesystem.
- `fsync()` và các API liên quan cho phép ứng dụng yêu cầu đồng bộ dữ liệu/metadata theo hợp đồng hệ thống.

### Chính sách

- Cách phân bổ block và inode.
- Cách chọn dữ liệu cache và thời điểm ghi xuống thiết bị.
- Thứ tự hoặc mức ưu tiên của các yêu cầu I/O.
- Quota dung lượng và inode cho người dùng hoặc nhóm.
- Mức độ đồng bộ và bảo đảm durability mà ứng dụng yêu cầu.

### Write-back và durability

Cache write-back có thể tăng hiệu năng bằng cách gom nhiều lần ghi và trì hoãn flush. Tuy nhiên, nếu mất điện hoặc hệ thống crash trước khi dữ liệu được ghi bền vững, dữ liệu mới có thể mất. Ứng dụng cần hiểu sự khác nhau giữa “lệnh ghi đã trả về” và “dữ liệu đã được bảo đảm bền vững theo hợp đồng lưu trữ”.

`fsync()` thường được dùng để yêu cầu đồng bộ dữ liệu file và metadata cần thiết; việc tạo hoặc đổi tên file có thể còn cần đồng bộ thư mục để bảo đảm cập nhật tên được lưu bền vững trên một số hệ thống. Chi tiết phụ thuộc filesystem, thiết bị, mount option và hợp đồng API. Không nên giả định mọi lần `write()` thành công đều đồng nghĩa dữ liệu đã nằm bền vững trên media.

## 8. I/O và driver: giao diện thống nhất, thiết bị khác nhau

Thiết bị có tốc độ, giao thức và khả năng khác nhau. Driver che giấu chi tiết thiết bị, còn kernel cung cấp giao diện chung để ứng dụng dùng file, socket hoặc device interface.

Một luồng I/O điển hình:

1. Ứng dụng gọi API như `read()`, `write()` hoặc gửi request qua socket.
2. Kernel kiểm tra tham số và quyền.
3. Subsystem tương ứng tạo request và đưa vào hàng đợi.
4. Driver lập trình thiết bị hoặc gửi lệnh qua bus.
5. Thiết bị hoàn tất và phát interrupt hoặc được polling.
6. Kernel cập nhật trạng thái, đánh thức task hoặc hoàn tất I/O bất đồng bộ.

### Đánh đổi đồng bộ và bất đồng bộ

- **Synchronous I/O:** thread chờ kết quả trước khi tiếp tục; mô hình dễ hiểu nhưng có thể giữ thread ở trạng thái chờ.
- **Asynchronous I/O:** ứng dụng gửi yêu cầu rồi tiếp tục làm việc khác; khi hoàn tất, hệ thống thông báo qua completion queue, callback hoặc cơ chế tương ứng.
- **Polling:** ứng dụng hoặc kernel kiểm tra trạng thái định kỳ; có thể giảm độ trễ nhưng tiêu tốn CPU nếu polling quá thường xuyên.
- **Interrupt-driven I/O:** thiết bị báo khi có sự kiện; tiết kiệm CPU khi sự kiện thưa nhưng có chi phí xử lý ngắt và có thể tạo overhead khi sự kiện dày đặc.

Không có một mô hình tốt nhất cho mọi thiết bị. Workload thông lượng cao có thể hưởng lợi từ batching hoặc polling; workload tương tác thường cần độ trễ thấp và tài nguyên CPU hợp lý.

## 9. IPC và đồng bộ: chia sẻ dữ liệu có kiểm soát

Các tiến trình cần trao đổi dữ liệu qua IPC (Inter-Process Communication). Hệ điều hành có thể cung cấp pipe, socket, message queue, shared memory, signal và synchronization primitive.

| Cơ chế IPC | Đặc điểm | Đánh đổi |
|---|---|---|
| Pipe | Luồng byte giữa các tiến trình có quan hệ hoặc được nối qua file descriptor | Đơn giản, thường phù hợp pipeline; không giữ ranh giới message |
| Unix domain socket | Giao tiếp cục bộ theo socket API | Hỗ trợ giao tiếp hai chiều và truyền file descriptor; có overhead kernel copy tùy đường đi |
| TCP/UDP socket | Giao tiếp qua mạng hoặc loopback | Phù hợp client-server; cần xử lý framing, lỗi mạng và bảo mật |
| Message queue | Trao đổi thông điệp có ranh giới | Tách rời thời gian hoạt động; cần quản lý queue capacity và thứ tự |
| Shared memory | Nhiều tiến trình truy cập vùng nhớ chung | Tốc độ cao, ít copy; cần đồng bộ và bảo vệ truy cập |
| Signal | Thông báo sự kiện bất đồng bộ | Gọn cho sự kiện đơn giản; payload và khả năng xếp hàng có giới hạn tùy loại |

Shared memory giảm chi phí sao chép nhưng tăng trách nhiệm đồng bộ. Mutex, semaphore, condition variable và atomic operation là các cơ chế phối hợp truy cập. Chính sách đồng bộ quyết định khóa nào bảo vệ dữ liệu, thứ tự truy cập và cách xử lý khi tranh chấp.

Đánh đổi thường gặp:

- Khóa lớn dễ thiết kế nhưng làm giảm song song.
- Khóa nhỏ tăng song song nhưng làm tăng độ phức tạp và nguy cơ deadlock.
- Lock-free có thể giảm một số dạng blocking nhưng khó chứng minh đúng và vẫn có thể gặp contention trên cache line.
- Message passing tăng ranh giới cô lập và dễ phân tán nhưng có chi phí serialize, queue và truyền dữ liệu.

### Deadlock và cách hệ điều hành xử lý

Deadlock xảy ra khi một nhóm task chờ tài nguyên do các task khác trong cùng nhóm đang giữ, khiến không task nào có thể tiếp tục. Mô hình kinh điển nêu bốn điều kiện cần cùng tồn tại:

1. **Mutual exclusion:** ít nhất một tài nguyên chỉ có thể được một task sử dụng tại một thời điểm.
2. **Hold and wait:** task đang giữ tài nguyên tiếp tục chờ thêm tài nguyên khác.
3. **No preemption:** tài nguyên không thể bị thu hồi tùy ý; task phải tự nhả.
4. **Circular wait:** tồn tại chu trình task, mỗi task chờ tài nguyên do task kế tiếp giữ.

Các chiến lược xử lý gồm:

- **Prevention:** thiết kế để ít nhất một điều kiện cần không thể xảy ra, ví dụ áp dụng thứ tự khóa toàn cục để tránh circular wait.
- **Avoidance:** chỉ cấp tài nguyên nếu trạng thái sau cấp phát vẫn an toàn; cần biết hoặc ước lượng nhu cầu tối đa của task.
- **Detection and recovery:** cho phép deadlock xảy ra, phát hiện chu trình rồi hủy task hoặc thu hồi tài nguyên theo chính sách.
- **Ignore:** với một số hệ thống mục đích chung, chi phí phòng tránh/kiểm tra liên tục có thể lớn hơn xác suất xảy ra; ứng dụng và quản trị viên chịu trách nhiệm xử lý một số tình huống treo.

Mỗi chiến lược có chi phí và mức đảm bảo khác nhau. Thứ tự khóa có thể làm thiết kế khó mở rộng; avoidance đòi hỏi thông tin trước; detection cần cấu trúc theo dõi; bỏ qua deadlock giữ cơ chế đơn giản nhưng có thể để ứng dụng bị treo.

## 10. Kiến trúc kernel: monolithic, microkernel và hybrid

Kernel có thể tổ chức các thành phần theo nhiều kiến trúc. Đây là một quyết định thiết kế ảnh hưởng đến hiệu năng, độ tin cậy, tính mô-đun và khả năng bảo trì.

### Monolithic kernel

Nhiều dịch vụ hệ điều hành như scheduler, memory management, filesystem, network stack và driver chạy trong không gian kernel. Giao tiếp nội bộ thường trực tiếp và ít chuyển miền hơn.

Ưu điểm:

- Hiệu năng cao trong nhiều đường gọi nội bộ.
- Giao tiếp giữa subsystem nhanh và linh hoạt.
- Có thể tối ưu sâu cho phần cứng và workload.

Hạn chế:

- Lỗi trong driver hoặc subsystem có thể làm sập toàn kernel.
- Cơ sở mã lớn, phụ thuộc giữa các thành phần phức tạp.
- Ranh giới bảo vệ giữa các module trong kernel ít hơn so với dịch vụ user space.

### Microkernel

Microkernel giữ một tập chức năng tối thiểu trong kernel, thường gồm lập lịch cơ bản, quản lý địa chỉ và IPC nền tảng. Driver, filesystem hoặc dịch vụ khác có thể chạy ở user space và giao tiếp qua message passing.

Ưu điểm:

- Cô lập lỗi tốt hơn giữa các dịch vụ.
- Thành phần có ranh giới rõ và có thể khởi động lại riêng.
- Kernel nhỏ hơn, có thể giảm bề mặt mã đặc quyền.

Hạn chế:

- Giao tiếp qua IPC và chuyển miền có thể tăng chi phí.
- Thiết kế giao thức nội bộ phức tạp hơn.
- Cần xử lý lỗi dịch vụ và đồng bộ giữa nhiều thành phần.

### Hybrid kernel

Hybrid kết hợp ý tưởng từ hai hướng: giữ nhiều subsystem trong kernel để đạt hiệu năng, nhưng tổ chức module và giao diện theo cách có cấu trúc hơn. Ranh giới “hybrid” thay đổi theo hệ điều hành; đây không phải một định nghĩa kỹ thuật duy nhất.

| Tiêu chí | Monolithic | Microkernel | Hybrid |
|---|---|---|---|
| Phần chạy kernel mode | Nhiều subsystem | Tập tối thiểu | Tùy thiết kế, thường nhiều subsystem |
| Giao tiếp nội bộ | Gọi trực tiếp trong kernel | IPC qua ranh giới dịch vụ | Kết hợp |
| Cô lập lỗi driver | Thường thấp hơn | Có thể cao hơn nếu driver ở user space | Tùy vị trí driver |
| Overhead giao tiếp | Thường thấp | Có thể cao hơn | Trung gian hoặc tùy đường đi |
| Độ phức tạp | Phụ thuộc mức tích hợp | Phức tạp về IPC và phân tán dịch vụ | Phức tạp do kết hợp nhiều mô hình |

Không thể kết luận kiến trúc nào luôn nhanh hoặc an toàn hơn. Hiệu quả phụ thuộc cách triển khai, driver, phần cứng, workload và chất lượng thiết kế giao diện.

## 11. Phân bổ tài nguyên và công bằng

Hệ điều hành thường phục vụ nhiều người dùng, tiến trình và nhóm workload. Nếu chỉ tối đa hóa throughput tổng thể, một workload tương tác có thể bị chậm vì một batch job chiếm CPU hoặc I/O. Nếu ưu tiên tuyệt đối độ trễ tương tác, throughput batch có thể giảm.

Các chính sách phân bổ thường gồm:

- **Priority:** phân biệt mức quan trọng của task.
- **Quota:** giới hạn tổng CPU, RAM, I/O hoặc dung lượng của nhóm.
- **Reservation:** dành trước một phần năng lực cho workload quan trọng.
- **Fair sharing:** phân bổ theo trọng số hoặc mức sử dụng tích lũy.
- **Admission control:** từ chối hoặc trì hoãn công việc mới khi không còn đủ năng lực đáp ứng mục tiêu.
- **Isolation:** giới hạn tác động của workload này lên workload khác.

### Công bằng không đồng nghĩa chia đều

Một dịch vụ quan trọng có thể được cấp trọng số CPU cao hơn batch job. Một nhóm người dùng có thể được cấp quota riêng. Chính sách hợp lý cần minh bạch về mục tiêu: công bằng giữa người dùng, giữa container, giữa tiến trình hay giữa loại dịch vụ. Những cách định nghĩa công bằng khác nhau có thể tạo kết quả khác nhau.

## 12. Độ tin cậy, phục hồi và xử lý lỗi

Hệ điều hành phải đối mặt với lỗi phần cứng, driver, tiến trình, bộ nhớ và thiết bị. Cơ chế phát hiện và cô lập lỗi giúp giới hạn phạm vi ảnh hưởng; chính sách quyết định phản ứng khi lỗi xuất hiện.

| Tình huống | Cơ chế | Chính sách hoặc quyết định |
|---|---|---|
| Tiến trình truy cập vùng nhớ không hợp lệ | MMU phát hiện vi phạm quyền, kernel nhận exception | Gửi signal, kết thúc tiến trình hoặc xử lý theo cơ chế bảo vệ |
| Thiếu bộ nhớ | Page reclaim, swap, OOM notification/handler | Thu hồi cache, giới hạn nhóm hoặc chọn tiến trình bị kết thúc |
| Thiết bị I/O không phản hồi | Timeout, interrupt/error status, reset path | Retry, reset thiết bị, đánh dấu lỗi hoặc chuyển sang degraded mode |
| Filesystem crash | Journal hoặc cơ chế phục hồi metadata | Replay journal, kiểm tra filesystem hoặc mount chế độ hạn chế |
| Driver lỗi | Exception, watchdog hoặc cơ chế phát hiện treo | Restart driver nếu kiến trúc hỗ trợ, reset thiết bị hoặc khởi động lại hệ thống |

Retry có thể khôi phục một lỗi tạm thời nhưng cũng có thể làm tình trạng quá tải nặng hơn. Restart có thể phục hồi dịch vụ nhưng làm mất trạng thái chưa ghi bền vững. Hệ thống cần xác định điều gì được bảo đảm trước khi thực hiện hành động phục hồi.

### Fail-closed và fail-open

Trong một số tình huống bảo mật, hệ thống phải chọn phản ứng khi không thể kiểm tra quyền hoặc chính sách:

- **Fail-closed:** từ chối truy cập khi không thể xác minh; ưu tiên bảo mật.
- **Fail-open:** cho phép hoạt động để duy trì khả năng phục vụ; có thể giảm bảo vệ.

Ví dụ, nếu dịch vụ kiểm tra quyền không phản hồi, một hệ thống lưu trữ nhạy cảm thường nên từ chối thao tác ghi. Một dịch vụ công cộng ít nhạy cảm có thể chọn cơ chế suy giảm khác. Lựa chọn phải dựa trên mức độ rủi ro và yêu cầu nghiệp vụ.

## 13. Bảo mật và nguyên tắc thiết kế đặc quyền tối thiểu

Một kernel có quyền kiểm soát toàn bộ máy, nên lỗi bảo mật trong kernel có phạm vi ảnh hưởng lớn. Thiết kế bảo vệ cần giảm lượng mã chạy với quyền cao và giới hạn quyền của từng thành phần.

Một số nguyên tắc:

- **Least privilege:** chỉ cấp quyền cần thiết cho nhiệm vụ.
- **Complete mediation:** kiểm tra quyền tại các điểm truy cập cần thiết, không dựa vào một lần kiểm tra cũ nếu trạng thái có thể thay đổi.
- **Defense in depth:** dùng nhiều lớp bảo vệ độc lập, chẳng hạn user/kernel isolation, permissions, sandbox và firewall.
- **Secure defaults:** cấu hình mặc định nên hạn chế quyền và bề mặt tấn công.
- **Fail securely:** lỗi kiểm tra quyền không được âm thầm biến thành cho phép truy cập.
- **Small trusted computing base:** giảm thành phần phải tin cậy tuyệt đối.

Các cơ chế như system call validation, page permission, privilege separation và sandbox tạo nền tảng thực thi. Chính sách quyền người dùng, capability, namespace và security module xác định cách các cơ chế đó được áp dụng.

## 14. Tính di động, tương thích và khả năng bảo trì

Hệ điều hành phải hỗ trợ nhiều thế hệ phần cứng, driver và ứng dụng. Một API ổn định giúp ứng dụng chạy qua nhiều phiên bản, nhưng duy trì tương thích có thể buộc kernel giữ hành vi cũ hoặc mang theo nhiều nhánh xử lý.

Các đánh đổi:

- **Tương thích ngược:** bảo vệ ứng dụng cũ nhưng tăng chi phí bảo trì và giới hạn thay đổi thiết kế.
- **API nhỏ và ổn định:** dễ học, dễ triển khai; có thể thiếu chức năng đặc thù của phần cứng mới.
- **Module hóa:** giảm phụ thuộc và hỗ trợ thay thế thành phần; cần quản lý giao diện và phiên bản.
- **Portability:** trừu tượng hóa phần cứng giúp chuyển hệ điều hành sang nền tảng khác; lớp trừu tượng có thể làm mất cơ hội tối ưu riêng.
- **Observability:** log, trace và metric hỗ trợ chẩn đoán; thu thập quá nhiều có thể tốn CPU, bộ nhớ và lưu trữ.

Thiết kế dễ bảo trì cần phân định rõ API công khai, API nội bộ, quyền sở hữu tài nguyên và vòng đời thành phần. Một giao diện nội bộ thay đổi thường xuyên không nên vô tình trở thành hợp đồng mà ứng dụng bên ngoài phụ thuộc.

## 15. Các đánh đổi theo loại workload

Không có một chính sách duy nhất phù hợp cho mọi hệ thống. Bảng sau minh họa mục tiêu khác nhau:

| Loại hệ thống | Ưu tiên thường gặp | Đánh đổi chấp nhận được |
|---|---|---|
| Desktop tương tác | Response time, trải nghiệm người dùng | Dành CPU cho tác vụ foreground dù throughput batch giảm |
| Máy chủ web | Throughput, tail latency, isolation | Giới hạn từng request hoặc tenant để bảo vệ toàn hệ thống |
| Database | Durability, I/O latency, cache locality | Dùng bộ nhớ và write-ahead log để bảo đảm nhất quán |
| Batch/HPC | Throughput, hiệu quả CPU và memory bandwidth | Có thể chấp nhận thời gian chờ dài hơn cho tác vụ đơn lẻ |
| Hệ thống nhúng | Kích thước nhỏ, tiêu thụ điện, hành vi dự đoán được | Hạn chế tính năng động hoặc giao diện tổng quát |
| Real-time control | Deadline và worst-case response time | Giảm tính linh hoạt để dễ phân tích thời gian đáp ứng |

Ví dụ, hệ điều hành desktop thường ưu tiên task tương tác để giao diện phản hồi nhanh. Máy chủ batch có thể ưu tiên tận dụng CPU liên tục để hoàn thành nhiều công việc. Một bộ điều khiển công nghiệp cần bảo đảm task quan trọng chạy trước deadline; chỉ tối đa hóa CPU utilization là chưa đủ.

## 16. Ví dụ thiết kế: chọn chính sách cho một máy chủ nhiều tenant

Giả sử một máy chủ chạy nhiều container của các nhóm khách hàng. Một tenant có workload tính toán nặng có thể chiếm CPU và làm tăng latency của tenant khác. Ta cần chọn cơ chế và chính sách phù hợp.

**Cơ chế có thể dùng:**

- Scheduler và run queue của kernel.
- Cgroup CPU controller để đặt quota và weight.
- Memory controller để giới hạn và thống kê RAM.
- I/O controller để giới hạn hoặc phân bổ băng thông I/O khi được hỗ trợ.
- Namespace và permission để cô lập tiến trình và tài nguyên nhìn thấy.
- Metric và trace để quan sát mức sử dụng, throttling và latency.

**Chính sách có thể chọn:**

- Đặt quota tối đa cho tenant để tránh một nhóm chiếm toàn bộ CPU.
- Dùng weight để chia phần CPU còn lại theo tỷ trọng.
- Dành capacity dự phòng cho dịch vụ điều khiển và tác vụ hệ thống.
- Đặt giới hạn bộ nhớ và quy tắc phản ứng khi chạm giới hạn.
- Theo dõi tail latency và throttling để điều chỉnh quota.

```mermaid
flowchart TD
    A["Nhiều tenant gửi workload"] --> B["Kernel scheduler"]
    B --> C["Cgroup CPU weight / quota"]
    C --> D["Phân bổ thời gian CPU"]
    A --> E["Memory controller"]
    E --> F["Giới hạn và thống kê RAM"]
    D --> G["Metric: utilization, throttling, latency"]
    F --> G
    G --> H["Điều chỉnh policy theo SLO và tải"]
```

Quota quá thấp bảo vệ tenant khác nhưng làm giảm throughput của tenant bị giới hạn. Quota quá cao có thể khiến một tenant gây tranh chấp. Weight giúp chia CPU tương đối khi có cạnh tranh nhưng không phải giới hạn cứng. Vì vậy, nên kết hợp quota, weight, reservation và giám sát theo mục tiêu dịch vụ.

## 17. Quy trình đánh giá một quyết định thiết kế hệ điều hành

Khi chọn một cơ chế hoặc chính sách, hãy đi theo trình tự:

1. **Xác định workload:** interactive, batch, I/O-bound, CPU-bound, real-time hay đa tenant.
2. **Xác định mục tiêu:** throughput, response time, deadline, fairness, isolation, durability hay mức tiêu thụ điện.
3. **Tách cơ chế và chính sách:** cơ chế nào cần có; chính sách nào có thể thay đổi độc lập.
4. **Xác định ràng buộc:** phần cứng, quyền, tương thích, dung lượng, giới hạn thời gian và yêu cầu bảo mật.
5. **Liệt kê đánh đổi:** overhead, độ phức tạp, khả năng mở rộng, rủi ro lỗi và chi phí vận hành.
6. **Đặt chỉ số đo:** latency trung vị và tail, throughput, CPU time, memory pressure, I/O latency, lỗi và số lần context switch.
7. **Thử nghiệm có kiểm soát:** giữ workload và cấu hình so sánh tương đương, thay đổi từng yếu tố khi có thể.
8. **Kiểm tra tình huống lỗi:** crash, quá tải, thiếu bộ nhớ, thiết bị chậm, quyền bị từ chối và cập nhật cấu hình.
9. **Đánh giá khả năng phục hồi:** trạng thái nào được giữ, thành phần nào có thể restart và dữ liệu nào cần đồng bộ bền vững.
10. **Ghi rõ hợp đồng:** mô tả hành vi được bảo đảm, giới hạn và cách quan sát khi hệ thống vận hành.

## 18. Checklist phân biệt cơ chế, chính sách và đánh đổi

- [ ] Cơ chế nào thực hiện việc phân bổ hoặc bảo vệ tài nguyên?
- [ ] Chính sách nào quyết định ai được dùng tài nguyên và theo thứ tự nào?
- [ ] Có thể thay đổi chính sách mà không sửa cơ chế hay không?
- [ ] Cơ chế có kiểm tra đầu vào và quyền truy cập ở ranh giới tin cậy không?
- [ ] Chính sách có mục tiêu đo được như latency, fairness, throughput hoặc deadline không?
- [ ] Có tình huống starvation, priority inversion hoặc resource exhaustion không?
- [ ] Lỗi ở một thành phần có thể lan sang kernel hoặc workload khác không?
- [ ] Có cơ chế phục hồi và bảo đảm durability phù hợp không?
- [ ] Công cụ quan sát có đủ để kiểm chứng quyết định thiết kế không?
- [ ] Các đánh đổi có được ghi rõ cho đúng loại workload không?

## 19. Kết nối với kiến trúc hệ thống máy tính

Hệ điều hành nằm giữa ứng dụng và phần cứng. Cơ chế của kernel dùng timer, ngắt, thanh ghi, MMU, page table, bus, driver và bộ điều khiển thiết bị để quản lý tài nguyên. Chính sách quyết định cách chia CPU, giữ hoặc thu hồi trang nhớ, sắp xếp I/O, cấp quyền và phản ứng khi lỗi xảy ra.

Tách cơ chế khỏi chính sách giúp hệ điều hành có thể thích ứng với workload và yêu cầu mới. Nhưng mỗi lựa chọn đều tạo ra đánh đổi: tối ưu throughput có thể làm tăng response time; tăng cô lập có thể tăng overhead; cache và write-back cải thiện hiệu năng nhưng cần quy tắc durability; chia sẻ linh hoạt có thể làm tăng độ phức tạp bảo vệ. Khi phân tích một thiết kế, hãy hỏi **cơ chế nào làm cho hành vi có thể xảy ra, chính sách nào chọn hành vi cụ thể, và mục tiêu nào đang được ưu tiên**. Ba câu hỏi này giúp giải thích cách hệ điều hành cân bằng hiệu năng, an toàn, công bằng và độ tin cậy.
