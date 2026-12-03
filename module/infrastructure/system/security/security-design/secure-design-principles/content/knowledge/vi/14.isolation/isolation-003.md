# Container và sandbox boundary

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **isolation boundary** (ranh giới cô lập) và sự khác nhau giữa container, sandbox, máy ảo và các lớp phân khoang logic.
2. Phân tích các cơ chế Linux dùng để hạn chế tiến trình: **namespace, cgroup, capabilities, seccomp, LSM, user namespace và quyền hệ thống tệp**.
3. Xác định những cấu hình làm yếu ranh giới container như **privileged mode, host namespace, Docker/container runtime socket, hostPath, quyền root và service account quá rộng**.
4. Thiết kế môi trường chạy tác vụ không đáng tin (đọc tài liệu, xử lý ảnh, chạy mã do người dùng gửi) theo nguyên tắc **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và giới hạn tác động**.
5. Đánh giá khi nào cơ chế container thông thường có thể chưa đủ, cần sandbox được gia cố, runtime cách ly chuyên biệt hoặc ranh giới máy ảo.
6. Đọc cấu hình Kubernetes minh họa, xây dựng kiểm thử dương tính/âm tính và ghi quyết định kiến trúc trước khi triển khai.

## 1. Cô lập không đồng nghĩa tuyệt đối không thể bị xâm phạm

Giả sử hệ thống SaaS cho khách hàng tải lên tệp PDF. Một **PDF Renderer** được chạy trong container riêng để đọc file và tạo hình xem trước. Vì container không chạy chung tiến trình với API, nhóm kết luận: “File độc hại chỉ ảnh hưởng container; không thể chạm tới máy chủ hay dữ liệu khác”.

Kết luận đó **chưa đủ bằng chứng**. Nếu renderer:

- Chạy bằng quyền đặc biệt, hoặc được cấp toàn bộ Linux capabilities.
- Mount filesystem của host hoặc socket điều khiển container runtime.
- Sử dụng chung credential đọc mọi dữ liệu và mọi secret của production.
- Được kết nối tới Kubernetes API, metadata service hoặc control plane với quyền cao.
- Không giới hạn CPU, memory, số tiến trình, dung lượng tạm và thời gian xử lý.
- Có thể gọi tùy ý tới dịch vụ nội bộ hoặc Internet.

… thì việc “đã nằm trong container” chỉ loại bỏ một số đường truy cập, **không bảo đảm sự cố bị giam trong một ranh giới an toàn**.

Nguyên tắc **isolation** là thiết kế các ranh giới có khả năng cưỡng chế để một tiến trình, tác vụ hoặc nhóm tài nguyên không mặc nhiên nhìn thấy, điều khiển hoặc sử dụng tài nguyên của nhóm khác. Ranh giới có thể tồn tại ở hệ điều hành, runtime, mạng, danh tính, dữ liệu, control plane và quy trình vận hành.

> **Câu hỏi kiểm tra:** Nếu kẻ tấn công điều khiển mã đang chạy bên trong một workload, những thứ gì vẫn có thể bị đọc, ghi, gọi qua mạng, tiêu thụ hoặc thay đổi bằng **quyền thực tế** của workload đó?

Một ranh giới mạnh phải được đánh giá với giả định một lớp ứng dụng **có thể thất bại**. Container là cơ chế quan trọng nhưng không phải lời hứa “mã độc không thể thoát”.

## 2. Phân biệt container, sandbox, compartment và máy ảo

| Khái niệm | Chức năng chính | Ranh giới/giới hạn cần nhớ |
| --- | --- | --- |
| **Container** | Đóng gói tiến trình và phụ thuộc; áp dụng cô lập tài nguyên qua tính năng hệ điều hành và runtime | Container Linux thường **dùng chung kernel với host**; độ mạnh phụ thuộc cấu hình runtime/host |
| **Sandbox** | Môi trường hạn chế khả năng của mã hoặc tác vụ không đáng tin | Có thể là container được gia cố, VM, runtime chuyên biệt hoặc kết hợp nhiều lớp; từ “sandbox” không chỉ rõ độ mạnh |
| **Compartmentalization** | Chia chức năng, dữ liệu và quyền thành những khoang | Chỉ tách service name/repository mà dùng chung credential toàn quyền chưa tạo cô lập cưỡng chế |
| **Virtual machine (VM)** | Chạy guest OS/kernel qua lớp ảo hóa | Có ranh giới kernel khác container thông thường, nhưng hypervisor, cấu hình, shared mount/network vẫn là bề mặt tấn công |
| **MicroVM** | VM với thiết kế gọn cho workload chuyên biệt | Có thể giảm bề mặt thiết bị/hệ điều hành guest, vẫn cần cập nhật và giới hạn quyền I/O |
| **Language/runtime sandbox** | Hạn chế API, syscall hoặc host functions mà mã được gọi | Mức bảo vệ phụ thuộc runtime, binding và những quyền được cấp từ host |
| **Network segmentation** | Chỉ cho những kết nối được phép giữa các vùng | Không chặn một component lạm dụng chính API/credential hợp lệ nó được cấp |

### 2.1. Cô lập logic khác với cô lập cưỡng chế

Hai thư mục khác nhau trong cùng tiến trình, hai module có tên riêng hoặc hai container cùng được mount secret quản trị **không tự tạo ranh giới bảo mật độc lập**.

Hãy phân biệt:

- **Quy ước:** developer cam kết chỉ gọi `findByTenant` hoặc không đọc directory khác.
- **Enforcement ở process:** quyền filesystem, user ID, seccomp, LSM và runtime hạn chế điều tiến trình có thể thực hiện.
- **Enforcement bên ngoài process:** database role, Data API, KMS, IAM, broker ACL và network policy xác minh yêu cầu độc lập.
- **Cô lập kernel/VM:** quyết định mã không đáng tin có cần ranh giới kernel riêng không.

Đối với lỗi lập trình, quy ước và kiểm tra service có thể giúp nhiều. Đối với **remote code execution (RCE)** trong workload, kẻ tấn công có thể bỏ qua quy ước trong mã và sử dụng mọi năng lực mà tiến trình thực tế có.

### 2.2. Một container không phải máy ảo thu nhỏ

Container Linux thông thường dùng cùng nhân hệ điều hành (kernel) với host. Namespace có thể tạo góc nhìn riêng về process, network và mount, nhưng lời gọi hệ thống vẫn do **kernel host** xử lý. Một lỗ hổng kernel/runtime hoặc cấu hình cấp đặc quyền rộng có thể khiến lớp cô lập mất tác dụng.

VM bổ sung ranh giới giữa guest kernel và host/hypervisor, nhưng **không có công nghệ nào miễn nhiễm với lỗi**. VM mount credential quản trị hoặc cho traffic nội bộ không giới hạn vẫn có thể gây rò dữ liệu mà không cần “thoát VM”.

## 3. Threat model trước khi chọn sandbox

Không thể trả lời “Docker hay microVM an toàn hơn?” mà không nêu thứ cần bảo vệ và đối thủ giả định.

### 3.1. Xác định tài sản và tác nhân

Với nền tảng xử lý file do người dùng tải lên:

**Tài sản:** dữ liệu khách hàng, tài liệu thuộc tenant khác, signing key, secret/KMS, API nội bộ, workload khác, cluster node, control plane, log và backup.

**Tác nhân:** người tải file độc hại, người dùng đã đăng nhập nhưng thiếu quyền, bên tích hợp bị chiếm, tiến trình renderer bị chiếm hoặc tài khoản pipeline bị lộ.

**Đầu vào không đáng tin:** nội dung PDF, ảnh, archive, HTML, URL nhúng, metadata, tên tệp và các trường job được cung cấp từ client/queue.

**Mục tiêu:** nếu parser gặp lỗi dẫn tới RCE, kẻ tấn công **không** được mặc nhiên lấy secret của nền tảng, đọc tenant khác, điều khiển host hoặc làm tê liệt nhiều tenant.

### 3.2. Đánh giá từng ranh giới

| Ranh giới | Đường tấn công cần xét | Bằng chứng bảo vệ |
| --- | --- | --- |
| File → parser | File làm crash, tiêu thụ tài nguyên hoặc kích hoạt lỗi parser | Input limits, cập nhật thư viện, process sandbox và timeout |
| Process → host | Syscall, quyền root/capability, mount, host namespace | Runtime không privileged, seccomp/LSM, user namespace và kiểm thử |
| Container → container | Shared volume, socket, IPC, network hoặc tài khoản dùng chung | Tách process/volume/identity/network; không chia sẻ credential rộng |
| Workload → Kubernetes/control plane | Service account token, API và quyền RBAC | Không mount token nếu không cần, service account tối thiểu, admission |
| Workload → dữ liệu | DB credential, Data API hoặc object store có scope rộng | Grant theo job/tài nguyên/tenant, quyền ở service đích |
| Workload → Internet | Upload dữ liệu ra ngoài qua mọi host | Egress giới hạn, audit, bảo vệ output theo chức năng |
| Workload → host resources | CPU, memory, pids, disk, network | Quota, cgroups, giới hạn job và quan sát |
| Pipeline → runtime policy | Deploy manifest đổi security context hoặc mount secret | Review, admission và phân quyền deploy riêng với policy admin |

**Điểm quan trọng:** Chặn “container escape” chỉ giải quyết một đường. Một workload có credential hợp lệ đọc mọi dữ liệu có thể gây thiệt hại lớn **mà không cần thoát container**.

## 4. Cơ chế cô lập trên Linux: mỗi lớp giải quyết một việc

### 4.1. Namespace: giới hạn góc nhìn

| Namespace | Tách biệt nội dung nào? | Giới hạn/điểm cần kiểm tra |
| --- | --- | --- |
| **PID** | Danh sách và hệ phân cấp process nhìn thấy | `hostPID` hoặc cấu hình chia sẻ làm mất một phần cô lập |
| **Mount** | Góc nhìn filesystem/mount points | Bind mount và hostPath vẫn có thể đưa dữ liệu host vào container |
| **Network** | Network interfaces, routes, ports và namespace mạng | Host network, policy rộng và egress cho phép vẫn tạo đường truy cập |
| **IPC** | Một số kênh giao tiếp giữa tiến trình | Shared IPC namespace mở thêm vùng ảnh hưởng |
| **UTS** | Hostname/domainname | Không phải lớp ngăn truy cập dữ liệu nhạy cảm |
| **User** | Ánh xạ user/group IDs giữa container và host | Cần cấu hình đúng; không tự chặn syscall/kernel flaws |
| **Cgroup namespace** | Góc nhìn của tiến trình về cgroup hierarchy | Không thay thế việc áp dụng giới hạn tài nguyên thật |

Namespace **không phải firewall toàn diện** và không tự xác minh quyền truy cập dữ liệu. Có thể giữ namespace riêng nhưng mount một thư mục chứa credential của host; khi đó tiến trình vẫn nhìn thấy credential đó.

### 4.2. Cgroups: kiểm soát tiêu thụ tài nguyên

Cgroups hỗ trợ giới hạn hoặc theo dõi một số loại tài nguyên như CPU, memory và số process (PIDs), tùy nền tảng/runtime và phiên bản cgroup. Những giới hạn này giúp giảm ảnh hưởng từ parser treo, fork quá nhiều process hoặc tiêu thụ bộ nhớ bất thường.

**Lưu ý:** giới hạn CPU và memory **không tự kiểm soát** mọi dạng cạn tài nguyên. Disk I/O, dung lượng file tạm, kết nối mạng, thời gian xử lý, số job đang chạy và tần suất tải vẫn phải có chính sách riêng.

### 4.3. Linux capabilities: quyền root không phải một khối duy nhất

Linux chia nhiều quyền đặc biệt thành capabilities. Workload thường **không cần** các quyền để sửa cấu hình mạng, mount filesystem, tải module kernel hoặc quản trị tiến trình host.

Một cấu hình bảo thủ là **drop tất cả capabilities** rồi chỉ bổ sung capability thực sự cần thiết sau khi review. Không xem `CAP_SYS_ADMIN` là một “quyền tiện dụng” cho mọi workload; nó liên quan phạm vi thao tác đặc quyền rất rộng.

### 4.4. Seccomp: giới hạn bề mặt syscall

Seccomp có thể lọc những syscall được phép từ tiến trình. Runtime/container platform thường cung cấp profile mặc định. Một profile đúng có thể chặn những thao tác kernel không cần thiết, nhưng:

- Không phải mọi lỗ hổng đều nằm ở syscall bị cấm.
- Profile quá rộng hoặc `Unconfined` có thể không tạo giới hạn mong muốn.
- Profile tự viết quá chặt có thể làm ứng dụng lỗi, vì vậy cần thử với workload thật.
- Các syscall được phép vẫn chạy trên kernel chung.

**Không được coi `RuntimeDefault` là bằng chứng đủ** mà không biết runtime và policy đang áp dụng profile nào trong môi trường thực tế.

### 4.5. AppArmor/SELinux và quyền filesystem

Linux Security Modules (LSM), ví dụ AppArmor hoặc SELinux, có thể bổ sung chính sách giới hạn file, process và các hành vi khác tùy môi trường. Chúng giúp tăng phòng vệ khi một ứng dụng bị chiếm.

Đồng thời, cần kiểm tra:

- User/group thực sự chạy tiến trình.
- File nào có quyền đọc, ghi, thực thi; dữ liệu nào được mount.
- Có root filesystem chỉ đọc không?
- Các thư mục scratch nào vẫn cần ghi và có quota/cleanup?
- Ai có thể ghi vào executable/config ảnh hưởng lần khởi động sau?

Một process chạy non-root nhưng đọc được secret quản trị từ mount được cấp rộng **vẫn có thể làm lộ secret**.

### 4.6. `no_new_privs` và đặc quyền khi exec

Cơ chế **no-new-privileges** giới hạn khả năng tiến trình tăng đặc quyền qua một số đường như thực thi chương trình setuid. Trong Kubernetes, `allowPrivilegeEscalation: false` liên quan tới cơ chế này trên Linux trong điều kiện được hỗ trợ.

Biện pháp đó không làm tiến trình mất những quyền đã được cấp trước đó, và một workload privileged có thể có hành vi khác. Vì vậy, cần phối hợp với non-root, capability drop và không dùng privileged mode.

## 5. Những cấu hình phá vỡ hoặc làm yếu container boundary

| Cấu hình / quyền | Vì sao đáng lo | Hướng thay thế |
| --- | --- | --- |
| `privileged: true` | Cấp khả năng đặc quyền rộng và thay đổi đáng kể ranh giới cô lập | Chạy unprivileged; tách workload thật sự cần thao tác hệ thống |
| `hostPID`, `hostIPC`, `hostNetwork` | Chia sẻ không gian host, tăng khả năng quan sát/ảnh hưởng | Dùng namespace riêng; tạo đường quản trị độc lập nếu cần |
| Mount `/var/run/docker.sock` hoặc socket runtime tương tự | Có thể cho quyền điều khiển runtime, tạo workload/mount mới theo quyền daemon | Không mount; dùng API dịch vụ build/exec được giới hạn riêng |
| `hostPath` hoặc bind mount nhạy cảm | Đưa tài nguyên host vào process container | Volume hẹp, read-only khi có thể, tránh mount host secret |
| Chạy root với capability rộng | Mở các thao tác đặc quyền không cần thiết | Non-root, user namespace/rootless khi phù hợp, drop capabilities |
| `seccomp: Unconfined` hoặc tắt LSM | Giảm lớp hạn chế syscall/file | RuntimeDefault hoặc profile được kiểm thử |
| Runtime được dùng chung với untrusted workload và host quan trọng | Cùng kernel, chung attack surface | Cân nhắc worker pool/VM hoặc sandbox runtime chuyên biệt |
| Service account có quyền cluster-admin | RCE trong container có thể dùng API control plane | Service account tối thiểu; không mount token nếu không cần |
| Network egress mở toàn bộ | Workload bị chiếm có thể gọi nội bộ/đích ngoài | Egress theo nhu cầu, xác thực tại service đích |
| Shared credential/secret giữa mọi worker | Một worker bị chiếm tác động mọi component | Danh tính và grant tách theo job/service |

### 5.1. “Root trong container” cần đánh giá đúng mức

User ID 0 trong container **không nhất thiết** tương đương toàn quyền root trên host nếu namespaces/capabilities và các ranh giới khác được cấu hình đúng. Tuy nhiên, nó thường tạo nhiều khả năng trong phạm vi container hơn so với một process non-root, và là điều cần hạn chế.

Ngược lại, **chạy non-root không tự đủ** nếu container có khả năng gọi runtime socket, sở hữu Kubernetes token có quyền cao hoặc mount tài nguyên host. Phải đánh giá **effective privilege**, không chỉ nhìn một dòng `runAsUser`.

### 5.2. Rootless và user namespace

Rootless container hoặc user namespace có thể giảm phạm vi đặc quyền ở phía host do ánh xạ user/group. Chúng là các lớp giảm thiểu hữu ích, nhưng không tự tạo một guest kernel độc lập, không thay thế policy tài nguyên và cũng không ngăn credential hợp lệ bị lạm dụng.

Tính năng hỗ trợ, hiệu ứng quyền filesystem và cơ chế networking của rootless/user namespace khác nhau theo runtime và nền tảng. Cần kiểm tra tương thích và xác minh trạng thái **thực**, thay vì suy ra từ tên công nghệ.

## 6. Đặt ranh giới ở cả network, identity và data

```mermaid
flowchart LR
    U["Client<br/>file không đáng tin"]
    ING["Upload API<br/>AuthN, AuthZ, size limits"]
    Q["Job Queue<br/>chỉ job ID/scope"]
    SB["Renderer Sandbox<br/>non-root, quota, no host mount"]
    DATA["Data API<br/>grant theo job/tenant"]
    OUT["Output Store<br/>ghi đúng kết quả"]
    IAM["Workload Identity / KMS<br/>quyền hẹp"]
    CP["Cluster Control Plane<br/>được bảo vệ riêng"]
    U --> ING --> Q --> SB
    SB -->|"Đọc đầu vào được phép"| DATA
    SB -->|"Ghi kết quả được phép"| OUT
    SB -. "Danh tính giới hạn" .-> IAM
    SB -. "Luồng bị policy chặn" .-> CP
```

Sơ đồ thể hiện **đường cho phép và đường mong muốn chặn**, không chứng minh cấu hình runtime tự động thực thi các giới hạn. Mỗi mũi tên phải có cơ chế thực thi được: IAM, network, API authorization, quota hoặc policy phù hợp.

### 6.1. Ingress

Đầu vào không đáng tin phải qua kiểm tra format, kích thước, số lượng, giới hạn thời gian và quyền nghiệp vụ. Một file có đuôi `.pdf` vẫn có thể là dữ liệu tùy ý hoặc chứa cấu trúc khai thác parser; kiểm tra extension **không thay thế sandbox**.

### 6.2. Egress

Sandbox xử lý file thường không cần truy cập Internet hoặc control plane. Nếu cần lấy input hoặc ghi output, chỉ cho phép tới những service/đích được chỉ định và vẫn kiểm tra **danh tính và phạm vi dữ liệu**.

Egress default-deny hỗ trợ hạn chế di chuyển ngang và chuyển dữ liệu, nhưng có thể cần rule cho DNS, Data API hoặc dịch vụ telemetry tối thiểu. Không mở `0.0.0.0/0` chỉ vì một dependency thất bại; tìm đúng luồng cần thiết.

### 6.3. Identity

Sandbox dùng **workload identity riêng**, không có quyền tạo/sửa IAM, Kubernetes RoleBinding, Deployment, secret hoặc audit policy. Nếu không cần gọi Kubernetes API, không nên tự động mount service account token vào pod.

### 6.4. Data

Worker chỉ nên lấy dữ liệu theo **job grant** được xác minh từ bên ngoài sandbox, có hành động/tài nguyên/tenant/TTL phù hợp. Không cho renderer một DB password có thể đọc tất cả dữ liệu, dù code hiện tại chỉ truy vấn một bản ghi.

### 6.5. Host và control plane

Không đặt renderer trên node chứa những tài sản cần cô lập mạnh mà không đánh giá rủi ro dùng chung host/kernel. Hạn chế socket runtime, host mount, device access và mọi khả năng sửa policy vốn bảo vệ sandbox.

## 7. Ví dụ cấu hình Kubernetes cho một worker ít đặc quyền

Manifest sau **minh họa định hướng cấu hình** cho PDF Renderer chạy Linux. Không phải một cấu hình đầy đủ đủ để triển khai ngay; image, quyền ứng dụng, kiến trúc network, quota và chính sách cluster cần được kiểm tra thực tế.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pdf-renderer
  namespace: documents
spec:
  replicas: 2
  selector:
    matchLabels:
      app: pdf-renderer
  template:
    metadata:
      labels:
        app: pdf-renderer
    spec:
      serviceAccountName: pdf-renderer
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: renderer
          image: registry.example.invalid/pdf-renderer:reviewed-version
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
              ephemeral-storage: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          volumeMounts:
            - name: scratch
              mountPath: /work
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: "256Mi"
```

### 7.1. Ý nghĩa và giới hạn từng lựa chọn

| Thiết lập | Ý nghĩa | Điều chưa được bảo đảm |
| --- | --- | --- |
| `runAsNonRoot`, `runAsUser` | Chạy process dưới user không phải root | Không chặn credential hoặc quyền API quá rộng |
| `allowPrivilegeEscalation: false` | Giới hạn đường tăng đặc quyền khi được hỗ trợ | Không giảm các quyền đã có từ trước |
| `capabilities.drop: ALL` | Bỏ Linux capabilities mặc định | Không chặn mọi syscall hoặc lỗi kernel |
| `seccompProfile: RuntimeDefault` | Dùng profile seccomp mặc định của runtime | Mức bảo vệ phụ thuộc runtime và cách triển khai thực tế |
| `readOnlyRootFilesystem` | Giảm khả năng ghi vào filesystem image | Không làm các volume ghi được trở nên read-only |
| `emptyDir.sizeLimit` | Hạn chế dung lượng scratch theo cơ chế nền tảng | Còn phải xử lý cleanup, số file, quota và I/O |
| Requests/limits | Hạn chế một số tài nguyên qua scheduler/cgroups | Không tự đặt timeout job, giới hạn PIDs hoặc mọi I/O |
| `automountServiceAccountToken: false` | Không tự mount token API K8s mặc định | Không thay thế network/IAM policy hoặc kiểm soát identity khác |

**Điểm cần kiểm chứng:**

1. Image thực tế hỗ trợ chạy UID/GID 10001, ghi file tạm vào `/work` và không cần quyền đặc biệt. Nếu image cần ghi vào đường khác, sửa ứng dụng/volume có chủ đích thay vì tắt read-only filesystem toàn bộ.
2. Image phải được định danh và xác minh theo quy trình supply chain (ví dụ sử dụng digest bất biến và kiểm soát nguồn); `reviewed-version` chỉ là placeholder minh họa.
3. Kubelet/container runtime phải hỗ trợ seccomp và các giới hạn được khai báo; kiểm tra trạng thái áp dụng.
4. Cần giới hạn số process/PIDs, thời gian xử lý và resource bên ngoài manifest nếu rủi ro yêu cầu.
5. CPU/memory/ephemeral-storage trong ví dụ chỉ là **giá trị bài tập**, phải benchmark với file hợp lệ và file gây tải cao trước khi chọn.
6. Nếu dùng `emptyDir.medium: Memory`, dung lượng đó thường liên quan giới hạn memory; thiết kế phải đánh giá tổng chi phí tài nguyên.
7. Không có `privileged`, `hostNetwork`, `hostPID`, `hostIPC` hoặc `hostPath` trong ví dụ; admission nên ngăn người deploy thêm những thuộc tính không được phép.

### 7.2. NetworkPolicy cho renderer chỉ gọi Data API

Ví dụ sau chọn pod renderer trong namespace `documents`, **không cho ingress**, và chỉ cho egress TCP tới Data API có label phù hợp trong namespace `invoice-data`. Namespace label dùng trong ví dụ là label tên namespace được Kubernetes quản lý.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: pdf-renderer-allow-data-api
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: pdf-renderer
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: invoice-data
          podSelector:
            matchLabels:
              app: invoice-data-api
      ports:
        - protocol: TCP
          port: 8443
```

**Không áp dụng máy móc:** nếu renderer cần DNS, object store hoặc một kết nối khác, policy này có thể làm tác vụ thất bại. Cần xác định đường dữ liệu hợp lệ và cấp rule hẹp tương ứng. NetworkPolicy được thực thi khi network plugin hỗ trợ, và các policy chọn cùng pod thường cho phép **hợp các kết nối** từ từng policy; một policy khác có thể mở rộng egress. Phải kiểm tra toàn bộ policy và kết nối thực tế.

NetworkPolicy **không** thay thế kiểm tra authorization của Data API; nếu renderer được phép kết nối Data API qua 8443, nó vẫn chỉ được đọc tài liệu thuộc grant hợp lệ.

### 7.3. Pod Security Admission và các bất biến tổ chức

Kubernetes cung cấp các mức **Pod Security Standards** và cơ chế **Pod Security Admission** để hạn chế những cấu hình pod nguy hiểm theo chính sách cluster. Nhóm có thể dùng mức `restricted` ở nơi phù hợp và thực thi thông qua admission/policy.

Nhưng việc có nhãn namespace hoặc policy rule không tự chứng minh workload thực tế đã bị hạn chế:

- Phải biết chế độ `enforce` so với `audit`/`warn`.
- Phải xét quyền miễn trừ/exemption, phiên bản policy, loại tài nguyên và quyền của tài khoản deploy.
- Phải kiểm tra manifest **sau render** và những đường tạo pod trực tiếp ngoài pipeline.
- Chính sách bổ sung có thể cần thiết để cấm mount runtime socket, chọn service account đặc quyền, dùng hostPath nhạy cảm hoặc mở egress.

Tài khoản deploy không được tự sửa chính sách đang kiểm soát chính nó hoặc tự cấp quyền quản trị để vượt admission.

## 8. Sandbox cho dữ liệu và mã không đáng tin

Mức cô lập cần chọn theo **mức độ tin cậy của workload**.

### 8.1. Tình huống A: backend thông thường, code do tổ chức kiểm soát

Ứng dụng chỉ chạy mã đã được review, nhưng vẫn phải chịu rủi ro lỗi ứng dụng và dependency. Container được gia cố, image đáng tin, quyền tối thiểu, network policy và bảo vệ data boundary có thể là lựa chọn phù hợp sau đánh giá rủi ro.

### 8.2. Tình huống B: parser nhận tài liệu từ người dùng

PDF, ảnh, archive và video có thể chứa cấu trúc phức tạp. Workload xử lý cần sandbox chặt hơn:

- Tiến trình xử lý file tách khỏi API giữ phiên/credential quản trị.
- Input được sao chép hoặc truy xuất theo grant hẹp; output được xác minh trước khi phát hành.
- Không mount secret không cần thiết và không có network egress ngoài những đích có mục đích.
- Giới hạn thời gian, kích thước, số tiến trình, CPU, memory, I/O và dung lượng scratch.
- Lifecycle ngắn hoặc sandbox được tái tạo/kiểm tra trạng thái để tránh nhiễm chéo giữa job.
- Log và kết quả không được chứa raw secret hoặc dữ liệu ngoài nhiệm vụ.

Với dữ liệu rất nhạy cảm hoặc mức đối kháng cao, cần cân nhắc **sandbox runtime chuyên biệt hoặc VM/microVM** thay vì chỉ dựa vào container chung kernel.

### 8.3. Tình huống C: chạy mã do người dùng gửi

Một nền tảng chấm bài hoặc chạy notebook nhận **mã có chủ đích** từ người dùng khác hoàn toàn với parser chỉ nhận dữ liệu. Mã có thể chủ động thử sử dụng tất cả API/syscall mà môi trường cho phép.

Ở đây, **container thông thường không nên tự động được coi là ranh giới đủ mạnh**. Cần đánh giá lựa chọn VM/microVM hoặc sandbox runtime được thiết kế cho mã đối kháng, đồng thời:

- Không đưa cloud credentials, secret hoặc host filesystem vào sandbox.
- Không cấp network egress tùy ý; nếu bài toán cần truy cập Internet thì phân loại và hạn chế rõ.
- Tạo instance/job isolation để người dùng A không đọc file tạm, cache hoặc kết quả của người dùng B.
- Đặt ngân sách tài nguyên và thời gian, cơ chế hủy và làm sạch trạng thái.
- Hạn chế API host và tài nguyên được truyền vào runtime (ví dụ host functions của WebAssembly).
- Kiểm tra đường điều khiển tạo/hủy sandbox để sandbox không tự cấp đặc quyền.

**Không chỉ dựa vào từ “sandbox” trong tên thư viện.** Hãy hỏi cơ chế cưỡng chế nằm ở kernel, hypervisor, syscall interception, runtime hay chỉ ở việc chặn một số method trong ứng dụng.

## 9. So sánh các lựa chọn ranh giới thực thi

| Lựa chọn | Tính chất chính | Khi nên đánh giá | Giới hạn / đánh đổi |
| --- | --- | --- | --- |
| Container Linux thông thường, được gia cố | Cùng host kernel; namespace/cgroup/seccomp/LSM | Workload ứng dụng được kiểm soát và parser rủi ro được quản lý | Shared kernel; cấu hình quyền/host mount quyết định nhiều |
| Rootless/user namespace | Giảm đặc quyền host của tiến trình/container khi cấu hình đúng | Muốn giảm tác động của root trong container | Không thay thế phân quyền dữ liệu, network hoặc kernel boundary |
| Runtime sandbox chuyên biệt | Có lớp trung gian kiểm soát syscall hoặc thực thi để giảm tiếp xúc trực tiếp kernel | Workload có đầu vào ít tin cậy, yêu cầu isolation cao hơn | Tương thích syscall, hiệu năng, vận hành; phải kiểm chứng runtime cụ thể |
| VM hoặc microVM | Guest kernel tách khỏi kernel host qua ảo hóa | Chạy mã đối kháng hoặc cần ranh giới kernel riêng | Startup time, memory overhead, update guest/hypervisor và cấu hình I/O |
| WebAssembly runtime với host API hẹp | Mã bị giới hạn vào capability/host function do runtime cung cấp | Chạy plugin/module theo mô hình phù hợp | Runtime và host binding có thể gây lỗ hổng; không tự thay quyền bên ngoài |
| Process sandbox mức hệ điều hành | Tách user/process, filesystem, syscall và quota | Chức năng phụ trợ nhỏ, workload đặc thù | Cần thiết kế và cập nhật chính sách đúng với OS |

Một số sản phẩm/runtimes như **gVisor** hoặc **Kata Containers** có kiến trúc cách ly khác container Linux tiêu chuẩn. Không nên chọn chỉ theo tên: hãy đánh giá bản triển khai, đường syscall, guest/kernel separation, thiết bị ảo, network, quyền host và khả năng cập nhật. Những kỹ thuật này **không ngăn** sandbox bị chiếm lạm dụng credential hợp lệ được cấp cho nó.

### 9.1. Chọn theo threat model, không chọn theo danh sách tính năng

Với dịch vụ nội bộ ít nhạy cảm, VM riêng cho từng request có thể tạo chi phí và độ phức tạp không tương xứng. Ngược lại, chạy mã do khách hàng tự viết trên node chứa secrets production bằng một container privileged là kiến trúc khó bảo vệ.

Nên đánh giá theo:

1. Mã chạy có phải do tổ chức kiểm soát và review không?
2. Người dùng có thể chủ động tạo file/mã nhằm khai thác sandbox không?
3. Tài sản bên cạnh sandbox nhạy cảm đến đâu?
4. Workload cần syscall, thiết bị, network hoặc filesystem nào?
5. Mức ảnh hưởng chấp nhận được nếu sandbox escape, host compromise hoặc DoS xảy ra?
6. Có thể cô lập workload ở node/pool/tài khoản cloud khác không?
7. Đội vận hành có đủ năng lực cập nhật, kiểm thử và phục hồi ranh giới đã chọn không?

## 10. Giới hạn tài nguyên là một phần của isolation

Cô lập thường được hiểu là không cho đọc dữ liệu của nhau. Nhưng một component có thể gây sự cố diện rộng chỉ bằng **tiêu thụ tài nguyên chung**.

### 10.1. Những kiểu cạn tài nguyên cần xét

| Tài nguyên | Tác động khi thiếu giới hạn | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| CPU | Parser bị treo hoặc xử lý cực lâu | CPU quota, timeout và giới hạn job đồng thời |
| Memory | OOM ảnh hưởng worker/node, cache phình | Memory limit, kích thước input và xử lý streaming |
| PIDs/processes | Tạo quá nhiều tiến trình hoặc thread | PIDs limit, giới hạn worker process |
| Disk/scratch | Archive/file tạm lấp đầy node | Ephemeral storage quota, size limit, cleanup |
| Disk I/O | Tranh chấp I/O với dịch vụ khác | I/O control khi khả thi, scheduling và node isolation |
| Network/bandwidth | Spam outbound, tải lượng lớn hoặc exfiltration | Network policy, rate limit, quota và monitoring |
| Queue/concurrency | Một tenant dùng hết worker pool | Per-tenant concurrency quota, fair scheduling |
| Time | Job bị kẹt, giữ secret/grant lâu | Deadline, watchdog, hủy job và thu hồi quyền |

Một file nén hoặc tài liệu nhỏ có thể tạo lượng dữ liệu trung gian rất lớn khi giải nén/render. Chỉ giới hạn **dung lượng upload** là chưa đủ; cần giới hạn dữ liệu sau giải nén, số trang, độ sâu cấu trúc và chi phí xử lý theo loại file.

### 10.2. Cách nhìn một job PDF

Giả sử một job được cấp tối đa 120 giây, một lượng memory và scratch phù hợp với benchmark. Nếu hết hạn, hệ thống:

1. Kết thúc hoặc hủy job theo cơ chế worker đã thiết kế.
2. Giảm/từ chối tài nguyên truy cập tiếp theo.
3. Dọn file tạm theo vòng đời bảo mật, không tái sử dụng cho tenant khác.
4. Ghi loại lỗi phù hợp, không log nội dung file hoặc token.
5. Giới hạn retry để một file độc hại không vô hạn tiêu thụ worker pool.

Các con số phải được chọn từ phép đo và yêu cầu hệ thống; **không có quota chuẩn áp dụng cho mọi file hoặc runtime**.

## 11. Workload lifecycle: tạo, dùng, dọn, tái sử dụng

Một sandbox được cấu hình chặt nhưng tái sử dụng giữa nhiều tenant mà không làm sạch có thể lộ dữ liệu qua:

- File tạm tồn tại từ job trước.
- Cache parser, thumbnail hoặc object store key cũ.
- Process con hoặc socket chưa đóng.
- Token/credential còn ở bộ nhớ, file hoặc environment.
- Log/debug artifacts được giữ qua phiên xử lý khác.
- Trạng thái danh tính/tenant trong connection pool.

### 11.1. Các lựa chọn lifecycle

| Mô hình | Lợi ích | Rủi ro cần kiểm chứng |
| --- | --- | --- |
| Một sandbox cho mỗi job | Dễ khoanh trạng thái, thu hồi và dọn theo job | Chi phí khởi tạo, pool/scheduling, bảo đảm cleanup |
| Sandbox pool tái sử dụng | Giảm latency và chi phí cold start | Cần reset trạng thái tin cậy, không rò dữ liệu giữa tenant |
| Worker lâu dài xử lý nhiều job | Vận hành quen thuộc, ít khởi tạo | Cần chính sách isolation per-task bên trong process hoặc chấp nhận rủi ro tương ứng |
| VM/microVM theo tenant hoặc job | Ranh giới kernel rõ hơn trong một số threat model | Quản lý image, boot, update, network và chi phí |

**Container bị xóa không chắc xóa mọi bản sao dữ liệu**: log tập trung, object store, snapshot, volume và backup có vòng đời riêng. Dọn dữ liệu phải được thiết kế với các hệ thống đó.

## 12. Bảo vệ đường điều khiển sandbox

Một lớp cô lập có thể mất ý nghĩa nếu kẻ tấn công điều khiển được thành phần **tạo và cấu hình sandbox**.

Ví dụ, API nhận file rồi cho client gửi nguyên một Kubernetes Pod manifest. Nếu user có thể chọn image, `serviceAccountName`, `hostPath`, `privileged` hoặc network policy, họ đang điều khiển **ranh giới bảo mật** thay vì chỉ yêu cầu xử lý file.

Thiết kế an toàn hơn:

1. Client chỉ gửi **tham số nghiệp vụ được kiểm tra**: file ID, mục đích render, định dạng output được phép.
2. Trusted scheduler chọn **template sandbox cố định** từ tập cấu hình được review.
3. Policy/admission ở control plane cưỡng chế các bất biến bất kể request đến từ pipeline hay CLI.
4. Sandbox có quyền lấy đúng input và xuất đúng output; không được tùy ý tạo workload đặc quyền mới.
5. Tài khoản deploy không được tự thay policy hoặc cấp quyền admin để bypass kiểm tra.
6. Mọi thay đổi security context, runtime class, service account, volume hoặc egress cần review phù hợp.

Điều này liên quan trực tiếp tới **separation of duties** và **open design**: biết template sandbox không tạo quyền vượt nó; quyền thay đổi template phải được bảo vệ tách biệt.

### 12.1. Image và supply chain

Sandbox không thể bảo đảm mã chạy an toàn nếu image bị thay sau review hoặc tải dependency không đáng tin trong lúc chạy. Nên:

- Dùng artifact được build từ nguồn có kiểm soát và định danh bất biến (ví dụ digest).
- Giới hạn ai được thay image, command và environment ở production.
- Cập nhật image/parser/runtime/kernel để giảm những lỗ hổng đã biết.
- Hạn chế package manager hoặc tải mã động trong sandbox runtime nếu không cần.
- Xác minh thư viện, runtime class và security policy sau deploy, không chỉ đọc manifest trên Git.

Không coi image signature, scan lỗ hổng hoặc review mã là bảo đảm tuyệt đối; chúng là các lớp giảm rủi ro khác nhau.

## 13. Xử lý lỗi theo hướng bảo vệ boundary

| Tình huống | Phản ứng an toàn điển hình | Sai sót cần tránh |
| --- | --- | --- |
| Pod không chạy được vì non-root | Sửa quyền file/image hoặc thiết kế lại volume, kiểm thử | Bật privileged để “chạy được” |
| Lỗi seccomp/LSM do syscall không được phép | Xác định syscall thật sự cần; đánh giá và thay policy có kiểm soát | Chuyển sang `Unconfined` vô thời hạn |
| NetworkPolicy chặn Data API cần thiết | Bổ sung rule hẹp đúng đích/protocol/port | Mở tất cả ingress/egress |
| Sandbox không đọc được secret | Xác định secret có cần thiết không và quyền đúng nguồn | Mount credential admin dùng chung |
| Không tạo được sandbox với policy bắt buộc | Từ chối/chờ xử lý job nhạy cảm theo chính sách | Chạy trực tiếp trên host không sandbox |
| Không xác minh được grant job | Không trả input hoặc phát output | Dùng `tenantId` từ queue như bằng chứng |
| Worker hết memory/time | Hủy job, ghi lỗi có kiểm soát, dọn và giới hạn retry | Tăng giới hạn vô hạn không điều tra |
| Sandbox runtime/host có lỗ hổng nghiêm trọng | Đánh giá ảnh hưởng, vá/cô lập, hạn chế workload | Giả định container luôn không thể escape |
| Cleanup thất bại | Cô lập tài nguyên/volume, retry có giám sát và xử lý theo chính sách | Tái dùng scratch chứa dữ liệu tenant cũ |
| Admission controller không thể đánh giá | Không cho thay đổi nhạy cảm vượt yêu cầu kiểm soát | Bỏ qua kiểm tra khi “hạ tầng chậm” |

**Fail securely** không buộc phải tắt toàn bộ dịch vụ khi worker sandbox lỗi. API có thể tiếp tục nhận những request hợp lệ hoặc xử lý những tính năng không cần sandbox; nhưng không được thay ranh giới bảo mật bằng một đường thực thi kém an toàn chỉ để giữ tính sẵn sàng.

## 14. Kiểm chứng ranh giới cô lập qua hành vi thực

Đừng chỉ kiểm tra YAML có `allowPrivilegeEscalation: false` và kết luận xong. Cần kiểm tra **cấu hình thực, quyền thực và đường truy cập thật** của workload.

### 14.1. Bảng kiểm thử

| Nhóm | Kiểm thử trong môi trường được phép | Kết quả mong đợi |
| --- | --- | --- |
| **Process identity** | Xác định UID/GID và quyền filesystem của renderer runtime | Không chạy root nếu chính sách yêu cầu non-root |
| **Privileges** | Đối chiếu capabilities và trạng thái no-new-privileges | Không có capabilities ngoài danh mục được chấp thuận |
| **Syscall/LSM** | Xác minh profile seccomp/LSM đang được áp dụng | Có enforcement đúng policy, không `Unconfined` ngoài ngoại lệ |
| **Host isolation** | Xem pod/runtime manifest cuối và quyền mount | Không có privileged/hostPath/socket/host namespaces trái chính sách |
| **Filesystem** | Cố ghi vào phần image filesystem dự kiến read-only | Bị từ chối; chỉ scratch được phép ghi |
| **Data boundary** | Renderer dùng grant của invoice A truy cập invoice B | Data API từ chối |
| **Secret boundary** | Renderer dùng identity thử đọc signing key/DB admin secret | Secret Manager/IAM từ chối |
| **Control plane** | Renderer dùng danh tính của mình thử sửa RBAC/Deployment | Bị từ chối; không có API credential không cần thiết |
| **Network egress** | Renderer yêu cầu kết nối tới endpoint admin/đích ngoài allowlist | Bị chặn ở network hoặc API phù hợp |
| **Resource quota** | Chạy input cố ý tiêu tốn CPU/memory/scratch trong test | Job bị giới hạn, không gây cạn tài nguyên toàn node |
| **Job lifecycle** | Kết thúc/hủy job và xử lý job kế tiếp thuộc tenant khác | Không rò file tạm, trạng thái hoặc credential |
| **Policy drift** | Thử manifest thay service account hoặc bật privileged qua luồng test | Admission từ chối cấu hình trái baseline |
| **Positive path** | Render PDF hợp lệ bằng quyền hẹp | Hoàn thành đúng output và không cần quyền rộng |

Kiểm thử âm tính cần thực hiện với **identity và cấu hình thực tế** của renderer, tại Data API, KMS, network và control plane. Một unit test xác minh một hàm policy trả `false` chưa chứng minh Kubernetes, IAM hoặc database thực sự từ chối quyền.

### 14.2. Kiểm tra cấu hình từ cluster được quản lý

Các lệnh sau chỉ đọc trạng thái trên cluster **mà người thực hiện có quyền quản lý/kiểm tra**; chúng không cố khai thác hệ thống:

```bash
# Xem pod và image/security context thực tế.
kubectl -n documents get pods -l app=pdf-renderer -o wide
kubectl -n documents get deployment pdf-renderer -o yaml

# Xem các NetworkPolicy và ServiceAccount liên quan.
kubectl -n documents get networkpolicies
kubectl -n documents get serviceaccount pdf-renderer -o yaml

# Xem các sự kiện liên quan khi policy chặn hoặc pod lỗi.
kubectl -n documents get events --sort-by=.metadata.creationTimestamp
```

Cấu hình Deployment không luôn đủ chứng minh trạng thái của từng container đang chạy. Cần kết hợp pod spec hiệu lực, trạng thái runtime/host, chính sách admission và thử kết nối/ủy quyền từ các vùng phù hợp. Không dùng tài khoản admin để “thử quyền của renderer”; làm vậy có thể cho kết quả sai vì danh tính khác.

### 14.3. Kiểm thử thay đổi cấu hình

Để kiểm chứng admission có giá trị, trong môi trường thử nghiệm hãy submit manifest có một thay đổi **trái policy** (ví dụ bật privileged hoặc mount hostPath bị cấm) và xác minh request bị từ chối. Không cần thực thi payload tấn công hoặc thử escape thật; mục tiêu là chứng minh hệ thống **không chấp nhận cấu hình làm yếu boundary**.

Đồng thời cần có kiểm thử dương tính: manifest phù hợp policy vẫn deploy và xử lý file bình thường. Một policy từ chối mọi workload là an toàn về chặn thay đổi nhưng không đáp ứng nghiệp vụ.

## 15. Khi nào một sandbox được xem là đủ?

Không có checklist nào chứng minh “sandbox bất khả xâm phạm”. Có thể đánh giá **mức bảo đảm thực dụng**:

1. Đã xác định rõ **thứ cần cô lập** và attacker có khả năng gì.
2. Ranh giới kernel, process, filesystem, network, identity và data được mô tả với phụ thuộc và chủ sở hữu.
3. Các thao tác bên trong sandbox bị giới hạn theo chính sách **bên ngoài vùng không đáng tin** khi cần.
4. Có phương án vá runtime/kernel và giảm thiểu khi xuất hiện lỗ hổng mới.
5. Có giới hạn và quan sát resource exhaustion, thời gian xử lý và quyền dữ liệu.
6. Có kiểm thử âm tính và diễn tập xử lý một workload bị chiếm quyền.
7. Đã ghi rủi ro còn lại: dữ liệu của job đang xử lý có thể lộ; shared-kernel flaw vẫn có thể phá boundary; control plane vẫn là tài sản nhạy cảm.

Nếu dữ liệu rất nhạy cảm, tác nhân chủ động gửi mã độc hoặc việc thoát sandbox có hậu quả không thể chấp nhận, hãy đánh giá ranh giới **có kernel riêng và cách ly hạ tầng** thay vì chỉ tinh chỉnh một container chung host.

## 16. Bài thực hành: sandbox xử lý file không đáng tin

### 16.1. Hiện trạng

Nền tảng tài liệu có pipeline:

```text
Browser -> Upload API -> Queue -> PDF Renderer -> Preview Store

Renderer:
- Chạy trên cùng node với API và service có secret production.
- Container có privileged=true để “tránh lỗi thư viện”.
- Mount /var/run/docker.sock và một thư mục /host-backups.
- Dùng chung service account và DB credential với Document API.
- Được kết nối tới mọi namespace, Internet và control plane.
- Không có quota về time, process count, scratch disk.
- Worker tái sử dụng /tmp cho nhiều tenant.
- Queue payload có tenantId/fileId và worker tin trực tiếp.

CI/CD:
- Có quyền thay serviceAccountName, securityContext và policy.
```

### 16.2. Yêu cầu

1. Chỉ ra ít nhất **tám vấn đề** liên quan process, host, network, identity, data và tài nguyên.
2. Vẽ lại các ranh giới: Upload API, Queue/Job Store, Renderer Sandbox, Data API, Output Store, KMS và Kubernetes control plane.
3. Đề xuất cách **loại bỏ privileged mode, Docker socket, host mount và credential dùng chung**; nếu một chức năng thực sự cần quyền đặc biệt, mô tả cách tách nó thành dịch vụ chuyên biệt được kiểm soát.
4. Thiết kế grant theo job với tenant, file ID, action, audience, TTL và thu hồi; nêu nơi kiểm tra độc lập.
5. Chọn giữa container hardened, runtime sandbox chuyên biệt hoặc VM/microVM cho bài toán parser đối kháng, giải thích đánh đổi.
6. Viết ít nhất **sáu kiểm thử âm tính**, một kiểm thử tài nguyên và hai kiểm thử dương tính.
7. Lập kế hoạch rollout, fallback an toàn, phát hiện drift và phản ứng khi phát hiện worker bị chiếm.

### 16.3. Hướng giải tham khảo

**Vấn đề:** privileged mode; mount socket runtime; host backup mount; shared service account; DB credential rộng; egress mọi nơi; không quota; file tạm chung; tin queue payload; CI tự thay ranh giới bảo mật; đồng vị trí với tài sản nhạy cảm mà chưa đánh giá.

**Thiết kế:** renderer non-root, capability drop, seccomp và filesystem phù hợp; loại host mounts/runtime socket; node/pool có mức cô lập thích hợp; quota/timeouts và scratch riêng; NetworkPolicy giới hạn; workload identity riêng; job record và grant được xác minh ở Data API, chỉ đọc file hợp lệ và ghi output theo scope. CI không tự sửa admission hoặc IAM để bypass.

**Kiểm thử âm tính:** không đọc tài liệu khác job; không lấy signing key; không sửa RBAC; không kết nối admin API; không ghi host filesystem; không dùng grant hết hạn; không nhận manifest privileged; không xem file tạm tenant trước.

**Kiểm thử tài nguyên:** input gây tải cao bị timeout/hủy trong giới hạn mà các job hợp lệ khác vẫn có tài nguyên theo ngân sách thiết kế.

**Kiểm thử dương tính:** PDF hợp lệ được render thành công; credential đúng scope cho phép ghi đúng output mà không cần quyền DB/admin rộng.

Nếu cần chạy file đối kháng với rủi ro cao, đánh giá runtime sandbox/VM với ranh giới kernel phù hợp. Việc chuyển sang VM **không giải quyết** credential quá rộng, vì mã trong VM vẫn có thể sử dụng credential đã được cấp.

## 17. Mẫu Architecture Decision Record

```text
ADR-057: Cô lập PDF Renderer khỏi host và dữ liệu ngoài job

Bối cảnh:
- File PDF do người dùng cung cấp là đầu vào không đáng tin.
- Renderer có nguy cơ lỗi parser dẫn đến RCE hoặc cạn tài nguyên.
- Các tenant chia sẻ một nền tảng dữ liệu và nhiều workload.

Quyết định:
- Renderer chạy trong sandbox chuyên dụng theo threat model được duyệt.
- Không bật privileged mode, host namespace, hostPath hoặc socket runtime.
- Áp dụng non-root, capability drop, seccomp, filesystem và quota phù hợp.
- Worker không giữ credential DB/admin toàn cục hoặc signing key.
- Truy cập đầu vào/đầu ra qua Data API với grant theo job, tenant, resource
  và thời hạn; ràng buộc quyền ở điểm nhận.
- Egress chỉ tới Data API và phụ thuộc đã xác minh, không tới control plane.
- Scratch per-job hoặc quy trình reset được kiểm chứng; có timeout/cleanup.
- Admission và RBAC ngăn pipeline/workload tự làm yếu cấu hình isolation.

Phương án cân nhắc:
- Container thông thường có hardening.
- Runtime sandbox chuyên biệt hoặc VM/microVM cho file đối kháng rủi ro cao.

Đánh đổi:
- Tăng chi phí scheduling, startup, policy và bảo trì runtime/kernel.
- Có thể cần sửa parser để tương thích seccomp, non-root và read-only rootfs.
- Data API/grant service trở thành dependency phải có fail-secure.

Kiểm thử chấp nhận:
- Renderer không truy cập host, admin, secret hoặc dữ liệu tenant khác.
- Grant sai job/tenant, hết hạn hoặc thu hồi bị từ chối.
- Runtime không chấp nhận manifest trái baseline.
- Giới hạn CPU/memory/time/scratch không gây lỗi diện rộng.
- Job hợp lệ vẫn được render và trả output đúng phạm vi.

Rủi ro còn lại:
- Nếu renderer bị chiếm khi grant còn hiệu lực, dữ liệu của job
  đang xử lý có thể bị lộ.
- Shared kernel/runtime hoặc control plane bị xâm phạm có thể ảnh hưởng
  tới nhiều sandbox; cần cập nhật, monitoring và phản ứng sự cố.
```

## 18. Checklist review trước khi triển khai

- [ ] Đã xác định loại input/mã không đáng tin và tài sản cần bảo vệ khi workload bị chiếm.
- [ ] Đã phân biệt container/process isolation, sandbox runtime, network/data isolation và VM boundary.
- [ ] Biết workload có dùng chung kernel, host, device hoặc runtime socket với tài sản nhạy cảm không.
- [ ] Không dùng privileged, host namespaces, hostPath nhạy cảm hoặc runtime socket ngoài ngoại lệ được đánh giá.
- [ ] Workload chạy non-root khi phù hợp, capability tối thiểu, no-new-privileges và seccomp/LSM có kiểm chứng.
- [ ] Root filesystem read-only và vùng ghi được giới hạn/được dọn theo chính sách khi khả thi.
- [ ] Có CPU, memory, PIDs, scratch, job timeouts, concurrency và queue limits theo threat model.
- [ ] Workload identity riêng, token/secret không cần thiết không được mount tự động.
- [ ] Workload không thể tự sửa IAM/RBAC, admission, image policy hoặc cấu hình bảo vệ mình.
- [ ] Network ingress/egress mặc định giới hạn, đã thử mọi phụ thuộc cần thiết.
- [ ] Data API/repository cưỡng chế grant theo job, tài nguyên và tenant độc lập với code sandbox.
- [ ] Không tin queue payload, tên file hoặc tenantId client gửi như bằng chứng quyền.
- [ ] Cache, file tạm, volume, output và log không rò dữ liệu giữa job/tenant.
- [ ] Đã cân nhắc VM/microVM hoặc sandbox chuyên biệt nếu workload thực thi mã đối kháng.
- [ ] Có quy trình update image, parser, runtime, host kernel và khắc phục lỗ hổng mới.
- [ ] Có admission và review thay đổi security context, runtime class, service account và volume mount.
- [ ] Kiểm tra hiệu lực của policy sau deploy, bao gồm quyền đặc biệt và tất cả policy mạng liên quan.
- [ ] Đã chạy kiểm thử âm tính với danh tính **thật** của workload tại Data API, KMS, network và cluster.
- [ ] Đã thử resource exhaustion, hủy job, cleanup và khôi phục có kiểm soát.
- [ ] Đã ghi đánh đổi, phụ thuộc chung, rủi ro còn lại và phương án phản ứng sự cố trong ADR.

## 19. Câu hỏi tự đánh giá

1. Vì sao container Linux thông thường không tương đương một VM có guest kernel riêng?
2. Namespace, cgroups, capabilities, seccomp và LSM giải quyết những rủi ro khác nhau như thế nào?
3. Non-root có bảo đảm container không thể đọc secret quản trị nếu secret đó đã được mount vào container không?
4. Tại sao mount Docker/container runtime socket có thể làm yếu boundary dù ứng dụng không trực tiếp gọi Docker?
5. Vì sao NetworkPolicy default-deny không thay thế AuthZ ở Data API?
6. Một worker có grant đọc một tài liệu thì RCE trong worker vẫn có thể gây rủi ro gì?
7. Khi nào nên đánh giá sandbox runtime chuyên biệt hoặc VM/microVM thay vì chỉ dựa vào container?
8. Vì sao `RuntimeDefault` không đồng nghĩa mọi container đang có cùng mức bảo vệ seccomp?
9. Những tài nguyên nào cần kiểm soát ngoài CPU và memory để giảm DoS do file độc hại?
10. Nếu CI có thể sửa `securityContext` và `serviceAccountName` tùy ý, ranh giới nào đã bị suy yếu?
11. Vì sao file tạm dùng chung giữa các job khác tenant có thể là một vấn đề isolation?
12. Bạn sẽ kiểm thử ra sao để chứng minh renderer không thể đọc secret, sửa RBAC hay truy cập tài liệu ngoài job?

**Ghi nhớ:** **Container và sandbox boundary là những ranh giới phải được cưỡng chế và kiểm chứng, không phải tên gọi bảo đảm an toàn.** Container thường dùng chung kernel; cần kết hợp namespace, giới hạn tài nguyên, non-root/capabilities, seccomp/LSM, mạng, identity và quyền dữ liệu. Khi chạy đầu vào hoặc mã không đáng tin, hãy chọn mức sandbox phù hợp với threat model, giả định workload có thể bị chiếm, giới hạn blast radius và bảo vệ cả control plane. Đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và kiểm thử âm tính giúp biến ý tưởng cô lập thành một quyết định kiến trúc có thể đánh giá trước triển khai.
