# Lựa chọn Operator hoặc dịch vụ dữ liệu được quản lý khi yêu cầu vượt StatefulSet

## 1. Bối cảnh: StatefulSet giải quyết điều gì và chưa giải quyết điều gì?

Một đội phát triển muốn chạy cơ sở dữ liệu phục vụ ứng dụng trên Kubernetes. Họ tạo StatefulSet có ba replica, mỗi replica được cấp một PersistentVolumeClaim (PVC) và có tên DNS ổn định. Khi một Pod bị xóa, Kubernetes tạo Pod mới với cùng ordinal và gắn lại PVC phù hợp. Điều này hữu ích nhưng **chưa chứng minh** dữ liệu được sao chép giữa các replica, có bầu chọn leader an toàn, có backup khôi phục được hoặc chịu được mất một vùng hạ tầng (*availability zone*).

Khi yêu cầu vận hành tăng từ “Pod có danh tính và volume ổn định” lên “dịch vụ dữ liệu luôn sẵn sàng, nâng cấp an toàn và khôi phục được sau sự cố”, có ba hướng chính:

1. **Tự vận hành ứng dụng dữ liệu trên StatefulSet:** Đội chịu trách nhiệm cài đặt và điều phối logic replication, failover, backup, upgrade, giám sát và khôi phục.
2. **Dùng Kubernetes Operator phù hợp:** Một controller chuyên biệt hiểu ứng dụng dữ liệu, quản lý các Custom Resource (CR), điều hòa trạng thái mong muốn và tự động hóa một phần quy trình vận hành.
3. **Dùng dịch vụ dữ liệu được quản lý (*managed service*):** Một nhà cung cấp vận hành phần hạ tầng và những năng lực ghi rõ trong hợp đồng dịch vụ; ứng dụng trên Kubernetes kết nối tới endpoint của dịch vụ đó.

Bài thuộc chương **StatefulSet** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: hiểu cơ chế điều phối từ Pod, Deployment và Service tới networking, lưu trữ, scheduling, RBAC, autoscaling và vận hành workload theo nguyên tắc trạng thái mong muốn.

Sau khi học, bạn có thể:

- Chỉ ra ranh giới giữa **vòng đời tài nguyên Kubernetes** và **ngữ nghĩa nhất quán dữ liệu** của một hệ quản trị cơ sở dữ liệu hoặc hệ thống hàng đợi.
- Phân tích yêu cầu thực tế bằng SLO, RPO, RTO, mức độ quan trọng của dữ liệu, chi phí, năng lực nhân sự và chính sách bảo mật.
- So sánh StatefulSet thuần, StatefulSet do Operator quản lý và managed service theo các năng lực có thể kiểm chứng.
- Giải thích cách Operator dùng CRD/controller để reconcile và vì sao có Operator không đồng nghĩa tự động có HA hoặc backup đúng chuẩn.
- Xây dựng danh sách kiểm chứng replication, leader/failover, backup/restore, upgrade, storage, monitoring và khả năng thoát khỏi lựa chọn hiện tại.
- Thực hành quan sát ordinal Pod, DNS và PVC của StatefulSet trên cluster lab, rồi phân biệt kết quả đó với bảo đảm của dịch vụ dữ liệu.

**Mục tiêu chọn giải pháp:** Chọn mô hình có thể đáp ứng **yêu cầu dữ liệu và trách nhiệm vận hành đã xác nhận**. Không mặc định Operator luôn tốt hơn StatefulSet thuần hoặc managed service luôn đáp ứng mọi ràng buộc.

## 2. StatefulSet thực sự cam kết những gì?

StatefulSet là một Kubernetes workload API dành cho tập Pod có **danh tính ổn định**. Nó sử dụng Pod template, một headless Service thường được dùng để cung cấp tên mạng dự đoán được và có thể khai báo `volumeClaimTemplates` để mỗi ordinal nhận claim riêng.

Ví dụ với StatefulSet tên `orders-db`, `replicas: 3` và headless Service `orders-db`:

| Pod ordinal | Tên Pod | Tên DNS trong namespace `data` | PVC từ template `data` |
| --- | --- | --- | --- |
| 0 | `orders-db-0` | `orders-db-0.orders-db.data.svc.cluster.local` | `data-orders-db-0` |
| 1 | `orders-db-1` | `orders-db-1.orders-db.data.svc.cluster.local` | `data-orders-db-1` |
| 2 | `orders-db-2` | `orders-db-2.orders-db.data.svc.cluster.local` | `data-orders-db-2` |

Đây là quy tắc đặt tên điển hình, không phải cam kết DNS luôn phân giải được ở mọi thời điểm. Việc công bố endpoint còn phụ thuộc Service, readiness và DNS.

### 2.1. Bốn năng lực chính của StatefulSet

| Năng lực | StatefulSet/Kubernetes thực hiện | Điều ứng dụng dữ liệu vẫn phải tự giải quyết |
| --- | --- | --- |
| **Pod identity** | Duy trì tên gắn với ordinal; Pod được tạo lại giữ tên mong đợi nhưng có **UID mới** | Node nào là leader, replica nào đủ an toàn để nhận ghi |
| **Stable storage association** | `volumeClaimTemplates` tạo PVC theo ordinal và có quy tắc retention | Replication dữ liệu, consistency, snapshot/PITR, backup ra nơi độc lập |
| **Ordered lifecycle** | Chế độ `OrderedReady` mặc định điều phối tạo/xóa Pod có thứ tự | Phụ thuộc thực tế giữa thành viên cụm, quorum và khôi phục sau split-brain |
| **Rolling update** | Điều chỉnh Pod theo Pod template và chiến lược cập nhật | Upgrade schema/binary tương thích, thứ tự leader/follower, kiểm tra integrity và rollback dữ liệu |

Với `podManagementPolicy: OrderedReady` mặc định, StatefulSet tạo Pod theo thứ tự ordinal tăng và chờ các điều kiện sẵn sàng liên quan; khi giảm replica, xử lý theo thứ tự ngược. Chính sách `Parallel` cho phép thực hiện nhiều hoạt động Pod management đồng thời trong phạm vi hỗ trợ, **không** thay đổi ngữ nghĩa dữ liệu của ứng dụng.

Với `updateStrategy: RollingUpdate`, controller cập nhật theo quy tắc của StatefulSet. `partition` có thể giới hạn những ordinal được cập nhật. Các cơ chế này **không thay thế** trình tự nâng cấp ở cấp cơ sở dữ liệu, nhất là khi có thay đổi schema hoặc giao thức replication.

### 2.2. Những việc StatefulSet không tự cung cấp

Một StatefulSet có ba Pod **không đồng nghĩa**:

- Có ba bản sao dữ liệu giống nhau. Mỗi PVC có thể chứa một tập dữ liệu độc lập.
- Có quorum an toàn hoặc thuật toán đồng thuận chống hai leader cùng ghi.
- Tự failover khi primary bị lỗi; Service selector mặc định không biết replica nào là primary.
- Có backup tách khỏi cluster, có point-in-time recovery (PITR) hoặc kiểm tra restore.
- Tự xử lý nâng cấp database engine, thay đổi schema, reindex và compatibility.
- Có cơ chế scale dữ liệu theo shard/partition chỉ bằng `kubectl scale`.
- Có SLA hay SLO đã được chứng minh qua kiểm thử sự cố.

**Điều cần tách bạch:** Kubernetes muốn số Pod và PVC phù hợp trạng thái đã khai báo; database lại cần bất biến về **tính đúng đắn của dữ liệu**. Nếu một Pod không còn tồn tại, việc controller tạo lại Pod không thể tự xác nhận giao dịch nào đã được commit hoặc replica nào đủ mới để lên primary.

## 3. Những dấu hiệu cho thấy yêu cầu đã vượt StatefulSet thuần

Có thể phân loại các yêu cầu thành **năng lực nền tảng Kubernetes** và **năng lực chuyên biệt của dịch vụ dữ liệu**.

| Yêu cầu | StatefulSet thuần | Nhu cầu bổ sung để chạy production |
| --- | --- | --- |
| Mỗi thành viên có tên và volume riêng | Hỗ trợ trực tiếp | CSI, StorageClass và volume topology phù hợp |
| Đảm bảo dữ liệu có ít nhất hai bản sao logic | Không triển khai replication | Database replication/consensus với giám sát lag |
| Tự động chọn primary mới | Không hiểu primary/secondary | Failover controller, fencing/quorum theo engine |
| Sao lưu định kỳ và PITR | Không cung cấp quy trình nhất quán dữ liệu | Backup agent/API, log archive, object storage, restore test |
| Tự động kiểm tra/khôi phục replication | Không hiểu replication protocol | Operator hoặc automation theo engine |
| Nâng cấp không hỏng compatibility | Chỉ thay Pod image/template | Trình tự version/schema, health gate và rollback đã diễn tập |
| Mở rộng dữ liệu | Tăng số Pod có thể xảy ra | Replication join, rebalancing/sharding, capacity và dữ liệu phù hợp |
| Khôi phục sau mất cả cluster/region | Không tự giải quyết | Backup ngoài cluster, DR topology, credentials và runbook |
| Tuân thủ và kiểm toán | Cung cấp nền tảng RBAC/admission | Encryption, KMS, audit trail, residency, retention và quy trình khôi phục |
| SLO độ trễ/khả dụng dữ liệu | Không bảo đảm | Thiết kế dịch vụ, đo đạc, năng lực on-call và diễn tập sự cố |

Đặc biệt, **availability của Pod** không phải **availability của database**. Một Pod có thể `Ready=True` trong khi replication lag tăng hoặc kết nối client tới primary bị từ chối. Readiness probe phải phản ánh vai trò thích hợp của replica và đường đi thực tế của client, chứ không chỉ kiểm tra tiến trình còn sống.

### 3.1. Chỉ số RPO, RTO và SLO cần được định nghĩa trước

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa chấp nhận được tính theo thời gian. Ví dụ RPO 5 phút nghĩa là quy trình khôi phục phải có khả năng đưa dữ liệu về một điểm không quá 5 phút trước sự cố trong phạm vi giả định. Backup mỗi 24 giờ thường **không đủ** nếu không có log archive hoặc cơ chế khác.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để dịch vụ phục hồi sau sự cố. Cần tính cả phát hiện lỗi, quyết định failover, phục hồi database, cập nhật endpoint, ứng dụng kết nối lại và xác minh tính nhất quán.
- **SLO (Service Level Objective):** mục tiêu có thể đo được về khả dụng, độ trễ, lỗi và độ bền dữ liệu trong một khoảng thời gian. Ví dụ SLO availability 99,9% không chỉ là Pod uptime 99,9%.

RPO/RTO/SLO là **mục tiêu**, không phải tính năng tự xuất hiện khi đặt `replicas: 3`. Phải chứng minh bằng thiết kế, kiểm thử failover/restore và dữ liệu đo.

### 3.2. HA, replication và backup là ba việc khác nhau

| Khái niệm | Giải quyết điều gì? | Không thay thế cho điều gì? |
| --- | --- | --- |
| **Replication** | Sao chép dữ liệu giữa thành viên; tùy chế độ đồng bộ/bất đồng bộ có nguy cơ lag | Không chống được việc lệnh xóa nhầm hoặc dữ liệu lỗi được sao chép sang replica |
| **High availability (HA)** | Chuyển dịch vụ sang thành viên khỏe để giảm gián đoạn | Không bảo đảm phục hồi dữ liệu lịch sử đã bị xóa hoặc mã hóa nhầm |
| **Backup/restore** | Tạo điểm phục hồi độc lập để khôi phục sau mất hoặc lỗi dữ liệu | Không tự bảo đảm failover nhanh hoặc RTO thấp |
| **Disaster recovery (DR)** | Khôi phục khi hỏng cluster, zone, region hoặc hệ thống phụ trợ | Cần chứng minh độ độc lập của dữ liệu, hạ tầng và đường truy cập |

Một thiết kế có replication giữa các Pod nhưng tất cả volume cùng vùng hạ tầng vẫn có thể mất toàn bộ khi vùng đó gặp sự cố. Snapshot cùng storage backend cũng chưa chắc độc lập trước lỗi provider, xóa tài khoản hoặc thao tác nhầm có quyền cao.

## 4. Operator thay đổi cách vận hành ra sao?

**Kubernetes Operator** là một controller đóng gói kiến thức vận hành chuyên biệt thành logic reconcile. Thông thường, Operator đi kèm **CustomResourceDefinition (CRD)** để người dùng khai báo mong muốn ở mức dịch vụ dữ liệu, thay vì chỉ tạo StatefulSet, Secret và Service thủ công.

Ví dụ, với một Operator PostgreSQL *giả định*, người dùng muốn mô tả:

```yaml
apiVersion: databases.example.invalid/v1alpha1
kind: DatabaseCluster
metadata:
  name: orders-primary
  namespace: data
spec:
  replicas: 3
  storage:
    size: 20Gi
  backup:
    enabled: true
    destination: object-storage
```

> Đây là **mẫu ý tưởng, không phải CRD thực tế**. Không chạy `kubectl apply` đoạn này. Tên field, backup, replication và định nghĩa failure policy phụ thuộc Operator cụ thể và phiên bản CRD. Hãy đọc schema và tài liệu phiên bản của Operator được chọn trước khi tạo Custom Resource thật.

### 4.1. Vòng reconcile của Operator

```mermaid
flowchart TD
    Team["Đội vận hành: Custom Resource mong muốn"] --> API["Kubernetes API / CRD"]
    API --> Reconcile["Operator controller: reconcile"]
    Reconcile --> Workload["StatefulSet / Pod / PVC / Service / Config"]
    Reconcile --> Logic["Replication, membership, failover, backup jobs"]
    Workload --> Obs["Trạng thái Pod, volume, metrics"]
    Logic --> Obs
    Obs --> Reconcile
    Reconcile --> Status["CR status.conditions, observedGeneration, events"]
    Status --> Team
```

Một Operator trưởng thành có thể:

1. Tạo và quản lý StatefulSet, Service, Secret/ConfigMap và PVC theo Custom Resource.
2. Theo dõi health theo ngữ nghĩa của database, ví dụ trạng thái primary, replication lag và quorum.
3. Điều phối tạo replica mới, tái gia nhập cụm, đổi primary hoặc thực hiện fencing nếu engine hỗ trợ.
4. Chạy/lập lịch backup, khôi phục từ snapshot/WAL/binlog và quản lý cấu hình retention nếu thiết kế của nó hỗ trợ.
5. Thực hiện upgrade theo phiên bản được hỗ trợ, giám sát rolling update và điều kiện an toàn.
6. Công bố status/conditions/events để dễ quan sát controller đã reconcile đến đâu.

**Từ “có thể” là quan trọng:** Không có tiêu chuẩn bảo đảm mọi Operator đều cung cấp các tính năng trên. Đọc tài liệu tính năng, release notes, ma trận compatibility, lịch sử lỗi và thử nghiệm thực tế. Operator cũng có thể bị lỗi, ngừng reconcile, hoặc cấu hình sai gây ảnh hưởng trên nhiều cluster.

### 4.2. Nguyên tắc trạng thái mong muốn được mở rộng đến mức dịch vụ

StatefulSet chỉ biết “muốn ba Pod đúng template”. Custom Resource có thể diễn đạt “muốn một cụm database ba thành viên, có primary hoạt động, backup mỗi giờ và storage 20 GiB mỗi thành viên” nếu Operator hỗ trợ.

Ví dụ logic khái quát của controller:

```text
Watch DatabaseCluster và các tài nguyên liên quan.
Mỗi lần reconcile:
  Đọc Custom Resource và trạng thái thực tế mới nhất.
  Xác minh cấu hình/phiên bản và điều kiện an toàn.
  Đảm bảo các tài nguyên cần thiết tồn tại.
  Điều chỉnh thành viên theo quy tắc replication/quorum của engine.
  Thực hiện các tác vụ an toàn (backup, upgrade, failover) khi đủ điều kiện.
  Cập nhật status.conditions và observedGeneration.
  Retry/backoff có giới hạn nếu gặp xung đột hoặc dependency lỗi.
```

Reconcile cần **idempotent** và xử lý race condition. Nếu một Operator chỉ sửa StatefulSet replicas mà không hiểu primary/replica, không nên gán cho nó bảo đảm tính nhất quán dữ liệu.

### 4.3. Operator tự nó cũng là một workload cần vận hành

Khi đưa Operator vào cluster, bạn thêm một dependency vận hành mới:

- **CRD và lifecycle:** cài đặt/nâng cấp CRD, controller, webhook và API conversion theo phiên bản; một số nâng cấp CRD cần quy trình riêng.
- **RBAC:** Operator có thể yêu cầu quyền tạo/sửa Pod, PVC, Secret và có quyền rộng theo namespace hoặc cluster. Phải kiểm tra ServiceAccount, Role/ClusterRole và permission có thể bị lạm dụng.
- **Bảo mật:** kiểm soát image, phiên bản, chữ ký/chất lượng chuỗi cung ứng, thông tin xác thực sao lưu, secret rotation và NetworkPolicy.
- **Observability:** theo dõi chính controller, reconcile errors/retries, queue depth, status conditions, logs và độ trễ xử lý.
- **HA của Operator:** nếu Operator ngừng chạy, Pod database hiện tại có thể vẫn phục vụ nhưng các hoạt động tự phục hồi, upgrade hoặc backup do Operator điều phối có thể ngừng. Cần xác minh hành vi cụ thể.
- **Khả năng thoát:** hiểu Operator sở hữu những resource nào, backup có thể restore khi không còn Operator không, và đường nâng cấp hoặc thay Operator có khả thi không.

**Không sửa StatefulSet do Operator quản lý trực tiếp** nếu chưa nắm cơ chế: Operator có thể reconcile để ghi đè thay đổi, hoặc các invariant quản lý dữ liệu bị phá vỡ. Thay đổi thường phải đi qua Custom Resource và runbook của Operator.

## 5. Managed service: chuyển bớt trách nhiệm, nhưng không chuyển hết rủi ro

Dịch vụ dữ liệu được quản lý thường cung cấp endpoint để ứng dụng truy cập, trong khi nhà cung cấp vận hành một phần hạ tầng và vòng đời database: cấp phát instance, bản vá, backup, replica/failover và giám sát hạ tầng **theo cấu hình, gói dịch vụ và hợp đồng cụ thể**.

Ví dụ kiến trúc:

```mermaid
flowchart LR
    subgraph K8S["Kubernetes: workloads của ứng dụng"]
      A["Deployment API"]
      B["Pod worker"]
      C["ServiceAccount + Secret reference"]
    end
    subgraph NET["Kết nối được kiểm soát"]
      P["Private endpoint / network policy / TLS"]
    end
    subgraph M["Managed data service"]
      E["Endpoint database"]
      R["Replication / backup / failover theo gói"]
    end
    A --> P
    B --> P
    C -. "Credential identity" .-> A
    P --> E
    E --> R
```

### 5.1. Nhà cung cấp có thể nhận những phần việc nào?

| Công việc | Managed service có thể đảm nhận | Khách hàng vẫn phải chịu trách nhiệm |
| --- | --- | --- |
| Provision hạ tầng database | Tạo instance, storage, networking cơ bản | Chọn kích thước, khu vực, cấu hình phù hợp và chi phí |
| Bản vá/nâng cấp | Cung cấp cửa sổ bảo trì, tự động hóa hoặc tùy chọn upgrade | Kiểm tra tương thích app/schema, chọn thời điểm, thử restore/rollback |
| Replication/failover | HA trong phạm vi gói cấu hình và topology đã chọn | Chọn chế độ HA, kiểm tra behavior endpoint/client và thời gian chuyển đổi |
| Backup/PITR | Lịch lưu, retention, snapshot và PITR nếu gói hỗ trợ | Chọn RPO, bảo vệ backup, thử restore độc lập và tuân thủ retention |
| Mã hóa và access control | KMS/TLS, IAM, firewall, private link tùy nền tảng | Cấp quyền tối thiểu, xoay credential, quyền DB, phân đoạn mạng |
| Giám sát | Metrics, cảnh báo nền tảng và logs tùy dịch vụ | SLO ứng dụng, truy vấn chậm, connection pooling, on-call và incident coordination |
| DR đa vùng | Cross-region replication/failover trong các gói đủ tính năng | Thiết lập mục tiêu DR, diễn tập và kiểm chứng khả năng ứng dụng hoạt động ở vùng dự phòng |
| Tuân thủ | Có thể có chứng nhận/năng lực theo sản phẩm | Đánh giá phạm vi hợp đồng, phân loại dữ liệu, vị trí lưu trữ và quy trình nội bộ |

**Mô hình trách nhiệm chia sẻ:** Nhà cung cấp quản lý các phần đã cam kết; bạn vẫn quản lý **chất lượng dữ liệu, schema, câu truy vấn, quyền sử dụng, bảo mật ứng dụng, cấu hình, giới hạn tải và khôi phục ở cấp nghiệp vụ**. Không mặc định “managed” nghĩa là zero-ops.

### 5.2. Đổi lại sự thuận tiện là các ràng buộc nào?

- **Chi phí:** giá instance, storage, IOPS, backup retention, egress/cross-zone traffic, HA và hỗ trợ; có thể cao hơn VM thô nhưng giảm chi phí trực on-call.
- **Phiên bản/tính năng:** có thể bị giới hạn plugin, extension, phiên bản database, quyền superuser hoặc cấu hình kernel.
- **Kết nối:** ứng dụng trong Kubernetes cần private endpoint/VPN/VPC peering, DNS, TLS, firewall/NetworkPolicy, secret rotation và giới hạn connection.
- **Data residency và compliance:** cần xác minh vị trí lưu dữ liệu, backup, log và cách nhà cung cấp xử lý dữ liệu.
- **Khả năng di chuyển:** export/import, logical backup, migration tool, schema portability và nguy cơ dùng tính năng độc quyền.
- **Sự cố diện rộng:** một số mô hình HA chỉ bảo vệ lỗi instance/zone; mất toàn bộ region hoặc tài khoản cloud có thể cần DR riêng.

Một dịch vụ managed **không nhất thiết** tốt hơn về độ trễ nếu ứng dụng Kubernetes chạy ở vùng khác hoặc đi qua mạng công cộng. Cần đo latency, throughput, egress và chế độ TLS thực tế.

## 6. So sánh ba hướng vận hành theo trách nhiệm

| Tiêu chí | StatefulSet thuần + automation tự xây | Operator chuyên biệt | Managed service |
| --- | --- | --- | --- |
| Mức độ tự động hóa dữ liệu | Do đội tự viết/chạy | Theo tính năng Operator/engine | Theo tính năng và SLA của provider |
| Pod/PVC/network Kubernetes | Đội quản lý | Operator thường quản lý | Chủ yếu không phải quản lý Pod DB trên cluster |
| Replication/leader/quorum | Đội cấu hình và giám sát | Operator có thể điều phối | Provider cung cấp theo cấu hình HA |
| Backup/PITR/restore | Đội thiết kế toàn bộ | Có thể có CR/Job/backup integration | Có thể có chính sách backup/PITR tích hợp |
| Nâng cấp engine/schema | Runbook tự quản | Operator có thể hỗ trợ một phần | Provider hỗ trợ theo maintenance policy; ứng dụng vẫn kiểm thử |
| Khả năng tùy biến thấp tầng | Cao, đổi lại độ phức tạp lớn | Phụ thuộc Operator và engine | Thường bị giới hạn hơn |
| Quyền truy cập hạ tầng | Cần quyền node/storage/cluster phù hợp | Cần quyền Operator/CRD/Secrets | Dùng IAM/DB account/provider API |
| Gánh nặng on-call | Cao | Trung bình đến cao, tùy chất lượng Operator | Thường giảm phần hạ tầng, vẫn cần app/data on-call |
| Phụ thuộc nhà cung cấp | Vào CSI/cloud và công cụ tự xây | Vào Operator và CRD cụ thể | Vào provider, API, feature và data format |
| Khả năng đáp ứng SLO | Phụ thuộc đội thiết kế/kiểm chứng | Phụ thuộc Operator, engine và đội quản trị | Phụ thuộc gói HA/DR và tích hợp phía khách hàng |

**Không quy đổi bảng thành thứ hạng tuyệt đối.** Managed PostgreSQL có thể hợp lý cho dịch vụ giao dịch phổ biến, nhưng không đáp ứng extension bắt buộc; Operator được kiểm chứng có thể hợp lý khi cần kiểm soát engine đặc biệt hoặc hybrid/on-prem; StatefulSet thuần phù hợp bài lab, dữ liệu có thể tái tạo hoặc đội có hệ thống tự động hóa chuyên biệt đủ trưởng thành.

### 6.1. Tổng chi phí sở hữu (TCO) chứ không chỉ giá VM

Một phép so sánh nên tính ít nhất:

```text
TCO/tháng =
  compute + storage + network/egress + backup/DR
  + license/support + monitoring/security
  + giờ trực vận hành/khắc phục sự cố
  + chi phí nâng cấp/migration
  + tổn thất rủi ro ước tính theo xác suất và mức ảnh hưởng
```

Đây là **mô hình đánh giá**, không phải công thức chính thức của Kubernetes. Chi phí nhân sự và rủi ro khó đo chính xác; cần ghi giả định và khoảng độ nhạy thay vì đưa ra một con số chắc chắn giả.

Đừng so giá một managed database multi-zone, có backup và support với một StatefulSet một Pod, một disk nhưng không backup. Đó là hai mức dịch vụ khác nhau.

## 7. Khung ra quyết định cho từng workload dữ liệu

Đầu tiên đặt câu hỏi theo trật tự sau.

### 7.1. Tính chất dữ liệu và nhu cầu nghiệp vụ

1. Dữ liệu **có thể tái tạo** từ nguồn khác hay là nguồn sự thật không thể mất?
2. Độ lớn hiện tại, tốc độ tăng, kiểu truy cập, yêu cầu throughput/latency và connection count?
3. RPO, RTO, SLO, retention, quy định pháp lý và residency được phê duyệt?
4. Có cần engine/extension/version cụ thể hoặc cấu hình đặc biệt không?
5. Hệ thống chấp nhận một thời gian read-only khi failover không, hay đòi hỏi ghi liên tục?
6. Có yêu cầu chạy on-prem, air-gapped, hybrid hoặc nhiều cloud không?

### 7.2. Năng lực vận hành của đội

1. Đội có hiểu replication, consensus, backup và khôi phục của engine đó không?
2. Có lịch on-call, người thay thế và khả năng điều tra dữ liệu bị lệch/quorum không?
3. Đã thử restore vào **môi trường độc lập** và đo RPO/RTO hay chưa?
4. Có automation kiểm tra khả năng khôi phục, cảnh báo replication lag, disk fullness và backup failures không?
5. Ai chịu trách nhiệm upgrade version, phát hiện CVE, rotate credential, thay certificate và thay node/zone hỏng?
6. Có đủ cluster capacity, StorageClass/CSI, topology và network để đạt SLO không?

### 7.3. Ma trận gợi ý (cần xác minh, không phải luật cứng)

| Bối cảnh | Lựa chọn nên đánh giá đầu tiên | Lý do và điều kiện |
| --- | --- | --- |
| Bài lab hoặc dữ liệu cache có thể tái tạo | StatefulSet thuần | Nhu cầu ổn định tên/PVC; chấp nhận downtime/mất dữ liệu trong phạm vi lab |
| Database production có sẵn managed phù hợp, ít nhân sự DBA | Managed service | Giảm gánh nặng hạ tầng, nhưng phải xác nhận HA, backup/PITR, quota, residency |
| Dữ liệu quan trọng, yêu cầu chạy on-prem hoặc air-gapped | Operator trưởng thành hoặc nền tảng DB tự quản | Cần tự nắm hạ tầng và DR; kiểm chứng Operator, CSI, backup offsite, on-call |
| Engine đặc thù với Operator trưởng thành, cần tự chủ cấu hình | Operator | Tận dụng reconcile/failover/upgrade, nhưng cần kiểm thử và quy trình upgrade controller |
| Engine không có Operator đáng tin cậy và managed không hỗ trợ tính năng bắt buộc | StatefulSet + hệ tự động hóa chuyên biệt, hoặc cân nhắc thay công nghệ | Chỉ chọn tự quản nếu đội đủ năng lực để sở hữu toàn bộ vòng đời |
| Dữ liệu đòi RPO gần 0, RTO rất thấp và multi-region | Đánh giá kiến trúc DB/managed chuyên biệt trước | Chỉ StatefulSet hay một Operator không tự bảo đảm yêu cầu; cần replication/consensus và diễn tập DR |

### 7.4. Ví dụ quyết định có điều kiện

**Trường hợp A — PostgreSQL cho ứng dụng giao dịch:** Dữ liệu là nguồn sự thật, SLO cao, backup PITR bắt buộc, đội có ít chuyên gia DBA. Nếu một managed PostgreSQL trong region cho phép đáp ứng version, extension, data residency và chi phí, ưu tiên đưa nó vào đánh giá kỹ thuật. Nếu managed không hỗ trợ extension cần thiết, xem Operator PostgreSQL trưởng thành với bằng chứng failover/backup/restore và năng lực on-call.

**Trường hợp B — Hệ thống hàng đợi có yêu cầu log retention ngắn:** Cần hiểu khả năng chịu mất message, phân vùng, thứ tự xử lý và replay. Có thể dùng managed broker nếu thỏa protocol và quota; nếu chạy trên Kubernetes, Operator có năng lực điều phối topology/rebalance có thể tốt hơn tự quản StatefulSet. Không nhầm số replica Pod với số bản sao message.

**Trường hợp C — Cache dựng lại được:** Dữ liệu có thể lấy từ nguồn khác, downtime ngắn chấp nhận được. StatefulSet hoặc workload đơn giản có thể đủ cho môi trường học tập, nhưng production vẫn cần đo failure mode, client timeout, memory pressure và cách warm cache.

Các ví dụ chỉ xác định **hướng khảo sát**. Kết luận phải dựa trên SLO, chi phí, rủi ro và thử nghiệm có thể lặp lại, không chỉ dựa tên sản phẩm.

## 8. Thiết kế và kiểm thử trước khi tuyên bố một hệ thống dữ liệu “highly available”

### 8.1. Failover phải bảo vệ tính nhất quán

Một cơ sở dữ liệu có leader/primary cần tránh tình huống **hai primary cùng nhận ghi** (*split-brain*). Khi mất kết nối giữa các node, controller phải biết khi nào được quyền promote replica và làm sao cô lập primary cũ nếu nó còn có thể nhận lưu lượng.

Các cơ chế như quorum, fencing, lease và đồng thuận phụ thuộc engine/Operator. Đừng thiết kế failover bằng quy tắc “Pod primary không Ready thì lập tức gọi Pod tiếp theo là primary” nếu không có bảo đảm dữ liệu.

Kiểm chứng cần bao gồm:

- Primary đang nhận ghi bị dừng đột ngột.
- Replica đang lag hoặc mất kết nối mạng.
- Một node/zone không truy cập được nhưng volume và process cũ có thể chưa bị dừng hoàn toàn.
- Primary cũ quay lại sau khi có primary mới.
- Client connection pool và DNS/service endpoint chuyển sang thành viên được phép ghi.

### 8.2. Backup khôi phục được mới có giá trị

Một quy trình backup phù hợp phải trả lời:

1. Backup có đảm bảo **nhất quán ứng dụng** không hay chỉ snapshot block-level?
2. Có backup ngoài cluster/tài khoản/region theo rủi ro cần phòng không?
3. Có PITR không, WAL/binlog được lưu liên tục và retention bao lâu?
4. Backup có được mã hóa, kiểm soát quyền, chống xóa nhầm và kiểm tra integrity?
5. Restore từ **bản sao độc lập** mất bao lâu, cần credentials và hạ tầng nào?
6. Có kiểm tra dữ liệu/transaction sau restore thay vì chỉ xác nhận Pod `Running` không?

**Ví dụ:** Yêu cầu RPO 15 phút nhưng chỉ chạy snapshot mỗi 6 giờ là không phù hợp nếu không có cơ chế lưu thay đổi liên tục khác. Dù có snapshot mỗi 15 phút, vẫn phải chứng minh snapshot có thể restore và thời gian hoàn tất không vượt RTO.

### 8.3. Storage, scheduling và topology

Khi triển khai StatefulSet trên Kubernetes, cần kiểm tra:

- StorageClass và CSI driver có hỗ trợ dynamic provisioning, snapshot/resize và topology mong muốn không.
- `ReadWriteOnce` giới hạn mount theo **node**, không phải mặc định chỉ một Pod; nếu cần ràng buộc một Pod, tìm hiểu `ReadWriteOncePod` và hỗ trợ CSI phù hợp.
- Local PV hoặc disk gắn zone có thể khiến Pod không thể schedule trên node/zone khác dù controller đã tạo replacement.
- `WaitForFirstConsumer` giúp gắn quyết định cấp volume với lịch scheduling trong những StorageClass hỗ trợ.
- Pod anti-affinity hoặc topology spread giúp phân bố replicas, nhưng không tự tạo thêm node/zone hoặc bảo đảm placement nếu capacity thiếu.
- PodDisruptionBudget ảnh hưởng voluntary evictions theo cơ chế Eviction API; không chống lại node failure, mất vùng hoặc mọi hình thức xóa Pod.
- Replication ở lớp block storage và replication của DB phục vụ mục đích khác nhau; phải hiểu giới hạn consistency của từng lớp.

### 8.4. Tình huống kiểm thử trước production

| Kịch bản | Cần đo | Dấu hiệu không đạt |
| --- | --- | --- |
| Pod primary bị kill, controller còn hoạt động | Thời gian mất khả năng ghi, consistency, endpoint chuyển đổi | Hai primary hoặc mất giao dịch vượt RPO |
| Node chứa replica bị drain có kế hoạch | Khả năng duy trì quorum, PVC reattach, thời gian phục hồi | Mất quorum hoặc data volume không mount lại |
| Một AZ mất kết nối | Độ phân bố replica và khả năng xử lý primary cũ | Tất cả replica/PVC cùng nằm trên AZ hỏng |
| Backup restore tại cluster mới | RPO thực, RTO thực, integrity, runbook | Restore không chạy độc lập hoặc dữ liệu không hợp lệ |
| Nâng cấp engine/Operator | Version compatibility, backup trước nâng cấp, thời gian gián đoạn | Controller hoặc DB bị kẹt, không có đường rollback |
| Disk đầy và network partition | Alert, stop-write behavior, recovery | Dữ liệu hỏng hoặc đồng thuận bị phá vỡ |
| Operator controller ngừng chạy | Database có tiếp tục phục vụ không, tác vụ nào mất tự động hóa | Không có cảnh báo hoặc lỗi backup âm thầm |

**Kết quả kiểm thử cần gắn timestamp, environment, phiên bản engine/Operator/CSI và tiêu chí pass/fail**. Một lần failover thành công trong lab một node không chứng minh hệ thống chịu được mất AZ.

## 9. Lab: chứng minh danh tính và PVC ổn định của StatefulSet

Bài lab này chỉ kiểm chứng **khả năng Kubernetes giữ ordinal Pod và PVC gắn với ordinal**. Nó **không tạo cơ sở dữ liệu, không có replication hay backup**. Chỉ dùng cluster dev/lab được cho phép, không thực hiện trên namespace có dữ liệu quan trọng.

### 9.1. Tiền điều kiện và kiểm tra môi trường

Bạn cần:

- `kubectl` truy cập Kubernetes cluster lab, quyền tạo Namespace, Service, StatefulSet và PVC.
- Container image `busybox:1.36` có thể pull.
- Một StorageClass mặc định hoặc một StorageClass cụ thể có thể dynamic-provision PVC 1Gi; CSI và volume topology hoạt động.
- Tài nguyên cho hai Pod nhỏ.

Ví dụ giả định context `kind-lab-k8s`. Nếu cluster học tập của bạn dùng tên khác, thay **tất cả** các lệnh có context đó.

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get storageclass
```

Trong output StorageClass, xác nhận class mặc định (thường được đánh dấu `(default)`), provisioner khả dụng và nguồn lưu trữ được phép dùng. Nếu **không có StorageClass mặc định**, cần chủ động chỉ định `storageClassName` của một StorageClass hợp lệ trong `volumeClaimTemplates` hoặc chuẩn bị PV theo quy trình cluster; **không chạy mù quáng** manifest và chờ PVC Pending vô thời hạn.

Tạo namespace chỉ dành cho bài lab:

```bash
kubectl --context=kind-lab-k8s create namespace stateful-decision-lab
```

Nếu namespace đã tồn tại, xác minh người sở hữu và dữ liệu bên trong trước khi dùng lại.

### 9.2. Manifest Headless Service và StatefulSet

Lưu tệp `stateful-identity-lab.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: identity-demo
  namespace: stateful-decision-lab
spec:
  clusterIP: None
  selector:
    app: identity-demo
  ports:
    - name: peer
      port: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: identity-demo
  namespace: stateful-decision-lab
spec:
  serviceName: identity-demo
  replicas: 2
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: identity-demo
  template:
    metadata:
      labels:
        app: identity-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: node
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /data/first-identity ]; then
                hostname > /data/first-identity
              fi
              exec sleep 360000
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: "10m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
  volumeClaimTemplates:
    - metadata:
        name: data
        labels:
          app: identity-demo
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

**Lưu ý về Service:** Cổng 8080 chỉ để Service có cổng được khai báo trong ví dụ, **không có server nào lắng nghe trên cổng đó**. Bài lab dùng tên DNS/Pod identity, không kiểm thử HTTP, không triển khai database.

**Giải thích manifest:**

- `clusterIP: None` tạo headless Service, thường được StatefulSet dùng để tạo network identity ổn định.
- `serviceName: identity-demo` liên kết StatefulSet với Service chịu trách nhiệm tên mạng.
- Ordinal từ 0 và 1 tạo Pod `identity-demo-0` và `identity-demo-1`.
- `volumeClaimTemplates.metadata.name: data` tạo các PVC `data-identity-demo-0` và `data-identity-demo-1`.
- Mỗi Pod ghi hostname vào file `/data/first-identity` **chỉ khi file chưa tồn tại** rồi ngủ lâu. Khi Pod bị thay thế, file cũ còn nếu PVC được giữ và mount lại thành công.
- `OrderedReady` điều phối thứ tự tạo Pod theo điều kiện sẵn sàng, nhưng không kiểm tra bất kỳ quorum/replication nào.

Khi namespace đã tồn tại và StorageClass đáp ứng điều kiện:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f stateful-identity-lab.yaml
kubectl --context=kind-lab-k8s apply -f stateful-identity-lab.yaml
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  rollout status statefulset/identity-demo --timeout=180s
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get statefulset,pods,pvc -o wide
```

Với một số provisioner, PVC và Pod có thể cần thêm thời gian; kiểm tra `kubectl describe pvc` và Events nếu rollout timeout. `--dry-run=server` kiểm tra API/admission, không bảo đảm backend storage có đủ dung lượng hay volume attach thành công.

### 9.3. Kiểm tra ordinal, DNS và PVC

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pods -l app=identity-demo -o wide
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pvc -l app=identity-demo
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- hostname
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/first-identity
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- nslookup identity-demo-1.identity-demo.stateful-decision-lab.svc.cluster.local
```

Kỳ vọng:

- Hai Pod có tên ổn định `identity-demo-0` và `identity-demo-1`.
- Hai PVC khác nhau ở trạng thái `Bound` khi storage hoạt động.
- File `first-identity` trong Pod 0 chứa tên Pod được ghi trong lần tạo đầu.
- DNS có thể phân giải tên Pod 1 qua headless Service khi endpoint được xuất bản.

Nếu DNS chưa phân giải, kiểm tra `Service.spec.selector`, trạng thái Ready của Pod, EndpointSlice và CoreDNS. Đừng quy mọi lỗi DNS cho StatefulSet khi kube-system hoặc networking chưa sẵn sàng.

### 9.4. Thay Pod nhưng giữ danh tính StatefulSet và dữ liệu trên PVC

Trước khi thử, ghi lại UID của `identity-demo-0`:

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pod identity-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/first-identity
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- sh -c 'echo pvc-proof-42 > /data/marker'
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/marker
```

Giá trị `pvc-proof-42` được ghi **riêng vào PVC** khi Pod đầu tiên đang chạy. Đây là dấu mốc giúp phân biệt dữ liệu được giữ với một file do entrypoint tái tạo trên Pod mới. Trong **namespace lab đã xác nhận**, xóa Pod 0 (không xóa PVC):

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  delete pod identity-demo-0
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  rollout status statefulset/identity-demo --timeout=180s
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pod identity-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/first-identity
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/marker
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pvc data-identity-demo-0
```

Bạn thường quan sát được:

- Pod mới **vẫn tên** `identity-demo-0` nhưng có **UID khác**; StatefulSet tái tạo một Pod object mới.
- PVC `data-identity-demo-0` vẫn là PVC gắn với ordinal 0; file `first-identity` và dấu mốc `pvc-proof-42` vẫn còn vì được ghi vào volume, với điều kiện PVC/PV và backend storage không bị mất.
- Điều này **không chứng minh** dữ liệu được sao chép sang `identity-demo-1`. Pod 1 có PVC riêng và file riêng.

Nếu một volume không mount lại được do zone/node affinity, Pod thay thế có thể `Pending`/`ContainerCreating`. Đó là vấn đề storage topology và scheduling cần điều tra, không nên xóa PVC để “thử lại” khi dữ liệu cần giữ.

### 9.5. Scale down không có nghĩa xóa PVC

Chỉ trong lab, nếu muốn kiểm tra retention:

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  scale statefulset/identity-demo --replicas=1
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pods,pvc
```

Thông thường, PVC của ordinal 1 vẫn còn sau khi StatefulSet giảm replica theo **chính sách giữ PVC mặc định**. Tuy nhiên Kubernetes hỗ trợ `persistentVolumeClaimRetentionPolicy` với các lựa chọn như `Retain` hoặc `Delete` tùy cấu hình StatefulSet và phiên bản cluster; phải **đọc policy thực tế** trước khi kết luận. Xóa claim có thể kích hoạt xóa PV/backend data tùy reclaim policy.

Đừng dùng `kubectl scale statefulset --replicas=3` làm bài thử của hệ database thật: StatefulSet có thể tạo thêm một Pod mới và một PVC rỗng, **không tự thêm replica vào giao thức replication**.

### 9.6. Dọn dẹp có ý thức về dữ liệu

Các thao tác chỉ đọc:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n stateful-decision-lab get statefulset,service,pvc
kubectl --context=kind-lab-k8s -n stateful-decision-lab get pvc -o wide
```

Nếu namespace hoàn toàn thuộc lab và bạn **đã xác nhận không cần giữ dữ liệu thử nghiệm**, có thể xóa:

```bash
kubectl --context=kind-lab-k8s delete namespace stateful-decision-lab
```

**Cảnh báo thao tác:** Xóa namespace sẽ xóa PVC namespaced; với PV có reclaim policy `Delete`, backend volume có thể bị xóa theo. Không chạy lệnh này trên namespace chứa dữ liệu cần giữ, không mặc định backup đã có. Nếu muốn giữ dữ liệu để học tiếp, để nguyên PVC/namespace và ghi rõ owner thay vì dọn dẹp tự động.

## 10. Checklist đánh giá một Operator hoặc managed service

Trước khi chọn sản phẩm và đưa vào production, tạo bảng bằng chứng thay vì chỉ chọn theo tính năng quảng cáo.

| Hạng mục | Câu hỏi kiểm chứng | Bằng chứng cần có |
| --- | --- | --- |
| **Compatibility** | Có hỗ trợ Kubernetes/CSI, engine, extension và phiên bản cần dùng? | Compatibility matrix và thử upgrade trên môi trường test |
| **Replication/HA** | Failover hoạt động khi primary/node/zone mất? Có bảo vệ split-brain? | Kiểm thử failover, lag, transaction consistency và log |
| **Backup/PITR** | Có restore đến thời điểm chỉ định? Backup có độc lập không? | Restore test với dữ liệu mẫu và thời gian thực tế |
| **RPO/RTO/SLO** | Đáp ứng mục tiêu ở các failure mode đã xác định? | Biên bản diễn tập và số liệu outage |
| **Scaling** | Scale compute/storage/replica có gián đoạn hoặc rebalancing không? | Load test, benchmark dưới tải và kế hoạch capacity |
| **Security** | Quyền Operator/DB, mã hóa, certificate, IAM, secret rotation? | RBAC review, policy, threat model và audit trail |
| **Observability** | Có metrics về replication lag, quorum, disk, backup, connections? | Dashboard, alert và cuộc diễn tập nhận cảnh báo |
| **Upgrade** | Nâng engine/Operator/CRD và schema có an toàn? | Upgrade rehearsal, compatibility/rollback plan |
| **DR/Exit** | Có thể khôi phục ngoài cluster/provider hoặc chuyển nền tảng? | Export/restore/migration test và thời gian thực hiện |
| **Support/TCO** | Ai trực sự cố, thời gian phản hồi và chi phí toàn phần? | SLA hỗ trợ, bảng chi phí và phân công trách nhiệm |

### 10.1. Các câu hỏi đặc biệt cho Operator

- CRD và controller có đang được duy trì, có bản vá và lịch hỗ trợ rõ ràng không?
- Phạm vi quyền ClusterRole/ServiceAccount có quá rộng với yêu cầu namespace không?
- Custom Resource `status.conditions` có diễn giải được quá trình reconcile, backup và failover không?
- Điều gì xảy ra khi controller ngừng chạy trong một giờ? Khi webhook lỗi?
- Operator điều khiển StatefulSet/Service/Secret theo cách nào, có cho phép thay đổi ngoài CR an toàn không?
- Backup/restore có được thử nghiệm **ngoài** cluster Operator đang hoạt động không?
- Có lịch nâng cấp CRD/Operator/engine và khả năng đảo ngược khi schema đã thay đổi không?

### 10.2. Các câu hỏi đặc biệt cho managed service

- SLA áp dụng cho **gói HA nào, region nào, cấu hình nào**?
- Backup retention và PITR có tính phí riêng, có thể khôi phục sang project/account/region khác không?
- Khi failover, endpoint/DNS/connection pooling và transaction đang chạy sẽ có hành vi gì?
- Provider giới hạn connection count, IOPS, storage autoscaling, extension và quyền superuser ra sao?
- Kết nối từ Kubernetes có thể dùng private endpoint, TLS xác thực CA và secret rotation không?
- Dữ liệu/backup/log lưu ở đâu và chính sách xóa dữ liệu sau chấm dứt dịch vụ là gì?
- Tài khoản bị khóa/region lỗi có đường khôi phục độc lập không?
- Muốn rời provider, cần phương thức export, thời gian downtime và chi phí egress bao nhiêu?

## 11. Trách nhiệm vận hành và runbook sau khi chọn giải pháp

Một lựa chọn kỹ thuật chỉ có giá trị khi **ai làm gì lúc sự cố** được ghi rõ. Bảng RACI đơn giản cho ba phương án có thể được soạn như sau:

| Công việc | StatefulSet tự quản | Operator trên cluster | Managed service |
| --- | --- | --- | --- |
| Kiểm tra schema/query/dữ liệu ứng dụng | Đội ứng dụng/DBA | Đội ứng dụng/DBA | Đội ứng dụng/DBA |
| Theo dõi node/volume/CNI | Đội nền tảng | Đội nền tảng | Provider với phần DB; đội nền tảng vẫn quản Kubernetes app |
| Reconcile, failover và membership | Đội DB tự quản | Operator + đội DB/nền tảng giám sát | Provider theo hợp đồng + đội ứng dụng kiểm tra |
| Backup policy/restore diễn tập | Đội DB | Đội DB cùng Operator | Khách hàng cấu hình, provider cung cấp tính năng; khách hàng kiểm thử |
| Nâng cấp engine và compatibility | Đội DB/ứng dụng | Đội DB + người quản Operator | Provider điều phối nền tảng; khách hàng kiểm thử ứng dụng |
| Quản lý Secret/IAM/RBAC | Đội nền tảng/bảo mật | Đội nền tảng/bảo mật + operator owner | Đội nền tảng/bảo mật + cấu hình provider |
| DR và khôi phục toàn bộ dịch vụ | Đội ứng dụng/DB/nền tảng | Đội ứng dụng/DB/nền tảng | Đội ứng dụng phối hợp provider, chịu trách nhiệm kế hoạch cuối cùng |

Đối với mỗi mục, hãy gắn **người chịu trách nhiệm chính**, người thay thế, tài liệu, quyền cần thiết và kênh cảnh báo. Không mặc định provider chịu trách nhiệm sửa bug truy vấn hoặc thay đổi schema sai từ ứng dụng.

### 11.1. Runbook tối thiểu cho sự cố dữ liệu

1. **Phân loại:** ứng dụng không kết nối được, lỗi query, replication lag, hết disk, mất quorum hay lỗi toàn cụm? Ghi phạm vi và mốc thời gian.
2. **Bảo vệ tính đúng đắn:** xác định có nguy cơ hai primary cùng ghi, lỗi dữ liệu hoặc dữ liệu bị xóa nhầm không. Tránh restart/scale hàng loạt khi chưa hiểu đồng thuận.
3. **Quan sát:** trạng thái DB theo API riêng, Operator/managed console, Pod/PVC/CSI, logs, events, replication và client errors.
4. **Chọn phương án:** failover, khôi phục một replica, mở rộng storage, restore PITR hoặc rollback, theo quy trình đã diễn tập.
5. **Kiểm chứng:** kết nối đọc/ghi, dữ liệu đối chiếu, ứng dụng thực thi giao dịch, replication lag, backup mới và SLO trở lại.
6. **Ghi nhận:** nguyên nhân, phần mất dữ liệu (nếu có), RPO/RTO thực, sự khác biệt với mục tiêu và hành động phòng ngừa.

Nếu managed service đang lỗi, mở incident/support theo hợp đồng nhưng vẫn kiểm tra ứng dụng, DNS, credential, NetworkPolicy và connection pool trong cluster; cùng triệu chứng “không kết nối database” có thể xuất phát từ hai phía.

### 11.2. Quan sát Kubernetes cần đi cùng quan sát database

Các lệnh đọc điển hình cho StatefulSet/Operator trên cluster:

```bash
kubectl -n data get statefulsets,pods,pvc -o wide
kubectl -n data describe statefulset orders-db
kubectl -n data get events --sort-by=.metadata.creationTimestamp
kubectl -n data get pods -o wide
```

Đây là **cú pháp minh họa** cho namespace `data` và StatefulSet `orders-db`; thay bằng tên thực tế. Với Operator, đọc thêm CR theo loại do CRD cung cấp và controller logs/status theo tài liệu chính thức. Nếu không có quyền RBAC, xin quyền đọc phù hợp; đừng dùng quyền cluster-admin chỉ để xem thông tin.

Các trạng thái như `Pod Ready`, `PVC Bound` và `StatefulSet readyReplicas=3` mới chứng minh **lớp Kubernetes hội tụ**, chưa đủ để kết luận replication đang đồng bộ, backup thành công hoặc commit giao dịch an toàn.

## 12. Bài tập áp dụng và quyết định kiến trúc

### Bài 1 — StatefulSet đủ chưa?

Một đội tạo StatefulSet PostgreSQL với `replicas: 3`, ba PVC và headless Service. Cả ba Pod `Running/Ready`. Họ tuyên bố đã có HA và backup. Hãy chỉ ra ít nhất năm giả định chưa được chứng minh, các bài kiểm thử cần làm và ai chịu trách nhiệm.

**Gợi ý:** Một bản PostgreSQL chạy trên mỗi Pod không tự trở thành cụm replication. Cần biết primary, replica, replication mode, failover, fencing, backup và restore.

### Bài 2 — RPO/RTO theo dịch vụ

Hệ thống thanh toán có RPO 5 phút, RTO 15 phút. Provider cung cấp snapshot mỗi giờ nhưng không PITR ở gói đang chọn. Operator nội bộ có thể archive WAL và backup object storage nhưng chưa từng thử restore. Có thể tuyên bố phương án nào đạt mục tiêu không? Bạn cần phép đo hoặc tính năng bổ sung nào?

### Bài 3 — Chọn hướng triển khai

Với ba workload sau, hãy đề xuất StatefulSet thuần, Operator hay managed service và giải thích:

- Cache nội bộ, dữ liệu tái tạo trong hai phút, downtime ngắn chấp nhận được.
- Database giao dịch production, yêu cầu multi-zone, có backup PITR, đội không có DBA trực 24/7.
- Database chuyên biệt cần extension không được managed provider hỗ trợ, bắt buộc chạy on-prem với đội DBA nhiều kinh nghiệm.

Mỗi lựa chọn cần ghi ít nhất một **rủi ro còn lại** và một thử nghiệm trước production.

### Bài 4 — Kiểm tra nhầm lẫn về PVC

StatefulSet `db` có Pod `db-0` trên node A; node A hỏng. Pod thay thế bị `Pending` vì PVC chỉ attach được trong zone của node A. StatefulSet có còn giữ tên ổn định không? Vì sao ổn định tên/PVC không bảo đảm khả dụng? Những thay đổi storage/topology nào cần đánh giá?

### Bài 5 — Tạo tài liệu quyết định kiến trúc (ADR)

Soạn một ADR ngắn theo cấu trúc:

```text
Decision: chọn StatefulSet tự quản / Operator X / Managed Y
Context: loại dữ liệu, phiên bản engine, topology và yêu cầu compliance
Targets: SLO, RPO, RTO, tải, storage và ngân sách
Options: ít nhất hai lựa chọn và bằng chứng so sánh
Trade-offs: quyền kiểm soát, trực sự cố, chi phí, lock-in
Validation: failover, backup restore, upgrade, load test
Operations: owner, runbook, alerts, audit, rollback/migration
Exit criteria: điều kiện để đổi giải pháp
```

**Tiêu chí đạt:** Bạn không dùng số Pod hay số PVC làm bằng chứng duy nhất của HA, backup hoặc khả năng đáp ứng RPO/RTO.

## 13. Ghi nhớ trọng tâm

- **StatefulSet cho danh tính Pod và PVC ổn định**, hỗ trợ vòng đời có thứ tự; không tự cung cấp replication, quorum, failover, PITR hoặc backup.
- **Operator đưa tri thức vận hành dữ liệu vào reconcile loop**, nhưng tính năng và độ tin cậy phụ thuộc Operator, phiên bản, cấu hình và năng lực đội quản trị.
- **Managed service chuyển bớt phần vận hành hạ tầng** theo hợp đồng; trách nhiệm về schema, query, bảo mật, cấu hình, khôi phục ở cấp nghiệp vụ và kiểm chứng SLO vẫn thuộc khách hàng.
- **HA, replication, backup và DR là những năng lực khác nhau.** Luôn định nghĩa failure mode, RPO/RTO và kiểm thử restore/failover.
- **StorageClass, CSI, volume topology, network, RBAC và scheduling** ảnh hưởng khả năng phục hồi của StatefulSet/Operator.
- **Chọn theo bằng chứng và trách nhiệm rõ ràng**, bao gồm TCO, on-call, khả năng upgrade, hỗ trợ kỹ thuật và phương án thoát.
- Khi công việc vượt phạm vi vòng đời Pod, **đừng chỉ tăng replica StatefulSet** và giả định dữ liệu đã an toàn.

### Tài liệu tham khảo

- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Operators](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
