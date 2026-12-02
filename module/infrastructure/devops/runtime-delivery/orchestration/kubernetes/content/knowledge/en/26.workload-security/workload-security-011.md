# Phối hợp chính sách Pod, RBAC, NetworkPolicy và bảo vệ dữ liệu

## 1. Vì sao bảo mật workload cần nhiều lớp phối hợp?

Một hệ thống thanh toán chạy bằng Deployment trong Kubernetes có thể có những cấu hình tưởng như an toàn: container chạy non-root, Pod dùng namespace riêng, Secret được lưu trong Kubernetes và chỉ một Service được expose. Nhưng hãy xem kịch bản một thư viện của ứng dụng bị khai thác để thực thi lệnh trong container:

1. Nếu Pod tự động mount **ServiceAccount token**, kẻ tấn công có thể thử gọi `kube-apiserver` bằng chính danh tính của workload.
2. Nếu **RBAC** cấp `list secrets` hoặc quyền sửa workload quá rộng, credential và thông tin của các ứng dụng khác trong namespace có thể bị lộ.
3. Nếu **NetworkPolicy** không kiểm soát kết nối cần thiết, tiến trình bị chiếm quyền có thể thử truy cập các dịch vụ nội bộ hoặc gửi dữ liệu ra một đích mạng.
4. Nếu Secret được mount không cần thiết, ghi ra log, lưu trong image hoặc backup không kiểm soát, ngay cả RBAC hẹp cũng không bảo vệ được bản sao dữ liệu đã lộ.
5. Nếu Pod có `privileged: true`, hostPath hay Linux capabilities rộng, tác động có thể vượt khỏi phạm vi container.

Không có **một cờ YAML** nào giải quyết được toàn bộ đường tấn công này. Cần phối hợp chính sách Pod, danh tính và quyền Kubernetes API, kiểm soát lưu lượng giữa workloads, và quản lý vòng đời dữ liệu/credential.

Đó là chủ đề **“Phối hợp chính sách Pod, RBAC, NetworkPolicy và bảo vệ dữ liệu”**, thuộc chương **Bảo mật workload** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mô-đun hướng tới việc hiểu cơ chế điều phối từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, đồng thời triển khai, giám sát và khắc phục sự cố cluster theo **trạng thái mong muốn** và **vận hành an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **Pod Security Admission/Pod securityContext**, **RBAC**, **NetworkPolicy** và các biện pháp **bảo vệ dữ liệu** theo đối tượng thực thi và giới hạn của từng lớp.
- Lập threat model từ lúc một Pod được tạo, nhận danh tính, mở kết nối mạng, đọc Secret, xử lý dữ liệu đến khi bị xóa.
- Chọn cấu hình non-root, read-only root filesystem, drop Linux capabilities, seccomp và ServiceAccount token theo quyền tối thiểu.
- Giải thích tại sao được phép tạo Pod chưa chắc được phép chạy Pod privileged; vì sao được RBAC đọc Pod không có nghĩa HTTP giữa Pod bị cho phép.
- Viết NetworkPolicy ingress có default-deny và allow-list, hiểu điều kiện CNI enforcement, cách xử lý egress/DNS và những bẫy của selector/namespace labels.
- Bảo vệ Secret với RBAC, mount tối thiểu, encryption at rest, rotation, logs/backup/retention và chính sách mạng.
- Thực hành lab kiểm tra **RBAC positive/negative**, **NetworkPolicy positive/negative** và Pod chạy Restricted; biết giới hạn của các phép thử.
- Chẩn đoán lỗi `403 Forbidden`, admission denied, timeout do NetworkPolicy, Secret mount fail mà không nới bảo mật bừa bãi.

## 2. Bản đồ các lớp kiểm soát: lớp nào chặn điều gì?

### 2.1. Control plane, node/runtime, data plane và dữ liệu

```mermaid
flowchart TD
    D["GitOps / kubectl / controller"] --> AP["kube-apiserver"]
    AP --> AU["Authentication + RBAC authorization"]
    AU --> PS["Admission: Pod Security / quota / policy"]
    PS --> ET["Lưu object; controller/scheduler hòa giải"]
    ET --> K["Kubelet + container runtime"]
    K --> P["Pod: UID/GID, capabilities, seccomp, mounts"]
    P --> API["Kubernetes API với ServiceAccount token nếu được cấp"]
    P --> NET["Pod-to-Pod / Service / egress traffic"]
    P --> DATA["Secret, PV/PVC, log, backup, external data"]
    API --> AU
    NET --> NP["CNI enforcement của NetworkPolicy"]
    DATA --> PROT["RBAC + mount policy + encryption + rotation + retention"]
```

Sơ đồ là **mô hình khái niệm**, không phải lời hứa tất cả request đều đi qua đúng một hook hay mọi CNI đều xử lý NetworkPolicy. Những kiểm soát nằm tại các lớp khác nhau và **không thể thay thế lẫn nhau**.

| Lớp | Cơ chế chính | Quyết định | Không tự bảo vệ được |
| --- | --- | --- | --- |
| **Danh tính Kubernetes API** | Client cert, OIDC, ServiceAccount token | Ai đang gọi API? | Tiến trình container có quyền Linux gì? |
| **Authorization** | RBAC, các authorizer cấu hình | Có được `get secrets`, `create pods`, `patch deployments`? | HTTP trực tiếp đến ứng dụng, lưu lượng TCP Pod-to-Pod |
| **Pod admission** | PSA, validating/mutating policies/webhooks | Object Pod có đáp ứng chính sách trước khi được lưu? | Image không có CVE; app không có RCE; Pod sẽ Ready |
| **Runtime hardening** | UID/GID, seccomp, capabilities, mount flags | Process trong container được làm gì? | Quyền API của token đang mount hoặc TCP routes |
| **Mạng** | NetworkPolicy do CNI thực thi, firewall, mTLS | Kết nối theo Pod/namespace/IP/port có được cho qua? | Authorization trên Kubernetes API, đọc file đã mount |
| **Dữ liệu** | Secret management, RBAC, encryption, backup, rotation | Credential/dữ liệu được cấp, lưu, sao lưu và xóa thế nào? | Pod có được tạo privileged hay không |
| **Quan sát** | Audit, Events, metrics, runtime logs | Ai đã đổi policy và yêu cầu nào bị từ chối? | Không thay thế việc thực thi policy |

### 2.2. Đường tấn công và nơi mỗi lớp có hiệu lực

Giả sử tiến trình `catalog-api` bị chiếm quyền. Bảng sau cho thấy các lớp phòng thủ:

| Đường tấn công | Kiểm soát giúp giảm rủi ro | Điều cần nhớ |
| --- | --- | --- |
| Gọi API bằng token trong Pod | Không automount khi không cần; ServiceAccount riêng; RBAC hẹp | Token không cần thiết thì **đừng mount** |
| Đọc Secret qua Kubernetes API | RBAC hạn chế `secrets`; kiểm soát quyền tạo/sửa workload | Quyền tạo Pod có thể tạo đường truy cập gián tiếp |
| Truy cập dịch vụ nội bộ không cần thiết | Default-deny + allow-list ingress/egress, CNI hỗ trợ | Pod labels phải được quản trị; policy không xác thực người dùng ứng dụng |
| Gửi dữ liệu ra Internet | Egress policy, egress gateway/proxy, DNS và firewall phù hợp | Chỉ default-deny **ingress** không chặn exfiltration **egress** |
| Đọc file/Secret đã mount | Volume mounts tối thiểu, permission, non-root, không log credential | RBAC `deny secrets` không xóa file Secret đã mount |
| Thao tác host/kernel | PSA Restricted, drop capabilities, seccomp, không privileged/hostPath | Còn phụ thuộc kernel, runtime và lỗ hổng chưa được vá |
| Lộ Secret từ Git/etcd/backup | Không commit credential; encryption at rest/KMS; backup access; rotation | Base64 **không phải encryption** |

### 2.3. Chính sách phải thống nhất với nhu cầu nghiệp vụ

Trong production, bảo mật là **hợp đồng vận hành**: những lời gọi API nào cần thiết, kết nối tới service nào hợp lệ, những đường dẫn nào writable, dữ liệu nào lưu được, ai có quyền thay đổi nhãn và policy. Nếu áp default-deny khi chưa lập danh sách dependency, ứng dụng có thể mất DNS, API hoặc kết nối database.

Vì vậy, trước khi chuyển sang deny-by-default, cần có inventory lưu lượng, positive/negative tests, cảnh báo, rollback và người chịu trách nhiệm. **Không giải quyết một ứng dụng ngừng phục vụ bằng cách nới tất cả policy sang `*` hoặc `privileged`.**

## 3. Chính sách Pod và runtime: thu nhỏ tác động khi ứng dụng bị khai thác

### 3.1. Pod Security Standards và Pod Security Admission

Kubernetes mô tả các mức **Pod Security Standards (PSS)**:

- **Privileged:** ít hạn chế nhất; dùng cho thành phần hạ tầng thật sự cần quyền đặc biệt, với kiểm soát riêng.
- **Baseline:** chặn một số cơ chế leo thang/host access phổ biến nhưng chưa nghiêm ngặt như Restricted.
- **Restricted:** nhằm giảm đáng kể bề mặt quyền của container, phù hợp nhiều workload ứng dụng.

**Pod Security Admission (PSA)** là cơ chế có thể áp những chuẩn đó theo namespace labels và cấu hình cluster:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: defense-app-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Ba chế độ có vai trò khác nhau:

| Chế độ PSA | Hệ quả |
| --- | --- |
| `enforce` | Có thể **từ chối** tạo/cập nhật Pod không đáp ứng chuẩn theo cơ chế admission |
| `audit` | Ghi nhận vi phạm trong audit annotations khi được cấu hình |
| `warn` | Trả cảnh báo tới API client mà không tự chặn do riêng chế độ này |

Đây là labels trên **Namespace**, không phải một `NetworkPolicy`. Việc policy có hiệu lực còn phụ thuộc cluster có bật PSA và version policy đã áp dụng. Namespace labels nhạy cảm: người có thể thay chúng có khả năng tác động phạm vi bảo mật, nên cần quản trị RBAC/admission riêng.

### 3.2. Mẫu Pod/container securityContext

```yaml
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: example.invalid/approved-app:v1
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Đây là **đoạn Pod spec minh họa**, không phải manifest có image thật. Các thuộc tính thực hiện những nhiệm vụ riêng:

- `runAsNonRoot: true` yêu cầu không chạy với UID 0; `runAsUser` chọn UID numeric. Nếu image dựa vào root hoặc UID không xác định, kubelet có thể không tạo container.
- `runAsGroup` chọn primary GID. `fsGroup`/supplemental groups có thể cần cho volume, nhưng phải hiểu filesystem/CSI driver.
- `allowPrivilegeEscalation: false` hạn chế cơ chế tăng đặc quyền của tiến trình; không thay thế việc bỏ capabilities.
- `capabilities.drop: ["ALL"]` loại bỏ những Linux capabilities không cần thiết.
- `seccompProfile: RuntimeDefault` dùng profile system call được runtime cung cấp; không có nghĩa mọi syscall nguy hiểm đều bị cấm hay kernel không còn lỗi.
- `readOnlyRootFilesystem: true` bảo vệ image root filesystem; ứng dụng có thể mount `emptyDir`/PVC writable tại các path cụ thể khi cần. **Restricted PSS không đồng nghĩa bắt buộc read-only root filesystem cho mọi Pod**; đây là hardening bổ sung.
- `automountServiceAccountToken: false` giảm khả năng một Pod không cần API lại có bearer token để gọi kube-apiserver.

Ứng dụng Java có thể cần thư mục temp, heap dump, log hoặc cache. Hãy cấp volume/path đúng dung lượng/permission thay vì bỏ hardening trên toàn root filesystem. Không đặt heap dump chứa credential vào volume chia sẻ hoặc upload không được mã hóa.

### 3.3. Điều PSA không kiểm tra toàn bộ

PSA chủ yếu kiểm tra **Pod specification qua admission**, chứ không:

- Quét image để tìm CVE hoặc xác thực nguồn image/signature.
- Đảm bảo ứng dụng không có SQL injection, RCE hay lộ dữ liệu qua response HTTP.
- Tự áp egress/ingress NetworkPolicy.
- Thu hồi token Kubernetes API đã cấp hoặc thay RBAC.
- Đảm bảo Secret được mã hóa trong etcd.
- Đảm bảo Pod sau khi được lưu sẽ được scheduler bố trí và kubelet chạy thành công.

Để kiểm soát registry, image digest, SBOM/signature, runtime behavior và vulnerability lifecycle cần thêm quy trình supply-chain và admission policy phù hợp. **Đừng coi “PSA Restricted PASS” là chứng chỉ bảo mật toàn bộ workload.**

### 3.4. Admission khác RBAC

Một user có quyền `create pods` trong `defense-app-lab` có thể gửi Pod privileged, nhưng PSA `enforce: restricted` từ chối object. Ngược lại, nếu user không có quyền `create pods`, RBAC từ chối **trước khi** Pod được xét ở admission.

Vì vậy, lỗi `Forbidden` phải đọc message:

```text
User "...": cannot create resource "pods" ...    # thường là authorization/RBAC
pods "..." is forbidden: violates PodSecurity ... # thường là PSA/admission
```

Không thêm RoleBinding để chữa lỗi PodSecurity; không giảm mức `enforce` để chữa thiếu quyền API.

## 4. RBAC: giới hạn Kubernetes API access theo danh tính và verb

### 4.1. ServiceAccount là danh tính workload, không phải tấm vé admin

Một Pod có thể dùng:

```yaml
spec:
  serviceAccountName: pod-observer
  automountServiceAccountToken: true
```

Nếu mount token được bật, workload có thể dùng projected ServiceAccount token để xác thực tới API server. Danh tính thường ở dạng:

```text
system:serviceaccount:defense-app-lab:pod-observer
```

Token cần audience/expiration phù hợp và được bảo vệ như credential. Một service không gọi Kubernetes API **không nên** automount token chỉ vì nó chạy trong cluster.

### 4.2. Role định nghĩa quyền, RoleBinding cấp cho subject

Ví dụ bộ quyền chỉ đọc Pod:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: defense-app-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-observer
  namespace: defense-app-lab
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: defense-app-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
```

Role này **không cấp** `list secrets`, `get pods/log`, `create pods/exec` hoặc `patch deployments`. `RoleBinding` chỉ có hiệu lực trong namespace của binding đối với tài nguyên namespaced. Nếu cần tái sử dụng một bộ rules ở nhiều namespace, có thể tham chiếu `ClusterRole` bằng **RoleBinding riêng cho từng namespace** thay vì cấp ClusterRoleBinding toàn cluster.

### 4.3. RBAC là allow-only và cộng dồn

Một Role “chỉ đọc Pod” **không thu hồi** được quyền mà cùng ServiceAccount nhận qua ClusterRoleBinding khác. Quyền RBAC có thể cộng từ nhiều RoleBinding/ClusterRoleBinding và membership groups; phải kiểm tra **tổng quyền hiệu dụng**.

Các nhóm quyền thường bị nhầm:

| Request | RBAC resource/verb thường cần | Tại sao nhạy cảm |
| --- | --- | --- |
| `kubectl get pods` | `list pods` | Xem metadata của workload |
| `kubectl logs` | `get pods/log` | Logs có thể chứa dữ liệu người dùng/credential |
| `kubectl exec` | Quyền `pods/exec`, thường `create` | Thực thi lệnh trong container |
| `kubectl get secrets` | `list secrets` | Đọc Secret data có thể chứa credential |
| `kubectl patch deployment` | `patch apps/deployments` | Đổi code/Pod spec, có thể thay khả năng truy cập dữ liệu |
| `kubectl scale deployment` | `deployments/scale` với verb phù hợp | Tác động availability/cost |
| Tạo RoleBinding tới role quyền cao | `create rolebindings` và kiểm tra `bind`/escalation | Có thể nâng quyền gián tiếp nếu không được kiểm soát |

**Quyền tạo Pod/Deployment hoặc chọn ServiceAccount có thể dẫn tới truy cập Secret gián tiếp** trong namespace, dù user không có `get secrets` trực tiếp. Cần kiểm soát quyền tạo/sửa workload, admission, quyền chọn ServiceAccount, phạm vi Secret mount và tenancy; RBAC trên `secrets` một mình chưa đủ.

### 4.4. Kiểm tra quyền không đồng nghĩa vượt admission

```bash
kubectl --context LAB_CONTEXT auth can-i list pods -n defense-app-lab
kubectl --context LAB_CONTEXT auth can-i list secrets -n defense-app-lab
kubectl --context LAB_CONTEXT auth can-i create pods -n defense-app-lab
```

Các lệnh trên hỏi quyền **credential của kubeconfig hiện tại**, không tự hỏi ServiceAccount của Pod. Muốn dùng `--as=system:serviceaccount:...` phải có quyền **impersonate** tương ứng; không cấp impersonation rộng để làm lab.

Kết quả `can-i create pods: yes` vẫn **không chứng minh** một Pod privileged được PSA chấp nhận. Và `can-i list secrets: no` không ngăn một process đọc Secret đã được mount sẵn vào filesystem của Pod.

## 5. NetworkPolicy: ranh giới TCP/IP không phải RBAC

### 5.1. NetworkPolicy áp trên Pod theo selector

NetworkPolicy là Kubernetes resource mô tả những kết nối **ingress** hoặc **egress** được phép đối với Pod được `spec.podSelector` chọn trong **namespace của NetworkPolicy**. Việc thực thi phụ thuộc **CNI/networking implementation có hỗ trợ NetworkPolicy**.

Nếu CNI không thực thi NetworkPolicy, bạn vẫn có thể thấy object tồn tại trong API, nhưng lưu lượng **không bị chặn**. Do đó, quan sát `kubectl get networkpolicy` không đủ để chứng minh enforcement; cần positive/negative traffic tests.

```mermaid
flowchart LR
    A["approved client (label access=approved)"] -->|"TCP 8080 allowed"| W["web Pod (app=defense-web)"]
    B["unapproved client (access=other)"] -.->|"ingress denied by CNI"| W
    W --> SV["Service / Kubernetes DNS"]
    NP["Default-deny ingress + allow-list ingress"] --> W
```

Sơ đồ minh họa luồng nguồn tới đích ứng dụng; với truy cập qua `Service`, kube-proxy/eBPF và CNI có thể xử lý DNAT ở những điểm khác nhau. Không suy rằng mọi implementation sẽ thấy cùng source/destination IP khi áp `ipBlock`.

### 5.2. Default-deny ingress và một allow rule

Policy thứ nhất chọn **tất cả Pod** trong namespace và đặt chúng vào trạng thái **ingress-isolated**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: defense-app-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

Policy thứ hai cho phép client cùng namespace mang label `access: approved` truy cập **web Pod** trên TCP 8080:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-to-web
  namespace: defense-app-lab
spec:
  podSelector:
    matchLabels:
      app: defense-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: approved
      ports:
        - protocol: TCP
          port: 8080
```

**Hai policy cộng quyền allow**, không phải policy sau ghi đè policy trước. Đối với web Pod được cả hai chọn, ingress chỉ được phép nếu có allow tương ứng. Đối với một network flow, phải thỏa chính sách **egress của nguồn** (nếu nguồn bị egress-isolated) và **ingress của đích** (nếu đích bị ingress-isolated).

### 5.3. Chọn peer đúng: labels không phải danh tính được ký số

`podSelector` trong `ingress.from` ở ví dụ chỉ chọn Pod **cùng namespace** với policy, không có ý nghĩa “mọi Pod toàn cluster mang label đó”. Nếu dùng thêm `namespaceSelector` trong **cùng một phần tử** của danh sách peers, Kubernetes kết hợp **AND** giữa namespace và Pod selector. Nếu đặt thành **hai phần tử peers riêng**, chúng được kết hợp theo **OR**.

Quan trọng hơn: **Pod label không phải danh tính bất biến/chống giả mạo**. Subject có quyền tạo/sửa Pod hoặc nhãn trong namespace có thể gắn `access: approved` cho Pod do mình quản lý. Trong môi trường nhiều tenant, cần quản trị RBAC tạo/sửa Pod, admission label policy, namespace isolation và các biện pháp xác thực workload (chẳng hạn mTLS) khi cần chứng thực bên gọi ở tầng ứng dụng.

### 5.4. NetworkPolicy không mặc định mã hóa hay xác thực HTTP

NetworkPolicy thường lọc ở L3/L4 theo Pod/namespace/IP/port/protocol trong phạm vi CNI. Nó không tự:

- Mã hóa traffic bằng TLS.
- Xác thực JWT/user cho một HTTP request.
- Bảo vệ Secret file đã mount trong container.
- Hạn chế truy cập Kubernetes API bằng RBAC.
- Quét nội dung request để chặn dữ liệu nhạy cảm.
- Đảm bảo chính sách giống nhau cho hostNetwork, node traffic hoặc mọi đường NAT đặc biệt.

Ngay cả khi một client được allow qua NetworkPolicy, ứng dụng vẫn cần authentication/authorization và có thể cần TLS/mTLS để xác minh danh tính phía gọi.

### 5.5. Egress là phần không được quên khi chống exfiltration

Policy ở mục 5.2 chỉ kiểm soát **Ingress**. Nó **không chặn** một Pod kết nối ra Internet, tới Kubernetes API hoặc tới các service khác nếu không có egress isolation ở Pod nguồn và các kiểm soát mạng khác.

Một egress default-deny mẫu:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: defense-app-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

**KHÔNG áp dụng mẫu này nguyên trạng lên ứng dụng thật** nếu chưa có danh sách DNS, API, database, telemetry, image/plugin outbound dependencies và chính sách egress allow tương ứng. Nó có thể chặn DNS resolution, traffic tới database, webhook, object storage hoặc calls được ứng dụng sử dụng.

### 5.6. DNS và API egress

Khi áp egress default-deny, ứng dụng cần resolve `*.svc` thường phải có egress tới DNS server/NodeLocal DNSCache tương ứng. Ví dụ **mẫu cú pháp**:

```yaml
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
```

Đây là **đoạn `spec.egress` minh họa, không phải rule DNS phổ quát**. Tùy CNI/distribution, CoreDNS Pod labels, namespace, NodeLocal DNSCache IP, IP của kube-dns Service và đường đi DNS có thể khác. Chỉ dùng khi **đã quan sát đúng topology**. Nếu một Pod cần gọi `kubernetes.default.svc`, còn cần egress phù hợp tới API endpoint/port thực tế; chỉ mở DNS không đủ.

Không tạo một egress rule rộng `0.0.0.0/0` mà tuyên bố ứng dụng đã hạn chế exfiltration; rule đó có thể mở phần lớn IPv4 destinations. Với domain allow-list hoặc HTTP identities, Kubernetes NetworkPolicy API tiêu chuẩn không định nghĩa FQDN authorization; phải dùng tính năng CNI/proxy/gateway tương ứng nếu nền tảng hỗ trợ.

### 5.7. Node và hostNetwork: có giới hạn cần biết

Traffic giữa node và Pod, traffic của `hostNetwork` Pod, NAT qua Service, các luồng ICMP hoặc protocol khác có những chi tiết phụ thuộc CNI và bản phân phối. Đừng xem một lệnh ping thành công/thất bại là bằng chứng toàn bộ TCP NetworkPolicy đúng. Kiểm thử đúng nguồn Pod, đích Service/Pod IP, TCP port và trạng thái CNI được triển khai.

## 6. Bảo vệ dữ liệu từ Secret đến PV, log, backup và luồng mạng

### 6.1. Kubernetes Secret là object cần bảo vệ, không phải encryption tự động

`Secret.data` được biểu diễn **base64** trong API/YAML. Base64 là encoding, **không phải mã hóa để ngăn người có quyền đọc**. Secret cần được bảo vệ đồng thời ở:

- **Kubernetes API:** RBAC và audit đối với `get/list/watch secrets` và quyền tạo/sửa workload có thể sử dụng Secret.
- **etcd/storage:** encryption at rest được cấu hình và giám sát bởi platform team; không mặc định mọi cluster đều mã hóa Secret tại etcd.
- **Trên node/Pod:** mount path, filesystem permissions, token/credential lifecycle và runtime isolation.
- **Trong ứng dụng:** không in credential vào log, metrics labels, error message, crash/heap dump hoặc HTTP response.
- **Trong pipeline:** không commit plaintext Secret vào Git, image layer, CI artifacts, ticket hoặc chat.
- **Backup/snapshot:** encryption, quyền truy cập, retention và khả năng thu hồi các bản sao cũ.

Khi tổ chức có KMS hoặc external secret manager, cần hiểu ai có quyền giải mã, cách đồng bộ, TTL/rotation và failure modes. Dùng external manager **không tự động xóa mọi bản sao Secret** có thể đã được tạo trong Kubernetes/Pod.

### 6.2. Chỉ mount Secret khi ứng dụng thực sự cần

Một ứng dụng chỉ phục vụ HTML public **không cần mount Secret**. Nếu workload phải đọc credential, thiết kế mount hẹp thay vì `envFrom` mọi Secret trong namespace.

Ví dụ trích đoạn Pod:

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 2000
    fsGroup: 2000
  containers:
    - name: app
      image: example.invalid/app:v1
      volumeMounts:
        - name: db-credentials
          mountPath: /var/run/db-credentials
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: app-db-credentials
        defaultMode: 0440
        items:
          - key: password
            path: password
```

Đây là **đoạn Pod spec minh họa**, không phải manifest chạy được độc lập. `defaultMode: 0440` và `fsGroup` thể hiện mong muốn chỉ owner/group đọc, nhưng cần **kiểm tra quyền file thực tế** vì projected Secret ownership, kubelet/driver, admission và security settings có thể ảnh hưởng. Không áp mode `0777` để “sửa lỗi” đọc Secret.

Nếu ứng dụng chỉ cần token do external identity cấp, dùng cơ chế workload identity/short-lived credential phù hợp có thể tránh lưu password dài hạn trong Secret. Nhưng vẫn cần quản lý token lifetime, audience, quyền truy cập và logging.

### 6.3. Secret dưới dạng environment và mounted file

| Cách cấp dữ liệu | Hành vi cần biết | Rủi ro |
| --- | --- | --- |
| `env.valueFrom.secretKeyRef` | Biến môi trường được lấy khi container được tạo; **không tự đổi trong process khi Secret được update** | App debug/env dumps và process visibility, cần rollout/restart theo kế hoạch |
| `envFrom.secretRef` | Import nhiều keys thành env vars | Dễ cấp thừa credential không cần thiết |
| `volumes[].secret` | Kubelet có thể cập nhật nội dung projected Secret volume **sau độ trễ** theo cơ chế sync/cache | App phải reload; quyền file/mount path cần đúng |
| Secret volume qua `subPath` | Nội dung mount qua subPath **không nhận cập nhật tự động** như volume Secret thông thường | Rotation dễ bị bỏ sót |
| External secrets/CSI integrations | Phụ thuộc driver/provider và cấu hình cụ thể | Cần review access, rotation, cleanup và chặn leak |

**Thay Secret trong API không tự bảo đảm ứng dụng bắt đầu dùng credential mới.** Phải thiết kế rollouts/reload, rotation overlap và kiểm thử kết nối thật.

### 6.4. Mã hóa khi truyền và bảo vệ dữ liệu ứng dụng

NetworkPolicy allow TCP port 443 **không đồng nghĩa kết nối thực sự mã hóa hoặc xác thực server**. Dùng TLS/mTLS khi cần bảo vệ confidentiality/integrity và xác minh danh tính workload/ứng dụng. Với Secret chứa certificate, phải quản lý hết hạn, private key, trust chain, key rotation và authorization chính xác.

Khi Pod gửi dữ liệu qua gateway/egress proxy, bảo vệ dữ liệu trong transit, các bản ghi access logs và các đích lưu trữ ngoài cluster. Một NetworkPolicy chỉ cho phép đến “đúng port” không thay thế kiểm soát người dùng, tenant hoặc row-level permissions của database.

### 6.5. PV/PVC, cache, file tạm và dữ liệu còn sót

Với PVC persistent, **xóa Pod không xóa PVC** theo mặc định. Khi xóa PVC, `PersistentVolumeReclaimPolicy: Delete` hoặc `Retain` và backend/controller quyết định xử lý PV/disk; object API biến mất **không tự chứng minh dữ liệu đã bị xóa sạch**.

Với `emptyDir`, dữ liệu thường theo vòng đời Pod nhưng có thể xuất hiện trong node/host storage trước khi được dọn. Với memory-backed `emptyDir`, dữ liệu tính vào memory accounting theo cơ chế kernel/kubelet; không phải nơi lưu credential dài hạn.

Các file temp, JVM heap dump, core dump, backup, database logs và container stdout/stderr có thể chứa dữ liệu nhạy cảm. Cần giới hạn quyền đọc, size, retention, đường xuất, mã hóa và audit. **Không đánh giá “Secret đã được mã hóa ở etcd” là đủ nếu ứng dụng đang ghi password vào log.**

### 6.6. Không phải mọi Secret đều nên nằm trong namespace cùng quyền rộng

Namespace là ranh giới quản trị hữu ích nhưng không phải “security boundary tuyệt đối” giữa các Pod cùng namespace. Khi cần nhiều nhóm/tenant với mức tin cậy khác nhau, cân nhắc namespace tách biệt, RBAC và admission hạn chế việc tạo/sửa workloads, resource quota, NetworkPolicy, Secret access model và thậm chí cluster tách biệt nếu threat model yêu cầu.

## 7. Chọn chính sách theo threat model, không theo checklist hình thức

### 7.1. Một threat model ngắn

Trước khi viết YAML cho workload, ghi:

1. **Tài sản:** dữ liệu khách hàng, API token, database password, audit logs, PVC, private keys.
2. **Bên có thể truy cập:** frontend, backend, job, operator, developer, CI controller, namespace admin.
3. **Đường truy cập hợp lệ:** Pod nào gọi API Kubernetes? Service nào cần kết nối DB? Những domain/IP outbound nào cần?
4. **Rủi ro:** RCE, stolen token, privileged Pod, cross-namespace movement, secret exfiltration, credential leak qua logs/backups.
5. **Kiểm soát:** PSA/runtime, RBAC, NetworkPolicy, TLS, encryption, rotation, audit và rollback.
6. **Kiểm chứng:** positive test cho luồng hợp lệ và negative test cho những thao tác phải bị từ chối.

### 7.2. Ví dụ hệ thống ba tầng

| Thành phần | Kubernetes API | Runtime/Pod policy | NetworkPolicy | Dữ liệu |
| --- | --- | --- | --- | --- |
| Frontend | Không cần token → automount false | Non-root, Restricted, rootfs read-only | Chỉ ingress từ Gateway, egress tới backend | Không mount DB credentials |
| Backend API | Nếu không dùng Kubernetes API thì không mount token | Restricted, volume scratch giới hạn | Ingress từ frontend; egress tới DB/DNS và telemetry cần thiết | Secret DB mount hẹp, rotation/TLS |
| Worker queue | Chỉ quyền API thật sự cần, nếu có | Non-root, requests/limits phù hợp | Egress tới queue/object storage; inbound deny | Credentials thời hạn ngắn, encryption |
| Operator hạ tầng | ServiceAccount riêng + RBAC theo resource | Review riêng quyền đặc biệt | Kết nối API/targets theo mục đích | Audit cao, secret handling có quy trình |

Nếu backend cần query database, việc mở egress đến DB chỉ là **một điều kiện**; DB còn phải xác thực account và phân quyền table/role. Nếu app bị khai thác với account DB có thể đọc toàn bộ dữ liệu, NetworkPolicy không sửa được phân quyền data-level.

### 7.3. Quan hệ giữa labels, RBAC và NetworkPolicy

Một NetworkPolicy có thể cho Pod label `access: approved` kết nối web. Nhưng nếu developer không đáng tin có thể **tạo Pod cùng namespace** và gắn nhãn đó, hắn có thể được CNI coi là peer được cho phép.

Giảm rủi ro bằng:

- Tách workload có mức tin cậy khác nhau ra namespace và quản trị labels.
- RBAC giới hạn người có quyền `create/patch pods`, `update deployments` và thay namespace labels.
- Admission policy cho phép/không cho phép một số labels hoặc ServiceAccount assignments theo team.
- Không dựa đơn thuần vào label để chứng minh danh tính mạnh; dùng mTLS hoặc authorization của ứng dụng khi threat model yêu cầu.

**Chính sự kết hợp giữa RBAC/admission và NetworkPolicy mới giữ allow-list đáng tin**, chứ không chỉ tên nhãn trông giống “trusted”.

## 8. Chiến lược rollout phòng thủ theo lớp

### 8.1. Ưu tiên quan sát trước khi chặn lưu lượng sống

Với cluster đang chạy production, nên:

1. **Inventory workloads:** Namespace, owners, ServiceAccounts, API verbs, Secret mounts, PVC và đường kết nối.
2. **Đánh giá Pod specs:** tìm UID 0, privileged, hostPath, rootfs writable, capabilities và default ServiceAccount.
3. **Rà RBAC:** roles/bindings hiện có, group bindings, wildcard, `pods/exec`, `secrets`, `bind`/`escalate`.
4. **Đo traffic hợp lệ:** Service selectors, EndpointSlices, DNS, database, telemetry, external API, webhook, node-local services.
5. **Kiểm tra CNI enforcement:** policy có thực thi ở mọi node/pod network path không.
6. **Rà dữ liệu:** Secret lifecycle, encryption at rest, logs, backup, snapshots và rotation.
7. **Test staging/canary:** bật PSA warn/audit khi thích hợp, network allow-list cho một nhóm Pod kiểm soát được, chạy positive/negative tests.
8. **Chuyển sang enforce:** rollout có giám sát, SLO và rollback; cập nhật GitOps/source-of-truth và change record.

Không áp `deny-all-egress` cho toàn bộ production cluster như một cách “hardening tức thì”; phụ thuộc chưa quan sát sẽ bị ngắt.

### 8.2. Chuỗi xác minh phải đi đến ứng dụng

```mermaid
flowchart TD
    A["Manifest được review"] --> B["API admission cho phép"]
    B --> C["Pod Running + Ready"]
    C --> D["RBAC: đúng API verbs"]
    D --> E["NetworkPolicy: đúng nguồn/đích/port"]
    E --> F["Dữ liệu: mount & access tối thiểu"]
    F --> G["Ứng dụng đạt latency / error SLO"]
    G --> H["Audit và alerts không báo quyền/lưu lượng bất thường"]
```

Chỉ thấy `kubectl apply` thành công **không chứng minh** CNI policy được thực thi, Secret không bị lộ, hoặc client thật sự còn gọi được backend. Cần đo từ nguồn traffic hợp lệ **và** nguồn phải bị từ chối.

## 9. Lab tích hợp: mục tiêu và điều kiện thực hành

### 9.1. Thiết kế bài thử

Lab dùng namespace `defense-app-lab` mới tạo với PSA `restricted`. Nội dung:

| Tài nguyên | Mục đích | Quy tắc bảo vệ |
| --- | --- | --- |
| `ConfigMap/web-content` | HTML công khai `defense-lab-ok` | Không chứa credentials |
| `Secret/training-marker` | Dữ liệu giả để thử **RBAC không đọc được** | Không mount vào workload nào, không phải mật khẩu thật |
| `ServiceAccount/pod-observer` | Danh tính Pod probe cần list Pod | RBAC chỉ `get/list/watch pods` |
| `Role` và `RoleBinding` | Gắn quyền đọc Pod trong namespace lab | Không quyền `secrets`, `exec` hoặc cluster-wide |
| `Pod/defense-web` | HTTP server port 8080 trả nội dung ConfigMap | Non-root, rootfs read-only, không mount API token hoặc Secret |
| `Service/defense-web-svc` | Truy cập HTTP trong namespace qua port 80 | ClusterIP, không NodePort/LoadBalancer |
| `Pod/approved-probe` | Client mang label `access: approved` và gọi Kubernetes API | Token chỉ để thử RBAC, HTTPS có xác minh CA |
| `Pod/unapproved-probe` | Client mang label `access: other` | Không mount API token |
| `deny-all-ingress` | Cách ly inbound tất cả Pod lab | Không tự cấm egress |
| `allow-approved-to-web` | Mở duy nhất TCP 8080 tới server từ approved Pod | Phụ thuộc CNI enforcement và label governance |

**Hai cặp test:**

1. **RBAC:** `approved-probe` gọi API Kubernetes `list pods` → kỳ vọng HTTP **200**; `list secrets` → **403**.
2. **NetworkPolicy:** trước policy, hai client đều truy cập server được; sau policy, client approved còn truy cập được, client unapproved bị chặn (thường timeout), **không nhất thiết là HTTP 403**.

Một bài lab có cả positive và negative test mới phân biệt được “hệ thống hoạt động” với “hàng rào đã được thực thi”.

### 9.2. Điều kiện bắt buộc

Lab chỉ phù hợp với **kind/minikube hoặc cluster thử nghiệm đã được cho phép**. Cần:

- Namespace `defense-app-lab` **chưa được sử dụng**; nếu có người khác dùng, chọn tên mới và thay nhất quán các file/lệnh/Python script.
- Quyền tạo Namespace, ServiceAccount, Role/RoleBinding, ConfigMap, Secret giả, Pod, Service và NetworkPolicy **trong phạm vi được phép**.
- PSA Restricted được cluster hỗ trợ nếu muốn kiểm chứng phần Pod admission.
- **CNI thực sự hỗ trợ NetworkPolicy ingress enforcement** nếu muốn test denial. Một số cluster thử nghiệm không có CNI enforcement dù `NetworkPolicy` API tồn tại; khi đó phải ghi nhận lab network không hợp lệ chứ không tuyên bố “deny hoạt động”.
- DNS, Service networking và `kubernetes.default.svc` đang hoạt động; không có egress policy hoặc admission ngoài dự kiến chặn API probe.
- CPU/memory nhỏ cho 3 Pod; image `python:3.12-alpine` và `busybox:1.36` được registry/admission cho phép.

**Không sửa CNI, kube-apiserver, PSA, CSI hay cluster-wide RoleBinding để ép lab PASS.** Không dùng Secret sản xuất. Không áp egress default-deny trong bài lab vì muốn quan sát riêng tác dụng của ingress và cho phép probe gọi Kubernetes API một cách có kiểm soát.

### 9.3. Preflight đúng context, quota và quyền

Thay `LAB_CONTEXT` bằng kubeconfig context thực, được xác minh:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT get namespace defense-app-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

`NotFound` khi kiểm tra namespace là bình thường trước khi tạo. Nếu thiếu quyền hoặc namespace đã thuộc team khác, **không áp đè hoặc xóa tài nguyên của họ**. Sau khi tạo namespace, kiểm tra thêm những quyền cần thiết bằng `kubectl auth can-i create pods -n defense-app-lab`, `... create networkpolicies`, `... create roles` và `... create rolebindings`. Các phép kiểm tra dùng **credential hiện tại**, không chứng minh quyền của ServiceAccount demo.

Không có một lệnh `kubectl` tiêu chuẩn đơn lẻ đảm bảo “CNI đã thực thi mọi NetworkPolicy”. Bằng chứng lab là **traffic test trước/sau** kết hợp thông tin CNI của nền tảng.

## 10. Manifest nền: Pod Restricted, RBAC hẹp và dữ liệu giả

Lưu thành `workload-defense-base.yaml`; đây là một ví dụ đầy đủ cho **namespace lab riêng**.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: defense-app-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: web-content
  namespace: defense-app-lab
data:
  index.html: |
    defense-lab-ok
---
apiVersion: v1
kind: Secret
metadata:
  name: training-marker
  namespace: defense-app-lab
type: Opaque
stringData:
  marker: "TRAINING_ONLY_NOT_A_SECRET"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: defense-app-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: defense-app-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-pod-observer
  namespace: defense-app-lab
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: defense-app-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
---
apiVersion: v1
kind: Pod
metadata:
  name: defense-web
  namespace: defense-app-lab
  labels:
    app: defense-web
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: web
      image: python:3.12-alpine
      command:
        - python
        - -B
        - -m
        - http.server
        - "8080"
        - --bind
        - 0.0.0.0
        - --directory
        - /site
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      volumeMounts:
        - name: public-site
          mountPath: /site
          readOnly: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 150m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: public-site
      configMap:
        name: web-content
---
apiVersion: v1
kind: Service
metadata:
  name: defense-web-svc
  namespace: defense-app-lab
spec:
  type: ClusterIP
  selector:
    app: defense-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: approved-probe
  namespace: defense-app-lab
  labels:
    app: defense-probe
    access: approved
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  serviceAccountName: pod-observer
  automountServiceAccountToken: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10002
    runAsGroup: 10002
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: python:3.12-alpine
      command: ["python", "-B", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import request, error

          root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
          ctx = ssl.create_default_context(cafile=str(root / "ca.crt"))
          api = "https://kubernetes.default.svc"
          paths = (
              ("pods", "/api/v1/namespaces/defense-app-lab/pods"),
              ("secrets", "/api/v1/namespaces/defense-app-lab/secrets"),
          )
          while True:
              token = (root / "token").read_text(encoding="utf-8").strip()
              for label, path in paths:
                  req = request.Request(
                      api + path,
                      headers={"Authorization": "Bearer " + token},
                      method="GET",
                  )
                  try:
                      with request.urlopen(req, context=ctx, timeout=5) as resp:
                          print(label + ": HTTP " + str(resp.status), flush=True)
                  except error.HTTPError as exc:
                      print(label + ": HTTP " + str(exc.code), flush=True)
                  except Exception as exc:
                      print(label + ": transport/TLS " +
                            type(exc).__name__, flush=True)
              print("---", flush=True)
              time.sleep(30)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 150m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: unapproved-probe
  namespace: defense-app-lab
  labels:
    app: defense-probe
    access: other
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10003
    runAsGroup: 10003
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 1200"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

### 10.1. Vì sao bản mẫu thiết kế như vậy?

- **PSA Restricted** được yêu cầu bằng Namespace labels. Mỗi Pod đều chạy non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ALL` và `seccompProfile: RuntimeDefault`. `readOnlyRootFilesystem: true` là hardening thêm, không phải kết luận rằng PSA tự yêu cầu trường này.
- **Web server** phục vụ duy nhất ConfigMap HTML public. Nó **không mount Secret** `training-marker` và **không mount API token** vì không cần gọi Kubernetes API.
- **Secret giả** chỉ để kiểm tra `list secrets` bị RBAC từ chối. Chuỗi `TRAINING_ONLY_NOT_A_SECRET` là dữ liệu huấn luyện không mang giá trị bảo mật. **Không thay bằng credential thật rồi commit manifest này vào Git.**
- **ServiceAccount `pod-observer`** đặt automount false theo mặc định; Pod `approved-probe` chủ động bật `automountServiceAccountToken: true` vì cần gọi API để thực nghiệm. Pod web và client không được duyệt không dùng token.
- **Python API probe** chỉ gọi GET collections và in **HTTP status**, không in token, response body hoặc nội dung Secret. Kết nối HTTPS xác minh CA từ projected ServiceAccount volume.
- **Client labels** `access: approved` và `access: other` tạo hai luồng để so sánh NetworkPolicy. Trong lab chúng được tạo bởi cùng người vận hành; production cần quản trị ai có quyền gắn nhãn này.
- **Service `ClusterIP`** chỉ expose server trong cluster, ánh xạ port 80 tới 8080. Không có Ingress/NodePort/LoadBalancer hoặc hostPath.
- **`activeDeadlineSeconds: 1200`** đặt giới hạn vòng đời khoảng 20 phút cho các Pod. Pod có thể chuyển `Failed` khi hết thời gian, nhưng **Namespace/Role/Policy/Secret không tự xóa**; cleanup vẫn bắt buộc.
- **Requests/limits nhỏ** giúp hạn chế resource consumption; các ví dụ không nhắm SLA production. Python HTTP server trong lab cũng không phải production web server/hardening đủ cho ứng dụng thật.

Image `python:3.12-alpine` và `busybox:1.36` dùng tag để bài học dễ đọc; triển khai thực tế cần registry được phê duyệt, image digest pinning, scanning và kiểm soát supply chain. Không kết luận image an toàn chỉ vì Pod Security Admission chấp thuận.

### 10.2. Không nhầm Secret API với Secret đã mount

Ngay cả khi `approved-probe` không được `list secrets`, nếu người vận hành mount một Secret vào Pod đó và file có thể đọc được, process sẽ đọc file theo **Linux permissions**, không phải hỏi RBAC mỗi lần đọc. Lab cố tình **không mount Secret** để không tạo một đường vòng khi chứng minh RBAC isolation.

Ngược lại, web không dùng token nhưng vẫn có thể truy cập mạng nếu không có egress isolation. Đây là minh chứng rằng **không mount ServiceAccount token không thay thế NetworkPolicy**.

## 11. Áp dụng NetworkPolicy và kiểm chứng tích hợp

### 11.1. Tạo tài nguyên nền và kiểm tra trạng thái

Các lệnh sau giả định bạn **đã thay `LAB_CONTEXT`** và namespace `defense-app-lab` thực sự thuộc quyền sở hữu lab:

```bash
kubectl --context LAB_CONTEXT apply -f workload-defense-base.yaml
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pods,services,serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n defense-app-lab \
  wait --for=condition=Ready pod/defense-web --timeout=180s
kubectl --context LAB_CONTEXT -n defense-app-lab \
  wait --for=condition=Ready pod/approved-probe --timeout=180s
kubectl --context LAB_CONTEXT -n defense-app-lab \
  wait --for=condition=Ready pod/unapproved-probe --timeout=180s
```

**Kỳ vọng:** ba Pod Running/Ready, Service `defense-web-svc` có endpoint trỏ tới web Pod. Pod không có readinessProbe riêng trong lab này, vì vậy condition Ready **không tự chứng minh** HTTP endpoint đã sẵn sàng; lệnh HTTP positive test ở dưới mới kiểm chứng luồng phục vụ thực.

Kiểm tra Service/EndpointSlice khi cần:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get service defense-web-svc -o wide
kubectl --context LAB_CONTEXT -n defense-app-lab get endpointslices \
  -l kubernetes.io/service-name=defense-web-svc
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe pod defense-web
```

Nếu Pod Pending, image pull lỗi hoặc PodSecurity từ chối, **dừng trước bước NetworkPolicy**. Đọc `describe pod` và Events, không tăng RBAC của ServiceAccount chỉ vì container chưa Running.

### 11.2. Kiểm chứng RBAC trước khi thay network policy

`approved-probe` gọi Kubernetes API định kỳ qua HTTPS với projected token. Xem logs:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  logs pod/approved-probe -c probe --tail=30
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe rolebinding bind-pod-observer
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe role read-pods-only
```

Output kỳ vọng:

```text
pods: HTTP 200
secrets: HTTP 403
---
```

**Vì sao?**

- `pods: HTTP 200`: token/CA và ServiceAccount nhận diện được, RoleBinding cấp `list pods` trong namespace lab.
- `secrets: HTTP 403`: cùng danh tính nhưng role **không có** `list secrets`. Đây là **kết quả bảo vệ đúng**, không phải lỗi cần sửa.
- Nếu `secrets: HTTP 200`, dừng demo và rà **các binding khác/authorizer khác** có thể đã cấp quyền rộng cho ServiceAccount. **Không in response body hoặc sử dụng dữ liệu Secret** để xác minh.
- Nếu log báo `transport/TLS`, cần phân biệt DNS/route/CA/API availability với lỗi RBAC. Token hợp lệ nhưng mạng không tới được API thì chưa có kết quả đánh giá authorization.

Chú ý lệnh `kubectl auth can-i` bằng kubeconfig của bạn **không đo trực tiếp quyền của `pod-observer`**. Không dùng `--as` nếu chưa được cấp quyền impersonate và không in bearer token ra terminal.

### 11.3. Baseline: trước NetworkPolicy, cả hai client phải gọi HTTP thành công

Từ Pod approved, gọi Service và chỉ đọc nội dung HTML công khai:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/approved-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://defense-web-svc", timeout=5); print(r.status, r.read(100).decode())'
```

Kỳ vọng:

```text
200 defense-lab-ok
```

Từ Pod unapproved:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/unapproved-probe -c probe -- \
  wget -T 5 -qO- http://defense-web-svc
```

Kỳ vọng hiển thị `defense-lab-ok` và command thành công. Đây là **baseline**, chứng minh HTTP/DNS/Service/server đang hoạt động **trước** khi chúng ta thử deny.

Nếu một trong hai client không truy cập được **trước khi áp NetworkPolicy**, không thể dùng lỗi sau này để chứng minh NetworkPolicy. Cần điều tra DNS, Service selector, EndpointSlice, HTTP process, Pod readiness, CNI cơ bản, admission hoặc policy có sẵn của cluster.

### 11.4. Manifest NetworkPolicy riêng

Lưu thành `workload-defense-policy.yaml`, chỉ sau khi baseline PASS:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: defense-app-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-to-web
  namespace: defense-app-lab
spec:
  podSelector:
    matchLabels:
      app: defense-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: approved
      ports:
        - protocol: TCP
          port: 8080
```

**Diễn giải chính xác:**

- `deny-all-ingress.spec.podSelector: {}` chọn **mọi Pod cùng namespace** và khiến chúng ingress-isolated.
- `allow-approved-to-web.spec.podSelector` chọn **đích web**. Policy không cấp phép ingress trên các Pod khác.
- `ingress.from.podSelector` chọn **nguồn là Pod cùng namespace** mang `access: approved`. Đây là label của Pod nguồn, không phải ServiceAccount RBAC.
- `port: 8080` là **cổng container đích**. Service công bố port 80 nhưng chuyển đến Pod targetPort 8080.
- Hai policies là **allow union**. Default deny không phải quy tắc “deny có ưu tiên tuyệt đối” ghi đè allow-list.
- Chỉ có `policyTypes: [Ingress]`, nên **egress không bị cô lập bởi hai policy này**.

### 11.5. Áp policy và xem kết quả

```bash
kubectl --context LAB_CONTEXT apply -f workload-defense-policy.yaml
kubectl --context LAB_CONTEXT -n defense-app-lab get networkpolicies
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe networkpolicy deny-all-ingress
kubectl --context LAB_CONTEXT -n defense-app-lab \
  describe networkpolicy allow-approved-to-web
```

Đợi network dataplane đồng bộ trong một khoảng hợp lý, rồi **tạo các kết nối HTTP mới**.

Nguồn approved:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/approved-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://defense-web-svc", timeout=5); print(r.status, r.read(100).decode())'
```

Kỳ vọng vẫn **HTTP 200 + `defense-lab-ok`**.

Nguồn unapproved:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  exec pod/unapproved-probe -c probe -- \
  wget -T 5 -qO- http://defense-web-svc
```

Kỳ vọng **lệnh wget không thành công**, thường timeout hoặc báo không kết nối được, **không phải HTTP 403 từ Kubernetes API**. Mã lỗi và thông báo phụ thuộc BusyBox/CNI/runtime; NetworkPolicy API không yêu cầu CNI phải trả một HTTP status cụ thể.

Nếu cả hai client **đều 200 sau khi apply**:

1. Xác minh NetworkPolicy thật sự được tạo đúng namespace và chọn đúng Pod/labels.
2. Xác nhận CNI có **NetworkPolicy enforcement**; một số cluster lab không có tính năng này.
3. Kiểm tra thời gian đồng bộ policy, traffic test từ **Pod nguồn** chứ không phải từ host hoặc node.
4. Không tự kết luận policy đúng chỉ vì `kubectl get networkpolicy` có object.

Nếu cả hai client đều bị chặn:

1. Kiểm tra label nguồn `access: approved` và Pod đích `app: defense-web`.
2. Kiểm tra `from.podSelector` có cùng namespace với policy, port 8080 là port đích.
3. Kiểm tra có **egress policy khác** chặn client hay policy ingress khác không cấp luồng.
4. Kiểm tra DNS/Service readiness, app logs và CNI behavior.

### 11.6. Ma trận bằng chứng bốn lớp sau khi policy có hiệu lực

| Test | Công cụ/nguồn | Mong đợi | Chứng minh và giới hạn |
| --- | --- | --- | --- |
| Pod `defense-web` tồn tại và non-root config | `get/describe pod` | Running, Pod spec Restricted | Admission/runtime kiểm soát Pod; không chứng minh image không có CVE |
| `approved-probe` gọi `list pods` | Token projected HTTPS → API | **200** | Authentication + RBAC cho `pods` |
| `approved-probe` gọi `list secrets` | Cùng token → API | **403** | RBAC không cho Secret API; không chứng minh mọi đường truy cập Secret đều bị chặn |
| Approved HTTP đến web | Pod approved → Service | **200** | CNI ingress allow-list và HTTP service hoạt động |
| Unapproved HTTP đến web | Pod unapproved → Service | **Timeout/failure** | CNI ingress deny khi chính sách được enforcement |
| Web không có API token hoặc Secret mount | Đọc Pod spec/volumes | Không có mount không cần thiết | Giảm rủi ro lộ dữ liệu, không khẳng định app không có lỗ hổng |
| Egress ra Internet | Không thử trong lab | **Chưa được hạn chế bởi hai policy ingress** | Không được tuyên bố chống exfiltration đầy đủ |

Điểm cốt lõi là mỗi kết quả thuộc **một lớp riêng**. Không dùng lỗi timeout mạng để kết luận RBAC đúng, hoặc dùng HTTP 403 của API để kết luận NetworkPolicy đã được áp.

## 12. Kiểm chứng Pod admission và bảo mật dữ liệu mà không tạo rủi ro

### 12.1. Optional: server-side dry-run một Pod privileged

Khi PSA Restricted được bật trong cluster lab, có thể kiểm tra Pod bị từ chối ở **admission**. Lưu file `psa-denied-lab.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: must-be-rejected
  namespace: defense-app-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 30"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Không apply hoặc create Pod này thật.** Chỉ dùng lệnh server-side dry-run:

```bash
kubectl --context LAB_CONTEXT auth can-i create pods -n defense-app-lab
kubectl --context LAB_CONTEXT create --dry-run=server -f psa-denied-lab.yaml
kubectl --context LAB_CONTEXT -n defense-app-lab get pod must-be-rejected
```

Nếu kubeconfig user có quyền tạo Pod, và PSA `enforce=restricted` đang hoạt động, kube-apiserver dự kiến từ chối `privileged: true` với message nhắc `PodSecurity`. Lệnh cuối dự kiến trả `NotFound` vì dry-run không persist Pod.

**Nếu `auth can-i create pods` là `no`, một lỗi `403` từ lệnh dry-run chỉ chứng minh authorization đã chặn request trước khi PSA đánh giá; không được báo đó là PSA PASS.** Nếu webhook từ chối dry-run do `sideEffects` hoặc timeout, cũng phải phân biệt với PSA. Không nới quyền RBAC, PSA labels hoặc webhook failurePolicy để ép test qua.

### 12.2. Kiểm tra Secret không bị mount và không bị in log

Lab cố ý tạo Secret giả nhưng **không mount vào bất kỳ Pod nào**. Có thể kiểm tra Pod spec mà không xem dữ liệu Secret:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pod defense-web -o yaml
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pod approved-probe -o yaml
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pod unapproved-probe -o yaml
```

Đọc `spec.volumes`, `volumeMounts`, `automountServiceAccountToken` và `serviceAccountName`. Web Pod không cần Secret hoặc API token; chỉ approved probe dùng token để thử RBAC. Với các Pod được phép khác, phải kiểm soát tương tự theo nhu cầu nghiệp vụ.

**Không dùng `kubectl get secret training-marker -o yaml` rồi dán vào log/ticket** như một bước “bảo mật”. Ngay cả Secret giả cũng nên tập thói quen tránh thu thập dữ liệu Secret body khi không cần. Kiểm tra sự tồn tại và permission bằng metadata/tài liệu thay vì đọc credential thật.

### 12.3. Phân biệt encryption at rest với kết quả lab

Lab chứng minh **RBAC từ chối đọc Secret API từ một ServiceAccount**. Nó **không kiểm tra** whether etcd encryption at rest được bật, KMS access policy hay khả năng xóa backup/snapshot. Các kiểm soát này phải do platform/data security team xác minh bằng cấu hình và bằng chứng audit phù hợp; không tự truy cập etcd hoặc KMS keys trong bài học.

### 12.4. Cleanup đúng thứ tự

Vì namespace chỉ chứa dữ liệu huấn luyện và tài nguyên do bạn tạo, hãy kiểm tra scope trước:

```bash
kubectl --context LAB_CONTEXT get namespace defense-app-lab
kubectl --context LAB_CONTEXT -n defense-app-lab \
  get pods,services,networkpolicies,serviceaccounts,roles,rolebindings
```

Chỉ khi chắc chắn đây là namespace lab riêng và không có tài nguyên của người khác, dọn các Pod/Service trước rồi xóa namespace:

```bash
kubectl --context LAB_CONTEXT -n defense-app-lab \
  delete pod defense-web approved-probe unapproved-probe --wait=true
kubectl --context LAB_CONTEXT delete namespace defense-app-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/defense-app-lab --timeout=180s
```

Namespace deletion sẽ xử lý các RoleBinding, Role, Service, ConfigMap, Secret giả và NetworkPolicy còn lại. **Không cần xóa NetworkPolicy trước khi xóa Pod**: việc xóa allow/deny policies trong khi Pod vẫn chạy có thể vô tình mở lại kết nối không mong muốn.

Nếu namespace được chia sẻ, **không xóa cả namespace**. Chỉ xóa những resource chính xác do bài lab tạo, theo change record và ownership đã kiểm tra; không đụng policies hoặc Secret của người khác.

Lệnh `wait` có thể timeout nếu Namespace bị finalizer/controller lỗi; **không force-remove finalizer** chỉ để kết thúc lab. Hãy điều tra resource tồn đọng và liên hệ cluster administrator nếu cần.

## 13. Runbook: điều tra lỗi theo đúng lớp bảo mật

### 13.1. Bộ câu hỏi điều tra nhanh

Khi workload không chạy hoặc kết nối thất bại, hãy xác định:

1. **Request thất bại là gì?** Kubernetes API call, Pod creation, HTTP giữa hai Pod hay file access?
2. **Client là ai?** Kubeconfig user, ServiceAccount của Pod, Pod source IP/labels, application identity?
3. **Dấu hiệu lỗi nào?** `401`/`403`, PodSecurity admission message, timeout TCP, DNS fail, filesystem `Permission denied`, `CrashLoopBackOff`?
4. **Đường đi nào được chọn?** API server, Pod IP, Service ClusterIP, Gateway, storage volume, Secret file?
5. **Chính sách nào áp dụng?** RBAC/RoleBinding, PSA/other admission, ingress/egress NetworkPolicy, Secret filesystem mode, external IAM/KMS?
6. **Positive test gần nhất có còn chạy?** Nếu cả nguồn approved và denied đều fail, có thể là backend/DNS/Service thay vì một allow-list rule.
7. **Dữ liệu có nguy cơ lộ chưa?** Nếu có, thu hồi/rotate token, giới hạn quyền và kích hoạt incident process theo quy định; không chỉ sửa manifests.

### 13.2. Bảng triệu chứng và hành động

| Triệu chứng | Lớp cần ưu tiên | Bằng chứng/hướng xử lý |
| --- | --- | --- |
| `Forbidden: cannot list secrets` | RBAC/authorization | Xem SA identity, Role/Bindings và necessity; nếu không cần Secret thì 403 là đúng |
| `Forbidden: violates PodSecurity restricted` | Admission | Đọc Pod spec, sửa privileged/capabilities/UID/host mounts; không tăng RBAC |
| Pod `Running` nhưng HTTP từ Pod khác timeout | Network/CNI/NetworkPolicy | Đối chiếu ingress đích + egress nguồn, labels, ports, Service/EndpointSlice |
| Pod approved tới server 200, Pod unapproved cũng 200 | Policy enforcement/selector | CNI hỗ trợ NP? Policy chọn đúng đích và Pod labels? Có policy allow khác? |
| Cả hai client đều timeout | Service/EndpointSlice/DNS/policy | Kiểm tra baseline, server logs, NetworkPolicy ingress/egress và DNS |
| FQDN `*.svc` không resolve sau khi bật egress deny | DNS networking | CoreDNS/NodeLocal DNSCache và egress tới UDP/TCP53 phù hợp |
| App được RBAC nhưng không gọi được API | Networking/TLS | API endpoint, HTTPS CA, audience token, egress và DNS |
| App đọc được Secret file dù `can-i list secrets=no` | Filesystem mount/credential exposure | Xác định Secret đã mount; RBAC không kiểm tra từng file read |
| Secret cập nhật nhưng app dùng giá trị cũ | Rotation/application | Env vars không live reload, mounted volume sync delay, `subPath`, restart/reload |
| Pod non-root `Permission denied` trên PVC | Linux/CSI/file ownership | UID/GID/fsGroup/driver/NFS ACL/mount permissions |
| Pod không có SA token nhưng cố gọi API | Identity design | App có cần API không? Nếu có tạo SA hẹp và mount rõ ràng |
| NetworkPolicy cho TCP nhưng HTTP 401/403 | Ứng dụng/API gateway | Authentication/authorization tầng app; không tự mở toàn NetworkPolicy |
| Secret vẫn tồn tại trong backup sau khi xóa API object | Data lifecycle | Retention, backup access, KMS encryption và xóa theo quy trình |
| Pod tạo được nhưng Service 503 | Workload/data plane | Readiness, EndpointSlice, app process, Service selector, Ingress/Gateway |
| Pod Security PASS nhưng image bị phát hiện CVE | Supply-chain | Scan, image pinning/signature, cập nhật image; PSA không phải vulnerability scanner |

### 13.3. Lệnh quan sát ít tác động

Thay placeholders bằng context/namespace/tài nguyên được phép kiểm tra:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get services,endpointslices
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get networkpolicies
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  describe networkpolicy LAB_NETWORKPOLICY
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE logs pod/LAB_POD \
  -c LAB_CONTAINER --tail=100
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
```

Hãy nhớ `kubectl get networkpolicies` cho biết **desired policy objects**, không trực tiếp chứng minh CNI enforcement. Hãy thu thập test traffic từ **Pod nguồn** và xét NetworkPolicy egress của nguồn + ingress của đích.

Kiểm tra quyền user đang dùng:

```bash
kubectl --context LAB_CONTEXT auth can-i get pods -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i list secrets -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i create pods -n LAB_NAMESPACE
```

Đây là kubeconfig identity hiện tại, **không tự thay thế việc kiểm tra ServiceAccount trong Pod**. Khi gặp lỗi quyền, không in token, không dùng ClusterRoleBinding rộng hoặc tạo impersonation permissions bừa bãi.

### 13.4. Dùng log và audit để phân biệt nguyên nhân

Các nguồn bằng chứng bổ sung nếu nền tảng cho phép:

- **Kubernetes audit:** user, groups, verb, resource, namespace, responseStatus và admission annotation theo policy log. Cần bảo vệ audit data, tránh ghi Secret request bodies.
- **Admission events/messages:** PSA restricted, LimitRange/ResourceQuota hoặc webhook denied. Khi webhook timeout, xem endpoint/TLS/failurePolicy, không tự đổi sang fail-open.
- **CNI flow logs/observability:** nguồn/đích, chính sách allow/deny và port nếu CNI cung cấp. Không phải CNI nào cũng có flow log đầy đủ.
- **Runtime/Pod logs:** permission errors, process UID/GID, DNS failures và app-specific 401/403; phải lọc dữ liệu nhạy cảm.
- **Secret/KMS audit:** ai đã đọc, xoay vòng hoặc sử dụng credential; với leaked credential cần incident response theo quy trình.

Một sự cố có thể có nhiều lớp cùng lỗi: ví dụ client không resolve DNS vì egress deny, còn credential cũng hết hạn. Sửa DNS có thể bộc lộ lỗi 401 tiếp theo; xử lý theo thứ tự nhưng **không nới tất cả lớp cùng lúc**.

## 14. Anti-pattern và nguyên tắc vận hành production

### 14.1. Những ngộ nhận cần loại bỏ

**Ngộ nhận 1 — “Pod chạy non-root là đủ để bảo vệ Secret.”** Không. Nếu Secret được mount vào Pod và process có thể đọc, non-root vẫn đọc được. Cần mount tối thiểu, quyền file, RBAC/SA/rotation, log/backup controls.

**Ngộ nhận 2 — “RBAC không cho `get secrets` thì không thể lộ Secret.”** Không. Người có quyền tạo/sửa workload có thể tạo đường truy cập gián tiếp; Pod đã mount Secret có thể đọc filesystem; logs/backup có thể lưu bản sao.

**Ngộ nhận 3 — “PSA Restricted sẽ chặn mọi traffic trái phép.”** Không. PSA kiểm tra Pod spec, NetworkPolicy/CNI kiểm soát lưu lượng L3/L4.

**Ngộ nhận 4 — “NetworkPolicy default-deny ingress ngăn exfiltration.”** Không. Cần egress policy và các cơ chế mạng/ứng dụng/DLP phù hợp. Ingress-deny chỉ cô lập hướng vào Pod được chọn.

**Ngộ nhận 5 — “Hai NetworkPolicy cùng chọn Pod, policy deny sẽ ghi đè policy allow.”** Không. Kubernetes NetworkPolicy áp cơ chế **union of allowed traffic** trong từng hướng được chọn; không có thứ tự ưu tiên deny/allow theo tên object trong API tiêu chuẩn.

**Ngộ nhận 6 — “`kubectl apply networkpolicy` thành công nghĩa CNI thực thi.”** Không. Cần CNI hỗ trợ và network traffic tests thực.

**Ngộ nhận 7 — “Label `access: approved` chứng minh Pod được tin cậy.”** Không. Cần kiểm soát ai được đặt/sửa nhãn và, khi cần, xác thực peer mTLS/application identity.

**Ngộ nhận 8 — “Chỉ mở TCP/443 nghĩa là đã mã hóa dữ liệu.”** Không. Port 443 không xác minh TLS thực sự được dùng hoặc server certificate đúng.

**Ngộ nhận 9 — “Secret base64 là mã hóa.”** Không. Phải quản lý encryption at rest, KMS, quyền API, mounts, logs và rotation.

**Ngộ nhận 10 — “Đổi Secret là tất cả Pod dùng ngay.”** Không. Environment variables không tự cập nhật trong process; projected volumes có độ trễ và `subPath` không cập nhật tự động; ứng dụng cần reload/rollout tương ứng.

**Ngộ nhận 11 — “Dùng `privileged` hoặc `hostPath` để sửa lỗi quyền nhanh hơn.”** Điều này tăng blast radius. Trước hết xem UID/GID, fsGroup, volume semantics, CSI policy, admission và permission đúng path.

**Ngộ nhận 12 — “Có Namespace riêng là đã cách ly tuyệt đối mọi tenant.”** Không. Cần RBAC, NetworkPolicy, Pod/runtime hardening, admission, storage/IAM và kiểm soát quyền thay labels/namespaces.

### 14.2. Kết hợp theo trạng thái mong muốn

Những thành phần sau nên được quản lý qua GitOps/Helm/manifests có review:

| Nhóm | Source-of-truth | Test nên có |
| --- | --- | --- |
| Namespace policy | PSA labels, ResourceQuota, LimitRange, admission bindings | Pod hợp lệ được tạo; Pod privileged bị chặn |
| Workload identity | ServiceAccount, Pod automount setting, RBAC Roles/Bindings | Đúng verbs được phép; `secrets` và subresources không cần bị từ chối |
| Pod runtime | SecurityContext, images, requests/limits, volumes | Non-root, rootfs readonly, app ghi đúng volume |
| Network segmentation | Ingress/egress NetworkPolicy, allowed peers/ports | Positive and negative traffic tests trên CNI thật |
| Secret lifecycle | External secret process/KMS, mount paths, rotation | Không lộ trong repo/log, read-only mounts, reload hoạt động |
| Data storage | PVC, encryption, backup/snapshot/retention | Restore được dữ liệu hợp lệ; không còn resource ngoài kế hoạch |
| Audit/monitoring | Audit policy, telemetry, alerts, incident response | Có dữ kiện truy vết hành động và phát hiện drift |

**Không tạo chỉnh sửa trực tiếp ở cluster mà quên cập nhật nguồn trạng thái mong muốn.** Một GitOps controller có thể revert bản patch thủ công và mở lại quyền/lưu lượng cũ hoặc vô hiệu hóa một deny rule được áp ad hoc.

### 14.3. Lộ trình rollout ít rủi ro

1. **Định nghĩa owner và threat model** cho namespace/workload.
2. **Tách identity:** ứng dụng không cần API bỏ automount; ứng dụng cần API dùng ServiceAccount riêng.
3. **Giảm quyền Pod:** non-root, capabilities, seccomp, read-only rootfs và writable paths cụ thể.
4. **Cắt quyền RBAC thừa:** audit binding cấp Secret/exec/create workload; test với credential thật của workload.
5. **Đo DNS/Service/dependency traffic**, xác minh CNI enforcement ở staging.
6. **Áp ingress deny/allow theo canary**, tiếp đó egress policy có kiểm tra các dependency hợp lệ.
7. **Quản lý Secret/credential:** nguồn cấp, TLS, encryption at rest, rotation/expiry, logs, backup và phục hồi.
8. **Theo dõi SLO và security signals:** request errors, drop flows, admission denials, token usage, kube-apiserver audit, Pod readiness.
9. **Có rollback đúng scope:** rollback policy riêng hoặc commit riêng, không nới toàn cluster một lúc; ghi rõ impact window và người chịu trách nhiệm.
10. **Rà định kỳ:** namespace labels, RBAC aggregation/group bindings, CNI behavior sau upgrade và Secret/backup retention.

### 14.4. Khi sự cố bảo mật đã xảy ra

Nếu có dấu hiệu credential bị lộ hoặc Pod bị khai thác, thay đổi NetworkPolicy là **một biện pháp containment**, không phải khôi phục toàn bộ:

- Xác định Pod/ServiceAccount/Secret/PVC có thể bị ảnh hưởng và các kết nối đã đi.
- Thu hồi/rotate credential và kiểm tra token lifetime, quyền API, external IAM.
- Bảo toàn audit/forensic evidence theo quy trình được phê duyệt; tránh ghi thêm dữ liệu nhạy cảm ra log.
- Cô lập workload theo cách không phá khả năng giám sát/ứng phó, xét rủi ro availability.
- Rà Kubernetes API actions và data access, xác định persistence và exfiltration path.
- Rebuild image, sửa lỗ hổng app, deploy lại với security baseline được kiểm chứng và cập nhật postmortem.

Không khẳng định Secret an toàn chỉ vì sau sự cố bạn đã xóa Pod hoặc RBAC binding; credential có thể đã được sao chép ra ngoài.

## 15. Câu hỏi tự kiểm tra và tổng kết

1. **Pod Security Admission bảo vệ chủ yếu ở đâu?** Admission với Pod spec theo policy đã cấu hình; không thay RBAC/NetworkPolicy.
2. **RBAC kiểm soát điều gì?** Quyền đối với Kubernetes API resources/subresources và verbs của danh tính.
3. **NetworkPolicy kiểm soát gì?** Lưu lượng Pod ingress/egress theo mô hình policy của CNI; không xác thực user HTTP.
4. **Kubernetes Secret `data` có được mã hóa chỉ nhờ base64 không?** Không.
5. **Tại sao Pod không dùng Kubernetes API nên đặt automount token false?** Giảm credential có thể bị lợi dụng nếu process bị khai thác.
6. **`runAsNonRoot: true` có tự làm Secret file không đọc được không?** Không; file permission/mount và UID/GID vẫn quyết định.
7. **`readOnlyRootFilesystem: true` có cấm ghi `emptyDir` writable không?** Không, volume riêng vẫn ghi được nếu có quyền.
8. **Pod bị PSA từ chối vì privileged, tăng RBAC có chữa được không?** Không; sửa Pod spec/admission policy đúng quy trình.
9. **ServiceAccount có Role `list pods` có mặc nhiên `list secrets` không?** Không, trừ khi quyền khác được cấp.
10. **Lệnh `kubectl auth can-i` mặc định kiểm tra quyền ai?** Credential kubeconfig hiện tại, không tự kiểm tra Pod ServiceAccount.
11. **Tại sao một người không có `get secrets` vẫn có thể tạo nguy cơ lộ Secret?** Quyền tạo/sửa Pod và mount Secret có thể tạo đường truy cập gián tiếp.
12. **Default-deny ingress có tự chặn egress ra Internet không?** Không.
13. **Muốn cho client gọi một Pod bị ingress-isolated, phải thỏa điều kiện gì?** Ingress allow ở Pod đích và egress allow ở nguồn nếu nguồn cũng egress-isolated.
14. **NetworkPolicy có hiệu lực khi CNI không triển khai enforcement không?** Có object API nhưng không bảo đảm lọc lưu lượng.
15. **Hai NetworkPolicy cùng chọn Pod, rule nào ưu tiên?** Union của lưu lượng được cho phép, không theo thứ tự deny/allow.
16. **`podSelector: {}` trong top-level NetworkPolicy chọn gì?** Mọi Pod trong namespace của NetworkPolicy.
17. **`podSelector` trong một peer không có `namespaceSelector` chọn Pod ở đâu?** Cùng namespace với NetworkPolicy.
18. **Cặp `namespaceSelector` và `podSelector` trong cùng một peer được kết hợp thế nào?** AND; tách thành hai peers khác nhau là OR.
19. **Tại sao chỉ label `access: approved` chưa đủ chống giả mạo?** Người có quyền tạo/sửa Pod có thể gắn nhãn; cần RBAC/admission/identity.
20. **NetworkPolicy allow port 443 có tự bảo đảm TLS/mTLS đúng không?** Không.
21. **Trong lab, `approved-probe` list Pod 200 nhưng list Secret 403 chứng minh lớp nào?** Authentication/authorization RBAC theo verbs/resources của ServiceAccount.
22. **Trong lab, approved HTTP 200 còn unapproved timeout chứng minh lớp nào?** Ingress NetworkPolicy được CNI thực thi, khi baseline và nguồn/đích đúng.
23. **Nếu unapproved vẫn HTTP 200 sau khi áp policy, nên làm gì?** Xem policy selectors, CNI enforcement, propagation, policies khác và test Pod source.
24. **Nếu cả hai client timeout trước khi áp policy, có thể kết luận policy chặn không?** Không; cần sửa baseline DNS/Service/server/network.
25. **Lỗi NetworkPolicy deny có mặc định trả HTTP 403 không?** Không; thường timeout/drop/reject theo CNI, không phải API authorization.
26. **Secret mounted volume và Secret API RBAC khác nhau thế nào?** Đọc mounted file theo filesystem permissions, còn đọc object qua API do Kubernetes authorization đánh giá.
27. **Env secretKeyRef có tự cập nhật khi Secret đổi không?** Không trong container process đang chạy; cần kế hoạch restart/rollout.
28. **Secret mount bằng `subPath` có nhận update tự động không?** Không như Secret volume mount thông thường.
29. **Encryption at rest của etcd có tự bảo vệ Secret trong application log không?** Không.
30. **Xóa PVC có đảm bảo cloud disk/snapshot đã bị xóa sạch không?** Không; reclaim policy, provisioner, retention, backups và backend lifecycle cần kiểm tra.
31. **Bật egress deny có thể làm vỡ dependency nào?** DNS, Kubernetes API, DB, telemetry, external APIs, object storage và dịch vụ cần egress khác.
32. **Vì sao không dùng `0.0.0.0/0` để tuyên bố ngăn exfiltration?** Nó có thể cho phép rất nhiều đích IPv4.
33. **PSA Restricted có thay image scanning/signature verification không?** Không.
34. **Một namespace có đủ làm security boundary cho mọi tenant không?** Không; cần nhiều lớp và kiểm soát quyền quản trị namespace/labels.
35. **Cần bằng chứng gì trước khi tuyên bố lab bảo mật hoạt động?** Pod policy/admission, RBAC positive-negative, CNI traffic baseline/positive-negative, Secret không mount thừa và ứng dụng vẫn phục vụ.
36. **Khi token bị lộ, chỉ xóa Pod có đủ không?** Không; cần revoke/rotate credential, đánh giá RBAC/audit và điều tra các bản sao/dữ liệu đã truy cập.

### Checklist bảo mật workload trước triển khai

| Vấn đề | Tiêu chí PASS |
| --- | --- |
| **Threat model** | Đã liệt kê dữ liệu, identities, ingress/egress, rủi ro và chủ sở hữu |
| **Pod policy** | Namespace PSA phù hợp, workload tuân Restricted/Baseline theo mục tiêu |
| **Container security** | Non-root UID/GID, không privileged/hostPath, capabilities tối thiểu, seccomp và writable paths hợp lý |
| **ServiceAccount** | Workload không dùng API không mount token; workload dùng API có SA riêng |
| **RBAC** | Cấp đúng verb/group/resource/namespace; không `secrets`, `exec`, `bind`/`escalate` rộng không cần |
| **Role bindings** | Kiểm tra cả bindings qua groups, ClusterRoleBinding và quyền tạo/sửa workload |
| **Network isolation** | CNI thực thi NP, ingress allow-list, egress allow-list phù hợp, DNS/API/telemetry không bị quên |
| **Traffic tests** | Có positive và negative tests đúng Pod nguồn, đích, port và trước/sau rollout |
| **Workload identity mạng** | Không tin labels đơn lẻ; RBAC/admission/mTLS khi cần bảo vệ peer identity |
| **Secret mounts** | Chỉ những Pod cần mới nhận Secret; quyền file/mount read-only đúng |
| **Secret lifecycle** | Không commit plaintext thật, encryption at rest/KMS, rotation, short-lived creds nếu phù hợp |
| **Data lifecycle** | Logs, cache, PV/PVC, snapshots/backups có retention, quyền đọc và kế hoạch xóa rõ |
| **Supply chain** | Image registry/digest, vulnerability/patch process và các policy admission bổ sung |
| **Audit/observability** | Theo dõi authz/admission denials, CNI drops, Secret operations, app SLO |
| **Change management** | GitOps/source-of-truth, canary, review, rollback và owner rõ ràng |

### Ghi nhớ

- **Pod Security Admission và runtime hardening** giảm quyền của process nhưng không tự kiểm soát API/network/data lifecycle.
- **RBAC** quyết định Kubernetes API verbs của danh tính; nó không chặn TCP trực tiếp hoặc filesystem reads của Secret đã mount.
- **NetworkPolicy chỉ có hiệu lực nếu CNI thực thi**; các allow rules cộng dồn, ingress và egress phải được xét độc lập.
- **Ingress default-deny không phải egress deny**, còn mở DNS/API/DB phải dựa vào topology và dependency thực.
- **Kubernetes Secret base64 không phải mã hóa**; bảo vệ dữ liệu cần kết hợp mount tối thiểu, encryption at rest, rotation, logs/backup và TLS.
- **Labels không phải workload identity không thể giả mạo**; kiểm soát người được tạo/sửa labels/Pod bằng RBAC/admission và xác thực ứng dụng khi cần.
- **Kiểm chứng bảo mật phải có cả positive và negative tests:** API Pod 200/Secret 403, HTTP approved 200/unapproved fail, và Pod privileged bị PSA chặn khi đã qua authorization.
- **Không nới RBAC, PSA hoặc NetworkPolicy một cách đồng loạt để chữa lỗi chưa được khoanh vùng**; chẩn đoán đúng tầng và sửa từ trạng thái mong muốn.

Một workload Kubernetes an toàn không phải là Pod có thật nhiều cờ “security” trong YAML. Đó là workload mà **tiến trình chỉ có quyền Linux cần thiết, danh tính chỉ được gọi đúng Kubernetes API, kết nối mạng chỉ tới đúng peers, và dữ liệu chỉ xuất hiện tại những nơi/những thời điểm được kiểm soát**. Phối hợp chính sách Pod, RBAC, NetworkPolicy và bảo vệ dữ liệu theo threat model, đi kèm kiểm chứng thực tế và audit, giúp giảm blast radius mà vẫn duy trì khả năng phục vụ của ứng dụng.
