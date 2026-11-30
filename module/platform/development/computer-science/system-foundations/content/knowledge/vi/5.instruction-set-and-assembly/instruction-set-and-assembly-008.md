# Lệnh đặc quyền, lời gọi hệ thống và chuyển mức đặc quyền

Một chương trình thông thường chạy trong user mode không được tự ý thay đổi page table, cấu hình bộ điều khiển ngắt, truy cập cổng I/O tùy ý hoặc thực thi lệnh điều khiển CPU dành riêng cho hệ điều hành. Nếu mọi chương trình đều có thể làm những việc đó, một lỗi trong ứng dụng có thể phá hỏng bộ nhớ của tiến trình khác hoặc làm toàn máy mất kiểm soát.

CPU và hệ điều hành giải quyết vấn đề bằng **các mức đặc quyền (privilege levels)** cùng cơ chế bảo vệ bộ nhớ và thiết bị. Ứng dụng chạy với quyền hạn giới hạn. Khi cần một dịch vụ do kernel quản lý, ứng dụng thực hiện **lời gọi hệ thống (system call)**. CPU chuyển quyền điều khiển tới một điểm vào kernel đã được thiết lập, kernel kiểm tra yêu cầu, thực hiện thao tác được phép rồi trả kết quả về user mode.

Lời gọi hệ thống là ranh giới có kiểm soát giữa chương trình và kernel. Nó không phải một lời gọi hàm thông thường: CPU thực hiện chuyển mức đặc quyền, lưu một phần trạng thái máy theo kiến trúc, và kernel tiếp tục lưu ngữ cảnh, kiểm tra tham số cũng như quản lý tài nguyên. Tuy nhiên, **system call không nhất thiết tạo ra context switch sang tiến trình khác**. Nhiều system call chạy xong trong kernel rồi quay lại chính luồng đã gọi; chỉ khi thao tác phải chờ hoặc scheduler quyết định chuyển CPU, context switch mới xảy ra.

Bài học giải thích các mức đặc quyền trên x86 và ARM, lệnh đặc quyền, cơ chế syscall entry/return, ABI của lời gọi hệ thống, sự khác nhau giữa syscall, exception và interrupt, cũng như cách kernel bảo vệ dữ liệu và tài nguyên. Các ví dụ Linux minh họa đường đi của một lời gọi hệ thống và cách quan sát bằng công cụ thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao CPU cần các mức đặc quyền và phân biệt user mode với kernel mode.
2. Nhận diện các mức privilege trên x86 (rings/CPL) và ARM (Exception Levels).
3. Phân biệt lệnh đặc quyền với lệnh thông thường và mô tả điều gì xảy ra khi user mode thực thi lệnh bị cấm.
4. Giải thích vai trò của MMU, page-table permission, I/O protection và các cơ chế bảo vệ CPU.
5. Mô tả system call như một giao diện dịch vụ có kiểm tra giữa ứng dụng và kernel.
6. Phân biệt lời gọi hàm thư viện với system call thực sự.
7. Mô tả các bước syscall entry, dispatch, thực thi trong kernel và syscall return.
8. Đọc các thành phần chính của syscall ABI trên Linux x86-64 và AArch64.
9. Phân biệt system call, exception/fault và hardware interrupt.
10. Giải thích vì sao chuyển user↔kernel không đồng nghĩa với chuyển tiến trình.
11. Phân biệt UID/GID, Linux capabilities, quyền file, seccomp và các lớp kiểm soát truy cập.
12. Giải thích vai trò của vDSO và vì sao một số API không cần syscall trong mọi lần gọi.
13. Dùng strace và các công cụ Linux để quan sát lời gọi hệ thống.
14. Nhận diện lỗi phổ biến về syscall, pointer user-space, partial I/O, errno và bảo mật.

## 1. Vì sao cần mức đặc quyền?

### 1.1. Nhiều chương trình cùng chia sẻ một máy

Một hệ điều hành đa nhiệm có thể chạy đồng thời trình duyệt, editor, database, dịch vụ mạng và nhiều tiến trình nền. Chúng chia sẻ:

- CPU và các thanh ghi kiến trúc.
- RAM vật lý và không gian địa chỉ.
- Thiết bị lưu trữ.
- NIC và các thiết bị I/O.
- Bộ định thời và bộ điều khiển ngắt.
- Các cấu trúc kernel quản lý tiến trình, file và socket.

Nếu một ứng dụng có toàn quyền với phần cứng, nó có thể ghi đè page table, vô hiệu hóa interrupt, đọc bộ nhớ của tiến trình khác hoặc chiếm thiết bị. Khi đó hệ điều hành không thể cô lập lỗi và phân chia tài nguyên.

### 1.2. User mode và kernel mode

Hệ thống thường phân chia hoạt động thành hai miền khái niệm:

- **User mode:** nơi mã ứng dụng chạy với quyền hạn hạn chế. Ứng dụng chỉ được truy cập vùng nhớ và thao tác mà CPU/OS cho phép.
- **Kernel mode:** nơi kernel chạy với quyền quản trị cao hơn để quản lý page table, interrupt, scheduler, driver, file system và các tài nguyên hệ thống.

User mode và kernel mode là cách gọi phổ biến trong tài liệu hệ điều hành. Tên và số mức đặc quyền thực tế phụ thuộc kiến trúc CPU.

~~~text
+--------------------------------------+
| User mode                            |
|                                      |
| Ứng dụng, thư viện, runtime          |
| Quyền truy cập bị giới hạn           |
+------------------+-------------------+
                   |
             System call
             Exception entry
                   |
                   v
+--------------------------------------+
| Kernel mode                          |
|                                      |
| System call handler, scheduler,      |
| memory manager, filesystem, drivers  |
| Quyền quản trị theo chính sách OS    |
+------------------+-------------------+
                   |
             Return to user
                   |
                   v
             Tiếp tục ứng dụng
~~~

### 1.3. Đặc quyền là thuộc tính của lần thực thi

Một tiến trình thường chạy phần lớn thời gian trong user mode. Khi gọi read(), open() hoặc socket(), luồng đi vào kernel để yêu cầu dịch vụ. Kernel xử lý bằng quyền cao hơn rồi trả về user mode.

Việc vào kernel không biến ứng dụng thành chương trình có quyền kernel. Kernel vẫn thực thi mã của chính nó, kiểm tra credentials và quyền trên tài nguyên, sau đó mới quyết định có thực hiện yêu cầu hay không.

### 1.4. Đặc quyền phần cứng và quyền truy cập của hệ điều hành

CPU cung cấp cơ chế để phân biệt quyền thực thi, bảo vệ bộ nhớ và giới hạn một số lệnh. Hệ điều hành xây dựng chính sách trên các cơ chế đó, ví dụ:

- Tiến trình nào được đọc file.
- User nào được bind vào một cổng mạng nhất định.
- Tiến trình nào được nạp module hoặc cấu hình thiết bị.
- Luồng nào được truy cập vùng nhớ của tiến trình khác.
- Container nào được phép tạo network interface hoặc mount filesystem.

CPU cung cấp nền tảng kiểm soát; kernel quyết định quyền cụ thể theo credentials, namespace, capabilities, ACL và các chính sách khác.

## 2. Các mức đặc quyền trên x86 và ARM

### 2.1. x86 privilege rings

Kiến trúc x86 có bốn mức đặc quyền truyền thống, gọi là rings:

| Ring | Mức quyền khái quát | Cách dùng phổ biến |
| --- | --- | --- |
| Ring 0 | Cao nhất | Kernel |
| Ring 1 | Trung gian | Thường không dùng trong OS desktop/server phổ biến |
| Ring 2 | Trung gian | Thường không dùng trong OS desktop/server phổ biến |
| Ring 3 | Thấp nhất | Ứng dụng user space |

Mức đặc quyền hiện tại trên x86 được biểu diễn bằng Current Privilege Level (CPL). Các hệ điều hành phổ biến thường dùng ring 0 cho kernel và ring 3 cho ứng dụng. Ring 1 và ring 2 tồn tại trong kiến trúc nhưng không thường được dùng để phân chia kernel subsystem.

### 2.2. Segment privilege và CPL

Trong x86, privilege liên quan đến segment selector, descriptor privilege level (DPL), requested privilege level (RPL) và CPL. CPU dùng các giá trị này trong một số phép kiểm tra truy cập.

Trong chế độ x86-64 hiện đại, segmentation được đơn giản hóa cho địa chỉ mã và dữ liệu thông thường, nhưng các cơ chế như privilege level, segment selector, TSS và interrupt descriptor table vẫn giữ vai trò trong chuyển mức và xử lý ngoại lệ.

Không nên hiểu ring là một tiến trình hoặc một CPU core. Ring là mức đặc quyền của mã đang thực thi trên CPU tại thời điểm đó.

### 2.3. ARM Exception Levels

ARM A-profile dùng Exception Levels (EL), không gọi là rings:

| Exception level | Vai trò thường gặp |
| --- | --- |
| EL0 | Ứng dụng user space |
| EL1 | Hệ điều hành kernel |
| EL2 | Hypervisor |
| EL3 | Secure monitor/firmware quản lý Secure world trong hệ thống hỗ trợ TrustZone |

Một thiết bị có thể không sử dụng mọi EL theo cùng một cách. Ví dụ hệ thống không chạy hypervisor có thể để EL2 không tham gia luồng hoạt động thông thường. EL3 thường liên quan tới firmware và quản lý chuyển đổi giữa Secure/Normal world trên nền tảng hỗ trợ.

### 2.4. So sánh x86 và ARM

| Khía cạnh | x86-64 | ARM A-profile |
| --- | --- | --- |
| Cách gọi mức quyền | Rings/CPL | Exception Levels |
| User application | Thường CPL 3 | EL0 |
| OS kernel | Thường CPL 0 | EL1 |
| Hypervisor | VMX root/non-root và cấu hình liên quan; thường chạy ở mức đặc quyền cao | Thường EL2 |
| Secure monitor | Cơ chế nền tảng riêng | EL3 trên hệ thống hỗ trợ |
| System call instruction | SYSCALL trong Linux x86-64 | SVC trong AArch64 |

Không chuyển nguyên khái niệm ring 0/3 sang ARM. Mỗi kiến trúc có quy tắc entry, thanh ghi trạng thái và cơ chế bảo vệ riêng.

### 2.5. Privilege level không phải security identity

CPL 0 cho biết mã đang chạy với mức đặc quyền CPU cao, nhưng không phải mọi tiến trình user đều có cùng quyền truy cập file, socket hoặc thiết bị. Ngược lại, một tiến trình chạy ở CPL 3 vẫn có thể được OS cho phép nhiều thao tác nếu credentials và chính sách của nó cho phép.

Mức đặc quyền CPU bảo vệ ranh giới kernel/user; identity và access control của OS xác định tiến trình nào được sử dụng từng tài nguyên.

## 3. Lệnh đặc quyền và lệnh thông thường

### 3.1. Lệnh thông thường

Các lệnh số học, logic, so sánh, load/store thông thường và nhánh điều khiển được ứng dụng sử dụng trong user mode, miễn là truy cập bộ nhớ và tài nguyên tuân thủ quyền cho phép.

Ví dụ:

- ADD, SUB, AND, OR, XOR.
- CMP và conditional branch.
- Load/store vào vùng nhớ user mà tiến trình được phép truy cập.
- Tính địa chỉ và xử lý dữ liệu trong thanh ghi.

Một lệnh load vẫn có thể gây page fault nếu địa chỉ không hợp lệ hoặc không có quyền truy cập. Lệnh không bị cấm vì tên của nó; quyền truy cập phụ thuộc địa chỉ và trạng thái MMU.

### 3.2. Lệnh đặc quyền

**Lệnh đặc quyền (privileged instruction)** là lệnh chỉ được phép thực thi ở mức đặc quyền phù hợp. Một số ví dụ trên x86:

- Đọc/ghi một số control register như CR0, CR3, CR4.
- Cấu hình descriptor table bằng LGDT/LIDT.
- HLT trong điều kiện đặc quyền phù hợp.
- CLI/STI để thay đổi trạng thái cho phép interrupt ở mức được cho phép.
- Một số thao tác I/O port IN/OUT tùy IOPL và I/O permission bitmap.

Trên ARM, một số thao tác system register, điều khiển MMU, translation table, interrupt controller hoặc trạng thái exception chỉ được phép ở EL thích hợp.

Danh sách cụ thể phụ thuộc kiến trúc, mode CPU và cấu hình. Không phải mọi lệnh có liên quan đến I/O đều có cùng mức kiểm soát.

### 3.3. Điều gì xảy ra khi user mode thực thi lệnh bị cấm?

Nếu ứng dụng thực thi một lệnh đòi hỏi quyền cao hơn mức hiện tại, CPU phát sinh exception hoặc fault theo quy tắc kiến trúc. Trên x86, nhiều trường hợp gây General Protection Fault (#GP); một số trường hợp khác có thể gây exception khác. Kernel nhận exception, xác định nguồn gốc và thường kết thúc tiến trình hoặc gửi signal như SIGSEGV/SIGILL tùy nguyên nhân và cách OS xử lý.

~~~text
User code
   │
   ▼
Thực thi lệnh cần quyền cao hơn
   │
   ▼
CPU kiểm tra privilege
   │
   ├── Đủ quyền ──> Lệnh được thực thi
   │
   └── Thiếu quyền
          │
          ▼
      CPU exception
          │
          ▼
      Kernel exception handler
          │
          ▼
      Báo lỗi / signal / kết thúc tiến trình
~~~

Ứng dụng không thể tự xử lý bằng cách đổi một bit trong biến user-space để trở thành kernel. Trạng thái đặc quyền được CPU quản lý và chỉ có thể thay đổi qua các cơ chế chuyển mức được kiến trúc cho phép.

### 3.4. Ví dụ: vì sao ứng dụng không được tự ghi CR3?

CR3 trên x86-64 chứa thông tin liên quan tới địa chỉ gốc page table đang dùng. Nếu một ứng dụng user có thể tùy ý ghi CR3, nó có thể chuyển sang page table khác và truy cập vùng nhớ ngoài không gian được cấp. Vì vậy thao tác ghi CR3 đòi hỏi đặc quyền kernel.

Ứng dụng muốn ánh xạ thêm bộ nhớ phải yêu cầu kernel qua API như mmap(). Kernel kiểm tra tham số, quyền file, giới hạn tiến trình và tạo mapping phù hợp.

### 3.5. Vì sao ứng dụng không được tự tắt interrupt?

Kernel cần timer interrupt để lập lịch, thiết bị interrupt để xử lý I/O và các cơ chế đồng bộ khác. Nếu một ứng dụng user có thể tắt interrupt toàn CPU, nó có thể ngăn scheduler và driver tiến triển.

Do đó, thao tác thay đổi interrupt flag bị giới hạn bởi privilege và IOPL theo kiến trúc. Ứng dụng cần đồng bộ dữ liệu bằng mutex, condition variable, futex hoặc primitive được OS cung cấp, thay vì can thiệp trực tiếp vào interrupt state.

## 4. Cơ chế bảo vệ bộ nhớ và thiết bị

### 4.1. MMU và page-table permission

Memory Management Unit (MMU) dịch địa chỉ ảo sang địa chỉ vật lý và kiểm tra quyền truy cập. Page table có thể mô tả:

- Trang có present/valid hay không.
- Trang có thể đọc/ghi hay chỉ đọc.
- Trang có thể thực thi hay không.
- Trang thuộc user hay supervisor/kernel.
- Các thuộc tính cache và quyền khác tùy kiến trúc.

Trên x86, bit User/Supervisor trong page-table entry giúp phân biệt truy cập user và supervisor. Trên ARM, page-table descriptor có các trường access permission và execute-never phù hợp kiến trúc.

### 4.2. Kernel memory không phải vùng user có thể đọc tùy ý

Kernel có không gian địa chỉ riêng và có thể có một phần mapping kernel hiện diện trong page table của tiến trình. Dù địa chỉ mapping tồn tại, quyền page-table vẫn ngăn mã CPL 3/EL0 truy cập vùng supervisor-only.

Một số hệ thống dùng Kernel Page-Table Isolation (KPTI) để giảm mapping kernel trong page table khi chạy user mode, như một biện pháp giảm tác động của một số side-channel phần cứng. Đây là lựa chọn triển khai và cấu hình của OS/CPU, không phải quy tắc mọi hệ thống đều dùng.

### 4.3. SMEP, SMAP và các cơ chế tương tự

Một số CPU cung cấp cơ chế tăng cường bảo vệ:

- **SMEP (Supervisor Mode Execution Prevention):** trên x86, hạn chế kernel thực thi mã nằm trong trang được đánh dấu user.
- **SMAP (Supervisor Mode Access Prevention):** trên x86, hạn chế truy cập dữ liệu user page từ supervisor mode trừ khi kernel bật quyền truy cập có kiểm soát.
- **PXN/PAN trên ARM:** các cơ chế execute-never hoặc hạn chế truy cập vùng user từ privileged mode, tùy tính năng và cấu hình CPU.

Các cơ chế này giảm một số lớp lỗi khi kernel xử lý pointer hoặc dữ liệu do user cung cấp. Chúng không thay thế việc kiểm tra tham số và thiết kế an toàn.

### 4.4. Bảo vệ I/O

Ứng dụng thường không được tự điều khiển mọi cổng I/O hoặc thanh ghi thiết bị. Kernel driver quản lý thiết bị, kiểm tra quyền và cung cấp interface như file descriptor, ioctl hoặc subsystem chuyên dụng.

Trên x86, quyền truy cập I/O port có thể được kiểm soát bởi IOPL và I/O permission bitmap trong TSS. DMA cũng cần được kiểm soát; IOMMU có thể giới hạn vùng RAM mà thiết bị được phép truy cập.

### 4.5. Vì sao cần nhiều lớp bảo vệ?

Privilege level ngăn user code thực hiện thao tác CPU nhạy cảm. MMU giới hạn vùng nhớ. Driver và kernel API quản lý thiết bị. Access control quyết định user nào được dùng tài nguyên. Các lớp này bổ sung cho nhau; một lớp đơn lẻ không đủ bảo vệ toàn hệ thống.

## 5. System call là gì?

### 5.1. Định nghĩa

**System call** là giao diện mà tiến trình dùng để yêu cầu kernel thực hiện một dịch vụ được hệ điều hành quản lý. Ví dụ:

- openat(): mở hoặc tạo file.
- read()/write(): đọc và ghi file descriptor.
- mmap(): tạo mapping bộ nhớ.
- socket(), connect(), accept(): thao tác mạng.
- clone()/fork(): tạo tiến trình hoặc luồng theo semantics Linux.
- execve(): thay image chương trình đang chạy.
- wait4(): chờ tiến trình con.
- ioctl(): yêu cầu thao tác điều khiển trên thiết bị hoặc đối tượng kernel.

System call xác định một ABI giữa user space và kernel. Ứng dụng không gọi trực tiếp hàm nội bộ của kernel; nó gửi số syscall và tham số theo quy ước kiến trúc.

### 5.2. System call khác lời gọi hàm thông thường

Lời gọi hàm thông thường thường thay đổi luồng điều khiển trong cùng không gian đặc quyền. CPU thực hiện call/return, truyền tham số theo calling convention và tiếp tục trong cùng user mode.

System call đi qua cổng entry được CPU và kernel thiết lập. Nó chuyển sang kernel privilege, dùng stack kernel và chạy handler có quyền cao hơn. Khi xong, kernel trả về user mode.

| Tiêu chí | Function call | System call |
| --- | --- | --- |
| Đích gọi | Hàm trong cùng chương trình/thư viện | Kernel service |
| Mức đặc quyền | Thường không đổi | Chuyển user → kernel → user |
| Cơ chế | CALL/branch và return | SYSCALL/SVC hoặc cơ chế kiến trúc |
| Kiểm tra quyền | Theo logic chương trình | Kernel kiểm tra quyền và tham số |
| Chi phí | Thường thấp | Cao hơn do entry/exit và xử lý kernel |
| Ví dụ | strlen(), parse_header() | read(), openat(), mmap() |

### 5.3. Hàm thư viện không phải lúc nào cũng là syscall

Một hàm thư viện có thể:

- Tính toán hoàn toàn ở user space.
- Gọi một hoặc nhiều system call.
- Gom nhiều thao tác rồi mới gọi syscall.
- Dùng vDSO để đọc dữ liệu do kernel cung cấp mà không vào kernel ở mỗi lần.
- Dùng cache nội bộ để tránh syscall.

Ví dụ:

- printf() thường định dạng dữ liệu trong user space và có thể ghi qua write() khi flush buffer.
- malloc() có thể cấp phát từ heap đã có; khi cần thêm vùng nhớ, allocator mới có thể dùng brk() hoặc mmap().
- strlen() chỉ đọc chuỗi và tính độ dài, không cần syscall.
- clock_gettime() trên Linux có thể được phục vụ bởi vDSO cho clock được hỗ trợ; nếu không, wrapper có thể dùng syscall.

### 5.4. API, wrapper và syscall number

Ứng dụng thường gọi API chuẩn C/POSIX hoặc API runtime. Wrapper trong libc chuyển lời gọi thành syscall theo ABI, xử lý quy ước trả lỗi và có thể hỗ trợ cancellation hoặc restart.

Số syscall là chi tiết ABI của từng kiến trúc/OS. Không nên hardcode số syscall trong ứng dụng portable. Dùng wrapper chuẩn như read(), write(), openat() hoặc macro SYS_* cùng syscall() khi thực sự cần syscall Linux cụ thể.

## 6. Đường đi của một system call

### 6.1. Các bước tổng quát

Một system call điển hình có thể diễn ra như sau:

1. Ứng dụng gọi wrapper trong libc.
2. Wrapper chuẩn bị syscall number và các tham số theo ABI.
3. CPU thực thi instruction chuyển mức như SYSCALL hoặc SVC.
4. CPU chuyển sang entry point kernel đã cấu hình và lưu trạng thái cần thiết theo kiến trúc.
5. Entry code của kernel thiết lập stack/ngữ cảnh kernel và lưu thêm các thanh ghi.
6. Kernel xác định syscall number và dispatch tới handler tương ứng.
7. Handler kiểm tra tham số, quyền truy cập và dữ liệu user-space.
8. Kernel thực hiện thao tác trong subsystem thích hợp.
9. Kernel chuẩn bị giá trị trả về và khôi phục trạng thái user.
10. CPU quay lại user mode; wrapper trả kết quả cho ứng dụng.

~~~text
User application
      │
      ▼
libc wrapper
      │ syscall number + arguments
      ▼
SYSCALL / SVC instruction
      │
      ▼
CPU privilege transition
      │
      ▼
Kernel entry code
      │ save registers, switch to kernel stack
      ▼
System call dispatcher
      │
      ▼
Kernel handler
      │ validate, check permissions, perform operation
      ▼
Prepare return value
      │ restore user context
      ▼
SYSRET / ERET or architecture-specific return
      │
      ▼
libc wrapper → application
~~~

Đây là mô hình khái quát. Chi tiết lưu thanh ghi, stack switch, entry trampoline và đường return khác nhau giữa x86-64, AArch64 và phiên bản kernel.

### 6.2. Vì sao phải có entry point cố định?

Nếu user code được phép nhảy trực tiếp vào bất kỳ địa chỉ kernel nào, nó có thể gọi một đoạn mã với trạng thái CPU hoặc tham số không hợp lệ. Cơ chế syscall chỉ cho phép đi vào các entry point do kernel cấu hình. Kernel tự thiết lập trạng thái an toàn rồi mới dispatch yêu cầu.

### 6.3. Kernel kiểm tra tham số

Kernel không tin dữ liệu do user gửi. Một syscall có thể cần kiểm tra:

- File descriptor có hợp lệ và có đúng loại không.
- User có quyền truy cập đối tượng không.
- Kích thước buffer có vượt giới hạn không.
- Offset có tràn số hoặc không hợp lệ không.
- Địa chỉ user có thể đọc/ghi được không.
- Cờ và enum có nằm trong tập giá trị hỗ trợ không.
- Đối tượng có bị thay đổi đồng thời trong lúc kiểm tra không.

Kiểm tra không chỉ để phát hiện lỗi lập trình; đây là ranh giới bảo mật giữa tiến trình không tin cậy và kernel.

### 6.4. Copy dữ liệu giữa user và kernel

Kernel thường không giữ trực tiếp pointer user rồi sử dụng như pointer kernel thông thường. Nó dùng cơ chế truy cập user memory có kiểm soát, ví dụ copy_from_user() và copy_to_user() trong Linux.

Ví dụ read():

- Ứng dụng cung cấp địa chỉ buffer user và số byte muốn đọc.
- Kernel đọc dữ liệu từ file/socket vào vùng đệm kernel hoặc page cache.
- Kernel copy dữ liệu sang buffer user qua cơ chế an toàn.
- Nếu địa chỉ user không hợp lệ hoặc không truy cập được, syscall có thể trả lỗi.

Không phải syscall nào cũng copy toàn bộ dữ liệu. Một số API dùng mapping, shared memory hoặc cơ chế zero-copy, nhưng vẫn phải thiết lập quyền và vòng đời vùng nhớ an toàn.

### 6.5. Kernel stack và trạng thái CPU

Mã kernel cần stack riêng để lưu biến cục bộ, return address và dữ liệu xử lý. Khi đi vào kernel, kiến trúc và entry code phải bảo đảm kernel dùng stack phù hợp, không tiếp tục ghi stack user tùy tiện.

Trên một số đường entry x86-64, instruction SYSCALL không tự động đổi RSP sang kernel stack. Entry assembly của Linux thực hiện bước chuyển stack và lưu trạng thái bổ sung. Điều này minh họa vì sao không thể suy rộng chi tiết của một instruction thành toàn bộ syscall path.

## 7. Syscall entry trên Linux x86-64

### 7.1. Instruction SYSCALL

Linux x86-64 thường dùng instruction SYSCALL cho system call từ user mode. CPU sử dụng các Model-Specific Registers (MSR) đã được kernel thiết lập để xác định entry point và selector liên quan.

Ở mức khái quát, SYSCALL:

- Lưu địa chỉ lệnh tiếp theo của user vào RCX.
- Lưu RFLAGS vào R11.
- Nạp kernel instruction pointer từ MSR IA32_LSTAR.
- Thiết lập CS/SS theo các giá trị cấu hình trong IA32_STAR.
- Thay đổi mức đặc quyền sang kernel.
- Áp dụng mask cờ trạng thái theo IA32_FMASK.

SYSCALL không tự động lưu tất cả general-purpose registers và không tự động đổi RSP sang kernel stack. Kernel entry code xử lý các bước còn lại.

### 7.2. Thanh ghi syscall ABI Linux x86-64

Linux x86-64 dùng quy ước phổ biến sau:

| Vai trò | Thanh ghi |
| --- | --- |
| Syscall number | RAX |
| Argument 1 | RDI |
| Argument 2 | RSI |
| Argument 3 | RDX |
| Argument 4 | R10 |
| Argument 5 | R8 |
| Argument 6 | R9 |
| Return value | RAX |
| Bị SYSCALL ghi đè cho return path | RCX, R11 |

Lưu ý: System V AMD64 function calling convention cho hàm thông thường dùng RCX cho argument thứ tư, nhưng syscall ABI dùng R10 vì instruction SYSCALL dùng RCX để lưu return address. Đây là hai ABI khác nhau.

### 7.3. Return bằng SYSRET

Sau khi handler hoàn tất, kernel chuẩn bị user instruction pointer và flags rồi có thể dùng SYSRET/SYSRETQ để trở về user mode. Một số trạng thái hoặc điều kiện không phù hợp với SYSRET có thể khiến kernel dùng đường return khác như IRETQ. Kernel phải kiểm tra địa chỉ và trạng thái trước khi quay lại user để tránh tạo lỗ hổng privilege escalation.

### 7.4. Ví dụ syscall ABI

Giả sử Linux x86-64 cần gọi write(fd, buffer, length):

| Thành phần | Giá trị |
| --- | --- |
| RAX | Số syscall write theo ABI Linux x86-64 |
| RDI | file descriptor |
| RSI | địa chỉ buffer user |
| RDX | số byte yêu cầu |
| RAX sau khi trả về | số byte đã ghi hoặc mã lỗi âm ở raw ABI |

Không nên dùng một số syscall number hardcode làm ví dụ portable; số này phụ thuộc kiến trúc và ABI. Wrapper libc sẽ chọn số đúng cho nền tảng đang chạy.

### 7.5. Raw syscall error convention

Ở raw Linux syscall ABI, một số giá trị âm trong khoảng -1 đến -4095 biểu thị mã lỗi -errno. Wrapper libc chuyển dạng này thành giá trị trả về -1 và đặt biến errno của luồng.

Khi dùng hàm POSIX như read() hoặc write(), ứng dụng thường kiểm tra:

~~~c
ssize_t n = read(fd, buffer, size);
if (n == -1) {
    perror("read");
}
~~~

Nếu dùng raw assembly, không được áp dụng quy tắc wrapper libc một cách máy móc; cần tự diễn giải giá trị âm theo ABI.

## 8. Syscall entry trên Linux AArch64

### 8.1. Instruction SVC

Trong AArch64, ứng dụng user space thường thực hiện instruction SVC để yêu cầu exception đồng bộ tới Exception Level cao hơn, thông thường EL1 của kernel.

CPU lưu thông tin exception vào các thanh ghi trạng thái tương ứng của EL đích, bao gồm địa chỉ quay lại và trạng thái xử lý, rồi chuyển điều khiển tới vector table của EL1. Kernel entry code lưu thêm các thanh ghi và dispatch system call.

### 8.2. Linux AArch64 syscall ABI

| Vai trò | Thanh ghi |
| --- | --- |
| Syscall number | X8 |
| Argument 1 đến 6 | X0 đến X5 |
| Return value | X0 |
| Exception instruction | SVC #0 |

Các chi tiết khác như thanh ghi tạm, trạng thái exception và stack được quy định bởi AArch64 ABI và kernel entry code. Không dùng bảng thanh ghi x86-64 cho AArch64.

### 8.3. Return từ exception

Kernel chuẩn bị trạng thái trở về EL0 và dùng cơ chế exception return của ARM, thường qua instruction ERET. CPU khôi phục trạng thái và địa chỉ tiếp tục thực thi theo các thanh ghi exception đã chuẩn bị.

### 8.4. So sánh syscall entry hai kiến trúc

| Khía cạnh | Linux x86-64 | Linux AArch64 |
| --- | --- | --- |
| User privilege | CPL 3 | EL0 |
| Kernel privilege | CPL 0 | EL1 |
| Entry instruction | SYSCALL | SVC #0 |
| Syscall number | RAX | X8 |
| Arguments | RDI, RSI, RDX, R10, R8, R9 | X0-X5 |
| Return value | RAX | X0 |
| Return instruction thường gặp | SYSRETQ, có thể IRETQ | ERET |

Điểm chung là user code đi vào một entry point kernel được kiểm soát, kernel kiểm tra yêu cầu rồi trả về. Thanh ghi và chi tiết trạng thái là ABI riêng của từng kiến trúc.

## 9. System call, exception và interrupt

### 9.1. Exception

Exception là sự kiện đồng bộ phát sinh do instruction đang thực thi hoặc điều kiện liên quan đến instruction. Ví dụ:

- Page fault khi truy cập trang chưa present hoặc vi phạm quyền.
- Divide error khi phép chia không hợp lệ.
- Invalid opcode khi CPU gặp instruction không hợp lệ.
- System call instruction yêu cầu chuyển điều khiển sang kernel.

Exception thường được xử lý ngay tại điểm liên quan tới luồng lệnh đang chạy.

### 9.2. Hardware interrupt

Hardware interrupt thường là sự kiện bất đồng bộ với luồng lệnh hiện tại, đến từ thiết bị hoặc timer. Ví dụ:

- NIC báo packet đã nhận.
- Storage controller báo I/O hoàn tất.
- Timer interrupt yêu cầu kernel cập nhật thời gian hoặc lập lịch.
- Thiết bị báo sự kiện phần cứng.

CPU lưu trạng thái cần thiết và chuyển đến interrupt handler. Kernel xử lý sự kiện rồi tiếp tục luồng phù hợp.

### 9.3. System call là yêu cầu đồng bộ có chủ đích

System call do chương trình chủ động thực hiện qua ABI. Trên AArch64, SVC tạo một synchronous exception tới exception level của kernel. Trên x86-64, SYSCALL dùng cơ chế syscall entry chuyên biệt, không phải hardware interrupt và không đi qua IDT như instruction INT. Cả hai đều đưa điều khiển tới entry point kernel đã được cấu hình.

Tài liệu kiến trúc có thể dùng thuật ngữ trap cho một số exception đồng bộ hoặc software-generated event. Nghĩa chính xác phụ thuộc ISA và hệ điều hành.

### 9.4. Bảng phân biệt

| Loại sự kiện | Nguồn | Ví dụ | Quan hệ với instruction đang chạy |
| --- | --- | --- | --- |
| System call | Chương trình chủ động | read(), write(), mmap() | Đồng bộ; SVC là synchronous exception, SYSCALL có entry mechanism riêng |
| Fault/exception | Điều kiện khi thực thi | Page fault, invalid opcode | Đồng bộ với instruction gây ra |
| Hardware interrupt | Thiết bị/timer | NIC, timer, storage completion | Thường bất đồng bộ |
| Software interrupt/trap | Instruction hoặc cơ chế phần mềm | int instruction trên một số kiến trúc | Đồng bộ theo instruction |

### 9.5. Vì sao cần phân biệt?

Nếu nhầm system call với hardware interrupt, ta dễ hiểu sai nguyên nhân chuyển vào kernel. System call là yêu cầu dịch vụ từ ứng dụng; interrupt là thông báo sự kiện phần cứng; fault là vấn đề hoặc điều kiện phát sinh trong quá trình thực thi. Cả ba có thể đi qua cơ chế entry/handler nhưng dùng vector, trạng thái và cách phục hồi khác nhau.

## 10. Chuyển mức đặc quyền không đồng nghĩa context switch

### 10.1. Privilege transition

Privilege transition là việc CPU chuyển từ mức quyền này sang mức khác, ví dụ user → kernel khi syscall và kernel → user khi trả về.

### 10.2. Context switch

Context switch là việc scheduler ngừng một task/luồng và chuyển CPU sang task/luồng khác. Kernel phải lưu trạng thái của task hiện tại và khôi phục trạng thái task tiếp theo theo kiến trúc.

### 10.3. Một syscall có thể không context switch

Ví dụ getpid() hoặc một read() đọc được dữ liệu đã có sẵn có thể đi vào kernel, xử lý xong rồi trả về cùng task. Có privilege transition nhưng không nhất thiết có context switch.

Một read() trên socket chưa có dữ liệu có thể block. Kernel đưa task vào trạng thái chờ, scheduler chọn task khác chạy. Khi dữ liệu tới và task được đánh thức, scheduler có thể chạy lại task ban đầu. Trường hợp này có context switch.

~~~text
Trường hợp A: syscall nhanh
User task A
   │ syscall
   ▼
Kernel handler
   │ return
   ▼
User task A tiếp tục

Trường hợp B: syscall phải chờ
User task A
   │ read() chưa có dữ liệu
   ▼
Kernel đặt A vào wait queue
   │
   ▼
Scheduler chạy task B
   │ dữ liệu tới, A được wake
   ▼
Scheduler chọn A ở thời điểm phù hợp
   │
   ▼
Kernel hoàn tất read và return
   │
   ▼
User task A tiếp tục
~~~

### 10.4. Vì sao phân biệt quan trọng?

Privilege transition có chi phí entry/exit và xử lý kernel. Context switch có thêm chi phí scheduler, lưu/khôi phục trạng thái và ảnh hưởng cache/TLB. Hai chi phí có liên quan nhưng không đồng nhất.

Khi tối ưu ứng dụng, giảm số syscall có thể giúp giảm overhead; giảm context switch có thể cần giảm blocking, lock contention hoặc tăng batching. Không thể kết luận mỗi syscall đều làm CPU chuyển sang tiến trình khác.

## 11. Quyền truy cập tài nguyên trong kernel

### 11.1. Kernel kiểm tra credentials

Khi một tiến trình mở file, bind socket hoặc yêu cầu thao tác đặc quyền, kernel kiểm tra danh tính và quyền truy cập theo chính sách hiện hành. Các thông tin có thể bao gồm:

- Real UID/GID.
- Effective UID/GID.
- Supplementary groups.
- File mode bits và ACL.
- Linux capabilities.
- Namespace và LSM policy.
- Trạng thái mount, network và user namespace.

Tên trường và quy tắc cụ thể phụ thuộc OS; ví dụ trên tập trung vào Linux.

### 11.2. UID 0 và root

Trên Linux truyền thống, effective UID 0 thường có quyền rất rộng. Nhưng root không phải lúc nào cũng vượt mọi ranh giới:

- User namespace có thể ánh xạ UID 0 bên trong namespace sang một UID không đặc quyền ở host.
- Linux capabilities có thể chia một số quyền quản trị thành các capability riêng.
- Seccomp và LSM có thể tiếp tục giới hạn syscall hoặc hành động.
- Container root không tự động tương đương host root.

Không nên coi UID 0 là bằng chứng mọi thao tác đều được phép trong mọi namespace và policy.

### 11.3. Linux capabilities

Capabilities chia một số quyền quản trị truyền thống thành các nhóm nhỏ hơn, ví dụ:

- CAP_NET_BIND_SERVICE: bind vào cổng Internet đặc quyền theo chính sách Linux.
- CAP_NET_ADMIN: một số thao tác quản trị mạng.
- CAP_SYS_ADMIN: nhóm quyền rất rộng liên quan nhiều thao tác quản trị; thường cần đặc biệt thận trọng.
- CAP_SYS_PTRACE: một số thao tác tracing/ptrace bị kiểm soát.

Capability có nhiều tập và quy tắc kế thừa; ví dụ này chỉ minh họa ý tưởng least privilege. Cấp một capability có thể mở rộng đáng kể khả năng của tiến trình.

### 11.4. Seccomp

Seccomp trên Linux có thể giới hạn system call mà tiến trình được phép thực hiện, thường bằng filter BPF. Chính sách có thể cho phép, từ chối, trả lỗi, gửi signal hoặc áp dụng hành động khác theo syscall và tham số được hỗ trợ.

Seccomp hữu ích để giảm bề mặt tấn công của dịch vụ và container. Nhưng filter cần được thiết kế theo syscall thực tế của ứng dụng; chặn nhầm syscall có thể làm chương trình không khởi động hoặc lỗi ở runtime.

### 11.5. Namespace và LSM

- **Namespaces:** cô lập một số góc nhìn tài nguyên như PID, mount, network, IPC, user và cgroup.
- **Linux Security Modules (LSM):** cung cấp hook chính sách bảo mật như SELinux hoặc AppArmor.
- **File permissions/ACL:** kiểm soát quyền truy cập đối tượng file.
- **Cgroups:** giới hạn và kế toán tài nguyên như CPU, memory, I/O.

Các cơ chế này bổ sung cho privilege level CPU. Một syscall vào kernel chỉ là yêu cầu; quyền thực hiện vẫn phải được kiểm tra.

## 12. User pointer và ranh giới an toàn

### 12.1. Không tin pointer do user cung cấp

System call thường nhận địa chỉ buffer do ứng dụng gửi. Kernel không được mặc định rằng địa chỉ đó hợp lệ hoặc nội dung không thay đổi.

Ví dụ read(fd, user_buffer, count) phải kiểm tra khả năng ghi vào vùng user buffer trước khi copy dữ liệu. Một pointer có thể:

- Không canonical hoặc nằm ngoài user address range.
- Trỏ vào trang chưa map.
- Trỏ vào trang chỉ đọc trong khi kernel cần ghi.
- Bị thay đổi mapping hoặc nội dung bởi thread khác.
- Có count gây overflow khi tính kích thước.

### 12.2. Copy_from_user và copy_to_user

Linux cung cấp các helper như copy_from_user() và copy_to_user() để kernel truy cập vùng nhớ user theo cách có kiểm soát. Chúng có thể phát hiện lỗi truy cập và báo số byte chưa copy.

Kernel code cần kiểm tra kết quả, không giả định copy thành công toàn bộ. Việc dereference trực tiếp user pointer như một kernel pointer thông thường có thể gây lỗi hoặc tạo lỗ hổng.

### 12.3. Kiểm tra kích thước và integer overflow

Nếu syscall nhận count, length hoặc số phần tử, kernel cần kiểm tra phép tính như count × element_size không overflow. Nếu không, một kích thước lớn có thể wrap thành giá trị nhỏ, dẫn đến cấp phát thiếu rồi ghi tràn.

### 12.4. TOCTOU và dữ liệu thay đổi đồng thời

Time-of-check to time-of-use (TOCTOU) xảy ra khi dữ liệu được kiểm tra ở một thời điểm rồi thay đổi trước khi sử dụng. Với user memory, một thread khác có thể sửa nội dung hoặc mapping trong lúc kernel xử lý.

Thiết kế kernel phải copy hoặc giữ snapshot dữ liệu cần thiết, khóa đối tượng phù hợp và kiểm tra lại điều kiện quan trọng. Không nên kiểm tra một pointer rồi tin rằng nội dung tại địa chỉ đó sẽ không thay đổi.

## 13. vDSO và các đường tránh syscall

### 13.1. vDSO là gì?

Linux Virtual Dynamic Shared Object (vDSO) là một vùng mã do kernel cung cấp và map vào không gian địa chỉ user của tiến trình. Một số hàm như clock_gettime() có thể đọc dữ liệu thời gian đã được kernel cập nhật thông qua vDSO, tránh chuyển vào kernel trong trường hợp được hỗ trợ.

vDSO vẫn là mã chạy ở user mode. Nó không trao cho ứng dụng quyền kernel và không cho phép ứng dụng truy cập tùy ý dữ liệu kernel.

### 13.2. Khi nào vDSO dùng được?

Việc có dùng vDSO hay không phụ thuộc:

- Kiến trúc CPU.
- Kernel và phiên bản ABI.
- Clock ID hoặc API được gọi.
- Điều kiện hệ thống và cách kernel cung cấp dữ liệu.
- Wrapper libc và runtime.

Nếu vDSO không hỗ trợ đường gọi đó, wrapper có thể fallback sang system call.

### 13.3. Không phải mọi API libc đều là syscall

Một ứng dụng gọi clock_gettime() có thể không thấy syscall trong strace vì đường gọi được phục vụ bởi vDSO. Ngược lại, một hàm thư viện như printf() có thể dẫn tới write() khi buffer được flush.

Khi đo syscall count, cần hiểu wrapper và vDSO để không kết luận sai từ số syscall quan sát được.

## 14. Ví dụ C: quan sát lời gọi hệ thống

### 14.1. Gọi syscall qua libc

Trên Linux, hàm syscall() trong libc cho phép gọi syscall cụ thể theo số được định nghĩa trong header kiến trúc. Ví dụ sau lấy thread ID của Linux:

~~~c
#define _GNU_SOURCE
#include <stdio.h>
#include <unistd.h>
#include <sys/syscall.h>

int main(void) {
    long tid = syscall(SYS_gettid);

    if (tid == -1) {
        perror("syscall(SYS_gettid)");
        return 1;
    }

    printf("Linux thread id: %ld\n", tid);
    return 0;
}
~~~

syscall() là wrapper của libc, không phải một lời gọi C portable theo POSIX. SYS_gettid và syscall number là đặc thù Linux/kiến trúc. Trong ứng dụng thông thường, ưu tiên API chuẩn khi có.

### 14.2. Quan sát bằng strace

Có thể theo dõi system call của chương trình:

~~~sh
strace -f -e trace=openat,read,write,close ./program
~~~

strace hiển thị syscall, tham số, giá trị trả về và lỗi. Tùy kiến trúc, kernel và vDSO, một số API có thể không xuất hiện vì không đi qua syscall.

### 14.3. Ví dụ wrapper và syscall

~~~c
#include <fcntl.h>
#include <stdio.h>
#include <unistd.h>

int main(void) {
    int fd = openat(AT_FDCWD, "sample.txt", O_RDONLY);
    if (fd < 0) {
        perror("openat");
        return 1;
    }

    char buffer[128];
    ssize_t n = read(fd, buffer, sizeof(buffer));

    if (n < 0) {
        perror("read");
        close(fd);
        return 1;
    }

    if (n > 0 && write(STDOUT_FILENO, buffer, (size_t)n) < 0) {
        perror("write");
        close(fd);
        return 1;
    }

    if (close(fd) != 0) {
        perror("close");
        return 1;
    }

    return 0;
}
~~~

Các API openat(), read(), write() và close() là wrapper user-space dẫn tới syscall tương ứng trên Linux. Một write có thể ghi ít byte hơn yêu cầu; ví dụ rút gọn này kiểm tra lỗi âm nhưng chương trình cần bảo đảm ghi đầy đủ nên sẽ phải có vòng lặp write-all trong ứng dụng thực tế.

### 14.4. Minh họa raw SYSCALL trên x86-64

Đoạn sau chỉ dành cho Linux x86-64 và dùng syscall number getpid là 39 theo ABI của kiến trúc đó:

~~~c
static long raw_getpid_x86_64(void) {
    long result = 39;

    __asm__ volatile (
        "syscall"
        : "+a" (result)
        :
        : "rcx", "r11", "memory"
    );

    return result;
}
~~~

Đây là minh họa ABI, không phải cách gọi nên dùng mặc định. Inline assembly phụ thuộc compiler, kiến trúc và syscall ABI; nó bỏ qua một số tiện ích của libc như chuẩn hóa errno, cancellation và portability. Nếu syscall có tham số, phải đặt chúng đúng thanh ghi và khai báo clobber đầy đủ.

## 15. Chi phí và tối ưu system call

### 15.1. Thành phần chi phí

Một syscall có thể tốn thời gian cho:

- Chuyển privilege và entry/exit.
- Lưu/khôi phục thanh ghi.
- Kiểm tra tham số và quyền.
- Copy dữ liệu giữa user/kernel.
- Tra cứu file descriptor hoặc object.
- Locking, scheduler và xử lý I/O.
- Context switch nếu task block hoặc bị preempt.

Chi phí thay đổi rất lớn theo loại syscall. getpid() đơn giản khác với read() từ storage hoặc ioctl phức tạp.

### 15.2. Batching

Thay vì gọi write() cho từng record nhỏ, ứng dụng có thể gom nhiều record rồi ghi theo batch. Các API vectored I/O như readv()/writev() cho phép nhiều buffer trong một syscall. sendmmsg()/recvmmsg() có thể gom nhiều datagram trong một lần gọi trên Linux.

Batching giảm số lần vào kernel nhưng có thể tăng latency nếu ứng dụng phải chờ gom đủ dữ liệu. Chọn batch theo SLA và workload.

### 15.3. Shared memory và memory mapping

Nếu hai tiến trình cần trao đổi lượng dữ liệu lớn, shared memory có thể giảm copy qua syscall cho từng message. Tuy nhiên, việc thiết lập mapping, đồng bộ, quyền truy cập và vòng đời vùng nhớ vẫn cần kernel API và thiết kế an toàn.

### 15.4. io_uring và asynchronous I/O

Linux io_uring cung cấp giao diện I/O bất đồng bộ dựa trên submission/completion rings. Nó có thể giảm chi phí syscall hoặc cho phép gửi nhiều yêu cầu cùng lúc tùy chế độ và thao tác. Nhưng không phải mọi thao tác đều hoàn toàn không vào kernel; kernel vẫn xác thực, quản lý tài nguyên và hoàn tất I/O.

### 15.5. Đo trước khi tối ưu

Đừng tối ưu bằng cách thay mọi syscall bằng inline assembly. Trước hết hãy đo syscall count, latency, CPU, context switch, blocking và copy overhead. Bottleneck có thể nằm ở storage, network, lock contention hoặc thuật toán ứng dụng chứ không phải syscall entry.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| User mode có thể đổi CPL bằng cách ghi một biến | Privilege state do CPU quản lý; chuyển mức cần cơ chế được kiến trúc cho phép |
| Mọi syscall đều chuyển sang tiến trình khác | Syscall vào kernel rồi có thể trả về cùng task; context switch chỉ xảy ra khi scheduler chuyển task |
| System call là hardware interrupt | Syscall là yêu cầu đồng bộ có chủ đích; hardware interrupt thường đến bất đồng bộ từ thiết bị/timer |
| Mọi hàm libc đều là syscall | Hàm có thể chạy user-space, gọi syscall, dùng cache hoặc vDSO |
| printf() là một syscall | printf() là hàm thư viện; khi flush có thể gọi write() |
| malloc() luôn gọi mmap() | Allocator có thể dùng vùng heap/cache đã có; chỉ yêu cầu thêm bộ nhớ mới có thể vào kernel |
| O_DIRECT hoặc mmap cho phép bỏ qua kernel hoàn toàn | Chúng thay đổi đường dữ liệu; quản lý mapping và quyền vẫn do kernel kiểm soát |
| Ring 1/2 được dùng rộng rãi như kernel subsystem | OS phổ biến thường dùng ring 0 và ring 3 |
| ARM dùng ring 0/3 giống x86 | ARM A-profile dùng Exception Levels như EL0/EL1/EL2/EL3 |
| Kernel có thể tin pointer do user truyền | Kernel phải kiểm tra và truy cập user memory qua cơ chế an toàn |
| UID 0 luôn vượt mọi policy | Namespace, capabilities, seccomp và LSM có thể tiếp tục giới hạn |
| vDSO là syscall nhanh hơn | vDSO là mã user-space dùng dữ liệu kernel cung cấp, có thể tránh syscall |
| SYSCALL tự đổi sang kernel stack | Trên x86-64, entry code kernel xử lý stack switch; instruction không tự đổi RSP |
| Tăng số syscall luôn là bottleneck | Phải đo; I/O, locking, copy và thuật toán có thể chi phối hơn |

## 17. Bài tập tự kiểm tra

### Bài 1: Vì sao cần privilege level?

Nếu một chương trình user có thể ghi CR3 trên x86, nguy cơ nào có thể xảy ra?

**Gợi ý:** Nó có thể thay đổi page-table root và tìm cách truy cập mapping ngoài phạm vi được cấp; CPU giới hạn thao tác này ở mức đặc quyền phù hợp.

### Bài 2: Ring và Exception Level

Ứng dụng Linux x86-64 thường chạy ở ring nào? Kernel thường chạy ở ring nào? Trên AArch64, cặp EL tương ứng là gì?

**Gợi ý:** x86-64 user thường CPL 3, kernel CPL 0; AArch64 user EL0, kernel EL1.

### Bài 3: Lệnh đặc quyền

Một chương trình user cố thực thi lệnh thay đổi control register. CPU thường làm gì?

**Gợi ý:** CPU phát sinh exception/fault theo kiến trúc; kernel xử lý và thường báo lỗi hoặc kết thúc tiến trình.

### Bài 4: Function call hay syscall?

strlen() và read() khác nhau thế nào về privilege transition?

**Gợi ý:** strlen() thường chạy hoàn toàn user-space; read() yêu cầu kernel service và đi qua syscall entry.

### Bài 5: Syscall ABI x86-64

Trong Linux x86-64, syscall number và argument thứ tư nằm ở thanh ghi nào?

**Gợi ý:** Syscall number ở RAX; argument thứ tư ở R10, vì SYSCALL dùng RCX để lưu return address.

### Bài 6: Syscall AArch64

Trong Linux AArch64, syscall number nằm ở đâu và instruction entry là gì?

**Gợi ý:** Syscall number ở X8; ứng dụng dùng SVC #0 để yêu cầu kernel.

### Bài 7: Syscall và context switch

Một getpid() đi vào kernel rồi trả về ngay cho cùng luồng. Có privilege transition không? Có bắt buộc context switch không?

**Gợi ý:** Có chuyển user→kernel→user; không bắt buộc chuyển task.

### Bài 8: Exception hay interrupt?

Page fault do load từ địa chỉ chưa map và interrupt từ NIC báo packet tới khác nhau thế nào?

**Gợi ý:** Page fault là exception đồng bộ gắn với instruction; NIC interrupt thường bất đồng bộ với luồng lệnh đang chạy.

### Bài 9: User pointer

Vì sao kernel không thể tin một pointer và length do ứng dụng truyền?

**Gợi ý:** Pointer có thể không hợp lệ, không có quyền, bị thay đổi đồng thời hoặc length gây overflow; kernel cần kiểm tra và copy an toàn.

### Bài 10: vDSO và strace

Một chương trình gọi clock_gettime() nhiều lần nhưng strace không hiển thị syscall clock_gettime tương ứng. Một lời giải thích hợp lý là gì?

**Gợi ý:** Wrapper có thể dùng vDSO để đọc dữ liệu thời gian ở user mode mà không vào kernel qua syscall ở mỗi lần gọi.

## 18. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Privilege level** | Mức quyền thực thi mà CPU dùng để giới hạn thao tác |
| **User mode** | Chế độ thực thi của ứng dụng với quyền hạn giới hạn |
| **Kernel mode** | Chế độ đặc quyền của kernel |
| **Ring / CPL** | Cách x86 biểu diễn mức đặc quyền hiện tại |
| **Exception Level (EL)** | Các mức đặc quyền trong ARM A-profile |
| **Privileged instruction** | Lệnh chỉ được thực thi ở mức quyền phù hợp |
| **MMU** | Phần cứng dịch địa chỉ và kiểm tra quyền truy cập bộ nhớ |
| **Page-table permission** | Quyền đọc/ghi/thực thi/user-supervisor của mapping |
| **SMEP** | Cơ chế x86 ngăn supervisor thực thi user page |
| **SMAP** | Cơ chế x86 hạn chế supervisor truy cập dữ liệu user page |
| **System call** | Giao diện yêu cầu kernel cung cấp dịch vụ |
| **Syscall ABI** | Quy ước số syscall, thanh ghi tham số và giá trị trả về |
| **Syscall number** | Mã định danh system call trong ABI |
| **Syscall entry** | Đường CPU/kernel chuyển từ user vào handler |
| **Syscall return** | Đường kernel khôi phục trạng thái và trở về user |
| **SYSCALL/SYSRET** | Cặp instruction entry/return phổ biến trên x86-64 |
| **SVC/ERET** | Instruction exception entry/return thường dùng trên AArch64 |
| **Exception** | Sự kiện đồng bộ liên quan đến instruction hoặc trạng thái thực thi |
| **Hardware interrupt** | Sự kiện bất đồng bộ từ thiết bị hoặc timer |
| **Context switch** | Scheduler chuyển CPU từ task này sang task khác |
| **Kernel stack** | Stack kernel dùng khi xử lý task/exception |
| **copy_from_user/copy_to_user** | Helper truy cập dữ liệu giữa kernel và user memory |
| **Credentials** | Thông tin danh tính/quyền của task như UID/GID |
| **Linux capabilities** | Các nhóm quyền quản trị nhỏ hơn quyền root truyền thống |
| **Seccomp** | Cơ chế lọc system call trên Linux |
| **Namespace** | Cơ chế cô lập góc nhìn tài nguyên của tiến trình |
| **LSM** | Framework kiểm soát bảo mật trong Linux |
| **vDSO** | Vùng mã user-space do kernel cung cấp để hỗ trợ một số API không cần syscall |
| **strace** | Công cụ theo dõi system call và signal của tiến trình |
| **IOPL** | Mức đặc quyền I/O trên x86, ảnh hưởng quyền thực thi một số lệnh I/O/interrupt |

CPU dùng privilege level để bảo vệ các thao tác nhạy cảm; ứng dụng yêu cầu dịch vụ kernel qua system call có ABI và entry point được kiểm soát. Kernel kiểm tra tham số, pointer và quyền trước khi thao tác với file, bộ nhớ, thiết bị hoặc mạng. **Hãy phân biệt privilege transition với context switch, syscall với interrupt, và API thư viện với syscall thực sự**; ba phân biệt này giúp đọc trace, hiểu chi phí thực thi và thiết kế chương trình an toàn hơn.
