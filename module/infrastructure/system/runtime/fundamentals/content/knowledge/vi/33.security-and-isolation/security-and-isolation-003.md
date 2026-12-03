# Cô lập bằng tiến trình, không gian tên và cơ chế sandbox

## 1. Vì sao cần cô lập tiến trình?

Một hệ thống thường chạy nhiều thành phần cùng lúc: server nhận request, worker xử lý job, plugin mở rộng chức năng, bộ chuyển đổi dữ liệu và các công cụ phụ trợ. Nếu một thành phần bị lỗi hoặc bị khai thác, nó có thể ảnh hưởng tới dữ liệu, tài nguyên hoặc hoạt động của thành phần khác nếu các ranh giới bảo vệ không được thiết kế đúng.

Hệ điều hành cung cấp process boundary để tách không gian địa chỉ và trạng thái thực thi. Các cơ chế như credentials, quyền truy cập, namespaces, resource controls và syscall filtering có thể thu hẹp những tài nguyên mà process được nhìn thấy hoặc sử dụng. Sandbox kết hợp nhiều cơ chế để giới hạn tác động khi chương trình không đáng tin cậy hoặc có nguy cơ bị khai thác.

Bài học thuộc chương **Bảo mật và cô lập** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong module này là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào.

**Ý chính:** process là một ranh giới thực thi quan trọng nhưng không tự động là sandbox hoàn chỉnh. Cần kết hợp cách ly bộ nhớ, danh tính, quyền, tài nguyên, filesystem, network, IPC và system call theo đúng threat model.

## 2. Process isolation là gì?

**Process isolation (cô lập tiến trình)** là việc hệ điều hành quản lý mỗi process như một đơn vị thực thi có không gian địa chỉ, trạng thái và quyền truy cập riêng theo các quy tắc của OS.

Một process thường có:

- Virtual address space riêng.
- Register state và execution context của các thread.
- Danh tính bảo mật và credentials.
- Tập handle/file descriptor mà process đang sở hữu hoặc được cấp.
- Environment, working directory và trạng thái process.
- Giới hạn tài nguyên và chính sách truy cập áp dụng cho process.

Kernel kiểm soát việc chuyển đổi giữa user mode và kernel mode, quản lý memory mapping và kiểm tra quyền với các thao tác tài nguyên được bảo vệ.

### Ranh giới này bảo vệ điều gì?

Thông thường, một process không thể đọc hoặc ghi tùy ý virtual memory của process khác. Muốn giao tiếp hoặc chia sẻ dữ liệu, chúng phải dùng cơ chế được OS cho phép như pipe, socket, shared memory, file hoặc IPC API.

Tuy nhiên, process vẫn chia sẻ kernel, thiết bị, filesystem, network stack và nhiều tài nguyên toàn máy. Quyền truy cập của process có thể rộng nếu nó chạy với credentials hoặc capability mạnh.

## 3. Process boundary không đồng nghĩa sandbox

Process boundary tạo một mức cô lập cơ bản, nhưng process vẫn có thể:

- Đọc file mà credentials của nó được phép đọc.
- Mở network connection nếu policy cho phép.
- Tạo process con nếu không bị giới hạn.
- Gọi system call mà OS cho phép.
- Dùng thiết bị hoặc IPC endpoint được cấp quyền.
- Tiêu thụ CPU, memory, handle và I/O trong giới hạn có sẵn.

Nếu process chạy dưới tài khoản có quyền quản trị, nó có thể có khả năng tác động tới nhiều thành phần khác. Nếu process được cấp secret, mount hoặc socket của host, process có thể truy cập các tài nguyên đó dù address space đã được tách.

**Sandbox** là cấu hình cô lập có chủ đích: chỉ cấp những quyền và tài nguyên cần thiết cho workload, giới hạn các đường giao tiếp và kiểm soát mức tài nguyên mà nó có thể tiêu thụ.

## 4. Các khái niệm cần phân biệt

| Cơ chế | Vai trò chính |
| --- | --- |
| Process isolation | Tách address space và execution context |
| Credentials / security principal | Xác định process đang hành động với danh tính nào |
| Access control | Quyết định process được truy cập tài nguyên nào |
| Namespace | Tạo góc nhìn riêng về một số tài nguyên hệ thống |
| Resource control | Giới hạn hoặc phân bổ CPU, memory, process, I/O |
| Syscall filtering | Hạn chế các system call process có thể thực hiện |
| Security policy / MAC | Áp dụng policy bổ sung theo loại process và tài nguyên |
| Sandbox | Kết hợp các lớp để giới hạn hành vi và tác động |

Các cơ chế này giải quyết những vấn đề khác nhau. Namespace không thay thế quyền truy cập; cgroup không thay thế syscall filter; syscall filter không thay thế filesystem policy.

## 5. Không gian địa chỉ riêng

Mỗi process có virtual address space riêng theo mô hình OS. Địa chỉ ảo mà process A sử dụng không mặc nhiên trỏ tới cùng vùng vật lý với địa chỉ có cùng giá trị ở process B.

Memory management unit (MMU) và page table hỗ trợ việc ánh xạ địa chỉ ảo tới page vật lý hoặc vùng backing. Kernel kiểm soát mapping và permission như read, write, execute.

### Lợi ích bảo mật

- Ngăn truy cập bộ nhớ trực tiếp giữa các process không được phép.
- Cho phép mỗi process có layout và mapping riêng.
- Có thể đặt guard page hoặc memory protection để phát hiện lỗi.
- Hỗ trợ shared memory có kiểm soát khi cần giao tiếp.

### Giới hạn

Process vẫn có thể chia sẻ page qua shared memory, file mapping hoặc cơ chế được OS cấp. Lỗ hổng kernel, driver hoặc cơ chế debug/ptrace có quyền cao có thể làm suy yếu ranh giới này.

## 6. User mode và kernel mode

CPU và OS thường phân biệt mức thực thi:

- **User mode:** mã ứng dụng chạy với quyền hạn bị giới hạn.
- **Kernel mode:** kernel và một số thành phần đặc quyền thực hiện thao tác quản lý hệ thống.

Ứng dụng cần kernel thực hiện các thao tác được bảo vệ thông qua system call hoặc cơ chế tương đương. Kernel kiểm tra tham số, quyền và trạng thái trước khi thao tác với tài nguyên.

Sandbox thường tìm cách giảm các thao tác mà process có thể yêu cầu kernel thực hiện, đồng thời giới hạn tài nguyên mà kernel cho phép process truy cập.

## 7. Credentials và security principal

OS cần biết một process đang hành động dưới danh tính nào. Tùy nền tảng, danh tính có thể gồm:

- User ID và group ID.
- Supplementary groups.
- Security token và SID.
- Integrity level.
- Privileges hoặc capabilities.
- Application identity hoặc sandbox profile.

Danh tính ảnh hưởng tới quyền đọc/ghi file, mở socket, gửi tín hiệu, truy cập IPC, điều khiển process khác và dùng thiết bị.

Một process có thể có nhiều thread nhưng thường chia sẻ security context của process theo mô hình OS. Một số nền tảng còn có impersonation hoặc thread token, nên cần hiểu đúng API cụ thể.

## 8. UID, GID và supplementary groups

Trên Unix-like OS, UID xác định user, GID xác định group chính và supplementary groups bổ sung các nhóm mà process là thành viên.

Quyền truy cập file truyền thống có thể xét:

- Owner của file.
- Group sở hữu file.
- Permission read/write/execute.
- ACL nếu filesystem hỗ trợ.

Một process có UID không đặc quyền vẫn có thể truy cập file của nhóm nếu supplementary groups cho phép. Vì vậy, chỉ đổi UID mà giữ group không phù hợp có thể để lại quyền ngoài dự kiến.

### Nguyên tắc

- Dùng user riêng cho workload.
- Chỉ thêm group thực sự cần.
- Kiểm tra UID/GID mapping khi dùng user namespace.
- Không giả định UID 0 trong một namespace luôn là root trên host.

## 9. Privilege và capability

Một số hệ điều hành có khái niệm quyền đặc biệt hoặc chia quyền quản trị thành các capability nhỏ hơn.

Trên Linux, capabilities tách một phần quyền trước đây gắn với root thành các nhóm quyền riêng. Ví dụ, một số capability liên quan tới network administration, thay đổi ownership hoặc quản lý namespace.

### Vì sao capability quan trọng?

Một process có thể cần một quyền đặc biệt lúc khởi tạo nhưng không cần giữ quyền đó trong suốt vòng đời. Có thể thực hiện phần setup cần thiết rồi loại bỏ capability không còn cần.

Không nên giữ capability rộng chỉ để tránh phải thiết kế lại một bước setup. Đặc biệt, một số capability rất rộng và có thể mở ra nhiều đường tác động tới host.

## 10. Least privilege

**Least privilege (đặc quyền tối thiểu)** là nguyên tắc chỉ cấp cho process những quyền cần thiết để hoàn thành nhiệm vụ.

Áp dụng nguyên tắc này:

- Chạy service dưới tài khoản riêng thay vì tài khoản quản trị.
- Chỉ mount những thư mục cần thiết.
- Chỉ cấp quyền đọc/ghi đúng vùng dữ liệu.
- Chỉ mở network access tới endpoint cần thiết.
- Chỉ cấp device handle cần dùng.
- Loại bỏ capability và privilege không cần.
- Giới hạn syscall và resource budget.

Nếu process bị khai thác, quyền hạn thấp hơn giúp giới hạn phạm vi thiệt hại.

## 11. DAC và MAC

Hai mô hình access control thường gặp:

- **Discretionary Access Control (DAC):** quyền được quyết định dựa trên owner, group, ACL hoặc quy tắc do chủ sở hữu/quản trị tài nguyên thiết lập.
- **Mandatory Access Control (MAC):** policy tập trung hoặc label-based quyết định tương tác, không chỉ dựa trên quyền owner thông thường.

Một process có thể vượt qua DAC đối với một số tài nguyên nhờ quyền quản trị nhưng vẫn bị MAC policy chặn. Ngược lại, MAC policy không tự thay thế mọi quyền file/handle cơ bản.

Ví dụ trên Linux, SELinux và AppArmor có thể bổ sung policy cho process. Trên nền tảng khác có ACL, integrity level, sandbox profile hoặc cơ chế tương tự.

## 12. Namespace là gì?

**Namespace** tạo ra một góc nhìn riêng về một loại tài nguyên hệ thống cho một nhóm process. Các process trong namespace có thể nhìn thấy một tập tài nguyên hoặc tên định danh khác với process ở namespace khác.

Trên Linux, các loại namespace thường gặp gồm:

- Mount namespace.
- PID namespace.
- Network namespace.
- IPC namespace.
- UTS namespace.
- User namespace.
- Cgroup namespace.
- Time namespace.

Namespace là cơ chế của kernel Linux; các OS khác có thể cung cấp cơ chế cô lập tương tự nhưng không nhất thiết dùng cùng tên hoặc cùng semantics.

### Namespace không tự động cấp quyền

Tạo namespace không có nghĩa process tự động bị chặn mọi tài nguyên bên ngoài. Cần thiết lập mapping, mount, permission, capability và policy phù hợp. Một process trong network namespace vẫn có thể có network connectivity nếu host cấu hình interface/route cho nó.

## 13. Mount namespace

Mount namespace cung cấp một mount table riêng cho process group. Các process trong namespace có thể nhìn thấy một cây filesystem khác tùy cách mount được thiết lập.

Ứng dụng:

- Tạo root filesystem riêng cho workload.
- Chỉ mount những thư mục cần thiết.
- Mount dữ liệu read-only.
- Ẩn các mount không cần thiết.
- Tách mount của workload khỏi mount table host.

### Các thuộc tính cần cân nhắc

- Read-only hoặc read-write.
- nodev: không cho phép diễn giải device node tại mount đó.
- nosuid: bỏ qua hiệu lực set-user-ID/set-group-ID theo semantics mount.
- noexec: hạn chế thực thi file từ mount đó theo semantics nền tảng.
- Mount propagation: kiểm soát thay đổi mount có lan sang namespace khác không.

Chỉ tạo mount namespace mà không cấu hình cây filesystem và quyền truy cập chưa đủ tạo một filesystem sandbox an toàn.

## 14. PID namespace

PID namespace tạo góc nhìn riêng về process ID. Process trong namespace có thể thấy một PID hierarchy khác với PID mà host nhìn thấy.

Lợi ích:

- Workload có thể có PID 1 riêng trong namespace.
- Process trong namespace khó nhìn thấy process ở namespace khác qua các giao diện PID thông thường.
- Có thể quản lý nhóm process như một môi trường riêng.

### Vai trò của PID 1

Process đầu tiên trong PID namespace có vai trò đặc biệt trong việc nhận và xử lý tín hiệu, đồng thời thu gom (reap) các process con mồ côi theo semantics của hệ thống. Nếu PID 1 không xử lý child process đúng cách, zombie process có thể tích tụ hoặc tín hiệu dừng không được xử lý như mong muốn.

PID namespace không tự thay thế mọi kiểm soát process. Quyền gửi signal, ptrace và quan hệ parent/child vẫn cần xét credentials và policy.

## 15. Network namespace

Network namespace cung cấp network stack và góc nhìn network riêng trên Linux:

- Network interfaces.
- IP addresses.
- Routing table.
- Firewall/network rules theo phạm vi namespace.
- Port space.
- Một số trạng thái network protocol.

Một workload có thể có loopback riêng và interface được nối tới host qua veth pair hoặc bridge.

### Namespace không đồng nghĩa network policy

Network namespace tách network stack, nhưng nếu được nối ra ngoài thì process vẫn có thể gửi/nhận traffic. Cần firewall, routing, egress policy, DNS policy và giới hạn endpoint phù hợp.

Nếu yêu cầu workload không có network, cần bảo đảm không cấp interface/route hoặc đường giao tiếp khác có thể đi ra ngoài.

## 16. IPC namespace và cơ chế giao tiếp

IPC namespace tách một số đối tượng IPC của hệ thống, chẳng hạn System V IPC và POSIX message queues trên Linux.

Tuy nhiên, không phải mọi cơ chế giao tiếp đều tự động bị cô lập chỉ bằng IPC namespace:

- Unix domain socket trong filesystem.
- Pipe hoặc file descriptor được kế thừa.
- Shared memory dựa trên file mapping.
- TCP socket.
- Named pipe hoặc object handle trên OS khác.
- Message broker hoặc dịch vụ bên ngoài.

Cần rà soát tất cả đường giao tiếp được cấp cho process, không chỉ một namespace.

## 17. UTS, user, cgroup và time namespace

Các namespace khác có mục tiêu riêng:

- **UTS namespace:** cung cấp hostname/domain name riêng trong môi trường Linux.
- **User namespace:** ánh xạ UID/GID bên trong namespace sang UID/GID bên ngoài; quyền root bên trong có thể bị giới hạn so với host.
- **Cgroup namespace:** tạo góc nhìn riêng về hierarchy cgroup.
- **Time namespace:** cung cấp offset cho một số clock trong phạm vi namespace theo hỗ trợ của kernel.

Chúng không thay thế nhau. Ví dụ, cgroup namespace chỉ thay đổi góc nhìn về cgroup; giới hạn CPU/memory thực tế vẫn do cgroup controls và cấu hình host quyết định.

## 18. Kết hợp namespaces

Một sandbox Linux thường kết hợp nhiều namespace để tạo môi trường có góc nhìn riêng:

~~~text
Sandboxed process group
    |
    +--> User namespace
    |      UID/GID mapping
    |
    +--> Mount namespace
    |      restricted filesystem view
    |
    +--> PID namespace
    |      private process tree
    |
    +--> Network namespace
    |      isolated network stack
    |
    +--> IPC / UTS namespace
           scoped IPC and hostname
~~~

Namespace nào cần bật phụ thuộc workload. Tạo quá nhiều namespace mà không có policy rõ ràng có thể tăng độ phức tạp nhưng không tăng bảo vệ tương ứng.

## 19. Cgroup và resource control

Namespaces điều chỉnh góc nhìn về tài nguyên; **control groups (cgroups)** trên Linux tổ chức process theo nhóm và áp dụng accounting/limit cho tài nguyên.

Các loại kiểm soát thường gặp:

- CPU time hoặc CPU weight/quota.
- Memory usage và memory pressure.
- Số process/thread qua PID controller.
- I/O bandwidth hoặc IOPS.
- Một số tài nguyên khác tùy kernel/controller.

Cgroup không phải namespace và không tự tạo filesystem/network isolation. Nó chủ yếu giúp quản lý, đo lường và giới hạn mức tiêu thụ tài nguyên.

### Vì sao cần resource control?

Một process bị khai thác có thể tạo nhiều thread, cấp phát memory hoặc chạy vòng lặp CPU. Cgroup và giới hạn process giúp giảm nguy cơ một workload làm cạn tài nguyên toàn host.

## 20. Resource limits ở cấp process

Ngoài cgroup, OS có thể cung cấp giới hạn theo process hoặc user:

- Maximum open files/handles.
- Maximum process/thread count.
- Stack size.
- Address space hoặc memory limit theo nền tảng.
- Core dump size.
- Locked memory.
- CPU time hoặc file size.

Trên Unix-like OS, một số giới hạn được cấu hình qua resource limit API. Windows có Job Objects và các cơ chế quản lý process/resource tương ứng.

Giới hạn cần được đặt theo workload. Quá thấp có thể làm service thất bại khi tải bình thường; quá cao có thể không bảo vệ được host khi có sự cố.

## 21. Syscall filtering

Process user-space thường cần system call để yêu cầu kernel thực hiện thao tác. **Syscall filtering** giới hạn tập system call hoặc điều kiện mà process được phép dùng.

Trên Linux, seccomp có thể dùng filter để cho phép, từ chối, ghi log hoặc áp dụng hành động khác với syscall theo policy.

### Vì sao lọc syscall?

- Giảm attack surface của kernel.
- Chặn các thao tác không cần cho workload.
- Hạn chế một số đường tạo namespace, mount, process hoặc truy cập tài nguyên.
- Phát hiện hành vi không phù hợp với contract của ứng dụng.

Filter cần được thiết kế theo syscall thực sự mà workload cần. Chặn thiếu kiểm soát có thể làm chương trình không khởi động hoặc lỗi ở một nhánh hiếm.

## 22. Syscall filter không thay thế access control

Một syscall được phép gọi vẫn có thể thất bại do permission, path, credentials hoặc policy. Ngược lại, chỉ giới hạn file permission không ngăn process gọi các syscall không cần thiết khác.

Defense-in-depth có thể kết hợp:

- Credentials và capability.
- Namespace.
- Filesystem permission và mount policy.
- Syscall filter.
- MAC policy.
- Resource limit.

Không nên xem seccomp là một filesystem sandbox hoàn chỉnh. Filter cũng cần tính đến syscall multiplexing, ABI/architecture và các đường gián tiếp qua helper/library.

## 23. MAC policy và sandbox profile

Một policy MAC có thể giới hạn process theo profile hoặc label:

- File path hoặc loại object được truy cập.
- Network operation được phép.
- IPC endpoint được phép.
- Quyền thực thi hoặc load module.
- Quyền dùng device.
- Hành động kernel hoặc OS service cụ thể.

Ví dụ:

- SELinux áp dụng label và policy cho process/resource.
- AppArmor gắn profile giới hạn hành vi theo policy.
- Windows có AppContainer, restricted token, integrity level và ACL.
- macOS có sandbox profile và entitlement theo ứng dụng.

Tên gọi và độ chi tiết khác nhau theo OS. Cần dùng policy engine chính thức của nền tảng và kiểm thử trên phiên bản triển khai thực tế.

## 24. Filesystem sandbox

Filesystem sandbox giới hạn những file/thư mục mà process có thể thấy hoặc truy cập.

Các cách triển khai có thể gồm:

- Root filesystem riêng.
- Mount namespace với tập mount được chọn.
- Read-only root filesystem.
- Chỉ cấp writable directory cho dữ liệu cần ghi.
- ACL/permission hoặc MAC policy.
- API file broker để process yêu cầu host mở tài nguyên thay cho việc truy cập trực tiếp.

### Chỉ đổi root directory là chưa đủ

Chroot-style root directory có thể thay đổi cách phân giải path nhưng không tự tạo một security boundary hoàn chỉnh. Quyền đặc biệt, file descriptor đã mở, mount còn lộ, kernel interface và các đường IPC có thể cho phép truy cập ngoài dự kiến.

Filesystem sandbox cần kết hợp namespace, permission, capability và policy phù hợp.

## 25. Network sandbox

Network sandbox giới hạn khả năng giao tiếp của process:

- Không có network interface hoặc chỉ có loopback.
- Chỉ cho phép một số subnet/endpoint.
- Chỉ cho phép outbound hoặc inbound theo yêu cầu.
- Chặn DNS hoặc proxy không được phép.
- Giới hạn port và protocol.
- Theo dõi traffic theo workload identity.

Network namespace có thể tạo network stack riêng, nhưng policy firewall/routing mới quyết định traffic đi được đâu. Một process không có network namespace riêng vẫn có thể bị giới hạn qua firewall hoặc sandbox profile.

## 26. IPC và handle inheritance

Một process con có thể kế thừa file descriptor, handle hoặc environment từ process cha. Nếu không kiểm soát, sandbox có thể vô tình nhận:

- File handle đang mở với quyền rộng.
- Socket kết nối tới dịch vụ nội bộ.
- Pipe có thể điều khiển process cha.
- Secret trong environment variable.
- Directory handle cho phép truy cập filesystem ngoài sandbox.
- Device handle hoặc token đặc quyền.

### Quy tắc cấp phát

- Chỉ truyền handle cần thiết.
- Đóng các descriptor/handle không cần trước khi exec hoặc khởi chạy child.
- Dùng close-on-exec hoặc cơ chế tương đương.
- Không kế thừa token/credential rộng nếu không cần.
- Dùng IPC protocol có xác thực và kiểm tra dữ liệu.

Một sandbox chặt vẫn có thể bị phá vỡ về mặt mục tiêu nếu process được cấp sẵn một handle quá quyền.

## 27. Khởi chạy process trong sandbox

Một quy trình khởi chạy an toàn thường gồm các nhóm bước:

1. Xác định resource budget và gắn process vào nhóm quản lý tài nguyên.
2. Tạo namespace hoặc sandbox context cần thiết.
3. Thiết lập filesystem view, network và IPC.
4. Chuẩn bị working directory, environment và các handle được phép kế thừa.
5. Thiết lập credentials, group mapping và capability tối thiểu.
6. Áp dụng resource limit, syscall filter và security policy.
7. Chuyển sang danh tính/quyền hạn cuối cùng.
8. Khởi chạy executable đã được xác minh.
9. Giám sát process, child process và resource usage.

Thứ tự chi tiết phụ thuộc OS và cơ chế được dùng. Một số bước setup cần quyền cao nên phải thực hiện trước khi drop privilege; cần tránh để child chạy workload trước khi mọi policy bắt buộc đã có hiệu lực.

## 28. no_new_privs và giảm quyền trước khi exec

Trên Linux, cờ no_new_privs có thể ngăn execve làm process nhận thêm privilege thông qua một số cơ chế như set-user-ID/set-group-ID hoặc file capabilities. Nó thường được dùng cùng seccomp và sandbox policy.

Việc drop privilege có thể gồm:

- Bỏ supplementary groups không cần.
- Chuyển UID/GID sang user workload.
- Loại bỏ capability khỏi effective/permitted/inheritable sets theo yêu cầu.
- Không giữ file descriptor đặc quyền.
- Không cho phép tạo thêm privilege qua exec.

Đây là các bước cần hiểu theo semantics của Linux và cấu hình thực tế; không phải một lệnh đơn lẻ đảm bảo process đã được sandbox đầy đủ.

## 29. Container isolation

Container thường kết hợp:

- Namespaces để tách góc nhìn tài nguyên.
- Cgroups để accounting và giới hạn tài nguyên.
- Filesystem image/root filesystem.
- Capabilities và credentials.
- Syscall filter.
- MAC policy và network policy.

Container thường chia sẻ kernel host. Vì vậy, container isolation dựa vào ranh giới kernel và cấu hình runtime/container engine.

### Container không phải system VM

Container thường cô lập process và user-space filesystem nhưng không có kernel guest riêng. System VM chạy guest OS trên virtual hardware và có ranh giới hypervisor giữa guest với host.

Container có thể đủ phù hợp cho nhiều workload, nhưng threat model có yêu cầu chống lại kernel compromise có thể cần một ranh giới mạnh hơn như VM hoặc sandbox chuyên dụng.

## 30. Process sandbox và VM sandbox

| Tiêu chí | Process/container sandbox | System VM |
| --- | --- | --- |
| Kernel | Thường chia sẻ kernel host | Có guest kernel riêng |
| Cô lập bộ nhớ | Process address space và OS policy | Guest memory được hypervisor quản lý |
| Tài nguyên | Namespace, cgroup, ACL, syscall filter | Virtual CPU, memory, device và hypervisor policy |
| Overhead | Thường thấp hơn | Thường cao hơn |
| Ranh giới bảo mật | Phụ thuộc mạnh vào kernel host | Thêm hypervisor/virtual hardware boundary |
| Rủi ro chính | Kernel attack surface và cấu hình quyền | Hypervisor/device emulation và guest-host interface |

Không có mô hình nào an toàn tuyệt đối. Cần chọn theo độ tin cậy của workload, mức độ chia sẻ tài nguyên, khả năng vận hành và hậu quả nếu guest/process bị chiếm quyền.

## 31. Threat model cho sandbox

Trước khi thiết kế sandbox, cần xác định:

- Workload có đáng tin cậy không?
- Kẻ tấn công có thể kiểm soát input nào?
- Có thể thực thi mã tùy ý không?
- Mục tiêu cần bảo vệ là dữ liệu nào?
- Có cần bảo vệ host, process khác hay chỉ dữ liệu trong ứng dụng?
- Workload có cần network, filesystem write hoặc device access không?
- Có cho phép process con, JIT hoặc native code không?
- Nếu sandbox bị thoát, tác động tối đa là gì?

Threat model giúp quyết định cần namespace, syscall filter, MAC, VM, network egress policy hoặc broker nào. Không nên thêm cơ chế chỉ vì nó phổ biến mà không biết nó bảo vệ tài sản nào.

## 32. Attack surface và đường thoát sandbox

Sandbox có thể bị suy yếu qua:

- Lỗ hổng kernel, driver hoặc hypervisor.
- Syscall hoặc ioctl được cấp nhưng xử lý input không an toàn.
- Mount hoặc file descriptor ngoài sandbox bị lộ.
- Capability hoặc credential quá rộng.
- IPC endpoint không xác thực.
- Socket kết nối tới control plane hoặc metadata service.
- Device passthrough có quyền quá lớn.
- Runtime helper chạy với privilege cao.
- Cấu hình mount propagation hoặc namespace sai.
- Race condition trong quá trình setup sandbox.

Đường thoát thường không phải chỉ một lỗi. Nhiều khi process lợi dụng một quyền nhỏ được cấp để truy cập một helper hoặc tài nguyên có quyền lớn hơn.

## 33. TOCTOU và race trong setup

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi chương trình kiểm tra một điều kiện, nhưng đối tượng hoặc trạng thái thay đổi trước lúc sử dụng.

Ví dụ, launcher kiểm tra path trong filesystem rồi mở lại bằng path string. Nếu một thành phần khác có thể thay symlink hoặc directory giữa hai bước, launcher có thể mở nhầm tài nguyên.

Biện pháp giảm rủi ro:

- Dùng file descriptor/handle đã mở thay vì resolve path lại nếu API hỗ trợ.
- Giảm quyền ghi vào parent directory.
- Thiết lập namespace và mount trước khi chạy workload.
- Tránh để child thực thi trước khi policy hoàn tất.
- Dùng API an toàn với symlink/reparse point theo nền tảng.
- Kiểm tra lại object identity khi cần.

## 34. Bảo vệ secret và dữ liệu nhạy cảm

Sandbox cần tránh cấp dữ liệu nhạy cảm ngoài nhu cầu:

- Không truyền toàn bộ environment của host.
- Không mount thư mục chứa credential nếu workload không cần.
- Không cấp socket quản trị hoặc Docker/container engine socket tùy tiện.
- Không chia sẻ SSH agent, cloud credential hoặc private key không cần thiết.
- Không ghi secret vào log, crash dump hoặc command line.
- Dùng secret broker với quyền và thời hạn phù hợp.

Process bị sandbox không có nghĩa dữ liệu mà nó được cấp đã an toàn. Nếu secret được mount hoặc truyền vào, process vẫn có thể đọc và gửi secret ra ngoài qua một kênh được phép.

## 35. Giới hạn tài nguyên để chống DoS

Sandbox cần hạn chế cả quyền truy cập lẫn mức tiêu thụ:

- CPU quota hoặc CPU time limit.
- Memory limit.
- PID/thread limit.
- File descriptor/handle limit.
- Disk quota và I/O rate.
- Network bandwidth hoặc connection limit.
- Queue size và request concurrency.
- Execution deadline và watchdog.

Một process không có quyền đọc dữ liệu host vẫn có thể gây hại bằng cách tiêu thụ hết CPU, memory hoặc disk. Resource isolation là phần thiết yếu của sandbox.

### Giới hạn cần theo dõi

Limit quá thấp có thể làm workload hợp lệ thất bại. Limit quá cao không bảo vệ được host. Cần đo mức sử dụng bình thường, đặt headroom và kiểm thử workload xấu.

## 36. Lifecycle, child process và cleanup

Sandbox thường cần quản lý cả process con:

- Theo dõi process tree hoặc job group.
- Chặn tạo child nếu không cần.
- Gửi tín hiệu dừng có thời hạn.
- Thu gom exit status.
- Reap child process.
- Đóng pipe, socket và handle.
- Hủy timer và event registration.
- Dọn temporary file và mount theo ownership.

Nếu chỉ giám sát process cha mà bỏ sót child process, workload có thể để lại tiến trình chạy nền sau khi phiên làm việc kết thúc.

### Graceful termination và force kill

Nên có thời gian cho workload dừng sạch và cleanup. Nếu quá deadline, supervisor có thể dùng force termination theo policy. Sau đó vẫn cần xác nhận toàn bộ process group và tài nguyên được thu hồi.

## 37. Quan sát và kiểm toán sandbox

Để vận hành, cần ghi nhận:

- Workload identity và sandbox profile/version.
- UID/GID hoặc security principal.
- Namespace/cgroup được áp dụng.
- Syscall bị từ chối và policy decision.
- File/network/device access theo mức cần thiết.
- Resource usage và quota event.
- Process tree, exit code và termination reason.
- Sandbox startup failure hoặc policy load failure.

Log cần tránh chứa secret hoặc dữ liệu nhạy cảm. Không nên ghi mọi syscall/file access ở mức chi tiết liên tục nếu overhead và dung lượng log quá lớn; có thể dùng audit event, sampling hoặc alert theo policy.

## 38. Kiểm thử sandbox

Không chỉ kiểm thử rằng ứng dụng chạy được. Cần kiểm thử cả việc các hành động ngoài quyền bị từ chối:

### Functional tests

- Workload đọc/ghi đúng các thư mục được cấp.
- Network chỉ tới endpoint cần thiết.
- IPC và device access hoạt động theo contract.
- Process có thể shutdown và cleanup đúng.

### Negative/security tests

- Đọc file ngoài root được phép phải thất bại.
- Truy cập credential host không được cấp phải thất bại.
- Tạo namespace hoặc mount mới ngoài policy phải bị chặn.
- Gọi syscall không được phép phải bị từ chối.
- Tạo quá nhiều process/thread phải chạm limit.
- Vượt memory/CPU quota phải được kiểm soát.
- Truy cập network egress ngoài allowlist phải thất bại.

### Lifecycle tests

- Parent crash.
- Child process mồ côi.
- Timeout và cancellation.
- Restart workload.
- Reload policy.
- Cleanup sau force termination.

Kiểm thử phải chạy trên đúng kernel/OS/runtime version dự kiến triển khai vì semantics và feature hỗ trợ có thể khác.

## 39. Ví dụ tổng hợp: chạy bộ xử lý file không tin cậy

Giả sử một dịch vụ nhận file từ người dùng và gọi một worker để phân tích định dạng. Worker có thể có lỗi parser hoặc bị khai thác, nên không được quyền truy cập toàn bộ host.

Một sandbox có thể được thiết kế:

| Thành phần | Chính sách |
| --- | --- |
| Identity | User riêng, không có quyền quản trị |
| Filesystem | Root filesystem tối thiểu; input read-only; output directory riêng |
| Mount | Không mount thư mục home, credential hoặc socket quản trị |
| PID | Process tree riêng; supervisor quản lý child |
| Network | Không network nếu parser không cần; nếu cần thì allowlist endpoint |
| IPC | Chỉ pipe/socket được cấp cho request hiện tại |
| Syscalls | Chỉ cho phép nhóm syscall cần thiết theo profile đã kiểm thử |
| Security policy | MAC profile hoặc sandbox policy giới hạn file/device |
| Resource | CPU, memory, PID, file handle, output size và deadline có giới hạn |
| Lifecycle | Timeout, terminate process group và cleanup temporary files |

### Luồng xử lý

1. Service nhận file và kiểm tra kích thước sơ bộ.
2. Launcher tạo sandbox context và resource budget.
3. Input được cấp read-only; output được cấp vào thư mục riêng.
4. Worker chạy với identity và capability tối thiểu.
5. Syscall/network/filesystem policy được áp dụng trước khi xử lý dữ liệu.
6. Supervisor theo dõi thời gian, memory, process tree và exit status.
7. Khi hoàn tất hoặc timeout, supervisor thu hồi worker và kiểm tra output.
8. Service chỉ nhận output đã qua kiểm tra định dạng và kích thước.

Nếu worker bị khai thác, sandbox giúp giới hạn tài nguyên và tài sản có thể truy cập. Nó không loại bỏ mọi rủi ro từ kernel vulnerability hoặc dữ liệu mà service chủ động cấp cho worker.

## 40. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Process có address space riêng là sandbox hoàn chỉnh.» | Process vẫn có thể truy cập file, network, IPC và system call theo quyền được cấp. |
| «Namespace tự động chặn mọi truy cập ra ngoài.» | Namespace thay đổi góc nhìn tài nguyên; permission, mount, routing và policy vẫn cần cấu hình. |
| «Cgroup là namespace.» | Cgroup chủ yếu accounting và giới hạn tài nguyên; namespace tạo góc nhìn riêng. |
| «User namespace làm root trong container thành host root.» | UID mapping có thể giới hạn quyền root bên trong; cần kiểm tra mapping/capability thực tế. |
| «Network namespace đồng nghĩa không có Internet.» | Interface/route có thể được cấp; firewall và egress policy quyết định traffic. |
| «Chroot là sandbox bảo mật đầy đủ.» | Chroot chỉ thay đổi root path resolution và không tự chặn mọi đường truy cập. |
| «Seccomp thay thế filesystem permission.» | Syscall filter và access control giải quyết các lớp khác nhau. |
| «Container có kernel riêng.» | Container thường chia sẻ kernel host; system VM mới có guest kernel riêng. |
| «Chỉ cần chặn file access là đủ.» | Process vẫn có thể lạm dụng network, IPC, device, syscall hoặc tài nguyên CPU/memory. |
| «Không cấp network thì không thể rò rỉ dữ liệu.» | Dữ liệu có thể đi qua IPC, output file, log hoặc handle được cấp. |
| «Process cha kết thúc thì mọi child tự dừng sạch.» | Cần quản lý process group, reaping và force termination theo policy. |
| «Sandbox loại bỏ mọi lỗ hổng.» | Sandbox giảm tác động; kernel, hypervisor và cấu hình vẫn có thể có lỗi. |

## 41. Tự kiểm tra

**Câu 1.** Process isolation bảo vệ những gì và không tự bảo vệ những gì?

**Câu 2.** Vì sao process chạy dưới tài khoản quản trị có thể vẫn gây ảnh hưởng lớn dù có address space riêng?

**Câu 3.** Namespace khác cgroup ở mục tiêu nào?

**Câu 4.** Vì sao mount namespace cần đi cùng permission và mount policy?

**Câu 5.** User namespace giúp giảm quyền host như thế nào?

**Câu 6.** Vì sao network namespace không tự bảo đảm process không truy cập Internet?

**Câu 7.** Seccomp và MAC policy bổ sung cho nhau ra sao?

**Câu 8.** Vì sao chroot không phải sandbox hoàn chỉnh?

**Câu 9.** Vì sao cần giới hạn CPU, memory và PID bên cạnh quyền truy cập?

**Câu 10.** Một worker xử lý file không tin cậy cần được cấp những tài nguyên nào và nên bị từ chối những gì?

### Gợi ý đáp án

1. Process isolation tách address space và execution context; quyền file, network, IPC, syscall, thiết bị và resource usage vẫn cần kiểm soát riêng.
2. Credentials/capabilities quản trị có thể cho phép truy cập nhiều tài nguyên host; address space riêng không giới hạn các quyền kernel cấp.
3. Namespace tạo góc nhìn riêng về tài nguyên; cgroup accounting và giới hạn mức tiêu thụ tài nguyên.
4. Namespace chỉ tách mount table; mount read-only, permission, capability và policy quyết định process có thể truy cập hoặc thay đổi gì.
5. User namespace ánh xạ UID/GID bên trong ra danh tính bên ngoài; root trong namespace có thể không có quyền root trên host nếu mapping và capability được cấu hình đúng.
6. Vì namespace có thể được nối với interface/route bên ngoài; cần egress policy hoặc không cấp đường kết nối.
7. Seccomp giới hạn system call; MAC policy giới hạn tương tác với tài nguyên theo profile/label. Kết hợp giúp giảm attack surface ở nhiều lớp.
8. Chroot thay đổi cách phân giải root path nhưng không tự xử lý handle đã mở, privilege, mount, IPC hoặc kernel interface.
9. Process không có quyền truy cập dữ liệu vẫn có thể gây DoS bằng cách cạn CPU, memory, PID hoặc disk.
10. Chỉ cấp input read-only, output riêng, IPC cần thiết và runtime support tối thiểu; từ chối credential host, mount home, network không cần, device và syscall ngoài profile.

## 42. Ghi nhớ

Khi thiết kế sandbox cho một process, hãy hỏi:

1. **Tài sản nào cần bảo vệ?** Host, dữ liệu, process khác, credential, network hay thiết bị?
2. **Process chạy với danh tính nào?** UID/GID, token, group, capability và privilege đã tối thiểu chưa?
3. **Process nhìn thấy gì?** Filesystem, PID, network, IPC, device và namespace nào được cấp?
4. **Process có thể yêu cầu kernel làm gì?** Syscall filter và security policy đã giới hạn attack surface chưa?
5. **Process có thể tiêu thụ bao nhiêu?** CPU, memory, PID, handle, I/O và deadline đã có quota chưa?
6. **Đường giao tiếp nào còn mở?** Handle kế thừa, socket, pipe, shared memory, secret và helper có được kiểm soát không?
7. **Ai quản lý vòng đời?** Process con, timeout, cancellation, cleanup và force termination đã rõ chưa?
8. **Đã kiểm thử hành vi bị cấm chưa?** Sandbox phải chứng minh cả quyền được cấp và quyền bị từ chối.

Cô lập bằng tiến trình tạo ranh giới address space và execution context; namespaces tách góc nhìn về một số tài nguyên; cgroups giới hạn mức tiêu thụ; credentials/capabilities và access control quyết định quyền; syscall filtering cùng MAC policy thu hẹp hành vi có thể thực hiện. Sandbox hiệu quả cần kết hợp các lớp theo threat model, kiểm soát cả filesystem, network, IPC, device, secret và resource usage, đồng thời quản lý process tree và cleanup.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu process isolation, namespace và sandbox giúp chạy thành phần ít tin cậy trong phạm vi quyền hạn nhỏ, giảm tác động khi có lỗi hoặc bị khai thác, và vận hành workload an toàn hơn trên hệ điều hành dùng chung.
