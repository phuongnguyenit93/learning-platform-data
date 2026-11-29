# Seccomp, AppArmor hoặc SELinux theo nền tảng hỗ trợ

Một ứng dụng Java được triển khai trong Kubernetes có `runAsNonRoot: true`, bỏ các Linux capabilities không cần thiết và chỉ nhận traffic từ Service được phép. Những biện pháp đó rất có ích, nhưng **không đủ để giới hạn mọi hành động mà tiến trình trong container có thể thực hiện**. Khi bị khai thác, một tiến trình vẫn có thể thử gọi syscall nhạy cảm, đọc/ghi một đường dẫn không cần thiết, hoặc truy cập tài nguyên có nhãn bảo mật không phù hợp.

Trên **node Linux**, ba cơ chế bảo vệ bổ sung thường được nhắc đến là:

- **Seccomp (secure computing):** lọc **system calls** mà tiến trình có thể gọi vào Linux kernel, dựa trên seccomp-BPF và profile.
- **AppArmor:** Linux Security Module (LSM) áp **profile cho chương trình/process**, có thể hạn chế truy cập filesystem, một số thao tác mạng, capabilities và hành vi khác theo chính sách.
- **SELinux (Security-Enhanced Linux):** LSM áp **Mandatory Access Control (MAC)** dựa trên **security contexts/labels** của process và các đối tượng như file; chính sách quyết định một subject type được làm gì với object type.

Ba cơ chế **không phải ba phiên bản của cùng một khóa bật/tắt**. Chúng bảo vệ ở các điểm khác nhau, có thể bổ sung nhau khi kernel/runtime hỗ trợ và còn phụ thuộc chính sách Pod, khả năng node, image, CSI storage và phiên bản Kubernetes.

> **Không nên chọn Seccomp, AppArmor hoặc SELinux chỉ vì một YAML “trông an toàn”.** Trước tiên xác minh **Linux distribution/kernel, CRI/container runtime, kubelet, chính sách bảo mật node, Kubernetes API schema và tình trạng profile/policy trên mọi node đủ điều kiện schedule**. Sau đó kiểm chứng ứng dụng còn hoạt động, vì một cơ chế bảo vệ quá chặt có thể chặn syscall, file, socket hoặc mount hợp lệ.

Bài thuộc chương **Bảo mật workload** của mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, có phạm vi từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload Kubernetes theo trạng thái mong muốn và nguyên tắc vận hành an toàn, đồng thời biết giới hạn của các cơ chế tăng cường bảo mật dựa trên nền tảng hỗ trợ.

Sau bài học, bạn có thể:

1. Giải thích Seccomp, AppArmor, SELinux khác nhau ở **đối tượng kiểm soát**, điểm áp dụng và loại lỗi phát sinh.
2. Phân biệt **`RuntimeDefault`**, **`Localhost`**, **`Unconfined`** với Seccomp/AppArmor trong `securityContext`.
3. Hiểu khi nào có thể dùng `seLinuxOptions`, sự khác nhau giữa SELinux **enforcing**, **permissive** và **disabled**, và vai trò nhãn trên volume.
4. Đọc đúng **Pod-level** và **container-level** securityContext, nguyên tắc container override.
5. Xác minh trước khi triển khai: OS Linux, API schema, node labels/capabilities, admission policy, profile deployment và runtime behavior.
6. Thiết kế rollout an toàn trên cluster có node hỗn hợp, không tạo Pod Pending hoặc lỗi `CreateContainerError` vì profile thiếu.
7. Phân biệt denial từ seccomp/AppArmor/SELinux với lỗi RBAC, Pod Security Admission, NetworkPolicy, filesystem permissions hoặc ứng dụng.
8. Thực hiện lab không đặc quyền với `seccompProfile: RuntimeDefault`, root filesystem read-only và các phép quan sát không phá hủy.
9. Lập checklist production, bài tập tự đánh giá và kế hoạch rollback không tắt hàng rào bảo mật của cả cluster.

## 1. Bức tranh chung: bảo mật container là nhiều lớp

~~~mermaid
flowchart TB
    A["User / service client"] --> B["Ingress, Gateway, Service, NetworkPolicy"]
    B --> C["Application container"]
    P["Pod Security Admission / policy"] --> C
    RB["Kubernetes RBAC"] --> K["kube-apiserver"]
    C -.->|"nếu gọi Kubernetes API"| K
    C --> D["Linux process UID/GID, capabilities, namespaces, cgroups"]
    D --> S["Seccomp: lọc syscalls"]
    D --> L["LSM: AppArmor / SELinux"]
    S --> N["Linux kernel resources"]
    L --> N
    N --> FS["File, socket, process, device..."]
~~~

Một request HTTP đi tới app có thể qua nhiều cơ chế, nhưng chúng không thay thế nhau:

| Lớp kiểm soát | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Authentication/authorization ứng dụng** | User nào được truy cập dữ liệu nghiệp vụ? | JWT đúng `aud` và tenant, role `orders.read` |
| **Kubernetes RBAC** | Principal nào được gọi Kubernetes API? | ServiceAccount được `get configmaps` |
| **NetworkPolicy/CNI** | Pod nào được kết nối đến Pod/IP/port nào? | Chỉ namespace gateway được TCP 8080 vào app |
| **Pod Security Admission / policy** | Pod spec có tuân thủ các ràng buộc bảo mật? | Cấm privileged, yêu cầu seccomp không Unconfined |
| **Linux UID/GID, capabilities** | Process chạy dưới user/group nào; đặc quyền kernel nào còn? | `runAsNonRoot`, `capabilities.drop: ["ALL"]` |
| **Seccomp** | Syscall này có được phép đi vào kernel không? | Chặn một số syscall không cần cho container |
| **AppArmor** | Process thuộc profile này có được phép thao tác tài nguyên đó? | Profile cấm đọc đường dẫn nhạy cảm |
| **SELinux** | Security context của subject có được thao tác với label của object? | Chặn process domain truy cập file type sai |
| **Storage encryption/Secret management** | Bytes dữ liệu và credential được bảo vệ, lưu/thu hồi thế nào? | Secret RBAC/encryption, PV/PVC và backup |

**Seccomp không xác thực người dùng HTTP; AppArmor không cấp RBAC; SELinux không thay PodDisruptionBudget; NetworkPolicy không thay file permissions.** Một workload an toàn cần nhiều lớp tương thích với nhau, không phải một cơ chế duy nhất.

### 1.1. Lưu ý về Linux và Windows nodes

Seccomp, AppArmor và SELinux như mô tả trong bài là **cơ chế Linux**. Kubernetes có hỗ trợ workload Windows với security models/API constraints khác; không thể áp một seccomp/AppArmor/SELinux Linux profile vào Windows container rồi kỳ vọng thành công. Với cluster mixed-OS, bảo đảm Pod đặt trên node Linux phù hợp hoặc sử dụng bảo vệ tương ứng của nền tảng Windows theo runbook riêng.

Ví dụ khi workload cần Linux:

~~~yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
~~~

**Node selector Linux mới là điều kiện cần về OS, chưa chứng minh kernel đã bật AppArmor/SELinux hoặc local profile đã được tải.** Không gán nhãn capability theo suy đoán; đội platform nên quản lý inventory và node labels đáng tin cậy.

### 1.2. Ba cơ chế gần kernel, ba câu hỏi khác nhau

~~~text
Ứng dụng gọi một syscall để mở /etc/sensitive.conf:

  Seccomp:
    Syscall openat/openat2 có được phép theo profile không?
    (Không tự biết mọi ý nghĩa của đường dẫn tệp.)

  AppArmor:
    Process profile có được phép đọc /etc/sensitive.conf không?
    (Chính sách path-based và quyền profile tương ứng.)

  SELinux:
    Process domain/type có được đọc file mang object type đó không?
    (Quyết định MAC dựa trên security contexts và rules.)

  Unix DAC:
    UID/GID/mode/ACL của file có cho phép đọc không?

  Kết quả thực tế cần tất cả lớp liên quan cho phép.
~~~

Seccomp-BPF có thể kiểm tra số syscall và **một số giá trị đối số dạng số**, nhưng không phải một hệ thống path-aware policy tổng quát. Ngược lại, AppArmor và SELinux kiểm tra nhiều hành vi thông qua LSM hooks nhưng **không có nghĩa chúng thay seccomp syscall filter**.

## 2. Seccomp hoạt động như thế nào?

Linux process gọi system call để yêu cầu kernel cung cấp các dịch vụ như mở file, tạo socket, đổi thuộc tính process hoặc truy cập kernel capabilities. Seccomp filter có thể **cho phép, từ chối hoặc áp các hành động khác** tùy syscall, kiến trúc và rule.

~~~mermaid
flowchart LR
    APP["App process / JVM"] --> SC["Syscall request"]
    SC --> FILTER["Seccomp-BPF filter"]
    FILTER -->|"Allow"| KERNEL["Kernel syscall implementation"]
    FILTER -->|"Deny: errno / trap / kill<br/>theo action"| ERR["Lỗi / signal / process termination"]
    KERNEL --> LSM["Các kiểm tra DAC / LSM liên quan"]
    LSM --> RESULT["Result / denial"]
~~~

Ví dụ process có thể không cần một syscall hiếm phục vụ thao tác kernel nhạy cảm. Một filter thích hợp làm giảm attack surface nếu kẻ tấn công đã điều khiển được code trong container.

### 2.1. Những gì Seccomp làm được và không làm được

| Có thể hỗ trợ | Không nên kỳ vọng |
| --- | --- |
| Lọc một số syscalls nguy hiểm hoặc không cần dùng | Hiểu được toàn bộ đường dẫn file/doanh nghiệp |
| Giảm khả năng khai thác kernel qua syscall bị chặn | Ngăn mọi lỗ hổng kernel hoặc mọi hình thức privilege escalation |
| Tạo hàng rào syscall theo runtime default/localhost profile | Thay Linux capabilities, UID/GID, LSM hoặc NetworkPolicy |
| Ghi dấu hiệu denial qua errno/signal và audit nếu có | Tự cung cấp log đầy đủ mọi syscall/ý định tấn công |
| Áp dụng ở process/container level theo runtime | Đảm bảo JVM và native libraries không cần syscall bị chặn |

Một số hệ thống trả `EPERM`/`Operation not permitted` khi syscall bị seccomp trả errno; profile khác có thể gây `SIGSYS` hoặc hành vi khác. **Không phải mọi `EPERM` đều do seccomp**: Linux permissions, capability checks và SELinux/AppArmor cũng có thể từ chối.

### 2.2. Các kiểu profile Seccomp Kubernetes hỗ trợ

Trong `securityContext.seccompProfile`:

| `type` | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **`RuntimeDefault`** | Dùng profile mặc định do **container runtime** định nghĩa | Nội dung rule có thể khác runtime/version; không giả định profile của mọi node giống hệt |
| **`Localhost`** | Dùng profile Seccomp tùy chỉnh hiện có **trên node** | `localhostProfile` phải trỏ đúng file theo đường dẫn tương đối trong seccomp profile root của kubelet; phải phân phối tới mọi node có thể chạy Pod |
| **`Unconfined`** | Không dùng Seccomp confinement cho container theo kiểu profile này | Giảm bảo vệ; thường không hợp Pod Security Restricted |

Trường `seccompProfile.type` là một **ý định cấu hình**. Muốn xác nhận runtime thực sự áp profile, phải đọc Pod spec, trạng thái container và evidence phù hợp; không suy từ YAML alone rằng filter đang chạy thành công.

### 2.3. Pod-level và container-level seccomp

Ở Pod level:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-runtime-default-demo
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Tại container level, có thể khai báo riêng:

~~~yaml
# Trích đoạn container, không phải manifest độc lập
containers:
  - name: helper
    image: busybox:1.36
    securityContext:
      seccompProfile:
        type: RuntimeDefault
~~~

**Container-level seccompProfile override Pod-level** cho container đó nếu được khai báo. Khi Pod có init containers, sidecars hoặc ephemeral debug containers, phải kiểm tra securityContext thực sự của **từng container** theo API/phiên bản, không chỉ container chính.

### 2.4. Cấu hình Localhost Seccomp cần phụ thuộc vào node

~~~yaml
# Đoạn Pod spec minh họa; profile này KHÔNG được tạo bởi manifest
spec:
  securityContext:
    seccompProfile:
      type: Localhost
      localhostProfile: profiles/web-seccomp.json
~~~

`localhostProfile` là **đường dẫn tương đối** dưới thư mục seccomp profiles kubelet sử dụng trên **node**, thường liên quan tới `/var/lib/kubelet/seccomp` khi kubelet dùng root dir mặc định; đường dẫn thật tùy node configuration. Không mount một file trong ConfigMap vào container rồi giả định kubelet sẽ đọc file đó như Localhost profile.

Đội platform cần:

1. Xây profile đúng **OCI/seccomp JSON syntax** và supported syscall actions.
2. Kiểm chứng với kernel, container runtime và ứng dụng target.
3. Đặt profile đúng chỗ trên **tất cả node được phép schedule**.
4. Quản lý hash/version/rollout/rollback của file và node image.
5. Có monitoring lỗi create container và app errors.
6. Chống Pod drift sang node thiếu file bằng node pool/labels/scheduling chính thức.

**Không yêu cầu người học chạy lệnh ghi vào `/var/lib/kubelet`** trên production nodes. Việc phân phối profile là trách nhiệm platform/node-image automation.

### 2.5. Ví dụ profile Seccomp tùy chỉnh chỉ để đọc cấu trúc

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "architectures": ["SCMP_ARCH_X86_64"],
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group"],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
~~~

Đây là **ví dụ cấu trúc cố ý không đầy đủ**, **không áp dụng cho BusyBox/JVM/ứng dụng thật**. Nó thiếu rất nhiều syscalls phổ biến cho bộ nạp chương trình, memory mapping, thread, networking, timers, file operations và runtime; container có thể không khởi động. Không copy profile “allowlist bốn syscall” vào cluster hoặc dùng trong lab.

Với Java, các syscalls cần thiết có thể thay đổi theo JVM build, libc, JIT, GC, DNS, TLS/native libraries, thread pools và kernel. **Dùng `RuntimeDefault` là baseline có thể kiểm chứng**, chỉ chuyển sang `Localhost` đã được test kỹ khi có threat model và nhu cầu cụ thể.

### 2.6. Kubelet SeccompDefault

Một số cấu hình kubelet hỗ trợ **`seccompDefault`**: khi Pod/container không khai báo Seccomp profile, kubelet có thể mặc định áp runtime default thay vì để không giới hạn theo cơ chế cũ. Đây là **cấu hình kubelet/node**, không phải một thuộc tính mà một namespace tự bật được.

Phân biệt:

- Manifest **khai báo tường minh `RuntimeDefault`**: dễ review/audit desired state.
- Kubelet **seccompDefault**: ảnh hưởng Pod/container không khai báo profile trong phạm vi node, tùy version và runtime.
- Pod Security Restricted: admission policy kiểm tra giá trị securityContext được khai báo theo chính sách, **không nhất thiết coi default của kubelet là thay thế đầy đủ cho cấu hình explicit**.

Trên cluster mixed nodes, nếu khác cấu hình kubelet/runtime, cùng một Pod manifest không khai báo profile có thể chịu mức lọc khác nhau. Đừng dựa vào điều này để tuyên bố bảo mật giống nhau trên mọi node.

## 3. AppArmor: bảo vệ theo profile của process

AppArmor là một Linux Security Module dùng profiles để giới hạn hành vi của process. Nó thường được mô tả là **path-based** cho quyền file và cũng có thể kiểm soát các loại hành động khác tùy syntax/kernel/policy. Profile thường gắn với executable/labels qua cơ chế AppArmor và được container runtime áp cho container.

~~~mermaid
flowchart LR
    P["Process trong container"] --> AA["AppArmor profile áp cho process"]
    AA -->|"Rule cho phép"| K["Kernel LSM operation"]
    AA -->|"Rule từ chối"| DEN["Denied + audit/LSM log tùy cấu hình"]
    K --> FILE["Đọc/ghi file, execute, network..."]
~~~

AppArmor không đơn thuần là “ACL đường dẫn file”; policy có khái niệm quyền thực thi, profile transitions, capabilities, networking và các tính năng phụ thuộc version. **Không viết một profile chặt cho ứng dụng mà chưa biết hành vi runtime thực tế.**

### 3.1. Điều kiện có thể dùng AppArmor

1. Node chạy **Linux kernel có AppArmor LSM được bật** và chính sách node cho phép sử dụng.
2. Container runtime/kubelet có hỗ trợ AppArmor trong tổ hợp phiên bản thực tế.
3. Profile `RuntimeDefault`/`Localhost` khả dụng theo cách runtime/platform định nghĩa.
4. Nếu dùng local profile, **profile đã được tải vào kernel trên node** trước khi Pod schedule.
5. API version Kubernetes hỗ trợ syntax `appArmorProfile` trong securityContext, hoặc platform sử dụng cơ chế annotation legacy có kiểm soát.
6. Admission/Pod Security policy cho phép profile được chọn.

**AppArmor có thể không sẵn trên một số Linux distributions hoặc node images.** Node chạy Linux không đủ để kết luận có AppArmor.

### 3.2. Các kiểu `appArmorProfile`

Ở những Kubernetes versions có **structured AppArmor profile field**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-runtime-demo
spec:
  securityContext:
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
~~~

Các type:

| `type` | Ý nghĩa | Kiểm tra cần làm |
| --- | --- | --- |
| **`RuntimeDefault`** | Dùng AppArmor profile mặc định do runtime hỗ trợ | Node AppArmor LSM và runtime phải thực sự hỗ trợ profile |
| **`Localhost`** | Dùng AppArmor profile **đã load trên node** | `localhostProfile` là **tên profile**, không phải path trong container |
| **`Unconfined`** | Không áp AppArmor confinement cho container qua profile này | Không phù hợp mục tiêu hardening và có thể bị admission từ chối |

Ví dụ profile local **chỉ minh họa**:

~~~yaml
# Đoạn Pod spec; tên profile phải có sẵn và được load trên node
spec:
  securityContext:
    appArmorProfile:
      type: Localhost
      localhostProfile: web-confined-v1
~~~

**Khác biệt cốt lõi với Seccomp Localhost:** AppArmor `localhostProfile` chỉ định **tên profile AppArmor đã được tải**, còn Seccomp `localhostProfile` tham chiếu **đường dẫn tương đối tới file JSON** trong seccomp profile root của kubelet. Không copy nguyên cùng giá trị giữa hai field.

### 3.3. Pod-level và container-level AppArmor

~~~yaml
# Trích đoạn Pod spec
securityContext:
  appArmorProfile:
    type: RuntimeDefault
containers:
  - name: app
    image: busybox:1.36
    securityContext:
      appArmorProfile:
        type: RuntimeDefault
~~~

Tương tự Seccomp, container-level field có thể override Pod-level theo schema Kubernetes tương ứng. **API schema phải được kiểm tra trên cluster** vì structured field AppArmor được bổ sung qua tiến trình phát triển Kubernetes; không dùng field này nếu API server/CRD/Pod schema của phiên bản đang chạy không hỗ trợ.

### 3.4. Annotation AppArmor legacy

Các deployment cũ có thể dùng annotation kiểu:

~~~yaml
# CHỈ để nhận diện manifest legacy; không khuyến nghị tạo mới
metadata:
  annotations:
    container.apparmor.security.beta.kubernetes.io/app: runtime/default
~~~

Cơ chế annotation này có lịch sử riêng và **đã được thay thế bằng structured `appArmorProfile` field trong các phiên bản Kubernetes hỗ trợ**. Không dùng song song annotation và field một cách tùy tiện; nếu có, phải hiểu precedence/compatibility của version/platform. Với manifest mới, ưu tiên structured securityContext khi được Kubernetes API và đội platform hỗ trợ.

### 3.5. AppArmor modes: enforce, complain và unconfined

AppArmor profile có thể vận hành ở các modes như:

- **enforce:** deny actions không được phép theo profile đang thực thi.
- **complain:** ghi cảnh báo cho nhiều hành vi bị policy phát hiện nhưng không chặn theo cách enforce; thích hợp để **phân tích/chỉnh policy** trong phạm vi được cho phép.
- **unconfined:** tiến trình không chịu ràng buộc profile AppArmor theo cách đó.

**Không đổi profile của production container từ enforce sang complain chỉ để hết lỗi.** Complain phù hợp khi platform team đang học/thu logs trên test node và đã đánh giá rủi ro. Hơn nữa, mode AppArmor của **profile phía node** không cùng khái niệm với `appArmorProfile.type` của Kubernetes; đừng suy rằng `type: RuntimeDefault` nói rõ profile kernel đang enforce gì mà không kiểm tra node/runtime.

### 3.6. AppArmor profile phải được phân phối và load ở node

Khi Pod yêu cầu:

~~~yaml
securityContext:
  appArmorProfile:
    type: Localhost
    localhostProfile: approved-web-profile
~~~

chỉ khai báo tên trong Pod spec **không làm profile xuất hiện trong kernel**. Đội platform phải đóng gói/triển khai AppArmor policy qua node image hoặc automation được kiểm soát, tải profile theo cơ chế hỗ trợ và xác minh mọi node phù hợp đều có **đúng version**. Nếu Pod được scheduler đưa sang node chưa load profile, container có thể không khởi động hoặc có lỗi phụ thuộc runtime.

Một số lệnh host-level mà **đội node platform** có thể dùng qua kênh vận hành đã phê duyệt:

~~~bash
# CHỈ ở shell node Linux được quản trị viên cấp phép, KHÔNG phải trong Pod lab
sudo aa-status
sudo apparmor_status
~~~

Các công cụ có thể không được cài hoặc một trong hai lệnh không có trên distro cụ thể. **Không yêu cầu người học SSH node production** để hoàn tất bài, không chạy `apparmor_parser` hay thay profile của node ngoài quy trình change review.

### 3.7. Path-based profile và filesystem trong container

Một ứng dụng có thể cần đọc `/app/config/config.yaml`, ghi vào `/tmp`, chạy executable từ `/usr/bin` và mở network socket. AppArmor policy cần biểu diễn hành vi cho phép theo đường dẫn/mode phù hợp. Nhưng container mount có thể thay đổi filesystem view, và path trên host có thể khác path trong container; policy phải được kiểm chứng **trong namespace/mount context runtime thực tế**.

Nếu Pod mount `emptyDir` tại `/work`, Unix permissions cho phép ghi chưa đủ nếu AppArmor profile từ chối. Ngược lại, AppArmor cho phép ghi cũng không tự vượt qua read-only mount hoặc file mode/UID/GID. Một denial phải được điều tra theo từng lớp.

## 4. SELinux: mandatory access control dựa trên security labels

SELinux là Linux Security Module dùng **security context** của process và object để quyết định quyền. Một context thường có nhiều thành phần như user, role, type và level; trong môi trường container, **type/domain** và **MCS labels** có thể giúp cô lập process/volume theo policy của distro/runtime.

~~~text
Ví dụ context chỉ để minh họa (giá trị thật tùy node policy):

  system_u:system_r:container_t:s0:c123,c456
  └ user ─┘└─ role ─┘└ type ┘└── level/MCS ──┘

Process type: container_t
File type:    container_file_t (minh họa)

Policy hỏi:
  Process domain này có được read/write/execute đối tượng
  với security context này không?
~~~

**Không ghi cứng mọi container đều dùng `container_t` hoặc mọi volume đều có `container_file_t`.** Các loại context và rules phụ thuộc distro, SELinux container policy, runtime, cách mount, node security baseline và platform implementation. Ví dụ chỉ giúp bạn nhận ra cấu trúc.

### 4.1. SELinux khác Unix ownership

Giả sử:

~~~text
File /data/report.db:
  owner UID=10001, group=10001
  mode=0660
  SELinux label=type_A

Process:
  UID=10001, group=10001
  SELinux domain=type_B
~~~

Unix DAC có thể **cho phép** UID/GID đọc/ghi file, nhưng SELinux policy có thể **từ chối** vì type_B không được truy cập type_A. Điều ngược lại cũng đúng: SELinux policy cho phép không làm biến mất Unix permissions, read-only mounts hay filesystem ACL.

**`fsGroup`, `runAsUser` và `seLinuxOptions` xử lý các lớp khác nhau**. Nếu một Pod không ghi được PVC, thay UID/fsGroup liên tục có thể không giải quyết được SELinux AVC denial.

### 4.2. Enforcing, permissive và disabled

| Trạng thái node SELinux | Ý nghĩa khái quát | Hệ quả |
| --- | --- | --- |
| **Enforcing** | SELinux policy được thực thi, các hành động bị policy từ chối có thể thất bại | Tăng kiểm soát; lỗi label/policy có thể làm Pod không khởi động hoặc app không truy cập file |
| **Permissive** | SELinux có thể ghi nhận AVC denials nhưng thường không thực thi chặn theo policy | Hữu ích cho điều tra/triển khai policy; **không tương đương enforcing** |
| **Disabled** | SELinux confinement không hoạt động | Không kỳ vọng `seLinuxOptions` bảo vệ runtime như node enforcing |

Các chế độ này thuộc **cấu hình SELinux của node**, không phải giá trị trong Kubernetes `seLinuxOptions`. Không nhầm `seLinuxOptions.type: ...` với `Enforcing/Permissive`.

Việc tắt SELinux hoặc chuyển cả node sang Permissive chỉ để “Pod chạy lại” có thể làm suy giảm bảo mật các workload khác. **Không hướng dẫn thực hiện trên cluster production**; phối hợp storage/platform team xử lý đúng label/policy.

### 4.3. Cấu hình SELinux trong Kubernetes

Kubernetes cung cấp `securityContext.seLinuxOptions`, ví dụ cấu trúc:

~~~yaml
# Đoạn Pod spec minh họa, chỉ dùng khi platform đã chấp thuận type/level
spec:
  securityContext:
    seLinuxOptions:
      type: approved_container_type
      level: "s0:c123,c456"
~~~

**`approved_container_type` là placeholder, không phải SELinux type có thật.** Không apply đoạn này để “thử” trên một node đang enforcing: runtime có thể báo invalid/unsupported security context hoặc từ chối container/volume. Đội platform cần xác nhận type, role, user, level, container-selinux policy và access rules đúng version.

Các trường của `seLinuxOptions` có thể bao gồm:

| Field | Chức năng | Cảnh báo |
| --- | --- | --- |
| `user` | SELinux user trong context | Không phải Unix UID của `runAsUser` |
| `role` | SELinux role | Không phải Kubernetes RoleBinding hay app role |
| `type` | Process type/domain dự kiến | Phải được policy cho phép; không tự tạo quyền |
| `level` | Sensitivity/MCS/MLS level | Không tự bịa category để rebind shared volume |

Không tự suy rằng chỉ thay `type` là app sẽ đọc được mọi PVC. Với nhiều workloads, **mặc định của runtime/container SELinux policy là lựa chọn an toàn hơn** so với override tùy tiện.

### 4.4. SELinux labels và PVC/CSI volumes

SELinux có thể tác động đến volume mount:

~~~mermaid
flowchart LR
    P["Pod process<br/>SELinux context A"] --> K["Kernel SELinux policy"]
    K --> V["Mount/PVC files<br/>SELinux context B"]
    V --> R["Allow / AVC denial"]
    C["CSI driver / kubelet / container runtime"] -.->|"mount options, labeling / relabeling<br/>theo hỗ trợ"| V
~~~

Một số CSI/backend hỗ trợ SELinux mount labeling và cơ chế relabel/mount options theo Kubernetes version/feature support. Các chi tiết như **recursive relabel vs mount-level labels**, access modes, SELinux context ownership và mount sharing phụ thuộc cluster/driver.

Các lưu ý quan trọng:

- **PVC Bound không đồng nghĩa SELinux cho phép app đọc/ghi**; còn process/file labels và chính sách.
- **`fsGroup` không thay SELinux relabeling**; chúng kiểm tra quyền ở các lớp khác nhau.
- Nếu volume dùng chung giữa nhiều Pod với SELinux categories khác nhau, có thể phát sinh conflict hoặc denial theo cách CSI/runtime xử lý mount labeling.
- Dữ liệu backend giữ nguyên không đảm bảo labels phù hợp sau migration/restore sang node/cluster khác.
- Chạy `chcon -R` hoặc `restorecon -R` trên PVC/host path chưa hiểu rõ có thể phá quyền truy cập hoặc làm data shared cho Pod khác, đặc biệt với volume lớn.
- Phân phối storage/relabel policy thuộc đội platform/storage; chỉ chạy thao tác relabel có kế hoạch, backup và hiểu multi-attach/topology.

### 4.5. Vì sao việc sửa Unix chmod không phải cách chữa AVC

Nếu log host có:

~~~text
type=AVC ... denied { write } ...
scontext=...:container_t:...
tcontext=...:some_type:...
tclass=file
~~~

thì vấn đề có thể là **SELinux MAC**. `chmod 777` trên file không buộc SELinux cho phép write, và còn làm lỏng Unix permissions. Hướng đúng là xác minh process/file contexts, policy, mount label và liệu workload đang truy cập đúng volume được phê duyệt.

**Không dùng `setenforce 0` hoặc bỏ SELinux trên node như “mẹo debugging” phổ thông.** Với production, phải qua đội vận hành node/SELinux và change approval.

## 5. Bảng so sánh Seccomp, AppArmor và SELinux

| Tiêu chí | **Seccomp** | **AppArmor** | **SELinux** |
| --- | --- | --- | --- |
| Bản chất | Linux syscall filter bằng seccomp-BPF | Linux Security Module, profile-based | Linux Security Module, label-based MAC |
| Phạm vi quyết định | Syscall number và một số syscall arguments | Actions của process theo profile, thường path-oriented | Subject/object security contexts và rules |
| File path/label semantics | Không phải policy file paths tổng quát | Dùng paths và permissions theo profile | Dùng security labels/types/levels |
| Khai báo Kubernetes | `seccompProfile` | `appArmorProfile` trên version hỗ trợ; legacy annotations trong môi trường cũ | `seLinuxOptions` |
| Type Kubernetes | `RuntimeDefault`, `Localhost`, `Unconfined` | `RuntimeDefault`, `Localhost`, `Unconfined` | `user`, `role`, `type`, `level`; không có RuntimeDefault type tương tự |
| Nguồn policy | Runtime profile hoặc file seccomp ở node | Runtime default hoặc profile đã load trên node | SELinux policy/contexts trên node |
| Kiểm tra node | Kernel/runtime seccomp support, seccomp root/profile | AppArmor LSM + loaded profiles | SELinux enabled/enforcing + policies/labels |
| Dấu hiệu từ chối | `EPERM`, `SIGSYS` hoặc action-specific | Denial/audit log theo AppArmor | AVC denial, audit records |
| Có thể hỗ trợ Restricted PSA? | `RuntimeDefault`/`Localhost`, không Unconfined | RuntimeDefault/Localhost phù hợp; schema/version | Chỉ types/options được Pod Security policy cho phép |
| Phù hợp khi | Giảm syscall attack surface | Giới hạn access của process theo profile | Kiểm soát domain/type và labels, volumes |
| Không thay thế | LSM, file permissions, RBAC, app AuthZ | Seccomp syscall filter, RBAC | Unix DAC, Seccomp, app AuthZ |
| Rủi ro rollout | App/native library cần syscall bị chặn | Local profile thiếu hoặc path rules quá chặt | Label mismatch, AVC, volume relabel conflict |

**Không cố áp cả ba bằng mọi giá lên mọi node.** Một distro có SELinux enforcing nhưng không có AppArmor; distro khác chủ yếu dùng AppArmor; Seccomp có thể khả dụng độc lập. Nền tảng hỗ trợ cơ chế nào thì dùng cấu hình và validation phù hợp cơ chế ấy.

### 5.1. Có thể cùng dùng nhiều LSM không?

Việc **stack nhiều Linux Security Modules** phụ thuộc cấu hình kernel, bản phân phối và khả năng LSM stacking được hỗ trợ; **không giả định AppArmor và SELinux đồng thời enforce đầy đủ** trên mọi node. Seccomp là cơ chế lọc syscall khác với LSM và thường có thể dùng cùng LSM được bật.

Trên các nền tảng bảo mật được quản lý, đội platform nên công bố **supported security profiles matrix** theo node pool, thay vì để app teams đoán từ tên hệ điều hành.

### 5.2. Không đánh giá mạnh/yếu chỉ bằng tên cơ chế

Một AppArmor profile ở `Unconfined` không có ích như profile enforce chặt phù hợp; một SELinux node ở `Permissive` không có tác dụng chặn như Enforcing; một Seccomp `Localhost` sai rule có thể phá ứng dụng; một `RuntimeDefault` có thể thay đổi theo CRI. **Mức bảo vệ đến từ policy thực, trạng thái enforcement và khả năng kiểm chứng**, không phải chỉ từ loại cơ chế.

## 6. Cú pháp Kubernetes: cấp Pod, container và API version

Trong nhiều phiên bản hiện đại, cả Seccomp và AppArmor structured fields được khai ở **Pod-level hoặc container-level securityContext**:

~~~yaml
# MẪU CẤU TRÚC để đọc; chưa phải manifest độc lập
apiVersion: v1
kind: Pod
metadata:
  name: workload-hardening-illustration
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

**Chỉ áp mẫu này khi cluster đã xác nhận AppArmor structured field và node hỗ trợ.** Đừng dùng `appArmorProfile` trên Windows nodes hoặc cluster chưa có API field; dưới `kubectl apply`, API có thể reject hoặc xử lý field theo field validation/configuration.

### 6.1. Container-level override phải được review từng container

~~~yaml
# ĐOẠN YAML, KHÔNG độc lập
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        seccompProfile:
          type: RuntimeDefault
    - name: debug-helper
      securityContext:
        seccompProfile:
          type: Unconfined
~~~

Container `debug-helper` **có thể override Pod-level profile** và không còn cùng seccomp confinement như `app`. Đừng kết luận “Pod đã secure vì spec.securityContext ở Pod root có RuntimeDefault” nếu container overrides rộng hơn. Một Pod Security Restricted enforcement phù hợp có thể reject ví dụ có Unconfined.

Tương tự với AppArmor, container-level profile override Pod-level. Với `seLinuxOptions`, khi cấu hình container-specific context, phải kiểm tra compatibility/precedence và policy của platform, không gán arbitrary labels.

### 6.2. Pod Security Admission (PSA) và Pod Security Standards (PSS)

Pod Security Admission có thể áp policy level như **Privileged**, **Baseline**, **Restricted**, qua labels namespace theo các modes `enforce`, `warn` và `audit`. Đội platform cấu hình và vận hành những lựa chọn này; **namespace owner không nên tự gỡ nhãn Restricted để bypass lab**.

Ví dụ đọc nhãn hiện tại:

~~~bash
kubectl get namespace TEN_NAMESPACE --show-labels
kubectl get namespace TEN_NAMESPACE -o yaml
~~~

`Restricted` thường yêu cầu:

- Không privileged, không nâng đặc quyền tùy tiện.
- Chạy non-root theo các quy tắc phù hợp.
- Drop capabilities (và chỉ add những capabilities được PSS hỗ trợ khi thực sự cần).
- Chỉ cho các loại volumes được phép.
- Seccomp profile phù hợp, không cho `Unconfined` trong cấu hình Restricted.
- AppArmor không được explicit Unconfined và SELinux options chỉ trong tập giá trị được PSS cho phép, **theo phiên bản PSS cụ thể**.

**PSS kiểm tra Pod spec, không chứng minh profile thực sự load/enforce trên mọi node**. Một Pod được PSA cho qua vẫn có thể gặp lỗi runtime nếu node thiếu AppArmor profile hoặc CSI SELinux label không hợp.

### 6.3. Một biểu mẫu preflight schema

~~~bash
kubectl config current-context
kubectl version --client
kubectl explain pod.spec.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.containers.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.securityContext.appArmorProfile --api-version=v1
kubectl explain pod.spec.securityContext.seLinuxOptions --api-version=v1
~~~

Lệnh `kubectl api-resources --api-group=v1` không phải phương pháp đáng tin duy nhất để phát hiện Pod schema vì core API group được biểu diễn bằng chuỗi rỗng trong discovery; **trọng tâm là `kubectl explain` và API schema thật**. Nếu một explain path báo không tồn tại, kiểm tra phiên bản cluster/served API và tài liệu platform; **không copy field từ phiên bản mới vào cluster cũ mà không kiểm chứng**.

### 6.4. Linux kernel feature và Pod API schema là hai tầng khác nhau

API server có thể chấp nhận `appArmorProfile: RuntimeDefault` hoặc `seccompProfile: RuntimeDefault` vì schema hỗ trợ, nhưng **node được scheduler chọn** mới là nơi container runtime áp policy. Một API field hợp lệ **không bảo đảm môi trường thực thi có backend support**; phải kiểm tra node image/CRI/LSM/profile deployment.

## 7. Các hardening controls nên đi cùng profiles

Một securityContext nên được xét trong bối cảnh tổng thể:

~~~yaml
# ĐOẠN CONTAINER spec minh họa; cần mount writable paths nếu app cần
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
~~~

| Field/cơ chế | Mục đích | Tương tác với profile |
| --- | --- | --- |
| `runAsNonRoot` / `runAsUser` | Giới hạn Unix identity trong container | Không tự thay MAC/seccomp |
| `allowPrivilegeEscalation: false` | Cài đặt no-new-privileges trong Linux khi hỗ trợ | Bổ sung cho seccomp/LSM, không bảo vệ mọi hành vi |
| `capabilities.drop: ["ALL"]` | Bỏ các Linux capabilities không cần thiết | Một số syscalls dù seccomp cho phép vẫn bị kernel capability check từ chối |
| `readOnlyRootFilesystem: true` | Ngăn ghi vào root filesystem được mount read-only | AppArmor/SELinux cho phép ghi không vượt qua mount read-only |
| `automountServiceAccountToken: false` | Không tự đưa API token vào Pod nếu app không cần | Giảm blast radius khi process bị khai thác |
| `resources.requests/limits` | Kiểm soát placement, CPU/memory và áp lực node | Không thay profile bảo mật |
| `NetworkPolicy` | Hạn chế mạng L3/L4 nếu CNI hỗ trợ | Không thay LSM hoặc AppArmor socket restrictions |
| `Pod Security Admission` | Chặn các Pod specs không tuân policy | Không test hành vi thực runtime |

**`allowPrivilegeEscalation: false` không có hiệu quả kỳ vọng ở mọi trường hợp đặc biệt** như privileged containers hoặc những capabilities/configurations tạo đặc quyền cao; một số thiết lập có thể buộc behavior khác. Đừng coi đó là lý do cấp privileged hay `CAP_SYS_ADMIN`.

### 7.1. Đặc biệt nguy hiểm: privileged và host namespaces

Nếu Pod dùng:

~~~yaml
# ANTI-PATTERN minh họa, KHÔNG apply
securityContext:
  privileged: true
~~~

runtime có thể vô hiệu hóa hoặc giảm đáng kể tác dụng của các cơ chế confinement ở container đặc quyền; đồng thời mount/device/capabilities tăng bề mặt tấn công. Không coi một profile Seccomp/AppArmor/SELinux khai thêm ở cùng Pod là “bù” đủ cho privileged.

Với `hostPID`, `hostNetwork`, `hostIPC` hoặc hostPath nhạy cảm, độ cô lập và khả năng tác động node khác với Pod thông thường. Hãy dùng Pod Security policy và security review trước khi cấp.

### 7.2. ServiceAccount không thể thay Seccomp

Một Pod không mount ServiceAccount token vẫn có thể có lỗ hổng trong native code và thử syscalls nguy hiểm. Ngược lại, Pod có RuntimeDefault seccomp nhưng gắn SA `cluster-admin` vẫn có rủi ro chiếm API server nếu credential lộ. **Phải harden cả đường Linux runtime lẫn quyền Kubernetes API**.

### 7.3. Quyền file của ứng dụng vẫn quan trọng

Nếu Java app cần tạo file tạm, sử dụng một volume `emptyDir` hẹp với sizeLimit, non-root UID và fsGroup khi phù hợp. `readOnlyRootFilesystem` + Seccomp không tự tạo thư mục `/tmp` ghi được; app có thể lỗi `Read-only file system` vì thiếu volume, không phải vì Seccomp.

Với SELinux enforcing, file còn phải có label phù hợp. Với AppArmor Localhost, profile phải cho phép đường dẫn mount app cần ghi. Không giải quyết bằng chmod 777 hoặc tắt profile cả node.

## 8. Preflight nền tảng trước khi chọn policy

Không có một câu trả lời duy nhất “cluster này dùng AppArmor hay SELinux?” cho toàn bộ Kubernetes nếu nó có **nhiều node pools**, OS images hoặc container runtimes. Kiểm tra **đối tượng có thể chạy workload** và nguồn bảo chứng của đội platform.

### 8.1. Danh sách câu hỏi bắt buộc

1. Kubernetes server version và Pod API schema nào đang được hỗ trợ?
2. Node pools được chạy Pod này là Linux hay Windows?
3. Linux kernel có hỗ trợ và đang bật Seccomp filter không?
4. Container runtime đang dùng là containerd, CRI-O hay lựa chọn khác; bản nào?
5. `RuntimeDefault` Seccomp/AppArmor trên runtime đó bao gồm gì, có thay đổi sau node upgrade không?
6. AppArmor LSM có bật không; local profiles nào đã load?
7. SELinux có `Enforcing`, `Permissive` hay `Disabled`; container SELinux policy được cài thế nào?
8. CSI/PV/backing filesystem có hỗ trợ SELinux labels/mount options mong đợi không?
9. Namespace có PSS `Baseline`/`Restricted` qua PSA hoặc policy engine khác không?
10. Pod có thể chuyển node khi scale, drain, rollout, node autoscaling hoặc failure không?
11. Ai có trách nhiệm phân phối/rotate/revert node-level profiles, và có inventory được kiểm chứng?
12. App có native/JVM libraries, filesystem paths, syscalls, sidecars hoặc init containers đặc thù không?

### 8.2. Các lệnh Kubernetes API chỉ đọc

~~~bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os -L kubernetes.io/arch
kubectl get namespace TEN_NAMESPACE --show-labels
kubectl get namespace TEN_NAMESPACE -o yaml
~~~

Các lệnh kiểm tra cấu hình node metadata/Pod hiện tại nếu được RBAC cấp:

~~~bash
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.operatingSystem}{"\n"}'
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.containerRuntimeVersion}{"\n"}'
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.kernelVersion}{"\n"}'
kubectl get node TEN_NODE \
  -o jsonpath='{.status.nodeInfo.osImage}{"\n"}'
~~~

**Đây là metadata, không trực tiếp xác nhận AppArmor/SELinux đang enforce.** Nếu `kubectl get node` bị RBAC từ chối, ghi `BLOCKED: insufficient read permissions` và nhờ đội platform cung cấp thông tin; không xin `cluster-admin` cho mục đích học.

### 8.3. Kiểm tra field support ở API server

~~~bash
kubectl explain pod.spec.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.containers.securityContext.seccompProfile --api-version=v1
kubectl explain pod.spec.securityContext.appArmorProfile --api-version=v1
kubectl explain pod.spec.containers.securityContext.appArmorProfile --api-version=v1
kubectl explain pod.spec.securityContext.seLinuxOptions --api-version=v1
~~~

Nếu không có `appArmorProfile` trong schema cluster, đừng copy manifest có structured field vào môi trường đó rồi bỏ qua lỗi. Đối chiếu version/docs và chính sách chuyển từ legacy annotations nếu platform hỗ trợ.

### 8.4. Host-level validation thuộc đội platform

Để xác minh LSM enforcement thật, platform team có thể dùng các công cụ trên **node đã được cấp quyền**:

~~~bash
# CHỈ ví dụ commands để đội platform tra cứu trên node Linux được phép
cat /sys/kernel/security/lsm
sudo aa-status
getenforce
sestatus
~~~

Không phải distro nào cũng có mọi lệnh. `/sys/kernel/security/lsm` có thể không đọc được nếu securityfs chưa mount hoặc quyền hạn; kết quả còn cần phân tích kernel config. `getenforce`/`sestatus` chỉ có khi gói công cụ SELinux được cài. **Không chạy các lệnh trên node production khi chưa có quyền**; người học có thể dùng báo cáo capability đã được đội platform công bố.

### 8.5. Preflight cần hai loại bằng chứng

| Bằng chứng | Xác nhận điều gì | Không xác nhận điều gì |
| --- | --- | --- |
| API schema chấp nhận `seccompProfile` | Kubernetes biết field Seccomp | Profile đã được runtime áp đầy đủ |
| Node `operatingSystem: linux` | Workload phù hợp Linux OS | AppArmor/SELinux đã bật |
| Pod `Running` | Container runtime khởi động được | Mọi syscall/path đều đang bị chặn theo ý định |
| `/proc/self/status` có `Seccomp: 2` | Process được quan sát có seccomp filter mode | Filter rule chính xác/nguồn profile, hiệu quả mọi process |
| `/proc/self/attr/current` hiển thị profile/context | Một LSM-related current process label/profile tùy node | Chính sách đầy đủ hoặc enforcement trên toàn cluster |
| AppArmor host `aa-status` | Profile loaded/active trên node ấy | Profile có trên tất cả node pools |
| SELinux `getenforce` | Trạng thái enforcing/permissive/disabled trên node ấy | Nhãn của từng PVC/Pod chính xác |
| Runtime logs/Events | Có lỗi container/profile/mount | Lý do gốc nếu thiếu host audit logs |

**Không rút gọn preflight thành một lệnh “kubectl get pods”**. Phải biết nơi policy được thực thi.

## 9. Lab cơ sở: chạy Pod non-root với Seccomp RuntimeDefault

Bài lab này cố ý **không tạo custom Seccomp/AppArmor policy, không cần privileged/hostPath, không đổi node configuration và không gọi syscall bị cấm**. Người học sẽ tạo một Pod đơn giản với `seccompProfile: RuntimeDefault`, các hardening flags phổ biến và đọc metadata tiến trình bên trong container. Chúng ta cũng sẽ kiểm tra sự khác nhau giữa **manifest**, **runtime behavior** và **kết quả ứng dụng**.

### 9.1. Điều kiện an toàn

- Chỉ thực hiện trên cluster thử nghiệm hoặc namespace riêng được đội platform cho phép.
- Cần Linux nodes hỗ trợ Seccomp RuntimeDefault qua CRI/kubelet.
- Có quyền tạo/đọc/xóa Pod/ConfigMap nếu cần, đọc logs, exec trong **namespace lab**.
- Image `busybox:1.36` hoặc mirror nội bộ tương đương được cho phép.
- Namespace không chứa dữ liệu thật, không có PVC/Secret cần giữ.
- Nếu admission policy nghiêm ngặt hơn manifest, tuân theo policy; không gỡ PSA labels để chạy lab.
- Không chạy công cụ `strace`, `perf`, `unshare`, `mount`, `bpf` hoặc syscall fuzzers để “thử chặn” trên node chung.

Preflight:

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace workload-security-lab
~~~

Nếu namespace `workload-security-lab` đã tồn tại mà không thuộc quyền bạn, **không sử dụng/xóa** nó. Chọn tên namespace riêng, cập nhật cả YAML và lệnh cho nhất quán.

Chỉ tạo namespace khi được phê duyệt:

~~~bash
kubectl create namespace workload-security-lab
kubectl auth can-i create pods -n workload-security-lab
kubectl auth can-i get pods -n workload-security-lab
kubectl auth can-i get pods/log -n workload-security-lab
kubectl auth can-i create pods/exec -n workload-security-lab
kubectl auth can-i delete pods -n workload-security-lab
kubectl get namespace workload-security-lab --show-labels
~~~

**Nếu không có quyền**, ghi `BLOCKED: lab RBAC insufficient`. Không tự cấp ClusterRoleBinding, không đổi namespace Pod Security labels, không tạo privileged debug Pod.

### 9.2. Manifest Pod an toàn để quan sát

Lưu `seccomp-runtime-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: seccomp-runtime-demo
  namespace: workload-security-lab
  labels:
    app: workload-security-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 10
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "POD_STARTED"
          id
          echo "RUNTIME_PROFILE_INSPECTION"
          grep '^Seccomp:' /proc/self/status || true
          grep '^Seccomp_filters:' /proc/self/status || true
          echo "VOLUME_WRITE_TEST"
          printf 'demo-only\n' > /work/result.txt
          cat /work/result.txt
          echo "DONE_OBSERVING"
          sleep 3600
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 16Mi
        limits:
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 16Mi
~~~

Giải thích:

1. `nodeSelector: kubernetes.io/os: linux` tránh schedule sang Windows node; **không tự kiểm chứng Seccomp runtime support**.
2. `seccompProfile: RuntimeDefault` yêu cầu profile mặc định của runtime.
3. `runAsUser: 10001` và `runAsNonRoot: true` chạy non-root.
4. `allowPrivilegeEscalation: false` và drop all capabilities giảm đặc quyền; không đủ thay Seccomp.
5. `readOnlyRootFilesystem: true` ngăn ghi root layer; `/work` có `emptyDir` writable nhỏ để kiểm chứng app vẫn ghi được vào vùng cho phép.
6. `automountServiceAccountToken: false` vì lab không cần gọi kube-apiserver từ bên trong Pod.
7. `/proc/self/status` chỉ được **đọc** để quan sát mode/filter count, không lộ token hoặc nội dung nhạy cảm.
8. Không tạo PVC, không mount hostPath và không có yêu cầu network ingress.
9. `restartPolicy: Never` giữ lỗi container nếu có thay vì restart vô hạn che sự cố, nhưng không phải giới hạn số lần tạo Pod bởi các controller khác (lab không dùng controller).

Nếu image `busybox:1.36` trong môi trường cụ thể không có các tiện ích đã dùng hoặc có admission policy khác, cần thay bằng image lab được duyệt. Không bỏ `allowPrivilegeEscalation` hoặc thêm privileged chỉ để đi qua policy.

### 9.3. Apply và quan sát Pod

~~~bash
kubectl apply -f seccomp-runtime-demo.yaml
kubectl -n workload-security-lab get pod seccomp-runtime-demo -o wide
kubectl -n workload-security-lab describe pod seccomp-runtime-demo
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/seccomp-runtime-demo --timeout=120s
~~~

Đọc logs:

~~~bash
kubectl -n workload-security-lab logs seccomp-runtime-demo -c observer
kubectl -n workload-security-lab get pod seccomp-runtime-demo \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}'
kubectl -n workload-security-lab get pod seccomp-runtime-demo \
  -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}'
~~~

Kỳ vọng:

~~~text
POD_STARTED
uid=10001(...) gid=10001(...)
RUNTIME_PROFILE_INSPECTION
Seccomp:    2
Seccomp_filters: 1 hoặc số khác, nếu kernel cung cấp trường này
VOLUME_WRITE_TEST
demo-only
DONE_OBSERVING
~~~

**Không dùng số filter cụ thể là tiêu chí PASS cứng.** Kernel/runtime có thể stack nhiều filters và process được quan sát bởi `grep` có thể có bối cảnh khác process chính; giá trị phụ thuộc kernel/version. `Seccomp: 2` thường báo process đang ở **filter mode**, nhưng **không xác định nội dung filter, nguồn policy hay bảo đảm mọi child process đều giống nhau**.

Nếu `Seccomp: 0` hoặc trường vắng mặt trong tình huống được kỳ vọng có Seccomp RuntimeDefault, cần điều tra runtime/kernel/Pod status; **không tự khẳng định PASS**. Nếu Pod không start, đọc Events và nhờ đội platform xác minh seccomp support.

### 9.4. Kiểm tra bên trong bằng exec mà không chạy thao tác nguy hiểm

~~~bash
kubectl -n workload-security-lab exec seccomp-runtime-demo -c observer -- \
  sh -c 'id; grep "^Seccomp" /proc/self/status; cat /work/result.txt'
kubectl -n workload-security-lab exec seccomp-runtime-demo -c observer -- \
  sh -c 'grep "^NoNewPrivs:" /proc/self/status || true'
~~~

Khi `NoNewPrivs: 1` xuất hiện, nó giúp quan sát một hardening property của process. **Không phải mọi kernel hiển thị cùng fields**, và nó không thay chứng cứ runtime profile hoặc kiểm tra attack surface thực tế. Lệnh `kubectl exec` tạo một process mới, nên phải hiểu `/proc/self/status` tại thời điểm lệnh chỉ phản ánh **process được chạy bởi exec**.

Kubernetes RBAC cho `pods/exec` là quyền nhạy cảm; chỉ chạy với Pod lab của bạn. Nếu thiếu quyền, bỏ bước này và dùng Pod logs; không cấp RBAC rộng để vượt hạn chế.

### 9.5. Phân biệt lỗi filesystem với profile

Manifest dùng `readOnlyRootFilesystem: true` và một `emptyDir` tại `/work`. Vì vậy:

~~~text
/work/result.txt:
  Tệp được tạo trong volume writable → kỳ vọng ghi thành công.

/tmp/somefile:
  Không có writable mount tương ứng → có thể lỗi Read-only file system
  nếu root filesystem không cho ghi.
~~~

Nếu ứng dụng Java cần `java.io.tmpdir`, container có thể mount `emptyDir` tại `/tmp` với quyền và giới hạn phù hợp; đây là bài toán filesystem mount. **Không vô hiệu hóa Seccomp vì thấy lỗi `Read-only file system`.**

### 9.6. Ma trận kết quả

| Quan sát | Kỳ vọng | Diễn giải |
| --- | --- | --- |
| Pod được API nhận | Có nếu admission policy cho phép | Schema valid; chưa chứng minh runtime |
| Pod Running/Ready | Có nếu runtime hỗ trợ profile và image hoạt động | Container khởi động |
| `spec.securityContext.seccompProfile.type` | `RuntimeDefault` | Desired configuration đúng |
| Process có `Seccomp: 2` | Thường có trên Linux seccomp filter | Có filter mode, không suy ra exact rules |
| `/work/result.txt` | Có nội dung giả `demo-only` | Writable volume hoạt động |
| `readOnlyRootFilesystem` | `true` | Root filesystem không writable theo runtime |
| `allowPrivilegeEscalation` | `false` | Desired container hardening |
| ServiceAccount token | Không tự mount theo Pod config | Giảm credential exposure |
| Host filesystem / node profiles | **Không bị sửa** | Lab không cần quyền node |

**PASS lab:** Pod chạy với cấu hình RuntimeDefault/non-root, thực hiện được phép thử ghi `emptyDir`, metadata tiến trình phù hợp, không sửa node. Nếu cluster thiếu Seccomp support, ghi `BLOCKED: node/runtime Seccomp unavailable` thay vì tắt profile để báo PASS.

## 10. Nhánh AppArmor tùy chọn: chỉ khi platform xác nhận hỗ trợ

Nhánh này **không bắt buộc** và **không áp trên node chưa xác minh có AppArmor**. Mục tiêu là kiểm tra manifest structured `appArmorProfile: RuntimeDefault` và quan sát container, **không tạo profile tùy ý hoặc chỉnh node**.

### 10.1. Preflight AppArmor riêng

- API server hỗ trợ `appArmorProfile` trong Pod securityContext.
- Node Linux trong pool thử nghiệm bật AppArmor LSM.
- Container runtime hỗ trợ `RuntimeDefault` AppArmor.
- Namespace/admission policies cho phép cấu hình này.
- Platform bảo đảm Pod chỉ được schedule trên node phù hợp hoặc node pool hỗ trợ đồng nhất.
- Có người quản lý node available để xem host logs nếu container fail.

Nếu bất kỳ điều kiện nào chưa xác minh: **SKIP: AppArmor capability not confirmed**. Không suy AppArmor được bật chỉ vì có field YAML.

### 10.2. Manifest thử nghiệm AppArmor

Lưu `apparmor-runtime-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: apparmor-runtime-demo
  namespace: workload-security-lab
  labels:
    app: apparmor-runtime-demo
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
    appArmorProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: busybox:1.36
      command:
        - /bin/sh
        - -ec
      args:
        - |
          echo "APPARMOR_PROFILE_INSPECTION"
          if [ -r /proc/self/attr/current ]; then
            cat /proc/self/attr/current
          else
            echo "NO_READABLE_LSM_CONTEXT"
          fi
          sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

AppArmor profile mặc định của runtime có thể khác nhau; `/proc/self/attr/current` thể hiện LSM current process attribute **theo kernel/configuration**, không phải API ổn định cho biết chắc toàn bộ AppArmor rules. Khi AppArmor/LSM khác nhau, nội dung có thể không tương tự ví dụ. Đội platform xác nhận host profile state qua công cụ quản trị thích hợp.

~~~bash
kubectl apply -f apparmor-runtime-demo.yaml
kubectl -n workload-security-lab get pod apparmor-runtime-demo -o wide
kubectl -n workload-security-lab describe pod apparmor-runtime-demo
kubectl -n workload-security-lab logs apparmor-runtime-demo -c observer
~~~

Nếu API server reject `appArmorProfile` hoặc container không khởi động do AppArmor support, ghi rõ **BLOCKED/SKIPPED** và để đội platform điều tra. **Không đổi sang `Unconfined` để coi là đã kiểm thử AppArmor.** Một Pod chạy với Unconfined không minh chứng profile AppArmor có hiệu lực.

### 10.3. Chỉ quan sát profile, không tấn công hệ thống

Không chạy chương trình thử đọc host files, không mount `/etc/shadow` hoặc filesystem node, không tạo `CAP_SYS_ADMIN` để quan sát AppArmor. Mọi thử nghiệm policy denial cụ thể cần **profile/target files giả trên node thử nghiệm được platform quản lý**, kèm audit và rollback riêng. Không ép chạy trên sản phẩm production.

## 11. Nhánh SELinux tùy chọn: phân tích nhãn, không sửa policy

Nhánh này phù hợp khi cluster có node Linux **SELinux Enforcing**, đội platform đã công bố container policy/label management. Để tránh phụ thuộc CSI/volume context không xác minh, bài lab **không yêu cầu tự đặt `seLinuxOptions`**. Chúng ta sẽ đọc labels/process context từ nguồn có sẵn nếu platform cho phép.

### 11.1. Những gì cần biết trước

1. Node SELinux state `Enforcing`/`Permissive`/`Disabled`?
2. Container process default context/type được runtime cấp là gì?
3. Storage volumes có dùng SELinux mount labeling/relabeling không, và driver hỗ trợ gì?
4. Distro/kernel và K8s/CSI versions có bug/limitations nào trong policy chuẩn của tổ chức?
5. Có quy định multi-Pod shared PVC/SELinux categories không?
6. Có kênh quan sát AVC logs bởi đội platform không?

Nếu thiếu các điều kiện, **SKIP: SELinux state/policy unknown**. Không tự chạy `setenforce`, `semanage`, `chcon` hay `restorecon` trên host/PVC.

### 11.2. Quan sát read-only không đặt nhãn tùy tiện

Nếu Pod `seccomp-runtime-demo` của lab đang chạy trên node SELinux phù hợp, có thể thử:

~~~bash
kubectl -n workload-security-lab get pod seccomp-runtime-demo -o wide
kubectl -n workload-security-lab exec seccomp-runtime-demo -c observer -- \
  sh -c 'if [ -r /proc/self/attr/current ]; then cat /proc/self/attr/current; else echo unavailable; fi'
~~~

**Giá trị này có thể đến từ LSM hiện hành khác tùy node**; đừng suy chắc `SELinux` chỉ từ nội dung của file nếu kernel chạy nhiều LSM. Kiểm chứng SELinux state/context qua thông tin node đã được platform cung cấp.

Đội platform có thể quan sát logs trên host theo policy:

~~~bash
# CHỈ ví dụ cho đội quản trị node Linux SELinux, không chạy trong Pod lab
getenforce
sestatus
sudo ausearch -m AVC -ts recent
~~~

Log AVC có thể chứa đường dẫn, nhãn, process names hoặc thông tin nhạy cảm của workload khác. Không sao chép raw audit logs vào nơi công khai; lọc theo thời gian, Pod/node và incident ID.

### 11.3. Không tạo PVC thật chỉ để gây lỗi label

SELinux volume labeling là vấn đề giao nhau giữa **process context**, **filesystem labels** và **CSI/runtime mount behavior**. Không nên tạo data volume/privileged Pod, gán nhãn giả rồi cố tạo AVC trong cluster dùng chung. Nếu phải kiểm thử, storage/platform team chuẩn bị một PVC lab cô lập, policy đã review, dữ liệu giả, snapshot/backup nếu cần và quy trình revert.

**Đầu ra hợp lệ của nhánh SELinux là một bản nhận định về capability/labels** chứ không nhất thiết là Pod có một denial. Mục tiêu học là hiểu vì sao file mode đúng vẫn có thể bị SELinux từ chối, chứ không phải tự làm hỏng data volume để xem lỗi.

## 12. Workload chạy qua nhiều node: compatibility không phải chuyện phụ

Một Deployment với nhiều replicas có thể được scheduler đặt trên nhiều nodes. Khi node pool autoscale, drain, upgrade hoặc gặp failure, Pod mới có thể đi tới node **khác**. Đối với custom security profiles, các node có thể không tương đương.

### 12.1. Ví dụ tình huống profile không đồng nhất

~~~text
Cluster có hai node pools:

Pool A:
  Linux + containerd
  Seccomp RuntimeDefault: đã kiểm chứng
  AppArmor: bật; profile "web-confined-v1" đã load
  SELinux: không dùng theo platform baseline

Pool B:
  Linux + runtime khác
  Seccomp RuntimeDefault: đã kiểm chứng
  AppArmor: không hỗ trợ local profile mong đợi
  SELinux: có Enforcing theo policy riêng

Pod:
  appArmorProfile: Localhost
  localhostProfile: web-confined-v1

Scheduler đặt Pod vào Pool B
  → có thể fail container startup vì profile không có.
~~~

**Scheduler không tự hiểu từng profile đã load trên node** chỉ từ `appArmorProfile.localhostProfile` hoặc `seccompProfile.localhostProfile`. Không trông đợi Kubernetes tự chọn node có đúng profile nếu không có scheduling constraints/platform integration tương ứng.

### 12.2. Phân phối profile như một node capability có version

Đội platform nên quản lý:

- Node image/AMI/container host OS và kernel version.
- CRI/runtime version, Seccomp default profile version.
- AppArmor local profile names/hash/loaded state.
- Seccomp Localhost file paths/hash và quyền đọc của kubelet/runtime.
- SELinux policy modules, enforcing state, context ranges và CSI support.
- Node labels/taints/tolerations hoặc dedicated pools phản ánh capability **đã xác minh**, không do app tự ghi tùy ý.
- DaemonSet hoặc node configuration automation cho việc phân phối profile, nếu tổ chức cho phép, với quyền hẹp và update plan.
- Kiểm tra upgrade và rollback khi có kernel/CRI/Kubernetes/CSI version mới.

**Không khuyến nghị DaemonSet privileged tự copy profile vào hostPath trong bài học**; việc đó cần threat model và pipeline deployment riêng của platform.

### 12.3. Node labels chỉ hữu ích khi đáng tin

Nếu platform đã đánh nhãn một node pool:

~~~yaml
# Giá trị nhãn hoàn toàn minh họa; phải do platform quản lý
spec:
  nodeSelector:
    kubernetes.io/os: linux
    security.example.invalid/apparmor-web-v1: "ready"
~~~

điều kiện này có thể giúp scheduler tránh node không hỗ trợ. Tuy nhiên tên nhãn ở đây **chỉ là ví dụ**, không tồn tại sẵn trong Kubernetes. Trước khi dùng, phải bảo đảm:

1. Label được cấp bởi **automation đáng tin** sau khi kiểm tra profile.
2. Node không thể giả mạo readiness theo cách vượt chính sách tổ chức.
3. Mọi node trong pool đều có cùng profile thực.
4. Khi profile hỏng/đổi, label được cập nhật theo runbook.
5. Pod có phương án khi node pool mất capacity.

**Node selector là điều kiện placement, không trực tiếp enforce syscall/LSM policy**.

### 12.4. Cần xem init containers, sidecars và ephemeral containers

Một Pod có:

~~~text
init container  → tạo cấu hình, chạy migration
app container   → phục vụ HTTP/JVM
sidecar         → thu log/proxy
ephemeral debug container → quan sát khi được cấp quyền
~~~

Mỗi container có thể khác image, capabilities và nhu cầu syscalls/filesystem. Nếu Pod-level Seccomp/AppArmor profile áp chung, **init container hoặc sidecar có thể thất bại dù app container chính hoạt động**. Nếu từng container override, profile có thể bị nới lỏng ở một container nhạy cảm.

Đặc biệt, ephemeral debug containers không phải lối tắt để bỏ Pod Security/LSM. Debugger thường cần các quyền như `pods/ephemeralcontainers` và có thể bị admission policy chi phối; không dùng đặc quyền tăng vọt để tránh profile denial.

### 12.5. Profile tùy chỉnh có thể làm workload không Ready

Một ứng dụng Java có thể khởi động bình thường với runtime default nhưng bị từ chối khi thêm `Localhost`:

- JVM cần `mmap`, `mprotect`, `futex`, timer/clone/thread primitives hoặc các syscalls khác mà allowlist quên.
- DNS client/TLS library cần file/socket operations không được AppArmor cho phép.
- Init container cần thực thi binary ở path bị profile cấm.
- SELinux context của volume không phù hợp với process type.
- CI/CD thay image có thêm native library hoặc code path mới.

Phần “hardening thành công” phải kiểm tra **application readiness, business smoke tests, latency/throughput, logs và security policy enforcement**, không chỉ `kubectl apply` return exit code 0.

## 13. Đưa profile tùy chỉnh vào production theo vòng thử nghiệm

Khi đội platform muốn tiến từ `RuntimeDefault` sang một Seccomp/AppArmor Localhost profile hoặc chỉnh SELinux policy, cần **quy trình kiểm soát thay đổi**, không sao chép ngay manifests vào namespace production.

### 13.1. Pha 0 — Thống kê nền tảng

Ghi:

~~~text
Kubernetes version:
CRI/runtime:
Linux kernel + distribution:
Seccomp supported: yes/no/unknown
AppArmor enabled + profiles: yes/no/unknown
SELinux: enforcing/permissive/disabled/unknown
PSA/PSS:
Node pools capable:
Workload owner:
Application language/native dependencies:
Storage + CSI driver:
Rollback owner:
~~~

Không được điền “yes” bằng suy đoán. Với cluster managed, hỏi nhà cung cấp hoặc đội platform nếu node shell không được cấp.

### 13.2. Pha 1 — Baseline `RuntimeDefault`

1. Chọn một workload canary **stateless, dữ liệu giả/có thể mất**, có readiness và rollback.
2. Sử dụng `seccompProfile: RuntimeDefault` trên Linux.
3. Kết hợp runAsNonRoot, drop caps, allowPrivilegeEscalation false, root filesystem read-only nếu app tương thích.
4. Quan sát memory, CPU, exceptions, process exit code, service availability và security/audit logs.
5. Kiểm tra deploy/rollout/eviction/Pod recreation trên các node đủ điều kiện.

Đây là mức baseline mạnh hơn để bắt đầu so với `Unconfined`, nhưng phải xác minh bằng tests.

### 13.3. Pha 2 — Quan sát hành vi thực và threat model

Tập hợp:

- Hành vi syscalls của Java/native libraries theo workload scenarios.
- Filesystem paths và mount points cần read/write/execute.
- Capabilities thực sự dùng.
- AppArmor policy audit (nếu dùng complain trên test node theo quản trị).
- SELinux AVC logs và label/volume behavior.
- Dependency versions, startup/shutdown paths và các tác vụ batch hiếm khi chạy.

**Không thu logs bằng cách vô hiệu hóa Seccomp/SELinux trên production nodes**. Nếu phải chạy công cụ trace/profiling có quyền cao, dùng môi trường riêng và làm theo security review.

### 13.4. Pha 3 — Tạo profile có version, phạm vi hẹp

Một profile thay đổi cần được lưu thành artifact được quản lý:

~~~text
app: payments-api
platform: linux / approved node pool
profile: payments-seccomp-v3.json
profile hash: SHA256 được inventory theo pipeline
Kubernetes and CRI compatibility: đã test
App image digest: sha256:... (minh họa)
owner: platform security + app team
change ticket: ...
rollback profile: previous approved
~~~

Đừng đặt tên chung `profile.json` mà không có version/ownership. Với AppArmor, tên profile load cũng cần mapping với version; với SELinux, policy module/context mapping cũng cần được quản lý.

### 13.5. Pha 4 — Phân phối trước, schedule sau

~~~mermaid
flowchart TD
    A["Approve node-level profile artifact"] --> B["Deploy vào test node pool"]
    B --> C["Xác minh profile loaded / policy enforcing"]
    C --> D["Gắn capability label đáng tin<br/>nếu platform dùng label"]
    D --> E["Canary Pod chạy với profile mới"]
    E --> F{"Readiness, smoke test, audit OK?"}
    F -->|Không| R["Rollback Pod manifest/profile<br/>theo runbook"]
    F -->|Có| G["Gradual rollout theo node pool<br/>và ứng dụng"]
    G --> H["Monitoring + review"]
~~~

Với custom profile, **không làm ngược** (apply Pod Localhost trước rồi mới copy file node), vì Pod có thể bị schedule vào node chưa sẵn sàng.

### 13.6. Pha 5 — Canary và rollback có kiểm soát

Theo dõi:

- Replica Ready, request success/error rates và latency.
- `CreateContainerConfigError`, `CreateContainerError`, `CrashLoopBackOff`.
- Kubernetes Pod Events và runtime errors.
- Seccomp-related denied syscalls, AppArmor denials, SELinux AVC theo logs sẵn có.
- OOMKilled/CPU throttling/disk pressure (không nhất thiết do LSM).
- Node placement và profile version.

Nếu canary gặp lỗi:

1. Dừng rollout, **không force xóa profile toàn node**.
2. Xác định denied operation/profile/node có liên quan thật không.
3. Nếu có sẵn previous approved profile, rollback **workload canary hoặc node profile** theo quy trình.
4. Kiểm chứng data safety, phiên bản image và Pod readiness.
5. Ghi lại đường hành vi hợp lệ bị chặn để cập nhật policy sau review.

**Rollback không đồng nghĩa đổi tất cả Pod sang `Unconfined`**. Nếu không có baseline an toàn, dừng phát hành và xử lý ở staging.

## 14. Khi ứng dụng bị từ chối: phân loại lỗi trước khi sửa

Lỗi có thể xảy ra ở nhiều bước:

~~~mermaid
flowchart TD
    START["Pod hoặc ứng dụng lỗi"] --> STAGE{"Lỗi ở giai đoạn nào?"}
    STAGE -->|API admission| A["PSA/PSS, validation,<br/>unknown fields, RBAC"]
    STAGE -->|Container create/start| B["CRI, node capability,<br/>Localhost profile missing, SELinux context"]
    STAGE -->|Process running| C["Syscall denied, file labels,<br/>AppArmor rules, Unix DAC"]
    STAGE -->|HTTP service| D["NetworkPolicy, readiness,<br/>app auth, TLS, service"]
    C --> ERR{"Dấu hiệu gì?"}
    ERR -->|EPERM / SIGSYS| S["Seccomp? capabilities? LSM?<br/>đối chiếu audit/node logs"]
    ERR -->|AVC denial| SE["SELinux policy / label / volume"]
    ERR -->|AppArmor denied| AA["AppArmor loaded profile / rule"]
    ERR -->|Read-only filesystem| RO["Mount flags / writable volume"]
    ERR -->|Permission denied| PERM["UID/GID/DAC + LSM + path context"]
~~~

### 14.1. Lệnh đọc trạng thái Kubernetes

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER --previous
~~~

Không phải lúc nào `logs --previous` cũng có nội dung; nó chỉ hữu ích khi có instance container trước còn log được giữ. Nếu container **chưa từng khởi động**, application logs có thể rỗng; kiểm tra Events và runtime logs phía platform.

### 14.2. Phân biệt API rejection với runtime denial

| Thời điểm | Dấu hiệu | Có khả năng |
| --- | --- | --- |
| `kubectl apply` bị từ chối | `Forbidden`, violated PodSecurity Restricted, unknown/invalid field | Admission/RBAC/API schema |
| Pod được tạo nhưng container `Waiting` | `CreateContainerConfigError` / `CreateContainerError`, profile unavailable | Node/CRI/AppArmor/Seccomp/SELinux config |
| Pod `Running` rồi process exit | Exit code, app error, `CrashLoopBackOff` nếu restart | Syscall/file denial hoặc bug ứng dụng |
| App chạy nhưng file access fail | `Permission denied` hoặc AVC | DAC, AppArmor, SELinux, mount |
| App chạy nhưng không gọi được service | Connection refused/timeout/HTTP 401 | NetworkPolicy, Service, TLS, app AuthN; không tự suy LSM |

Không sửa API admission error bằng cách thay SELinux labels; không sửa syscall denial bằng RoleBinding Kubernetes.

### 14.3. Triệu chứng Seccomp

Một số patterns:

~~~text
Ứng dụng:
  Operation not permitted
  syscall trả EPERM
  Bad system call / SIGSYS

Pod:
  Process exited, có thể restart

Node:
  Audit/seccomp records nếu pipeline logging có cấu hình
~~~

**`EPERM` cực kỳ đa nghĩa**, có thể do capability, UID, LSM, namespace hoặc runtime. Để kết luận Seccomp:

1. Biết Pod/container đang dùng profile nào.
2. Biết syscall hoặc hành động nào thất bại, nếu xác định được.
3. Đối chiếu log/audit của node khi được phép.
4. Kiểm tra sự kiện bắt đầu sau change profile/CRI/kernel image.
5. Thử lại workload canary với **previous approved profile** theo rollback runbook, không thử mã khai thác hoặc disable toàn cluster.

Không dựa vào việc JVM báo `IOException: Permission denied` để kết luận Seccomp chặn `openat` mà không có thêm bằng chứng.

### 14.4. Triệu chứng AppArmor

AppArmor denial có thể được ghi ở host audit/kernel logs tùy distro. Log minh họa:

~~~text
apparmor="DENIED" operation="open" profile="web-confined-v1"
name="/work/cache.db" requested_mask="w" denied_mask="w"
~~~

Đây là **chuỗi ví dụ cấu trúc**, không phải output thật của lab. Khi thấy:

- Xác nhận profile thực đang gắn với process.
- Kiểm tra file path trong mount namespace và path rule tương ứng.
- Kiểm tra profile đã load đúng version trên node.
- Kiểm tra app có thay đường ghi khi image update không.
- Kiểm tra Unix DAC/volume mount permissions và readOnlyRootFilesystem.

**Không tự đổi complain/unconfined trên production nodes**; app owner và platform policy owner cần thống nhất sửa rule tối thiểu.

### 14.5. Triệu chứng SELinux

SELinux thường để lại AVC records khi policy deny. Log minh họa:

~~~text
type=AVC ... denied { write } ...
scontext=system_u:system_r:container_t:s0:c123,c456
tcontext=system_u:object_r:some_file_t:s0
tclass=file
~~~

Đội platform cần xác định:

- Process context và file/mount target context.
- Node SELinux state có Enforcing không.
- Policy module và container-selinux version.
- Volume mount/relabel behavior của CSI/runtime.
- Pod securityContext `seLinuxOptions` có bị override sai không.
- Đây là legitimate access cần policy cho phép hay behavior không nên cho phép.

**Không sửa bằng `chmod 777`, `chcon -R` toàn bộ PV hoặc `setenforce 0` theo phản xạ.** Cần hiểu labels, storage sharing và blast radius.

### 14.6. Lỗi cần phân biệt khỏi cả ba cơ chế

| Triệu chứng | Có thể là gì ngoài Seccomp/AppArmor/SELinux? |
| --- | --- |
| `OOMKilled` | Container memory limit, JVM heap/native/tmpfs, node pressure |
| `Insufficient memory/cpu` | Scheduler requests, node capacity, HPA/VPA, Quota |
| `ImagePullBackOff` | Registry credentials/network/image policy |
| `CreateContainerConfigError` | Secret/ConfigMap mount, env var, invalid securityContext |
| `Read-only file system` | Root filesystem/mount read-only, thiếu emptyDir |
| `Forbidden: cannot get pods` | Kubernetes RBAC cho ServiceAccount/operator |
| HTTP 401/403 | Xác thực/phân quyền ứng dụng/Gateway |
| Service timeout | NetworkPolicy/CNI/DNS/Service endpoints/readiness |
| PVC mount error | CSI StorageClass/PV/PVC/topology/fsgroup/SELinux labeling |
| `Permission denied` | Unix UID/GID/mode/ACL, container filesystem, LSM hoặc capabilities |

Một hồ sơ điều tra tốt phải **chỉ rõ loại lỗi và lớp nào trả lỗi**, không coi mọi “permission denied” là lý do tắt security profile.

## 15. Ma trận kiểm chứng nhiều lớp

| Bước | Lệnh/bằng chứng | Kết luận hợp lệ |
| --- | --- | --- |
| Context đúng? | `kubectl config current-context` | Đang nói với cluster nào |
| Pod hợp schema/admission? | `kubectl apply --dry-run=server -f manifest.yaml` khi được phép | API server có thể chấp nhận manifest; chưa xác nhận runtime |
| Pod chạy Linux? | `spec.nodeSelector` và `status.nodeName`, Node OS metadata | Workload đặt lên node Linux |
| Seccomp desired? | `spec.securityContext.seccompProfile` | Khai báo profile gì |
| Seccomp runtime? | `/proc/self/status` và node runtime audit khi có | Một process có filter mode; cần thêm chứng cứ exact profile |
| AppArmor desired? | `appArmorProfile` field hoặc legacy annotation đúng version | Khai profile gì |
| AppArmor loaded/enforced? | Node inventory/`aa-status` và denial logs | Tình trạng node/profile cụ thể |
| SELinux state? | Node `getenforce`/`sestatus` | Enforcing/Permissive/Disabled trên node |
| SELinux access? | AVC logs, process/file labels, CSI mount behavior | Policy có liên quan và vì sao bị deny |
| File Unix DAC? | `id`, file owner/mode, mount read-only | UID/GID/permission layer |
| Kubernetes API access? | `kubectl auth can-i` | Kubernetes RBAC/AuthZ, không phải LSM |
| HTTP app access? | App token/session, Gateway, logs | Business authentication/authorization |
| App healthy? | Readiness, smoke tests, latency/errors | Workload hoạt động sau hardening |

**`--dry-run=server` không có nghĩa “profile file đã tồn tại trên node”**. Nó chỉ thử phía API server và admission, không bắt CRI tạo container với profile.

## 16. Ví dụ thực tế: harden Deployment Java mà không phá ứng dụng

Giả sử nhóm phát triển có một Spring Boot API chạy với Java 21, lắng nghe trên cổng 8080, cần ghi file tạm và trả HTTP health checks. Workload **không cần gọi kube-apiserver trực tiếp**.

### 16.1. Mẫu Pod template có baseline Seccomp

~~~yaml
# CHỈ trích đoạn Deployment.spec.template, không phải manifest độc lập
metadata:
  labels:
    app: orders-api
spec:
  automountServiceAccountToken: false
  terminationGracePeriodSeconds: 30
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example.invalid/company/orders-api:v1
      env:
        - name: JAVA_TOOL_OPTIONS
          value: "-Djava.io.tmpdir=/work/tmp"
      ports:
        - name: http
          containerPort: 8080
      readinessProbe:
        httpGet:
          path: /health
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
      resources:
        requests:
          cpu: 100m
          memory: 256Mi
          ephemeral-storage: 128Mi
        limits:
          memory: 512Mi
          ephemeral-storage: 512Mi
      volumeMounts:
        - name: work
          mountPath: /work
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 256Mi
~~~

**Không áp đoạn này trực tiếp:**

- Image `example.invalid` là placeholder; phải dùng image được build/tag/pin digest và kiểm tra bảo mật.
- Thư mục `/work/tmp` cần được tạo với owner/permissions phù hợp (qua entrypoint/init container có mount chung, hoặc ứng dụng tự tạo).
- Container cần app login/DB credentials phải dùng Secret manager/Secret được bảo vệ; không nhét token vào image.
- Không nhất thiết mọi ứng dụng hỗ trợ root read-only; Java/native libraries có thể cần path writable khác.
- CPU/memory/ephemeral-storage requests/limits là ví dụ, phải đo workload thật và cân đối HPA/VPA/node capacity.
- `RuntimeDefault` cần đã test trên đúng CRI/kernel của node pools.
- Mẫu không khai AppArmor/SELinux tùy tiện; đội platform sẽ bổ sung theo node capability và policy của tổ chức.

### 16.2. Phương pháp phân tích syscall theo workload

Các code paths có thể cần hành vi khác nhau:

| Giai đoạn Java app | Hành vi hệ điều hành có thể gặp | Điều cần test khi đổi Seccomp |
| --- | --- | --- |
| JVM startup/JIT | Memory map/protection, thread scheduling, shared libraries | App có start được, JIT/GC hoạt động không |
| DNS/TLS connections | Sockets, DNS config reads, entropy, TLS libraries | Resolve/reconnect/handshake thành công |
| HTTP serving | Accept, read/write, timers, epoll | Request latency, connection draining |
| File upload/report | Temporary files, rename, fsync, file permission | Workspace writable và cleanup |
| Batch jobs | Fork/exec subprocess, filesystem scanning | Các đường chạy hiếm có bị chặn không |
| Shutdown | SIGTERM handler, flush logs, close sockets, detach | Không mất state hoặc timeout |
| Native JNI/JNA libraries | Syscalls/libc behavior phụ thuộc implementation | Regression test trên image digest thực |

**Không tạo một syscall allowlist chỉ từ lúc JVM idle**. Phải thử tải đại diện, scaling, startup/shutdown, deployment rollout và các nghiệp vụ hiếm khi chạy.

### 16.3. AppArmor path policy cho Java: rủi ro mount che đường dẫn

Giả sử app image chứa `/app/config/default.yaml`, nhưng Pod mount ConfigMap vào `/app/config`. AppArmor profile có thể cần cho phép đọc những đường dẫn thực **trong mount namespace của container**; đồng thời các quyền read-only mount, ConfigMap projection và Unix mode vẫn có tác dụng.

Nếu đổi mountPath từ `/work` sang `/var/app/cache`, profile Localhost cũ có thể chặn dù app không có bug. Vì vậy **profile version nên gắn với image và Pod template version**.

### 16.4. SELinux với database/PVC: không chỉ là file permission

Một Pod Java ghi vào PVC có thể bị từ chối do context mismatch. Các câu hỏi quan trọng:

- PVC được provision từ StorageClass/CSI driver nào?
- SELinux file labeling/mount option nào được hỗ trợ?
- Pod process context/`seLinuxOptions` thực là gì?
- PVC đang được một Pod khác mount với category/context khác không?
- Trước đó volume đã được migration/restore từ cluster khác chưa?
- Pod có file writer cũ còn chạy không?
- Kubelet/CRI/CSI có báo lỗi relabel/mount không?

**Không tự relabel toàn bộ database volume**. Sai context/ownership trên PV thật có thể làm ứng dụng khác không truy cập được data. Hãy phối hợp storage, platform security và application owner; giữ backup/restore plan nếu dữ liệu quan trọng.

### 16.5. Đánh giá thay đổi trước và sau

| Trước hardening | Sau hardening | Kết luận |
| --- | --- | --- |
| Request latency p95/p99 | Số liệu mới | Không tăng ngoài SLO |
| JVM restarts/OOMKilled | Số liệu mới | Không phát sinh lỗi mới |
| Container readiness | Đạt Ready/độ trễ | Ổn định |
| CPU/memory usage | Số liệu mới | Không bị throttling/pressure bất ngờ |
| File write/temp workflow | Smoke test | Writable paths đúng |
| Pod runtime profile | Manifest + node evidence | Seccomp/LSM thực thi theo kỳ vọng |
| Host audit/seccomp/LSM denials | Logs có phạm vi | Không có legitimate action bị chặn |
| HPA/VPA/Deployment rollout | Events/availability | Không ảnh hưởng không mong muốn |

Một deployment chạy được không đủ: **app phải đáp ứng nghiệp vụ và chính sách bảo mật với evidence**.

## 17. Các anti-pattern cần tránh

### 17.1. “Cứ đặt Unconfined để hết lỗi”

~~~yaml
# KHÔNG khuyến nghị cho production khi yêu cầu hardening
securityContext:
  seccompProfile:
    type: Unconfined
  appArmorProfile:
    type: Unconfined
~~~

Điều này có thể bỏ bớt confinement và thường mâu thuẫn Pod Security Restricted. Chỉ có thể dùng trong môi trường debug được phê duyệt cho một mục tiêu cụ thể, có cách ly và rollback; **không là lời khuyên xử lý lỗi mặc định**.

### 17.2. “Profile Localhost trong Pod thì node tự tải file”

Không. Seccomp Localhost cần **file JSON được phân phối dưới kubelet seccomp root**; AppArmor Localhost cần **profile đã được load vào kernel bằng tên đúng**. Kubernetes Pod spec không tự copy/mount/load cả hai. Node pool compatibility phải được quản lý.

### 17.3. “SELinux label là thứ sửa tùy ý”

Không. `type`, `level` và MCS categories phụ thuộc policy, storage và isolation. Dán context của Pod A lên PVC Pod B có thể phá isolation hoặc làm B mất quyền. `chcon`/`restorecon` không phải thuốc chữa chung cho mọi lỗi.

### 17.4. “Chạy privileged để xem profile”

Privileged debug Pod/hostPath có thể mở quyền vào node và làm giảm hàng rào bảo vệ. Nếu người học chỉ cần biết `Seccomp: 2`, dùng Pod lab non-root đọc `/proc/self/status`. Thông tin host-level nên do đội platform cung cấp, không tự leo thang quyền.

### 17.5. “Tắt SELinux để hết Permission denied”

Không: `Permission denied` có thể do Unix mode, read-only mount, AppArmor, Seccomp, SELinux hoặc app logic. `setenforce 0` làm suy yếu toàn node và che nguyên nhân. Thu thập AVC/process/file contexts đúng phạm vi trước khi sửa policy.

### 17.6. “Pod Security Restricted chứng minh runtime bảo mật hoàn toàn”

PSA kiểm tra **Pod specs** theo standards và version. Nó không verify profile đã load trên mọi node, không kiểm tra SLO ứng dụng, không chống mọi kernel exploit và không tự giải quyết Kubernetes RBAC, image vulnerabilities hoặc dữ liệu Secret.

### 17.7. “AppArmor và SELinux giống nhau, chỉ cần copy field”

AppArmor Kubernetes dùng `appArmorProfile.type/localhostProfile` khi hỗ trợ; SELinux dùng `seLinuxOptions.user/role/type/level`. Một bên profile-oriented, một bên label/context-oriented. Không có field `seLinuxOptions.type: RuntimeDefault` tương tự.

### 17.8. “Bật RuntimeDefault thì mọi node có chính xác cùng filter”

RuntimeDefault do runtime/platform định nghĩa; việc nâng CRI/runtime version hoặc node image có thể thay behavior. Đội platform cần pin/kiểm chứng trên node pools và review workloads có native dependencies.

### 17.9. “Một deny là thành công của security policy”

Nếu deny chặn legitimate startup, migration, readiness hoặc transaction, đó có thể là sự cố availability/data integrity. Phải bảo đảm policy vừa giảm attack surface vừa cho ứng dụng hoạt động theo yêu cầu. Đừng gây denial trên production chỉ để chứng minh profile “có tác dụng”.

### 17.10. “Giảm Linux capabilities là thay Seccomp”

Capabilities check và syscall filter kiểm soát hai lớp khác nhau. Một syscall cho phép bởi seccomp vẫn có thể cần capability; ngược lại, một process có UID non-root vẫn có thể thử syscall được seccomp lọc. Kết hợp các cơ chế khi phù hợp.

### 17.11. “NetworkPolicy thay LSM”

NetworkPolicy chủ yếu kiểm soát kết nối giữa các endpoints/ports theo CNI. Nó không tự cấm app đọc `/etc/config`, gọi syscall nhạy cảm hoặc truy cập PVC có label sai. Tương tự AppArmor/SELinux không tự bảo vệ business HTTP endpoints bằng JWT scopes.

### 17.12. “Read-only root filesystem nghĩa không cần volume”

Ứng dụng vẫn có thể cần temp/cache/workdir. Hãy cấp `emptyDir` hoặc volume phù hợp tại đúng path, với sizeLimit, UID/fsGroup và policy AppArmor/SELinux tương thích. Không mở writable toàn root chỉ vì một directory.

### 17.13. “Nếu Pod đang Running thì policy luôn đúng”

Pod Running chỉ chứng minh runtime tạo tiến trình thành công. Profile có thể ở complain/permissive/unconfined, image path khác dự kiến, hoặc app chưa chạy code path bị policy chặn. Cần quan sát **enforcement state, live context, audit và regression tests**.

### 17.14. “Một profile đủ cho app container thì init/sidecar cũng ổn”

Init container có thể chạy migrations, sidecar có thể đọc logs/mounts khác. Pod-level policy áp cho nhiều container nên profile quá chặt có thể làm workload không Ready. Cần kiểm tra cả container-specific overrides và quyền hạn riêng.

### 17.15. “Sao chép một profile Seccomp ví dụ là đủ cho production”

Profile minh họa tối giản có thể thiếu hàng chục syscalls cần thiết; một số profiles cũ không hợp kernel/libc mới. Không copy nguyên từ bài, blog hoặc image khác mà thiếu test trên phiên bản runtime thực của workload.

## 18. Bài tập tự đánh giá

1. Seccomp giới hạn yếu tố nào của process Linux, và vì sao nó không thay quyền file?
2. AppArmor là gì và vì sao AppArmor thường được mô tả là profile/path-based?
3. SELinux là gì; phân biệt process domain và file label/type.
4. File có UID/mode cho phép ghi nhưng ứng dụng vẫn gặp AVC denial. Giải thích.
5. Một syscall bị chặn bằng Seccomp có thể có những biểu hiện lỗi nào?
6. `EPERM` có luôn chứng minh Seccomp là nguyên nhân không?
7. Trong `seccompProfile`, `RuntimeDefault`, `Localhost` và `Unconfined` khác nhau thế nào?
8. Giá trị `seccompProfile.localhostProfile` là gì và file profile nằm ở đâu?
9. `appArmorProfile.localhostProfile` giống hay khác đường dẫn Seccomp Localhost?
10. Vì sao appArmor Localhost Pod có thể lỗi khi scheduler chọn node mới?
11. Điều gì xảy ra nếu Kubernetes Pod API hỗ trợ AppArmor structured field nhưng node không có AppArmor LSM?
12. AppArmor enforce và complain khác nhau như thế nào?
13. SELinux enforcing, permissive, disabled là thuộc tính của đâu?
14. `seLinuxOptions.type` có phải Kubernetes RBAC Role hay Unix UID không?
15. Vai trò của SELinux MCS labels đối với cô lập containers/volumes là gì?
16. `fsGroup` có thay SELinux label/policy không?
17. Vì sao `chmod 777` không sửa được SELinux AVC denial?
18. Với cluster mixed Linux/Windows, tại sao nodeSelector OS quan trọng?
19. NodeSelector Linux có đủ chứng minh AppArmor loaded và SELinux enforcing không?
20. Pod-level Seccomp RuntimeDefault nhưng một container override Unconfined. Container đó còn confinement RuntimeDefault không?
21. Pod Security Restricted có đồng nghĩa mọi node có đúng profile Localhost không?
22. SeccompDefault ở kubelet khác gì Pod spec explicit RuntimeDefault?
23. Vì sao cần kiểm tra CRI/runtime version khi dùng RuntimeDefault profile?
24. Một Pod có `readOnlyRootFilesystem: true` nhưng phải ghi tệp tạm. Giải pháp phù hợp là gì?
25. App có `allowPrivilegeEscalation: false` và drop all capabilities; Seccomp còn hữu ích không?
26. Để đưa custom Seccomp Localhost vào cluster, phải làm gì **trước** khi deploy Pod?
27. Pod với AppArmor Localhost chạy được trên node A nhưng fail node B. Hãy đề xuất phương án vận hành.
28. Vì sao không nên dùng privileged DaemonSet không review để phân phối custom profiles?
29. JVM mới cần một syscall mà Seccomp Localhost profile cũ từ chối. Cần xử lý thế nào?
30. SELinux AVC xuất hiện sau migrate PVC. Nên kiểm tra những yếu tố nào?
31. App lỗi `Read-only file system` ở `/tmp`. Vì sao không nên vô hiệu hóa Seccomp để sửa?
32. Pod không được API server chấp nhận vì PSA Restricted. Lỗi này do node AppArmor profile hay admission?
33. App có HTTP 403 nhưng Pod Seccomp RuntimeDefault. Có thể kết luận Syscall filter gây HTTP 403 không?
34. Vì sao cần kiểm tra init containers và sidecars khi áp Pod-level profile?
35. `Seccomp: 2` trong `/proc/self/status` chứng minh điều gì và chưa chứng minh điều gì?
36. Một Seccomp allowlist chỉ có read/write/exit có an toàn để áp cho JVM không?
37. AppArmor profile deny ghi cache vào `/work`, nhưng volume writable và UID cho phép. Phải sửa lớp nào?
38. Có nên tự chuyển SELinux Enforcing thành Permissive trên production node để debug không?
39. Những thành phần nào phải phối hợp khi SELinux labels xung đột trên CSI PVC?
40. Kể ít nhất tám tiêu chí để xác nhận một hardening rollout thành công.

### Gợi ý đáp án

- **Câu 1:** Seccomp lọc Linux syscalls; không thay Unix DAC/LSM/app AuthZ.
- **Câu 2:** AppArmor LSM áp profile, thường dùng path-based file permissions cùng các rules khác.
- **Câu 3:** SELinux MAC dựa process/object contexts/types/levels và policy rules.
- **Câu 4:** DAC allow nhưng SELinux MAC deny vì context/type không được policy cho phép.
- **Câu 5:** Có thể `EPERM`, `SIGSYS`, process exit hoặc action-specific result tùy filter.
- **Câu 6:** không; capabilities, UID, DAC, LSM hoặc namespace cũng có thể gây lỗi.
- **Câu 7:** RuntimeDefault của CRI; Localhost dùng profile node đã quản lý; Unconfined không áp Seccomp.
- **Câu 8:** path tương đối tới file Seccomp JSON dưới kubelet seccomp profiles root trên node.
- **Câu 9:** khác; AppArmor dùng tên profile đã load, không phải path JSON dưới kubelet.
- **Câu 10:** node mới không có profile được load/không hỗ trợ AppArmor; runtime create có thể fail.
- **Câu 11:** API acceptance không bảo đảm runtime; container có thể không start/không áp như mong muốn theo implementation.
- **Câu 12:** enforce chặn theo rules; complain dùng để ghi nhận behavior phục vụ chỉnh policy trong hoàn cảnh phù hợp.
- **Câu 13:** trạng thái SELinux enforcement phía node/kernel, không phải field `seLinuxOptions`.
- **Câu 14:** không; SELinux type/role/user khác Kubernetes RBAC/Unix UID.
- **Câu 15:** có thể giúp cô lập process/volume theo categories khi policy/runtime phù hợp.
- **Câu 16:** không; fsGroup chỉnh nhóm Unix cho volume được hỗ trợ, SELinux kiểm tra MAC labels/policy riêng.
- **Câu 17:** chmod thay DAC, không vượt SELinux type enforcement.
- **Câu 18:** các cơ chế trong bài là Linux-specific, không áp như vậy lên Windows containers.
- **Câu 19:** không; phải có node capability inventory/enforcement evidence.
- **Câu 20:** không; container-level override thay Pod-level cho container đó khi API/PSA cho phép.
- **Câu 21:** không; PSS/PSA kiểm tra spec, còn loaded profiles thuộc node runtime.
- **Câu 22:** kubelet default cho trường không được khai; explicit RuntimeDefault là desired Pod configuration.
- **Câu 23:** default filter do runtime/version quyết định, upgrade có thể thay behavior/syscalls allowed.
- **Câu 24:** writable emptyDir hẹp tại path cần với sizeLimit/quyền và profile phù hợp.
- **Câu 25:** có; giảm syscall attack surface độc lập với UID/capabilities.
- **Câu 26:** xây/test JSON profile, phân phối đúng kubelet root tới node pools, version/hash/rollback, xác minh.
- **Câu 27:** phân phối/load profile đồng nhất, node capability inventory/labels/scheduling, canary/rollback.
- **Câu 28:** privileged/hostPath làm tăng blast radius node và cần security review/node automation chính thức.
- **Câu 29:** dừng rollout, xác minh denied syscall và nhu cầu thật, sửa profile tối thiểu qua review, test và rollback.
- **Câu 30:** process/file contexts, type/level, CSI mount/relabel support, PVC access modes, policy/container-selinux version, writer khác.
- **Câu 31:** path thiếu writable mount hoặc root read-only; thêm temp volume phù hợp, không suy Seccomp.
- **Câu 32:** API admission/PSA; chưa tới runtime.
- **Câu 33:** không; HTTP 403 thường là app/gateway authorization, cần logs để biết lớp trả lỗi.
- **Câu 34:** khác syscalls, mounts, startup tasks và container securityContext overrides.
- **Câu 35:** một process có Seccomp filter mode; không chứng minh exact rules/profile hay mọi process/node.
- **Câu 36:** không; JVM/libc/network/thread/GC cần nhiều syscalls khác.
- **Câu 37:** AppArmor profile/path rules của app theo review; không phải chmod hoặc tắt SELinux tùy tiện.
- **Câu 38:** không; ảnh hưởng toàn node và che root cause, nhờ platform team điều tra AVC.
- **Câu 39:** storage/CSI owner, node/platform security và application owner, với backup/rollback.
- **Câu 40:** cluster/node capability, đúng API schema, profile loaded/enforced, Pod Ready, app smoke tests, SLO, không denial legitimate, stable rollout/rollback, RBAC/least privilege, audit evidence.

## 19. Checklist production cho Seccomp, AppArmor và SELinux

| Kiểm tra | Bằng chứng/yêu cầu |
| --- | --- |
| Cluster đúng | `kubectl config current-context`, change approval |
| Namespace đúng | Owner, PSA labels và RBAC được xác nhận |
| Workload đúng | Deployment/StatefulSet/Job, replicas, app owner |
| Linux OS phù hợp | `kubernetes.io/os: linux`, node pool inventory |
| Kube API field support | `kubectl explain` cho từng securityContext field |
| CRI/runtime support | containerd/CRI-O/khác và version kiểm chứng |
| Linux kernel support | Seccomp/LSM capabilities theo node platform |
| Seccomp RuntimeDefault | Rule source/runtime behavior đã test |
| Kubelet SeccompDefault | Biết bật/tắt, không suy từ Pod spec |
| Seccomp Localhost path | File JSON đúng đường dẫn dưới seccomp root trên **mọi node hợp lệ** |
| AppArmor LSM | Node đã bật và runtime tích hợp hỗ trợ |
| AppArmor Localhost | Tên profile thực sự được load, version/hash kiểm chứng |
| AppArmor mode | enforce/complain state rõ trên node test/production |
| SELinux state | Enforcing/Permissive/Disabled theo node pool |
| SELinux policy | Process/file contexts và policy modules đã được review |
| CSI/PVC SELinux | Mount labeling/relabel behavior và shared volume constraints |
| PSA/PSS | Restricted/Baseline field constraints theo Kubernetes version |
| Pod-level default | Seccomp/AppArmor/securityContext ý định rõ |
| Container overrides | Init/app/sidecar/ephemeral debug contexts đều được kiểm tra |
| No privileged bypass | Không privileged, host namespaces/hostPath nhạy cảm không cần thiết |
| Non-root identity | `runAsNonRoot`, UID/GID và file permissions đúng |
| No privilege escalation | `allowPrivilegeEscalation: false` khi phù hợp |
| Capabilities | Drop ALL, chỉ add quyền được phê duyệt khi thực sự cần |
| Root filesystem | Read-only khi app tương thích |
| Writable volumes | Chỉ mount ở path cần, sizeLimit/ephemeral-storage/permissions |
| ServiceAccount | Token không auto-mount nếu app không cần K8s API |
| Kubernetes RBAC | SA/Operator verbs/resources/namespace tối thiểu |
| NetworkPolicy | CNI enforcement phù hợp, không nhầm với LSM |
| Resource budgets | Requests/limits, node capacity, HPA/VPA implications |
| Profile packaging | Version, hash, owner, node rollout và rollback |
| Node placement | Labels/taints/selector do platform quản lý, không node thiếu profile |
| Change detection | Container image/kernel/CRI upgrade triggering review |
| Safe test | API dry-run + actual canary on target node pool |
| Runtime evidence | Pod spec, current process/filter indicator và host audit |
| Business tests | Startup/health, DNS/TLS, file I/O, batch, shutdown và data correctness |
| Reliability SLO | Availability, latency, error rate, Pod restart/eviction |
| Security monitoring | Denied syscall, AppArmor audit, SELinux AVC logs đúng scope |
| Recovery | Dừng rollout, previous approved profile/image, data safety |
| Ownership | App, security/platform, node and storage teams rõ trách nhiệm |
| Evidence retention | Log metadata/correlation, không sao chép Secret/PII tùy tiện |

### 19.1. Những điều không được suy ra chỉ từ “profile đã cấu hình”

Một Pod spec có `seccompProfile: RuntimeDefault` **không chứng minh**:

- Runtime default profile của node phù hợp tiêu chuẩn nội bộ về syscalls.
- Seccomp đang chặn tất cả exploit hoặc zero-day.
- AppArmor hoặc SELinux cũng đang enforcing.
- App không có quyền Kubernetes API lớn từ ServiceAccount.
- Ứng dụng không có bug HTTP authentication/authorization.
- PVC/app cache được bảo vệ khỏi quyền Unix sai hoặc dữ liệu không có backup.

Một Pod spec có `appArmorProfile: RuntimeDefault` **không chứng minh**:

- Node runtime có đầy đủ AppArmor kernel support.
- Profile được load trên tất cả node trong pool.
- Mọi path ứng dụng sử dụng đều nằm dưới chính sách đúng.
- Một process Java có đủ performance/SLO.

Một Pod spec có `seLinuxOptions` **không chứng minh**:

- Node SELinux đang Enforcing.
- Label đó được policy cho phép/khớp CSI mounted volume.
- Dữ liệu trên PV an toàn khỏi xóa nhầm hay thiếu backup.

**Chính sách thực thi được và test được mới là bằng chứng**, không chỉ sự hiện diện của field YAML.

### 19.2. Quyền sở hữu khi có lỗi

| Lỗi hoặc thay đổi | Nhóm nên xử lý chính | Nhóm phối hợp |
| --- | --- | --- |
| Java/native syscall bị Seccomp chặn | App + platform security | Node/CRI owner |
| Seccomp Localhost profile thiếu trên node | Node platform | Scheduler/workload owner |
| AppArmor deny file app cần đọc | App + profile policy owner | Node platform |
| AppArmor kernel/module không bật | Node platform | Security owner |
| SELinux AVC trên CSI PVC | Storage/CSI + SELinux owner | App/data owner |
| API server reject Pod theo PSA | Namespace/workload + platform policy | Security owner |
| Pod Pending vì node constraint | Scheduler/node pool owner | App owner |
| HTTP 403 ở business API | Application security | Gateway/IdP owner |
| Kubernetes `Forbidden` trên API | RBAC/platform owner | Workload owner |
| Seccomp/default profile thay đổi sau CRI upgrade | Runtime/node owner | App/security owner |
| Dữ liệu mất sau Pod replacement | App/storage owner | Kubernetes operations |

**Phân công đúng chủ sở hữu ngăn việc “sửa” một lỗi LSM bằng cách cấp RBAC hoặc “sửa” RBAC bằng cách tắt AppArmor.**

## 20. Dọn dẹp lab và xác minh không động tới node

Nếu chỉ làm phần preflight/đọc metadata, không có tài nguyên mới cần dọn. Nếu đã làm lab cơ sở/nhánh AppArmor, chỉ xóa **các Pod bạn tạo**:

~~~bash
kubectl config current-context
kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab get pvc
kubectl -n workload-security-lab get secrets,configmaps
kubectl -n workload-security-lab get events --sort-by=.lastTimestamp
~~~

Nếu namespace được dùng chung, không xóa namespace:

~~~bash
kubectl -n workload-security-lab delete pod \
  seccomp-runtime-demo apparmor-runtime-demo \
  --ignore-not-found
~~~

Nếu namespace `workload-security-lab` **do chính bạn tạo chỉ cho lab** và đã xác minh không có tài nguyên của người khác cần giữ, có thể xóa namespace khi được phép:

~~~bash
kubectl delete namespace workload-security-lab
~~~

**Không xóa namespace dùng chung.** `kubectl get all` không liệt kê mọi tài nguyên namespaced như Secrets, PVCs và CustomResources. Việc xóa namespace có thể làm mất dữ liệu/credentials của workload khác; cần ownership check.

Không chạy các thao tác sau như “cleanup”:

~~~text
KHÔNG xóa /var/lib/kubelet/seccomp trên node.
KHÔNG gỡ AppArmor profiles của node.
KHÔNG tắt SELinux hoặc set permissive trên production.
KHÔNG chcon/restorecon trên hostPath/PVC ngoài runbook.
KHÔNG xóa MutatingWebhookConfiguration, PSA labels, ClusterRoleBinding.
KHÔNG xóa kernel audit logs để “làm sạch kết quả”.
KHÔNG tạo privileged Pod để tìm artifacts sau lab.
~~~

Bài lab chỉ tạo Pods và một namespace thử nghiệm khi được phép; **không phải thao tác quản trị kernel/node-level policy**.

### 20.1. Mẫu báo cáo kết quả có bằng chứng

~~~text
CONTEXT:                     <cluster thử nghiệm được phép>
NAMESPACE:                   workload-security-lab
KUBERNETES_VERSION:          <server version thực>
LINUX_NODE:                  <node name, nếu có quyền xem>
CRI_VERSION:                 <runtime thực, nếu được công bố>
NODE_SECCOMP_CAPABILITY:     supported / unsupported / unknown
POD_SECCOMP_DESIRED:         RuntimeDefault
POD_STARTED:                 yes / no / blocked
PROC_SECCOMP_MODE:           <giá trị quan sát, không bịa>
PROC_SECCOMP_FILTER_COUNT:   <giá trị quan sát hoặc unavailable>
ROOT_FILESYSTEM_READONLY:    true
WORK_VOLUME_WRITE:           pass / failed
APPARMOR_STRUCTURED_API:     supported / unsupported / unknown
APPARMOR_NODE_SUPPORT:       confirmed / unknown / unsupported
APPARMOR_OPTIONAL_LAB:       pass / skipped / blocked
SELINUX_NODE_STATE:          enforcing / permissive / disabled / unknown
SELINUX_OPTIONAL_OBSERVE:    completed / skipped / blocked
NODE_POLICY_MODIFIED:        no (theo scope lab)
APP_OR_STORAGE_DATA_USED:    giả, không có dữ liệu production
CLEANUP:                    completed / owner follow-up
RESULT:                     PASS / BLOCKED / FAILED + evidence
~~~

Không điền báo cáo bằng số/tên node giả. Nếu cluster không hỗ trợ AppArmor hoặc SELinux, đó có thể là **kết quả platform hợp lệ**, không phải lỗi bài học: hãy ghi giới hạn hỗ trợ, giữ baseline khác được phê duyệt và không yêu cầu bật LSM trái node policy.

### 20.2. Cách đọc kết quả lab an toàn

**PASS lab Seccomp** khi Pod chạy với `RuntimeDefault`, các ràng buộc non-root/least privilege được ghi đúng, `/proc` có bằng chứng filter phù hợp, app ghi được tệp giả vào writable `emptyDir` và cleanup đúng phạm vi.

**SKIPPED AppArmor** là kết quả hợp lệ nếu cluster không có LSM/profile API/runtime support hoặc chưa được platform xác minh. Không đổi `Unconfined` rồi ghi “PASS”.

**SKIPPED SELinux** là kết quả hợp lệ nếu node không dùng SELinux hoặc không có quyền quan sát node labels/AVC; không tự tạo denial để chứng minh.

Không đánh đồng **PASS về thao tác lab và readback** với **đã QA chuyên môn toàn bộ security profile**. Với STEP 4, nội dung là hướng dẫn học, không khẳng định đã chạy những lệnh Kubernetes hoặc host-level commands.

## 21. Ghi nhớ

**Seccomp, AppArmor và SELinux là ba cơ chế Linux phục vụ những mục tiêu bổ sung khác nhau.** Seccomp lọc **syscalls** qua profile runtime hoặc file JSON Localhost; AppArmor áp **profile của process** và có thể giới hạn đường dẫn/hành vi khi LSM được bật; SELinux áp **Mandatory Access Control qua process/file security labels và policy**, đặc biệt quan trọng với quyền trên volumes/CSI. Cùng chữ `Localhost` không có cùng ngữ nghĩa: Seccomp dùng **path tới file profile dưới kubelet root**, AppArmor dùng **tên profile đã load trên node**. SELinux dùng `seLinuxOptions`, **không có RuntimeDefault/Localhost/Unconfined type tương tự**.

**Pod YAML hợp lệ không đủ chứng minh policy đang được thực thi.** Phải xác minh kernel, node OS, kubelet/CRI, API schema, PSA/PSS, loaded profiles, enforcement state, node placement và ứng dụng thật. `RuntimeDefault` là baseline có giá trị khi môi trường hỗ trợ; `Localhost` cần quản trị version/distribution và rollout có kiểm soát; `Unconfined` hoặc tắt SELinux/AppArmor để qua lỗi là lựa chọn làm suy yếu bảo mật, không phải cách khắc phục chung. Quyền non-root, drop capabilities, `allowPrivilegeEscalation: false`, read-only root filesystem, ServiceAccount least privilege và NetworkPolicy tiếp tục cần thiết ở các lớp khác nhau.

**Bảo mật workload phải đi cùng tính sẵn sàng và tính đúng đắn dữ liệu.** Khi Pod lỗi, phân biệt API admission, container runtime, syscall denial, AppArmor denial, SELinux AVC, Unix permissions, filesystem mount, Kubernetes RBAC và HTTP business authorization trước khi sửa. Hãy test trên node pool phù hợp, quan sát health/SLO, lưu audit evidence có kiểm soát và có profile/image/manifest rollback. **Chọn cơ chế theo nền tảng thực sự hỗ trợ, xác minh enforcement bằng bằng chứng và chỉ nới đúng rule cần thiết — đó là cách triển khai Seccomp, AppArmor và SELinux an toàn trên Kubernetes.**
