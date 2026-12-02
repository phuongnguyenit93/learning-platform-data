# Máy vật lý, máy ảo và container khác nhau ở ranh giới nào

Một chương trình chạy trên laptop, một máy chủ ảo của nhà cung cấp đám mây và một container trong cụm Kubernetes đều có thể in ra cùng dòng `Hello, world!`. Tuy vậy, ba môi trường không có cùng **ranh giới chịu trách nhiệm**: ai thực thi lệnh máy, nhân hệ điều hành (*kernel*) nào xử lý system call, tài nguyên nào được chia sẻ, ai cấp phát CPU và RAM, lỗi hoặc cuộc tấn công có thể lan tới đâu, và dữ liệu còn ở đâu khi một tiến trình hay máy dừng.

Hãy hình dung ba cách triển khai một dịch vụ đọc yêu cầu HTTP:

~~~text
(1) Máy vật lý / bare metal
┌───────────────────────────────────────────────┐
│ Application A        Application B            │
├───────────────────────────────────────────────┤
│          Một hệ điều hành / kernel             │
├───────────────────────────────────────────────┤
│ CPU · RAM · Disk · NIC · thiết bị vật lý       │
└───────────────────────────────────────────────┘

(2) Các máy ảo (VM) trên cùng phần cứng
┌────────────────────────┬──────────────────────┐
│ Application A          │ Application B        │
│ Guest OS + guest kernel│ Guest OS + guest kernel│
├────────────────────────┴──────────────────────┤
│ Hypervisor / lớp ảo hóa (cấu trúc tùy nền tảng)│
├───────────────────────────────────────────────┤
│ CPU · RAM · Disk · NIC · thiết bị vật lý       │
└───────────────────────────────────────────────┘

(3) Container kiểu Linux trên một host
┌───────────────────────┬───────────────────────┐
│ Container A           │ Container B           │
│ Process + user space  │ Process + user space  │
├───────────────────────┴───────────────────────┤
│       Kernel Linux của host được chia sẻ       │
├───────────────────────────────────────────────┤
│ CPU · RAM · Disk · NIC (trực tiếp hoặc qua VM) │
└───────────────────────────────────────────────┘
~~~

Sơ đồ mô tả **mô hình điển hình**, không phải mọi kiến trúc có thể có. Chẳng hạn host chạy container có thể chính là một VM; lớp hypervisor có thể có thành phần kernel và user space của hệ điều hành host; một số hệ thống “container” dùng thêm VM hoặc sandbox đặc biệt để tăng cô lập. Điểm quan trọng là **xác định ranh giới thực tế của hệ thống đang xét**, không suy chỉ từ tên sản phẩm.

Bài học **“Máy vật lý, máy ảo và container khác nhau ở ranh giới nào”** thuộc chương **Máy tính và thực thi** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Học phần xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; bài này nối các kiến thức đó với cách chương trình được thực thi trên phần cứng, nhân hệ điều hành, bộ nhớ, mạng, hệ thống tệp, cơ sở dữ liệu và hạ tầng thực tế.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **máy vật lý**, **hệ điều hành**, **tiến trình**, **máy ảo**, **hypervisor** và **container**.
2. Chỉ rõ ranh giới giữa **phần cứng – hệ điều hành – kernel – user space – tiến trình**.
3. Giải thích vì sao VM thông thường có **guest kernel riêng**, còn Linux container điển hình **chia sẻ host kernel**.
4. Mô tả vai trò của CPU virtualization, MMU, bộ nhớ ảo, virtual disk, virtual NIC và I/O virtualization ở mức nền tảng.
5. Hiểu container isolation qua **namespace**, **cgroup**, filesystem layers, quyền và cơ chế bảo mật kernel.
6. Phân biệt **container image, running container, image VM, volume và dữ liệu bền vững**.
7. Theo dõi một system call hoặc request mạng khi chương trình chạy trực tiếp, trong VM hay container.
8. Phân tích hiệu năng dựa trên **công việc, scheduler, CPU, bộ nhớ, I/O, mạng và mức tranh chấp**, thay vì khẳng định một mô hình luôn nhanh.
9. So sánh **ranh giới an toàn, mức tin cậy, cấu hình quyền và failure domain**.
10. Giải thích mô hình **container trong VM, container trên desktop không phải Linux, microVM, sandbox runtime**.
11. Chọn môi trường dựa trên yêu cầu **hệ điều hành, cô lập, mở rộng, cập nhật, chi phí, vận hành và khôi phục**.
12. Nhận biết những sai lầm khi thiết kế dịch vụ: ghi dữ liệu vào lớp tạm của container, coi giới hạn tài nguyên là tài nguyên bảo đảm, dùng `localhost` sai phạm vi, hoặc coi root trong container là root vật lý.
13. Thực hành truy vết tiến trình, ranh giới mạng/tệp và lập luận những thao tác có thể tác động lên host hoặc workload khác.

## 2. Đặt lại từ gốc: máy tính thực thi chương trình như thế nào?

Để so sánh, trước hết cần định nghĩa những lớp mà VM hoặc container sẽ thay đổi.

### 2.1. Phần cứng, CPU, RAM và thiết bị

Một máy tính vật lý có CPU, RAM, lưu trữ và các thiết bị như card mạng (*network interface card*, NIC). CPU thực hiện lệnh máy theo kiến trúc chỉ thị (*instruction set architecture*, ISA), ví dụ x86-64 hoặc ARM64. Các thiết bị được điều khiển thông qua driver và giao diện phần cứng.

- **CPU** thực thi chỉ thị và chuyển giữa những mức đặc quyền theo kiến trúc.
- **RAM** lưu dữ liệu và mã đang cần; quá trình truy cập chịu ảnh hưởng bộ nhớ ảo và hệ thống cache.
- **Ổ lưu trữ** giữ dữ liệu qua việc tắt tiến trình/máy trong phạm vi bảo đảm thiết bị và hệ thống tệp.
- **NIC** trao đổi khung mạng; OS và ứng dụng xử lý giao thức.
- **Firmware/bootloader** tham gia chuỗi khởi động trước khi hệ điều hành hoạt động.

Một chương trình thường **không** được truy cập tùy ý mọi địa chỉ RAM hoặc điều khiển trực tiếp tất cả thiết bị. Hệ điều hành cung cấp lớp điều phối và bảo vệ.

### 2.2. Kernel và user space

**Kernel** là phần có quyền điều khiển đặc biệt của hệ điều hành: quản lý tiến trình, lịch CPU, bộ nhớ ảo, hệ thống tệp, network stack, bảo vệ quyền và các driver liên quan. **User space** là nơi những ứng dụng thông thường chạy với quyền bị giới hạn.

~~~text
                   USER SPACE
    ┌──────────────────────────────────────┐
    │ Ứng dụng / thư viện / runtime         │
    └───────────────────┬──────────────────┘
                        │ system call
                        v
    ┌──────────────────────────────────────┐
    │ KERNEL: process, MM, VFS, network ... │
    └───────────────────┬──────────────────┘
                        │ driver / I/O
                        v
    ┌──────────────────────────────────────┐
    │ Thiết bị / CPU / RAM / storage / NIC  │
    └──────────────────────────────────────┘
~~~

Khi ứng dụng gọi `read()`, `open()`, `send()` hoặc tạo tiến trình, cuối cùng nó sử dụng những giao diện kernel thích hợp. Chính vì vậy, khác biệt **kernel nào nhận system call** là một trong những đường ranh giới quan trọng nhất giữa VM và container.

### 2.3. Tiến trình và luồng

**Tiến trình** là một ngữ cảnh thực thi được OS quản lý, thường có không gian địa chỉ ảo, tài nguyên và thông tin bảo mật riêng. **Luồng** là một luồng thực thi trong tiến trình; nhiều luồng của cùng tiến trình thường chia sẻ phần lớn không gian địa chỉ.

Hai tiến trình bình thường có ranh giới bộ nhớ do kernel thực thi, nhưng vẫn **chia sẻ cùng kernel**, và có thể giao tiếp qua file, socket, shared memory hoặc IPC có quyền truy cập phù hợp.

**Container không thay thế khái niệm tiến trình**. Một container Linux thông thường chứa **một hoặc nhiều tiến trình Linux**, được kernel tổ chức trong những nhóm ngữ cảnh cô lập. Container bản thân không phải CPU, và không cần một nhân Linux mới cho mỗi container.

### 2.4. Các loại ranh giới cần phân biệt

| Ranh giới | Câu hỏi kiểm tra |
|---|---|
| **Phần cứng** | CPU và thiết bị thực thuộc ai, có trừu tượng thành phần cứng ảo không? |
| **Kernel** | System call của chương trình được xử lý bởi kernel nào? |
| **Đặc quyền** | Có được chạy lệnh đặc quyền, nạp module kernel, truy cập thiết bị không? |
| **Không gian tên** | PID, hostname, interface mạng, mount, user ID được nhìn thấy thế nào? |
| **Tài nguyên** | Ai giới hạn hoặc điều phối CPU, RAM, I/O, số tiến trình? |
| **Filesystem và dữ liệu** | Một thay đổi được lưu ở host, virtual disk, writable layer hay volume? |
| **Mạng** | `localhost`, địa chỉ IP, port và firewall thuộc network namespace nào? |
| **Lỗi và bảo mật** | Một lỗi tiến trình, lỗi kernel hoặc sai cấu hình ảnh hưởng phạm vi nào? |
| **Vòng đời** | Restart tiến trình, container, VM, host làm mất/giữ những gì? |
| **Vận hành** | Ai tạo image, cập nhật kernel, backup dữ liệu, giám sát và cấp quyền? |

Cùng một workload có thể nằm trong **nhiều ranh giới lồng nhau**: tiến trình → container → guest OS → VM → hypervisor → host vật lý.

## 3. Máy vật lý (*bare metal*) có ranh giới nào?

**Máy vật lý** là máy tính hiện hữu với phần cứng thật. Khi triển khai **bare metal** theo nghĩa vận hành, hệ điều hành được cài để chạy trên phần cứng ấy mà không cần một VM riêng cho ứng dụng đang xét. Những tiến trình user space được kernel quản lý trực tiếp.

~~~text
Application / process
        │ system calls
        v
Host operating system kernel
        │ drivers / hardware interfaces
        v
CPU · RAM · Disk · NIC
~~~

Điều này **không** có nghĩa ứng dụng user space sở hữu tất cả phần cứng, không có bộ nhớ ảo hay không có cô lập. Hệ điều hành vẫn cấp phát địa chỉ ảo, bảo vệ tiến trình và lên lịch CPU.

### 3.1. Đơn vị bị cô lập là gì?

Nếu chạy hai dịch vụ thông thường trên cùng một OS:

- Mỗi dịch vụ có thể có các tiến trình, tài khoản và quyền tệp riêng.
- Chúng vẫn chia sẻ **cùng nhân hệ điều hành**.
- Lỗi của một dịch vụ không nhất thiết làm hỏng dịch vụ kia.
- Nhưng lỗi nghiêm trọng trong kernel hoặc toàn bộ host, thiếu RAM/disk, hoặc thay đổi cấu hình hệ thống có thể ảnh hưởng tất cả dịch vụ cùng host.

Vì vậy “chạy bare metal” **không có nghĩa không có isolation**, mà nghĩa là không có lớp **guest OS tách riêng** cho workload đó trong mô hình này.

### 3.2. Quyền vận hành và cập nhật

Trên bare metal do mình quản trị, nhóm vận hành thường chịu trách nhiệm firmware, kernel, driver, phân vùng lưu trữ, networking, giám sát và phần mềm ứng dụng. Một số nhà cung cấp dịch vụ bare-metal hỗ trợ quản lý phần cứng hoặc khởi tạo OS, nên mức trách nhiệm thực tế tùy hợp đồng dịch vụ.

### 3.3. Bare metal có phải lúc nào nhanh nhất?

Không thể kết luận đơn giản. Thiếu một lớp guest VM có thể giảm một số chi phí virtualization, nhưng hiệu năng còn phụ thuộc scheduler, phân vùng NUMA, cache, RAM, I/O, network, drivers, ứng dụng, contention, độ ưu tiên và cơ chế tăng tốc. Một VM được cấu hình tốt với paravirtualized drivers có thể có hiệu năng gần với môi trường host cho nhiều workload; một bare-metal host cấu hình kém vẫn có thể chậm.

**Hãy so sánh đúng workload, giới hạn tài nguyên và điều kiện tải** thay vì dựa trên nhãn bare metal.

## 4. Máy ảo (*virtual machine*): ranh giới ở phần cứng trừu tượng và guest kernel

Một **máy ảo hệ thống** (*system virtual machine*) tạo ra một môi trường giống một máy tính độc lập: có CPU ảo, bộ nhớ ảo theo lớp guest, disk/NIC ảo và khả năng **khởi động một hệ điều hành khách** (*guest OS*).

~~~text
┌──────────────────────┐   ┌──────────────────────┐
│ VM A                 │   │ VM B                 │
│ App A                │   │ App B                │
│ Guest user space     │   │ Guest user space     │
│ Guest kernel A       │   │ Guest kernel B       │
│ Virtual CPU/RAM/disk │   │ Virtual CPU/RAM/disk │
└──────────┬───────────┘   └──────────┬───────────┘
           │                          │
           └────────────┬─────────────┘
                        v
           Hypervisor / Virtual Machine Monitor
                        │
                        v
               Physical CPU/RAM/I/O
~~~

Điểm nổi bật: **VM A và VM B có thể chạy hai kernel khách khác nhau**. Nếu guest Linux A thực hiện system call, lệnh được xử lý theo giao diện kernel Linux A, không trực tiếp theo API syscall của guest B. Hypervisor giúp guest thực thi trên phần cứng chia sẻ và giới hạn quyền đối với host và VM khác.

### 4.1. Hypervisor hay Virtual Machine Monitor (VMM)

**Hypervisor/VMM** là lớp cơ chế cho phép tạo và quản lý các VM, phân phối tài nguyên vật lý và kiểm soát những thao tác đặc quyền/thiết bị ảo. Tùy nền tảng, chức năng này có thể nằm ở phần mềm bare-metal, kernel host, user-space VMM hoặc kết hợp nhiều thành phần.

Những cách phân loại phổ biến:

- **Type 1**: hypervisor chạy trực tiếp trên phần cứng theo mô hình truyền thống.
- **Type 2**: hypervisor chạy dựa trên một OS chủ trong mô hình desktop truyền thống.

Phân loại này là **mô hình học tập**, không đủ mô tả chi tiết những hệ thống như KVM trên Linux, nơi một phần cơ chế nằm trong kernel host và một phần emulation/VMM nằm ở user space. Do đó không nên chỉ nhìn nhãn Type 1/Type 2 để khẳng định tính an toàn hay hiệu năng.

### 4.2. Virtual CPU, guest OS và CPU thật

VM thường nhận một hoặc nhiều **vCPU**, được hypervisor/host lên lịch lên CPU vật lý. Nếu guest có 4 vCPU, điều này không nhất thiết có nghĩa nó sở hữu 4 core vật lý riêng.

Trong những CPU hỗ trợ ảo hóa phần cứng, cơ chế như Intel VT-x, AMD-V và các công nghệ quản lý bộ nhớ phân trang hai tầng giúp guest chạy phần lớn chỉ thị thông thường, trong khi những thao tác cần kiểm soát sẽ được phần cứng/hypervisor xử lý. Cách thực hiện chính xác phụ thuộc CPU và hệ thống ảo hóa.

### 4.3. Bộ nhớ của VM và bộ nhớ ảo hai tầng

Một tiến trình trong guest có thể thấy **địa chỉ ảo của tiến trình guest**. Kernel guest quản lý ánh xạ tới **bộ nhớ vật lý theo góc nhìn guest**; lớp virtualization tiếp tục ánh xạ những địa chỉ đó tới bộ nhớ vật lý host.

~~~text
Guest process virtual address
              │
              v
 Guest kernel page tables
              │
              v
Guest physical address (GPA)
              │
              v
Hypervisor/CPU second-stage translation
              │
              v
Host physical memory
~~~

Trong triển khai thực, CPU có thể dùng các cơ chế TLB, phân trang hai tầng hoặc tối ưu khác. Không phải mỗi lần truy cập bộ nhớ đều cần một lời gọi phần mềm riêng vào hypervisor.

### 4.4. Virtual disk và virtual NIC

Disk của guest có thể là **một file ảnh đĩa** hoặc volume/block device được cấp cho VM. Từ bên trong guest, nó có thể xuất hiện là một thiết bị đĩa; kernel guest tạo filesystem và quản lý các tệp bên trong. Từ phía host/hypervisor, dữ liệu nằm trong file hoặc thiết bị lưu trữ được gán.

NIC của guest được trình bày như **card mạng ảo**; luồng gói tin được chuyển qua switch ảo, bridge, NAT hoặc cấu hình mạng khác. Các driver **paravirtualized** như virtio trong môi trường phù hợp giúp guest phối hợp hiệu quả với host, thay vì luôn giả lập chi tiết một thiết bị phần cứng cũ.

### 4.5. VM không nhất thiết có GUI

Một VM có thể chạy Linux server không có màn hình đồ họa, chỉ cung cấp SSH và dịch vụ nền. “Máy ảo” ở đây là **ranh giới phần cứng và kernel khách**, không phải một cửa sổ desktop hiển thị trên màn hình.

### 4.6. Boot và vòng đời VM

Một VM thường cần:

1. Tạo cấu hình VM và gán vCPU/RAM/disk/NIC.
2. Khởi động firmware/bootloader ảo hoặc cơ chế boot tương ứng.
3. Nạp guest kernel.
4. Khởi chạy các dịch vụ và tiến trình trong guest.
5. Thực hiện workload.
6. Shutdown/reboot/snapshot theo policy.

So với việc chỉ khởi chạy một process trên cùng kernel, boot guest OS thường thêm công việc và thời gian; mức chênh lệch thực tế phụ thuộc cách cấu hình và loại VM.

## 5. Container: ranh giới ở không gian tiến trình, namespace và tài nguyên kernel

Một **Linux container điển hình** không khởi động guest kernel riêng. Nó nhóm một số tiến trình Linux trong những môi trường được cô lập bằng các cơ chế kernel và cấp một *user-space filesystem/runtime* chứa thư viện và chương trình cần thiết.

~~~text
┌─────────────────────┐  ┌─────────────────────┐
│ Container A         │  │ Container B         │
│ app + libraries     │  │ app + libraries     │
│ process(es)         │  │ process(es)         │
│ filesystem view A   │  │ filesystem view B   │
│ network view A      │  │ network view B      │
└──────────┬──────────┘  └──────────┬──────────┘
           │     system calls       │
           └──────────┬─────────────┘
                      v
             SHARED HOST KERNEL
        namespaces · cgroups · security
                      │
                      v
            Physical or virtual host
~~~

Container có **process isolation và môi trường user space riêng theo cấu hình**, nhưng các process vẫn sử dụng **kernel chung**. Một chương trình trong container gọi Linux syscall thông thường vào host kernel, chứ không qua một kernel khách riêng như trong VM.

### 5.1. Container có phải một “máy thu nhỏ” không?

Không. Container có thể có tên máy, PID bắt đầu từ 1 trong PID namespace và cây thư mục gốc riêng, tạo **cảm giác giống một hệ điều hành độc lập**. Nhưng đó là **góc nhìn được kernel cô lập**, không phải một kernel Linux mới hay firmware riêng cho từng container.

Một container có thể chỉ chạy một tiến trình, hoặc nhiều tiến trình; chính sách “một service chính mỗi container” là **thói quen vận hành** hữu ích cho lifecycle/logging, không phải ràng buộc tuyệt đối của công nghệ.

### 5.2. Image là gì?

**Container image** thường là một cấu trúc gồm metadata và các lớp filesystem (*layers*) để tạo môi trường user space cần chạy chương trình. Một image có thể chứa runtime, thư viện, file cấu hình và ứng dụng, nhưng **không chứa một kernel Linux độc lập cần boot cho mỗi container** theo mô hình thông dụng.

Một image không phải một process đang chạy. Nhiều container có thể được tạo từ cùng image mà có **trạng thái ghi và vòng đời khác nhau**.

### 5.3. Runtime có vai trò gì?

Công cụ như Docker hoặc Podman cung cấp trải nghiệm build/run/quản lý container. Các thành phần như containerd, OCI runtime hoặc cơ chế khác có thể tham gia cấu hình filesystem, namespace, cgroup, quyền và khởi chạy tiến trình.

**Container không đồng nghĩa Docker.** Docker là hệ công cụ phổ biến; công nghệ Linux container dựa trên những cơ chế của kernel và hệ sinh thái runtime rộng hơn.

### 5.4. Container trong VM vẫn là container

Trong nhiều nền tảng đám mây:

~~~text
Application process
       ↓
Container runtime/isolation
       ↓
Guest Linux kernel
       ↓
VM virtual hardware
       ↓
Hypervisor
       ↓
Physical host
~~~

Ở đây **container chia sẻ kernel của VM đang làm host của container**, trong khi VM có kernel khách riêng so với host vật lý bên dưới. Một workload có thể đồng thời là “tiến trình trong container” và “chạy trên VM”; hai mô tả không mâu thuẫn.

### 5.5. Kết luận tạm về ranh giới

- **Bare metal**: hệ điều hành quản lý trực tiếp phần cứng ở tầng đang xét.
- **VM**: ranh giới cô lập chứa một **guest OS/kernel** chạy trên phần cứng ảo do hypervisor trình bày.
- **Container Linux điển hình**: ranh giới cô lập **nhóm tiến trình/user space trên một kernel dùng chung**.

Những ranh giới này có thể **lồng ghép**, và mọi kết luận về hiệu năng hoặc bảo mật cần xét lớp thực tế và chính sách cấu hình chứ không chỉ định dạng triển khai.

## 6. Container isolation: namespace cô lập điều gì?

Trong Linux, **namespace** cho một nhóm tiến trình nhìn thấy một phiên bản có giới hạn hoặc riêng biệt của một số tài nguyên hệ thống. Nó không tạo một kernel mới mà thay đổi **góc nhìn và phạm vi định danh** khi tiến trình tương tác với kernel chung.

### 6.1. Các namespace quan trọng

| Namespace | Cô lập hoặc điều chỉnh góc nhìn nào? | Ví dụ khi quan sát từ container |
|---|---|---|
| **PID** | Không gian định danh tiến trình và quan hệ process nhìn thấy | Một tiến trình có thể thấy mình là PID 1 trong namespace |
| **Mount** | Tập điểm gắn kết filesystem | Container có cây mount riêng theo cấu hình |
| **Network** | Interface, IP, routing table, socket, firewall/network stack view | Container có giao diện `eth0` và `lo` riêng |
| **UTS** | Hostname và domain name kiểu UTS | Thay hostname container không nhất thiết thay hostname host |
| **IPC** | Một số không gian tài nguyên IPC như System V IPC/POSIX message queue | Giảm chia sẻ ngầm tài nguyên IPC |
| **User** | Ánh xạ user/group ID và quyền theo namespace | UID 0 bên trong có thể ánh xạ tới UID không đặc quyền bên ngoài |
| **Cgroup** | Góc nhìn của cây cgroup | Có thể không thấy toàn bộ cây nhóm tài nguyên của host |
| **Time** | Một số đồng hồ liên quan namespace theo khả năng của kernel | Góc nhìn về một số đồng hồ có thể được dịch offset |

Các cơ chế có điều kiện hỗ trợ và cấu hình cụ thể; không phải mọi container hoặc phiên bản kernel đều dùng **đầy đủ** mọi namespace. Cũng không có namespace “cho tất cả thứ trên máy” đủ để tự mình tạo hàng rào bảo mật.

### 6.2. PID 1 trong container không phải PID 1 của host

Giả sử ứng dụng `server` được chạy làm tiến trình đầu tiên của một PID namespace container:

~~~text
Host PID namespace              Container PID namespace
------------------              -----------------------
PID 1: init/system manager      PID 1: server
PID 4782: server  ───────────>  PID 1: server
PID 4800: helper  ───────────>  PID 7: helper
~~~

Các PID ở sơ đồ chỉ để minh họa. **Cùng một tiến trình kernel quản lý** có thể mang các PID khác nhau ở những PID namespace. Container không nhờ vậy có một kernel riêng.

PID 1 trong Linux còn có những trách nhiệm hành vi tín hiệu và thu gom tiến trình con liên quan đến cách vận hành. Nếu ứng dụng không xử lý signal hoặc không reaping zombie process đúng, shutdown/health check có thể không như mong đợi. Có thể dùng một init nhỏ hoặc supervisor khi workload cần, thay vì mặc định mọi image phải có một init đầy đủ như VM.

### 6.3. Mount namespace và “thư mục gốc” nhìn thấy

Một container có thể thấy `/app`, `/usr`, `/etc` dưới cây filesystem được tạo từ image và các mount được cấp. Điều đó **không có nghĩa ổ đĩa vật lý bị sao chép toàn bộ**. Runtime và kernel dùng mount namespace, cơ chế filesystem nhiều lớp và mapping để cung cấp cây file riêng.

Nếu cho container **bind mount** một thư mục host vào `/data`, những thay đổi ở `/data` có thể tác động tới thư mục host thật theo quyền và mode mount. Vì thế namespace filesystem không tự cho phép ghi bất kỳ file host nào; **những mount được cấp là phần quan trọng của ranh giới**.

### 6.4. Network namespace và `localhost`

Mỗi network namespace có thể có interface loopback riêng. Với một container có network namespace riêng, `127.0.0.1` thường chỉ chính namespace của container đó, **không phải máy vật lý hoặc container khác**.

Nếu container A gọi `http://127.0.0.1:5432`, nó tìm dịch vụ nghe trên loopback trong **network namespace của A**, trừ những cấu hình chia sẻ network namespace hoặc forwarding đặc biệt. Đây là nguồn lỗi cấu hình ứng dụng rất phổ biến.

### 6.5. User namespace: root nhìn thấy khác root thực

Trong một user namespace, tiến trình có thể thấy UID 0 bên trong nhưng được ánh xạ sang UID không đặc quyền trên host. Đây là một biện pháp giảm phạm vi quyền trong các cấu hình phù hợp.

Tuy nhiên, **không phải container nào cũng bật user namespace**, và không thể suy rằng root trong mọi container là vô hại. Một container có khả năng đặc quyền cao, device mount rộng hoặc quyền truy cập Docker socket của host có thể tác động nghiêm trọng lên host dù chạy trong tên gọi “container”.

### 6.6. Namespace là góc nhìn, không phải quota

Namespace giúp tách phạm vi tên và một số tài nguyên, nhưng không tự ngăn một process sử dụng quá nhiều CPU hoặc RAM. Muốn kiểm soát lượng tài nguyên, cần cơ chế như **cgroup**, scheduler và các giới hạn khác. Cần phân biệt **isolation về cách nhìn** và **resource accounting/limiting**.

## 7. Cgroup: giới hạn và hạch toán tài nguyên

Linux **control groups (cgroups)** nhóm tiến trình để thống kê, điều phối hoặc hạn chế mức sử dụng tài nguyên theo controller và cấu hình.

### 7.1. Những nhóm tài nguyên thường gặp

- **CPU**: điều phối trọng số và quota thời gian CPU theo quy tắc scheduler.
- **Memory**: giới hạn bộ nhớ được tính cho cgroup và chính sách khi áp lực bộ nhớ.
- **PIDs**: hạn chế số tác vụ/tiến trình theo controller và cách đếm kernel.
- **I/O**: điều phối hoặc hạn chế các dòng I/O với thiết bị hỗ trợ.
- Các controller khác có thể khả dụng theo phiên bản kernel và chính sách của host.

Một container có thể vừa được đặt vào namespace riêng vừa được liên kết tới một cgroup, nhưng đây là **hai trục khác nhau**: namespace không thay quota, cgroup không tự tạo filesystem/network namespace riêng.

### 7.2. CPU limit không nhất thiết là số core vật lý riêng

Giả sử container được cấu hình một CPU quota tương đương trung bình 1 CPU trong một chu kỳ được chọn. Nó không nhất thiết có một physical core riêng hoặc luôn được chạy ngay khi cần; scheduler vẫn phải phân phối thời gian CPU với các workload khác.

Các yếu tố có thể ảnh hưởng thời gian phản hồi:

- Mức tranh chấp vCPU/core thật.
- CPU throttling khi vượt quota.
- Trọng số CPU tương đối khi có cạnh tranh.
- NUMA và cache contention.
- Tác vụ I/O chờ dữ liệu, không chỉ chờ CPU.

Vì thế không nên nhìn số `--cpus=2` rồi kết luận ứng dụng được dành riêng hai lõi vật lý không chia sẻ.

### 7.3. Memory limit và OOM

Một giới hạn RAM cho container thường làm thay đổi cách kernel quản lý và tính bộ nhớ trong cgroup. Khi vượt giới hạn, kernel có thể cố thu hồi một số bộ nhớ hoặc kích hoạt cơ chế **out-of-memory** theo cấu hình, có thể kết thúc một hay nhiều tiến trình.

Memory limit không tạo ra **một thanh RAM vật lý riêng biệt** cho container. Các tiến trình vẫn chia sẻ bộ nhớ vật lý host với kernel và workload khác, chịu tác động của cache, memory pressure và chính sách OS.

### 7.4. Ví dụ minh họa giới hạn tài nguyên

Một lệnh Docker ví dụ:

~~~bash
docker run --rm \
  --name constrained-web \
  --cpus="1.5" \
  --memory="512m" \
  --pids-limit=128 \
  example-web:1.0
~~~

Ý nghĩa **theo một môi trường Docker hỗ trợ các option này**:

- `--cpus="1.5"` đặt quota CPU theo semantics của runtime.
- `--memory="512m"` cấu hình giới hạn memory container.
- `--pids-limit=128` giới hạn số tác vụ theo controller.
- `--rm` xóa metadata/container sau khi kết thúc theo chính sách của công cụ.

Đây là **lệnh minh họa, không cần chạy để hiểu bài**. Image `example-web:1.0` chỉ là tên giả định, không được xem là image có sẵn. Giá trị hiệu lực còn tùy OS, quyền, cgroup version, driver và các tính năng runtime.

### 7.5. Reservation, limit và thực tế cấp phát

Một bộ điều phối có thể phân biệt:

- **Request/reservation**: thông tin dùng để xếp workload và phân bổ kỳ vọng.
- **Limit/quota**: mức sử dụng bị giới hạn theo controller.
- **Actual usage**: tài nguyên thực đang dùng.
- **Node capacity**: dung lượng host/VM có thể cung cấp.

Trong Kubernetes, CPU/memory **requests** hỗ trợ scheduler quyết định đặt Pod; **limits** kiểm soát tiêu thụ theo cơ chế được hỗ trợ. Request không tự tạo một CPU vật lý “thuộc riêng” Pod, còn limit không thay việc phân tích OOM và throttling.

### 7.6. Cgroup không tự giải quyết lỗi nghiệp vụ

Một chương trình bị giới hạn RAM vẫn có thể rò rỉ logic, đọc sai dữ liệu, gây deadlock hoặc xử lý giao dịch sai. Hạn mức giúp giảm tác động tài nguyên lên host/workload khác nhưng **không kiểm chứng thuật toán**.

## 8. Filesystem và lưu trữ: ranh giới dữ liệu dễ gây nhầm nhất

Có ba thứ cần phân biệt: **image chỉ-đọc/nguồn tạo môi trường**, **lớp ghi trong thời gian chạy**, và **dữ liệu bền vững được gắn từ bên ngoài**.

### 8.1. Bản chất của container image layers

Một image OCI điển hình có các lớp filesystem và metadata. Khi tạo container, runtime có thể tổ chức một view filesystem dựa trên các lớp có sẵn và một lớp ghi riêng của container, thường qua cơ chế overlay/copy-on-write phù hợp nền tảng.

~~~text
       Image layer N      ┐
       Image layer N-1    │ thường dùng chung / chỉ đọc
       Base image layer   ┘
                │
                v
     Container writable layer
                │
                v
   Filesystem view cho process container
~~~

Việc “dùng chung layer” là cách tối ưu lưu trữ và phân phối, không có nghĩa mọi container có cùng lớp ghi. Thay đổi trong writable layer của container A không tự thay đổi image ban đầu hoặc writable layer của container B.

### 8.2. Xóa container và dữ liệu tạm

Nếu ứng dụng ghi dữ liệu quan trọng vào `/app/uploads` trong writable layer của container, việc **xóa và tạo lại container** thường làm mất những thay đổi đó khỏi phiên container mới. Container restart trên cùng instance và container recreation là hai tình huống khác; không nên gộp lại trong một câu “restart là mất mọi dữ liệu”.

Muốn giữ dữ liệu qua việc tạo/xóa container, thường dùng **volume** hoặc **bind mount** có vòng đời độc lập với writable layer, hay lưu trữ bên ngoài như object storage/DB.

### 8.3. Volume và bind mount

Ví dụ minh họa:

~~~bash
docker run --rm \
  --name sample-db \
  --mount type=volume,source=orders-data,target=/var/lib/exampledb \
  exampledb:1.0
~~~

Một **named volume** có thể được giữ lại sau khi container kết thúc theo lifecycle riêng của volume. Image `exampledb:1.0` chỉ là minh họa, không phải lời khuyên cài một hệ quản trị DB cụ thể. Một **bind mount** gắn đường dẫn host vào container, đem theo quyền và rủi ro truy cập host tương ứng.

Volume không tự bảo đảm backup, replication hoặc độ bền khi thiết bị vật lý hỏng. Nó chỉ làm rõ **vòng đời storage độc lập với container** trong phạm vi nền tảng.

### 8.4. VM disk khác writable layer của container

VM thông thường có virtual disk, thường chứa **filesystem và cài đặt hệ điều hành khách**. Có thể boot VM nhiều lần và giữ thay đổi trên disk ấy, nếu không dùng chế độ disk tạm/ephemeral hoặc chính sách reset khác.

Snapshot disk VM, snapshot memory và snapshot volume bên ngoài là những thứ khác nhau. Một snapshot disk đang được ứng dụng ghi mạnh có thể không đại diện cho một trạng thái **ứng dụng nhất quán**, trừ khi có cơ chế freeze/quiesce/transaction backup phù hợp.

### 8.5. Tính bền vững không gắn trực tiếp với VM hay container

Cả VM và container đều có thể:

- Ghi vào ổ đĩa tạm có thể bị xóa;
- Ghi vào volume bền vững độc lập;
- Lưu dữ liệu ở DB/object storage bên ngoài;
- Bị mất dữ liệu nếu không có backup/replication hoặc hạ tầng lỗi.

Do đó “VM lưu dữ liệu, container không lưu dữ liệu” là một **khẩu quyết sai**. Cần hỏi **dữ liệu được gắn ở đâu và vòng đời được định nghĩa thế nào**.

### 8.6. File permissions và quyền mount

Việc một file xuất hiện trong container không chứng minh container được quyền đọc/ghi nó. Còn có:

- UID/GID và user-namespace mapping.
- Quyền filesystem và ACL.
- Mount mode chỉ đọc hay đọc–ghi.
- SELinux/AppArmor hoặc cơ chế kiểm soát truy cập khác.
- Trường hợp file được chia sẻ bởi nhiều workload đồng thời.

Ngược lại, nếu một container có một bind mount đọc–ghi tới thư mục nhạy cảm, nó có thể sửa dữ liệu thật trên host theo những quyền có hiệu lực. **Ranh giới filesystem cần được thiết kế, không thể suy từ lớp vỏ container.**

## 9. Ranh giới mạng: host, guest, container và `localhost`

Mạng là nơi nhận định sai “chạy trên cùng máy” gây nhiều lỗi nhất.

### 9.1. Network của bare-metal process

Hai tiến trình trên cùng network namespace host thường cùng dùng một tập interface và bảng định tuyến. Một dịch vụ nghe `127.0.0.1:8080` có thể được tiến trình khác cùng namespace gọi qua địa chỉ đó, tùy firewall và kiểm soát quyền.

Nhưng **một cổng TCP cụ thể** không thể tùy ý được nhiều socket cùng chiếm theo cách giống nhau; cần xét địa chỉ bind, protocol, option socket và kiến trúc load balancing.

### 9.2. Network của VM

VM có NIC ảo và network stack của guest. VM có thể nhận địa chỉ IP riêng trên một mạng ảo, bridge hoặc VLAN. Hypervisor/host và hạ tầng mạng có thể dùng NAT, routing, firewall và switch ảo để kết nối VM ra bên ngoài.

`127.0.0.1` bên trong VM là loopback của **guest**, không tự trỏ đến host hay VM khác. Muốn ứng dụng từ host truy cập dịch vụ guest, cần một đường mạng: địa chỉ guest được định tuyến, port forwarding hoặc cấu hình riêng.

### 9.3. Network của container

Một container Linux có network namespace riêng thường có loopback và interface ảo, có thể nối vào bridge của host qua một cặp virtual Ethernet (*veth*). Các gói tin đi qua network namespace, bridge/routing/NAT theo cấu hình.

~~~text
Container A           Host (có thể là một VM)         Bên ngoài
┌───────────┐
│ app:8080  │
│ eth0      ├─ veth ─> bridge/routing/NAT ── NIC ──> mạng
│ lo        │
└───────────┘
~~~

Không phải mọi container đều dùng bridge: có cấu hình dùng host network, none network, plugin overlay, macvlan hoặc các chế độ khác. Vì vậy phải kiểm tra runtime/network mode cụ thể.

### 9.4. Publish port không phải chuyển ứng dụng sang host

Ví dụ minh họa:

~~~bash
docker run --rm \
  --name web-sample \
  -p 127.0.0.1:8080:80 \
  sample-web:1.0
~~~

Với chế độ mạng Docker hỗ trợ kiểu publish này, cổng 8080 trên loopback của host được chuyển tới cổng 80 của container. Container vẫn có tiến trình và network namespace của nó. Nếu ứng dụng bên trong container chỉ bind `127.0.0.1:80` của container trong một cấu hình bridge, việc truy cập qua forwarded port có thể không hoạt động như mong đợi; dịch vụ thường cần bind trên interface phù hợp (ví dụ `0.0.0.0` bên trong container) và có chính sách firewall đúng.

**Cẩn trọng bảo mật:** Publish trên `0.0.0.0:8080` của host có thể làm dịch vụ truy cập được từ mạng ngoài tùy cấu hình firewall, NAT và nền tảng. Không coi `-p` là “chỉ mở cho localhost” nếu không chỉ định và xác minh bind address.

### 9.5. Container A muốn gọi container B

Giả sử service web và database chạy trong hai container có mạng riêng. Trong web container, `localhost` là chính web container; nó **không phải database container**. Trong một mạng container cung cấp service discovery, web có thể gọi DB bằng tên dịch vụ/địa chỉ của DB được cấp.

~~~text
Web container ──> service name / network address ──> DB container
      |
      └──> localhost ──> chỉ web container theo mặc định
~~~

Nếu hai container cùng dùng **một network namespace** (ví dụ trong một số cấu trúc Pod), `localhost` có thể là giao diện loopback chung. Đây là ngoại lệ có chủ đích cần nhớ; không suy rằng mọi container đều có namespace riêng.

### 9.6. DNS, firewall và network policy

Một container được tách network namespace **không tự có chính sách chặn mọi luồng mạng khác**. Khả năng liên hệ còn phụ thuộc bridge, route, NAT, ACL/firewall, network policy và cấu hình DNS.

Trong một hệ có nhiều tenant, cần thiết kế:

- Workload nào được phép kết nối đến DB nào.
- Port nào được công bố ra ngoài.
- Dịch vụ định danh lẫn nhau bằng gì.
- Traffic có cần mã hóa/mTLS hay không.
- Cách giám sát lưu lượng và phát hiện truy cập không được phép.

Isolation ở mức namespace và **ủy quyền truyền thông** là hai bài toán khác nhau.

## 10. Bảo mật: ranh giới tin cậy mạnh ở đâu?

### 10.1. VM tách guest kernel, container chia sẻ kernel

Một VM thông thường có guest kernel; lỗi trong tiến trình của VM không tự chạy trong kernel host. Nhưng nếu có lỗ hổng hypervisor, device emulation, cấu hình passthrough hay kênh quản lý, vẫn tồn tại đường ảnh hưởng sang host và VM khác.

Một container Linux thông thường dùng trực tiếp kernel host thông qua system calls. Vì vậy bề mặt tấn công tới **kernel chia sẻ** là một mối quan tâm quan trọng: một lỗi kernel có thể vượt ranh giới của container nếu khai thác được.

**Không có mô hình nào là bảo mật tuyệt đối.** Mức rủi ro phụ thuộc cấu hình, vá lỗi, độ rộng quyền, workload, threat model và các biện pháp bảo vệ bổ sung.

### 10.2. Các lớp phòng vệ của container

Một cấu hình container có thể dùng nhiều cơ chế:

| Cơ chế | Vai trò chính | Điều không được kết luận |
|---|---|---|
| Namespace | Giới hạn góc nhìn PID/mount/network/user… | Không tự giới hạn CPU/RAM và mọi quyền kernel |
| Cgroup | Hạch toán/giới hạn tài nguyên | Không phải firewall hoặc ranh giới identity |
| Linux capabilities | Phân nhỏ một số đặc quyền root | Không thay toàn bộ cơ chế kiểm soát truy cập |
| Seccomp | Lọc một tập system call/đường gọi | Không tự chặn mọi hành vi độc hại qua syscall còn được phép |
| LSM như AppArmor/SELinux | Bổ sung chính sách truy cập tài nguyên | Cần profile/policy đúng và chế độ enforce phù hợp |
| Read-only filesystem | Giảm khả năng ghi vào vùng được cấu hình | Không chặn ghi vào writable mount vẫn được cấp |
| Rootless/user namespace | Hạn chế tác động quyền host trong mô hình tương ứng | Không tự loại bỏ mọi đường leo thang |
| Network policy/firewall | Giới hạn luồng kết nối | Không chứng minh image hoặc ứng dụng không có lỗ hổng |

Các biện pháp này có thể phối hợp theo **defense in depth**. Một chỉ số “container chạy thành công” không chứng minh tất cả chính sách đã được áp dụng.

### 10.3. Privileged container và host mounts

Một container được chạy với quyền kiểu `--privileged` hoặc được gắn nhiều thiết bị và đường dẫn host nhạy cảm có thể nhận khả năng tác động tới host mạnh hơn nhiều so với container hạn chế thông thường.

Đặc biệt, cấp quyền truy cập tới **socket điều khiển container runtime của host** cho một workload có thể cho phép workload yêu cầu runtime thực hiện những hành động rất mạnh trên host tùy quyền API. Vì vậy không nên gọi container có các quyền ấy là “sandbox không đáng tin có thể chạy tùy ý”.

### 10.4. Root trong container không đồng nghĩa vô hại

UID 0 trong container là thông tin theo user namespace và khả năng ánh xạ quyền. Nếu không có user namespace hoặc nếu cấu hình capabilities/mount không hạn chế đúng, root trong container có thể có phạm vi nguy hiểm khi truy cập kernel và tài nguyên được cấp.

Một cách phòng vệ phổ biến là chạy ứng dụng không cần đặc quyền với **UID không phải root**, giảm capabilities và chỉ cấp mount/network cần thiết, nhưng vẫn cần xét loại workload và threat model.

### 10.5. VM cũng cần hardening

VM có guest kernel riêng nên cung cấp một ranh giới bổ sung trong nhiều mô hình, nhưng người vận hành vẫn phải:

- Cập nhật guest OS và phần mềm.
- Cấu hình firewall và secret.
- Hạn chế quyền quản lý hypervisor/cloud account.
- Giảm quyền truy cập host/guest integration.
- Bảo vệ image và đường cấp phát disk.
- Giám sát lỗ hổng, patching và các kênh kết nối.

**Tách kernel là một đặc tính kiến trúc, không phải giấy chứng nhận đã an toàn.**

### 10.6. Chuỗi cung ứng phần mềm

Một container image có thể chứa thư viện dễ tổn thương hoặc mã độc. Một VM image cũng có thể bị cấu hình yếu, cài phần mềm cũ hoặc chứa secret. Việc kiểm soát **nguồn image, phiên bản, chữ ký/xác minh, quét lỗ hổng, cập nhật và quản lý secret** là cần thiết ở cả hai mô hình.

Tránh lưu secret thật vào image layers vì có thể tồn tại trong các lớp lịch sử và bản sao registry. Secret nên được cấp qua cơ chế phù hợp với vòng đời ứng dụng và chính sách quyền.

### 10.7. Ranh giới cô lập có tính chất tương đối

Nếu hai workload của cùng đội và cùng mức tin cậy chạy trên một host, container có thể đáp ứng nhu cầu vận hành. Nếu chạy mã tùy ý từ tenant không tin cậy, việc thêm VM/microVM hoặc sandbox hệ thống chuyên biệt thường đáng cân nhắc tùy threat model.

**“Cùng máy chủ” không đủ để kết luận các workload có thể tin nhau; “đã container hóa” cũng không đủ để tuyên bố cô lập an toàn cho mã đối kháng.**

## 11. Truy vết chương trình: system call đi tới đâu?

Hãy tưởng tượng cùng một chương trình Linux gọi `open()` để đọc tệp và `send()` để trả dữ liệu qua socket. Khác biệt chính là **kernel nào xử lý syscall** và **filesystem/network view** nào được cấp.

### 11.1. Trên bare metal

~~~text
Application/process
     │ open("/data/report.txt")
     v
Host Linux kernel
     │ VFS / filesystem / driver
     v
Host filesystem / physical storage
~~~

Đường dẫn được diễn giải theo root directory, mount namespace và quyền của process. Một process trên bare-metal Linux vẫn có thể chịu sandbox, namespace hoặc cgroup; chạy trực tiếp trên host **không có nghĩa được quyền xem mọi tệp**.

### 11.2. Bên trong VM

~~~text
Application trong guest Linux
    │ open("/data/report.txt")
    v
GUEST Linux kernel
    │ guest VFS + filesystem + virtual block device
    v
Virtual disk / virtio / emulation
    │
    v
Hypervisor / host storage stack
    │
    v
Physical disk hoặc remote storage
~~~

Ứng dụng dùng **guest kernel** cho Linux syscall. Khi guest cần I/O thiết bị ảo, cơ chế virtualization/paravirtualization nối tới host. Điều này **không có nghĩa mỗi syscall Linux đều bắt CPU thoát vào hypervisor**: nhiều bước được guest kernel thực hiện bình thường.

### 11.3. Trong Linux container trên host Linux

~~~text
Application trong container
    │ open("/data/report.txt")
    v
HOST Linux kernel (kernel dùng chung)
    │ kiểm tra namespace / permission / LSM
    v
Filesystem được mount cho container
    │ overlay / bind / volume
    v
Host storage
~~~

Không có guest kernel độc lập của container trong đường gọi này. Kernel dùng mount namespace và quyền hiện hành để quyết định `/data` đại diện cho tài nguyên nào.

### 11.4. Container nằm trong VM

~~~text
Application trong container
    │ system call
    v
Guest kernel của VM (= container host kernel)
    │ virtual I/O
    v
Hypervisor + physical host
~~~

Từ “host” phải được gắn với tầng: đối với Docker chạy trong VM Linux, **host kernel của container chính là kernel Linux guest**, không phải kernel Windows/macOS hoặc hypervisor bên dưới.

### 11.5. Một HTTP request đi qua những lớp nào?

~~~text
External client
    │
    v
Physical / cloud virtual NIC
    │
    v
Host firewall, routing, port publishing
    │
    v
veth / bridge / container network namespace
    │
    v
Container process nghe cổng HTTP
    │
    v
Application logic → response
~~~

Nếu host ở đây còn là VM, có thêm **virtual NIC và hạ tầng mạng VM**. Nếu dùng host networking, proxy hoặc overlay network, một số bước khác. Muốn phân tích độ trễ hoặc firewall cần **sơ đồ đúng với deployment thật**, không suy chỉ từ nhãn “Docker”.

## 12. Kernel, kiến trúc CPU và tính tương thích

**Portability** giúp đóng gói một phần môi trường, nhưng phải phân biệt **đóng gói dependency** và **một binary chạy được trên mọi OS/CPU**.

### 12.1. Container mang user space, không mang kernel riêng

Image Linux có thể chứa binary ELF, thư viện C, Python, runtime Java hoặc cấu hình. Các process vẫn cần syscall Linux từ **kernel đang host container**.

Hệ quả:

- Linux container thông thường cần **Linux kernel tương thích** hoặc một cơ chế cung cấp giao diện Linux đủ phù hợp.
- Image Linux không tự chạy native trên Windows kernel khi các syscall không tương thích.
- Các syscall/tính năng kernel mới có thể không tồn tại trên kernel Linux rất cũ hoặc bị giới hạn.
- Device, filesystem, security profile và CPU architecture vẫn tạo ràng buộc.

**Đóng gói user space không đồng nghĩa đóng gói kernel**.

### 12.2. VM cho phép chọn guest OS/kernel

VM hệ thống có thể chạy guest OS khác host khi hypervisor, kiến trúc CPU, thiết bị và điều kiện cấp quyền hỗ trợ. Ví dụ một số nền tảng chạy được các VM Linux/Windows với kernel riêng.

Nhưng VM **không tự động là bộ giả lập mọi ISA**. Trên host ARM64, chạy guest ARM64 có thể dùng virtualization phần cứng; chạy binary/guest x86-64 có thể cần **CPU emulation hoặc translation**, thêm chi phí và giới hạn tương thích. Phải phân biệt **hardware virtualization** với **full emulation**.

### 12.3. Kiến trúc của container image

Một binary Linux x86-64 không tự chạy native trên CPU ARM64. Một số cách xử lý:

- Build binary cho kiến trúc đích.
- Dùng multi-platform image với manifest chỉ đến các biến thể kiến trúc.
- Sử dụng emulation/binary translation khi nền tảng hỗ trợ.

Vì vậy “build một image, chạy ở mọi nơi” chỉ đúng trong **phạm vi ABI, ISA, kernel, thư viện và cấu hình đã kiểm chứng**.

### 12.4. Docker trên Windows/macOS

Một sản phẩm chạy **Linux container** trên desktop không dùng Linux kernel trực tiếp thường sử dụng **VM Linux hoặc backend có virtualization** để cung cấp kernel Linux.

~~~text
Linux container process
    │ Linux syscalls
    v
Linux kernel trong VM/backend
    │
    v
Hypervisor
    │
    v
Windows/macOS host
~~~

Cấu hình cụ thể có thể sử dụng backend WSL 2 hay các cơ chế virtualization của OS. Trên Windows cũng có **Windows containers** với những chế độ cô lập khác nhau, trong đó một số dùng host Windows kernel, một số dùng virtualization riêng. Không nên nói tất cả container trên Windows là cùng mô hình.

### 12.5. Phụ thuộc còn lại sau khi đóng gói

Ứng dụng bên trong container vẫn phụ thuộc:

- CPU/ISA và kernel cung cấp syscall.
- Cấu hình DNS, firewall, routing.
- Quyền filesystem, device, secret.
- API/DB ngoài, schema và latency.
- Runtime/orchestrator chịu trách nhiệm lifecycle.

Container cải thiện khả năng tái tạo user-space dependency, nhưng **không xóa mọi phụ thuộc vào môi trường thực thi**.

## 13. Vòng đời và miền lỗi (*failure domain*)

### 13.1. Khởi động gì?

| Đơn vị bắt đầu | Công việc thường diễn ra | Boot guest kernel riêng? |
|---|---|---|
| Process bare metal | Tạo process, nạp binary/thư viện | Không |
| Container Linux thường | Chuẩn bị namespace/cgroup/rootfs rồi chạy process | Không |
| VM | Cấp virtual hardware, khởi động guest OS/kernel | Có theo mô hình VM thông thường |
| Container trong VM đang chạy | Tạo process trên guest kernel có sẵn | Không boot kernel mới mỗi container |
| MicroVM | Boot kernel khách trong VM tối giản | Có, theo mô hình microVM thông dụng |

**Cold start** còn phụ thuộc cache image, khởi tạo runtime, load model, kết nối DB, provision networking và số bước health check. Container started không đồng nghĩa **ứng dụng đã ready**.

### 13.2. Khi process crash

Một process ứng dụng crash không nhất thiết làm host kernel hay guest kernel crash. Cơ chế service manager/container runtime có thể khởi động lại theo policy. Với container có process chính kết thúc, runtime thường coi container dừng; nếu có nhiều process, cần quản lý tín hiệu và zombie process.

### 13.3. Khi kernel crash

- **Kernel bare metal panic** ảnh hưởng những process và container dùng kernel ấy.
- **Guest kernel trong VM panic** thường ảnh hưởng guest VM và các container bên trong, nhưng host/VM khác có thể tiếp tục nếu lớp hypervisor/host ổn định.
- **Host kernel của Linux containers panic** có thể làm mọi container dùng kernel ấy dừng.

Không tuyên bố tuyệt đối lỗi guest không thể ảnh hưởng host: hypervisor bug, passthrough hoặc resource contention có thể tạo đường lan truyền.

### 13.4. Khi host vật lý hỏng

Tất cả VM/container đang phụ thuộc host đó có thể ngừng. **VM isolation không thay cho dự phòng host**, container orchestration cũng không tự bảo đảm dữ liệu còn nếu không có replication/backup thích hợp.

### 13.5. Restart, recreate và delete là những thao tác khác

- **Restart process**: RAM/process cũ mất, storage bên ngoài thường còn theo policy.
- **Restart cùng container instance**: writable layer của instance có thể tiếp tục còn.
- **Delete và tạo container mới**: writable layer cũ thường không được giữ; volume có vòng đời riêng.
- **Reboot VM**: bộ nhớ process guest mất; virtual disk vẫn còn nếu được lưu theo policy.
- **Delete và tạo VM mới**: disk ephemeral có thể mất, persistent disk có thể được giữ tách biệt.
- **Live migration VM**: tùy hạ tầng, có thể chuyển workload tới host khác; vẫn cần xét storage/network/độ gián đoạn.

### 13.6. Failure domain và trust boundary không trùng nhau

Một VM có guest kernel riêng có thể tăng mức cô lập với lỗi kernel guest, nhưng nếu nhiều VM phụ thuộc cùng storage array hoặc network switch lỗi, tất cả có thể hỏng. Nhiều container trong một VM có thể restart độc lập khi app crash nhưng chịu chung rủi ro guest kernel.

**Hãy vẽ đồ thị phụ thuộc phần cứng, kernel, storage và mạng** khi thiết kế độ sẵn sàng, không chỉ đếm số VM/container.

## 14. Hiệu năng và chi phí: mô hình nào “nhẹ” hơn?

Câu “container nhẹ hơn VM” thường chỉ việc container **không phải chạy một guest kernel riêng cho mỗi instance**. Điều ấy hữu ích, nhưng không đủ để so sánh toàn bộ workload.

### 14.1. Khởi động

- **Process/container:** chuẩn bị process, filesystem, namespace, cgroup, network và app.
- **VM:** thêm boot guest kernel/services và virtual hardware theo cấu hình.
- **MicroVM:** tối giản boot và thiết bị để giảm một phần overhead VM, nhưng vẫn có guest kernel.
- **Ứng dụng:** có thể dành nhiều thời gian khởi tạo runtime, tải dữ liệu/model, mở DB và warm cache.

Đừng chỉ đo thời gian container runtime báo `started`; cần đo đến lúc API thực sự **sẵn sàng phục vụ**.

### 14.2. Bộ nhớ

VM thường cần RAM cho guest kernel/services ngoài ứng dụng; container chia sẻ kernel nên không có một kernel Linux mới tương ứng với mỗi instance. Tuy nhiên thực tế còn page cache, memory mappings, số tiến trình, image layers và mô hình phân chia memory.

**Overcommit VM** cho phép tổng RAM cấu hình lớn hơn RAM vật lý trong những hệ hỗ trợ; khi mọi workload dùng đồng thời có thể gây pressure nghiêm trọng. Container có memory limit thấp có thể bị OOM theo cgroup dù host vẫn còn phần RAM khác theo chính sách.

### 14.3. CPU

Hardware-assisted virtualization cho phép nhiều chỉ thị guest chạy hiệu quả. Chi phí có thể thay đổi theo privileged operations, context switches, emulation/paravirtual drivers, NUMA, cache/TLB, contention, CPU throttling và cấu hình vCPU.

Không áp một con số “VM chậm X%” từ benchmark không cùng workload, phần cứng và cấu hình.

### 14.4. I/O và mạng

I/O có thể bị chi phối bởi độ trễ DB, network RTT, số truy vấn, disk, driver và cơ chế filesystem. VM có virtio phù hợp có thể đạt hiệu năng rất tốt cho nhiều workload; container có overlay/network hoặc giới hạn cgroup không phù hợp vẫn có thể chậm. Ngược lại, device passthrough cho VM có thể tăng hiệu năng nhưng thay đổi khả năng di chuyển VM và ranh giới truy cập thiết bị.

### 14.5. Mật độ và chi phí tổng thể

Nhiều service nhỏ trên một host có thể tránh chi phí guest OS riêng khi dùng container. Nhưng:

- Một VM có thể chạy nhiều service/container.
- Container vẫn tiêu thụ CPU và RAM thực.
- Quá nhiều container cạnh tranh tài nguyên làm tăng tail latency.
- Isolation giữa tenant có thể cần VM/microVM dù tăng overhead.
- Vận hành, patching, logging, monitoring và sự cố cũng có chi phí.

Cần tính **hiệu năng, rủi ro và tổng chi phí vận hành**, không chỉ kích thước image hoặc số instance.

### 14.6. Benchmark công bằng

Một thực nghiệm nên giữ/ghi nhận:

1. Cùng phiên bản ứng dụng và input.
2. Cùng CPU architecture và mức vCPU/core hiệu dụng.
3. Cùng RAM limit, storage và network/DB placement.
4. Cache warm/cold rõ ràng.
5. Mức song song và phân phối request.
6. Throughput, CPU/memory, p50/p95/p99 latency.
7. Số lần lặp, noisy neighbor, sai số thống kê.
8. Thời gian provision/startup/rollback khi có liên quan.

Nếu VM truy vấn DB trong cùng datacenter còn container truy vấn qua Internet, chênh lệch có thể do **network**, không do kiểu virtualization.

### 14.7. Phân tích Big-O không thay đo độ trễ

Phần overhead tạo process hoặc setup namespace không chỉ phụ thuộc số dòng code của ứng dụng mà còn số layer, file, hook, network setup. Big-O cần **biến kích thước và mô hình chi phí** cụ thể. Nói tất cả startup “O(1)” chỉ vì một lời gọi lệnh là cách phân tích thiếu ý nghĩa.

## 15. Quan sát các lớp thực thi mà không nhầm lẫn

Các lệnh dưới đây là **ví dụ đọc/quan sát**, không cần chạy khi học lý thuyết. Quyền truy cập và output phụ thuộc OS, image và runtime.

### 15.1. Kiểm tra kernel

~~~bash
uname -r
~~~

Cho biết kernel release mà process quan sát. Hai Linux container thường trên cùng kernel có thể báo cùng release dù user-space distribution khác nhau. Hai VM độc lập vẫn có thể có **cùng version kernel**, nên chỉ từ output giống nhau không chứng minh chúng chia sẻ kernel.

### 15.2. Process và namespace

~~~bash
ps -ef
cat /proc/self/status
readlink /proc/self/ns/pid
readlink /proc/self/ns/net
~~~

Các lệnh cho góc nhìn hiện hành, tùy việc mount procfs, quyền truy cập và những công cụ có sẵn. PID 1 bên trong container **không chứng minh PID trên host cũng là 1**.

### 15.3. Cgroup

~~~bash
cat /proc/self/cgroup
~~~

Giúp quan sát membership trong cgroup tree, nhưng format và đường dẫn thay đổi theo cgroup version, namespace và runtime. Một chuỗi tên nhóm không tự cho biết tất cả quota đang hiệu lực.

### 15.4. Filesystem và mount

~~~bash
mount
df -h
~~~

Container có thể thấy overlay rootfs, tmpfs, volume hoặc bind mounts. VM có thể thấy virtual block device. Tên thiết bị trong guest/container không nhất thiết trùng tên phần cứng host.

### 15.5. Docker metadata

Nếu có Docker và được phép sử dụng:

~~~bash
docker ps
docker inspect sample-web
docker stats sample-web
~~~

Có thể xem runtime state, mounts, network mode và thống kê. Quyền truy cập Docker daemon/socket là quyền nhạy cảm; **không cấp cho workload không tin cậy chỉ để quan sát**.

### 15.6. Điều không thể suy ra chỉ từ bên trong

Đừng kết luận:

- VM có core vật lý riêng chỉ vì thấy 4 vCPU.
- Container có storage bền vững chỉ vì thấy `/data`.
- Không có lỗ hổng host chỉ vì không nhìn thấy host PID.
- Server là bare metal chỉ vì `uname` trả Linux.
- Một image an toàn chỉ vì có tên chính thức.

Cần kết hợp **quan sát trong guest/container với cấu hình hạ tầng đáng tin cậy**.

## 16. Orchestration: container, Pod, node và VM không đồng nghĩa nhau

**Container runtime** khởi tạo và quản lý process theo mô hình container. **Orchestrator** quyết định workload được đặt ở đâu, cần bao nhiêu bản sao, khi nào khởi động lại, cách khám phá dịch vụ, triển khai phiên bản và quan sát tình trạng.

### 16.1. Docker Compose không phải hypervisor

Một tệp Compose mô tả nhiều dịch vụ và cách chúng được chạy bằng container, mạng, volume và cấu hình liên quan trên môi trường hỗ trợ. Nó **không tự biến mỗi service thành một VM**.

Ví dụ mô tả dịch vụ web và database ở mức minh họa:

~~~yaml
services:
  web:
    image: sample-web:1.0
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      - db
  db:
    image: sample-db:1.0
    volumes:
      - db-data:/var/lib/sample-db

volumes:
  db-data:
~~~

Các tên image chỉ là giả định. Dòng `depends_on` giúp xác định một số thứ tự phụ thuộc theo ngữ nghĩa công cụ, **không tự bảo đảm database đã sẵn sàng nhận truy vấn**. Cần health check, retry và chính sách readiness phù hợp.

Container web trong mạng riêng thường kết nối database bằng **tên service `db` và port dịch vụ**, không phải `localhost` của web.

### 16.2. Kubernetes Pod chứa gì?

Trong Kubernetes, **Pod** là một đơn vị triển khai/lập lịch cho một hay nhiều container cùng chạy gần nhau. Những container trong cùng Pod thường:

- Được đặt trên **cùng node**.
- **Chia sẻ network namespace** theo mô hình Pod thông thường, có thể trao đổi qua `localhost` trên các port khác nhau.
- Có thể dùng chung các **volume** được khai báo.
- Vẫn có process, filesystem và resource constraints theo cách cấu hình runtime.

Pod **không phải một VM**; nó không bắt buộc có guest kernel riêng. Một Pod chạy trên node Linux thường dùng kernel của node ấy, trừ runtime đặc biệt tăng cô lập bằng VM hoặc sandbox.

### 16.3. Node có thể là bare metal hoặc VM

~~~text
Kubernetes cluster
   ├── Node 1: VM Linux
   │      ├── Pod A [web container]
   │      └── Pod B [worker container]
   │
   └── Node 2: bare-metal Linux
          ├── Pod C [API container, sidecar]
          └── Pod D [cache container]
~~~

Sơ đồ cho thấy Kubernetes hoạt động **trên các node**, chứ không phải thay thế phần cứng, guest OS hoặc kernel. Một số runtime cho từng Pod/container có thể dùng sandbox/microVM bổ sung; khi đó cần vẽ thêm lớp thực thi thực tế.

### 16.4. Deployment, Pod và Service khác nhau

- **Deployment** mô tả số replica và chiến lược cập nhật cho nhóm Pod trong các workload phù hợp.
- **Pod** chứa một hoặc nhiều container cụ thể đang được lên lịch.
- **Service** tạo abstraction khám phá/định tuyến tới những endpoint phù hợp; không có nghĩa process ở sau Service cùng một network namespace.
- **Ingress/Gateway** là các cơ chế cung cấp entry point và chính sách routing tầng cao tùy triển khai.
- **PersistentVolume/PersistentVolumeClaim** tách vòng đời storage phù hợp ra khỏi vòng đời Pod trong các mô hình được hỗ trợ.

Những thành phần này giải quyết **bài toán điều phối**, không xóa ranh giới kernel, filesystem hay quyền của process.

### 16.5. Pod bị thay thế và trạng thái của process

Nếu Pod bị xóa rồi một replica mới được tạo trên node khác:

- **Bộ nhớ RAM của process cũ không đi theo**.
- Writable filesystem tạm của container cũ không tự chuyển sang Pod mới.
- Dữ liệu trên persistent storage có thể được gắn lại theo policy, access mode và khả năng hạ tầng.
- IP của Pod có thể thay đổi; client nên sử dụng service discovery phù hợp.
- Các kết nối TCP cũ không tự “di chuyển” vào process mới.

Một ứng dụng phục vụ nhiều replica thường cần tách trạng thái bền như đơn hàng vào DB/storage được thiết kế cho nhiều instance.

### 16.6. Scheduler không tự tạo tính nhất quán dữ liệu

Kubernetes có thể chạy nhiều replica để tăng khả năng chịu lỗi của tầng ứng dụng, nhưng nếu hai replica cùng cập nhật một số dư trong DB, chúng vẫn cần **transaction hoặc thao tác nguyên tử** tại nguồn dữ liệu chung. Restart policy cũng không tự ngăn retry request tạo hiệu ứng kép.

**Orchestration điều phối vòng đời workload; tính đúng dữ liệu là một hợp đồng khác.**

## 17. Các trường hợp trung gian: microVM, sandbox runtime và máy ảo ngôn ngữ

Thế giới thực không chỉ có ba lựa chọn tách biệt.

### 17.1. MicroVM

**MicroVM** là một môi trường VM được thiết kế tối giản một số thành phần phần cứng ảo và quy trình boot để chạy workload nhỏ với chi phí khởi tạo/bộ nhớ thấp hơn nhiều VM truyền thống trong những điều kiện phù hợp. Nó vẫn có **guest kernel riêng** theo mô hình điển hình.

~~~text
Workload
   ↓
Guest user space / guest kernel
   ↓
Minimal VMM / hypervisor mechanisms
   ↓
Host kernel/hardware
~~~

Vì có guest kernel và ranh giới virtualization, microVM thường được cân nhắc khi chạy workload có mức tin cậy khác nhau. Nhưng mức an toàn và hiệu năng vẫn phụ thuộc VMM, kernel, device model, cấu hình và threat model, không chỉ nhãn “micro”.

### 17.2. Runtime sandbox có thể chặn hoặc tái thực thi syscall

Một số môi trường sandbox chạy process trong container-like environment nhưng **không cho mọi syscall đi thẳng vào host kernel theo cách container Linux thông thường**. Chúng có thể đưa thêm lớp trung gian xử lý/lọc syscall, dùng user-space kernel, hoặc chạy bên trong VM.

Khi gặp những hệ như vậy, cần hỏi:

- Syscall thực sự được xử lý bởi ai?
- Có guest kernel hay không?
- Mức tương thích Linux syscall ra sao?
- Có giới hạn system call, device, filesystem hay network nào?
- Chi phí I/O và syscall thay đổi thế nào?
- Một lỗ hổng ở lớp sandbox có thể ảnh hưởng những tài nguyên nào?

**Không nên xếp mọi thứ được gọi là “secure container” vào một cơ chế duy nhất.**

### 17.3. Runtime `kata`/VM-based container

Một số hệ sinh thái cung cấp trải nghiệm **khởi chạy workload theo giao diện container** nhưng thực thi trong **VM nhỏ hoặc sandbox có guest kernel**. Giao diện cho người vận hành có thể vẫn là image/Pod/container, trong khi ranh giới kernel ở tầng thực thi thay đổi.

Vì vậy câu “container luôn chia sẻ kernel host vật lý” **chỉ đúng cho container Linux điển hình trên host trực tiếp**. Với VM-based containers, nhiều container có thể dùng một guest kernel trong sandbox riêng theo kiến trúc cụ thể.

### 17.4. WebAssembly runtime hoặc JVM có phải system VM?

Từ “virtual machine” còn dùng trong các ngữ cảnh khác:

- **JVM** cung cấp môi trường thực thi bytecode Java và dịch vụ runtime trong một process; không phải máy ảo hệ thống có guest OS/kernel riêng.
- **WebAssembly runtime** cung cấp một mô hình thực thi modules với giới hạn và host interfaces; không đồng nghĩa có virtual CPU/disk để boot Linux.
- **Process VM/language VM** khác **system VM** trong chủ đề hardware virtualization.

Đừng suy “Java đang chạy trong VM” nghĩa là nó đã có isolation ngang một hypervisor. JVM có thể chạy trực tiếp trong process trên bare metal, trong một guest VM, hoặc trong container.

### 17.5. Containerization, virtualization và emulation là ba ý niệm khác

| Cơ chế | Điểm nhấn | Ví dụ khái niệm |
|---|---|---|
| **OS-level containerization** | Cô lập process trên kernel dùng chung | Namespace/cgroup trong Linux |
| **System virtualization** | Trình bày máy tính ảo có thể boot guest OS | VM với virtual CPU/disk/NIC |
| **CPU emulation/translation** | Chạy chỉ thị/ABI khác bằng mô phỏng hoặc chuyển đổi | Chạy binary kiến trúc khác |
| **Language runtime VM** | Thực thi bytecode/ngôn ngữ trừu tượng | JVM |
| **Orchestration** | Đặt, mở rộng, thay thế workload | Kubernetes, scheduler |

Một hệ thống có thể kết hợp nhiều cơ chế: JVM chạy trong Linux container, container nằm trong một VM x86-64, VM nằm trên host vật lý.

## 18. Chọn bare metal, VM hay container theo yêu cầu thực tế

Không nên chọn dựa trên cảm giác “mới hơn” hoặc “nhanh hơn”. Hãy phát biểu **ranh giới phải giữ** và **điều kiện chấp nhận được**.

### 18.1. Bảng quyết định theo yêu cầu

| Nhu cầu | Bare metal | VM | Container Linux thông dụng |
|---|---|---|---|
| Kiểm soát firmware/thiết bị vật lý | Phù hợp khi có quyền vận hành | Qua thiết bị ảo/passthrough theo policy | Qua host và các device được cấp |
| Guest kernel khác host | Không trong cùng OS trực tiếp | Có | Không, trừ lớp VM/sandbox bổ sung |
| Cô lập nhiều tenant không tin cậy | Cần thiết kế sandbox/VM riêng | Thường là lựa chọn để xem xét mạnh hơn | Cần hardening và threat model; có thể thêm VM |
| Startup nhiều instance nhỏ | Process trực tiếp có thể nhanh | VM có boot overhead theo cấu hình | Thường nhanh để tạo process trên kernel sẵn có |
| Đóng gói user space nhất quán | Phải tự quản lý package/deployment | VM image đầy đủ | Container image phù hợp |
| Chạy ứng dụng với OS khác | Cần dual boot/ảo hóa/emulation | VM phù hợp OS/ISA hỗ trợ | Chỉ khi host kernel/API phù hợp |
| Cập nhật kernel workload độc lập | Một kernel host | Có thể quản lý riêng guest kernel | Phụ thuộc kernel host |
| Cập nhật ứng dụng theo immutable image | Có thể làm bằng tool | VM image | Container image là cách phổ biến |
| Dữ liệu bền | Disk/storage theo thiết kế | Virtual/persistent disk, DB | Volume/DB/storage ngoài theo thiết kế |
| Điều phối nhiều replica | Cần tooling | VM scheduler/orchestration | Container orchestration phù hợp |
| GPU hoặc thiết bị chuyên dụng | Trực tiếp khi được phép | Passthrough/vGPU theo nền tảng | Device plugin/pass-through qua host policy |

Không hàng nào trong bảng là bảo đảm tuyệt đối về hiệu năng, chi phí hoặc an toàn. Cấu hình hạ tầng thực tế có thể thay đổi kết quả.

### 18.2. Tình huống A — Dịch vụ web nhỏ triển khai liên tục

Một nhóm có API cần triển khai hàng ngày, có hai môi trường test/prod, các dependency ngôn ngữ cần đồng bộ, và dữ liệu lưu ở một database được quản trị riêng.

**Lựa chọn thường hợp lý:** đóng gói API vào image container; chạy trên host Linux hoặc VM phù hợp, dùng health check và logging, đặt secret ngoài image, cấu hình CPU/memory limit và policy mạng. DB giữ trạng thái bền độc lập với vòng đời container.

Cần tránh ghi dữ liệu người dùng quan trọng vào writable layer của container và tránh cố xem `localhost` trong web container là địa chỉ DB container.

### 18.3. Tình huống B — Nhiều khách hàng thực thi mã có thể không tin cậy

Một dịch vụ cho phép khách gửi chương trình để chạy trong môi trường riêng. Yêu cầu chính không chỉ triển khai nhanh mà là hạn chế mã đối kháng truy cập dữ liệu/host.

**Lựa chọn cần cân nhắc:** VM/microVM hoặc sandbox runtime được thiết kế cho mức tin cậy này, cộng thêm giới hạn CPU/RAM/I/O, filesystem không chứa secret, quyền network và timeout. Dù có VM cũng cần vá kernel/VMM, phân tách identity, theo dõi tài nguyên và ranh giới dữ liệu.

Container mặc định không nên được mặc nhiên coi là đủ cho mọi mã tùy ý chưa tin cậy.

### 18.4. Tình huống C — Phần mềm phụ thuộc kernel hoặc OS riêng

Một ứng dụng cần kernel module, driver hệ thống, hoặc version Windows/Linux cụ thể. Image container user space không thể mang theo kernel Linux độc lập để giải quyết mọi yêu cầu đó.

**Lựa chọn hợp lý hơn:** VM có guest OS phù hợp, hoặc bare metal nếu thiết bị/driver cần quyền truy cập trực tiếp và môi trường cho phép. Nếu dùng device passthrough, còn phải xét tính an toàn, live migration và chia sẻ thiết bị.

### 18.5. Tình huống D — Phân tích dữ liệu lớn và I/O nặng

Một job xử lý dữ liệu lớn có thể bị chi phối bởi đọc/ghi và locality dữ liệu, không phải số bước khởi động. Bare metal, VM hay container đều có thể khả dụng, tùy lưu trữ, CPU, NUMA, quota, driver và scheduler.

Nên benchmark **cùng dữ liệu và cấu hình**, xem throughput, memory, I/O queue, thời gian CPU, tail latency và mức tranh chấp. Việc dùng container để đóng gói job không cấm job truy cập GPU hay storage chuyên dụng nếu hạ tầng được cấu hình đúng.

### 18.6. Tình huống E — Hạ tầng hỗn hợp

Một kiến trúc phổ biến:

~~~text
Bare-metal server của nhà cung cấp
       │
       v
Hypervisor / virtualization platform
       │
       ├── VM Linux: container runtime
       │       ├── web container
       │       ├── worker container
       │       └── sidecar/logging container
       │
       └── VM khác: database hoặc dịch vụ riêng
~~~

Ở đây kết hợp VM và container không phải “sử dụng hai công nghệ trùng lặp vô ích”. VM có thể phục vụ ranh giới guest kernel/tenant/node; container giúp đóng gói và quản lý nhiều workload trong guest. Mọi quyết định còn phải xét network, storage và chính sách vận hành.

### 18.7. Các câu hỏi nên ghi trước khi quyết định

1. Mức tin cậy giữa workload và tenant là gì?
2. Có cần guest kernel/OS khác nhau hoặc driver riêng không?
3. Khối lượng workload và số instance lớn đến đâu?
4. Giới hạn startup, CPU, RAM, I/O, p99 latency là gì?
5. Dữ liệu quan trọng nằm ở đâu và backup/restore thế nào?
6. Restart hay delete sẽ làm mất những trạng thái nào?
7. Ai chịu trách nhiệm cập nhật host/guest kernel và image?
8. Có bao nhiêu lớp mạng/firewall và ai quản trị?
9. Cần mở rộng theo process, container, VM hay node?
10. Có cần phối hợp transaction, idempotency và yêu cầu phục hồi không?

## 19. Những ngộ nhận thường gặp về ranh giới thực thi

| Ngộ nhận | Điều đúng cần ghi nhớ |
|---|---|
| “Container là VM thu nhỏ” | Container Linux điển hình là nhóm process dùng host kernel; VM có guest kernel |
| “Docker là công nghệ ảo hóa phần cứng” | Docker là bộ công cụ/container platform, có thể dùng VM làm host bên dưới |
| “Một container luôn có đúng một process” | Có thể có nhiều process; một service chính chỉ là mẫu vận hành phổ biến |
| “PID 1 trong container là PID 1 host” | PID namespace có thể ánh xạ cùng process sang PID khác nhau |
| “Namespace tự giới hạn CPU/RAM” | Cgroup/controller là cơ chế khác dùng để hạch toán/giới hạn tài nguyên |
| “CPU limit 2 nghĩa là có hai core vật lý độc quyền” | CPU quota không tự gắn hai core riêng; scheduler vẫn chia tài nguyên |
| “Container root không thể ảnh hưởng host” | User namespace, capabilities, mounts và privileged mode quyết định khả năng thực |
| “VM an toàn tuyệt đối” | Hypervisor, guest, device và cấu hình vẫn có lỗ hổng/đường tấn công |
| “Image container chứa kernel Linux riêng” | Image Linux thông thường chứa user-space files, dùng kernel host |
| “Docker image có thể chạy ở mọi kiến trúc CPU” | ABI, kernel và ISA phải phù hợp hoặc dùng biến thể/emulation |
| “Chạy Linux container native trên macOS không cần VM” | Thường cần Linux VM/backend để cung cấp kernel Linux |
| “Mọi container trên Windows đều là Linux container” | Windows containers và các chế độ isolation có ngữ nghĩa riêng |
| “Container không lưu được dữ liệu bền” | Volume/DB có lifecycle độc lập với container |
| “Restart container luôn xóa tất cả thay đổi” | Phải phân biệt restart cùng instance với delete/recreate |
| “VM luôn giữ tất cả dữ liệu khi bị xóa” | Disk ephemeral có thể mất; persistent disk có chính sách riêng |
| “Localhost từ web container trỏ tới DB container” | `localhost` là loopback trong network namespace hiện tại, trừ khi có chia sẻ/forward |
| “Publish port nghĩa là chỉ host mới truy cập” | Bind address, firewall và cấu hình runtime quyết định mức lộ |
| “Container image giống container đang chạy” | Image là artifact; running container có process và writable state riêng |
| “Hai container từ cùng image có cùng trạng thái ghi” | Các instance thường có writable layer riêng; volume mới có thể chia sẻ có chủ đích |
| “Một Pod là một VM” | Pod là đơn vị lập lịch/triển khai, thường chia sẻ network namespace, không phải guest OS |
| “Hai container trong cùng Pod không dùng localhost chung” | Pod thường có network namespace chung nên có thể dùng localhost trên port khác nhau |
| “Kubernetes tự giải quyết concurrency ở DB” | Scheduler không thay transaction/atomic update/idempotency |
| “Một VM crash thì host chắc chắn cũng crash” | Guest failure domain thường tách, nhưng còn phụ thuộc hypervisor và thiết bị |
| “Host physical crash thì VM tự miễn nhiễm” | VM vẫn phụ thuộc phần cứng và hạ tầng bên dưới |
| “Container luôn nhanh hơn VM” | Phụ thuộc startup, driver, I/O, contention, workload và cấu hình |
| “Mọi lệnh trong guest đều bị hypervisor diễn giải” | CPU virtualization hỗ trợ thực thi trực tiếp nhiều chỉ thị |
| “System call trong VM đi trực tiếp vào host kernel” | Thường đi tới guest kernel, rồi guest dùng cơ chế I/O ảo hóa |
| “Tên image chính thức chứng minh image không có lỗ hổng” | Cần kiểm soát nguồn, phiên bản, provenance và cập nhật |
| “Orchestrator là lớp bảo mật đủ dùng” | Cần riêng quyền, namespace, policy, secret và patching |
| “Một lệnh uname là đủ phát hiện mọi lớp thực thi” | Cần kết hợp quan sát runtime với metadata hạ tầng đáng tin |

## 20. Bài luyện tập có lời giải định hướng

Mỗi câu hỏi yêu cầu phân biệt **ranh giới đang được nói tới**. Hãy trả lời trước rồi kiểm tra lời giải. Trong các câu liên quan Docker/Kubernetes, mặc định xét **Linux container thông thường với namespace và cgroup riêng theo cấu hình phổ biến**; nếu có ngoại lệ, đề sẽ nói rõ.

### Bài 1 — Chọn đúng lớp xử lý system call

Ba chương trình Linux chạy:

1. Trực tiếp trên host bare-metal Linux.
2. Bên trong VM Linux có guest kernel.
3. Trong Linux container chạy trực tiếp trên host Linux.

**Yêu cầu:** Khi mỗi chương trình gọi Linux `open()`, kernel nào giải quyết syscall ở tầng của chương trình?

**Hướng giải:** (1) kernel Linux host; (2) kernel Linux guest của VM, sau đó virtual I/O có thể tương tác với hypervisor/host; (3) kernel Linux host dùng chung với các container. Container **không có guest kernel riêng**, còn VM thông thường có.

### Bài 2 — Lồng ba ranh giới

Một máy chủ vật lý chạy hypervisor; hypervisor tạo VM Linux A; VM A chạy ba Linux container, mỗi container chạy một ứng dụng.

**Yêu cầu:** Có bao nhiêu kernel guest Linux được tạo chỉ vì ba container ấy chạy trong VM A? Chúng dùng syscall qua đâu?

**Hướng giải:** Ba container **không đòi ba kernel mới**. Chúng dùng cùng kernel Linux của VM A (ngoài các kernel/hệ thống khác của hạ tầng). Các syscall đi từ process trong container vào **guest Linux kernel A**. Guest A tương tác phần cứng ảo qua lớp hypervisor phù hợp.

### Bài 3 — PID 1 có phải PID 1 vật lý?

Bên trong container, ứng dụng thấy PID của mình là 1. Trên host, process tương ứng có PID 6452.

**Yêu cầu:** Hai giá trị có mâu thuẫn không?

**Hướng giải:** Không. PID namespace có thể cho cùng một process các PID khác nhau trong các không gian tên. PID 1 trong namespace container không nhất thiết trùng PID 1 của host; kernel host vẫn quản lý process thật.

### Bài 4 — Hai container có cùng hostname không?

Container A và B được cấu hình UTS namespace riêng, đặt hostname khác nhau.

**Yêu cầu:** Việc đổi hostname của A có bắt buộc đổi hostname host hay B không?

**Hướng giải:** Không theo cấu hình UTS namespace riêng. Hostname là một phần góc nhìn được namespace cô lập. Nếu container dùng chung UTS namespace hoặc quyền cấu hình đặc biệt, hành vi phải xem theo chính sách thực tế.

### Bài 5 — Namespace không thay quota

Một process chạy trong network và PID namespace riêng nhưng không có memory limit theo cgroup.

**Yêu cầu:** Có thể kết luận process không dùng quá 256 MiB RAM chỉ vì được container hóa không?

**Hướng giải:** Không. PID/network namespace cô lập góc nhìn, không tự đặt giới hạn memory. Resource limit phụ thuộc cgroup/controller và cấu hình khác, ngoài áp lực bộ nhớ của toàn hệ thống.

### Bài 6 — CPU quota và core vật lý

Một container có CPU limit tương đương 2 CPU.

**Yêu cầu:** Có phải container luôn được dành riêng hai core vật lý, không có tranh chấp?

**Hướng giải:** Không. Quota liên quan **thời gian CPU được phép dùng**; physical core affinity/pinning là chuyện khác. Host scheduler, workload khác, NUMA và throttling còn quyết định thời gian chạy thực. Nếu cần core độc quyền phải xét chính sách CPU allocation/isolation được hỗ trợ.

### Bài 7 — Memory limit và OOM

Ứng dụng có memory limit theo cgroup và liên tục tăng bộ nhớ cho tới khi không thể duy trì trong giới hạn.

**Yêu cầu:** Điều gì có thể xảy ra? Có nghĩa toàn host nhất thiết hết RAM không?

**Hướng giải:** Kernel có thể reclaim và/hoặc kích hoạt OOM theo cgroup, kết thúc process liên quan, tùy policy. Điều đó **không chứng minh host đã hết tất cả RAM**: workload có thể bị giới hạn thấp hơn dung lượng host.

### Bài 8 — `localhost` trong container

Web container A và DB container B ở hai network namespace khác nhau trên một bridge network. Ứng dụng web gọi `127.0.0.1:5432`.

**Yêu cầu:** Nó có đang gọi DB B không?

**Hướng giải:** Không theo cấu hình nêu. `127.0.0.1` là loopback của A. Web cần kết nối tới địa chỉ/tên dịch vụ B trên mạng phù hợp, với DB đang listen và quyền mạng cho phép.

### Bài 9 — Hai container trong một Pod

Container sidecar proxy và container app ở **cùng Pod Kubernetes thông thường**, có chung network namespace. Proxy nghe cổng 9000, app nghe cổng 8080.

**Yêu cầu:** App có thể gọi `localhost:9000` không? Chúng có nhất thiết chung filesystem root không?

**Hướng giải:** Chúng thường có thể gọi qua `localhost:9000` vì chia sẻ network namespace, miễn port đang listen và được phép. Nhưng mỗi container có thể có root filesystem riêng; chúng chỉ chia sẻ filesystem cụ thể qua volume/mount được cấu hình, không tự có cùng toàn bộ filesystem.

### Bài 10 — Publish port của host

Docker chạy container web với ánh xạ `127.0.0.1:8080:80`.

**Yêu cầu:** Tại sao không đồng nghĩa ứng dụng web đã chuyển ra chạy trong host process namespace?

**Hướng giải:** Port forwarding/publishing tạo đường truy cập từ host tới cổng của container. Process vẫn nằm trong container với những namespace và cgroup được cấu hình. Địa chỉ bind ở host và firewall quyết định nguồn nào truy cập được.

### Bài 11 — Image và hai container

Từ cùng image `app:1.0`, tạo hai container A và B. A ghi file `/tmp/state.txt` vào writable layer của nó.

**Yêu cầu:** Có bắt buộc B nhìn thấy file mới ngay không?

**Hướng giải:** Không. Mỗi container thường có writable layer riêng; cùng image chỉ là cùng nền dữ liệu/layers. B chỉ có thể nhìn thấy dữ liệu nếu có cơ chế chia sẻ cụ thể như volume/bind mount/network API, không phải vì dùng cùng image.

### Bài 12 — Restart và recreate

Một container ghi file mới vào writable layer. Sau đó lần lượt xét (a) restart **cùng container instance**; (b) xóa container rồi tạo instance mới từ cùng image.

**Yêu cầu:** Trạng thái file có gì khác?

**Hướng giải:** Với (a), writable layer của instance thường còn nên file có thể tồn tại; với (b), writable layer cũ thường bị bỏ và file không đi theo container mới. Kết quả còn phụ thuộc runtime/storage; volume hoặc bind mount có vòng đời riêng.

### Bài 13 — Database đặt trong container

DB ghi dữ liệu quan trọng vào đường dẫn chỉ thuộc writable layer của container. Một lần nâng cấp thay container cũ bằng container mới.

**Yêu cầu:** Rủi ro gì? Đưa ra thiết kế tốt hơn.

**Hướng giải:** Dữ liệu có thể mất khi xóa/recreate container. Nên thiết kế storage bền độc lập như persistent volume hoặc DB/service có storage riêng, đồng thời có backup/restore, quyền truy cập và chính sách nhất quán dữ liệu. Volume **không tự là backup**.

### Bài 14 — Bind mount nhạy cảm

Container có quyền ghi qua bind mount trỏ tới thư mục cấu hình quan trọng trên host.

**Yêu cầu:** Namespace filesystem có ngăn container sửa những file được cấp mount không?

**Hướng giải:** Không tự động. Nếu mount đọc–ghi và quyền OS/LSM cho phép, process trong container có thể sửa dữ liệu thật ở host. Cần cấp mount tối thiểu, dùng read-only nếu chỉ đọc và xem xét UID mapping, capabilities/LSM.

### Bài 15 — Guest kernel khác host

Host dùng một hệ điều hành hỗ trợ hypervisor, VM chạy Linux guest.

**Yêu cầu:** Khi cập nhật guest kernel Linux, có nhất thiết đang cập nhật kernel host không?

**Hướng giải:** Không. Guest có vòng đời kernel riêng và có thể được patch/reboot độc lập theo ranh giới VM; điều này khác container Linux thông thường chia sẻ kernel của host container. Tuy vậy hypervisor/host vẫn cần cập nhật và guest vẫn phụ thuộc nền tảng bên dưới.

### Bài 16 — Linux container trên laptop macOS

Một người chạy Linux image bằng nền tảng container desktop trên macOS.

**Yêu cầu:** Linux syscall của process trong image được xử lý trực tiếp bởi kernel macOS hay không?

**Hướng giải:** Theo triển khai phổ biến, nền tảng chạy **Linux VM/backend** để cung cấp Linux kernel, vì macOS kernel không cung cấp trực tiếp cùng Linux syscall ABI. Phải xét kiến trúc thực của sản phẩm cụ thể; không mặc định tất cả runtime đều có cùng cấu hình.

### Bài 17 — Khác kiến trúc CPU

Máy host CPU ARM64, image chỉ chứa binary Linux x86-64.

**Yêu cầu:** Image có luôn chạy native không? Những hướng giải quyết nào?

**Hướng giải:** Không. Có thể chọn image/binary build cho ARM64, image đa nền tảng hoặc chạy qua emulation/translation được hỗ trợ. Emulation có thể thêm overhead và chưa chắc tương thích mọi trường hợp; virtualization thông thường không tự dịch mọi instruction set.

### Bài 18 — VM có ranh giới an toàn hoàn hảo?

Hai VM thuộc hai tenant không tin cậy cùng dùng một hypervisor đã được cấu hình phù hợp.

**Yêu cầu:** Có thể tuyên bố chúng hoàn toàn không ảnh hưởng lẫn nhau không?

**Hướng giải:** Không. VM cung cấp guest kernel và ranh giới isolation quan trọng, nhưng còn phụ thuộc hypervisor, thiết bị, shared resource, tài khoản quản trị và cấu hình mạng. Side effects do resource contention hoặc lỗ hổng vẫn có thể tồn tại. Cần threat model, patching, quota và chính sách truy cập.

### Bài 19 — Privileged container

Một container Linux được cấp nhiều capabilities và mount nhạy cảm, có thể điều khiển runtime host qua socket.

**Yêu cầu:** Có được xem là môi trường thực thi mã không tin cậy được cách ly chắc chắn khỏi host không?

**Hướng giải:** Không. Quyền điều khiển runtime host và tài nguyên nhạy cảm có thể tạo đường tác động mạnh lên host. Cần giảm đặc quyền, device/mount, bảo vệ socket và cân nhắc VM/sandbox cho mã không tin cậy.

### Bài 20 — VM hay container khi cần kernel riêng?

Ứng dụng cần chạy một kernel phiên bản tùy chỉnh và thử nghiệm kernel module trong môi trường được cấp quyền.

**Yêu cầu:** Container Linux thường có thỏa điều kiện mỗi instance mang kernel riêng không?

**Hướng giải:** Không. Container dùng kernel host; image không mang guest kernel để boot từng container. VM/host thích hợp hơn nếu cần kernel riêng, với điều kiện hypervisor, kiến trúc CPU và quyền quản lý hỗ trợ.

### Bài 21 — Guest kernel crash

Một guest Linux VM bị kernel panic. VM B khác trên cùng host không có lỗi, hypervisor vẫn hoạt động.

**Yêu cầu:** Lớp nào thường bị ảnh hưởng trực tiếp? Điều này khác gì khi kernel host chạy 10 container bị panic?

**Hướng giải:** Guest VM lỗi và các process/container của guest bị ảnh hưởng; VM B có thể tiếp tục nếu lớp dùng chung ổn định. Với 10 container dùng cùng một host kernel, kernel panic có thể ảnh hưởng cả 10. Đây là khác biệt failure domain **thường gặp**, không phải bảo đảm chống mọi lỗi hypervisor/phần cứng.

### Bài 22 — MicroVM và sandbox runtime

Một hệ thống cho chạy mã người dùng trong các microVM nhỏ; API vận hành vẫn nhận một container image.

**Yêu cầu:** Có thể nói vì API nhận image nên mã luôn chia sẻ kernel host vật lý không?

**Hướng giải:** Không. Container image có thể chỉ là **định dạng đóng gói**; runtime có thể boot guest kernel trong microVM để chạy process. Muốn biết ranh giới, phải kiểm tra syscall xử lý ở guest kernel hay host kernel và cơ chế sandbox thực sự.

### Bài 23 — Kubernetes có giải quyết tính đúng transaction?

Hai Pod API cùng truy vấn một bảng tồn kho. Mỗi Pod đọc `stock=1` rồi đều xác nhận mua một đơn vị.

**Yêu cầu:** Tăng replica hoặc cấu hình Service có ngăn bán vượt kho không?

**Hướng giải:** Không. Scheduler và Service không bảo đảm thao tác đọc–kiểm tra–ghi là nguyên tử. Cần constraint, transaction hoặc cập nhật có điều kiện ở nguồn dữ liệu chung; thêm retry/idempotency khi có request lặp.

### Bài 24 — Benchmark không công bằng

Bản container đặt cùng vùng với DB, bản VM đặt xa DB, cả hai xử lý nhiều truy vấn. Container có p99 thấp hơn.

**Yêu cầu:** Có thể suy VM có virtualization overhead lớn hơn từ kết quả này không?

**Hướng giải:** Không. Network RTT và DB placement khác nhau đã làm nhiễu kết quả. Cần giữ nguyên môi trường, tải, CPU/RAM, giới hạn và storage/network trước khi so sánh. Theo dõi p50/p95/p99, throughput và resource usage thay vì chỉ một số.

### Bài 25 — Học cách vẽ sơ đồ ranh giới

Một hệ thống gồm host vật lý, hypervisor, hai VM Linux. VM A chạy web container và log sidecar trong cùng một Pod; VM B chạy database trực tiếp trên guest OS. Web kết nối DB qua mạng riêng; DB ghi virtual disk có lưu trữ bền.

**Yêu cầu:** Đánh dấu (1) số guest kernel, (2) phạm vi `localhost` của hai container trong Pod, (3) đường truy cập DB, (4) phạm vi dữ liệu bền.

**Hướng giải:** (1) Có hai guest kernel Linux ở VM A/B, không tạo kernel thêm chỉ vì Pod. (2) Hai container trong cùng Pod thông thường chia sẻ network namespace, nên có loopback chung. (3) Web gọi DB bằng địa chỉ/hostname của VM B có route và quyền phù hợp, không phải `localhost` của Pod. (4) DB ghi vào virtual disk/persistent storage do VM B dùng; độ bền cuối cùng phụ thuộc storage policy, không phải chỉ chữ “VM”. Nếu VM B bị hủy, kết quả giữ/mất disk phụ thuộc loại disk và quy trình teardown.

### Bài 26 — Thiết kế lựa chọn hạ tầng

Một công ty có ba nhóm workload: (A) web API triển khai nhiều lần mỗi ngày và phụ thuộc cùng một Linux kernel; (B) thử nghiệm driver/kernel riêng; (C) chạy mã người dùng không tin cậy trong các phiên ngắn.

**Yêu cầu:** Đề xuất môi trường cho mỗi nhóm và nêu giới hạn.

**Hướng giải:** (A) Container trên node Linux hoặc VM Linux với CI/CD và storage ngoài phù hợp, kiểm soát secret/quota/health check. (B) VM có guest OS/kernel riêng hoặc host chuyên biệt nếu cần thiết bị, với quyền điều khiển và rollback. (C) microVM/VM hoặc sandbox được thiết kế cho mã đối kháng, phối hợp quota, timeout, filesystem/mạng giới hạn, patching và giám sát. Không có đáp án duy nhất; phải đối chiếu threat model, chi phí và mức tương thích.

## 21. Tổng kết và checklist: đọc ranh giới từ trong ra ngoài

Câu hỏi “máy vật lý, máy ảo và container khác nhau ở đâu?” không nên trả lời bằng kích thước file hay tốc độ khởi động đơn lẻ. Hãy đi từ **chương trình đang chạy** xuống **kernel**, tiếp tục tới **phần cứng**, rồi quay ra những ranh giới của filesystem, network, bảo mật và vận hành.

### 21.1. Bảng so sánh cô đọng

| Câu hỏi | Bare metal chạy OS trực tiếp | System VM thông thường | Linux container thông thường |
|---|---|---|---|
| CPU thực thi ứng dụng? | CPU vật lý qua OS scheduler | vCPU được hypervisor/host lên lịch lên CPU vật lý | CPU được host OS scheduler cấp thời gian |
| Kernel nhận Linux syscall? | Host Linux kernel nếu OS là Linux | **Guest Linux kernel** của VM | **Host Linux kernel** nơi container chạy |
| Có guest kernel cho mỗi đơn vị? | Không, dùng kernel OS hiện có | **Có** theo mô hình VM hệ thống | **Không** theo mô hình container thông thường |
| Đơn vị cô lập chính? | Process/user/OS policy | Guest OS + virtual hardware | Process group + namespace/cgroup/security policy |
| Filesystem? | Host filesystem/mount | Guest filesystem trên virtual disk | Image/rootfs + writable layer + mount/volume |
| Network `localhost`? | Network namespace hiện tại trên host | Loopback của guest VM | Loopback của network namespace container/Pod |
| CPU/RAM riêng tuyệt đối? | Không mặc nhiên | Không mặc nhiên; vCPU/RAM do host phân phối | Không mặc nhiên; quota và scheduler |
| Kernel cập nhật ở đâu? | Host OS | Guest OS, cộng cả host/hypervisor bên dưới | Host kernel của container, có thể nằm trong VM |
| Dữ liệu bền nhờ đâu? | Thiết kế disk/storage | Thiết kế virtual/persistent disk | Volume/DB/storage có lifecycle độc lập |
| Bảo mật được bảo đảm tuyệt đối? | Không | Không | Không |

Đây là **bảng của mô hình thông dụng**. Các trường hợp như VM-based containers, Windows containers, rootless runtime, host networking hoặc device passthrough cần ghi lại ranh giới theo cấu hình thật.

### 21.2. Cây câu hỏi khi nhìn một workload

~~~text
Bắt đầu: Đây là một process đang chạy ở đâu?
                 |
                 v
     Có kernel riêng cho môi trường chạy không?
          /                    \
        Có                    Không
        |                       |
        v                       v
   Guest OS/VM?          Dùng kernel của OS nào?
        |                       |
        v                       v
   Hypervisor gì?        Namespace/cgroup nào?
   Virtual devices?      Mount/network/capabilities?
        \                       /
         \                     /
          v                   v
       Tài nguyên vật lý và nguồn dữ liệu chung?
                        |
                        v
        Lỗi/đặc quyền/dữ liệu có thể lan tới đâu?
                        |
                        v
          Chọn mô hình theo yêu cầu thực tế
~~~

Không thể chỉ hỏi “có Docker không?” rồi kết luận tất cả các tầng khác. **Một ứng dụng có thể chạy trong container của VM Linux được cấp bởi hypervisor trên bare-metal host.**

### 21.3. Checklist về kernel và phần cứng

- [ ] Đã xác định **OS/kernel nào nhận system call** của ứng dụng?
- [ ] Có guest OS/kernel riêng hay chỉ là namespace trên kernel dùng chung?
- [ ] Hypervisor/VMM nằm ở đâu trong sơ đồ, có thành phần host OS không?
- [ ] CPU architecture và user-space binary ABI có tương thích không?
- [ ] Có đang dùng emulation/translation thay cho virtualization native?
- [ ] Device, GPU, NIC hoặc filesystem cần driver/quyền đặc thù nào?
- [ ] vCPU có bảo đảm dedicated core hay chỉ là đối tượng scheduling?
- [ ] Hiểu rằng một kernel Linux container có thể chính là **kernel guest VM**, không phải kernel máy vật lý?

### 21.4. Checklist về container isolation

- [ ] PID, mount, UTS, IPC, network, user và các namespace liên quan đã được kiểm tra?
- [ ] Biết `localhost` thuộc network namespace nào?
- [ ] Có phân biệt network namespace chia sẻ trong Pod với container riêng lẻ?
- [ ] Cgroup có CPU/memory/PIDs/I/O limits phù hợp không?
- [ ] Có biết request/quota khác nhau thế nào?
- [ ] Image có đúng architecture, kernel compatibility và dependency?
- [ ] Quyền root/capabilities/seccomp/LSM/mount có được hạn chế theo threat model?
- [ ] Không cấp runtime host socket hoặc privileged mode cho mã không tin cậy ngoài ý muốn?
- [ ] Có kiểm tra rootless/user namespace mapping nếu dùng làm một lớp phòng vệ?

### 21.5. Checklist về dữ liệu và mạng

- [ ] Phân biệt **container image**, **writable layer**, **volume** và dữ liệu ở DB/object storage.
- [ ] Có biết restart, delete, recreate hay migrate sẽ giữ/mất dữ liệu nào?
- [ ] Dữ liệu quan trọng có backup/restore và kiểm thử khôi phục?
- [ ] Snapshot có nhất quán với ứng dụng/transaction khi cần?
- [ ] Phân biệt virtual disk của VM với physical/remote storage bên dưới?
- [ ] Có biết port nào được publish, bind trên địa chỉ host nào?
- [ ] DNS, firewall, routing và network policy có đúng quyền giữa service?
- [ ] Ứng dụng có vô tình dùng `localhost` để chỉ DB khác container/VM không?
- [ ] Secret không bị đóng cứng trong image hoặc ghi lộ qua log?
- [ ] Nhiều replica có bảo vệ transaction và idempotency tại nguồn dữ liệu chung?

### 21.6. Checklist về hiệu năng và vận hành

- [ ] Có so sánh thời gian **ready**, không chỉ startup của runtime?
- [ ] CPU quota, memory limit, noisy neighbor và contention đã được xét?
- [ ] Kiểm thử I/O và network có cùng điều kiện khi so sánh không?
- [ ] Dùng các số đo p50/p95/p99, throughput, RAM, CPU và chi phí vận hành?
- [ ] Có biết lỗi process, container, guest kernel, host kernel và phần cứng ảnh hưởng tới đâu?
- [ ] Ai chịu trách nhiệm patch host kernel, guest kernel, image và hypervisor?
- [ ] Workload có được shutdown/restart và xử lý signal đúng?
- [ ] Orchestrator có health check, readiness, replicas và rollback thích hợp?
- [ ] Runtime sandbox/microVM thực tế có ranh giới đúng như mong muốn?
- [ ] Đã chọn công nghệ theo yêu cầu **trust, compatibility, persistence và operations**, không theo khẩu hiệu?

### 21.7. Sáu kết luận phải thuộc

1. **Máy vật lý** là phần cứng thật; “bare metal” thường nói tới triển khai OS/workload trực tiếp trên phần cứng ở tầng đang xét.
2. **Máy ảo hệ thống** đưa ra phần cứng ảo và cho phép boot **guest kernel/OS riêng**; hypervisor/host quản lý những tài nguyên phần cứng chia sẻ.
3. **Linux container điển hình** cô lập nhóm **tiến trình/user space trên một kernel dùng chung** nhờ namespace, cgroup, filesystem và các cơ chế quyền khác.
4. **Image và container, guest disk và volume, namespace và quota là những khái niệm khác nhau**; phải hiểu rõ mới bảo vệ được dữ liệu và tài nguyên.
5. **Ranh giới có thể lồng nhau**: container nằm trong VM, VM nằm trên host vật lý; API kiểu container có thể được thực thi bằng microVM/sandbox.
6. **Không có lựa chọn nào đúng cho mọi workload**: hiệu năng, bảo mật, khả năng phục hồi và chi phí phụ thuộc nhu cầu, cấu hình và những bảo đảm được kiểm chứng.

**Kết luận:** Ranh giới cốt lõi nằm ở **điểm kernel được tách hay chia sẻ** và **lớp nào kiểm soát CPU, bộ nhớ, thiết bị, filesystem và network**. VM thường tách một môi trường guest OS/kernel khỏi hypervisor; container Linux thông thường tổ chức process trong những góc nhìn riêng nhưng vẫn dùng kernel host; bare metal là phần cứng cùng hệ điều hành trực tiếp trong mô hình xét. Nhìn đúng các ranh giới ấy giúp ta thiết kế quyền truy cập, giới hạn tài nguyên, lưu trữ bền, mạng, kiểm thử độ trễ và phục hồi lỗi một cách có cơ sở — thay vì coi mọi môi trường thực thi đều là “một chiếc máy giống nhau” chỉ khác cách khởi động.
