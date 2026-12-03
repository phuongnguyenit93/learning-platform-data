# Ảnh container và các phụ thuộc vẫn thuộc hệ điều hành máy chủ

Container giúp đóng gói ứng dụng cùng phần lớn môi trường user space mà ứng dụng cần: executable, thư viện, runtime, công cụ và tài nguyên. Nhờ vậy, cùng một image có thể được triển khai nhất quán trên nhiều máy có cấu hình phù hợp. Tuy nhiên, container image không phải một máy tính hoàn chỉnh. Với Linux container thông thường, image không mang theo một Linux kernel riêng; container sử dụng kernel của host thông qua container runtime và các cơ chế cô lập của hệ điều hành.

Điều này tạo ra một ranh giới quan trọng. Image có thể chứa phiên bản thư viện user space riêng, nhưng host vẫn cung cấp kernel, system call implementation, CPU architecture, device driver, kernel module, network stack, filesystem và cơ chế giới hạn tài nguyên. Một image build thành công vì thế chưa chứng minh nó sẽ chạy trên mọi host. Host có thể thiếu kernel feature, không tương thích kiến trúc, không có driver cần thiết, áp quota quá thấp hoặc cấu hình security policy không cho phép ứng dụng hoạt động.

Trong module **RUNTIME_FUNDAMENTALS**, bài này xem container như một cách đóng gói và thực thi chương trình nói chung, không gắn với một ngôn ngữ lập trình cụ thể. Cần phân biệt những dependency được đóng gói trong image với những dependency do host cung cấp, đồng thời hiểu khác biệt giữa container, system virtual machine và môi trường triển khai.

## 1. Container image và container là gì?

### 1.1. Container image

**Container image** là artifact bất biến theo thiết kế, mô tả filesystem và metadata cần để tạo một container. Image thường chứa:

- Executable hoặc application artifact.
- Runtime hoặc interpreter mà ứng dụng cần.
- Shared library và package user space.
- Configuration mặc định.
- Script khởi tạo hoặc entrypoint.
- Tài nguyên như template, certificate public, model hoặc static asset.
- Metadata về command, user, working directory, environment và exposed port.

Image thường được lưu dưới dạng nhiều layer. Các layer có thể được cache và tái sử dụng giữa nhiều image. Image manifest và metadata xác định tập layer cùng cấu hình cần thiết để tạo root filesystem và process.

### 1.2. Container

**Container** là một instance đang được tạo hoặc chạy từ image với cấu hình runtime cụ thể. Container có thể có:

- Process hoặc nhóm process.
- Namespace hoặc cơ chế cô lập tương ứng.
- Resource limit.
- Network configuration.
- Mount và volume.
- Environment variables.
- Runtime state và writable layer.

Image là đầu vào đóng gói; container là môi trường thực thi được tạo từ image và cấu hình của host.

~~~text
Container image
  ├── application
  ├── runtime
  ├── user-space libraries
  ├── resources
  └── image metadata
          |
          v
Container runtime + host configuration
          |
          v
Running container
  ├── process
  ├── namespaces / isolation
  ├── resource controls
  ├── mounted resources
  └── writable runtime state
~~~

### 1.3. Image không phải container đang chạy

Image thường không chứa trạng thái process đang chạy, socket đang mở hoặc dữ liệu runtime phát sinh sau khi container khởi động. Khi container chạy, runtime kết hợp image với cấu hình, mount, network và resource policy để tạo môi trường thực thi.

Nếu ghi dữ liệu quan trọng vào writable layer của container, dữ liệu có thể mất khi container bị xóa hoặc thay thế. Dữ liệu cần tồn tại độc lập với vòng đời container nên được lưu trên volume hoặc storage bền vững phù hợp.

### 1.4. Container không phải một máy ảo đầy đủ

Container thường cô lập process và một số namespace/tài nguyên, nhưng chia sẻ kernel với host. System VM cung cấp một máy tính ảo có kernel và hệ điều hành khách riêng.

Container có thể nhẹ và khởi động nhanh hơn trong nhiều trường hợp, nhưng ranh giới kernel khác với system VM. Lựa chọn phụ thuộc threat model, compatibility và yêu cầu vận hành.

## 2. User space và kernel space

### 2.1. User space

User space là phần môi trường nơi application và thư viện thông thường chạy với quyền bị giới hạn so với kernel. Nó có thể gồm:

- Executable.
- Runtime và language-independent execution support.
- Shared libraries.
- Package và command-line utilities.
- Configuration và application resources.
- User account, home directory và filesystem layout.

Container image thường đóng gói một root filesystem user space riêng. Vì thế image có thể chứa phiên bản thư viện C, thư viện TLS hoặc công cụ khác với host.

### 2.2. Kernel space

Kernel quản lý các chức năng hệ thống như:

- Process và thread scheduling.
- Virtual memory và page management.
- Filesystem và block I/O.
- Network stack và socket.
- Device driver.
- System call interface.
- Namespace, control group và security mechanism.

Với Linux container thông thường, các process trong container gửi system call đến kernel Linux của host. Image không thay thế kernel đó.

### 2.3. Ranh giới system call

Ứng dụng user space yêu cầu kernel thực hiện thao tác thông qua system call hoặc API hệ thống tương đương. Kernel kiểm tra quyền và thực hiện thao tác theo contract của hệ điều hành.

~~~text
Application trong container
          |
          v
Runtime / user-space library trong image
          |
          v
System call boundary
          |
          v
Host kernel
          |
          v
CPU / memory / device / filesystem / network
~~~

Thư viện trong image có thể đóng gói wrapper và runtime support, nhưng khi cần kernel operation, chúng vẫn dựa vào system call mà host cung cấp.

### 2.4. Host user space và container user space

Không nên nói rằng mọi thư viện user space đều phải lấy từ host. Trong container, ứng dụng thường dùng thư viện nằm trong image. Host user-space libraries không tự động được chia sẻ với container, trừ khi được mount, bind hoặc cung cấp qua một cơ chế đặc biệt.

Điều vẫn thuộc host là kernel và những capability hệ thống mà container sử dụng. Đây là lý do một image có thể mang một userland distribution riêng nhưng vẫn cần host kernel tương thích.

## 3. Những gì image thường đóng gói

### 3.1. Application artifact

Image có thể chứa executable, bytecode, script, static assets hoặc các module mà ứng dụng cần. Artifact cần đúng architecture và format mà runtime/host hỗ trợ.

### 3.2. Runtime

Nếu ứng dụng cần một runtime riêng, image có thể chứa runtime đó. Ví dụ, image có thể mang managed runtime, interpreter hoặc execution engine cùng phiên bản đã kiểm thử.

Việc đóng gói runtime giúp kiểm soát phiên bản user space, nhưng runtime vẫn dựa vào OS kernel, system call, CPU và host resources.

### 3.3. Shared libraries

Image có thể chứa shared libraries mà executable cần khi load hoặc chạy. Dynamic loader trong user space tìm các thư viện theo quy tắc của môi trường container.

Nếu thư viện được đóng gói trong image, host không nhất thiết phải cài cùng phiên bản thư viện đó ở root filesystem host. Tuy nhiên, thư viện vẫn phải tương thích với ABI, architecture và kernel interface mà host hỗ trợ.

### 3.4. Package và command-line tools

Image có thể chứa package hệ điều hành user space, shell, certificate bundle, timezone data, locale, compression utility hoặc công cụ cần cho entrypoint.

Không nên cài mọi công cụ build/debug vào production image nếu không cần. Image nhỏ hơn thường giảm bề mặt tấn công và lượng dependency cần cập nhật.

### 3.5. Configuration mặc định

Image có thể chứa default config hoặc metadata. Cấu hình theo môi trường như endpoint, credential, tenant policy và resource limit thường được cấp lúc deploy.

Không nên nhúng secret môi trường production vào image vì image có thể được lưu, cache, sao chép hoặc phân phối qua nhiều registry.

### 3.6. Resource bất biến

Template, schema, static assets hoặc model có thể được đóng gói trong image nếu chúng thuộc release artifact. Dữ liệu thay đổi theo instance hoặc người dùng nên đặt ở storage phù hợp, không sửa trực tiếp resource bất biến trong image.

## 4. Những gì vẫn do host cung cấp

### 4.1. Kernel

Với Linux container thông thường, kernel của host xử lý system call cho process container. Image không đem theo kernel Linux riêng và không thể tự thay kernel đang chạy trên host.

Kernel version, configuration và feature support của host có thể ảnh hưởng container, dù image có một userland riêng.

### 4.2. CPU architecture và instruction support

Host cung cấp CPU hoặc virtual CPU mà process thực thi. Image phải có binary tương thích với architecture và instruction set được host cung cấp.

Một image được build cho architecture khác có thể không chạy native, trừ khi có emulation hoặc translation layer được cấu hình.

### 4.3. Device driver và kernel module

Driver thường thuộc kernel hoặc host OS. Container có thể truy cập device nếu host có driver và runtime được cấu hình để cấp device tương ứng.

Image có thể chứa user-space library hoặc tool điều khiển device, nhưng không tự tạo ra driver kernel cần thiết trên host.

### 4.4. Filesystem và storage backend

Host kernel và storage layer cung cấp filesystem semantics, block device, mount, permission và I/O. Container image có root filesystem riêng được ghép từ layer, nhưng volume hoặc bind mount có thể trỏ đến dữ liệu trên host hoặc storage network.

### 4.5. Network stack

Host kernel và network configuration cung cấp socket, routing, interface, packet filtering và một phần network isolation. Container runtime/orchestrator cấu hình namespace, virtual interface, bridge, overlay hoặc host network tùy deployment.

Ứng dụng vẫn phải xử lý protocol, peer identity và authorization.

### 4.6. Resource enforcement

CPU quota, memory limit, PID limit, I/O control và một số resource policy thường được thực thi bởi kernel thông qua cơ chế như cgroup trên Linux. Container runtime hoặc orchestrator cấu hình những giới hạn đó.

Image metadata có thể khai báo yêu cầu hoặc default, nhưng không tự bảo đảm host cấp đủ tài nguyên.

### 4.7. Container runtime và host services

Host cần một container runtime hoặc nền tảng tương ứng để pull image, tạo filesystem, cấu hình namespace/cgroup, mount và khởi chạy process. Logging driver, DNS, time source, secret provider hoặc device plugin cũng có thể do host/platform cung cấp.

## 5. Dependency nằm trong image và dependency nằm ở host

### 5.1. Hai nhóm dependency khác nhau

Có thể phân loại dependency theo nơi cung cấp:

| Nhóm | Ví dụ | Ai chịu trách nhiệm chính |
|---|---|---|
| Image/user space | Application, runtime, shared library, package, certificate bundle | Image build và application release |
| Host/kernel | Kernel, syscall, driver, kernel module, CPU architecture | Host OS/platform |
| Container platform | Container runtime, namespace, cgroup, mount, network setup | Host/platform operations |
| External service | Database, identity provider, broker, object storage | Service owner và deployment configuration |
| Deployment input | Secret, environment, config, volume, resource limit | Operations/orchestrator |

Một thành phần có thể được cung cấp bởi image trong một deployment nhưng được mount từ host trong deployment khác. Vì vậy cần kiểm tra cấu hình thực tế thay vì chỉ nhìn Dockerfile hoặc image tag.

### 5.2. User-space dependency

Các thư viện mà ứng dụng link hoặc load có thể nằm trong image. Nếu image mang đủ thư viện và loader phù hợp, host không cần cài cùng user-space package đó.

Nhưng thư viện trong image vẫn cần host kernel cung cấp các syscall và behavior mà nó dựa vào. Đóng gói thư viện không thể thêm một syscall chưa có trong kernel.

### 5.3. Kernel dependency

Ứng dụng hoặc runtime có thể yêu cầu:

- Một system call mới.
- Một kernel feature.
- Một filesystem feature.
- Một network feature.
- Một namespace hoặc cgroup capability.
- Một kernel module hoặc driver.
- Một device interface.

Những yêu cầu này không được đáp ứng chỉ bằng cách thêm package vào image.

### 5.4. Native dependency

Native dependency có thể gồm shared library, FFI bridge, GPU runtime, device library hoặc vendor SDK. Cần phân biệt phần user-space library có thể đóng gói với driver/kernel component phải có ở host.

Ví dụ, một image có thể chứa thư viện user-space để gọi GPU, nhưng host vẫn cần driver phù hợp và thiết bị được cấp cho container.

### 5.5. External service dependency

Database, message broker hoặc identity provider thường chạy ngoài container. Chúng không trở thành một phần của image chỉ vì ứng dụng khai báo endpoint. Deployment cần cung cấp network route, identity, credential và policy phù hợp.

## 6. Vì sao image không mang kernel host?

### 6.1. Container chia sẻ kernel

Mô hình container phổ biến trên Linux dựa vào process isolation và các cơ chế kernel như namespace, cgroup, capabilities, seccomp và filesystem isolation. Các process container vẫn gọi vào kernel host.

### 6.2. Kernel không phải package user space thông thường

Kernel là phần mềm đặc quyền quản lý phần cứng và tài nguyên hệ thống. Nó được boot và vận hành như kernel của máy host hoặc guest VM. Image container chủ yếu cung cấp filesystem user space để process chạy bên trên kernel hiện có.

### 6.3. Nhiều image có thể dùng cùng một kernel

Một host có thể chạy nhiều container với user space khác nhau nhưng cùng dùng kernel host. Ví dụ, mỗi container có thể chứa distribution user space và thư viện khác nhau, trong khi kernel vẫn là một.

~~~text
Host machine
  |
  +-- Host kernel
        |
        +-- Container A: user space A
        |
        +-- Container B: user space B
        |
        +-- Container C: user space C
~~~

### 6.4. Vì sao không thể mang kernel tùy ý trong image?

Nếu một container image chứa file kernel, điều đó không có nghĩa kernel đó được boot và dùng làm kernel riêng của container. Trong mô hình chia sẻ kernel, process container vẫn dùng kernel host.

Muốn chạy một kernel khác, cần một ranh giới ảo hóa phần cứng hoặc một môi trường VM phù hợp, không chỉ thêm kernel file vào filesystem image.

## 7. Container và system virtual machine

### 7.1. System VM có guest kernel

System VM mô phỏng hoặc ảo hóa CPU, memory, storage và device để guest OS khởi động kernel riêng. Guest kernel quản lý process và system call bên trong VM.

### 7.2. Container dùng host kernel

Container thông thường tạo môi trường process cô lập trên kernel hiện có. Container runtime cấu hình namespace, cgroup, mount và network; process vẫn dùng kernel của host.

### 7.3. Bảng so sánh

| Đặc điểm | Container thông thường | System VM |
|---|---|---|
| Kernel | Chia sẻ kernel host | Có guest kernel riêng |
| Đơn vị triển khai | Image user space và config | VM image/disk và VM configuration |
| Khởi động | Thường khởi động process nhanh | Cần boot guest OS |
| Isolation boundary | Kernel mechanisms và runtime policy | Hypervisor/virtual hardware và guest OS |
| OS user space | Có thể riêng trong image | Thuộc guest OS |
| Kernel version | Phụ thuộc host kernel compatibility | Guest kernel độc lập hơn với host kernel |
| Driver | Host cung cấp driver/device access | Guest dùng virtual device/driver; host vẫn quản lý thiết bị vật lý |

Đây là so sánh khái quát. Công nghệ cụ thể có thể bổ sung lớp ảo hóa hoặc cô lập khác.

### 7.4. Container bên trong VM

Container có thể chạy bên trong một system VM. Khi đó container chia sẻ kernel của guest OS, còn guest OS chạy trên virtual hardware do hypervisor cung cấp.

~~~text
Physical host
  |
  +-- Hypervisor
        |
        +-- Guest VM
              |
              +-- Guest kernel
                    |
                    +-- Container A
                    +-- Container B
~~~

Trong mô hình này, container không dùng trực tiếp host physical OS kernel; nó dùng kernel của guest VM. Nhưng kernel vẫn nằm ngoài container image.

### 7.5. VM-based container isolation

Một số nền tảng dùng lightweight VM hoặc utility VM để tăng isolation cho container. Khi đó, cần xác định kernel nào thực sự phục vụ container và boundary nào được tạo bởi hypervisor.

Không nên suy luận từ chữ container rằng mọi deployment đều chia sẻ trực tiếp kernel của physical host; hãy xác định runtime architecture cụ thể.

## 8. Tương thích giữa image và host

### 8.1. Image compatibility không chỉ là OS name

Một image được gắn nhãn Linux hoặc một distribution cụ thể chưa đủ để kết luận tương thích. Cần xem:

- CPU architecture.
- Instruction set baseline.
- ABI và dynamic loader.
- User-space library compatibility.
- Kernel syscall và feature requirements.
- Device/driver requirements.
- Container runtime support.
- Security policy và resource configuration.

### 8.2. Architecture mismatch

Image build cho một architecture có thể không chạy trực tiếp trên host architecture khác. Một số nền tảng hỗ trợ emulation hoặc binary translation, nhưng có thể cần cấu hình và có overhead.

### 8.3. Kernel feature mismatch

Ứng dụng có thể yêu cầu syscall hoặc kernel feature chưa có trên host. Kết quả có thể là lỗi khi khởi động, khi tạo namespace, khi mở device hoặc chỉ khi gọi một tính năng hiếm dùng.

### 8.4. Kernel version không phải tiêu chí duy nhất

Một kernel mới hơn thường có thêm feature, nhưng compatibility còn phụ thuộc kernel configuration, backport, module, security policy và interface cụ thể. Số version đơn lẻ không chứng minh mọi feature cần thiết đều bật.

### 8.5. User-space ABI

Image chứa dynamic loader và shared library riêng. Executable cần tương thích với chúng; các native library cần ABI phù hợp với nhau. Khi gọi system call, user space lại cần host kernel hỗ trợ interface tương ứng.

Do đó có ít nhất hai ranh giới cần kiểm tra:

1. Executable và thư viện user space bên trong image.
2. User space trong image và kernel của môi trường chạy.

### 8.6. Instruction set và CPU feature

Compiler có thể tạo mã sử dụng instruction extension cụ thể. Nếu host CPU không hỗ trợ, process có thể gặp illegal instruction hoặc phải chạy qua emulation.

Image multi-architecture có thể cung cấp artifact riêng cho từng target để tránh dùng nhầm binary.

## 9. Linux container và kernel compatibility

### 9.1. Linux user space trên Linux kernel

Linux container thông thường chạy Linux user-space process trên Linux kernel. Distribution trong image có thể khác distribution trên host vì root filesystem user space độc lập.

### 9.2. Kernel syscall interface

Thư viện user space thường gọi kernel qua syscall. Kernel cần hỗ trợ syscall và semantics mà ứng dụng yêu cầu. Một số feature có thể phụ thuộc kernel version hoặc configuration.

### 9.3. Kernel modules

Kernel module được nạp vào kernel host hoặc guest kernel tương ứng. Image không thể tự bảo đảm module đã được cài, ký, cho phép hoặc nạp vào kernel.

### 9.4. Filesystem feature

Image layer và writable layer dựa trên storage driver/filesystem của container platform. Mount option, filesystem type, permission mapping và storage backend có thể ảnh hưởng hành vi.

### 9.5. Cgroup và namespace

Namespace và cgroup là các cơ chế kernel trên Linux. Container runtime cấu hình chúng để tạo process view và resource controls. Nếu kernel hoặc host policy thiếu hỗ trợ, một số tính năng container có thể không hoạt động như mong muốn.

### 9.6. Seccomp và Linux capabilities

Seccomp có thể giới hạn syscall mà process được gọi; Linux capabilities chia nhỏ một số quyền đặc biệt của process. Policy được host/runtime áp dụng, không phải chỉ do image quyết định.

Image có thể khai báo user hoặc metadata, nhưng deployment có thể override và host vẫn quyết định policy cuối cùng.

## 10. Windows container và khác biệt kernel

### 10.1. Windows container cũng có kernel boundary

Windows container có thể dùng cơ chế cô lập dựa trên Windows host. Với Windows container process isolation, container chia sẻ kernel của host theo mô hình Windows container.

### 10.2. Version compatibility

Windows container có các quy tắc tương thích giữa host OS build và container base image. Không phải mọi image Windows đều chạy trên mọi phiên bản Windows host.

Cần kiểm tra tài liệu compatibility của phiên bản Windows/container runtime đang dùng, đặc biệt khi host và image khác release/build.

### 10.3. Hyper-V isolation

Windows có chế độ Hyper-V isolation sử dụng một môi trường kernel/VM boundary riêng cho container workload. Trong chế độ này, container được cô lập qua lightweight VM thay vì chỉ dựa vào process isolation chia sẻ trực tiếp host kernel.

### 10.4. Không áp quy tắc Linux cho Windows

Chi tiết kernel, base image, version matching, filesystem và isolation khác nhau giữa Linux và Windows. Không nên lấy quy tắc compatibility của Linux container để suy ra behavior Windows container hoặc ngược lại.

## 11. Device, driver và accelerator

### 11.1. Driver thường thuộc host

Thiết bị vật lý được kernel host quản lý qua driver. Container chỉ truy cập thiết bị nếu runtime/platform cấp device hoặc interface tương ứng.

### 11.2. User-space library và kernel driver

Một thiết bị có thể cần cả:

- Kernel driver trên host.
- User-space library trong image.
- Device node hoặc device handle được cấp.
- Runtime/SDK tương thích.
- Quyền và resource allocation.

Thiếu một thành phần có thể khiến ứng dụng không sử dụng được thiết bị dù image đã chứa thư viện cần thiết.

### 11.3. GPU

Container dùng GPU thường cần driver trên host, device access, user-space library tương thích và cấu hình runtime/device plugin phù hợp. Không nên nhầm việc cài GPU SDK trong image với việc đã cài driver kernel trên host.

### 11.4. Device plugin và scheduling

Trong cluster, orchestrator hoặc device plugin có thể quảng bá và cấp device cho workload. Host vẫn chịu trách nhiệm driver và thiết bị vật lý; platform chịu trách nhiệm scheduling/cấp phát; ứng dụng chịu trách nhiệm dùng API đúng.

### 11.5. Hardware-specific dependency

TPU, FPGA, accelerator hoặc thiết bị chuyên dụng có thể cần firmware, kernel module, user-space runtime và quyền device riêng. Các thành phần này phải được kiểm tra trên node thực tế nơi container chạy.

## 12. Mount, volume và dependency từ host

### 12.1. Bind mount

Bind mount ánh xạ một file hoặc thư mục từ host vào container. Khi đó, nội dung được container nhìn thấy đến từ host filesystem, không phải layer bất biến của image.

Bind mount có thể dùng cho config, dữ liệu hoặc socket, nhưng tạo thêm dependency vào path, permission và lifecycle của host.

### 12.2. Volume

Volume do container platform quản lý có thể tồn tại ngoài vòng đời container. Backend có thể là local disk, network storage hoặc provider khác.

Volume cần được cấu hình về permission, backup, encryption, performance và lifecycle.

### 12.3. Host path dependency

Nếu container mount một thư mục host cụ thể, deployment phụ thuộc path đó tồn tại và có cấu trúc/quyền phù hợp trên node. Image có thể không ghi nhận đầy đủ dependency này.

### 12.4. Host socket

Mount container runtime socket hoặc host management socket vào container có thể cấp quyền điều khiển host/container platform rất rộng. Đây là trust boundary nhạy cảm và không nên làm nếu không có nhu cầu được đánh giá kỹ.

### 12.5. Configuration và secret mount

Config hoặc secret có thể được mount vào container. Host/orchestrator cung cấp nội dung và quyền; ứng dụng phải đọc đúng, tránh log và xử lý rotation/reload theo contract.

### 12.6. Writable layer và persistent storage

Writable layer thường gắn với vòng đời container. Dữ liệu cần tồn tại qua replacement nên nằm trên volume hoặc dịch vụ storage. Không coi image layer hoặc container layer là backup.

## 13. Network và host dependency

### 13.1. Network namespace

Container có thể có network namespace riêng với interface, route và địa chỉ riêng. Cơ chế này do kernel và container platform cung cấp.

### 13.2. Host network mode

Một số deployment cho container dùng network namespace của host hoặc chế độ gần tương đương. Khi đó container chia sẻ nhiều network resource với host hơn, và port conflict hoặc exposure cần được đánh giá theo host.

### 13.3. DNS và service discovery

DNS resolver configuration có thể được runtime tạo trong container, nhưng kết quả phụ thuộc DNS server và network của host/platform. Image không tự cung cấp mọi service discovery dependency.

### 13.4. Firewall và routing

Host firewall, network policy, routing và NAT có thể quyết định container kết nối được đến đâu. Một image giống nhau có thể hoạt động khác giữa hai cluster vì network policy khác.

### 13.5. TLS trust store

Image có thể chứa CA bundle riêng, hoặc deployment có thể mount trust store. Host cũng có thể có certificate configuration riêng nhưng không tự động được dùng trong container.

Ứng dụng cần xác định rõ trust store nào được sử dụng, cách cập nhật và cách kiểm tra certificate.

## 14. Resource limits và host capacity

### 14.1. Image không bảo đảm capacity

Image có thể chứa application config hoặc metadata, nhưng CPU, memory, PID, storage và network capacity thực tế phụ thuộc host và orchestration.

### 14.2. CPU limit

Container có thể bị giới hạn CPU quota hoặc CPU set. Runtime trong container có thể thấy một số CPU nhưng quota thực tế thấp hơn. Thread pool hoặc JIT cần tính đến giới hạn thực tế.

### 14.3. Memory limit

Memory limit có thể được kernel/cgroup áp dụng. Process có thể bị OOM-kill dù host còn RAM, vì container đã vượt limit riêng.

### 14.4. PID/thread limit

Container hoặc host có thể giới hạn số task. Tạo quá nhiều thread hoặc subprocess có thể làm thao tác tạo mới thất bại.

### 14.5. Storage limit

Writable layer, ephemeral storage hoặc volume có thể có quota. Container có thể hết dung lượng hoặc inode dù host còn dung lượng ở filesystem khác.

### 14.6. Host contention

Container có limit nhưng vẫn chia sẻ phần cứng và kernel với workload khác. CPU contention, memory pressure, disk I/O và network congestion trên host có thể làm latency thay đổi.

## 15. Security boundary của container

### 15.1. Container không phải sandbox tuyệt đối

Container thường chia sẻ kernel với host. Nếu kernel vulnerability hoặc cấu hình privileged cho phép escape, ranh giới container có thể bị vượt qua.

### 15.2. Privileged mode

Chạy container với quyền privileged hoặc cấp nhiều capability có thể làm giảm mạnh isolation. Chỉ cấp device, capability và host mount thật sự cần thiết.

### 15.3. Root trong container

User root bên trong container không tự động tương đương root trên host trong mọi cấu hình, nhưng cũng không nên giả định nó vô hại. Namespace, user mapping, capabilities, runtime config và kernel vulnerability ảnh hưởng quyền thực tế.

### 15.4. Rootless container

Rootless mode có thể giảm quyền host cần thiết để chạy container, nhưng vẫn dựa vào kernel và các tính năng được hỗ trợ. Nó không loại bỏ mọi rủi ro từ kernel, mount, network hoặc dependency.

### 15.5. Read-only root filesystem

Đặt root filesystem read-only có thể giảm khả năng sửa executable hoặc library trong runtime. Ứng dụng cần dùng volume riêng cho data, temp và log nếu cần ghi.

### 15.6. Seccomp, MAC và capabilities

Các cơ chế như seccomp, SELinux, AppArmor, Linux capabilities hoặc policy tương đương có thể giới hạn syscall, label access và quyền process. Chúng được cấu hình ở host/platform và cần policy phù hợp với workload.

### 15.7. Không mount host resource tùy tiện

Mount thư mục nhạy cảm, device hoặc host management socket có thể mở rộng quyền của container. Mỗi mount nên có purpose, permission, read-only/read-write mode và owner rõ.

### 15.8. Image security

Image cũng cần được bảo vệ:

- Dùng base image đáng tin cậy.
- Pin version hoặc digest khi cần reproducibility.
- Quét package và dependency.
- Loại bỏ tool không cần thiết.
- Không nhúng secret.
- Ký/xác minh artifact theo policy.
- Cập nhật base image và rebuild định kỳ.

Image an toàn không tự làm host an toàn; host được cập nhật không tự sửa lỗ hổng trong package của image.

## 16. Build và đóng gói image

### 16.1. Base image

Base image cung cấp một phần user space ban đầu. Lựa chọn base image ảnh hưởng:

- Dynamic loader và libc.
- Shared library.
- Certificate và timezone data.
- Package manager/tooling.
- Image size.
- Security update cadence.
- Compatibility với application artifact.

Base image nhỏ có thể giảm attack surface nhưng cũng có thể thiếu runtime support mà ứng dụng cần.

### 16.2. Multi-stage build

Multi-stage build tách môi trường build khỏi runtime image:

~~~text
Build stage
  ├── compiler
  ├── headers
  ├── build tools
  └── produce artifact
          |
          v
Runtime stage
  ├── minimal runtime
  ├── required libraries
  ├── application artifact
  └── runtime resources
~~~

Compiler và build tool có thể không cần trong production image. Tuy nhiên, runtime stage vẫn phải chứa mọi user-space dependency thực sự cần khi chạy.

### 16.3. Không dựa vào thư viện tình cờ có trên host

Nếu ứng dụng cần shared library, nên đóng gói dependency được phép vào image hoặc khai báo rõ cơ chế cung cấp từ host. Việc build/test trên host đã cài sẵn thư viện có thể che giấu dependency bị thiếu trong image.

### 16.4. Reproducible build

Để tái tạo image, cần kiểm soát:

- Base image digest.
- Package version và repository.
- Build toolchain.
- Source revision.
- Build arguments.
- Target architecture.
- Dependency lock và artifact checksum.

Tag có thể được cập nhật để trỏ đến nội dung khác; digest xác định nội dung image cụ thể hơn.

### 16.5. Image layer và cache

Layer có thể được cache giữa các build. Thứ tự instruction và nội dung thay đổi ảnh hưởng cache reuse. Tuy nhiên, tối ưu cache build không được làm artifact thiếu patch hoặc dùng package không còn được tin cậy.

### 16.6. Không để secret trong layer

Xóa file secret ở layer sau không nhất thiết loại bỏ nội dung khỏi layer trước. Secret có thể vẫn nằm trong image history/layer. Dùng build secret mechanism hoặc secret provider thay vì copy credential vào image.

## 17. Multi-platform image và artifact selection

### 17.1. Một image reference có thể trỏ đến nhiều platform

Multi-platform image thường dùng manifest list/index để trỏ đến manifest tương ứng với OS/architecture. Client chọn artifact phù hợp với host platform nếu registry và runtime hỗ trợ.

### 17.2. Architecture selection

Một image tag có thể chứa:

- Linux trên x86-64.
- Linux trên ARM64.
- Windows trên architecture được hỗ trợ.

Không phải mọi tag đều có đủ biến thể. Cần kiểm tra manifest thực tế.

### 17.3. Emulation

Emulation hoặc binary translation có thể cho phép chạy artifact khác architecture trong một số môi trường. Nó có thể cần interpreter/translator và có overhead; không nên coi là native compatibility.

### 17.4. Target CPU feature

Ngay cả cùng architecture, binary có thể yêu cầu instruction extension cụ thể. Image selection theo architecture chưa chắc đủ; build cần chọn baseline CPU phù hợp hoặc kiểm tra capability lúc chạy.

### 17.5. Platform metadata

Artifact cần được gắn đúng OS/architecture/variant. Metadata sai có thể khiến runtime chọn binary không tương thích hoặc thất bại khi thực thi.

## 18. Triển khai và kiểm tra host compatibility

### 18.1. Kiểm tra trước khi deploy

Trước khi chạy image trên node, cần xác định:

- OS và kernel family/version.
- CPU architecture và instruction support.
- Container runtime version.
- Kernel features cần thiết.
- Device/driver requirements.
- Security policy.
- Mount và filesystem support.
- CPU/memory/PID/storage quota.
- Network policy và external service reachability.

### 18.2. Host baseline

Một platform có thể định nghĩa host baseline được hỗ trợ: kernel version range, required feature, runtime version, driver version và security configuration.

Image release nên công bố baseline phù hợp để scheduler hoặc operator tránh đặt workload lên node không tương thích.

### 18.3. Scheduling constraint

Orchestrator có thể dùng node label, architecture, device availability hoặc capability để chọn host. Nhưng label chỉ đáng tin nếu node inventory được cập nhật chính xác.

### 18.4. Startup check

Ứng dụng có thể kiểm tra các dependency cần thiết khi startup:

- Runtime API có sẵn?
- Thư viện user space có load được?
- Kernel feature cần thiết có hoạt động?
- Device được cấp?
- Volume có mount và quyền phù hợp?
- Service dependency có reachable?

Không nên chạy một bài kiểm tra privileged vượt quá quyền cần thiết chỉ để phát hiện host feature.

### 18.5. Readiness và liveness

Readiness phản ánh container có sẵn sàng nhận công việc không. Liveness phản ánh process có còn sống theo tiêu chí kiểm tra không. Một host dependency tạm thời không sẵn sàng có thể làm readiness false mà không nhất thiết phải restart process liên tục.

Probe cần tránh tạo tải lớn hoặc gây restart loop khi dependency bên ngoài gặp sự cố.

### 18.6. Test trên host mục tiêu

Test image trong môi trường tương tự production, bao gồm kernel, driver, quota, mount, network và security policy. Build thành công trên developer workstation không xác nhận host compatibility.

## 19. Chẩn đoán lỗi do host dependency

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Exec format error | Architecture hoặc binary format không khớp | Kiểm tra platform manifest và executable |
| Illegal instruction | CPU thiếu instruction extension | Kiểm tra target CPU baseline |
| Operation not permitted | Capability, seccomp, MAC hoặc permission | Kiểm tra host policy và quyền process |
| Function/syscall không được hỗ trợ | Kernel feature hoặc syscall thiếu | Kiểm tra kernel và feature baseline |
| Device not found | Driver/device chưa có hoặc chưa được cấp | Kiểm tra host driver và device mapping |
| Shared library not found | User-space dependency thiếu trong image | Kiểm tra image filesystem và dynamic loader |
| OOM kill | Container memory limit hoặc host pressure | Kiểm tra cgroup/container events và memory usage |
| Cannot create thread/process | PID/task limit hoặc resource exhaustion | Kiểm tra process/thread quota |
| Permission denied trên volume | UID/GID, ACL, mount option hoặc SELinux/AppArmor | Kiểm tra identity và host volume policy |
| Network unreachable | Namespace, route, firewall, DNS hoặc policy | Kiểm tra host/platform network |
| Storage read-only/full | Mount mode, quota, bytes hoặc inode | Kiểm tra volume và filesystem |
| Hoạt động khác giữa node | Kernel/config/driver/runtime khác nhau | So sánh host baseline và node inventory |

### 19.1. Phân biệt thiếu thư viện với thiếu kernel feature

Nếu loader báo thiếu shared library, nguyên nhân thường nằm ở user space trong image hoặc search path. Nếu một API gọi xuống kernel trả về lỗi không hỗ trợ, vấn đề có thể nằm ở host kernel hoặc policy.

Hai lỗi có thể cùng xuất hiện như application startup failure nhưng cách khắc phục khác nhau: thêm package vào image không tạo ra kernel feature; nâng kernel không tự thêm shared library vào image.

### 19.2. Kiểm tra môi trường thực tế

Khi điều tra, thu thập:

- Image digest và platform đã chọn.
- Host OS/kernel version.
- Container runtime version.
- CPU architecture/feature.
- Driver và device mapping.
- Effective security policy.
- Mount, volume và permission.
- Resource limit và usage.
- Runtime log và OS event.

Không chỉ dựa vào image tag vì tag có thể được cập nhật và không đủ để nhận diện nội dung thực tế.

## 20. Ví dụ tổng hợp: image xử lý video có dùng accelerator

Một ứng dụng xử lý video được đóng gói trong image. Image chứa executable, runtime, codec library và user-space accelerator library.

### 20.1. Thành phần trong image

- Application executable.
- Runtime và shared libraries.
- Codec và media processing libraries.
- User-space library giao tiếp accelerator.
- Configuration mặc định và resource.

### 20.2. Thành phần ở host

- Kernel và device driver.
- GPU hoặc accelerator device.
- Device node/handle và quyền truy cập.
- Container runtime/device plugin.
- CPU architecture và kernel features.
- Network/storage infrastructure nếu input/output ở ngoài.

### 20.3. Điều kiện tương thích

Image phải đúng architecture và có user-space library tương thích với driver/device interface được host cung cấp. Host cần driver và device phù hợp, còn runtime phải cấp device và quyền cần thiết.

### 20.4. Vì sao image giống nhau có thể chạy khác nhau?

Node A có driver và device phù hợp; node B thiếu driver hoặc bị policy chặn device; node C có CPU/driver version khác. Cùng một image digest vì thế có thể hoạt động khác nhau trên các node.

### 20.5. Cách triển khai

Cluster nên gắn metadata về device availability và driver baseline cho node, scheduler chỉ đặt workload lên node phù hợp. Startup check xác nhận device truy cập được; readiness chỉ true khi chức năng bắt buộc sẵn sàng.

Ví dụ cho thấy đóng gói application và user-space library không thay thế việc quản lý host driver và thiết bị.

## 21. Nguyên tắc thiết kế và vận hành

1. **Phân biệt image và host.** Ghi rõ dependency nào được đóng gói và dependency nào do host cung cấp.
2. **Không giả định image chứa kernel.** Container thông thường dùng kernel của host hoặc guest host environment.
3. **Chọn base image có chủ đích.** Cân bằng compatibility, update cadence, size và attack surface.
4. **Kiểm soát ABI.** Kiểm tra executable, loader và shared library trong image.
5. **Công bố host baseline.** Kernel feature, architecture, driver và container runtime cần thiết phải rõ.
6. **Đóng gói user-space dependency cần thiết.** Không dựa vào thư viện tình cờ cài trên host.
7. **Quản lý host dependency.** Kernel, driver, mount, network và resource policy phải được vận hành riêng.
8. **Dùng multi-platform artifact đúng cách.** Kiểm tra manifest, architecture và CPU baseline.
9. **Hạn chế host mount.** Chỉ cấp file, device và socket cần thiết với quyền tối thiểu.
10. **Đặt resource limits có tính toán.** Image không bảo đảm CPU, memory, PID hoặc storage capacity.
11. **Bảo vệ container boundary.** Tránh privileged mode và capability không cần thiết.
12. **Không nhúng secret vào image.** Cấp secret lúc deploy bằng cơ chế phù hợp.
13. **Rebuild và patch image.** Cập nhật base image và dependency user space.
14. **Patch host riêng.** Cập nhật kernel, driver, container runtime và host policy.
15. **Test trên host mục tiêu.** Bao gồm quota, device, mount, security và network.
16. **Theo dõi image digest và host baseline.** Giúp tái hiện và chẩn đoán khác biệt giữa node.

## 22. Checklist trước khi phát hành container image

- Image chứa đúng executable và runtime cần thiết?
- Các shared library user space đã được đóng gói đầy đủ?
- Có dependency nào đang vô tình lấy từ host qua bind mount?
- Image target đúng OS/architecture/variant?
- CPU instruction baseline có phù hợp node?
- Kernel syscall và feature tối thiểu đã được công bố?
- Có kernel module hoặc driver bắt buộc?
- Device có được cấp qua platform đúng cách?
- Container runtime và host version có được hỗ trợ?
- Volume, mount, permission và read-only policy có rõ?
- CPU, memory, PID và storage limit có phù hợp?
- Network/DNS/egress dependency có được cấu hình?
- Image có chứa secret hoặc tool không cần thiết?
- Base image và package có nguồn tin cậy và được cập nhật?
- Image digest, SBOM và provenance có được lưu?
- Host baseline được kiểm tra trên mọi node?
- Startup/readiness check phân biệt lỗi image với lỗi host?
- Có cách rollback image và host configuration?

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Container image thường đóng gói những gì?

**Trả lời:** Image thường chứa application artifact, runtime, shared library, package user space, resource và metadata cần để tạo container.

**Câu 2.** Vì sao container image thông thường không chứa kernel riêng?

**Trả lời:** Container process chia sẻ kernel của host hoặc guest host environment; image chủ yếu cung cấp user space và metadata.

**Câu 3.** Vì sao image có thư viện riêng vẫn cần host tương thích?

**Trả lời:** Thư viện user space vẫn gọi system call và dựa vào kernel feature, CPU architecture, driver và resource do host cung cấp.

**Câu 4.** Host user-space library có tự động được dùng trong container không?

**Trả lời:** Không. Container thường có user space riêng; host library chỉ xuất hiện nếu được mount hoặc cung cấp qua cơ chế cụ thể.

**Câu 5.** Container khác system VM ở điểm nào?

**Trả lời:** Container thông thường chia sẻ kernel; system VM chạy guest OS với kernel riêng trên virtual hardware.

**Câu 6.** Container chạy trong VM sử dụng kernel nào?

**Trả lời:** Container thường dùng kernel của guest OS bên trong VM; kernel đó vẫn nằm ngoài container image.

**Câu 7.** Vì sao image giống nhau có thể chạy khác trên hai host?

**Trả lời:** Host có thể khác kernel feature, architecture, driver, device, security policy, mount, network hoặc resource limit.

**Câu 8.** Shared library thiếu khác syscall thiếu thế nào?

**Trả lời:** Shared library là dependency user space có thể cần thêm vào image; syscall hoặc kernel feature thiếu phải được host kernel hỗ trợ.

**Câu 9.** Vì sao GPU container cần driver ở host?

**Trả lời:** Kernel driver quản lý thiết bị vật lý; image thường chỉ mang user-space library và application cần để giao tiếp với driver.

**Câu 10.** Multi-platform image giải quyết vấn đề gì?

**Trả lời:** Nó cung cấp artifact phù hợp với các OS/architecture khác nhau, nhưng không bảo đảm mọi CPU feature hoặc kernel feature đều có.

**Câu 11.** Bind mount tạo dependency nào?

**Trả lời:** Nó khiến container phụ thuộc path, nội dung, permission và lifecycle của filesystem trên host.

**Câu 12.** Vì sao mount container runtime socket nhạy cảm?

**Trả lời:** Socket có thể cho phép điều khiển container platform hoặc tạo workload với quyền rộng, làm giảm mạnh isolation.

**Câu 13.** Container memory limit do ai thực thi?

**Trả lời:** Thường do kernel/control group thực thi theo cấu hình mà container runtime hoặc orchestrator áp dụng.

**Câu 14.** Vì sao cần patch cả image lẫn host?

**Trả lời:** Image chứa application và user-space dependency; host cung cấp kernel, driver và container runtime. Lỗ hổng ở hai nhóm cần cập nhật riêng.

## 24. Tóm lược tư duy

Container image đóng gói application và phần lớn user space mà nó cần: executable, runtime, shared library, package và resource. Container runtime kết hợp image với cấu hình host để tạo process, filesystem, network và resource controls. Với container thông thường, process vẫn dùng kernel của host; image không mang một kernel riêng để thay thế kernel đó.

Host tiếp tục cung cấp CPU architecture, kernel/system call, driver, kernel module, filesystem, network stack, device và cơ chế giới hạn tài nguyên. Volume, bind mount, secret, external service và container runtime cũng có thể tạo dependency ngoài image. Vì vậy, image tự chứa về user space không đồng nghĩa độc lập với host.

Muốn triển khai đáng tin cậy, cần công bố host baseline, kiểm tra ABI và architecture, quản lý driver/device, mount, security policy và resource limits, đồng thời patch image và host theo hai vòng đời riêng. Hãy kiểm thử trên đúng môi trường mục tiêu và theo dõi image digest cùng host configuration. Đây là nền tảng để hiểu ảnh container và các phụ thuộc vẫn thuộc hệ điều hành máy chủ trong runtime của chương trình và phần mềm nói chung.
