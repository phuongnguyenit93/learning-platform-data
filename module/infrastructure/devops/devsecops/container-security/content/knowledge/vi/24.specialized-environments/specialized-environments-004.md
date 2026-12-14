# Process isolation và Hyper-V isolation trên Windows

> **Bối cảnh:** Bài học thuộc chương **Môi trường đặc thù** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload, từ thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry đến giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này tập trung vào hai chế độ cô lập của **Windows containers**: **process isolation** và **Hyper-V isolation**.

**Nguyên tắc cốt lõi:** Process isolation dùng các ranh giới container của Windows nhưng **chia sẻ kernel của host**; Hyper-V isolation đặt container trong một **utility virtual machine (VM) nhẹ với kernel riêng**, tạo thêm ranh giới hypervisor. Hyper-V isolation tăng mức cô lập và linh hoạt hơn về tương thích phiên bản hệ điều hành, đổi lại cần tài nguyên và điều kiện hạ tầng cao hơn. Chọn chế độ phải dựa trên threat model, độ tin cậy của workload, tương thích image/host, nền tảng orchestration và chi phí vận hành.

> **Phạm vi an toàn:** Tất cả tên host, image tag, digest, service, domain và đường dẫn dưới đây là ví dụ. Chỉ thử trên Windows Server/cluster lab được cấp quyền. Không mount Docker/Containerd runtime socket, named pipe quản trị hoặc host filesystem nhạy cảm vào container để thử. Không bật Hyper-V role, thay CNI hoặc đổi isolation mode trên host production khi chưa có change plan.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích Windows container, host OS, base image, container runtime và các thành phần Host Compute Service/Host Network Service ở mức cần thiết.
2. Mô tả process isolation, container silo và lý do các container process-isolated vẫn chia sẻ kernel host.
3. Mô tả Hyper-V isolation, utility VM, kernel boundary và trade-off về bảo mật, hiệu năng, bộ nhớ, startup.
4. So sánh hai chế độ theo threat model, tenant trust, workload type, compatibility và operational complexity.
5. Xác minh Windows host build, container image OS version, architecture và compatibility matrix trước khi chạy.
6. Dùng Docker CLI trên Windows để chỉ định `--isolation=process` hoặc `--isolation=hyperv` và xác minh chế độ container thực tế.
7. Nhận biết yêu cầu về Hyper-V/hardware virtualization/nested virtualization và giới hạn của managed hosts.
8. Áp dụng least privilege cho Windows container user, filesystem ACL, volume, named pipe, network và domain authentication.
9. Phân biệt Windows HostProcess container trên Kubernetes với process isolation và Hyper-V isolation.
10. Thiết kế Windows container image, patching, SBOM, vulnerability scanning và release gates.
11. Thu thập bằng chứng runtime, HCS/HNS/containerd events và xử lý lỗi isolation/compatibility.
12. Thực hiện các lab an toàn để kiểm tra isolation mode, image compatibility, quyền user, volume và ranh giới host.

## 2. Tình huống mở đầu: cùng một image, hai mức ranh giới

Một nhóm vận hành Windows Server container cho ứng dụng xử lý tài liệu. Họ chạy nhiều container trên cùng một Windows Server host. Có hai nhóm workload:

- **Nhóm A:** Dịch vụ nội bộ do một team tin cậy phát triển, image được ký, kiểm thử và kiểm soát release.
- **Nhóm B:** Worker chạy plugin hoặc mã xử lý do đối tác cung cấp; đầu vào và mã thực thi có mức tin cậy thấp hơn.

Nếu cả hai nhóm đều chạy process isolation, container có ranh giới process/filesystem/network riêng nhưng vẫn chia sẻ kernel host. Một lỗ hổng kernel có thể làm tăng rủi ro vượt ranh giới giữa container và host. Nếu chuyển toàn bộ workload sang Hyper-V isolation, mức cô lập kernel tốt hơn nhưng có thể tăng footprint, startup time và yêu cầu virtualization.

**Thiết kế phù hợp thường là lựa chọn theo trust boundary:** workload tin cậy có thể dùng process isolation trên host được harden; workload ít tin cậy hoặc cần tách kernel mạnh hơn nên được đánh giá cho Hyper-V isolation hoặc một compute boundary riêng. Mọi lựa chọn vẫn cần image hygiene, least privilege, network restrictions và runtime monitoring.

## 3. Thuật ngữ và kiến trúc Windows containers

### 3.1. Các thành phần

| Thành phần | Vai trò |
|---|---|
| Windows container image | Filesystem/user-mode layers và metadata dùng để tạo container |
| Container host | Windows Server/Windows machine chạy container workloads |
| Container runtime | Docker Engine hoặc containerd, điều phối vòng đời container |
| Host Compute Service (HCS) | Windows service/API quản lý compute systems, bao gồm container/utility VM |
| Host Network Service (HNS) | Thành phần Windows quản lý network objects/endpoints cho container networking |
| Process isolation | Chạy container trong process silo, chia sẻ kernel host |
| Hyper-V isolation | Chạy container bên trong lightweight utility VM, có kernel riêng |
| Base image | Nền OS image như Server Core hoặc Nano Server |
| Utility VM | VM tối ưu hóa cho container isolation, không phải VM desktop đầy đủ |

Chi tiết triển khai HCS/HNS có thể thay đổi theo Windows release và container runtime. Người vận hành nên dùng tài liệu tương ứng với host/container versions thay vì phụ thuộc vào một đường dẫn log hoặc internal implementation cố định.

### 3.2. Windows container không phải Windows VM đầy đủ

Windows container image không mang theo một guest kernel đầy đủ như VM thông thường. Trong process isolation, container dùng kernel host. Trong Hyper-V isolation, Windows tạo utility VM nhẹ làm kernel boundary riêng cho container. Vì vậy cần phân biệt:

- **Image:** user-mode files và ứng dụng.
- **Host kernel:** kernel Windows đang chạy trên máy host.
- **Utility VM kernel:** kernel riêng được dùng khi Hyper-V isolation.
- **Container process:** ứng dụng và tiến trình bên trong container.

### 3.3. Sơ đồ process isolation

~~~text
Windows Server Host
+------------------------------------------------------+
| Host Windows Kernel                                  |
|                                                      |
|  +-------------------+   +-------------------+       |
|  | Container A       |   | Container B       |       |
|  | Process silo      |   | Process silo      |       |
|  | - process view    |   | - process view    |       |
|  | - registry view   |   | - registry view   |       |
|  | - filesystem view |   | - filesystem view |       |
|  +-------------------+   +-------------------+       |
|            Shared host kernel and drivers            |
+------------------------------------------------------+
~~~

Mỗi container có các view và ranh giới tài nguyên riêng, nhưng kernel và nhiều thành phần host-level vẫn là điểm dùng chung.

### 3.4. Sơ đồ Hyper-V isolation

~~~text
Physical / Virtual Windows Host
+------------------------------------------------------+
| Host OS + Hypervisor                                 |
|                                                      |
|  +----------------------+  +----------------------+  |
|  | Utility VM A         |  | Utility VM B         |  |
|  | Guest Windows Kernel |  | Guest Windows Kernel |  |
|  |  +----------------+  |  |  +----------------+  |  |
|  |  | Container A    |  |  |  | Container B    |  |  |
|  |  | App + layers   |  |  |  | App + layers   |  |  |
|  |  +----------------+  |  |  +----------------+  |  |
|  +----------------------+  +----------------------+  |
|                                                      |
| Host kernel is separated from container guest kernel |
+------------------------------------------------------+
~~~

Đây là sơ đồ khái niệm; cách runtime nhóm containers/utility VMs và cấu hình thực tế phụ thuộc nền tảng/version.

## 4. Process isolation hoạt động như thế nào?

### 4.1. Container silo

Process isolation dùng cơ chế container của Windows để tạo một process silo với các ranh giới như:

- Process namespace và process lifecycle.
- Registry view và filesystem view.
- Network endpoint/configuration theo container networking.
- Job/resource controls và container-specific object visibility.
- User-mode environment được ghép từ Windows base image.

Những ranh giới này giúp container không nhìn thấy toàn bộ môi trường user-mode của host như một process thông thường. Tuy nhiên, container vẫn sử dụng kernel Windows host và driver stack dùng chung.

### 4.2. Hệ quả bảo mật của shared kernel

Nếu attacker khai thác được một lỗ hổng kernel/driver hoặc một đường host-level control, rủi ro có thể vượt khỏi process silo. Vì vậy process isolation không phải lựa chọn lý tưởng để coi các workload hoàn toàn không tin cậy là các tenant độc lập có kernel boundary.

Các kiểm soát cần có:

1. Cập nhật Windows host và driver theo security servicing cadence.
2. Chạy container bằng user ít đặc quyền.
3. Hạn chế host mounts, device access và named pipes.
4. Không chạy container từ image không rõ nguồn gốc.
5. Hạn chế quyền quản trị host và quyền điều khiển container runtime.
6. Chia workload theo host/cluster trust zone nếu mức độ tin cậy khác nhau đáng kể.

### 4.3. Ưu điểm của process isolation

- Startup và resource overhead thường thấp hơn Hyper-V isolation.
- Tận dụng trực tiếp kernel host và container process model.
- Phù hợp với workload Windows tin cậy, được kiểm soát cùng host.
- Đơn giản hơn về vận hành khi image/host OS compatibility đã được đảm bảo.

### 4.4. Giới hạn

- Chia sẻ kernel với host.
- Phụ thuộc chặt vào tương thích host OS và container image version/build.
- Không tạo một kernel boundary riêng cho workload.
- Rủi ro host compromise có thể ảnh hưởng nhiều containers trên cùng node.

Microsoft mô tả Windows Server containers là **không phải hostile security boundary**; không nên dùng process-isolated Windows containers để cô lập mã độc ý/không tin cậy như thể chúng có kernel riêng. Nếu threat model giả định attacker chủ động tìm cách vượt container boundary, cần đánh giá Hyper-V isolation hoặc tách workload sang VM/host/cluster riêng.

## 5. Hyper-V isolation hoạt động như thế nào?

### 5.1. Utility VM

Với Hyper-V isolation, Windows chạy container bên trong một utility VM nhẹ. Utility VM cung cấp kernel Windows riêng cho container. Host và container guest không còn dùng chung một kernel như process isolation.

Container vẫn dùng image layers và container lifecycle model; utility VM cung cấp boundary kernel/hypervisor bổ sung. Đây không phải một VM desktop cần người vận hành đăng nhập hoặc tự quản trị như một Windows Server guest thông thường.

### 5.2. Lợi ích bảo mật

- Tách kernel của container khỏi kernel host.
- Tăng cường ranh giới giữa các workloads so với process isolation.
- Giảm một số rủi ro do container process khai thác trực tiếp shared host kernel.
- Có thể hỗ trợ các tổ hợp host/image OS version khác nhau theo compatibility matrix của Microsoft.
- Hữu ích khi chạy workload có mức tin cậy thấp hơn trên cùng hạ tầng, nếu threat model và nền tảng cho phép.

### 5.3. Hyper-V isolation không loại bỏ mọi rủi ro

Vẫn cần xem xét:

- Lỗ hổng trong hypervisor/host OS/utility VM kernel.
- Container runtime, HCS và các host integration paths.
- Host volume mounts, shared folders, named pipes, network endpoints.
- Quyền quản trị host và quyền tạo/chạy Hyper-V-isolated containers.
- Image supply chain, application vulnerabilities và credentials.
- Side-channel/hardware/virtualization risks theo threat model.

Không mô tả Hyper-V isolation là “an toàn tuyệt đối” hoặc thay thế patching, least privilege và network policy.

### 5.4. Chi phí và vận hành

| Yếu tố | Process isolation | Hyper-V isolation |
|---|---|---|
| Kernel | Chia sẻ host kernel | Kernel riêng trong utility VM |
| Ranh giới kernel | Thấp hơn | Mạnh hơn nhờ hypervisor |
| Startup/resource | Thường nhẹ hơn | Có overhead VM/virtualization |
| Host/image compatibility | Cần khớp compatibility chặt hơn | Linh hoạt hơn theo matrix hỗ trợ |
| Hạ tầng | Windows container host tương thích | Cần Hyper-V/hardware virtualization support |
| Multi-tenant untrusted code | Cần thận trọng | Thường phù hợp hơn nếu được hỗ trợ |
| Troubleshooting | Container/host process silo | Thêm utility VM/hypervisor layer |
| Orchestration | Được hỗ trợ rộng hơn trong Windows container workflows | Phụ thuộc runtime/orchestrator; không mặc định có lựa chọn chuẩn trong Kubernetes |

## 6. So sánh hai chế độ theo threat model

### 6.1. Ma trận quyết định

| Câu hỏi | Process isolation | Hyper-V isolation |
|---|---|---|
| Workload có tin cậy và cùng owner với host không? | Thường là lựa chọn hợp lý | Có thể dùng nếu cần boundary mạnh hơn |
| Chạy plugin hoặc mã từ tenant/đối tác không tin cậy? | Shared-kernel risk cần đánh giá cao | Ưu tiên đánh giá Hyper-V hoặc compute boundary riêng |
| Có cần host/image OS compatibility linh hoạt? | Hạn chế hơn | Có thể linh hoạt hơn trong matrix hỗ trợ |
| Host có hỗ trợ Hyper-V virtualization? | Không cần utility VM | Bắt buộc đáp ứng prerequisite |
| Cluster orchestrator có expose mode này không? | Thường được hỗ trợ cho Windows nodes | Phải xác minh; không giả định Kubernetes Pod spec chọn được |
| Workload rất nhạy latency/footprint? | Thường nhẹ hơn | Đo overhead thực tế trước khi chọn |

### 6.2. Mô hình trust

~~~text
Trusted internal service
  -> reviewed image + process isolation may be acceptable
  -> least privilege + patched host + network restrictions

Third-party/untrusted code execution
  -> Hyper-V isolation or separate VM/node/cluster boundary
  -> restricted volumes, egress, identity and host integration

Host management / node agent
  -> separate host security controls
  -> do not treat as an ordinary application container
~~~

### 6.3. Chọn theo blast radius

Nếu một container bị compromise, attacker có thể làm gì tiếp theo?

- Chỉ truy cập dữ liệu/volume được mount?
- Gọi API trong cluster?
- Lấy credentials của workload?
- Truy cập host named pipes hoặc runtime control?
- Khai thác shared kernel/driver?
- Thoát utility VM qua lỗ hổng hypervisor?

Đánh giá blast radius trước khi quyết định isolation mode. Nếu workload có thể mount toàn bộ thư mục host hoặc điều khiển runtime daemon, Hyper-V isolation không thể bù cho các host integration permissions quá rộng.

## 7. Tương thích Windows host và container image

### 7.1. Vì sao version compatibility quan trọng?

Windows container image chứa user-mode components cần tương thích với kernel Windows đang chạy container. Với **process isolation**, container sử dụng kernel host, vì vậy host OS build và container image OS version phải nằm trong ma trận tương thích được Microsoft hỗ trợ. Một image tag có tên gần giống host version không đủ để kết luận tương thích.

Với **Hyper-V isolation**, container chạy với kernel riêng trong utility VM nên có thể hỗ trợ thêm các tổ hợp host/image version khác process isolation. Tuy nhiên đây không phải quyền chạy mọi image trên mọi host; vẫn phải kiểm tra matrix theo Windows Server release, image LTSC/SAC lifecycle (nếu áp dụng), architecture và runtime.

### 7.2. Không đoán từ tên tag

Windows base image thường dùng các tags gắn với Windows release, ví dụ **ltsc2022** hoặc **ltsc2025**. Tag giúp chọn dòng image nhưng:

- Tag có thể trỏ tới image digest khác nhau sau các lần cập nhật.
- Một tag không tự chứng minh host build tương thích process isolation.
- Windows Server Core và Nano Server có thành phần/API khác nhau.
- Image có thể đã được cập nhật servicing level khác với host.
- Hỗ trợ từng tổ hợp phụ thuộc release và compatibility table hiện hành.

Pin image digest trong production và lưu image OS version/build cùng host build trong release evidence.

### 7.3. Ma trận quyết định trước deploy

| Kiểm tra | Process isolation | Hyper-V isolation |
|---|---|---|
| Host OS release/build | Phải nằm trong compatibility matrix của image | Phải được Hyper-V container host support |
| Image OS version | Cần khớp theo quy tắc compatibility process isolation | Có thể khác host nếu matrix cho phép |
| Architecture | Phải tương thích host/runtime | Phải tương thích utility VM/runtime |
| Base image lifecycle | Dùng image còn được servicing | Dùng image còn được servicing |
| Container runtime | Hỗ trợ Windows containers | Hỗ trợ Hyper-V isolation trên host |
| Virtualization | Không cần utility VM | Cần Hyper-V/hardware virtualization support |

### 7.4. Quy trình kiểm tra

1. Ghi Windows Server product/version/build trên host.
2. Ghi container image digest, OS version, architecture và base image family.
3. Tra bảng Windows container version compatibility chính thức.
4. Chọn process hoặc Hyper-V isolation theo workload trust và supported combination.
5. Test create/start/health/stop trên canary host cùng cấu hình production.
6. Lưu output và lỗi HCS/runtime nếu có.

Không sửa lỗi compatibility bằng cách tự thay image tag trong production hoặc hạ host patch level.

## 8. Kiểm tra host, image và runtime trên Windows

### 8.1. Xem thông tin Windows host

PowerShell chỉ đọc:

~~~powershell
Get-ComputerInfo |
  Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
~~~

Lưu cả Windows edition, version và build. Build number là thông tin quan trọng khi xác định compatibility.

### 8.2. Kiểm tra Docker Engine

~~~powershell
docker version
docker info --format '{{.OSType}}'
docker info --format '{{.OperatingSystem}}'
~~~

OSType cần cho biết daemon đang chạy chế độ Windows container nếu bạn dự định chạy Windows image. Docker Desktop có thể chuyển Linux/Windows container modes; trên Windows Server host, runtime deployment thường khác workstation. Không lấy trạng thái Docker Desktop làm bằng chứng cho cấu hình Windows Server production.

### 8.3. Kiểm tra image OS metadata

~~~powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022 --format '{{.Os}} / {{.Architecture}} / {{.OsVersion}}'
~~~

Đây là ví dụ tag; tag cần được pin bằng digest trong release. Nếu field không có hoặc output không đủ, xem full image metadata và registry manifest. Không suy compatibility chỉ từ windows/amd64.

### 8.4. Kiểm tra container isolation đã chọn

~~~powershell
docker inspect CONTAINER_NAME_OR_ID --format '{{.HostConfig.Isolation}}'
~~~

Giá trị thực tế có thể là process, hyperv hoặc rỗng/default tùy runtime/API và cấu hình. Khi field rỗng, đối chiếu daemon default và tài liệu runtime; không tự suy ra một mode nếu chưa xác minh.

### 8.5. Kiểm tra host services

~~~powershell
Get-Service vmcompute, hns -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType
~~~

Đây là một góc nhìn kiểm tra service Windows có liên quan; tên, trạng thái và dependency cụ thể tùy Windows version/runtime. Service Running không tự chứng minh policy hoặc isolation mode đã được triển khai đúng.

### 8.6. Evidence cần lưu

| Evidence | Dùng để |
|---|---|
| Host edition/version/build | Compatibility và patch baseline |
| Image digest/OSVersion/architecture | Xác định đúng image artifact |
| Runtime/version/config | Biết Docker/containerd behavior |
| Isolation mode được inspect | Xác nhận process hay Hyper-V |
| HCS/HNS events | Điều tra create/start/network errors |
| Container user/ACL/mounts | Xác minh least privilege |
| Host virtualization capability | Xác nhận Hyper-V prerequisite |

## 9. Chạy Windows container với Docker isolation flags

### 9.1. Chỉ định process isolation

~~~powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
~~~

Lệnh minh họa chạy command đọc version bên trong Windows container. Host phải là Windows container host có runtime/image combination tương thích. Tag ltsc2022 chỉ là ví dụ; thay bằng image digest/tag đã duyệt và đúng host build.

### 9.2. Chỉ định Hyper-V isolation

~~~powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
~~~

Lệnh này yêu cầu Docker Engine/Windows host hỗ trợ Hyper-V isolation và đáp ứng virtualization prerequisites. Nếu host là VM, nested virtualization và cloud instance type phải hỗ trợ theo provider. Không coi lỗi start là lý do tắt Hyper-V hoặc hạ security controls.

### 9.3. Đặt isolation mode tường minh

Trong lab và automation, chỉ định mode tường minh để tránh phụ thuộc daemon default. Với môi trường dùng default mode, ghi rõ default đã cấu hình ở host/runtime và kiểm chứng từng workload. Một lệnh chạy thành công không tự chứng minh isolation boundary mong muốn; inspect container config và kiểm tra runtime evidence.

### 9.4. Dockerfile không quyết định isolation mode

Isolation mode thường là runtime/host decision, không phải thuộc tính tự động được cố định bởi Dockerfile. Cùng một image có thể được chạy ở process hoặc Hyper-V isolation nếu host/runtime support. Do đó:

- Build pipeline chịu trách nhiệm image contents, digest, SBOM, signature và security metadata.
- Deployment/runtime chịu trách nhiệm isolation mode, host placement, user, resource limits, mounts và network.
- Policy/observability phải xác minh mode được triển khai thực tế.

### 9.5. Không nhầm isolation mode với container privilege

Isolation mode hyperv không có nghĩa container chạy non-admin. Isolation mode process cũng không có nghĩa container chạy với quyền host administrator. Isolation mode và container user là hai trục khác nhau; phải cấu hình và test cả hai.

## 10. Điều kiện và giới hạn của Hyper-V isolation

### 10.1. Prerequisites

Hyper-V isolation cần nền tảng hỗ trợ virtualization:

- Windows host edition/release có hỗ trợ Windows containers và Hyper-V isolation.
- Hyper-V/hypervisor components được cài và cấu hình theo yêu cầu của Windows release.
- CPU/firmware bật virtualization extensions và SLAT theo hardware requirements.
- Nếu Windows host là VM, hypervisor bên ngoài phải hỗ trợ nested virtualization cho cấu hình đó.
- Nếu host là cloud VM, instance family/size và cloud provider phải hỗ trợ nested virtualization/Hyper-V containers.
- Docker Engine/container runtime phải hỗ trợ mode được chọn.

Không phải mọi Windows VM, cloud VM hoặc managed Kubernetes node đều có thể chạy Hyper-V-isolated containers.

### 10.2. Kiểm tra virtualization trước khi triển khai

Trên host lab, có thể xem thông tin system/hypervisor bằng:

~~~powershell
systeminfo
Get-ComputerInfo | Select-Object HyperVisorPresent, CsHypervisorPresent
~~~

Các trường và output có thể khác nhau theo Windows release/PowerShell. Nếu host là VM, kiểm tra cả cấu hình nested virtualization ở hypervisor/cloud provider. Một kết quả cho thấy hypervisor hiện diện không tự xác nhận mọi Docker Hyper-V container prerequisite đều đạt.

### 10.3. Không tự cài hoặc bật Hyper-V trong production

Việc bật Hyper-V role/feature có thể yêu cầu restart, thay đổi host configuration, ảnh hưởng virtualization workloads hoặc xung đột với cách cloud provider quản lý compute. Phải dùng change plan, xác minh support matrix, maintenance window và rollback. Không bật feature bằng lệnh quản trị chỉ để thử một container.

### 10.4. Resource planning

Hyper-V isolation bổ sung chi phí cho utility VM:

- Memory overhead và memory reservation.
- CPU scheduling/virtualization overhead.
- Startup latency và thời gian pull/prepare image.
- Storage/cache footprint.
- Network path và diagnostics phức tạp hơn.

Đo workload thực tế trên canary. Không đặt một con số overhead cố định cho mọi Windows version, image và hardware.

### 10.5. Failure modes

Hyper-V-isolated container có thể không khởi chạy nếu:

- Host không có virtualization capability cần thiết.
- Hyper-V components hoặc compute services không sẵn sàng.
- Nested virtualization không được expose tới VM.
- Host/image/runtime combination không được hỗ trợ.
- Resource pressure làm utility VM không tạo được.
- Runtime configuration không hỗ trợ mode.

Thu thập HCS/runtime events và host version trước khi thay đổi cấu hình. Không giải quyết bằng cách đổi sang process isolation nếu threat model yêu cầu kernel boundary mạnh hơn; nếu cần fallback, phải có risk acceptance rõ.

## 11. Least privilege cho Windows container processes

### 11.1. Container user khác host administrator

Windows base images có thể cung cấp tài khoản như:

- **ContainerAdministrator:** tài khoản có quyền quản trị bên trong container environment.
- **ContainerUser:** tài khoản ít đặc quyền hơn, phù hợp ứng dụng không cần admin.

Quyền trong container không nên bị hiểu đơn giản là quyền tương đương host local administrator. Tuy nhiên process-isolated containers vẫn dùng chung host kernel, vì vậy giảm privilege trong container không thay thế patching và host hardening.

Theo hướng dẫn Kubernetes Windows, Nano Server images thường chạy mặc định bằng ContainerUser, còn Server Core images thường chạy mặc định bằng ContainerAdministrator. Không dựa vào mặc định: khai báo user rõ ràng khi runtime/image hỗ trợ và xác minh bằng lệnh trong container.

### 11.2. Đặt USER trong Dockerfile

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022
WORKDIR C:/app
COPY . C:/app/
USER ContainerUser
ENTRYPOINT ["C:/app/worker.exe"]
~~~

Đây là ví dụ khái niệm; binary path, base image, OS version và user support phải được xác minh. Một số ứng dụng cũ cần quyền ghi vào thư mục hoặc registry path; tạo ACL riêng cho đúng path thay vì chạy toàn bộ process bằng ContainerAdministrator.

### 11.3. Kiểm tra user runtime

~~~powershell
whoami
whoami /groups
whoami /priv
~~~

Chạy trong container lab để xác định account, group membership và privileges. Output cần được so với yêu cầu ứng dụng; không chỉ dựa vào Dockerfile USER vì runtime/orchestrator có thể cấu hình khác.

### 11.4. Giới hạn quyền admin

- Chỉ dùng ContainerAdministrator cho bước cài đặt/khởi tạo thật sự cần.
- Chuyển sang ContainerUser cho process ứng dụng nếu tương thích.
- Không cấp quyền sửa service, registry hoặc thư mục hệ thống không cần.
- Hạn chế executable search paths và writable directories.
- Tách installer/build stage khỏi runtime stage khi có thể.
- Kiểm tra scheduled tasks, Windows services và child processes.

### 11.5. Windows và Linux securityContext không giống nhau

Windows containers không có cùng mô hình Linux capabilities, seccomp profiles và UID/GID. Không sao chép máy móc cấu hình Linux như runAsUser số, drop capabilities hoặc read-only rootfs rồi giả định nó được Windows runtime thực thi tương tự. Dùng các controls được Windows container runtime/Kubernetes Windows support, như runAsUserName, ACL, image user, host controls và policy admission tương ứng.

## 12. Filesystem, volumes và host integration

### 12.1. Container filesystem

Windows container có writable layer và có thể mount volumes từ host/storage. Mounts là một đường giao tiếp trực tiếp giữa container và host hoặc data plane. Rủi ro tăng khi mount:

- Host system directories.
- Windows configuration/registry-related files.
- Runtime data directories.
- Thư mục chứa application secrets hoặc certificates.
- Shared folders được nhiều tenants sử dụng.

Chỉ mount đúng thư mục cần thiết; áp ACL theo SID/service identity; dùng read-only nếu app chỉ đọc.

### 12.2. Bind mount cần quyền tối thiểu

Ví dụ minh họa:

~~~powershell
docker run --rm --isolation=process --mount type=bind,source=C:\LabData\input,target=C:\input,readonly approved-windows-image@sha256:REPLACE_WITH_DIGEST
~~~

Đây là cú pháp minh họa cho host path trên Windows; image digest giả. Đảm bảo thư mục nguồn chỉ chứa dữ liệu lab, ACL host không cho container truy cập thêm, và runtime hỗ trợ option tương ứng. Không mount C:\Windows, profile người dùng host hoặc thư mục runtime.

### 12.3. Volume và ACL

Windows file access dựa trên security identifiers (SIDs), access control lists (ACLs) và token của process. Kiểm tra:

- Container user/SID có quyền đọc/ghi đúng path không.
- Volume được mount read-only hay read-write.
- ACL trên host có kế thừa quyền ngoài ý muốn không.
- Data được lưu bền vững, backup và retention như thế nào.
- Một container có thể đọc volume của container/tenant khác không.

Không dùng quyền Everyone: Full Control để sửa lỗi access denied.

### 12.4. Named pipes và runtime control

Mount Docker Engine named pipe (ví dụ \\.\pipe\docker_engine) hoặc runtime control endpoint vào container có thể trao quyền điều khiển container lifecycle và host resources. Đây là một ranh giới quản trị rất mạnh, không phải một volume bình thường. Không expose runtime named pipes cho application containers; nếu automation cần runtime access, tách thành control-plane agent riêng với ACL, identity và audit nghiêm ngặt.

### 12.5. Secrets và certificates

- Không copy passwords, API keys, private keys hoặc PFX passwords vào image layers.
- Dùng secret store/orchestrator secret integration được hỗ trợ.
- Hạn chế secret mount/ACL chỉ cho process cần.
- Rotate secrets/certificates và audit retrieval.
- Không ghi secret contents vào PowerShell transcript, build log hoặc event log.
- Nếu dùng gMSA, không đóng gói domain account password vào image.

## 13. Windows identity và Group Managed Service Accounts (gMSA)

### 13.1. gMSA giải quyết bài toán nào?

Một Windows workload có thể cần xác thực tới Active Directory domain services. **Group Managed Service Account (gMSA)** cho phép service sử dụng domain-managed identity mà không cần nhúng password tĩnh của domain account vào image. Host/runtime và domain infrastructure tham gia vào quá trình cung cấp credentials theo cấu hình được hỗ trợ.

### 13.2. Những thành phần cần phối hợp

- Active Directory có gMSA được tạo/quản lý và quyền retrieve password được giới hạn.
- Windows container host được cấu hình để hỗ trợ gMSA theo Microsoft guidance.
- Container được cấp credential specification phù hợp.
- Runtime/orchestrator hỗ trợ gMSA integration.
- Service trong container chạy dưới identity/credential path đã cấu hình.

### 13.3. Credential spec không phải password file

Credential specification mô tả gMSA identity và domain-related metadata; nó không nên chứa password dài hạn. Bảo vệ file/spec khỏi sửa đổi trái phép, chỉ gắn đúng workload và quản lý lifecycle theo domain/security team.

### 13.4. Kubernetes và gMSA

Windows Pods có thể dùng Kubernetes gMSA integration trên cluster/runtime được hỗ trợ. Cần cấu hình credential spec và plugin/feature tương ứng theo Kubernetes version/provider. Không giả định một manifest gMSA áp dụng được cho mọi managed cluster hoặc Linux node. Kiểm tra docs của Kubernetes distribution và Windows node image.

### 13.5. Khi gMSA không cần thiết

Nếu ứng dụng chỉ cần gọi cloud API hoặc HTTP service bằng workload identity/token, không cấp domain identity chỉ vì container chạy Windows. Chọn danh tính theo resource cần truy cập và least privilege.

## 14. Windows container networking và HNS

### 14.1. Host Network Service

Windows container networking được quản lý qua các thành phần Windows networking, trong đó **Host Network Service (HNS)** quản lý network objects/endpoints và tích hợp với container runtime. Tùy nền tảng, Windows container có thể tham gia các network modes như NAT, transparent, overlay hoặc các mode khác được runtime/provider hỗ trợ.

### 14.2. Network mode không phải isolation mode

| Khái niệm | Câu hỏi trả lời |
|---|---|
| Process/Hyper-V isolation | Container chia sẻ kernel host hay có utility VM/kernel riêng? |
| NAT/transparent/overlay network | Container endpoint kết nối ra/vào network bằng cách nào? |
| Windows Firewall/HNS policy | Packet được lọc ở host/network layer ra sao? |
| Kubernetes NetworkPolicy/CNI | Pod traffic được policy engine kiểm soát theo rules nào? |

Chuyển từ process isolation sang Hyper-V isolation không tự động tạo egress allowlist. Thay network mode cũng không tự tạo kernel boundary.

### 14.3. Ranh giới network cần đánh giá

- Container-to-container trên cùng host.
- Container-to-container qua nhiều nodes.
- Container-to-host services.
- Container-to-external networks.
- DNS, proxy, registry và cloud metadata endpoints.
- Published ports/port mappings và load balancer path.

### 14.4. Windows firewall và cloud network controls

Windows Firewall, HNS policies, cloud network security groups và Kubernetes NetworkPolicy có thể cùng tham gia đường đi của packet. Xác định control nào thực sự enforce từng flow và thứ tự packet processing theo provider. Không dùng một policy layer để thay thế toàn bộ các lớp khác.

### 14.5. Egress và host access

Container cần egress tối thiểu tới dependency đã duyệt. Hạn chế truy cập host management endpoints, metadata endpoints và các port dịch vụ quản trị. Khi workload cần gọi Windows host service, dùng endpoint cụ thể, identity/authentication phù hợp và audit; không mở host network rộng chỉ để tránh lỗi.

## 15. Windows containers trên Kubernetes

### 15.1. Windows node pool

Kubernetes chạy Windows containers trên Windows worker nodes; Linux Pods cần Linux nodes. Workload cần node selector phù hợp:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: windows-worker
  namespace: app-lab
spec:
  nodeSelector:
    kubernetes.io/os: windows
  containers:
    - name: worker
      image: registry.example.invalid/team/windows-worker@sha256:REPLACE_DIGEST
      command: ["powershell.exe", "-NoLogo", "-Command", "Start-Sleep -Seconds 3600"]
      securityContext:
        windowsOptions:
          runAsUserName: "ContainerUser"
  restartPolicy: Never
~~~

Manifest là mẫu học tập; image digest giả, command chỉ giữ container sống trong lab. Xác minh Windows base image tương thích với node pool và Kubernetes/runtime version.

### 15.2. Process isolation và Kubernetes

Windows container workloads trên Kubernetes thường dùng process-isolated containers theo mô hình hỗ trợ phổ biến của Windows nodes. Kubernetes Pod API chuẩn không cung cấp một field chung, portable để khai báo Docker isolation mode Hyper-V cho từng Pod. Do đó:

- Không giả định Docker flag `--isolation=hyperv` tự chuyển thành Pod setting.
- Tài liệu Kubernetes hiện hành nêu rõ Kubernetes **không hỗ trợ chạy Windows containers với Hyper-V isolation**; Windows containers trong Kubernetes được hiểu là process-isolated containers.
- Nếu ứng dụng bắt buộc có kernel boundary Hyper-V, triển khai bằng nền tảng Windows container host/runtime được hỗ trợ ngoài Kubernetes, hoặc tách workload vào Windows VM/compute boundary riêng.
- Không hạ isolation mode để ứng dụng chạy được nếu threat model yêu cầu kernel separation.

### 15.3. Windows security context

Kubernetes Windows workloads có các trường Windows-specific, ví dụ:

- `windowsOptions.runAsUserName` để chỉ định account name.
- `windowsOptions.gmsaCredentialSpecName` hoặc cơ chế credential spec được hỗ trợ để gắn gMSA.
- `windowsOptions.hostProcess` cho HostProcess containers (một chế độ đặc biệt, rủi ro cao).

Các trường và support phụ thuộc Kubernetes version/provider. Không sao chép Linux `runAsUser` UID, Linux capabilities hoặc seccomp profiles sang Windows Pod rồi kết luận chúng đã được enforce.

### 15.4. HostProcess không phải process isolation

Windows **HostProcess containers** chạy process trực tiếp trong host context để quản trị node, thay vì có container isolation boundary thông thường. Chúng khác hoàn toàn với Windows process-isolated containers:

| Loại | Kernel/context | Mục đích |
|---|---|---|
| Process-isolated container | Process silo, chia sẻ kernel host | Application container |
| Hyper-V-isolated container | Utility VM với kernel riêng | Kernel boundary mạnh hơn |
| HostProcess container | Process chạy trực tiếp trên host | Node management/agent tasks |

HostProcess Pod phải dùng host network namespace bằng cách đặt `hostNetwork: true`; một Pod chỉ chứa HostProcess containers theo giới hạn Windows hiện hành. HostProcess containers không có filesystem/process isolation và chỉ còn các resource constraints gắn với host user. Pod Security Standards Baseline/Restricted không cho phép HostProcess; chỉ cho trong namespace/policy profile được quản trị đặc biệt. Chỉ dùng cho node agents thực sự cần, giới hạn RBAC, image, user, namespace và admission policy. Không dùng HostProcess để chạy ứng dụng thông thường.

### 15.5. Pod Security Standards và admission

Kiểm soát admission cần nhận diện Windows-specific settings, nhất là HostProcess. Baseline/Restricted Pod Security Standards có quy tắc riêng cho Windows fields; version của policy và Kubernetes cần khớp. Kiểm tra:

- Pod không được đặt HostProcess nếu workload không thuộc allowlist.
- User identity được cấu hình phù hợp.
- Image được pin digest và verify theo release policy.
- Host mounts/named pipes không được cấp tùy tiện.
- Workload chỉ schedule lên Windows node pool đúng trust zone.

### 15.5.1. Bảo vệ Kubernetes Secrets trên Windows nodes

Trên Windows nodes, dữ liệu Kubernetes Secret được ghi ra local storage của node dưới dạng rõ theo mô hình tài liệu Kubernetes hiện hành. Vì vậy:

- Dùng file ACL để giới hạn ai có thể đọc vị trí lưu Secret.
- Bật volume-level encryption như BitLocker theo baseline node.
- Hạn chế quyền truy cập host/node và HostProcess workloads.
- Không ghi Secret contents vào logs hoặc PowerShell transcript.
- Chỉ mount Secret vào container/process thực sự cần.

Đây là điểm khác biệt quan trọng khi so sánh Windows nodes với Linux nodes có thể dùng memory-backed filesystem cho một số secret volumes.

### 15.6. Container runtime trên Kubernetes

Kubernetes dùng CRI-compatible runtimes như containerd; Docker CLI trên Windows Server không đại diện cho mọi runtime path trong Kubernetes. Lệnh Docker `--isolation` hữu ích trong lab standalone nhưng không chứng minh Pod trong cluster dùng cùng runtime configuration. Xác minh node runtime, CRI config, provider documentation và runtime evidence.


## 16. Windows container image và supply chain

### 16.1. Chọn base image theo nhu cầu

| Base image | Đặc điểm | Khi cân nhắc |
|---|---|---|
| Windows Server Core | Nhiều Windows APIs/components hơn, image lớn hơn | Ứng dụng .NET Framework hoặc dependency Windows rộng |
| Nano Server | Tối giản hơn, ít components/API hơn | Workload tương thích với footprint nhỏ |
| Windows base/runtime image khác | Phụ thuộc workload và Microsoft servicing model | Chỉ chọn khi ứng dụng cần đúng runtime/components đó |

Không chọn image nhỏ hơn nếu ứng dụng buộc phải cài thêm nhiều thành phần làm tăng attack surface. Đo dependency thực tế, ưu tiên image còn được hỗ trợ và không mang theo công cụ build/debug trong runtime stage.

### 16.2. Dockerfile mẫu theo hướng least privilege

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022
WORKDIR C:/app
COPY . C:/app/
USER ContainerUser
ENTRYPOINT ["C:/app/worker.exe"]
~~~

Đây là minh họa ý định; hành vi COPY và user support phụ thuộc Dockerfile frontend/runtime/version. Nếu cần ACL riêng, thiết lập bằng bước build phù hợp và xác minh quyền ở runtime. Pin base image digest trong production thay vì chỉ dùng tag.

### 16.3. Tách build stage và runtime stage

Không đưa compiler, package manager cache, source tree, test fixtures, credentials CI hoặc diagnostic tools không cần thiết vào runtime image. Multi-stage build giúp giảm artifacts và giảm khả năng attacker dùng tool có sẵn sau khi exploit.

### 16.4. Không nhúng secrets vào image

Tránh các anti-pattern:

~~~dockerfile
# ANTI-PATTERN: không dùng trong image thực.
ENV SERVICE_PASSWORD=plaintext
ARG DOMAIN_PASSWORD=plaintext
COPY service-account.pfx C:/secrets/service-account.pfx
~~~

Image layers có thể được lưu trong registry/cache và phân phối rộng. Xóa file ở layer sau không xóa dữ liệu khỏi layer trước. Dùng secret injection tại runtime, secret store hoặc gMSA/workload identity phù hợp.

### 16.5. SBOM và vulnerability scanning

SBOM của Windows image nên mô tả:

- Base image repository, tag và immutable digest.
- Windows OS version/build và package/component inventory.
- .NET/VC++ runtimes, application dependencies và native binaries.
- Installer/package provenance và phiên bản.
- Builder/toolchain và source revision.

Scanner cần hiểu Windows OS package inventory; không giả định scanner chỉ hỗ trợ Linux package managers là đủ cho Windows Server Core/Nano Server. Phân loại CVE theo affected component, exploitability, host/image applicability và patch availability.

### 16.6. Patch host và patch image là hai việc riêng

Với process isolation, container dùng host kernel nhưng vẫn có user-mode files trong image. Cập nhật host kernel không tự cập nhật mọi DLL/runtime trong image. Với Hyper-V isolation, utility VM kernel và container image cũng có servicing lifecycle riêng. Khi base image được cập nhật:

1. Rebuild ứng dụng từ base image đã được patch.
2. Quét lại image và SBOM.
3. Chạy compatibility/integration tests.
4. Ký image digest mới và tạo provenance.
5. Rollout theo canary và retire digest cũ theo policy.

### 16.7. Registry và image verification

Chỉ pull từ registry được duyệt, pin digest, verify signature/provenance theo pipeline, scan trước khi deploy và audit quyền push/pull. Không cho workload runtime identity có quyền ghi registry nếu chỉ cần pull image. Cùng một image digest có thể chạy ở process hoặc Hyper-V isolation; identity/provenance của image không thay thế runtime isolation decision.

## 17. Host hardening và runtime protection

### 17.1. Host là security boundary quan trọng

Windows container host cần:

- Windows security updates và driver updates theo lịch.
- Bật các host protections theo baseline của tổ chức.
- Giới hạn local administrator, remote management và runtime administration.
- Bảo vệ HCS/HNS/container runtime configuration và service accounts.
- Bật endpoint protection/EDR phù hợp với Windows Server và container workloads.
- Giám sát disk, memory, CPU, HCS/VM failures và container restarts.
- Không chạy browser, office workload hoặc tác vụ người dùng tương tác trên container host.

### 17.2. Tách host management khỏi application identity

Ứng dụng không cần quyền quản trị Docker/Containerd, HCS hoặc HNS. Chỉ platform agents/operator identities được phép điều khiển runtime. Nếu attacker có thể truy cập named pipe/daemon API có quyền cao, ranh giới container có thể mất ý nghĩa thực tế.

### 17.3. Theo dõi process và host behavior

Theo dõi:

- Container được tạo với isolation mode khác baseline.
- Image digest/tag thay đổi ngoài release pipeline.
- Process chạy dưới ContainerAdministrator ngoài dự kiến.
- Mount host path/named pipe mới.
- Container tạo child process/PowerShell script bất thường.
- Network egress mới tới host management/metadata/external endpoints.
- HCS/HNS/containerd errors, container restart loops và utility VM failures.
- Host kernel/driver security events và suspicious service modifications.

### 17.4. Event sources

Windows container troubleshooting/monitoring có thể dùng:

- Windows Event Viewer logs liên quan Host Compute Service, Host Network Service, Hyper-V và container runtime.
- Docker Engine/containerd logs theo runtime được triển khai.
- Windows Defender/EDR telemetry và Windows security events.
- HNS network state, endpoint information và flow/firewall logs.
- Orchestrator events, Pod status, node conditions và image digest.

Tên channel/log provider thay đổi theo release. Xác minh trên Windows host cụ thể và lưu cấu hình collection tập trung.

### 17.5. Hyper-V utility VM observability

Với Hyper-V isolation, thêm một lớp VM/hypervisor có thể làm diagnostics phức tạp hơn. Theo dõi resource pressure, utility VM create/start/stop events, host hypervisor health và container lifecycle. Không truy cập hoặc thay đổi utility VM bằng thao tác thủ công ngoài công cụ được hỗ trợ.

### 17.6. Không dựa vào container logs duy nhất

Attacker hoặc ứng dụng lỗi có thể xóa/giả mạo log bên trong container. Thu thập host/runtime/orchestrator events và registry/build provenance ở ngoài container. Đồng bộ thời gian và correlation IDs để ghép container ID, image digest, host/node và isolation mode.

## 18. Performance, capacity và availability

### 18.1. Benchmark có kiểm soát

So sánh process và Hyper-V isolation với cùng:

- Host OS build và hardware.
- Image digest và application version.
- CPU/memory limits và storage/network settings.
- Workload duration, concurrency và input data.
- Startup, steady-state throughput, tail latency và shutdown.

Ghi nhiều lần đo và phân biệt cold start với warm image/cache. Không so sánh hai image khác build rồi quy chênh lệch cho isolation mode.

### 18.2. Capacity planning

Hyper-V isolation có overhead utility VM; số lượng containers đồng thời có thể bị giới hạn bởi memory/CPU/virtualization capacity trước khi application limits đạt. Dự phòng headroom cho host OS, runtime, security agents và burst. Không đặt memory limits chỉ dựa trên process-isolated baseline.

### 18.3. Availability và restart

Khi utility VM creation hoặc Hyper-V stack gặp sự cố, container start/restart có thể fail. Thiết kế:

- Health probes/monitoring và restart policy hợp lý.
- Capacity trên node khác có cùng Hyper-V support.
- Image cache và registry availability.
- Drain/maintenance windows và node replacement.
- Failure-domain separation giữa application replicas.

### 18.4. Không tự fallback sang process isolation

Nếu workload được yêu cầu Hyper-V isolation vì chạy mã không tin cậy, không tự động fallback sang process isolation khi Hyper-V không sẵn sàng. Fallback làm thay đổi security boundary. Hãy fail deployment, phát cảnh báo và yêu cầu quyết định có thẩm quyền/risk acceptance.

## 19. Bài thực hành an toàn (Lab A–J)

> **Quy tắc chung:** Labs chỉ thực hiện trên Windows Server/container host và Kubernetes sandbox đã được cấp quyền. Dùng image đã duyệt, digest giả trong tài liệu phải được thay bằng digest thật của lab. Không bật Hyper-V role trên host production, không mount Docker named pipe, không truy cập host filesystem nhạy cảm, không cấp gMSA/domain identity thật ngoài phạm vi bài. Nếu không có Hyper-V-capable host, đánh dấu lab tương ứng là NOT TESTED thay vì chuyển sang process isolation rồi coi kết quả tương đương.

### Lab A — Inventory Windows host và runtime

**Mục tiêu:** Xác định Windows release/build và runtime trước khi chạy container.

Lệnh chỉ đọc:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
docker version
docker info --format '{{.OSType}}'
docker info --format '{{.OperatingSystem}}'
Get-Service vmcompute, hns -ErrorAction SilentlyContinue | Select-Object Name, Status
~~~

**Nhiệm vụ:**

1. Ghi host edition/version/build.
2. Xác nhận daemon chạy Windows containers.
3. Ghi Docker/containerd runtime và version.
4. Xác định HCS/HNS services có hiện diện và trạng thái.
5. Ghi rõ Hyper-V support là CONFIRMED, NOT AVAILABLE hoặc UNKNOWN.

**PASS:** Có host/runtime inventory; không bật/tắt service hay role trong lab này.

### Lab B — Kiểm tra OS metadata của Windows image

**Mục tiêu:** Không chọn image chỉ dựa vào tên tag.

~~~powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022 --format '{{.Os}} / {{.Architecture}} / {{.OsVersion}}'
~~~

**Nhiệm vụ:**

1. Ghi tag, digest, OS, architecture và OSVersion.
2. So sánh với host build trong Microsoft compatibility table.
3. Chọn base image family (Server Core hoặc Nano Server) theo application dependencies.
4. Giải thích process và Hyper-V isolation khác nhau ở yêu cầu kernel compatibility.
5. Ghi version matrix source và ngày kiểm tra.

**PASS:** Có kết luận compatible/unsupported/unknown với nguồn chứng minh; không deploy nếu chưa xác định.

### Lab C — Chạy process-isolated container trên host lab

**Mục tiêu:** Quan sát process isolation trên một Windows container host tương thích.

~~~powershell
docker run --rm --isolation=process APPROVED_WINDOWS_IMAGE@sha256:LAB_DIGEST cmd /c ver
~~~

**Nhiệm vụ:**

1. Thay placeholder bằng image digest của lab đã được duyệt.
2. Chạy container và ghi exit code/output.
3. Tạo container tạm có tên riêng nếu cần inspect trước khi remove.
4. Kiểm tra HostConfig isolation mode qua runtime inspect.
5. Ghi host build và image OSVersion để liên kết kết quả.

**PASS:** Container chạy đúng process mode; không kết luận kernel boundary riêng tồn tại.

### Lab D — Kiểm tra Hyper-V isolation prerequisites

**Mục tiêu:** Xác nhận host có đủ điều kiện trước khi thử Hyper-V mode.

**Nhiệm vụ:**

1. Kiểm tra host Windows edition/release và Hyper-V container support.
2. Kiểm tra virtualization/SLAT và hypervisor availability theo Microsoft guidance.
3. Nếu host là VM, xác minh nested virtualization từ hypervisor/cloud provider.
4. Xác nhận Docker/runtime hỗ trợ Hyper-V isolation.
5. Ghi capacity/maintenance/rollback requirements.

**PASS:** Có evidence rõ ràng về prerequisite. Nếu không có host phù hợp, ghi NOT TESTED và không tự cài Hyper-V role.

### Lab E — So sánh runtime mode và container user

**Mục tiêu:** Tách isolation mode khỏi privilege.

**Nhiệm vụ:**

1. Chạy cùng image/digest trong process mode và Hyper-V mode nếu lab host hỗ trợ.
2. Dùng runtime inspect để xác minh HostConfig isolation.
3. Trong container, chạy whoami, whoami /groups và whoami /priv.
4. So sánh account được sử dụng với Dockerfile USER/runtime config.
5. Ghi rõ container user và isolation mode là hai thuộc tính độc lập.

**PASS:** Bằng chứng cho cả mode và user; không suy ra non-admin chỉ từ Hyper-V isolation.

### Lab F — Review filesystem mount và ACL

**Mục tiêu:** Phát hiện host integration quá rộng.

**Nhiệm vụ:**

1. Review một Docker run manifest/task definition giả định có bind mount.
2. Phân loại mount là read-only/read-write và xác định dữ liệu chứa gì.
3. Xác minh ACL/SID của host path và container user.
4. Đánh dấu các mount nhạy cảm như Windows system folders, runtime data, user profile và secret directories.
5. Viết lại thiết kế để chỉ mount một thư mục lab input read-only.

**PASS:** Không có host path nhạy cảm hoặc runtime named pipe; ACL được giới hạn cho đúng workload.

### Lab G — Review Windows Pod security và HostProcess

Cho manifest Windows Pod ở Mục 15.

**Nhiệm vụ:**

1. Giải thích nodeSelector Windows chọn node pool nào.
2. Xác định runAsUserName và image digest trong Pod.
3. Giải thích vì sao Hyper-V isolation không được chọn bằng một field chuẩn trong Pod API.
4. Review một manifest HostProcess giả định và đánh dấu rủi ro host-level.
5. Đề xuất admission policy chỉ cho phép HostProcess với node agent được duyệt.

**PASS:** Phân biệt process-isolated Pod, Hyper-V-isolated container và HostProcess container; không tạo HostProcess Pod trong lab.

### Lab H — gMSA threat model

**Mục tiêu:** Xác định ranh giới danh tính domain.

**Nhiệm vụ:**

1. Vẽ luồng AD gMSA → credential spec → Windows host/runtime → container process.
2. Chỉ ra ai có quyền tạo/sửa gMSA và credential spec.
3. Liệt kê resource/domain services mà workload cần truy cập.
4. Xác định nơi audit credential retrieval và domain authentication.
5. Giải thích vì sao không copy domain password/PFX password vào image.

**PASS:** Có trust flow và owner rõ; dùng identity sandbox/diagram, không lấy domain credential thật.

### Lab I — Review image servicing và supply chain

**Mục tiêu:** Thiết kế release gate cho Windows base image.

**Nhiệm vụ:**

1. Xác định base image family, tag, digest và servicing status.
2. Liệt kê Windows OS components, .NET/native dependencies và application binaries trong SBOM.
3. Xác định host patch và image patch có lifecycle riêng như thế nào.
4. Thiết kế scan, signature/provenance, compatibility tests và canary rollout.
5. Xác định cách retire digest cũ và xử lý CVE không có patch.

**PASS:** Pipeline có immutable digest, SBOM, vulnerability decision, signature và host/image compatibility evidence.

### Lab J — Tabletop: process container bị compromise

Một worker chạy process isolation bị exploit. Telemetry cho thấy process tạo child process bất thường, truy cập volume được mount và gọi host service.

**Nhiệm vụ:**

1. Xác định container ID, image digest, host build, isolation mode và container user.
2. Phân biệt hành vi nằm trong process silo với dấu hiệu host/kernel compromise.
3. Thu thập HCS/HNS/runtime/EDR events và registry provenance.
4. Cô lập workload, thu hồi credentials và chặn network path theo incident plan.
5. Kiểm tra host integrity, driver/OS patch status và các containers cùng host.
6. Quyết định khi nào cần rebuild image, replace node hoặc nâng workload lên Hyper-V/VM boundary.

**Đầu ra:** Timeline, evidence, containment, blast radius và recovery plan. Không thực hiện exploit hoặc thử escape khỏi container.

## 20. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Windows process isolation là một VM.” | Đây là container process silo chia sẻ kernel host. |
| “Process isolation có filesystem riêng nên kernel cũng riêng.” | Filesystem/process views được cô lập nhưng kernel/driver stack dùng chung. |
| “Hyper-V isolation chỉ là tên khác của process isolation.” | Hyper-V mode dùng utility VM với kernel riêng và hypervisor boundary. |
| “Hyper-V isolation là VM Windows Server đầy đủ do team tự quản trị.” | Utility VM là môi trường tối ưu hóa cho container, không phải VM desktop/general-purpose thông thường. |
| “Hyper-V isolation loại bỏ mọi đường tấn công host.” | Hypervisor, HCS, host integration, volume, network và runtime vẫn cần bảo vệ. |
| “Hyper-V isolation nghĩa container chạy non-admin.” | Isolation mode và container user/privilege là hai trục độc lập. |
| “ContainerAdministrator luôn là host local administrator.” | Đó là quyền trong container environment; vẫn phải đánh giá host boundary và integration paths. |
| “ContainerUser bảo vệ được khỏi mọi kernel exploit.” | Non-admin giảm quyền process nhưng không tách shared host kernel trong process mode. |
| “Host và image version chỉ cần giống tên tag.” | Cần đối chiếu Windows build/OSVersion/architecture với compatibility matrix chính thức. |
| “Hyper-V isolation chạy được mọi image trên mọi Windows host.” | Chỉ các tổ hợp được Microsoft/runtime hỗ trợ mới hợp lệ. |
| “Hyper-V isolation không cần hardware virtualization.” | Utility VM cần Hyper-V/hardware virtualization support và có thể cần nested virtualization. |
| “Mọi cloud VM đều hỗ trợ nested virtualization.” | Phụ thuộc instance family, hypervisor và provider configuration. |
| “Bật Hyper-V role trên production là thay đổi nhỏ.” | Có thể cần restart và ảnh hưởng host virtualization; phải có change plan. |
| “Dockerfile quyết định process hay Hyper-V mode.” | Isolation mode thường là runtime/host decision. |
| “Docker Desktop behavior đại diện Windows Server production.” | Desktop mode và Windows Server runtime/deployment khác nhau. |
| “Docker --isolation flag tự map sang Kubernetes Pod.” | Pod API chuẩn không có field portable chọn Hyper-V isolation; xác minh runtime/provider. |
| “Windows Kubernetes HostProcess giống process-isolated container.” | HostProcess chạy process trực tiếp trên host, có quyền và rủi ro khác. |
| “HostProcess là lựa chọn tăng bảo mật cho ứng dụng Windows.” | Chỉ dùng cho node management agents thực sự cần host access. |
| “Kubernetes Windows Pod có thể dùng Linux UID/capabilities/seccomp như Linux.” | Windows có Windows-specific security context, ACL và identity semantics. |
| “gMSA cần copy domain password vào image.” | Credential spec/host integration cung cấp domain identity theo cơ chế được hỗ trợ, không nhúng password. |
| “gMSA là danh tính cloud workload.” | gMSA phục vụ domain/AD authentication; cloud IAM identity là cơ chế khác. |
| “Mount Docker named pipe giống mount thư mục dữ liệu.” | Runtime named pipe có thể cấp quyền điều khiển container host/runtime rất mạnh. |
| “Hyper-V isolation làm host mounts trở nên vô hại.” | Shared folders/host paths vẫn là đường truy cập host/data cần giới hạn. |
| “Windows image đã patch thì host không cần patch.” | Host kernel/driver và image user-mode components có servicing lifecycle riêng. |
| “Host patch tự cập nhật DLL và app dependencies trong image.” | Cần rebuild image và scan lại artifacts. |
| “Windows Server Core và Nano Server chỉ khác kích thước.” | Chúng khác components/API compatibility; chọn theo dependency. |
| “Image tag là immutable.” | Tag có thể trỏ digest mới; production nên pin digest. |
| “EDR chỉ cần chạy trong container.” | Host/runtime/orchestrator telemetry rất quan trọng; agent support phụ thuộc vendor. |
| “Container logs đủ để điều tra host compromise.” | Thu thập host, HCS/HNS, runtime, EDR, registry và orchestrator evidence. |
| “Process isolation luôn nhanh hơn trong mọi workload.” | Thường nhẹ hơn nhưng phải benchmark trên host/image/workload thực tế. |
| “Hyper-V isolation có overhead cố định.” | Chi phí phụ thuộc hardware, OS, image, runtime, concurrency và workload. |
| “Nếu Hyper-V start fail thì tự fallback process mode.” | Fallback thay đổi security boundary; cần fail closed hoặc approval/risk acceptance. |
| “Windows network mode NAT/overlay chính là container isolation mode.” | Network mode và kernel isolation là hai khái niệm riêng. |
| “Windows Firewall/HNS tự bảo vệ mọi Kubernetes Pod.” | Cần xác định policy engine/CNI và đường traffic thực tế. |
| “Hyper-V isolation thay thế network egress restrictions.” | Kernel separation không tự tạo allowlist mạng. |
| “Một container không thể ảnh hưởng container khác nếu có Hyper-V.” | Hypervisor tăng boundary, nhưng shared storage/network/runtime/control-plane vẫn có thể tạo đường ảnh hưởng. |

## 21. Checklist triển khai và nghiệm thu

### 21.1. Isolation mode và threat model

- [ ] Xác định workload owner, data classification, tenant trust và nguồn code.
- [ ] Ghi rõ lý do chọn process isolation hoặc Hyper-V isolation.
- [ ] Xác định shared-kernel risk và host blast radius nếu dùng process mode.
- [ ] Xác định Hyper-V utility VM/hypervisor requirements nếu cần kernel boundary riêng.
- [ ] Không tự fallback Hyper-V sang process mode khi virtualization lỗi.
- [ ] Phân biệt application container với Windows HostProcess node agent.
- [ ] Đánh giá host/VM/cluster separation nếu workload không tin cậy cao.

### 21.2. Host/image/runtime compatibility

- [ ] Ghi Windows host edition, release, build và architecture.
- [ ] Ghi image repository, digest, OSVersion, architecture và base image family.
- [ ] Tra compatibility matrix process/Hyper-V isolation đúng release.
- [ ] Xác nhận runtime/daemon hỗ trợ mode đã chọn.
- [ ] Xác nhận Hyper-V/hardware virtualization/nested virtualization nếu cần.
- [ ] Xác nhận cloud instance/managed node hỗ trợ mode tương ứng.
- [ ] Test start/health/stop trên canary host cùng cấu hình production.
- [ ] Lưu isolation mode thực tế qua runtime inspect hoặc orchestrator evidence.

### 21.3. Least privilege và host integration

- [ ] Chạy ContainerUser hoặc account ít đặc quyền nếu ứng dụng tương thích.
- [ ] Chỉ dùng ContainerAdministrator ở bước thực sự cần.
- [ ] Xác minh runtime identity bằng whoami/groups/privileges.
- [ ] ACL trên writable paths/registry keys/volumes chỉ cấp đúng quyền.
- [ ] Không mount host system directories, runtime data hoặc user profile.
- [ ] Không expose Docker/Containerd named pipes hoặc daemon API cho app containers.
- [ ] Volume read-only nếu workload chỉ đọc.
- [ ] Secrets/certificates được inject tại runtime và có rotation/audit.
- [ ] gMSA credential spec được bảo vệ và gắn đúng workload khi cần.
- [ ] Không cấp domain/cloud identity nếu workload không cần.

### 21.4. Kubernetes Windows workloads

- [ ] Pod chỉ schedule lên Windows node pool tương thích.
- [ ] Windows image OS version được đối chiếu với node pool build.
- [ ] Windows securityContext dùng fields được runtime/version hỗ trợ.
- [ ] Hyper-V isolation support được xác minh riêng; không suy từ Docker CLI.
- [ ] HostProcess bị cấm mặc định và chỉ allow cho node agents đã duyệt.
- [ ] HostProcess RBAC, host networking, image, user và namespace được kiểm soát.
- [ ] gMSA credential spec và integration được xác minh nếu dùng.
- [ ] Admission kiểm tra image digest, identity, mounts và Windows-specific settings.

### 21.5. Supply chain, host patching và runtime

- [ ] Base image còn được Microsoft servicing.
- [ ] Windows OS components và application dependencies có SBOM.
- [ ] Scanner hỗ trợ Windows image inventory và CVE triage.
- [ ] Host OS/driver và image user-mode patches có kế hoạch riêng.
- [ ] Rebuild, scan, sign và publish digest mới sau base image updates.
- [ ] Registry push/pull permissions theo least privilege.
- [ ] Runtime/host EDR và HCS/HNS/containerd events được thu thập.
- [ ] Isolation mode drift, unexpected admin user, mounts và network egress được cảnh báo.
- [ ] Utility VM resource/start failures được giám sát khi dùng Hyper-V mode.

### 21.6. Verification và incident readiness

- [ ] Positive test xác nhận container chạy đúng mode.
- [ ] Runtime inspect/telemetry xác nhận mode không phụ thuộc daemon default mơ hồ.
- [ ] Negative test xác nhận app container không truy cập runtime named pipe/host paths ngoài scope.
- [ ] Test filesystem ACL/volume permissions với user thực tế.
- [ ] Benchmark startup, memory, CPU, throughput và latency.
- [ ] Có canary, node capacity và rollback plan.
- [ ] Có runbook cho kernel/host compromise, utility VM failure và image compromise.
- [ ] Biết cách cô lập workload, rotate credentials và replace host/node khi cần.
- [ ] Correlate container ID, image digest, host/node, isolation mode và timestamps.
- [ ] Incident evidence không chứa secrets hoặc dữ liệu nhạy cảm không cần thiết.

## 22. Tổng kết

**Process isolation và Hyper-V isolation là hai cách tạo ranh giới Windows container khác nhau: một cách dùng process silo chia sẻ host kernel, cách còn lại thêm utility VM với kernel riêng.**

1. **Process isolation:** Nhẹ và phù hợp workload tin cậy, nhưng container dùng chung kernel/driver stack với Windows host.
2. **Hyper-V isolation:** Tạo kernel boundary riêng trong utility VM, phù hợp hơn khi cần tách workload ít tin cậy, nhưng cần virtualization support và tài nguyên bổ sung.
3. **Compatibility:** Host OS build, image OSVersion, architecture, runtime và servicing lifecycle phải nằm trong matrix được hỗ trợ.
4. **Isolation không phải privilege:** ContainerUser/ContainerAdministrator, ACL, volumes, named pipes và host integration vẫn phải được kiểm soát.
5. **Windows identity:** gMSA phục vụ domain authentication; không nhúng password vào image và không nhầm gMSA với cloud workload identity.
6. **Kubernetes:** Windows Pods dùng process isolation; Kubernetes không hỗ trợ Hyper-V-isolated Windows containers. HostProcess là process chạy trực tiếp trên host, bắt buộc host networking và không có filesystem/process isolation.
7. **Supply chain:** Pin image digest, SBOM, scan Windows components, ký artifact và rebuild khi base image được servicing.
8. **Host protection:** Patch host/driver, bảo vệ HCS/HNS/runtime, giới hạn runtime administration và thu thập host-level telemetry.
9. **Operations:** Benchmark overhead, theo dõi utility VM và không tự fallback Hyper-V sang process mode khi workload yêu cầu kernel separation.
10. **Verification:** Ghi bằng chứng isolation mode, host/image compatibility, container user, mounts và network boundaries; thực hiện tests trên host/cluster sandbox.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi không chỉ là “container chạy được trên Windows hay không?” mà là **“container đang dùng kernel nào, ranh giới nào ngăn nó ảnh hưởng host hoặc workload khác, image có tương thích và được patch không, runtime có cấp quyền host quá rộng không, và chúng ta đã xác minh isolation mode thực tế chưa?”**

## Tài liệu tham khảo chính thức

1. [Microsoft Learn — Hyper-V isolation for Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container): utility VM, kernel isolation và lợi ích.
2. [Microsoft Learn — Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility): host/image compatibility theo Windows release.
3. [Microsoft Learn — Windows container base images](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-base-image): Server Core, Nano Server và lựa chọn base image.
4. [Microsoft Learn — Container security](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-security): Windows container security boundaries và host considerations.
5. [Microsoft Learn — Container storage](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-storage): filesystem, writable layers và volumes.
6. [Microsoft Learn — Container networking](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-networking): Windows container network modes và networking architecture.
7. [Microsoft Learn — Group Managed Service Accounts for Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/gmsa-container): gMSA, credential specs và domain identity.
8. [Kubernetes — Windows containers in Kubernetes](https://kubernetes.io/docs/concepts/windows/intro/): Windows nodes, runtime và các giới hạn.
9. [Kubernetes — Windows workloads](https://kubernetes.io/docs/concepts/windows/user-guide/): Windows-specific workload configuration.
10. [Kubernetes — Windows HostProcess containers](https://kubernetes.io/docs/concepts/windows/intro/#windows-hostprocess-containers): HostProcess semantics và node-level use cases.
11. [Kubernetes — Configure gMSA for Windows Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-gmsa/): Kubernetes gMSA integration.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): admission policy và Windows-specific constraints.
13. [Microsoft Learn — Windows Server containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/): Windows container platform overview and operations.
14. [Kubernetes — Security for Windows nodes](https://kubernetes.io/docs/concepts/security/windows-security/): Windows Secret storage, file ACLs, BitLocker, ContainerUser/ContainerAdministrator and Windows security context.
15. [Kubernetes — Create a Windows HostProcess Pod](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/): HostProcess requirements, hostNetwork, supported users and limitations.
16. [Microsoft Learn — Windows container networking overview](https://learn.microsoft.com/en-us/windows-server/networking/sdn/technologies/containers/container-networking-overview): Windows Server and Hyper-V container network boundaries.
17. [Microsoft Learn — Network isolation and security for Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/container-networking/network-isolation-security): Windows Firewall/VFP behavior and Hyper-V container networking.
18. [Microsoft Learn — Upgrade Windows containers to a new OS version](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/upgrade-windows-containers): host and image upgrade lifecycle.

> **Giới hạn áp dụng:** Windows host/image compatibility, Hyper-V prerequisites, containerd/Docker support, Windows Kubernetes security fields, HostProcess behavior và gMSA integration thay đổi theo Windows Server release, Kubernetes version, runtime và cloud provider. Các lệnh/image tags/manifest trong bài là ví dụ lab, không phải cấu hình production phổ quát. Trước triển khai, kiểm tra Microsoft/Kubernetes documentation đúng version, dùng image digest đã duyệt, xác minh host build và isolation mode thực tế, test trên canary và có rollback. **Không bật Hyper-V trên production, mount runtime named pipe hoặc tự hạ Hyper-V isolation xuống process isolation để né lỗi.**
