# Kết hợp RBAC, NetworkPolicy và kiểm soát lưu trữ cho nhiều nhóm

## 1. Bài toán: hai nhóm cùng một cluster nhưng không dùng chung mọi quyền

Một tổ chức có hai nhóm phát triển:

- **Nhóm A – orders:** vận hành API xử lý đơn hàng, cần đọc Pod/Deployment và truy cập một số dịch vụ dùng chung được phê duyệt.
- **Nhóm B – billing:** vận hành API thanh toán, có dữ liệu nhạy cảm và PVC riêng. Nhóm A không được đọc Kubernetes Secret của B, không được sửa workload của B và không được tự kết nối đến HTTP backend riêng của B.

Cả hai sử dụng **cùng một Kubernetes cluster** để giảm chi phí. Khi đó, chỉ tạo hai namespace có tên khác nhau **chưa đủ**. Một ServiceAccount A có thể được cấp ClusterRoleBinding quá rộng; một Pod A có thể kết nối Pod B nếu CNI cho phép; một PVC B vẫn có rủi ro bị dùng sai StorageClass, phát sinh chi phí không kiểm soát hoặc lưu dữ liệu sau khi workload bị xóa.

Muốn vận hành an toàn, cần phối hợp tối thiểu ba trục:

1. **RBAC và danh tính:** nhóm nào được thực hiện Kubernetes API verb nào trên object nào, trong namespace nào?
2. **NetworkPolicy:** Pod của nhóm nào được mở kết nối tới Pod/service nào, trên cổng và hướng lưu lượng nào?
3. **Kiểm soát lưu trữ:** nhóm được yêu cầu bao nhiêu PVC/dung lượng, sử dụng StorageClass nào, ai được truy cập dữ liệu và dữ liệu tồn tại tới khi nào?

Chúng phải được hỗ trợ bằng **Namespace ownership**, ResourceQuota/LimitRange, Pod Security Admission, Secrets management, encryption, audit và quy trình thay đổi. Đây là chủ đề **“Kết hợp RBAC, NetworkPolicy và kiểm soát lưu trữ cho nhiều nhóm”** thuộc chương **Cách ly và hạn mức** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mô-đun hướng tới việc hiểu Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Xây dựng mô hình multi-team tenancy theo Namespace, ServiceAccount, group và quyền của platform team.
- Chọn Role/RoleBinding hẹp để nhóm A không tác động tài nguyên B; hiểu ngoại lệ khi dùng ClusterRoleBinding, group binding hoặc quyền tạo Pod.
- Thiết kế NetworkPolicy **ingress và egress** từ danh sách kết nối hợp lệ, kiểm chứng CNI enforcement và phân biệt policy label với danh tính được xác thực.
- Áp ResourceQuota theo CPU/memory/Pods/PVC/storage requests; dùng LimitRange và StorageClass khi cần.
- Giải thích vì sao **PVC storage request quota không phải giới hạn số byte thật được ghi** và vì sao PV/PVC/StorageClass có những vòng đời khác nhau.
- Nhận diện nguy cơ cross-namespace access, chọn ServiceAccount của workload, mount Secret, quyền trên PV/VolumeSnapshot và tình huống tenant có quyền rộng.
- Thực hành lab hai namespace: API **200/403**, HTTP **allow/deny** và PVC **dry-run allowed/denied**, không cấp phát volume thực.
- Thiết kế rollout, audit, capacity planning và cleanup an toàn trên shared cluster.

## 2. Bản đồ ranh giới: Namespace không phải một tường bảo mật tuyệt đối

### 2.1. Mô hình phối hợp

```mermaid
flowchart TB
    O["Platform team: policy, CNI, CSI, identity, audit"] --> A["Namespace team-a"]
    O --> B["Namespace team-b"]
    SA["SA team-a/api-observer"] --> RB["RoleBinding team-a"]
    RB --> RA["get/list/watch Pods team-a"]
    SA -.->|"không cấp quyền"| SB["Secrets / Pods / PVCs team-b API"]
    PA["Pod team-a"] -->|"TCP thử truy cập"| PB["Private web team-b"]
    NP["NetworkPolicy team-b"] -->|"chỉ allow nguồn đã chọn"| PB
    QA["ResourceQuota team-a"] --> PVC_A["PVC requests/storage quota A"]
    QB["ResourceQuota team-b"] --> PVC_B["PVC requests/storage quota B"]
    PVC_A --> CSI["StorageClass/CSI/PV: hạ tầng dùng chung"]
    PVC_B --> CSI
```

Sơ đồ tóm tắt **ba lớp quyết định độc lập**. Quyền API từ RBAC không quyết định kết nối HTTP; NetworkPolicy không kiểm tra permission đọc Secret object; quota không đảm bảo file trong PVC được mã hóa hay không thể truy cập bằng credential bị lộ.

### 2.2. Bảng “ai bảo vệ cái gì?”

| Cơ chế | Phạm vi/đối tượng | Có thể giúp ngăn | Không tự ngăn |
| --- | --- | --- | --- |
| **Namespace** | Phạm vi resource namespaced | Tổ chức ownership, RBAC, quota, policy | Lỗ hổng kernel/node, cluster-scoped permissions, traffic mặc định |
| **RBAC** | Kubernetes API theo subject/verb/resource/scope | A `list secrets` của B, A `patch deployments` B nếu không có quyền | HTTP Pod A → B, filesystem read của Secret đã mount |
| **NetworkPolicy** | Kết nối Pod ingress/egress được CNI thực thi | Những luồng L3/L4 ngoài allow-list | TLS/mTLS, auth của ứng dụng, Kubernetes API RBAC |
| **ResourceQuota** | Tổng requested resources/counts trong một namespace | Tạo quá nhiều Pods/PVC, xin requests.storage vượt hạn mức | Bytes thực tế trên filesystem, dữ liệu rò rỉ |
| **LimitRange** | Giới hạn/default theo object/container/PVC | Pod/PVC không có requests phù hợp hoặc vượt min/max | Tổng chi phí namespace, quyền đọc dữ liệu |
| **StorageClass/CSI/PV/PVC** | Cấp phát và mount volume | Định nghĩa driver, binding, resize, policies của storage | Tenant chỉ được chọn class phù hợp nếu không có admission bổ sung |
| **Pod Security Admission** | Pod spec ở admission | Nhiều cấu hình host access/privileged không phù hợp | RBAC, NetworkPolicy, mã hóa PVC |
| **Encryption, backup, KMS** | Vòng đời dữ liệu | Rủi ro lộ dữ liệu khi mất disk/snapshot hoặc backup | API user có quyền hợp lệ nhưng lạm dụng |

Namespace là ranh giới quản trị hữu ích nhưng **không phải isolation tương đương một cluster riêng** đối với mọi threat model. Các nhóm vẫn chia sẻ control plane, cluster-scoped resources, node, CNI/CSI, DNS và capacity. Với khách hàng/tenant không tin cậy lẫn nhau ở mức cao, có thể cần dedicated node pool, sandbox/user namespace được hỗ trợ hoặc **cluster tách biệt**.

### 2.3. Ranh giới giữa API, data plane và data at rest

Ví dụ một service A không có RBAC `get pods` ở B nhưng lại truy cập được `http://private-web.team-b.svc`:

- **RBAC vẫn có thể hoạt động đúng**: nó kiểm soát Kubernetes API, không chặn HTTP trực tiếp.
- **NetworkPolicy có thể chưa được cấu hình/thực thi**: Kubernetes Pod networking thường cho phép liên lạc theo khả năng dataplane nếu không bị policy chặn.
- **Ứng dụng B vẫn cần auth**: một allow rule TCP không xác thực người dùng/app ở tầng HTTP.

Ví dụ ngược lại: NetworkPolicy chặn A → B nhưng developer A có quyền `list secrets` B qua ClusterRoleBinding. Điều này vẫn có thể làm lộ credential qua **Kubernetes API**, nếu API route/egress được cho phép. **Không thể thay một trong ba lớp bằng lớp khác**.

## 3. Thiết kế ownership và threat model cho nhiều nhóm

### 3.1. Chia người dùng, workload và quản trị viên nền tảng

Phân biệt ba loại chủ thể:

1. **Người dùng/nhóm qua SSO/OIDC:** ví dụ group `team-a-developers`, `team-b-developers`. Kubernetes không có một API object `User` tiêu chuẩn tương tự ServiceAccount; group/username do authenticator cung cấp.
2. **Workload identities:** ServiceAccount `team-a-lab/api-observer`, `team-b-lab/web`. Mỗi workload chỉ cần quyền API nếu nó thực sự gọi API; Pod không cần API nên đặt `automountServiceAccountToken: false`.
3. **Platform controllers/operators:** có thể có quyền cluster-scoped cho CNI/CSI, namespace provisioning, quota policy và backup. Quyền này phải được review riêng, không cấp mặc định cho developer namespace.

Khi cấp quyền cho một group, phải xác minh **tên group chính xác mà kube-apiserver nhận**; tên trong GitOps hay kubeconfig chỉ là mô tả nếu không khớp identity thực.

### 3.2. Phân cấp vai trò gợi ý

| Chủ thể | Quyền mong muốn | Không nên cấp mặc định |
| --- | --- | --- |
| Developer A | Đọc Pod/Deployment và triển khai trong namespace A theo change process | `secrets` B, `pods/exec` B, ClusterRoleBinding |
| Workload A observer | `get/list/watch pods` trong A | List Secret, tạo/sửa workload, đổi RBAC, quyền cluster-wide |
| Developer B | Quản lý workloads B trong giới hạn được duyệt | Sửa NetworkPolicy/Namespace labels nếu không có quyền governance |
| Workload B web | Không cần Kubernetes API | ServiceAccount token mount và RBAC read secrets |
| Platform admin | Quản trị namespace, CNI/CSI, quota, RBAC tổ chức | Tài khoản/token dùng chung không kiểm soát, thao tác không audit |
| Security auditor | Đọc metadata/audit cần thiết theo scope | Truy cập trực tiếp toàn bộ Secret data chỉ để kiểm kê |

**Cảnh giác với quyền `create/patch pods` và `update deployments`:** người dùng có thể tạo process dùng ServiceAccount, mount Secret có sẵn trong cùng namespace hoặc đưa code của họ vào workload. Do đó, chỉ hạn chế `get secrets` không đủ để bảo vệ thông tin bí mật trước người có toàn quyền tạo workload trong namespace. Nếu nhóm không đáng tin nhau, **không chia sẻ namespace** rồi cố cách ly chỉ bằng RoleBinding.

### 3.3. Quyền thay labels là quyền ảnh hưởng chính sách

NetworkPolicy chọn Pods và namespaces bằng labels. Một nhóm có quyền tạo/sửa Pod có thể gắn nhãn `access: approved` để được tính là nguồn cho phép nếu không có admission governance. Tương tự, quyền cập nhật Namespace labels có thể ảnh hưởng Pod Security Admission hoặc `namespaceSelector`.

Vì vậy cần:

- Hạn chế ai có quyền tạo/sửa Pod, Deployment, Namespace và các labels được policy tin cậy.
- Dùng admission policies để kiểm soát nhãn reserved, `serviceAccountName` và StorageClass khi phù hợp.
- Sử dụng TLS/mTLS và application authorization khi cần chứng thực **danh tính peer** mạnh hơn Pod labels.
- Bảo vệ quyền tạo RoleBinding và verb `bind`/`escalate`, không cho tự tạo đường nâng quyền.

### 3.4. Checklist threat model ngắn

Trước khi onboard nhóm mới, trả lời:

```text
Team/namespace owner:
Data classification:
Pods & ServiceAccounts:
Required Kubernetes API verbs:
Required inbound callers and ports:
Required outbound destinations:
Storage classes and PVC sizes:
Secret source / rotation / backup:
Quota limits and growth forecast:
Isolation threats (peer tenants / compromised Pod / insiders):
Exception owner and expiration:
Audit + rollback responsibilities:
```

Không nên chọn quota, storage class hay allow-list mạng chỉ theo “mẫu chung” mà không biết traffic hợp lệ, RPO/RTO, lưu lượng backup và cách dữ liệu được lưu.

## 4. RBAC theo nhóm: cấp đúng verbs và namespace

### 4.1. Role và RoleBinding trong namespace A

Ví dụ ServiceAccount A chỉ được quan sát Pod của A:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-observer
  namespace: team-a-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: team-a-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: team-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

Vai trò này **không cho `list pods` trong B, không cho `get/list secrets` và không cho `get/list persistentvolumeclaims`**. ServiceAccount đặt automount false theo mặc định; **Pod probe trong lab sẽ bật true có chủ đích** để kiểm tra API. Các Pod A khác không cần API sẽ không tự mount token.

Khi token hợp lệ được kube-apiserver xác thực, danh tính workload này thường có username `system:serviceaccount:team-a-lab:api-observer`. `subjects` trong RoleBinding tham chiếu ServiceAccount bằng **kind, name và namespace**, không dựa vào tên Pod hoặc tên của nhóm phát triển. Group membership như `system:serviceaccounts:team-a-lab` có thể nhận quyền từ bindings khác, nên phải kiểm tra cả các binding theo group nếu kết quả API rộng hơn mong đợi.

### 4.2. Phân biệt Role/ClusterRole và binding scope

| Object | Scope object | Vai trò |
| --- | --- | --- |
| `Role` | Namespaced | Định nghĩa rules cho resource trong namespace |
| `RoleBinding` | Namespaced | Cấp Role hoặc ClusterRole cho subject **trong namespace của binding** đối với resource namespaced |
| `ClusterRole` | Cluster-scoped | Định nghĩa rules tái sử dụng hoặc quyền trên resource cluster-scoped |
| `ClusterRoleBinding` | Cluster-scoped | Cấp rules của ClusterRole trong phạm vi cluster thích hợp |

Một **RoleBinding trong B** có thể tham chiếu ClusterRole và subject là ServiceAccount ở A để cấp một ngoại lệ đọc Pod của B cho workload A. Đó là **một thay đổi chủ ý** cần audit. Nếu không có ngoại lệ này, quyền trong A không tự lan sang B.

Tránh ClusterRoleBinding trỏ một role đọc Secret hoặc wildcard rồi bind `system:authenticated` hay `system:serviceaccounts`; nó có thể làm hàng loạt workloads/tenants nhận quyền rộng.

### 4.3. `pods` khác `pods/log`, `pods/exec` và `secrets`

| Nhu cầu | RBAC resource/verb thường cần | Mức nhạy cảm |
| --- | --- | --- |
| Liệt kê Pod | Core `pods` – `list` | Metadata/topology |
| Xem một Pod | Core `pods` – `get` | Pod spec/status |
| Xem logs | Core `pods/log` – `get` | Logs có thể chứa credential |
| Exec vào container | Core `pods/exec` – thường `create` | Thực thi code trong workload |
| Đọc Secret | Core `secrets` – `get/list` | Có thể lộ credentials |
| Xem PVC | Core `persistentvolumeclaims` – `get/list` | Storage metadata/snapshot links |
| Sửa Deployment | `apps/deployments` – `patch/update` | Thay code/volumes/serviceAccount |
| Tạo RoleBinding | RBAC resource `rolebindings` và privilege escalation checks | Có thể tăng quyền nếu kiểm soát kém |

HTTP GET collection Pods tương ứng `list` trong RBAC, không phải `get`; subresources có permissions riêng. **Không dùng wildcard `resources: ["*"]` hoặc `verbs: ["*"]` để chữa một lỗi 403 cụ thể**.

### 4.4. RBAC là allow-only và quyền cộng dồn

Một subject có thể nhận quyền qua RoleBinding A, ClusterRoleBinding C và group membership cùng lúc. **RBAC tiêu chuẩn không có deny rule ưu tiên ghi đè allow**; thêm một Role hẹp không thu hồi quyền rộng đã có.

Muốn biết quyền hiệu dụng cần rà **tất cả RoleBindings và ClusterRoleBindings** khớp subject/group, hoặc kiểm tra bằng credential thực của workload. `kubectl auth can-i` mặc định kiểm tra **danh tính kubeconfig hiện tại**, không tự kiểm tra ServiceAccount của Pod. Dùng `--as` chỉ khi được cấp quyền impersonate; không tự cấp impersonate để debug.

### 4.5. API authorization không giới hạn data-plane

Nếu ServiceAccount A bị từ chối `list pods` B nhưng Pod A vẫn gọi được HTTP tới Pod B, điều đó **không mâu thuẫn**: API RBAC và NetworkPolicy bảo vệ hai đường khác nhau.

Tương tự, Pod B mount Secret rồi đọc file được mặc dù ServiceAccount B không có `get secrets` qua API. Đọc mounted file là quyền Linux filesystem, không hỏi Kubernetes RBAC ở mỗi lần `open()`. Cần phối hợp Secret mounts, admission và quyền tạo workload.

## 5. NetworkPolicy giữa các nhóm: ingress, egress và selectors

### 5.1. Mặc định Pod networking không phải tenant firewall

Trong mô hình Kubernetes phổ biến, Pod có thể gửi packet tới Pod/Service khác nếu mạng cho phép. **NetworkPolicy** định nghĩa những luồng được phép với Pods đã được chọn. Khi NetworkPolicy được khai báo:

- Object tồn tại trong Kubernetes API **không có nghĩa CNI đã enforce**.
- Policies cho ingress và egress được xét **độc lập**.
- Các allow rules từ nhiều NetworkPolicy được **hợp nhất**, không có deny rule ưu tiên kiểu firewall ACL.
- Peer selectors chọn **Pods/namespaces theo labels**, không phải người dùng HTTP hoặc ServiceAccount RBAC.
- Thực thi packets trên hostNetwork, node traffic, Service NAT, eBPF/ipBlock có khác biệt theo CNI.

### 5.2. Default-deny ingress tại namespace B

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: team-b-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```

`podSelector: {}` chọn **mọi Pod trong namespace B**. Khi được CNI hỗ trợ, các Pod này bị **ingress-isolated**: traffic ingress phải có rule allow phù hợp. **Chính sách trên không tự cô lập egress**, nên Pod B vẫn có thể phát sinh outbound traffic nếu không có policy egress hoặc kiểm soát mạng khác.

### 5.3. Mở đúng luồng từ Pod nội bộ được phê duyệt

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-approved-b-to-web
  namespace: team-b-lab
spec:
  podSelector:
    matchLabels:
      app: private-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: b-approved
      ports:
        - protocol: TCP
          port: 8080
```

Ở đây:

- Đích là Pod `app: private-web` **trong B** trên TCP 8080.
- Nguồn phải là Pod `access: b-approved` **cùng namespace B** với policy vì peer chỉ có `podSelector`.
- Pod nhóm A không nằm trong allow rule này, dù có label trùng `access: b-approved`.
- Service B có thể publish `port: 80` và chuyển tới targetPort 8080; NetworkPolicy rule ở đây viết theo **port của Pod đích**.
- Nếu đã có một NetworkPolicy khác cho phép A → B, rules được cộng dồn và A có thể vẫn kết nối. Cần kiểm tra **toàn bộ policies chọn Pod B**.

### 5.4. NamespaceSelector và PodSelector: AND/OR rất dễ sai

Ví dụ cho phép Pod `app: reporting` trong namespace có nhãn `tenant: analytics`:

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            tenant: analytics
        podSelector:
          matchLabels:
            app: reporting
    ports:
      - protocol: TCP
        port: 8080
```

Đây là **một peer duy nhất** với `namespaceSelector` **AND** `podSelector`. Nếu viết thành **hai phần tử** của `from`, chúng được nối **OR**, có thể cho:

- mọi Pod ở namespace analytics; **hoặc**
- Pod mang label reporting trong namespace của policy.

Lỗi indentation/list này có thể vô tình mở rộng truy cập chéo nhóm. Kiểm tra YAML và sử dụng traffic tests, không dựa vào phỏng đoán từ tên label.

### 5.5. Egress phải được thiết kế riêng

Một egress default-deny:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-egress
  namespace: team-a-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
```

**Đây là mẫu cảnh báo, không áp dụng trong lab bên dưới.** Khi bật, có thể chặn DNS, Kubernetes API, database, object storage, telemetry, NTP hoặc outbound HTTP cần thiết. Muốn kiểm soát egress nhóm A thực sự phải inventory dependencies, cho phép đúng DNS topology (CoreDNS hay NodeLocal DNSCache), API endpoint/port và service cần thiết rồi mới enforce.

Không coi `0.0.0.0/0` là allow-list egress hạn chế rò rỉ dữ liệu. Kubernetes NetworkPolicy tiêu chuẩn không cung cấp policy theo hostname/FQDN hoặc xác thực JWT; với nhu cầu domain/L7/mTLS phải chọn cơ chế CNI, gateway, proxy hoặc ứng dụng phù hợp.

### 5.6. NetworkPolicy không thay TLS hoặc quản trị labels

Pod B được cho phép TCP/8080 vẫn phải xác thực người dùng/peer ở **application layer** khi cần. Labels là **metadata có thể bị người có quyền tạo/sửa Pod thay đổi**; cần RBAC, admission label policies, mTLS/workload identity để giảm giả mạo trong threat model nhiều tenant.

Một policy CNI còn có thể không kiểm soát một số đường host/node traffic như dự kiến. **Test từ Pod thực**, không chỉ `kubectl port-forward` từ máy quản trị (port-forward đi qua API server/kubelet và không nhất thiết đại diện luồng Pod-to-Pod).

## 6. Lưu trữ cho nhiều nhóm: PVC, PV, StorageClass và quyền truy cập dữ liệu

### 6.1. Ba resource có vòng đời khác nhau

```mermaid
flowchart LR
    P["Pod namespace B"] -->|"claimName trong cùng namespace"| C["PVC namespace B"]
    C -->|"binding/provisioning"| V["PV cluster-scoped"]
    SC["StorageClass cluster-scoped"] -->|"provisioner/parameters"| V
    V --> CSI["CSI driver / backend disk"]
    C --> Q["ResourceQuota của namespace B"]
    V --> RET["Reclaim policy: Delete / Retain"]
```

| Resource | Scope | Chức năng |
| --- | --- | --- |
| **PersistentVolumeClaim (PVC)** | Namespaced | Yêu cầu dung lượng, access mode, StorageClass và volume mode; Pod dùng claim trong cùng namespace |
| **PersistentVolume (PV)** | Cluster-scoped | Đại diện volume đã cấp phát/bind với backend storage; có reclaim policy |
| **StorageClass** | Cluster-scoped | Mô tả provisioner/parameters, reclaimPolicy, volumeBindingMode, allowVolumeExpansion |
| **CSIDriver/CSINode** | Cluster-scoped | Tích hợp storage driver và tính năng volume/node |
| **VolumeSnapshot/VolumeSnapshotClass** | Tùy API snapshot CRDs và scope | Snapshot có thể chứa bản sao dữ liệu cần bảo vệ/retention |

**Pod trong namespace A không thể trực tiếp tham chiếu PVC tên B bằng `claimName` như một field cross-namespace trong Pod spec tiêu chuẩn**. Nhưng **PV là tài nguyên cluster-scoped** và backend có thể được cấu hình/chia sẻ sai; việc tách namespace/PVC không tự bảo đảm cô lập dữ liệu ở tầng storage driver, access controls hoặc snapshots.

### 6.2. StorageClass không phải một quyền RBAC riêng trong PVC

Ví dụ:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: records
  namespace: team-b-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-csi-class
  resources:
    requests:
      storage: 64Mi
```

Manifest là **minh họa**; `approved-csi-class` chỉ là tên giả. Đối với môi trường thực, chỉ chọn StorageClass đã được platform team duyệt. RBAC với verb `create persistentvolumeclaims` **không mặc định lọc giá trị `spec.storageClassName`**. Muốn nhóm B chỉ được chọn nhóm class hạn chế, có thể cần ValidatingAdmissionPolicy/CEL, webhook/policy engine hoặc cơ chế provisioning của nền tảng.

**Không dùng StorageClass không kiểm soát** có performance/cost/reclaim behavior ngoài ngân sách. StorageClass có thể quy định `volumeBindingMode: WaitForFirstConsumer`, khiến PVC chưa Bound cho tới khi có Pod sử dụng để giải quyết topology; đó không tự là lỗi admission.

### 6.3. Access modes không thay thế quyền filesystem hoặc encryption

Các access modes như `ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany` và `ReadWriteOncePod` (khi CSI hỗ trợ) ràng buộc cách **mount/attach** volume theo semantics driver/Kubernetes. Không nên hiểu `ReadWriteOnce` là “chỉ một process” hoặc “chỉ một user được đọc dữ liệu”.

Ví dụ RWO thường cho phép nhiều Pod trên **cùng node** dùng một volume theo các điều kiện phù hợp; RWX có thể dùng nhiều node. `ReadWriteOncePod` nghiêm ngặt hơn với Pod ownership khi được CSI hỗ trợ. Vẫn cần Linux UID/GID, `fsGroup`, ACL, SELinux/AppArmor, encryption và logic ứng dụng để bảo vệ dữ liệu.

### 6.4. PVC và Secret là hai dạng dữ liệu cần bảo vệ khác nhau

| Dữ liệu | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| Kubernetes Secret trong etcd | Credential bị đọc qua API/log/backup | RBAC, encryption at rest cho API resources, KMS/rotation, mount tối thiểu |
| PVC/database files | Dữ liệu tồn tại sau Pod restart/delete | CSI/backend encryption, storage IAM, filesystem permissions, snapshots, retention |
| VolumeSnapshot/backup | Bản sao dữ liệu ngoài PVC gốc | Snapshot RBAC, object-store IAM/KMS, retention, audit |
| `emptyDir`, cache, heap/core dump | Dữ liệu tạm có thể chứa secrets/PII | Limits, permissions, non-root, cleanup và log discipline |
| Application logs/metrics | Credential/token vô tình được in | Redaction, access control, retention và egress controls |

**Bật mã hóa Secret trong etcd không mã hóa tự động tất cả PV/volume backend.** Ngược lại, disk encryption không thay RBAC quyền đọc Secret API.

## 7. ResourceQuota và LimitRange: không nhầm “dung lượng xin cấp” với “sử dụng thật”

### 7.1. ResourceQuota áp tổng hạn mức namespace

`ResourceQuota` là object namespaced, được admission/controller liên quan dùng để kiểm soát số lượng hoặc requested resource totals. Ví dụ cho một namespace lab:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-b-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "250m"
    limits.cpu: "600m"
    requests.memory: 256Mi
    limits.memory: 512Mi
    persistentvolumeclaims: "1"
    requests.storage: 128Mi
```

Ý nghĩa:

- `pods: "4"`: hạn chế số Pod được tính vào quota theo rules/phase tương ứng.
- `requests.cpu`/`requests.memory`: tổng requests của những Pods/containers thuộc scope quota.
- `limits.cpu`/`limits.memory`: tổng limits được khai báo theo scope.
- `persistentvolumeclaims: "1"`: số PVC object được phép theo quota.
- `requests.storage: 128Mi`: tổng dung lượng **được PVC yêu cầu**, không phải lượng bytes đã thật sự ghi vào disk.

Khi namespace có quota theo `requests.cpu`/`limits.memory`, resource creation có thể bị admission từ chối nếu containers thiếu requests/limits bắt buộc cho việc tính quota, tùy cấu hình và LimitRange defaults. **ResourceQuota không cấp tài nguyên/node capacity**; scheduler vẫn phải tìm node đủ chỗ sau khi API object được chấp thuận.

### 7.2. PVC quota không thay filesystem quota

Một PVC yêu cầu `64Mi` có thể được storage backend cấp volume có kích thước/semantics khác theo driver, filesystem overhead và policy. Quota `requests.storage: 128Mi` tính **requested capacity đã khai báo**, không liên tục đọc filesystem usage để chặn mỗi lần ứng dụng ghi thêm 1 byte.

Nếu ứng dụng lấp đầy filesystem, nó có thể gặp `ENOSPC`; nếu backend thin provisioning hoặc snapshots không được quản lý, chi phí thật có thể khác requested PVC quota. Cần metric PVC usage, storage backend quotas, billing, alerts và retention riêng.

### 7.3. LimitRange áp giới hạn/default theo object

`LimitRange` có thể đặt CPU/memory default requests/limits cho container hoặc min/max cho PVC trong một namespace. Ví dụ **mẫu ý tưởng** hạn chế PVC được tạo:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pvc-size-policy
  namespace: team-b-lab
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: 16Mi
      max:
        storage: 128Mi
```

Đây là một policy bổ sung: một PVC 256Mi có thể bị LimitRange từ chối dù ResourceQuota chưa cạn, trong khi ResourceQuota có thể từ chối PVC 64Mi **nếu tổng namespace vượt quota**. Để bài lab ở phần sau **phân biệt lỗi quota**, chúng ta **không áp LimitRange PVC này**; hãy dùng nó khi đã thiết kế được min/max và xét các PVC khác.

### 7.4. ResourceQuota không phải fairness/scheduling isolation

CPU/memory quotas kiểm soát tổng **requests/limits khai báo**, nhưng không đảm bảo:

- Nhóm A có riêng node CPU ngay cả khi B quá tải.
- Workload đã được admission thì scheduler luôn tìm đủ tài nguyên.
- Latency/IOPS của PVC không bị workload khác ảnh hưởng trên shared backend.
- Pod không vượt bandwidth mạng hoặc cạn ephemeral-storage; đó là các cơ chế limit/monitoring khác.

Kết hợp requests/limits, scheduling placement, PriorityClass, quotas, node pools, storage QoS/IOPS caps và capacity monitoring theo nhu cầu. **Không tăng quota mà bỏ qua capacity thực**.

### 7.5. Quota storage theo StorageClass

Kubernetes hỗ trợ một số dạng quota theo StorageClass, với resource keys như:

```text
<storageclass-name>.storageclass.storage.k8s.io/requests.storage
<storageclass-name>.storageclass.storage.k8s.io/persistentvolumeclaims
```

Các tên resource phải được điền theo StorageClass **đang tồn tại** và cú pháp phiên bản thực tế. Đây là **mẫu tên**, không phải manifest apply. Chúng có thể giúp giới hạn dung lượng/số PVC theo class, nhưng chưa phải bộ lọc admission ngăn tenant chọn class “khác” nếu loại class đó không có quota/policy phù hợp. Muốn allow-list classes, hãy thiết kế admission policy rõ ràng và review với platform.

### 7.6. Những giới hạn ít được chú ý

- PVC resize có thể làm `requests.storage` tăng và chạm quota; support expansion phụ thuộc StorageClass/driver/filesystem.
- Quota consumption có thể thay đổi theo vòng đời Pod/PVC; status `used` và admission có độ trễ quan sát, nên cần đọc Events để chẩn đoán.
- Quota `pods` không đồng nghĩa quota `deployments` hoặc `jobs`; còn các object count quotas khác nếu tổ chức cần.
- Storage snapshots/backups và backend disk clones có vòng đời/chi phí riêng, không tự nằm trong một hạn mức PVC đã xin.
- PVC `Pending` vẫn có thể được tính quota object/request; Pending không có nghĩa “không sử dụng hạn mức”.

## 8. Phối hợp ba lớp trong một hành trình request

### 8.1. Một tenant tạo workload dùng PVC

```mermaid
flowchart TD
    T["Team B gửi CREATE PVC/Pod"] --> AUTH["API: AuthN + RBAC"]
    AUTH -->|"Không có create PVC/Pod"| RB["403 Forbidden"]
    AUTH -->|"Có quyền"| AD["Admission: quota, LimitRange, PSA, class policy"]
    AD -->|"Vượt quota hoặc policy"| DENY["403/Invalid: không lưu object theo request"]
    AD -->|"Được phép"| STORE["Lưu object, controllers xử lý"]
    STORE --> CSI["PVC binding / CSI provisioning"]
    CSI --> POD["Pod được schedule và mount"]
    POD --> NET["Kết nối Pod-to-Pod / Service"]
    NET --> CNI["NetworkPolicy CNI ingress+egress"]
    POD --> FILE["Filesystem UID/GID/ACL + storage encryption"]
```

Lưu ý sơ đồ là logic đơn giản hóa, không hứa thứ tự mọi validation plugin. Điều cần phân biệt:

- **RBAC:** có được `create PVC` không?
- **Quota/LimitRange/admission:** yêu cầu PVC 256Mi có vượt quota 128Mi không? StorageClass có được phép không?
- **CSI/StorageClass:** có cấp phát/mount được volume không?
- **Filesystem:** tiến trình UID 10001 có quyền ghi file không?
- **NetworkPolicy:** Pod khi chạy có được kết nối tới DB/service cần thiết không?
- **Application:** sử dụng credential/TLS/database authorization đúng không?

Một “PVC đã tạo thành công” không có nghĩa “PVC Bound”, càng không nghĩa “Pod ghi được” hoặc “dữ liệu an toàn”.

### 8.2. Cơ chế nào có thể là chốt chặn cuối?

| Hoạt động A muốn làm với B | Chốt chặn và giới hạn |
| --- | --- |
| `kubectl get secret` của B | RBAC/authorizer cho API Secret; không thay bảo vệ dữ liệu đã mount |
| `kubectl patch deployment` B | RBAC và admission; quyền update workload là rất nhạy cảm |
| HTTP GET tới web Pod B | NetworkPolicy/CNI, rồi auth/authorization của ứng dụng |
| Tạo Pod B privileged | RBAC tạo Pod, sau đó PSA/validating admission |
| Tạo PVC 256Mi ở B với quota 128Mi | RBAC tạo PVC và quota admission; chưa cấp phát disk |
| Pod B đọc file PVC | Volume mount đúng claim, UID/GID/ACL và storage backend |
| Backup PVC B sang object storage | Quyền của backup controller, bucket IAM/KMS, retention và egress |

### 8.3. Quyền chọn ServiceAccount và mount Secret là một đường vòng

Nếu developer A không được `list secrets` B nhưng **có thể tạo Pod trong B**, họ có thể có đường sử dụng ServiceAccount hoặc mount Secret trong B tùy các policy khác. Vì thế “RBAC ngăn get Secret” không phải bằng chứng cô lập đủ mạnh đối với người có quyền tạo workload cùng namespace.

Tách ownership theo namespace, review quyền tạo Pod/Deployment, giới hạn ServiceAccount assignments/mounts qua admission khi cần và không đặt Secret của tenant B vào namespace shared với tenant A không tin cậy.

## 9. Chiến lược rollout và quản trị thay đổi trên shared cluster

### 9.1. Onboarding một namespace tenant

Một quy trình gợi ý:

1. Xác định tenant owner, trust level, dữ liệu và dependency.
2. Tạo Namespace với labels governance/PSA hợp lý; giới hạn ai được cập nhật labels.
3. Cấp Roles/RoleBindings hẹp cho người dùng và ServiceAccounts; rà cluster-wide bindings.
4. Áp ResourceQuota và LimitRange theo capacity thực; định nghĩa StorageClass allow-list.
5. Rà access mode, encryption, backup/retention, snapshots và PVC reclaim policy.
6. Đo traffic trước khi áp deny-by-default; xác minh CNI NetworkPolicy enforcement.
7. Áp ingress/egress allow-lists, kiểm thử DNS/API/database/telemetry.
8. Chạy **positive + negative tests** bằng danh tính và Pod nguồn thực.
9. Theo dõi API denied, quota exceeded, CNI drops, PVC Pending/usage và SLO.
10. Lưu policy/YAML trong GitOps/Helm và có cách rollback theo namespace.

### 9.2. Thứ tự thay đổi giảm gián đoạn

| Giai đoạn | Hành động | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Inventory | Lập danh sách workloads, RoleBindings, flows, PVC | Bỏ sót hidden dependencies/cluster-wide bindings |
| RBAC | Cắt quyền không dùng; tách SA | Controller/app đang gọi API với verb chưa ghi nhận |
| Storage | Quota + class policy, backup, capacity | PVC mới bị Pending, resize bị từ chối, thiếu capacity |
| Network | Default-deny rồi allow theo graph, canary | DNS/API/DB/telemetry bị chặn, CNI không enforce |
| Admission | PSA/LimitRange/class validation | Pod template cũ không được recreate |
| Observe | Metrics, audit, traffic positive-negative | Có object policy nhưng không có hiệu lực thực |
| Review | GitOps drift và exception expiry | Policy bị revert bởi GitOps hoặc exemption tồn tại quá lâu |

Không bật egress deny đột ngột toàn cluster. Với hệ thống có uptime requirements, chuẩn bị canary namespace, rollback theo commit và hỗ trợ on-call. **Không “sửa” lỗi CNI bằng ClusterRoleBinding, hoặc sửa thiếu RBAC bằng cách mở NetworkPolicy**.

## 10. Lab tích hợp: hai namespace, ba hàng rào và các bài thử đối chứng

### 10.1. Mục tiêu lab

Chúng ta tạo hai namespace **`team-a-lab`** và **`team-b-lab`**, mỗi namespace có Pod Security Admission Restricted và ResourceQuota riêng.

| Thành phần | Namespace A | Namespace B |
| --- | --- | --- |
| Workload | `a-api-probe`: Python HTTPS API client, HTTP traffic source | `private-web`: web server public demo; `b-client`: client nội bộ |
| ServiceAccount | `api-observer`, chỉ được list Pods trong A | Các Pod không cần Kubernetes API token |
| RBAC | Role/RoleBinding `get/list/watch pods` **trong A** | Không cấp quyền đặc biệt cho A |
| NetworkPolicy | Không áp thêm ingress/egress policy trong lab | Default-deny ingress + allow `b-client` tới web TCP 8080 |
| Storage quota | Tối đa 1 PVC / tổng request 128Mi | Tối đa 1 PVC / tổng request 128Mi |
| PVC thật | Không tạo | Không tạo; chỉ server-side dry-run 64Mi và 256Mi |

**Ba nhóm bằng chứng cần thu được:**

1. **RBAC:** token của A gọi `list pods` A được **HTTP 200**; `list pods` B, `list secrets` A và `list PVC` B bị **HTTP 403** nếu không có binding khác.
2. **NetworkPolicy:** trước khi áp, A và B gọi HTTP web B đều thành công; sau policy, **B được phép** và **A bị chặn** nếu CNI hỗ trợ enforcement.
3. **Storage quota:** trong B, server-side dry-run PVC 64Mi được API chấp thuận; PVC 256Mi vượt `requests.storage: 128Mi` bị từ chối. **Không có PVC hay volume được cấp phát thật** từ những lần dry-run.

**Phân biệt quan trọng:** ba bộ kết quả được kiểm chứng bằng **ba cơ chế khác nhau**. HTTP 403 của kube-apiserver không chứng minh CNI chặn TCP; timeout HTTP ứng dụng không chứng minh RBAC bị từ chối; PVC quota denial không có nghĩa người dùng đã bị tước quyền `create PVC`.

### 10.2. Giới hạn an toàn và điều kiện môi trường

Chỉ dùng **kind/minikube hoặc cluster học tập được phê duyệt**, không dùng production/shared namespace của người khác:

- Đọc và xác minh **kubeconfig context** trước, không dùng implicit current-context cho hành động nguy hiểm.
- Hai namespace có tên trên **chưa tồn tại hoặc thuộc riêng bài lab của bạn**. Nếu đã có, dừng và chọn tên khác; thay nhất quán các manifest, endpoint paths, quota và lệnh.
- Có RBAC tạo Namespace, Pods, Service, ServiceAccount, Role/RoleBinding, ResourceQuota và NetworkPolicy theo scope được cấp. **Không cần** ClusterRoleBinding/cluster-admin do người học tự cấp.
- PSA Restricted có hiệu lực nếu muốn xác nhận hardening, và các image `python:3.12-alpine`/`busybox:1.36` được phép pull.
- CNI phải thực thi ingress NetworkPolicy để kết quả network deny có ý nghĩa. Nếu dùng cluster kind với CNI không hỗ trợ NetworkPolicy, cần chọn một môi trường **đã được chuẩn bị đúng bởi platform team**, không chỉnh CNI ở cluster dùng chung.
- Kubernetes DNS, ClusterIP Service và HTTPS API endpoint hoạt động; không có các policy khác chặn baseline.
- Không có binding/authorizer khác cấp quyền rộng bất ngờ cho SA `api-observer`. Nếu có, kết quả 403 có thể khác.
- Không dùng credential thật; ConfigMap chỉ chứa một dòng text công khai. Không tạo Secret, PVC/PV, StorageClass hoặc Cloud disk thật.

Pod có **`activeDeadlineSeconds: 1200`** để giới hạn thời gian chạy. Sau khoảng 20 phút, Pod có thể kết thúc; cần làm traffic tests khi chúng còn Running. Các Namespace/Role/Quota/Policy **không tự bị xóa** khi Pod hết deadline.

### 10.3. Preflight

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace team-a-lab
kubectl --context LAB_CONTEXT get namespace team-b-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
```

Thay `LAB_CONTEXT` bằng tên context thật; `NotFound` cho namespace chưa được tạo là bình thường. Nếu bạn thiếu quyền hoặc tên namespace đã thuộc team khác, **không apply đè**.

Không cần kiểm tra `kubectl get secrets -o yaml` hoặc in kubeconfig `--raw`. Bài này không cần xem credential thực.

### 10.4. Manifest nền đầy đủ

Lưu thành `isolation-teams-base.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a-lab
  labels:
    tenant: a-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: Namespace
metadata:
  name: team-b-lab
  labels:
    tenant: b-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-a-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "250m"
    limits.cpu: "600m"
    requests.memory: 256Mi
    limits.memory: 512Mi
    persistentvolumeclaims: "1"
    requests.storage: 128Mi
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-b-lab
spec:
  hard:
    pods: "4"
    requests.cpu: "250m"
    limits.cpu: "600m"
    requests.memory: 256Mi
    limits.memory: 512Mi
    persistentvolumeclaims: "1"
    requests.storage: 128Mi
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-observer
  namespace: team-a-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: team-a-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: team-a-lab
subjects:
  - kind: ServiceAccount
    name: api-observer
    namespace: team-a-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: public-web-page
  namespace: team-b-lab
data:
  index.html: |
    team-b-public-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: private-web
  namespace: team-b-lab
  labels:
    app: private-web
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
        - -u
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
        - name: site
          mountPath: /site
          readOnly: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: site
      configMap:
        name: public-web-page
---
apiVersion: v1
kind: Service
metadata:
  name: private-web
  namespace: team-b-lab
spec:
  type: ClusterIP
  selector:
    app: private-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: b-client
  namespace: team-b-lab
  labels:
    app: b-client
    access: b-approved
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10002
    runAsGroup: 10002
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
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
---
apiVersion: v1
kind: Pod
metadata:
  name: a-api-probe
  namespace: team-a-lab
  labels:
    app: api-probe
    access: a-observer
spec:
  restartPolicy: Never
  activeDeadlineSeconds: 1200
  serviceAccountName: api-observer
  automountServiceAccountToken: true
  securityContext:
    runAsNonRoot: true
    runAsUser: 10003
    runAsGroup: 10003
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
          from urllib import error, request

          root = Path("/var/run/secrets/kubernetes.io/serviceaccount")
          ctx = ssl.create_default_context(cafile=str(root / "ca.crt"))
          api = "https://kubernetes.default.svc"
          targets = (
              ("pods-A", "/api/v1/namespaces/team-a-lab/pods"),
              ("pods-B", "/api/v1/namespaces/team-b-lab/pods"),
              ("secrets-A", "/api/v1/namespaces/team-a-lab/secrets"),
              ("pvc-B", "/api/v1/namespaces/team-b-lab/persistentvolumeclaims"),
          )
          while True:
              token = (root / "token").read_text(encoding="utf-8").strip()
              for label, path in targets:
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
              time.sleep(20)
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 128Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

### 10.5. Giải thích thiết kế bảo mật của manifest

**Namespace và quota**

- Mỗi Namespace có Pod Security Admission `enforce: restricted`. Điều này chỉ có ý nghĩa khi cluster bật PSA; không tự áp RBAC/network policies.
- Hai quota cùng `pods: 4`, tổng requests/limits và PVC storage. Những Pods trong manifest đều khai báo requests/limits để ResourceQuota có thể tính đúng.
- Hai nhóm **có budget độc lập theo namespace**, nhưng vẫn chia sẻ cluster/node/storage capacity. Quota không đặt cứng CPU/node riêng cho từng team.

**Danh tính và Kubernetes API**

- `api-observer` chỉ có Role/RoleBinding trong A. `automountServiceAccountToken: false` ở ServiceAccount là mặc định an toàn; Pod A chủ động `true` vì bài thử phải gọi API.
- `a-api-probe` dùng **projected token**, đọc token trong memory mỗi chu kỳ để phù hợp token rotation, gọi API HTTPS với **CA verification**. Nó chỉ in HTTP status, **không in token hoặc response body**, kể cả nếu resource bị cấp quyền ngoài ý muốn.
- Web và client B không cần gọi Kubernetes API nên không mount token.

**Pod hardening và lưu trữ**

- Cả ba Pod dùng non-root UID/GID số, `seccompProfile: RuntimeDefault`, `allowPrivilegeEscalation: false`, drop tất cả capabilities và `readOnlyRootFilesystem: true`.
- Web chỉ mount **ConfigMap công khai** ở `/site`, readOnly; không mount Secret hoặc PVC.
- `python -B` tránh ghi `.pyc` vào root filesystem read-only. Image tags là ví dụ học tập; production cần pin digest/scan.
- Resource requests/limits nhỏ, không dùng hostNetwork, privileged, hostPath, PVC/PV, NodePort hoặc LoadBalancer.

**Lưu lượng và DNS**

- Service `private-web.team-b-lab.svc` là ClusterIP và ánh xạ port 80 sang port 8080.
- Các Pod nguồn trong A và B dùng **Pod networking thật** để test. Chúng ta chưa tạo NetworkPolicy trong manifest nền, nhờ vậy có thể kiểm tra **baseline trước khi cô lập**.
- Có thể có NetworkPolicy khác hoặc CNI khác tác động baseline; nếu baseline fail, không được đổ lỗi cho policy chúng ta chưa áp.

## 11. Kiểm tra RBAC và baseline HTTP trước khi bật NetworkPolicy

### 11.1. Áp manifest nền và đọc quota

```bash
kubectl --context LAB_CONTEXT apply -f isolation-teams-base.yaml
kubectl --context LAB_CONTEXT -n team-a-lab \
  get pods,serviceaccounts,roles,rolebindings,resourcequotas
kubectl --context LAB_CONTEXT -n team-b-lab \
  get pods,services,configmaps,resourcequotas
kubectl --context LAB_CONTEXT -n team-a-lab \
  describe resourcequota team-budget
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe resourcequota team-budget
```

Chờ ba Pod Running/Ready:

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  wait --for=condition=Ready pod/a-api-probe --timeout=180s
kubectl --context LAB_CONTEXT -n team-b-lab \
  wait --for=condition=Ready pod/private-web --timeout=180s
kubectl --context LAB_CONTEXT -n team-b-lab \
  wait --for=condition=Ready pod/b-client --timeout=180s
kubectl --context LAB_CONTEXT -n team-b-lab get service private-web -o wide
kubectl --context LAB_CONTEXT -n team-b-lab get endpointslices \
  -l kubernetes.io/service-name=private-web
```

Pod Ready trong lab này phần lớn dựa trên container đang Running vì không có readiness probe riêng; **HTTP positive test phía dưới** mới chứng minh HTTP Service thật sự đáp ứng.

Nếu quota từ chối Pod, kiểm tra `requests.cpu/memory` và `limits.cpu/memory` của mọi container, số Pod đang có trong namespace, và `ResourceQuota.status.used/hard`. Không nới quota lên vô hạn chỉ vì không xác định được object nào đang tiêu thụ.

### 11.2. Đọc kết quả RBAC từ ServiceAccount thật

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  logs pod/a-api-probe -c probe --tail=30
```

Kỳ vọng:

```text
pods-A: HTTP 200
pods-B: HTTP 403
secrets-A: HTTP 403
pvc-B: HTTP 403
---
```

Giải thích:

- `pods-A 200`: API nhận diện ServiceAccount và RoleBinding A cấp `list pods`.
- `pods-B 403`: RoleBinding A **không cấp quyền** list Pods B.
- `secrets-A 403`: `secrets` khác `pods` dù cùng core API group.
- `pvc-B 403`: ResourceQuota và việc PVC là resource namespaced không tự cho SA A quyền đọc danh sách PVC B.

Kết quả có thể khác nếu SA/group được cấp quyền từ binding khác hoặc cluster có authorizer bổ sung. Nếu thấy **HTTP 200 ngoài dự kiến** ở `secrets`, không in response body; điều tra role bindings và group memberships để tránh lộ dữ liệu. Nếu gặp `transport/TLS`, kiểm tra egress/DNS/API CA và ServiceAccount token trước khi nói RBAC sai.

### 11.3. HTTP baseline từ A và B

Từ Pod A gọi Service B bằng tên đầy đủ theo namespace:

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  exec pod/a-api-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://private-web.team-b-lab.svc",timeout=5); print(r.status,r.read(100).decode())'
```

Kỳ vọng:

```text
200 team-b-public-lab
```

Từ Pod B trong cùng namespace:

```bash
kubectl --context LAB_CONTEXT -n team-b-lab \
  exec pod/b-client -c client -- \
  wget -T 5 -qO- http://private-web
```

Kỳ vọng in `team-b-public-lab` và exit 0. Nội dung này là **văn bản công khai của lab**, không phải dữ liệu thanh toán thật.

Nếu A hoặc B không tới được web **trước khi policy mới được áp**, hãy điều tra Pod Running/Ready, Service selector, EndpointSlice, HTTP listener 8080, CoreDNS và các network policies hiện có. Không thể chứng minh deny-after bằng một baseline vốn đã thất bại.

## 12. NetworkPolicy lab: giữ luồng nội bộ B, chặn A kết nối B

### 12.1. File chính sách B

Lưu thành `isolation-team-b-network.yaml` **sau khi hai HTTP baseline test đã PASS**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: team-b-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-b-client-to-web
  namespace: team-b-lab
spec:
  podSelector:
    matchLabels:
      app: private-web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: b-approved
      ports:
        - protocol: TCP
          port: 8080
```

Hai rules này mô tả **chính xác traffic mong muốn trong lab**:

- `deny-all-ingress` chọn tất cả Pod trong namespace B, tạo mặc định không cho ingress nếu CNI thực thi.
- `allow-b-client-to-web` chỉ mở ingress tới Pod `app: private-web` từ Pod **cùng namespace B** có label `access: b-approved`.
- Pod `b-client` khớp allow. Pod `a-api-probe` nằm namespace A, **không khớp** peer này.
- Web Service dùng `port 80` → `targetPort 8080`; policy mở TCP port 8080 ở Pod đích.
- Không có egress isolation do hai policy chỉ khai báo `Ingress`; A vẫn có thể gọi Kubernetes API để kiểm tra RBAC.

**Tại sao không đặt `namespaceSelector: {}` trong peer?** Một selector rỗng ở namespaceSelector có thể chọn **mọi namespace**, làm scope rộng hơn ý định. Ở đây peer chỉ dùng `podSelector` cùng namespace, đơn giản và chặt hơn cho tình huống B-only.

### 12.2. Apply và đối chiếu trạng thái resource

```bash
kubectl --context LAB_CONTEXT apply -f isolation-team-b-network.yaml
kubectl --context LAB_CONTEXT -n team-b-lab get networkpolicies
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe networkpolicy deny-all-ingress
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe networkpolicy allow-b-client-to-web
kubectl --context LAB_CONTEXT -n team-b-lab \
  get pods --show-labels
```

Các NetworkPolicy object tồn tại là **điều kiện cấu hình**, chưa phải bằng chứng enforcement. Đợi CNI hội tụ và chạy lại HTTP bằng **kết nối mới**.

### 12.3. Positive test: B → B vẫn thành công

```bash
kubectl --context LAB_CONTEXT -n team-b-lab \
  exec pod/b-client -c client -- \
  wget -T 5 -qO- http://private-web
```

Kỳ vọng exit 0, trả `team-b-public-lab`. Nếu bị timeout:

1. Xác minh Pod `b-client` có `access: b-approved`.
2. Xác minh web Pod có `app: private-web`, listener TCP/8080 và Service targetPort đúng.
3. Kiểm tra chính sách egress có sẵn đối với `b-client` nếu cluster đã có rule khác.
4. Kiểm tra DNS/Service/EndpointSlice và lỗi app; không nới mặc định toàn mạng để tìm nguyên nhân.

### 12.4. Negative test: A → B không được phép

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  exec pod/a-api-probe -c probe -- \
  python -B -c 'from urllib.request import urlopen; r=urlopen("http://private-web.team-b-lab.svc",timeout=5); print(r.status,r.read(100).decode())'
```

Kỳ vọng **không kết nối HTTP thành công**, thường timeout hoặc transport failure phụ thuộc CNI. **Không mong đợi một HTTP 403 từ NetworkPolicy**: nó hoạt động ở L3/L4 và không nhất thiết gửi HTTP response.

Nếu A vẫn HTTP 200:

- Xác nhận CNI **có hỗ trợ NetworkPolicy ingress enforcement**; nhiều cluster thử nghiệm chấp nhận object nhưng không thực thi.
- Kiểm tra scope/pod labels, các policies khác đã allow cùng đích hay chưa.
- Xác minh test thực sự phát đi **từ Pod A**, không phải từ host/kubectl port-forward.
- Kiểm tra NAT/Service implementation và CNI behavior khi cần; không chỉ dựa vào `kubectl get networkpolicy`.

Nếu A và B đều fail:

- Kiểm tra web server, Service, EndpointSlice, DNS và egress policy của cả hai phía.
- Kiểm tra thời điểm áp policy và xem logs của server.
- Đảm bảo chính sách B dùng port **8080**, không nhầm với Service port 80.

### 12.5. Đối chứng RBAC sau khi network isolation

`a-api-probe` vẫn gọi Kubernetes API theo chu kỳ. Kiểm tra:

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  logs pod/a-api-probe -c probe --tail=30
```

Kỳ vọng `pods-A: HTTP 200`, `pods-B/secrets-A/pvc-B: HTTP 403` vẫn giữ nguyên. NetworkPolicy B chỉ kiểm soát ingress tới **Pod B**, không sửa quyền API của SA A hoặc NetworkPolicy egress của A.

Nếu kết quả thay đổi thành `transport/TLS`, điều tra mạng/API/DNS hoặc những policy ngoài lab; không coi đó là “RBAC chặn được nhiều hơn”. Nếu thấy 200 trái mong đợi, phân tích bindings/authorizers trước.

### 12.6. Bốn kết quả không được đánh đồng

| Request | Kỳ vọng sau policy | Lớp quyết định chính |
| --- | --- | --- |
| SA A `list pods` A qua HTTPS API | **200** | RBAC A cho phép |
| SA A `list pods` B qua HTTPS API | **403** | RBAC không cấp B |
| Pod B `b-client` → web B | **200** | NetworkPolicy allow B |
| Pod A → web B | **Kết nối thất bại** | CNI NetworkPolicy ingress B |

Đó là **mô hình bảo vệ nhiều lớp**: cùng một Pod A có thể vừa **bị chặn API resource B** vừa **bị chặn network traffic tới web B**. Quota lưu trữ bên dưới còn là một bài kiểm tra riêng, không thể suy ra từ bốn phép thử này.

## 13. Kiểm soát lưu trữ trong lab bằng server-side dry-run PVC

### 13.1. Vì sao cố tình không tạo PVC thật?

Việc tạo PVC có thể kích hoạt dynamic provisioning, tạo PV và cloud disk hoặc đợi `WaitForFirstConsumer`. Xóa sai PVC/PV có thể làm mất dữ liệu hoặc phát sinh chi phí. Trong lab này, chúng ta muốn chứng minh **admission ResourceQuota** chứ không kiểm thử CSI/provisioner thật. Vì vậy **chỉ gửi server-side dry-run** và không tạo volume thực.

`--dry-run=server` gửi request CREATE đến kube-apiserver và thực hiện những kiểm tra server-side phù hợp, bao gồm quota admission khi được cấu hình, nhưng **không persist object**. Nó không kiểm tra khả năng bind PVC với PV hoặc mount vào Pod sau này.

### 13.2. PVC 64Mi nằm trong quota

Lưu thành `pvc-allowed-dryrun.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-allowed-dryrun
  namespace: team-b-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: ""
  resources:
    requests:
      storage: 64Mi
```

**Giải thích `storageClassName: ""`:** đó là một giá trị string rỗng **có chủ ý**, thường có nghĩa PVC không yêu cầu dynamic provisioning qua default StorageClass. Với lab dry-run chúng ta cũng không muốn một StorageClass mặc định được tự chọn. Dù vậy không nên suy nó sẽ mount thành công nếu tạo thật: không có PV tĩnh phù hợp thì PVC có thể mãi Pending.

Kiểm tra quyền bằng kubeconfig user đang thao tác, không phải Pod API probe:

```bash
kubectl --context LAB_CONTEXT auth can-i create \
  persistentvolumeclaims -n team-b-lab
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f pvc-allowed-dryrun.yaml
```

Kỳ vọng nhận thông báo dạng:

```text
persistentvolumeclaim/pvc-allowed-dryrun created (server dry run)
```

Thông báo thay đổi theo kubectl/API version. Nếu user thiếu `create persistentvolumeclaims`, lỗi RBAC có thể xuất hiện **trước khi** quota đánh giá. Nếu một admission policy hoặc LimitRange khác cấm PVC không có StorageClass, kết quả có thể là lỗi policy riêng; không được báo quota sai chỉ từ HTTP status.

### 13.3. PVC 256Mi vượt quota 128Mi

Lưu thành `pvc-too-large-dryrun.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-too-large-dryrun
  namespace: team-b-lab
spec:
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  storageClassName: ""
  resources:
    requests:
      storage: 256Mi
```

Gửi **chỉ dry-run**:

```bash
kubectl --context LAB_CONTEXT create --dry-run=server \
  -f pvc-too-large-dryrun.yaml
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe resourcequota team-budget
```

Kỳ vọng request bị **ResourceQuota từ chối** vì `requests.storage: 256Mi` vượt `hard.requests.storage: 128Mi` ngay cả khi hiện chưa có PVC nào. Output thường chứa ý như:

```text
exceeded quota: team-budget, requested: requests.storage=256Mi,
limited: requests.storage=128Mi
```

Thông báo thực tế có thể khác. Nếu xuất hiện `exceeded quota` đồng thời có giới hạn `persistentvolumeclaims: "1"`, hãy đối chiếu **chính xác resource được quota báo vượt**. Ở manifest này chỉ cần so requests.storage vì 256Mi đã lớn hơn hard cap 128Mi.

### 13.4. Xác minh không có PVC nào được cấp phát bởi lab

```bash
kubectl --context LAB_CONTEXT -n team-b-lab \
  get persistentvolumeclaims
kubectl --context LAB_CONTEXT -n team-b-lab \
  get resourcequota team-budget -o yaml
```

Trong namespace mới không có PVC khác, kỳ vọng không thấy `pvc-allowed-dryrun` hoặc `pvc-too-large-dryrun` tồn tại. `status.used.requests.storage` cũng không tăng chỉ do dry-run được thực hiện.

**Không dựa vào `get pvc` nếu Namespace B vốn có tài nguyên người khác**: tiền đề lab đã yêu cầu namespace riêng. Và không chạy `kubectl create -f` thiếu `--dry-run=server` với hai manifest này; bài tập không cần provision disk thật.

### 13.5. Đọc các loại quota khác mà không cấp phát storage

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  describe resourcequota team-budget
kubectl --context LAB_CONTEXT -n team-b-lab \
  describe resourcequota team-budget
kubectl --context LAB_CONTEXT -n team-b-lab \
  get resourcequota team-budget \
  -o jsonpath='{.status.hard.requests\.storage}{"\t"}{.status.used.requests\.storage}{"\n"}'
```

Nếu lệnh jsonpath hiển thị trống trong một số trường hợp, xem `-o yaml` hoặc `describe` thay vì kết luận quota chưa hoạt động. Quota controller có thể cần thời gian cập nhật `used`; admission vẫn là nơi quyết định tại thời điểm request.

### 13.6. Vì sao lab chưa chứng minh an toàn dữ liệu PV?

Kết quả quota dry-run **không chứng minh**:

- CSI driver có thật sự tạo được PV hay mount trên node phù hợp.
- StorageClass encryption/replication/retention/backup đúng yêu cầu.
- File UID/GID, SELinux hoặc volume permissions đã cấu hình đúng.
- Một Pod A không thể truy cập backend storage bằng credential ngoài Kubernetes.
- Disk không còn bản sao sau khi PVC/PV/snapshot bị xóa.

Muốn kiểm thử storage thật, phải có **môi trường và dữ liệu giả phù hợp**, quota/cost budget rõ, StorageClass đã được phê duyệt, snapshot/reclaim policy, cleanup và backup plan. Đó là một hoạt động riêng, **không tự mở rộng lab này**.

## 14. Cleanup: thu hồi tài nguyên lab mà không làm lộ quyền hoặc dữ liệu

### 14.1. Kiểm tra ownership và nội dung hai namespace

```bash
kubectl --context LAB_CONTEXT get namespaces team-a-lab team-b-lab
kubectl --context LAB_CONTEXT -n team-a-lab \
  get pods,serviceaccounts,roles,rolebindings,resourcequotas
kubectl --context LAB_CONTEXT -n team-b-lab \
  get pods,services,configmaps,networkpolicies,resourcequotas,persistentvolumeclaims
```

Chỉ xóa hai namespace nếu **bạn đã tạo riêng cho lab**, không chứa tài nguyên của người khác và không còn dữ liệu đáng giữ lại. Không xóa Namespace production chỉ vì tên gần giống.

### 14.2. Xóa workloads trước, rồi namespace

```bash
kubectl --context LAB_CONTEXT -n team-a-lab \
  delete pod a-api-probe --wait=true
kubectl --context LAB_CONTEXT -n team-b-lab \
  delete pod private-web b-client --wait=true
kubectl --context LAB_CONTEXT delete namespaces \
  team-a-lab team-b-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/team-a-lab --timeout=180s
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/team-b-lab --timeout=180s
```

Vì PVC chỉ được dry-run nên **không có PV/disk được lab này cấp phát**. Namespace deletion sẽ xử lý ServiceAccount, RoleBinding, Role, quotas, ConfigMap, Service và NetworkPolicy còn lại.

**Không xóa NetworkPolicy trước khi dừng web Pod** nếu việc đó vô tình mở lại kết nối A → B. Nếu Namespace bị kẹt Terminating do finalizer hoặc controller, không force-remove finalizer để kết thúc nhanh: cần điều tra resource/owner và quy trình của cluster.

### 14.3. Khi namespace là vùng chia sẻ

Nếu bất chấp preflight namespace đã được dùng chung, **không xóa Namespace**. Chỉ xóa object do lab tạo, xác minh bằng tên, labels/owner và change record; giữ nguyên Namespace labels/quotas/policies của người khác. Nếu lab đã thay đổi những policy shared, phải phối hợp owner để rollback theo approved change.

Không dùng wildcard resource deletion hoặc label selector quá rộng trong production. Lab không yêu cầu xóa ClusterRoleBinding, StorageClass, CSIDriver, PV hoặc node-level artifacts.

## 15. Runbook: phân biệt RBAC, NetworkPolicy, ResourceQuota và CSI errors

### 15.1. Bắt đầu từ câu hỏi “lỗi xảy ra ở đường nào?”

Khi nhóm A báo “không truy cập được dữ liệu nhóm B”, cần làm rõ đây là:

- **Kubernetes API:** `kubectl get pods`, `list secrets`, `get persistentvolumeclaims` bị 401/403?
- **Pod networking:** Pod A gọi Service B qua TCP/HTTP bị timeout, connection refused hoặc HTTP 401/403 của ứng dụng?
- **Resource admission:** Pod/PVC không được tạo vì ResourceQuota/LimitRange/Pod Security Admission?
- **Storage provisioning:** PVC đã được tạo nhưng Pending, không Bound vì thiếu StorageClass/PV/CSI/topology?
- **Filesystem permission:** PVC Bound/Mounted nhưng process UID/GID không ghi được file?
- **Data management:** backup, snapshot, encryption, rotation hoặc retention có vấn đề?

Đây là những lớp khác nhau. Một thao tác có thể đi qua nhiều lớp liên tiếp; sửa một lỗi có thể làm xuất hiện lỗi tiếp theo, nhưng **không nên nới mọi chính sách cùng lúc**.

### 15.2. Bảng chẩn đoán triệu chứng

| Triệu chứng | Lớp ưu tiên kiểm tra | Hành động |
| --- | --- | --- |
| `403 cannot list pods` ở namespace B | RBAC/authorizer | Subject, RoleBinding namespace, verb/resource, ClusterRoleBindings khác |
| `403 cannot list secrets` A dù Pod A chạy bình thường | RBAC | Nếu workload không cần Secret, **đây là kết quả đúng** |
| `401 Unauthorized` khi gọi API bằng token | Authentication | Token audience/expiry/issuer, CA/TLS, projected volume, không tăng RBAC |
| `kubectl auth can-i yes` nhưng Pod API 403 | Khác danh tính | `auth can-i` kiểm kubeconfig user, Pod dùng ServiceAccount khác |
| A và B đều HTTP 200 sau khi áp policy B | Network/CNI/policy scope | CNI enforcement, labels, allow policies khác, test nguồn Pod thật |
| B-client HTTP timeout dù được allow | NetworkPolicy/DNS/Service | Peer labels, port 8080, CNI propagation, egress của nguồn, EndpointSlice |
| A-client HTTP timeout nhưng API A 200 | NetworkPolicy và RBAC tách biệt | Có thể là kết quả mong muốn, kiểm tra hai tests riêng |
| HTTP 403 từ web B nhưng TCP thành công | Ứng dụng | App authentication/authorization, không mặc định do CNI |
| PVC 256Mi bị `exceeded quota` | ResourceQuota admission | `hard.requests.storage` và `used`; không nới quota khi chưa có capacity |
| PVC 64Mi bị `cannot create PVC` | RBAC | Người thử cần quyền tạo PVC, không phải lỗi ResourceQuota |
| PVC bị báo min/max storage | LimitRange/admission | Kiểm tra giới hạn PVC theo object, khác tổng quota |
| PVC được tạo nhưng Pending | StorageClass/PV/CSI | Events, provisioner, volumeBindingMode, topology, quota/backend |
| PVC đã Bound, Pod Pending mount | Scheduler/CSI | Node affinity, access modes, attach/mount events |
| PVC mounted, app `Permission denied` | Linux UID/GID/fsGroup/ACL | File owner/group/mode, NFS root-squash, CSI fsGroupPolicy |
| PVC đạt quota nhưng disk đầy | Thực tế filesystem/backend | PVC usage, ENOSPC, resize/garbage collection và backend limits |
| Xóa PVC nhưng PV/snapshot vẫn tồn tại | Storage lifecycle | Reclaim policy, snapshots, finalizers, Retain và backend data |
| Secret được mã hóa ở etcd nhưng log vẫn lộ password | Data lifecycle | Application redaction, logs/backup access, credential rotation |
| Pod A gắn nhãn approved rồi gọi được web B | Label governance | RBAC/admission kiểm soát Pod labels/Namespace ownership |
| Quota còn nhưng Pod Pending vì thiếu CPU | Scheduling/capacity | Quota không dự trữ node; xem requests và scheduler Events |
| NetworkPolicy object tồn tại nhưng không chặn | CNI enforcement | Kiểm tra CNI hỗ trợ, CNI health và traffic test |

### 15.3. Bộ lệnh đọc bằng chứng, không đụng tài nguyên khác

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get networkpolicies
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas,limitranges
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get persistentvolumeclaims
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get services,endpointslices
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pvc LAB_PVC
```

Thay placeholders, chỉ đọc resources trong phạm vi bạn được cấp. Không cần đọc Secret body hoặc thực hiện `kubectl exec` vào workload của nhóm khác để điều tra quota/network policy.

Nếu cần xem StorageClass/CSIDriver hoặc PV, hãy nhờ người có RBAC platform phù hợp kiểm tra **chỉ metadata cần thiết**. Không cấp `cluster-admin` để đọc một resource cluster-scoped.

### 15.4. Xác minh “desired policy” và “actual enforcement”

| Desired state/manifest | Evidence cần thêm |
| --- | --- |
| Có RoleBinding đúng tên | Test API với credential thực; rà binding/group khác |
| Có NetworkPolicy default-deny | CNI hỗ trợ + traffic **negative test** từ nguồn bị từ chối |
| Có NetworkPolicy allow | Traffic **positive test** từ Pod nguồn được cho phép |
| Có ResourceQuota.requests.storage | Dry-run denial, status hard/used và admission events |
| Có StorageClass encryption parameter | Xác minh driver/backend encryption/KMS thực tế |
| Có PVC Bound | Kiểm tra mount, file permissions, usage/capacity và backup |
| Có PSA Restricted labels | Verify plugin/cluster config và server-side Pod test |
| Có backup/snapshot policy | Restore test, access control, retention và deletion evidence |

`kubectl apply` thành công chỉ chứng minh API đã lưu một phần **trạng thái mong muốn**; nó không chứng minh CNI/CSI data plane hoặc bảo mật dữ liệu đạt yêu cầu.

### 15.5. Thứ tự khôi phục an toàn

1. Xác minh đúng cluster/context và namespace owner.
2. Thu thập lỗi đầu tiên, API verb/resource, HTTP status, Pod Events hoặc CSI messages.
3. So sánh request với RBAC, policy labels, NetworkPolicy selectors, quota hard/used và StorageClass.
4. Kiểm tra **positive test** của luồng hợp lệ và **negative test** của luồng phải bị chặn.
5. Sửa đúng source-of-truth (RoleBinding/NetworkPolicy/Quota/Pod/PVC template), review blast radius.
6. Chạy canary/dry-run ở staging hoặc namespace lab, đo lại traffic/usage.
7. Triển khai có audit/rollback, xem SLO và theo dõi tài nguyên phát sinh.

Không nâng quyền token, mở `0.0.0.0/0`, chuyển PSA sang privileged hoặc xóa PVC/PV đang dùng chỉ để kết thúc một ticket.

## 16. Sai lầm phổ biến trong cô lập nhiều nhóm

### 16.1. “Hai namespace là không thể nhìn thấy dữ liệu của nhau”

Sai. Namespace chỉ là logical scope cho nhiều API objects. ClusterRoleBinding rộng, quyền tạo Pod trong namespace đối phương, direct network connectivity, shared storage backend hoặc shared secrets có thể phá kỳ vọng tenant isolation. Cần các lớp RBAC, NetworkPolicy, data permissions và đôi khi dedicated cluster.

### 16.2. “Đặt Role hẹp sẽ phủ định ClusterRoleBinding rộng”

Sai. RBAC tiêu chuẩn là **allow-only và cộng dồn**. Một Role mới không thu hồi quyền từ ClusterRoleBinding khác. Muốn cắt quyền, sửa/thu hồi binding cấp quyền quá rộng theo change control.

### 16.3. “Không có `list secrets` là không thể lộ Secret”

Sai. Workload đã mount Secret có thể đọc file; người có quyền tạo Pod/Deployment trong namespace chứa Secret có thể tạo đường truy cập gián tiếp. Cần hạn chế mount, quyền tạo workload, admission và quản lý Secret/backup.

### 16.4. “NetworkPolicy default-deny ingress chặn cả egress”

Sai. Phải khai báo/chọn hướng `Egress` riêng. Việc chặn egress còn phải cho DNS, API, DB và các dependency cần thiết, nếu không có thể làm outage.

### 16.5. “Labels `tenant=approved` không thể giả mạo”

Sai. Người có quyền quản lý Pod/Namespace labels có thể thay nhãn. Dùng RBAC/admission và xác thực workload (mTLS/application auth) nếu cần danh tính mạnh.

### 16.6. “Policy sau có deny priority cao hơn policy trước”

Sai. Kubernetes NetworkPolicy tiêu chuẩn hợp nhất các **allow rules** theo direction; không có thứ tự ưu tiên theo tên hoặc thời gian tạo.

### 16.7. “`ResourceQuota.requests.storage` chặn mọi ghi vượt số byte”

Sai. Nó giới hạn **PVC storage requests được khai báo**. Dữ liệu thật, thin provisioning, snapshots/replicas, usage và backend costs cần các giới hạn/giám sát storage riêng.

### 16.8. “PVC có `ReadWriteOnce` nghĩa là chỉ một Pod đọc được”

Không chính xác. RWO chủ yếu ràng buộc mount/attach theo node và driver; nhiều Pod trên cùng node có thể dùng volume trong những điều kiện nhất định. `ReadWriteOncePod` có semantics khác và yêu cầu CSI hỗ trợ. Còn file ACL/UID/GID/encryption vẫn độc lập.

### 16.9. “StorageClass có tên gold thì tenant được chọn tự do”

Không nên. ResourceQuota theo tổng storage chưa tự tạo danh sách StorageClass hợp lệ. Cần platform governance/admission cho allowed classes, cost tier, encryption, topology và retention.

### 16.10. “PVC Pending nghĩa là không tiêu thụ quota”

Sai. Một PVC đã được tạo và đang Pending vẫn có thể được tính vào số PVC và requested storage của namespace. Kiểm tra `status.used` và Events thay vì giả định quota trống.

### 16.11. “Xóa namespace/PVC là dữ liệu biến mất chắc chắn”

Sai. Reclaim policy `Retain`, snapshots, backups hoặc cloud volume deletion còn phụ thuộc provisioner/backend; phải xác minh lifecycle và retention. **Không force-remove finalizer** khi dữ liệu chưa được bàn giao an toàn.

### 16.12. “Bật encryption at rest cho Secrets là PV cũng đã mã hóa”

Sai. Encryption of Kubernetes API resources và encryption của storage backend/PVC là hai cơ chế khác nhau; cần quản lý KMS/keys/snapshots riêng.

### 16.13. “Một HTTP timeout chứng minh RBAC đúng”

Sai. HTTP timeout đến Service thường thuộc DNS/network/app availability; RBAC đối với Kubernetes API phải được kiểm tra riêng.

### 16.14. “Có NetworkPolicy object thì CNI chắc chắn enforce”

Sai. Phải xác nhận CNI được triển khai có hỗ trợ, và kiểm thử từ nguồn/đích thật. Một số local cluster có resource NetworkPolicy nhưng không chặn traffic.

### 16.15. “Server-side dry-run PVC chứng minh data durability”

Sai. Dry-run kiểm tra request-time admission/validation phù hợp, không provision volume thật, không kiểm tra mount, encryption, CSI performance, snapshots hoặc dữ liệu sau delete.

### 16.16. “Quotas giải quyết hoàn toàn noisy neighbor”

Sai. Requested resource quotas không tự cung cấp CPU/node capacity reservation, disk IOPS guarantees hoặc network bandwidth fairness. Cần scheduler/resource limits/node pool/storage QoS/monitoring và đôi khi tách cluster.

## 17. Câu hỏi tự kiểm tra và tổng kết

1. **Namespace có phải ranh giới cách ly tuyệt đối không?** Không; nó là logical administrative scope, vẫn chia sẻ cluster/node/CNI/CSI và có thể bị vượt bởi quyền rộng.
2. **RBAC trả lời câu hỏi gì?** Subject nào có thể gọi Kubernetes API verb/resource/namespace nào.
3. **NetworkPolicy trả lời câu hỏi gì?** Kết nối L3/L4 ingress/egress tới Pod được chọn nào được phép theo CNI.
4. **ResourceQuota trả lời câu hỏi gì?** Tổng requested resources/counts trong namespace có vượt hard limits không.
5. **RoleBinding A có tự cấp `list pods` cho B không?** Không, quyền namespaced của binding áp ở A.
6. **RoleBinding B có thể tham chiếu ClusterRole và subject ServiceAccount A không?** Có; quyền namespaced sẽ có hiệu lực trong B nếu binding hợp lệ.
7. **ClusterRoleBinding trỏ ClusterRole đọc Pod cấp ở scope nào?** Theo rules ở phạm vi toàn cluster, bao gồm các namespace liên quan.
8. **RBAC có deny rule ghi đè allow rule không?** Không trong RBAC tiêu chuẩn.
9. **`pods` và `pods/exec` cần quyền giống nhau không?** Không; exec là subresource nhạy cảm có verb riêng.
10. **Pod A có HTTP tới B dù RBAC không cho đọc Pods B không?** Có thể, vì network và Kubernetes API authorization là hai lớp khác.
11. **NetworkPolicy có tự xác thực HTTP user/JWT không?** Không.
12. **CNI không hỗ trợ NetworkPolicy thì resource YAML có tự chặn traffic không?** Không.
13. **`podSelector: {}` ở NetworkPolicy B chọn Pods nào?** Tất cả Pod trong B.
14. **`from.podSelector` không có namespaceSelector chọn nguồn ở đâu?** Cùng namespace với NetworkPolicy.
15. **`namespaceSelector` và `podSelector` trong cùng một peer là AND hay OR?** AND.
16. **Hai peers riêng trong `from` được gộp theo AND hay OR?** OR.
17. **Vì sao cần kiểm soát quyền sửa labels?** Labels có thể quyết định peer nào được mạng allow và người có quyền sửa Pod có thể giả mạo.
18. **Ingress default-deny có chặn Pod gọi Internet không?** Không, cần kiểm soát egress riêng.
19. **Vì sao không áp egress deny mà không inventory DNS/API?** Có thể làm ứng dụng, telemetry và service discovery mất kết nối.
20. **PVC thuộc namespace nào?** Namespace nơi PVC object được tạo; Pod thường tham chiếu PVC cùng namespace.
21. **PV có namespace không?** Không, PV là cluster-scoped.
22. **StorageClass có namespace không?** Không, nó là cluster-scoped.
23. **RBAC create PVC có hạn chế tự động `storageClassName` được chọn không?** Không, cần admission/governance khác nếu muốn allow-list class.
24. **`requests.storage: 128Mi` có đo filesystem bytes thật đang ghi không?** Không, đó là tổng dung lượng yêu cầu qua PVC.
25. **Quota `persistentvolumeclaims: "1"` và `requests.storage: 128Mi` khác nhau thế nào?** Một cái giới hạn số PVC, một cái giới hạn tổng request size.
26. **LimitRange khác ResourceQuota thế nào?** LimitRange áp default/min/max theo object, ResourceQuota áp tổng namespace.
27. **PVC Pending có thể chiếm quota không?** Có, nếu object được tạo và nằm trong scope quota.
28. **PVC `ReadWriteOnce` có bảo vệ file bằng user authentication không?** Không, đó là access mode volume, không phải xác thực ứng dụng/filesystem.
29. **Bật Secret encryption at rest có tự mã hóa PVC data không?** Không, cần storage/backend encryption phù hợp.
30. **Xóa PVC có tự xóa mọi snapshot và backup không?** Không; kiểm tra reclaim policy và external retention.
31. **Trong lab, `pods-A 200` nhưng `pods-B 403` chứng minh gì?** RoleBinding SA A chỉ cấp quyền list Pod trong A nếu không có binding khác.
32. **Trong lab, A gọi web B trước NetworkPolicy được nhưng sau bị timeout có nghĩa gì?** CNI ingress isolation B có hiệu lực nếu baseline/positive test đều đạt.
33. **Trong lab, B-client vẫn HTTP 200 chứng minh gì?** Allow rule B chọn đúng source label/target Pod/port.
34. **Trong lab, PVC 64Mi dry-run thành công còn 256Mi bị quota deny chứng minh gì?** ResourceQuota admission kiểm tra requested storage, không cần cấp disk thật.
35. **Server-side dry-run có persist PVC hay tạo PV không?** Không; nó không thay test storage backend.
36. **Có nên dùng `kubectl auth can-i` bằng user admin để kết luận SA A được phép không?** Không, đó là identity khác.
37. **Quota vẫn còn nhưng Pod Pending do node thiếu CPU có mâu thuẫn không?** Không; quota admission và scheduler capacity là hai kiểm tra khác.
38. **Pod A bị từ chối `list secrets` có chứng minh A không thể đọc Secret đã mount không?** Không; mounted file có quyền filesystem riêng.
39. **Cần làm gì nếu namespace B đã tồn tại trước lab?** Không apply đè hoặc xóa; chọn namespace lab mới và thay nhất quán.
40. **Bộ bằng chứng tối thiểu cho bảo mật nhiều nhóm là gì?** API authorization tests, network positive-negative tests, quota admission tests, storage security và audit theo scope.

### 17.1. Checklist vận hành trước khi onboard một nhóm

| Câu hỏi | Tiêu chí cần xác minh |
| --- | --- |
| **Tenant ownership** | Namespace, groups, SA và người chịu trách nhiệm rõ ràng |
| **RBAC API** | Verbs/resources/subresources tối thiểu, không bị ClusterRoleBinding khác mở rộng |
| **Workload control** | Quyền create/update Pod, Deployment, RoleBinding, ServiceAccount được giới hạn |
| **Namespace labels** | PSA, tenant labels và namespaceSelector governance có review |
| **Ingress** | Danh sách nguồn/port cần thiết, CNI enforcement positive-negative |
| **Egress** | DNS, API, DB, telemetry, object storage và outbound dependencies được lập bản đồ |
| **Peer identity** | Pod labels không bị tin như danh tính bất biến; mTLS/app auth khi cần |
| **Quota** | requests/limits/pods/PVC counts và storage requests phù hợp capacity/cost |
| **LimitRange** | Defaults và min/max Pod/PVC không mâu thuẫn với quota |
| **StorageClass** | Approved classes, topology, encryption, snapshot, reclaim, resize và access modes |
| **Filesystem** | UID/GID/fsGroup/ACL, ReadWriteOncePod nếu thích hợp, không mount nhầm PVC |
| **Data protection** | Secret/etcd encryption, PV encryption, KMS, logs, backup, retention, rotation |
| **Capacity** | Node CPU/memory, CSI storage capacity/IOPS, storage backend quota và alerts |
| **Tests** | API 200/403, network allow/deny, quota dry-run, app readiness và restore drills |
| **Observability** | Audit/Events, quota hard/used, CNI drops, PVC usage, CSI errors, SLO |
| **Change management** | GitOps/Helm, canary, owner approval, exception expiry và rollback |

### 17.2. Checklist sau khi policy đã triển khai

| Dấu hiệu | Cách đánh giá |
| --- | --- |
| Các Pod hợp lệ tiếp tục phục vụ | HTTP positive tests và application SLO, không chỉ Pod Running |
| Các kết nối bị cấm thật sự không đi qua | Network negative tests từ nguồn cụ thể, đúng port/namespace |
| API least privilege có hiệu lực | Test credentials thật, rà binding/group grants khác |
| Quota không bị lách hoặc làm outage | `status.hard/used`, admission Events, Pod/PVC requests, capacity |
| Storage data không phát sinh ngoài kế hoạch | Inventory PV/PVC/snapshot/backup/backend và cost report |
| Không có drift | GitOps source-of-truth khớp RoleBinding/NetworkPolicy/ResourceQuota hiện tại |
| Incident response sẵn sàng | Credential rotation, isolation/rollback, audit trail, data restore |

### Ghi nhớ

- **RBAC giới hạn Kubernetes API**, **NetworkPolicy giới hạn lưu lượng Pod** khi CNI enforce, còn **ResourceQuota/LimitRange giới hạn object và resource requests**. Cả ba kiểm soát những bề mặt khác nhau.
- **Namespace là ranh giới quản trị, không phải sandbox tuyệt đối**; mọi quyền cluster-wide và shared CNI/CSI/node phải được xem xét.
- **RoleBindings theo namespace và ServiceAccounts riêng** thường an toàn hơn cấp wildcard/ClusterRoleBinding rộng cho mọi nhóm.
- **NetworkPolicy cho phép theo union of allow rules**; muốn cô lập nhiều nhóm cần ingress/egress design, kiểm soát labels và positive/negative traffic tests.
- **StorageClass/PV là cluster-scoped, PVC là namespaced**; RBAC create PVC không tự giới hạn class, quota requests.storage không đo bytes thật đã ghi.
- **PVC reclaim, snapshots, backup, encryption và file permissions** quyết định dữ liệu có thật sự được bảo vệ/lưu/xóa đúng chính sách hay không.
- **Server-side dry-run cho phép kiểm tra quota mà không tạo volume thật**, nhưng không chứng minh CSI driver, backup hoặc filesystem đã đạt yêu cầu.
- **Quản trị theo desired state:** source-of-truth, test theo quyền/namespace/port/StorageClass thật, audit và rollback theo tenant.

Khi nhiều nhóm chia sẻ một Kubernetes cluster, mục tiêu không chỉ là có những namespace khác tên. Mục tiêu là **nhóm nào có thể yêu cầu gì qua API, kết nối với ai qua mạng, dùng bao nhiêu tài nguyên và lưu dữ liệu ở đâu với vòng đời nào** đều được quy định, quan sát và kiểm chứng. Kết hợp RBAC, NetworkPolicy và kiểm soát lưu trữ theo threat model, cùng quota, admission, encryption và vận hành có kiểm soát, sẽ giảm khả năng một sai cấu hình của nhóm này gây tác động sang nhóm khác.
