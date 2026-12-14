# Vai trò bảo mật của API server, kubelet, runtime và node

> **Chương:** Ranh giới Kubernetes  
> **Bài học:** Vai trò bảo mật của API server, kubelet, runtime và node  
> **Phạm vi module:** `DEVSECOPS_CONTAINER_SECURITY` — bảo vệ container từ build, image scanning, SBOM và registry đến Pod/Kubernetes policy, quản lý secrets, hạn chế Linux privileges, runtime monitoring và ứng phó sự cố. Bài này giải thích **ai bảo vệ điều gì ở từng ranh giới Kubernetes**, cách các ranh giới nối với nhau và cách xác minh chúng bằng bằng chứng thực tế.

## 1. Tình huống mở đầu: một Pod được tạo ra có thực sự an toàn?

Một nhóm triển khai ứng dụng `orders-api` bằng lệnh:

```bash
kubectl apply -f orders-deployment.yaml
```

API server trả lời `deployment.apps/orders-api created`. Điều này **không có nghĩa** tiến trình đã khởi chạy an toàn hoặc image đã được kiểm chứng. Từ yêu cầu API tới một container đang chạy có nhiều thành phần với trách nhiệm khác nhau:

- **API server:** xác thực ai gọi API, kiểm tra quyền, áp admission policy, quản lý trạng thái khai báo và ghi dữ liệu qua tầng lưu trữ control plane.
- **Controller và scheduler:** đối chiếu trạng thái mong muốn, chọn nơi chạy Pod và thiết lập các đối tượng liên quan trong phạm vi quyền được giao.
- **Kubelet:** agent trên node, nhận Pod được gán cho node, chuẩn bị volume/secrets và yêu cầu container runtime tạo, chạy, dừng các container.
- **Container runtime:** triển khai CRI, tải image, quản lý container/pod sandbox và gọi thành phần OCI runtime để tạo tiến trình.
- **Node (kernel, filesystem, network, OS):** là nơi thực thi các cơ chế isolation thật như namespaces, cgroups, seccomp, Linux capabilities, AppArmor/SELinux và mount permissions.

Nếu một thành phần bị cấu hình sai, bảo vệ ở thành phần khác có thể không đủ. Một Pod được RBAC cho phép tạo vẫn có thể chạy image chưa kiểm chứng; một Pod có `runAsNonRoot` vẫn bị ảnh hưởng nếu node/kernel bị chiếm; một NetworkPolicy tồn tại dưới dạng YAML nhưng không được CNI thực thi vẫn không cách ly traffic.

**Mục tiêu bài học:** phân biệt bảo vệ ở **control plane**, **node agent**, **container runtime** và **host OS**, tránh tuyên bố rằng một policy đã giải quyết toàn bộ container security.

Sau bài học, người học có thể:

1. Mô tả đường đi của một yêu cầu tạo Pod và các điểm quyết định bảo mật ở từng thành phần.
2. Phân biệt authentication, authorization, admission và enforcement ở kernel.
3. Hiểu node identity, kubelet API và các giới hạn Node authorizer/NodeRestriction.
4. Nhận diện vai trò của CRI, OCI runtime, Linux namespaces, cgroups, capabilities, seccomp và LSM.
5. Giải thích vì sao node compromise, privileged container, hostPath hoặc runtime socket có thể phá vỡ ranh giới Pod.
6. Thực hiện lab kiểm tra RBAC, Pod Security Admission và securityContext; quan sát cấu hình từ API và trạng thái tiến trình thực tế.
7. Thiết kế checklist hardening, monitoring và phản ứng khi một ranh giới bị xâm phạm.

**Điều kiện:** hiểu Pod, Deployment, namespace, ServiceAccount, Docker/OCI image và CLI `kubectl`. Lab cần một **cluster thử nghiệm** với Linux node và quyền tạo namespace/Pod/Role; các bước đọc trên node yêu cầu quyền operator riêng. Không áp dụng thử nghiệm privileged lên cluster production.

## 2. Sơ đồ bốn ranh giới chính

```mermaid
flowchart TB
  U["Developer / CI / GitOps"] -->|"HTTPS + identity"| A["API server"]
  A --> G["Authentication → Authorization → Admission"]
  G -->|"API objects"| E["State store / etcd"]
  E --> CT["Controllers + Scheduler"]
  CT -->|"Pod được gán node"| K["Kubelet trên node"]
  K -->|"CRI gRPC"| C["Container runtime: containerd/CRI-O/..."]
  C -->|"OCI / runtime operations"| O["OCI runtime: runc/crun/..."]
  O --> L["Linux kernel: namespaces, cgroups, LSM, seccomp"]
  K --> VOL["Volumes, secrets, Pod lifecycle"]
  C --> IMG["Image pull + local image/content store"]
  N["Node OS, services, runtime sockets, disk, network"] --- K
  N --- C
  N --- L
```

**Điểm khác nhau quan trọng:**

- **API server quyết định một thao tác qua Kubernetes API có hợp lệ hay không.** Nó không trực tiếp thực thi từng syscall của ứng dụng.
- **Kubelet biến PodSpec đã được gán cho node thành hành động thực tế** và báo trạng thái. Kubelet không thay thế API admission và không phải policy engine tổng quát cho mọi yêu cầu ứng dụng.
- **Runtime tạo và quản lý container/pod sandbox** theo cấu hình nó nhận; nó không mặc định xác minh SBOM, chữ ký image hoặc đánh giá policy supply chain trừ khi được tích hợp cơ chế riêng.
- **Kernel/node thực thi cách ly trên máy thật.** Node có quyền rất cao đối với các container đang chạy trên nó; container không phải VM với kernel độc lập.

Đây là mô hình logic. Trong cụm thật, scheduler và controller manager nói chuyện với API server qua API; không thao tác trực tiếp với etcd như hình đơn giản có thể khiến người đọc lầm tưởng. Kubelet cũng watch API server và ghi status qua API, còn control plane lưu trữ trạng thái bằng giao tiếp riêng tới etcd.

## 3. Phân loại câu hỏi bảo mật theo thành phần

| Câu hỏi | Thành phần chủ đạo | Cần đối chiếu thêm |
| --- | --- | --- |
| Ai được gọi API tạo Pod? | API server: authentication + RBAC | Identity provider, CI credentials |
| Pod có được cấp `privileged: true` không? | Admission, ví dụ Pod Security Admission / policy engine | Kubelet/runtime thực thi PodSpec |
| Image có chữ ký và provenance phù hợp không? | Supply-chain verifier/admission/promote gate | Registry/OCI artifact, build pipeline |
| Pod nào có quyền đọc Secret X qua API? | API server RBAC và API authorization | Node/kubelet được quyền truy cập Secret cho Pod được gán |
| Kubelet được đọc những Pod/Secret nào? | Node identity + Node authorizer và admission liên quan | Node compromise, kubelet API hardening |
| Container nào đang chạy trên node? | Kubelet + CRI runtime | Node OS/process inspection |
| Tiến trình có `CAP_SYS_ADMIN` không? | Runtime → Linux kernel capability sets | Pod securityContext, privileged state |
| Container có gọi syscall bị seccomp chặn không? | Kernel seccomp enforcement | Runtime profile, node compatibility |
| Pod A có thể gửi gói tới Pod B không? | CNI/NetworkPolicy dataplane nếu được hỗ trợ | mTLS/authz tại ứng dụng/mesh |
| Ai có thể chạm trực tiếp vào container runtime socket? | Node permissions/host hardening | hostPath/privileged Pod, daemon authentication |
| Pod còn chạy khi API server tạm mất kết nối không? | Kubelet và runtime duy trì tiến trình đang có | Điều khiển cluster, phục hồi control plane |
| Dữ liệu Secret ở trạng thái nghỉ được bảo vệ thế nào? | API server encryption at rest, etcd/storage controls | Secret projection, node OS, backups |

**Quy tắc đọc bảng:** “Thành phần chủ đạo” không có nghĩa thành phần đó đủ để bảo vệ tất cả các đường đi khác. Ví dụ RBAC cấm user đọc Secret qua API không bảo đảm Secret không thể bị đọc từ node đang chạy Pod có Secret được mount.

## 4. Ranh giới thứ nhất — API server bảo vệ Kubernetes API

API server thường là cửa ngõ tương tác tới các object Kubernetes: Pod, Deployment, Role, Secret, Node, PersistentVolumeClaim, CustomResource và nhiều loại khác. Lệnh `kubectl`, controller, operator, scheduler và kubelet đều giao tiếp với API server theo danh tính và quyền được cấp.

### 4.1. Ba lớp kiểm tra cốt lõi

```text
Request đến kube-apiserver
    |
    v
Authentication: ai đang gửi yêu cầu?
    |
    v
Authorization: danh tính đó có quyền với verb/resource/scope này?
    |
    v
Admission: object/yêu cầu có đáp ứng điều kiện bổ sung?
    |
    v
API validation + persistence → các controller/kubelet xử lý tiếp
```

Đây là biểu diễn khái niệm, không phải đặc tả chính xác mọi middleware hoặc thứ tự validation nội bộ. Với thao tác API, có các cơ chế xử lý đặc thù tùy loại request.

**Authentication (AuthN)** có thể dựa trên chứng chỉ client X.509, bearer token ServiceAccount, OIDC identity hoặc hệ thống xác thực tích hợp. Một token hợp lệ chứng minh người gọi sở hữu credential đủ điều kiện, **không tự trao quyền**.

**Authorization (AuthZ)** áp dụng các authorizer như RBAC, Node authorizer và các cơ chế được cấu hình. Đối với workload, nên dùng ServiceAccount có quyền nhỏ nhất; tránh chia sẻ cluster-admin token với CI build job.

**Admission** có thể thay đổi hoặc kiểm tra object sau bước xác thực/phân quyền. Ví dụ:

- Pod Security Admission theo namespace và Pod Security Standards (Privileged, Baseline, Restricted).
- ValidatingAdmissionPolicy hoặc validating admission webhook để áp policy riêng.
- Mutating admission để thêm defaults/sidecar hoặc chỉnh cấu hình theo quy trình.

**Quan trọng:** policy admission không đảm bảo rằng workload đang chạy trước khi policy bật đã tự được sửa, và không phải ranh giới ngăn người có quyền root trên node điều khiển tiến trình ngoài API.

### 4.2. API server không tự biết image đáng tin

Image có thể được tham chiếu bằng tag mutable hoặc digest. API server mặc định không phải công cụ quét CVE, kiểm tra SBOM hay xác minh cosign signature. Muốn yêu cầu image đáng tin, cần cơ chế supply-chain verification và policy được kết nối đúng cách (CI release gate, admission verifier hoặc mô hình tương đương).

Luồng lý tưởng:

1. CI build image trong builder được phê duyệt, tạo SBOM/provenance, quét lỗ hổng.
2. Image được ký và lưu vào registry có quyền truy cập hạn chế.
3. Deploy pin **digest đã kiểm chứng**, không chỉ tag thay đổi được.
4. Admission kiểm tra nguồn, chính sách và những ràng buộc cần thiết.
5. Kubelet/runtime pull image đã được khai báo; node vẫn cần hardening.

Một chữ ký hợp lệ không thay chính sách nguồn/builder, và một Pod được chấp nhận không đảm bảo ứng dụng không có RCE.

### 4.3. Audit và giới hạn quyền API

API audit giúp biết ai tạo/sửa Pod, Secret, RoleBinding hoặc cấu hình workload. Tuy nhiên log cần được **thiết kế để không ghi Secret/token vào nội dung audit**; không nên bật log chi tiết chứa dữ liệu nhạy cảm mà thiếu kiểm soát truy cập và retention.

Các thực hành quan trọng:

- Dùng TLS và xác minh danh tính endpoint API server.
- Cấp RBAC theo namespace/resource/verb cần thiết.
- Giới hạn quyền `impersonate`, `bind`, `escalate` và quyền sửa Roles/RoleBindings.
- Bảo vệ việc tạo `pods/exec`, `pods/attach` và `pods/portforward` theo vai trò; đây là các quyền có thể tạo đường tiếp cận workload.
- Hạn chế quyền tạo Pod với host mounts hoặc privileged, kể cả khi người gọi không có quyền đọc Secret trực tiếp.
- Áp dụng Pod Security/validating policies và theo dõi lỗi policy hoặc thay đổi exemption.
- Giới hạn đường mạng vào API server và theo dõi client auth failures, audit events, API Priority and Fairness nếu phù hợp.

### 4.4. Etcd là tầng dữ liệu nhạy cảm, không phải nơi mọi client tự kết nối

Etcd lưu trạng thái Kubernetes. Quyền truy cập trực tiếp vào etcd có thể có phạm vi dữ liệu rất lớn, kể cả Secret trong trường hợp không có mã hóa at rest được cấu hình phù hợp.

- Không mở endpoint etcd tới network người dùng hoặc workload thông thường.
- Bảo vệ giao tiếp API server ↔ etcd và peer traffic bằng xác thực/mã hóa phù hợp.
- Bật **encryption at rest** cho các resource nhạy cảm theo cơ chế Kubernetes và quản lý KMS/key rotation.
- Bảo vệ snapshot/backup, giới hạn quyền đọc và diễn tập restore.
- Không coi “Secret có base64 trong YAML” là mã hóa; base64 chỉ là mã hóa ký tự.

Trên managed Kubernetes, một số chi tiết này do nhà cung cấp quản lý; người vận hành vẫn phải hiểu **đường trách nhiệm chung** và những lựa chọn do tenant kiểm soát.

## 5. Ranh giới thứ hai — Kubelet là agent có quyền trên node

Kubelet chạy trên mỗi node và làm việc theo PodSpec được API server gán cho node đó. Kubelet phối hợp với runtime để:

- Đồng bộ Pod lifecycle, tạo/dừng containers và theo dõi trạng thái.
- Thiết lập nhiều loại volume, Secret/ConfigMap projections và các tài nguyên Pod.
- Gọi CRI và các plugin/node services cần thiết.
- Thực hiện health checks, cập nhật status, xử lý restart/eviction theo cấu hình.
- Liên hệ API server để đọc object phục vụ Pod đã được gán và báo cáo tình trạng node/Pod.

**Điều không nên nhầm:** Kubelet không phải “API server thứ hai” với khả năng tự cấp mọi quyền RBAC. Nó thường có node identity với quyền đặc thù; mức quyền do chế độ authz và các controller/admission liên quan quyết định.

### 5.1. Node identity, bootstrap và certificate

Trong cấu hình điển hình, kubelet có danh tính node dạng:

```text
Username: system:node:<node-name>
Group: system:nodes
```

Với TLS bootstrap và certificate rotation được cấu hình phù hợp, node certificate phục vụ xác thực tới API server có lifecycle quản lý thay vì chia sẻ một admin token tĩnh. **Tên node/CSR phải được kiểm tra và cấp đúng**, tránh cho một máy lạ đăng ký với danh tính node đã tồn tại.

Node certificate không được coi tương đương tài khoản quản trị cluster; nó cần quyền theo Node authorizer và chính sách liên quan. Một node bị chiếm vẫn có thể làm lộ **credential và dữ liệu của Pod đang chạy trên node đó**.

### 5.2. Node authorizer và NodeRestriction

Đối với cluster được cấu hình thích hợp:

- **Node authorizer** giới hạn những object mà node được truy cập qua API, thường gắn với các Pod đã được gán cho node và những Secret/ConfigMap/PVC liên quan.
- **NodeRestriction admission plugin** hạn chế các thao tác ghi trên Node/Pod nhất định từ danh tính kubelet, bao gồm giới hạn một số node labels dành cho quyết định cách ly.
- Hai cơ chế này **bổ trợ nhau** và cần kiểm tra đang thực sự được bật; không tự tồn tại chỉ vì Kubernetes có tính năng.

Không nhầm “node chỉ được đọc Secret của Pod được gán” với “Secret đó an toàn trước node đã bị chiếm”. Một attacker có quyền root trên node có thể tiếp cận filesystem, runtime, memory hoặc mounted secret của workload tại node theo khả năng hệ thống; đây là lý do workload đa mức tin cậy không nên được xếp chung node nếu threat model yêu cầu cách ly cao.

### 5.3. Bảo vệ Kubelet API

Kubelet có HTTPS API phục vụ một số thao tác/metrics/debug tùy cấu hình; cổng thường gặp là **10250**. Một số cấu hình cũ từng dùng cổng read-only **10255**. Nguyên tắc vận hành:

- Vô hiệu hóa anonymous access nếu không cần; dùng authentication/authorization mode phù hợp, điển hình webhook qua API server, theo tài liệu phiên bản.
- Không mở Kubelet API ra Internet hoặc mạng không đáng tin; giới hạn lưu lượng từ control plane và các thành phần đã được phê duyệt.
- Không bật read-only Kubelet port hoặc insecure endpoint chỉ để thuận tiện thu thập metrics.
- Quản lý chứng chỉ kubelet serving/client, CA và rotation, tránh bỏ xác minh TLS khi scrape metrics.
- Audit và giám sát request đến kubelet, nhất là exec/log/port forwarding hoặc đường gọi có đặc quyền.
- Tách tài khoản giám sát với quyền điều khiển workload, dùng metrics endpoint có auth hoặc telemetry được quản trị.

Tên flag/cấu hình có thể thay đổi theo phiên bản và distribution, nên phải xem **kubelet config thực tế**. Bật `--authorization-mode=Webhook` không cứu một node đã lộ root hoặc một hệ thống network cho phép truy cập runtime socket trực tiếp.

### 5.4. Static Pods: ngoại lệ ranh giới API admission

Kubelet có thể quản lý **static Pods** từ file manifest cục bộ theo cấu hình node. Khi đó kubelet tạo container dựa trên file trên host, không qua quy trình tạo Pod thông thường của API server; mirror Pod có thể xuất hiện trên API để hiển thị trạng thái.

**Hệ quả bảo mật:** admission policy của API server không phải bộ lọc cho file static Pod mà người có quyền sửa trên node đặt vào. Vì vậy node filesystem permissions, quản lý config bằng automation và giới hạn người có quyền root trên control-plane/worker nodes là thiết yếu.

Không dùng static Pod như cách bỏ qua policy. Việc nó tồn tại nhằm phục vụ một số nhu cầu vận hành, không phải cơ chế cấp quyền tiện lợi cho workload ứng dụng.

## 6. Ranh giới thứ ba — Container runtime thực thi lệnh tạo container

Kubelet giao tiếp với **Container Runtime Interface (CRI)**. Các implementation phổ biến có containerd (với CRI) và CRI-O; CRI cung cấp các hoạt động như tạo Pod sandbox, pull image, tạo/start/stop containers, lấy thông tin trạng thái và log.

Một luồng khái niệm:

```text
PodSpec đã được API server cho phép
    ↓
Kubelet chuẩn bị Pod, volumes và cấu hình runtime
    ↓
CRI RunPodSandbox / CreateContainer / StartContainer
    ↓
Container runtime quản lý image/content/network sandbox
    ↓
OCI runtime tạo Linux process trong namespaces/cgroups
    ↓
Kernel thực thi syscall/access controls cho process
```

**Lưu ý:** cấu trúc thực tế tùy runtime, sandbox, CNI và kubelet version. Không mặc định “Docker Engine” là runtime trực tiếp của kubelet; tích hợp dockershim cũ đã bị loại khỏi Kubernetes upstream và không phải mô hình CRI hiện đại.

### 6.1. Runtime làm gì và không tự làm gì?

| Runtime/CRI có vai trò | Không nên giả định tự động có |
| --- | --- |
| Pull OCI image, lưu image layers/metadata | Scan CVE và policy SBOM/provenance đầy đủ |
| Tạo container sandbox theo cấu hình kubelet | Chặn mọi image chưa ký nếu không có integration |
| Áp dụng security context qua OCI runtime/kernel | Sửa lỗi ứng dụng hoặc bảo vệ khi kernel bị compromise |
| Gắn mounts/volumes đã chuẩn bị, namespaces/cgroups | Phân quyền nghiệp vụ giữa các microservices |
| Báo trạng thái container cho kubelet | Bảo đảm host/node sạch khỏi malware |
| Quản lý logs và lifecycle ở phạm vi runtime | Backup/retention của state app trên PVC |

Một registry có thể yêu cầu image pull credential; credential đó chỉ cho phép pull theo policy của registry, không tự làm image đáng tin. Chữ ký và attestation cần được xác minh ở release gate/admission hoặc cơ chế được quản trị tương đương.

### 6.2. Quyền kiểm soát CRI socket

CRI socket thường là Unix socket nội bộ host. Process có quyền gọi runtime qua socket có thể thực hiện những thao tác ảnh hưởng mạnh tới containers/pods trên node, tùy cấu hình.

- Không mount `/run/containerd/containerd.sock`, CRI-O socket hoặc `/var/run/docker.sock` vào Pod ứng dụng hay job build chưa đáng tin.
- **Bind mount read-only của một Unix socket không biến API socket thành read-only.** Process vẫn có thể gọi API nếu có quyền kết nối.
- Chặn quyền đọc/ghi các socket này ở host bằng ownership, mode, MAC policy và chỉ cấp cho system services cần thiết.
- Không cấp quyền root/node debug tùy tiện để người dùng chạy `crictl` trên production.
- Theo dõi thay đổi quyền socket, workload hostPath và hoạt động runtime bất thường.

### 6.3. Runtime hardening cần kết hợp node

Runtime phải được cập nhật và có cấu hình phù hợp, nhưng syscall/mount/capability rốt cuộc được kernel thực thi. Kernel lỗi thời, rootfs host bị sửa hoặc mount nhạy cảm có thể làm suy giảm lớp bảo vệ này.

Đừng chọn giải pháp `privileged: true` chỉ để một ứng dụng chạy. Hãy xác định syscall, file permissions, port, volume và requirements rồi chỉnh minimal config.

## 7. Ranh giới thứ tư — Node và kernel là nền tảng cô lập thật

Container trên cùng Linux node **chia sẻ kernel**. Namespaces tạo những góc nhìn tài nguyên tách biệt; cgroups quản lý và giới hạn resource; seccomp lọc syscall; LSM như AppArmor/SELinux áp chính sách truy cập; Linux capabilities chia nhỏ đặc quyền.

```mermaid
flowchart TB
  P1["Pod A / Process"] --> NS1["Namespaces + UID/GID mapping"]
  P2["Pod B / Process"] --> NS2["Namespaces + UID/GID mapping"]
  NS1 --> K["Shared Linux kernel"]
  NS2 --> K
  CG["Cgroups: CPU, memory, pids..."] --> K
  SC["Seccomp: syscall policy"] --> K
  LSM["AppArmor / SELinux: MAC"] --> K
  CAP["Capabilities + no_new_privs"] --> K
  HOST["Node OS / kubelet / runtime sockets"] --> K
```

### 7.1. Mỗi cơ chế bảo vệ phần nào?

| Cơ chế | Vai trò | Điều không bảo đảm |
| --- | --- | --- |
| PID/mount/network/user namespaces | Tách namespace và một số quyền/tài nguyên được nhìn thấy | Không phải kernel riêng cho từng Pod |
| cgroups | Giới hạn CPU, memory, pids và tài nguyên khác | Không ngăn đọc Secret nếu process có quyền |
| Capabilities | Hạ đặc quyền kernel của process | Không sửa bug ứng dụng hoặc quyền API quá rộng |
| `no_new_privs` | Không nhận thêm đặc quyền qua exec theo cơ chế Linux | Không tự xóa capability đang có |
| Seccomp | Giảm syscall surface | Không thay DAC/LSM hay chặn mọi zero-day kernel |
| AppArmor/SELinux | MAC policy cho thao tác process | Không thay NetworkPolicy hoặc authz API |
| Read-only root filesystem | Hạn chế sửa filesystem gốc | Writable volumes vẫn có thể bị thay đổi |
| User namespaces | Giảm tương đương giữa container UID 0 và host UID 0 khi được cấu hình | Không tự bảo vệ khi host socket hoặc capability nguy hiểm được cấp |
| NetworkPolicy/CNI | Giới hạn traffic theo CNI thực thi | Không tự mã hóa/ủy quyền L7 |

**Ranh giới quan trọng:** Người có root quyền cao trên node thường có khả năng điều khiển kubelet/runtime và truy cập tài nguyên của các Pod trên node. Vì vậy node thường được xem là ranh giới tin cậy mạnh hơn namespace/Pod khi quyết định co-locate các workload khác nhau về mức tin cậy.

### 7.2. Hardening node nên bao gồm

- Hệ điều hành tối giản, kernel/CRI/kubelet được cập nhật theo lịch vá bảo mật.
- Chỉ bật system services cần thiết; không cung cấp SSH/management ports đại trà.
- Chứng chỉ và token node được quản lý đúng, audit và rotate.
- Firewall giới hạn kubelet API, SSH, runtime endpoints và các control-plane ports.
- Host filesystem permissions, encryption at rest cho disk phù hợp, quản lý backup/kubelet directories.
- Seccomp/LSM profile mặc định được bật và kiểm thử; không dùng unconfined rộng cho app.
- Thực thi Pod Security policies để hạn chế privileged, host namespaces, hostPath và capabilities nguy hiểm.
- Phân node pools theo mức tin cậy, workload isolation, taints/tolerations/node selectors **cùng admission control**.
- Cảnh báo tạo privileged Pod, mount host socket, thay đổi system services, process bất thường và lỗi kubelet/runtime.
- Có runbook cordon/drain, forensic và rebuild/reprovision node bị nghi xâm phạm.

Một cluster chỉ bật `runAsNonRoot` mà không bảo vệ node hoặc CRI socket vẫn có khoảng trống đáng kể.

## 8. Đường đi một yêu cầu tạo Pod: đối chiếu từng bước

Giả sử một developer có quyền tạo Pod trong namespace `shop`:

1. Developer/CI gửi yêu cầu qua HTTPS tới API server.
2. API server **authenticate** người gọi, **authorize** quyền tạo Pods trong namespace; nếu không có, yêu cầu bị từ chối.
3. Admission áp policies: ví dụ không được `privileged`, yêu cầu seccomp, drop capabilities, kiểm tra image digest/signature theo integration nếu được cài.
4. Pod object hợp lệ được lưu; scheduler xem Pod chưa có node và chọn node phù hợp tài nguyên/ràng buộc.
5. Kubelet của node được chọn quan sát Pod đó qua API và chuẩn bị volume, service account token projection nếu được yêu cầu và các tài nguyên Pod.
6. Kubelet yêu cầu runtime tạo Pod sandbox và pull image; CNI thiết lập network theo khả năng plugin và policies.
7. OCI runtime thực hiện tạo process; kernel áp UID/GID, namespaces, cgroups, capabilities, seccomp và LSM.
8. Kubelet báo container status/health tới API. Runtime security agent và monitoring có thể quan sát hành vi process.

**Đọc sai thường gặp:** “API server duyệt thì các syscall chắc chắn đã an toàn.” Không đúng: API validation/admission là lớp khai báo và kiểm soát quyền, còn kernel/runtime thực thi tại node. Phải đo thực tế Pod spec sau admission và trạng thái process.

### 8.1. API server bị lỗi có khiến Pod hiện tại dừng ngay không?

Không nhất thiết. Kubelet/runtime có thể tiếp tục giữ các tiến trình đang chạy trên node, tùy tình huống. Nhưng các tác vụ cần API server như thay đổi deployment, ghi status, lấy object chưa cache, cấp/đổi token và các controller có thể bị ảnh hưởng. **Không thiết kế một hệ thống chỉ dựa trên giả định “control plane down thì mọi workload an toàn hoặc vẫn hoạt động bình thường”.**

### 8.2. Controller và scheduler cũng là những danh tính có quyền

Scheduler cần quyền quyết định binding; controllers tạo/cập nhật Pod và tài nguyên liên quan. Một cluster có CRD/operator được cấp `cluster-admin` quá rộng có thể trở thành đường vượt qua chính sách quản trị nếu operator bị khai thác. Hạn chế quyền controller/operator, bảo vệ webhook và audit mọi thay đổi quyền.

## 9. Những đường dễ vượt ranh giới nhất

| Cấu hình/sự cố | Ranh giới bị suy yếu | Tác động khả dĩ |
| --- | --- | --- |
| `privileged: true` | Pod ↔ kernel/host | Tiếp cận rộng các quyền và thiết bị của host |
| `hostPID: true` hoặc `hostNetwork: true` | PID/network isolation | Process/network của host tiếp cận gần hơn |
| Bind `/var/run/docker.sock` hoặc CRI socket | Pod ↔ runtime/node | Pod có thể điều khiển runtime nếu socket API cho phép |
| hostPath tới kubelet data hoặc secrets | Pod ↔ node filesystem | Lộ dữ liệu/chứng chỉ/tokens hoặc sửa file nhạy cảm |
| ServiceAccount token + RBAC quá rộng | Workload ↔ API server | Đọc Secrets/sửa Pod/Role trong phạm vi quyền |
| Kubelet API mở anonymous hoặc authz yếu | Network ↔ node management | Truy cập endpoint có dữ liệu/quyền nhạy cảm |
| Node compromise | Node ↔ mọi Pod được đặt trên node | Phá cô lập Pod hoặc đánh cắp dữ liệu runtime |
| Static Pod manifest bị sửa | API admission ↔ node-local workload | Tạo/thay đổi workload ngoài đường API thường |
| Image chưa kiểm chứng | Supply chain ↔ runtime | Chạy mã độc/hình ảnh không đúng digest dự kiến |
| NetworkPolicy không được CNI enforce | Pod network ↔ dịch vụ khác | Lateral movement ngoài ý muốn |
| Admission chỉ ở chế độ `warn` | Policy ↔ deployment | Pod nguy hiểm vẫn được tạo nếu không có enforce |

Không phải mọi cấu hình trong bảng đều dẫn tới node compromise trong mọi hệ thống. Mức độ tác động phụ thuộc user namespace, runtime, kernel, host permissions và các biện pháp khác. Tuy nhiên các đường này phải là **điểm review ưu tiên cao**.

## 10. Kubernetes RBAC và ServiceAccount: danh tính ở phía API

### 10.1. ServiceAccount không phải quyền quản trị mặc định

Một Pod dùng ServiceAccount (SA) làm danh tính khi giao tiếp với Kubernetes API bằng token phù hợp. **ServiceAccount có tên không đồng nghĩa có quyền đọc Secret**. Quyền cụ thể do Role/ClusterRole và RoleBinding/ClusterRoleBinding thiết lập, cùng authorizers liên quan.

Một số cài đặt có các quyền đọc discovery cơ bản theo cấu hình cluster. Không suy ra mọi SA hoàn toàn không có quyền, cũng không suy ra default SA có quyền ghi. **Kiểm tra quyền thực tế** bằng `kubectl auth can-i` hoặc SelfSubjectAccessReview.

### 10.2. Token tự động mount và vòng đời

- Khi app không cần Kubernetes API, đặt `automountServiceAccountToken: false` để tránh đưa token vào Pod không cần thiết.
- Với workload thật sự cần API, ưu tiên token được project với audience và TTL phù hợp theo cơ chế Kubernetes hiện đại.
- Giới hạn quyền đọc Secrets và tạo Pods; không đưa bearer token vào image/ConfigMap/CI log.
- Người có quyền shell trong Pod được mount token có thể lấy token trong phạm vi quyền file; vậy `pods/exec` và quyền tạo debug container cũng rất nhạy cảm.
- Nếu token/SA bị lộ, thu hồi quyền, cô lập Pod, điều tra API audit và đổi credentials theo cơ chế phù hợp.

### 10.3. Những RBAC verbs/permissions thường bị đánh giá thấp

Ngoài `get/list/watch secrets`, nên đặc biệt review:

- Quyền tạo/cập nhật Pods và Pod templates có thể dẫn tới mount Secrets hoặc ServiceAccount có khả năng khác, tùy admission/policy.
- Quyền tạo `pods/exec`, `pods/attach` hoặc debug workloads có thể cho phép truy cập tiến trình và dữ liệu.
- Quyền `create rolebindings`, `bind`, `escalate`, `impersonate` có ý nghĩa đặc biệt và phải được hạn chế.
- Quyền sửa các webhooks/admission policies hoặc namespace labels `pod-security.kubernetes.io/*` có thể thay đổi phạm vi thực thi policy.
- Quyền ghi node labels, taints/tolerations, selectors có thể ảnh hưởng lịch đặt workload và vùng tin cậy.

Giảm quyền API **và** giảm quyền runtime, thay vì chọn một trong hai.

## 11. Admission policies là cổng trước khi workload chạy, không phải sandbox

Kubernetes có **Pod Security Standards (PSS)** với các mức:

| Mức | Vai trò | Khi dùng |
| --- | --- | --- |
| Privileged | Ít hạn chế, cho trường hợp hệ thống đặc thù | Không dùng như baseline ứng dụng |
| Baseline | Chặn các cấu hình leo thang quyền phổ biến | Mức tối thiểu cho nhiều workload |
| Restricted | Giới hạn chặt hơn: non-root, drop ALL, NNP, seccomp, host restrictions... | Baseline hướng tới ứng dụng Linux thông thường |

**Pod Security Admission (PSA)** có ba hành vi namespace labels:

- `enforce`: từ chối các Pod vi phạm ở các thao tác chịu phạm vi kiểm tra.
- `warn`: cảnh báo user nhưng không tự chặn.
- `audit`: ghi thông tin vi phạm trong audit theo cấu hình.

Các yêu cầu chính xác thay đổi theo phiên bản Kubernetes, loại Pod/OS và policy version; cần kiểm tra tài liệu của cluster. Một namespace chỉ có `warn=restricted` không ngăn được Pod privileged nếu không có enforce hoặc policy khác.

### 11.1. Admission không kiểm tra mọi hành động host

Nếu một người có quyền root trên node trực tiếp điều khiển runtime hoặc sửa file static Pod, thao tác đó không cần đi qua API admission thông thường. Admission cũng không thường xuyên di chuyển tất cả Pods cũ thành cấu hình mới khi policy tăng độ nghiêm.

Vì vậy cần **drift detection**, inventory workload đang chạy, node hardening và hạn chế quyền runtime/host. Không xem admission pass là kết luận forensic rằng node còn nguyên vẹn.

## 12. Ranh giới mạng: API server, CNI và policy giữa Pods

Kubernetes networking có nhiều đường cần phân biệt:

1. User/CI ↔ API server: TLS, identity và RBAC.
2. Kubelet ↔ API server: node identity và authorization.
3. Kubelet/CRI ↔ registry: pull image qua mạng có credential và TLS server verification.
4. Pod ↔ Pod: dataplane CNI, NetworkPolicy và có thể service mesh mTLS.
5. Pod ↔ metadata service/cloud API: network egress và workload identity.
6. Node ↔ node overlay: có thể được mã hóa bằng CNI phù hợp nhưng không tự là app-level mTLS.

**NetworkPolicy** chỉ có hiệu lực như mong đợi khi CNI hỗ trợ và thực thi; Kubernetes object tự thân không bảo đảm isolation. **mTLS** xác thực/đảm bảo tính bí mật đường truyền giữa endpoints theo phạm vi triển khai nhưng không thay AuthorizationPolicy hoặc quyền nghiệp vụ. Namespace không phải tường mạng mặc định.

### 12.1. ClusterIP Service không phải ranh giới bảo mật

Service VIP/DNS giúp discovery và load balancing. Một Service tên `payments.default.svc` không tự cấm Pod trong namespace khác gọi tới. Cần NetworkPolicy, identity tại service mesh hoặc ứng dụng, authz và hạn chế egress phù hợp.

## 13. Bảng đối chiếu một Pod “được bảo vệ nhiều lớp”

Ví dụ Pod app Linux chỉ xử lý HTTP ở port cao và không cần Kubernetes API:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: boundary-probe
  namespace: boundary-lab
  labels:
    app: boundary-probe
spec:
  serviceAccountName: boundary-viewer
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

**Ý nghĩa và giới hạn:**

- Non-root, NNP, drop ALL, seccomp và rootfs read-only giới hạn runtime.
- `automountServiceAccountToken: false` giảm việc mang credential API vào process không cần.
- Không host namespaces, không hostPath, không runtime socket.
- Resources giúp giới hạn áp lực tài nguyên nhưng không chặn mọi kiểu DoS.
- Image tag dùng **chỉ cho lab**; production cần digest đã kiểm tra và policy supply chain.
- Pod YAML **không tự** xác nhận node sạch, runtime an toàn, NetworkPolicy đang enforce hay kết quả signature verification.
- SA được khai báo để phục vụ lab RBAC nhưng Pod không được mount token; RoleBinding không đồng nghĩa Pod app dùng credential đó trong ví dụ này.

## 14. Lab A — Chứng minh ranh giới API server với RBAC và Pod Security

**Mục tiêu:** thấy được sự khác nhau giữa “có quyền tạo/đọc một object” và “được chạy container có quyền cao”. Lab dùng namespace riêng, ServiceAccount ít quyền, Pod non-root và một negative test **chỉ chạy server-side dry-run**.

**Điều kiện:** Kubernetes cluster thử nghiệm có Linux node, `kubectl` và khả năng kéo BusyBox; người chạy có quyền tạo namespace, Role/RoleBinding, ServiceAccount và Pod. Bài tập impersonation cần quyền `impersonate`; nếu không có, bỏ qua bước tương ứng thay vì xin `cluster-admin` chỉ để demo.

### Bước 1 — Tạo namespace thử nghiệm và bật enforcement

```bash
# Chỉ tạo namespace mới trong cluster lab. Nếu đã tồn tại do người khác
# quản lý, KHÔNG tiếp tục sửa labels của namespace đó.
kubectl create namespace boundary-lab

kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace boundary-lab --show-labels
```

**Kỳ vọng:** các labels xác nhận namespace được gán `enforce=restricted`. Muốn chứng minh **thực thi**, vẫn cần negative test ở bước 5. Nếu cluster không bật PSA hoặc có admission exemption, nhãn có thể không tạo hiệu ứng từ chối như mong đợi.

### Bước 2 — Tạo ServiceAccount và Role hạn chế

Lưu manifest sau thành `boundary-rbac.yaml` trên **máy lab của người học**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: boundary-viewer
  namespace: boundary-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pods-reader
  namespace: boundary-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: viewer-pods-reader
  namespace: boundary-lab
subjects:
  - kind: ServiceAccount
    name: boundary-viewer
    namespace: boundary-lab
roleRef:
  kind: Role
  name: pods-reader
  apiGroup: rbac.authorization.k8s.io
```

Áp dụng:

```bash
kubectl apply -f boundary-rbac.yaml
kubectl -n boundary-lab get serviceaccount,role,rolebinding
```

**Kỳ vọng:** Role chỉ cấp `get/list pods` trong namespace lab, không có `get/list secrets`, `create pods` hoặc `create pods/exec`. Quyền thực tế còn có thể bị ảnh hưởng bởi rolebindings khác trong cluster; lab nên chạy trong cluster cô lập, không tự kết luận chỉ từ một Role YAML.

### Bước 3 — Kiểm tra quyền API bằng impersonation có điều kiện

Chỉ nếu người thực hiện đã có quyền impersonate SA cho mục đích lab:

```bash
kubectl auth can-i get pods \
  --as=system:serviceaccount:boundary-lab:boundary-viewer \
  -n boundary-lab

kubectl auth can-i list secrets \
  --as=system:serviceaccount:boundary-lab:boundary-viewer \
  -n boundary-lab

kubectl auth can-i create pods \
  --as=system:serviceaccount:boundary-lab:boundary-viewer \
  -n boundary-lab
```

**Kỳ vọng trong cluster lab không có RoleBinding rộng khác:** `yes`, `no`, `no`. Nếu lệnh trả `Forbidden: cannot impersonate` thì đó là thiếu quyền của **người kiểm thử**, không phải kết quả `no` của SA; không vượt quyền để lấy kết quả. Nếu quyền thực tế khác kỳ vọng, cần kiểm tra mọi RoleBinding/ClusterRoleBinding được áp dụng và cluster authorizer.

**Lưu ý:** có thể dùng `kubectl auth can-i --list --as=...` khi được phép, nhưng kết quả liệt kê quyền có thể không phản ánh trọn vẹn các authorizers khác trong mọi cluster; kiểm tra điều kiện cụ thể vẫn quan trọng.

### Bước 4 — Tạo Pod baseline đáp ứng Restricted

Lưu Pod YAML ở **mục 13** vào `boundary-probe.yaml` rồi:

```bash
kubectl apply --dry-run=server -f boundary-probe.yaml
kubectl apply -f boundary-probe.yaml

kubectl -n boundary-lab wait \
  --for=condition=Ready pod/boundary-probe --timeout=120s

kubectl -n boundary-lab get pod boundary-probe -o wide
```

**Kỳ vọng:** Pod được API server chấp nhận và chạy. Không cần tạo cluster role rộng hoặc trao quyền `SYS_ADMIN`. Nếu image pull bị lỗi, phân biệt lỗi registry/DNS với admission hoặc runtime.

### Bước 5 — Negative test: Pod privileged bị chặn trước khi chạy

Lưu file `boundary-denied.yaml` trên máy lab:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: boundary-denied
  namespace: boundary-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Chỉ yêu cầu admission xem xét mà **không tạo Pod nguy hiểm**:

```bash
kubectl apply --dry-run=server -f boundary-denied.yaml
```

**Kỳ vọng:** API trả lỗi từ chối vì vi phạm Pod Security Restricted, bao gồm `privileged: true`. Nếu lệnh thành công, điều tra PSA, namespace labels, policy versions/exemptions và các admission controllers. Không dùng `kubectl apply` thật cho file negative này.

**Kết luận lab A:** RBAC trả lời “identity nào được làm gì với object qua API”; PSA/admission trả lời “PodSpec có thỏa chính sách an toàn hay không”. Cả hai là chính sách control-plane trước khi kubelet/runtime thực thi.

## 15. Lab B — Đối chiếu cấu hình API với trạng thái tiến trình trên node

**Mục tiêu:** kiểm chứng runtime enforcement thay vì chỉ đọc YAML. Sử dụng Pod `boundary-probe` đã tạo ở lab A; không yêu cầu shell root của node.

### Bước 1 — Xem PodSpec đã được API chấp nhận

```bash
kubectl -n boundary-lab get pod boundary-probe \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.serviceAccountName}{"\n"}{.spec.automountServiceAccountToken}{"\n"}{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.containers[0].securityContext.capabilities.drop[0]}{"\n"}'
```

**Kỳ vọng:** có tên node, ServiceAccount `boundary-viewer`, `false`, `false` và `ALL`. Đây là bằng chứng cấu hình từ **API server**, chưa phải trạng thái kernel.

### Bước 2 — Quan sát tiến trình qua exec đã được cấp quyền

```bash
kubectl -n boundary-lab exec boundary-probe -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
'
```

**Kỳ vọng với Linux runtime hỗ trợ:**

- UID/GID của process chính là 10001.
- `NoNewPrivs: 1`.
- Các tập capability được drop tương ứng; ví dụ `CapEff` và `CapBnd` bằng 0 trong Pod này.
- Process vẫn chạy được `sleep` dù không có quyền kernel đặc biệt.

Lệnh `kubectl exec` bản thân cần quyền `pods/exec` của **người kiểm thử**; quyền đó không được cấp cho ServiceAccount chỉ có `get/list pods` ở lab. Điều này chứng minh sự khác nhau giữa quyền của user đang thao tác và quyền của SA gán cho Pod.

**Nếu giá trị khác:** kiểm tra PodSpec sau admission, CRI/kernel, OS, runtime defaults, privileged state hoặc lỗi cấu hình. Không cố “sửa” bằng cách bật quyền cao.

### Bước 3 — Kiểm tra root filesystem chỉ đọc

```bash
kubectl -n boundary-lab exec boundary-probe -c app -- sh -ec '
  if (printf "test\n" > /tmp/must-not-write 2>/dev/null); then
    echo "FAIL: unexpected writable root filesystem"; exit 1
  fi
  echo "PASS: root filesystem write denied"
'
```

**Kỳ vọng:** không ghi được vào rootfs. File cần ghi của ứng dụng thật phải dùng volume được giới hạn theo chức năng, không tắt `readOnlyRootFilesystem` một cách vô điều kiện.

### Bước 4 — Kiểm tra node được gán và phạm vi quan sát

```bash
kubectl -n boundary-lab get pod boundary-probe \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl get nodes -o wide
```

Lệnh `get nodes` có thể bị RBAC từ chối trong tài khoản namespace-only; đây là điều bình thường. Không xin cluster-admin chỉ để chạy một bài kiểm tra. Quyền xác minh node-level thuộc quản trị hạ tầng.

### Bước 5 — Điều gì đã được và chưa được chứng minh?

| Kiểm tra | Bằng chứng | Giới hạn |
| --- | --- | --- |
| Namespace enforce Restricted | Label + negative test bị từ chối | Không chứng minh Pod cũ đã được cập nhật |
| ServiceAccount quyền hẹp | `can-i` hoặc SelfSubjectAccessReview | Không bảo vệ node root đã bị chiếm |
| PodSpec cấu hình giảm quyền | Đọc từ API server | Không tự chứng minh CRI/kernel thực thi |
| UID/CapEff/NoNewPrivs | `/proc/1/status` trong container | Không chứng minh kernel không có lỗ hổng |
| Rootfs read-only | Test ghi bị từ chối | Volumes/other mounts vẫn có thể ghi |
| Node được gán | `spec.nodeName` | Không kiểm tra host hardening/CRI socket |
| Image trusted | **Chưa được chứng minh bởi lab** | Cần digest/signature/provenance verification |

**Kết luận lab B:** SecurityContext là yêu cầu khai báo; Linux process state là quan sát thực thi. Hai nguồn bằng chứng cần được đối chiếu.

### Bước 6 — Dọn tài nguyên đúng namespace lab

```bash
kubectl -n boundary-lab delete pod boundary-probe \
  --ignore-not-found

kubectl -n boundary-lab delete rolebinding viewer-pods-reader \
  --ignore-not-found

kubectl -n boundary-lab delete role pods-reader \
  --ignore-not-found

kubectl -n boundary-lab delete serviceaccount boundary-viewer \
  --ignore-not-found

# Chỉ xóa namespace nếu do chính bạn tạo và đã chắc chắn
# không có tài nguyên nào khác đang dùng:
# kubectl delete namespace boundary-lab
```

Không xóa namespace dùng chung, không chạy lệnh dọn tài nguyên trên production và không tạo Pod privileged thật.

## 16. Lab C tùy chọn — Quan sát kubelet và CRI ở node được phép quản trị

**Mục tiêu:** làm rõ có một tầng node/CRI nằm ngoài các quyết định tạo Pod của API server. Lab này **chỉ dành cho người quản trị trên node thử nghiệm được cấp quyền**, và hoàn toàn chỉ đọc. Không SSH hoặc chạy CRI tools trên node sản xuất nếu chưa có quy trình phê duyệt.

### 16.1. Các câu hỏi cần trả lời

1. Kubelet trên node chạy dưới tài khoản/quyền nào và đọc cấu hình nào?
2. Container runtime đang sử dụng là containerd, CRI-O hay cơ chế khác?
3. CRI socket nằm đâu, ownership/mode ra sao và ai có quyền gọi?
4. Kernel đã bật seccomp/LSM nào?
5. Kubelet API có được bảo vệ bằng authentication/authorization/TLS và network ACL không?
6. Node có đang nhận Pods từ mức tin cậy khác nhau cần tách node pool không?

### 16.2. Lệnh chỉ đọc — không áp dụng bừa trên host production

Với quyền operator trên **node lab**:

```bash
# Một số distribution không dùng systemd hoặc tên service khác.
sudo systemctl is-active kubelet

# crictl phải được cấu hình cho đúng CRI endpoint.
sudo crictl info

# Quan sát các pod sandboxes và containers, không thay đổi trạng thái.
sudo crictl pods
sudo crictl ps

# Kiểm tra socket chỉ bằng thông tin file mode/owner.
# Thay <ACTUAL_CRI_SOCKET> bằng đường dẫn được quản trị xác nhận.
# stat -c '%U:%G %a %n' <ACTUAL_CRI_SOCKET>
```

**Không sao chép toàn bộ output `crictl inspect`, environment, mount paths hoặc runtime config lên ticket công khai**: chúng có thể chứa thông tin về Secrets, registry endpoints, host paths hoặc dữ liệu hạ tầng.

Thông số và output của `crictl` thay đổi theo phiên bản/endpoint; không tự tìm và kết nối thử mọi Unix socket. Nếu không có quyền node, ghi `NOT_RUN (operator-only)` và tiếp tục bài học — không cố leo quyền.

### 16.3. Điều kiện kết luận

Có thể ghi lại runtime type, trạng thái kubelet, danh sách sandbox/containers và phương thức bảo vệ socket. **Không** tuyên bố node an toàn chỉ vì kubelet đang `active`. Cần thêm hardening checklist, patch state, authz config, network ACL, OS audit và security agent telemetry theo quản trị vận hành.

## 17. Pod Security, kubelet và node khi bị khai thác: tình huống thực tế

### Kịch bản A — Người dùng có quyền tạo Pods nhưng không được đọc Secrets

Một developer có `create pods` nhưng không có `get secrets`. Developer tìm cách tạo Pod dùng ServiceAccount có quyền rộng hoặc mount Secret mà họ không có quyền đọc API.

**Phân tích:** Quyền tạo Pod có thể mở ra cách tiếp cận dữ liệu/identity khác qua workload, tùy admission, SA binding, secret names và chính sách cluster. Cần hạn chế đặc quyền Pod, quyền dùng SA nhạy cảm, Secret mounts và namespace boundaries; không dựa vào `get secrets: no` như bảo đảm đầy đủ.

### Kịch bản B — Một Pod có `privileged: true`

Pod chạy trong namespace có PSA `warn=restricted` nhưng không có enforce; lệnh tạo Pod vẫn có thể thành công và runtime cấp quyền rộng.

**Phân tích:** cảnh báo không tự ngăn thao tác. Bật enforce phù hợp, kết hợp policy kiểm soát quyền trên mọi container, phát hiện drift và giới hạn những exception được phê duyệt.

### Kịch bản C — Mount socket runtime ở chế độ read-only

Một build job mount `/var/run/docker.sock:ro` để “chỉ liệt kê image”. Người vận hành tin rằng host được bảo vệ vì mount read-only.

**Phân tích:** Unix socket vẫn cho phép gọi API nếu process được phép kết nối; cần bỏ mount, dùng builder cô lập hoặc proxy có kiểm soát quyền riêng. Không coi read-only mount là ACL theo HTTP/CRI operations.

### Kịch bản D — Node đã bị chiếm nhưng RBAC của Pod rất nhỏ

Một attacker đạt root trên node chứa nhiều workloads. RBAC của Pod `reporting` chỉ có `get pods`.

**Phân tích:** Node-level quyền và access path khác với SA RBAC; attacker có thể quan sát/sửa file/process/memory/runtime của các Pod trên node trong phạm vi khả năng host. Cần coi node nghi compromise, cô lập, rotate affected secrets và reprovision node theo runbook. Pod RBAC nhỏ không đủ cứu node đã mất kiểm soát.

### Kịch bản E — Static Pod nằm ngoài admission thông thường

Một người có quyền sửa node-local static Pod manifest đưa cấu hình nguy hiểm vào file trên host. PSA đang enforce trên namespace thông thường.

**Phân tích:** Kubelet xử lý static Pod trên node, không cần request tạo Pod theo luồng API bình thường. Bảo vệ host files/SSH/root access, audit thay đổi và giới hạn ai quản trị nodes.

### Kịch bản F — NetworkPolicy YAML đã apply nhưng Pod vẫn gọi được mọi namespace

CNI trên cluster không hỗ trợ hoặc chưa enforce NetworkPolicy; đội phát triển dựa vào việc policy object tồn tại.

**Phân tích:** Bằng chứng cần là **negative connectivity tests** và telemetry của dataplane. Kubernetes API chỉ lưu object policy, không tự biến nó thành firewall kernel.

### Kịch bản G — Admission verify image nhưng tag bị retarget

Hệ thống verify `orders:prod` tại thời điểm T0, tag sau đó đổi digest và kubelet pull image khác tại T1.

**Phân tích:** Cần pin digest đã kiểm chứng, kiểm soát tag immutability/registry và đảm bảo deploy đúng đối tượng đã được xác thực. Admission pass không bù được race khi dùng mutable tags.

## 18. Kiểm tra kubelet/node và vai trò của các control-plane components khác

### 18.1. Không chỉ có API server

Control plane còn có scheduler, controller manager và etcd, có thể có cloud-controller-manager hoặc các operators. Mỗi thành phần có danh tính/credential và quyền khác nhau. Việc một controller được cấp quá nhiều quyền có thể dẫn đến tác động cluster-wide dù API server và RBAC vận hành đúng theo policy đã cấp.

**Nguyên tắc:** phân quyền, bảo vệ credentials, cập nhật và audit **mọi controller/operator có quyền**, không chỉ API server.

### 18.2. Kubelet serving certificate và node client certificate

- **Client certificate** của kubelet dùng khi kubelet gọi API server theo node identity.
- **Serving certificate** của kubelet giúp client xác minh kubelet HTTPS endpoint nếu sử dụng TLS serving.

Không nhầm hai loại. Khi monitoring hệ thống scrape Kubelet API, phải kiểm tra đúng serving CA/cert/hostname; không khắc phục cert lỗi bằng việc tắt TLS verification.

### 18.3. Node isolation và scheduling

Taints/tolerations, node affinity, RuntimeClass và node pools có thể giúp đặt workload theo mục đích vận hành hoặc phân tầng tin cậy. Nhưng:

- Toleration không phải bằng chứng service đáng tin; một user có quyền chỉnh PodSpec có thể thêm toleration nếu không bị admission kiểm soát.
- Node label nhạy cảm phải được bảo vệ khỏi việc node tự gắn nhãn để thu hút workload.
- RuntimeClass có thể chọn sandbox kiểu khác theo cluster cấu hình, nhưng phải verify sandbox thật đang chạy.
- Với workload đa tenant không tin cậy, cân nhắc node pool tách biệt, sandbox runtime mạnh hơn hoặc boundary VM theo threat model.

Không tự gọi namespace là “cách ly bảo mật như VM”.

## 19. Kiểm soát supply chain từ registry tới node

Container supply-chain security thuộc nhiều tầng khác nhau:

| Giai đoạn | Cơ chế | Liên quan tới ranh giới bài học |
| --- | --- | --- |
| Source/build | Protected branches, reproducible build, SLSA provenance | Ngăn image không rõ nguồn được phát hành |
| Registry | IAM, immutable tags, retention, TLS, image digest | Kubelet pull từ nguồn được kiểm soát |
| CI/gate | CVE/secret scans, SBOM, ký xác minh | Bổ sung quyết định trước deploy |
| Admission | Chặn digest không được phép, yêu cầu Pod securityContext | API server áp chính sách object |
| Kubelet/CRI | Pull đúng digest, dựng sandbox theo PodSpec | Kết nối control-plane intent với execution |
| Kernel/node | Namespaces/cgroups/seccomp/LSM/host security | Bảo vệ process thực tế |
| Runtime monitoring | Syscall telemetry, process/file/network events, audit | Phát hiện drift và hành vi sau khi Pod chạy |
| Incident response | Cô lập Pod/node, thu hồi credential, khôi phục | Xử lý khi một ranh giới đã bị xuyên qua |

**Không đồng nhất** “runtime đã pull được image” với “image đã đạt kiểm chứng chữ ký/provenance”. Một số giải pháp tích hợp verifier ở admission/registry/plugin, nhưng đó là tính năng **phải được cấu hình và kiểm chứng**, không phải bảo đảm mặc định của CRI.

## 20. Quan sát bảo mật và các tín hiệu đáng cảnh báo

| Tầng | Bằng chứng | Dấu hiệu cảnh báo |
| --- | --- | --- |
| API server | Audit logs, auth failures, denied RBAC/admission | Tăng `create roles/rolebindings`, `impersonate` hoặc `pods/exec` bất thường |
| Admission | PSA violations, webhook deny/errors | Policy bypass, enforce bị hạ thành warn, webhook fail-open ngoài ý muốn |
| Kubelet | Node conditions, kubelet logs/metrics, cert expiry | Kubelet API exposed, auth failures, certificate/rotation lỗi |
| Runtime | CRI events/containers, sandbox config, image digests | Container không có trong inventory API, socket được truy cập bất thường |
| Node OS | Kernel/audit/LSM/seccomp/EDR telemetry | Host process mới lạ, sửa kubelet config, thay runtime binaries |
| Network | CNI policy verdicts, flow logs, mTLS identity | Traffic bypass default-deny hoặc egress tới metadata endpoint |
| Secrets | API access audit, projection/rotation, key inventory | Pod/node đọc Secrets ngoài phạm vi công việc |
| Storage | HostPath/volume mounts, snapshots, encryption status | Mount host sockets, dữ liệu nhạy cảm vào logs/host files |

**Không log nguyên credential hoặc Secret value** vào hệ thống giám sát. Các cảm biến syscall/host thường cần đặc quyền cao; phải giới hạn quyền chính sensor, lưu dữ liệu an toàn và không triển khai privileged agents không kiểm soát.

### 20.1. Phân biệt tín hiệu và kết luận

- Pod status `Running`: tiến trình/container được runtime báo chạy; **không chứng minh** nguồn image đáng tin.
- Pod Security label `restricted`: thể hiện intent/policy scope; **không chứng minh** policy đã chặn một yêu cầu xấu, cần negative test.
- `CapEff=0`: process hiện không có effective capabilities; **không chứng minh** kernel không có lỗi hoặc SA token không bị lộ.
- Kubelet service `active`: agent đang chạy; **không chứng minh** TLS/authz và node integrity.
- CNI NetworkPolicy object tồn tại: desired policy; **không chứng minh** dataplane đã enforce.

Mỗi kết luận cần ít nhất một phép thử hoặc quan sát **đúng tầng** của mình.

## 21. Quy trình ứng phó khi nghi node hoặc kubelet bị chiếm

Khác với việc một Pod đơn lẻ bị khai thác, **nghi node compromise** có thể ảnh hưởng tới toàn bộ workload trên node đó.

1. **Khoanh vùng:** ghi nhận node name/UID, Pods đang được gán, image digests, thời gian và security events; bảo vệ chứng cứ theo quy định.
2. **Ngừng xếp workload mới:** cân nhắc `cordon` node theo runbook, phối hợp capacity/SLO với đội vận hành.
3. **Cô lập theo threat model:** hạn chế mạng, quyền management, runtime socket và các đường đăng nhập bị nghi lộ. Không tùy tiện drain trước khi giữ evidence cần thiết.
4. **Điều tra:** kiểm tra node OS/kubelet/runtime logs, processes, host mounts, certificates, kubelet API access và sự kiện bất thường.
5. **Giảm blast radius:** thu hồi/rotate node credentials, ServiceAccount tokens/Secrets và các key mà Pods trên node có thể đọc, theo khả năng thu hồi và mức độ ảnh hưởng.
6. **Phục hồi bằng node sạch:** ưu tiên rebuild/reprovision từ image chuẩn đã kiểm chứng, không dựa vào việc xóa một process lạ rồi tuyên bố node an toàn.
7. **Xác minh lại:** kiểm tra workload rescheduled, image digests, network policies, certificate trust, admission và runtime security context.
8. **Rút kinh nghiệm:** giảm hostPath/privileged, tách node pool, bổ sung phát hiện, kiểm thử và quyền hẹp.

Các thao tác cordon/drain, rotate credentials hoặc xóa node ảnh hưởng availability; phải thực hiện bởi operator được phép trên môi trường phù hợp, không làm theo lab trong cluster production.

## 22. Checklist baseline bảo vệ bốn ranh giới

### API server và control plane

- [ ] API server chỉ truy cập được qua kênh được phép, TLS certificate được xác minh.
- [ ] Authentication và RBAC/authorizers được quản trị, hạn chế quyền `impersonate`/`bind`/`escalate`.
- [ ] ServiceAccounts có quyền tối thiểu; Pods không cần API thì không tự mount SA token.
- [ ] Pod Security Admission ở mức enforce phù hợp, không chỉ warn/audit.
- [ ] Admission verifier kiểm tra image digest/signature/provenance và PodSpec theo yêu cầu sản phẩm.
- [ ] Webhook fail-open/fail-closed có quyết định có kiểm toán, không âm thầm bỏ policy production.
- [ ] API audit bật, bảo vệ logs và không ghi nội dung Secret.
- [ ] Etcd/Secret encryption at rest, backup và KMS/key rotation có chủ sở hữu.

### Kubelet và node identity

- [ ] TLS bootstrap/rotation, node identity và CSR approval được kiểm soát.
- [ ] Node authorizer và NodeRestriction được kiểm tra bật theo cấu hình cluster phù hợp.
- [ ] Kubelet HTTPS endpoint có authn/authz và network ACL; không mở anonymous/read-only API nguy hiểm.
- [ ] Không để kubelet cert, client credentials hoặc host management endpoint lộ cho workload.
- [ ] Static Pod manifests trên node được bảo vệ, audit thay đổi và hạn chế quyền host.
- [ ] Có giám sát node Ready/NotReady, kubelet errors, cert expiration và access anomalies.

### Runtime và container process

- [ ] CRI/runtime được hỗ trợ, vá lỗi và có socket permissions phù hợp.
- [ ] Không mount Docker/containerd/CRI-O sockets vào Pods/CI jobs không đáng tin.
- [ ] Container app chạy non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`.
- [ ] Seccomp profile và AppArmor/SELinux được cấu hình, kiểm thử trên node thật.
- [ ] Root filesystem read-only nếu workload tương thích; chỉ mount writable paths cần thiết.
- [ ] Không có privileged/hostPID/hostNetwork/hostPath ngoài ngoại lệ được duyệt.
- [ ] Image được pin digest đã xác minh; registry credentials/permissions tối thiểu.
- [ ] Runtime monitoring thu thập process/file/network events phù hợp và có kế hoạch response.

### Node, network và vận hành

- [ ] Node OS/kernel/kubelet/CRI được patch, harden và theo dõi cấu hình.
- [ ] Node pools được tách theo mức tin cậy; labels/taints/tolerations không mở đường tự chọn host nhạy cảm.
- [ ] NetworkPolicy được CNI enforce và đã được kiểm thử từ workload không được phép.
- [ ] Lưu lượng service-to-service có TLS/mTLS và authorization khi threat model yêu cầu.
- [ ] Node/Pod có requests/limits/quota và giám sát DoS, OOM, disk pressure.
- [ ] Host files, kubelet dirs, backups, volume mounts và credential stores được giới hạn truy cập.
- [ ] Runbook ứng phó node compromise, workload credential leak và credential rotation được thử trên lab.
- [ ] Chính sách áp dụng cả Pod do controller/operator tạo, init/sidecar và ephemeral containers.

## 23. Tự đánh giá bằng tình huống ngắn

1. Người dùng có quyền `create pods` nhưng không có `get secrets`. Vậy đã chắc không thể tiếp cận mọi Secret trong namespace chưa?
2. Vì sao Pod Security Admission không bảo vệ trực tiếp các static Pods được kubelet đọc từ local manifest?
3. Kubelet và API server sử dụng credential/danh tính khác nhau nhằm mục đích gì?
4. CRI có tự động kiểm tra mọi image signature/SBOM không?
5. Nếu một Pod `runAsNonRoot` nhưng mount runtime socket, ranh giới nào vẫn có nguy cơ bị phá?
6. Namespace có NetworkPolicy YAML nghĩa là đã có network isolation chưa?
7. Vì sao `kubectl auth can-i get secrets --as=...` có thể báo `Forbidden: cannot impersonate` và phải hiểu kết quả đó ra sao?
8. Khi API server không hoạt động, một Pod đang chạy có chắc dừng ngay không?
9. Nếu trong process có `CapEff=0`, đã chứng minh node/kubelet an toàn chưa?
10. Vì sao node compromise nghiêm trọng hơn một lỗi RBAC đơn lẻ trong Pod?
11. Khi policy từ `warn` đổi thành `enforce`, các Pod trước đó có tự bị sửa để đạt chuẩn không?
12. Đâu là ba nguồn chứng cứ cần kết hợp để khẳng định Pod giảm quyền: YAML khai báo, trạng thái API sau admission, hay Linux process state?

**Đáp án gợi ý:** (1) chưa, vì tạo Pod có thể mở đường gián tiếp tùy policy; (2) chúng do node-local kubelet quản lý ngoài request API thường; (3) tách quyền operator và quyền node; (4) không mặc định; (5) Pod ↔ runtime/node; (6) không, phải CNI enforce; (7) user kiểm thử không có quyền impersonate, không phải quyết định RBAC của SA; (8) không nhất thiết; (9) không; (10) node có quyền rộng với các Pods trên nó; (11) không mặc định; (12) cần đối chiếu cả ba, đặc biệt runtime process state.

## 24. Tài liệu chuẩn để đối chiếu khi vận hành

Các nguồn chính thức hữu ích khi kiểm tra phiên bản Kubernetes đang dùng:

- [Kubernetes: Components](https://kubernetes.io/docs/concepts/overview/components/) — kiến trúc control plane và node components.
- [Kubernetes: Controlling Access to the Kubernetes API](https://kubernetes.io/docs/concepts/security/controlling-access/) — authentication, authorization và admission.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Role, ClusterRole và binding.
- [Kubernetes: Using Node Authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/) — mô hình quyền của node.
- [Kubernetes: NodeRestriction Admission Plugin](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/#noderestriction) — giới hạn danh tính kubelet.
- [Kubernetes: Kubelet Authentication/Authorization](https://kubernetes.io/docs/reference/access-authn-authz/kubelet-authn-authz/) — kiểm soát Kubelet API.
- [Kubernetes: Container Runtime Interface](https://kubernetes.io/docs/concepts/architecture/cri/) — giao tiếp kubelet ↔ CRI.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) và [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — Baseline/Restricted và labels enforce/warn/audit.
- [Kubernetes: Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID, capabilities, seccomp và NNP.
- [Kubernetes: Static Pods](https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/) — kubelet quản lý static Pods.
- [Kubernetes: Encrypt Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) — mã hóa Secret/object trong storage.
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — khả năng thực thi tùy CNI.

Tham chiếu thêm tới tài liệu CRI/containerd/CRI-O, Linux kernel và chính sách node hardening **đúng phiên bản** của hạ tầng đang chạy. Không dùng một ví dụ lab làm bằng chứng rằng mọi distribution có cùng default configuration.

## 25. Ghi nhớ

**API server bảo vệ đường vào Kubernetes API; kubelet là agent có quyền thực thi Pod trên node; CRI/container runtime chuyển PodSpec thành containers; node và kernel áp dụng cô lập thật.** RBAC, admission, ServiceAccount, image verification, Linux securityContext, CNI/network policy và node hardening là **những ranh giới bổ trợ chứ không hoán đổi được**. Một ứng dụng đạt baseline cần cả cấu hình khai báo đúng, policy được thực thi, runtime state phù hợp và host/node đáng tin. Khi một ranh giới bị xuyên qua — đặc biệt runtime socket hoặc node root — phải mở rộng phạm vi điều tra sang các Pods và credentials mà thành phần đó có thể tiếp cận, không chỉ nhìn kết quả API/RBAC trước đó.
