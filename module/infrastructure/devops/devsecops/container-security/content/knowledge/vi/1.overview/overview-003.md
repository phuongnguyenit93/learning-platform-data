# Container chia sẻ kernel như thế nào so với máy ảo

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container xuyên suốt build, phân phối và vận hành workload: image, quét lỗ hổng, SBOM, registry, quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Tổng quan.  
> **Trọng tâm:** Phân biệt bản chất cô lập của container và máy ảo (VM), hiểu cơ chế dùng chung kernel và suy ra các biện pháp bảo mật cần thiết.

## 1. Vì sao câu hỏi “chia sẻ kernel” lại quan trọng?

Giả sử một node Linux đang chạy ba dịch vụ: API thanh toán, bộ xử lý tác vụ nền và dịch vụ phân tích. Mỗi dịch vụ nằm trong một container riêng. Người vận hành thấy chúng có filesystem, PID, địa chỉ IP và tập dependency khác nhau nên dễ hình dung rằng đó là ba “máy tính nhỏ” hoàn toàn độc lập.

Hình dung đó chỉ đúng một phần. Trong mô hình **container Linux thông thường**, ba dịch vụ trên là các **tiến trình do cùng một Linux kernel quản lý**. Chúng có góc nhìn khác nhau về một số tài nguyên nhờ cơ chế cô lập, nhưng mỗi lời gọi hệ thống (*system call*) vẫn đi vào kernel của node đang chạy chúng.

Với **máy ảo**, hệ điều hành bên trong mỗi VM có **kernel riêng**. Ứng dụng gọi vào kernel khách (*guest kernel*) của VM đó; hypervisor cung cấp và kiểm soát nền tảng phần cứng ảo cùng các ranh giới giữa VM với VM hoặc với host.

Sự khác biệt ảnh hưởng trực tiếp đến:

- **Phạm vi sự cố:** Lỗ hổng kernel host có thể đe dọa nhiều container trên cùng host; một lỗ hổng kernel khách thường trước hết ảnh hưởng VM tương ứng, nhưng không loại trừ đường tấn công vượt VM.
- **Cách vá lỗi:** Cập nhật thư viện trong image không tự cập nhật kernel đang chạy container; cập nhật kernel VM/host thường là trách nhiệm khác.
- **Phân tách workload:** Đối tượng không tin cậy có thể cần node riêng, VM hoặc sandbox thay vì chỉ gắn thêm nhãn “container”.
- **Quyền truy cập:** Những lựa chọn như `privileged`, `hostPID`, `hostNetwork`, `hostPath`, capability mạnh hoặc mount socket runtime làm suy yếu các ranh giới vốn có.
- **Điều tra sự cố:** Khi nghi ngờ container escape hoặc khai thác kernel, phải đánh giá cả node và những workload liên quan.

**Luận điểm chính của bài:** Container **cô lập góc nhìn và một phần khả năng tương tác của tiến trình**, còn VM **cung cấp một hệ điều hành khách với kernel riêng**. Cả hai đều có giới hạn, cần cấu hình đúng và phải được bảo trì bảo mật.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Vẽ đường đi từ ứng dụng đến kernel khi chạy container và khi chạy VM.
2. Giải thích namespaces, cgroups, capabilities, seccomp và user namespaces làm gì, không làm gì.
3. Phân biệt kernel trong image với thư viện user space và hiểu vì sao đổi distro/base image không đổi kernel host.
4. Xác định phạm vi ảnh hưởng khi phát hiện CVE ở kernel host, guest kernel, base image hoặc runtime.
5. Đề xuất mô hình cô lập phù hợp với mức độ tin cậy của workload; diễn giải cấu hình Pod phòng vệ cơ bản.
6. Tự kiểm chứng một số đặc tính của container trên môi trường thử nghiệm mà không yêu cầu đặc quyền cao.

## 2. Kernel là gì và ứng dụng sử dụng nó thế nào?

**Kernel** là phần lõi có đặc quyền cao của hệ điều hành, quản lý tiến trình, bộ nhớ, filesystem, thiết bị, mạng, quyền và các tài nguyên khác. Ứng dụng thường chạy ở **user space**, vùng thực thi ít đặc quyền hơn. Khi cần đọc file, mở socket, tạo tiến trình hoặc cấp phát tài nguyên theo cách cần hệ điều hành phối hợp, ứng dụng gọi các **system call**.

Ví dụ, một dịch vụ Go thực hiện truy vấn mạng. Từ thư viện ứng dụng, hoạt động đó cuối cùng yêu cầu các chức năng của kernel: tạo socket, gửi dữ liệu, nhận dữ liệu, đánh thức tiến trình khi có kết quả. Kernel kiểm tra quyền, chính sách và trạng thái tài nguyên liên quan.

Không phải mọi thao tác của chương trình đều là system call. Phần lớn phép tính trong bộ nhớ có thể diễn ra ở user space; các thao tác được quản lý bởi hệ điều hành mới đi qua giao diện kernel.

### 2.1. Đường đi của lời gọi hệ thống

```mermaid
flowchart TB
    subgraph L["Linux host chạy container thông thường"]
      C1["Ứng dụng trong container A"]
      C2["Ứng dụng trong container B"]
      HK["Một Linux host kernel dùng chung"]
      HW["CPU, RAM, thiết bị và network"]
      C1 -->|"system call"| HK
      C2 -->|"system call"| HK
      HK --> HW
    end
    subgraph V["Host chạy hai máy ảo"]
      V1["Ứng dụng trong VM A"] --> GK1["Guest kernel A"]
      V2["Ứng dụng trong VM B"] --> GK2["Guest kernel B"]
      GK1 --> HV["Hypervisor / lớp ảo hóa"]
      GK2 --> HV
      HV --> PH["Phần cứng vật lý"]
    end
```

Sơ đồ thể hiện **ranh giới xử lý**, không có nghĩa mọi system call trong VM đều phải đi qua hypervisor. Một lời gọi `read()` hoặc `open()` thường được guest kernel xử lý theo logic của hệ điều hành khách; chỉ những thao tác cần truy cập tài nguyên đã ảo hóa mới có thể liên quan đến hypervisor hoặc thành phần thiết bị ảo.

**Trong container:** ứng dụng → Linux system-call interface → **host kernel**.

**Trong VM:** ứng dụng → system-call interface → **guest kernel** → thiết bị ảo/hypervisor khi cần tương tác với tài nguyên ảo hóa.

### 2.2. Một container Linux không mang theo kernel riêng

Một image như `ubuntu:24.04` hoặc một image dựa trên Alpine chủ yếu chứa:

- Tệp ứng dụng, thư viện và chương trình ở user space.
- Trình thông dịch, shell, chứng chỉ và tiện ích nếu được đóng gói.
- Metadata của image, entrypoint, command, biến môi trường và cấu hình mặc định.

Image thông thường **không chứa một Linux kernel đang hoạt động riêng để khởi động**. Kernel được dùng khi container chạy do môi trường host (hoặc VM host của Docker Desktop) cung cấp.

Ví dụ, một image user space Ubuntu và một image user space Alpine chạy trên cùng Linux node vẫn dùng **cùng kernel node**, dù chúng có thư viện C, package manager và phiên bản tiện ích khác nhau. Khác biệt user space không phải khác biệt kernel.

> **Phân biệt quan trọng:** `/etc/os-release` cho biết bản phân phối của user space trong image; `uname -r` thường cho biết phiên bản kernel của môi trường Linux đang chạy. Hai kết quả không cần “cùng tên distro” hoặc cùng phiên bản.

Khả năng tương thích vẫn có giới hạn: chương trình user space có thể cần một system call hoặc tính năng kernel tối thiểu. Thay image không giúp sử dụng một tính năng mà kernel đang chạy chưa hỗ trợ.

## 3. Cơ chế container dùng để “trông như một máy riêng”

Container trên Linux dựa vào nhiều khả năng của kernel. Những cơ chế này phối hợp để tạo môi trường phù hợp cho tiến trình, nhưng **không tạo thêm một kernel mới**.

### 3.1. Namespaces: mỗi nhóm tiến trình thấy một phần thế giới

**Namespace** thay đổi góc nhìn mà tiến trình có đối với một loại tài nguyên kernel. Các dạng thường gặp:

| Namespace | Điều được cô lập hoặc thay đổi góc nhìn | Ví dụ trong container |
|---|---|---|
| **PID** | Không gian định danh và khả năng nhìn thấy tiến trình | Tiến trình ứng dụng có thể thấy mình là PID 1 trong container |
| **Mount** | Cây mount của filesystem | Container thấy root filesystem và mount riêng theo cấu hình |
| **Network** | Interface, địa chỉ IP, route, bảng cổng và nhiều trạng thái mạng | Container có loopback và interface mạng riêng |
| **UTS** | Hostname và domain name UTS | Container có hostname không giống host |
| **IPC** | Một số tài nguyên giao tiếp liên tiến trình | Hạn chế chia sẻ IPC giữa nhóm tiến trình |
| **User** | Ánh xạ UID/GID giữa namespace và namespace cha | UID 0 trong container có thể ánh xạ sang UID không đặc quyền trên host |
| **Cgroup** | Góc nhìn đối với đường dẫn cgroup | Giảm mức lộ cấu trúc cgroup của hệ thống |
| **Time** | Góc nhìn với một số đồng hồ hệ thống được hỗ trợ | Dùng trong các trường hợp yêu cầu môi trường thời gian riêng |

Không phải container nào cũng bật tất cả namespace; mức cô lập còn phụ thuộc runtime, kernel và cấu hình được truyền vào. Ví dụ, cấu hình dùng network namespace của host sẽ làm giảm cô lập mạng, ngay cả khi PID namespace vẫn riêng.

**PID 1 trong container** là PID 1 *theo PID namespace của container*; nó không đồng nghĩa với PID 1 của host. Kernel vẫn có cách định danh/quản lý những tiến trình đó trong các namespace liên quan.

### 3.2. cgroups: giới hạn và đo lường tài nguyên

**Control groups (cgroups)** cho phép kernel đặt giới hạn, phân bổ và ghi nhận mức dùng CPU, bộ nhớ, tiến trình cùng một số tài nguyên được hỗ trợ. Container runtime và orchestrator thường cấu hình cgroups để tránh một workload dùng hết tài nguyên của node.

Chẳng hạn:

- Container A được đặt bộ nhớ tối đa 256 MiB.
- Container B được cấp yêu cầu CPU nhất định và giới hạn CPU.
- Giới hạn PID giúp giảm một số tình huống tiến trình con nhân lên bất thường.

Các giới hạn này **không tạo kernel riêng** và cũng không phải bằng chứng phần mềm không thể tấn công kernel. Chúng là một lớp quản lý tài nguyên và giảm tác động của vài kiểu tiêu thụ tài nguyên.

### 3.3. Root filesystem và lớp ghi không phải là kernel

Runtime thường ghép image layers và lớp ghi bằng các cơ chế filesystem (ví dụ overlay filesystem khi phù hợp), rồi đặt root filesystem của tiến trình trong mount namespace. Container vì vậy có thể nhìn thấy `/bin`, `/usr` hoặc `/app` khác host.

Tuy nhiên:

- Đường dẫn filesystem là góc nhìn và quyền đối với các đối tượng do **kernel host** quản lý.
- Volume được mount có thể cho phép chia sẻ dữ liệu giữa container, Pod hoặc host.
- Mount đường dẫn host nhạy cảm sẽ mở ra một lối truy cập vượt ra khỏi root filesystem mặc định.
- `readOnlyRootFilesystem` chỉ giới hạn khả năng ghi vào root filesystem của container; volume có quyền ghi vẫn có thể ghi được.

Sự khác biệt giữa “nhìn thấy thư mục khác” và “có kernel riêng” rất quan trọng khi phân tích container escape.

## 4. Máy ảo cô lập bằng cách nào?

VM là một môi trường máy tính ảo được **hypervisor** tạo và quản lý. VM nhận các tài nguyên ảo như CPU, RAM, đĩa và card mạng. Một hệ điều hành khách được khởi động bên trong VM và **guest kernel** quản lý các tiến trình của VM đó.

### 4.1. Các lớp của một VM

```mermaid
flowchart TB
    APP["Ứng dụng trong VM"] --> US["Guest user space"]
    US --> GK["Guest kernel"]
    GK --> VDEV["Thiết bị / tài nguyên ảo hóa"]
    VDEV --> HV["Hypervisor"]
    HV --> PHY["CPU, RAM, thiết bị vật lý"]
```

Phân biệt một vài khái niệm:

- **Guest kernel:** kernel của hệ điều hành chạy trong VM, thường được cập nhật cùng hệ điều hành đó.
- **Hypervisor:** thành phần điều phối và cô lập tài nguyên giữa các VM, có thể chạy trực tiếp trên nền tảng ảo hóa hoặc phối hợp với một host OS tùy kiến trúc.
- **Host OS/host kernel:** có vai trò khác nhau tùy sản phẩm và kiểu hypervisor. Không nên mặc định mọi hypervisor đều có cùng kiến trúc.
- **Ảo hóa phần cứng:** cơ chế CPU và nền tảng hỗ trợ thực thi nhiều guest với các ranh giới bộ nhớ và tài nguyên được quản lý.

VM thông thường cung cấp một biên giới cô lập khác với container do từng VM có guest kernel riêng. Nhưng VM cũng **không có bảo đảm bất khả xâm phạm**: vẫn có lỗ hổng hypervisor, thiết bị ảo, cấu hình mạng/đĩa, kernel khách và lỗi quản lý định danh.

### 4.2. Container và VM không loại trừ nhau

Một hệ thống có thể dùng nhiều lớp:

```mermaid
flowchart TB
    HOST["Server vật lý / nền tảng cloud"]
    HOST --> VM1["VM Linux A: kernel A"]
    HOST --> VM2["VM Linux B: kernel B"]
    VM1 --> PA["Pod ứng dụng 1"]
    VM1 --> PB["Pod ứng dụng 2"]
    VM2 --> PC["Pod ứng dụng 3"]
    PA --> CA["Container A"]
    PB --> CB["Container B"]
    PC --> CC["Container C"]
```

Trong ví dụ này:

- Container A và B cùng dùng **kernel A** của VM A.
- Container C dùng **kernel B** của VM B.
- Kernel A và kernel B riêng biệt, dù các VM có thể chia sẻ cùng phần cứng vật lý.
- Nếu host vật lý hoặc hypervisor có sự cố, ảnh hưởng có thể vượt phạm vi một VM; nếu kernel A bị ảnh hưởng, trọng tâm đánh giá đầu tiên là các workload trong VM A.

Đây là mô hình phổ biến khi node Kubernetes là máy ảo. **“Host” của container** khi đó là hệ điều hành Linux của VM node, không nhất thiết là máy vật lý bên dưới.

## 5. So sánh container và máy ảo theo tiêu chí vận hành, bảo mật

| Tiêu chí | Container Linux thông thường | Máy ảo thông thường |
|---|---|---|
| Kernel | Dùng chung kernel của node Linux | Mỗi VM có guest kernel riêng |
| Cách chạy ứng dụng | Tiến trình trên kernel node, có namespaces/cgroups/chính sách | Tiến trình trên guest OS, được guest kernel quản lý |
| Đóng gói | Image gồm user space, filesystem và metadata ứng dụng | VM image thường gồm hệ điều hành khách và đĩa boot |
| Chi phí khởi tạo | Thường thấp vì không phải boot một guest OS đầy đủ | Thường cao hơn do khởi động guest OS |
| Mật độ workload | Thường có thể triển khai nhiều workload nhỏ trên cùng node | Thường tốn thêm tài nguyên cho guest OS mỗi VM |
| Khả năng chạy OS khác kernel | Không trực tiếp: Linux container cần Linux kernel tương thích | VM có thể chạy một guest OS tương thích với nền tảng ảo hóa |
| Vá kernel | Vá kernel của node/VM host chạy container | Vá guest kernel của từng VM; đồng thời duy trì hypervisor/host |
| Vượt ranh giới cô lập | Có thể liên quan lỗi kernel/runtime, cấu hình đặc quyền và chia sẻ host resource | Có thể liên quan lỗi hypervisor/virtual device, cấu hình chia sẻ và lỗi host |
| Phạm vi lỗi kernel | Có thể ảnh hưởng nhiều container trên cùng node | Lỗi guest kernel thường trong VM đó; đường vượt VM phải đánh giá riêng |
| Kiểm soát chính | Namespace, cgroups, UID, capabilities, seccomp, MAC, mount, policy | Guest hardening, hypervisor isolation, tài nguyên ảo, mạng, IAM, cập nhật guest/host |
| Trường hợp thường gặp | Dịch vụ ứng dụng, batch job, microservices, workload Kubernetes | Môi trường cần OS riêng, phân vùng tin cậy mạnh hơn, node Kubernetes, workload không đồng nhất |

**Không nên suy diễn:** “VM luôn an toàn hơn trong mọi hệ thống” hoặc “container không đủ bảo mật”. Mức độ an toàn thực tế còn tùy cấu hình, loại workload, mức phơi bày, bản vá, quyền cấp và hạ tầng vận hành. VM tăng một lớp ranh giới kiến trúc hữu ích; container có thể an toàn khi dùng đúng môi trường và phòng vệ nhiều lớp.

## 6. Khi nào kernel chung trở thành rủi ro?

### 6.1. Một system call là điểm tiếp xúc với kernel

Một tiến trình container hợp lệ có thể gọi nhiều system call do ứng dụng hoặc thư viện sử dụng. Nếu kernel có lỗ hổng có thể bị khai thác bởi lời gọi từ user space, container bị chiếm quyền có thể trở thành vị trí xuất phát của tấn công vào kernel node.

Chuỗi tình huống minh họa:

```mermaid
flowchart LR
    A["Endpoint API có lỗ hổng"] --> B["Kẻ tấn công chiếm tiến trình container"]
    B --> C["Tiếp cận kernel qua syscall / interface được phép"]
    C --> D{"Có lỗ hổng hoặc cấu hình nguy hiểm?"}
    D -->|"Có thể khai thác"| E["Tăng quyền / vượt cô lập"]
    D -->|"Bị chặn / không khai thác được"| F["Tác động bị giới hạn bởi lớp phòng vệ"]
    E --> G["Nguy cơ ảnh hưởng node và workload cùng node"]
```

Đây là **mô hình rủi ro**, không khẳng định bất kỳ container nào bị RCE đều tự động vượt được container. Việc khai thác còn phụ thuộc phiên bản kernel, khả năng tiếp cận giao diện, quyền, chính sách, tính khả thi của lỗ hổng và các lớp giảm thiểu đã bật.

### 6.2. Vì sao UID 0 bên trong container cần được hiểu đúng?

Một tiến trình có thể có **UID 0 trong user namespace của mình**. Điều đó không nhất thiết tương đương UID 0 trên host nếu đã cấu hình ánh xạ user namespace. Ngược lại, nếu thiếu cô lập danh tính và tiến trình được cấp đặc quyền rộng, chạy root có thể tăng khả năng gây hậu quả.

Ngoài UID, quyền thực tế còn đến từ:

- **Linux capabilities:** phân chia một phần quyền đặc biệt; ví dụ `CAP_SYS_ADMIN` có phạm vi rộng và cần tránh nếu không bắt buộc.
- **seccomp:** chặn hoặc lọc system call theo policy.
- **AppArmor/SELinux:** kiểm soát truy cập bắt buộc nếu host hỗ trợ và đang áp dụng profile phù hợp.
- **Mount/device:** những tài nguyên host nào đã được chia sẻ cho container.
- **Host namespace:** tiến trình có cùng network/PID/IPC namespace với host hay không.
- **Socket runtime và Kubernetes API token:** tiến trình có thể ra lệnh cho hệ thống quản lý khác ở mức quyền nào.

**Chạy non-root là một bước quan trọng nhưng không thay thế tất cả các lớp trên.**

### 6.3. “Privileged container” nguy hiểm ở đâu?

Chạy container `--privileged` hoặc đặt `securityContext.privileged: true` thường mở rộng rất mạnh quyền được cấp, truy cập thiết bị và phạm vi một số kiểm soát bảo mật. Nó có thể làm mất hiệu quả của nhiều ranh giới mà ta trông đợi ở container.

Những cấu hình khác cũng cần đánh giá nghiêm ngặt:

| Cấu hình/cách chia sẻ | Rủi ro cần xem xét |
|---|---|
| `privileged: true` | Mở rộng đặc quyền và khả năng tương tác với hệ thống, có thể vô hiệu hóa nhiều giới hạn |
| `hostPID: true` | Pod chia sẻ không gian PID của node, tăng khả năng quan sát/tương tác với tiến trình host tùy quyền |
| `hostNetwork: true` | Pod chia sẻ network namespace với node, thay đổi biên giới network và khả năng ràng buộc cổng |
| `hostPath` gắn đường dẫn nhạy cảm | Có thể đọc/ghi dữ liệu host tùy đường dẫn và quyền; rủi ro đặc biệt với đường dẫn hệ thống |
| Mount `/var/run/docker.sock` | Nếu daemon Docker có quyền mạnh và socket truy cập được, workload có thể yêu cầu daemon thực hiện thao tác trên host |
| Thêm nhiều capabilities | Tăng tập thao tác có đặc quyền mà tiến trình được phép thực hiện |
| Tự gắn token Kubernetes không cần thiết | Nếu bị lộ, danh tính workload có thể bị dùng để gọi API theo RBAC đang có |

Đặc quyền nào “cần thiết” phải được chứng minh theo chức năng thực tế, đồng thời giới hạn bằng chính sách và thiết kế node. Đặc biệt, việc gắn socket container runtime hoặc hostPath nhạy cảm không thể được coi là an toàn chỉ vì image có ít gói hoặc đã được quét CVE.

## 7. Phân biệt lỗ hổng kernel, runtime và image

Ba loại phát hiện bảo mật có **địa điểm khắc phục khác nhau**.

| Phát hiện | Thành phần liên quan | Nên kiểm tra và khắc phục ở đâu? |
|---|---|---|
| Lỗ hổng trong thư viện user space (ví dụ một gói xử lý TLS trong image) | Phần mềm đóng gói trong image | Sửa dependency/base image, rebuild, quét lại và redeploy image |
| Lỗ hổng Linux kernel đang chạy trên node | Kernel host/VM node | Cập nhật kernel của node, thực hiện reboot/rotation khi cần, xác minh kernel thực tế sau cập nhật |
| Lỗ hổng container runtime, runtime shim hoặc thành phần orchestration | Phần mềm quản lý container ở node | Cập nhật runtime/node component, kiểm tra phạm vi ảnh hưởng và khả năng khai thác |
| Lỗ hổng guest kernel trong VM riêng | Hệ điều hành khách của VM đó | Vá guest OS/guest kernel, khởi động kernel mới theo yêu cầu |
| Lỗ hổng hypervisor hoặc thiết bị ảo | Nền tảng ảo hóa | Làm việc với đơn vị quản lý host/cloud, cập nhật nền tảng theo hướng dẫn |
| Image giả mạo hoặc bị sửa trong registry | Artifact và chuỗi cung ứng | Kiểm tra digest, chữ ký/provenance, quyền push, tài khoản CI và manifest triển khai |
| Pod chạy privileged hoặc mount hostPath nguy hiểm | Chính sách triển khai/runtime | Sửa cấu hình Pod, admission policy và quyền trên node |

**Ví dụ về nhầm lẫn khi xử lý sự cố:** Scanner CI báo “image không có CVE nghiêm trọng” không thể chứng minh kernel node không có CVE. Ngược lại, nếu lỗ hổng nằm trong thư viện của image, chỉ vá kernel node có thể không xử lý được lỗ hổng đó.

### 7.1. SBOM nói gì về kernel?

**SBOM (Software Bill of Materials)** liệt kê thành phần phần mềm của artifact mà công cụ khảo sát được. SBOM tạo từ **container image** thường mô tả phần mềm, gói và thư viện trong image; nó **không tự động đại diện cho phiên bản kernel thực tế mà workload sẽ chia sẻ ở môi trường đích**.

Do đó cần hai nguồn kiểm kê bổ sung nhau:

1. **Inventory của image/artifact:** digest, SBOM, phụ thuộc, kết quả scan, provenance.
2. **Inventory runtime/node:** phiên bản kernel, cấu hình host, runtime, các Pod đang chạy, node mapping, bản vá và trạng thái chính sách.

Lỗ hổng kernel phải được đánh giá theo **kernel thực chạy và điều kiện triển khai**, không chỉ theo giá trị tên distro trong Dockerfile.

### 7.2. Tại sao phải “roll” node khi vá kernel?

Khi cập nhật gói kernel trên đĩa, kernel đang chạy không nhất thiết chuyển ngay sang phiên bản mới. Tùy nền tảng, việc đưa bản vá vào thực thi có thể cần khởi động lại node, thay node bằng node đã vá, hoặc dùng cơ chế live patch được hỗ trợ và kiểm chứng.

Trong Kubernetes, quy trình thường cân nhắc:

- Kiểm tra node nào đang chạy kernel bị ảnh hưởng và các workload nằm trên đó.
- Chuẩn bị dung lượng để chuyển tải workload.
- Thực hiện **cordon/drain/replace/reboot** theo quy trình phù hợp với tính sẵn sàng, disruption budget và đặc tính ứng dụng.
- Xác minh lại kernel đang chạy, runtime và tình trạng workload sau thay đổi.

Chi tiết vận hành khác nhau giữa Kubernetes tự quản, nền tảng managed và hệ điều hành node bất biến. Quan trọng là **kiểm chứng trạng thái thực chạy**, không chỉ dựa vào thông báo “đã cài bản cập nhật”.

## 8. Thực hành quan sát sự chia sẻ kernel

Bài thực hành dưới đây chỉ **quan sát**, không yêu cầu `--privileged`, không mount socket hoặc thư mục host và không sửa kernel. Thực hiện trên máy thử nghiệm có Docker Engine/CLI hoạt động; ưu tiên môi trường Linux để so sánh dễ hiểu.

### 8.1. Quan sát ở Linux host và hai container

Trên **máy Linux host**:

```bash
uname -r
cat /etc/os-release
```

Trong hai container sử dụng user space khác nhau:

```bash
docker run --rm --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges alpine:latest \
  sh -c 'uname -r; cat /etc/os-release'

docker run --rm --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges ubuntu:24.04 \
  sh -c 'uname -r; cat /etc/os-release'
```

**Quan sát dự kiến trên Linux host thông thường:**

1. `uname -r` của host và cả hai container cho cùng kernel release.
2. `/etc/os-release` trong các container có thể khác nhau vì user space đến từ image khác nhau.
3. Thay base image không tự thay đổi kernel đang chạy.

Các tag như `latest` có thể di chuyển theo thời gian, nên câu lệnh trên phục vụ **thí nghiệm học tập**, không phải quy ước pin image production. Khi phát hành, dùng digest đã kiểm tra và chính sách xác minh artifact.

**Ngoại lệ cần ghi nhớ:**

- **Docker Desktop trên Windows/macOS** thường chạy Linux containers trong **một môi trường VM Linux**. `uname -r` bên trong container phản ánh **kernel Linux của VM đó**, không phải kernel Windows hoặc XNU của hệ điều hành desktop.
- **Linux container chạy bên trong VM Kubernetes node** chia sẻ kernel của **VM node**, không phải trực tiếp kernel của máy chủ vật lý.
- Các runtime sandbox, lớp ảo hóa khác hoặc công cụ giả lập có thể cho kết quả/biên giới khác mô hình container Linux thông thường; cần biết runtime thực tế.

### 8.2. Quan sát tiến trình trong PID namespace

Chạy lệnh sau để đọc thông tin của tiến trình PID 1 **như container đang nhìn thấy**:

```bash
docker run --rm --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges alpine:latest \
  sh -c 'echo "Kernel:"; uname -r; echo "PID 1:"; cat /proc/1/comm; echo "Process:"; ps'
```

Nếu công cụ `ps` trong image cung cấp đủ chức năng, danh sách thường ngắn và không cho thấy toàn bộ tiến trình host. Điều này minh họa **PID namespace**: việc nhìn thấy tập PID khác không đồng nghĩa có kernel khác.

Cũng cần hiểu `/proc` là giao diện thông tin do kernel tạo, và một phần kết quả có thể được lọc/ảo hóa theo namespace hoặc mount. Không thể suy ra mọi chi tiết của host chỉ từ một file trong `/proc`.

### 8.3. Quan sát từ Kubernetes bằng quyền đọc

Nếu bạn có quyền truy cập cluster thử nghiệm:

```bash
kubectl get pods -A -o wide
kubectl get nodes -o wide
kubectl describe node <node-name>
```

Từ bảng Pod, ghi lại **node** của hai Pod. Nếu cùng node Linux với container runtime thông thường, các container thuộc hai Pod đó dùng cùng kernel node, dù thuộc các namespace Kubernetes khác nhau.

Lưu ý: `namespace` trong Kubernetes là cơ chế nhóm và phân quyền tài nguyên API; nó **khác** với Linux namespace do kernel cung cấp. Namespace Kubernetes riêng **không tự tạo kernel riêng**.

Nếu cluster đa hệ điều hành hoặc dùng runtime sandbox, trước khi suy luận cần xác định OS, node và runtime class cho từng workload. Tránh kết luận chỉ từ tên image hoặc tên namespace.

### 8.4. Câu hỏi kiểm tra sau thí nghiệm

- Hai image có tên distro khác nhau nhưng cho cùng `uname -r`. Điều này chứng minh gì? **Chúng đang sử dụng cùng kernel của môi trường Linux host đang chạy container** trong thí nghiệm.
- Nếu `uname -r` trên máy Windows khác container Linux thì sao? **Không mâu thuẫn**, vì Docker Desktop chạy Linux VM làm host của container.
- Nếu `ps` trong container chỉ thấy vài tiến trình, có phải đã có guest kernel? **Không**. Đó có thể là góc nhìn PID namespace trên cùng host kernel.

## 9. Bảo vệ ranh giới kernel trong Docker và Kubernetes

Khi biết tiến trình container đi vào kernel chung, ta cần giảm **khả năng tiếp xúc không cần thiết**, **mức đặc quyền**, **tài nguyên được chia sẻ** và **mức lan truyền hậu quả**. Không có biện pháp đơn lẻ nào thay thế được việc cập nhật kernel và runtime.

### 9.1. Những lớp phòng vệ cụ thể

| Lớp phòng vệ | Tác dụng chính | Giới hạn cần hiểu |
|---|---|---|
| Chạy non-root | Hạn chế quyền mặc định của tiến trình | Chưa giải quyết mọi lỗ hổng kernel hay socket đặc quyền |
| User namespaces/rootless khi phù hợp | Ánh xạ danh tính, giảm tác động của UID 0 trong container | Không thay thế kiểm soát mount, syscall và network |
| Drop capabilities | Giảm những thao tác đặc quyền mà tiến trình có thể yêu cầu | Vẫn có system call thông thường cần được kiểm soát |
| Seccomp `RuntimeDefault` | Giảm tập system call được cho phép theo profile runtime | Không bảo đảm mọi system call cho phép đều vô hại |
| AppArmor/SELinux | Ràng buộc truy cập tài nguyên theo chính sách | Cần profile/chính sách hiệu lực, hợp với workload |
| Read-only root filesystem | Giảm việc ghi/sửa file trong filesystem gốc | Writable volume còn quyền ghi riêng |
| Hạn chế `hostPath`, host namespaces, device, socket | Giữ ranh giới với tài nguyên host | Có workload hệ thống cần ngoại lệ, phải đánh giá riêng |
| Cgroups requests/limits/PID | Giảm tác động của tiêu thụ tài nguyên quá mức | Không cách ly lỗ hổng kernel |
| Pod Security Admission/policy | Chặn cấu hình rủi ro trước khi workload chạy | Không thay thế RBAC, NetworkPolicy và kiểm tra image |
| Cập nhật node/kernel/runtime | Xử lý lỗ hổng ở chính lớp dùng chung | Cần lập kế hoạch downtime/rollout và xác minh phiên bản |
| Tách node/VM/sandbox | Giảm số workload cùng chia sẻ một kernel trực tiếp | Có chi phí tài nguyên, vận hành và ranh giới mới |

### 9.2. Manifest Pod với các giới hạn ban đầu

Một Pod cho ứng dụng HTTP không cần quyền hệ thống có thể bắt đầu từ cấu hình sau:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-kernel-boundary-demo
  namespace: demo-security
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    runAsGroup: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Minh họa: thay <actual-digest> bằng digest thật đã kiểm chứng.
      image: registry.example.com/team/api@sha256:<actual-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
```

Đây là cấu hình **cần điều chỉnh theo ứng dụng**: image phải hỗ trợ chạy UID đã chọn, không yêu cầu ghi vào filesystem gốc, và chính sách seccomp phải tương thích với system call ứng dụng cần. Namespace, registry và digest đều là giá trị ví dụ; không triển khai trước khi thay dữ liệu hợp lệ và xác minh hành vi.

Các trường liên quan trực tiếp đến câu hỏi chia sẻ kernel:

- `seccompProfile: RuntimeDefault` yêu cầu bộ lọc system call mặc định do runtime hỗ trợ; giảm giao diện kernel mà tiến trình có thể sử dụng.
- `capabilities.drop: ["ALL"]` loại bỏ các capability bổ sung để giảm quyền tương tác có đặc quyền.
- `allowPrivilegeEscalation: false` ngăn một số con đường nâng đặc quyền cho tiến trình.
- `runAsNonRoot` và `runAsUser` giảm việc chạy ứng dụng với đặc quyền root.
- `automountServiceAccountToken: false` ngăn gắn token API khi ứng dụng không cần, giảm phạm vi hậu quả khi container bị xâm nhập.
- `requests`/`limits` cung cấp cơ sở quản lý tài nguyên; không nên nhầm với cô lập kernel.

Cấu hình này **không tự vá kernel node**. Trong production còn cần network policy, quyền đọc/ghi dữ liệu, secrets, policy admission, kiểm tra image và giám sát runtime.

### 9.3. Đừng nhầm một namespace Kubernetes với ranh giới node

Trong Kubernetes:

- **Pod** là đơn vị lập lịch. Các container trong cùng Pod chia sẻ **network namespace** và có thể dùng chung volume; việc chia sẻ thêm namespace phụ thuộc cấu hình (ví dụ `shareProcessNamespace` cho tiến trình).
- **Kubernetes namespace** tổ chức tài nguyên API, hỗ trợ RBAC/quota/policy; không bắt buộc Pod thuộc hai namespace Kubernetes khác nhau phải ở hai node.
- **Node** là môi trường chạy kubelet/runtime/kernel; đây là ranh giới then chốt khi phân tích kernel dùng chung.
- **Cluster** chứa nhiều node, có thể bao gồm cả Linux và Windows node; không giả định một kernel áp dụng cho toàn cluster.

Để giảm tác động nếu một kernel bị khai thác, có thể **phân tách workload theo node pool, mức độ tin cậy hoặc loại sandbox**, đồng thời hạn chế quyền để một container không thể tác động lên hạ tầng xung quanh.

## 10. Khi nào nên dùng container, VM hoặc sandbox bổ sung?

Hãy bắt đầu bằng **mô hình đe dọa**: ai có thể đưa mã vào workload, dữ liệu được xử lý nhạy cảm đến đâu, mức độ đa thuê bao ra sao và hậu quả nếu bị mất ranh giới cô lập.

| Tình huống | Cách tiếp cận có thể phù hợp | Lý do/điều kiện |
|---|---|---|
| Microservices nội bộ, cùng một nhóm tin cậy | Container thông thường, hardening và policy đầy đủ | Nhẹ, triển khai nhanh; cần kernel/node được bảo trì |
| Workload Internet-facing có nhiều tác nhân nhập dữ liệu | Container với quyền tối thiểu, policy mạng, image control và runtime monitoring; cân nhắc node riêng | Hạn chế hậu quả khi API bị khai thác |
| Mã do khách hàng hoặc bên thứ ba cung cấp, mức tin cậy thấp | VM riêng, sandbox runtime hoặc lớp cô lập mạnh hơn nếu được hỗ trợ | Giảm việc các mã ít tin cậy trực tiếp dùng chung kernel host |
| Nhu cầu chạy các hệ điều hành/kernel khác nhau | VM hoặc nền tảng ảo hóa tương ứng | Container thường không cung cấp guest kernel riêng |
| Job xử lý dữ liệu rất nhạy cảm theo yêu cầu phân vùng | Phân tách node/VM, bổ sung kiểm soát dữ liệu và danh tính | Phạm vi tin cậy cần gắn với độ nhạy của tài sản |
| Pod giám sát hệ thống cần quyền host | Workload hệ thống chuyên biệt, node/policy phù hợp và ngoại lệ được kiểm soát | Có thể cần đặc quyền, nên giới hạn số lượng và phạm vi |

Một số công nghệ bổ sung các cách tiếp cận khác nhau:

- **Kata Containers** có thể chạy workload container trong máy ảo nhẹ để thêm ranh giới guest kernel.
- **gVisor** dùng cơ chế chặn/xử lý nhiều lời gọi hệ thống qua lớp kernel ở user space nhằm giảm giao diện kernel host trực tiếp của workload.
- Các nền tảng **sandboxed container** khác có thể kết hợp VM, user-space kernel hoặc cơ chế riêng.

Không nên coi các lựa chọn trên là tương đương về kỹ thuật hoặc bảo đảm an toàn. Cần đánh giá tính tương thích syscall, hiệu năng, I/O, network, thiết bị, khả năng quan sát, vận hành và mô hình tin cậy thực tế. Sandbox bổ sung **không thay thế** kiểm soát identity, secrets, image integrity và bản vá.

## 11. Những trường hợp dễ hiểu sai

### 11.1. “Tôi dùng Ubuntu container trên Windows, vậy nó đang chạy Windows kernel?”

Thông thường, **Linux container trên Docker Desktop cho Windows** chạy bên trong một Linux VM hoặc môi trường WSL2. Kernel mà tiến trình Linux container gọi đến là **Linux kernel của môi trường đó**. Không có chuyện Linux syscall được xử lý trực tiếp như một Windows syscall của host thông thường.

Windows containers là mô hình khác: **process isolation** có thể chia sẻ kernel Windows host theo các điều kiện tương thích; **Hyper-V isolation** bổ sung một utility VM làm ranh giới riêng. Khi so sánh phải nêu rõ loại container và chế độ cách ly.

### 11.2. “Mỗi Pod Kubernetes có kernel riêng vì có IP riêng?”

Không. Pod thường có network namespace và IP theo mô hình mạng Kubernetes nhưng **không tạo guest kernel riêng**. Nhiều Pod trên cùng node Linux thông thường dùng chung kernel node.

### 11.3. “Dùng Alpine thì kernel cũng là Alpine?”

Không. Alpine trong image nói về **user space**. Kernel đang chạy thuộc môi trường node. Một node với kernel được phân phối bởi hệ điều hành khác vẫn có thể chạy container có user space Alpine nếu tương thích.

### 11.4. “Đã quét image thì không cần vá host?”

Không. Quét image không thay thế kiểm kê, quét và vá kernel/runtime của node. Cần nhìn hai lớp artifact và runtime như hai đối tượng quản trị bảo mật khác nhau.

### 11.5. “Nếu container có root, nó luôn là root của host?”

Không luôn đúng; user namespace có thể ánh xạ UID khác nhau và capabilities/policy điều chỉnh quyền thực tế. Tuy vậy, root trong container vẫn cần hạn chế, nhất là khi có mount/socket/thiết bị được chia sẻ hoặc cơ chế cô lập yếu.

### 11.6. “VM luôn không bị ảnh hưởng bởi lỗi host?”

Không. Lỗ hổng hypervisor, thiết bị ảo và cấu hình chia sẻ có thể tạo đường ảnh hưởng vượt guest. VM cung cấp ranh giới khác, không phải lời bảo đảm tuyệt đối.

## 12. Tình huống phân tích: một node có hai đội cùng triển khai

**Bối cảnh:** Node `node-17` chứa Pod `invoice-api` của đội tài chính và Pod `parser-job` của đội tích hợp. Hai Pod thuộc hai Kubernetes namespace và sử dụng hai image khác nhau. `parser-job` xử lý file do bên ngoài gửi lên và đôi khi chạy mã chuyển đổi ít tin cậy.

**Sự kiện:** Một file đầu vào khai thác lỗi parser làm tiến trình bên trong `parser-job` chạy lệnh trái phép. Image đã được scanner duyệt nhưng Pod được cấp capability rộng hơn mức cần thiết. Node cũng đã chậm nhận bản cập nhật kernel.

**Các câu hỏi cần trả lời:**

1. Namespace Kubernetes khác nhau có đủ bảo vệ `invoice-api` không?
2. Lỗ hổng kernel node, nếu tồn tại và khai thác được từ container, ảnh hưởng đến phạm vi nào?
3. Vì sao chỉ rebuild `parser-job` bằng image mới có thể chưa xử lý hết rủi ro?
4. Biện pháp lâu dài nào phù hợp khi `parser-job` phải xử lý mã hoặc dữ liệu ít tin cậy?

**Phân tích mẫu:**

- Hai Pod cùng node nên trên mô hình Linux thông thường chúng vẫn chia sẻ kernel. **Kubernetes namespace khác nhau không phải ranh giới kernel**.
- Khi có chỉ dấu khai thác kernel hoặc vượt cô lập, cần đánh giá **node và các workload cùng node**, quyền của service accounts, network, secret và bằng chứng runtime. Không tự mặc định mọi Pod đã bị xâm nhập, nhưng phạm vi điều tra phải bao trùm tài sản có thể chịu ảnh hưởng.
- Rebuild image xử lý lỗ hổng **trong image** nếu có; nó không sửa kernel đang chạy, không thu hồi secret bị lộ và không khắc phục mặc định capability quá rộng trong manifest.
- Với job xử lý đầu vào ít tin cậy, giảm capabilities, dùng seccomp/MAC, giảm quyền mạng và API, cân nhắc **node pool riêng, VM/sandbox runtime**, rà soát kernel patching và thu thập telemetry để phát hiện sớm.

Nếu đây là sự cố thật, việc cô lập cần đi kèm bảo toàn log, metadata, image digest và thời gian sự kiện; xoay vòng credential bị ảnh hưởng, điều tra gốc rễ và khôi phục từ artifact đã được xác minh.

## 13. Bài tập lựa chọn biện pháp kiểm soát

Hãy điền nguyên nhân và hành động khắc phục cho từng tình huống trước khi xem gợi ý.

| Tình huống | Câu hỏi | Gợi ý đáp án |
|---|---|---|
| Image Ubuntu và Alpine báo cùng kernel release | Có lỗi image không? | Không nhất thiết; hai user space khác nhau có thể chạy trên cùng kernel host |
| CVE liên quan Linux kernel node | Sửa Dockerfile có đủ? | Không; cập nhật kernel/node, xác minh runtime và phạm vi workload |
| Pod cần chạy root chỉ để ghi `/tmp` | Có cách giảm quyền? | Chạy non-root và cấp volume ghi tạm phù hợp thay vì mặc định root |
| Container có quyền đọc Docker socket host | Vì sao đáng lo? | Có thể gửi yêu cầu tới daemon có đặc quyền, mở rộng hậu quả |
| Hai Pod thuộc hai Kubernetes namespace trên cùng node | Đã tách kernel chưa? | Chưa, trừ khi có kiến trúc runtime/sandbox đặc thù với ranh giới riêng |
| Ứng dụng trong VM gọi `open()` | System call có đi thẳng vào kernel máy vật lý không? | Thường đi vào guest kernel; tương tác với phần cứng ảo hóa có thể có bước hypervisor |
| Scanner không tìm thấy lỗi trong SBOM image | Kernel node an toàn chưa? | Chưa thể kết luận; cần inventory và đánh giá kernel/runtime riêng |
| Workload chạy mã do khách hàng gửi | Container thông thường có luôn đủ? | Cần threat model, có thể phải dùng node/VM/sandbox cách ly hơn |

### Câu hỏi tự luận ngắn

**Câu 1:** Giải thích vì sao `uname -r` giống nhau trong hai container không có nghĩa image giống nhau.  
*Định hướng:* Phiên bản kernel thuộc node Linux chung; image đóng gói user space và có thể khác hoàn toàn về thư viện hoặc ứng dụng.

**Câu 2:** Vì sao `seccomp` và cập nhật kernel là hai lớp phòng vệ bổ sung, không thay thế nhau?  
*Định hướng:* Seccomp giảm giao diện syscall tiến trình sử dụng; bản vá xử lý lỗi tồn tại trong kernel. Profile vẫn có syscall được phép, và không phải lỗi nào cũng ngăn bằng seccomp.

**Câu 3:** Để đánh giá một lỗ hổng có thể dẫn đến container escape, cần biết ít nhất những thông tin nào?  
*Định hướng:* Phiên bản kernel thực chạy, runtime, user namespaces, capabilities, seccomp/MAC, mount/device/socket, loại workload, điều kiện khai thác, node mapping và các bản vá.

**Câu 4:** Khi chạy container bên trong một Kubernetes node là VM, “host kernel của container” là gì?  
*Định hướng:* Kernel Linux của **VM node**; VM node có thể chạy trên hypervisor của nền tảng vật lý/cloud.

## 14. Checklist dành cho DevSecOps

Trước khi tuyên bố rằng một môi trường container đã được cô lập phù hợp, hãy tự kiểm tra:

- [ ] Biết rõ node nào đang chạy workload, node là máy vật lý hay VM, và kernel nào thực sự phục vụ container.
- [ ] Có inventory và quy trình cập nhật kernel, container runtime cùng nền tảng ảo hóa nếu có.
- [ ] Kiểm soát ai có thể tạo Pod privileged, host namespace, hostPath hoặc mount socket runtime.
- [ ] Workload thông thường chạy non-root, hạn chế capabilities và sử dụng seccomp/MAC phù hợp.
- [ ] Đặt requests/limits, giới hạn PID và quan sát mức tiêu thụ tài nguyên.
- [ ] RBAC, service account, secrets và network được giới hạn theo chức năng.
- [ ] Image có nguồn rõ ràng, digest, SBOM, kết quả kiểm tra và cơ chế phân phối đáng tin.
- [ ] Workload ít tin cậy được đánh giá khả năng phân tách node/VM/sandbox.
- [ ] Giám sát runtime có thể gắn sự kiện với Pod, image digest, node và kernel version.
- [ ] Có quy trình phản ứng khi nghi ngờ container escape, bao gồm bảo toàn chứng cứ và đánh giá những workload cùng node.

Đây là bảng kiểm định hướng để bắt đầu threat modeling và review cấu hình, không phải chứng nhận rằng hệ thống đã an toàn tuyệt đối.

## 15. Thuật ngữ then chốt

- **Kernel:** Nhân hệ điều hành quản lý tài nguyên, tiến trình, thiết bị và quyền.
- **User space:** Vùng thực thi ứng dụng/thư viện ít đặc quyền hơn kernel.
- **System call (syscall):** Giao diện mà chương trình dùng để yêu cầu dịch vụ từ kernel.
- **Linux namespace:** Cơ chế tạo góc nhìn riêng về những loại tài nguyên kernel.
- **cgroups:** Cơ chế theo dõi, giới hạn và phân bổ một số tài nguyên cho nhóm tiến trình.
- **Host kernel:** Kernel của môi trường Linux trực tiếp chạy container; môi trường đó có thể là VM.
- **Guest kernel:** Kernel của hệ điều hành chạy bên trong máy ảo.
- **Hypervisor:** Thành phần tạo/quản lý các môi trường máy ảo và tài nguyên ảo hóa.
- **Container runtime:** Phần mềm hỗ trợ tạo, chạy và quản lý container theo đặc tả liên quan.
- **Container escape:** Tình huống kẻ tấn công vượt ranh giới cô lập dự kiến của container, có thể tương tác với host hoặc tài nguyên ngoài phạm vi được phép.
- **Defense in depth:** Dùng nhiều lớp phòng vệ để khi một lớp lỗi, các lớp còn lại giảm khả năng và hậu quả tấn công.

## 16. Ghi nhớ cốt lõi

Hãy giữ ba hình ảnh sau khi làm việc với container security:

1. **Container Linux thông thường = các tiến trình được kernel host cô lập và quản lý**, không có guest kernel riêng; namespaces thay đổi góc nhìn, cgroups kiểm soát tài nguyên và các lớp chính sách hạn chế hành vi.
2. **VM = hệ điều hành khách có guest kernel riêng trên nền tảng ảo hóa**; ứng dụng xử lý syscall qua guest kernel, còn hypervisor kiểm soát tài nguyên ảo hóa và ranh giới VM.
3. **Bảo mật container phải bảo vệ cả image lẫn lớp runtime/node**. Quét image, SBOM và xác minh registry bảo vệ chuỗi cung ứng; hạn quyền, seccomp, Pod policies, cập nhật kernel/runtime, phân tách workload, giám sát và ứng phó sự cố bảo vệ môi trường dùng chung.

Từ việc hiểu đúng kernel dùng chung, bạn có thể giải thích vì sao một container trông độc lập nhưng vẫn phụ thuộc vào bảo mật node, đồng thời chọn đúng lớp kiểm soát khi thiết kế, build, phân phối và vận hành workload container.

