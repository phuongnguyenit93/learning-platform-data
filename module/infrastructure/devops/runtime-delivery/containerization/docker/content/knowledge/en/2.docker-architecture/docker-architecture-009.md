# Linux container, Windows container và yêu cầu tương thích hệ điều hành

Một image tạo bằng Docker không tự động chạy được trên mọi máy có lệnh `docker`. Ví dụ, image `nginx` cho Linux thường chạy trên máy Windows có Docker Desktop vì Docker Desktop cung cấp **môi trường Linux** phía sau. Ngược lại, image dùng `mcr.microsoft.com/windows/servercore` cần **môi trường Windows container** phù hợp. Với Windows container, ngay cả hai máy cùng chạy Windows vẫn có thể không tương thích vì khác phiên bản kernel.

Bài này làm rõ quan hệ giữa **hệ điều hành host, kernel, image, kiến trúc CPU và cơ chế isolation**. Đây là kiến thức nền để sử dụng Docker Engine, Dockerfile, BuildKit và Compose đúng cách, đồng thời giúp chẩn đoán những lỗi triển khai liên quan đến hệ điều hành.

## 1. Container chứa những gì và chia sẻ những gì?

**Container image** chứa các lớp hệ thống tệp ở *user space*: ứng dụng, thư viện, công cụ và metadata cần thiết. Khi chạy, runtime tạo tiến trình được cô lập với các tiến trình khác. Trong mô hình container thông thường, tiến trình đó **sử dụng kernel của host**; image không mang theo kernel độc lập.

Phân biệt ba khái niệm:

| Khái niệm | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| **Host OS / kernel** | Cung cấp system call, quản lý tiến trình, bộ nhớ, mạng, quyền truy cập | Đặt ra ranh giới tương thích hệ điều hành của container |
| **Base image / user space** | Cung cấp thư viện và công cụ ở môi trường bên trong container | `ubuntu`, `alpine`, `servercore` không biến host thành hệ điều hành tương ứng |
| **Container runtime** | Tạo và quản lý tiến trình cô lập dựa trên kernel/môi trường có sẵn | Không tự phiên dịch mọi system call giữa Linux và Windows |

Ví dụ, image Ubuntu chạy trên máy chủ Fedora Linux dùng **kernel của Fedora host**, không có một Ubuntu kernel riêng. Lệnh `cat /etc/os-release` bên trong container có thể cho thấy Ubuntu, trong khi `uname -r` phản ánh phiên bản Linux kernel mà container đang sử dụng. Điều này hoàn toàn bình thường.

```mermaid
flowchart TB
    subgraph L["Linux host hoặc môi trường Linux VM"]
        K["Linux kernel"]
        C1["Container A: Alpine user space"]
        C2["Container B: Ubuntu user space"]
        C1 --> K
        C2 --> K
    end
    subgraph W["Windows host: process isolation"]
        WK["Windows kernel"]
        C3["Container C: Windows Server Core user space"]
        C3 --> WK
    end
    subgraph H["Windows host: Hyper-V isolation"]
        HV["Hyper-V"]
        VM["Utility VM + Windows kernel"]
        C4["Windows container"]
        C4 --> VM
        VM --> HV
    end
```

Trong sơ đồ, hai container Linux chia sẻ cùng Linux kernel. Windows container với **process isolation** chia sẻ Windows kernel của host; với **Hyper-V isolation**, container chạy trong utility VM có kernel Windows riêng. Đây là các mô hình vận hành khác nhau, dù người dùng đều có thể thao tác bằng `docker run`.

## 2. Linux container hoạt động như thế nào?

### 2.1. Cơ chế cô lập trên Linux

Linux container thông thường dựa vào những cơ chế của Linux kernel:

- **Namespaces:** tạo góc nhìn cô lập về process ID, network, mount point, hostname, user ID... tùy cấu hình.
- **cgroups:** đo lường và giới hạn tài nguyên như CPU, bộ nhớ, số tiến trình.
- **Capabilities, seccomp, Linux Security Modules:** giúp giảm đặc quyền và hạn chế hành vi của tiến trình khi được cấu hình phù hợp.
- **Filesystem layers, bind mount, volume:** cung cấp hệ thống tệp cho ứng dụng và các vị trí lưu dữ liệu cần tồn tại lâu hơn vòng đời container.

Do cùng dùng kernel host, hai image Linux có thể sử dụng các bản phân phối khác nhau trên **một Linux host**. Tuy nhiên, ứng dụng vẫn phụ thuộc vào khả năng của kernel thực tế. Một image cần kernel feature hoặc system call mà host không hỗ trợ có thể không hoạt động, dù tag image và kiến trúc CPU đều đúng.

### 2.2. Dùng image Ubuntu không có nghĩa là thay kernel host

Trên một Docker Engine đang chạy Linux container, có thể thử:

```bash
docker run --rm ubuntu:24.04 sh -c 'cat /etc/os-release; uname -s; uname -r'
```

Kết quả thường thể hiện phân phối Ubuntu ở `/etc/os-release`, nhưng `uname -s` vẫn là `Linux` và kernel release do **môi trường Linux chạy Docker Engine** cung cấp. Nếu đang dùng Docker Desktop trên Windows, kernel hiển thị ở đây là kernel của môi trường Linux được Docker Desktop sử dụng, **không phải Windows NT kernel**.

### 2.3. Linux container trên Windows và macOS

- **Linux host:** Docker Engine thường sử dụng trực tiếp Linux kernel của host.
- **Windows với Docker Desktop ở chế độ Linux containers:** container chạy trong môi trường Linux được cung cấp bởi cơ chế ảo hóa phù hợp, phổ biến là WSL 2 hoặc backend VM được hỗ trợ. Lệnh Docker CLI có thể chạy trong PowerShell, nhưng daemon và tiến trình Linux nằm ở môi trường Linux.
- **macOS với Docker Desktop:** Linux containers chạy trên môi trường Linux ảo hóa vì kernel macOS không phải Linux kernel.
- **Windows Server không có môi trường Linux hỗ trợ:** không thể lấy Linux image rồi chạy nó như Windows process container; cần VM/host Linux hoặc giải pháp phù hợp.

**Điểm dễ nhầm:** Có thể gõ `docker run alpine` trong PowerShell trên Windows **không đồng nghĩa** với việc Linux container đang chia sẻ Windows kernel. Docker CLI là giao diện điều khiển; nơi thực thi container phải được kiểm tra riêng.

## 3. Windows container và hai chế độ isolation

Windows container dành cho ứng dụng cần **Windows user space/API**, ví dụ ứng dụng phụ thuộc Windows PowerShell, Windows service/API hoặc một số workload .NET Framework. Không phải ứng dụng Windows nào cũng phù hợp để đóng container; các phần mềm yêu cầu giao diện desktop tương tác hay thành phần kernel/driver đặc biệt có thể không đáp ứng mô hình Windows container.

Microsoft cung cấp một số nhóm Windows base image với phạm vi API khác nhau:

| Base image | Đặc điểm thường gặp | Khi nào cân nhắc |
| --- | --- | --- |
| **Nano Server** | Gọn, diện API Windows tối thiểu | Ứng dụng tương thích với Nano Server, dịch vụ .NET hiện đại có image hỗ trợ |
| **Server Core** | Nhiều thành phần và Windows API hơn Nano Server | Ứng dụng Windows cần khả năng tương thích cao hơn; nhiều workload .NET Framework |
| **Windows / Windows Server** | Phạm vi thành phần hệ điều hành rộng hơn nhưng image lớn hơn | Chỉ dùng khi ứng dụng thật sự cần các API hoặc thành phần có trong image này |

Không chọn base image chỉ theo dung lượng: cần xác minh ứng dụng có sử dụng các API, thư viện và dịch vụ mà image cung cấp hay không. Tag như `ltsc2022` hoặc `ltsc2025` thể hiện dòng phiên bản Windows tương ứng, có ý nghĩa quan trọng đối với khả năng chạy trên host.

### 3.1. Process isolation

Ở chế độ **process isolation**, Windows container chia sẻ kernel Windows với host. Windows sử dụng các cơ chế cô lập tiến trình, hệ thống tệp, registry, network và tài nguyên. Mô hình này thường có chi phí chạy thấp hơn Hyper-V isolation, nhưng **mức độ tương thích phiên bản host/image chặt chẽ** vì kernel được chia sẻ.

Chỉ chạy ví dụ sau trên Docker Engine đã cấu hình **Windows containers** và Windows host hỗ trợ image Windows Server 2022 ở chế độ process isolation:

```powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
```

Nếu host Windows hoặc bản dựng không nằm trong tổ hợp được hỗ trợ, container có thể không khởi tạo được. Không nên thử khắc phục bằng cách thêm `--privileged` hay sửa Dockerfile tùy tiện; trước hết phải kiểm tra phiên bản host, base image và isolation mode.

### 3.2. Hyper-V isolation

Ở chế độ **Hyper-V isolation**, mỗi Windows container chạy bên trong một **utility VM được tối ưu hóa** với Windows kernel riêng. Cách này tạo ranh giới cô lập mạnh hơn so với process isolation và cho phép **nhiều tổ hợp phiên bản host/image** hơn.

```powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
```

Lệnh yêu cầu Windows host phù hợp, chức năng Hyper-V/ảo hóa được bật và tổ hợp host/image nằm trong **ma trận được Microsoft hỗ trợ**. Hyper-V isolation không có nghĩa là bất kỳ image Windows đời nào cũng chạy được trên bất kỳ host Windows nào. Nó cũng **không biến image Linux thành Windows image**.

| Tiêu chí | Windows process isolation | Windows Hyper-V isolation |
| --- | --- | --- |
| Kernel Windows | Chia sẻ kernel của host | Có kernel Windows riêng trong utility VM |
| Mức độ cô lập | Cô lập ở mức tiến trình và tài nguyên | Thêm ranh giới máy ảo |
| Tương thích phiên bản | Phụ thuộc chặt vào ma trận host/image | Thường linh hoạt hơn, vẫn có giới hạn hỗ trợ |
| Chi phí khởi tạo/tài nguyên | Thường thấp hơn | Thường cao hơn do lớp VM |
| Điều kiện vận hành | Windows container host và phiên bản tương thích | Ngoài điều kiện Windows container host còn cần khả năng Hyper-V/ảo hóa |

**Không đánh đồng Hyper-V isolation với Docker Desktop chạy Linux containers trong WSL 2.** Cả hai đều liên quan đến môi trường ảo hóa, nhưng một bên cô lập **Windows container** bằng Windows kernel riêng, bên kia cung cấp **Linux kernel** để chạy Linux container.

## 4. Ma trận tương thích theo hệ điều hành host

| Nơi Docker Engine thực thi container | Linux image | Windows image | Giải thích |
| --- | --- | --- | --- |
| Linux host native | **Có**, nếu CPU/runtime tương thích | **Không** theo cách chạy container native thông thường | Linux kernel không cung cấp Windows kernel ABI |
| Windows Docker Desktop, chế độ **Linux containers** | **Có**, trong backend Linux phù hợp | **Không** trên daemon Linux đang chọn | CLI chạy trên Windows nhưng daemon/container nằm ở Linux environment |
| Windows host, chế độ **Windows containers** | **Không** trên daemon Windows đang chọn | **Có điều kiện**, theo edition, image version, CPU và isolation mode | Windows kernel/API và ma trận tương thích quyết định khả năng chạy |
| macOS với Docker Desktop | **Có**, trong Linux VM/backend được hỗ trợ | **Không** theo cơ chế native của Docker Desktop | macOS không cung cấp Windows kernel |
| Kubernetes cluster có Linux node và Windows node | Linux image trên Linux node | Windows image trên Windows node tương thích | Bộ lập lịch phải đặt workload lên đúng loại node và đáp ứng các ràng buộc build/arch |

Từ “có” trong bảng nghĩa là **có thể chạy khi cấu hình và phần cứng đáp ứng yêu cầu**, không bảo đảm mọi image hoặc mọi tính năng ứng dụng đều tương thích. Ví dụ, một image Linux cần CPU `amd64` không mặc nhiên chạy native trên node `arm64`.

### Windows Desktop: chuyển chế độ không chuyển đổi image

Trong Docker Desktop trên Windows, người dùng có thể chọn **Switch to Linux containers** hoặc **Switch to Windows containers** nếu phiên bản Windows, cách cài đặt và môi trường đáp ứng điều kiện. Docker Desktop hiện hỗ trợ Windows containers ở **all-users installation**; cài đặt per-user không cung cấp chức năng đó. Các tùy chọn trong giao diện có thể khác nhau theo phiên bản.

Chuyển chế độ nghĩa là đổi **Docker daemon/backend mà CLI đang kết nối đến**. Nó không làm cho một Linux image trở thành Windows image, cũng không sửa mã nguồn hoặc dependency của ứng dụng.

Trước khi chạy ví dụ, dùng:

```bash
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'
```

Kết quả `linux/amd64` có nghĩa là **Docker Engine đang chọn** báo OS type Linux và CPU architecture `amd64`; không đủ để kết luận hệ điều hành của laptop là Linux. Một máy Windows có backend Linux cũng trả về OS type `linux`.

## 5. Vì sao phiên bản Windows host và image lại quan trọng?

Linux kernel thường có chính sách tương thích user-space ở mức nhất định, nhờ đó các image từ nhiều bản phân phối có thể dùng chung Linux host. Windows có ràng buộc khác: **Windows user mode và kernel mode liên kết chặt hơn**, nên base image Windows và host phải tuân thủ quy tắc tương thích cụ thể.

Ví dụ Windows version `10.0.20348.2402` có thể được tách thành `major.minor.build.revision`:

- `10.0` là major/minor.
- `20348` là build, gắn với dòng Windows Server 2022.
- `2402` là revision, phản ánh một mức cập nhật.

Với **Windows process isolation**, quy tắc cơ bản là phiên bản Windows container image phải phù hợp với phiên bản Windows host. Microsoft có **ngoại lệ được hỗ trợ** và những quy tắc riêng về build/revision, vì vậy không dùng một câu “phải giống toàn bộ số phiên bản” cho mọi trường hợp.

| Tình huống minh họa | Process isolation | Hyper-V isolation | Lý do |
| --- | --- | --- | --- |
| Windows Server 2022 host + image `ltsc2022` | Được hỗ trợ | Được hỗ trợ | Cùng dòng Windows Server 2022 |
| Windows Server 2022 host + image `ltsc2019` | Không được hỗ trợ | Được hỗ trợ | Khác build; Hyper-V cung cấp kernel phù hợp cho image |
| Windows Server 2025 host + image `ltsc2022` | Được hỗ trợ theo ma trận hiện hành | Được hỗ trợ | Trường hợp được Microsoft liệt kê cho Windows Server 2025 |
| Windows Server 2019 host + image `ltsc2022` | Không được hỗ trợ | Không được hỗ trợ | Host cũ hơn không đáp ứng tổ hợp này |

Đối với **Windows Server 2016**, khác *revision* giữa host và image có thể làm container không khởi động được. Từ Windows Server 2019 (dòng 1809) trở đi, cùng build nhưng khác revision **không nhất thiết cần trùng tuyệt đối**. Riêng Windows client như Windows 11 có các ngoại lệ/điều kiện khác; đừng tự suy rộng quy tắc Windows Server cho Windows 10/11.

> **Nguồn quyết định khi triển khai thật:** kiểm tra bảng [Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility) của Microsoft theo **phiên bản host cụ thể** và **isolation mode**. Bảng có thể được cập nhật theo vòng đời hỗ trợ Windows.

### Lấy version thực tế thay vì đoán từ tên tag

Trên Windows host, dùng PowerShell để lấy phiên bản OS:

```powershell
[System.Environment]::OSVersion.Version
Get-ComputerInfo | Select-Object WindowsProductName, OsVersion, OsBuildNumber
```

Sau khi đã pull image, kiểm tra metadata (lệnh chạy trên shell có Docker CLI):

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}} OSVersion={{.OsVersion}}' mcr.microsoft.com/windows/servercore:ltsc2022
```

Trường `OsVersion` đặc biệt hữu ích với image Windows. Nếu chưa pull được vì engine đang ở Linux mode, có thể kiểm tra thông tin từ registry hoặc đổi sang Windows container backend hợp lệ rồi thực hiện. Tag `ltsc2022` là dấu hiệu về dòng OS, nhưng khi xử lý lỗi tương thích nên kiểm tra **metadata cụ thể của image** và ma trận hỗ trợ thay vì chỉ nhìn tên image.

## 6. Tương thích nền tảng còn bao gồm kiến trúc CPU và thư viện

Một nền tảng image thường được mô tả bởi dạng:

```text
<os>/<architecture>[/<variant>]
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

| Yếu tố | Ví dụ | Hậu quả khi không tương thích |
| --- | --- | --- |
| **OS/kernel ABI** | `linux` so với `windows` | Tiến trình không dùng được API/system call của kernel đích |
| **CPU architecture** | `amd64` so với `arm64` | Binary không được CPU thực thi native; có thể gặp `exec format error` |
| **CPU feature/variant** | ARM variant, tập lệnh AVX trên x86 | Binary đòi hỏi tập lệnh mà CPU không có sẽ lỗi khi chạy |
| **User-space ABI** | `glibc` so với `musl` trong các Linux image | Binary liên kết động có thể thiếu loader/thư viện, dù đều là Linux |
| **Windows build/API** | `ltsc2019`, `ltsc2022`, `ltsc2025` | Process isolation có thể bị chặn vì host/image Windows không hỗ trợ nhau |
| **Runtime và quyền hệ thống** | Linux capabilities, Windows API, user/ACL | Ứng dụng có thể chạy nhưng thiếu quyền hoặc chức năng cần thiết |

### 6.1. Multi-platform image hoạt động như thế nào?

Registry có thể lưu một **image index/manifest list** trỏ tới các image riêng cho từng nền tảng. Cùng một tên image như `example.com/team/api:1.0` có thể bao gồm cả `linux/amd64` và `linux/arm64`. Khi pull, Docker chọn biến thể phù hợp với nền tảng mà **daemon** đang dùng nếu registry cung cấp biến thể tương ứng.

```mermaid
flowchart TD
    T["registry.example.com/api:1.0"] --> I["Image index / manifest list"]
    I --> A["linux/amd64: manifest + layers"]
    I --> B["linux/arm64: manifest + layers"]
    I --> C["windows/amd64: manifest + layers, OS version"]
    A --> D["Linux x86-64 environment"]
    B --> E["Linux ARM64 environment"]
    C --> F["Compatible Windows environment"]
```

**Một tag chung không có nghĩa là một binary dùng được ở mọi nơi**: mỗi manifest trỏ đến artifact được build cho môi trường của nó. Image index chỉ hỗ trợ **lựa chọn biến thể**; nó không tự biến một image Linux thành Windows image.

Xem nền tảng của image trên registry khi hỗ trợ manifest index:

```bash
docker buildx imagetools inspect alpine:latest
```

Xem nền tảng của image đã có trong local image store:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:latest
```

**Chú ý:** `docker image inspect` thông thường mô tả một image cụ thể đang có ở local; `docker buildx imagetools inspect` hữu ích để thấy nhiều biến thể được registry công bố. Các tag `latest` trong ví dụ chỉ tiện thử nghiệm, không thích hợp để bảo đảm tính lặp lại của bản phát hành.

### 6.2. Cờ `--platform` làm được gì?

```bash
# Chọn đúng biến thể Linux amd64 nếu image có hỗ trợ:
docker run --rm --platform linux/amd64 alpine:latest uname -m
```

`--platform` yêu cầu nền tảng của image/container. Nó **không cài hệ điều hành khác**. Nếu máy sử dụng `arm64`, việc chạy binary `amd64` chỉ thành công khi môi trường có cơ chế giả lập phù hợp, chẳng hạn QEMU cho Linux; nếu không có, có thể gặp lỗi kiến trúc. Giả lập cũng có chi phí hiệu năng và không tương đương chạy native.

Đặc biệt, `--platform windows/amd64` trên daemon Linux **không tự khởi tạo Windows kernel**. Tương tự, một manifest `linux/amd64` không thể chạy như Windows process container trên daemon Windows.

### 6.3. BuildKit/Buildx tạo image đa kiến trúc

Khi ứng dụng và Dockerfile hỗ trợ cả hai kiến trúc, có thể dùng Buildx:

```bash
# Thay registry.example.com/team/api:1.0 bằng image có quyền push thực tế.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
```

Lệnh này yêu cầu builder có năng lực build các nền tảng được chỉ định, image store/registry thích hợp và quyền push. Build có thể dùng builder native, cross-compilation hoặc giả lập tùy cấu hình. Chỉ khai báo hai platform **không bảo đảm code, dependency nhị phân và các bước `RUN` tương thích cả hai kiến trúc**.

Việc build cùng lúc image **Linux và Windows** phức tạp hơn build nhiều kiến trúc Linux: cần môi trường build thích hợp cho từng OS, Dockerfile/base image tương thích và cấu hình builder hỗ trợ. Không nên mặc định một Linux builder có thể tạo/chạy image Windows chỉ bằng cờ `--platform`.

## 7. Dockerfile cho Linux và Windows không dùng chung tùy ý

### 7.1. Ví dụ Dockerfile Linux

```dockerfile
FROM python:3.13-slim

WORKDIR /app
COPY app.py ./app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
```

Image có **Linux user space**; ứng dụng cần tương thích với Python/runtime và các thư viện trong image. File này không tạo ra image Windows dù được build bằng Docker CLI trên một laptop Windows dùng Linux backend.

### 7.2. Ví dụ Dockerfile Windows

```dockerfile
# escape=`
FROM mcr.microsoft.com/windows/servercore:ltsc2022

WORKDIR C:\app
COPY start.cmd C:\app\start.cmd
CMD ["cmd.exe", "/S", "/C", "C:\\app\\start.cmd"]
```

Ví dụ yêu cầu một file `start.cmd` hợp lệ ở thư mục build và một môi trường build Windows container tương thích. Dòng `FROM` xác định **Windows base image**; không thể chạy image này trên Docker Engine Linux. Khi đóng gói ứng dụng thực, cần xác định rõ Windows base image có cung cấp đúng API/framework ứng dụng yêu cầu hay không.

Một số điểm cần kiểm tra khi chuyển Dockerfile giữa hai môi trường:

| Khía cạnh | Linux container | Windows container |
| --- | --- | --- |
| Đường dẫn | `/app/config.json` | `C:\app\config.json` hoặc đường dẫn theo cú pháp Windows |
| Shell mặc định phổ biến | `/bin/sh -c` | `cmd /S /C` với Dockerfile Windows khi không cấu hình lại |
| File thực thi | ELF Linux, script có shebang phù hợp | PE Windows, `.exe`, `.cmd` hoặc PowerShell khi image cung cấp |
| User/permission | UID/GID, mode bit, Linux capabilities | Windows user, ACL, registry và các quyền theo môi trường Windows |
| Base image | `alpine`, `debian`, `ubuntu`, runtime Linux | `nanoserver`, `servercore`, runtime Windows phù hợp |

**Cần chú ý cú pháp:** đường dẫn Windows có dấu `\`, và các lệnh trong Dockerfile phụ thuộc shell đang dùng. Trong ví dụ, chỉ thị `escape` ở đầu Dockerfile chọn dấu backtick làm ký tự escape của parser để giữ nguyên dấu gạch chéo ngược trong đường dẫn Windows; chuỗi JSON ở `CMD` vẫn phải escape dấu `\` theo cú pháp JSON. Cấu hình `COPY`, `RUN` và `CMD` cần được kiểm tra trên nền tảng thực, không chỉ qua bước phân tích cú pháp.

## 8. Docker Compose và Kubernetes phải triển khai đúng loại node

### 8.1. Compose không tự cung cấp kernel khác

Compose có thể chỉ định platform:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    platform: linux/amd64
```

Trường `platform` giúp chọn biến thể image và yêu cầu nền tảng tương ứng. Nếu Docker Engine đang dùng Windows container backend, cấu hình trên **không biến backend thành Linux**. Nếu đang chạy Linux ARM64, `linux/amd64` có thể cần cơ chế giả lập và cần cân nhắc hiệu năng. Với production, ưu tiên build image native cho nền tảng host khi khả thi.

### 8.2. Kubernetes mixed-OS cluster

Kubernetes có thể có node Linux và Windows, nhưng **mỗi Pod phải được chạy trên node hỗ trợ loại container của nó**. Khi lập lịch, cần xét cả OS, CPU architecture và các yêu cầu dành riêng cho Windows version. Ví dụ một Pod Linux:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: linux-example
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  containers:
    - name: web
      image: nginx:stable
```

Ví dụ Pod Windows, chỉ dùng khi cluster có Windows node và image/OS version phù hợp:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: windows-example
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    kubernetes.io/arch: amd64
  containers:
    - name: test
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      command: ["cmd.exe", "/S", "/C", "ping -t 127.0.0.1"]
```

Hai manifest chỉ minh họa việc **chọn node theo OS**. Manifest Windows còn phải ràng buộc đúng Windows build (ví dụ qua node label mà cluster hỗ trợ) và các thuộc tính workload theo tài liệu Kubernetes/Windows node; nhãn `kubernetes.io/os: windows` **một mình chưa bảo đảm** image Windows chạy được trên node có build bất kỳ. Chế độ triển khai do cloud cung cấp cũng có thể chỉ hỗ trợ một số OS/architecture nhất định.

## 9. Chẩn đoán lỗi không tương thích theo quy trình

Khi container không pull được, không khởi động hoặc chạy rồi thoát, đừng mặc định lỗi thuộc mã ứng dụng. Hãy xác minh các tầng từ ngoài vào trong:

1. **Daemon đang chạy ở OS mode nào?** Kiểm tra `docker context show` và `docker info --format '{{.OSType}}/{{.Architecture}}'`.
2. **Image có biến thể nào?** Kiểm tra image index từ registry bằng `docker buildx imagetools inspect IMAGE`, hoặc inspect image đã pull.
3. **OS và CPU architecture có khớp không?** Phân biệt lỗi `linux`/`windows` với lỗi `amd64`/`arm64`.
4. **Nếu là Windows image, base image và host version có tương thích không?** Tra bảng Microsoft theo process/Hyper-V isolation. Kiểm tra cả yêu cầu Hyper-V nếu định dùng mode này.
5. **Nếu container khởi động được, user space và ứng dụng có phù hợp không?** Kiểm tra runtime, thư viện động, quyền, path, entrypoint, network và volume.

Các lệnh gợi ý:

```bash
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx imagetools inspect IMAGE
docker image inspect --format '{{.Os}}/{{.Architecture}} OSVersion={{.OsVersion}}' IMAGE
docker ps -a
docker logs CONTAINER
docker inspect CONTAINER
```

`IMAGE` và `CONTAINER` là tên/ID cần thay; một số lệnh chỉ chạy được khi image hoặc container đã tồn tại. Nếu lỗi xảy ra **trước khi container được tạo**, `docker logs` không thể giúp: cần đọc thông báo lỗi từ `docker pull`, `docker run` hoặc hệ thống điều phối.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `no matching manifest for ...` | Tag không có biến thể OS/arch được yêu cầu | Kiểm tra manifest list; chọn image đúng platform hoặc build thêm biến thể |
| `image operating system windows cannot be used on this platform` hoặc lỗi OS tương tự | Đang dùng Linux daemon cho Windows image, hay ngược lại | Xác định Docker context/backend; dùng đúng Windows hoặc Linux environment |
| `exec format error` | Binary/entrypoint khác CPU architecture, script thiếu shebang hoặc format không phù hợp | Inspect platform; xem file thực thi và shebang; build/pull đúng architecture |
| Windows container báo host và image OS không tương thích | Sai Windows build hoặc tổ hợp isolation mode không hỗ trợ | So sánh OS version, Windows base image; tra ma trận; cân nhắc Hyper-V khi được hỗ trợ |
| Windows container khởi động nhưng chương trình báo thiếu DLL/API | Base image quá gọn hoặc app cần thành phần Windows khác | Xác minh dependency; chọn Server Core/image tương thích và build lại |
| Linux app chạy trên Debian image nhưng lỗi trên Alpine | Binary phụ thuộc `glibc`, loader hoặc thư viện không có trong Alpine/musl | Dùng base image phù hợp hoặc build binary tương thích môi trường đích |
| Chạy được trên laptop nhưng fail trên ARM server | Registry chỉ có `linux/amd64`, hoặc binary phụ thuộc instruction set khác | Phát hành `linux/arm64`; kiểm tra bằng image index và chạy thử native |
| Container chạy nhưng mount/config lỗi | Path separator, filesystem semantics, permissions, line endings khác OS | Kiểm tra bind mount, encoding, ACL, đường dẫn, CRLF/LF và quyền user |

### Phân tích tình huống 1: Windows laptop pull image Linux

Một lập trình viên mở PowerShell và chạy `docker run nginx`. Lệnh thành công dù Windows không có Linux kernel native. Đường đi thực tế: **PowerShell → Docker CLI → Docker Desktop Linux backend → Linux kernel → Linux container**. Nếu chuyển sang Windows container backend và thử lại cùng Linux image, việc chạy sẽ thất bại vì backend được chọn không hỗ trợ image Linux đó.

### Phân tích tình huống 2: Windows Server 2022 chạy image `ltsc2019`

Ứng dụng Windows build trên Server Core `ltsc2019`, được đưa sang host Windows Server 2022. Ở **process isolation**, đây là tổ hợp không được hỗ trợ; thử `--isolation=hyperv` có thể là hướng hợp lệ nếu host đáp ứng yêu cầu. Giải pháp bền vững khác là nâng base image, rebuild và kiểm thử ứng dụng với `ltsc2022`; không đổi tag một cách hình thức.

### Phân tích tình huống 3: CI x86-64, production ARM64

CI build image `linux/amd64` và push một tag duy nhất. Node production `linux/arm64` pull image sẽ không có biến thể phù hợp, hoặc dùng giả lập nếu môi trường hỗ trợ. Cần thiết kế pipeline BuildKit/Buildx tạo `linux/amd64` và `linux/arm64`, kiểm thử mỗi biến thể, rồi xuất image index tới registry. Việc chạy ổn định trên ARM64 cần kiểm tra cả dependency và hiệu năng thực tế.

## 10. Những khác biệt cần tính trong thiết kế bảo mật và vận hành

Ranh giới hệ điều hành ảnh hưởng trực tiếp tới bảo mật, tài nguyên và quy trình phát hành:

- **Cập nhật kernel:** Linux container thừa hưởng kernel của Linux host/backend; cập nhật các gói trong image không thay cho vá kernel host. Windows process container cũng phụ thuộc Windows host kernel; khi dùng Hyper-V isolation, cần quản lý cả image và thành phần host theo chính sách cập nhật tương ứng.
- **Quyền tối thiểu:** Linux ưu tiên tránh chạy root, giới hạn capabilities, seccomp/LSM phù hợp. Windows sử dụng tài khoản/quyền và ACL theo mô hình Windows; không bê nguyên lệnh `chmod`, `setcap` hoặc UID/GID sang Windows Dockerfile.
- **Mount và volume:** khác nhau về cú pháp path, phân quyền, case sensitivity và metadata filesystem. Khi chuyển môi trường cần kiểm thử bind mount, file share và dữ liệu bền vững.
- **Resource limits:** cả Linux và Windows containers hỗ trợ một số giới hạn tài nguyên nhưng cách thực thi và tính năng cụ thể tùy OS/backend/isolation mode. Tham số tương đương về tên chưa chắc có cùng hành vi.
- **Supply chain:** base image Linux và Windows có chu kỳ cập nhật, CVE, kích thước và nguồn phát hành khác nhau. Cần quét đúng biến thể image, ghim digest phù hợp, quản lý tag và kiểm tra khả năng khôi phục/rollback theo OS.
- **CI/CD:** builder và runner phải hỗ trợ target OS/arch; pipeline test trên Linux không xác nhận ứng dụng Windows container hoạt động. Image multi-arch nên được kiểm thử trên host native đại diện cho sản xuất.

## 11. Chọn Linux hay Windows container?

| Nhu cầu | Gợi ý lựa chọn | Vì sao |
| --- | --- | --- |
| API mới viết bằng Go, Java, Node.js, Python hoặc .NET hiện đại và tương thích Linux | **Linux container** | Hệ sinh thái base image đa dạng, triển khai thuận tiện trên phần lớn hạ tầng Linux |
| Ứng dụng phụ thuộc Windows API hoặc .NET Framework chỉ được hỗ trợ trên Windows | **Windows container** sau khi kiểm chứng dependency | Cần Windows user space và kernel tương thích |
| Máy Windows dùng để phát triển ứng dụng chạy Linux trên production | **Docker Desktop Linux containers** | Môi trường chạy tương đồng hơn với production Linux |
| Windows Server production với workload Windows | **Windows container host** đúng version; cân nhắc isolation mode | Phù hợp Windows API và yêu cầu vận hành phiên bản host/image |
| Ứng dụng phải chạy trên cả AMD64 và ARM64 | **Multi-platform image** và kiểm thử từng biến thể | Đúng CPU architecture, tránh phụ thuộc vào giả lập |
| Cần trộn ứng dụng Linux và Windows trong một hệ thống lớn | **Các node/môi trường phù hợp cho từng OS** | Mỗi container vẫn cần kernel và cấu hình tương thích |

Đừng quyết định chỉ vì máy lập trình đang dùng Windows hay Linux. Câu hỏi quan trọng là **ứng dụng phụ thuộc vào API hệ điều hành nào**, môi trường production dùng **OS/kernel và kiến trúc nào**, và đội ngũ có thể vận hành/cập nhật nền tảng đó hay không.

## 12. Bài tập kiểm tra và gợi ý đáp án

1. Một image `ubuntu:24.04` chạy trên Docker Desktop ở máy Windows. Nó dùng kernel Linux hay kernel Windows? Kernel đó đến từ đâu?
2. Vì sao image Server Core `ltsc2019` không thể mặc nhiên chạy ở process isolation trên Windows Server 2022, dù cả hai đều là Windows?
3. `--platform linux/amd64` có giúp Docker Engine Linux chạy image `windows/amd64` không? Giải thích.
4. Khi chuyển từ `debian` sang `alpine`, app báo thiếu dynamic loader. Đây là lỗi kernel, OS/arch hay user-space ABI?
5. Node Kubernetes Linux `arm64` có thể chạy Pod từ image `linux/amd64` không? Cần kiểm tra điều kiện nào và nên cải thiện pipeline ra sao?
6. Đội phát triển có image Windows `ltsc2022` và hai host Windows Server 2019, Windows Server 2022. Hãy chọn host/mode thích hợp theo ma trận hỗ trợ.

**Gợi ý đáp án:**

1. Dùng **Linux kernel** của backend Linux/VM mà Docker Desktop cung cấp; không dùng Windows NT kernel của laptop.
2. **Process isolation chia sẻ kernel Windows host** và bị ràng buộc bởi ma trận version; Windows Server 2022 + image `ltsc2019` không được hỗ trợ ở chế độ này.
3. **Không.** `--platform` chọn biến thể image/CPU; nó không cung cấp Windows kernel cho Linux daemon.
4. Đây là **khác biệt user-space ABI/runtime library**, ví dụ `glibc` và `musl`, dù cả hai image đều chạy Linux.
5. Native thì không nếu chỉ có binary `amd64`; có thể cần giả lập với giới hạn tương ứng. Nên build/test và push biến thể `linux/arm64` vào image index.
6. Windows Server 2022 hỗ trợ `ltsc2022` ở process/Hyper-V isolation. Windows Server 2019 không hỗ trợ `ltsc2022` trong cả hai mode theo ma trận Microsoft; phải đổi host hoặc xây lại image tương thích.

## Tài liệu tham khảo chính thức

- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): cách định nghĩa platform, image index, BuildKit/Buildx và điều kiện build nhiều nền tảng.
- [Docker Docs — Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/): backend Linux/Windows, điều kiện cài đặt và chuyển chế độ.
- [Docker Docs — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): cách Linux containers hoạt động với Docker Desktop trên Windows.
- [Microsoft Learn — Isolation modes](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container): process isolation và Hyper-V isolation.
- [Microsoft Learn — Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility): ma trận host/image Windows theo phiên bản.
- [Microsoft Learn — Windows container requirements](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/system-requirements): điều kiện host Windows và ảo hóa.

Khi phát hành ứng dụng, cần kiểm tra **đồng thời OS/kernel, Windows build nếu có, CPU architecture, user-space ABI và chức năng runtime**. Kiểm tra metadata image cùng môi trường thực thi trước khi đổi Dockerfile hoặc lệnh triển khai sẽ giúp loại trừ nhanh những lỗi tương thích khó nhận thấy.
