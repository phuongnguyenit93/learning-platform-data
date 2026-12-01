# Chuẩn bị điều kiện hệ điều hành, ảo hóa và tài nguyên

## 1. Chuẩn bị đúng môi trường trước khi cài Docker

Docker cho phép đóng gói ứng dụng cùng những thành phần cần thiết vào **image**, sau đó chạy image dưới dạng **container**. Tuy nhiên, khả năng tạo và chạy container phụ thuộc vào hệ điều hành, kernel, kiến trúc CPU, cơ chế ảo hóa (nếu có), tài nguyên máy và đường kết nối tới registry. Việc chuẩn bị những điều kiện này giúp tránh tình huống cài Docker thành công nhưng container không khởi chạy được, build quá chậm hoặc không tải được image.

Trong chương **Cài đặt và kết nối** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này tập trung vào các quyết định và phép kiểm tra **trước khi cài đặt**. Đây là cơ sở để tiếp tục học Docker Engine, image, Dockerfile/BuildKit, Docker Compose, networking, volume, kiểm soát tài nguyên, bảo mật chuỗi cung ứng và xử lý sự cố khi triển khai.

Sau bài học, người học có thể:

- Chọn cách chạy Docker phù hợp với Linux, Windows, macOS, máy ảo và máy chủ CI/CD.
- Phân biệt yêu cầu Linux kernel của container với yêu cầu ảo hóa để chạy Linux VM.
- Kiểm tra CPU architecture, phiên bản hệ điều hành, RAM, CPU, ổ đĩa, filesystem và mạng.
- Lập bảng điều kiện trước khi cài Docker Engine hoặc Docker Desktop và phân tích nguyên nhân khi một điều kiện chưa đạt.
- Đề xuất mức tài nguyên phù hợp với một bài thực hành cá nhân hoặc môi trường nhiều dịch vụ.

> **Phạm vi:** Bài này trình bày kiểm tra điều kiện đầu vào và cách chọn môi trường. Lệnh cài đặt cụ thể, phiên bản hệ điều hành được hỗ trợ và chính sách cấp phép có thể thay đổi theo thời điểm; trước khi cài thật, cần đối chiếu tài liệu chính thức của Docker cho **sản phẩm, phiên bản hệ điều hành và kiến trúc CPU** đang sử dụng.

## 2. Chọn mô hình chạy Docker trước khi kiểm tra cấu hình

Không có một cách cài giống hệt nhau cho mọi nền tảng. Hãy xác định trước **đâu là máy chạy daemon** và **đâu là máy chạy Docker CLI**.

| Môi trường | Mô hình phổ biến | Kernel chạy Linux container | Chuẩn bị trọng tâm |
| --- | --- | --- | --- |
| Máy chủ hoặc laptop Linux | Cài **Docker Engine** trực tiếp | Kernel Linux của máy chủ | Bản phân phối/phiên bản hỗ trợ, CPU architecture, kernel, cgroups, storage, quyền hệ thống |
| Windows 10/11 phù hợp | **Docker Desktop** với backend WSL 2 hoặc cơ chế ảo hóa được hỗ trợ | Kernel Linux trong môi trường WSL 2/VM | Windows/WSL được hỗ trợ, virtualization, RAM/đĩa cho môi trường Linux |
| macOS trên Intel hoặc Apple silicon | **Docker Desktop** hoặc giải pháp VM/container phù hợp | Kernel Linux trong máy ảo do công cụ quản lý | macOS được hỗ trợ, kiến trúc Intel/ARM64, RAM/đĩa cho VM |
| Linux guest chạy trong máy ảo | Cài **Docker Engine** trong guest | Kernel Linux của guest | Quyền quản trị guest, kernel/cgroups, dung lượng ổ đĩa ảo, network guest |
| Máy CI hoặc máy phát triển điều khiển host từ xa | CLI/Compose/SDK kết nối Docker Engine ở host khác | Kernel của Docker host đích | Kết nối SSH/TLS, tài khoản có quyền, version/API, chính sách bảo mật |
| Windows chạy **Windows containers** | Công cụ và runtime hỗ trợ Windows containers | Kernel Windows tương thích với image | Phiên bản Windows host/image, chế độ cách ly, tính năng container của Windows |

**Điểm cần nắm:** Linux container dựa trên các cơ chế của **Linux kernel** như namespaces, cgroups và filesystem. Trên Linux, Docker Engine thường chạy trực tiếp mà không cần tạo VM. Trên Windows/macOS, muốn chạy Linux container thì cần một môi trường Linux do WSL 2 hoặc một công nghệ máy ảo cung cấp. Docker Desktop tổ chức phần lớn việc này và đưa ra CLI, daemon cùng giao diện quản lý.

```mermaid
flowchart TB
    subgraph LinuxHost["Linux host"]
        LCLI["Docker CLI"] --> LEngine["Docker Engine"]
        LEngine --> LKernel["Linux kernel"]
        LKernel --> LC["Linux containers"]
    end
    subgraph DesktopHost["Windows / macOS host"]
        DCLI["Docker CLI / Desktop"] --> VM["WSL 2 hoặc Linux VM"]
        VM --> DEngine["Docker Engine"]
        DEngine --> DKernel["Linux kernel trong môi trường Linux"]
        DKernel --> DC["Linux containers"]
    end
```

Với **Windows containers**, mô hình sử dụng Windows kernel và quy tắc tương thích image/host riêng; không thể coi image Linux và image Windows là hai lựa chọn chạy hoán đổi trên cùng một kernel. Tính năng hỗ trợ Windows containers cũng phụ thuộc phiên bản Windows, sản phẩm Docker và cấu hình tổ chức.

### 2.1. Một câu hỏi chọn mô hình thực tế

Giả sử bạn dùng Windows để viết ứng dụng Java, cần thử Dockerfile và Compose cho dịch vụ chạy trên Linux production. Lựa chọn thường phù hợp là Docker Desktop với WSL 2 backend được hỗ trợ. Bạn có thể phát triển bằng công cụ Windows nhưng image/container chạy trong Linux environment.

Nếu dùng máy chủ Ubuntu/Debian/RHEL-family để triển khai ứng dụng Linux, cách phổ biến là cài Docker Engine trên chính host đó. Docker Desktop không phải yêu cầu chung cho máy chủ Linux, và desktop GUI không giúp thay thế việc chuẩn bị quyền, mạng và ổ đĩa cho daemon.

## 3. Điều kiện hệ điều hành, CPU và kernel

### 3.1. Kiến trúc CPU và image

Xác định kiến trúc CPU của máy trước khi lựa chọn gói cài đặt hoặc image:

- `x86_64` / `amd64`: phổ biến trên PC, laptop Intel/AMD và nhiều máy chủ.
- `aarch64` / `arm64`: phổ biến trên Apple silicon, máy ARM và một số cloud instance.
- Các kiến trúc khác chỉ sử dụng được nếu **sản phẩm Docker và image** thực sự hỗ trợ.

Trên Linux hoặc macOS:

```bash
uname -s
uname -m
```

Trên PowerShell của Windows:

```powershell
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Get-CimInstance Win32_Processor | Select-Object Name, AddressWidth
```

Kiến trúc host và kiến trúc image liên quan nhưng không hoàn toàn đồng nhất. Docker hỗ trợ image đa nền tảng (manifest list/image index), cho phép client chọn biến thể thích hợp với host. Một image chỉ có `linux/amd64` có thể không chạy trực tiếp trên host `linux/arm64`. Một số môi trường có thể dùng giả lập kiến trúc hoặc multi-platform build, nhưng cách này có chi phí hiệu năng và không phải phép thay thế cho việc xác nhận platform tương thích.

Ví dụ: khi chạy image Java trên Apple silicon, ưu tiên image có biến thể `linux/arm64` nếu dịch vụ và dependency hỗ trợ. Không nên mặc định mọi image từ registry đều có bản ARM64.

### 3.2. Linux: bản phân phối và khả năng kernel

Để cài Docker Engine trực tiếp, trước tiên xác định:

1. **Bản phân phối và phiên bản**: chọn gói cài đặt theo danh sách distro/release được Docker hỗ trợ, thay vì ghép repository của bản phân phối khác.
2. **Kernel Linux**: hỗ trợ các cơ chế container mà Docker/runtime sử dụng, đặc biệt namespaces và cgroups.
3. **Filesystem/storage driver**: nơi chứa dữ liệu của daemon phù hợp với driver và cấu hình Docker.
4. **Dịch vụ khởi động/quyền quản trị**: khả năng cài gói, tạo socket, chạy dịch vụ Docker và cấu hình nhóm/quyền.
5. **Chính sách hệ thống**: SELinux/AppArmor, firewall, endpoint security, proxy hoặc hạn chế máy chủ do tổ chức quản lý.

Các lệnh quan sát cơ bản:

```bash
cat /etc/os-release
uname -r
uname -m

# Kiểm tra mount của cgroup; nhiều hệ Linux hiện đại dùng cgroup v2.
stat -fc %T /sys/fs/cgroup

# Kernel có khai báo filesystem cần quan tâm hay không.
grep -E '(^nodev[[:space:]]+)?(overlay|cgroup|cgroup2)$' /proc/filesystems
```

Kết quả `cgroup2fs` từ lệnh `stat` thường cho biết đường dẫn cgroup đang dùng cgroup v2; nó **không tự khẳng định Docker đã cài đúng**. Việc có `overlay` trong `/proc/filesystems` cũng chưa bảo đảm thư mục dữ liệu Docker đang đặt trên backing filesystem hợp lệ cho storage driver đã chọn. Sau khi cài, cần kiểm tra driver thực tế bằng `docker info`.

Không nên coi một con số kernel version cố định là điều kiện đủ cho mọi hệ. Kernel do bản phân phối cung cấp có thể backport tính năng, và yêu cầu chính thức phụ thuộc từng phiên bản Docker Engine.

### 3.3. Windows: phiên bản, WSL 2 và chế độ container

Với Docker Desktop trên Windows chạy Linux containers, hãy xác minh Windows thuộc phiên bản/edition được hỗ trợ, hệ thống có WSL 2 hoặc backend được Docker Desktop hỗ trợ, cùng các tính năng ảo hóa cần thiết. Một số môi trường doanh nghiệp có chính sách quản trị, VDI hoặc cơ chế bảo vệ làm thay đổi khả năng bật những tính năng này.

Kiểm tra trong PowerShell:

```powershell
# Phiên bản Windows và kiến trúc OS.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, OSArchitecture

# Trạng thái WSL; lệnh có thể báo chưa cài WSL.
wsl --status

# Phiên bản WSL CLI/WSL package nếu môi trường hỗ trợ lệnh này.
wsl --version

# Các bản phân phối và chế độ WSL của từng bản phân phối.
wsl --list --verbose
```

Nếu WSL chưa có, không kết luận máy thiếu khả năng chạy Docker; cần xem xét điều kiện hệ điều hành, bật những thành phần phù hợp và quyền quản trị trước khi quyết định cách cài. Nếu `wsl --list --verbose` hiển thị một distro ở VERSION 1, cần phân biệt với yêu cầu backend WSL 2. Docker Desktop có thể quản lý môi trường Linux nội bộ riêng; việc không thấy một distro người dùng trong danh sách không có nghĩa Docker Engine đã lỗi.

Với **Windows containers**, cần kiểm tra thêm tính tương thích giữa Windows host, image và chế độ isolation (process/Hyper-V), thay vì chỉ nhìn trạng thái WSL 2. Hai mô hình phục vụ nhu cầu khác nhau.

### 3.4. macOS: phiên bản hệ điều hành và Apple silicon

Docker Desktop trên macOS sử dụng một môi trường Linux ảo để chạy Linux containers. Kiểm tra các yếu tố:

- macOS nằm trong dải phiên bản được sản phẩm đang cài hỗ trợ.
- Chọn bản Docker Desktop phù hợp **Intel** hoặc **Apple silicon**.
- Dung lượng RAM, đĩa và chính sách bảo mật/MDM cho phép chạy môi trường ảo.
- Image, binary và công cụ build có biến thể tương thích với `amd64` hoặc `arm64`.

Các lệnh đọc thông tin hệ thống:

```bash
sw_vers
uname -m
sysctl -n hw.ncpu
sysctl -n hw.memsize
df -h /
```

`hw.memsize` là dung lượng RAM tính theo byte. Con số này là RAM vật lý, không phải lượng RAM thực tế còn có thể cấp cho Docker Desktop khi nhiều ứng dụng khác đang mở.

## 4. Kiểm tra khả năng ảo hóa: khi nào thật sự cần?

**Containerization** và **hardware virtualization** giải quyết hai nhu cầu khác nhau.

- Container Linux dùng chung kernel của Linux host/guest để chạy tiến trình cô lập. Chạy Docker Engine trực tiếp trên Linux host không bắt buộc phải bật Intel VT-x/AMD-V chỉ để chạy Linux container.
- Một Linux VM cần hypervisor, tài nguyên ảo và khả năng ảo hóa phù hợp của host. Trên Windows/macOS, Docker Desktop sử dụng lớp môi trường Linux như vậy.
- Nếu Docker Engine cài **bên trong Linux VM**, nó dùng kernel của guest. **Nested virtualization thường không cần** để chạy Docker container trong guest; nested virtualization chỉ liên quan khi bạn còn muốn khởi chạy hypervisor hoặc một VM khác bên trong guest.

### 4.1. BIOS/UEFI và hypervisor trên Windows

Với Windows, các dấu hiệu cần kiểm tra gồm khả năng ảo hóa CPU, trạng thái bật virtualization trong firmware và những thành phần hệ điều hành liên quan đến WSL 2/Hyper-V. Các lệnh quan sát:

```powershell
# Một số thông số CPU và firmware được Windows cung cấp.
Get-CimInstance Win32_Processor |
  Select-Object Name, VMMonitorModeExtensions, VirtualizationFirmwareEnabled

# Systeminfo có thể hiện thông tin yêu cầu Hyper-V,
# hoặc báo đã phát hiện một hypervisor đang chạy.
systeminfo
```

Thông tin từ `systeminfo` và CIM cần được đọc theo ngữ cảnh; khi hypervisor đã chạy, một số thuộc tính không hiển thị giống khi chưa bật. Nếu firmware virtualization đang tắt, việc bật thường phải thao tác trong BIOS/UEFI hoặc theo quy trình quản lý thiết bị của tổ chức. Một máy ảo/VDI có thể không cho phép thay đổi firmware trực tiếp.

### 4.2. Trên macOS và Linux VM

Trên Apple silicon, cơ chế ảo hóa không dựa vào tên cờ Intel VT-x/AMD-V. Không dùng phép kiểm tra `vmx`/`svm` của CPU Intel/AMD để kết luận một máy Mac ARM không hỗ trợ Docker Desktop.

Trên Linux x86, `lscpu` hoặc cờ `vmx`/`svm` trong `/proc/cpuinfo` có thể giúp đánh giá khả năng dựng VM, nhưng không phải kiểm tra bắt buộc cho Docker Engine cài trực tiếp:

```bash
lscpu

# Cờ ảo hóa CPU là tín hiệu tham khảo trên x86,
# không phải điều kiện đủ cho mọi hypervisor.
grep -m 1 -E 'vmx|svm' /proc/cpuinfo
```

Nếu Docker chạy trên cloud VM, ưu tiên kiểm tra hỗ trợ kernel, cgroups, filesystem và giới hạn tài nguyên của **guest**. Chỉ yêu cầu nhà cung cấp bật nested virtualization nếu thiết kế thực sự cần tạo VM bên trong VM.

## 5. Ước lượng CPU, RAM và dung lượng lưu trữ

Docker container thường nhẹ hơn VM có guest OS riêng, nhưng không miễn phí tài nguyên. Một ứng dụng Java cần heap và native memory; database cần page cache và dữ liệu; BuildKit có thể chạy nhiều công đoạn đồng thời; Docker Desktop còn sử dụng tài nguyên cho Linux environment.

### 5.1. Mức tham khảo cho mục đích học và phát triển

Bảng dưới là **ví dụ lập ngân sách tài nguyên**, không phải yêu cầu cài đặt chính thức hay cam kết đủ cho mọi workload:

| Mục đích | CPU khả dụng cho Docker | RAM dự trù cho Docker/workload | Đĩa trống nên dự trù | Lưu ý |
| --- | --- | --- | --- | --- |
| Linux lab nhỏ: CLI, một web container | Khoảng 2 vCPU | Khoảng 2–4 GiB | Khoảng 10–20 GiB | Phù hợp thử nghiệm đơn giản; RAM/đĩa tăng theo image |
| Máy phát triển chạy Compose: API, DB, Redis | Khoảng 4 vCPU | Khoảng 6–8 GiB hoặc hơn | Khoảng 30–50 GiB | Chừa tài nguyên cho IDE, trình duyệt và OS; app Java/DB có thể cần nhiều hơn |
| Máy build/CI dùng BuildKit, nhiều image | Từ 4 vCPU tùy concurrency | Từ 8 GiB tùy build | Dự trù nhiều chục GiB cho layer/cache | Phụ thuộc số build song song, Dockerfile và kích thước artifact |

Trên Windows/macOS, Docker Desktop có **yêu cầu hệ thống chính thức riêng**, có thể cao hơn các con số tham khảo cho workload Linux. Không dùng bảng này để thay thế trang yêu cầu cài Docker Desktop theo hệ điều hành/phiên bản thực tế.

Cách ước lượng sát hơn cho một máy:

```text
RAM cần dự trù
  = RAM của các container chạy đồng thời
  + RAM của tác vụ build
  + overhead của Docker Engine / VM (nếu có)
  + phần dự phòng cho hệ điều hành và ứng dụng khác

Đĩa cần dự trù
  = image layers + build cache + writable layers
  + volumes / dữ liệu bền vững + container logs
  + phần tăng trưởng và dự phòng
```

Ví dụ, một API Java dự kiến dùng khoảng 1.5 GiB RAM, PostgreSQL khoảng 1 GiB và Redis khoảng 0.25 GiB, chưa kể hệ điều hành, cache, công cụ build hay overhead. Máy 4 GiB RAM tổng có thể dễ bị cạnh tranh bộ nhớ nếu đồng thời mở IDE và trình duyệt. Giới hạn `--memory` của container không tự làm xuất hiện thêm RAM vật lý.

### 5.2. Kiểm tra trên Linux

```bash
# Số CPU logic mà hệ điều hành nhìn thấy.
getconf _NPROCESSORS_ONLN

# RAM/swap hiện có và đang sử dụng.
free -h

# Dung lượng và inode ở filesystem chứa /var.
df -h /var
df -i /var

# Xem phân vùng và loại filesystem.
lsblk -f
```

Dữ liệu Docker Engine rootful thường được lưu dưới `/var/lib/docker` theo cấu hình mặc định, nhưng vị trí thực tế có thể khác do `data-root` hoặc Docker Desktop/Rootless. Trước khi cài Docker, đừng giả định `/var/lib/docker` đã tồn tại. Nếu tổ chức sử dụng một phân vùng riêng cho dữ liệu Docker, hãy kiểm tra dung lượng và inode trên phân vùng đó.

**Hai dạng đầy đĩa:** lỗi `no space left on device` có thể xuất hiện khi hết số byte lưu trữ hoặc hết **inode**. Vì vậy, chỉ nhìn `df -h` là chưa đủ; `df -i` cũng hữu ích, nhất là với hàng triệu file nhỏ trong build cache hoặc application data.

### 5.3. Kiểm tra trên Windows

```powershell
# Bộ nhớ vật lý tổng của host (byte).
Get-CimInstance Win32_ComputerSystem |
  Select-Object TotalPhysicalMemory

# Số nhân/luồng xử lý theo CPU.
Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors

# Ổ đĩa và dung lượng còn trống.
Get-PSDrive -PSProvider FileSystem |
  Select-Object Name, Used, Free
```

Với backend WSL 2, image/volume/cache của Docker có thể nằm trong đĩa ảo của môi trường Linux. Dung lượng còn trống của ổ đĩa Windows chứa đĩa ảo vẫn là giới hạn vật lý, dù trong Linux guest bạn có thể thấy một filesystem/giới hạn khác. Docker Desktop và WSL có cơ chế điều chỉnh tài nguyên phụ thuộc phiên bản; hãy xem màn hình Resources/thiết lập phù hợp khi phân bổ CPU, RAM, swap và disk.

### 5.4. Kiểm tra trên macOS

```bash
sysctl -n hw.ncpu       # Số CPU logic
sysctl -n hw.memsize    # RAM vật lý, byte
df -h /                 # Dung lượng filesystem gốc
```

Trong môi trường Desktop, RAM/CPU/disk mà container dùng còn chịu giới hạn từ Linux VM. Nếu host có 16 GiB RAM nhưng VM bị cấu hình cấp ít RAM, container vẫn có thể thiếu bộ nhớ; ngược lại, cấp quá nhiều sẽ làm macOS và IDE bị thiếu RAM.

### 5.5. Tránh nhầm tài nguyên host và container

Sau khi cài Docker, có thể áp dụng giới hạn CPU và RAM cho container. Chẳng hạn, `docker run --memory 1g --cpus 1 ...` đặt giới hạn thực thi cho một container, không quy định yêu cầu tối thiểu của Docker Engine và không làm tăng cấu hình host. Với hệ thống nhiều dịch vụ, cần tính cả tổng giới hạn, mức sử dụng thực tế và khả năng bị OOM (out-of-memory).

## 6. Filesystem, volume và hiệu năng I/O

Cấu trúc lưu trữ Docker thường có ba phần quan trọng:

- **Image/layers**: các lớp read-only để tạo filesystem ban đầu của container.
- **Writable layer**: lớp ghi của container; thường mất khi xóa container nếu dữ liệu không được lưu ở volume/bind mount.
- **Volume/bind mount**: chứa dữ liệu cần duy trì hoặc dữ liệu trao đổi với host, ví dụ data của PostgreSQL hay source code khi phát triển.

Docker Engine dùng **storage driver** phù hợp với nền tảng (ví dụ `overlay2` trên nhiều cấu hình Linux). Driver có yêu cầu đối với backing filesystem và cấu hình kernel. Trước khi đưa Engine vào môi trường dùng lâu dài, cần xác minh loại filesystem thực tế và cấu hình lưu trữ theo tài liệu của phiên bản Engine được chọn.

Một số lưu ý thực hành:

1. **Chừa đĩa cho image và BuildKit cache.** Dockerfile nhiều bước, build đa nền tảng hoặc artifact lớn có thể tiêu tốn đĩa nhanh hơn dự kiến.
2. **Đặt database volume trên vùng lưu trữ phù hợp.** I/O và độ bền dữ liệu quan trọng hơn dung lượng trống đơn thuần.
3. **Xem xét vị trí source code khi dùng Docker Desktop.** Bind mount qua ranh giới Windows/macOS ↔ Linux VM có thể có đặc tính hiệu năng và quyền file khác so với file nằm trong filesystem Linux.
4. **Không mặc định xóa cache/volume là an toàn.** Dọn cache có thể làm build sau chậm hơn; xóa volume có thể mất dữ liệu không thể khôi phục nếu không backup.
5. **Kiểm tra quota và nơi chứa log.** Log của container và build có thể chiếm dung lượng đáng kể nếu thiếu chính sách quản lý.

Ví dụ: trên Windows dùng WSL 2, đặt một project có hàng chục nghìn file nhỏ trong filesystem Linux của distro thường có đặc tính I/O tốt hơn việc bind mount qua ổ Windows, nhưng cần thử trên môi trường thực tế và cân nhắc cách IDE truy cập source. Đây là quyết định về **vị trí dữ liệu**, không phải thay đổi kiến trúc Docker Engine API.

## 7. Mạng: điều kiện để tải image và kết nối dịch vụ

Trước khi cài hoặc chạy ví dụ đầu tiên, cần phân biệt hai chiều mạng:

- **Outbound**: Docker host cần truy cập nguồn tải package, registry, registry mirror, proxy hoặc hệ thống quản lý image nội bộ. Không có outbound đúng cấu hình thì `docker pull`/`docker build` có thể thất bại.
- **Inbound / port publishing**: người dùng hoặc dịch vụ khác cần truy cập container thông qua port đã publish, firewall và routing tương ứng.

Với môi trường cơ bản, nên xác minh:

| Kiểm tra | Mục đích | Dấu hiệu cần xử lý |
| --- | --- | --- |
| DNS resolve được registry | Tên miền dịch sang địa chỉ IP | `lookup ... no such host`, timeout DNS |
| HTTPS/TLS đến registry | Giao tiếp qua cổng 443, xác thực chứng chỉ | Timeout, proxy lỗi, chứng chỉ không tin cậy |
| Proxy doanh nghiệp/VPN | Docker Engine/Desktop có đường ra Internet theo chính sách | CLI truy cập được nhưng daemon không kéo được image |
| Quyền truy cập private registry | Tài khoản/token phù hợp; chứng chỉ CA đáng tin cậy | `unauthorized`, `denied`, x509 |
| Firewall inbound/outbound | Cho phép đúng luồng cần thiết; không mở mọi cổng | Không pull được hoặc không gọi được app đã publish |
| DNS/nội bộ sau khi chạy container | Container resolve được service name và host phù hợp | App container không kết nối được DB/dịch vụ |

### 7.1. Thử kết nối tới registry công khai

Trên Linux/macOS có `curl`:

```bash
# DNS đã cấu hình trong máy phải resolve được tên miền.
nslookup registry-1.docker.io

# Kiểm tra đường HTTPS tới Docker Hub registry.
curl -I https://registry-1.docker.io/v2/
```

Phản hồi HTTP **401 Unauthorized** từ endpoint `/v2/` khi chưa xác thực có thể là **kết quả bình thường**: registry đã nhận request và yêu cầu cơ chế xác thực. Nó không đồng nghĩa với mất mạng. Ngược lại, lỗi DNS, timeout, kết nối bị từ chối hoặc lỗi xác thực chứng chỉ cho biết cần kiểm tra những lớp tương ứng.

Trên Windows PowerShell:

```powershell
Resolve-DnsName registry-1.docker.io
Test-NetConnection registry-1.docker.io -Port 443
```

Kết quả kết nối từ **host** chỉ là phép kiểm tra ban đầu. Docker daemon hoặc Linux VM có thể có proxy, DNS và certificate trust store khác; nên xác nhận thêm từ Docker Engine khi đã cài.

### 7.2. Proxy và CA nội bộ

Trong mạng doanh nghiệp, proxy HTTP(S) và chứng chỉ CA nội bộ có thể là yêu cầu bắt buộc. Cần xác định **thành phần nào gửi request**:

- Trình duyệt hoặc shell trên host.
- Docker daemon đang pull image.
- Quá trình build trong BuildKit.
- Ứng dụng bên trong container sau khi chạy.

Các thành phần này không nhất thiết kế thừa cùng biến môi trường hoặc trust store. Nếu proxy chặn kết nối, hãy cấu hình Docker Engine/Desktop, BuildKit và container theo tài liệu chính thức và chính sách tổ chức, chỉ với phạm vi cần thiết. Không tắt xác minh TLS hoặc cấu hình registry `insecure` như cách giải quyết mặc định cho lỗi CA.

### 7.3. Cổng mạng và quyền truy cập từ ngoài

Khi chạy `docker run -p 8080:80 ...` sau này, cổng 8080 trên host/endpoint có thể được công bố theo cấu hình Docker. Việc truy cập được từ máy khác còn phụ thuộc firewall của host, mạng, NAT và thiết lập Docker Desktop/VM. Kiểm tra trước port sẽ sử dụng có bị một ứng dụng khác chiếm hay không.

Trên Linux:

```bash
# Chỉ kiểm tra cổng 8080 có tiến trình đang lắng nghe hay không.
ss -ltn '( sport = :8080 )'
```

Trên PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue
```

Đừng mở Docker Engine API trực tiếp ra Internet để giải quyết vấn đề truy cập ứng dụng. Cổng web app được publish và endpoint quản trị Docker daemon là hai bề mặt quyền truy cập khác nhau.

## 8. Quyền, chính sách bảo mật và điều kiện tổ chức

Docker daemon có quyền quản lý container, image, network, volume và có thể tác động lớn đến hệ điều hành host. Vì vậy, chuẩn bị bảo mật phải diễn ra **trước khi** cấp tài khoản hoặc bật endpoint.

- **Quyền cài đặt:** Cài Docker Engine hay bật các thành phần WSL/Hyper-V thường cần quyền quản trị. Với máy doanh nghiệp, xác minh chính sách IT, EDR/antivirus và điều kiện cài Docker Desktop.
- **Quyền dùng Docker socket:** Trên Linux rootful, truy cập `/var/run/docker.sock` hoặc thêm người dùng vào nhóm `docker` thường mang quyền tương đương quản trị host về mặt rủi ro. Cấp quyền theo chính sách thay vì cho mọi user.
- **Rootless mode:** Docker Engine có thể triển khai theo mô hình rootless trong điều kiện phù hợp; cần kiểm tra thêm hỗ trợ user namespaces, cgroups, runtime và những giới hạn chức năng/network/storage trước khi chọn.
- **Docker Desktop trong tổ chức:** Xác minh các điều khoản cấp phép áp dụng cho quy mô và hình thức sử dụng của tổ chức, cùng chính sách cập nhật và hỗ trợ của phiên bản dự kiến.
- **Nguồn image:** Dự kiến sử dụng image từ registry được tin cậy, tag/digest phù hợp, cơ chế xác thực và quy trình quét lỗ hổng. Không vì muốn cài nhanh mà bỏ qua nguồn gốc image.
- **Kết nối từ xa:** Nếu CLI/CI điều khiển daemon qua mạng, chuẩn bị SSH hoặc TLS, firewall, phân quyền và cơ chế giữ an toàn thông tin xác thực. Không để API TCP không được xác thực/mã hóa mở trên mạng.
- **Dữ liệu và backup:** Lập kế hoạch volume, backup, log retention trước khi đưa container chứa dữ liệu thật vào vận hành.

Mục tiêu của các điều kiện này là bảo đảm môi trường đủ khả năng chạy Docker **và** duy trì mức an toàn phù hợp với quyền hạn của daemon.

## 9. Quy trình preflight theo từng nền tảng

Các lệnh sau phục vụ **kiểm tra**, không cài đặt hoặc sửa cấu hình. Cần có terminal phù hợp và quyền đọc thông tin hệ thống. Nếu một lệnh không có sẵn, ghi nhận hạn chế đó trong biên bản preflight.

### 9.1. Preflight cho Docker Engine trên Linux

```bash
# 1. Nhận diện OS/kernel/CPU.
cat /etc/os-release
uname -r
uname -m

# 2. Tài nguyên compute và RAM.
getconf _NPROCESSORS_ONLN
free -h

# 3. Đĩa và inode cho nơi dự kiến lưu dữ liệu.
df -h /var
df -i /var
lsblk -f

# 4. Cgroups và đặc tính kernel.
stat -fc %T /sys/fs/cgroup
grep -E '(overlay|cgroup)' /proc/filesystems

# 5. Mạng DNS và TLS đến registry.
nslookup registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

Ghi vào biểu mẫu: distro và phiên bản; kiến trúc CPU; kernel; loại cgroup; filesystem và không gian trống; số CPU/RAM; trạng thái DNS/TLS; đặc điểm proxy; tình trạng quyền quản trị. Sau đó đối chiếu yêu cầu Docker Engine của distro/version đó.

### 9.2. Preflight cho Docker Desktop trên Windows

```powershell
# 1. OS, kiến trúc, CPU và RAM.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, OSArchitecture
Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, VirtualizationFirmwareEnabled
Get-CimInstance Win32_ComputerSystem |
  Select-Object TotalPhysicalMemory

# 2. WSL và các distro.
wsl --status
wsl --version
wsl --list --verbose

# 3. Đĩa, DNS và HTTPS.
Get-PSDrive -PSProvider FileSystem |
  Select-Object Name, Used, Free
Resolve-DnsName registry-1.docker.io
Test-NetConnection registry-1.docker.io -Port 443
```

Cần đọc kết quả cùng yêu cầu Docker Desktop hiện hành: Windows release/edition, bản WSL 2, virtualization/hypervisor, RAM/đĩa, quyền cài và chính sách công ty. Không tự suy diễn từ một lệnh `wsl --version` lỗi rằng CPU không hỗ trợ ảo hóa; trên một số bản WSL/Windows cũ lệnh này chưa hiện thông tin tương tự.

### 9.3. Preflight cho Docker Desktop trên macOS

```bash
# 1. Phiên bản macOS và CPU architecture.
sw_vers
uname -m

# 2. CPU/RAM/đĩa.
sysctl -n hw.ncpu
sysctl -n hw.memsize
df -h /

# 3. DNS và đường HTTPS.
nslookup registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

Sau đó xác minh bản Docker Desktop cho Intel/Apple silicon, phiên bản macOS được hỗ trợ, tài nguyên có thể dành cho Linux VM và quy định cấp quyền/phần mềm của tổ chức.

### 9.4. Xác nhận sau khi cài đặt

Preflight chỉ xác nhận môi trường **có khả năng đáp ứng**. Sau khi cài Docker, mới thực hiện được các bước kiểm tra thực tế:

```bash
docker version
docker info
docker context ls
docker run --rm hello-world
```

- `docker version`: có thấy cả **Client** và **Server** không?
- `docker info`: Engine đang dùng storage driver, cgroups, architecture và tài nguyên như dự kiến không?
- `docker context ls`: CLI có trỏ đến daemon mình muốn kiểm tra không?
- `docker run --rm hello-world`: client có thể yêu cầu daemon lấy image và chạy một container thử nghiệm không? Bước này cần registry truy cập được hoặc image đã sẵn có cục bộ.

Lỗi `docker run hello-world` chưa chứng minh nguyên nhân ở hệ điều hành. Có thể client-server đã kết nối tốt nhưng daemon thiếu quyền tải image, DNS lỗi, mạng bị chặn hoặc image/platform không tương thích.

## 10. Các tình huống trước cài đặt và cách quyết định

| Tình huống | Điều cần xác minh | Hướng xử lý hợp lý |
| --- | --- | --- |
| Windows báo WSL 2 không hoạt động | Windows release, thành phần WSL, virtualization firmware, policy máy | Kiểm tra hỗ trợ chính thức; bật/cập nhật những thành phần được phép hoặc chọn Docker host khác |
| Linux VM chạy trong cloud không có cờ `vmx`/`svm` | Kernel guest, cgroups, filesystem và yêu cầu công việc | Không mặc định yêu cầu nested virtualization chỉ để chạy Linux container |
| Máy ARM64 cần image chỉ phát hành AMD64 | Danh sách platform của image, binary native, khả năng giả lập | Tìm image multi-platform/ARM64 hoặc build theo đúng platform; chỉ giả lập nếu chấp nhận giới hạn |
| Có 8 GiB RAM tổng nhưng chạy nhiều app và DB | RAM của OS, IDE, Docker VM, từng service, swap | Ước lượng lại workload, giới hạn concurrency hoặc tăng tài nguyên |
| Ổ cứng còn trống nhưng pull/build thất bại | Dung lượng vùng lưu Docker, inode, quota, build cache, log | Xác định nơi Docker thật sự lưu dữ liệu; lập kế hoạch mở rộng/quản lý dữ liệu |
| Trình duyệt vào mạng được nhưng Docker không pull image | Proxy/CA/DNS của daemon hoặc Linux VM, chính sách registry | Kiểm tra đúng thành phần tạo kết nối và trust store tương ứng |
| App publish cổng nhưng máy khác không truy cập được | Bind address, host firewall, NAT/VM routing và mạng công ty | Xác minh từng lớp sau khi container đã chạy; chỉ mở cổng dịch vụ cần dùng |
| Người dùng không chạy được lệnh Docker trên Linux | Quyền socket, daemon đang chạy, Docker context | Xác định lỗi quyền hay kết nối; cấp quyền theo chính sách, cân nhắc rootless khi phù hợp |

### Ví dụ: Chọn môi trường cho một bài Compose ba dịch vụ

Một nhóm muốn chạy API Java, PostgreSQL và Redis bằng Docker Compose trên laptop. Họ cần:

1. Chọn host: Linux chạy Engine trực tiếp, hoặc Windows/macOS chạy Desktop với Linux backend.
2. Kiểm tra image API/DB/Redis đều hỗ trợ kiến trúc CPU đang dùng.
3. Ước tính mức RAM hoạt động cho Java, PostgreSQL, Redis, IDE và overhead của VM; tránh áp dụng máy móc cấu hình thấp nhất.
4. Dự trù vùng đĩa cho image, dữ liệu PostgreSQL, build cache và log.
5. Bảo đảm mạng có thể tải image ban đầu và cổng API định công bố không bị chiếm.
6. Xác minh quyền Docker và vị trí volume để dữ liệu database không mất khi container được tạo lại.

Nếu mọi điều kiện đạt, việc cài và chạy Compose sẽ có một đường kiểm tra rõ ràng. Nếu thiếu RAM hoặc không truy cập registry, nhóm biết trước đó là bài toán **dung lượng** hay **kết nối**, không phải lỗi cú pháp Dockerfile.

## 11. Checklist bàn giao trước khi cài Docker

Bảng này có thể dùng cho lab cá nhân, máy phát triển và server thử nghiệm:

| Nhóm | Câu hỏi cần xác nhận | Trạng thái ghi nhận |
| --- | --- | --- |
| Mô hình | Cài Engine trực tiếp, Desktop hay dùng Docker host từ xa? | Đạt / Chưa đạt / Không áp dụng |
| OS | Phiên bản Linux/Windows/macOS có được công cụ dự kiến hỗ trợ? | Đạt / Chưa đạt / Không áp dụng |
| CPU/platform | `amd64`, `arm64` hay kiến trúc khác? Image cần chạy có tương thích? | Đạt / Chưa đạt / Không áp dụng |
| Kernel/WSL/VM | Linux kernel/cgroups phù hợp; hoặc WSL/VM/firmware virtualization sẵn sàng? | Đạt / Chưa đạt / Không áp dụng |
| RAM/CPU | Có đủ phần tài nguyên dành cho Engine/VM và workload cùng lúc? | Đạt / Chưa đạt / Không áp dụng |
| Đĩa/filesystem | Đủ dung lượng, inode và vị trí lưu dữ liệu/volume phù hợp? | Đạt / Chưa đạt / Không áp dụng |
| Mạng | DNS, HTTPS, registry, proxy/CA, firewall được kiểm tra? | Đạt / Chưa đạt / Không áp dụng |
| Quyền/bảo mật | Có quyền cài và vận hành? Socket, tài khoản, nguồn image được kiểm soát? | Đạt / Chưa đạt / Không áp dụng |
| Nghiệm thu | Có kế hoạch kiểm tra `docker version`, `docker info` và container thử? | Đạt / Chưa đạt / Không áp dụng |

Chỉ đánh dấu **Đạt** khi có dữ liệu kiểm tra hoặc xác nhận cấu hình cụ thể. Với điều kiện phụ thuộc chính sách IT (ví dụ quyền bật WSL/ảo hóa hay license Docker Desktop), cần ghi rõ người hoặc bộ phận xác nhận. Điều kiện “Không áp dụng” có thể hợp lý, ví dụ kiểm tra firmware VT-x khi chạy Docker Engine trực tiếp trên Linux bare metal.

## 12. Bài thực hành và câu hỏi tự kiểm tra

**Thực hành:** Chọn một máy bạn được phép khảo sát. Không cần cài Docker. Thực hiện nhóm lệnh preflight đúng hệ điều hành tại mục 9 và tạo một bản báo cáo ngắn gồm: (1) mô hình Docker dự kiến; (2) OS/kernel/architecture; (3) trạng thái ảo hóa hoặc WSL nếu có; (4) CPU/RAM/đĩa/inode; (5) DNS/HTTPS đến registry; (6) hai rủi ro cần xử lý trước khi triển khai một API và một database.

**Câu hỏi tự kiểm tra:**

1. Vì sao Docker Engine chạy trực tiếp trên Linux thường không cần bật VT-x/AMD-V chỉ để chạy Linux container?
2. Vì sao Docker Desktop trên Windows/macOS cần một môi trường Linux để chạy Linux image?
3. Cần phân biệt `amd64` và `arm64` ở những bước nào khi cài và kéo image?
4. Vì sao một máy còn nhiều RAM tổng vẫn có thể gặp OOM khi dùng Docker Desktop hoặc chạy nhiều container?
5. Lệnh `df -h` và `df -i` cung cấp hai thông tin khác nhau thế nào?
6. Vì sao phản hồi HTTP `401` từ endpoint registry `/v2/` có thể là dấu hiệu đường mạng hoạt động?
7. Khi Docker CLI kết nối được với daemon nhưng pull image thất bại, cần kiểm tra thêm thành phần nào?
8. Có nên bật Docker TCP API không xác thực để “kiểm tra kết nối nhanh” không? Vì sao?

**Ghi nhớ:** Hãy chọn đúng mô hình host/daemon, xác nhận sự tương thích OS–kernel–CPU–image, kiểm tra ảo hóa khi mô hình cần VM, phân bổ tài nguyên có dự phòng và kiểm tra đường mạng/registry. Những bước này giúp việc cài Docker, build image và chạy Compose sau đó có cơ sở vận hành rõ ràng.
