# Ranh giới giữa container, Pod, namespace và cluster

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Ranh giới Kubernetes  
> **Bài:** Ranh giới giữa container, Pod, namespace và cluster  
> **Trọng tâm:** Hiểu phạm vi cô lập, quyền truy cập và nguy cơ lan truyền từ một container bị xâm nhập đến Pod, Kubernetes Namespace, node và cluster.

## 1. Tình huống mở đầu, mục tiêu và cách học

Giả sử một ứng dụng xử lý ảnh trong namespace `team-a` bị khai thác lỗi remote code execution. Ứng dụng chạy trong một container của Pod có thêm sidecar ghi telemetry. Pod dùng ServiceAccount, mount một ConfigMap và kết nối với database trong namespace `data`. Cluster còn có workload của `team-b` trên cùng một worker node.

Có bốn câu hỏi khác nhau:

1. Kẻ tấn công đã điều khiển **process trong container** thì có thể làm gì với các network sockets, files, capabilities và credentials có sẵn?
2. Có thể gọi sidecar qua `localhost`, dùng volumes chung hoặc ảnh hưởng trạng thái **Pod** không?
3. Có thể đọc Secrets, gọi Services, tạo workloads hoặc sửa resources trong **Kubernetes Namespace khác** không?
4. Có thể lợi dụng quyền node, Kubernetes API, cloud identity hoặc cấu hình cluster-wide để tác động toàn **cluster** không?

Điểm quyết định: **container → Pod → Kubernetes Namespace → cluster không phải bốn lớp tường kín tự động lồng nhau**. Đây là các phạm vi cô lập và quản lý **khác loại**: kernel namespaces/cgroups, Pod network/IPC/shared volumes, API object scoping/RBAC và trust boundary của cluster control plane, worker nodes, storage, networking, identity.

Sau khi học, người học có thể:

- Phân biệt **Linux namespace** với object **Kubernetes Namespace**, tránh nhầm chữ “namespace”.
- Nhận biết process nào chia sẻ network, IPC, PID, filesystem, volumes và credentials ở **container**, **Pod**, **node**.
- Phân tích `localhost` của Pod, sidecar, init container, shared volumes và ServiceAccount.
- Xác định những resources **namespaced** (Pod, Deployment, Secret, RoleBinding, NetworkPolicy, PVC) và **cluster-scoped** (Node, Namespace, PV, StorageClass, CRD, ClusterRole).
- Phân biệt RBAC `Role`/`RoleBinding` và `ClusterRole`/`ClusterRoleBinding`; phát hiện cross-namespace/cluster-wide grants.
- Hiểu tại sao Namespace không tự tạo network segmentation, Secret isolation tuyệt đối, encryption hoặc strong multi-tenancy.
- Áp dụng Pod Security Admission (PSA), `Restricted`, `securityContext`, default-deny NetworkPolicy, quotas và least-privilege ServiceAccounts.
- Nhận diện đường nâng quyền từ quyền tạo Pod tới Secrets trong cùng namespace, từ privileged/hostPath tới node và từ node/operator tới cluster.
- Biết giới hạn của sandbox runtime, node pools riêng và cluster riêng đối với những tenant không tin nhau.
- Thiết kế 8 bài lab read-only/tabletop hoặc chỉ áp dụng trong namespace lab được cấp phép, có ma trận negative tests.
- Ghi bằng chứng từ Pod spec, effective runtime, API authorization, network policy và audit logs mà **không đọc Secret values thật**.

**Phạm vi:** Linux containers trong Kubernetes là ví dụ chính; Windows Pods, container runtimes, CNI/CSI và Kubernetes versions có khác biệt cần tra theo môi trường. Một số manifests chỉ là **policy design examples**, không nên áp vào production nguyên văn.

**An toàn lab:** Chỉ chạy lệnh `kubectl` trong context/namespace được phép. Không tự tạo privileged/hostPID/hostNetwork Pods, không mount host paths, không đọc Secrets ngoài phạm vi, không thử container escape, không chạy port scans trái phép hoặc thay đổi cluster-level RBAC/PSA trong production.

## 2. Bản đồ bốn ranh giới

```mermaid
flowchart TD
    CLUSTER["Cluster: API server, etcd, controllers, nodes, CNI/CSI, identities"]
    CLUSTER --> NODE["Worker Node A: shared Linux kernel / kubelet / runtime"]
    CLUSTER --> NODE2["Worker Node B: shared Linux kernel"]
    NODE --> PODA["Pod A in Kubernetes namespace team-a"]
    NODE --> PODB["Pod B in Kubernetes namespace team-b"]
    PODA --> C1["App container: process/fs isolation"]
    PODA --> C2["Sidecar: process/fs isolation"]
    PODA --> PNET["Shared Pod IP, ports, localhost, IPC, selected volumes"]
    C1 --> PNET
    C2 --> PNET
    NODE2 --> PODC["Pod C in namespace data"]
    API["Kubernetes Namespace: API object scope / policies"] -.-> PODA
    API -.-> PODB
    API -.-> PODC
```

Sơ đồ **không có nghĩa Pod trong hai Kubernetes Namespaces được kernel tách trên node**. Các namespace ở đây là tổ chức resources **trong một API server**, có thể có Pods đặt chung node, chung CNI, storage drivers và cloud IAM boundary.

### 2.1. Bảng nhanh

| Mức | Đơn vị | Chia sẻ mặc định đáng chú ý | Không tự bảo vệ khỏi |
|---|---|---|---|
| **Container** | Một Linux process group trong OCI container | Host Linux kernel; một số Pod namespaces/volumes | Kernel bugs, quá nhiều capabilities, process có credential |
| **Pod** | Đơn vị scheduling, một hoặc nhiều containers | Network namespace/IP, ports, localhost, IPC, selected volumes; có thể shared PID nếu bật | Sidecar compromise, shared-volume abuse, SA token misuse |
| **Kubernetes Namespace** | Phạm vi tên/API resources trong một cluster | Shared cluster API, scheduler, nodes, CNI, services/DNS | Cross-namespace network, overly broad RBAC, node compromise |
| **Cluster** | Control plane + workers + integrations | Cluster-wide policies, CRDs, admin/IAM, nodes, storage/network plugins | Cloud-account compromise, shared infrastructure, misconfigured federation |

### 2.2. Ranh giới nào chặn điều gì?

- **Kernel isolation**: Linux namespaces, cgroups, capabilities, seccomp và LSM giảm quyền của container processes.
- **Pod co-location**: containers trong cùng Pod được thiết kế để cộng tác; một số tài nguyên **cố ý chia sẻ**.
- **API authorization**: RBAC và admission kiểm người/ServiceAccount có thể tạo, đọc hay sửa Kubernetes objects nào.
- **Network dataplane**: CNI và NetworkPolicy kiểm liên lạc Pod-to-Pod; Kubernetes Namespace không tự chặn packet.
- **Storage boundary**: PVC, PV, CSI, fsGroup/DAC, SELinux/AppArmor, Secret mounts và encryption.
- **Node/cluster trust**: kubelet, runtime socket, cloud IAM, controllers, webhooks, API server, etcd, audit.

## 3. Hai khái niệm “namespace” không giống nhau

### 3.1. Linux namespaces

Linux kernel hỗ trợ các không gian tên để cô lập góc nhìn resources:

| Linux namespace | Cô lập điển hình | Liên quan tới container |
|---|---|---|
| `pid` | PIDs/process visibility | Process trong container chỉ thấy các PIDs theo namespace |
| `net` | Network interfaces, routes, ports, localhost | Các containers cùng Kubernetes Pod thường dùng chung `net` |
| `mnt` | Mount points và filesystem view | Container rootfs/mounts có thể khác nhau |
| `ipc` | System V/POSIX IPC resources | Containers trong Pod có thể cộng tác qua IPC |
| `uts` | Hostname/domainname | Pod hostname/identity tùy cấu hình |
| `user` | UID/GID maps, capabilities scoped by namespace | Rootless/UserNamespaces có semantics riêng |
| `cgroup` | Cgroup namespace view | Không thay cgroups accounting/enforcement |
| `time` | Time namespace offsets khi hỗ trợ | Không mặc định là cơ chế kiểm đồng hồ hệ thống cấp cluster |

Mỗi loại có semantics kernel riêng; không vì có PID namespace mà không thể gọi Kubernetes API, không vì mount namespace mà Secret token trong mounted volume được bảo vệ khỏi app có quyền đọc nó.

### 3.2. Kubernetes Namespace

`apiVersion: v1, kind: Namespace` là **object trong Kubernetes API**, dùng cho logical grouping/scoping tên, RBAC namespaced bindings, policies/quotas. Nó **không tạo Linux kernel namespace** cho mọi process thuộc Namespace đó.

Đối chiếu:

```text
Kubernetes Namespace team-a:
  Deployment/api
  Pod/api-abc
  Secret/app-config
  Service/api

Kubernetes Namespace team-b:
  Deployment/api
  Pod/api-xyz
  Secret/app-config
  Service/api
```

Hai `Deployment/api` và hai `Secret/app-config` có thể cùng tên vì thuộc scopes khác nhau, nhưng Pods `team-a` và `team-b` vẫn có thể được schedule **trên cùng Linux node** và nói chuyện mạng nếu CNI policies cho phép.

### 3.3. Một câu ghi nhớ

> Linux namespaces cô lập **góc nhìn tài nguyên kernel** của processes. Kubernetes Namespaces cô lập **phạm vi tên và chính sách quản trị của API resources**. Chúng không thay nhau.

## 4. Ranh giới container: tiến trình được cô lập bằng gì?

### 4.1. Container không phải máy ảo đầy đủ

Một Linux container chạy các processes trên **kernel của worker node**. Container runtime (containerd/CRI-O qua OCI runtime như runc/crun, hoặc sandbox runtime khác) thiết lập namespaces, filesystem mounts, capabilities, seccomp, cgroups và các controls hỗ trợ.

Một RCE trong process có thể:

- Đọc những files/volumes/credentials process đang có quyền.
- Mở network connections nếu policy cho phép.
- Tạo child processes trong limits.
- Gọi các syscalls được kernel/seccomp cho phép.
- Gọi Kubernetes API nếu có token và network route/RBAC phù hợp.

Nó không mặc nhiên có host root. Tuy nhiên, nếu được cấp privileged rights, host paths hoặc runtime socket, rủi ro tăng mạnh.

### 4.2. Cấu hình giảm đặc quyền

```yaml
# Trích đoạn Pod/container securityContext — chỉ review.
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
      securityContext:
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Mẫu chưa đủ để triển khai production: process phải chạy được UID/readonly rootfs; cần kiểm mọi init/sidecars, probes, resource limits, volume permissions, LSM, admission và image signature/SBOM/CVEs.

### 4.3. Kiểm soát nào cản đường tấn công nào?

- `runAsNonRoot`/UID/GID: giới hạn DAC rights và giảm phụ thuộc root.
- `allowPrivilegeEscalation: false`: yêu cầu no-new-privileges theo runtime semantics; không hủy quyền đã có.
- `capabilities.drop: ["ALL"]`: giảm Linux capabilities, nhưng không vô hiệu mọi kernel API.
- `seccompProfile`: hạn chế syscalls; không phải path firewall.
- AppArmor/SELinux: MAC policy cho process và files/objects, tùy node.
- Read-only rootfs: chặn ghi root filesystem mount, không chặn ghi writable volumes.
- Limits/cgroups: giảm resource exhaustion, không xác thực app user.
- Image digest/signatures: chứng minh artifact/issuer theo policy, không quyết định runtime permissions.

### 4.4. Container escape có thể vượt qua mức này

Kernel/runtime vulnerability hoặc quá nhiều quyền có thể cho attacker ra khỏi container namespace và tiếp cận node. Khi đó blast radius không còn là một container; node có thể chứa nhiều Pods từ nhiều Kubernetes Namespaces. Đây là lý do có node isolation/sandboxing và kernel patching, không chỉ RBAC.

## 5. Ranh giới Pod: những gì được chia sẻ giữa containers?

### 5.1. Pod là đơn vị placement và lifecycle

Một Pod có thể có một hoặc nhiều **app containers**, init containers và native sidecars; kubelet chạy chúng trên **cùng node**. Pod là unit mà Kubernetes scheduler đặt lên node. Các container trong Pod chia sẻ một số resources để hỗ trợ mô hình "closely coupled" processes.

### 5.2. Bảng chi tiết

| Tài nguyên | Hai containers cùng Pod chia sẻ? | Lưu ý bảo mật |
|---|---|---|
| Network namespace/IP/interfaces/ports | **Có**, trong mô hình mặc định | Sidecar có thể gọi app `127.0.0.1:port`; port collisions |
| Linux IPC namespace | **Thường có** theo Pod sandbox model | Shared memory/IPC, IPC policy phụ thuộc runtime |
| PID namespace/process tree | **Không mặc định cùng view**, khi bật `shareProcessNamespace: true` thì chia sẻ | Có thể tăng process visibility; ptrace còn phụ thuộc UID/caps/LSM |
| Container image rootfs | **Không**, mỗi container có rootfs riêng | Không tự thấy files image của sibling |
| Volumes | **Chỉ khi cùng volume được mount** | Shared mutable files, sockets, credentials |
| ServiceAccount identity | **Pod-level** `serviceAccountName` | Workload identity gắn Pod; token automount thường hiện trong containers |
| Secret/ConfigMap volume | Chỉ nơi được khai mount/env | Có thể vô tình share bằng volumes/env; không mặc định mọi secrets được mount |
| CPU/memory limits | Có per-container và Pod-/node-level accounting | Noisy neighbor vẫn có thể xảy ra |
| SecurityContext | Pod defaults và per-container overrides | Một sidecar có quyền rộng có thể thành mắt xích yếu |
| Node kernel và kubelet | **Có**, chung node | Cross-Pod risk nếu node bị compromise |

### 5.3. `localhost` là của Pod, không của từng container

```text
Pod image-pipeline:
  app container:    127.0.0.1:8080 (HTTP API)
  metrics sidecar:  127.0.0.1:9090 (metrics)
  log sidecar:      127.0.0.1:8125 (UDP)

All share PodIP and network namespace.
```

Nếu metrics sidecar đã bị chiếm và API bind `127.0.0.1:8080`, sidecar có thể **kết nối local** API trong cùng Pod, dù API không công bố Service/Ingress. “Chỉ listen localhost” là giới hạn **ra khỏi Pod**, không phải bảo vệ khỏi các containers cùng Pod.

### 5.4. Port collision

Hai containers cùng Pod không thể cùng bind `0.0.0.0:8080/tcp` trên cùng address family nếu không có cơ chế socket sharing đặc biệt. Khác Docker containers thuộc hai network namespaces riêng, Pod containers dùng chung port namespace nên thiết kế listener tránh conflict.

### 5.5. Sidecar là một phần threat model

Sidecar có thể:

- Đọc traffic ứng dụng nếu được cấu hình proxy/loopback.
- Nhìn/tạo shared files trong `emptyDir` hoặc PVC.
- Có token của Pod ServiceAccount tùy automount.
- Có capabilities/volumes khác app nếu cấu hình riêng.
- Đưa thêm image dependencies/CVEs/runtime plugins vào Pod.
- Can thiệp uptime/readiness/data plane.

Đừng gộp “app image đã ký” thành “toàn Pod đã an toàn”; inventory **mọi** init, native sidecar, injected sidecar, ephemeral containers và image digests.

## 6. PID visibility, shareProcessNamespace và quyền ptrace

### 6.1. Mặc định PID isolation giữa containers

Kubernetes Pods thường không chia sẻ PID namespace giữa các containers theo mặc định; mỗi container có PID view riêng. Tuy nhiên, **mạng, IPC và volumes được chỉ định** vẫn chia sẻ theo Pod model.

### 6.2. Khi bật shareProcessNamespace

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pid-sharing-review
  namespace: security-lab
spec:
  shareProcessNamespace: true
  containers:
    - name: api
      image: registry.example.invalid/lab/api@sha256:<APPROVED_DIGEST>
    - name: observer
      image: registry.example.invalid/lab/observer@sha256:<APPROVED_DIGEST2>
```

Chỉ là manifest phân tích. Với `shareProcessNamespace: true`, containers có thể nhìn thấy processes của nhau theo shared PID namespace; khả năng **ptrace, đọc `/proc/<pid>` hoặc gửi signal** còn phụ thuộc UID, capabilities, `ptrace_scope`, seccomp/LSM và kernel permissions. Không tuyên bố bật PID sharing cho phép mọi sidecar đọc memory app.

### 6.3. `hostPID: true` khác `shareProcessNamespace`

`shareProcessNamespace` chia sẻ PID trong **Pod**; `hostPID: true` đưa Pod vào host PID namespace theo Kubernetes semantics, làm tăng exposure tới host processes. Dưới Pod Security Standards Baseline/Restricted, host PID namespace không được phép. Không chạy hostPID cho debug ở production trừ workload trusted và được phê duyệt riêng.

### 6.4. `/proc` có thể tiết lộ metadata

Thông tin process arguments/environment và file descriptors có thể nhạy cảm. Không dùng `kubectl exec -- cat /proc/OTHER_PID/environ` trên Pods thật để làm lab; test với dummy processes trong namespace lab được cấp quyền nếu có nhu cầu, chỉ thu status/UID/capability metadata được phép.

### 6.5. Linux PID namespace không chặn Kubernetes API

Ngay cả khi sidecar không thấy PID app, nó vẫn có thể gọi app qua loopback, dùng mounted token hoặc gửi HTTP request tới Kubernetes API. Process isolation và API authorization là hai ranh giới độc lập.

## 7. Shared volumes và Secret exposure trong Pod

### 7.1. Filesystem của container khác shared volume

App image rootfs và sidecar image rootfs thường tách biệt; **`emptyDir`, PVC và các volumes được mount vào nhiều containers mới là kênh chia sẻ files**. Một Pod spec phải ghi mỗi `volumeMount` per container. Quyền ghi trong shared volume có thể cho phép sidecar sửa files app đọc/chạy.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: shared-data-review
  namespace: security-lab
spec:
  volumes:
    - name: shared
      emptyDir: {}
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      volumeMounts:
        - name: shared
          mountPath: /work
          readOnly: true
    - name: writer
      image: registry.example.invalid/lab/writer@sha256:<APPROVED_DIGEST2>
      volumeMounts:
        - name: shared
          mountPath: /work
```

App thấy volume `/work` read-only qua mount của nó; writer có thể thay **nội dung nguồn** làm app đọc dữ liệu khác. Read-only mount trong container A không có nghĩa không actor nào khác sửa dữ liệu ở backend.

### 7.2. Secret không tự mount vào mọi container

Kubernetes Secret được tham chiếu qua volumes/env/imagePullSecrets hoặc mechanism khác. Cần xác định **container nào** được mount Secret hoặc nhận env var. Nếu secret volume chỉ mount trong app, sidecar thường không đọc trực tiếp đường mount đó chỉ vì cùng Pod; tuy nhiên sidecar có thể tiếp cận Secret **gián tiếp** qua app API, shared volume, elevated privileges hoặc Pod credential misuse.

### 7.3. ServiceAccount token là một trường hợp đặc biệt

Theo Kubernetes ServiceAccount docs, Pod được gán ServiceAccount và mặc định thường được project token credentials vào containers khi `automountServiceAccountToken` không bị tắt. Vì đó là workload identity chung của Pod, sidecar có thể có khả năng dùng cùng Kubernetes API identity nếu token được mount vào nó.

```yaml
spec:
  serviceAccountName: image-reader
  automountServiceAccountToken: false
```

Nếu app không gọi Kubernetes API, disable automount tại Pod/ServiceAccount theo policy. Nếu cần API token, giới hạn RBAC/token audience/expiry và kiểm từng container's exposure; không đưa token ra logs.

### 7.4. Shared PVC không tự là cross-namespace access

PVC là namespaced object; PV là cluster-scoped resource. Một backend storage có thể được tái sử dụng, được provision với quyền rộng hoặc có mount options không đảm bảo tenant separation. Isolation phụ thuộc StorageClass/CSI driver, PVC ownership, PV lifecycle/reclaim policy, node mounts, file permissions, SELinux/MCS, encryption và cloud IAM. Không kết luận data private chỉ vì PVC tên giống namespace.

## 8. Pod-to-Pod networking và “khác namespace thì bị chặn?”

### 8.1. Mô hình mạng mặc định

Kubernetes networking model cho phép Pods giao tiếp Pod-to-Pod trong cluster theo thiết kế **trừ khi có network segmentation thực thi**. Kubernetes Namespace không tự tạo firewall. Traffic nội bộ cũng không tự được mã hóa.

```text
team-a Namespace: Pod A 10.42.1.5:8080
team-b Namespace: Pod B 10.42.2.8:8080

No effective NetworkPolicy or other CNI restrictions:
  A may connect to B via PodIP:8080
  even though the Namespaces differ.
```

Các IP giả chỉ minh họa; thực tế CNI/VPC/service mesh có thể có policies riêng.

### 8.2. ClusterIP Service cũng có thể gọi cross-namespace

`api.team-a.svc.cluster.local` là DNS name điển hình; Pods trong namespace khác có thể resolve/call khi DNS và network policies cho phép. Service DNS namespace qualifier là **name scoping**, không tự là authorization.

### 8.3. Policy cần CNI implement

`NetworkPolicy` objects có hiệu lực nếu **network plugin hỗ trợ và triển khai**. Nếu CNI không implement, tạo policy YAML không đủ để chặn traffic. NetworkPolicy thường áp cho Pod traffic, không chứng minh mọi node-local/hostNetwork/port-forward paths đều bị chặn.

### 8.4. Không thể đặt policy lọc traffic giữa hai containers trong cùng Pod bằng network identity

Hai containers trong Pod chia sẻ Pod IP/network namespace. Kubernetes NetworkPolicy chọn **Pod endpoints**, không tạo biên độc lập cho app và sidecar. Nếu cần hai network trust zones, cân nhắc tách thành **hai Pods** với NetworkPolicy, Service và identities riêng, thay vì đặt chúng chung Pod rồi kỳ vọng policy nội bộ.

### 8.5. Test đúng vantage point

Một `curl localhost` bên trong Pod chỉ kiểm nội bộ Pod. Để chứng minh isolation cross-namespace, dùng approved test Pod trong namespace B làm nguồn; test from namespace A/B/node/ingress riêng và ghi source→destination, port/protocol, DNS/route và actual result.

## 9. Ranh giới theo vòng đời: init container, sidecar và ephemeral container

### 9.1. Init container không “vô hại” chỉ vì chạy trước

Init containers thực hiện setup trước app containers theo lifecycle quy định. Chúng có thể mount Secrets/volumes, gọi API, tải binaries hoặc chuẩn bị files mà app dùng. Nếu init container bị chiếm và ghi script hoặc cấu hình độc vào shared `emptyDir`, app chạy sau đó có thể bị ảnh hưởng dù image app đã ký/scan đạt.

### 9.2. Sidecar/native sidecar tồn tại cùng trust boundary

Native sidecar trên Kubernetes có thể được biểu diễn qua init container với `restartPolicy: Always` ở các phiên bản hỗ trợ; các sidecars thường chạy cùng lifetime Pod và chia sẻ network namespace. Một sidecar “observability” có thể có quyền tới loopback, mounts hoặc token của Pod. Dùng sidecar chỉ khi lợi ích lớn hơn việc chia sẻ trust, review image signer/SBOM/permissions của nó.

### 9.3. Ephemeral containers dùng để debug

`kubectl debug` hoặc cập nhật `ephemeralContainers` qua API có thể tạo container tạm cho troubleshooting. Quyền tạo/debug ephemeral containers cần được cấp chặt; debug container không tự miễn khỏi Pod network/shared boundaries, và một image debug với công cụ mạnh có thể tăng rủi ro. Kiểm RBAC subresource `pods/ephemeralcontainers`, PSA/admision behavior theo version.

### 9.4. Trạng thái Pod không chứng minh toàn bộ các container an toàn

Khi Pod Ready, điều đó cho thấy các readiness conditions liên quan được đáp ứng, không chứng minh process không còn lỗ hổng hoặc sidecar không có quyền đọc metadata. Muốn audit phải inventory *mọi container specs và current images*, đồng thời kiểm runtime permissions, volumes và token access.

### 9.5. Mô hình hardening theo Pod

- Sử dụng Pod cho các processes có **cùng trust level và lifecycle**.
- Nếu một agent không đáng tin hoặc cần đặc quyền rộng, cân nhắc tách thành Pod/node agent riêng.
- Phân phối volumes theo nhu cầu từng container, set readOnly mount nếu phù hợp.
- Hạn chế các ports/localhost debug interfaces có thể bị sibling gọi.
- Giới hạn ServiceAccount identity và credentials; tránh token mount nếu không cần.
- Kiểm tất cả containers theo Pod Security Standards, không chỉ container chính.

## 10. Kubernetes Namespace: phạm vi quản trị resources

### 10.1. Namespace là một API object

Kubernetes Namespace giúp nhóm/scoping namespaced resources. Ví dụ:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments-dev
  labels:
    owner: payments
    environment: dev
```

Việc tạo Namespace **không tự sinh network isolation, RBAC policies, Pod Security label, ResourceQuota, LimitRange hay encryption** (trừ khi cluster có admission/operator bổ sung). Namespace này cũng không tự tạo Linux cgroup/namespace cô lập cho mọi workloads của nó.

### 10.2. Names không phải security controls

`payments-api` trong namespace `payments-dev` và `payments-prod` có thể trùng tên nhưng độc lập về Kubernetes object identity. Một HTTP client vẫn có thể gọi `payments-api.payments-prod.svc` nếu route và policy cho phép. Cần xây ranh giới bằng RBAC, NetworkPolicy, admission, Secret lifecycle và storage controls.

### 10.3. Namespace không lồng nhau theo Kubernetes core API

Namespace objects không có quan hệ parent/child mặc định; nhiều tools/operators hỗ trợ tổ chức hierarchy, kế thừa labels/policies như một extension, không phải behavior built-in của Kubernetes Namespace. Không tự giả tên `team-a-prod` thừa kế policy từ `team-a`.

### 10.4. Phạm vi tài nguyên không đồng nghĩa phạm vi ảnh hưởng

ResourceQuota có thể giới hạn số Pods trong namespace, nhưng một Pod privileged hoặc một RoleBinding rộng có thể gây tác động sang node/cluster. Ranh giới API và blast radius kỹ thuật **khác nhau**.

### 10.5. Khi nào nên tạo Namespace riêng?

- Hai teams cần RBAC ownership khác nhau.
- Workloads cần chính sách ingress/egress/secrets/resources riêng.
- Phân biệt dev/staging/prod để hạn chế quyền.
- Tenant SaaS có dữ liệu nhạy cảm cần logical separation.
- Quotas và policies khác nhau theo workload trust/criticality.

Với dữ liệu thuộc nhiều khách hàng **không tin nhau**, Namespace riêng chỉ là một thành phần, chưa phải hard isolation.

## 11. Namespaced và cluster-scoped objects

### 11.1. Bảng phân loại

| Loại object | Thông thường scope | Tác động bảo mật |
|---|---|---|
| `Pod`, `Deployment`, `Job`, `Service` | Namespace | Có thể chạy code/nhận traffic trong Namespace; node là shared |
| `Secret`, `ConfigMap` | Namespace | Credentials/config cần hạn chế access và mount |
| `Role`, `RoleBinding` | Namespace | Grant access tới namespaced objects trong scope binding |
| `NetworkPolicy` | Namespace | Select Pods trong Namespace; peers có thể match khác Namespace |
| `ResourceQuota`, `LimitRange` | Namespace | Giới hạn capacity/objects, không tự cô lập kernel/network |
| `PersistentVolumeClaim` | Namespace | Request/bind storage backend; cần storage isolation |
| `ServiceAccount` | Namespace | Identity của workload, có thể được grant cross-namespace |
| `Node` | Cluster | Worker host trust, schedulability, metadata |
| `Namespace` | Cluster | Quản lý chính các API scopes |
| `PersistentVolume` | Cluster | Storage resource/lifecycle dùng qua PVC |
| `StorageClass` | Cluster | Provisioner, storage policies cho nhiều namespaces |
| `ClusterRole`, `ClusterRoleBinding` | Cluster | Có thể grant cluster-wide rights, tùy binding |
| `CustomResourceDefinition` | Cluster | Mở rộng API schema toàn cluster |
| `MutatingWebhookConfiguration`, `ValidatingWebhookConfiguration` | Cluster | Có thể ảnh hưởng admission của nhiều namespaces |
| `PriorityClass`, `RuntimeClass` | Cluster | Schedulability/priority/runtime behavior |
| `IngressClass`, `GatewayClass` | Cluster | Điều phối ingress/gateway behavior cho nhiều tenant |

Một CRD có thể khai **namespaced** hoặc **cluster** scope cho instances của custom resource; chính object CRD là cluster-scoped. Phải kiểm CRD `spec.scope` chứ không suy từ tên plural.

### 11.2. Đọc scope không cần quyền admin

```bash
# READ-ONLY nếu được phép truy vấn API discovery của cluster lab.
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

Không chạy lệnh `kubectl get secrets -A -o yaml` để “xem” khác biệt; nó có thể làm lộ credentials. API discovery có thể phụ thuộc RBAC/network; ghi version/context và nguồn.

### 11.3. Chỉ dùng `-n` với namespaced resources

`kubectl -n team-a get pods` chọn scope Pod trong team-a; nhưng `kubectl get nodes` là cluster-scoped. Khi dùng `-A` hoặc `--all-namespaces` trên resources namespaced, bạn đang yêu cầu cross-namespace visibility và cần RBAC tương ứng; option đó không làm mọi resources trở thành namespaced.

### 11.4. Object trong namespace khác vẫn dùng chung cluster controllers

Scheduler, API server, kubelet, CSI/CNI controllers và admission thường có scopes rộng để vận hành. Chúng là **trust amplification points**: một plugin/Controller bị compromise có thể tác động ngoài Namespace đã tạo ra nó, theo permissions thực.

## 12. RBAC: ai được làm gì, ở đâu và với danh tính nào?

### 12.1. Đừng nhầm RBAC với network firewall

RBAC quyết định quyền thực hiện **Kubernetes API verbs** như `get`, `list`, `create`, `patch` với resource/subresource, có thể ràng buộc theo namespace và resource names. Nó **không trực tiếp chặn HTTP/TCP** từ một Pod đến Pod khác qua data plane.

### 12.2. Role vs ClusterRole, RoleBinding vs ClusterRoleBinding

| Thành phần | Định nghĩa quyền | Nơi cấp quyền |
|---|---|---|
| `Role` | Rules cho resources phù hợp trong một namespace | Thường qua RoleBinding ở namespace đó |
| `ClusterRole` | Rules có thể gồm cluster-scoped và namespaced resources | Tùy loại binding |
| `RoleBinding` | Subjects → Role hoặc ClusterRole | **Trong namespace của RoleBinding** |
| `ClusterRoleBinding` | Subjects → ClusterRole | **Across cluster**, gồm namespace resources phù hợp |

**Bẫy:** Một `RoleBinding` tham chiếu `ClusterRole` không tự cho quyền toàn cluster; binding vẫn giới hạn namespaced resources trong **namespace đặt RoleBinding**. Ngược lại, `ClusterRoleBinding` tới subject là ServiceAccount ở namespace A có thể cấp quyền trên nhiều namespaces/cluster resources theo rules.

### 12.3. Mẫu least-privilege Role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: configmap-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: configmap-reader-binding
  namespace: security-lab
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: security-lab
roleRef:
  kind: Role
  name: configmap-reader
  apiGroup: rbac.authorization.k8s.io
```

Đây là YAML thiết kế, **không apply nguyên văn** nếu chưa có ServiceAccount, quyền và change approval. Rule hạn chế `get` với ConfigMap cụ thể; không cho `list/watch`, không cho `secrets` và không cấp quyền cho ServiceAccount khác.

### 12.4. Một danh tính có thể có nhiều quyền hợp thành

Các bindings/rules có hiệu lực cộng dồn; một RoleBinding hẹp **không thu hồi** quyền rộng đã được cấp bởi ClusterRoleBinding khác. Khi review, phải kiểm **toàn bộ bindings** có subject này, cả transitive group memberships và impersonation/reconciliation behavior.

### 12.5. Cross-namespace RoleBinding là hợp lệ

Một ServiceAccount thuộc namespace `team-a` có thể được RoleBinding **trong namespace `team-b`** cho quyền `get` một ConfigMap team-b. Khi đó Namespace không chặn API access; **RBAC explicit grant** đã tạo ngoại lệ đúng chủ đích.

```yaml
# RoleBinding trong team-b tới ServiceAccount của team-a.
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-team-a-reader
  namespace: team-b
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  kind: Role
  name: report-config-reader
  apiGroup: rbac.authorization.k8s.io
```

Chỉ là ví dụ mô hình; Role `report-config-reader` phải tồn tại **trong team-b**, và phải kiểm quyền được grant đúng tối thiểu.

### 12.6. Quyền tự thay RBAC là điểm nguy hiểm

Quyền sửa RoleBinding/ClusterRoleBinding, impersonate identities, bind/escalate roles hoặc thao tác admission webhooks/CRDs có thể vượt khỏi “người dùng app bình thường”. Kubernetes RBAC có những quy tắc chống privilege escalation cho roles/bindings, nhưng không dựa vào đó để cấp quyền RBAC management tùy tiện; thiết kế RBAC role management theo least privilege và review định kỳ.

## 13. ServiceAccount: danh tính trong Namespace nhưng quyền có thể vượt Namespace

### 13.1. ServiceAccount là identity, không phải container sandbox

Kubernetes ServiceAccount object thuộc một Namespace; Pod sử dụng qua `spec.serviceAccountName`. ServiceAccount thường có identity dạng:

```text
system:serviceaccount:team-a:image-worker
```

Tên chứa namespace, nhưng quyền của identity **không bắt buộc giới hạn ở đó** nếu có RoleBinding ở namespace khác hoặc ClusterRoleBinding tương ứng.

### 13.2. Default ServiceAccount và token mount

Kubernetes thường tạo `default` ServiceAccount cho mỗi Namespace; Pod không khai `serviceAccountName` sẽ dùng default identity. RBAC ban đầu của default SA thường rất hạn chế (ngoài API discovery mặc định), nhưng administrator có thể lỡ cấp thêm permissions.

Pod mặc định có thể được project **short-lived rotating ServiceAccount token** theo TokenRequest flow; token dùng như bearer credential với Kubernetes API. Đối với application không cần API, tắt automount để giảm exposure:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: no-api-token-review
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      securityContext:
        allowPrivilegeEscalation: false
```

Manifest mới **chỉ để review**: chưa có digest thật hoặc đầy đủ Pod Security Restricted fields. `automountServiceAccountToken: false` không thu hồi quyền RBAC khỏi identity; nó chỉ tránh tự mount token theo cơ chế đó, và application vẫn có thể được cấp credentials qua đường khác.

### 13.3. Đừng gắn cluster-admin cho SA của Pod

Grant `cluster-admin` cho app/sidecar hoặc automation bình thường biến một RCE thành nguy cơ toàn cluster. Dùng SA riêng cho mỗi workload; chỉ grant API verbs/resource names cần thiết. Nếu app không gọi API, không cần grant quyền và không nên mount token.

### 13.4. Bound tokens và external identity

Workload identity có thể liên quan OIDC, cloud IAM role federation hoặc identity provider khác. Token audience/expiry/binding matters; không dùng một token Kubernetes API làm external API credential nếu external trust chưa được cấu hình đúng. Cloud IAM cũng là đường vượt cluster boundary: token của Pod có thể được phép truy cập object storage/datasets bên ngoài dù Kubernetes RBAC rất hẹp.

### 13.5. Kiểm quyền an toàn

```bash
# READ-ONLY, kiểm quyền của chính identity hiện đang đăng nhập.
kubectl -n security-lab auth can-i get configmaps
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
kubectl auth can-i get nodes
```

Lệnh `kubectl auth can-i --as=system:serviceaccount:...` yêu cầu quyền **impersonate** để mô phỏng identity khác, không phải quyền mặc định. Nếu không có impersonation permission, không cố lấy token của SA khác để test; nhờ admin dùng cluster RBAC audit tooling được phê duyệt.

## 14. Secrets và khả năng đọc gián tiếp khi được tạo Pod

### 14.1. `get secrets` không phải đường duy nhất để thấy Secret data

Một user không được `get` Secret vẫn có thể đọc một Secret nếu họ có quyền **tạo Pod tham chiếu Secret cùng namespace**, vì Pod có thể mount Secret vào files/env và đưa nó ra qua workload process. Kubernetes Secrets security docs cảnh báo điều này. Vì vậy quyền `create pods`, `create deployments`, `patch pods`, `exec` và các quyền thao tác workloads phải nằm trong **Secret access threat model**, không chỉ `get/list secrets`.

### 14.2. Ví dụ phân tích không tiết lộ nội dung

```text
RoleBinding team-a:
  user developer can create Pods in team-a
  user developer cannot get Secrets directly

Existing Secret in team-a:
  payment-api-key

Risk:
  developer may create a Pod that mounts payment-api-key
  then may retrieve/emit its contents through approved Pod interactions.

Conclusion:
  "cannot get secret" via API does NOT alone prove secret confidentiality.
```

Bài này **không hướng dẫn tạo Pod để đọc Secret thật**; trong lab dùng tên Secret giả và phân tích permissions. Đối với production: tách workloads/Secrets theo namespaces và RBAC, dùng admission để kiểm mounts, secret store policies và workload identity.

### 14.3. Namespace giúp scoping Secret objects nhưng không phải encryption

Kubernetes Secrets thường được base64 encoded trong API representations, không phải encrypted chỉ vì field `data` dùng base64. Encryption at rest trong etcd cần được cấu hình; RBAC/API audit/storage backups/etcd/kubelet/node permissions cũng quan trọng.

### 14.4. Node trust và privileged containers

Kubernetes documentation cảnh báo privileged container trên node có thể tiếp cận Secrets được dùng bởi Pods khác trên node theo khả năng host access. Một Pod `team-a` privileged cùng node với `team-b` có thể trở thành nguy cơ cross-namespace data exposure. **Không coi Secret resource scoping đủ để bảo vệ trước node compromise.**

### 14.5. Chính sách phòng ngừa

- Dùng namespace riêng cho workloads/tenants có Secret trust khác nhau.
- Chặn tạo privileged/hostPath Pods bằng Pod Security Admission/advanced admission.
- Giới hạn `create/patch pods` và các workload controllers.
- Dùng SA không có API rights nếu không cần, `automountServiceAccountToken: false`.
- Secrets short-lived/rotatable, audit truy cập bất thường.
- Encryption at rest/kms/secret manager với design thích hợp.
- Không in Secret values, kubeconfig, token trong CI/logs/case studies.

## 15. NetworkPolicy: ranh giới network cần thiết giữa namespaces

### 15.1. Default-deny chưa có là trạng thái dễ bị hiểu sai

Theo Kubernetes NetworkPolicy docs, không có policy chọn Pod cho ingress/egress thì Pod **không bị cô lập** theo hướng đó. Cross-namespace network reachability thường có nếu CNI và cluster routing cho phép. Một `Namespace` hoặc `Service` **không tự đóng kết nối**.

### 15.2. Tạo policy default-deny ingress/egress trong namespace lab

```yaml
# KHÔNG apply vào namespace production chưa có kế hoạch:
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: security-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Policy này chọn mọi Pods trong `security-lab` và không có `ingress`/`egress` allow entries, nên yêu cầu deny kết nối theo hai hướng (với CNI hỗ trợ). Nó có thể làm **DNS, metrics, probes, webhook callbacks và service traffic bị chặn**, cần allow rules được thiết kế trước khi triển khai thật.

### 15.3. Mẫu allow frontend namespace → API Pod:8080

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-allow-approved-frontend
  namespace: security-lab
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-zone: frontend-approved
          podSelector:
            matchLabels:
              role: gateway
      ports:
        - protocol: TCP
          port: 8080
```

Quan trọng: `namespaceSelector` và `podSelector` **trong cùng một item** của `from` nghĩa phải thỏa **cả hai**: Pod role gateway thuộc Namespace có label frontend-approved. Nếu vô tình viết thành hai items riêng, kết quả là logical OR và có thể cho phép traffic rộng hơn dự kiến.

### 15.4. Không tin bất kỳ label nào cũng được quản lý an toàn

Nếu một tenant được tự sửa `Namespace.metadata.labels.access-zone` thành `frontend-approved`, họ có thể làm policy của namespace khác hiểu sai source zone. Labels dùng làm authorization inputs phải được quản lý bằng RBAC/admission/governance, không chỉ đặt theo convention.

### 15.5. CNI là điểm thực thi thực tế

NetworkPolicy object tồn tại chưa chứng minh packets bị block nếu CNI không hỗ trợ. Cần kiểm CNI vendor/version, effective policy, positive/negative tests từ Pods đã được cấp quyền. Connection established trước policy change có behavior phụ thuộc implementation; test lại và có migration plan.

### 15.6. Những đường không do NetworkPolicy bảo đảm chặn

Standard Kubernetes NetworkPolicy không có L7 auth/TLS, ordered deny semantics, hỗ trợ hostNetwork như Pod traffic bình thường trên mọi CNI, hoặc ràng buộc localhost giữa containers cùng Pod. Nó cũng không ngăn API user được phép `kubectl exec/port-forward` tạo một đường truy cập khác. Giữ API RBAC, node firewall, admission và application auth riêng.

## 16. DNS, Service names và khám phá cross-namespace

### 16.1. DNS cho phép tìm tên, không xác thực người gọi

`database.data.svc.cluster.local` là định danh DNS Service trong namespace `data`, không phải policy nói chỉ Pods trong namespace `data` có thể dùng nó. DNS resolution thường khả dụng cluster-wide; muốn hạn chế thông tin hoặc lưu lượng cần DNS policy, NetworkPolicy/CNI và app auth.

### 16.2. Cùng một short name có thể resolve theo Namespace khác

`database` trong Pod `team-a` có search paths khác `database` trong Pod `data`. Full FQDN giúp tránh nhầm endpoint nhưng **không biến DNS name thành authorization**. Một attacker có thể thử full DNS tên đã biết; không cần quyền `kubectl get services` nếu network path tới DNS đã có.

### 16.3. Cross-namespace gọi Service theo chính sách có chủ đích

Ví dụ `team-a` cần đọc từ `data`:

- API client trong `team-a` được cấp application-level identity.
- `data` NetworkPolicy allow TCP vào đúng Pods từ source labels đã bảo vệ.
- Endpoint dùng TLS/mTLS khi threat model yêu cầu.
- ServiceAccounts/API RBAC không cần được mở rộng chỉ vì ứng dụng gọi HTTP Service qua mạng.
- Không grant ClusterRoleBinding để “cho phép DNS” hoặc “cho phép kết nối TCP”.

### 16.4. Khi NetworkPolicy deny egress, DNS cũng có thể lỗi

Một default-deny egress policy có thể chặn gọi DNS server `kube-dns`/CoreDNS; apps sẽ báo “host not found” dù Service hoạt động. Phải thiết kế allow DNS tới trusted resolver theo node/CNI/cluster policy. Tránh mở egress `0.0.0.0/0` chỉ để chữa DNS nếu không cần.

### 16.5. DNS discovery không đồng nghĩa data read

Khi một Pod resolve `secrets-service.team-b.svc`, nó chưa đọc được Secret API objects của Namespace B. Nhưng nếu ứng dụng ở Service thiếu auth, network reachability có thể là đủ để làm lộ dữ liệu. **Control plane authorization và data-plane application authorization là hai cơ chế khác nhau**.

## 17. ResourceQuota, LimitRange và ranh giới tài nguyên

### 17.1. Quota không phải sandbox

`ResourceQuota` là namespaced resource dùng giới hạn tổng resource requests/limits và số lượng API objects theo các keys hỗ trợ. `LimitRange` có thể đặt default/min/max requests/limits cho containers/PVCs, giúp tránh user tạo workload không có giới hạn. Chúng giảm **noisy neighbor** và DoS do quota vượt mức, nhưng không ngăn packet cross-namespace, không cô lập kernel, cũng không bảo đảm không có các hình thức resource exhaustion khác.

### 17.2. Ví dụ quota lab để review

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-a-budget
  namespace: security-lab
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "12"
    services: "6"
    configmaps: "30"
```

Đây là **mẫu**, không áp production nguyên văn. Nếu namespace có quota về CPU/memory, việc tạo Pod không khai requests/limits phù hợp có thể bị admission reject; cần kết hợp LimitRange/resource specs. Quota là per-namespace, không tự áp global budget chung cho một tenant có nhiều namespaces.

### 17.3. Ví dụ LimitRange

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-limits
  namespace: security-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      max:
        cpu: "2"
        memory: 2Gi
```

Resource limits phải phù hợp workload; một cấu hình quá thấp có thể gây OOMKilled/throttling, ảnh hưởng availability. Nó không thay node isolation khi tenants không tin nhau.

### 17.4. Các nguồn gây ảnh hưởng ngoài quota

- Network bandwidth/conntrack/state exhaustion.
- Shared storage throughput, IOPS và quota backend.
- API server request storms (có API Priority and Fairness, RBAC, rate limits).
- Node kernel limits và filesystem inode/PID pressure.
- DaemonSet/privileged workloads mà tenant không nên tự tạo.
- Admission/controller failure làm cluster APIs bị chậm.
- Shared registries, DNS và CSI/CNI systems.

### 17.5. Đo hiệu quả

Theo dõi `ResourceQuota.status.used/hard`, actual Pod resource usage, throttling, OOMs, eviction, node pressure và API request rates. Một quota có mặt nhưng luôn bị bypass qua cluster-level controller/admin privileges cần được xem như governance gap.

## 18. Pod Security Standards và Pod Security Admission

### 18.1. Ba profiles

Kubernetes Pod Security Standards (PSS) gồm:

- **Privileged:** permissive, dành cho system/infrastructure workloads cần đặc quyền được quản lý.
- **Baseline:** ngăn nhiều cách privilege escalation đã biết, vẫn linh hoạt cho apps phổ biến.
- **Restricted:** áp nhiều best practices cho Pods có trust thấp: non-root, drop caps, seccomp và cấm host namespace/privileged patterns.

Pod Security Admission (PSA) tích hợp sẵn thực thi PSS theo **Namespace labels** ở bước admission. Tính năng này stable từ Kubernetes v1.25. **Không giả định mọi namespaces có enforcement giống nhau**: cluster administrators cấu hình policies/defaults/exemptions và Namespace labels.

### 18.2. Enforce, audit, warn không giống nhau

| Mode | Tác động |
|---|---|
| `enforce` | Reject Pod violating policy khi admission tương ứng |
| `audit` | Ghi annotation vào audit event, không tự block |
| `warn` | Thông báo warning cho caller, không tự block |

### 18.3. Label một namespace để Restricted enforce

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Đây là manifest **phân tích**, không apply hoặc `kubectl label --overwrite` lên namespace production khi chưa có inventory/approval: nó có thể ngăn tạo/rollout Pods vốn chưa tuân thủ. Với clusters cần policy ổn định qua upgrades, cân nhắc `*-version` pin theo Kubernetes minor version đã review; `latest` có thể thay sau nâng cấp. Kiểm cluster-wide exemptions thực tế và behavior với system namespaces.

### 18.4. Những kiểm soát Restricted quan trọng

- `privileged: true` không được phép.
- `hostNetwork`, `hostPID`, `hostIPC` không được phép.
- HostPath volumes và một số volume types bị cấm.
- `allowPrivilegeEscalation: false` cho Linux containers.
- Non-root, không dùng UID 0 theo constraints.
- Drop Linux capabilities `ALL`; chỉ add back theo danh sách cho phép như `NET_BIND_SERVICE`.
- Seccomp `RuntimeDefault` hoặc `Localhost`; không `Unconfined`.
- Các hạn chế AppArmor/SELinux, procMount, sysctls và các settings khác theo version.

**Phải kiểm tài liệu PSS cho đúng phiên bản Kubernetes**. Việc ghi `runAsNonRoot: true` mà bỏ các fields khác chưa đủ đảm bảo PASS Restricted.

### 18.5. PSA kiểm cấu hình khi admission, không phải IDS runtime

PSA không phát hiện code đã exploit RCE, không xác nhận image signer, không tạo network isolation hoặc đọc runtime CVE. Nó cũng không tự buộc existing Pods bị chấm dứt ngay khi Namespace labels đổi (tùy thao tác/update/admission semantics); cần đánh giá workloads đã chạy và runtime policy drift.

### 18.6. Namespace labels là quyền hạn phải bảo vệ

Nếu một developer có quyền cập nhật labels trên Namespace của mình, họ có thể cố đổi `enforce=restricted` thành `privileged`, tùy RBAC/admission. Namespace management permissions là **policy control plane**, cần giới hạn người sửa và dùng governance/mutating/validating policy khi phù hợp.

## 19. Admission webhooks, policy engines và security boundaries

### 19.1. API request qua nhiều kiểm soát

Một yêu cầu tạo Pod thường đi qua authentication, authorization, admission (mutating/validating controllers/webhooks) rồi persist resource; scheduler và kubelet thực hiện placement/run. Từng thành phần có scope và fail behavior riêng.

```mermaid
flowchart LR
    USER["Human/CI/ServiceAccount"] --> AUTHN["API authentication"]
    AUTHN --> AUTHZ["RBAC/authorization"]
    AUTHZ --> ADM["Mutating + validating admission, PSA"]
    ADM --> STORE["API resource persisted"]
    STORE --> SCHED["Scheduler"]
    SCHED --> NODE["Kubelet + runtime on node"]
    NODE --> PROC["Running containers"]
    PROC --> OBS["Telemetry, policies, runtime checks"]
```

Mô hình này giản lược flow thật (webhook ordering, API aggregators, controllers, status updates). Quan trọng: **RBAC/PSS trước khi tạo Pod không thay kiểm soát kernel và CNI sau khi Pod chạy**.

### 19.2. Khi nào cần policy engine ngoài PSA?

PSA áp PSS baseline chung, nhưng doanh nghiệp có thể cần:

- Chỉ cho image đã được ký bằng trusted Cosign identity và pinned digest.
- Cấm hostPath không chỉ theo volume type mà theo use cases cụ thể.
- Require `automountServiceAccountToken: false` cho app không cần Kubernetes API.
- Ràng buộc `serviceAccountName` với workload labels/team namespace.
- Require NetworkPolicy/ResourceQuota/LimitRange trước khi tenant deploy.
- Chặn insecure Ingress/Gateway routes/admin ports.
- Require specific RuntimeClass/node pool cho untrusted code.
- Cấm service account được bind cluster-admin cho app.
- Đảm bảo labels policy namespace không bị tenant tự sửa.

Các công cụ như Kyverno, OPA Gatekeeper, ValidatingAdmissionPolicy hoặc custom webhooks có thể hỗ trợ theo cluster version. Không coi policy YAML mô tả logic là manifest hợp lệ cho mọi engine.

### 19.3. Webhook là cluster-scoped risk

`ValidatingWebhookConfiguration` và `MutatingWebhookConfiguration` là cluster-scoped. Một webhook bị compromise, có quyền sửa rules/CA bundle, hoặc có match rules quá rộng có thể gây outage hoặc thay đổi Pod specs nhiều namespaces. Namespace owner không nên có quyền sửa webhook toàn cluster.

### 19.4. FailurePolicy và availability

Admission webhook timeout/`failurePolicy` có thể khiến Pod tạo được khi thiếu kiểm tra (fail-open) hoặc chặn rollout toàn cluster (fail-closed), tùy cấu hình. Với security-critical policies nên fail-closed theo threat model nhưng cần HA, monitoring, timeouts và break-glass governance để giảm outage. Không hạ `failurePolicy: Ignore` chỉ để “pipeline xanh” mà bỏ risk assessment.

### 19.5. Policy có thể bị bypass qua controller/subresource

Review `pods/exec`, `pods/attach`, `pods/portforward`, `pods/ephemeralcontainers`, workload controllers (`deployments`, `jobs`, `daemonsets`) và permissions create/update/patch. Khi chỉ kiểm `create pods` nhưng người dùng có thể tạo Deployment/Job, controller có thể tạo Pod thay họ; admission trên **Pod objects** vẫn quan trọng, nhưng Role/permissions audit phải bao cả controllers.

## 20. Ranh giới node: kernel chung, kubelet và blast radius

### 20.1. Node là ranh giới kỹ thuật giữa nhiều Pods

Kubernetes scheduler có thể đặt Pods thuộc các Namespaces khác nhau trên **cùng node**. Các container chia sẻ kernel/node filesystem, page cache, cgroups hierarchy, kubelet và một số daemon agents. Linux namespaces giảm visibility, nhưng không làm kernel riêng cho từng tenant.

### 20.2. Khi host bị compromise

Một attacker đạt privileged node access có thể, tùy quyền thực:

- Đọc/chỉnh containers files/volumes trên node.
- Can thiệp network dataplane, kubelet/runtime process.
- Tiếp cận Secret data được kubelet cấp cho workloads trên node.
- Thay image/runtime binaries, inject processes hoặc đọc memory có quyền.
- Lạm dụng node credentials/cloud IAM nếu có.
- Tác động Pods của namespaces khác cùng node.

Không kết luận node compromise tự động là cluster-admin, nhưng **kubelet credentials và controllers** có quyền vận hành đáng kể; từ node có thể tìm đường lateral movement tới API/cluster qua misconfigurations hoặc vulnerabilities.

### 20.3. HostPath là đường kết nối trực tiếp host filesystem

`hostPath` mount mang host path vào Pod; ở cấu hình không an toàn có thể lộ runtime socket, kubelet directories, certificates, node credentials, container rootfs hoặc dữ liệu Pods khác. Không cần exploit kernel để lạm dụng hostPath được cấp quá rộng. PSS Restricted không cho hostPath.

### 20.4. Privileged/host namespace modes

- `privileged: true`: container có quyền host/device rộng, giảm hiệu lực nhiều isolation controls.
- `hostPID: true`: process visibility vào host PID namespace.
- `hostIPC: true`: host IPC resources.
- `hostNetwork: true`: Pod dùng network namespace host, bypass nhiều assumptions của Pod IP/NetworkPolicy.
- Host socket mounts: có thể cấp quyền điều khiển container runtime hoặc host services.

Không chạy các cấu hình này trong lab để “xem host” nếu không có authorization riêng; dùng **review YAML và policy negative tests**.

### 20.5. Node isolation cần nhiều hơn `nodeSelector`

Đặt các tenant workloads trên node pools riêng giảm co-location, nhưng phải bảo vệ labels/taints/tolerations, scheduler policy, cloud autoscaler/node groups và service agents. Một tenant được tự tùy chỉnh `nodeName`, tolerations hoặc node affinity có thể tìm cách schedule ngoài pool nếu không có admission controls.

### 20.6. Ranh giới còn sót khi tách node

Control plane/API server, etcd, CNI/CSI controllers, registries, cloud IAM và operators vẫn có thể chung; node isolation làm giảm node-local blast radius nhưng **không tạo cluster riêng**. Nếu tenants có code hoàn toàn không tin nhau, cân nhắc sandboxed runtime và/hoặc dedicated clusters.

## 21. Nguy cơ lan truyền từ Pod tới node và cluster: threat chain

```mermaid
flowchart TD
    INPUT["Malicious input reaches container app"] --> RCE["Compromised process in container"]
    RCE --> POD["Shared Pod localhost/volume/SA credential"]
    RCE --> NODE{"Excess privilege/host mount/kernel exploit?"}
    POD --> API{"SA RBAC or app API grants cross-boundary access?"}
    API -->|"Có"| NS["Other resources/namespaces or cluster APIs"]
    API -->|"Không"| LIMIT["Limited to permissions and reachable services"]
    NODE -->|"Có"| HOST["Worker node compromised"]
    NODE -->|"Không"| LIMIT
    HOST --> OTHER["Other Pods/volumes on same node"]
    HOST --> KUBE{"Kubelet/cloud token/operator privilege available?"}
    KUBE -->|"Có"| CLUSTER["Potential cluster/larger blast radius"]
    KUBE -->|"Không"| HOSTLIMIT["Node-scoped blast radius; investigate"]
```

Sơ đồ mô tả **các điều kiện cần**, không phải chỉ dẫn khai thác và không có nghĩa một RCE luôn đi tới cluster-admin.

### 21.1. Các đường đi có tính chất khác nhau

- **Data-plane lateral movement:** HTTP/API/database service khác thiếu auth, network open.
- **Control-plane authorization abuse:** ServiceAccount/token có quyền tạo/sửa objects.
- **Host privilege escalation:** Privileged/hostPath/host namespaces hoặc kernel/runtime CVE.
- **Supply-chain control:** Operator/CI/controller được quyền cập nhật images/webhooks trên nhiều namespaces.
- **Cloud IAM abuse:** K8s workload identity nối với cloud access ngoài cluster.

### 21.2. Defense-in-depth tại từng chặng

| Chặng | Control để giới hạn |
|---|---|
| External input → process | Patch CVEs, authn/authz, input validation, WAF/rate limits |
| Process → container runtime | Non-root, drop caps, seccomp, LSM, read-only rootfs |
| Container → sibling sidecar | Tách Pods khi trust khác, giới hạn shared volumes/localhost endpoints |
| Pod → Kubernetes API | SA least privilege, short-lived token, automount false nếu không cần |
| Pod → namespace khác | NetworkPolicy, L7 auth, RBAC scoped và trusted labels |
| Pod → node | Restricted PSA, cấm hostPath/privileged/host namespaces, sandbox |
| Node → cluster | Kubelet auth/certs hardening, node IAM scoping, API RBAC/audit |
| Cluster → cloud/data plane khác | Cloud IAM federation policy, egress/identity guardrails |

### 21.3. Không đánh đồng attacker quyền tạo Pod với attacker quyền cluster-admin

Một attacker chỉ có `create pods` trong namespace `lab` chưa chắc có quyền xem Pods `prod` qua API. Nhưng nếu có thể tạo privileged Pod, mount node host filesystem hoặc mount Secrets cùng namespace, ảnh hưởng **gián tiếp** có thể vượt rất xa quyền `get` API. Vì vậy phân tích PodSpec admission và Secret mounts phải đi cùng RBAC audit.

## 22. Cluster control plane: đối tượng và quyền cấp cluster

### 22.1. Cluster là tập hợp nhiều mặt phẳng tin cậy

- **API server:** authenticates/authorizes requests, admission, exposes objects.
- **etcd:** lưu cluster state và Secret data (cần encryption at rest/backup controls).
- **Scheduler:** quyết định node placement.
- **Controller manager/operators:** reconcile resources qua permissions được cấp.
- **Kubelets/runtime:** thực hiện workloads trên nodes.
- **CNI/CSI/Ingress/Gateway controllers:** điều phối mạng/lưu trữ/edge.
- **Cloud control plane:** managed clusters/nodes/LBs/IAM, nằm ngoài Kubernetes Namespace.

Không một field `metadata.namespace` nào cô lập được tất cả các control planes này.

### 22.2. Các cluster-level permissions cần đặc biệt kiểm

- `cluster-admin`, ClusterRoleBinding tới group rộng.
- `get/list/watch secrets -A`, node proxy, certificates/CSR approvals.
- `create/patch daemonsets` với permissions rộng và admission yếu.
- `update namespaces`, nhất là PSA policy labels và tenancy labels.
- `update ValidatingWebhookConfiguration/MutatingWebhookConfiguration`.
- `update CRDs` hoặc controllers có permissions toàn cluster.
- `patch nodes`/`pods/eviction`/scheduling critical resources.
- `impersonate` users/groups/ServiceAccounts.
- Admin cloud IAM/networking/etcd backups.

Không mặc định mọi quyền trên đều dẫn ngay tới admin; mức tác động phụ thuộc policy/implementation, nhưng phải được xếp vào security-sensitive operations.

### 22.3. Shared admission và CRDs là cross-namespace risk

Một CRD object có thể namespaced nhưng controller quản lý nó được cấp ClusterRoleBinding toàn cluster. Nếu controller có SSRF, template injection hoặc lỗi reconciliation, ranh giới tên Namespace của custom resource **không bảo đảm** controller chỉ tác động trong đó. Cần restrict controller watch namespaces, service account RBAC và admission validation.

### 22.4. Node pool không chặn cluster-wide controller

Một operator trong `platform-system` có quyền sửa Deployments ở mọi namespaces có thể làm thay workloads `team-a` và `team-b` dù Pods nằm trên node pools khác nhau. Review high-privilege service accounts, controller images và admission/webhook availability.

### 22.5. Audit và incident scope

Kubernetes API audit logs hữu ích để xác định ai đã `create/patch/delete` resource nào, với requestURI, user, resource, namespace, response. Không ghi raw token/Secret values vào báo cáo; audit level phù hợp để tránh lộ nội dung request chứa credentials. Node/runtime/cloud audit logs bổ sung vì API audit không thấy mọi hành động của process inside container.

## 23. CSI/PV và dữ liệu đi qua nhiều namespaces

### 23.1. PVC thuộc namespace, PV thuộc cluster

Pod `team-a` thường mount PVC `team-a/data`; PV object là cluster-scoped và được bind theo storage controller. Dynamic provisioning và StorageClass giúp phân vùng logical storage nhưng backend disk/share có thể có lifecycle riêng. Một PVC bị xóa/giải phóng có thể để lại dữ liệu tùy reclaim policy và cleanup.

### 23.2. Rủi ro storage cần xét

- PV reclaim policy `Retain`/`Delete` và data sanitization.
- Storage backend multi-tenancy/volume access modes.
- CSI node/controller privileges và credentials.
- Cross-node attach/reattach behavior.
- Snapshot permissions, backups, encryption keys.
- Shared filesystems NFS/Ceph, Unix permissions và SELinux labels.
- HostPath/local PV kết nối trực tiếp node filesystem.
- VolumeMount readOnly khác với dữ liệu nguồn vẫn writable từ peer.

### 23.3. Không giải thích `ReadWriteOnce` thành “một Pod duy nhất”

`ReadWriteOnce` thường cho phép mount read-write bởi **một node**, và nhiều Pods trên cùng node có thể cùng dùng volume tùy driver; `ReadWriteOncePod` mới hướng tới giới hạn volume cho một Pod trong các điều kiện hỗ trợ. Cần đọc CSI/version semantics thay vì dùng access mode làm tenant security policy.

### 23.4. Secret và ConfigMap volume khác PV

Secret/ConfigMap/projected volumes có semantics phân phối tới kubelet và Pod khác PVC/PV. Kubernetes API namespacing/Secret RBAC không thay OS-level mount permissions và node trust. Nếu người dùng có quyền tạo Pod mount Secret cùng Namespace, phải xem đó là đường đọc dữ liệu tiềm tàng.

### 23.5. Data residency và backup

Một Namespace bị delete không tự chứng minh mọi bản backup/Snapshot, object storage, external DB hay persistent volumes đã được xóa an toàn. Trách nhiệm xóa dữ liệu phải gắn storage lifecycle, retention policy, encryption keys và audit.

## 24. Multi-tenancy: mềm, chặt hơn và isolation theo độ tin cậy

### 24.1. Không có một nút “hard-tenant-isolation=true”

Kubernetes multi-tenancy là tổ hợp control plane isolation + data-plane/network/storage/node isolation. Namespace-per-tenant thường phù hợp **trusted teams** chia sẻ platform với quyền giới hạn. Đối với untrusted customer code, cần strong sandbox/VM/dedicated nodes và có thể dedicated cluster.

### 24.2. Các mô hình chính

| Mô hình | Ưu điểm | Giới hạn bảo mật |
|---|---|---|
| Namespace mỗi team/workload | Rẻ, dễ quotas/RBAC/PSA/NetworkPolicy | Shared API/nodes/CNI/CSI; không là hard kernel boundary |
| Namespace + dedicated node pool | Giảm co-resident container escape/noisy neighbor | Control plane/controllers/cloud IAM vẫn chung |
| Sandboxed runtime (gVisor/Kata-like) | Giảm trust lên shared kernel qua sandbox/user-space kernel/VM | Compatibility, performance, storage/network integration cần test |
| Virtual control plane mỗi tenant | Tenant quản lý API scope rộng hơn, tránh conflict cluster-scoped API configs | Workers/data plane có thể vẫn shared |
| Dedicated cluster mỗi tenant | Tách control plane/etcd/nodes và administrative scope | Cloud accounts/IAM/network/registry vẫn có thể shared; chi phí quản trị |
| Dedicated cloud account/hardware | Tăng tách biệt trust boundaries | Chi phí và complexity cao, vẫn có supply-chain/dependency risks |

Các runtime/products trong bảng là **mẫu kiến trúc**, không phải mặc định cài sẵn hoặc chứng minh mọi triển khai có mức bảo vệ nhất định.

### 24.3. Chọn dựa trên attacker model

- **Soft multi-tenancy:** teams cùng tổ chức tương đối tin nhau, chủ yếu ngăn tai nạn/overreach.
- **Stronger isolation:** nhiều departments/customer workloads có secrets khác nhau, cần tighter RBAC/network/storage/node.
- **Untrusted code execution:** customers tải mã không tin cậy, cần sandbox hoặc dedicated nodes/clusters, hạn chế API/metadata access.
- **Regulated/high-impact workloads:** yêu cầu kiểm audit, encryption, identity separation, cluster/cloud boundaries và data sovereignty.

### 24.4. Không trộn cluster/context trong đầu người vận hành

Một namespace `prod` ở cluster dev khác `prod` ở cluster production. `kubectl config current-context` quan trọng hơn namespace name. Tránh cấp cùng credentials và automation roles cho dev/prod; use distinct identities/approval pathways.

### 24.5. “Cluster riêng” vẫn có phụ thuộc chung

Hai clusters có thể dùng cùng container registry credentials, cloud IAM, DNS zone, GitOps controller, Terraform state và shared VPC/storage. Attack compromise một shared component có thể tác động nhiều clusters. Kiểm root trust boundaries ngoài Kubernetes API.

## 25. Quyết định thiết kế theo hai trục: control plane và data plane

```mermaid
flowchart LR
    TENANT["Tenant/workload trust model"] --> CP["Control-plane isolation\nAPI scope, RBAC, admissions"]
    TENANT --> DP["Data-plane isolation\nnetwork, node, storage, sandbox"]
    CP --> NAMESPACE["Namespaced resources + policies"]
    CP --> VCP["Virtual/dedicated control planes"]
    DP --> NETPOL["CNI NetworkPolicy + app auth"]
    DP --> NODEPOOL["Dedicated nodes + secure kubelet"]
    DP --> SANDBOX["Sandbox RuntimeClass + kernel isolation"]
    DP --> STORAGE["CSI/PV isolation + encryption"]
    NAMESPACE --> REVIEW["Verify effective boundaries via tests"]
    VCP --> REVIEW
    NETPOL --> REVIEW
    NODEPOOL --> REVIEW
    SANDBOX --> REVIEW
    STORAGE --> REVIEW
```

### 25.1. Chỉ kiểm API RBAC không kiểm data plane là thiếu

Một subject không `get pods` namespace khác nhưng vẫn có thể mở TCP tới service của namespace đó. Nếu app thiếu authentication, data leakage vẫn xảy ra. NetworkPolicy và app auth cần được kiểm với nguồn thật.

### 25.2. Chỉ kiểm NetworkPolicy không kiểm API là thiếu

Một user không thể gọi trực tiếp Pod B từ Pod A vì NetworkPolicy, nhưng được cấp `patch deployment` ở namespace B có thể thay image và làm service lộ dữ liệu qua process mới. RBAC/admission kiểm API path khác với network path.

### 25.3. Chỉ tách node không kiểm cluster-level RBAC là thiếu

Một ServiceAccount trong tenant A có ClusterRoleBinding quyền sửa Deployments ở mọi namespaces vẫn có thể tác động tenant B ngay cả khi hai tenants dùng nodes riêng.

### 25.4. Chỉ dùng sandbox runtime không kiểm cloud IAM là thiếu

Một sandbox có thể giảm kernel escape nhưng workload vẫn có identity truy cập cloud buckets/queues không được giới hạn. Threat model phải gồm external APIs/credentials.

## 26. Mô hình blueprint: ba workloads, ba trust zones

### 26.1. Đề bài kiến trúc

Một doanh nghiệp chạy:

- `frontend`: API public, nằm namespace `web-prod`.
- `payments`: service xử lý giao dịch, namespace `payments-prod`.
- `analytics`: batch jobs từ dữ liệu không hoàn toàn tin cậy, namespace `analytics-lab`.

Yêu cầu:

- Frontend chỉ gọi payments HTTPS vào API chính, không truy cập database trực tiếp.
- Payments không tự expose Secret values qua API; SA chỉ có những quyền API cần.
- Analytics không được gọi payments hoặc cluster metadata, nằm node pool sandbox riêng nếu risk cao.
- Mọi Pods không privileged, image signed/pinned, workload RBAC hẹp, default-deny network policy.
- Platform operators có quyền cluster-wide phải được audit và giới hạn.

### 26.2. Ranh giới API

```text
Human frontend team:
  can manage deployments/services in web-prod
  cannot get payment Secrets or update namespaces/cluster RBAC

Payments SA:
  can get one ConfigMap in payments-prod if needed
  no default cluster-wide permission
  token automount disabled if no K8s API use

Analytics SA:
  no K8s API use, automount false

Platform admin:
  limited, audited cluster-wide changes with approvals
```

### 26.3. Ranh giới network

```text
External LB:443 -> frontend Service
frontend Pods -> payments Service:8443 (allow)
payments Pods -> payment DB endpoint:5432 (allow)
analytics Pods -> analytics-specific endpoints (allow)
analytics Pods -> payments Service:8443 (deny)
frontend Pods -> DB:5432 (deny)
All other undesired ingress/egress: deny where CNI supports
```

“Deny” cần được chứng minh bằng NetworkPolicy/CNI/app ACL và connectivity tests; không dựa naming convention.

### 26.4. Ranh giới node/storage

- Payments chạy trên node pool có baseline Seccomp/AppArmor/SELinux, encryption và privileged agent review.
- Analytics dùng runtime sandbox/node pool riêng nếu threat model yêu cầu.
- PVC/StorageClasses segregate dữ liệu, restrict snapshots/backup access.
- Không cho tenant tự set `hostPath`, `hostNetwork`, `privileged`, `nodeName`/tolerations để bypass placement.
- Cluster operators/CSI/CNI controllers nằm trong trusted platform scope với RBAC và image provenance review.

### 26.5. Criteria of proof

- API `kubectl auth can-i` tests cho đúng identity/namespace.
- Positive/negative network tests có source và destination rõ.
- PSA enforcement/denial evidence từ namespace lab.
- Effective Pod securityContext và node pool placement.
- PVC/PV isolation/Secret access controls không dùng raw Secret data.
- Audit logs cho cluster-wide changes/port-forward/exec.
- Runtime telemetry và drift alerts.

## 27. Ma trận kiểm chứng: đừng gọi namespace là ranh giới kín khi chưa thử

### 27.1. Viết rõ điều cần chứng minh

Mỗi nhận định isolation phải có **chủ thể**, **tài sản**, **hành động**, **đường truy cập** và **enforcement point**. Câu “team-a không đọc được Secret team-b” chỉ có nghĩa khi kiểm RBAC, quyền tạo Pod/mount, operator/node access và Secret distribution; một phép `kubectl auth can-i` đơn lẻ không chứng minh mọi đường gián tiếp đều bị chặn.

### 27.2. Bảng kiểm bằng chứng

| Giả định | Bằng chứng | Negative test |
|---|---|---|
| App non-root | PodSpec và process effective UID | Root/privileged Pod bị PSA deny |
| Sidecar không đọc files app | VolumeMounts/per-container mount | Dummy file không share không truy cập được |
| Cross-namespace network bị chặn | CNI, NetworkPolicy, listener | Pod không được phép không connect |
| ServiceAccount A không có rights B | Role/RoleBindings và ClusterRoleBindings | `can-i get secrets -n team-b` = no |
| Namespace Restricted | PSA labels, audit và exemptions | Privileged/hostPath Pod denied |
| Tenant không tự sửa guardrails | Permission update namespaces/policies | `can-i patch namespaces` = no |
| Tenant không chiếm host node | Node placement, admission, runtime restrictions | Host namespace fields bị deny |
| PVC khác tenant không dùng chung data | PVC/PV/CSI, reclaim policy, labels | Unauthorized mount/snapshot bị deny |
| Operator không sửa namespace lạ | ServiceAccount RBAC và watch scope | Cross-namespace modify unauthorized |
| Cluster admin rights nhỏ nhất | ClusterRoleBinding, impersonation/audit | Unauthorized cluster-scoped API denied |

### 27.3. Phải có positive control

Một request TCP fail có thể do process đích không listen, DNS sai hoặc app crash, không phải NetworkPolicy bảo vệ. Positive control chứng minh permitted caller truy cập đúng service; negative control chứng minh unauthorized caller bị deny. Với RBAC cũng vậy: kiểm một permission được cho và một permission bị chặn, không thử đọc Secret thật.

### 27.4. Bằng chứng không chứa thông tin bí mật

Báo cáo ghi cluster context, source SA/Pod UID, target resource, namespace, policy names, node, image digest, time và result; không in kubeconfig, raw tokens, Secret YAML hay env chứa passwords.

## 28. Bảo vệ các controls khỏi chính người dùng của namespace

### 28.1. Ai được sửa policy?

Một namespace có `NetworkPolicy` default-deny, `pod-security.kubernetes.io/enforce=restricted` và RBAC hẹp sẽ mất ý nghĩa nếu tenant được tự xóa policies, thay Namespace labels hoặc tự grant quyền cluster-admin.

### 28.2. Ma trận quyền thiết kế

| Actor | Có thể được phép | Không nên mặc định |
|---|---|---|
| App developer | Rollout image approved trong namespace được giao | Patch cluster RBAC/PSA labels |
| CI release identity | Update manifests và image digests đã verify | Impersonate admin, sửa webhooks |
| Security namespace manager | Review/publish NetworkPolicy và RoleBindings | Bỏ global guardrails |
| Operator platform | Update CNI/CSI/ingress qua change control | Truy xuất data tenant không audit |
| App ServiceAccount | Minimal Kubernetes API verbs hoặc không có | `list/watch secrets -A` |
| Incident responder | Scoped containment với approval/TTL | Không log và không rollback |
| GitOps controller | Sync chỉ namespaces cần thiết | Full cluster-wide access cho mọi repository |

### 28.3. Labels là tài sản chính sách

PSA labels và Namespace labels dùng trong NetworkPolicy `namespaceSelector` có thể tác động quyền của nhiều Pods. Không cho tenant tự sửa `access-zone=trusted` nếu trust model dựa vào selector này. Dùng RBAC, admission policies, policy-as-code và audit cho quyền `update/patch namespaces`.

### 28.4. Operators và GitOps có thể vượt ranh giới

Một GitOps controller/External Secrets controller đặt trong `platform-system` vẫn có thể được ClusterRoleBinding hoặc cloud IAM grant quyền nhiều namespaces/cluster/cloud resources. Hạn chế watch scope, identity, source repositories, signer provenance và permissions, kiểm khi operator bị compromise thì blast radius nào còn lại.

### 28.5. Quyền sửa Pod controller cần kiểm

Một user không có quyền `create pods` nhưng có quyền `create deployments`/`jobs` có thể yêu cầu controller tạo workloads. Admission của Pods vẫn phải enforce PSS/custom rules; chỉ hạn chế direct Pod creation không bảo vệ toàn bộ workload paths.

## 29. Chẩn đoán khi ranh giới bị vượt qua

### 29.1. Phân loại theo nguồn

| Quan sát | Nguồn lỗi tiềm năng | Bằng chứng |
|---|---|---|
| User team-a sửa Pod team-b | RoleBinding/ClusterRoleBinding, impersonation | API audit + `kubectl auth can-i` |
| Cross-namespace database connection | No/incorrect NetworkPolicy, app auth | CNI selectors, source/target logs |
| Sidecar gọi admin localhost | Shared Pod network | Pod spec và process listeners |
| App đọc file sidecar sửa | Shared volume | VolumeMounts và file permissions |
| Restricted Namespace nhưng privileged Pod được tạo | PSA mode/exemption hoặc existing Pod | PSA labels/audit/admission |
| Privileged Pod thấy host data | hostPath/host namespaces, runtime | Node/Pod security context |
| Secret bị lộ dù `get` denied | Quyền tạo/mount Pod hoặc node access | Role and Pod/Secret references |
| Tenant ảnh hưởng toàn cluster | Operator/cluster-wide role/webhook | Controller SA, cluster audit |
| PVC chứa dữ liệu cũ | PV reclaim/CSI storage sanitization | PV/StorageClass/storage audit |

### 29.2. Quy trình triage không mở thêm đặc quyền

1. Xác định cluster context, Namespace, Pod UID, ServiceAccount và UTC time.
2. Phân biệt API action, network packet, filesystem access hay node activity.
3. Kiểm RBAC và PSA nếu là API/Pod creation.
4. Kiểm app listener, CNI/NetworkPolicy và app auth nếu là TCP traffic.
5. Kiểm volumes, Secret refs, PVC/PV/CSI nếu là data.
6. Kiểm privileged, hostPath, host network, kubelet/IAM nếu nghi node.
7. Reproduce với dummy resources trong lab được phép.
8. Sửa control nhỏ nhất, chạy positive/negative tests, giữ logs/audit.
9. Không suy cluster bị chiếm chỉ từ một Pod RCE; cũng không loại trừ node compromise vì Namespace khác tên.

### 29.3. Không dùng bypass để chữa lỗi

Không gán `cluster-admin` cho app, bật `privileged`, xóa NetworkPolicy hoặc giảm PSA xuống `privileged` chỉ để pass test. Production emergency phải có approval, TTL, audit và rollback; lab ưu tiên read-only checks và tabletop.

## 30. Incident tabletop: từ compromised Pod tới node và cluster

### 30.1. Timeline giả

```text
09:00 Signed image D1 deployed in team-a namespace.
09:10 Pod also runs metrics sidecar.
09:20 RCE compromises app process.
09:25 App calls sibling localhost admin endpoint.
09:30 Pod ServiceAccount token is mounted.
09:35 SA has a cross-namespace RoleBinding.
09:40 Node co-hosts team-b Pod and privileged platform agent.
09:45 SOC detects unusual Kubernetes API actions.
```

Đây là tabletop, không chạy mã tấn công hoặc truy cập dữ liệu không được phép.

### 30.2. Sơ đồ điều tra

```mermaid
flowchart TD
    ALERT["Unexpected Pod behavior"] --> ID["Pod UID, image digest, SA, node"]
    ID --> POD["Sidecar localhost and volumes"]
    ID --> API["SA RBAC and cluster bindings"]
    ID --> NODE["Host mounts/privileges/kubelet identity"]
    POD --> SCOPE["Determine actually affected resources"]
    API --> SCOPE
    NODE --> SCOPE
    SCOPE --> Q{"Evidence of node or cluster compromise?"}
    Q -->|"No"| CONTAIN["Contain workload and credentials"]
    Q -->|"Yes/suspected"| ESC["Escalate cluster/cloud IR"]
    CONTAIN --> FIX["Restore trusted workload and controls"]
    ESC --> FIX
    FIX --> TEST["RBAC, PSA, CNI, runtime tests"]
    TEST --> MON["Monitor and document findings"]
```

### 30.3. Bằng chứng cần giữ

- UTC timeline, cluster context, Namespace, Pod UID, node pool, image digests.
- App/sidecar/init images, volumes, securityContexts, SA identity.
- Role/RoleBinding/ClusterRole/ClusterRoleBinding subjects và rules.
- PSA labels/exemptions và audit metadata.
- NetworkPolicy/CNI paths, traffic source/destination, DNS logs.
- PVC/PV/CSI references, Secret mounts **không lấy raw Secret data**.
- Kubelet/runtime and cloud IAM audit khi có quyền.
- Actual containment/approval/rollback và unverified assumptions.

### 30.4. Phân biệt các mức ảnh hưởng

- **Container:** attacker điều khiển process với privileges hiện có.
- **Pod:** sibling localhost, shared files, SA credentials có thể bị lợi dụng.
- **Namespace:** Pod creation/Secret mounts và API object permissions.
- **Cross-namespace:** Network/application auth, RBAC grants.
- **Node:** chỉ khi có evidence host privileges/kernel exploit.
- **Cluster/cloud:** chỉ khi có evidence controller/kubelet/cluster-wide IAM paths.

Một Pod RCE **không tự động** là node escape; node compromise cũng không bị giới hạn trong một Kubernetes Namespace.

### 30.5. Không xóa toàn Namespace để “khắc phục”

`kubectl delete namespace` có thể phá service, xóa resources và evidence. Incident lead phải chọn containment có scope nhỏ nhất, preserve logs/snapshots cần thiết và phối hợp credential revocation theo IR policy.

**Tiêu chí hoàn thành:** bảng confirmed/plausible/unknown paths, controls thất bại, negative tests, owner và kế hoạch rollback/monitoring.

## 31. Lab 1 — Phân biệt Linux namespace và Kubernetes Namespace

### 31.1. Mục tiêu

Dùng read-only API discovery và phân tích sơ đồ để chứng minh một Kubernetes Namespace không phải Linux network/PID/mount namespace chung của mọi Pods. Không tạo resources mới.

### 31.2. Dữ liệu tabletop

```text
Cluster dev:
  Namespace team-a:
    Pod a1 on Node-1
    Pod a2 on Node-2
  Namespace team-b:
    Pod b1 on Node-1
  Namespace data:
    Pod database on Node-2

a1 and b1 share Node-1 kernel but not their Pod net namespaces.
a1 and a2 share API namespace team-a, but are on different nodes.
```

### 31.3. Lệnh read-only tùy chọn

```bash
# Chỉ với cluster lab/context được cấp quyền.
kubectl config current-context
kubectl get namespaces
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl -n team-a get pods -o wide
```

Nếu quyền RBAC không cho `get namespaces` hoặc `get pods`, ghi permission denied và dùng dữ liệu tabletop; không xin cluster-admin chỉ để chạy lab.

### 31.4. Bảng học viên điền

| Hai đối tượng | Chung cái gì? | Không nên suy điều gì? |
|---|---|---|
| Container app và sidecar trong a1 | Pod network/localhost, một số volumes | Rootfs hoặc PID namespace luôn chung |
| a1 và a2 | Kubernetes Namespace team-a | Cùng node/kernel networking hoặc file mounts |
| a1 và b1 | Node-1 kernel/kubelet | Kubernetes Namespace giống nhau |
| a2 và database | Node-2 kernel | Cùng RBAC/Secret access |
| Team-a và team-b | Cluster API/control plane | Auto network deny hoặc hard isolation |

### 31.5. Kiểm tra hiểu đúng

1. `get pods -n team-a` có thể liệt kê Pod team-b không? Không qua lệnh/filter này.
2. Team-a Pod có thể TCP connect team-b Pod không? Có thể nếu route và policies cho phép.
3. `kubectl -n team-a get nodes` có nghĩa Nodes ở team-a không? Không, Node là cluster-scoped.
4. Một node failure có thể làm Pods hai Namespaces cùng mất không? Có nếu cùng node.
5. Hai `Deployment/api` cùng tên nhưng ở hai namespaces có phải cùng object không? Không.

**Tiêu chí đạt:** phân biệt đúng Linux namespace, Pod boundary, API Namespace và node placement; không đọc bất kỳ Secret contents nào.

## 32. Lab 2 — Hai containers trong cùng Pod: localhost, PID, volumes

### 32.1. Mẫu Pod để đọc

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: siblings-review
  namespace: security-lab
spec:
  shareProcessNamespace: false
  automountServiceAccountToken: false
  volumes:
    - name: data
      emptyDir: {}
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      ports:
        - containerPort: 8080
      volumeMounts:
        - name: data
          mountPath: /work
          readOnly: true
    - name: telemetry
      image: registry.example.invalid/lab/telemetry@sha256:<DIGEST2>
      ports:
        - containerPort: 9090
      volumeMounts:
        - name: data
          mountPath: /work
```

Đây là dữ liệu tabletop, chưa deploy vì digest giả và security contexts thiếu.

### 32.2. Nhiệm vụ

1. App và telemetry có cùng `localhost` không? **Có**, vì chung Pod network namespace.
2. `containerPort` tự bật listener? **Không**, process phải bind/listen.
3. Telemetry có thể connect `127.0.0.1:8080` nếu app listen? **Có thể**.
4. Hai containers có rootfs giống nhau không? **Không**, chỉ share volumes đã mount.
5. App `/work` readOnly có làm volume bất biến không? **Không**; telemetry có thể ghi từ mount khác nếu DAC/LSM cho phép.
6. `shareProcessNamespace:false` có chia PID tree không? **Không mặc định**.
7. `automountServiceAccountToken:false` có thu hồi RBAC rights không? **Không**, chỉ tránh auto-mount token.
8. Pod sidecar privileged có làm threat model khác không? **Có**, nó có thể mở đường ra host.

### 32.3. Positive/negative table

| Test với dummy resource | Expected |
|---|---|
| Telemetry gọi localhost:8080 | Possible PASS nếu app listen |
| Pod khác gọi app chỉ bind loopback | Expected fail qua Pod IP |
| App đọc `/work/data.txt` shared | PASS nếu file tồn tại và có quyền |
| App ghi `/work` read-only mount | DENY |
| Telemetry ghi shared `/work` | Có thể PASS nếu quyền cho phép |
| Telemetry đọc image rootfs app | Không tự có đường mount |
| Telemetry xem app PID | Không mặc định nếu PID namespace khác |

**Tiêu chí đạt:** chỉ rõ ranh giới shared network/volumes/identity và những thành phần không tự chia sẻ. Không chạy privileged Pods hay đọc file process/Secret thật.

## 33. Lab 3 — RBAC Namespaced vs Cluster-scoped và kiểm tra ServiceAccount

### 33.1. Mục tiêu và scope

Chỉ dùng RBAC declarations của resource giả và `kubectl auth can-i` cho **identity hiện tại** trên cluster lab có quyền. Không tạo hoặc impersonate ServiceAccount lạ, không đọc Secrets thật.

### 33.2. Mẫu quyền chỉ đọc

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: docs-reader
  namespace: security-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: settings-reader
  namespace: security-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["safe-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: docs-reader-binding
  namespace: security-lab
subjects:
  - kind: ServiceAccount
    name: docs-reader
    namespace: security-lab
roleRef:
  kind: Role
  name: settings-reader
  apiGroup: rbac.authorization.k8s.io
```

Đây là manifest chỉ để review; chưa tạo SA/ConfigMap trên cluster. RoleBinding này không cấp `get secrets`, không `list configmaps` và không phải ClusterRoleBinding.

### 33.3. Bảng kỳ vọng nếu identity chỉ có binding trên

| Resource/action | Namespace | Expected |
|---|---|---|
| `get configmap safe-settings` | security-lab | ALLOW |
| `get configmap other-settings` | security-lab | DENY |
| `list configmaps` | security-lab | DENY |
| `get secrets` | security-lab | DENY |
| `get configmap safe-settings` | team-b | DENY |
| `patch nodes` | cluster | DENY |
| `create clusterrolebindings` | cluster | DENY |

**Lưu ý:** Actual privileges là union của **mọi** roles/bindings và default discovery permissions, nên nếu SA còn binding khác, results có thể khác. Không dùng role này để suy toàn quyền nếu chưa review effective RBAC.

### 33.4. Lệnh chỉ đọc của tài khoản người học

```bash
kubectl config current-context
kubectl -n security-lab auth can-i get configmaps
kubectl -n security-lab auth can-i get secrets
kubectl -n security-lab auth can-i create pods
kubectl auth can-i patch nodes
```

Các lệnh trên kiểm **principal đang đăng nhập**, không phải SA docs-reader. `--as=system:serviceaccount:...` cần impersonation permission; không tự giả mạo SA hoặc dùng token của SA khác.

### 33.5. Nhiệm vụ nâng cao

Một RoleBinding trong `team-b` tham chiếu ClusterRole `view` và subject `system:serviceaccount:security-lab:docs-reader`. Hỏi: quyền trong team-b có thể thay đổi không? **Có** nếu RoleBinding thực tồn tại và rules phù hợp; RoleBinding vẫn ở scope `team-b`, không biến thành cluster-wide grant.

**Tiêu chí đạt:** vẽ subject→role→binding→scope, phân biệt RoleBinding tới ClusterRole với ClusterRoleBinding, kiểm allow và deny theo đúng identity.

## 34. Lab 4 — Secret boundary và quyền tạo Pod: tabletop không đọc dữ liệu thật

### 34.1. Tình huống

```text
Namespace: team-a
  Secret: sandbox-token (dummy name only)
  Developer role:
    can create pods
    cannot get/list secrets

Namespace: team-b
  Secret: production-token
  Developer role:
    no create pods, no get/list secrets

Other facts:
  developer cannot update Namespace labels
  PSA Restricted enabled both namespaces
```

### 34.2. Câu hỏi

1. Người dùng không có `get secrets` nhưng có `create pods` trong team-a. Có cần đánh giá khả năng mount `sandbox-token` vào Pod không? **Có**. Kubernetes Secret security docs cảnh báo gián tiếp này.
2. Điều đó tự cấp quyền mount `production-token` ở team-b không? **Không**, Pod/Secret references thường được scoping trong namespace và RBAC/admission quyết định thao tác.
3. `create deployments` có cần review tương tự `create pods` không? **Có**, controllers có thể tạo Pod.
4. Pod `automountServiceAccountToken: false` có làm Secret volume khác tự mất không? **Không**; chỉ tác động auto-mount ServiceAccount credentials.
5. Nếu tenant dùng privileged Pod với hostPath, node-local Secrets của Pod khác có thể gặp nguy cơ gì? **Nguy cơ host-level exposure**, phải reject.
6. Base64 `Secret.data` có phải encryption? **Không**.
7. Nếu user có `list secrets`, có thể đọc data qua API không? **Có**, `list` cần giới hạn chặt.
8. Một admin xóa Namespace có bảo đảm xóa dữ liệu của PV/backup không? **Không**, phụ thuộc storage lifecycle.

### 34.3. Negative tests trên giấy

| Action | Expected theo chính sách |
|---|---|
| Developer `get secrets` team-a | DENY |
| Developer `create pods` team-a | ALLOW, **nhưng** cần admission mount/security review |
| Developer `create pods` team-b | DENY |
| Developer `patch namespaces` | DENY |
| Team-a Pod dùng Secret team-b bằng reference trực tiếp | Không cho phép cross-namespace Secret volume reference theo Pod API |
| Privileged/hostPath Pod team-a | DENY theo Restricted/admission |
| In-pod Kubernetes API token không cần | `automountServiceAccountToken:false` |
| External secret manager identity | Separate IAM policy, không giả RBAC điều khiển |

### 34.4. Đề xuất remediation

Phân vùng workloads theo nhu cầu Secrets, hạn chế `create/patch` Pods/Deployments, dùng PSA Restricted, approval cho volume refs/SA, short-lived/rotatable credentials, Kubernetes encryption at rest và cloud secret store policy riêng. Kiểm API audit theo metadata, **không in Secret values trong báo cáo**.

**Tiêu chí đạt:** phân biệt direct API rights và indirect Secret access qua workload creation, có giới hạn rõ namespace/node/cluster.

## 35. Lab 5 — Cross-namespace NetworkPolicy và lỗi AND/OR selectors

### 35.1. Mục tiêu

Thiết kế policy cho API Pod trong `payments-prod` chỉ nhận TCP/8443 từ Pods có label `role=gateway` **và** thuộc Namespace đã được platform gán `access-zone=frontend`. Không apply policy lên production; dùng tabletop hoặc namespace lab với CNI support được xác minh.

### 35.2. Policy để review

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: payments-only-gateway
  namespace: payments-prod
spec:
  podSelector:
    matchLabels:
      app: payments
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              access-zone: frontend
          podSelector:
            matchLabels:
              role: gateway
      ports:
        - protocol: TCP
          port: 8443
```

`namespaceSelector` và `podSelector` nằm **trong cùng item** `from` nên kết hợp AND. Nếu đặt thành hai list items:

```yaml
from:
  - namespaceSelector:
      matchLabels:
        access-zone: frontend
  - podSelector:
      matchLabels:
        role: gateway
```

nghĩa có thể allow **mọi Pods từ frontend namespace** hoặc **gateway Pods thuộc namespace của policy**, chứ không phải giao của cả hai điều kiện. Đây là policy widening dễ bỏ sót khi review YAML.

### 35.3. Matrix

| Client | Namespace label | Pod label | Expected |
|---|---|---|---|
| Gateway F1 | `access-zone=frontend` | `role=gateway` | ALLOW TCP/8443 |
| Worker F2 | `access-zone=frontend` | `role=worker` | DENY |
| Gateway X1 | `access-zone=other` | `role=gateway` | DENY |
| Arbitrary tenant Pod | `access-zone=other` | `role=other` | DENY |
| Cùng Pod app container | N/A | N/A | Loopback path không bị chặn theo Pod NetworkPolicy |
| Node hostNetwork agent | Implementation-dependent | N/A | Không suy kết quả từ policy này |

### 35.4. Lưu ý policy tổng hợp

Các NetworkPolicies chọn cùng Pod có **allow rules cộng dồn**. Một policy khác `allow-all-ingress` có thể làm matrix DENY ở trên không còn đúng. Kiểm toàn bộ policies và CNI dataplane, không chỉ một file.

### 35.5. Checklist thực nghiệm khi có cluster lab

1. Verify cluster context, namespace labels và CNI capability.
2. Kiểm API đang listen đúng Pod IP/8443 bằng approved positive test.
3. Tạo dummy client Pods *chỉ khi được cấp phép*, không truy cập real payments.
4. Test from F1 và F2 (expected allow/deny).
5. Test from X1 và ghi source namespace/pod labels.
6. Nếu đã bật egress default-deny ở client, bổ sung egress rule cần thiết cho **positive** path.
7. Verify actual results/observability, không gán mọi timeout cho policy.
8. Không cho tenant tự patch `access-zone` labels.

**Tiêu chí đạt:** phân biệt YAML selector AND vs OR, policy union và ranh giới thực thi CNI, không gọi NetworkPolicy là API RBAC hay L7 authentication.

## 36. Lab 6 — Restricted Pod Security Admission và policy bypass cases

### 36.1. Mục tiêu

Phân tích một namespace có labels:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Không apply manifest này vào namespace hiện hành khi chưa review — có thể chặn tạo Pods. Nếu cần pin version, dùng `*-version` theo Kubernetes minor version của cluster sau khi đã xác minh docs.

### 36.2. Candidate Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-review
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/lab/app@sha256:<APPROVED_DIGEST>
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
```

Đây là mẫu phân tích, chưa hoàn chỉnh production spec vì image/digest giả và workload requirements chưa xác minh; kiểm các trường PSS theo Kubernetes version.

### 36.3. Negative tests

| Thay đổi trên Pod mẫu | Expected theo Restricted |
|---|---|
| `privileged: true` | DENY |
| `hostPID: true` | DENY |
| `hostNetwork: true` | DENY |
| Thêm volume `hostPath: /var/run` | DENY |
| `allowPrivilegeEscalation: true` | DENY |
| `runAsUser: 0` | DENY |
| Container thêm `CAP_SYS_ADMIN` | DENY |
| Bỏ `capabilities.drop: ALL` | DENY |
| `seccompProfile: Unconfined` | DENY |
| Add sidecar `privileged: true` | DENY toàn Pod |
| Add ephemeral container ngoài yêu cầu PSS | DENY khi đường admission/validation kiểm |
| Pod đúng các fields nhưng app cần ghi cache | Có thể lỗi runtime; PSA không kiểm business readiness |

### 36.4. Enforce/audit/warn

`enforce` thực chặn ở admission; `audit` ghi annotation vào audit event và `warn` thông báo caller. Dùng `warn`/`audit` để chuẩn bị migration có ích, nhưng **không** gọi đó là preventive control.

### 36.5. Kiểm thực tế mà không phá cluster

Với quyền lab, có thể đọc labels và cluster version:

```bash
kubectl version --client
kubectl get namespace security-lab --show-labels
kubectl -n security-lab get pods
```

Server-side dry-run (nếu được phê duyệt) có thể đi qua admission/webhooks nhưng **không persist** resource; các webhooks cần được cấu hình hỗ trợ dry-run/sideEffects đúng, nên không coi nó hoàn toàn vô hại ở môi trường production. Khi không có quyền, dùng bảng trên thay vì xin admin.

**Tiêu chí đạt:** nhận diện mọi container types, phân biệt admission request với runtime enforcement và biết exemptions/versioning của PSA có thể đổi kết quả.

## 37. Lab 7 — Dedicated nodes, PV/PVC và chọn mô hình tenant isolation

### 37.1. Bài toán

```text
Cluster shared:
  Namespace alpha: app workloads; secrets alpha
  Namespace beta:  customer-supplied jobs; secrets beta

Nodes:
  node-a: general pool, alpha Pods and platform agents
  node-b: general pool, beta Pods
  node-c: sandbox pool, specialized runtime

Storage:
  PVC alpha/data -> PV pv-100
  PVC beta/data  -> PV pv-200
  CSI controller manages both
```

Team beta muốn chạy code được khách hàng tải lên, không tin cậy. Team alpha lưu dữ liệu tài chính. Hãy đề xuất boundary mạnh hơn chỉ tạo hai Kubernetes Namespaces.

### 37.2. Ranh giới cần phân tích

1. Nếu một beta Pod thoát container trên node chung với alpha, alpha bị ảnh hưởng thế nào?
2. Khi beta chuyển sang node-c, có hết đường cross-namespace API RBAC không?
3. Nếu CSI controller có cluster-wide quyền, Node isolation có ngăn controller bị compromise truy cập cả alpha và beta không?
4. `PVC` namespaced nhưng `PV` cluster-scoped có ý nghĩa gì với data lifecycle?
5. Nếu `Retain` PV chưa sanitize rồi gán tenant khác, risk gì?
6. Chỉ dùng `nodeSelector` do tenant có thể sửa có đảm bảo tenant không đổi pool không?
7. Khi nào cần sandbox runtime, dedicated cluster hay dedicated cloud account?
8. Nếu hai clusters chung external Secret Store IAM, dedicated cluster có tự bảo vệ được không?

### 37.3. Ma trận đề xuất

| Mức | Điều kiện tối thiểu | Risk còn lại |
|---|---|---|
| Namespace separation | RBAC, PSA Restricted, NetworkPolicy, quotas, Secrets/storage controls | Shared node/kernel/API/CNI/CSI |
| Dedicated node pools | Admission-locked placement + taints, node credentials restricted | Shared control plane/controllers/cloud IAM |
| Sandboxed runtime | Per-Pod sandbox và supported RuntimeClass | Config/runtime version và external API risks |
| Dedicated cluster | Independent API/etcd/node identities | Shared cloud credentials/registry/network possible |
| Dedicated cloud account/infra | IAM/data plane/operations separation | Supply-chain/vendors/human privileges remain |

### 37.4. Storage negative tests trên giấy

| Test | Expected |
|---|---|
| Pod beta trực tiếp claim PVC alpha/data | Không thể reference khác Namespace qua normal Pod PVC API |
| SA beta `get PVC alpha` khi không RBAC | DENY |
| Beta Pod có hostPath privileged tới node PV data | DENY bởi admission; không dùng làm test thật |
| `ReadWriteOnce` PV được mount bởi nhiều Pods cùng node | Có thể tùy driver; không coi access mode là per-tenant ACL |
| CSI snapshot user có cloud permissions dư | Risk cross-tenant backup exposure |
| PV `Retain` được reuse không wipe | Data residue, remediation needed |
| Tenant tự set nodeName vào alpha pool | Should DENY via admission/placement governance |
| Cluster admin đọc PV metadata | Có thể theo RBAC; không tự truy cập backend bytes nếu IAM riêng |

### 37.5. Kết quả nộp

Một **trust-boundary diagram** từ tenant → Namespace/RBAC → Pod/CNI/PSA → node/runtime → CSI/PV → cluster controllers/cloud IAM, kèm owner/exception/test for each boundary.

**Tiêu chí đạt:** chứng minh Namespace/PVC/node pool chỉ giải quyết từng khía cạnh; nêu được khi nào sandbox/dedicated cluster cần cho untrusted code.

## 38. Lab 8 — Tabletop incident: blast radius từ container đến cluster

### 38.1. Timeline

```text
09:00 payments-api Pod D1 deployed in payments-prod, non-root.
09:05 Pod also has a metrics sidecar, shared network + emptyDir.
09:10 Application suffers RCE from an HTTP request.
09:15 Attacker-controlled process sends requests to sidecar localhost.
09:20 ServiceAccount token is auto-mounted and API calls appear.
09:25 SA has an unintended RoleBinding in finance namespace.
09:30 SOC finds a privileged DaemonSet agent on same worker node.
09:35 Operator reports unexplained RBAC events from another identity.
```

Tất cả đều giả định. **Không thực hiện exploit, không truy cập Secret contents hoặc host socket**.

### 38.2. Các nhánh suy luận

```mermaid
flowchart TD
    RCE["Compromised app container"] --> POD["Shared Pod localhost/volume/SA identity"]
    POD --> NET["Possible data-plane calls"]
    POD --> RBAC["Kubernetes API permissions"]
    RCE --> HOST{"Evidence host privileges/kernel exploit?"}
    NET --> DATA["Assess actual backend data access"]
    RBAC --> API["Assess cross-namespace RoleBinding"]
    HOST -->|"No"| ONLY["Do not presume node compromise"]
    HOST -->|"Yes/suspected"| NODE["Node containment and forensic review"]
    NODE --> CLOUD["Check kubelet/controller/cloud IAM"]
    API --> SCOPE["Confirmed vs suspected vs unknown impact"]
    DATA --> SCOPE
    ONLY --> SCOPE
    CLOUD --> SCOPE
    SCOPE --> RECOVERY["Restrict, rebuild, verify, monitor"]
```

### 38.3. Điều người học phải xác nhận

- PodSpec images, init/sidecars, shared volumes, process namespace settings.
- ServiceAccount identity/token mount and actual RBAC grants.
- Namespace PSA labels, Pod Security compliance.
- NetworkPolicy source/target traffic; default-deny implementation evidence.
- Node name/pool, other Pods on same node, privileged platform agents (metadata only).
- API audit `user`/`verb`/`resource`/`namespace`; cloud IAM calls if any.
- CSI/PVC mounting/Secret references, not data.
- Image digest/SBOM/signature and runtime securityContext.
- Credential rotation/redeployment and evidence preservation plan.

### 38.4. Incident decision table

| Finding | Confirmed? | Scope/action |
|---|---|---|
| App RCE exploited | Yes in scenario | Isolate app and patch/rebuild |
| Sidecar localhost was reachable | Yes if logs confirm calls | Review sidecar API, auth, separate Pods |
| SA RoleBinding in finance | Binding exists; API activity needs evidence | Restrict RBAC, investigate cross-namespace actions |
| Node co-hosts privileged agent | Co-location only | Not proof agent or node compromised |
| Kubelet credentials stolen | Unknown | Preserve/analyze node evidence if indicators |
| Cluster-admin permissions abused | Unknown | Verify audit; don't claim without evidence |
| Cloud bucket exfiltration | Unknown | Check workload/cloud IAM logs |
| Secret contents exposed | Unknown | Investigate Secret references/rotations as risk dictates |

### 38.5. Recovery plan

1. Record UTC timeline, scope and authorized IR owner.
2. Preserve API, CNI, node and workload logs before destructive actions when practical.
3. Restrict affected Pod/SA/network paths and remove unneeded cross-namespace grant by approved change.
4. Review sidecar/API localhost trust and shared volumes.
5. Assess co-resident Pods only if indicators imply node risk; escalate node isolation if needed.
6. Rebuild from reviewed image and signed digest, patch application and dependencies.
7. Enforce PSA Restricted, minimal SA, NetworkPolicy and approved node pool.
8. Re-run positive functionality and negative cross-boundary tests.
9. Rotate credentials/keys with evidence-based scope.
10. Keep residual risks, unknowns, notification and follow-up owner in postmortem.

### 38.6. Báo cáo mẫu

```text
Case ID and UTC timeline:
Source/target Pods and namespaces:
Container images/digests:
Pod UID, node and pool:
ServiceAccount/RBAC grants:
Shared localhost/volumes:
Actual application/API/network evidence:
Confirmed affected resources:
Possible but unverified escalations:
Containment / change approvals:
Token/key rotation decision:
Rebuild/PSA/NetworkPolicy/runtime tests:
Remaining gaps, owners and deadlines:
```

**Tiêu chí đạt:** phân tầng container → Pod → Namespace → node → cluster → cloud, không nhầm một quyền API với kết nối mạng hoặc tự nhận node/cluster bị chiếm khi chưa có evidence.

## 39. Checklist kiểm tra ranh giới Kubernetes trước production

### 39.1. Container và Pod

- [ ] App image digests/SBOM/CVE/provenance và signer được kiểm đúng release.
- [ ] Container chạy non-root, không `privileged`, drop capabilities `ALL`.
- [ ] `allowPrivilegeEscalation: false` và seccomp `RuntimeDefault`/`Localhost` khi phù hợp.
- [ ] AppArmor/SELinux effective state được xác minh trên node hỗ trợ.
- [ ] Read-only rootfs, writable volumes và process UID/GID được review.
- [ ] Không có runtime socket, host credentials hoặc hostPath không được duyệt.
- [ ] CPU/memory/PID controls đúng workload behavior.
- [ ] Inventory tất cả app/init/native sidecar/ephemeral container images.
- [ ] Hiểu các containers cùng Pod chia sẻ localhost/IP/ports và IPC.
- [ ] Không giả mọi rootfs/PID namespaces giữa containers đều chung.
- [ ] Shared volumes được xem từ góc nhìn từng container, gồm readOnly/writeable.
- [ ] Sidecar không được truy cập Secret mounts hoặc SA token ngoài nhu cầu.
- [ ] `automountServiceAccountToken: false` khi workload không cần Kubernetes API.
- [ ] Localhost admin/metrics/debug endpoints không bị sibling lạm dụng.
- [ ] Mọi containers đáp ứng PSS/PSA yêu cầu, không chỉ main container.

### 39.2. Kubernetes Namespace và API RBAC

- [ ] Namespace được gắn owner/tenant/environment có governance.
- [ ] Xác định namespaced vs cluster-scoped objects bằng API discovery.
- [ ] Review Role/RoleBinding và ClusterRole/ClusterRoleBinding riêng.
- [ ] Không có wildcard verbs/resources hoặc cross-namespace grant ngoài ý định.
- [ ] ServiceAccount chuyên biệt có verbs/resources/resourceNames tối thiểu.
- [ ] Quyền `impersonate`/`bind`/`escalate` được giới hạn.
- [ ] Quyền tạo/sửa Pods/Deployments/Jobs được xem như đường mount Secrets gián tiếp.
- [ ] `get secrets: no` không bị coi là chứng minh Secret confidentiality tuyệt đối.
- [ ] Default SA không có cluster-wide grants.
- [ ] SA token audience/expiry/external IAM mapping đã review.
- [ ] Không cho tenant tự sửa PSA labels hoặc NetworkPolicy trust labels.
- [ ] `audit`/`warn` không bị hiểu nhầm là `enforce`.
- [ ] RBAC API permissions không bị nhầm với network traffic permissions.

### 39.3. Network và Service

- [ ] CNI implement NetworkPolicy thật, không chỉ YAML objects.
- [ ] Default-deny ingress/egress áp ở trust zones cần thiết.
- [ ] DNS/metrics/health traffic được allow hẹp theo nhu cầu.
- [ ] `namespaceSelector` và `podSelector` kết hợp AND/OR đúng ý định.
- [ ] Review union of all NetworkPolicy allow rules chọn target Pod.
- [ ] Có positive và negative tests từ đúng client Pods/namespaces.
- [ ] App auth/TLS/mTLS vẫn được áp dù internal Service ClusterIP.
- [ ] HostNetwork/NodePort/Ingress/Gateway/port-forward có kiểm độc lập.
- [ ] Không suy “namespace khác” nghĩa packet mặc định bị chặn.
- [ ] Tên DNS đầy đủ không bị coi là authorization.


### 39.4. Node, storage và cluster

- [ ] Node pool/RuntimeClass placement và taints/affinity có admission chống bypass.
- [ ] Kernel/kubelet/runtime/CNI/CSI được patch và giám sát theo CVEs.
- [ ] Không có hostPath, privileged hoặc hostNetwork/hostPID ngoài approved system workloads.
- [ ] Có sandbox/dedicated node pool hoặc cluster cho untrusted code khi threat model cần.
- [ ] PVC, PV, StorageClass, CSI backend access, reclaim/sanitization đã review.
- [ ] `ReadWriteOnce` không bị hiểu thành “chỉ một Pod”.
- [ ] Snapshots, backups, storage keys và encryption có tenant ownership.
- [ ] Secret data encryption at rest/rotation và node-local exposure được đánh giá.
- [ ] Cluster-scoped webhooks/CRDs/roles/controllers có owner, limited RBAC, audit.
- [ ] External cloud IAM, registry, GitOps và Secret Store không phá isolation.

### 39.5. Kiểm chứng và incident readiness

- [ ] Mỗi boundary có positive **ALLOW** và negative **DENY** test.
- [ ] Network DENY được chứng minh cùng positive control, không chỉ timeout.
- [ ] `kubectl auth can-i` kiểm đúng identity, không mượn token trái phép.
- [ ] PSA enforce/exemptions và CNI actual enforcement được kiểm.
- [ ] Không chạy privileged Pods, đọc Secrets thật hay scan mạng ngoài scope.
- [ ] API audit thu identity/verb/namespace/Pod UID và UTC time, không lộ token.
- [ ] Monitor drift của RBAC, PSA labels, policies, nodes và operator identities.
- [ ] Incident runbook phân biệt container/Pod/namespace/node/cluster/cloud scope.
- [ ] Exception và break-glass có approval, owner, TTL, audit và rollback.
- [ ] Kết luận chỉ dựa evidence từ nơi enforcement thực sự hoạt động.

## 40. Những ngộ nhận về boundary cần loại bỏ

| Nhận định sai | Điều đúng |
|---|---|
| “Linux namespace = Kubernetes Namespace.” | Linux namespace cô lập kernel resources; Kubernetes Namespace scope API objects. |
| “Namespace tạo kernel riêng.” | Pods vẫn dùng worker node kernel. |
| “Namespace khác thì network tự chặn.” | NetworkPolicy/CNI/app auth mới kiểm data plane. |
| “Một Namespace nằm trên một node.” | Pods nhiều namespaces có thể cùng node. |
| “Pod chỉ có một container.” | App/init/sidecars/ephemeral containers có thể cùng Pod. |
| “Containers cùng Pod có localhost khác nhau.” | Chúng chia sẻ Pod network namespace. |
| “Sidecar không thể gọi admin localhost của app.” | Có thể gọi nếu listener cho phép. |
| “Containers cùng Pod luôn chung PID namespace.” | Không mặc định; `shareProcessNamespace` mới bật chia sẻ. |
| “Containers cùng Pod chung rootfs.” | Rootfs riêng, trừ mounted volumes chung. |
| “App mount readOnly nghĩa volume bất biến.” | Sibling writer có thể thay dữ liệu source. |
| “ServiceAccount luôn riêng từng container.” | ServiceAccount identity gắn Pod; token exposure cần xem. |
| “Tắt automount xóa RBAC rights.” | Chỉ tránh auto-mount token. |
| “SA namespace A không thể có quyền B.” | RoleBinding B có thể bind SA A. |
| “RoleBinding tới ClusterRole là cluster-wide.” | Binding giới hạn namespace resources ở namespace của nó. |
| “ClusterRoleBinding chỉ trong namespace SA.” | Có thể cấp cluster-wide rights theo rules. |
| “RBAC chặn HTTP Pod-to-Pod.” | RBAC kiểm API requests, không là CNI firewall. |
| “`get secrets=no` chứng minh Secret hoàn toàn kín.” | Quyền tạo Pod/mount Secret có thể là đường đọc gián tiếp. |
| “Base64 trong Secret là mã hóa.” | Base64 encoding, cần encryption at rest. |
| “Một Pod privileged không thể thấy Secret Pod khác node.” | Node-local privileged compromise có thể đe dọa Secrets co-resident. |
| “ClusterIP là app authentication.” | Network virtual endpoint không thay auth. |
| “Không khai containerPort thì app không listen.” | Process bind thực, containerPort là metadata. |
| “Không có NetworkPolicy tức default deny.” | Workloads thường non-isolated theo direction thiếu policy. |
| “Tạo NetworkPolicy là nó tự enforce.” | CNI plugin phải implement. |
| “NetworkPolicy có ordered deny rules.” | Standard rules cộng dồn allowed connections. |
| “podSelector và namespaceSelector ở hai list items nghĩa AND.” | Hai items OR; cùng item mới AND. |
| “Policy deny ingress cũng deny egress.” | Hai hướng xét riêng. |
| “NetworkPolicy chặn localhost trong Pod.” | Containers cùng Pod share network endpoint. |
| “NetworkPolicy chặn mọi hostNetwork traffic.” | Implementation-dependent; node traffic đặc biệt. |
| “ReadWriteOnce chỉ một Pod.” | Thường là một node, không tự bảo đảm per-Pod. |
| “PVC và PV đều namespaced.” | PVC namespaced; PV cluster-scoped. |
| “Namespace bị xóa nghĩa PV backup đã xóa.” | Reclaim/snapshot/backup lifecycle riêng. |
| “Node pool riêng nghĩa control plane riêng.” | API/controllers/CNI/CSI vẫn có thể shared. |
| “Taints là boundary không bypass được.” | Cần admission khóa placement, labels và tolerations. |
| “Sandbox runtime tự kiểm API RBAC.” | Sandbox giảm kernel attack surface, không thay API identity. |
| “PSA Restricted đồng nghĩa mọi data/network isolated.” | PSS kiểm PodSpec, cần NetworkPolicy/app auth/secrets separately. |
| “PSA warn hoặc audit là deny.” | Chỉ enforce chặn admission. |
| “PSA sửa luôn Pods đang chạy khi label đổi.” | Admission trên requests, cần kiểm workloads hiện hữu. |
| “YAML có securityContext nghĩa kernel chắc đã enforce.” | Cần node/runtime effective evidence. |
| “`kubectl -n team-a get nodes` chỉ liệt kê node của team-a.” | Node cluster-scoped. |
| “Operator trong namespace riêng chỉ ảnh hưởng namespace đó.” | Controller SA/ClusterRoleBinding có thể rộng. |
| “Dedicated cluster là đủ dù chung cloud IAM.” | Cloud account, GitOps, registry, IAM có thể nối trust. |
| “Một curl fail chứng minh NetworkPolicy deny.” | Cần positive control và kiểm app/DNS/route. |
| “Một can-i DENY chứng minh không còn đường khác.” | Kiểm quyền tạo Pod, token, cross-binding, API khác. |
| “Một Pod RCE mặc nhiên là cluster-admin compromise.” | Phải tìm evidence node/API escalation. |
| “RCE chỉ ảnh hưởng một namespace do tên khác.” | Node/shared service/API rights có thể vượt phạm vi. |
| “Có image signature nghĩa runtime isolation đủ.” | Signature và runtime/tenancy isolation khác nhau. |
| “Có ResourceQuota nghĩa không còn noisy neighbor.” | Quota không chặn mọi network/storage/node/API exhaustion. |
| “HostPath đơn giản như emptyDir.” | HostPath kết nối node host resources, risk lớn. |
| “Có thể debug bằng privileged Pod không cần approval.” | Phải có authorization và IR/change control. |

## 41. Câu hỏi ôn tập và đáp án định hướng

1. **Linux namespace là gì?** Cơ chế kernel cô lập góc nhìn một loại tài nguyên cho processes.
2. **Kubernetes Namespace là gì?** Phạm vi tên/API resources và policy grouping trong cluster.
3. **Hai khái niệm trên có giống nhau?** Không.
4. **Pods khác Namespaces có thể dùng chung node?** Có.
5. **Containers trong Pod có cùng network namespace?** Thường có trong Linux Pod model.
6. **Sidecar có gọi app localhost được không?** Có nếu app listen và quyền cho phép.
7. **Hai containers trong Pod có cùng rootfs không?** Không, trừ dữ liệu volumes được mount chung.
8. **PID namespace giữa containers mặc định có chung?** Không, trừ shareProcessNamespace/hostPID cấu hình khác.
9. **`shareProcessNamespace` có bảo đảm ptrace mọi process không?** Không, cần UID/caps/LSM/kernel permissions.
10. **`hostPID` khác `shareProcessNamespace` thế nào?** Host PID vs Pod-shared PID.
11. **Đường nào cho sidecar sửa files app đọc?** Shared writable volume/permissions.
12. **Read-only volume mount có ngăn writer container khác không?** Không.
13. **ServiceAccount thuộc phạm vi nào?** Namespaced object; identity dùng bởi Pods.
14. **Một SA namespace A có thể có quyền B?** Có qua binding phù hợp.
15. **Default SA có mặc định cluster-admin?** Không, thường rất hạn chế.
16. **Token tự project có tính chất gì?** Thường short-lived/rotating, bearer credential; cần bảo vệ.
17. **`automountServiceAccountToken:false` làm gì?** Ngăn tự mount token, không xóa RBAC permission.
18. **RoleBinding và ClusterRoleBinding khác nhau?** Namespace grant vs cluster-wide grant scope.
19. **RoleBinding tham chiếu ClusterRole có tự cluster-wide không?** Không.
20. **Node là namespaced object không?** Không, cluster-scoped.
21. **PVC và PV khác scope?** PVC namespaced, PV cluster-scoped.
22. **CRD và custom resources luôn cùng scope không?** CRD cluster-scoped; CR instances tùy spec.scope.
23. **RBAC kiểm điều gì?** API verbs/resources/subresources cho identity theo scope.
24. **RBAC có chặn TCP/HTTP giữa Pods không?** Không trực tiếp.
25. **Namespace có tự deny cross-namespace network không?** Không.
26. **Khi không có NetworkPolicy Pods có isolated không?** Thường không theo direction đó.
27. **NetworkPolicy cần gì để có tác dụng?** CNI/dataplane implement và policy selectors đúng.
28. **Hai policies cùng chọn Pod kết hợp thế nào?** Union of allowed connections.
29. **namespaceSelector và podSelector cùng một from item nghĩa gì?** AND.
30. **Hai from items riêng có nghĩa gì?** OR giữa các allowed peers.
31. **NetworkPolicy có mặc định cấp TLS/mTLS không?** Không, cần app/mesh/L7 controls.
32. **NetworkPolicy chặn containers cùng Pod qua localhost không?** Không.
33. **hostNetwork Pods có policy enforcement giống Pod IP không?** Implementation-dependent.
34. **Service DNS tên khác namespace có cần RBAC không?** DNS query/data-plane khác RBAC API authorization.
35. **ClusterIP có bảo đảm authn/authz không?** Không.
36. **Khi egress default deny, DNS có thể fail không?** Có nếu chưa allow resolver.
37. **`get secrets=no` bảo đảm không ai đọc Secret?** Không nếu người dùng tạo Pod mount Secret cùng namespace hoặc có host quyền.
38. **`list secrets` có thể tiết lộ values?** Có, cần hạn chế chặt.
39. **Secret base64 encoded có phải encrypted?** Không.
40. **Khi nào cần encrypt at rest?** Khi bảo vệ etcd/Secret storage theo chính sách.
41. **Restricted PSA cấm các host namespaces nào?** hostPID, hostIPC, hostNetwork.
42. **PSA Restricted có chặn privileged Pod?** Có trong policy chuẩn.
43. **PSA có tự động cô lập network không?** Không.
44. **`enforce` khác `audit`/`warn`?** Enforce reject violations; hai mode kia không block.
45. **Namespace label có thể bị tenant lợi dụng không?** Có nếu được quyền sửa security-sensitive labels.
46. **Quota có ngăn mọi noisy neighbor không?** Không.
47. **Node pool riêng có tạo API server riêng không?** Không.
48. **Container escape có thể tác động Pods namespace khác trên cùng node?** Có theo host permissions/exploit.
49. **Kubelet/node compromise tự động cluster-admin không?** Không mặc định; tùy node credentials/permissions.
50. **HostPath là rủi ro gì?** Mở host filesystem vào Pod.
51. **`ReadWriteOnce` có nghĩa một Pod?** Không; thường giới hạn node, xem CSI behavior.
52. **`ReadWriteOncePod` có mục tiêu gì?** Giới hạn mount cho một Pod trong supported setup.
53. **PV reclaim policy ảnh hưởng gì?** Cleanup/data retention và reuse risk.
54. **Webhook configuration có scope nào?** Cluster-scoped, tác động admission rộng.
55. **Operator trong namespace riêng có tự bị giới hạn quyền không?** Không, phải xem SA RBAC và IAM.
56. **Untrusted customer code nên có gì ngoài Namespace?** Sandbox/node isolation hoặc dedicated cluster theo risk.
57. **Cluster riêng còn có thể share gì?** Cloud IAM/registry/GitOps/VPC/Secret store.
58. **Dùng `kubectl auth can-i --as` với identity khác có cần quyền?** Có, impersonation permission.
59. **Một negative TCP test FAIL đủ chứng minh policy không?** Chưa, cần positive control và actual CNI evidence.
60. **Nguyên tắc trọng tâm?** Container, Pod, Namespace và cluster có trust boundaries **khác nhau**; chứng minh mỗi ranh giới bằng đúng control và effective evidence.

## 42. Tài liệu tham khảo và tổng kết

Các nguồn sau dùng để đối chiếu theo **phiên bản Kubernetes và hệ điều hành thực tế**. Chính sách PSS/NetworkPolicy/CSI/RuntimeClass/Pod lifecycle có khác biệt theo version và plugin; không copy YAML lab lên production mà không kiểm admission/RBAC/threat model.

### 42.1. Kubernetes namespaces, Pods và multi-tenancy

- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — namespaced vs cluster-scoped resources và giới hạn của logical scoping.
- [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Pod là scheduling unit, shared network/volumes và container collaboration.
- [Kubernetes — Pod Overview and networking](https://kubernetes.io/docs/concepts/services-networking/) — mỗi Pod có network namespace/IP và pods cross-node connectivity model.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/) — control-plane/data-plane isolation, namespace-per-tenant, node isolation, sandbox và virtual control planes.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — selecting runtime classes để chạy workload với isolation/runtime phù hợp.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — selectors/affinity/taints và rủi ro self-placement nếu không có admission.

### 42.2. API security, identity và admission

- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, ClusterRoles, RoleBindings và ClusterRoleBindings.
- [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege và high-risk permission patterns.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — SA identity, token projections, cross-namespace RoleBinding.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Privileged/Baseline/Restricted và supported fields.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — namespace labels `enforce`, `warn`, `audit`, exemptions.
- [Kubernetes — Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) — pod/node/API/secret protection checklist.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — admission lifecycle.
- [Kubernetes — Dynamic Admission Control](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/) — webhook scope và failure policy.

### 42.3. Network, Secrets và resources

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ingress/egress, selectors, CNI behavior và hostNetwork limitations.
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP/NodePort/LoadBalancer cross-namespace data-plane assumptions.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — DNS scoping/discovery.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — Secret distribution/mounting và node considerations.
- [Kubernetes — Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — indirect Pod-creation access và encryption at rest.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace quotas.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/) — requests/limits/defaults.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC scopes, access modes và reclaim policy.
- [Kubernetes — StorageClasses](https://kubernetes.io/docs/concepts/storage/storage-classes/) — dynamic provisioner/reclaim policy.

### 42.4. Container security bổ sung

- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID/GID, caps, seccomp, AppArmor/SELinux.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — Linux namespaces/capabilities/seccomp/LSM fields at container runtime.
- [Linux namespaces overview](https://man7.org/linux/man-pages/man7/namespaces.7.html) — kernel namespaces, tách biệt với Kubernetes Namespace.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — application container security, host and orchestrator risks.
- [Sigstore Cosign Verify](https://docs.sigstore.dev/cosign/verifying/verify/) — image artifact integrity/signer, không tự quyết định Kubernetes runtime boundaries.


### 42.5. Sơ đồ tổng hợp: từ sự cố nhỏ tới blast radius lớn

```mermaid
flowchart TD
    RCE["Compromised process in container"] --> POD["Pod: shared localhost, IPC, volumes, SA identity"]
    POD --> NS["Namespace: RBAC, PSA, Secret and quota scope"]
    POD --> NET["Data-plane: CNI NetworkPolicy + application auth"]
    RCE --> NODE{"Host privileges or kernel escape?"}
    NODE -->|"Possible with evidence"| HOST["Node: kubelet, kernel, co-resident Pods"]
    NODE -->|"No confirmed path"| CONFINED["Keep observed scope limited"]
    NS --> API["API server and cluster-scoped controllers"]
    HOST --> API
    NET --> DATA["Other Pods/Services/tenants if allowed"]
    API --> CLUSTER["Cluster: control plane, CNI/CSI, shared identities"]
    CLUSTER --> CLOUD["Cloud IAM, storage, registries, other clusters"]
    CONFINED --> VERIFY["Verify actual enforced controls"]
    DATA --> VERIFY
    CLOUD --> VERIFY
    VERIFY --> REM["Least privilege + audit + incident response"]
```

Các mũi tên là **những đường có thể xảy ra**, không khẳng định một container RCE tự động chiếm node hay cluster. Mỗi mũi tên phải được đối chiếu với permissions, network paths và evidence.

### 42.6. Sáu nguyên tắc chốt

**Một — Đúng loại ranh giới.** Linux namespaces/cgroups/LSMs/seccomp quản lý host-kernel isolation; Kubernetes Namespace quản lý tên, API resources và chính sách có scope. Đừng dùng từ “namespace” như một bằng chứng an toàn duy nhất.

**Hai — Pod là vùng cộng tác, không là tường giữa mọi container.** Sibling containers chia sẻ localhost/Pod IP, IPC và những volumes được mount chung; một sidecar không đáng tin có thể làm tăng blast radius. Mỗi container vẫn có rootfs và PID view riêng theo cấu hình, nên cũng không được khẳng định mọi thứ luôn chia sẻ.

**Ba — API quyền và network access độc lập.** RBAC kiểm `get/create/patch` Kubernetes resources. NetworkPolicy/CNI kiểm Pod networking, còn application authentication kiểm nội dung request. Namespace khác tên không tự deny một HTTP request.

**Bốn — Namespace chưa là hard multi-tenancy.** Một node có thể chạy Pods nhiều namespaces. Privileged/hostPath/kernel vulnerabilities, shared CNI/CSI/operators, node IAM và cloud identities có thể tạo đường lan sang tenant khác. Với untrusted code, cần sandbox/node isolation hoặc dedicated cluster tùy risk.

**Năm — Guardrails chỉ đáng tin khi chủ thể bị bảo vệ không thể tự sửa chúng.** PSA `Restricted`, NetworkPolicy, quota, Namespace labels và admission policies phải có owners/change control. Một tenant được quyền sửa ClusterRoleBindings hoặc giảm `enforce` có thể phá phần lớn defense-in-depth.

**Sáu — Đo enforcement, không chỉ đọc YAML.** Kiểm source/target, RBAC identity, actual CNI behavior, node/runtime, PV/CSI and API audit. Dùng positive và negative tests, ghi các giả định chưa xác nhận. Khi sự cố xảy ra, phân biệt container/Pod/namespace/node/cluster/cloud scopes dựa vào evidence.

### 42.7. Kết luận cuối bài

**Ranh giới giữa container, Pod, Namespace và cluster không phải bốn bức tường chồng lên nhau mà là bốn phạm vi quản lý, chia sẻ và tin cậy khác nhau.** Một container có thể bị hạn chế rất chặt về syscall nhưng vẫn mang ServiceAccount có RBAC quá rộng; một Pod có thể chỉ mở port localhost nhưng sidecar cùng Pod gọi được; hai Namespaces có thể có Names/Secrets độc lập nhưng vẫn chung node/kernel và mạng; một cluster có thể tách tenants bằng nodes riêng nhưng vẫn dùng chung webhooks/cloud IAM.

Cách xây dựng bảo mật đúng trong **DEVSECOPS_CONTAINER_SECURITY** là: **threat model → xác định chủ thể/tài sản và boundary → chọn controls tương ứng (kernel, Pod, RBAC, PSA, CNI, storage, node, cloud) → bảo vệ quyền sửa controls → kiểm chứng thực tế bằng ALLOW/DENY tests → giám sát drift → ứng phó sự cố theo blast radius được chứng minh**.

**Một câu nhớ lâu:** *Kubernetes Namespace là phạm vi quản trị, không phải biên an toàn tuyệt đối; chỉ có sự kết hợp các kiểm soát được thực thi và kiểm chứng đúng nơi mới tạo ra ranh giới tin cậy có ý nghĩa.*
