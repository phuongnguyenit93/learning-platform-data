# Sao lưu manifest và dữ liệu bền vững của ứng dụng ACK trên Alibaba Cloud

## 1. Bối cảnh: khôi phục ứng dụng Kubernetes phải khôi phục những gì?

Một hệ thống học tập trên **Alibaba Cloud Container Service for Kubernetes (ACK)** có thể gồm API **Spring Boot** chạy bằng Deployment, worker tạo báo cáo bằng Job, một StatefulSet sử dụng PersistentVolumeClaim (PVC), cơ sở dữ liệu **ApsaraDB RDS** và tài liệu học viên trong **Object Storage Service (OSS)**. Nếu cluster bị xóa nhầm hoặc một lần deploy làm hỏng dữ liệu, chỉ triển khai lại image Java sẽ không đưa hệ thống trở lại trạng thái trước sự cố.

Cần trả lời **hai câu hỏi độc lập**:

1. **Khôi phục cấu hình ứng dụng ở Kubernetes:** Namespace, Deployment, StatefulSet, Service, Ingress, ConfigMap, ServiceAccount, RBAC, PVC, NetworkPolicy và các đối tượng liên quan được tạo lại từ đâu?
2. **Khôi phục dữ liệu bền vững:** byte thực sự trong cloud disk/NAS/OSS/RDS nằm ở đâu, được backup bằng cơ chế nào và có thể phục hồi tới thời điểm nào?

Ngoài ra còn có câu hỏi thứ ba: **hệ thống phục hồi có hoạt động được trong môi trường đích không?** Phải có cluster, node, StorageClass, CNI, CSI, RAM permissions, KMS keys, image registry và mạng tới RDS/OSS. Backup thành công nhưng thiếu một điều kiện này vẫn có thể khiến ứng dụng không chạy.

Bài thuộc chương **Triển khai và vận hành Kubernetes** của module **CLOUD_PROVIDERS_ALIBABA**. Mục tiêu của module là giúp người học xây dựng ứng dụng an toàn trên Alibaba Cloud bằng ECS, VPC, RAM, OSS, database, container, serverless, giám sát và kiểm soát chi phí.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại cấu hình Kubernetes, trạng thái ứng dụng và dữ liệu bên ngoài cluster.
- Phân biệt **GitOps/IaC source of truth**, xuất YAML hiện trạng, **ACK Backup Center Application Backup** và **Data Protection**.
- Giải thích cơ chế Backup Center dùng **Velero + OSS** cho resource YAML, **ECS disk snapshots** cho cloud disk và **Cloud Backup** cho các volume khác.
- Xác định những gì **không được backup tự động**: volume chưa mount trong Application Backup, `emptyDir`, RDS như một dịch vụ độc lập, tài nguyên external không thuộc scope.
- Đặt **RPO/RTO**, lịch backup, retention và mức độ nhất quán cho từng dữ liệu.
- Thiết kế restore trong cluster khác, cùng region hoặc cross-region, biết các hạn chế về volume và StorageClass.
- Thiết lập quyền RAM/Kubernetes RBAC, bảo mật secrets, KMS, audit và bảo vệ backup khỏi xóa nhầm.
- Thực hiện bài lab Spring Boot + PVC, kiểm chứng snapshot/manifest restore, kiểm tra hash, readiness và rollback trong môi trường thử nghiệm.

## 2. Phân loại tài sản cần sao lưu

### 2.1. Một ứng dụng ACK không chỉ có Pod

~~~mermaid
flowchart TB
    USER["Học viên / Giảng viên"] --> LB["ALB / Ingress"]
    LB --> API["Spring Boot Deployment / Pods"]
    API --> WORK["Worker / Job"]
    API --> RDS[("RDS MySQL - dữ liệu nghiệp vụ")]
    API --> OSS[("OSS - tài liệu, video")]
    WORK --> PVC[("PVC / PV - cloud disk / NAS")]
    API --> CFG["ConfigMap, Secret references, ServiceAccount"]
    CFG -. "Kubernetes objects" .-> API
    BACKUP["Chính sách backup"] --> MAN["Manifest + object metadata"]
    BACKUP --> PVBACK["Volume snapshots / file backup"]
    BACKUP --> DBBACK["RDS backup / PITR"]
    BACKUP --> OBJBACK["OSS versioning / backup"]
    MAN -. "Khôi phục" .-> API
    PVBACK -. "Khôi phục" .-> PVC
    DBBACK -. "Khôi phục" .-> RDS
    OBJBACK -. "Khôi phục" .-> OSS
~~~

Đây là sơ đồ **logic**. Một dịch vụ thực tế có thể không dùng PVC hoặc có nhiều database. Không có một nút “backup toàn bộ cluster và mọi cloud resource liên quan” bảo đảm sao lưu hết các thành phần trong sơ đồ.

### 2.2. Ma trận backup theo tài sản

| Tài sản | Ví dụ | Cách bảo vệ chính | Điều dễ nhầm |
| --- | --- | --- | --- |
| Kubernetes manifests do nhóm sở hữu | Deployment, Service, HPA, RBAC, NetworkPolicy | Git + Helm/Kustomize/IaC, kiểm soát phiên bản | Git không lưu trạng thái runtime phát sinh |
| Kubernetes resource state tại thời điểm backup | Deployment, StatefulSet, PVC/PV YAML, ConfigMap | ACK Backup Center Application Backup/Velero → OSS | YAML của PVC không chứa bytes trên disk |
| Cloud disk gắn PVC | ESSD của StatefulSet | ECS snapshot qua CSI/Backup Center | Snapshot có thể chỉ crash-consistent |
| NAS, CPFS, OSS-mounted hoặc local file volumes | PVC file storage | Cloud Backup theo loại volume hỗ trợ | Cross-region qua Backup Center có giới hạn |
| RDS MySQL/PostgreSQL | Dữ liệu người học, giao dịch | Chính sách backup của RDS, log backup/PITR khi hỗ trợ | Backup Pod API không sao lưu RDS |
| Object bên trong OSS bucket nghiệp vụ | PDF, video, hình ảnh | OSS Versioning, Cloud Backup, copy/replication đúng policy | CORS, PVC YAML và Velero không thay object backup |
| Kubernetes Secrets | API token, DB credentials | External secret manager/KMS + restore có kiểm soát | Export Secret ra YAML plaintext/base64 rất rủi ro |
| Container image | Spring Boot container | ACR repository + image digest, retention/replication | Một manifest trỏ image đã bị xóa sẽ không pull được |
| Cluster-wide configuration | CRD, controllers, StorageClass, Admission, CNI | IaC/add-on inventory + quy trình tạo cluster | Không phải mọi system namespace được backup/restore |
| Runtime cache, `emptyDir`, process memory | Cache tạm, file trong container | Thiết kế tái tạo hoặc checkpoint riêng | `emptyDir` và writable container layer không phải persistent storage |

### 2.3. Ba nhóm trạng thái

**Nhóm A — có thể tái tạo từ mã nguồn và cấu hình.** Ví dụ Deployment, Service, ConfigMap không chứa secret, NetworkPolicy, HPA. Nguồn chính nên là GitOps/IaC, bổ sung runtime backup để hỗ trợ khôi phục nhanh và nhận diện drift.

**Nhóm B — có dữ liệu bền vững bên trong ACK.** PVC/PV gắn cloud disk, NAS hoặc file system; cần sao lưu **cả metadata Kubernetes lẫn nội dung storage**.

**Nhóm C — dữ liệu bên ngoài cluster.** RDS, OSS bucket nghiệp vụ, message broker được quản lý, KMS keys. Khôi phục chúng bằng **dịch vụ sao lưu tương ứng**, phối hợp theo mốc thời gian logic với bản backup ứng dụng.

## 3. RPO, RTO và sự nhất quán của dữ liệu

### 3.1. Hai mục tiêu định lượng

- **Recovery Point Objective (RPO):** lượng dữ liệu có thể mất tối đa tính bằng thời gian. RPO 15 phút nghĩa là doanh nghiệp chấp nhận mất tối đa 15 phút thay đổi nếu sự cố xảy ra tại thời điểm bất lợi và chiến lược đáp ứng được mục tiêu.
- **Recovery Time Objective (RTO):** thời gian tối đa được phép từ khi xác định sự cố đến khi dịch vụ hữu ích đã được khôi phục.

Ví dụ **mục tiêu bài thực hành**:

| Thành phần | RPO giả định | RTO giả định | Chiến lược |
| --- | --- | --- | --- |
| Deployment/Service manifests | Một bản thay đổi đã được commit và triển khai | 1 giờ | GitOps + ACK Application Backup |
| RDS giao dịch học viên | 15 phút | 2 giờ | RDS backup + PITR/log backup nếu hỗ trợ |
| PVC báo cáo trung gian | 1 giờ | 2 giờ | Snapshot/Cloud Backup theo volume type |
| OSS bài nộp của học viên | 1 giờ hoặc nhỏ hơn | 4 giờ | Versioning + backup/replication phù hợp |
| Cache có thể tái tạo | Có thể mất toàn bộ cache | 30 phút | Rebuild từ nguồn dữ liệu chính |

Các con số là **giả định học tập**, không phải SLA Alibaba Cloud. Tần suất sao lưu mỗi giờ **không tự bảo đảm** RPO một giờ nếu job có thể lỗi hoặc kéo dài nhiều giờ.

### 3.2. RPO thực tế phụ thuộc backup thành công

Giả sử RPO của PVC là 60 phút:

~~~text
01:00 Snapshot thành công
02:00 Snapshot được lịch chạy nhưng FAILED
03:00 Snapshot bắt đầu, chưa hoàn thành
03:20 Sự cố

Điểm phục hồi có thể dùng gần nhất: 01:00
Mức mất dữ liệu tiềm năng: 2 giờ 20 phút
=> Không đạt RPO 60 phút.
~~~

Vì thế cần cảnh báo về **tuổi của bản backup thành công gần nhất** (`last_successful_backup_age`), không chỉ báo “đã tạo schedule”.

### 3.3. Crash-consistent và application-consistent

**Crash-consistent snapshot** phản ánh dữ liệu block tại một thời điểm gần như máy mất điện. Filesystem có thể khôi phục được nhưng một giao dịch database hoặc chuỗi ghi nhiều file có thể chưa nhất quán.

**Application-consistent backup** phối hợp với ứng dụng: tạm dừng ghi, flush dữ liệu, checkpoint hoặc quy trình backup riêng cho database. Với RDS, cơ chế managed backup/PITR thường thích hợp hơn tự snapshot PVC không hiểu transaction.

Nếu tài liệu upload lên OSS nhưng metadata nằm ở RDS, việc khôi phục RDS về 10:00 và OSS về 09:00 có thể khiến RDS tham chiếu tới object chưa có. Thiết kế cần **đối chiếu các mốc, idempotency và reconciliation** sau restore.

### 3.4. Ứng dụng phải có khả năng khôi phục

Spring Boot cần:

- Không phụ thuộc duy nhất vào IP Pod hoặc node.
- Chạy migration database an toàn, có versioning và rollback thích hợp.
- Có liveness/readiness probes, timeout và retry giới hạn.
- Định nghĩa file nào là dữ liệu chính, file nào chỉ là cache có thể tạo lại.
- Đọc secrets/credentials qua cơ chế an toàn ở môi trường restore.
- Ghi manifest của phiên bản ứng dụng và image digest đã chạy tại thời điểm backup.

## 4. Sao lưu manifest: GitOps không thay runtime backup

### 4.1. Git là nguồn cấu hình mong muốn

Một repository GitOps có thể có cấu trúc:

~~~text
learning-platform/
  base/
    deployment.yaml
    service.yaml
    hpa.yaml
    networkpolicy.yaml
  overlays/
    staging/
      kustomization.yaml
      patches.yaml
    production/
      kustomization.yaml
      patches.yaml
  infrastructure/
    ack-cluster.tf
    nodepools.tf
    rds-oss-references.tf
~~~

Mô hình trên là **ví dụ thư mục trong bài giảng**, không phải file được tạo bởi worker. Nội dung lưu trong Git nên qua review, CI validation và kiểm soát secret.

**Ưu điểm:** tái tạo desired state có thể kiểm toán, so sánh diff, rollback version và dùng lại khi tạo cluster mới.

**Giới hạn:** controller/add-on khác có thể tạo resource runtime không xuất hiện trong Git; các CRD/version cũ có thể thay đổi; PVC bytes, database data và OSS objects **không nằm trong manifest**.

### 4.2. Xuất YAML runtime để kiểm kê

Khi vận hành trong cluster được cấp phép:

~~~bash
# Chỉ đọc những Kubernetes resource của ứng dụng.
kubectl config current-context
kubectl get deploy,sts,ds,svc,ingress,hpa,configmap,pvc \
  -n learning-prod -o wide

# Đọc spec của một deployment và PVC.
kubectl get deployment learning-api -n learning-prod -o yaml
kubectl get pvc reports-data -n learning-prod -o yaml

# Kiểm tra StorageClass và CSI provisioner.
kubectl get storageclass
kubectl get pv
~~~

**Không đưa output chứa secret, token hay cấu hình nhạy cảm vào Git công khai**. Ngay cả `ConfigMap` có thể chứa thông tin cần kiểm soát. Không sử dụng `kubectl get secret -A -o yaml` như một chiến lược backup mặc định.

### 4.3. Vì sao `kubectl get -o yaml` không phải backup chuẩn?

YAML thực tế có thể chứa các trường được server tự sinh:

- `metadata.uid`, `resourceVersion`, `managedFields`, `creationTimestamp`.
- `status` và trạng thái controller.
- `spec.nodeName`, scheduler bindings và volume bindings tùy loại resource.
- Annotations/checksums của controllers và cluster-specific IDs.

Nếu áp dụng lại máy móc lên cluster khác, những trường này có thể gây lỗi, xung đột hoặc khôi phục sai. Hãy dùng **manifest đã chuẩn hóa từ GitOps** hoặc cơ chế restore của Backup Center biết cách xử lý Kubernetes object metadata; không coi output runtime là thay thế cho nó.

### 4.4. Helm/Kustomize và CRDs phải được giữ

Ngoài manifest của ứng dụng, kiểm kê:

- **Helm chart version + values** hoặc **Kustomize overlays**.
- **CustomResourceDefinitions (CRDs)** và controller tương ứng, chẳng hạn ALB Ingress, cert-manager, operator DB.
- **StorageClass và CSI driver**.
- **Namespace, quota, RBAC, NetworkPolicy**.
- **Container registry** và quyền pull image.
- **IAM/RAM roles, KMS keys, VPC/subnet/SG**.
- **GitOps bootstrap** và quyền repo.

Khôi phục một Custom Resource khi chưa cài CRD/controller ở cluster mới có thể không thành công, hoặc resource tồn tại mà không có controller thực thi.

## 5. Dữ liệu bền vững: PVC, PV, StorageClass và nơi lưu thật

### 5.1. Các đối tượng cần phân biệt

- **PersistentVolumeClaim (PVC):** yêu cầu tài nguyên lưu trữ trong namespace, ví dụ 20Gi, ReadWriteOnce.
- **PersistentVolume (PV):** đại diện tài nguyên volume gắn với storage backend.
- **StorageClass:** quy định cách provision, zone topology, reclaim policy mặc định và driver phù hợp.
- **CSI driver:** tích hợp Kubernetes với ECS cloud disks, NAS hoặc giải pháp storage.
- **VolumeSnapshot:** đối tượng Kubernetes CSI snapshot (khi API và driver hỗ trợ).

~~~mermaid
flowchart LR
    STS["StatefulSet / Pod"] --> CLAIM["PVC reports-data"]
    CLAIM --> PV["PV volume-xxx"]
    PV --> CSI["ACK CSI driver"]
    CSI --> DISK[("ECS cloud disk")]
    DISK --> SNAP[("ECS Snapshot")]
    POLICY["ACK Backup Center"] --> YAML[("OSS: YAML backups")]
    POLICY --> SNAP
~~~

**Điểm phân biệt:** bản sao YAML của PVC/PV ghi lại **tham chiếu và cấu hình**, còn snapshot/Cloud Backup mới bảo vệ **bytes**. Nếu chỉ backup PVC YAML, việc tạo lại PVC không nhất thiết khôi phục file trong filesystem.

### 5.2. Ma trận theo loại volume

| Storage trong workload | ACK Backup Center dùng gì? | Điều kiện / giới hạn |
| --- | --- | --- |
| Cloud disk (ECS ESSD) gắn PVC | ECS disk snapshot qua CSI trong cấu hình hỗ trợ | Cần snapshot service, CSI và quyền cloud API |
| NAS/CNFS NAS | Cloud Backup file-level theo cấu hình hỗ trợ | Cần CNFS/CSI/Cloud Backup và mạng nội bộ phù hợp |
| CPFS | Cloud Backup | Xác minh region và feature support |
| OSS-backed volume | Cloud Backup đối với data volume được mount | **Không đồng nghĩa** backup tất cả object trong bucket OSS |
| Local volume được Backup Center hỗ trợ | Cloud Backup theo driver và điều kiện | Khả năng khôi phục khác với disk di động, cần kiểm chứng |
| Các off-tree drivers như NFS/Ceph | Cloud Backup theo loại có hỗ trợ | Phải có driver/endpoint tương thích |
| `emptyDir`, memory volumes | Không bảo đảm backup dữ liệu bền vững | Thiết kế dữ liệu có thể tái tạo |
| RDS managed database | **Không nằm trong backup PVC** | Dùng RDS backup/PITR hoặc cơ chế DB riêng |
| OSS bucket nghiệp vụ không mount vào Pod | **Không nằm trong phạm vi volume backup** | Dùng OSS versioning/backup/replication độc lập |

Theo **ACK Backup Center overview cập nhật 09/09/2026**, đối với **migrations cross-region có kèm volume data**, tích hợp Backup Center **chỉ hỗ trợ cloud disk**. Việc backup NAS/OSS volumes trong cùng region không có nghĩa có thể dùng cùng workflow cross-region để khôi phục toàn bộ bytes.

### 5.3. Backup Center Application Backup chỉ xét mounted volumes

Đây là giới hạn dễ bị bỏ qua:

- **Application Backup:** sao lưu resource YAML thuộc ứng dụng và có thể chọn **Mounted Volumes** để backup dữ liệu gắn với các Pods thuộc phạm vi.
- Nếu một PVC chưa được **mount vào Pod**, Application Backup có thể **không backup dữ liệu** của PVC đó.
- **Data Protection:** tập trung vào **PVC/PV volume data**, có thể chọn **All Volumes**, loại storage hoặc PVC cụ thể theo khả năng.

Để bảo vệ **PVC không gắn Pod**, không chỉ dựa Application Backup; dùng Data Protection hoặc cơ chế backup volume riêng và xác minh trạng thái bản backup.

### 5.4. Ràng buộc zone, RWO và topology

Cloud disk thường có ràng buộc **availability zone**. Khôi phục disk data từ snapshot sang cluster cùng region có thể cần:

- Node pool/vSwitch ở **zone đích phù hợp**.
- StorageClass hỗ trợ disk type và zone.
- CSI provisioner và quyền snapshot/restore.
- Không để hai Pods ở hai cluster cùng mount một disk ReadWriteOnce trái với điều kiện hỗ trợ.
- Dùng tên PVC mới hoặc chiến lược detach/cutover để tránh tranh chấp tài nguyên.

Với **NAS** có nhiều mount clients, cần phối hợp ứng dụng về tính nhất quán khi nhiều Pods đồng thời ghi. Không giả định restore một bản copy NAS giữa các cluster đồng nghĩa hai bên có thể tiếp tục ghi độc lập an toàn.

## 6. ACK Backup Center: kiến trúc và thành phần

### 6.1. Cơ chế theo loại tài nguyên

Theo Alibaba Cloud Backup Center:

1. **Velero** ghi lại Kubernetes resources thành các bản sao YAML lưu trong **OSS backup vault**.
2. Đối với **ECS cloud disk PV**, Backup Center sử dụng **ECS snapshots** để bảo vệ dữ liệu tại thời điểm backup.
3. Đối với **NAS, CPFS, OSS-mounted, local hoặc một số nguồn khác**, **Cloud Backup** đảm nhiệm sao lưu dữ liệu file khi hỗ trợ.
4. Khi restore, các controllers/CSI tái tạo tài nguyên và khôi phục dữ liệu theo loại volume.

~~~mermaid
flowchart TB
    ACK["ACK managed cluster"] --> CTRL["migrate-controller / csdr"]
    CTRL --> VEL["Velero resource backup"]
    CTRL --> CSI["ECS CSI snapshots"]
    CTRL --> HBR["Cloud Backup"]
    VEL --> OSSB[("OSS backup bucket / vault")]
    CSI --> ES[("ECS disk snapshots")]
    HBR --> HBV[("Cloud Backup repositories")]
    OSSB --> REST["ACK restore workflow"]
    ES --> REST
    HBV --> REST
    REST --> NEWACK["Original hoặc target ACK cluster"]
~~~

**Backup Center là công cụ điều phối**, không phải một loại ổ lưu trữ sao lưu duy nhất. Điều này ảnh hưởng **phân quyền RAM, hóa đơn và lỗi khi khôi phục**.

### 6.2. Thành phần và namespace hệ thống

Trong ACK managed cluster, cần cài **migrate-controller** qua **Operations → Application Backup** khi chưa có. Sau khi cài, hệ thống tạo namespace **`csdr`** để chạy các thành phần liên quan như controller, Velero và client khác.

Không xóa `csdr`, sửa resource/finalizer hoặc sao lưu trực tiếp namespace này bằng cách tùy tiện. Theo tài liệu ACK, Backup Center có **cơ chế đồng bộ backup** riêng giữa cluster và vault.

Các namespace hệ thống như `kube-system`, `kube-public`, `kube-node-lease` không nên được khôi phục từ cluster khác như ứng dụng thông thường; components hệ thống cần được chuẩn bị riêng trên cluster đích.

### 6.3. Điều kiện phiên bản và storage

Tài liệu chức năng Backup Center mô tả Kubernetes tối thiểu 1.16 cho một số workflow, nhưng hướng dẫn **cài đặt thành phần cập nhật 29/09/2026** yêu cầu cluster phiên bản **Kubernetes 1.18+**. Các scenario dùng disk snapshots cũng cần **Kubernetes 1.18+, CSI** và phiên bản CSI phù hợp (ví dụ 1.1.0+ trong hướng dẫn backup).

**Thực hành an toàn:** dùng điều kiện trong hướng dẫn cài đặt tương ứng **loại cluster/phiên bản của người học**, không dựa vào một câu “1.16+” để khẳng định mọi tính năng đều dùng được. Cluster dùng **FlexVolume** không được hỗ trợ theo hướng dẫn cài đặt hiện hành; cần chuẩn bị lộ trình sang CSI.

Một số ACK Serverless/Edge editions có **giới hạn backup volume riêng**, vì vậy bài thực hành này đặt trong **ACK managed cluster hỗ trợ CSI**.

### 6.4. Quyền RAM và Kubernetes RBAC

Người vận hành Backup Center cần:

- Quyền thao tác backup/restore trên **Kubernetes API/CRDs** ở namespace `csdr` và các resources cần thiết.
- Quyền cloud API/role của dịch vụ để đọc ghi **OSS backup vault**.
- Quyền **ECS disk snapshot** khi backup cloud disk.
- Quyền **Cloud Backup** khi backup file volumes.
- Quyền tạo lại PVC/PV, StorageClass mapping, Ingress hoặc resource application theo scope.

Với ACK managed cluster, công cụ có thể dùng **service roles/quyền được cấp thông qua console**; không tự tạo RAM AccessKey dài hạn hoặc cấp wildcard AdministratorAccess để “chữa lỗi”. Hướng dẫn chính thức ghi nhận khi dùng bucket tên bắt đầu bằng `cnfs-oss-` thì cấu hình quyền OSS thường được đơn giản hóa.

Quyền backup **có thể truy cập manifests chứa Secret**; vì vậy tài khoản backup operator và OSS backup bucket phải được bảo vệ như tài sản nhạy cảm.

## 7. Chuẩn bị kế hoạch backup trước khi bật lịch

### 7.1. Kiểm kê theo service và namespace

Mẫu inventory cho ứng dụng học tập:

| Nhóm | Tài nguyên | Owner | Công cụ backup | Khôi phục ở đâu |
| --- | --- | --- | --- | --- |
| App Kubernetes | Deployment learning-api | Platform team | GitOps + Application Backup | ACK cluster đích |
| App config | Service, Ingress, ConfigMap | Platform team | GitOps + Application Backup | ACK cluster đích |
| Identity | ServiceAccount, RBAC | Security team | IaC + backup có kiểm soát | Sau khi xét RBAC cluster đích |
| Persisted reports | PVC reports-data trên ESSD | App team | ECS snapshot/ACK Data Protection | PVC/disk mới |
| DB | ApsaraDB RDS MySQL | DBA | RDS managed backup + PITR | RDS instance phục hồi |
| Course files | OSS learning-files | Content team | Versioning/OSS backup/CRR thích hợp | Bucket/versions phục hồi |
| Images | ACR image by digest | DevOps | ACR retention/replication | Registry vùng đích |
| Secrets | KMS/Secrets Manager | Security team | Key/secret policy backup có kiểm soát | Identity và secret store đích |

Cần ghi **resource IDs, account/region/zone, retention, encryption key, backup status, RPO/RTO, owner và bằng chứng restore**. Một spreadsheet inventory có thể hữu ích cho vận hành, nhưng bản thân nó không thay backup.

### 7.2. Quyết định các backup scopes

**Application Backup có volume:** khi cần khôi phục cả manifest và dữ liệu của mounted PVC cùng thời điểm gần nhau; dùng khi workload StatefulSet hoặc Deployment có state quan trọng.

**Application Backup không volume:** khi cần snapshot resource manifests/runtime, các volume đã có chiến lược độc lập hoặc application stateless.

**Data Protection:** khi cần bảo vệ PVC/PV không gắn Pod hoặc muốn quản lý volume backup riêng với application manifest.

**RDS/OSS riêng:** luôn là workflow độc lập nếu dữ liệu nằm trong managed RDS hoặc bucket nghiệp vụ không được Backup Center chọn như một volume.

### 7.3. Chính sách backup minh họa

~~~yaml
# Tài liệu chiến lược, KHÔNG phải spec ACK Backup Center CRD.
backupPolicy:
  environment: production
  namespaces:
    - learning-prod
  applicationManifests:
    source: "GitOps and ACK Application Backup"
    schedule: "every 6 hours"
    retentionDays: 30
  mountedCloudDisks:
    backup: "ACK Backup Center + ECS snapshots"
    schedule: "hourly where supported and verified"
    retentionDays: 14
  database:
    backup: "RDS managed full + log backup/PITR"
    rpoMinutes: 15
  oss:
    protection: "versioning and independent scheduled backup"
  recovery:
    testRestoreInterval: "monthly"
    regionDrillInterval: "quarterly"
~~~

Đây là **policy giả định**. Không tự áp dụng lịch hourly nếu giới hạn sản phẩm, khối lượng dữ liệu hoặc ngân sách không cho phép. Các retention của RDS và Cloud Backup được cấu hình trong dịch vụ tương ứng.

## 8. Tạo Backup Vault trên OSS

### 8.1. Backup Vault là gì?

Backup Center liên kết một **backup vault/repository** với OSS bucket chứa bản sao **Kubernetes resource YAML**. Các volume data được bảo vệ theo cơ chế riêng của snapshot/Cloud Backup.

Theo tài liệu console cập nhật 2026:

- Trong **ACK Console → Multi-cluster → Backup Center**, tạo **Backup Vault**.
- Chọn region, tên vault, OSS bucket và subdirectory nếu cần.
- Với **ACK managed cluster**, chuẩn bị bucket theo quy ước `cnfs-oss-...` trong region phù hợp để tích hợp quyền.
- Vault trong cùng region có thể dùng chung giữa các ACK clusters theo mô hình Backup Center.

**Đặc biệt:** vault/repository theo tài liệu **không sửa được sau khi tạo**, chỉ có thể xóa; không xóa thử một vault đang có bản sao cần thiết. Việc tạo lại cùng tên sau khi xóa cũng có thể gặp ràng buộc, do đó phải có governance và owner.

### 8.2. Bảo vệ bucket backup

- **Private bucket**: không public-read hoặc public-write.
- Phân quyền tối thiểu chỉ cho backup service và đội DR cần thiết.
- Bật logging/audit, cảnh báo xóa, bucket policy và encryption theo yêu cầu.
- Quản lý lifecycle/retention **theo hướng dẫn Backup Center**, không tự đặt OSS lifecycle xóa backup trước hạn.
- Tránh cho tài khoản deploy thông thường quyền `oss:DeleteObject` trên bucket backup.
- Nếu dùng CMK/KMS, lưu dependency key trong DR runbook; backup mã hóa không dùng được nếu không còn key phù hợp.
- Xem xét bản sao/biện pháp chống ransomware **độc lập với quyền của production** để tránh mất cả dữ liệu và backup.

Không đặt file backup YAML chứa Secrets vào một bucket dùng chung với tệp public của học viên.

## 9. Thực hiện Application Backup trong ACK Console

### 9.1. Cài component và xác minh

1. Vào **ACK Console → Clusters → cluster cần bảo vệ**.
2. Mở **Operations → Application Backup**.
3. Nếu chưa cài, chọn **Install** cho migrate-controller và hoàn tất bước authorization được yêu cầu.
4. Kiểm tra vault đã được tạo và kết nối.
5. Quan sát Pods thuộc namespace `csdr` có trạng thái phù hợp:

~~~bash
kubectl config current-context
kubectl get pods -n csdr
kubectl get deployments -n csdr
kubectl get backuplocation -n csdr
~~~

**Nếu cluster chưa bật Backup Center**, các lệnh trên có thể báo `NotFound` hoặc namespace không tồn tại; đó chưa phải kết luận hệ thống Kubernetes bị lỗi.

### 9.2. Tạo một backup tức thời

Trong **Operations → Application Backup → Instant Backup**:

1. Chọn **Backup Vault** có thể truy cập.
2. Chọn **Backup Type: Application Backup**.
3. Chọn namespace `learning-prod` hoặc namespace thử nghiệm đã được cấp quyền.
4. Chọn **Backup Volume: Mounted Volumes** nếu bài cần cả dữ liệu của PVC đang mount; nếu chọn Disable chỉ backup resource YAML.
5. Giới hạn bằng label/resource selection khi có yêu cầu; kiểm tra những loại resource bị loại trừ.
6. Đặt **Validity Period/retention** theo policy và tạo job.
7. Xem **Backup Records** để kiểm tra kết quả.

Theo tài liệu, **resources đang bị xóa vào thời điểm backup có thể không được đưa vào bản sao**. Không dùng backup đúng lúc đang cleanup/reroute nhiều tài nguyên mà kỳ vọng snapshot cấu hình nhất quán tuyệt đối.

### 9.3. Tạo backup plan theo lịch

Trong mục **Create Backup Plan**:

- Chọn kiểu **Application Backup** hoặc **Data Protection**.
- Chọn include/exclude namespaces rõ ràng.
- Chọn dữ liệu volume đúng nhu cầu.
- Đặt lịch theo cú pháp hỗ trợ (ví dụ cron `0 2 * * *` để chạy mỗi ngày lúc 02:00 trong múi giờ scheduler sử dụng).
- Đặt thời gian giữ backup.
- Kiểm tra **backup thành công đầu tiên**, không chỉ có plan ở trạng thái Enabled.

**Múi giờ:** trước khi vận hành production, xác nhận múi giờ thực tế mà console/schedule giải thích; không mặc định “02:00” là 02:00 giờ Việt Nam.

### 9.4. Phân biệt trạng thái Completed và bản sao đầy đủ

FAQ Backup Center cảnh báo: **Completed không bảo đảm mọi resource đều được xử lý thành công**. Có thể có `Warnings`, `Errors` hoặc những loại resource không nằm trong selection.

Ví dụ:

~~~bash
# Đọc trạng thái job và lý do từ Kubernetes CRD khi có quyền.
kubectl get applicationbackup -n csdr
kubectl describe applicationbackup <backup-name> -n csdr

# Kiểm tra PVC đã có ở namespace nguồn hay chưa.
kubectl get pvc -n learning-prod
kubectl get volumesnapshot -n learning-prod
~~~

Khi kết thúc một backup, đánh giá: **status, warnings/errors, số resource, danh sách PVC được backup, ECS snapshots và khả năng khôi phục thử**. Không chỉ chụp màn hình “Completed”.

## 10. Data Protection: sao lưu volume không phụ thuộc ứng dụng

### 10.1. Khi nào cần Data Protection?

Một PVC có thể tồn tại nhưng đang không được mount, ví dụ dữ liệu được giữ sau khi một StatefulSet tạm dừng hoặc một Deployment đã scale về 0.

Nếu cấu hình **Application Backup → Mounted Volumes**, dữ liệu PVC đó có thể không được sao lưu. **Data Protection** cho phép lựa chọn:

- **All Volumes**.
- **Specified Types of Volumes** theo storage type.
- **Specified Volumes** theo PVC.

Theo ACK, Data Protection hướng tới **PVC/PV data only**, không phải backup toàn bộ Deployments/Services. Để phục hồi cả ứng dụng, cần **Application Backup hoặc GitOps manifests**.

### 10.2. Quy trình

1. Kiểm kê PVC/PV/StorageClass và Pod attachment.
2. Chọn **Data Protection** trong Backup Center.
3. Xác định danh sách PVC hoặc loại volume phải bảo vệ.
4. Chọn lịch/retention và theo dõi job.
5. Xác minh ECS snapshot hoặc Cloud Backup job tương ứng.
6. Thử restore **vào PVC/disk mới**, không ghi đè dữ liệu production.
7. Đối chiếu mount path, UID/GID, quyền và checksum dữ liệu.

### 10.3. Nguy cơ khi chọn sai volume

- Backup chỉ metadata PVC nhưng bỏ qua bytes.
- Backup nhầm dữ liệu cache không cần, gây phí cao.
- Bỏ sót volume vì không còn Pod mount.
- Hai Pods/ứng dụng đang ghi NAS cùng lúc, file-level backup thiếu nhất quán ứng dụng.
- Khôi phục disk về zone không tương thích.
- Dùng cùng PVC name và đè lên/va chạm với object đã tồn tại.

Để giảm rủi ro, tổ chức nên gắn labels và lập **inventory ứng dụng–volume–owner** ngay từ ngày đầu triển khai.

## 11. Ví dụ StatefulSet Spring Boot có PVC

### 11.1. Tại sao dùng StatefulSet trong bài tập?

Spring Boot API lý tưởng nên stateless và đưa file cuối cùng lên OSS. Tuy nhiên để **thực hành PVC**, ta mô phỏng một service lưu **báo cáo tổng hợp** trên disk, cần giữ file sau khi Pod bị thay thế.

Ví dụ dưới đây dùng **một replica** và PVC riêng. Đây **không phải khuyến nghị** dùng StatefulSet thay database RDS; mục đích là minh họa backup một persisted filesystem trong ACK.

### 11.2. Manifest thực hành

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: learning-backup-lab
  labels:
    environment: backup-lab
    app.kubernetes.io/part-of: learning-platform
---
apiVersion: v1
kind: Service
metadata:
  name: report-worker
  namespace: learning-backup-lab
spec:
  clusterIP: None
  selector:
    app: report-worker
  ports:
    - name: http
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: report-worker
  namespace: learning-backup-lab
spec:
  serviceName: report-worker
  replicas: 1
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: report-worker
          image: registry.example.com/learning/report-worker:1.0.0
          ports:
            - name: http
              containerPort: 8080
          volumeMounts:
            - name: reports
              mountPath: /data/reports
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: reports
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: "<CSI-CLOUD-DISK-STORAGECLASS>"
        resources:
          requests:
            storage: 20Gi
~~~

**Điều kiện trước khi chạy lab:**

- Thay `registry.example.com/...` bằng image Spring Boot do nhóm sở hữu.
- Thay `<CSI-CLOUD-DISK-STORAGECLASS>` bằng StorageClass có thật, hỗ trợ cloud disk ở zone/node dự kiến.
- Image phải có endpoint readiness như khai báo hoặc manifest cần sửa cho tương thích.
- Kiểm tra namespace/StorageClass quotas và chi phí snapshot/disk.
- Dữ liệu bài tập dùng **tệp giả**, không dùng hồ sơ học viên thật.

Kubernetes StatefulSet tạo PVC tên thường theo dạng `reports-report-worker-0`; không nên giả định PVC tên cố định `reports-data` cho ví dụ này.

### 11.3. Ghi dữ liệu thử nghiệm

Sau khi Pod Running/Ready, có thể tạo file giả trong lab:

~~~bash
kubectl get pods,pvc -n learning-backup-lab
kubectl describe pvc reports-report-worker-0 -n learning-backup-lab

# Chỉ minh họa cho Pod lab và image có /bin/sh.
kubectl exec -n learning-backup-lab report-worker-0 -- \
  sh -c 'printf "report_id=demo-001\nstatus=ready\n" > /data/reports/demo.txt'

# Đọc lại file và tính checksum bằng công cụ có trong container.
kubectl exec -n learning-backup-lab report-worker-0 -- \
  sh -c 'cat /data/reports/demo.txt; sha256sum /data/reports/demo.txt'
~~~

Khi dùng image distroless hoặc container non-root không có shell/không có quyền ghi mount, cần cách tạo file bằng chức năng ứng dụng hoặc test Pod có quyền hợp lệ; không tự chạy container privileged để xử lý.

### 11.4. Kiểm thử metadata trước backup

~~~bash
kubectl get statefulset report-worker -n learning-backup-lab -o wide
kubectl get pvc reports-report-worker-0 -n learning-backup-lab -o wide
kubectl get pv
kubectl get storageclass
kubectl get pods -n learning-backup-lab -o wide
~~~

Ghi nhận `StorageClass`, PVC name, zone, Pod readiness, file checksum và image digest. Đây là **bằng chứng nền** để so với môi trường restore.

## 12. Khôi phục manifests và volume bằng Backup Center

### 12.1. Chuẩn bị cluster đích

Trước khi restore:

1. Xác nhận **region, Kubernetes version và ACK edition** hỗ trợ Backup Center.
2. Tạo node pools/vSwitch, chuẩn bị **CNI, CSI, StorageClass** và IP/quota thích hợp.
3. Cài **migrate-controller** ở cluster đích, cấp quyền truy cập OSS vault/snapshots/Cloud Backup theo scope.
4. Cài CRDs/controllers của ứng dụng trước nếu backup có Custom Resources; ví dụ ACR credential helper và ALB Ingress/ALBConfig khi dùng.
5. Xác định **namespace mapping**, image registry mapping và PVC naming strategy.
6. Bảo đảm cloud disks/snapshots/keys có thể sử dụng tại region/zone đích.
7. Chuẩn bị RDS, OSS, secrets và network policies riêng cho môi trường đích.
8. Chỉ định người phê duyệt và điểm bắt đầu/rollback của quy trình.

Một bản backup resource YAML không tự tái tạo VPC, RAM roles, KMS keys, RDS hoặc cả một cluster ACK hoàn chỉnh.

### 12.2. Chọn backup và restore qua console

Trong cluster đích:

1. Mở **Operations → Application Backup → Restore Instantly**.
2. Chọn backup vault; nếu chưa thấy vault, chọn **Initialize Backup Vault** và kiểm tra nó sẵn sàng.
3. Chọn backup record phù hợp (đủ data và đúng thời điểm).
4. Xác định namespace đích: có thể **remap** tên, ví dụ `learning-prod:learning-recovery-test`.
5. Nếu dùng image registry khác, cấu hình **Reset Image Repository**.
6. Xem **StorageClass Conversion** nếu có; theo tài liệu, chỉ một số **FileSystem-type volumes không phải disk** được Cloud Backup bảo vệ mới hỗ trợ chuyển đổi, không phải mọi RWX/ROM đều chuyển được sang disk.
7. Chạy restore và theo dõi **Restore Records**, `Warnings`/`Errors`.
8. Đối chiếu application Pods, PVC/PV và Service endpoints; chưa chuyển production traffic.

### 12.3. Quy tắc rất quan trọng: restore không overwrite object đang tồn tại

Theo tài liệu Backup Center: **restore chỉ tạo tài nguyên chưa tồn tại, không ghi đè resource trùng tên trong cluster đích**.

Do vậy:

- Nếu `Deployment/learning-api` đã tồn tại, không nghĩ nó sẽ được “rollback” thành spec cũ bằng lệnh restore.
- Nếu PVC cùng tên đã tồn tại, restore có thể **skip** để tránh mất dữ liệu, dẫn đến kết quả không khớp kỳ vọng.
- Khi muốn thử backup, ưu tiên **namespace mới, PVC mới** hoặc cluster đích riêng.
- Nếu cần phục hồi dữ liệu trên production, chuẩn bị runbook xác minh ownership, backup hiện tại, downtime, cutover và rollback; **không tự xóa PVC/PV/namespace production** để “tránh trùng tên” nếu chưa hiểu reclaim policy.

Tài liệu cũng cảnh báo **disk volume không được mount đồng thời từ những nơi không hỗ trợ chia sẻ**; nếu restore manifest tham chiếu cùng disk ID, có thể gây tranh chấp. Cần chọn workflow tạo disk mới từ snapshot hoặc detach/cutover được hỗ trợ.

### 12.4. Khôi phục file không có nghĩa ứng dụng healthy

Sau restore, kiểm tra:

~~~bash
kubectl get deploy,sts,ds,svc,ingress,pvc -n learning-recovery-test
kubectl get pods -n learning-recovery-test -o wide
kubectl get events -n learning-recovery-test --sort-by=.lastTimestamp

# Với backup/restore CRDs có sẵn:
kubectl get applicationrestore -n csdr
kubectl describe applicationrestore <restore-name> -n csdr

# Xem PVC thực tế đã Bound hay chưa.
kubectl describe pvc <restored-pvc-name> -n learning-recovery-test
~~~

**Running ≠ Ready ≠ application-correct.** Kiểm tra file/checksum, schema DB, API behavior, RBAC, TLS, Ingress/LB health checks, secret injection và network tới RDS/OSS.

### 12.5. Không tự chuyển lưu lượng

FAQ Backup Center nêu **SLB listeners không tự được chuyển traffic** khi restore; tùy tình huống listener có thể bị vô hiệu hoặc một SLB mới được tạo. Phải xây dựng **cutover** riêng cho DNS/ALB/SLB/Ingress, health checks, traffic draining và rollback.

Để có DR an toàn, đưa traffic vào cluster đích **chỉ khi đã xác minh dữ liệu và SLO**.

## 13. Sao lưu RDS và OSS cùng ứng dụng ACK

### 13.1. RDS là nguồn dữ liệu ngoài cluster

Spring Boot kết nối ApsaraDB RDS MySQL thông qua private endpoint. Khi backup ACK namespace, RDS **không phải PVC của Pod**, do đó không được bảo vệ bởi `Mounted Volumes`.

Dùng các tính năng RDS phù hợp:

- Full/data backup theo edition.
- Log backup và **Point-in-Time Recovery (PITR)** nếu engine/edition/region hỗ trợ.
- Chọn retention theo RPO và yêu cầu tuân thủ.
- Kiểm tra backup chain, restore permissions và khả năng khởi tạo **RDS instance phục hồi**.
- Có kế hoạch cấu hình lại connection string/secret của Spring Boot.

Với **RDS MySQL**, tài liệu về PITR cập nhật 2026 mô tả chính sách giữ **full backup trước thời điểm window và log chain liên tục**, tạo khả năng phục hồi trong khoảng thời gian đã định khi backup còn đầy đủ.

Không bật backup mỗi giờ cho PVC rồi cho rằng mọi giao dịch trong RDS được giữ theo cùng mốc.

### 13.2. OSS objects được bảo vệ riêng

Bài nộp và video trong bucket OSS nghiệp vụ có vòng đời độc lập với Pod:

- **Versioning:** giữ các phiên bản trước khi object bị ghi đè hoặc xóa theo chính sách bucket, để có thể restore version phù hợp.
- **Cloud Backup for OSS:** backup object theo lịch/cấu hình dịch vụ, kiểm chứng hỗ trợ và restore.
- **Cross-region replication (CRR):** tạo bản sao sang region khác theo policy; cần hiểu rõ cách **replicate deletions và delete markers**.
- **Retention/WORM:** sử dụng cho dữ liệu cần bảo vệ chống sửa/xóa trong thời hạn theo yêu cầu, khi sản phẩm và chính sách hỗ trợ.
- **Lifecycle:** quản lý version cũ và chi phí, nhưng có thể xóa vĩnh viễn những bản phục hồi cần thiết nếu thiết kế sai.

**Replication không mặc nhiên là backup chống ransomware.** Nếu chính sách sao chép cả thao tác xóa/ghi đè, dữ liệu xấu có thể được sao chép. Bảo vệ thêm bằng versioning, retention và quyền xóa tách biệt.

### 13.3. Khi một transaction tham chiếu OSS object

Giả sử RDS lưu bảng `assignment_submission` với `object_key` trong OSS:

~~~text
10:01:00 Browser hoàn tất upload OSS object A.
10:01:03 Spring Boot ghi RDS row tham chiếu A.
10:02:00 Backup RDS được tạo.
10:02:30 OSS backup hoàn tất nhưng chỉ chứa dữ liệu đến 10:00.
10:10:00 Sự cố và restore.
~~~

Nếu khôi phục RDS về 10:02 và OSS về 10:00, row tham chiếu A sẽ còn nhưng object A chưa có trong bản sao. Cần **backup window phù hợp, reconciliation job, object retention/versioning và runbook khôi phục chéo**.

Với dữ liệu quan trọng, lựa chọn phục hồi phải xem **mốc nhất quán nghiệp vụ** chứ không chỉ chọn bản backup mới nhất của từng dịch vụ một cách độc lập.

### 13.4. Secret/KMS dependency

Ngay cả khi RDS/OSS đã khôi phục, ứng dụng có thể lỗi vì:

- Workload RAM role/STS session không còn đúng.
- Kubernetes Secret hoặc external secret bị thiếu.
- KMS key cần để giải mã disk/OSS/backup không tồn tại hoặc bị disabled.
- Security Group/NetworkPolicy không cho phép đường kết nối.
- DNS hoặc endpoint đã đổi trong môi trường đích.

Do đó, Backup Center chỉ là một phần trong **application recovery plan**.

## 14. Cross-cluster, cross-zone và cross-region disaster recovery

### 14.1. Ba tình huống có phạm vi khác nhau

| Tình huống | Mục tiêu | Điều cần kiểm tra |
| --- | --- | --- |
| Restore trong cùng ACK cluster | Sửa xóa nhầm resource hoặc volume | Tên PVC/Pod trùng, dữ liệu mới và rollback |
| Restore sang cluster khác **cùng region** | Nâng phiên bản cluster, chuyển CNI/CSI, xử lý lỗi cluster | StorageClass/zone, KMS, controllers, namespace mapping |
| Restore sang cluster **khác region** | DR khi cả region gặp sự cố | Dữ liệu volume chỉ hỗ trợ loại disk theo Backup Center; cần thiết kế RDS/OSS riêng |

### 14.2. Cross-region: giới hạn không được bỏ qua

Theo tài liệu **Migrate applications across regions and clusters** ngày 23/06/2026:

- Backup Center cross-region hỗ trợ **stateless applications** và **stateful applications chỉ dùng Alibaba Cloud disks** trong đường volume migration được mô tả.
- Các storage khác như **NAS, OSS-mounted hoặc file volumes không phải cloud disk** không được khôi phục volume data qua cùng workflow cross-region.
- Với stateful apps dùng storage khác, cần **bỏ chọn Backup Volume** để tránh job thất bại và **tự chuẩn bị dữ liệu đích** bằng công cụ tương ứng.
- Target cluster cần **CSI** và phiên bản Kubernetes phù hợp (ví dụ Kubernetes 1.18+ trong workflow).
- Cần cài phụ thuộc hệ thống như ACR credential helper, ALB Ingress/ALBConfig trước khi restore khi workload dùng chúng.

**Đừng dùng bảng “NAS được Backup Center hỗ trợ” ở cùng-region để suy ra NAS được replicate bằng Backup Center cross-region.** Đây là hai phạm vi khác nhau.

### 14.3. Mạng và DNS của vault

Tài liệu backup cross-region ghi:

- OSS bucket và ACK cluster **cùng region** có đường kết nối được tích hợp cho backup vault.
- Trong một số cross-region setup, truy cập backup vault cần **public network path**; phải kiểm tra kết nối, route/NAT và bảo mật.
- Tránh tự giả định backup sẽ truyền toàn bộ dữ liệu qua private VPC ngay cả khi cluster đích ở region khác.

Kiểm tra `BackupLocation` của cluster đích và network config thay vì thay Security Group ngẫu nhiên.

### 14.4. Quy trình DR với RDS/OSS

1. Dựng ACK cluster đích cùng IaC và phiên bản add-ons được duyệt.
2. Restore manifest/volume cloud disk qua Backup Center nếu hỗ trợ.
3. Restore **RDS** trong region đích bằng backup/cross-region DB strategy riêng.
4. Restore **OSS** từ bucket backup/replica/version có dữ liệu đúng thời điểm.
5. KMS key và quyền giải mã/STS phải có ở môi trường đích.
6. Cập nhật ConfigMap/Secrets/URLs, RDS endpoint, bucket/region và registry.
7. Kiểm thử application consistency, health, latency, data checks.
8. Chuyển traffic theo DNS/LB có kiểm soát và theo dõi metrics.

**RTO phải cộng thời gian tạo cluster và phục hồi dịch vụ data layer**, không chỉ thời gian `kubectl apply`.

## 15. Chiến lược bảo mật cho backup

### 15.1. Phân quyền tối thiểu và tách trách nhiệm

| Vai trò | Cần gì | Không nên có mặc định |
| --- | --- | --- |
| Backup scheduler/service | Ghi backup YAML tới vault, tạo snapshot/Cloud Backup theo job | Quyền xóa mọi bucket/RDS không liên quan |
| Restore operator | Đọc vault, tạo tài nguyên đích, phục hồi dữ liệu trong môi trường được duyệt | Quyền ghi đè production ngoài change window |
| Application deployer | Triển khai app qua GitOps | Quyền xóa backup vault/CMK |
| KMS administrator | Quản lý key lifecycle/permissions | Truy cập rộng mọi nội dung backup khi không cần |
| Auditor | Xem cấu hình, log và bằng chứng restore | Sửa/xóa backup hoặc dữ liệu nghiệp vụ |

Sao lưu và restore có đặc quyền cao: restore một RoleBinding hoặc Secret sai có thể cấp quyền quá mức cho người dùng/Pod đích. Hãy kiểm tra **RBAC và namespace mappings** khi phục hồi sang cluster mới.

### 15.2. Secrets trong bản sao manifest

Kubernetes Secret lưu dữ liệu có thể được **base64-encoded**, không có nghĩa bản sao YAML là ciphertext an toàn. Nếu Application Backup chọn Secrets, bucket chứa backup phải được xem như **kho chứa thông tin nhạy cảm**.

Có thể chọn loại trừ Secret khỏi backup và tái tạo từ **KMS/Secrets Manager** hoặc hệ thống external secrets, nhưng điều này chỉ an toàn nếu **runbook và quyền khôi phục secrets** đã được kiểm thử. Không loại trừ rồi phát hiện ứng dụng không thể boot.

**Không ghi:** RAM AccessKey, STS SecurityToken, database password, OSS signed URL hoặc decrypted Secret vào log chẩn đoán hoặc tài liệu thực hành.

### 15.3. Encryption và KMS

Dữ liệu có thể được mã hóa ở nhiều lớp:

- OSS bucket backup: server-side encryption theo cấu hình.
- ECS disk snapshots: mã hóa kế thừa từ disk và key theo khả năng sản phẩm.
- Cloud Backup vault: mã hóa/retention theo dịch vụ.
- RDS backups: bảo vệ theo engine và key phụ thuộc.
- App secrets/field encryption: cơ chế riêng của ứng dụng.

Nếu dùng **CMK do khách hàng quản lý**, cần duy trì key/authorization tới hết vòng đời của backup và qua restore. Xóa/disable key đang cần để đọc encrypted snapshot hoặc vault có thể khiến bản backup không phục hồi được.

### 15.4. Chống backup bị xóa theo cùng một credential

Một ransomware/nhân viên bị compromise có quyền xóa production và backup sẽ phá mô hình DR. Cần cân nhắc:

- Tách backup operator và application deployer.
- Tách account/bucket hoặc áp dụng retention/WORM khi phù hợp.
- Có audit và cảnh báo delete/disable key/backup policy changes.
- Giữ backup nhiều mốc thay vì chỉ bản mới nhất.
- Kiểm tra cơ chế copy/snapshot có chống xóa nhầm ngoài phạm vi tài khoản chính không.
- Diễn tập khôi phục với quyền của đội DR, không dùng root account thường ngày.

## 16. Quan sát backup, retention và chi phí

### 16.1. Các chỉ số nên giám sát

| Chỉ số | Mục tiêu |
| --- | --- |
| Tuổi bản backup **thành công** mới nhất | Cảnh báo khi vượt RPO thiết kế |
| Job Completed / PartiallyFailed / Failed | Biết backup có thực sự bao phủ tài nguyên |
| Số warnings/errors và objects skipped | Phát hiện bỏ sót PVC, ConfigMap, CRD |
| ECS snapshot Ready/Available | Đảm bảo volume có điểm khôi phục hợp lệ |
| Cloud Backup client/vault health | Phát hiện NAS/OSS/local backup lỗi |
| Dung lượng dữ liệu backup và tốc độ tăng | Kiểm soát snapshot, OSS và Cloud Backup phí |
| Dung lượng/tuổi PVC trong namespace | Phát hiện backup scope và nhu cầu lưu trữ |
| Restore drill success rate | Chứng minh backup dùng được |
| Restore elapsed time vs RTO | Đo khả năng DR thật, không chỉ dự kiến |
| KMS key state và quyền service role | Ngăn bản mã không thể giải mã |
| Backup retention expiry / deletion events | Tránh mất các restore points cần thiết |
| DB PITR window và OSS version retention | Đảm bảo RDS/OSS có thời điểm phục hồi tương thích |

### 16.2. Chi phí của Backup Center

Theo tài liệu Alibaba Cloud năm 2026, **tính năng Backup Center không có phí tính riêng**, nhưng những dịch vụ nền vẫn được tính phí:

- **OSS storage/requests** để giữ YAML và metadata bản backup.
- **ECS disk snapshot storage**, snapshot copy và truyền dữ liệu liên vùng nếu áp dụng.
- **Cloud Backup** cho NAS/OSS/CPFS/local volumes, theo vault/data/feature.
- **RDS backup/PITR** ngoài phạm vi cluster.
- **OSS versioning/replication/backup** cho bucket nghiệp vụ.
- **KMS/CMK**, network, data transfer và bản sao ở vùng khác.
- **ACK cluster/compute** trong các lần restore drill hoặc chạy đồng thời hai môi trường.

~~~text
Monthly backup cost estimate =
  OSS YAML backups
  + ECS snapshots and copies
  + Cloud Backup volume repositories/operations
  + RDS backup/PITR
  + OSS business-data protection
  + DR test compute/cluster/network
  + logging/audit/KMS where charged
~~~

**Không tự nhân số lần snapshot với toàn bộ kích thước disk để tính chính xác phí.** Snapshot incremental và cách tính billing của từng dịch vụ có thể khác. Cần lấy giá/usage thực tế ở region và gói của tài khoản.

### 16.3. Retention theo nhu cầu khôi phục

Ví dụ một chiến lược giữ nhiều thế hệ:

~~~text
Hourly backups:   giữ 24-48 giờ cho phục hồi gần.
Daily backups:    giữ 14-30 ngày.
Weekly backups:   giữ 8-12 tuần.
Monthly archives: theo chính sách tuân thủ, nếu cần.

Drill cadence:    mỗi tháng với service quan trọng.
DR region drill:  hàng quý hoặc theo risk appetite.
~~~

Đây là **mẫu chính sách để thảo luận**, không bảo đảm Backup Center hỗ trợ “grandfather-father-son” tự động với mọi loại backup. Nếu sản phẩm không hỗ trợ retention nhiều tầng trực tiếp, thiết kế thêm các backup plans/vaults độc lập hoặc công cụ phù hợp; không can thiệp xóa snapshot ngoài workflow đã kiểm soát.

Retention quá ngắn dễ mất restore point trước khi sự cố được phát hiện; retention quá dài có thể gây phí, rủi ro giữ dữ liệu cá nhân quá hạn và phụ thuộc key khó quản lý.

## 17. Bài thực hành tổng hợp: backup và restore ứng dụng có PVC

### 17.1. Phạm vi lab an toàn

Thực hiện trong **ACK managed cluster thử nghiệm được cấp quyền**. Mục tiêu:

- Backup một StatefulSet Spring Boot với PVC chứa file demo.
- Bảo vệ **resource YAML + data disk volume** qua Backup Center.
- Khôi phục vào **namespace test/cluster test riêng**, không ghi đè dữ liệu gốc.
- So sánh checksum file, PVC Bound, application readiness và resource configuration.
- Ghi kết quả để đánh giá RPO/RTO.

Không làm trên production và không xóa namespace, PV, snapshot hoặc cloud disk chứa dữ liệu thật.

### 17.2. Điều kiện kỹ thuật

- ACK managed cluster có Backup Center/migrate-controller hoạt động.
- StorageClass cloud disk CSI phù hợp node zone và quota.
- OSS backup vault đã thiết lập.
- ECS snapshot service được bật và đủ permission.
- Image Spring Boot demo đã có trong registry và pull được.
- Namespace `learning-backup-lab` không có dữ liệu nhạy cảm.
- Nhóm có quyền xem job, PVC/PV, snapshot và restore vào môi trường lab.
- Có giới hạn ngân sách cloud disk, snapshot, thời gian hoạt động và cleanup.

### 17.3. Bước A — Tạo dữ liệu và ghi nhận mốc

1. Deploy StatefulSet ở mục 11.2 với image và StorageClass thật.
2. Chờ Pod Ready, PVC Bound.
3. Tạo file `demo.txt` và ghi sha256sum.
4. Ghi `image digest`, số replicas, annotations quan trọng, StorageClass và key encryption nếu có.
5. Ghi thời điểm UTC và local của phép thử.

Ví dụ bảng baseline:

| Trường | Giá trị minh họa |
| --- | --- |
| namespace | `learning-backup-lab` |
| StatefulSet | `report-worker`, replicas=1 |
| PVC | `reports-report-worker-0` |
| Loại storage | ECS cloud disk qua CSI |
| File | `/data/reports/demo.txt` |
| Hash | `sha256sum` thu tại thời điểm T0 |
| Recovery namespace | `learning-recovery-test` |
| Database/OSS | Không chứa dữ liệu thật trong lab |

### 17.4. Bước B — Tạo bản backup

1. Mở ACK Console và chọn cluster.
2. Chọn **Operations → Application Backup → Instant Backup**.
3. Chọn namespace `learning-backup-lab`.
4. Chọn **Application Backup** và **Backup Volume: Mounted Volumes**.
5. Chọn vault/retention cho lab, không dùng bucket production.
6. Khởi chạy và xem Backup Records.
7. Kiểm tra Completed **kèm** Warnings/Errors.
8. Xác nhận volume snapshot từ đúng disk được tạo và sẵn sàng.

Đối chiếu qua các lệnh read-only:

~~~bash
kubectl get applicationbackup -n csdr
kubectl describe applicationbackup <backup-name> -n csdr
kubectl get pvc -n learning-backup-lab
kubectl get volumesnapshot -n learning-backup-lab
kubectl get pods -n csdr
~~~

Nếu không thấy VolumeSnapshot, đừng vội kết luận backup không chứa data; phụ thuộc cách controller đặt/giữ objects và backend. Kiểm tra **backup record + snapshot ECS/Cloud Backup job** theo tài liệu.

### 17.5. Bước C — Khôi phục vào namespace mới

1. Tạo/chuẩn bị namespace đích `learning-recovery-test` với label rõ ràng.
2. Chọn **Restore Instantly** và **backup vault**.
3. Chọn backup `learning-backup-lab`.
4. Dùng **Reset Namespace: `learning-backup-lab:learning-recovery-test`** theo workflow được hỗ trợ.
5. Kiểm tra tên PVC, snapshot và đường data; **không mount lại disk production cùng lúc**.
6. Nếu cần, cấu hình image registry mapping.
7. Thực hiện restore, chờ hoàn tất và đọc warnings/errors.
8. Nếu Kubernetes resource trùng tên hoặc PVC trỏ về disk cũ, **dừng** và đối chiếu restore mode; không xóa/finalizer patch tùy tiện.

**Không có bước nào mặc định tự trỏ DNS public tới cluster/namespace mới.** Đó là phần cutover riêng nếu chuyển production.

### 17.6. Bước D — Kiểm tra kết quả

~~~bash
kubectl get pods,sts,svc,pvc -n learning-recovery-test
kubectl get events -n learning-recovery-test --sort-by=.lastTimestamp
kubectl get applicationrestore -n csdr
kubectl describe applicationrestore <restore-name> -n csdr

# Nếu Pod khôi phục đã Ready, image có shell và mount đúng:
kubectl exec -n learning-recovery-test report-worker-0 -- \
  sh -c 'cat /data/reports/demo.txt; sha256sum /data/reports/demo.txt'
~~~

So sánh hash với baseline; kiểm tra file size, permissions, readonly/writable state, metadata và application health. **Chỉ có Pod Running chưa đủ** chứng minh dữ liệu đã được phục hồi.

Với workload có database thật, bổ sung truy vấn read-only và đối chiếu số dòng/checkpoint logic sau khi restore RDS riêng.

### 17.7. Bước E — Thử các tình huống lỗi có kiểm soát

| Tình huống thử | Kết quả cần quan sát |
| --- | --- |
| Chọn backup chỉ YAML, không Volume | Restore app có thể có PVC references nhưng file demo không được khôi phục |
| PVC không được mounted lúc backup | Application Backup có thể bỏ qua bytes, Data Protection mới phù hợp |
| Image registry không tồn tại ở cluster đích | ImagePullBackOff, cần repository mapping/credential |
| StorageClass bị thiếu | PVC Pending, restore không đạt RTO |
| Destination không có Pod IP/node capacity | Pod Pending dù restore job tạo resource thành công |
| Backup vault chưa được Initialize | Không thấy hoặc không chọn được bản backup |
| Key CMK không dùng được | Cloud disk/snapshot restore có thể lỗi |
| Resource đã tồn tại ở đích | Backup Center không overwrite; có thể skip/xung đột |
| RDS không restore tương ứng | API Ready giả nhưng nghiệp vụ hoặc DB calls thất bại |
| Dữ liệu hash khác baseline | Restore không đáp ứng yêu cầu, điều tra snapshot/consistency |

Các phép thử chỉ được thực hiện bằng **resource giả**, không dùng biện pháp phá hủy production để tạo lỗi.

### 17.8. Báo cáo thử nghiệm

~~~yaml
# Mẫu báo cáo, KHÔNG phải spec API ACK.
restoreDrill:
  service: "learning-report-worker-lab"
  sourceNamespace: "learning-backup-lab"
  targetNamespace: "learning-recovery-test"
  backupType: "Application Backup + mounted volumes"
  backupStatus: "Completed-with-no-unresolved-errors"
  sourceStorage: "ECS disk PVC"
  validation:
    manifestRestored: true
    pvcBoundToExpectedDisk: true
    fileChecksumMatched: true
    readinessHealthy: true
    networkAccessVerified: true
    rdsOssCheckedSeparately: true
  measuredRpoMinutes: "<ghi-tu-thuc-te>"
  measuredRtoMinutes: "<ghi-tu-thuc-te>"
  approver: "<nguoi-duoc-uy-quyen>"
  cleanupConfirmed: false
~~~

Nếu chưa thực sự chạy lab, các trường `true` ở mẫu chỉ là **expected report fields**, không được sử dụng để khẳng định đã thực hiện thành công. Điền kết quả đo và đánh giá độc lập.

## 18. Xử lý sự cố Backup Center và khôi phục

### 18.1. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Không cài được Backup Center | Cluster edition/version không hỗ trợ, FlexVolume, thiếu quyền | ACK version, CSI, service authorization |
| `csdr` Pods Pending/CrashLoop | Node thiếu CPU/RAM/Pod IP, component lỗi | `kubectl get/describe pods -n csdr` |
| `AddonRoleNotAuthorized` | Service role chưa được authorize | RAM quick authorization/ACK console |
| `APISERVER.403` | Operator thiếu Kubernetes RBAC cho backup CRDs | Role/ClusterRole theo tài liệu |
| `VaultError` | OSS bucket không có, sai quyền hoặc network | Bucket `cnfs-oss-`, BackupLocation, endpoint |
| Backup `PartiallyFailed` | Một số resources/PVC lỗi | ApplicationBackup `Errors/Warnings` |
| Completed nhưng thiếu data PVC | Chỉ chọn YAML hoặc PVC không mount | Backup Volume option, Data Protection |
| Snapshot không Ready | CSI provisioner, snapshot service hoặc quyền ECS | VolumeSnapshot + ECS snapshot console |
| Cloud Backup data file lỗi | Cloud Backup chưa bật, vault/client/permissions | HBR client trong `csdr`, Cloud Backup console |
| Backup job kẹt InProgress | Controller/Velero/client lỗi, snapshot chờ | Pod logs, `describe applicationbackup` |
| Restore không thấy backup ở cluster đích | Backup vault chưa Initialize hoặc không sẵn sàng | `backuplocation` Available |
| PVC không Bound sau restore | StorageClass/zone/disk quota/CSI vấn đề | `kubectl describe pvc`, node topology |
| Restore báo conflict | Resource/PVC trùng tên ở target | Backup Center không overwrite, đổi đích |
| Ingress/LB không nhận traffic | Controller/ALBConfig thiếu, listener không tự switch | LB/Ingress setup và runbook cutover |
| ImagePullBackOff | Thiếu registry access hoặc image đã bị xóa | ACR credential helper, image digest |
| API trả 503 dù Pod Running | Readiness/dependency/RDS/OSS chưa sẵn sàng | Probes, Secret, network và DB restore |
| Cross-region NAS data không phục hồi | Không hỗ trợ qua workflow Backup Center cross-region | Backup NAS/OSS riêng, không dùng mode volume |
| CMK key bị disabled/missing | Không giải mã được disk/snapshot | Key state, RAM authorization, DR key plan |

### 18.2. Các lệnh chẩn đoán read-only

~~~bash
# Kiểm tra component Backup Center.
kubectl get pods -n csdr
kubectl get deployments -n csdr
kubectl get backuplocation -n csdr
kubectl describe backuplocation <vault-name> -n csdr

# Xem backup và restore records.
kubectl get applicationbackup,applicationrestore -n csdr
kubectl describe applicationbackup <backup-name> -n csdr
kubectl describe applicationrestore <restore-name> -n csdr

# Kiểm tra trạng thái workload phục hồi.
kubectl get pods,deployments,statefulsets,pvc -n learning-recovery-test
kubectl get events -n learning-recovery-test --sort-by=.lastTimestamp
~~~

Nếu namespace/CRDs `csdr` chưa được cài, lệnh tương ứng báo thiếu resource; không tạo CRD tùy tiện chỉ để lệnh hoạt động.

### 18.3. Điểm cần tránh khi chữa lỗi

- **Không xóa `csdr`** để làm sạch backup job nếu không theo quy trình nhà cung cấp.
- **Không sửa/xóa finalizers tùy tiện** ở `ApplicationBackup`, `ApplicationRestore` hoặc PVC.
- Khi muốn dọn backup data, tài liệu CLI ACK dùng **`DeleteRequest` CR**, không chỉ `kubectl delete` bản ghi; tránh bỏ lại dữ liệu hoặc xóa nhầm snapshot.
- **Không chạy restore vào namespace production có tài nguyên trùng tên** rồi giả định sẽ ghi đè đúng version.
- **Không detach disk đang được Pod production dùng** để giúp cluster khác mount.
- **Không giải quyết lỗi KMS bằng cách cấp AdministratorAccess** rộng toàn tài khoản.
- **Không đổi StorageClass/PV reclaim policy** mà chưa kiểm tra khả năng mất dữ liệu.
- **Không coi warning là không quan trọng** chỉ vì trạng thái job là Completed.

## 19. Runbook DR theo thứ tự phụ thuộc

### 19.1. Phục hồi theo tầng

~~~mermaid
flowchart TD
    INCIDENT["Khai báo sự cố / đóng băng thay đổi"] --> POINT["Chọn thời điểm phục hồi RPO"]
    POINT --> INFRA["Dựng VPC / ACK / node pools / CNI / CSI"]
    INFRA --> IAM["RAM, KMS, Registry, Secrets"]
    IAM --> DATA["RDS PITR + OSS restore + PV snapshots"]
    DATA --> APP["Restore manifests / controllers / PVC"]
    APP --> VALID["Kiểm thử readiness, dữ liệu, Security, SLO"]
    VALID --> DEC{"Recovery accepted?"}
    DEC -->|"Chưa"| FIX["Điều tra / chọn mốc khác / rollback"]
    DEC -->|"Đạt"| TRAFFIC["DNS / ALB / SLB traffic cutover"]
    TRAFFIC --> MON["Giám sát + audit + postmortem"]
    FIX --> POINT
~~~

Thứ tự có thể thay đổi theo workload; ví dụ một số manifest/PVC phải tồn tại trước khi Cloud Backup ghi dữ liệu, hoặc RDS được phục hồi song song với tạo cluster. Mục tiêu là **không đưa người dùng vào hệ thống chưa có dữ liệu đúng**.

### 19.2. Checklist ứng cứu

1. Xác nhận loại sự cố: xóa nhầm manifest, lỗi storage, lỗi region, lỗi IAM/KMS hay sai nghiệp vụ.
2. Đóng băng deploy và thay đổi backup policy nếu đang có sự cố nghiêm trọng.
3. Ghi snapshot hiện tại hoặc evidence **trước** mọi thao tác có thể làm mất dữ liệu còn tốt.
4. Xác nhận mục tiêu RPO/RTO và chọn backup records **đã được kiểm tra warnings/errors**.
5. Chỉ định target cluster/namespace mới nếu cần tránh overwrite.
6. Xác nhận phụ thuộc storage, RDS, OSS, secret và KMS key còn có thể sử dụng.
7. Khôi phục và kiểm chứng checksum/database reconciliation/app behavior.
8. Thử positive/negative network/security tests.
9. Chuyển traffic có kiểm soát, giám sát 5xx/p95/p99 và queue lag.
10. Theo dõi đồng bộ dữ liệu và thực hiện postmortem, cập nhật lịch backup/test.

### 19.3. Ma trận chấp nhận phục hồi

| Điều kiện | Tiêu chí chấp nhận |
| --- | --- |
| Resource manifests | Đúng version image, replicas, HPA, ConfigMap và quyền |
| Storage | PVC Bound, dữ liệu đúng hash/checkpoint |
| Database | RDS đúng recovery point, schema/row count và giao dịch hợp lệ |
| OSS | Object theo key/version tồn tại, quyền đọc/ghi đúng |
| Security | RAM, RBAC, KMS, Secrets, NetworkPolicy/SG đạt yêu cầu |
| Application | Readiness healthy, API tests thành công, không mất dữ liệu mới |
| SLO | p95/p99/error rate trong giới hạn sau cutover |
| RPO | Độ cũ dữ liệu thực tế không vượt mục tiêu cho service |
| RTO | Thời gian từ sự cố đến khôi phục hữu ích trong mục tiêu |
| Audit | Người phê duyệt, restore record, thời gian và bằng chứng đầy đủ |

## 20. Những hiểu nhầm thường gặp

**“Có YAML Deployment trong Git tức là đã backup ứng dụng.”** Mới bảo vệ desired manifests; chưa có PVC bytes, RDS, OSS hay secret state.

**“Sao lưu PVC YAML sẽ lưu nội dung cloud disk.”** Không. PVC/PV YAML là metadata, còn snapshot/Cloud Backup là dữ liệu thật.

**“Application Backup bảo vệ mọi PVC dù không được mount.”** Không. Mounted Volumes có phạm vi theo Pods; dùng Data Protection cho PVC không được mount khi cần.

**“Backup Center hỗ trợ NAS trong cùng region nên cross-region NAS cũng khôi phục được như cloud disk.”** Không theo workflow Backup Center cross-region hiện hành; volume migration khác region chỉ cho disk.

**“Snapshot cloud disk là application-consistent backup cho mọi loại database.”** Không mặc định; cần phối hợp checkpoint/transaction hoặc dùng managed DB backup.

**“Kubernetes `emptyDir` là persistent vì Pod có PVC khác.”** Không. `emptyDir` là storage tạm gắn vòng đời Pod.

**“Backup Completed nghĩa là toàn bộ tài nguyên được bảo vệ không lỗi.”** Không; kiểm tra warnings, errors, selection và thử restore.

**“Restore sẽ ghi đè Deployment/PVC trùng tên.”** Không theo cơ chế Backup Center được mô tả; nó tạo tài nguyên chưa tồn tại.

**“Khôi phục resource Service sẽ tự chuyển DNS/ALB traffic production.”** Không. Cutover là một workflow riêng.

**“RDS trong VPC sẽ được backup cùng Pod Spring Boot.”** Không. RDS là managed database độc lập.

**“OSS versioning luôn thay thế backup.”** Không. Versioning có thể bị hủy theo lifecycle, bị mất quyền hoặc phụ thuộc bucket; cần threat model và retention.

**“Replication luôn an toàn trước xóa nhầm.”** Không nếu policy replicate deletions và các thao tác phá hủy.

**“Backup YAML không chứa thông tin nhạy cảm.”** Không đúng nếu bao gồm Secret hoặc ConfigMap có credential.

**“Xóa CMK không ảnh hưởng snapshot đã mã hóa.”** Sai; có thể khiến dữ liệu không phục hồi được.

**“Chỉ cần backup trước giờ deploy là đủ.”** RPO giữa hai bản có thể dài và backup có thể lỗi; cần schedule, cảnh báo và restore drill.

**“Backup Center miễn phí nghĩa là lưu trữ snapshot/NAS/OSS không tốn tiền.”** Sai; OSS, ECS snapshots và Cloud Backup có billing riêng.

## 21. Checklist kiến trúc và câu hỏi ôn tập

### 21.1. Checklist bắt buộc

- [ ] Có inventory đầy đủ manifests, PVC/PV, StorageClass, RDS, OSS, Secrets, images và key dependencies.
- [ ] Đã xác định RPO/RTO riêng cho mỗi nguồn dữ liệu.
- [ ] Có GitOps/IaC versioned, Helm values/Kustomize overlays và registry images có thể pull lại.
- [ ] ACK Backup Center/migrate-controller, CSI và snapshot service tương thích với cluster.
- [ ] Bucket backup `cnfs-oss-` private, có owner và quyền RAM tối thiểu.
- [ ] Kubernetes RBAC giới hạn người tạo/xóa/restore backup jobs.
- [ ] Application Backup bao gồm namespace/resources đúng phạm vi, không backup nhầm system namespaces.
- [ ] Nếu cần PVC data, đã bật **Mounted Volumes** trong Application Backup.
- [ ] Với PVC chưa mount, đã có **Data Protection** hoặc phương án volume backup phù hợp.
- [ ] Đã phân biệt cloud disk snapshots với Cloud Backup cho NAS/OSS/CPFS/local.
- [ ] RDS có chính sách backup/PITR phù hợp, có diễn tập phục hồi riêng.
- [ ] OSS business bucket được bảo vệ bằng versioning/backup/replication đúng chính sách xóa.
- [ ] Secrets và KMS keys có quy trình restore độc lập, không bị lộ trong backup bucket.
- [ ] Snapshot của encrypted disk có thể giải mã bằng key tồn tại và được cấp quyền.
- [ ] Đã tính zone/CSI/StorageClass/volume reclaim policy trước restore.
- [ ] Cross-region DR không giả định Backup Center bảo vệ NAS/OSS volume data như disk.
- [ ] Có runbook xử lý tài nguyên trùng tên; không xóa PVC/PV production tùy tiện.
- [ ] Có kế hoạch reinstall system controllers (ACR, ALB, CSI, CNI, CRD) ở cluster đích.
- [ ] Có restore drill thường kỳ, kiểm tra dữ liệu bằng checksum hoặc truy vấn nghiệp vụ.
- [ ] Monitor last successful backup age, warnings/errors, backup capacity, DR cost và expiry.
- [ ] Có bảng phối hợp thời điểm backup của RDS, OSS và volume.
- [ ] Có phê duyệt DNS/LB traffic cutover và cách rollback.
- [ ] Có kiểm soát chi phí OSS vault, ECS snapshots, Cloud Backup, RDS, cross-region transfer.

### 21.2. Câu hỏi tự đánh giá

1. Vì sao `kubectl get pvc -o yaml` chưa đủ để sao lưu dữ liệu bền vững?
2. GitOps và ACK Application Backup phục vụ hai mục tiêu khác nhau nào?
3. Velero, ECS snapshots và Cloud Backup được Backup Center dùng cho các nhóm tài nguyên nào?
4. Phân biệt Application Backup với Data Protection.
5. Tại sao một PVC không được Pod mount có nguy cơ không được sao lưu dữ liệu khi chỉ dùng Application Backup?
6. `emptyDir` có thể sử dụng làm kho lưu file người học cần giữ dài hạn không?
7. Khi nào cần backup ứng dụng nhất quán thay vì crash-consistent disk snapshot?
8. RPO 30 phút có được bảo đảm nếu backup 30 phút/lần nhưng job thường xuyên fail không?
9. Vì sao Kubernetes Resource YAML backup có thể chứa Secrets và cần bảo vệ OSS vault?
10. Tại sao RDS PITR vẫn cần dù đã backup ACK namespace?
11. Vì sao OSS replication không luôn chống được xóa nhầm?
12. Khi khôi phục PVC/cloud disk sang zone khác, cần kiểm tra điều gì?
13. ACK Backup Center có overwrite Deployment/PVC đã tồn tại trong target cluster không?
14. Muốn restore stateful app cross-region từ NAS qua Backup Center, giới hạn nào xuất hiện?
15. Vì sao cần cài ALB Ingress controller và ACR credential helper trước restore?
16. Completed nhưng có Warnings/Error có được coi là backup đã bảo vệ đủ tài nguyên không?
17. Tại sao Secret/KMS key/RAM role cần xuất hiện trong runbook phục hồi?
18. Khi nào nên chuyển traffic từ LB sang cluster restore?
19. Phân biệt phí chức năng Backup Center và phí underlying OSS/snapshot/Cloud Backup.
20. Bạn sẽ đo và báo cáo RTO thực tế của một restore drill như thế nào?

**Gợi ý trả lời:** (1) YAML là metadata; cần snapshot/Cloud Backup cho bytes. (2) GitOps giữ desired config có version; Application Backup ghi runtime resources và optional volume. (3) Velero → Kubernetes YAML/OSS, ECS snapshot → disk, Cloud Backup → NAS/OSS/CPFS/local volumes. (4) App backup gồm objects và có thể dữ liệu mounted PVC, Data Protection bảo vệ volume data độc lập. (5) Không nằm trong danh sách Mounted Volumes. (6) Không, `emptyDir` là dữ liệu tạm. (7) Có giao dịch cần quiesce/checkpoint hoặc DB logic. (8) Không, cần kiểm tra last successful. (9) Secret chứa dữ liệu nhạy cảm ở dạng base64. (10) RDS là managed DB ngoài cluster. (11) Policy có thể replicate deletions, versioning/retention mới là các lớp bổ sung. (12) Disk topology/zone, CSI, StorageClass, ENI, key. (13) Không, mặc định chỉ tạo tài nguyên thiếu. (14) Cross-region Backup Center volume data chỉ cho cloud disk. (15) Backup YAML không tự cài mọi cloud controller/system addon. (16) Không, phải xem warnings và thử restore. (17) Có backup nhưng không giải mã/không có credentials thì ứng dụng không chạy. (18) Sau khi dữ liệu/health/SLO và bảo mật đạt acceptance. (19) Backup Center feature free, storage/snapshot/Cloud Backup tính riêng. (20) Tính từ incident/drill start đến khi API/data validated và traffic có thể phục vụ, lưu timestamps và bằng chứng.

## 22. Tài liệu chính thức Alibaba Cloud và Kubernetes

Tài liệu ACK thay đổi theo phiên bản Kubernetes, edition, CSI/CNI và region; hãy kiểm tra các điều kiện thực tế khi triển khai. Các nguồn chính thức liên quan, cập nhật trong năm 2026:

- [ACK Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/) — kiến trúc Velero/OSS, ECS snapshots, Cloud Backup; phân biệt hỗ trợ volume theo region; cập nhật 09/09/2026.
- [ACK: Back up and restore applications in a cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster) — backup vault, plan/instant backup, mounted volumes, Data Protection và restore không overwrite; cập nhật 28/08/2026.
- [ACK: Install migrate-controller and configure permissions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-migrate-controller-and-grant-permissions) — điều kiện CSI, version, cloud permissions, namespace `csdr`; cập nhật 29/09/2026.
- [ACK: FAQ about the backup center](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-the-backup-center) — Mounted Volumes vs Data Protection, job status, vault error, data consistency, snapshot/restore; cập nhật 01/09/2026.
- [ACK: Back up and restore with kubectl](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-kubectl-cli-to-backup-and-restore-data) — `BackupLocation`, `ApplicationBackup`, `BackupSchedule`, `ApplicationRestore`, `DeleteRequest`; cập nhật 10/10/2026.
- [ACK: Cross-region application migration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-across-clusters-in-different-regions) — volume-data migration chỉ hỗ trợ cloud disk, CSI và image/controller prerequisites; cập nhật 23/06/2026.
- [ACK: Same-region application migration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/migrate-applications-across-clusters-in-the-same-region) — điều kiện restore cùng region và CSI.
- [RDS MySQL: Configure point-in-time recovery policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection) — PITR, log/full backup chain và retention; cập nhật 08/06/2026.
- [OSS: Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78) — phục hồi object bị ghi đè/xóa và phí các versions; cập nhật 09/09/2026.
- [OSS: Data protection](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) — versioning, replication và các chế độ bảo vệ object.
- [Cloud Backup: Cross-region data backup](https://www.alibabacloud.com/help/en/cloud-backup/use-cases/cross-region-data-backup) — chiến lược backup riêng cho RDS, OSS, ECS/EBS và ACK; cập nhật 2026.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV, access modes, reclaim policy và binding.
- [Kubernetes: Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/) — mô hình CSI snapshots và snapshot CRDs.
- [Kubernetes: StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — persistent identities, volumeClaimTemplates và vòng đời volume.

**Kết luận:** **Sao lưu manifest và dữ liệu bền vững của ứng dụng ACK** là phối hợp nhiều lớp: GitOps/IaC cho cấu hình mong muốn, ACK Backup Center/Velero cho resource YAML, ECS snapshots hoặc Cloud Backup cho PVC/PV, RDS backup/PITR cho database và cơ chế bảo vệ riêng cho OSS objects. Một bản backup chỉ có giá trị khi có quyền và khóa để giải mã, khôi phục đúng dữ liệu tới điểm thời gian đã chọn, ứng dụng Spring Boot hoạt động lành mạnh và đội vận hành đã thực hiện restore drill đo RPO/RTO thực tế trên Alibaba Cloud.
