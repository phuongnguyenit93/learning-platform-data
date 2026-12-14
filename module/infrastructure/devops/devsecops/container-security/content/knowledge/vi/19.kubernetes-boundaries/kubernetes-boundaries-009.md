# Trách nhiệm bảo mật trong Kubernetes được quản lý

Sử dụng Kubernetes được quản lý (*managed Kubernetes*) như Amazon EKS, Google Kubernetes Engine (GKE) hoặc Azure Kubernetes Service (AKS) giúp đội phát triển không phải tự vận hành toàn bộ control plane. Nhưng **“được quản lý” không có nghĩa “nhà cung cấp chịu trách nhiệm về tất cả bảo mật trong cluster”**. Một Pod chạy với quyền quá rộng, registry chứa image không đáng tin, Secret bị lộ trong log hay PersistentVolume được chia sẻ sai vẫn có thể trở thành sự cố nghiêm trọng dù control plane đang hoạt động khỏe mạnh.

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, người học bảo vệ container xuyên suốt **build → phân phối → chạy workload**: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài thuộc chương **Ranh giới Kubernetes** này làm rõ **mô hình chia sẻ trách nhiệm bảo mật** giữa nhà cung cấp cloud, đội nền tảng vận hành cluster và đội phát triển ứng dụng. Mục tiêu là không để xuất hiện một khoảng trống mà mọi bên đều tưởng “bên kia đã xử lý”.

> **Nguyên tắc:** Dịch vụ managed chuyển giao **một phần công việc vận hành hạ tầng**, không tự động chuyển giao quyền sở hữu dữ liệu, danh tính, image, quyền ứng dụng, cấu hình workload và rủi ro nghiệp vụ. Ranh giới cụ thể phải dựa trên **nhà cung cấp, chế độ cluster, cấu hình dịch vụ và thỏa thuận trách nhiệm đang áp dụng**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt control plane, data plane, node, Pod, cloud IAM, Kubernetes RBAC và trách nhiệm của từng chủ thể.
2. Lập ma trận trách nhiệm theo lớp: hạ tầng cloud, API server/etcd, worker nodes, image, workload, network, secrets, storage, logging, backup và incident response.
3. So sánh sự thay đổi ranh giới trách nhiệm giữa **managed control plane + node pools** và **chế độ quản lý node sâu hơn** mà không cho rằng mọi sản phẩm có hợp đồng giống nhau.
4. Chỉ ra những kiểm soát tổ chức phải chủ động triển khai: IAM/RBAC tối thiểu, Pod Security Admission, NetworkPolicy, image verification, secret management, encryption, audit và nâng cấp.
5. Thực hiện lab **chỉ đọc** để kiểm kê cơ chế bảo vệ, lab **server-side dry-run** chứng minh admission từ chối Pod không an toàn và lab phân quyền ServiceAccount trên namespace riêng.
6. Xây dựng checklist bàn giao trách nhiệm, bộ bằng chứng kiểm tra, cơ chế xử lý ngoại lệ và runbook ứng phó sự cố khi cần phối hợp với nhà cung cấp.

## 1. Hiểu đúng “managed Kubernetes” và “shared responsibility”

Kubernetes phân tách:

- **Control plane:** API server, scheduler, controller manager và kho trạng thái etcd (chi tiết triển khai do dịch vụ quyết định).
- **Data plane:** worker nodes, kubelet, container runtime, CNI/CSI và các Pod chạy workload.
- **Lớp cloud:** tài khoản/dự án/subscription, VPC/VNet, IAM, compute, block/object storage, KMS, load balancer, logging và backup.
- **Lớp ứng dụng:** image, code, dependency, secrets, định danh service, dữ liệu khách hàng và luồng nghiệp vụ.

```mermaid
flowchart TD
    P["Nhà cung cấp cloud"] --> CP["Managed Kubernetes control plane"]
    P --> INF["Hạ tầng vật lý / cloud nền tảng"]
    INF --> NP["Node pools hoặc chế độ node do provider quản lý"]
    O["Đội nền tảng của tổ chức"] --> CFG["Cấu hình cluster, IAM/RBAC, CNI/CSI, admission"]
    O --> NP
    A["Đội ứng dụng"] --> W["Pod spec, image, secrets, dữ liệu, quyền dịch vụ"]
    W --> NP
    CFG --> CP
    S["Đội bảo mật / governance"] --> POLICY["Policy, kiểm chứng, giám sát, ứng phó"]
    POLICY --> CFG
    POLICY --> W
```

Sơ đồ diễn tả **vùng phối hợp**, không phải ranh giới trách nhiệm bất biến. Ở một số chế độ như GKE Autopilot, EKS Fargate hoặc các dịch vụ tự quản lý node sâu hơn, nhà cung cấp làm nhiều việc node/runtime hơn. Ở các cluster có **VM node pool** do khách hàng cấu hình, tổ chức vẫn quyết định nhiều thứ liên quan node OS, phiên bản, mạng và lifecycle.

### Ba chủ thể thực tế trong một tổ chức

1. **Nhà cung cấp (provider):** chịu trách nhiệm theo hợp đồng dịch vụ về những thành phần cloud/control plane được họ quản lý; mức hỗ trợ từng tính năng thay đổi theo sản phẩm.
2. **Đội nền tảng/SRE/cluster operator:** sở hữu cấu hình tenant, kết nối mạng, access, nâng cấp theo phần được giao, node pools, chính sách chung, audit và phương án khôi phục.
3. **Đội phát triển và chủ dữ liệu:** sở hữu code/image, cấu hình Pod, quyền của workload, bí mật, luồng giao tiếp, dữ liệu, backup ứng dụng và xử lý lỗ hổng.

Đội bảo mật, pháp chế hoặc kiểm toán có thể **phê duyệt yêu cầu và giám sát**; điều đó không có nghĩa họ trực tiếp vận hành từng Pod. Một trách nhiệm phải có **một owner thực hiện và các bên phối hợp**, thay vì gắn nhãn chung “shared” rồi không có ai chịu trách nhiệm.

## 2. Ma trận trách nhiệm theo từng lớp

| Lớp / tài sản | Nhà cung cấp thường phụ trách | Tổ chức phải phụ trách hoặc xác minh |
| --- | --- | --- |
| Data center, phần cứng, hypervisor | Bảo vệ vật lý và hạ tầng cloud theo hợp đồng | Chọn region, phân loại dữ liệu, kiểm tra yêu cầu compliance và giới hạn dịch vụ |
| Managed API server/etcd | Vận hành, tính sẵn sàng và bảo trì control plane được quản lý | Cấu hình endpoint, xác thực, RBAC, audit, version/upgrade window và mã hóa theo tính năng được cấp |
| Control-plane patch | Vá hệ thống/provider components trong phạm vi dịch vụ | Theo dõi advisory, chọn phiên bản/chu kỳ upgrade thuộc trách nhiệm khách hàng, kiểm thử tương thích |
| Worker node OS/runtime | Có thể do provider hỗ trợ nhiều mức; phụ thuộc chế độ node | Ở node pool thông thường: cấu hình, cập nhật, giới hạn metadata, node identity, hardening và thay thế node theo hợp đồng |
| Kubernetes identity & access | Cung cấp IAM/OIDC và cơ chế tích hợp | MFA/quyền người dùng, ánh xạ cloud IAM → Kubernetes access, Role/ClusterRoleBinding, ServiceAccount |
| Container image & dependencies | Cung cấp registry/scanner tùy sản phẩm | Chọn base image, scan, SBOM, ký, xác minh digest, policy promotion và khắc phục CVE |
| Workload runtime | Cung cấp scheduling/runtime infrastructure | `securityContext`, non-root, capabilities, seccomp, volume mounts, Pod Security và least privilege |
| Network | VPC/VNet, load balancer, firewall/CNI tùy tính năng | Phân đoạn mạng, private API endpoint, Service exposure, ingress/egress allowlist và kiểm chứng thực tế |
| Secrets & encryption | KMS/Secret Manager và tính năng mã hóa khi bật/cấu hình | Secret lifecycle, quyền truy cập, rotation, tránh log/ENV, key policy, PVC encryption và bản sao dữ liệu |
| Storage & backup | Độ bền lưu trữ và cơ chế snapshot/backup theo dịch vụ | Quyền PV/PVC, reclaim policy, retention, kiểm thử restore, dữ liệu tồn dư và yêu cầu xóa |
| Logging & monitoring | Nền tảng thu log/metrics và một số tín hiệu control plane | Bật đúng nguồn, retention, cảnh báo, correlation theo Pod/identity, runbook xử lý |
| Incident response | Điều tra/khắc phục phần hạ tầng của provider trong phạm vi hợp đồng | Phát hiện rủi ro từ ứng dụng/tài khoản, cô lập, rotate secrets, phối hợp hỗ trợ và thông báo |

Đọc cột “provider” như **kỳ vọng cần xác nhận**, không phải sự đảm bảo đồng nhất cho EKS/GKE/AKS hoặc mọi tier. Ví dụ, việc control plane dùng encryption at rest có thể là mặc định, cấu hình được hoặc yêu cầu tích hợp customer-managed KMS tùy dịch vụ/phiên bản. Đừng khẳng định mọi cluster đã mã hóa tất cả dữ liệu chỉ vì nó là managed.

### Những việc provider không thể quyết định thay bạn

- Một developer có được quyền `cluster-admin` hay không, và ai phê duyệt đặc quyền đó.
- Pod nào được dùng `privileged`, `hostPath`, `hostNetwork` hoặc ServiceAccount nào.
- Ứng dụng nào được truy cập API/DB, dữ liệu khách hàng nào được xuất ra Internet.
- Image/commit nào là bản được duyệt, CVE nào chấp nhận ngoại lệ, secret nào phải rotate.
- Snapshot/backup nào cần giữ hay xóa vì yêu cầu nghiệp vụ, pháp lý hoặc sự cố.

## 3. Cách chế độ triển khai làm dịch chuyển ranh giới

Không nên dùng câu “provider quản lý node” mà không nói rõ **chế độ**:

| Kiểu triển khai | Phạm vi vận hành provider (khái quát) | Việc tổ chức vẫn phải làm |
| --- | --- | --- |
| Managed control plane + node pool VM | Provider vận hành control plane; node OS/runtime có thể được hỗ trợ qua image hoặc cơ chế cập nhật | Quyết định node pool/upgrade/identity/network, vận hành phần node được giao, harden workload |
| Managed node group/node pool có tự động sửa chữa/nâng cấp | Provider tự động hóa một phần lifecycle node theo cấu hình | Bật/tinh chỉnh chính sách upgrade, bảo vệ node identity, kiểm tra gián đoạn và patch cadence |
| Autopilot/serverless/container-oriented compute | Provider quản lý nhiều thành phần compute/node và áp đặt giới hạn Pod | Quản image, IAM/RBAC, dữ liệu, network policy, quyền runtime được cho phép và ứng phó ứng dụng |
| Self-managed Kubernetes trên VM | Tổ chức tự vận hành phần lớn control plane và node | Tự xử lý thêm etcd, API server, control-plane patching và backup cluster |

Ví dụ định hướng: **Amazon EKS** quản lý control plane; EKS managed node groups tự động hóa nhiều hoạt động provisioning/lifecycle, nhưng khách hàng vẫn phải thiết kế cấu hình node, quyền và chính sách upgrade. **GKE Standard** cho phép khách hàng kiểm soát sâu hơn đối với node pool; **GKE Autopilot** chuyển nhiều việc node sang Google và giới hạn cấu hình workload. **AKS** quản lý control plane và cung cấp cơ chế quản lý/upgrade node pool, còn khách hàng vẫn phải cấu hình access, network, phiên bản và workload theo chế độ sử dụng. Các chế độ compute như Fargate/Auto Mode có điều kiện riêng, cần đối chiếu tài liệu sản phẩm tại thời điểm triển khai.

**Không suy luận:** “autopilot” ≠ không cần kiểm tra image; “managed node group” ≠ mọi Pod đã dùng seccomp và non-root; “control plane có SLA” ≠ ứng dụng không cần thiết kế availability, backup hoặc disaster recovery.

### Checklist chọn mô hình

- Tính năng nào bắt buộc dùng host-level agent, kernel module, eBPF, storage hoặc CNI cụ thể?
- Ai có quyền SSH/SSM vào node và ai vá node OS? Có lịch nâng cấp tự động và phương án rollback không?
- Nhà cung cấp có giới hạn `hostNetwork`, `privileged`, hostPath hoặc daemonset không?
- Cơ chế workload identity và cloud IAM hoạt động ra sao? Có truy cập được instance metadata không?
- Log control plane, audit events, flow logs, node logs và runtime telemetry lấy ở đâu?
- Điều khoản backup, DR, key ownership, snapshot retention và shared responsibility của dịch vụ là gì?

## 4. Identity & Access: cloud IAM không đồng nhất Kubernetes RBAC

Các lớp quyền thường gặp:

```mermaid
flowchart LR
    U["Nhân sự / CI identity"] --> IAM["Cloud IAM / Identity Provider"]
    IAM --> AUTHN["Kubernetes API authentication"]
    AUTHN --> RBAC["Kubernetes RBAC authorization"]
    RBAC --> API["API objects: Pods, Secrets, RBAC ..."]
    P["ServiceAccount trong Pod"] --> TOKEN["Projected token / workload identity"]
    TOKEN --> API
    TOKEN --> CLOUD["Cloud API theo IAM federation"]
```

- **Cloud IAM** quản quyền đối với tài nguyên cloud (và một số đường kết nối/xác thực đến cluster).
- **Kubernetes authentication** xác định chủ thể gửi yêu cầu API.
- **Kubernetes RBAC** quyết định hành động trên đối tượng Kubernetes (`get/list/create/update/delete`, có phạm vi namespace hoặc cluster).
- **ServiceAccount** là danh tính dùng bởi workload trong Kubernetes. Khi liên kết với workload identity federation, nó còn có thể truy cập cloud API theo quyền riêng; quyền RBAC và quyền cloud cần kiểm tra **cả hai**.

Một người bị gán quyền cloud “owner/admin” không đồng nghĩa mọi RBAC cluster đều giống nhau trong mọi dịch vụ/cấu hình, và ngược lại. Tài khoản có `cluster-admin` trong Kubernetes không mặc nhiên là owner của cloud subscription, nhưng có thể tạo Pod và gắn credential/workload identity để mở rộng ảnh hưởng nếu cấu hình thiếu chặt.

### Những quyền Kubernetes cần review kỹ

| Quyền hoặc cấu hình | Rủi ro | Hướng giảm quyền |
| --- | --- | --- |
| `cluster-admin` / tạo `ClusterRoleBinding` | Phạm vi rộng toàn cluster, dễ vượt phân tách tenant | Chỉ cấp khẩn cấp/đội vận hành, ghi audit, thời hạn và MFA qua IdP |
| `get/list/watch secrets` | Có thể lộ token, mật khẩu, khóa ứng dụng | Cấp đúng ứng dụng/namespace; ưu tiên truy cập qua secret manager |
| `create pods`, `update deployments` | Có thể chạy image/mount/ServiceAccount có quyền | Admission policy, giới hạn SA, image allowlist, namespace isolation |
| `impersonate` users/groups/ServiceAccounts | Có thể kiểm tra hoặc thao tác với danh tính khác nếu cấp quá rộng | Hạn chế đặc biệt, audit và review |
| Tạo/sửa `RoleBinding`/`ClusterRoleBinding` | Có thể mở rộng quyền nếu thiếu admission và RBAC kiểm soát | Áp dụng nguyên tắc quản trị RBAC và phê duyệt |
| Cloud IAM gắn với node/Pod quá rộng | Workload có thể gọi dịch vụ cloud ngoài nhu cầu | Workload identity phân tách, token ngắn hạn, giảm node IAM role |

**Không bật automount token một cách vô thức.** Nếu ứng dụng không cần gọi Kubernetes API, cấu hình `automountServiceAccountToken: false` trên ServiceAccount hoặc Pod. Nếu ứng dụng cần, dùng token projected ngắn hạn, audience phù hợp, RBAC hẹp, không sao chép token vào image/log và chú ý cách xác thực cloud workload identity phụ thuộc nhà cung cấp.

### Ví dụ ServiceAccount, Role, RoleBinding ít quyền

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: boundary-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-metadata-reader
  namespace: boundary-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-to-pod-metadata
  namespace: boundary-lab
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: boundary-lab
roleRef:
  kind: Role
  name: pod-metadata-reader
  apiGroup: rbac.authorization.k8s.io
```

Role chỉ cấp quyền `get/list` Pod trong namespace `boundary-lab`, **không** cấp đọc Secret hoặc chỉnh Deployment. `automountServiceAccountToken: false` giúp giảm bề mặt lộ token nhưng cũng có nghĩa một Pod dùng SA này **không tự có token để gọi API**. Khi thật sự cần gọi API, phải có cơ chế cấp token có chủ đích và kiểm soát quyền/audience; không bỏ flag chỉ vì gặp lỗi `Unauthorized`.

## 5. API server/control plane: trách nhiệm cấu hình vẫn thuộc tổ chức

Provider vận hành API server/etcd nhưng cấu hình an toàn của **đường truy cập** thường do khách hàng quyết định ở mức đáng kể.

### Những kiểm soát cần xác minh

1. **Endpoint exposure:** private control-plane endpoint hoặc giới hạn địa chỉ nguồn theo sản phẩm; nếu API public, có kiểm soát mạng, danh tính, MFA và logging.
2. **Authentication:** tích hợp IdP/cloud IAM, tắt/quản lý credential lâu hạn, thiết kế break-glass account có audit.
3. **Authorization:** RBAC phù hợp namespace/team, tránh nhóm tùy tiện có `cluster-admin`.
4. **Admission:** Pod Security Admission (PSA), policy engine, registry/image signature verification theo yêu cầu.
5. **Audit:** bật/thu thập **control-plane audit logs** nếu dịch vụ cung cấp và được cấu hình; biết log được lưu ở hệ thống nào, retention và access.
6. **Data encryption:** phân biệt encryption của etcd/Secret và PVC/object storage; nếu có customer-managed KMS, quản key ownership và key access.
7. **Version & lifecycle:** upgrade cluster, API deprecation, cert rotation và bảo vệ downtime; không để version hết hỗ trợ.

### API audit log khác Kubernetes Events và container logs

- **API audit logs:** ai gọi Kubernetes API, verb/resource/response và thời điểm (tùy chính sách/cấu hình provider).
- **Events:** một số sự kiện vòng đời/health của cluster; không thay audit security.
- **Pod stdout/stderr logs:** ứng dụng phát ra; không chứng minh ai đã sửa RoleBinding hoặc quyền cluster.
- **Cloud activity logs:** ai sửa IAM/VPC/cluster control settings từ cloud API; không thay mọi audit verb của Kubernetes.

Muốn điều tra hành vi sửa `ClusterRoleBinding` hoặc tạo Pod đặc quyền, cần đối chiếu **cloud IAM events + Kubernetes API audit + admission decisions + runtime evidence**. Không chỉ đọc `kubectl get events` rồi khẳng định đã có đầy đủ audit.

## 6. Node và runtime: provider quản lý đến đâu?

Với VM node pool, tổ chức thường còn quyết định hoặc phải xác minh:

- OS image/node release channel và kế hoạch update/thay node.
- IAM role/managed identity của node, quyền truy cập instance metadata và cloud APIs.
- Kubelet/container runtime configuration, bảo vệ socket/runtime endpoint.
- Network policies, node firewall, routing, CNI và hostNetwork exceptions.
- CSI drivers, node-level storage, log collection và runtime agent.
- Node taints/tolerations, affinity, dedicated node pools cho workload rủi ro cao.

Một số chức năng được provider tự động quản lý, nhưng việc tự động hóa đó phải được **kiểm tra trạng thái và cấu hình thật**. Nếu cluster dùng Autopilot/serverless, đội ứng dụng có thể **không được** truy cập node hoặc cài agent host-level. Lúc đó cần thiết kế giám sát bằng tín hiệu managed service, admission, network telemetry hoặc giải pháp được nền tảng hỗ trợ.

**Đừng coi node group “managed” là ranh giới cô lập tenant đủ mạnh.** Pod cùng node dùng chung kernel. Nếu cần ranh giới tin cậy cao hơn, cân nhắc dedicated node pools, sandboxed runtime hoặc cluster riêng theo chính sách; namespace chỉ là không gian tên, không phải một hypervisor.

### Lộ trình xử lý CVE

| CVE xuất hiện ở đâu? | Đội xử lý chính (phổ biến) | Việc cần xác minh |
| --- | --- | --- |
| Managed API server/etcd | Provider, theo trách nhiệm dịch vụ | Advisory, mức ảnh hưởng tenant, điều kiện cấu hình, ETA và yêu cầu khách hàng |
| Kernel/container runtime trên node VM | Provider/đội nền tảng tùy chế độ | Node image mới, thay node, drain/PDB, rollback và dấu hiệu khai thác |
| CNI/CSI addon | Đội nền tảng hoặc provider tùy cách cài | Phiên bản addon, trách nhiệm patch, tương thích policy/storage |
| Base image / thư viện trong Pod | Đội ứng dụng/chủ image | Quét, sửa dependency, build/scan/ký lại image và rollout |
| App logic/API | Đội ứng dụng | Code fix, tests, threat model, điều chỉnh quyền và kiểm soát lạm dụng |

## 7. Pod Security và giới hạn của ranh giới namespace

Kubernetes namespace giúp nhóm tài nguyên, quota và phạm vi RBAC/NetworkPolicy, nhưng **không tự cô lập kernel, network hoặc cloud identity**. Một Pod có `privileged: true`, `hostPath` nhạy cảm, host namespaces hoặc quyền ServiceAccount rộng có thể ảnh hưởng node/workload khác nếu được tạo.

### Pod Security Standards và Admission

Kubernetes Pod Security Standards (PSS) định nghĩa các mức `Privileged`, `Baseline`, `Restricted`. Pod Security Admission (PSA) có chế độ `enforce`, `warn` và `audit` theo namespace (trừ ngoại lệ do cấu hình cấp cluster). `warn` và `audit` **không chặn**, còn `enforce` từ chối tạo Pod vi phạm chuẩn áp dụng.

Ví dụ policy label cho namespace **lab**:

```bash
kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
```

Các cấu hình `hostNetwork: true`, `hostPID: true`, `hostIPC: true` bị cấm ở mức Baseline và Restricted; Restricted còn giới hạn capabilities, privilege escalation, seccomp và user tùy phiên bản tiêu chuẩn. Tính năng PSA kiểm tra **một tập tiêu chí Pod**, không tự kiểm tra image digest/chữ ký, NetworkPolicy, Secret contents, cloud IAM hoặc CVE. Muốn đầy đủ cần admission policy khác và kiểm tra runtime.

### Mẫu Pod ít quyền

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-probe
  namespace: boundary-lab
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Trong production cần pin image theo digest đã thẩm định thay vì chỉ dùng tag. File chỉ là ví dụ giảm quyền; vẫn cần điều chỉnh filesystem writable mounts, AppArmor/SELinux, readiness, requests/limits, network và chính sách supply chain.

### Chọn công cụ kiểm soát phù hợp

| Kiểm soát | Công cụ/phần tử | Cần kiểm chứng |
| --- | --- | --- |
| Pod privilege & namespace | PSS + PSA `enforce`, policy engine | Pod vi phạm thực sự bị từ chối |
| RBAC | Role/ClusterRole/Bindings | Các danh tính chỉ làm được hành động đã phê duyệt |
| Image trust | Registry allowlist + signature/digest/provenance admission | Image sai signer/digest bị chặn |
| Traffic | NetworkPolicy (CNI có enforcement), gateway/host firewall | Allow path hoạt động, deny path bị chặn |
| Runtime isolation | Non-root, seccomp, capabilities, sandbox runtime | Hành vi và kernel restrictions phù hợp |
| Tenant separation | Namespace, quota, dedicated node/cluster nếu cần | Không có quyền vượt namespace hoặc rò dữ liệu |

## 8. Workload identity, secrets và dữ liệu thuộc trách nhiệm ai?

Provider có thể cung cấp **cloud Secret Manager**, managed KMS và workload identity federation, nhưng tổ chức quyết định ai được đọc secret và nơi dữ liệu sẽ xuất hiện.

### Một luồng cấp secret hợp lý

```mermaid
flowchart LR
    P["Pod + ServiceAccount riêng"] --> W["Workload identity federation"]
    W --> IAM["Cloud IAM scoped role"]
    IAM --> SM["Secret Manager / KMS"]
    SM --> P
    P --> APP["Ứng dụng sử dụng bí mật trong bộ nhớ"]
    APP -. "Không log / không ghi ra image" .-> GUARD["Runtime policy"]
```

Trong thực tế, secret có thể được ứng dụng gọi từ API hoặc mount qua CSI/secret integration; chi tiết định danh và token khác nhau theo EKS/GKE/AKS. **Không** dùng một cloud role chung cho mọi Pod, không gắn cloud owner role vào node mà workload có thể lợi dụng, và không sử dụng token ServiceAccount tĩnh vô thời hạn.

Kubernetes Secret thông thường được lưu với giá trị `base64` trong manifest/API: **base64 là encoding, không phải encryption**. Secret có thể được mã hóa ở etcd nếu cấu hình/dịch vụ hỗ trợ, nhưng Pod có quyền vẫn có thể đọc giá trị qua mount/API, và ứng dụng có thể làm lộ secret trong log hoặc file.

| Tài sản | Provider có thể hỗ trợ | Tổ chức phải làm |
| --- | --- | --- |
| KMS keys | API quản khóa, mã hóa block/object/etcd theo dịch vụ | Chọn quyền key usage, key rotation, ownership, backup, revoke |
| Kubernetes Secret | Lưu trữ trong API/etcd với mức encryption theo dịch vụ | Bảo vệ RBAC, namespace, tránh lưu manifest plaintext, rotate |
| PVC/PV | Storage backend, CSI, encryption option | Chọn reclaim/snapshot/backup, ACL, data classification và retention |
| Backup | Managed snapshot/backup tool | Kiểm tra restore, access, cross-region copies, legal hold, xóa theo yêu cầu |
| Logs | Platform logging | Redaction, retention, access, giám sát secret leakage |

**Lưu trữ an toàn không tự đến từ managed cluster.** Khi xóa Pod, PVC có thể còn; khi xóa PVC, PV reclaimPolicy có thể là `Retain` hoặc `Delete`; cloud snapshot/backup có lifecycle riêng. Đội dữ liệu phải có chính sách inventory, retention và sanitization/crypto-erase theo backend, không chỉ dựa vào việc đối tượng Kubernetes biến mất.

## 9. Network isolation và cloud networking: hai lớp phải khớp

Một ứng dụng dùng Kubernetes `Service` hoặc `Ingress` vẫn có thể lộ ra ngoài qua LoadBalancer/NodePort, sai cloud firewall hoặc host networking. Ngược lại, dù cloud security group chặn cổng công khai, Pod trong cluster vẫn có thể đi ngang tới backend nếu không có NetworkPolicy.

| Đường kết nối | Kiểm soát liên quan | Chủ sở hữu cần kiểm tra |
| --- | --- | --- |
| Người dùng Internet → LB/Gateway | Cloud firewall, TLS, WAF/Ingress/Gateway auth | Platform + app/security |
| Gateway Pod → backend Pod | Service routing, CNI NetworkPolicy ingress/egress | Platform CNI + chủ service |
| Pod → database nội bộ | NetworkPolicy, DB auth, cloud subnet/firewall | Chủ ứng dụng + network/data |
| Pod → Internet | Egress gateway, proxy, DNS policy, NAT, cloud firewall | Platform/network + chủ service |
| Pod → metadata/node API | Node IAM, metadata protection, host firewall/CNI controls | Platform + cloud security |
| API client → Kubernetes API server | Private endpoint/authorized network, IdP, RBAC | Platform/cloud IAM |

**NetworkPolicy API chuẩn là L3/L4** và thường có ngữ nghĩa cộng gộp *allow*. Một policy default-deny không thay thế được các allow rule quá rộng khác; chỉ khai báo policy không chứng minh CNI đã thực thi. Node/host-network traffic, NAT và DNS cache có thể có hành vi plugin-specific. Cần kiểm thử thực tế đường **được phép** và **phải bị chặn**, quan sát CNI flow verdict nếu có.

### Chia sẻ trách nhiệm khi “egress policy không hoạt động”

Nếu Pod được cho phép mặc định kết nối tới Internet:

1. Đội ứng dụng phải biết dependency nào cần egress và khai báo nhu cầu.
2. Đội nền tảng kiểm tra CNI hỗ trợ NetworkPolicy, cấu hình default-deny/allowlist và đường NAT.
3. Đội cloud security kiểm tra firewall, egress gateway và IAM cho proxy.
4. Đội bảo mật kiểm tra data exfiltration risk và bằng chứng test.

Không đổ toàn bộ trách nhiệm lên provider: nhà cung cấp cung cấp công cụ có thể không mặc định kích hoạt chính sách theo ý định của doanh nghiệp.

## 10. Lab A — Kiểm kê ranh giới bảo mật chỉ đọc

**Mục đích:** thu thập dấu vết cấu hình từ một cluster mà bạn đã được cấp quyền, nhận ra phần việc mình có thể kiểm chứng và phần nào cần nhờ platform/cloud team. Không thay đổi cluster, không đọc giá trị Secret, không tải kubeconfig thô, không suy đoán “an toàn” khi API trả `Forbidden`.

### 10.1 Điều kiện

- Có `kubectl` và kubeconfig được cấp hợp lệ cho **cluster thử nghiệm hoặc cluster được phép kiểm toán**.
- Biết tên cluster/project/subscription và chế độ quản lý node qua portal/tài liệu hạ tầng; `kubectl` thông thường **không tự tiết lộ đủ thông tin** để khẳng định chế độ nhà cung cấp.
- Không cần quyền `cluster-admin`. Một số lệnh có thể bị chặn bởi RBAC; ghi nhận là **thiếu dữ liệu**.

### 10.2 Kiểm tra context, quyền của chính mình và nhãn bảo mật

```bash
# Xác nhận đúng cluster, không in token/kubeconfig dạng raw.
kubectl config current-context
kubectl auth can-i get pods --namespace default
kubectl auth can-i create clusterrolebindings

# Các lệnh chỉ đọc; nếu Forbidden thì ghi vào báo cáo.
kubectl get namespaces --show-labels
kubectl get nodes -o wide
kubectl get networkpolicies --all-namespaces
```

**Cách diễn giải:**

- `kubectl auth can-i` đánh giá quyền của **identity đang sử dụng**, không chứng minh service account của ứng dụng có quyền tương tự.
- Một kết quả `yes` cho `create clusterrolebindings` là tín hiệu cần kiểm tra vì quyền rất nhạy cảm, **không tự kết luận sai phạm** nếu đó là admin được phê duyệt.
- Namespace có `pod-security.kubernetes.io/enforce=restricted` thường là tín hiệu intent, nhưng cần kiểm thử admission vì có thể có exception hoặc webhook khác.
- `kubectl get networkpolicies` không chứng minh CNI đã thực thi; cần **dataplane tests**.

Không đưa output chứa IP nội bộ, node names, nhãn nhạy cảm hoặc tên namespace có thông tin khách hàng vào nơi công khai. Với môi trường cần compliance, lưu kết quả trong kho bằng chứng được phân quyền.

### 10.3 Kiểm kê ServiceAccount và Pod có cấu hình rủi ro

Nếu được cấp quyền `list pods`:

```bash
kubectl get serviceaccounts --all-namespaces

# Các trường nhạy cảm ở cấp Pod spec, chỉ đọc metadata/cấu hình.
kubectl get pods --all-namespaces -o custom-columns=\
NS:.metadata.namespace,NAME:.metadata.name,SA:.spec.serviceAccountName,\
HOST_NET:.spec.hostNetwork,HOST_PID:.spec.hostPID,HOST_IPC:.spec.hostIPC

# Kiểm tra rolebinding trong namespace được cấp quyền:
kubectl get rolebindings -n default
```

Không chạy `kubectl get secrets -A -o yaml`, `kubectl config view --raw` hoặc dump token vào báo cáo. Khi phát hiện `hostPID`/`hostNetwork` ở Pod hệ thống, cần đối chiếu **exception được duyệt** của CNI/monitoring agents, không mặc định đó là lỗ hổng.

### 10.4 Đánh giá khả năng quan sát

Trả lời bằng bằng chứng thu được hoặc yêu cầu hỗ trợ từ operator:

| Câu hỏi | Nguồn bằng chứng | Nếu chưa xác minh |
| --- | --- | --- |
| API server public hay private? | Thiết lập managed cluster/cloud console; cấu hình endpoint | Ghi `UNKNOWN`, không suy từ `kubectl` kết nối thành công |
| Audit API server đã bật? | Cloud logging config, sink và một audit event có thể truy vấn | Ghi `UNKNOWN`; Kubernetes Events không thay thế |
| Node OS được vá bởi ai? | Cluster mode, node image release, lịch upgrade, hợp đồng | Xác định owner cần xác nhận |
| Kubelet/runtime có tín hiệu bảo mật? | Node agent hoặc managed runtime telemetry | Ghi coverage gap nếu chế độ node hạn chế |
| NetworkPolicy có tác dụng? | Test allow/deny theo đường thật + CNI verdict | Không đánh dấu PASS chỉ vì có YAML |
| PVC/snapshot được xóa theo policy nào? | StorageClass/PV metadata, CSI/cloud backup catalog | Không suy từ Pod/PVC đã xóa |

**Tiêu chí hoàn thành lab A:** có bảng việc “đã xác minh”, “chưa thể xác minh”, owner chịu trách nhiệm và action tiếp theo. Một kết quả `UNKNOWN` trung thực tốt hơn một ô `PASS` không có bằng chứng.

## 11. Lab B — Chứng minh Pod Security Admission chặn host PID

Lab dùng **namespace mới trong cluster thử nghiệm** và kiểm tra `server-side dry-run`, không tạo Pod thật. Không sửa policy namespace production. Mục tiêu là chứng minh rằng một control khách hàng cấu hình có thể được API server **thực sự enforce** dù control plane do provider vận hành.

### 11.1 Tạo namespace an toàn

```bash
kubectl create namespace boundary-lab
kubectl label namespace boundary-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite
kubectl get namespace boundary-lab --show-labels
```

Nếu namespace đã tồn tại, **dừng và xác nhận quyền sở hữu**, không ghi đè label của team khác. Tùy phiên bản Kubernetes, có thể thêm `pod-security.kubernetes.io/enforce-version` để pin phiên bản policy sau khi review; ví dụ không ép một minor version không phù hợp với cluster của người học.

### 11.2 Manifest phải bị từ chối: host PID

Lưu `bad-hostpid.yaml` trong **thư mục lab riêng**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bad-hostpid
spec:
  hostPID: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Chúng ta cố tình giữ các yêu cầu Restricted khác hợp lệ; sai khác cần kiểm tra là `hostPID: true`. Dùng dry-run:

```bash
set -euo pipefail
if kubectl apply --dry-run=server \
     --namespace boundary-lab \
     -f bad-hostpid.yaml > psa-deny-result.txt 2>&1; then
  printf '%s\n' 'FAIL: unsafe Pod was accepted by admission' >&2
  exit 1
elif grep -q 'violates PodSecurity' psa-deny-result.txt && \
     grep -Eq 'host namespaces|hostPID' psa-deny-result.txt; then
  printf '%s\n' 'PASS: admission rejected hostPID as expected'
else
  printf '%s\n' 'INCONCLUSIVE: failure was not clearly a hostPID policy rejection' >&2
  cat psa-deny-result.txt >&2
  exit 1
fi
```

**Kết quả mong đợi:** API server từ chối Pod vì vi phạm Pod Security `restricted` về host namespaces. Nếu lỗi vì mất kết nối API, thiếu RBAC, webhook khác, quota hoặc JSON/YAML không hợp lệ thì **không được** ghi “đã chứng minh Pod Security”.

### 11.3 Manifest phải được chấp nhận bởi cùng admission

Lưu `safe-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-pod
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl apply --dry-run=server \
  --namespace boundary-lab -f safe-pod.yaml
```

**Kết quả mong đợi:** API server trả về resource ở chế độ dry-run nếu policy khác của cluster không cấm. Không có Pod thật nào được tạo, nên chưa kiểm tra image pull, scheduling, filesystem hay runtime sandbox. Nếu Pod hợp lệ cũng bị chặn bởi chính sách image/registry của tổ chức, ghi nguyên nhân riêng và đánh dấu `INCONCLUSIVE` cho phép kiểm thử dương, không tắt chính sách production để làm bài.

### 11.4 Kiểm chứng và dọn lab

- Lưu label `enforce=restricted`, nội dung hai manifest, thời điểm, kết quả dương/âm, phiên bản cluster và loại error.
- Hỏi operator xem PSA có ngoại lệ cho danh tính/namespace nào; một số cấu hình cluster-wide exemptions không thể đọc bằng quyền tenant.
- Không nhầm `warn=restricted` với `enforce=restricted`.

Chỉ khi **namespace là do bạn tạo và không có tài nguyên khác**:

```bash
kubectl delete namespace boundary-lab
```

Nếu làm tiếp lab C, **giữ lại namespace** rồi dọn sau lab C. Đừng xóa namespace đang dùng chung.

## 12. Lab C — Phân quyền ServiceAccount và kiểm chứng phạm vi

Mục tiêu: chứng minh trách nhiệm **khách hàng** đối với Kubernetes RBAC, không phụ thuộc việc control plane được quản lý bởi ai. Lab dùng namespace `boundary-lab` đã tạo ở lab B, một ServiceAccount và Role chỉ đọc Pod.

### 12.1 Cấu hình least-privilege

Lưu `rbac-lab.yaml` theo ví dụ ServiceAccount/Role/RoleBinding ở mục 4, áp dụng chỉ trong namespace lab:

```bash
kubectl apply --namespace boundary-lab -f rbac-lab.yaml
kubectl get serviceaccount report-reader -n boundary-lab
kubectl get role pod-metadata-reader -n boundary-lab
kubectl get rolebinding report-reader-to-pod-metadata -n boundary-lab
```

File `rbac-lab.yaml` là YAML ba đối tượng đã hiển thị ở mục 4; phải lưu **đầy đủ** đúng nội dung. Quyền Role không bao gồm Secret, Deployment mutation hay ClusterRoleBinding, nhưng RBAC Kubernetes có tính **cộng gộp**: các RoleBinding/ClusterRoleBinding khác có thể cấp thêm quyền cho cùng một identity hoặc nhóm.

### 12.2 Kiểm tra quyền lý thuyết với `kubectl auth can-i`

Nếu tài khoản thao tác được phép **impersonate** ServiceAccount trong namespace thử nghiệm, có thể chạy:

```bash
SA="system:serviceaccount:boundary-lab:report-reader"

kubectl auth can-i get pods \
  --namespace boundary-lab --as="$SA"
kubectl auth can-i list pods \
  --namespace boundary-lab --as="$SA"
kubectl auth can-i get secrets \
  --namespace boundary-lab --as="$SA"
kubectl auth can-i create clusterrolebindings \
  --as="$SA"
```

**Kỳ vọng trong cluster lab có RBAC sạch:** hai câu hỏi đầu trả `yes`; hai câu hỏi sau trả `no`. Tuy nhiên:

- Quyền `impersonate` là đặc quyền bảo mật riêng. Nếu API trả `Forbidden: cannot impersonate`, đây là **thiếu quyền để thực hiện lab kiểm chứng**, không phải bằng chứng SA không đọc được Secret.
- Kết quả `can-i` phụ thuộc **tất cả bindings** hiện có; một binding toàn cluster có thể khiến quyền lớn hơn thiết kế của Role lab. Khi đó điều tra và không tự sửa RBAC ngoài namespace.
- `automountServiceAccountToken: false` nghĩa là Pod dùng SA này không tự có token; `can-i --as` hỏi authorizer về danh tính, **không chứng minh Pod đã có credential để gọi API**.
- Không cấp `impersonate` toàn cluster chỉ để hoàn thành lab; nếu thiếu quyền, yêu cầu operator có thẩm quyền kiểm chứng hoặc đánh dấu `INCONCLUSIVE`.

### 12.3 Dọn tài nguyên

Sau khi lưu evidence:

```bash
# Chỉ thao tác với tài nguyên do lab tạo.
kubectl delete -n boundary-lab -f rbac-lab.yaml
# Nếu namespace lab do bạn tạo và không còn tài nguyên người khác:
kubectl delete namespace boundary-lab
```

**Bài học:** provider vận hành API/RBAC mechanism, nhưng **đội triển khai chịu trách nhiệm thiết kế và kiểm chứng binding thực tế**. Một manifest least-privilege không đủ nếu các binding khác làm mở rộng quyền hoặc workload được gắn credential cloud quá rộng.

## 13. Supply chain: nhà cung cấp không duyệt image thay chủ ứng dụng

Một managed cluster có thể pull được image từ registry public hoặc private, nhưng điều đó không chứng minh image đáng tin:

| Kiểm soát | Trách nhiệm của tổ chức | Bằng chứng kiểm chứng |
| --- | --- | --- |
| Base image | Chọn nguồn/phiên bản được duyệt | OCI digest, registry nguồn, thời điểm review |
| Dependency/CVE | Quét, triage và sửa lỗ hổng | Scanner report gắn image digest, policy version |
| SBOM | Sinh/kiểm tra thành phần | SBOM SPDX/CycloneDX gắn subject digest |
| Provenance | Xác minh builder, source revision, workflow | Attestation in-toto/SLSA và signer/trust root |
| Registry | Phân quyền push/pull, quarantine → release | Registry ACL, immutability, promotion audit |
| Image admission | Chặn image ngoài allowlist/sai signer/sai digest | Admission decision dương và âm trong staging |
| Runtime | Least privilege, seccomp, network, secrets | Pod spec + audit/policy + runtime alerts |

Đưa image theo tag `app:latest` vào Deployment nghĩa là tag có thể thay đổi và Pod mới có thể nhận digest khác với bản đã duyệt. Nên dùng image `registry.example.com/release/app@sha256:<approved-digest>` trong triển khai; digest đó phải được xác minh từ registry và evidence thật.

**Phân định:** Cloud registry/managed CI có thể cung cấp scanner/signing/storage, nhưng **chính sách chấp nhận lỗ hổng, danh tính builder tin cậy và quyết định phát hành** thuộc tổ chức. Có SBOM không chứng minh image không có mã độc; chữ ký hợp lệ không chứng minh source code đúng; cần kiểm tra toàn bộ chuỗi.

## 14. Logging, runtime detection và trách nhiệm vận hành sau deploy

Cloud provider có thể thu thập tín hiệu nền tảng, nhưng khách hàng phải quyết định **bật gì, đọc ở đâu, giữ bao lâu và ai phản ứng**:

| Tín hiệu | Có thể đến từ | Câu hỏi kiểm soát |
| --- | --- | --- |
| Kubernetes API audit | Managed control plane logs | Ai tạo/sửa Pod, RoleBinding, Secret, policy? Có lưu vào sink an toàn? |
| Cloud account activity | Cloud audit/activity logs | Ai sửa IAM, security group, endpoint hoặc cluster settings? |
| Container stdout/stderr | Node collector/managed logging | Có log payload/secret không? Retention và redaction? |
| Network flows | CNI, VPC/VNet, egress proxy | Luồng bất thường được cảnh báo, có verdict allow/deny? |
| Runtime signals | Agent/sandbox/managed runtime security | Process bất thường, truy cập socket host, syscall/privilege? |
| Storage/key activity | CSI/cloud audit/KMS logs | Ai attach volume/snapshot, gọi decrypt, thay retention? |

Một hệ thống chỉ gửi `kubectl get events` vào SIEM **không** thay thế audit trail của Kubernetes API. Một Pod có thể chạy bình thường nhưng ServiceAccount đã bị dùng để liệt kê secrets; chỉ cảnh báo CPU hoặc Pod restart sẽ bỏ sót sự kiện.

### Cần thiết kế phản ứng khi không có quyền truy cập node

Trong chế độ provider quản lý node sâu hơn, nhóm ứng dụng có thể không có SSH, không thể gắn eBPF agent tùy ý hoặc đọc kernel logs. Điều này **không đồng nghĩa không cần runtime security**. Phải:

1. Liệt kê nguồn tín hiệu thay thế (managed logs, CNI flows, admission, cloud detection).
2. Ghi các khoảng trống quan sát trong risk register.
3. Thiết kế quy trình mở support case với nhà cung cấp và thời hạn bàn giao forensic evidence.
4. Giới hạn blast radius bằng least privilege, network isolation, protected secrets và policy trước runtime.

## 15. Tình huống sự cố: Pod bị chiếm, quyền cloud bị lạm dụng

Giả sử một Pod xử lý yêu cầu HTTP bị khai thác, có quyền đọc Kubernetes Secret và dùng chung cloud role với nhiều workload. Kẻ tấn công tạo kết nối outbound bất thường và truy cập object storage ngoài nhu cầu ứng dụng.

### Cách phân công xử lý

| Thời điểm / hành động | Chủ thể chính | Phối hợp |
| --- | --- | --- |
| Phát hiện egress bất thường, alert runtime | SOC/platform hoặc đội ứng dụng | Network/cloud logging |
| Xác minh Pod UID, image digest, node, ServiceAccount, RoleBindings | Platform/security | Chủ ứng dụng |
| Khoanh vùng network, tạm dừng rollout, cô lập credential | Platform/incident commander | Chủ ứng dụng, cloud IAM |
| Thu hồi/rotate token, sửa IAM và Kubernetes RBAC quá rộng | Cloud IAM/platform | Chủ dữ liệu và ứng dụng |
| Điều tra control plane/node/managed-service bất thường | Provider với support case nếu thuộc phạm vi họ quản lý | Incident commander cung cấp timestamps và IDs |
| Fix lỗ hổng, rebuild/scan/ký lại image và triển khai an toàn | Đội ứng dụng | Security review, platform |
| Khôi phục dữ liệu/kiểm tra backup, thông báo theo yêu cầu | Data owner/IR/legal | Provider nếu liên quan storage |
| Postmortem và tests chống tái diễn | Chủ service + platform + security | Provider khi có nguyên nhân hạ tầng |

### Runbook theo bước

1. **Ghi nhận bằng chứng**: Pod UID/namespace/node, image digest, ServiceAccount, cloud role, audit timestamps, flow logs, phiên bản cluster, admission decisions. Không paste token/secret nguyên văn vào ticket.
2. **Cô lập có kiểm soát**: dùng CNI/network policy, egress gateway, IAM credential revoke và triển khai workload thay thế tùy phạm vi; tránh xóa bừa log/bằng chứng chưa thu thập.
3. **Xác định ranh giới**: sự cố do app image, Kubernetes RBAC, cloud IAM, CNI/CSI hay managed control plane? Nhiều nguyên nhân có thể cùng tồn tại.
4. **Yêu cầu provider hỗ trợ đúng phần**: đính kèm cloud account/cluster ID được phép, region, thời gian UTC, API request IDs và bằng chứng; không gửi mật khẩu hoặc private key.
5. **Khắc phục**: sửa code, giảm quyền, rotate keys, policy image/Pod/network, kiểm tra bản sao dữ liệu và trạng thái node.
6. **Xác minh phục hồi**: chạy lại positive/negative network tests, RBAC `can-i`, PSA admission test và image signature/provenance gate.
7. **Hậu kiểm**: gắn owner cho mọi lỗ hổng, deadline, ngoại lệ và kế hoạch monitoring; provider ticket không thay postmortem nội bộ.

**Điểm cần nhớ:** Chỉ mở support case để provider “xử lý” không giải quyết được token bị lộ qua code của khách hàng. Ngược lại, chỉ rebuild image không giải quyết được lỗ hổng nằm trong managed control plane nếu provider đang điều tra; phải phối hợp đúng ranh giới.

## 16. Mẫu ma trận bàn giao trách nhiệm RACI

RACI dùng **R** (thực hiện), **A** (chịu trách nhiệm cuối), **C** (tham vấn), **I** (được thông báo). Bảng chỉ là mẫu **nội bộ**, cần điều chỉnh theo hợp đồng managed service và cơ cấu của tổ chức. Provider không thể bị gán “A” nội bộ cho mọi cấu hình customer-managed.

| Công việc | Provider | Platform/SRE | App/Data owner | Security/Compliance |
| --- | --- | --- | --- | --- |
| Vận hành hạ tầng/control plane theo dịch vụ | R (phần được quản lý) | A (quản quan hệ/SLA và kiểm chứng) | I | C |
| Bảo vệ API endpoint và RBAC cluster | C (tính năng) | A/R | C | C |
| Nâng cấp node pool ở chế độ VM thông thường | C/R theo dịch vụ | A/R theo cấu hình | C | I |
| Policy PSA/NetworkPolicy/image admission | C (nền tảng) | A/R | C/R (nhu cầu) | C |
| Khắc phục CVE trong image ứng dụng | I | C | A/R | C |
| Secret lifecycle và cloud IAM cho workload | C (KMS/IAM service) | R (platform integration) | A/R (quyền và nhu cầu) | C |
| Backup/restore dữ liệu ứng dụng | R (backend theo dịch vụ) | C/R (hạ tầng) | A/R | C |
| Điều tra sự cố Pod bị xâm nhập | C/R nếu phần provider bị ảnh hưởng | R | A/R | R/C |
| Audit và kiểm tra tuân thủ | C | R (thu thập kỹ thuật) | R (bằng chứng ứng dụng) | A |

Khi ký RACI thực tế, nên thêm **tên người/nhóm, SLA, escalation path, số support contract, kho lưu evidence, ngày review**. Các ô có `R` chia sẻ phải nêu rõ phần việc không chồng chéo và điểm bàn giao; không dùng “shared” để che thiếu owner.

## 17. Checklist bảo mật cho managed Kubernetes

### Control plane, identity và governance

- [ ] Đã xác nhận nhà cung cấp, chế độ cluster/node và tài liệu shared responsibility đang áp dụng.
- [ ] Có owner đối với cloud account, cluster, node pools, namespace, workloads, secrets, backup và incident response.
- [ ] API endpoint public/private được đánh giá; nguồn truy cập quản trị, IdP/MFA và break-glass đã kiểm soát.
- [ ] Cloud IAM và Kubernetes RBAC được review độc lập; quyền `cluster-admin`, `impersonate`, `secrets get/list` và tạo Pod đặc quyền có giới hạn.
- [ ] Có ServiceAccount riêng theo workload; không mount token tự động nếu không cần; cloud role của workload được giới hạn.
- [ ] Đã bật và thử khả năng truy xuất control-plane API audit, cloud activity log và admission decisions theo dịch vụ.
- [ ] Phiên bản cluster/API được hỗ trợ, lịch nâng cấp và tương thích addon/ứng dụng có owner.

### Node, workload và supply chain

- [ ] Xác định ai vá node OS/runtime/CNI/CSI; có cơ chế thay node và kiểm tra drift theo chế độ quản lý.
- [ ] PSA `enforce=baseline/restricted` hoặc policy tương đương áp dụng ở namespace phù hợp; ngoại lệ có thời hạn và audit.
- [ ] Pod chạy non-root, drop capabilities thừa, seccomp phù hợp, giới hạn `hostNetwork`/`hostPID`/`hostIPC`, privileged và hostPath.
- [ ] Image được scan/SBOM, có provenance/chữ ký khi policy yêu cầu, triển khai bằng digest và admission kiểm chứng được.
- [ ] Registry, CI/CD, workload identities và token build không có quyền chéo quá rộng.
- [ ] Runtime monitoring có coverage rõ; nếu không có quyền host agent, đã có phương án telemetry khác.

### Network, secrets, storage và khả năng phục hồi

- [ ] Có phân đoạn ingress/egress; NetworkPolicy CNI thực sự được kiểm tra bằng **ALLOW và DENY**.
- [ ] Cloud firewall/LB/Service exposure phù hợp; không dùng public NodePort hoặc host networking ngoài nhu cầu đã duyệt.
- [ ] DNS/metadata service, egress gateway, IPv6/NAT và luồng node↔Pod có kiểm chứng theo plugin.
- [ ] Secret ở API/etcd, KMS và PVC/storage được cấu hình mã hóa phù hợp; quyền key usage, rotation và audit đầy đủ.
- [ ] Không log/token hóa secret trong image/ARG/ENV hoặc tracing; có redaction/retention và kiểm tra rò rỉ.
- [ ] PV reclaim policy, CSI snapshots, backups và restore tests có owner và bằng chứng.
- [ ] Có runbook xử lý compromise account, cloud IAM abuse, node CVE và managed-service outage; đường escalation provider được thử.

## 18. Những hiểu lầm thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Đã dùng EKS/GKE/AKS thì provider vá mọi CVE.” | Provider vá phần được quản lý; image, app, node mode/addons còn có trách nhiệm riêng. |
| “Provider quản lý API server nên RBAC mặc định an toàn.” | Provider vận hành cơ chế; khách hàng phải thiết kế và review binding. |
| “Namespace là ranh giới bảo mật giống VM.” | Namespace nhóm tài nguyên/giới hạn logic, không cô lập kernel hoặc cloud IAM tuyệt đối. |
| “Chỉ gán `warn=restricted` là đã chặn Pod đặc quyền.” | `warn` chỉ cảnh báo; cần `enforce` và kiểm thử admission/ngoại lệ. |
| “ServiceAccount có Role đúng là workload chắc chắn chỉ có quyền đó.” | RBAC cộng gộp, cloud identity riêng, pod token mount và bindings khác đều ảnh hưởng. |
| “Kubernetes Secret dùng base64 nên an toàn khi lưu YAML.” | Base64 không mã hóa; cần encryption/access/rotation và không commit plaintext. |
| “NetworkPolicy YAML được apply nghĩa là CNI đang chặn.” | Phải xác minh CNI có enforcement và thử lưu lượng thật. |
| “Pod dùng image có chữ ký nghĩa là không thể bị khai thác.” | Chữ ký gắn nguồn/digest, không tự chứng minh code không có lỗi hoặc runtime an toàn. |
| “GKE Autopilot/Fargate không có node để quan tâm đến bảo mật.” | Provider làm nhiều việc node; khách hàng vẫn chịu trách nhiệm app, IAM, network, dữ liệu và telemetry. |
| “Xóa Pod là xóa dữ liệu khách hàng.” | PVC/PV, snapshots, backups, logs và registry có vòng đời khác nhau. |
| “Ứng dụng lỗi thì cloud provider phải xử lý tất cả.” | Cần phân định ứng dụng, cluster config, CNI/CSI, cloud IAM và hạ tầng dịch vụ. |
| “`kubectl get events` đã đủ cho điều tra RBAC.” | Cần Kubernetes API audit và cloud IAM audit; Events không thay thế. |

## 19. Câu hỏi tự kiểm tra

1. Nhà cung cấp managed Kubernetes thường chịu trách nhiệm phần nào của control plane? Khách hàng còn phải bảo vệ điều gì?
2. Khi chuyển từ node VM thông thường sang chế độ nhà cung cấp quản lý node sâu hơn, những trách nhiệm nào **không** biến mất?
3. Cloud IAM, Kubernetes authentication, Kubernetes RBAC và ServiceAccount khác nhau ra sao?
4. Vì sao một người có quyền `create pods` có thể tạo rủi ro lớn ngay cả khi không được cấp `get secrets` trực tiếp?
5. Vì sao namespace không phải ranh giới tenant đủ mạnh nếu Pod được phép `privileged` hoặc mount socket host?
6. PSA `enforce`, `warn`, `audit` khác nhau như thế nào? Vì sao cần test dương và âm?
7. Vì sao `automountServiceAccountToken: false` giảm rủi ro nhưng có thể làm ứng dụng gọi API bị lỗi?
8. Một Role chỉ cho `get/list pods` đã đủ chứng minh ServiceAccount không thể đọc Secret chưa? Cần kiểm tra gì thêm?
9. Nếu NetworkPolicy không chặn traffic, phần việc của cloud provider, platform và chủ ứng dụng khác nhau thế nào?
10. Vì sao Kubernetes Secret mã hóa tại etcd chưa có nghĩa PVC hoặc logs cũng được mã hóa?
11. Các log nào cần thiết để điều tra một `ClusterRoleBinding` mới được tạo trái phép?
12. Khi một container image tồn tại CVE, ai là chủ sở hữu khắc phục trong mô hình managed?
13. Trong lab PSA, lỗi `Forbidden` do RBAC có thể được đánh dấu PASS cho kiểm tra hostPID không? Vì sao?
14. Khi có compromise cloud workload identity từ Pod, bạn sẽ phân định việc nào xử lý nội bộ và khi nào cần support provider?
15. Bạn sẽ ghi thêm những trường gì vào ma trận RACI để không có trách nhiệm “shared” vô chủ?

## Tài liệu tham khảo và phạm vi áp dụng

- [Kubernetes — Security overview](https://kubernetes.io/docs/concepts/security/overview/): các lớp bảo mật Kubernetes và ranh giới cluster/workload.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role, ClusterRole và cơ chế phân quyền cộng gộp.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): danh tính workload và token handling.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): `Baseline`, `Restricted` và các yêu cầu Pod.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): `enforce`, `warn`, `audit` và cấu hình namespace.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): policy L3/L4, giới hạn và enforcement.
- [Kubernetes — Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): cách bảo vệ Secrets.
- [Amazon EKS — Security](https://docs.aws.amazon.com/eks/latest/userguide/security.html): các tính năng và hướng dẫn bảo mật EKS.
- [Google Cloud — GKE shared responsibility](https://cloud.google.com/kubernetes-engine/docs/concepts/shared-responsibility): ranh giới trách nhiệm của GKE theo chế độ.
- [Microsoft Learn — AKS security concepts](https://learn.microsoft.com/en-us/azure/aks/concepts-security): khái niệm bảo mật và tích hợp AKS.

Các ví dụ mô tả **nguyên tắc kỹ thuật và quy trình kiểm tra**, không thay cho hợp đồng SLA/điều khoản bảo mật, tính năng hiện hành của từng dịch vụ hoặc quy định của doanh nghiệp. Trước khi thiết kế production, phải đối chiếu **phiên bản cluster, chế độ node, region, IAM/CNI/CSI, chính sách và tài liệu chính thức hiện hành**. Các lệnh lab được cung cấp để chạy trong môi trường được cấp quyền; chúng chưa được thực thi trên một cluster cụ thể.

**Ghi nhớ:** Managed Kubernetes giúp giảm phần việc vận hành hạ tầng, **không biến mất trách nhiệm bảo mật của khách hàng**. Nhà cung cấp quản lý những phần dịch vụ họ cam kết; đội nền tảng quản cluster settings, identity, network, node mode, audit và admission; đội ứng dụng quản image, Pod, ServiceAccount, dữ liệu và secret. Thiết kế ma trận trách nhiệm có owner, kiểm thử các control bằng bằng chứng thực và chuẩn bị runbook phối hợp trước sự cố — đó là cách biến “shared responsibility” thành an toàn có thể kiểm chứng.
