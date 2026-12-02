# Tái tạo hạ tầng, phục hồi workload và xác minh ứng dụng theo thứ tự

> **Chương:** Sao lưu và phục hồi
>
> **Phạm vi module:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling. Thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo nguyên tắc trạng thái mong muốn và vận hành an toàn.

## 1. Vì sao phục hồi phải theo thứ tự?

Sau một sự cố nghiêm trọng, việc có sẵn bản sao YAML hoặc một bản sao lưu etcd **chưa đồng nghĩa với khả năng phục hồi dịch vụ**. Workload cần một cluster chạy được, scheduler cần node có tài nguyên, Pod cần CNI và DNS, ứng dụng có trạng thái cần dữ liệu nhất quán, còn luồng truy cập từ người dùng cần Service, ingress/gateway, chứng chỉ và đường mạng hoạt động.

Nếu khôi phục Deployment trước khi StorageClass/CSI khả dụng, Pod có thể bị kẹt tại `Pending` vì PVC không bind được. Nếu đưa lưu lượng vào trước khi phục hồi database, Pod có thể `Ready` nhưng các API nghiệp vụ trả lỗi. Nếu đồng thời để GitOps, HPA hoặc controller tự động reconcile khi đang khôi phục một snapshot cũ, trạng thái có thể thay đổi ngoài kế hoạch.

Sau bài này, người học có thể:

1. Thiết kế runbook DR (disaster recovery) theo **phụ thuộc kỹ thuật** từ hạ tầng, control plane, nền tảng, dữ liệu đến workload và truy cập người dùng.
2. Phân biệt tái tạo hạ tầng bằng IaC, khôi phục tài nguyên Kubernetes từ manifest/backup, khôi phục trạng thái etcd, và khôi phục dữ liệu ứng dụng/PVC.
3. Xác định RPO, RTO, điểm khôi phục, thứ tự ưu tiên dịch vụ và cơ chế ngăn hệ thống cũ ghi dữ liệu cạnh tranh.
4. Tổ chức các điểm kiểm tra (gates) sau mỗi giai đoạn: API, Node/CNI/CSI, quyền, dữ liệu, readiness, request thực và dữ liệu nghiệp vụ.
5. Diễn tập phục hồi một workload stateless trong namespace riêng, quan sát lỗi nếu áp dụng sai thứ tự và ghi bằng chứng hoàn tất.

**Phạm vi thực hành:** Chỉ diễn tập trên cluster dùng cho kiểm thử. Các ví dụ thay đổi cấu hình phục hồi toàn cluster, etcd hoặc storage bên dưới là **runbook khái niệm**, không phải lệnh áp dụng trực tiếp lên production. Việc khôi phục đầy đủ control plane, dữ liệu có trạng thái và định tuyến public đòi hỏi kế hoạch riêng cho bản Kubernetes/CNI/CSI, nhà cung cấp và ứng dụng cụ thể.

## 2. Xác định cần phục hồi *cái gì* trước khi chọn công cụ

### 2.1. Các lớp trạng thái khác nhau

| Lớp cần bảo vệ | Ví dụ | Nguồn tái tạo/khôi phục | Điều bản sao này không bảo đảm |
|---|---|---|---|
| Hạ tầng bên ngoài Kubernetes | VPC/subnet, firewall, IAM, DNS, load balancer, node pool, KMS | Terraform/OpenTofu hoặc IaC tương đương, backup cấu hình nhà cung cấp | Không có dữ liệu database hoặc trạng thái PVC |
| Control plane và cluster metadata | API resources, RBAC, ConfigMap, Secret, CRD, trạng thái controller | Bản sao lưu etcd nếu tự quản; công cụ backup Kubernetes phù hợp với managed/self-managed | Thường **không chứa dữ liệu bên trong volume/PV** |
| Desired state của workload | Namespace, Deployment, Service, HPA, policy, Helm release | GitOps repo, manifest đã phiên bản hóa, Helm chart/values, release artifact | Không tự chứa Secret runtime hoặc dữ liệu ứng dụng nếu được quản lý ngoài Git |
| Dữ liệu trạng thái | Database, object store, PVC, message broker, index cần giữ | Backup nhất quán ứng dụng, snapshot volume/CSI, PITR, backup của dịch vụ managed | Không tự bảo đảm schema/version tương thích với app |
| Khóa và danh tính | Secrets, chứng chỉ, KMS keys, external-secrets, workload identity | Secret manager, PKI, KMS và quy trình cấp lại/quay vòng | Bản restore có thể vô dụng nếu mất khóa giải mã hoặc IAM |
| Dịch vụ nền | CNI, CoreDNS, CSI, ingress controller, cert-manager, metrics, GitOps | Manifest/operator/Helm/IaC phù hợp phiên bản | Không thay thế kiểm thử end-to-end từ bên ngoài |

**Lưu ý quan trọng về etcd:** Snapshot etcd lưu trạng thái control plane tại thời điểm chụp, nhưng không phải “bản sao lưu cả cluster”. PVC/PV chỉ có metadata như spec, binding và tham chiếu; dữ liệu block/file thực tế phụ thuộc storage backend và cơ chế sao lưu riêng. Với managed Kubernetes, người dùng có thể không được phép truy cập trực tiếp etcd và phải dùng khả năng backup/restore chính thức của nhà cung cấp hoặc backup ở cấp resource/application.

### 2.2. RPO, RTO và thời điểm khôi phục

- **Recovery Point Objective (RPO):** lượng dữ liệu tối đa có thể mất tính theo thời gian. RPO 15 phút nghĩa là chiến lược backup/replication phải hỗ trợ điểm khôi phục phù hợp, chưa phải lời cam kết nếu chưa diễn tập.
- **Recovery Time Objective (RTO):** khoảng thời gian mục tiêu để khôi phục chức năng được định nghĩa. RTO phải tính **toàn bộ chuỗi** từ phát hiện sự cố, quyết định failover, khởi tạo hạ tầng đến xác minh ứng dụng và mở lưu lượng.
- **Recovery Point/Recovery Time thực tế:** đo trong lần diễn tập hay sự cố; có thể lớn hơn mục tiêu do dung lượng data, dependency, tốc độ khởi động và thao tác thủ công.
- **Recovery order:** thứ tự phục hồi dựa trên graph phụ thuộc, business criticality và khả năng chạy suy giảm có kiểm soát. Không nhất thiết mọi Service phải hoạt động trước khi một dịch vụ thiết yếu có thể nhận traffic.

Ví dụ: Hệ thống A cần khôi phục ở mức RTO 60 phút, RPO 15 phút. Bản backup hằng ngày không đáp ứng mục tiêu RPO dù khôi phục cluster mất 10 phút. Ngược lại, có PITR đến gần thời điểm sự cố nhưng cần 3 giờ để tái tạo hạ tầng cũng không đáp ứng RTO.

### 2.3. Quy tắc theo phụ thuộc

Một luồng phục hồi tham khảo:

```mermaid
flowchart TD
    D["Xác định phạm vi sự cố và điểm khôi phục"] --> I["Tái tạo hạ tầng: network, IAM, node, DNS nền"]
    I --> C["Control plane / API / etcd hoặc cluster managed"]
    C --> P["Nền tảng: CNI, DNS, CSI, admission, controllers"]
    P --> R["Tiền đề tài nguyên: CRDs, namespaces, RBAC, secrets, policy"]
    R --> V["Storage và dữ liệu: PVC, database, PITR"]
    V --> W["Workload: backend, workers, frontend"]
    W --> E["Service, ingress/gateway, certificates, external DNS"]
    E --> T["Kiểm thử app và dữ liệu theo đường người dùng"]
    T --> O["Mở traffic có kiểm soát và theo dõi"]
    T -->|Không đạt| F["Phân tích, sửa hoặc khôi phục lại điểm nhất quán"]
    F --> T
```

Đây là **thứ tự logic**, không phải yêu cầu chạy mọi bước nối tiếp tuyệt đối. Có thể phục hồi độc lập song song khi không có phụ thuộc (ví dụ network ở các zone hoặc các database không liên quan), nhưng mỗi nhánh phải đạt gate trước khi workload phụ thuộc chạy.

Đối với một hệ thống nhiều tier:

```text
Cluster/Node/CNI/CSI
  ├─ DNS + Service discovery
  ├─ Namespace + policy + ServiceAccount + Secret
  ├─ Database / storage có trạng thái (kiểm chứng dữ liệu)
  │    └─ API/backend
  │         └─ Worker/consumer + frontend
  └─ Ingress / TLS / external DNS
       └─ Synthetic test → mở traffic
```

Trong một số ứng dụng, Worker/consumer **phải được giữ tạm dừng** cho đến khi database và queue cùng nhất quán; nếu khởi chạy sớm, worker có thể tiêu thụ message và ghi dữ liệu trùng. Thứ tự cụ thể phải được thiết kế cùng chủ sở hữu ứng dụng.

## 3. Preflight trước khi phục hồi

### 3.1. Xác định loại tình huống

| Tình huống | Phạm vi cần phục hồi | Điều cần tránh |
|---|---|---|
| Deployment/namespace bị xóa nhầm | Resource trong namespace; Secret, ConfigMap, PVC và data nếu bị ảnh hưởng | Rebuild toàn cluster khi API/nền tảng vẫn tốt |
| Node pool lỗi nhưng control plane khỏe | Node/network/storage attachment, reschedule workload | Restore etcd không cần thiết |
| Mất cluster/control plane | Tạo cluster mới hoặc phục hồi control plane theo thủ tục nhà cung cấp; sau đó resource và dữ liệu | Hai control plane cùng ghi vào một backend storage không tương thích |
| Mất dữ liệu database/PV | Khôi phục điểm dữ liệu nhất quán, schema, quyền, workload liên quan | Chỉ apply lại Deployment và cho rằng data đã được khôi phục |
| Mất zone/region | Tái tạo network/IAM/cluster và nguồn dữ liệu có thể truy cập từ vùng thay thế; chuyển traffic | Cập nhật DNS/LB trước khi xác minh ứng dụng |
| Sự cố do bản deploy/schema mới | Rollback ứng dụng hoặc restore data tương thích sau đánh giá | Chạy app version cũ trên schema không thể rollback |

**Quyết định đầu tiên:** Đây là phục hồi trong cluster còn hoạt động, hay dựng cluster mới? Đừng restore snapshot toàn control plane chỉ vì một Deployment bị xóa; điều đó có thể làm mất các thay đổi hợp lệ được thực hiện sau thời điểm snapshot.

### 3.2. Bảng kiểm dữ liệu, bảo mật và quyền sở hữu

Trước khi bất kỳ thành phần nào ghi dữ liệu, người chỉ huy phục hồi cần xác nhận:

1. **Mốc thời gian:** sự cố bắt đầu khi nào, lựa chọn điểm khôi phục nào, backup có hoàn tất/kiểm tra integrity hay không; log có timezone rõ ràng.
2. **Nguồn backup:** bản sao off-cluster/off-site truy cập được, có checksum/inventory, định dạng và phiên bản tương thích; không chỉ nhìn trạng thái “backup completed”.
3. **Bảo mật:** bản sao mã hóa, KMS key/Secret manager và quyền truy cập có sẵn; tài khoản thao tác được cấp tối thiểu cần thiết; không in giá trị Secret vào log biên bản.
4. **Ngăn split-brain:** hệ thống cũ, job/consumer, controller hoặc ứng dụng có khả năng ghi cùng dữ liệu đã được cô lập/fence hoặc xác nhận không thể hoạt động. Đây là điều kiện bắt buộc trước khi cho hệ mới ghi dữ liệu.
5. **Thành phần ngoài cluster:** database managed, object storage, DNS, IAM, registry, cert, provider quota, webhook và các endpoint nhà cung cấp có còn dùng được không.
6. **Đường quay lui:** điều kiện dừng, người quyết định mở traffic, cách quay lại trạng thái an toàn và lưu log trước khi can thiệp.

Ghi lại phiên bản backup, Kubernetes version, API versions/CRDs, phiên bản CNI/CSI, chart/operator, schema của database và artifact/image digest. Backup của một cluster cũ có thể chứa resource API hoặc CRD không còn được hỗ trợ trên bản Kubernetes mới.

### 3.3. Kiểm tra khả năng vận hành (nếu API server còn truy cập được)

Trong Bash/WSL với `kubectl` đã được cấu hình, các lệnh **chỉ đọc** sau giúp xác nhận phạm vi. Nếu sự cố làm mất API, chạy chúng sau giai đoạn dựng lại control plane:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get namespaces
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

`/readyz` có thể không được tài khoản/ngữ cảnh API cho phép trong managed cluster; dùng health status chính thức của nhà cung cấp khi cần. Đừng tự kết luận “cluster khỏe” chỉ từ việc API trả `200`: scheduler, CNI, CSI hoặc controller có thể vẫn lỗi.

## 4. Runbook phục hồi theo các gate

Mỗi giai đoạn có đầu vào, thao tác và **điều kiện chuyển tiếp**. Nếu gate không đạt, dừng phục hồi các thành phần phụ thuộc; lưu sự kiện và sửa nguyên nhân trước khi tiến lên. Có thể đi qua các bước đã đạt nhanh hơn khi phục hồi trong cluster còn khỏe.

### Gate 0 — Khoanh vùng, bảo toàn bằng chứng và kiểm soát ghi

**Đầu vào:** thông tin sự cố, SLO/RPO/RTO, danh sách dịch vụ ưu tiên, người có quyền quyết định và inventory backup.

- Tuyên bố thời điểm bắt đầu sự cố và phạm vi ảnh hưởng (cluster, namespace, storage, region, ứng dụng).
- Chọn điểm khôi phục dữ liệu và liên hệ với thứ tự phục hồi schema, ứng dụng, queue/consumer.
- Chụp lại logs, events và trạng thái các tài nguyên còn truy cập được. Không xóa resource chỉ để “dọn cho sạch” khi chưa biết phụ thuộc.
- Ngăn hệ cũ tiếp tục ghi vào dữ liệu sau khi failover. Nếu cần, cô lập đường ghi ở lớp mạng, database hoặc ứng dụng theo runbook đã duyệt; kiểm chứng hệ cũ đã dừng trước khi cho hệ mới ghi.
- Kiểm soát các vòng reconcile tự động (GitOps, operator, HPA, Job/CronJob) **theo phạm vi và thời gian đã thống nhất**. Ghi rõ cách bật lại, không dừng bừa các controller thiết yếu của cluster.

**Gate đạt:** Có **một** nguồn dữ liệu được phép ghi, backup/restore point được xác nhận, không có tác nhân tự động ngoài kiểm soát làm thay đổi trạng thái khi phục hồi.

### Gate 1 — Tái tạo hạ tầng nền bằng IaC

**Đầu vào:** repository IaC đã version hóa, cấu hình mạng/IAM/storage, quota nhà cung cấp, artifact chuẩn và quyền thao tác.

Ưu tiên tái tạo các thành phần Kubernetes **phụ thuộc vào**: VPC/subnet, route/firewall, private endpoint, workload identity/IAM, key/Secret manager, node pool/machine template, registry access, DNS nội bộ và đường kết nối tới storage/backup. Với cluster managed, cần tạo cluster/control plane qua provider hoặc IaC theo quy trình tương ứng.

Checklist kiểm tra:

| Kiểm tra | Ý nghĩa nếu thiếu |
|---|---|
| Subnet/Pod IP/Service CIDR không trùng và đủ chỗ | Pod hoặc Service không cấp địa chỉ được |
| API endpoint và thông tin xác thực hợp lệ | `kubectl` không thể quản lý cluster mới |
| Node bootstrap, image registry, DNS và time sync | Node không lên `Ready`, image không kéo được |
| IAM/KMS/Secret manager và quyền backup storage | Không đọc/giải mã được dữ liệu hoặc Secret |
| Region/zone và dung lượng storage | Restore volume lỗi vì vùng không tương thích/thiếu capacity |
| Giới hạn cloud (node, volume, LB, IP) | IaC tạo tài nguyên một phần rồi dừng |

**Gate đạt:** Hạ tầng cơ sở đã triển khai theo bản thiết kế, khả năng kết nối và truy cập artifact/backup có thể kiểm chứng. Cùng một IaC plan chưa đủ; cần đối chiếu trạng thái thực tế của dịch vụ cloud.

### Gate 2 — Control plane và worker node dùng được

Với **managed Kubernetes**, sử dụng quy trình khôi phục hoặc tạo cluster mới do provider hỗ trợ, sau đó nhập lại kubeconfig/identity. Với **self-managed**, chỉ vận hành khôi phục etcd/control plane theo runbook đúng phiên bản, bảo đảm quorum, certificates, endpoint API và thành phần scheduler/controller-manager; không tự ghép snapshot etcd vào cluster đang sống khi chưa đánh giá xung đột với dữ liệu hiện tại.

Kiểm tra ví dụ:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
```

**Lưu ý:** Cột `STATUS` của `kubectl get nodes` và condition `Ready` trong `kubectl describe node` mới giúp xác định node có sẵn sàng nhận workload hay không. Các cột CPU/RAM/Pod ở trên chỉ thể hiện `allocatable`, không phản ánh chất lượng mạng hoặc sức khỏe controller.

```bash
NODE="ten-worker-node-can-kiem-tra"
kubectl describe node "$NODE"
kubectl get --raw='/readyz?verbose'
```

Kiểm tra thêm scheduler/controller qua Pod mới được đặt chỗ, không chỉ node Ready. Với self-managed, đánh giá etcd health/quorum và các thành phần control plane theo dashboard/health endpoints được quản trị; không trích thông tin nhạy cảm vào tài liệu sự cố.

**Gate đạt:** API đọc/ghi đúng quyền, node cần thiết `Ready`, scheduler/controller xử lý được Pod mới, tài nguyên đủ cho bước nền tảng và rollout dự kiến. Nếu đây là trường hợp restore toàn cluster từ snapshot, phải chắc chắn snapshot tương thích phiên bản trước khi tiếp tục.

### Gate 3 — Thành phần nền của cluster hoạt động

Khôi phục các thành phần phụ thuộc vào loại cluster:

- **CNI/kube-proxy hoặc eBPF dataplane:** Pod nhận IP, Pod-to-Pod và Pod-to-Service hoạt động; NetworkPolicy thực thi đúng.
- **CoreDNS:** phân giải `*.svc.cluster.local` và tên external cần thiết, có đủ replica/đường upstream.
- **CSI/StorageClass/snapshot controller:** có driver và lớp lưu trữ tương thích trước khi phục hồi PVC/VolumeSnapshot.
- **Ingress/Gateway controller, cert-manager, external-dns:** có thể được cài sớm để chuẩn bị, nhưng chưa chuyển lưu lượng production.
- **Metrics, audit và observability:** đủ để nhìn thấy lỗi và thời gian phục hồi; không làm gate cứng nếu chúng không phải điều kiện thiết yếu của nghiệp vụ.
- **Admission webhook/operator/cert-manager/CRD:** cài và kiểm tra theo dependency, tránh webhook từ chối resource khi backend webhook chưa hoạt động.

Lệnh đọc tham khảo khi API đã ổn định:

```bash
kubectl -n kube-system get pods -o wide
kubectl get storageclass
kubectl get apiservices
kubectl get crds
```

Lệnh trên hiển thị tài nguyên đang tồn tại, **không tự xác nhận mọi chức năng chạy đúng**. Cần probe DNS, thử tạo Pod nhỏ, kiểm thử Service-to-Service và kiểm tra volume provisioning trong sandbox khi phù hợp. Khi NetworkPolicy mặc định chặn traffic, kiểm thử phải nằm trong phạm vi policy thực tế.

**Gate đạt:** Pod thông thường có thể chạy, DNS và mạng qua Service hoạt động, storage/snapshot có thể sử dụng nếu workload cần, thành phần admission không chặn các thao tác phục hồi hợp lệ.

### Gate 4 — Khôi phục đối tượng nền và quyền truy cập

Trình tự hợp lý khi restore theo manifest/backup ở cấp Kubernetes:

1. **CRD và operator/controller tương ứng** trước khi tạo các custom resource thuộc CRD đó; xác nhận `Established` và controller sẵn sàng.
2. **Namespace** và label/annotation cần cho policy, admission, service mesh.
3. **ServiceAccount/RBAC**, ConfigMap, Secret hoặc ExternalSecret và cấu hình chứng chỉ/identity có thể truy cập được.
4. **Quota, LimitRange, NetworkPolicy, PodSecurity/admission policy** theo quy trình đã đánh giá. Nếu quota quá thấp cản trở restore, cần kế hoạch tạm nâng trong sandbox/quy trình được duyệt, không vô hiệu hóa ngầm.
5. **Service discovery / headless Service** cần cho StatefulSet; đối tượng Service có thể tạo trước Pod mà vẫn không có endpoint Ready.

Thứ tự giữa các thành phần này có thể tạo nhánh: Secret cho admission webhook phải tồn tại trước khi webhook hoạt động; nhưng chính sách network chặn egress lại có thể ngăn controller truy cập secret provider. Vì vậy runbook dựa trên dependency thực tế, không chỉ dựa trên thứ tự chữ cái của Kind.

Trong cluster đã có GitOps/controller, cần thống nhất **owner duy nhất** của từng object. Tránh vừa restore thủ công vừa để GitOps reconcile khác phiên bản, dẫn tới thay đổi đồng thời. Sau khi phục hồi, khôi phục chế độ đồng bộ có kiểm soát và kiểm tra drift.

**Gate đạt:** CRD/custom controller sẵn sàng, namespace tồn tại, service account có quyền cần thiết, Secret/ConfigMap được cấp đúng cách, policy không vô tình chặn dữ liệu hoặc workload tiếp theo.

### Gate 5 — Khôi phục dữ liệu trước thành phần ghi dữ liệu

Thứ tự tối thiểu cho workload có trạng thái:

1. Xác nhận backup/snapshot và **điểm nhất quán** phù hợp, nhất là khi database, queue và object storage liên quan tới cùng giao dịch.
2. Phục hồi backend storage hoặc resource dữ liệu theo cách của CSI/provider; bảo đảm location/zone, encryption key, StorageClass, access mode và volume attachment có thể dùng được.
3. Khôi phục PVC và identity/binding phù hợp, không dùng lại PV có dữ liệu không thuộc ứng dụng.
4. Phục hồi database ở **môi trường cô lập** hoặc theo thao tác có kiểm soát của hệ quản trị CSDL; khôi phục PITR/WAL/binlog nếu mục tiêu RPO yêu cầu.
5. Xác minh schema, migration, các bản ghi mẫu không nhạy cảm, checksum/count, quyền truy cập, lock state và tính nhất quán giữa các store.
6. Chỉ khi dữ liệu đạt gate mới cho API, worker hoặc job có quyền ghi chạy.

Các lệnh quan sát trong namespace đã khôi phục:

```bash
NS="namespace-can-khoi-phuc"
kubectl get storageclass
kubectl -n "$NS" get pvc -o wide
kubectl get pv
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Nếu PVC Pending, dùng `kubectl -n "$NS" describe pvc TEN_PVC` để phân biệt thiếu StorageClass, lỗi CSI, zone/volume affinity, quota và thủ tục binding. Lệnh `kubectl get pvc` hiển thị `Bound` **chỉ xác nhận PVC đã bind**, chưa chứng minh dữ liệu khôi phục đúng.

**Cảnh báo về VolumeSnapshot:** Kubernetes VolumeSnapshot/CSI chỉ là một phần của đường khôi phục. Cần VolumeSnapshot CRD, snapshot controller, CSI driver và `VolumeSnapshotClass` hỗ trợ; khả năng lưu giữ/copy cross-region tùy backend. Snapshot ở cấp block có thể chỉ nhất quán mức crash, không tương đương backup database application-consistent. Có những hệ dữ liệu phải quiesce, checkpoint, dùng backup logic hoặc PITR trước và sau snapshot.

**Gate đạt:** Storage truy cập được, database/data store tại recovery point đã chọn, schema tương thích, ứng dụng đọc được dữ liệu mẫu và hệ nguồn cũ không còn ghi cạnh tranh.

### Gate 6 — Phục hồi workload theo dependency và startup order

Khởi động theo topology ứng dụng. Ví dụ:

| Lượt | Nhóm workload | Điều kiện trước | Xác nhận |
|---|---|---|---|
| 1 | Database controller/StatefulSet và cache nền | CSI/PVC, credential, storage endpoint | Data/schema healthy; replica/leader đúng |
| 2 | Backend/API nội bộ | Database, Secret, config, DNS | Readiness và request đọc dữ liệu mẫu đạt |
| 3 | Worker/consumer và batch job | DB/queue consistency, idempotency/offsets, quyền | Không nhân đôi xử lý, lỗi ghi ở mức cho phép |
| 4 | Frontend/API public | Backend, session/auth, routing nội bộ | E2E read/write thử nghiệm qua Service đạt |
| 5 | HPA, autoscaler/policy tự động và CronJob theo lịch | Baseline ổn định, metric pipeline dùng được | Scale không gây bão request hoặc race với restore |

Với dịch vụ không phụ thuộc nhau, có thể chạy song song sau cùng gate. Ngược lại, chỉ áp dụng tất cả manifest cùng lúc có thể khiến Pod vào `CrashLoopBackOff` do backend chưa sẵn sàng. Ứng dụng được thiết kế tốt cần retry có giới hạn và backoff, nhưng runbook vẫn phải xác minh đúng thứ tự để tránh gây tải quá mức lên dependency đang phục hồi.

Ví dụ kiểm tra từng Deployment:

```bash
NS="namespace-can-khoi-phuc"
DEPLOY="ten-deployment"
kubectl -n "$NS" rollout status deployment/"$DEPLOY" --timeout=180s
kubectl -n "$NS" get pods,services -o wide
kubectl -n "$NS" get endpointslices
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

`rollout status` cho biết controller đã đạt điều kiện rollout, **không chứng minh** API nghiệp vụ hoặc dữ liệu hoàn toàn đúng. Nếu dùng StatefulSet, kiểm tra thứ tự khởi động, PVC tương ứng và health của database trước khi scale thêm replica. Không reset offset consumer/Job history chỉ vì muốn bắt đầu sạch; việc đó có thể tái xử lý dữ liệu hoặc làm mất công việc chưa hoàn thành.

**Gate đạt:** Các workload bắt buộc có Ready replicas đúng mục tiêu, endpoint nội bộ hoạt động, job/worker không ghi dữ liệu sai hoặc nhân đôi ngoài thiết kế, và request kiểm thử qua Service đạt.

### Gate 7 — Mở đường truy cập từ bên ngoài có kiểm soát

Sau khi backend và frontend nội bộ đạt gate:

- Xác minh certificate/TLS secret, hostname, ingress/gateway route, WAF/policy, load balancer và external DNS.
- Thực hiện synthetic request vào **địa chỉ thử nghiệm** hoặc route canary trong điều kiện có thể; xác minh auth, dữ liệu mẫu, timeout và các đường API trọng yếu.
- Khi có khả năng chia traffic, tăng dần từ ít đến nhiều và theo dõi tỷ lệ 5xx, p95/p99, database saturation, queue lag và logs. Không thay DNS public khi chưa có kế hoạch rollback/TTL và quyền thay đổi.
- Ghi rõ nguồn dữ liệu writable cuối cùng và endpoint nào đang nhận traffic; tránh hai cluster cùng nhận write tới trạng thái không đồng bộ.

**Gate đạt:** Client bên ngoài đạt SLO cần thiết trên các hành trình chủ chốt, lưu lượng thực tăng mà không làm nghẽn hệ mới, và có quyết định chính thức kết thúc chế độ DR.

### Tóm tắt các gate và bằng chứng

| Gate | Bằng chứng để đi tiếp | Nếu chưa đạt |
|---|---|---|
| 0. Kiểm soát sự cố | Recovery point, backup và hệ ghi duy nhất rõ ràng | Chặn ghi/không failover |
| 1. Hạ tầng | Network/IAM/registry/storage có thể truy cập | Sửa IaC hoặc quota provider |
| 2. Cluster | API, node, scheduler/controller có thể điều phối | Chẩn đoán control plane/node |
| 3. Nền tảng | CNI/DNS/CSI/admission thiết yếu hoạt động | Sửa add-on và driver |
| 4. Resource nền | CRD, namespace, identity, secret, policy đúng | Sửa thứ tự resource/owner |
| 5. Dữ liệu | Integrity, điểm phục hồi, schema và quyền xác thực | Dừng workload ghi |
| 6. Workload | Ready và kiểm thử API nội bộ + dữ liệu đạt | Chẩn đoán ứng dụng/dependency |
| 7. Truy cập | TLS/route/synthetic test và traffic canary đạt | Không mở toàn bộ traffic |

## 5. Lab: phục hồi workload stateless trong namespace riêng

Lab này mô phỏng mất một nhóm tài nguyên ứng dụng và **khôi phục theo thứ tự**: namespace → cấu hình → workload/Service → kiểm tra ứng dụng. Đây là mô phỏng ở cấp Kubernetes API, **không** thay thế diễn tập restore etcd, PVC hoặc database và **không** đo được RPO của một ứng dụng stateful.

### 5.1. Điều kiện trước khi chạy

Yêu cầu cluster sandbox, `kubectl` có quyền tạo namespace/Deployment/ConfigMap/Service và máy chạy lệnh có `curl`. Ví dụ bên dưới dành cho Bash/WSL. Không dùng namespace có tài nguyên của người khác. Kiểm tra context và node:

```bash
kubectl config current-context
kubectl get nodes -o wide
```

Chỉ chạy các lệnh tạo/xóa tài nguyên nếu cluster hiện tại **được phép** thực hành. Tạo ba file dưới đây trong thư mục làm việc của người học, không phải trong kho nội dung của bài.

### 5.2. Bước A — Tạo nền tảng namespace

Tạo `lab-00-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: k8s-recovery-lab
  labels:
    purpose: recovery-lab
```

Đây là một “hạ tầng” thu nhỏ cho lab: namespace được chuẩn bị trước những object bên trong. Ở DR toàn cluster, phần tương ứng cần VPC/IAM, control plane, Node, CNI và CSI đã đạt các gate 1–3.

### 5.3. Bước B — Lưu cấu hình ứng dụng có thể phục hồi

Tạo `lab-10-config.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: recovery-page
  namespace: k8s-recovery-lab
data:
  index.html: |
    <!doctype html>
    <html lang="vi">
      <head><meta charset="utf-8"><title>Recovery lab</title></head>
      <body>
        <h1>Kubernetes recovery lab</h1>
        <p>release=recovery-demo-v1</p>
        <p>recovery-point=config-version-1</p>
      </body>
    </html>
```

Trong lab, marker `recovery-point=config-version-1` giúp đối chiếu cấu hình được phục hồi. Nó **không phải backup dữ liệu nghiệp vụ**; dữ liệu database/PV cần kiểm tra độc lập ở giai đoạn Gate 5. Với hệ thực, Secret không nên đưa dưới dạng plaintext vào manifest công khai: dùng secret manager/KMS và quy trình cấp quyền riêng.

### 5.4. Bước C — Khai báo workload và đường truy cập

Tạo `lab-20-workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: recovery-web
  namespace: k8s-recovery-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: recovery-web
  template:
    metadata:
      labels:
        app: recovery-web
    spec:
      containers:
        - name: nginx
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
          volumeMounts:
            - name: html-content
              mountPath: /usr/share/nginx/html/index.html
              subPath: index.html
              readOnly: true
      volumes:
        - name: html-content
          configMap:
            name: recovery-page
---
apiVersion: v1
kind: Service
metadata:
  name: recovery-web
  namespace: k8s-recovery-lab
spec:
  selector:
    app: recovery-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Deployment có 2 Pod, sẵn sàng nếu NGINX đọc được file từ ConfigMap và trả HTTP 200. Service ClusterIP phân phối traffic tới Pod Ready. Trong các dịch vụ production, readiness chỉ kiểm tra trang tĩnh không đủ để chứng minh backend và dữ liệu đều khỏe; ở đây nó phù hợp vì lab cố ý sử dụng ứng dụng stateless nhỏ.

### 5.5. Thiết lập baseline theo đúng thứ tự

```bash
export NS=k8s-recovery-lab
kubectl apply -f lab-00-namespace.yaml
kubectl apply -f lab-10-config.yaml
kubectl apply -f lab-20-workload.yaml
kubectl -n "$NS" rollout status deployment/recovery-web --timeout=180s
kubectl -n "$NS" get deployment,pods,service,configmap -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=recovery-web
```

Kết quả nền tối thiểu: `Deployment READY 2/2`, Service có endpoint Ready và ConfigMap chứa marker dự kiến. Mở một terminal khác để kiểm tra qua Service:

```bash
kubectl -n k8s-recovery-lab port-forward service/recovery-web 8080:80
```

Trong terminal kế tiếp (máy có `curl`):

```bash
curl -fsS --max-time 5 http://127.0.0.1:8080/
```

Kết quả HTTP phải có cả `release=recovery-demo-v1` và `recovery-point=config-version-1`. Sau khi ghi nhận baseline, dừng `port-forward` bằng `Ctrl+C`. Port-forward có thể gắn với một Pod cụ thể và **sẽ bị mất khi Pod đó bị xóa**; sau khi restore cần tạo phiên mới, không diễn giải đứt port-forward là bằng chứng duy nhất về sự cố Service.

### 5.6. Mô phỏng mất tài nguyên ứng dụng

**Chỉ chạy trong namespace `k8s-recovery-lab` vừa tạo**, sau khi xác minh chỉ có resource của bài. Lệnh dưới đây xóa Deployment, Service và ConfigMap của lab; nó cố ý làm gián đoạn ứng dụng mẫu:

```bash
kubectl -n "$NS" get deployment,pods,service,configmap
kubectl -n "$NS" delete deployment/recovery-web service/recovery-web configmap/recovery-page
kubectl -n "$NS" get deployment,pods,service,configmap
```

Đợi các Pod cũ rời trạng thái `Terminating` (kiểm tra lại bằng `kubectl -n "$NS" get pods -l app=recovery-web`) trước khi khôi phục. Namespace vẫn tồn tại. Cluster, storage và các namespace khác không bị thay đổi. Đây là tình huống Gate 1–4 cơ bản **đã đạt**, chỉ cần khôi phục cấu hình, workload và Service.

### 5.7. Phục hồi theo phụ thuộc, rồi xác minh

```bash
# Gate nền: namespace hiện hữu.
kubectl get namespace "$NS"

# Cấu hình phải có trước Pod sử dụng volume ConfigMap.
kubectl apply -f lab-10-config.yaml
kubectl -n "$NS" get configmap recovery-page

# Tái tạo Deployment và Service.
kubectl apply -f lab-20-workload.yaml
kubectl -n "$NS" rollout status deployment/recovery-web --timeout=180s
kubectl -n "$NS" get deployment,pods,service -o wide
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=recovery-web
```

Mở lại `port-forward` trong một terminal:

```bash
kubectl -n k8s-recovery-lab port-forward service/recovery-web 8080:80
```

Kiểm tra từ terminal riêng:

```bash
curl -fsS --max-time 5 http://127.0.0.1:8080/
```

Chỉ đánh dấu lab **PASS** khi Deployment trở lại `2/2 Ready`, Service có endpoints, HTTP thành công và marker cấu hình đúng. Nếu chỉ có `READY 2/2` nhưng HTTP/marker sai, việc “restore Kubernetes resource” vẫn chưa đáp ứng điều kiện khôi phục ứng dụng.

**Thử phản ví dụ (tùy chọn, vẫn trong sandbox):** Nếu cố áp dụng `lab-20-workload.yaml` khi ConfigMap `recovery-page` chưa tồn tại, Pod có thể bị kẹt ở `ContainerCreating` vì mount ConfigMap thất bại. Xem `kubectl -n "$NS" describe pod TEN_POD`, sau đó áp dụng ConfigMap và kiểm tra Pod hoạt động. Không cần lặp lại thao tác xóa trên môi trường khác; phản ví dụ giải thích vì sao thứ tự phụ thuộc quan trọng.

### 5.8. Dọn dẹp và giới hạn của lab

Khi đã lưu số liệu và chắc chắn namespace này chỉ chứa tài nguyên diễn tập:

```bash
kubectl delete namespace k8s-recovery-lab
```

Nếu muốn giữ lab để làm lại, dừng `port-forward` và giữ nguyên namespace. Với workload stateful thực, không dùng xóa namespace làm phương pháp diễn tập nếu chưa đánh giá `PersistentVolume.reclaimPolicy`, quyền xóa storage backend và khả năng khôi phục backup; xóa PVC/namespace có thể kéo theo xóa dữ liệu vĩnh viễn tùy StorageClass/reclaim policy.

## 6. Tình huống gần thực tế: API, PostgreSQL và hàng đợi

Giả sử ứng dụng bán hàng chạy trên Kubernetes có các thành phần:

- PostgreSQL lưu đơn hàng; có backup full và WAL/PITR, volume lưu trữ riêng.
- Backend API đọc/ghi PostgreSQL, tạo event vào message broker.
- Worker tiêu thụ event để gửi thông báo và cập nhật trạng thái xử lý.
- Frontend/Ingress nhận request từ người dùng.

Sau sự cố mất cluster, **không** thể chỉ apply lại `Deployment` của tất cả thành phần rồi mở traffic. Cần thống nhất:

1. **Recovery point của DB:** xác định thời điểm khôi phục, bảo đảm dữ liệu backup + WAL đạt mục tiêu RPO; so sánh schema và migration với image backend.
2. **Recovery point của queue:** nhận diện message đã được ack, chưa ack và khả năng replay; message broker có backup/replication riêng hay không. Không tự giả định backup DB và broker cùng một thời điểm giao dịch.
3. **Trạng thái ghi:** ngăn API/worker cũ ghi vào DB trước khi cho hệ mới online.
4. **Khôi phục DB:** dựng CSI/PVC hoặc endpoint database managed, khôi phục data, kiểm tra integrity, quyền kết nối và một mẫu dữ liệu định danh không nhạy cảm.
5. **Khởi động backend ở chế độ kiểm thử:** kiểm tra kết nối DB, health, đọc một đơn hàng mẫu, migration, transaction rollback/readonly khi thích hợp.
6. **Bật worker sau khi đã kiểm chứng idempotency:** xác nhận cơ chế deduplication hoặc khóa nghiệp vụ, offset/consumer group và cách xử lý event đã xử lý một phần.
7. **Bật frontend/Ingress:** chạy kiểm thử nghiệp vụ trong scope được phép trước khi chuyển traffic, tiếp tục giám sát database lag, queue backlog và error budget.

Ví dụ thứ tự khôi phục:

```mermaid
flowchart LR
    A["Backup + PITR + queue offset"] --> B["Storage + DB"]
    B --> C["Kiểm tra schema, data, quyền"]
    C --> D["Backend API (chưa mở traffic public)"]
    D --> E["Worker + retry/idempotency"]
    E --> F["Frontend, Ingress, synthetic test"]
    F --> G["Mở traffic dần"]
```

**Tại sao điểm nhất quán quan trọng?** Nếu DB phục hồi về 10:00 nhưng broker còn message tới 10:05, worker có thể tiêu thụ sự kiện tham chiếu đơn hàng chưa tồn tại. Nếu DB có event đã ghi mà queue phục hồi về trước đó, một số thông báo có thể bị thiếu. Để xử lý, thiết kế ứng dụng có thể dùng transactional outbox/inbox, idempotency key, replay có kiểm soát và reconciliation job. Kubernetes không tự giải quyết tính nhất quán nhiều data store.

Đối với CSDL, một bản dump/snapshot không được xác nhận checksum, version và transaction consistency chỉ là **ứng viên backup**. Không chạy lệnh restore có tùy chọn ghi đè lên CSDL production trong bài học; chỉ chạy theo runbook DBA/operator đã kiểm định và đúng recovery target.

## 7. Xác minh phục hồi: không dừng ở `Running` hay `Ready`

### 7.1. Ma trận xác minh nhiều tầng

| Tầng | Kiểm tra tối thiểu | Dấu hiệu đạt | Giới hạn |
|---|---|---|---|
| Hạ tầng | IAM, subnet, DNS/route, quota, registry, vùng storage | Node/driver có thể truy cập phụ thuộc | IaC apply thành công chưa chắc dataplane chạy |
| Control plane | API ready, Node Ready, tạo Pod nhỏ trong sandbox | Có thể reconcile Pod mới và đọc Events | API `readyz` không chứng minh app đạt SLO |
| Nền tảng | CNI Pod IP, DNS Service, CSI PVC, admission | Pod liên lạc được, PVC bind/volume mount được | PVC Bound chưa chứng minh dữ liệu đúng |
| Security/config | RBAC, service account, Secret/ExternalSecret, TLS | Ứng dụng xác thực được, không lộ Secret | Secret tồn tại chưa chứng minh key/credential còn hợp lệ |
| Data | Điểm PITR, schema, số bản ghi/checksum mẫu, quyền ghi | Dữ liệu khớp recovery point, consistency đạt | Không suy từ Pod Ready |
| Workload | Deployment/StatefulSet, restart/Ready, EndpointSlice | Replica có endpoint phục vụ, log không lỗi lớn | Không phản ánh mọi đường API |
| Application | Login, đọc/ghi thử, background job, dependency | User journey và SLA/SLO trọng yếu đạt | Một request 200 chưa đại diện toàn bộ traffic |
| Public traffic | DNS, cert, LB, auth, synthetic canary, latency/5xx | Mở traffic tăng dần có kiểm soát | DNS cache/TTL và traffic vùng khác có thể trễ |

Các kiểm tra chỉ đọc hữu ích sau khi cluster trở lại:

```bash
NS="namespace-da-khoi-phuc"
kubectl -n "$NS" get deployments,statefulsets,daemonsets -o wide
kubectl -n "$NS" get pods,services,endpointslices -o wide
kubectl -n "$NS" get pvc -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
kubectl -n "$NS" get hpa,pdb
```

`kubectl rollout status` nên được dùng từng workload và timeout rõ ràng; với API test, dùng endpoint và tài khoản kiểm thử được cấp phép, không lưu token hoặc bản ghi chứa dữ liệu cá nhân vào log.

### 7.2. Kiểm thử chức năng theo mức độ tin cậy

Phân biệt ba mức:

1. **Infrastructure recovered:** control plane, worker, DNS/CNI/CSI đủ khả năng chạy tài nguyên.
2. **Workload recovered:** replicas/StatefulSet/Service đạt trạng thái vận hành, nhưng chưa xác minh hành vi nghiệp vụ.
3. **Application recovered:** luồng người dùng quan trọng và dữ liệu đã được kiểm chứng, latency/error rate đạt ngưỡng cam kết, ứng dụng nhận traffic có kiểm soát.

Hãy dùng **tập kiểm thử tối thiểu đại diện**: đăng nhập, đọc một đối tượng từ database tại recovery point, thực hiện giao dịch thử idempotent trong tenant thử nghiệm, kiểm tra async job và quan sát queue lag. Nếu ứng dụng không cho phép ghi thử, xác minh đường đọc và luồng nghiệp vụ có thể chạy an toàn rồi ghi rõ giới hạn bằng chứng.

**Gate hoàn thành DR** phải được xác định trước lần chạy: ví dụ “synthetic journey A và B thành công 10 phút liên tục, 5xx dưới ngưỡng SLO, database checksum và transaction count khớp”, thay vì khẩu hiệu “mọi Pod xanh”.

### 7.3. Đo RTO/RPO thực tế

Ghi timestamp thống nhất (UTC hoặc timezone có offset) cho mỗi gate và thời điểm resume traffic:

```text
RTO_thực_tế = thời_điểm_dịch_vụ_đạt_điều_kiện_phục_hồi
              − thời_điểm_sự_cố_bắt_đầu

RPO_thực_tế = thời_điểm_sự_cố_bắt_đầu
              − thời_điểm_commit_mới_nhất_đã_khôi_phục
```

RPO thường được báo theo **độ cũ** của điểm khôi phục so với thời điểm sự cố, không phải thời gian cần chạy lệnh restore. Nếu mất dữ liệu đến 10:05 khi sự cố xảy ra lúc 10:20, độ trễ điểm khôi phục là 15 phút. RPO thực tế cần xác nhận bằng transaction/WAL/LSN hoặc nguồn dữ liệu tương đương, không chỉ đọc timestamp của file backup.

Ví dụ ngân sách RTO minh họa:

| Giai đoạn | Kế hoạch (phút) |
|---|---:|
| Phát hiện, quyết định recovery point và cô lập hệ cũ | 10 |
| Tái tạo hạ tầng, API, worker, add-on tối thiểu | 20 |
| Phục hồi dữ liệu và verify consistency | 25 |
| Khởi động workload, kiểm thử nội bộ | 10 |
| Canary, xác minh từ ngoài và mở traffic | 5 |
| **Tổng** | **70** |

Với mục tiêu RTO 60 phút, kế hoạch tuần tự 70 phút này **chưa đạt ngay từ dự toán**. Cần giảm thời gian bằng pre-provisioned standby, automation hoặc các nhánh độc lập chạy song song có kiểm soát; không bỏ qua xác minh dữ liệu để rút ngắn báo cáo.

## 8. Sự cố thường gặp trong lúc restore

| Triệu chứng | Kiểm tra nguyên nhân | Cách xử lý được kiểm soát |
|---|---|---|
| `kubectl` không kết nối API | Context, DNS endpoint, firewall, cert, managed control plane | Xác nhận hạ tầng/API Gate 1–2 trước |
| Node `NotReady` hoặc Pod `Pending` | Kubelet/CNI, node condition, taint, allocatable, image pull | Sửa nền tảng và capacity trước app |
| `no matches for kind` khi apply manifest | CRD/API version thiếu, operator chưa cài | Cài CRD/phiên bản hỗ trợ, kiểm tra `Established` rồi restore custom resource |
| `admission webhook` timeout | Webhook service không có endpoint, cert/network không đúng | Phục hồi webhook dependency; tránh vô hiệu hóa policy tùy tiện |
| Pod `CreateContainerConfigError` | Secret/ConfigMap/env key thiếu | Khôi phục cấu hình và quyền truy cập đúng thứ tự |
| Pod `CrashLoopBackOff` | DB/DNS/Secret chưa sẵn sàng, schema không tương thích | Xem logs/events, xác minh dependency và image version |
| PVC `Pending`/volume attach lỗi | StorageClass/CSI, quota, PV zone, access mode | Phục hồi CSI/backend, khớp topology và claim |
| Data/record mới “biến mất” | Recovery point cũ hơn kỳ vọng, PITR thiếu | Dừng ghi, đánh giá backup và RPO; không trộn hai bản dữ liệu tùy tiện |
| Queue xử lý trùng hoặc bị hụt | DB và broker khác recovery point, consumer offset sai | Reconcile bằng ứng dụng, idempotency và đánh giá nghiệp vụ |
| Service có Pod Ready nhưng client 5xx | Không có endpoint đúng, phụ thuộc lỗi, ingress/TLS/route sai | Kiểm tra cả EndpointSlice và hành trình HTTP |
| Trạng thái phục hồi bị đổi lại | GitOps/operator/HPA reconcile khác phiên bản hoặc source of truth | Thống nhất owner, sync policy và thời điểm bật lại |
| DNS client còn trỏ cluster cũ | TTL/cache hoặc record chưa chuyển toàn bộ | Theo dõi traffic cả hai phía, xác nhận fencing và cutover |

**Trình tự xử lý lỗi:** Giữ hệ thống ở trạng thái an toàn, thu thập Events/logs theo thời gian, xác định gate đầu tiên chưa đạt, sửa tại lớp đó rồi kiểm chứng lại. Tránh xóa/recreate toàn bộ resource liên tục; nhiều đối tượng stateful có dữ liệu/binding không thể khôi phục đơn giản bằng `kubectl apply`.

## 9. Mẫu biên bản diễn tập và bàn giao

Điền bảng sau cho từng đợt diễn tập/sự cố. Biên bản cần đủ để người không trực tiếp thao tác có thể xác định dịch vụ **đã phục hồi đến đâu**.

| Trường | Giá trị cần ghi |
|---|---|
| Incident/diễn tập, thời gian phát hiện, người phụ trách | ... |
| Cluster/context, region/zone, namespace và workload bị ảnh hưởng | ... |
| Mục tiêu RPO/RTO, failure scenario và tác động người dùng | ... |
| Backup source, phiên bản, recovery point, checksum/verify | ... |
| Cách cô lập hệ cũ, nguồn duy nhất được phép ghi | ... |
| IaC/cluster version, CNI/CSI, GitOps/image/CRD version | ... |
| Gate 0–7: start/end time, kết quả, bằng chứng | ... |
| Data consistency: schema, count, PITR, queue/offset | ... |
| Synthetic tests và SLO trước/sau cutover | ... |
| RPO/RTO đo được, sai lệch so với mục tiêu | ... |
| Kết luận PASS / FAIL / INCONCLUSIVE và bước khắc phục | ... |
| Ai phê duyệt mở traffic, thời gian kết thúc DR, link dashboards | ... |

Ghi **INCONCLUSIVE** nếu chưa có nguồn backup hợp lệ, thiếu mốc dữ liệu cuối, chỉ kiểm chứng `kubectl get pods`, synthetic test không đi qua đường người dùng hoặc dữ liệu kiểm thử không chứng minh được tính nhất quán.

### Câu hỏi tự kiểm tra

1. Vì sao có bản sao etcd nhưng vẫn có thể không khôi phục được dữ liệu trong PVC?
2. Trong trường hợp mất cluster, vì sao thường phải khôi phục CNI/CSI và CRD/operator trước khi restore workload phụ thuộc?
3. Một Deployment có đủ `Ready` replicas sau restore nhưng API đọc đơn hàng trả `500`. Điều này nói gì về gate phục hồi?
4. Khi PostgreSQL phục hồi đến 10:00 và message broker có dữ liệu đến 10:05, rủi ro nào xuất hiện nếu bật Worker ngay?
5. GitOps đang đồng bộ manifest mới, trong khi người vận hành restore manifest cũ. Phải xác định quyền sở hữu và thời điểm bật lại reconciliation như thế nào?
6. Vì sao không nên đổi external DNS trước khi xác minh TLS, backend, dữ liệu và synthetic journey?
7. Một đội có RPO mục tiêu 15 phút nhưng backup mỗi 24 giờ, RTO mục tiêu 60 phút trong khi dự toán phục hồi là 70 phút. Những phần nào không đạt và cần điều chỉnh?
8. Trong lab, vì sao phải kiểm tra marker `recovery-point=config-version-1` từ HTTP thay vì chỉ nhìn `Deployment READY 2/2`?

**Kết quả mong đợi:** Người học hiểu phục hồi Kubernetes là quá trình **xây lại nền điều phối, phục hồi đúng dữ liệu và xác minh chức năng theo phụ thuộc**, có gate rõ ràng trước khi mở traffic. Thành công được chứng minh bằng RPO/RTO, data integrity, quyền truy cập và hành trình người dùng, đồng thời hạn chế rủi ro split-brain, mất dữ liệu hoặc ghi trùng trong quá trình DR.
