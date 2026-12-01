# Windows containers và yêu cầu tương thích với kernel hoặc chế độ cô lập

Windows container không phải là một máy Linux được đổi tên thành Windows. Image Windows cần môi trường kernel Windows tương thích, đúng kiến trúc CPU và chế độ cô lập được host hỗ trợ. Khi dùng process isolation, container chia sẻ kernel của host nên phiên bản hệ điều hành và build phải nằm trong ma trận tương thích. Khi dùng Hyper-V isolation, mỗi container chạy trong một utility virtual machine có kernel Windows riêng, nhờ đó mở rộng phạm vi tương thích và tăng ranh giới cô lập. Chọn sai image base, OS build hoặc isolation mode có thể khiến pull thành công nhưng container không tạo hoặc không khởi chạy được.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài này giải thích Windows containers, quan hệ giữa image và kernel host, sự khác nhau giữa process isolation và Hyper-V isolation, cùng quy trình kiểm tra tương thích trước khi build, pull và run.

## 1. Windows container là gì?

Windows container đóng gói ứng dụng Windows cùng các dependency và cấu hình cần thiết trong một image. Khi chạy, container dùng các cơ chế cô lập do Windows cung cấp để giới hạn process, filesystem, registry, network và tài nguyên.

Container vẫn dùng kernel Windows của host hoặc kernel Windows bên trong utility VM tùy isolation mode. Image không mang theo một kernel độc lập như máy ảo đầy đủ.

Các thành phần thường gặp:

- **Windows container image:** các layer filesystem và metadata cần để chạy ứng dụng Windows.
- **Windows host:** máy vật lý hoặc máy ảo chạy hệ điều hành Windows tương thích.
- **Host Compute Service (HCS):** thành phần Windows quản lý việc tạo và vận hành container/compute system.
- **Container runtime:** điều phối lifecycle container và giao tiếp với các thành phần hệ thống.
- **Process isolation:** process container dùng chung kernel host.
- **Hyper-V isolation:** container chạy trong một utility VM có kernel riêng.

Windows containers phù hợp với ứng dụng cần Windows API, Windows Server Core, .NET Framework hoặc dependency chỉ có trên Windows. Nếu ứng dụng được build cho Linux và cần Linux kernel, phải chạy Linux container trên môi trường Linux phù hợp.

## 2. Phân biệt Windows container và Linux container

Image container gắn với loại hệ điều hành mà ứng dụng và runtime cần. Việc chạy container không chuyển đổi kernel của image.

| Thuộc tính | Windows container | Linux container |
|---|---|---|
| Kernel cần dùng | Windows kernel | Linux kernel |
| Image base phổ biến | Windows Server Core, Nano Server | Alpine, Debian, Ubuntu, distroless |
| Binary ứng dụng | Windows executable và Windows API | Linux ELF executable và Linux ABI |
| Cơ chế cô lập | Windows kernel, silo/job object, HCS và Hyper-V | Linux namespaces, cgroups và OCI runtime |
| Process isolation | Chia sẻ Windows kernel host | Chia sẻ Linux kernel host |
| Hypervisor isolation | Hyper-V utility VM cho container | Có thể chạy trong VM Linux hoặc môi trường ảo hóa của nền tảng |

Windows container image không thể chạy trực tiếp trên Linux kernel. Linux image cũng không thể chạy trực tiếp trên Windows kernel.

Docker Desktop trên Windows có thể cung cấp môi trường Linux container thông qua WSL 2 hoặc backend Linux VM. Chế độ Linux containers của Docker Desktop không biến image Linux thành Windows container; workload vẫn chạy trên Linux kernel trong môi trường backend.

Khi cần Windows container, Docker Desktop phải ở chế độ Windows containers và host phải đáp ứng yêu cầu của phiên bản Docker Desktop/Windows đang dùng. Windows Home không phải môi trường được hỗ trợ chung cho Windows containers trên Docker Desktop; cần kiểm tra edition và ma trận hỗ trợ hiện hành trước khi thiết kế máy phát triển.

## 3. Image Windows gồm những gì?

Windows image được tạo từ các layer. Base image cung cấp phần hệ điều hành và thư viện nền; các layer sau bổ sung runtime, ứng dụng, file cấu hình và metadata.

Một số base image phổ biến:

- **Windows Server Core:** cung cấp tập API và thành phần Windows Server rộng hơn, phù hợp nhiều ứng dụng server truyền thống.
- **Nano Server:** image nhỏ hơn, tối giản hơn, dành cho workload tương thích với tập API của Nano Server.
- **Windows:** image nền có tập thành phần hệ điều hành rộng, kích thước lớn hơn và chỉ nên dùng khi ứng dụng thực sự cần.

Không phải ứng dụng Windows nào cũng chạy được trên Nano Server. Ứng dụng có thể phụ thuộc GUI, Windows PowerShell, COM, .NET Framework hoặc thành phần không có trong Nano Server. Chọn base image dựa trên dependency thực tế và kiểm thử.

Ví dụ Dockerfile dùng Server Core:

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022

WORKDIR C:\app
COPY . C:\app

ENTRYPOINT ["cmd", "/S", "/C", "app.exe"]
~~~

Tag ltsc2022 chỉ ra dòng phát hành Windows Server LTSC tương ứng. Khi chọn base image, cần kiểm tra tag, OS version, architecture, digest và chính sách servicing.

## 4. Kernel compatibility là điều kiện nền tảng

Container image Windows chứa các file hệ điều hành ở user mode, còn kernel được cung cấp bởi host hoặc utility VM. Khi container dùng process isolation, kernel host phải tương thích với các thành phần hệ điều hành trong image.

Tương thích phụ thuộc vào:

- Phiên bản Windows Server hoặc Windows client của host.
- OS build và revision/patch level.
- Phiên bản Windows mà image được build từ đó.
- Base image và tag LTSC cụ thể.
- Kiến trúc CPU.
- Process isolation hay Hyper-V isolation.
- Phiên bản Docker Engine/container runtime và tính năng host.

Không thể suy ra tương thích chỉ từ việc cả host và image đều ghi Windows Server. Hai hệ điều hành có thể thuộc release hoặc build khác nhau và không được hỗ trợ chạy process isolation cùng nhau.

## 5. Process isolation: dùng chung kernel host

Với process isolation, container Windows chạy process trực tiếp trên kernel Windows của host. Windows tạo ranh giới cô lập cho process và tài nguyên nhưng không khởi động một kernel Windows riêng cho từng container.

~~~text
Windows host
  |
  +-- Windows kernel
  |      |
  |      +-- Container A: process + filesystem view
  |      |
  |      +-- Container B: process + filesystem view
  |      |
  |      +-- Host processes
  |
  +-- HCS / container runtime
~~~

Đặc điểm:

- Mức tiêu thụ tài nguyên thường thấp hơn Hyper-V isolation.
- Khởi động thường nhanh hơn vì không cần boot utility VM riêng.
- Container chia sẻ kernel host.
- Yêu cầu tương thích OS image và host chặt hơn.
- Lỗi hoặc lỗ hổng ở kernel host có thể ảnh hưởng ranh giới của nhiều container cùng host.

Process isolation thường phù hợp khi host và image nằm trong tổ hợp phiên bản được Microsoft hỗ trợ, cần mật độ container cao và workload tin cậy theo cùng miền kernel.

## 6. Hyper-V isolation: kernel riêng trong utility VM

Với Hyper-V isolation, Windows khởi chạy container bên trong một utility virtual machine nhẹ. Utility VM cung cấp kernel Windows riêng cho container, trong khi HCS quản lý lifecycle và tích hợp với host.

~~~text
Windows host
  |
  +-- Host kernel
  |
  +-- Hypervisor
        |
        +-- Utility VM for Container A
        |      +-- Guest Windows kernel
        |      +-- Container A processes
        |
        +-- Utility VM for Container B
               +-- Guest Windows kernel
               +-- Container B processes
~~~

Đặc điểm:

- Container có kernel riêng trong utility VM.
- Ranh giới cô lập mạnh hơn so với việc chia sẻ kernel host.
- Có thể hỗ trợ một số tổ hợp host/image khác phiên bản mà process isolation không hỗ trợ.
- Cần Hyper-V và phần cứng/host hỗ trợ ảo hóa.
- Có overhead tài nguyên và thời gian khởi động cao hơn process isolation.

Hyper-V isolation không có nghĩa container trở thành một VM đầy đủ do người vận hành tự quản trị. Utility VM được runtime quản lý để cung cấp kernel và ranh giới cô lập cho container.

Không được giả định Hyper-V isolation làm mọi cặp Windows host/image đều tương thích. Vẫn phải kiểm tra ma trận hỗ trợ của Microsoft, host build, image release và runtime.

## 7. So sánh hai chế độ cô lập

| Tiêu chí | Process isolation | Hyper-V isolation |
|---|---|---|
| Kernel | Dùng chung kernel host | Kernel riêng trong utility VM |
| Mức cô lập kernel | Chia sẻ kernel | Có ranh giới hypervisor |
| Tương thích OS version | Chặt hơn | Linh hoạt hơn trong tổ hợp được hỗ trợ |
| Overhead | Thấp hơn | Cao hơn |
| Mật độ container | Thường cao hơn | Thường thấp hơn |
| Startup | Thường nhanh hơn | Có thêm thời gian khởi tạo VM |
| Yêu cầu host | Windows container support | Thêm Hyper-V/virtualization support |
| Use case | Workload tương thích, cần hiệu quả | Workload cần kernel riêng hoặc tương thích khác version được hỗ trợ |

Isolation mode là một lựa chọn kiến trúc. Cần cân nhắc compatibility, security boundary, hiệu năng và năng lực vận hành trước khi quyết định.

## 8. Quy tắc tương thích phiên bản Windows

Windows container compatibility không đơn giản là so sánh số phiên bản lớn/nhỏ. Cần dùng bảng tương thích chính thức theo host OS, container image OS version và isolation mode.

Một số nguyên tắc:

- Windows Server 2016 có yêu cầu tương thích build chặt hơn; process-isolated container thường cần khớp build host theo hướng dẫn cho release đó.
- Với Windows Server 2019 và các release mới hơn, Microsoft có quy định tương thích giữa một số host/image version nhất định; không phải mọi cặp đều được hỗ trợ.
- Image mới hơn host không mặc nhiên chạy được bằng process isolation.
- Hyper-V isolation mở rộng lựa chọn phiên bản nhưng vẫn chịu giới hạn của ma trận hỗ trợ và host capability.
- Patch/revision của host và image có thể ảnh hưởng đến compatibility và security servicing.

Ví dụ tag base image:

| Tag minh họa | Dòng image |
|---|---|
| ltsc2019 | Windows Server 2019 LTSC |
| ltsc2022 | Windows Server 2022 LTSC |
| ltsc2025 | Windows Server 2025 LTSC |

Các tag trên minh họa release family. Trước khi triển khai, tra tài liệu Windows container version compatibility cho đúng host build và isolation mode. Không dùng bảng ví dụ này thay cho compatibility matrix chính thức.

## 9. Vì sao xảy ra lỗi OS mismatch?

Khi host và image không tương thích, thao tác tạo hoặc khởi chạy container có thể trả lỗi tương tự:

~~~text
The container operating system does not match the host operating system.
~~~

Hoặc lỗi từ HCS/OCI runtime khi tạo compute system.

Nguyên nhân có thể:

- Image được build từ Windows Server release khác.
- Host build không nằm trong tổ hợp được hỗ trợ cho process isolation.
- Tag image trỏ tới release khác với dự kiến.
- Pipeline build image Windows mới hơn host production.
- Host đã cập nhật patch nhưng image/host combination chưa được xác minh.
- Đang dùng sai isolation mode hoặc host chưa bật tính năng cần thiết.

Không nên sửa lỗi bằng cách đổi tag tùy ý sang latest. Xác định image OS version và host build trước, sau đó chọn image hoặc isolation mode nằm trong ma trận hỗ trợ.

## 10. Kiểm tra hệ điều hành và build của host

Trên Windows PowerShell:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture
~~~

Để xem build và revision từ registry:

~~~powershell
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR
~~~

Trong đó:

- ProductName cho biết tên sản phẩm Windows.
- DisplayVersion cho biết release hiển thị.
- CurrentBuild cho biết build nền.
- UBR là update build revision.

Kiểm tra Docker:

~~~powershell
docker version
docker info
docker context show
~~~

Xác nhận Docker daemon thực sự chạy trên host cần triển khai. Nếu CLI trỏ tới remote context, thông tin Windows local không mô tả host remote.

## 11. Kiểm tra OS version của image

Sau khi pull image:

~~~powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022
~~~

Lấy các trường cần thiết:

~~~powershell
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.OsVersion}}' mcr.microsoft.com/windows/servercore:ltsc2022
~~~

Xác nhận:

- Os là windows.
- Architecture khớp host hoặc platform được hỗ trợ.
- OsVersion tương ứng với release/build dự kiến.
- Tag và digest đúng với artifact đã kiểm thử.

Nếu inspect không cung cấp đủ thông tin để đối chiếu, kiểm tra manifest trong registry và metadata image theo công cụ hỗ trợ. Không tự suy OS version từ tên tag nếu tag có thể được thay đổi hoặc mirror nội bộ dùng quy ước khác.

## 12. Kiểm tra loại container OS mà Docker daemon hỗ trợ

Docker daemon trên Windows có thể ở chế độ Windows containers hoặc kết nối tới Linux daemon.

Kiểm tra:

~~~powershell
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Kết quả có thể là:

~~~text
windows/amd64
~~~

hoặc:

~~~text
linux/amd64
~~~

Nếu daemon báo linux, các lệnh docker run đang thao tác với Linux container backend. Để chạy Windows container, phải chuyển sang Windows containers mode trên môi trường Docker Desktop được hỗ trợ hoặc dùng Windows container host/daemon phù hợp.

Trên Docker Desktop, thao tác chuyển chế độ có thể thực hiện từ menu Switch to Windows containers. Chuyển mode làm thay đổi daemon/backend đang hoạt động; image local và container thuộc backend còn lại có thể không xuất hiện trong chế độ hiện tại.

## 13. Yêu cầu host để chạy Windows containers

Yêu cầu cụ thể phụ thuộc phiên bản Windows, Docker runtime và isolation mode. Trước khi triển khai, xác minh:

- Host OS thuộc phiên bản/edition được hỗ trợ.
- Windows Containers feature đã được cài hoặc bật.
- Docker Engine/container runtime có hỗ trợ Windows containers.
- Hyper-V feature và hardware virtualization được bật nếu dùng Hyper-V isolation.
- Nếu host là VM, hypervisor bên ngoài hỗ trợ nested virtualization khi cần.
- CPU architecture và image platform tương thích.
- Host có đủ memory, CPU và disk cho base image và workload.
- Patch/security update của host nằm trong baseline được hỗ trợ.

Trên Windows Server, Windows Containers feature có thể được cài bằng PowerShell với quyền quản trị:

~~~powershell
Install-WindowsFeature -Name Containers -IncludeManagementTools
~~~

Nếu cần Hyper-V isolation, host còn phải đáp ứng yêu cầu Hyper-V. Cài hoặc bật role/feature có thể cần restart và thay đổi host; thực hiện theo quy trình quản trị của môi trường, không chạy như một bước ứng dụng thông thường.

Không phải mọi Windows client edition hoặc mọi môi trường ảo hóa đều hỗ trợ các tính năng giống nhau. Kiểm tra tài liệu cho đúng phiên bản Windows và Docker Desktop/runtime đang sử dụng.

## 14. Chọn isolation mode khi chạy

Với Docker CLI trên Windows container host, có thể chỉ định isolation:

~~~powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

Hoặc:

~~~powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

Lệnh minh họa cần chạy trên Windows container host tương thích và có image đã pull hoặc truy cập registry. Nếu host không hỗ trợ mode đã chọn, Docker sẽ báo lỗi khi tạo container.

Nếu bỏ qua isolation option, runtime dùng default theo cấu hình host/platform. Không nên giả định default luôn giống nhau giữa Windows Server, Windows client và các phiên bản runtime.

## 15. Kiểm tra isolation mode của container

Sau khi tạo container, kiểm tra cấu hình:

~~~powershell
docker inspect --format '{{.HostConfig.Isolation}}' windows-test
~~~

Xem đầy đủ:

~~~powershell
docker inspect windows-test
~~~

Đối chiếu isolation mode với yêu cầu của image và host. Nếu container không tạo được, xem daemon/runtime logs để xác định HCS có từ chối do thiếu Hyper-V, OS mismatch hay cấu hình khác.

## 16. Dockerfile cho Windows container

Dockerfile Windows cần dùng base image Windows và cú pháp phù hợp với shell Windows.

Ví dụ:

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022

SHELL ["cmd", "/S", "/C"]
WORKDIR C:\app

COPY app.exe C:\app\app.exe
COPY config\ C:\app\config\

ENTRYPOINT ["C:\app\app.exe"]
~~~

Ví dụ chỉ minh họa cấu trúc. Cần bảo đảm executable và dependency được build cho Windows, đường dẫn đúng và base image có các API mà ứng dụng yêu cầu.

Khi build:

~~~powershell
docker build --platform=windows/amd64 -t example/windows-app:ci .
~~~

Builder phải hỗ trợ Windows container build. Không phải builder Linux hoặc BuildKit configuration nào cũng build được Windows image. Xác nhận builder/daemon và platform support trước khi thiết kế pipeline.

## 17. Chọn Windows Server Core hay Nano Server

| Tiêu chí | Server Core | Nano Server |
|---|---|---|
| Kích thước | Thường lớn hơn | Nhỏ hơn |
| API và thành phần | Rộng hơn | Tối giản |
| Tương thích ứng dụng cũ | Thường tốt hơn | Hạn chế hơn |
| Use case | Ứng dụng Windows server cần nhiều thành phần hệ điều hành | Workload server hiện đại, dependency gọn |
| Surface area | Lớn hơn Nano Server | Nhỏ hơn |

Không chọn Nano Server chỉ vì image nhỏ. Hãy kiểm tra API, runtime, native dependency, service và cách ứng dụng khởi chạy.

Nếu ứng dụng cần .NET Framework đầy đủ hoặc thành phần Windows không có trong Nano Server, chọn base image phù hợp hơn và kiểm thử trong môi trường tương ứng.

## 18. Windows container và .NET

Phân biệt:

- **.NET Framework:** gắn với Windows và thường cần Windows base image có runtime/API tương thích.
- **.NET hiện đại (.NET 6/8/9/...):** có thể chạy trên Windows hoặc Linux tùy target và dependency.

Một ứng dụng .NET hiện đại được publish cho linux-x64 không thể chạy trực tiếp trong Windows container chỉ vì source code giống nhau. Cần publish/build target Windows phù hợp và dùng Windows runtime image tương ứng.

Ví dụ Dockerfile Windows cho ứng dụng .NET cần được chọn theo phiên bản .NET, target framework và Windows Server release. Kiểm tra compatibility giữa .NET runtime, base image và host isolation mode.

## 19. Windows container image và servicing

Windows base image nhận cập nhật bảo mật và servicing theo lịch phát hành của Microsoft. Image cũ có thể chứa bản vá thiếu dù host đã được cập nhật.

Quy trình cập nhật:

1. Theo dõi bản cập nhật Windows base image.
2. Pull/build lại từ tag hoặc digest đã xác minh.
3. Chạy test trên host/isolation mode mục tiêu.
4. Quét image và lưu SBOM.
5. Push image mới với tag/digest mới.
6. Triển khai theo digest và theo dõi workload.

Không chỉ patch host rồi giả định container image đã được vá. Container image mang user-mode components riêng và cần được rebuild/pull bản cập nhật theo chính sách image servicing.

## 20. Networking và storage vẫn phụ thuộc host

Windows containers có các cơ chế network và storage riêng theo runtime, nhưng vẫn cần kiểm tra khả năng host và driver.

Trước khi chạy:

- Xác nhận network driver được host hỗ trợ.
- Kiểm tra NAT/transparent/overlay theo topology.
- Xác nhận firewall và port mapping.
- Kiểm tra volume driver và filesystem.
- Kiểm tra quyền file theo Windows ACL và tài khoản/container identity.
- Xác nhận ổ đĩa có đủ dung lượng.

Không áp dụng máy móc các lệnh Linux như ip, mount, chown hoặc getfacl bên trong Windows container. Dùng công cụ Windows và cơ chế ACL phù hợp.

## 21. Windows ACL và danh tính trong container

Windows dùng security identifier (SID) và access control list (ACL) để kiểm soát truy cập. Cách biểu diễn danh tính và quyền khác với UID/GID và POSIX mode bits của Linux.

Khi mount thư mục host vào Windows container, cần xác định:

- Tài khoản hoặc identity mà process trong container sử dụng.
- SID/ACL trên source path.
- Quyền đọc/ghi/traverse trên thư mục và file.
- Cơ chế chia sẻ volume của runtime.
- Chính sách host và domain.

Kiểm tra ACL trên Windows host:

~~~powershell
Get-Acl C:\data\app | Format-List
icacls C:\data\app
~~~

Không dùng lệnh chown của Linux để xử lý quyền Windows volume. Cấp ACL đúng identity và phạm vi cần thiết, tránh cấp Full Control cho Everyone.

## 22. So sánh isolation với máy ảo đầy đủ

Windows container với Hyper-V isolation dùng utility VM để cung cấp kernel riêng, nhưng lifecycle và mục tiêu vẫn là container:

| Tiêu chí | Process-isolated container | Hyper-V-isolated container | VM đầy đủ |
|---|---|---|---|
| Kernel | Host kernel | Kernel trong utility VM | Kernel trong guest OS |
| Hệ điều hành guest do người dùng quản trị | Không | Không theo mô hình VM đầy đủ | Có |
| Image/layer sharing | Có | Có thể dùng chung image layers qua runtime | Thường quản lý disk image riêng |
| Startup | Nhanh | Có overhead utility VM | Thường nặng hơn |
| Mật độ | Cao hơn | Thấp hơn process isolation | Thường thấp hơn |
| Use case | Workload tương thích và tin cậy | Cần kernel boundary tốt hơn | Cần OS/kernel và lifecycle độc lập |

Hyper-V isolation thu hẹp chia sẻ kernel giữa container và host, nhưng không thay thế toàn bộ yêu cầu quản lý VM, network, storage, identity và patching của nền tảng.

## 23. Quy trình kiểm tra tương thích trước khi triển khai

Thực hiện theo thứ tự:

1. Xác định ứng dụng cần Windows hay Linux API.
2. Xác định image base, tag, digest và architecture.
3. Lấy Windows edition, release, build và revision của host.
4. Xác định Docker daemon đang ở Windows containers mode.
5. Kiểm tra host có hỗ trợ Windows Containers feature.
6. Chọn process hoặc Hyper-V isolation.
7. Đối chiếu host/image/isolation với compatibility matrix chính thức.
8. Kiểm tra Hyper-V và virtualization nếu cần.
9. Pull image và inspect OS version/platform.
10. Chạy container thử với isolation mode đã chọn.
11. Kiểm tra ứng dụng, volume, network, logs và resource.
12. Chỉ sau khi đạt mới đưa image vào pipeline phát hành/production.

Ghi lại kết quả kiểm tra cùng host build, image digest và isolation mode để có thể tái hiện.

## 24. Ví dụ kiểm tra host và image

Trên Windows PowerShell:

~~~powershell
# Thông tin host
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture

# Build và revision
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR

# Docker daemon
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker context show

# Pull và inspect image
docker pull mcr.microsoft.com/windows/servercore:ltsc2022
docker image inspect --format '{{.Os}} {{.Architecture}} {{.OsVersion}}' mcr.microsoft.com/windows/servercore:ltsc2022
~~~

Sau khi xác nhận compatibility matrix, thử process isolation:

~~~powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

Nếu host hỗ trợ Hyper-V isolation và tổ hợp image/host được hỗ trợ, thử:

~~~powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

Không coi một lệnh test thành công là bằng chứng đầy đủ cho production. Cần kiểm thử ứng dụng thực, network, volume, resource và security policy.

## 25. Chẩn đoán lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container OS does not match host OS | Image OS version/build không tương thích với host ở process isolation | Đối chiếu compatibility matrix; chọn image phù hợp hoặc Hyper-V isolation được hỗ trợ |
| no matching manifest | Registry không có image cho platform/architecture yêu cầu | Kiểm tra manifest và build đúng platform |
| Docker daemon báo linux | CLI đang trỏ tới Linux backend | Chuyển sang Windows containers mode hoặc Windows host phù hợp |
| Hyper-V isolation không khởi tạo | Hyper-V/virtualization chưa bật hoặc host không hỗ trợ | Kiểm tra feature, firmware và nested virtualization |
| Pull thành công nhưng create thất bại | HCS từ chối OS version/isolation/config | Xem daemon/HCS logs và image metadata |
| Ứng dụng báo thiếu DLL/API | Base image không có thành phần cần thiết | Chọn Server Core hoặc image phù hợp, kiểm thử dependency |
| exec format hoặc process không chạy | Binary sai kiến trúc/OS target | Build lại cho Windows target và platform đúng |
| Volume access denied | Windows ACL hoặc identity không phù hợp | Kiểm tra SID/ACL và mount semantics |

Không dùng latest để thử liên tục vì tag có thể trỏ tới release khác. Chốt image tag/digest trước khi điều tra.

## 26. Lỗi cấu hình và lựa chọn sai isolation mode

### Dùng process isolation cho image không tương thích

Nếu host và image không nằm trong tổ hợp process isolation được hỗ trợ, runtime có thể từ chối tạo container. Cần:

- Chọn base image tương thích với host.
- Cập nhật host theo kế hoạch đã kiểm thử.
- Hoặc chuyển sang Hyper-V isolation nếu tổ hợp được hỗ trợ và host đáp ứng yêu cầu.

### Dùng Hyper-V isolation nhưng host không có virtualization

Nếu host chạy trong VM, cần xác nhận hypervisor ngoài có hỗ trợ nested virtualization. Nếu không, utility VM có thể không khởi tạo được.

### Chọn Nano Server cho ứng dụng cần API không có

Container có thể start nhưng ứng dụng lỗi vì thiếu DLL, COM component hoặc API. Xác minh dependency và chọn base image phù hợp.

### Build Windows image trên builder Linux không hỗ trợ

Một builder Linux thông thường không thể thực hiện mọi bước build Windows image. Dùng Windows-capable builder/runner hoặc kiến trúc build được tài liệu nền tảng hỗ trợ.

## 27. Bảo mật Windows container

Isolation mode là một phần của bảo mật, không phải toàn bộ mô hình.

Thực hành:

- Chọn process isolation chỉ khi kernel sharing phù hợp với trust boundary.
- Dùng Hyper-V isolation khi cần kernel boundary mạnh hơn và host hỗ trợ.
- Không chạy service bằng quyền cao nếu không cần.
- Giới hạn volume, device, port và network.
- Không mount host path hoặc tài nguyên quản trị rộng.
- Cập nhật host và Windows base image.
- Quét image và theo dõi dependency.
- Bảo vệ registry credential.
- Ghi nhận image digest và nguồn build.
- Giám sát process, logs và resource.

Hyper-V isolation có thể giảm phạm vi ảnh hưởng của lỗi kernel container so với process isolation, nhưng ứng dụng vẫn có thể bị xâm nhập và truy cập tài nguyên được cấp cho nó.

## 28. Windows containers trong CI/CD

Pipeline Windows image cần runner và builder có khả năng xử lý Windows container:

1. Checkout đúng commit.
2. Chạy unit/static tests trên môi trường phù hợp.
3. Build image với Windows base image đã chọn.
4. Kiểm tra OS version, architecture và image metadata.
5. Chạy smoke/integration test trên host/isolation mode tương thích.
6. Quét image và tạo SBOM theo công cụ hỗ trợ.
7. Push image lên registry.
8. Ghi nhận digest và pipeline provenance.
9. Triển khai trên host có compatibility đã xác minh.

Nếu build runner dùng Windows Server 2022 nhưng production host dùng release khác, test trên runner không đủ để kết luận process isolation production sẽ chạy được. Cần có test matrix trên đúng host/isolation combination hoặc dùng Hyper-V isolation phù hợp.

Không để pipeline pull request không tin cậy truy cập registry write token hoặc signing key.

## 29. Chọn image tag và cập nhật theo release

Tag theo LTSC giúp chọn dòng Windows Server base image:

- ltsc2019.
- ltsc2022.
- ltsc2025.

Tag này không thay thế digest. Registry có thể cập nhật nội dung tag khi nhà phát hành phát hành servicing update.

Quy trình nên:

- Theo dõi base image release và security update.
- Pull image mới và ghi nhận digest.
- Build lại ứng dụng.
- Test trên các host/isolation mode mục tiêu.
- Scan và tạo SBOM mới.
- Push image mới với tag truy vết.
- Triển khai bằng digest.

Không cố giữ image cũ chỉ để né compatibility. Cần lập kế hoạch nâng host/image đồng bộ và kiểm thử trước khi chuyển production.

## 30. Checklist Windows container compatibility

### Workload và image

- Ứng dụng thực sự cần Windows container.
- Binary và dependency được build cho Windows.
- Đã chọn Server Core/Nano Server/Windows base image phù hợp.
- Đã xác định image tag, digest, OS version và architecture.
- Image được cập nhật theo servicing policy.

### Host và runtime

- Host OS edition/release/build/revision đã được ghi nhận.
- Docker daemon đang ở Windows containers mode.
- Windows Containers feature và runtime được hỗ trợ.
- CPU architecture tương thích.
- Hyper-V/virtualization sẵn sàng nếu dùng Hyper-V isolation.
- Nếu host là VM, nested virtualization đã được xác minh khi cần.

### Isolation và compatibility

- Đã chọn process hoặc Hyper-V isolation có chủ đích.
- Đã đối chiếu host/image/mode với compatibility matrix chính thức.
- Không giả định mọi Windows Server release đều tương thích với nhau.
- Đã test container trên host tương ứng.
- Đã lưu isolation mode và image digest.

### Vận hành và bảo mật

- Network, port và firewall phù hợp.
- Volume, ACL và storage đã được kiểm tra.
- Resource limits đáp ứng workload.
- Logs và health check hoạt động.
- Image scan/SBOM và provenance được lưu nếu policy yêu cầu.
- Có kế hoạch cập nhật host, image và rollback.

## Kết luận

Windows container cần Windows kernel tương thích và image được build đúng hệ điều hành, release và kiến trúc. Process isolation chia sẻ kernel host nên yêu cầu compatibility chặt; Hyper-V isolation cung cấp kernel riêng trong utility VM, tăng ranh giới cô lập và hỗ trợ một số tổ hợp phiên bản khác nhau nhưng cần host có virtualization và vẫn phải theo compatibility matrix. Trước khi triển khai, xác minh host build, image OS version/digest, Docker daemon mode, isolation mode và yêu cầu Hyper-V; sau đó test trên đúng môi trường đích. Việc gắn kết quả kiểm thử với host/image/isolation cụ thể giúp tránh lỗi OS mismatch và bảo đảm Windows workload chạy trên nền tảng được hỗ trợ.
