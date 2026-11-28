# Lập inventory cho Kubernetes

## Mục tiêu bài học

Sau bài học này, người học có thể:

- Xác định phạm vi và các nguồn dữ liệu cần thiết để kiểm kê một cụm Kubernetes.
- Lập danh sách tài sản từ control plane, node, namespace, workload, service, ingress, danh tính, mạng, lưu trữ và thành phần mở rộng.
- Mô tả quan hệ giữa tài sản, luồng dữ liệu, ranh giới tin cậy và đường truy cập.
- Đánh giá mức độ phơi lộ dựa trên quyền, khả năng truy cập, dữ liệu và tác động nghiệp vụ.
- Tạo inventory có chủ sở hữu, bằng chứng, thời điểm cập nhật và quy trình duy trì.

## 1. Bối cảnh case study

Một doanh nghiệp vận hành nền tảng bán hàng trên Kubernetes. Cụm có namespace dành cho ứng dụng công khai, xử lý thanh toán, quan sát hệ thống và thành phần nền tảng. Nhóm an ninh được yêu cầu lập inventory để biết những gì đang tồn tại, dịch vụ nào có thể truy cập từ bên ngoài, workload nào có quyền nhạy cảm và các thành phần nào cần được ưu tiên gia cố.

Inventory hiện tại chỉ liệt kê node và deployment. Nhóm chưa có bức tranh đầy đủ về Ingress, Service kiểu NodePort, quyền của ServiceAccount, NetworkPolicy, PersistentVolume, image được triển khai, add-on và liên kết với IAM của cloud. Vì vậy, nhóm chưa thể trả lời chính xác một request bên ngoài đi tới workload nào, workload dùng danh tính nào, đọc dữ liệu ở đâu và có thể gọi dịch vụ nào khác.

Mục tiêu của case study là xây dựng một inventory có thể dùng để rà soát attack surface, ưu tiên kiểm soát và theo dõi thay đổi. Inventory phải mô tả cả tài sản lẫn quan hệ giữa chúng. Một danh sách tên Pod đơn thuần không đủ để hiểu đường tấn công.

## 2. Nguyên tắc kiểm kê

### 2.1. Xác định ranh giới cụm và môi trường

Trước khi thu thập, xác nhận cluster, context, tài khoản cloud, vùng triển khai, môi trường và nhóm sở hữu. Phân biệt production, staging, development và cluster dùng chung. Xác định rõ có bao gồm cluster quản lý, cluster workload, cluster thử nghiệm, node pool, registry, secret manager và hệ thống backup hay không.

Một tổ chức có thể có nhiều cluster với tên gần giống nhau. Vì vậy, mỗi bản ghi cần có định danh ổn định như cluster ID, cloud account/project, region và context đã xác minh. Không dựa riêng vào tên context cục bộ để kết luận danh tính cụm.

### 2.2. Kiểm kê tài sản và quan hệ

Mỗi tài sản cần được gắn với chủ sở hữu, mục đích, môi trường, mức độ nhạy cảm và trạng thái vòng đời. Đồng thời ghi nhận quan hệ, chẳng hạn:

- Ingress hoặc Gateway nhận request từ load balancer rồi chuyển tới Service.
- Service chọn Pod bằng selector và đưa request tới workload.
- Pod chạy container từ image trong registry và sử dụng ServiceAccount.
- ServiceAccount nhận quyền từ RoleBinding hoặc ClusterRoleBinding.
- Pod đọc Secret, ConfigMap, volume hoặc dịch vụ cloud qua workload identity.
- NetworkPolicy, CNI, service mesh và firewall ảnh hưởng tới đường giao tiếp.

Namespace giúp tổ chức tài nguyên và phạm vi một số quyền, nhưng tự nó không tạo ranh giới bảo mật hoàn chỉnh. Cần xem xét đồng thời RBAC, NetworkPolicy, Pod Security, admission policy, quyền node và IAM của cloud.

### 2.3. Ghi bằng chứng và thời điểm

Mỗi bản ghi phải chỉ ra nguồn dữ liệu, thời điểm thu thập, người hoặc quy trình thu thập và mức độ tin cậy. Ghi rõ dữ liệu là cấu hình khai báo, trạng thái thực tế từ API hay quan sát từ log. Một manifest có thể khác trạng thái đang chạy; một Pod có thể được tạo lại với image hoặc cấu hình khác.

Không đưa giá trị Secret, token, private key hoặc dữ liệu khách hàng vào inventory. Chỉ ghi metadata cần thiết như tên Secret, namespace, loại, nơi quản lý, workload tham chiếu, ngày xoay vòng gần nhất và chủ sở hữu.

## 3. Phạm vi tài sản cần đưa vào inventory

| Nhóm tài sản | Nội dung cần ghi nhận | Câu hỏi bảo mật |
|---|---|---|
| Cluster và control plane | Cluster ID, phiên bản Kubernetes, API endpoint, public/private access, provider, region, audit log | Ai có thể truy cập API server? Có xác thực mạnh và log đầy đủ không? |
| Node và node pool | Node name/ID, pool, OS, phiên bản kubelet, zone, nhãn, taint, địa chỉ và mức phơi lộ | Node có bản vá phù hợp? Cổng quản trị và metadata endpoint có bị mở rộng không? |
| Namespace | Tên, nhãn, owner, môi trường, phân loại dữ liệu, quota và policy | Namespace có mục đích rõ ràng? Có workload khác mức tin cậy dùng chung không? |
| Workload | Deployment, StatefulSet, DaemonSet, Job, CronJob, Pod, replica, image, digest, security context | Container chạy quyền gì? Có dùng image mutable, privileged, hostPath hoặc hostNetwork không? |
| Service và đường vào | Service type, port, selector, external IP, Ingress, Gateway, host/path, TLS và load balancer | Dịch vụ nào có thể truy cập từ Internet hoặc mạng nội bộ? |
| Danh tính và RBAC | User/group, ServiceAccount, Role, ClusterRole, RoleBinding, ClusterRoleBinding | Danh tính nào có quyền rộng, quyền cluster-wide hoặc quyền impersonation? |
| Mạng | CNI, NetworkPolicy, service mesh, ingress/egress, DNS, firewall và security group | Workload nào có thể giao tiếp với nhau hoặc ra Internet? |
| Secret và cấu hình | Tên Secret/ConfigMap, namespace, loại, nơi lưu, workload tham chiếu, quy trình xoay vòng | Secret có được quản lý tập trung, mã hóa và cấp đúng phạm vi không? |
| Lưu trữ | PVC, PV, StorageClass, CSI, access mode, encryption, snapshot, backup và retention | Dữ liệu được lưu ở đâu? Ai có thể mount hoặc khôi phục? |
| Supply chain | Registry, image, tag/digest, signer, provenance, SBOM, imagePullSecret | Image có nguồn tin cậy và được kiểm tra trước khi triển khai không? |
| Add-on và mở rộng | CNI, CSI, ingress controller, metrics, dashboard, operator, CRD, admission webhook | Thành phần nào có quyền cao hoặc mở thêm API và cổng mạng? |
| Tích hợp cloud | Workload identity, IAM role, cloud load balancer, KMS, metadata service và cloud storage | Pod có thể nhận quyền cloud nào? Quyền có giới hạn theo workload không? |
| Vận hành và giám sát | Audit policy, log, metrics, alert, backup, restore, change record | Có thể phát hiện thay đổi và truy vết một request tới workload không? |

## 4. Mô hình quan hệ trong cụm

Sơ đồ dưới đây mô tả một đường request đi từ bên ngoài vào workload, sau đó truy cập danh tính và dữ liệu. Sơ đồ inventory thực tế cần được mở rộng theo kiến trúc, namespace và tích hợp cloud của tổ chức.

```mermaid
flowchart TD
    U[Client hoặc hệ thống bên ngoài] --> LB[Load balancer]
    LB --> I[Ingress hoặc Gateway]
    I --> S[Service]
    S --> P[Pod / Workload]
    P --> SA[ServiceAccount]
    SA --> RB[RoleBinding / ClusterRoleBinding]
    P --> SEC[Secret hoặc ConfigMap]
    P --> PVC[PVC / PV]
    P --> NET[NetworkPolicy / CNI]
    SA --> IAM[Cloud IAM / Workload identity]
    IAM --> CLOUD[Dịch vụ cloud]
```

Khi dựng sơ đồ, hãy ghi ranh giới giữa Internet và load balancer, giữa namespace, giữa cluster và cloud account, giữa workload và secret manager, cũng như giữa node và control plane. Các ranh giới này giúp nhận diện nơi cần xác thực, kiểm soát quyền, lọc mạng và ghi log.

## 5. Quy trình lập inventory

### Bước 1 — Chốt phạm vi và quyền đọc

Lập danh sách cluster và tài khoản cloud được phép kiểm kê. Xác nhận người chịu trách nhiệm, thời gian chụp inventory, mức độ chi tiết và chính sách lưu trữ. Ưu tiên quyền đọc cần thiết; không cấp `cluster-admin` chỉ để thuận tiện thu thập.

Xác minh context trước khi chạy lệnh:

```bash
kubectl config current-context
kubectl cluster-info
kubectl version
```

Nếu context, cluster ID hoặc tài khoản cloud không khớp phạm vi, dừng việc thu thập và xác minh lại với chủ sở hữu.

### Bước 2 — Ghi nhận cluster, node và namespace

Thu thập thông tin control plane, phiên bản, endpoint và cấu hình truy cập từ Kubernetes API cùng nền tảng cloud. Ghi node, node pool, phiên bản kubelet, hệ điều hành, zone, nhãn, taint và mức phơi lộ mạng.

```bash
kubectl get nodes -o wide
kubectl get namespaces --show-labels
kubectl get resourcequota,limitrange -A
```

Với mỗi namespace, xác định owner, môi trường, mục đích, phân loại dữ liệu, quota, Pod Security và policy áp dụng. Namespace không có owner hoặc có nhãn môi trường không rõ ràng cần được đưa vào danh sách cần xác minh.

### Bước 3 — Thu thập workload và image

Lập danh sách Deployment, StatefulSet, DaemonSet, Job, CronJob và Pod. Ghi image repository, tag, digest nếu có, số replica, node placement, ServiceAccount, security context, volume mount và trạng thái.

```bash
kubectl get deployments,statefulsets,daemonsets,jobs,cronjobs -A
kubectl get pods -A -o wide
kubectl get pods -A -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,SERVICEACCOUNT:.spec.serviceAccountName,HOSTNET:.spec.hostNetwork,HOSTPID:.spec.hostPID'
```

Rà soát sâu cấu hình container để xác định:

- `privileged`, `allowPrivilegeEscalation`, Linux capabilities và `runAsUser`.
- `runAsNonRoot`, seccomp profile và `readOnlyRootFilesystem`.
- `hostNetwork`, `hostPID`, `hostIPC`, `hostPath` và thiết bị host được mount.
- Image dùng tag mutable như `latest`, image không rõ registry hoặc thiếu digest.
- Container chạy với quyền root, có shell/debug không cần thiết hoặc dùng ServiceAccount mặc định.
- Secret, ConfigMap, volume và endpoint cloud mà workload tham chiếu.

Không kết luận workload an toàn chỉ từ trạng thái `Running`. Trạng thái đó phản ánh vòng đời Pod, không chứng minh image, quyền hoặc luồng dữ liệu phù hợp.

### Bước 4 — Kiểm kê Service, Ingress và đường truy cập

Ghi tất cả Service, bao gồm `ClusterIP`, `NodePort`, `LoadBalancer` và `ExternalName`; ghi port, targetPort, selector và external IP. Thu thập Ingress hoặc Gateway API, hostname, path, TLS secret, ingress class, controller và backend Service.

```bash
kubectl get services -A -o wide
kubectl get ingress -A
kubectl get endpointslices -A
```

Nếu cụm dùng Gateway API, có thể kiểm tra `Gateway`, `HTTPRoute` và các loại route tương ứng khi CRD đã được cài đặt. Ghi nhận đường từ địa chỉ public hoặc mạng nội bộ tới load balancer, Ingress/Gateway, Service và Pod. Kiểm tra NodePort hoặc backend có thể bị truy cập trực tiếp qua node hay không; loại Service tự nó chưa đủ để kết luận dịch vụ có thể truy cập từ Internet, vì còn phụ thuộc firewall, route và load balancer.

### Bước 5 — Kiểm kê danh tính và quyền

Liệt kê ServiceAccount theo namespace, Role/RoleBinding và ClusterRole/ClusterRoleBinding. Ghi subject, role được gán, phạm vi namespace hay cluster, quyền đọc Secret, tạo Pod, exec vào Pod, thay đổi workload, impersonate và quản lý RBAC.

```bash
kubectl get serviceaccounts -A
kubectl get roles,rolebindings -A
kubectl get clusterroles,clusterrolebindings
```

Đánh dấu các binding có quyền `cluster-admin`, quyền rộng trên mọi namespace, quyền đọc Secret hàng loạt hoặc quyền tạo workload có thể gắn ServiceAccount khác. Xác minh chủ sở hữu và mục đích của từng quyền. Kiểm tra cả danh tính con người, nhóm từ hệ thống identity provider và danh tính workload.

Với cloud workload identity, ghi ServiceAccount được liên kết với IAM role hoặc principal nào, trust policy giới hạn theo cluster/namespace/ServiceAccount ra sao và quyền cloud mà principal nhận được. Quyền Kubernetes và quyền cloud là hai lớp cần đối chiếu cùng nhau.

### Bước 6 — Kiểm kê mạng và ranh giới giao tiếp

Ghi CNI, NetworkPolicy, service mesh, ingress/egress gateway, DNS, firewall và security group của node/load balancer. Xác định namespace hoặc Pod nào được phép nhận kết nối từ nguồn nào và gọi đích nào.

```bash
kubectl get networkpolicies -A
kubectl get services -A -o wide
```

Kiểm tra CNI có thực thi NetworkPolicy hay không. Nếu không có policy hoặc plugin không hỗ trợ enforcement, giả định mặc định cho phép Pod-to-Pod có thể vẫn còn hiệu lực. Không suy ra đã có cô lập mạng chỉ vì YAML NetworkPolicy tồn tại; cần xác nhận selector, ingress/egress rule và hành vi thực tế.

Ghi các đường giao tiếp quan trọng: Internet tới ứng dụng, ứng dụng tới API nội bộ, service tới database, workload tới metadata/cloud API, node tới control plane và cluster tới registry/secret manager. Đánh dấu luồng nào cần thiết, luồng nào chưa có owner và luồng nào đi qua lớp kiểm soát.

### Bước 7 — Kiểm kê Secret, cấu hình và lưu trữ

Ghi tên, namespace, loại và workload tham chiếu tới Secret/ConfigMap. Xác định Secret đến từ Kubernetes Secret, external secret operator, cloud secret manager hay quy trình inject khác. Ghi nơi mã hóa at rest, quyền đọc, cơ chế xoay vòng, audit log và chủ sở hữu.

```bash
kubectl get secrets -A
kubectl get configmaps -A
kubectl get persistentvolumeclaims -A
kubectl get persistentvolumes
kubectl get storageclasses
```

Các lệnh liệt kê ở trên không cần đọc nội dung Secret. Không xuất `data` hoặc `stringData` của Secret vào báo cáo; giá trị base64 không phải là biện pháp bảo vệ. Với ConfigMap, kiểm tra nội dung chỉ trong môi trường và phạm vi được phép vì đôi khi nhóm vận hành đặt nhầm thông tin nhạy cảm vào đó.

Với PVC/PV, ghi workload sử dụng, StorageClass, access mode, reclaim policy, vị trí dữ liệu, encryption, snapshot, backup và thời hạn lưu giữ. Xác định volume có được mount vào nhiều Pod hoặc namespace hay không và ai có thể tạo Pod để đọc volume đó.

### Bước 8 — Kiểm kê supply chain, add-on và tích hợp cloud

Ghi registry, repository, image digest, nguồn build, chữ ký, provenance, SBOM và image pull secret. Đánh dấu image đến từ registry công khai hay riêng, có pin theo digest hay không và quy trình kiểm tra trước khi deploy.

Liệt kê CNI, CSI, ingress controller, DNS, metrics, dashboard, policy engine, service mesh, operator, CRD và admission webhook. Với mỗi add-on, ghi version, namespace, ServiceAccount, quyền RBAC, cổng mở, nguồn image, owner và lịch cập nhật. Add-on có thể có quyền cluster-wide nên cần được xem như tài sản quan trọng.

Đối chiếu với cloud để ghi load balancer, public IP, IAM role, KMS key, object storage, metadata service, security group và tài nguyên được tạo tự động. Inventory cần chỉ ra tài nguyên cloud do controller nào quản lý để tránh bỏ sót hoặc thay đổi thủ công gây drift.

### Bước 9 — Chuẩn hóa, liên kết và kiểm tra độ đầy đủ

Chuẩn hóa định danh cluster, namespace, resource kind, name, UID, owner và thời điểm. Liên kết tài sản theo quan hệ thay vì chỉ ghép theo tên. Đối chiếu số lượng từ API với dashboard nền tảng, registry, CMDB, cloud inventory và log triển khai.

Tìm các khoảng trống như workload không có owner, Service không có endpoint, Ingress trỏ tới Service không tồn tại, Pod dùng ServiceAccount không rõ mục đích, Secret không có consumer, PVC không có owner hoặc image không xác định nguồn. Khoảng trống phải được ghi nhận và giao người xác minh.

### Bước 10 — Phân loại và ưu tiên

Ưu tiên dựa trên khả năng truy cập, quyền, dữ liệu, mức độ phơi lộ và đường tấn công. Một workload public có quyền đọc Secret hoặc gọi cloud API thường cần ưu tiên cao hơn một workload nội bộ không có dữ liệu nhạy cảm và có ranh giới mạng rõ ràng.

| Mức ưu tiên | Ví dụ phát hiện | Hướng xử lý |
|---|---|---|
| Nghiêm trọng | API công khai dẫn tới workload có quyền cluster-admin hoặc có bằng chứng truy cập dữ liệu ngoài phạm vi | Giới hạn đường truy cập, bảo toàn bằng chứng, đánh giá sự cố và thu hẹp quyền ngay |
| Cao | Service/NodePort mở rộng ngoài dự kiến; workload privileged hoặc hostPath không có lý do; binding quyền rộng | Xác minh owner, cô lập đường truy cập và lập kế hoạch khắc phục có kiểm soát |
| Trung bình | Image tag mutable, thiếu owner, NetworkPolicy chưa rõ hoặc Secret không có lịch xoay vòng | Bổ sung kiểm soát, chuẩn hóa metadata và đặt thời hạn xử lý |
| Thấp | Nhãn, mô tả hoặc metadata vận hành chưa đầy đủ nhưng chưa thấy đường truy cập nhạy cảm | Cập nhật inventory và theo dõi trong chu kỳ rà soát tiếp theo |

Không hạ mức độ chỉ vì chưa có log nếu cụm thiếu audit hoặc telemetry. Ghi rõ độ không chắc chắn và yêu cầu bổ sung dữ liệu.

## 6. Cấu trúc bản ghi inventory đề xuất

Một dòng inventory nên đại diện cho một tài sản hoặc một quan hệ có thể theo dõi độc lập. Các trường khuyến nghị:

| Trường | Ý nghĩa |
|---|---|
| `asset_id` | Định danh ổn định trong inventory |
| `cluster_id` | Cluster và cloud account/project chứa tài sản |
| `kind`, `namespace`, `name`, `uid` | Loại tài nguyên và định danh từ Kubernetes |
| `owner`, `business_purpose` | Nhóm kỹ thuật và mục đích nghiệp vụ |
| `environment`, `data_classification` | Môi trường và mức nhạy cảm dữ liệu |
| `exposure` | Public, internal, cluster-only, node-local hoặc chưa xác định |
| `identity`, `permissions` | ServiceAccount, RBAC và cloud principal liên quan |
| `network_paths` | Ingress, Service, egress và phụ thuộc giao tiếp |
| `image_digest`, `provenance` | Nguồn và định danh bất biến của image |
| `data_store`, `secret_refs` | PVC/PV, Secret reference và nơi lưu trữ |
| `evidence_source`, `observed_at` | Nguồn và thời điểm thu thập |
| `risk`, `confidence`, `status` | Mức ưu tiên, độ tin cậy và trạng thái xử lý |
| `review_due`, `change_ref` | Ngày rà soát tiếp theo và liên kết thay đổi |

Không bắt buộc mọi loại tài sản có mọi trường. Hãy dùng schema có trường phù hợp theo loại tài nguyên, nhưng giữ các trường định danh, owner, môi trường, nguồn bằng chứng và thời điểm để có thể đối soát.

## 7. Kết quả case study minh họa

Giả sử nhóm thu thập inventory cho cụm `commerce-prod` và phát hiện các tài sản sau. Tên tài nguyên và dữ liệu dưới đây chỉ là ví dụ minh họa.

| Tài sản | Quan hệ và bằng chứng | Nhận định ban đầu | Ưu tiên |
|---|---|---|---|
| Ingress `storefront` | Host `shop.example.test` chuyển tới Service `web` trong namespace `storefront` | Đường vào công khai có owner và backend xác định; cần xác minh TLS và rule | Trung bình |
| Service `metrics-debug` | Loại NodePort trong namespace `observability`; security group node cho phép nguồn rộng hơn dự kiến | Có khả năng truy cập từ ngoài lớp mạng dự kiến; cần xác minh đường đi thực tế và giới hạn nguồn | Cao |
| ServiceAccount `automation` | ClusterRoleBinding cấp quyền quản trị rộng; được dùng bởi một Job định kỳ | Quyền vượt quá nhu cầu rõ ràng của tác vụ; cần owner xác minh và giảm quyền | Cao |
| Deployment `catalog` | Image dùng tag `latest`, chưa có digest trong hồ sơ | Khó xác minh chính xác image đang chạy và nguồn phát hành | Trung bình |
| Namespace `payments` | Không có owner trong CMDB; có PVC và Secret reference | Không xác định được người chịu trách nhiệm cho dữ liệu nhạy cảm | Cao |
| NetworkPolicy `storefront` | Có policy ingress nhưng chưa có egress policy; cần xác nhận CNI enforcement | Đường egress chưa được mô tả đầy đủ | Trung bình |

Nhóm không kết luận NodePort chắc chắn public chỉ từ `type: NodePort`. Nhóm đối chiếu node subnet, route, firewall, security group và log truy cập. Tương tự, quyền ClusterRoleBinding chỉ được thay đổi sau khi xác định Job thực sự cần những API nào và có phương án rollback.

### 7.1. Kế hoạch xử lý theo thứ tự

1. Xác minh và giới hạn đường truy cập tới `metrics-debug`; kiểm tra log để biết có request ngoài dự kiến hay không.
2. Phân tích quyền cần thiết của Job `automation`, tạo Role/RoleBinding hẹp hơn nếu tác vụ chỉ cần một namespace, sau đó kiểm tra chức năng.
3. Tìm owner của namespace `payments`, xác nhận dữ liệu trong PVC và Secret reference, rồi bổ sung trách nhiệm backup, xoay vòng và khôi phục.
4. Pin image `catalog` theo digest đã xác minh, bổ sung thông tin registry/provenance và kiểm tra quy trình release.
5. Xác nhận CNI thực thi NetworkPolicy, xác định luồng egress cần thiết và bổ sung policy theo thiết kế được duyệt.
6. Cập nhật inventory, lưu bằng chứng trước/sau, ghi ticket thay đổi và đặt ngày retest.

### 7.2. Tiêu chí hoàn thành case study

Case study chỉ được coi là hoàn tất khi:

- Các cluster và namespace trong phạm vi đã được kiểm kê hoặc có ngoại lệ được ghi rõ.
- Tài sản quan trọng có owner, mục đích, môi trường và phân loại dữ liệu.
- Đường vào, quyền danh tính, luồng mạng, dữ liệu lưu trữ và tích hợp cloud được liên kết.
- Phát hiện có bằng chứng, mức ưu tiên, owner xử lý và thời hạn.
- Các thay đổi đã được retest; rủi ro còn lại được ghi nhận và chấp nhận bởi người có thẩm quyền.
- Có lịch cập nhật inventory khi triển khai, thay đổi cấu hình, tạo namespace hoặc ngừng dịch vụ.

## 8. Duy trì inventory theo thời gian

Inventory là dữ liệu sống. Cần cập nhật khi có cluster mới, node pool thay đổi, namespace được tạo, workload đổi image, Service/Ingress thay đổi, quyền RBAC được cấp, Secret được chuyển nơi lưu, PVC được tạo hoặc add-on được nâng cấp.

Nên kết hợp:

- **Thu thập tự động:** đọc Kubernetes API, cloud inventory, registry, DNS và CMDB theo lịch.
- **Sự kiện thay đổi:** ghi nhận deployment, admission, audit event và thay đổi IaC để cập nhật sớm.
- **Đối soát định kỳ:** so sánh trạng thái thực tế với IaC, baseline và danh sách owner.
- **Xác nhận của chủ sở hữu:** yêu cầu owner xác nhận mục đích, dữ liệu, quyền và thời hạn cho tài sản quan trọng.
- **Theo dõi ngoại lệ:** mọi tài sản chưa rõ owner hoặc chưa đủ bằng chứng phải có người phụ trách và ngày hết hạn ngoại lệ.

Giữ lại lịch sử thay đổi để biết một tài sản xuất hiện, đổi quyền hoặc biến mất khi nào. Không ghi đè snapshot cũ nếu tổ chức cần khả năng điều tra sự cố và so sánh drift.

## 9. Những sai lầm cần tránh

**Chỉ liệt kê Pod và Node.** Cách này bỏ qua Service, Ingress, RBAC, NetworkPolicy, Secret reference, storage, add-on và cloud identity. Inventory phải mô tả các quan hệ tạo nên đường tấn công.

**Coi namespace là ranh giới bảo mật hoàn chỉnh.** Namespace chỉ là một phần của mô hình phân tách. Cần kiểm tra RBAC, network enforcement, admission, quyền node và cloud IAM.

**Đọc toàn bộ dữ liệu Secret để lập inventory.** Giá trị Secret không cần thiết cho inventory và có thể tạo thêm bản sao rủi ro. Chỉ ghi metadata và tham chiếu.

**Coi `NodePort` hoặc `LoadBalancer` luôn public.** Khả năng truy cập thực tế còn phụ thuộc route, firewall, security group và cấu hình load balancer. Hãy xác minh đường đi.

**Chỉ tin manifest hoặc trạng thái API tại một thời điểm.** Cấu hình khai báo, trạng thái đang chạy và hành vi quan sát có thể khác nhau. Ghi nguồn và thời điểm cho từng bằng chứng.

**Bỏ qua quyền của add-on và controller.** CNI, CSI, ingress controller, operator và admission webhook có thể có quyền rộng hoặc điều khiển nhiều tài nguyên.

**Không có owner và ngày rà soát.** Inventory nhanh chóng lỗi thời nếu không có người chịu trách nhiệm và sự kiện kích hoạt cập nhật.

## 10. Checklist lập inventory

- [ ] Xác nhận cluster ID, context, cloud account, region và phạm vi quyền đọc.
- [ ] Ghi phiên bản control plane, endpoint, node, node pool và namespace.
- [ ] Lập danh sách workload, image, digest, ServiceAccount và security context.
- [ ] Ghi Service, Ingress/Gateway, LoadBalancer, NodePort và backend tương ứng.
- [ ] Liên kết ServiceAccount với Role, ClusterRole và các binding.
- [ ] Kiểm kê CNI, NetworkPolicy, service mesh, ingress/egress và firewall.
- [ ] Ghi metadata Secret/ConfigMap và tham chiếu; không sao chép giá trị bí mật.
- [ ] Ghi PVC/PV, StorageClass, encryption, backup và owner dữ liệu.
- [ ] Kiểm kê registry, image provenance, SBOM, add-on, CRD và webhook.
- [ ] Liên kết workload identity với IAM role và dịch vụ cloud.
- [ ] Ghi nguồn bằng chứng, thời điểm, owner, rủi ro và độ tin cậy.
- [ ] Đối soát với IaC, CMDB, cloud inventory và log; giao xử lý các khoảng trống.
- [ ] Đặt lịch cập nhật và retest sau thay đổi.

## 11. Tự kiểm tra

1. Vì sao inventory Kubernetes cần ghi cả tài sản và quan hệ giữa chúng?
2. Những dữ liệu nào cần thu thập để xác định một Service có thể truy cập từ Internet?
3. Vì sao namespace không đủ để chứng minh workload đã được cô lập?
4. Những trường nào nên có trong inventory của một workload xử lý dữ liệu nhạy cảm?
5. Vì sao không nên xuất giá trị Secret vào inventory?
6. Khi nào cần cập nhật inventory và làm thế nào để giữ bằng chứng theo thời gian?

## Kết luận

Inventory Kubernetes có giá trị khi mô tả được cluster, workload, đường vào, danh tính, mạng, dữ liệu và tích hợp cloud trong cùng một mô hình có thể đối soát. Bắt đầu bằng phạm vi và nguồn bằng chứng rõ ràng, liên kết tài sản theo đường request và quyền, sau đó ưu tiên các đường truy cập có quyền cao hoặc dữ liệu nhạy cảm. Duy trì owner, thời điểm và lịch sử thay đổi giúp inventory tiếp tục phản ánh bề mặt tấn công thực tế của cụm.
