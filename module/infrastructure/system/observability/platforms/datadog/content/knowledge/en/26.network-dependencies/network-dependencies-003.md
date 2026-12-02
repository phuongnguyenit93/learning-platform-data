# Điều kiện system-probe, eBPF và quyền theo hệ điều hành

Một host có Datadog Agent đang chạy, CPU metrics đều đặn và logs gửi thành công vẫn có thể chưa thu được dữ liệu mạng. Cloud Network Monitoring cần thêm những thành phần và điều kiện khác với một integration chỉ đọc số liệu thông thường.

Trên Linux, đường quan sát có thể phụ thuộc eBPF cùng quyền truy cập kernel. Trên Windows, cơ chế thu dùng driver tương ứng. Trong container, quyền của process, các namespaces, mounts và chính sách triển khai tiếp tục ảnh hưởng khả năng quan sát.

Bài học thuộc phần **Mạng và phụ thuộc** của chương trình học Datadog. Bạn sẽ xác định điều kiện chạy system-probe theo môi trường, phân loại lỗi và kiểm chứng dữ liệu mạng bằng một luồng hoạt động biết trước.

Các chi tiết sản phẩm được đối chiếu tại mốc **29/11/2026**. Trước triển khai, dùng tài liệu tương ứng với phiên bản Agent, OS, kernel, chart hoặc Operator đang chọn.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích vai trò của system-probe trong đường thu dữ liệu mạng.
- Phân biệt điều kiện của Cloud Network Monitoring với các tính năng khác cùng sử dụng system-probe.
- Lập bảng kiểm môi trường Linux, Windows và container.
- Hiểu quan hệ giữa kernel, eBPF loader, BTF, headers và cơ chế tương thích.
- Phân biệt quyền OS, container capabilities, Kubernetes RBAC và quyền gửi dữ liệu.
- Xác định lỗi nằm ở admission, startup, probe, truyền dữ liệu nội bộ hay egress.
- Nghiệm thu bằng một kết nối thực tế và ghi rõ giới hạn quan sát.

Bài không yêu cầu mở toàn bộ quyền của host để thử cho nhanh. Mục tiêu là biết thành phần nào cần quyền gì và xác nhận bằng chứng của đúng đường thu.

## 2. system-probe nằm ở đâu trong đường dữ liệu?

Một mô hình khái niệm cho quan sát mạng:

```mermaid
flowchart LR
    A[Hoạt động mạng của workload] --> K[Kernel hoặc driver được hỗ trợ]
    K --> S[system-probe và module liên quan]
    S --> C[Thành phần Agent thu nhận dữ liệu]
    C --> T[Gắn ngữ cảnh tài nguyên và tags]
    T --> E[Đường gửi tới Datadog]
    E --> U[Giao diện quan sát mạng]
```

Đây là mô hình để phân lớp điều tra, không phải sơ đồ process cố định cho mọi phiên bản Agent.

Điều quan trọng là mỗi mũi tên có thể có lỗi riêng:

- Workload chưa tạo traffic trong khoảng đang xem.
- Kernel hoặc nền tảng không hỗ trợ cơ chế cần dùng.
- Module chưa được bật hoặc probe nạp thất bại.
- Thành phần Agent không đọc được dữ liệu từ system-probe.
- Metadata không nhận diện được endpoint.
- Dữ liệu không tới đúng Datadog site.
- Truy vấn cuối cùng lọc sai phạm vi.

Một trạng thái tổng thể của Agent không tự chứng minh mọi bước đã thành công.

### 2.1. Tách phần cần quyền sâu khỏi các phần khác

Theo mô hình mặc định Datadog mô tả, Agent Linux thường chạy bằng user `dd-agent`, còn system-probe chạy bằng root. Trên Windows, system-probe dùng LOCAL_SYSTEM. Các thành phần có vai trò và quyền khác nhau; không mặc định phải đổi toàn bộ Agent sang tài khoản có quyền cao hơn để giải quyết một lỗi module. [Agent Data Security](https://docs.datadoghq.com/data_security/agent/).

Khi triển khai bằng container, xác nhận cách tách thành phần của chart hoặc manifest thực tế. Không suy ra một container có quyền phù hợp sẽ tự cấp quyền cho container khác.

## 3. Cùng system-probe không có nghĩa cùng điều kiện hỗ trợ

Các tính năng có thể dùng thành phần quan sát hệ thống nhưng có yêu cầu khác nhau:

| Khả năng | Câu hỏi cần xác nhận |
|---|---|
| Cloud Network Monitoring, CNM | Có thu được kết nối và dữ liệu mạng theo nền tảng không? |
| Universal Service Monitoring, USM | Runtime, protocol và phương án thu có được hỗ trợ không? |
| TCP Queue Length | Có điều kiện riêng cho check và phần eBPF của nó không? |
| Các tính năng security | Cơ chế và quyền của sản phẩm đó là gì? |
| Network Path | Có active tests hoặc cấu hình khác cần xem xét không? |

USM có trang yêu cầu riêng về Agent, nền tảng, giao thức và giới hạn. Vì vậy, việc CNM chạy không phải bằng chứng mọi khả năng USM cũng chạy trên cùng môi trường. [Universal Service Monitoring Setup](https://docs.datadoghq.com/universal_service_monitoring/setup/).

Bản khai nên ghi chính xác:

```text
Mục tiêu đợt này:
  Cloud Network Monitoring cho nhóm workload thử nghiệm

Không suy diễn:
  CNM hoạt động → mọi module system-probe đều hoạt động
```

Đây là cách giữ phạm vi nghiệm thu. Nếu sau đó bật thêm một module, đánh giá điều kiện và kết quả của module đó riêng.

### 3.1. eBPF không thay thế mọi tín hiệu ứng dụng

Dữ liệu kết nối mạng có thể cho thấy endpoint, lưu lượng hoặc các thông tin được hỗ trợ, nhưng không tự thay thế toàn bộ APM traces.

Việc một dịch vụ gọi database không có nghĩa bạn đã có span cho mọi query, context của từng request hoặc thông báo lỗi bên trong ứng dụng.

Chọn tín hiệu theo câu hỏi:

- CNM để điều tra các giao tiếp và phụ thuộc quan sát được.
- APM để đặt hoạt động trong hành trình request theo instrumentation.
- Logs để đọc chi tiết lỗi.
- Metrics để nhìn xu hướng và tài nguyên.

## 4. Bảng quyết định theo môi trường

Tại mốc tra cứu, hướng dẫn CNM mô tả Linux dùng eBPF, với yêu cầu kernel tối thiểu và các ngoại lệ backport; Windows dùng network kernel driver và hỗ trợ host, không phải Windows containers; macOS không thuộc nền tảng CNM được hỗ trợ. [Cloud Network Monitoring Setup](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/).

| Môi trường | Điểm bắt đầu kiểm tra |
|---|---|
| Linux host hoặc VM | Distribution, kernel thực đang chạy, Agent và module |
| Linux container trên node tự quản | Kernel node, runtime, capabilities, mounts và profiles |
| Kubernetes trên Linux nodes | Node image, chart/Operator, rendered pod và admission policy |
| Windows host | OS/Agent được hỗ trợ, thành phần driver và dịch vụ |
| Windows container | Không suy ra hỗ trợ CNM từ việc Windows host được hỗ trợ |
| Managed/serverless | Tìm phương án được hỗ trợ riêng, không giả định có eBPF host access |
| macOS development | Có thể chuẩn bị cấu hình, nhưng không dùng làm bằng chứng CNM Linux đã hoạt động |

### 4.1. Ghi cả sản phẩm và topology

Một kết quả “PASS trên Linux” chưa đủ chi tiết. Hãy ghi:

```text
Sản phẩm/module:
Agent version:
OS distribution:
Kernel release và architecture:
Host/VM/container/Kubernetes/managed:
Runtime và node image:
Chart/Operator version nếu có:
Điểm đặt Agent:
Workload và luồng mạng kiểm chứng:
```

Nếu nhóm nodes dùng nhiều image hoặc kernel khác nhau, coi đó là nhiều nhóm cần kiểm tra. Một node thành công không chứng minh cả cluster có cùng điều kiện.

## 5. Linux: kernel thực quan trọng hơn tên image ứng dụng

### 5.1. Container dùng kernel của môi trường chạy

Một image có tên Ubuntu không tự quyết định kernel mà process đang sử dụng. Khi container chạy trên node, khả năng kernel liên quan tới node hoặc lớp thực thi mà nền tảng cung cấp.

Vì vậy, trước khi sửa image Agent, cần biết kernel thực đang chạy ở đâu.

Các lệnh đọc trong môi trường Linux thông thường:

```bash
uname -r
uname -m
cat /etc/os-release
```

Diễn giải:

- `uname -r`: kernel release đang được nhìn từ môi trường.
- `uname -m`: kiến trúc CPU.
- `/etc/os-release`: user space distribution của nơi bạn đọc.

Trong container, file OS release có thể mô tả image, không phải node OS. Đối chiếu thêm inventory node của nền tảng.

### 5.2. Phiên bản kernel là chỉ dấu, không phải toàn bộ điều kiện

Kernel mới thường có thêm khả năng, nhưng tên version không chứng minh mọi cấu hình, hook và quyền cần thiết đều sẵn sàng.

Các distribution có thể backport tính năng. Kernel tùy biến hoặc môi trường được quản lý cũng có thể khác với bản phổ biến.

Một bản kiểm tra cần xét:

1. OS/kernel có trong phạm vi hỗ trợ của tính năng không?
2. Agent và artifact có phù hợp architecture không?
3. Cơ chế loader của phiên bản đó có dữ liệu tương thích cần thiết không?
4. Quyền và security profile có cho phép thao tác không?
5. Probe có thực sự load và attach thành công không?

Đừng nâng kernel chỉ vì thấy một lỗi permission. Cũng đừng cấp thêm quyền khi log cho thấy probe không tương thích.

## 6. Hiểu eBPF, BTF và các cách nạp probe

### 6.1. eBPF cần một chuỗi bước thực tế

Ở mức khái niệm:

```text
Chuẩn bị chương trình
  → tạo tài nguyên cần thiết
  → kernel kiểm tra và nạp
  → gắn vào điểm quan sát
  → nhận sự kiện hoặc dữ liệu
  → chuyển cho thành phần sử dụng
```

Thư viện libbpf mô tả các giai đoạn như open, load và attach; nạp thành công chưa đồng nghĩa chương trình đã được gắn và đang quan sát hoạt động mong muốn. [Linux Kernel: libbpf Overview](https://docs.kernel.org/bpf/libbpf/libbpf_overview.html).

Vì thế, một log chỉ nói “bắt đầu system-probe” chưa phải bằng chứng đã thu mạng.

### 6.2. BTF và CO-RE giải quyết vấn đề tương thích nào?

BTF là metadata về kiểu và những thông tin liên quan BPF. CO-RE là cơ chế giúp chương trình BPF đã biên dịch thích ứng với các kernel khác nhau trong phạm vi hỗ trợ.

Chúng không phải credential và không thay thế quyền nạp/attach probe. [Linux Kernel: BTF](https://docs.kernel.org/bpf/btf.html), [libbpf và CO-RE](https://docs.kernel.org/bpf/libbpf/libbpf_overview.html).

Một kiểm tra đọc đơn giản trên Linux có thể là:

```bash
ls -l /sys/kernel/btf/vmlinux
```

Nếu file có, bạn mới xác nhận một dữ kiện của môi trường. Điều đó không chứng minh toàn bộ tính năng đã hoạt động.

Nếu file không có, cũng chưa được kết luận “mọi eBPF đều không chạy”. Phải xem loader và những đường tương thích mà Agent/module đó hỗ trợ.

### 6.3. Kernel headers không phải yêu cầu giống nhau cho mọi module

Một số đường biên dịch tại runtime cần headers khớp kernel đang chạy. Một số đường khác dùng artifact hoặc thông tin tương thích theo cơ chế riêng.

Ví dụ, tài liệu TCP Queue Length nêu phần eBPF biên dịch tại runtime cần kernel headers thích hợp. Không suy ra yêu cầu này áp dụng nguyên vẹn cho mọi tính năng system-probe. [TCP Queue Length](https://docs.datadoghq.com/integrations/tcp-queue-length/).

Khi gặp lỗi, phân loại:

| Dấu hiệu trong log | Hướng kiểm tra |
|---|---|
| Thiếu headers hoặc dữ liệu biên dịch | Cơ chế loader, package và đường mount tương ứng |
| Không đọc được dữ liệu kiểu | BTF hoặc nguồn metadata mà phiên bản đó dùng |
| Verifier hoặc attach lỗi | Tương thích chương trình, hook và kernel |
| Permission denied | Quyền, capabilities hoặc policy |
| Thành phần khởi động nhưng không có traffic | Module, điểm quan sát và hoạt động thực tế |

Không cài toàn bộ bộ công cụ phát triển trên mọi host chỉ vì một môi trường từng thiếu headers. Trước hết xác định module và đường nạp đang được sử dụng.

## 7. Quyền Linux có nhiều lớp

### 7.1. User và capabilities

Một user có UID 0 bên trong container không nhất thiết có mọi khả năng quản trị trên host. Capabilities và môi trường runtime tiếp tục giới hạn những thao tác có thể thực hiện.

Ngược lại, việc thêm một capability không làm mọi chính sách khác tự biến mất.

Những nhóm quyền cần xem trong artifact chính thức gồm:

| Nhóm thao tác | Điều cần xác nhận |
|---|---|
| Nạp và gắn chương trình quan sát | Quyền cần thiết theo kernel và module |
| Đọc ngữ cảnh process | Phạm vi PID, proc và quyền đọc |
| Truy cập metadata container | Runtime integration và mounts tương ứng |
| Làm việc với tài nguyên mạng | Quyền network theo hướng dẫn |
| Tạo socket hoặc file trạng thái | User, ownership và volume |
| Tài nguyên kernel/module | Những giới hạn và đường dẫn mà deployment cần |

Đây là nhóm yêu cầu để đọc cấu hình, không phải danh sách capabilities đủ dùng cho mọi trường hợp.

### 7.2. Không sao chép một capability đơn lẻ thành công thức chung

Bạn có thể thấy các tên như `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE` hoặc các capabilities liên quan BPF trong những hướng dẫn khác nhau.

Cách dùng đúng là đối chiếu artifact cho:

- Sản phẩm đang bật.
- Phiên bản Agent.
- Kernel và OS.
- Kiểu deployment.
- Các module cùng được chọn.

Không kết luận rằng “chỉ cần CAP_BPF” hoặc “cứ privileged là đúng” từ một ví dụ thuộc tính năng khác.

Nếu muốn thu hẹp quyền so với cấu hình đã được hỗ trợ, cần kiểm chứng đầy đủ phạm vi chức năng sau thay đổi. Việc container vẫn Running chưa chứng minh mọi probe cần thiết còn hoạt động.

### 7.3. Seccomp, AppArmor và SELinux là các lớp khác nhau

| Lớp | Câu hỏi |
|---|---|
| Seccomp | System calls cần dùng có bị lọc không? |
| AppArmor | Profile có cho phép truy cập tài nguyên/thao tác cần thiết không? |
| SELinux | Domain, label và policy có cho phép không? |
| Filesystem permissions | Process có đọc/ghi đúng file hoặc socket không? |
| Capabilities | Process có khả năng OS cần dùng không? |

Trong Kubernetes, privileged mode có thể vô hiệu hóa hoặc vượt qua nhiều giới hạn của các lớp trên và cấp capabilities rộng. Vì vậy, nó thay đổi nhiều hơn một lỗi cụ thể; không nên dùng thay cho việc xác định nguyên nhân. [Kubernetes: Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/).

Khi profile chính thức cho một phương án yêu cầu cấu hình đặc biệt, ghi rõ nó tác động vào container nào và vì sao. Không áp dụng cùng thay đổi cho tất cả application pods.

## 8. Mounts và namespaces: quyền có nhưng nhìn sai nơi vẫn thiếu dữ liệu

Trong container, hai câu hỏi phải đi cùng nhau:

1. Process có được phép đọc không?
2. Process đang nhìn thấy tài nguyên nào?

Một mount `/proc` của container không tự đồng nghĩa nhìn được toàn bộ process của host theo cách module cần.

Bảng kiểm artifact:

| Thành phần | Điều cần xem |
|---|---|
| Proc/process view | Đường đọc và PID namespace có phù hợp không? |
| Cgroups | Có metadata đúng node và phiên bản cgroup không? |
| Tracefs/debugfs | Đường mount có tồn tại và đúng với node OS không? |
| Runtime socket | Có cần cho metadata và được mount đúng không? |
| Socket nội bộ system-probe | Các thành phần liên quan có cùng đường truy cập không? |
| Auth hoặc trạng thái dùng chung | Volume và quyền file có nhất quán không? |

Không tạo một host directory rỗng chỉ để container start rồi coi yêu cầu đã được đáp ứng. Một đường dẫn có tên đúng nhưng không có filesystem hay nội dung cần thiết vẫn không giải quyết việc quan sát.

### 8.1. Read-only mount không tự biến mọi thao tác qua socket thành read-only

Khi đọc một cấu hình có runtime socket, phân biệt quyền trên filesystem với API mà socket cung cấp.

Một nhãn `:ro` trên bind mount không phải bằng chứng rằng mọi API gọi qua socket chỉ có khả năng đọc. Cần hiểu tài nguyên đã được đưa vào container và hạn chế theo kiến trúc được hỗ trợ.

Mục đích của kiểm tra này là mô tả đúng quyền triển khai, không thêm mounts chỉ vì một ví dụ khác có chúng.

### 8.2. Immutable node OS có thể dùng bố cục khác

Ví dụ, tài liệu Datadog cho Talos mô tả host paths không tồn tại, tracefs ở đường riêng và runtime compilation không được hỗ trợ. Chart/Operator phù hợp xử lý nhiều khác biệt này; một mount từ ví dụ Linux thông thường có thể khiến Agent không khởi động hoặc probe không attach. [Datadog: Kubernetes Distributions](https://docs.datadoghq.com/containers/kubernetes/distributions/#Talos).

Bài học là phải ghi node image/distribution vào bản khai. Tên “Kubernetes” chưa đủ để chọn mounts.

Không sao chép toàn bộ các thay đổi riêng của Talos sang Ubuntu, COS hoặc Bottlerocket. Mỗi nhánh có hướng dẫn tương ứng.

## 9. Kubernetes: tách RBAC khỏi quyền trên node

Kubernetes RBAC quyết định quyền đối với API resources. Nó không tự cấp quyền Linux để nạp eBPF.

Ngược lại, một container có OS capabilities chưa chắc đọc được metadata qua Kubernetes API nếu service account không có quyền thích hợp.

| Loại quyền | Ví dụ tác động |
|---|---|
| Kubernetes RBAC | Đọc metadata pods/nodes theo role |
| Pod admission policy | Pod có được tạo với security context/mounts đó không? |
| Container security context | User, capabilities và profiles khi process chạy |
| Node OS policy | SELinux, AppArmor hoặc môi trường kernel thực tế |
| Filesystem/mounts | Những tài nguyên nhìn thấy từ container |

Một lỗi `Forbidden` từ API và một lỗi permission khi attach probe cần hai hướng kiểm tra khác nhau.

### 9.1. Feature flag không phải toàn bộ manifest

Với Helm, cấu hình CNM có dạng:

```yaml
datadog:
  networkMonitoring:
    enabled: true
```

Với Datadog Operator, feature tương ứng có thể được chọn trong phần:

```yaml
spec:
  features:
    npm:
      enabled: true
```

Đây là các đoạn cấu hình theo hai phương án triển khai khác nhau, không phải hai file cùng cần áp dụng. Phải đối chiếu phiên bản chart/CRD và hoàn thiện cấu hình chung của deployment.

Tên `npm` trong cấu hình có thể được giữ vì lịch sử tên sản phẩm, trong khi tài liệu giao diện gọi là CNM. Đọc đúng schema thay vì tự đổi tên field theo tên marketing.

### 9.2. Kiểm tra artifact thực sự được triển khai

Trước rollout, xem rendered resources của công cụ đang dùng:

- Container system-probe có được sinh ra không?
- Module có được bật trong đúng cấu hình không?
- Capabilities và profiles nằm ở đúng cấp/container không?
- Volumes và mounts có cùng tên, đúng đường không?
- Service account và RBAC có phù hợp không?
- Node selector/tolerations có đưa Agent đến đúng node group không?
- Resource requests/limits có cho thành phần quan sát đủ chạy không?

Sau rollout, đọc pod thực tế. Admission hoặc cơ chế mutation có thể tạo kết quả khác file values ban đầu.

### 9.3. Pod Running khác module hoạt động

Một pod Running hoặc Ready có thể chỉ phản ánh điều kiện liveness/readiness đã cấu hình.

Để nghiệm thu CNM, cần thêm log/status cho module và dữ liệu luồng kiểm chứng. Không dùng trạng thái pod làm bước cuối cùng.

Pod Security Standards có thể hạn chế hostPath, capabilities và cấu hình đặc quyền. Nếu deployment bị từ chối, đọc policy và phạm vi ảnh hưởng thay vì sửa quyền Kubernetes API của application service account. [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

Nếu cần một cấu hình đặc biệt cho hạ tầng quan sát, thiết kế phạm vi phù hợp deployment đó. Không thay đổi mọi namespace workload chỉ để một Agent được admission.

## 10. Windows: driver và service theo cơ chế riêng

Windows CNM dùng driver mạng được hỗ trợ; không áp dụng kernel headers, BTF hoặc Linux capabilities như thể đây là Linux.

Một bản khai Windows cần:

```text
Windows edition/version/build:
Agent version và architecture:
Cách cài:
Thành phần driver được chọn:
Trạng thái dịch vụ:
File cấu hình đang được dùng:
Policy có thể ảnh hưởng driver:
Luồng traffic kiểm chứng:
```

Theo hướng dẫn CNM, phải cài Agent với thành phần network driver phù hợp và bật module. Các tùy chọn installer cũ có thể đã deprecated; lấy lệnh từ luồng cài đặt đúng phiên bản thay vì tái sử dụng một chuỗi MSI nhiều năm trước. [CNM Setup cho Windows](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/#setup).

### 10.1. Phần cấu hình bật module

Trong phương án host Agent, nội dung module có dạng:

```yaml
network_config:
  enabled: true
```

Vị trí cấu hình thông thường trên Windows là:

```text
C:\ProgramData\Datadog\system-probe.yaml
```

Trên Linux host thông thường, file tương ứng thường ở:

```text
/etc/datadog-agent/system-probe.yaml
```

Đây là file/cấu hình module, không phải nội dung thay thế toàn bộ `datadog.yaml`.

Giữ các phần cấu hình khác đang cần trong cùng file. Đừng ghi đè một file có modules khác bằng ví dụ hai dòng.

### 10.2. Các lệnh đọc để lập inventory

Ví dụ PowerShell:

```powershell
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, BuildNumber, OSArchitecture

Get-Service |
    Where-Object { $_.Name -like '*datadog*' } |
    Select-Object Name, Status, StartType

Get-CimInstance Win32_SystemDriver |
    Where-Object { $_.DisplayName -match 'Datadog' } |
    Select-Object Name, DisplayName, State, StartMode
```

Danh sách tìm theo display name là bước inventory, không phải bộ kiểm tra đầy đủ mọi driver. Nếu không có kết quả, đối chiếu tên component từ installer và log thực tế trước khi kết luận.

Datadog có hướng dẫn cài và vận hành Windows riêng. Cài đặt, service account và đường binary có thể khác khi chọn vị trí tùy chỉnh. [Datadog Agent trên Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/).

### 10.3. Khi service chạy nhưng không có dữ liệu

Kiểm tra lần lượt:

1. Đúng component driver đã được cài chưa?
2. Driver có được load theo trạng thái và logs không?
3. Module thực sự được bật trong cấu hình có hiệu lực chưa?
4. Có lỗi quyền, policy hoặc tương thích OS/Agent không?
5. Có traffic biết trước sau khi module sẵn sàng không?
6. Đường Agent tới Datadog có hoạt động không?
7. Query trong giao diện có lọc đúng host và thời gian không?

Không tắt cơ chế kiểm soát driver của toàn máy chỉ từ một triệu chứng chung. Xác định thông báo lỗi và phương án cài đặt được hỗ trợ.

## 11. SELinux, AppArmor và cập nhật OS

Trên một hệ thống có mandatory access control, quyền user hoặc capabilities chưa phải toàn bộ kết quả.

Khi thấy permission denied, ghi:

- Thao tác bị từ chối.
- Process/container liên quan.
- Tài nguyên hoặc hook đang truy cập.
- Profile/domain đang áp dụng.
- Thời điểm bắt đầu lỗi.
- Thay đổi OS/Agent gần nhất.

Một thay đổi label sau nâng cấp OS có thể khác với thiếu capability. Đổi capability không nhất thiết giải quyết được label sai.

### 11.1. Tránh suy luận từ một host đã tắt policy

Nếu môi trường thử đang chạy với policy khác production, ghi điều đó vào kết quả. “PASS ở thử nghiệm” chưa chứng minh deployment sẽ hoạt động trong môi trường enforcing.

Cách kiểm tra có giá trị hơn:

1. Chuẩn bị node/host thử có policy đại diện.
2. Dùng artifact đúng phiên bản.
3. Ghi log denial nếu có.
4. Điều chỉnh đúng thành phần theo hướng dẫn và quy trình quản lý policy.
5. Kiểm tra lại module cùng luồng traffic.

Không dùng “tắt SELinux/AppArmor” làm tiêu chí hoàn thành bài.

### 11.2. Nâng kernel hoặc Agent là một thay đổi cần kiểm chứng lại

Sau nâng cấp, kiểm tra không chỉ version:

- Module nạp lại thành công.
- Probe attach thành công theo bằng chứng sẵn có.
- Luồng traffic mẫu có dữ liệu mới.
- Metadata/tag mapping còn đúng.
- Resource overhead không thay đổi ngoài kỳ vọng.
- Các node nhóm khác nhau không bị bỏ sót.

Một lần reboot có thể thay kernel thực đang chạy, trong khi trước đó package mới đã được cài nhưng chưa có hiệu lực.

## 12. Môi trường được quản lý: chọn nhánh hỗ trợ riêng

Không phải nền tảng mang nhãn Linux/container đều cho quyền quan sát node.

Ví dụ ECS Fargate có đường CNM riêng được mô tả với chế độ eBPF-less và trạng thái Preview tại mốc tra cứu. Đây không phải cấu hình eBPF host thông thường. [CNM trên ECS Fargate](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/setup/#setup).

Điều cần quyết định:

| Câu hỏi | Kết quả thiết kế |
|---|---|
| Có thể triển khai collector trên node không? | Chọn đường host/node nếu được hỗ trợ |
| Chỉ có quyền trong task hoặc workload? | Xem phương án riêng cho nền tảng |
| Tính năng đang Preview? | Ghi điều kiện tham gia và giới hạn kiểm chứng |
| Không có phương án phù hợp? | Chọn các tín hiệu khác và ghi khoảng trống |

Đừng biến tên một option “eBPF-less” của sản phẩm A thành bảo đảm sản phẩm B chạy được. Cơ chế thay thế có thể khác phạm vi và dữ liệu.

Tương tự, khả năng một integration cloud lấy metrics không tạo ra quyền kernel trong workload. Hai đường cần được đánh giá độc lập.

### 12.1. Phương án bổ sung khi không có quyền kernel

Tùy mục tiêu, có thể xem xét:

- Cloud metrics của dịch vụ.
- APM instrumentation được runtime hỗ trợ.
- Logs ứng dụng hoặc proxy.
- Flow logs do nền tảng cung cấp.
- Kiểm tra network path được hỗ trợ.

Mỗi tín hiệu có giới hạn riêng. Ghi rõ câu hỏi nào trả lời được và câu hỏi nào chưa đủ dữ liệu, thay vì coi đây là những nguồn thay thế hoàn toàn tương đương.

## 13. Phân biệt lỗi thu cục bộ và lỗi gửi đi

Một quy trình phân lớp:

```text
Deployment được chấp nhận?
  ↓
system-probe khởi động?
  ↓
module được bật?
  ↓
probe/driver thu được dữ liệu?
  ↓
thành phần Agent đọc được?
  ↓
dữ liệu gửi đến đúng site?
  ↓
giao diện có scope đúng?
```

### 13.1. Lỗi socket nội bộ khác lỗi kết nối Internet

Nếu Agent không truy cập được socket system-probe, cần xem đường socket, mount, ownership và thành phần đang chạy.

Mở thêm egress ra Internet không giải quyết một socket path sai.

Ngược lại, khi dữ liệu đã thu cục bộ nhưng không gửi được, thay đổi eBPF capabilities thường không phải bước phù hợp.

### 13.2. API key không phải quyền kernel

Datadog API key phục vụ xác thực ở đường dữ liệu cần nó. API key đúng không cấp `system-probe` quyền nạp chương trình trên Linux.

Tương tự, root trên host không tự bảo đảm credential hoặc site đích đúng.

Ghi riêng trong bản thiết kế:

- Quyền và cấu hình thu cục bộ.
- Credential và kết nối tới Datadog.
- Quyền người dùng để xem dữ liệu trong giao diện.

### 13.3. Egress theo sản phẩm và site

Datadog mô tả traffic Agent chủ động đi ra tới các đích theo sản phẩm/site. CNM và các khả năng khác có đường gửi tương ứng; không mặc định một lần kiểm tra HTTPS tới một domain bất kỳ đã nghiệm thu mọi intake. [Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

Xác định proxy, DNS và firewall ở đường thực tế của Agent. Không yêu cầu mở inbound tới system-probe từ Internet để giải quyết việc Agent gửi dữ liệu.

## 14. Thu bằng chứng ở đúng môi trường

### 14.1. Linux host có systemd

Ví dụ lệnh đọc:

```bash
sudo datadog-agent status

sudo systemctl status datadog-agent-sysprobe

sudo journalctl -u datadog-agent-sysprobe   --since "15 minutes ago" --no-pager
```

Các tên service và binary phải được đối chiếu với cách cài hiện tại. Trong container hoặc OS không dùng systemd, dùng lệnh/status phù hợp deployment thay vì kết luận lỗi chỉ vì unit này không tồn tại.

Datadog có tài liệu lệnh Agent theo nền tảng. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

### 14.2. Kubernetes

Các lệnh đọc minh họa:

```bash
kubectl get pods -n observability -o wide

kubectl describe pod AGENT_POD -n observability

kubectl logs AGENT_POD -n observability -c system-probe --since=15m
```

Thay namespace, pod và container bằng tên thực tế. Một chart có thể tách containers khác ví dụ.

Khi pod không được tạo, xem events và lỗi admission trước. Khi container đang restart, xem cả trạng thái kết thúc và log instance trước nếu còn khả dụng.

### 14.3. Logs trên host

Datadog liệt kê `system-probe.log` cùng các logs Agent khác. Thư mục thông thường là `/var/log/datadog/` trên Linux và `C:\ProgramData\Datadog\logs` trên Windows. [Agent Log Files](https://docs.datadoghq.com/agent/configuration/agent-log-files/).

Khi chia sẻ bằng chứng, chọn đoạn lỗi và thời gian liên quan. Không cần đính kèm toàn bộ cấu hình có secret chỉ để chứng minh module đang chạy.

### 14.4. Kết quả status cần được đọc theo module

Một dòng “Agent running” là dữ kiện về process/service. Cần tìm thêm trạng thái hoặc lỗi của khả năng đang nghiệm thu.

Nếu log nói module bị tắt, xử lý cấu hình. Nếu log nói attach thất bại, xử lý lớp probe. Nếu module đã thu nhưng UI trống, tiếp tục kiểm tra đường gửi và truy vấn.

Không nhảy ngay tới “không hỗ trợ kernel” khi chưa biết lỗi ở bước nào.

## 15. Nghiệm thu bằng một luồng mạng biết trước

### 15.1. Chọn luồng thử có danh tính rõ

Ví dụ:

```text
Nguồn:
  workload checkout-staging-A

Đích:
  dịch vụ nội bộ test-api-B

Hoạt động:
  một request đọc kiểm chứng

Thời gian:
  ghi mốc bắt đầu và kết thúc

Kỳ vọng:
  thấy giao tiếp đúng nguồn/đích theo khả năng CNM
```

Nên có hai endpoints bạn có thể xác nhận. Không dùng một lượt traffic không biết từ process nào làm bằng chứng duy nhất.

Không yêu cầu phát tải lớn. Mục tiêu đầu tiên là chứng minh đường quan sát với hoạt động biết trước.

### 15.2. Tách ba mức thành công

| Mức | Bằng chứng |
|---|---|
| Thành phần chạy | Service/container khởi động ổn định |
| Thu cục bộ hoạt động | Module không có lỗi quan trọng và có dữ liệu phù hợp |
| Dữ liệu sử dụng được | Datadog nhận đúng luồng, thời gian và ngữ cảnh |

Nếu chỉ đạt mức đầu, ghi đúng là “khởi động thành công”, không ghi “CNM hoạt động đầy đủ”.

### 15.3. Metadata và collection là hai phần khác nhau

Có thể nhìn thấy một IP/port nhưng chưa gắn được service mong muốn. Đây có thể là vấn đề nhận diện hoặc metadata, không đồng nghĩa không thu kết nối.

Ngược lại, thấy tên service trong catalog không chứng minh luồng thử đã được CNM quan sát.

Trong biên bản, ghi:

- Điều thực sự quan sát được.
- Điều mong muốn nhưng chưa có.
- Lớp cần điều tra tiếp.
- Giới hạn do điểm đặt collector hoặc nền tảng.

### 15.4. Kiểm tra sau scale hoặc đổi node

Một workload mới có thể được đặt trên node khác kernel hoặc khác cấu hình Agent. Lặp lại một luồng kiểm chứng ở nhóm node mới.

Đây là lý do cần inventory theo node group thay vì một kết quả PASS duy nhất cho toàn cluster.

## 16. Bảng chẩn đoán nhanh

| Triệu chứng | Lớp cần kiểm tra trước |
|---|---|
| Pod bị từ chối | Admission, security context và policy của namespace/deployment |
| Container không khởi động | Image/architecture, mounts, command và filesystem |
| Agent chạy nhưng module bị tắt | Cấu hình có hiệu lực, feature flag và đúng file |
| Permission denied khi thao tác kernel | Capabilities, user và kernel security policy |
| Thiếu headers/BTF hoặc load lỗi | Đường loader và dữ liệu tương thích của module |
| Driver Windows không hoạt động | Component cài đặt, OS/Agent, driver/service và policy |
| Thu cục bộ có nhưng UI không có | Đường gửi, site, credential và bộ lọc thời gian |
| Có IP nhưng thiếu service name | Metadata và cách nhận diện endpoint |
| Một số nodes có dữ liệu | Kernel/node image, deployment coverage và phiên bản |
| Sau nâng cấp mất dữ liệu | Kernel thực, artifact, labels/profiles và module logs |
| Logs và host metrics vẫn tốt | Chưa loại trừ lỗi riêng của system-probe |
| Không thấy traffic trong mẫu thử | Xác nhận workload có hoạt động tại điểm quan sát |

Thay đổi một lớp theo giả thuyết có bằng chứng. Nếu cùng lúc nâng Agent, đổi kernel, thêm privileged và sửa tags, bạn sẽ khó biết điều gì tạo ra kết quả.

## 17. Tình huống: node Agent khỏe nhưng network view trống

Giả sử Kubernetes cluster có hai nhóm nodes:

- Nhóm A dùng image Linux thông thường.
- Nhóm B dùng một immutable OS với bố cục filesystem khác.

Sau rollout, Agent pods đều có trạng thái khỏe theo health checks. Network view chỉ có dữ liệu từ nhóm A.

### Điều tra

1. Nhóm giữ một luồng test trên mỗi node group.
2. Kiểm tra module status và log system-probe.
3. Thấy nhóm B không attach được phần quan sát cần thiết.
4. Đối chiếu mounts với node OS.
5. Chọn cấu hình provider và phiên bản công cụ được hỗ trợ.
6. Kiểm tra rendered resources rồi rollout trong phạm vi thử.
7. Lặp lại luồng test trên cả hai nhóm.

Kết luận không phải “Kubernetes không hỗ trợ eBPF”. Nó cụ thể hơn: deployment ban đầu chưa đáp ứng điều kiện của node group B.

### Kết quả cần giữ

| Mục | Nội dung |
|---|---|
| Phạm vi | Node group A và B |
| Điều kiện khác biệt | OS/kernel và filesystem |
| Bằng chứng lỗi | Module log và đường mount liên quan |
| Thay đổi | Artifact/provider configuration đúng phạm vi |
| Xác minh | Luồng test có dữ liệu trên từng nhóm |
| Giới hạn | Các module khác chưa được nghiệm thu |

Giữ kết quả đó để lần đổi node image sau có thể chạy lại cùng phép kiểm tra.

## 18. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một môi trường Linux hoặc Windows được phép quan sát.

1. Ghi tính năng/module cần bật.
2. Lập inventory OS, kernel hoặc Windows build, architecture và Agent.
3. Xác định deployment host/container/Kubernetes/managed.
4. Đối chiếu hướng dẫn hỗ trợ đúng phiên bản.
5. Liệt kê quyền, policy và mounts cần thiết cho phương án đã chọn.
6. Phân biệt OS privileges, Kubernetes RBAC và credential Datadog.
7. Kiểm tra artifact hoặc cấu hình có hiệu lực.
8. Đọc status/logs của module.
9. Tạo một luồng mạng đọc kiểm chứng phù hợp.
10. Đối chiếu dữ liệu tại Datadog.
11. Kiểm tra một nhóm node hoặc instance khác nếu môi trường có nhiều nhóm.
12. Ghi giới hạn và bước tiếp theo.

Nếu không có quyền triển khai, hoàn thành inventory và bản thiết kế. Đánh dấu “chưa kiểm chứng” cho những bước chưa có bằng chứng thực tế.

### Mẫu biên bản

```text
Mục tiêu sản phẩm/module:
Môi trường và phạm vi:
Agent/chart/Operator:
OS và kernel hoặc Windows build:
Architecture:
Runtime/node image:
Cơ chế thu:
User/service account:
Capabilities hoặc driver:
Seccomp/AppArmor/SELinux:
Mounts và namespaces:
RBAC nếu có:
Đường truyền nội bộ:
Site/egress:
Trạng thái module:
Luồng traffic kiểm chứng:
Kết quả tại Datadog:
Chi tiết metadata còn thiếu:
Giới hạn:
Chủ sở hữu:
Điều kiện cần chạy lại kiểm tra:
```

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Ghi được một cấu hình môi trường cụ thể thay vì chỉ ghi “Linux”.
- Không lấy trạng thái Agent khỏe làm bằng chứng duy nhất.
- Không áp dụng yêu cầu eBPF Linux sang Windows driver.
- Phân biệt capabilities với RBAC và với API key.
- Biết file, module và container nào thực sự có hiệu lực.
- Xác định lỗi theo lớp thay vì mở rộng mọi quyền.
- Có một luồng mạng được kiểm chứng từ hoạt động nguồn tới dữ liệu sử dụng.
- Ghi đúng phần chưa được hỗ trợ hoặc chưa được nghiệm thu.

Kết quả là một đường quan sát mạng có điều kiện rõ ràng: biết nơi collector chạy, cơ chế nó dùng, quyền và tài nguyên cần thiết, cùng bằng chứng rằng dữ liệu cần cho vận hành thực sự đã đến.
