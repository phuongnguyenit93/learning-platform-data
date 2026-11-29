# Sao lưu trạng thái và chuẩn bị phương án phục hồi trước thay đổi

Trước khi nâng cấp Kubernetes, thay CNI, cập nhật admission webhook hoặc thay đổi cấu hình lưu trữ, một câu hỏi quan trọng hơn “đã có file backup chưa?” là: **nếu thay đổi thất bại, ta có thể phục hồi thành phần nào, về thời điểm nào, trong bao lâu và với mức mất dữ liệu bao nhiêu?** Một snapshot etcd có thể cứu trạng thái điều phối nhưng không mang theo byte dữ liệu trong PVC; một bản sao YAML có thể giúp tạo lại Deployment nhưng không nhất thiết tái tạo Secret, khóa mã hóa, CRD và cấu hình mạng. Sao lưu đầy đủ phải đi cùng **phương án khôi phục đã kiểm chứng**.

Đây là bài thuộc chương **Nâng cấp cụm** của module Kubernetes: từ Pod, Deployment, Service, scheduling, RBAC, autoscaling đến triển khai, giám sát và khắc phục sự cố theo nguyên tắc **trạng thái mong muốn**. Ta tập trung vào việc chuẩn bị trước thay đổi, thu bằng chứng về trạng thái hiện tại, chọn cơ chế sao lưu phù hợp với mô hình cluster và diễn tập đường phục hồi để không phải học cách restore ngay giữa sự cố sản xuất.

> **Phạm vi:** Những lệnh đọc và kiểm tra trong bài nhằm giúp lập kế hoạch. Các thao tác restore etcd, thay membership, thay khóa mã hóa, xóa/rebind PVC hoặc dựng lại control plane phải thực hiện theo runbook của nền tảng với quyền và phương án kiểm soát thích hợp. Không áp dụng nguyên xi ví dụ lên cluster sản xuất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại dữ liệu cần bảo vệ thành **trạng thái control plane**, **cấu hình khai báo**, **dữ liệu ứng dụng** và **phụ thuộc bên ngoài**.
2. Giải thích snapshot etcd lưu được gì, không lưu được gì và vì sao một snapshot thành công chưa đủ xác nhận khả năng phục hồi.
3. Phân biệt backup, replication, high availability (HA), rollback, restore và disaster recovery (DR).
4. Xác định RPO/RTO và xây dựng kế hoạch backup nhất quán cho workload stateless và stateful.
5. Chuẩn bị inventory, version/skew, quyền truy cập, khóa mã hóa, lưu trữ backup và tiêu chí go/no-go trước thay đổi.
6. Mô tả quy trình khôi phục etcd/control plane, dựng lại cluster từ GitOps/IaC và phục hồi PVC/database ở mức vận hành an toàn.
7. Lập checklist preflight, thực hành kiểm tra bản sao lưu và kịch bản diễn tập phục hồi có thể đo được.

## 2. Đầu tiên phải xác định “trạng thái” nào cần sao lưu

Kubernetes có nhiều lớp trạng thái. Chúng liên hệ với nhau nhưng có cơ chế khôi phục khác nhau.

| Lớp | Ví dụ | Nguồn sự thật thường gặp | Phương án bảo vệ chủ yếu |
|---|---|---|---|
| **Trạng thái API/điều phối** | Deployment, Pod, Service, EndpointSlice, ConfigMap, Secret, Lease, RBAC, CRD và custom resources | etcd phía sau kube-apiserver | Snapshot etcd hoặc backup cấp tài nguyên qua API; phụ thuộc mô hình cluster |
| **Cấu hình khai báo và quy trình tạo cluster** | Manifest, Helm values/chart, Kustomize overlays, Terraform, kubeadm config, policy, version | Git, registry, IaC state, pipeline và tài liệu vận hành | Version control, artifact pinning, sao lưu state của IaC, khóa/credential và runbook |
| **Dữ liệu ứng dụng** | Database, queue bền vững, file người dùng, PV/PVC, object storage | Hệ DB/storage riêng; CSI hoặc dịch vụ ngoài | Snapshot volume, backup nhất quán ứng dụng, transaction log, replication và restore drill |
| **Dịch vụ, bí mật và khóa phụ thuộc** | KMS keys, encryption-at-rest config, CA/certificate, DNS, registry, identity, secret manager | Nhà cung cấp hạ tầng hoặc công cụ tổ chức | Backup/custody theo nền tảng, bản sao đa vùng, kiểm tra quyền khôi phục |
| **Bằng chứng vận hành** | Thông số cluster, metrics, audit, log thay đổi, SLO, danh sách Node/zone | Monitoring, logging, change management | Giữ lịch sử đủ dài, export bằng chứng cần thiết và ghi nhận thời điểm |

**Snapshot etcd chỉ bảo vệ trạng thái etcd ở thời điểm chụp.** Nó không tự sao lưu container image, dữ liệu nằm trong PV, database bên ngoài, nội dung ổ đĩa Node, DNS của nhà cung cấp hay khóa KMS không nằm trong etcd. Ngược lại, GitOps khai báo được nhiều tài nguyên nhưng không phải lúc nào chứa runtime status, Secret và dữ liệu ứng dụng.

### Sơ đồ các lớp bảo vệ

```mermaid
flowchart TB
    Change["Thay đổi: upgrade / CNI / policy / storage"] --> Plan["Runbook và mốc phục hồi"]
    Plan --> A["Control plane state<br/>etcd snapshot / API backup"]
    Plan --> B["Desired configuration<br/>Git / Helm / IaC state"]
    Plan --> C["Application data<br/>DB backup / CSI snapshot / log"]
    Plan --> D["Dependencies & credentials<br/>CA / KMS / registry / DNS"]
    A --> Test["Restore drill trong môi trường cô lập"]
    B --> Test
    C --> Test
    D --> Test
    Test --> Gate["Tiêu chí RPO / RTO / tính toàn vẹn"]
```

Một phương án phục hồi chỉ đáng tin khi bốn nhánh chính đã được kiểm tra cùng nhau trong kịch bản có ý nghĩa với hệ thống đang vận hành.

## 3. Phân biệt HA, replication, backup, rollback và restore

| Khái niệm | Mục đích | Không giải quyết được điều gì? |
|---|---|---|
| **HA** | Duy trì phục vụ khi một thành phần hỏng, ví dụ control plane và etcd có quorum | Không tự sửa thao tác xóa nhầm hoặc bản triển khai lỗi được nhân rộng |
| **Replication** | Giữ các bản sao dữ liệu gần nhau, có thể hỗ trợ failover | Có thể sao chép cả dữ liệu bị hỏng, xóa nhầm hoặc thay đổi sai |
| **Backup** | Giữ một hoặc nhiều điểm dữ liệu có thể phục hồi, thường theo retention | Không bảo đảm restore được nếu chưa thử, không tự chuyển traffic |
| **Rollback ứng dụng/cấu hình** | Quay về artifact/manifest hoặc phiên bản trước trong giới hạn tương thích | Không nhất thiết rollback schema dữ liệu, API versions hoặc binary control plane |
| **Restore** | Nạp dữ liệu từ một điểm backup trở lại hệ thống | Có thể làm mất các cập nhật sau điểm backup; phải xét consistency |
| **DR** | Khôi phục năng lực phục vụ sau sự cố lớn theo RTO/RPO | Cần cả người, quyền, tài liệu, dữ liệu, hạ tầng và định tuyến; backup là một phần |

**“Quay về bản Kubernetes cũ” không phải thao tác đảo ngược chắc chắn.** Upgrade có thể thay đổi schema, phiên bản etcd, CRD, CNI hoặc storage state. Hạ version Kubernetes, chỉ thay image control plane hoặc nạp snapshot cũ lên một cluster đang chạy có thể không được hỗ trợ. Khi lập kế hoạch, phải có phương án **roll-forward** (sửa lỗi để tiếp tục) bên cạnh điều kiện cụ thể cho rollback/restore.

## 4. RPO và RTO quyết định lịch sao lưu

Hai chỉ tiêu chính:

- **Recovery Point Objective (RPO):** mức dữ liệu có thể chấp nhận mất tính theo thời gian. Ví dụ RPO 15 phút nghĩa là trong kịch bản được thiết kế, có thể phải mất tối đa khoảng dữ liệu phát sinh từ 15 phút gần nhất.
- **Recovery Time Objective (RTO):** thời gian tối đa mong muốn để phục hồi khả năng phục vụ sau sự cố, bao gồm phát hiện lỗi, ra quyết định, khôi phục hạ tầng, nạp dữ liệu, routing và xác minh.

RPO của **cấu hình Kubernetes** có thể khác RPO của **dữ liệu giao dịch**. Snapshot etcd mỗi 24 giờ không đáp ứng mục tiêu khôi phục các đối tượng vừa thay đổi 10 phút trước, và snapshot PV mỗi giờ cũng không chắc đạt RPO 0 cho database đang ghi liên tục.

Ví dụ bảng mục tiêu do doanh nghiệp tự xác định:

| Hạng mục | Mục tiêu giả định | Cách kiểm chứng |
|---|---|---|
 Khôi phục các đối tượng API sau sự cố control plane | RPO 30 phút, RTO 2 giờ | Restore snapshot kiểm chứng + reconcile workload + đo thời gian |
 Khôi phục database đơn hàng | RPO 5 phút, RTO 1 giờ | Backup nhất quán DB + transaction log/replica + replay/test giao dịch |
 Khôi phục cấu hình GitOps | RPO gần thời điểm merge được lưu, RTO theo pipeline | Rebuild cluster ở staging từ commit/tag được pin |
 Khôi phục khả năng phục vụ HTTP | RTO 45 phút | Test end-to-end qua Service/Ingress, dependency và dữ liệu |

Đây **chỉ là số minh họa**, không phải SLA mặc định của Kubernetes hay etcd. RTO/RPO phải được nghiệp vụ chấp nhận, ghi trong runbook và **đo qua diễn tập**, thay vì suy ra từ thời gian chạy một lệnh `snapshot save`.

### Công thức suy luận sơ bộ

```text
RTO thực tế ≈ thời gian phát hiện
            + thời gian đánh giá/cho phép hành động
            + thời gian dựng hoặc sửa hạ tầng
            + thời gian restore dữ liệu
            + thời gian xác minh và chuyển traffic
```

Những thành phần này có thể chồng lấn, nên phép cộng là mô hình lập kế hoạch bảo thủ; RTO thực tế phải đo bằng diễn tập. Với backup rời rạc, tuổi của điểm phục hồi gần nhất đóng góp vào **mức mất dữ liệu tối đa**, còn các cơ chế log/replication/PITR có thể làm RPO nhỏ hơn khoảng cách hai snapshot.

## 5. Lập inventory trước khi nâng cấp

Trước khi nghĩ tới restore, ghi lại **trạng thái đã biết là tốt** để so sánh:

1. **Cluster và phiên bản:** provider/self-managed, endpoint API, version API Server/kubelet/kubectl, feature gates, runtime, CNI, CSI, DNS, ingress.
2. **Control plane:** số API Server, etcd membership/quorum, topology theo AZ, health, dung lượng/độ trễ disk, chứng chỉ và encryption-at-rest configuration.
3. **Workload:** namespace, controller, replica Available, PDB, HPA, Pod Pending, rollout đang diễn ra, health check/SLO.
4. **API extensions:** CRD + CR, APIService, admission webhook, cert-manager/operator, policy engine, conversion webhook.
5. **Dữ liệu:** PVC/PV, StorageClass, VolumeSnapshotClass, volume topology, backup của database/queue, backup log và replication lag.
6. **Cấu hình nguồn:** commit/tag GitOps, Helm chart/version/values, image digest, IaC state và các tham số cluster.
7. **Phụ thuộc:** DNS, load balancer, registry, secret manager, KMS key, identity provider, quyền truy cập offsite backup.
8. **Vận hành:** maintenance window, blast radius, vai trò thực hiện/kiểm tra, kênh liên lạc, go/no-go và phương án phục hồi.

Một số lệnh **read-only** dùng được khi API còn hoạt động:

```bash
# Đảm bảo context đang trỏ đúng cluster.
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes -L topology.kubernetes.io/zone

# Kiểm tra API, sức khỏe workload và ràng buộc gián đoạn.
kubectl --request-timeout=10s get --raw='/readyz?verbose'
kubectl -n demo get deployments,statefulsets,daemonsets
kubectl -n demo get pods -o wide
kubectl -n demo get pdb,hpa

# Kiểm tra tầng lưu trữ và các API bổ sung.
kubectl get storageclasses
kubectl -n demo get pvc
kubectl get crd
kubectl get apiservices
```

Đổi `demo` thành namespace thực tế. Với cluster lớn hoặc API đang quá tải, tránh `kubectl get all -A` trong vòng lặp. Output có thể chứa thông tin nhạy cảm; chỉ lưu inventory cần thiết vào kho kiểm soát truy cập. Không lấy ảnh chụp màn hình của một lần `kubectl get` làm bản backup duy nhất.

## 6. etcd snapshot bảo vệ được điều gì?

Trong triển khai Kubernetes phổ biến, **etcd là nơi lưu trạng thái API**. Snapshot etcd chứa các key-value đã được commit tính đến revision của snapshot, giúp khôi phục control-plane state về một điểm trước đó.

Nó có thể chứa:

- Đối tượng và metadata Kubernetes đã lưu ở etcd, gồm Deployment, StatefulSet, Service, ConfigMap, Secret, RBAC, CRD, custom resources và những status liên quan.
- Những dữ liệu được ghi hợp lệ bởi controller/operator qua API, không chỉ manifest người dùng tự tạo.
- Cấu hình nhạy cảm được lưu ở Kubernetes Secret; bảo vệ snapshot tương đương bảo vệ quyền truy cập state của cả cluster.

Nó **không** chứa:

- Dữ liệu thực trong filesystem của PVC/PV, blob/object storage hoặc database bên ngoài.
- Binary kube-apiserver/kubelet, package, OS, cấu hình network của host và plugin đã cài bằng cơ chế ngoài Kubernetes.
- Những khóa giải mã/định danh nằm ngoài etcd, ví dụ file cấu hình encryption provider, khóa KMS hoặc IAM credential ở dịch vụ khác.
- Container image trong registry, các artifact đã phát hành hoặc thông tin DNS/Load Balancer nằm ngoài cluster.

### Snapshot trực tuyến và sao chép file dữ liệu khác nhau

Trong cluster tự quản lý, `etcdctl snapshot save` qua API client là cách phổ biến để tạo snapshot trực tuyến có tính nhất quán theo cơ chế etcd. Lệnh `etcdutl snapshot status` dùng để xem metadata snapshot. Sao chép tùy tiện thư mục dữ liệu đang được etcd ghi hoặc chỉ copy `member/snap/db` không tương đương một bản snapshot trực tuyến đã xác minh; WAL và metadata có thể ảnh hưởng khả năng phục hồi.

Muốn sao lưu offline từ data directory phải theo đúng tài liệu/phiên bản và điều kiện dừng member. Không dừng nhiều voting members để “sao lưu đồng bộ” khi hành động đó làm mất quorum.

## 7. Ví dụ sao lưu etcd ở cluster tự quản lý

Phần này minh họa **quy trình có chủ đích** dành cho người có quyền quản trị etcd. Với managed Kubernetes, nhà cung cấp có thể không công bố endpoint, credential hay hỗ trợ chạy trực tiếp `etcdctl`; xem mục 8.

### 7.1. Chuẩn bị an toàn

Xác nhận trước:

- Chọn **một endpoint etcd đang hoạt động** với quyền và certificate hợp lệ, có thể truy cập theo chính sách hạ tầng.
- Phiên bản `etcdctl`/`etcdutl` tương thích phiên bản etcd đang sử dụng.
- Đã xác minh leader/quorum, không có thành viên lỗi thứ hai làm mất dự phòng; đủ dung lượng trên ổ dùng ghi snapshot.
- Đã chọn nơi lưu bản sao có mã hóa, phân quyền, retention và bản sao ngoài failure domain; không đặt bản duy nhất trong cùng Node/control plane.
- Không xuất private key, token hoặc nội dung snapshot qua terminal/chat/ticket; hạn chế lưu command chứa thông tin nhạy cảm trong shell history.

### 7.2. Thao tác mẫu

Giả sử file CA/certificate và đường dẫn snapshot đã có sẵn trong một shell tin cậy. **Mọi đường dẫn trong ngoặc nhọn dưới đây là placeholder**, cần thay theo kiến trúc thực tế:

```bash
# Ví dụ cho môi trường tự quản lý có quyền và TLS phù hợp.
# ETCDCTL_API=3 có thể cần ở client etcd cũ; với client hiện đại
# phải đối chiếu tài liệu và phiên bản đang dùng.

etcdctl \
  --endpoints=https://<etcd-endpoint>:2379 \
  --cacert=<path-to-ca.crt> \
  --cert=<path-to-client.crt> \
  --key=<path-to-client.key> \
  snapshot save <secure-backup-dir>/etcd-before-upgrade.db

# Chỉ đọc metadata của snapshot vừa được tạo.
etcdutl snapshot status \
  <secure-backup-dir>/etcd-before-upgrade.db \
  --write-out=table
```

**Lưu ý cú pháp:** Dấu `<...>` thể hiện biến cần thay, không phải đường dẫn hợp lệ để copy-paste nguyên trạng. Với một số bản cũ, cú pháp của `etcdutl`/`etcdctl` khác; phải dùng binary tương thích. Nếu snapshot save trả lỗi hoặc file rỗng, dừng và điều tra, không đánh dấu đã có backup.

Lệnh đọc metadata có thể xác nhận `HASH`, `REVISION`, `TOTAL KEYS` và `TOTAL SIZE` (tên cột tùy phiên bản). **Kiểm tra hash/metadata chưa chứng minh restore thành công**; vẫn cần phục hồi thử vào môi trường cô lập.

### 7.3. Mỗi bản backup cần một manifest vận hành

Lưu thông tin đi kèm trong hệ thống quản lý backup được kiểm soát, ví dụ:

| Trường | Nội dung cần ghi |
|---|---|
 Backup ID | Mã định danh duy nhất, không ghi đè |
 Cluster ID / môi trường | Mã cluster và region/AZ; tránh nhầm staging/prod |
 Thời điểm | UTC timestamp, múi giờ báo cáo và thời điểm change window |
 Version | Kubernetes và etcd version, loại cluster, cách triển khai etcd |
 Snapshot metadata | Hash, revision, kích thước, kết quả lệnh save/status |
 Vị trí lưu | Kho lưu mã hóa, bản sao offsite, retention/immutability |
 Mối liên hệ dữ liệu | Điểm backup của database/PV, thời điểm application quiesce nếu áp dụng |
 Bảo mật | KMS key ID hoặc key custody reference, quyền restore, không lưu secret giá trị rõ |
 Xác minh | Ngày restore drill gần nhất, người thực hiện, thời gian, kết quả |
 Quy trình | Runbook phiên bản nào và thay đổi nào đang được bảo vệ |

Giữ đường kiểm toán đầy đủ: ai chụp, dùng snapshot nào, snapshot có được nhân bản sang nơi phục hồi hay không, và đã xác nhận **đọc được từ hệ thống dùng để restore** chưa.

## 8. Managed Kubernetes và self-managed: quyền kiểm soát khác nhau

| Nhiệm vụ | Cluster self-managed/kubeadm | Managed Kubernetes |
|---|---|---|
 Tạo snapshot etcd trực tiếp | Thường do nhóm vận hành cluster thực hiện với credential etcd | Có thể bị ẩn hoàn toàn; dùng cơ chế backup/control-plane recovery được provider hỗ trợ |
 Kiểm soát control plane/etcd version | Tự quản lý nâng cấp, quorum và data directory | Provider quy định đường nâng cấp và cơ chế HA/khôi phục |
 Sao lưu resource/manifest | Tự thiết kế từ GitOps, API backup, IaC | Vẫn cần; provider không nhất thiết bảo vệ toàn bộ YAML/app configuration |
 Sao lưu PVC/DB | Tùy CSI/backend/DB; cần backup riêng | Cũng cần, theo dịch vụ volume/database và cơ chế backup tương ứng |
 Lấy metadata kiểm chứng | Có thể có `etcdctl`, log/metric và snapshot trong quyền quản trị | Dùng console/API/metric/audit của provider, tùy dịch vụ |
 Phục hồi sau hỏng control plane | Runbook thay member/restore/control-plane bootstrap | Quy trình do nhà cung cấp hỗ trợ; có thể phải tạo cluster mới |

Không suy đoán “provider đã backup” đồng nghĩa có thể chọn khôi phục về **mọi thời điểm** hoặc tự khôi phục **mọi Secret/PVC**. Cần kiểm tra điều khoản tính năng hiện hữu: phạm vi resource, tần suất, retention, region hỗ trợ, quyền truy cập, thời gian khôi phục, chi phí và các ngoại lệ. Trong môi trường managed, hạ cấp Kubernetes/control plane đôi khi không được hỗ trợ: khi đó đường phục hồi khả thi thường là **tạo cluster mới** rồi khôi phục các lớp cấu hình và dữ liệu đã chuẩn bị.

## 9. Backup qua Kubernetes API và GitOps/IaC

Snapshot etcd hỗ trợ phục hồi nguyên trạng của kho trạng thái. **Backup cấp tài nguyên** hoặc GitOps giúp khôi phục chọn lọc, dựng mới một cluster và so sánh drift.

Nguồn cần được lưu và version hóa:

- **GitOps/IaC:** commit/tag, Helm chart version, values, Kustomize overlays, Terraform state, provider config, bootstrap parameters và thông tin provenance của image.
- **Cluster-scoped resources:** Namespace, CRD, ClusterRole/ClusterRoleBinding, StorageClass, PriorityClass, webhook configurations, APIService và cấu hình add-on tương ứng.
- **Namespace-scoped resources:** Deployment, StatefulSet, DaemonSet, Service, Ingress, NetworkPolicy, Role/RoleBinding, ServiceAccount, ConfigMap, Secret và custom resources.
- **Resource ordering:** CRD và conversion webhook/operator cần sẵn sàng trước khi nạp CR; StorageClass/CSI phải sẵn sàng trước khi khôi phục PVC; ingress/Service cần backend Ready.
- **Phiên bản API:** Manifest/CRD đã lưu có thể dùng API version bị loại bỏ trong Kubernetes đích; cần kiểm tra khả năng convert trước khi nâng cấp.

Không dùng `kubectl get all` như một bản backup đầy đủ. Nó **không liệt kê mọi loại resource**; nhiều RBAC resource, Secret, PVC, CRD hoặc custom resource không nằm trong nhóm “all”. Khi export YAML từ API, cần xử lý các trường chỉ dành cho server như `status`, `resourceVersion`, `uid`, `managedFields` và thông tin ephemeral trước khi áp dụng lại. Việc áp dụng hàng loạt output `kubectl get ... -o yaml` trực tiếp lên cluster mới thường phát sinh lỗi hoặc làm sai desired state.

### Kubernetes Secret và encryption-at-rest

Giá trị `data` trong Secret thường chỉ là **base64 encoding**, không phải mật mã bảo vệ khi xuất YAML. Ngay cả khi etcd được mã hóa ở trạng thái lưu trữ, bản export qua Kubernetes API có thể chứa giá trị Secret ở dạng có thể giải mã dễ dàng. Đừng ghi toàn bộ Secret ra stdout rồi đưa lên CI logs hoặc Git repository thường.

Nếu restore một snapshot etcd nhưng **thiếu cấu hình/khoá encryption provider** tương ứng, API Server có thể không đọc được dữ liệu đã mã hóa. Việc xoay khóa KMS trong khi backup còn lưu phiên bản cũ cũng cần kế hoạch giữ khả năng giải mã theo retention. Quản lý khoá và backup Secret theo chính sách bí mật của tổ chức, không lưu key ngay cạnh snapshot không được bảo vệ.

### Backup controller/operator state

Với CRD, CR và operator, backup không chỉ gồm custom resource do người dùng tạo. Operator có thể dùng Secret/ConfigMap riêng, external database, finalizers hoặc remote resources không nằm trong etcd. Dựng lại controller và CR theo thứ tự không đúng có thể gây reconciliation ngoài ý muốn; cần tài liệu restore của từng operator. GitOps là công cụ tái lập desired state, **không bảo đảm sao chép đầy đủ state bên ngoài**.

## 10. PVC, PV và database: nhất quán ứng dụng quan trọng hơn file snapshot

Ứng dụng có trạng thái thường lưu dữ liệu tại PV/PVC, database hoặc hệ thống ngoài cluster. Nâng cấp CSI, StorageClass, Node OS, volume provisioner hay chuyển zone có thể tác động đến chính dữ liệu này.

### 10.1. Chọn cơ chế phù hợp loại dữ liệu

| Loại dữ liệu | Cách bảo vệ điển hình | Kiểm chứng cần làm |
|---|---|---|
 Database giao dịch | Backup native của DB, transaction log/PITR, replica và restore drill | Schema, bảng/dữ liệu, consistency, quyền, thời điểm khôi phục |
 Persistent filesystem | Snapshot/backup backend storage, bản sao ở failure domain độc lập | Restore volume, mount lại, checksum/file integrity, ứng dụng đọc/ghi được |
 Object storage | Versioning, replication, retention/immutability và backup theo dịch vụ | Recover object cũ, quyền decrypt, metadata |
 StatefulSet dùng PVC | Backup dữ liệu của từng volume + danh tính/manifest StatefulSet | Pod ordinal, PVC mapping, topology, ứng dụng/quorum |
 Queue/message broker | Cơ chế snapshot/replication/offset phù hợp của broker | Không mất hoặc nhân đôi message ngoài mức chấp nhận |

`VolumeSnapshot` là Kubernetes API dành cho snapshot volume thông qua **CSI snapshot support**, nếu cluster có snapshot controller, CRD, `VolumeSnapshotClass` và driver hỗ trợ. Một cluster không cài các thành phần đó hoặc backend không hỗ trợ snapshot sẽ không tự có tính năng này.

Ví dụ **manifest minh họa** cho PVC `db-data` ở namespace `demo`, không nên áp dụng trước khi kiểm tra driver/VolumeSnapshotClass và tình trạng database:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: db-pre-upgrade
  namespace: demo
spec:
  volumeSnapshotClassName: <snapshot-class-name>
  source:
    persistentVolumeClaimName: db-data
```

Phần `<snapshot-class-name>` là placeholder cần thay bằng tên thực. Snapshot volume ở một thời điểm có thể chỉ **crash-consistent**, không tự bảo đảm transaction hoặc các file dữ liệu được flush theo cách database yêu cầu. Với database nhiều volume hoặc giao dịch phân tán, phải dùng cơ chế **application-consistent** như backup native, quiesce/flush, orchestration của DB hoặc snapshot group được hỗ trợ thực sự.

### 10.2. Thao tác đọc khi kiểm tra tính sẵn sàng của storage

```bash
kubectl get storageclasses
kubectl -n demo get pvc
kubectl get pv

# Chỉ có kết quả khi các CRD snapshot đã được cài trong cluster.
kubectl get volumesnapshotclasses
kubectl -n demo get volumesnapshots
```

Trạng thái PVC `Bound` không bảo đảm dữ liệu đã được backup. Snapshot có `ReadyToUse=True` cũng chưa chứng minh khôi phục được ứng dụng. Cần test tạo PVC mới từ snapshot hoặc restore theo cơ chế backup đã chọn **trong môi trường cách ly**, chạy kiểm tra dữ liệu và dọn dẹp đúng tài nguyên thử nghiệm.

### 10.3. Nhớ topology và reclaim policy

Một PV block storage có thể chỉ dùng được trong một AZ; việc restore PV/PVC ở zone khác cần driver/backend hỗ trợ hoặc thao tác chuyển dữ liệu. Access mode `ReadWriteOnce` không biến volume thành storage đa cluster. Khi dọn dẹp PVC/PV thử nghiệm, kiểm tra reclaim policy: `Delete` có thể khiến volume backend bị xóa, còn `Retain` giữ dữ liệu để xử lý thủ công. **Không xóa PVC/PV thật hoặc đổi reclaim policy để thử backup**.

## 11. Chiến lược phối hợp backup khi một thay đổi ảnh hưởng nhiều lớp

Khi thay control plane, CNI hoặc storage, các lớp thay đổi có thể làm nhau không tương thích. Ví dụ snapshot etcd ở thời điểm `T1` giữ các đối tượng PVC/Pod mới hơn, nhưng backup database gần nhất ở `T0` hoặc snapshot volume từ trước lúc đổi schema. Nếu phục hồi mỗi lớp về một thời điểm tùy tiện, ứng dụng có thể chạy với metadata khác trạng thái dữ liệu.

```text
T0: backup ứng dụng/DB có transaction log và restore point kiểm chứng
T1: snapshot etcd + inventory/Git commit + xác nhận storage backup
T2: bắt đầu nâng cấp/đổi cấu hình
T3: lỗi xuất hiện
T4: quyết định roll-forward, rollback config hay restore được cho phép
T5: xác minh API, controller, storage, dữ liệu và request nghiệp vụ
```

Trong hệ thống có dữ liệu ghi liên tục, không nên hứa **atomic snapshot xuyên etcd và DB** nếu không có cơ chế phối hợp chuyên biệt. Hãy xác định **recovery consistency point**, phiên bản schema và cách reconcile giữa Kubernetes state với application state. Có thể cần khóa thay đổi schema, tạm dừng write trong cửa sổ ngắn hoặc dùng PITR để chọn điểm khôi phục phù hợp.

## 12. Lưu bản backup ở đâu để không mất cùng cluster?

Một bản snapshot chỉ nằm trên cùng Node/control-plane disk có nguy cơ mất cùng sự cố cần phòng vệ. Backup phải được thiết kế theo rủi ro:

1. **Độc lập failure domain:** bản sao ở vùng lưu trữ khác Node/AZ; khi có yêu cầu DR region, cần bản sao phù hợp ngoài region và khả năng đọc tại nơi dự phòng.
2. **Mã hóa:** dữ liệu khi truyền và khi lưu, quản lý khóa riêng, thử quyền decrypt từ môi trường phục hồi.
3. **Quyền tối thiểu:** chỉ nhóm backup được ghi; quyền restore có kiểm soát; không cho mọi pipeline truy cập plaintext Secret hoặc snapshot etcd.
4. **Retention:** giữ nhiều mốc thời gian; tính thời gian phát hiện lỗi âm thầm (ví dụ một CRD bị xóa trước khi đội vận hành phát hiện) để chọn thời gian lưu phù hợp.
5. **Bất biến/ chống xóa:** dùng object lock/immutable backup hoặc cơ chế bảo vệ tương đương khi phù hợp; giữ bản sao ngoài đường IAM của hệ thống có thể bị xâm phạm.
6. **Integrity:** kiểm tra checksum, kích thước, metadata và khả năng tải xuống/giải mã.
7. **Khả năng khôi phục:** artifact, binary, CA/KMS và hướng dẫn restore phải có sẵn ngay cả khi API cluster hoặc GitOps chính không hoạt động.

**Nguyên tắc nhiều bản sao và nhiều failure domain** có thể hữu ích, nhưng số lượng bản sao không thay thế test restore. Backup có mã hóa mà khóa giải mã đã mất cũng tương đương không thể dùng.

## 13. Chuẩn bị rollback khác với chuẩn bị restore

Trước một change window, xác định rõ **đường quay lại** nào thực sự được hỗ trợ.

| Thay đổi | Rollback khả thi thường gặp | Khi nào cần restore hoặc rebuild? |
|---|---|---|
 Deployment image/config | Quay về image digest/manifest đã biết tốt nếu API/schema tương thích | Khi thay đổi đã ghi dữ liệu hoặc schema không tương thích |
 Helm release / operator | `helm rollback` hoặc manifest pin version trong giới hạn của chart/operator | Nếu CRD, finalizer hoặc state đã bị đổi không thể đảo ngược |
 Admission webhook | Khôi phục cấu hình và backend version đã xác minh | Nếu policy thay đổi làm trạng thái bị mất hoặc API không còn xử lý được |
 Control plane version | Theo **upgrade/downgrade support** của distro/provider, thường ưu tiên sửa/roll-forward | Khi control plane/etcd state hỏng hoặc không còn đường rollback an toàn |
 etcd membership | Sửa/kết nối lại member hoặc thay member khi còn quorum theo runbook | Mất đa số vĩnh viễn, hỏng dữ liệu hoặc cần khôi phục trạng thái |
 Storage/CSI/schema dữ liệu | Phiên bản tương thích và data migration đã có đường quay lại | Khi dữ liệu bị hỏng/xóa hoặc cần khôi phục volume/DB |

**Một snapshot trước nâng cấp không cấp phép tự động downgrade Kubernetes.** Khôi phục etcd về revision cũ khi API Server/controllers đã quan sát revision mới có thể làm client watch/informer không đồng bộ. Distro/provider có yêu cầu riêng về **revision bump, marking compaction, version compatibility và bootstrap** khi restore; cần dùng đúng runbook đã thử trên phiên bản mục tiêu.

## 14. Phương án phục hồi etcd/control plane: các nhánh quyết định

```mermaid
flowchart TD
    A["Thay đổi thất bại / API gặp lỗi"] --> B["Thu bằng chứng: API, etcd,<br/>network, webhook, storage, version"]
    B --> C{"State etcd còn lành<br/>và còn quorum?"}
    C -->|"Có"| D["Ưu tiên sửa thành phần lỗi<br/>hoặc roll-forward/rollback được hỗ trợ"]
    C -->|"Không"| E{"Có thể khôi phục quorum<br/>bằng member/network hiện hữu?"}
    E -->|"Có"| F["Khôi phục peer, disk, Node,<br/>theo runbook membership"]
    E -->|"Không hoặc state không cứu được"| G["Kích hoạt DR: snapshot/restore<br/>hoặc dựng cluster mới có kiểm soát"]
    D --> H["Xác minh API write/read,<br/>reconcile, PVC/DB, SLO"]
    F --> H
    G --> I["Kiểm tra snapshot, encryption key,<br/>revision, control plane compatibility"]
    I --> J["Cô lập đường cũ và restore<br/>trong miền được kiểm soát"]
    J --> H
```

### 14.1. Khi etcd còn khỏe

Nếu control plane upgrade lỗi vì admission webhook, certificate, network plugin hoặc cấu hình kube-apiserver nhưng **etcd còn quorum**, có thể sửa thành phần bị lỗi và giữ nguyên state. Đây thường là đường ít làm mất cập nhật hơn so với nạp snapshot cũ.

Đọc metrics/log để tìm nguyên nhân: `/readyz`, API request latency/error, etcd leader/quorum/disk, webhook timeout, scheduler/controller status. Không chọn restore chỉ vì một lệnh `kubectl` timeout.

### 14.2. Khi một vài member lỗi nhưng còn quorum

Ở cluster 3 voting member, mất một member vẫn còn 2/3 và có thể ghi. Ưu tiên phục hồi hoặc thay thế member lỗi **từng bước**, xác minh membership và không tắt member khỏe còn lại. Backup vẫn quan trọng, nhưng restore toàn cụm khi có thể khôi phục member thường tạo rủi ro không cần thiết.

### 14.3. Khi mất đa số hoặc hỏng trạng thái

Nếu không thể khôi phục quorum bằng member hiện hữu, cần kích hoạt DR. Với etcd v3 hiện đại, `etcdutl snapshot restore` là công cụ thường dùng để tạo lại data directory từ snapshot theo tài liệu phiên bản. Một quy trình restore được phê duyệt thường phải giải quyết:

- Quyết định snapshot **đúng cluster, thời điểm, version và tính toàn vẹn**.
- Dừng/độc lập các member/endpoint cũ để không tạo **split-brain**.
- Chuẩn bị host, TLS, tên member, peer URL, token/initial cluster topology và data directory đúng thiết kế.
- Bảo đảm API Server có thể giải mã Secret trong snapshot bằng cấu hình encryption/KMS phù hợp.
- Giải quyết **revision bump và mark-compacted** nếu runbook Kubernetes/etcd yêu cầu để các informer/watch không dựa vào revision đã bị quay lui.
- Đối chiếu API, controller, webhook/CRD, CSI/PV và ứng dụng sau restore; có thể cần tạo lại những đối tượng phát sinh sau điểm snapshot.

Không dùng thao tác `--force-new-cluster`, xóa data directory hay thay membership theo mẹo ngắn trên internet trong môi trường production. Nếu nền tảng managed, quy trình khôi phục có thể là mở ticket provider hoặc tạo cluster mới từ backup được hỗ trợ.

## 15. Kiểm thử restore trong môi trường cô lập

**Có snapshot không đồng nghĩa có backup sử dụng được.** Cần diễn tập restore đủ thường xuyên, đặc biệt trước những lần nâng cấp lớn hoặc sau khi thay đổi pipeline backup, KMS, CSI, database.

Một restore drill có thể gồm:

1. Tạo môi trường **tách biệt** về cluster identity, network, DNS, namespace và credentials, ngăn workload thử nghiệm gọi nhầm dịch vụ sản xuất hoặc xử lý job thật.
2. Lấy snapshot từ **kho backup chính thức**, giải mã bằng đúng quyền của đội DR; ghi nhận thời gian tải xuống và hash.
3. Phục hồi etcd/control plane hoặc dựng cluster từ cấu hình đã pin theo runbook; xác minh leader/quorum, API Server readiness và quyền truy cập.
4. Nạp CRD/operator/RBAC/manifest theo thứ tự; kiểm tra admission và APIService hoạt động, tránh để controller thử nghiệm thao tác tài nguyên production.
5. Khôi phục database/PVC/volume từ đúng recovery point; chạy kiểm tra tính toàn vẹn, row count/checksum, migration/schema và quyền truy cập.
6. Kiểm tra Deployment/StatefulSet đạt Available/Ready, Service/Ingress có endpoint; thử request nghiệp vụ giả lập để xác nhận chứ không dừng ở việc Pod `Running`.
7. Đo RTO/RPO thực tế, so sánh với mục tiêu; ghi phần thiếu, cập nhật runbook và diễn tập lại sau khi sửa.
8. Dọn đúng tài nguyên môi trường thử nghiệm, bảo đảm không xóa dữ liệu/backup thật.

Một snapshot có thể vượt qua bước kiểm tra hash nhưng thất bại ở bước 3 vì thiếu certificate/KMS, hoặc vượt qua bước 3 nhưng ứng dụng không hoạt động ở bước 5 vì dữ liệu PVC chưa từng được backup.

### Bằng chứng tối thiểu sau restore

| Nhóm | Xác minh |
|---|---|
 Etcd/control plane | Member/quorum/leader, API read và **safe write**, metrics latency/error |
 Kubernetes objects | Namespace, CRD/CR, RBAC, Secret giải mã, webhook, controllers |
 Workload | `spec.replicas`/available replicas, Pod Ready, Service endpoints |
 Storage | PV/PVC Bound đúng, volume mount, database health, dữ liệu kiểm thử |
 Phụ thuộc | KMS/registry/DNS/identity/network từ môi trường phục hồi |
 Ứng dụng | End-to-end success rate, lỗi, latency, nghiệp vụ thử nghiệm |
 Vận hành | Backup ID, restore duration, RPO/RTO thực đo, quyết định và lỗi gặp |

## 16. Checklist preflight cho một change window

Sử dụng checklist này trong ticket/PR triển khai, điền người chịu trách nhiệm và bằng chứng; không đánh dấu đạt dựa trên giả định.

- [ ] **Phạm vi thay đổi:** thành phần, version trước/sau, API/CRD, CNI/CSI và phụ thuộc được liệt kê.
- [ ] **Tương thích:** version skew, deprecated APIs, Helm/operator, admission webhook, storage và cluster-autoscaler đã được kiểm tra.
- [ ] **Sức khỏe nền:** API Server/etcd còn quorum và ổn định; Node Ready, PDB, replica và SLO ở mức chấp nhận.
- [ ] **Backup state:** snapshot etcd hoặc cơ chế provider tương ứng tồn tại, hash/metadata được xác minh và backup ID đã ghi.
- [ ] **Backup config:** Git commit/tag, Helm chart/values, IaC state và artifact version có thể truy xuất.
- [ ] **Backup dữ liệu:** database/PVC/snapshot/log có recovery point rõ, đã thử restore tương thích với thay đổi.
- [ ] **Bảo mật và khóa:** quyền đọc backup, KMS/decryption keys, certificate, Secret custody và bản sao offsite sẵn sàng.
- [ ] **Kế hoạch phục hồi:** đã chọn roll-forward/rollback/restore theo điều kiện, ghi hạn chế downgrade và ảnh hưởng dữ liệu.
- [ ] **Diễn tập:** restore drill gần nhất đủ tương đồng với môi trường đích, RTO/RPO thực tế đạt yêu cầu.
- [ ] **Change control:** maintenance window, người phê duyệt, on-call, tín hiệu dừng và trách nhiệm quyết định đã rõ.
- [ ] **Phương án theo dõi:** dashboard API, workload, storage, traffic, alert và synthetic checks sẵn sàng.
- [ ] **Điểm dừng:** xác định khi nào ngừng rollout và cách bảo toàn trạng thái để đánh giá tiếp.

Một trường “No/Unknown” ở quyền decrypt, dữ liệu ứng dụng chưa có bản phục hồi hay quorum đang suy giảm thường là **lý do hoãn thay đổi rủi ro cao**, trừ khi có phương án giảm thiểu được chấp nhận ở đúng cấp trách nhiệm.

## 17. Runbook mẫu trước, trong và sau nâng cấp

### Trước nâng cấp (T-1 ngày đến T-0)

1. Thu inventory, cluster version, health, API extensions, storage class và workload baseline; ghi các bất thường đang tồn tại.
2. Xác nhận kho backup, credential khôi phục và quyền truy cập của người sẽ trực ca. Backup có sẵn nhưng đội DR không truy cập được cũng là blocker.
3. Chạy lần sao lưu theo kế hoạch: snapshot etcd/provider, dữ liệu DB/PVC, config/manifest và artifact. Ghi thời điểm, revision/hash, backup ID, retention.
4. Kiểm tra restore drill gần nhất, tiêu chí rollback, compatibility và người quyết định.
5. Chốt change window; không trộn upgrade control plane với migration DB hoặc đổi CNI/CSI lớn nếu có thể tách thành các giai đoạn độc lập.

### Trong nâng cấp

1. Chỉ thay đổi **một miền rủi ro mỗi lần** theo thứ tự nâng cấp được distro/provider hỗ trợ.
2. Theo dõi API Server/etcd health, webhook, scheduler/controller, Pod Ready, storage, ingress và SLO.
3. Giữ backup và thông tin đầu vào ở kho độc lập, tránh ghi đè snapshot “trước thay đổi” bằng snapshot được tạo sau khi đã phát sinh lỗi.
4. Nếu lỗi vượt ngưỡng, dừng làn triển khai tiếp theo; phân loại lỗi và chọn roll-forward/rollback có căn cứ. Không kích hoạt restore vì áp lực thời gian khi etcd state vẫn lành.
5. Nếu cần DR, thực hiện theo runbook đã diễn tập; ghi mốc thời gian và mọi thao tác ảnh hưởng dữ liệu.

### Sau nâng cấp

```bash
kubectl config current-context
kubectl version
kubectl --request-timeout=10s get --raw='/readyz?verbose'
kubectl get nodes

# Ví dụ namespace demo; thay bằng workload thiết yếu.
kubectl -n demo get deployments,statefulsets
kubectl -n demo get pods -o wide
kubectl -n demo get pvc
kubectl -n demo get events --sort-by=.lastTimestamp
```

Tiếp tục xác minh hoạt động tạo/sửa đối tượng **kiểm thử an toàn**, rollout controller, HPA, pod scheduling, Service endpoints, dữ liệu giao dịch và tỷ lệ lỗi người dùng. Khi môi trường đạt tiêu chí ổn định, ghi post-change baseline, cập nhật version/artifact và thiết lập lịch backup mới nếu version/storage path thay đổi.

## 18. Ba tình huống mẫu cần quyết định đường phục hồi

### Tình huống A — API lỗi sau cập nhật webhook, etcd còn khỏe

**Hiện tượng:** `kubectl get` trả nhanh, một số lệnh `apply` báo timeout khi gọi validating webhook. Metric etcd ổn, quorum còn đủ.

**Quyết định:** Ưu tiên khôi phục webhook Service, EndpointSlice, TLS hoặc backend; sửa policy theo quy trình. **Không** restore etcd chỉ vì một nhóm thao tác bị admission chặn. Restore snapshot có thể làm mất các thay đổi hợp lệ sau điểm backup mà vẫn không khắc phục được lỗi mạng tới webhook.

**Xác minh:** yêu cầu mutating thành công và policy deny vẫn hoạt động; Deployment/Service đạt trạng thái tốt.

### Tình huống B — nâng cấp control plane thất bại, cụm còn 2/3 etcd

**Hiện tượng:** Trong cluster tự quản lý có ba voting member, một member lỗi do disk. Hai member còn lại có leader và ghi được, nhưng nhóm vận hành chuẩn bị reboot thêm một control-plane Node.

**Quyết định:** Dừng bảo trì tiếp theo. Nếu reboot làm mất thêm một voting member, cluster có thể mất quorum. Phục hồi/thay thế member lỗi theo runbook trước, kiểm tra backup và quorum, rồi mới tiếp tục nâng cấp từng bước.

**Xác minh:** membership đúng, leader ổn, API write/read tốt, metrics disk/network ổn định và không còn tác vụ reconcile bị kẹt.

### Tình huống C — snapshot etcd tốt nhưng database chưa được backup

**Hiện tượng:** Toàn bộ cluster bị xóa nhầm. Snapshot etcd vừa được kiểm tra hash; Git có đầy đủ Helm values. Tuy nhiên StatefulSet dùng PVC chứa database và chỉ có snapshot volume từ một tuần trước.

**Quyết định:** Không tuyên bố đã đáp ứng RPO của database. Có thể dựng lại Kubernetes state, nhưng **dữ liệu giao dịch mới hơn điểm volume backup có nguy cơ mất**. Cần đánh giá replication, transaction logs, backup native của DB và khả năng khôi phục từ nhà cung cấp, sau đó báo phạm vi dữ liệu chưa cứu được.

**Xác minh:** khôi phục dữ liệu về điểm rõ ràng, chạy kiểm tra integrity và nghiệp vụ; ghi RPO/RTO thực tế, sửa chiến lược backup.

## 19. Lỗi thường gặp khi chuẩn bị backup/restore

| Hiểu lầm hoặc thao tác | Vấn đề | Cách làm đúng |
|---|---|---|
 “Đã bật HA etcd nên không cần backup.” | Quorum/replication không bảo vệ xóa nhầm hoặc mất đa số vĩnh viễn | Snapshot có retention và restore drill |
 “`kubectl get all -A -o yaml` là full backup.” | Không bao phủ mọi resource, không chứa PV data và có vấn đề metadata/runtime | GitOps + resource backup toàn diện + backup dữ liệu |
 “File snapshot có dung lượng khác 0 nghĩa là restore được.” | Có thể thiếu key, sai version, file hỏng hoặc quy trình bootstrap không đầy đủ | Kiểm tra metadata, checksum, restore cô lập và ứng dụng |
 “PVC Bound nghĩa là có backup.” | Chỉ phản ánh volume đang được bound, không cho thấy điểm phục hồi | Kiểm tra backup/snapshot/DB restore cụ thể |
 “VolumeSnapshot luôn application-consistent.” | File/transaction có thể đang ghi dở | Backup native DB, quiesce/transaction log hoặc cơ chế consistency |
 “Chỉ cần quay lại image kube-apiserver cũ.” | Version skew, API/CRD/etcd state có thể không tương thích | Theo đường upgrade/rollback được hỗ trợ |
 “Restore snapshot etcd lên cluster đang chạy là rollback an toàn.” | Revision lùi, caches/watch không nhất quán, có thể mất state mới | Runbook restore đầy đủ, cô lập, xử lý revision và kiểm tra |
 “Backup mã hóa là an toàn dù không quản lý khóa.” | Thiếu khóa làm không thể decrypt; quyền quá rộng làm lộ Secret | Quản lý KMS/key custody và diễn tập quyền restore |
 “Backup cùng Node/region là đủ.” | Sự cố cùng failure domain làm mất cả bản backup | Bản sao offsite/cross-region theo yêu cầu DR |
 “Replica DB là backup.” | Có thể nhân bản thao tác xóa hoặc dữ liệu hỏng | Backup lịch sử, PITR, immutability và restore drill |
 “Manifest giống nhau thì cluster phục hồi giống nhau.” | Thiếu CNI/CSI, CRD, operator, registry, secret, KMS, external services | Tái lập toàn bộ dependency và thứ tự restore |
 “Khôi phục xong khi `kubectl get pods` hiện Running.” | Có thể thiếu dữ liệu, readiness, endpoint, traffic | Kiểm tra SLO và luồng nghiệp vụ end-to-end |

## 20. Bài tập tự kiểm tra

**1.** Cluster có ba voting member etcd, mỗi member ở một AZ. Một AZ mất, hai member còn lại liên lạc được. Có cần restore etcd ngay không?  
**Đáp án:** Chưa. Quorum 2/3 còn đủ; ưu tiên ổn định, khôi phục/thay member mất theo runbook và ngừng bảo trì có thể làm mất thêm member. Snapshot là bảo hiểm cho tình huống xấu hơn.

**2.** Đã có snapshot etcd được tạo 5 phút trước nâng cấp nhưng database nằm trên PVC không được snapshot. Những dữ liệu nào có thể khôi phục từ etcd?  
**Đáp án:** Kubernetes API state trong etcd, gồm object, config và metadata tại điểm backup; **không** gồm dữ liệu file/database trong PVC. RPO của DB chưa được chứng minh.

**3.** Một cluster managed không cho truy cập `etcdctl`. Có nghĩa đội vận hành không thể chuẩn bị backup?  
**Đáp án:** Không. Phải xác định cơ chế provider hỗ trợ, backup cấp resource, GitOps/IaC và backup dữ liệu ứng dụng. Đánh giá RPO/RTO và thử restore theo khả năng thật của nền tảng.

**4.** Vì sao không thể coi việc copy Secret ra YAML rồi commit vào Git thường là phương án backup an toàn?  
**Đáp án:** Secret `data` thường chỉ base64; có thể giải mã dễ dàng. Cần backup mã hóa, phân quyền chặt và quản lý khóa theo chính sách.

**5.** Một snapshot etcd báo hash và revision hợp lệ. Bước nào còn thiếu để khẳng định sử dụng được?  
**Đáp án:** Thử restore trong môi trường cô lập với version, certificate/KMS, membership và kiểm tra API/controllers/ứng dụng cùng dữ liệu liên quan.

**6.** Sau khi upgrade API Server, operator dùng CRD đã bị xóa khỏi phiên bản Kubernetes mới. Có thể chỉ `helm rollback` là chắc chắn khôi phục không?  
**Đáp án:** Không. Cần kiểm tra API version compatibility, conversion webhook, CRD/operator schema và đường downgrade/roll-forward được hỗ trợ.

**7.** Tại sao DR có hai cluster ở hai region vẫn có thể thất bại dù backup hoàn chỉnh?  
**Đáp án:** Có thể thiếu KMS keys, DNS/global routing, registry, identity, quota hoặc quyền restore ở region dự phòng; cần kiểm tra toàn bộ dependency và RTO/RPO thực.

**8.** Một team chỉ giữ bản backup mới nhất. Một lỗi xóa dữ liệu âm thầm xảy ra ba ngày trước khi phát hiện, bản backup mới đã chứa dữ liệu bị xóa. Thiếu điều gì?  
**Đáp án:** Retention nhiều điểm, immutability và khả năng tìm recovery point trước khi lỗi xảy ra; replication/snapshot mới nhất không thay thế lịch sử.

## 21. Ghi nhớ khi vận hành

- **Backup Kubernetes gồm nhiều lớp:** etcd/state API, GitOps/IaC, Secret/khóa, PVC/database và phụ thuộc ngoài cluster.
- **Snapshot được tạo thành công chưa phải chứng minh phục hồi.** Cần có hash/metadata, quyền decrypt và restore drill hoàn chỉnh trong môi trường cô lập.
- **RTO/RPO là yêu cầu nghiệp vụ**; phải tính cả thời gian phát hiện, ra quyết định, dựng hạ tầng, nạp dữ liệu, xác minh và chuyển traffic.
- **Quorum/HA không thay thế backup**; replication có thể sao chép cả lỗi. Khi etcd còn lành, ưu tiên sửa thành phần gây lỗi trước khi nghĩ đến nạp state cũ.
- **Restore etcd có rủi ro revision, version, watch cache và encryption.** Dùng quy trình đúng phiên bản, cô lập member cũ và không tự ý downgrade control plane.
- **Điểm kết thúc là dịch vụ vận hành được**, từ API Server và controller đến Pod, Service, dữ liệu ứng dụng và SLO; không dừng ở trạng thái Pod Running.

### Tham khảo chính thức

- [Kubernetes — Operating etcd clusters](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/)
- [Kubernetes — Backup an etcd cluster](https://kubernetes.io/docs/tasks/administer-cluster/configure-upgrade-etcd/#backing-up-an-etcd-cluster)
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)
- [Kubernetes — Encryption at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/)
- [etcd — Disaster recovery](https://etcd.io/docs/v3.6/op-guide/recovery/)
- [etcd — Maintenance](https://etcd.io/docs/v3.6/op-guide/maintenance/)
