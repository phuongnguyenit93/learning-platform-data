# Kiểm tra hệ điều hành, kiến trúc CPU và khả năng chạy container

Trong chương **Chuẩn bị môi trường và thao tác với container engine**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Trước khi cài đặt hoặc sử dụng container engine, cần xác định hệ điều hành, kiến trúc CPU và những khả năng mà môi trường thực thi cung cấp.

Việc kiểm tra này giúp trả lời ba câu hỏi: máy đang chạy kernel nào; image cần chạy có tương thích với kiến trúc CPU hay không; và hệ điều hành có cung cấp môi trường phù hợp để container runtime tạo filesystem, network, namespaces và giới hạn tài nguyên hay không. Một máy có thể chạy được một loại container nhưng không chạy trực tiếp được loại khác. Ví dụ, macOS có thể chạy Linux container thông qua một máy ảo Linux, còn Windows có thể chạy Linux container qua WSL 2 hoặc một máy ảo Linux; container Windows lại cần kernel Windows tương thích.

## 1. Phân biệt hệ điều hành, kernel và môi trường container

Hệ điều hành cung cấp giao diện và dịch vụ cho người dùng, ứng dụng và phần cứng. Kernel là thành phần lõi quản lý tiến trình, bộ nhớ, thiết bị, filesystem, mạng và lời gọi hệ thống. Container runtime dựa vào kernel để tạo môi trường thực thi có phạm vi nhìn thấy và quyền sử dụng tài nguyên được kiểm soát.

Đối với Linux container, tiến trình trong container sử dụng kernel Linux của môi trường máy chủ hoặc của máy ảo Linux đang cung cấp môi trường đó. Image có thể chứa thư viện và chương trình người dùng của một bản phân phối Linux khác, nhưng không mang theo một kernel riêng. Vì vậy, tên bản phân phối trong image không xác định kernel đang thực thi container.

Ví dụ, image dựa trên Alpine Linux có thể chạy trên một máy chủ Ubuntu nếu kiến trúc CPU và giao diện kernel tương thích. Tiến trình bên trong dùng các thư viện và filesystem từ image, nhưng kernel vẫn là kernel Linux của máy chủ. Tương tự, khi Docker Desktop chạy Linux container trên macOS, container dùng kernel Linux của máy ảo nền tảng, không dùng kernel XNU của macOS.

| Thành phần | Cần xác định điều gì? | Vì sao quan trọng? |
| --- | --- | --- |
| Hệ điều hành máy chủ | Linux, Windows hay macOS; phiên bản và bản phân phối | Quyết định môi trường kernel và loại container có thể chạy |
| Kernel | Họ kernel, phiên bản, cấu hình và các tính năng được bật | Quyết định khả năng cung cấp namespaces, cgroups, filesystem và network |
| Kiến trúc CPU | x86-64/AMD64, ARM64/AArch64 hoặc kiến trúc khác | Image và binary phải có kiến trúc tương thích hoặc có lớp giả lập phù hợp |
| Container engine/runtime | Docker Engine, containerd, Podman và runtime được cấu hình | Quyết định cách tạo, quản lý và khởi chạy container |
| Lớp ảo hóa | Không cần, hoặc có WSL 2/Hyper-V/máy ảo Linux | Cần thiết khi hệ điều hành máy chủ không cung cấp trực tiếp kernel phù hợp |

## 2. Kiểm tra hệ điều hành và kernel

Trên Linux, bắt đầu bằng việc đọc thông tin hệ điều hành và kernel:

```bash
# Họ kernel, phiên bản kernel và kiến trúc máy
uname -srm

# Thông tin bản phân phối Linux
cat /etc/os-release

# Phiên bản kernel đầy đủ
uname -r

# Độ rộng word size của user space
getconf LONG_BIT
```

`uname -srm` thường trả về tên kernel, release và machine architecture. Ví dụ, `Linux 6.x ... x86_64` cho biết môi trường đang dùng kernel Linux và kiến trúc x86-64. `getconf LONG_BIT` thường trả về `64` trên user space 64-bit. Không nên dùng riêng tên bản phân phối để kết luận về khả năng chạy container; cần kiểm tra kernel và cấu hình thực tế.

Trên Windows, có thể kiểm tra phiên bản hệ điều hành và thông tin máy bằng PowerShell:

```powershell
# Phiên bản Windows và build
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture

# Kiến trúc bộ xử lý và một số khả năng ảo hóa
Get-CimInstance Win32_Processor |
  Select-Object Name, AddressWidth, DataWidth, VirtualizationFirmwareEnabled, SecondLevelAddressTranslationExtensions

# Thông tin WSL nếu đã cài
wsl --status
wsl --list --verbose
```

`OsArchitecture` mô tả kiến trúc hệ điều hành Windows; `DataWidth` thể hiện độ rộng dữ liệu của CPU. `VirtualizationFirmwareEnabled` và `SecondLevelAddressTranslationExtensions` giúp kiểm tra một số điều kiện ảo hóa trên máy. Giá trị có thể không được firmware hoặc nền tảng báo cáo đầy đủ, vì vậy hãy đối chiếu thêm với thiết lập UEFI/BIOS và yêu cầu của hypervisor đang dùng.

Trên macOS, dùng Terminal:

```bash
# Phiên bản macOS và kiến trúc phần cứng
sw_vers
uname -srm

# Thông tin phần cứng và chip
system_profiler SPHardwareDataType
```

macOS dùng kernel XNU. Docker Engine dành cho Linux không thể tạo Linux container trực tiếp trên kernel XNU; các giải pháp như Docker Desktop hoặc một môi trường Linux VM cung cấp kernel Linux để chạy Linux container. Khi kiểm tra container trên macOS, cần phân biệt thông tin máy Mac với thông tin máy ảo Linux đang chạy engine.

## 3. Xác định kiến trúc CPU và khả năng tương thích image

Kiến trúc CPU quyết định tập lệnh mà binary có thể thực thi. Các kiến trúc phổ biến trong môi trường container gồm:

| Giá trị thường gặp | Tên kiến trúc phổ biến | Ví dụ nền tảng |
| --- | --- | --- |
| `x86_64` hoặc `amd64` | x86-64 | Intel/AMD 64-bit server và PC |
| `aarch64` hoặc `arm64` | ARM 64-bit | Máy chủ ARM64, Apple Silicon và nhiều thiết bị ARM hiện đại |
| `arm/v7` | ARM 32-bit, phiên bản ARMv7 | Một số thiết bị nhúng và thiết bị ARM cũ |
| `ppc64le` | IBM POWER 64-bit little-endian | Một số máy chủ POWER |
| `s390x` | IBM Z 64-bit | Máy chủ mainframe IBM Z |

Tên hiển thị có thể khác nhau giữa kernel, công cụ build và metadata image. Ví dụ, Linux thường báo `x86_64`, trong khi Docker dùng tên nền tảng `amd64`; Linux có thể báo `aarch64`, còn Docker dùng `arm64`. Khi so sánh, cần quy đổi về cùng hệ quy chiếu.

Trên Linux, kiểm tra CPU bằng:

```bash
uname -m
lscpu

# Một số thông tin CPU rút gọn
grep -m1 -E '^(model name|Hardware|CPU architecture)' /proc/cpuinfo
```

Trên Windows, trường `OsArchitecture` và `Win32_Processor` trong ví dụ trước giúp xác định kiến trúc. Trên macOS, `uname -m` thường trả về `arm64` trên Apple Silicon và `x86_64` trên máy Mac Intel. Nếu một tiến trình terminal chạy qua lớp tương thích, kiến trúc mà tiến trình nhìn thấy có thể khác kiến trúc phần cứng; hãy kiểm tra cả thông tin phần cứng và môi trường thực thi khi cần.

### Image đơn kiến trúc và image đa kiến trúc

Một image có thể chỉ chứa binary cho một kiến trúc hoặc được phát hành dưới dạng manifest list/image index chứa nhiều biến thể. Khi client pull image đa kiến trúc, engine thường chọn biến thể phù hợp với nền tảng của môi trường thực thi.

Ví dụ, một tag có thể cung cấp đồng thời `linux/amd64` và `linux/arm64`. Máy chủ AMD64 nhận biến thể AMD64; máy chủ ARM64 nhận biến thể ARM64. Điều này cho phép dùng chung tên image trong nhiều môi trường, miễn là nhà phát hành đã cung cấp biến thể tương ứng.

Kiểm tra kiến trúc server mà Docker Engine báo cáo:

```bash
docker info --format '{{.OSType}} / {{.Architecture}}'
docker version
```

Kiểm tra metadata của một image đã tải:

```bash
docker image inspect nginx:alpine \
  --format '{{.Os}}/{{.Architecture}}'
```

Nếu cần xem các nền tảng mà image index cung cấp, có thể dùng Buildx:

```bash
docker buildx imagetools inspect nginx:alpine
```

Kết quả cần được đối chiếu với kiến trúc của Docker Engine server. Trong môi trường Desktop, kiến trúc host và kiến trúc VM engine có thể không giống nhau nếu có lớp giả lập hoặc cấu hình đặc biệt.

## 4. Hiểu khác biệt giữa kiến trúc host, engine và image

Khi làm việc qua Docker CLI, lệnh được gửi tới Docker daemon hoặc engine endpoint. CLI có thể chạy trên một kiến trúc, trong khi engine chạy trên một máy khác. Image lại có thể chứa biến thể cho một kiến trúc thứ ba. Vì thế, không nên mặc định kiến trúc của terminal hiện tại chính là kiến trúc thực thi container.

Ví dụ:

```text
Máy phát triển Apple Silicon (arm64)
          |
          | Docker CLI
          v
Docker Engine trong Linux VM (arm64)
          |
          | Chọn image platform linux/arm64
          v
Tiến trình container ARM64
```

Một ví dụ khác là máy phát triển x86-64 kết nối tới engine ARM64 từ xa. Trong trường hợp đó, lệnh `docker info` phản ánh kiến trúc server; image được chạy phải phù hợp với server, không phải nhất thiết phù hợp với máy đang gõ lệnh.

Để biết CLI đang gửi yêu cầu đến engine nào, dùng:

```bash
docker context ls
docker context show
docker info
```

Hãy kiểm tra đúng context trước khi kết luận môi trường không hỗ trợ image. Với một endpoint từ xa, quyền truy cập và kiến trúc của máy chủ từ xa mới là yếu tố quyết định việc thực thi container.

## 5. Điều kiện kernel để chạy Linux container

Linux container dựa vào các tính năng của kernel. Những cơ chế quan trọng gồm:

- **Namespaces:** tạo phạm vi nhìn thấy riêng cho PID, network, mount, UTS, IPC, user và cgroup namespaces.
- **Cgroups:** theo dõi và giới hạn CPU, bộ nhớ, số tiến trình và I/O theo khả năng kernel.
- **Filesystem và mount:** cung cấp root filesystem, bind mount, volume và các lớp image; overlay filesystem thường được dùng làm storage driver.
- **Network:** hỗ trợ network namespace, virtual Ethernet, bridge, routing và packet filtering.
- **Security:** hỗ trợ các cơ chế như seccomp, Linux capabilities, user namespaces, LSM (AppArmor/SELinux) và những chính sách liên quan.

Trên phần lớn bản phân phối Linux hiện đại, các tính năng cốt lõi này thường có sẵn trong kernel hoặc được cấu hình bởi nhà phân phối. Tuy nhiên, kernel tùy biến, môi trường nhúng, container lồng nhau hoặc hệ thống bị giới hạn quyền có thể thiếu một tính năng cần thiết.

### Kiểm tra cgroups

Linux hiện đại có thể dùng cgroups v1 hoặc v2. Kiểm tra loại cgroup đang được mount:

```bash
stat -fc %T /sys/fs/cgroup
cat /proc/cgroups
findmnt -R /sys/fs/cgroup
```

Nếu `stat` trả về `cgroup2fs`, hệ thống đang dùng unified hierarchy của cgroups v2 tại đường dẫn đó. Nếu thấy nhiều mount controller theo kiểu cũ, hệ thống có thể dùng cgroups v1 hoặc chế độ hybrid. `cat /proc/cgroups` cho biết các controller được kernel hỗ trợ và trạng thái hierarchy, nhưng không thay thế việc kiểm tra cấu hình runtime.

Docker và containerd phiên bản hiện đại hỗ trợ cgroups v2, nhưng cần kiểm tra phiên bản engine, systemd, kernel và cấu hình runtime trong bản phân phối cụ thể. Không nên giả định mọi controller đều được bật hoặc được delegate cho user khi chạy rootless.

### Kiểm tra filesystem và kernel config

OverlayFS là một lựa chọn phổ biến để ghép các lớp image. Kiểm tra kernel có nhận diện filesystem overlay hay không:

```bash
grep -w overlay /proc/filesystems
```

Trên một số bản phân phối, cấu hình kernel có thể đọc tại `/boot/config-$(uname -r)` hoặc `/proc/config.gz` nếu được bật. Ví dụ:

```bash
grep -E 'CONFIG_(NAMESPACES|CGROUPS|OVERLAY_FS|SECCOMP|USER_NS)=' \
  "/boot/config-$(uname -r)" 2>/dev/null
```

Không tìm thấy file cấu hình không có nghĩa kernel chắc chắn thiếu tính năng; một số bản phân phối không cài hoặc không công bố file này. Cần kiểm tra tài liệu kernel và cấu hình của nhà phân phối khi có nghi vấn.

### Quyền và môi trường thực thi

Ngay cả khi kernel hỗ trợ container, runtime vẫn cần quyền phù hợp để thiết lập namespace, mount và cgroups. Chạy rootful thường cần quyền quản trị trên máy chủ. Chạy rootless cần cấu hình user namespace và các thành phần hỗ trợ như subordinate UID/GID, cgroup delegation, mạng user-space và storage phù hợp.

Một container chạy bên trong một container khác (Docker-in-Docker hoặc container lồng nhau) còn phụ thuộc vào quyền được cấp cho lớp bên ngoài. Việc bật `privileged` có thể làm thay đổi đáng kể ranh giới bảo mật; chỉ sử dụng khi kiến trúc và chính sách của môi trường cho phép.

## 6. Phân biệt Linux container và Windows container

Container dùng chung kernel của môi trường thực thi. Vì vậy, Linux container cần kernel Linux; Windows container cần kernel Windows tương thích. Việc image chứa file hệ thống của một hệ điều hành không tự tạo ra kernel của hệ điều hành đó.

| Môi trường máy chủ | Linux container | Windows container |
| --- | --- | --- |
| Linux | Chạy trực tiếp trên kernel Linux nếu engine và kernel đáp ứng yêu cầu | Không chạy trực tiếp như Windows container; cần một máy ảo Windows riêng nếu nền tảng hỗ trợ |
| Windows | Chạy qua môi trường Linux như WSL 2 hoặc Linux VM | Có thể chạy bằng Windows container runtime với image và host tương thích |
| macOS | Chạy qua Linux VM do Docker Desktop hoặc công cụ tương tự cung cấp | Không chạy trực tiếp trên kernel macOS; cần host Windows riêng hoặc môi trường Windows được hỗ trợ |

### Windows containers: process isolation và Hyper-V isolation

Windows container có thể sử dụng process isolation, trong đó các container chia sẻ kernel Windows của host, hoặc Hyper-V isolation, trong đó mỗi container được đặt trong một môi trường kernel ảo hóa riêng. Lựa chọn phụ thuộc phiên bản Windows, edition, cấu hình host và yêu cầu tương thích image.

Windows container image thường có yêu cầu tương thích phiên bản host rõ ràng hơn Linux container. Cần đối chiếu phiên bản Windows Server/Windows client, build number, base image và chế độ isolation được hỗ trợ. Không nên kéo một Windows image bất kỳ rồi giả định nó chạy được trên mọi Windows host.

### Linux containers trên Windows và macOS

Docker Desktop trên Windows có thể dùng WSL 2 hoặc Hyper-V tùy cấu hình và phiên bản. Trên macOS, Docker Desktop cung cấp một Linux VM để chạy Docker Engine. Những công cụ khác như Colima cũng có thể tạo môi trường Linux VM cho container.

Trong các trường hợp này, lệnh Docker CLI được thực thi trên máy host nhưng daemon và kernel thực thi Linux container nằm trong VM. Do đó, `uname -a` trên terminal macOS hoặc PowerShell không nhất thiết mô tả kernel mà container đang sử dụng. Có thể kiểm tra server bằng `docker info`, hoặc kiểm tra kernel ngay trong container:

```bash
docker run --rm alpine:latest uname -a
```

Lệnh trên chạy `uname` bên trong container. Kết quả thể hiện kernel mà tiến trình container nhìn thấy, thường là kernel Linux của host Linux hoặc Linux VM.

## 7. Vai trò của ảo hóa phần cứng

Container Linux chạy trực tiếp trên Linux host không bắt buộc phải có hypervisor hay bật VT-x/AMD-V chỉ để tạo namespaces và cgroups. Kernel Linux đã cung cấp cơ chế cô lập ở mức tiến trình.

Ảo hóa phần cứng trở nên cần thiết khi nền tảng phải chạy một máy ảo Linux để cung cấp kernel cho container, chẳng hạn Docker Desktop trên macOS hoặc backend WSL 2/Hyper-V trong nhiều cấu hình Windows. Khi đó, CPU và firmware cần hỗ trợ các tính năng ảo hóa mà hypervisor yêu cầu.

Trên Linux, có thể xem thông tin ảo hóa mà CPU công bố bằng:

```bash
lscpu | grep -i virtualization
```

Trên Windows, kiểm tra `VirtualizationFirmwareEnabled` và `SecondLevelAddressTranslationExtensions` qua `Win32_Processor`, hoặc xem phần yêu cầu Hyper-V trong `systeminfo`. Nếu firmware tắt ảo hóa, cần bật tính năng tương ứng trong UEFI/BIOS theo hướng dẫn của nhà sản xuất. Một số môi trường cloud lồng nhau còn cần nhà cung cấp bật nested virtualization.

Ảo hóa được bật không tự động bảo đảm Docker Desktop hoặc VM có thể chạy. Cần kiểm tra hypervisor, tính năng Windows, WSL 2, quyền quản trị, tài nguyên và chính sách bảo mật của máy.

## 8. Kiểm tra tài nguyên và điều kiện vận hành

Khả năng khởi chạy container còn phụ thuộc tài nguyên có thể cấp cho engine. Trước khi build hoặc chạy workload, hãy kiểm tra:

- **CPU:** số core/luồng, kiến trúc và mức tải hiện tại. Image phải có biến thể tương thích với CPU thực thi.
- **RAM:** dung lượng vật lý và giới hạn mà VM hoặc engine được phép sử dụng. Docker Desktop có thể được cấu hình giới hạn bộ nhớ thấp hơn RAM vật lý của máy.
- **Disk:** dung lượng còn trống cho image layers, build cache, writable layer, volumes và log. Hết dung lượng có thể làm pull, build hoặc chạy container thất bại.
- **Network:** khả năng truy cập registry, DNS, proxy, route và cổng cần công bố. Chính sách mạng doanh nghiệp có thể chặn một số kết nối.
- **Quyền:** quyền truy cập daemon socket, quyền quản trị, chính sách endpoint security và khả năng tạo VM nếu cần.
- **Thời gian và đồng bộ:** đồng hồ hệ thống sai lệch có thể gây lỗi xác minh chứng thư hoặc xác thực tới registry.

Trên Linux, có thể dùng:

```bash
nproc
free -h
df -h
```

Trên Windows, dùng Task Manager, Resource Monitor hoặc PowerShell để kiểm tra CPU, RAM và dung lượng volume. Với Docker Desktop, xem phần Resources để biết giới hạn CPU, memory, swap và disk image được cấp cho Linux VM. Thông số hiển thị trên máy host và thông số engine có thể khác nhau.

## 9. Quy trình preflight trước khi chạy container

Một quy trình kiểm tra ngắn giúp phát hiện sớm sai lệch giữa host, engine và image.

### Bước 1: Xác định host

Ghi nhận hệ điều hành, phiên bản, kernel và kiến trúc CPU. Với máy macOS hoặc Windows chạy Linux container, xác định thêm Linux VM/backend đang sử dụng.

### Bước 2: Xác định engine endpoint

```bash
docker context ls
docker context show
docker version
docker info
```

Xác nhận Docker CLI kết nối được tới đúng daemon, server đã sẵn sàng và thông tin `OSType`, `Architecture`, kernel version phản ánh môi trường thực thi dự kiến. Nếu dùng Podman hoặc containerd trực tiếp, kiểm tra trạng thái service và thông tin tương ứng của runtime đó.

### Bước 3: Kiểm tra image platform

```bash
docker buildx imagetools inspect nginx:alpine
```

Đối chiếu danh sách platform với kiến trúc engine. Nếu image không có biến thể tương thích, chọn image khác, build image cho kiến trúc cần thiết hoặc cân nhắc giả lập nếu nền tảng hỗ trợ.

### Bước 4: Chạy một container thử nghiệm

```bash
docker run --rm hello-world
```

Lệnh này xác nhận engine có thể tải image thử nghiệm và khởi chạy container đơn giản. Nó chưa kiểm tra đầy đủ mọi tính năng mạng, volume, GPU, cgroups hoặc chính sách bảo mật của ứng dụng thực tế.

Có thể kiểm tra thêm thông tin kernel bên trong container:

```bash
docker run --rm alpine:latest sh -c 'uname -srm; cat /etc/os-release'
```

So sánh thông tin kernel trong container với server engine và thông tin hệ điều hành của host. Trên môi trường dùng VM, kết quả kernel thường thuộc Linux VM.

### Bước 5: Kiểm tra yêu cầu của workload

Thử mount volume, truy cập mạng, công bố cổng, giới hạn CPU/RAM và cơ chế bảo mật mà ứng dụng sẽ sử dụng. Một container `hello-world` chạy thành công chỉ chứng minh đường chạy cơ bản hoạt động; workload thật có thể cần thêm tính năng kernel hoặc quyền cụ thể.

## 10. Image khác kiến trúc và giả lập CPU

Nếu image không cung cấp biến thể cho kiến trúc của engine, runtime có thể từ chối chạy với lỗi không tương thích nền tảng. Trong một số môi trường, có thể dùng giả lập user-mode như QEMU thông qua `binfmt_misc` để chạy binary của kiến trúc khác.

Ví dụ, máy chủ ARM64 có thể thử chạy image `linux/amd64` nếu engine và môi trường đã cấu hình hỗ trợ giả lập:

```bash
docker run --rm --platform linux/amd64 alpine:latest uname -m
```

Tham số `--platform` yêu cầu engine chọn biến thể image cho nền tảng chỉ định. Nó không tự cài đặt QEMU hay bảo đảm giả lập đã được bật. Nếu thiếu handler tương ứng, lệnh có thể thất bại hoặc phát sinh lỗi thực thi.

Giả lập hữu ích cho phát triển và kiểm thử tương thích, nhưng có thể chậm hơn chạy native và không phù hợp với mọi workload. Một số chương trình phụ thuộc kernel feature, syscall, instruction đặc thù hoặc hiệu năng cao có thể hoạt động khác khi giả lập. Đối với triển khai production, nên ưu tiên image native hoặc kiểm thử kỹ môi trường giả lập.

### Build image đa kiến trúc

Docker Buildx có thể tạo image cho nhiều nền tảng, thường bằng cách build trên builder hỗ trợ cross-compilation hoặc QEMU. Ví dụ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/service:1.0 \
  --push .
```

Lệnh này minh họa việc build và push image index có nhiều biến thể. Registry và builder phải được cấu hình phù hợp; Dockerfile và dependency của ứng dụng cũng phải hỗ trợ các kiến trúc được chọn. Với ứng dụng biên dịch, cần dùng toolchain/cross-compiler đúng mục tiêu và tránh sao chép binary đã build cho host vào mọi image variant.

## 11. Bảng quyết định nhanh

| Tình huống | Đánh giá | Hướng xử lý |
| --- | --- | --- |
| Linux host 64-bit, kernel và engine hiện đại | Thường phù hợp để chạy Linux container native | Kiểm tra tính năng kernel, engine, quyền và platform image |
| macOS Apple Silicon | Không có Linux kernel native cho container | Dùng Linux VM/backend tương thích; ưu tiên image `linux/arm64` |
| Windows cần chạy Linux container | Cần Linux environment như WSL 2 hoặc Linux VM | Kiểm tra backend, virtualization và kiến trúc server engine |
| Windows cần chạy Windows container | Cần Windows container runtime và image tương thích host | Kiểm tra Windows build, edition, base image và isolation mode |
| Host ARM64 nhưng image chỉ có AMD64 | Không tương thích native | Tìm image ARM64, build đa kiến trúc hoặc thử giả lập có kiểm soát |
| Engine từ xa có kiến trúc khác máy client | Kiến trúc client không quyết định kiến trúc container | Kiểm tra `docker info` và platform của server endpoint |
| Container đơn giản chạy được nhưng ứng dụng lỗi | Môi trường có thể thiếu tính năng hoặc quyền riêng của workload | Kiểm tra mount, network, cgroups, capabilities, seccomp và log ứng dụng |

## 12. Những ngộ nhận thường gặp

**“Image Ubuntu thì container chạy kernel Ubuntu.”** Image cung cấp user space và filesystem. Tiến trình dùng kernel của host Linux hoặc Linux VM đang cung cấp môi trường thực thi.

**“Máy Mac có CPU ARM64 nên có thể chạy mọi image ARM64.”** CPU tương thích là điều kiện cần. Engine vẫn cần một kernel và runtime phù hợp; image còn phải có đúng OS/architecture variant.

**“Docker CLI chạy trên máy nào thì container chạy theo kiến trúc máy đó.”** CLI có thể kết nối tới daemon từ xa. Kiến trúc của engine server mới quyết định môi trường thực thi.

**“Chạy container luôn cần bật VT-x hoặc AMD-V.”** Linux container trên Linux host dùng cơ chế kernel và không cần hypervisor chỉ để cô lập tiến trình. Ảo hóa phần cứng cần thiết khi phải chạy Linux VM hoặc VM backend.

**“Chạy được hello-world nghĩa là mọi container đều chạy được.”** Lệnh thử nghiệm xác nhận luồng chạy cơ bản. Workload thực tế còn có thể yêu cầu kiến trúc, kernel feature, storage, network, quyền hoặc thiết bị đặc biệt.

**“Tham số `--platform` chuyển đổi binary sang kiến trúc khác.”** Tham số này chọn biến thể image. Việc thực thi binary khác kiến trúc cần image tương ứng hoặc cơ chế giả lập được cấu hình.

## Kết luận

Trước khi chạy container, hãy xác định hệ điều hành, kernel và kiến trúc CPU của đúng môi trường thực thi. Sau đó kiểm tra engine endpoint, platform image, các tính năng kernel, quyền và tài nguyên. Linux container cần môi trường kernel Linux; Windows container cần kernel Windows tương thích; trên macOS và nhiều cấu hình Windows, Linux container chạy bên trong Linux VM.

Phân biệt kiến trúc host, kiến trúc engine và kiến trúc image giúp tránh lỗi không tương thích, chọn đúng image đa kiến trúc và quyết định khi nào cần giả lập. Một quy trình preflight gồm kiểm tra host, kiểm tra daemon, đối chiếu platform và chạy container thử nghiệm tạo nền tảng đáng tin cậy cho các bước cài đặt và vận hành container engine tiếp theo.
