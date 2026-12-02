# Khôi phục toàn hệ thống hoặc khôi phục từng thành phần trên Alibaba Cloud

## 1. Bài toán: phục hồi đúng phạm vi, không chỉ “có bản sao lưu”

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học xây dựng ứng dụng trên Alibaba Cloud với tài khoản và phân quyền RAM, mạng VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ sự kiện. Một dịch vụ Java/Spring Boot có thể chạy trên ECS hoặc ACK, lưu trạng thái nghiệp vụ ở ApsaraDB RDS, tệp ở OSS, log tại SLS và sử dụng KMS để bảo vệ dữ liệu. Khi xảy ra lỗi, khôi phục sai phạm vi có thể gây tổn thất lớn hơn chính sự cố ban đầu.

Ví dụ: nhân viên vô tình xóa **một tệp OSS**. Phục hồi cả VPC, ECS và RDS là không cần thiết. Ngược lại, một **region ngừng hoạt động** khiến ứng dụng, mạng và nguồn dữ liệu cùng không truy cập được; khôi phục riêng một tệp không giúp dịch vụ quay lại.

Bài học thuộc chương **Sao lưu và khôi phục**, trả lời câu hỏi cốt lõi: **khi nào cần khôi phục toàn hệ thống, khi nào chỉ khôi phục từng thành phần, và làm thế nào bảo đảm tính nhất quán giữa các thành phần?**

Sau bài học, người học có thể:

1. Phân biệt *full-system recovery*, *component recovery*, *restore in-place*, *restore-to-new*, *failover* và *failback*.
2. Lập mục tiêu **RTO/RPO**, chọn recovery point hợp lệ và dựng dependency map cho ECS, ACK, RDS, OSS, RAM/KMS và DNS.
3. Chọn cơ chế phù hợp của **Cloud Backup**, ECS snapshots, RDS backups/PITR, OSS Versioning/Cloud Backup và **ACK Backup Center**.
4. Viết runbook cho lỗi file, disk, database, PVC/workload, mất cluster hoặc hỏng toàn region.
5. Kiểm soát rủi ro **ghi đè dữ liệu mới**, tương thích schema, replay message, thiếu credentials, key hoặc mạng khi phục hồi.
6. Thực hiện diễn tập restore có bằng chứng và đánh giá **RTO/RPO thực đo**, bảo mật, chi phí.

**Tình huống xuyên suốt:** hệ thống `order-platform` có API Java chạy trên ACK, một máy ECS xử lý background jobs, RDS MySQL lưu đơn hàng, OSS lưu hóa đơn, VPC/vSwitch/Security Groups điều khiển mạng, ACR chứa image, KMS giữ khóa, DNS/SLB/ALB định tuyến người dùng. Hệ thống có thể dùng Redis/cache và dịch vụ hàng đợi sự kiện. Những thành phần này phải được xử lý theo **quan hệ phụ thuộc và nguồn dữ liệu chuẩn**, không đơn thuần theo thứ tự liệt kê tài nguyên.

> **Giả định:** tên dịch vụ, region, thời điểm, số liệu, ID và chính sách retention được dùng để minh họa. Khả năng phục hồi phụ thuộc engine/edition, loại đĩa, cấu hình backup có sẵn, region và loại khóa. Không chạy restore ghi đè dữ liệu production nếu chưa có người phê duyệt, snapshot an toàn, tiêu chí xác minh và kế hoạch đảo chiều.

## 2. Thuật ngữ và phép đo phục hồi

### 2.1. Full-system khác component recovery

| Tiêu chí | Khôi phục toàn hệ thống | Khôi phục từng thành phần |
| --- | --- | --- |
| Phạm vi | Toàn bộ dịch vụ và các dependency thiết yếu | Một tệp, object, disk, database/table, Pod/PVC hoặc service |
| Khi áp dụng | Region lỗi, môi trường bị xóa, ransomware lan rộng, cấu hình xuyên hệ thống hỏng | Xóa nhầm một object, lỗi một DB table, một disk corrupt, một namespace bị xóa |
| Mục tiêu | Khôi phục **dịch vụ kinh doanh end-to-end** | Sửa phần lỗi, giữ phần còn lại hoạt động bình thường |
| Thứ tự | Identity/network/keys → data → workloads → routing → validation | Xác định đúng resource → cách ly → restore riêng → ghép lại và kiểm chứng |
| Rủi ro | Rất nhiều dependencies, cao về thời gian/cost/consistency | Nhầm phiên bản dữ liệu hoặc ghi đè cập nhật mới |
| Ví dụ | Dựng lại VPC, ACK, RDS, OSS access, secrets và đưa traffic sang region DR | Sao chép một phiên bản OSS cũ, clone một disk ECS, PITR lấy lại bảng rồi merge |

**Restore** tạo lại dữ liệu hoặc cấu hình từ điểm khôi phục. **Failover** chuyển tải sang hệ thống dự phòng đang hoặc sẽ hoạt động, có thể không cần phục hồi từ backup ở thời điểm đó. **Failback** chuyển trở lại môi trường chính sau khi đã khôi phục/đồng bộ. Ba thao tác có mục tiêu và kiểm soát khác nhau.

### 2.2. RPO và RTO

- **Recovery Point Objective (RPO):** độ mất dữ liệu *tối đa chấp nhận được*, tính theo khoảng cách giữa thời điểm gián đoạn và **điểm dữ liệu khôi phục nhất quán**.
- **Recovery Time Objective (RTO):** thời gian *tối đa chấp nhận được* từ sự cố đến khi dịch vụ kinh doanh được xác nhận hoạt động trở lại.
- **Recovery Time Actual (RTA):** thời gian phục hồi thực đo khi diễn tập/incident; có thể khác RTO.
- **Recovery Point Actual (RPA):** thời điểm dữ liệu có thể sử dụng sau phục hồi; dùng nó để tính mức mất dữ liệu thực tế.
- **MTTR:** thời gian khắc phục trung bình, không phải tên gọi thay thế hoàn toàn cho RTO.

Ví dụ giả định:

```text
10:20 UTC  Backup database hợp lệ cuối cùng
10:28 UTC  OSS object version quan trọng đã được lưu
10:30 UTC  Hệ thống ngừng hoạt động
11:40 UTC  API lại hoạt động và business checks pass

RPO database thực tế ≈ 10 phút (nếu chỉ restore được tới 10:20)
RTO thực tế ≈ 70 phút (nếu tính từ 10:30 đến 11:40)

Sự tồn tại của snapshot lúc 10:20 không tự chứng minh
DB có thể khôi phục và ứng dụng đọc được đúng dữ liệu đó.
```

Nếu có **RDS MySQL log backup/PITR** hợp lệ, có thể chọn điểm gần hơn 10:30; nhưng phải xác minh log chain, khả năng engine/edition và không chọn thời điểm **sau** thao tác xóa dữ liệu cần đảo.

### 2.3. Bốn cấp nhất quán

| Mức | Bảo vệ điều gì | Điều chưa được bảo đảm |
| --- | --- | --- |
| **File/object consistent** | Một file/object hoặc phiên bản được đọc lại đúng | Quan hệ với row DB hoặc message queue |
| **Crash-consistent snapshot** | Trạng thái disk như khi máy đột ngột mất điện, dữ liệu đã ghi xuống đĩa | Buffer chưa flush, transaction ứng dụng chưa ổn định |
| **Application-consistent backup** | Ứng dụng/DB được quiesce hoặc có integration flush/transaction nhất quán | Nhất quán xuyên nhiều dịch vụ độc lập nếu không phối hợp |
| **Business-consistent recovery** | Các bất biến nghiệp vụ giữa DB, OSS, event queue và dịch vụ đều hợp lệ | Cần kiểm tra/reconciliation; không tự có chỉ từ backup thành công |

**Bài học cốt lõi:** nhiều backup đều báo `Completed` chưa chắc tái tạo được một trạng thái kinh doanh nhất quán. Phải biết thời điểm ghi, transaction ID/checkpoint và quan hệ giữa hệ thống.

## 3. Chọn phạm vi phục hồi bằng phân tích tác động

### 3.1. Cây quyết định

```mermaid
flowchart TD
    A["Phát hiện lỗi / mất dữ liệu"] --> B{"Mức độ ảnh hưởng?"}
    B -->|"Một object, table, disk, workload"| C["Component recovery"]
    B -->|"Nhiều dependency / cluster / region"| D["Full-system recovery hoặc failover"]
    C --> E{"Nguồn còn lại có an toàn và hoạt động?"}
    E -->|Có| F["Restore-to-new, verify, merge vào hệ thống sống"]
    E -->|Không| D
    D --> G{"Có môi trường DR đã sẵn sàng?"}
    G -->|Có| H["Kiểm tra replication lag rồi failover"]
    G -->|Không| I["Dựng nền tảng + restore dữ liệu theo dependency"]
    F --> V["Business checks + reconciliations"]
    H --> V
    I --> V
    V --> J["Đóng incident và chuẩn bị failback"]
```

Các câu hỏi bắt buộc trước khi chọn:

1. Sự cố chỉ ảnh hưởng **data plane**, hay còn control plane, identity, mạng và storage?
2. Tài nguyên gốc **còn sống và có thể cô lập** hay đã bị release/xóa?
3. Điểm backup trước sự cố có tồn tại, **có quyền đọc** và **chưa bị kẻ tấn công sửa**?
4. Ghi đè in-place có làm mất giao dịch hợp lệ kể từ backup?
5. Có thể **restore-to-new** để so sánh và chuyển dữ liệu chọn lọc không?
6. Có yêu cầu **khôi phục ở region/tài khoản khác** và những vùng đó có đủ quota, VPC, keys, dữ liệu?
7. Mức mất dữ liệu cho phép theo RPO là bao nhiêu và ai được phê duyệt?

### 3.2. Ma trận lựa chọn nhanh

| Sự cố | Phương án ưu tiên | Khi nào cần mở rộng thành full-system |
| --- | --- | --- |
| Xóa nhầm 1 file OSS | Restore historical version hoặc Cloud Backup OSS đúng object | Bucket/cấu hình IAM/KMS đồng thời bị phá hủy, có rủi ro compromise rộng |
| Xóa nhầm một bảng MySQL | Restore database/table hoặc restore RDS về **new instance** rồi merge | Nhiều DB và service mất dữ liệu liên quan không thể reconcile riêng |
| Disk ECS bị hỏng | Clone disk từ recovery point trước, mount để kiểm tra, chọn lọc dữ liệu | System/data disks hỏng đồng loạt, instance không thể vận hành |
| Một ECS bị lỗi OS | Cloud Backup clone instance mới, hoặc restore instance có kiểm soát | ASG, network và dữ liệu nhiều host cùng mất |
| Deployment ACK xóa nhầm | GitOps redeploy; dùng ACK Backup Center nếu cần PVC/data | Cả cluster/API server/storage bị mất hoặc zone/region unavailable |
| PVC trên ACK lỗi | ACK Backup Center/volume snapshot hoặc Cloud Backup theo loại volume | Nhiều PV và ứng dụng liên quan bị ảnh hưởng |
| RDS instance không truy cập được | Chuyển sang replica/HA hoặc restore instance mới tùy dịch vụ, lỗi và RTO | Region mất, cả phụ thuộc cũng mất |
| Toàn region gián đoạn | Kế hoạch DR cross-region + reconstruct/failover | Đây chính là toàn hệ thống, cần cutover và business validation |
| Credentials/KMS bị mất | Khôi phục đường IAM/KMS/keys theo kế hoạch, rotate nếu compromise | Backup có thể không giải mã được; cần triển khai DR toàn bộ lớp identity |

Một lỗi ở một thành phần **có thể yêu cầu toàn hệ thống** khi nó làm nguồn dữ liệu chung bị mất tin cậy (ví dụ ransomware trên nhiều host), nhưng đó là quyết định theo bằng chứng, không phải hành động mặc định.

## 4. Dependency map và recovery set nhất quán

### 4.1. Vẽ dependency trước khi có sự cố

```mermaid
flowchart TD
    DNS["DNS + SLB/ALB"] --> API["order-api: ACK / Java"]
    API --> DB["RDS MySQL: giao dịch"]
    API --> OSS["OSS: hóa đơn/file"]
    API --> MQ["Hàng đợi / event bus"]
    API --> KMS["KMS/Secrets: khóa và credential"]
    API --> CACHE["Redis/cache"]
    VPC["VPC / vSwitch / SG / NAT"] --> API
    VPC --> DB
    ACR["ACR: image digest"] --> API
    IAM["RAM/STS/RBAC"] --> KMS
    IAM --> OSS
    IAM --> API
    JOB["ECS: background workers"] --> DB
    JOB --> MQ
    JOB --> OSS
    OBS["SLS/CloudMonitor/ARMS"] -.-> API
    OBS -.-> DB
```

Một bản phục hồi có thể gồm:

- **Infrastructure as Code:** Terraform/ROS templates của VPC, vSwitch, Security Groups, ECS, ACK node pools, RDS settings, OSS bucket policies.
- **Workload definitions:** Kubernetes Deployment/StatefulSet/Service/Ingress/ConfigMap/HPA, Helm/Kustomize manifests, release digest trong ACR.
- **Persistent data:** RDS backup + binary logs; OSS object versions/backups; ECS data disk/file backups; ACK PV/PVC volume backup.
- **Identity & security:** RAM roles, Kubernetes RBAC, service accounts, KMS keys và Secrets Manager; cần kiểm tra khả năng tái lập và cấp quyền ở vùng DR.
- **Traffic/communications:** DNS records, SLB/ALB, SSL certificates, allowlists, NAT, routes, queue/consumer offsets.
- **Operations evidence:** backup job IDs, restore runbooks, dependency versions, change/incident timeline và cách xác minh.

**IaC không phải backup dữ liệu.** Git có YAML Deployment nhưng không chứa bytes của PVC; image trong ACR có thể đã bị xóa theo retention; Terraform state không phải bản sao của dữ liệu RDS.

### 4.2. Recovery set phải có cùng ý nghĩa nghiệp vụ

Giả sử DB có row `invoice_id=INV-123` trỏ tới OSS object `invoices/INV-123.pdf`. Nếu phục hồi DB tới 10:20 nhưng lấy OSS state tới 10:29, một số file có thể là **bản mới hơn row**. Ngược lại, DB mới hơn OSS có thể tham chiếu tới object chưa tồn tại.

Thiết kế để phát hiện:

- Giữ **object version ID**, checksum và business ID trong row DB khi có thể.
- Dùng **outbox pattern** để phát sự kiện sau commit, đánh dấu event đã xử lý theo idempotency key.
- Mỗi job backup lưu **manifest** với thời gian UTC, recovery point ID, schema version, Git SHA, image digest và các thành phần được bao phủ.
- Có công cụ **reconcile** so sánh references DB ↔ OSS ↔ queue; không coi khôi phục xong khi API mới trả HTTP 200.
- Chọn **điểm phục hồi** theo **thành phần chậm nhất/thiếu nhất** để giữ RPO kinh doanh hợp lệ.

Không cố tạo một “snapshot nguyên tử” toàn hệ thống từ các nút bấm snapshot riêng lẻ. Nếu cần transaction consistency cao, phải thiết kế phối hợp ở application/database, quiesce writes hoặc có replication/DR phù hợp.

## 5. Preflight trước mọi thao tác restore

### 5.1. Kiểm tra bảy điều kiện

1. **Authorization:** ai là incident commander, ai phê duyệt restore ghi đè hoặc chuyển traffic? Xác định account/region/project/resource IDs đúng.
2. **Scope:** phục hồi cái gì, không phục hồi cái gì, các tài nguyên nào còn đang nhận write?
3. **Recovery point:** thời gian, kết quả backup `Completed`, độ nhất quán, checksum/mã hóa và RPO dự kiến.
4. **Dependencies:** vùng mạng, khóa KMS/Secrets, quota ECS/RDS/ACK, disk type, ACR image và quyền RAM/RBAC.
5. **Safety:** có thể phục hồi **vào tài nguyên mới/cô lập** và xác minh trước khi ghi đè không? Có backup mới nhất bảo toàn dữ liệu còn tốt không?
6. **Workload state:** cần tắt writers, drain traffic, tạm dừng cron/queue consumers, ngăn GitOps reconcile nhầm?
7. **Validation/rollback:** tiêu chí dữ liệu chính xác, smoke tests, người quyết định go/no-go, cách failback.

### 5.2. Bảng kiểm kê recovery points

| Thành phần | Recovery ID | UTC time | Kiểu | Kết quả kiểm tra | Nơi phục hồi |
| --- | --- | --- | --- | --- | --- |
| ECS worker | `instance-backup-example` | 10:15 | Crash-consistent instance | Backup completed, chưa test restore | Clone ECS staging |
| RDS MySQL | `backupset-example` + binlog | 10:28 | Data backup + PITR | Log chain đã xác minh | New RDS instance |
| OSS invoices | `versionId-example` | 10:27 | Object version | Checksum metadata có sẵn | Copy version sang key mới |
| ACK order-api | `backup-job-example` | 10:10 | YAML + PVC snapshot | Volume backup completed | Namespace/cluster DR |
| IaC/GitOps | `git-sha-example` | 10:00 | Desired state | CI checks passed | Workspace DR riêng |

Bảng trên là **mẫu**, không có backup thật. Nếu `KMS key` bị disable hoặc không có ở region mới, `Completed` không đảm bảo dữ liệu mã hóa có thể được phục hồi.

### 5.3. Freeze writes đúng cách

Phục hồi bằng cách quay lại một thời điểm cũ trong khi traffic vẫn ghi có thể dẫn đến **mất giao dịch mới, split-brain hoặc dữ liệu đảo ngược**. Tùy thành phần:

- Dùng chế độ maintenance/read-only hoặc điều tiết traffic qua ALB/SLB.
- Dừng các scheduled jobs và queue consumers **sau khi đã checkpoint**.
- Đặt **fencing/leader ownership** giữa active và standby khi failover để không có hai writer cùng ghi.
- Không dừng mọi dịch vụ tùy tiện nếu chỉ restore một file; mục tiêu là cô lập tối thiểu.
- Ghi **cutover timestamp và transaction position** để đối soát sau sự cố.

## 6. ECS: khôi phục cả instance hoặc chỉ disk/file

### 6.1. Chọn Cloud Backup ECS Instance Backup hay snapshot trực tiếp

**Cloud Backup ECS Instance Backup** sử dụng dịch vụ snapshot để bảo vệ system/data disks theo chính sách, có thể **restore instance hiện có, clone một instance mới hoặc clone disk riêng**. Đây là cách phù hợp nếu cần phục hồi một máy gồm OS/config/disk mà không dựng lại thủ công. Cần kích hoạt Cloud Backup và snapshot service trước, backup policy/retention hợp lệ.

**ECS Snapshot Service** là lựa chọn bảo vệ một disk hoặc các disk theo kịch bản. Snapshot đơn lẻ mặc định thường **crash-consistent**; dữ liệu đang trong RAM hoặc chưa flush không được bảo đảm. Với database tự chạy trên ECS, cần phương án **application-consistent snapshot** và kiểm tra hỗ trợ (ví dụ VSS Windows hoặc script flush/quiesce Linux được kiểm chứng). Một số backup nhiều disk có thể phụ thuộc loại disk và tính năng; không mặc định mọi tập disk đã đạt nhất quán liên đĩa.

Lưu ý từ tài liệu Cloud Backup:

- ECS instance backup có thể tạo backup ở **mức instance** với hỗ trợ crash-consistency của toàn bộ disk khi **tất cả** cloud disks là ESSD; với các kiểu khác, cần xác minh consistency ở mức từng disk.
- **Local disks không thuộc ECS Instance Backup**; dữ liệu ở local storage phải dùng giải pháp file/database khác nếu được hỗ trợ.
- Tránh chạy Cloud Backup ECS instance backup và snapshot service theo lịch chồng chéo trên cùng disk vì có thể xung đột.
- Snapshot của encrypted disk kế thừa yêu cầu mã hóa/khóa tương ứng; phục hồi phải có key access.

### 6.2. Restore in-place: hành động có tính phá hủy

Theo quy trình Cloud Backup:

1. Vào **Cloud Backup Console → Backup → ECS Instance Backup**, chọn region.
2. Tìm ECS và **recovery point** cụ thể, kiểm tra backup ID/time/disks.
3. **Dừng ECS trước khi restore trực tiếp**, bảo đảm không còn backup job đang chạy.
4. Người được phép phê duyệt thao tác **Restore** trên instance gốc.
5. Theo dõi **Jobs** cho đến khi restore completed, rồi boot theo kế hoạch.
6. Kiểm tra OS, disk, ứng dụng, networking, credential và health.

**Cảnh báo:** direct restore đưa tất cả protected cloud disks về **trạng thái tại backup point**; **mọi dữ liệu mới ghi sau điểm đó trên các disk này sẽ bị xóa vĩnh viễn**. Đây là lý do không nên chọn in-place khi chỉ muốn lấy một file bị xóa: phục hồi sang **disk/instance mới** để chép file cần thiết thường ít rủi ro hơn.

### 6.3. Clone instance mới: ưu tiên khi cần kiểm tra

Nếu instance gốc còn tồn tại, clone cho phép:

- Khởi tạo một ECS từ backup point **mà không ghi đè máy gốc**.
- Gắn vSwitch/SG phù hợp, không vô tình mở service ra Internet.
- Mount/kiểm tra dữ liệu, chạy smoke tests và so sánh cấu hình.
- Chuyển traffic sang máy mới có kiểm soát, hoặc chỉ sao chép dữ liệu cần cứu.

Nếu ECS gốc **đã bị release**, theo tài liệu Cloud Backup phải **clone** từ backup point để tạo ECS mới; không thể direct restore vào instance đã không còn. ECS clone có thể có network configuration khác; cần kiểm tra private IP, DNS, SLB/ALB, identity, SSH/Windows domain membership và certificate. ECS clone/new disks phát sinh chi phí tài nguyên mới.

### 6.4. Clone một disk thay vì rollback

Khi một **data disk** có filesystem bị hỏng hoặc người dùng xóa một thư mục:

1. Chọn một recovery point trước thời điểm lỗi.
2. Dùng Cloud Backup **Clone Disk** hoặc tạo disk từ snapshot theo tính năng được hỗ trợ.
3. Gắn disk mới vào ECS **phục hồi/cô lập** để tránh xung đột dữ liệu với tiến trình production.
4. Mount **read-only trước**, xác minh filesystem, checksum và dữ liệu mong muốn.
5. Copy file/table dump cần thiết sang nơi đích qua quy trình review.
6. Giữ nguyên disk nguồn và backup cho tới khi kiểm chứng xong.

Với Linux, lệnh chỉ quan sát filesystem/disk ở staging:

```bash
lsblk -f
df -hT
mount | head -n 30
journalctl -p err --since "1 hour ago" --no-pager
```

Không đưa lệnh `mkfs`, `fdisk`, `fsck -y` hoặc `mount -o rw` vào một quy trình sao chép tự động chưa xác minh device; nhầm block device có thể xóa dữ liệu. Với root disk rollback và disk encryption, phải đọc thêm hướng dẫn hiện hành cho loại OS/disk.

### 6.5. Restore file ECS bằng Cloud Backup

**Cloud Backup ECS File Backup** là giải pháp cho file/folder, có chế độ Essential và Standard phù hợp phạm vi/lịch. Sau khi có backup hợp lệ:

- Chọn **recovery point** và đúng file/folder.
- Khôi phục về **ECS nguồn**, **ECS mới** hoặc destination được hỗ trợ; ECS mới có thể cần cài/activate backup client.
- Kiểm tra owner, file mode, symlink/ứng dụng và khả năng đọc bởi service.
- Không ghi đè file production trước khi so sánh phiên bản mới với bản cũ.

Giới hạn file restore có thể bao gồm loại file đặc biệt như socket/hard link, do đó phải đọc feature limitations thay vì mặc định có thể phục hồi toàn bộ filesystem POSIX chính xác từng inode.

## 7. RDS MySQL: point-in-time restore và khôi phục có chọn lọc

### 7.1. Backup dữ liệu và log backup đóng vai trò khác nhau

Với **ApsaraDB RDS for MySQL**, khôi phục dữ liệu hoàn chỉnh thường sử dụng **data backup** (full physical/logical theo instance) kết hợp **binary log backups** nếu muốn **point-in-time recovery (PITR)**. Không thể dùng riêng binlog mà không có backup gốc phù hợp.

- **Restore từ backup set:** dữ liệu về thời điểm của backup set.
- **PITR:** dựa vào full backup trước thời điểm đích và log chain liên tục để khôi phục tới một thời điểm hợp lệ trong retention.
- **Restore databases/tables:** chỉ phục hồi một phần khi engine/edition/instance mode hỗ trợ; có thể phục hồi vào **new table/new instance** rồi merge.
- **Full restore:** thường **tạo RDS instance mới**, để bản gốc không bị ảnh hưởng khi điều tra hoặc trích xuất dữ liệu.

Nếu log backup bị tắt, phạm vi PITR thay đổi hoặc không còn khả dụng. Theo tài liệu hiện hành, tắt log backup có thể dẫn tới xóa các log backup cũ sau một thời gian ngắn; không thay chính sách trong lúc incident khi chưa đánh giá hậu quả.

### 7.2. Quy trình lấy lại một bảng bị xóa

Giả sử `orders` bị xóa nhầm lúc **10:31 UTC**, nhưng RDS production vẫn hoạt động và tiếp tục nhận giao dịch.

1. Ghi lại timestamp, audit SQL/migration, DB instance ID và owner; tạm dừng **chỉ** writer liên quan nếu cần ngăn dữ liệu sai lan rộng.
2. Xác minh data backup và log backup bao phủ **thời điểm trước lỗi**, ví dụ 10:30:59 UTC; lưu ý độ chính xác thời gian và transaction commit.
3. Trong **RDS Console → Backup and Restoration → Data Restoration**, chọn **restore by time** hoặc feature restore DB/table được engine/edition hỗ trợ.
4. **Ưu tiên restore sang RDS instance mới** hoặc table mới; không rollback toàn bộ production mặc định.
5. Xác minh table schema, primary keys, row count, foreign keys, checksum/sample nghiệp vụ và version ứng dụng.
6. Thiết kế **merge có điều kiện** vào production, tránh ghi đè rows hợp lệ đã xuất hiện sau 10:31.
7. Ghi backfill/reconciliation logs, chạy integration test và xác nhận API/worker không phát lại event sai.
8. Xóa tài nguyên restore tạm theo quy trình sau khi giữ đủ evidence/retention.

Nếu database/table restore vào instance gốc được hỗ trợ, cơ chế có thể tạo bảng với tên suffix khác thay vì ghi đè trực tiếp. **Không tự suy rằng khôi phục sẽ ghi đè data source cũ**; đọc dialog/target và kết quả thực tế của engine/edition.

### 7.3. Khôi phục toàn RDS khi database không còn tin cậy

Phương án full restore hợp lý nếu:

- Có ransomware/logic corruption trên nhiều bảng không thể xác định ranh giới.
- DB instance bị release/hỏng, replica/failover không đáp ứng yêu cầu.
- Cần tái tạo nguyên DB environment ở region/zone khác đã chuẩn bị.

Luồng: chọn recovery point → tạo **RDS instance mới** → verify account/network/parameter/backup → restore → validate data → cập nhật application connection/credential trong Secret Manager → smoke test → cutover traffic → monitor. **RDS backup không tự phục hồi toàn bộ VPC, RAM, DNS, application binaries hay external OSS references**; các phần đó phải nằm trong plan riêng.

**Lưu ý về HA:** một RDS HA standby/replica không phải backup độc lập chống xóa nhầm. Nếu thao tác `DELETE` nhầm được replication áp dụng, cả replica có thể mất dữ liệu giống nhau. Cần backup/PITR đủ lịch sử.

### 7.4. Kiểm chứng DB sau phục hồi

Ví dụ các câu SQL chỉ đọc, chạy ở **database phục hồi** với bảng/schema được phê duyệt:

```sql
SELECT COUNT(*) AS total_orders FROM orders;

SELECT MIN(created_at) AS oldest_order,
       MAX(created_at) AS newest_order
FROM orders;

SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status
ORDER BY total DESC;
```

Các query này kiểm tra sơ bộ, **không chứng minh** dữ liệu đã nguyên vẹn. Đối chiếu order IDs, tổng tiền, chứng từ OSS, đối soát kế toán, foreign keys và các event đã phát/đang chờ. Cân nhắc read load và performance trên DB lớn.

## 8. OSS: phục hồi một object, một prefix hoặc cả bucket

### 8.1. Versioning: phương án đầu tiên khi xóa/ghi đè nhầm

**OSS Versioning** giữ các phiên bản lịch sử khi object bị ghi đè/xóa, nếu đã được bật **trước** thao tác cần phục hồi. OSS không có recycle bin chung như máy cá nhân; nếu versioning và backup đều không bật trước sự cố, khả năng khôi phục có thể không tồn tại.

Giả sử `invoices/2026/INV-123.pdf` bị ghi đè.

1. Vào OSS Console, chọn bucket/region và `Object Management → Objects`.
2. Bật **Previous Versions**, tìm đúng object key.
3. Kiểm tra `versionId`, LastModified, kích thước/checksum và quyền.
4. **Ưu tiên restore bằng cách copy phiên bản lịch sử** để trở thành phiên bản hiện tại; các phiên bản khác vẫn được bảo toàn.
5. Nếu dữ liệu quan trọng, khôi phục bản cũ sang **key tạm mới** trước để verify checksum/nội dung.
6. Chỉ chuyển bản đã kiểm tra thành version hiện hành sau khi đối chiếu ứng dụng/DB.
7. Ghi event ID, actor, object version ID và lý do restore.

**Không dùng permanent delete của version** để “lấy lại file” nếu không có hướng dẫn. Xóa vĩnh viễn một version có thể không hoàn tác được. Với delete marker, cần hiểu cơ chế OSS theo trạng thái versioning: không thể restore chính delete marker; có thể xử lý version/marker theo chức năng được hỗ trợ.

### 8.2. Khi lỗi ảnh hưởng nhiều object

Cân nhắc:

- **Cloud Backup OSS scheduled backup:** lựa chọn restore theo recovery point, bucket hoặc prefix khi tính năng hỗ trợ. Cần kích hoạt, ủy quyền Cloud Backup và backup policy trước khi sự cố xảy ra.
- **OSS cross-region replication (CRR):** có thể giúp khi region hỏng, nhưng replication **có thể sao chép xóa/sửa sai** tùy chính sách; không coi một bản copy đồng bộ là backup bất biến.
- **OSS Versioning + lifecycle:** giữ các version trước, thiết lập retention theo nhu cầu; lifecycle có thể xóa noncurrent versions nên phải kiểm tra.
- **Retention/Object Lock** khi có yêu cầu lưu giữ chống xóa, kiểm tra ràng buộc và tính không thể hoàn tác của retention policy.

Theo tài liệu Cloud Backup hiện hành, backup OSS có **giới hạn storage classes**, chủ yếu hỗ trợ **Standard và Infrequent Access**, không hỗ trợ trực tiếp các lớp Archive/Cold Archive/Deep Cold Archive theo chức năng backup đó. Đồng thời **ACL của object không được Cloud Backup sao lưu/khôi phục**; phải kiểm tra lại ACL/bucket policy sau restore. Nếu restore object IA, class đích có thể thành Standard theo sản phẩm.

### 8.3. Không thể rollback bucket policy bằng cách phục hồi object

Object data và **bucket configuration** là hai lớp khác nhau. Restore object không tự lấy lại mọi:

- Bucket ACL, bucket policy, CORS, website hosting, lifecycle, replication.
- KMS encryption settings, default SSE, RAM conditions.
- CDN/cache, custom domain hoặc routing.
- Application database references tới version IDs.

Quản lý cấu hình bucket bằng **ROS/Terraform** có code review, còn dữ liệu object bằng versioning/backup; khi full-system recovery cần cả hai.

## 9. ACK: khôi phục manifests và dữ liệu persistent volume

### 9.1. ACK Backup Center bảo vệ những gì?

**ACK Backup Center** là dịch vụ hỗ trợ backup/restore và migrate ứng dụng stateless/stateful. Theo tài liệu Alibaba Cloud, nó lựa chọn cơ chế bên dưới theo loại dữ liệu:

| Loại | Cơ chế | Đặc tính khi restore |
| --- | --- | --- |
| **Kubernetes application YAML** | Velero lưu resources vào OSS | Tạo lại Deployment/Service/ConfigMap/PVC definitions trong cluster đích |
| **Cloud disk PV** | ECS disk snapshot qua CSI/Backup Center | Restore thành disk/PV/PVC mới phù hợp AZ/StorageClass |
| **NAS/OSS/CPFS/local/NFS và các volume khác** | Cloud Backup theo hỗ trợ của volume | Khôi phục file/volume sau khi chuẩn bị backend và quyền |
| **Cross-region volume** | Phụ thuộc backup path/loại volume | Tài liệu Backup Center ghi **cross-region data sync hỗ trợ disk volumes**; không mặc định NAS/local volume chạy được |
| **Cluster settings/infrastructure** | IaC, ACK setup và quản trị ngoài backup | Phải dựng lại cluster, CSI/add-ons/CRDs/RAM/VPC riêng nếu mất cluster |

**YAML backup không đồng nghĩa đã sao lưu bytes trong PVC.** Ngược lại, có disk snapshot nhưng không có manifests, StorageClass và CSI plugin thích hợp thì không nhất thiết mount được trên cluster mới.

### 9.2. Khôi phục một Deployment stateless

Nếu chỉ sai image/config hoặc Deployment bị xóa nhầm:

1. Xem GitOps `desired manifests`, xác nhận Git commit/image digest cuối đã chạy khỏe.
2. Dùng Argo CD/Flux sync để **recreate** Deployment/Service/ConfigMap từ Git, không cần full backup nếu không có state cần khôi phục.
3. Kiểm tra `ImagePullBackOff`, RBAC, ConfigMap, Secret references, Ingress và probes.
4. Đợi rollout đạt `Available`, xác minh API và error rate.
5. Nếu lỗi từ Git commit, tạo **Git revert PR** theo release policy; không rollback live rồi để GitOps tự đẩy lại commit lỗi.

### 9.3. Khôi phục PVC/application có dữ liệu

Với stateful workload:

1. Xác định đúng Namespace, PVC, PV, StorageClass, CSI driver, underlying disk/NAS/OSS và version Kubernetes.
2. Kiểm tra backup job/volume snapshots thành công, scope có chứa PVC/PV và data thực không.
3. Tạo **namespace/test cluster riêng** và chọn **restore prefix/suffix cho PVC** nếu công cụ hỗ trợ để tránh xung đột với volume đang chạy.
4. Với block disk, lưu ý disk chỉ mount trong các AZ/phạm vi hỗ trợ. Nếu phục hồi sang AZ/region khác, cần snapshot replicated và volume mới được provision đúng.
5. Tránh mount **một disk ReadWriteOnce** đồng thời vào nhiều Pod/cluster; đảm bảo producer cũ đã dừng/fenced.
6. Chạy schema/data checks, sau đó chuyển workload sang PVC đã kiểm chứng bằng cấu hình GitOps và rollout được phê duyệt.
7. Giám sát disk throughput, permission, CSI/attach errors và ứng dụng.

**Lưu ý:** Backup Center có các điều kiện về Kubernetes version, CSI và `migrate-controller`; một số resource đang ở trạng thái deleting trong lúc backup có thể bị bỏ qua. Phải kiểm tra yêu cầu hiện hành trước khi dựa vào khả năng khôi phục.

### 9.4. Khôi phục cả cluster ACK

Nếu ACK cluster không thể dùng, không chỉ nhấn “Restore YAML” rồi coi là xong. Cần:

- IaC dựng lại **VPC/vSwitch/SG, ACK cluster/node pools, storage/network add-ons, CSI, ingress controller**, RAM/RRSA và domain/network access.
- Cài **CRDs/operators** cùng version được hỗ trợ trước khi restore custom resources phụ thuộc.
- Cài/khôi phục **GitOps controller**, repo access, Argo CD projects/secret integrations.
- Phục hồi ứng dụng và dữ liệu từ Backup Center theo thứ tự database/identity → shared volumes → services.
- Tránh hai cluster cùng ghi một storage backend/queue khi chưa fencing.
- Thực hiện cutover DNS/SLB và smoke tests; ghi hoạt động ở vùng DR rồi lên kế hoạch failback.

## 10. Khôi phục toàn hệ thống: kế hoạch có thứ tự

### 10.1. Khi nào kích hoạt Disaster Recovery?

Kích hoạt toàn hệ thống khi ảnh hưởng vượt ngưỡng RTO/RPO hoặc nhiều dependency có nguy cơ không thể phục hồi riêng: region outage, mất VPC/ACK, ransomware lan diện rộng, hỏng identity/permissions, hoặc mất cùng lúc cả ứng dụng lẫn dữ liệu. Quyết định DR phải có **incident commander** và criteria trước sự cố, không đợi đến lúc mọi bản backup đều hết hạn.

Một kiến trúc DR thường gồm:

- **Cold standby:** IaC/backup sẵn; tạo tài nguyên mới khi thảm họa, RTO cao hơn, chi phí thấp hơn.
- **Warm standby:** một phần network/compute/data replica chuẩn bị trước; nhanh hơn nhưng tốn chi phí.
- **Active-passive:** hệ thống dự phòng hoạt động sẵn hoặc gần sẵn, đòi kiểm tra replication lag và failover orchestration.
- **Active-active:** nhiều region phục vụ traffic cùng lúc, phức tạp nhất về nhất quán, xung đột dữ liệu và routing; không tự có chỉ nhờ backup.

**Đừng nhầm HA với DR:** đa AZ trong một region giúp chống lỗi zone nhất định, nhưng không bảo đảm vượt sự cố toàn region hoặc xóa dữ liệu logic do user.

### 10.2. Thứ tự toàn hệ thống khuyến nghị

```mermaid
flowchart TD
    DET["Sự cố: xác định phạm vi + bảo toàn evidence"] --> DEC{"Kích hoạt DR?"}
    DEC -->|Không| COMP["Component restore runbook"]
    DEC -->|Có| FREEZE["Freeze writes + fencing + chọn recovery set"]
    FREEZE --> ID["IAM/RAM, KMS keys, Secrets và quyền phục hồi"]
    ID --> NET["IaC: VPC, routes, SG, NAT, DNS nền tảng"]
    NET --> DATA["RDS PITR, OSS, ECS disks, ACK PVs"]
    DATA --> PLAT["ACK/ECS/ACR, CSI, add-ons và app manifests"]
    PLAT --> VER["Validate data/schema/event offsets và health"]
    VER --> CUT["Canary traffic → cutover DNS/SLB"]
    CUT --> MON["Theo dõi SLO, RPO/RTO, backup mới"]
    MON --> BACK["Failback plan, postmortem, drills"]
    COMP --> VER
```

**Thứ tự có thể khác** khi dữ liệu cần một phụ thuộc khác để restore (ví dụ Cloud Backup client trên ECS phải có network trước). Đây là **dependency graph**, không phải một danh sách máy móc. Tối thiểu cần:

1. **Khai báo incident và chọn điểm khôi phục:** timestamp, backup IDs, độ tin cậy, RPO dự kiến, quyết định ghi đè hay clone.
2. **Cô lập và fencing:** cắt write vào primary bị hỏng, tránh double writers/consumers, bảo toàn logs/chứng cứ.
3. **Identity, key và quyền:** chuẩn bị RAM role/STS, KMS keys, Secrets Manager, certificates, service-linked roles được cho phép.
4. **Nền tảng mạng:** VPC, vSwitch, routes, SG, NAT, private endpoints, DNS, peering/VPN nếu có.
5. **Dữ liệu:** RDS full/PITR, OSS backups/replicas, ECS disks và ACK volumes theo checkpoint nhất quán.
6. **Runtime:** ECS/ACK/ACR image digests, add-ons, CSI, gateway/ingress, GitOps/ROS/Terraform state chuẩn.
7. **Kiểm chứng nghiệp vụ:** canary API với read/write được kiểm soát, đối soát số đơn, file hóa đơn, event queue, policy bảo mật.
8. **Cutover:** ALB/SLB/DNS với TTL đã được chuẩn bị trước, update allowed IPs, quan sát traffic và rollback path.
9. **Ổn định:** bật backup mới ở môi trường DR, lock old primary cho đến khi reconciliation hoàn tất.
10. **Failback/postmortem:** quyết định có cần chuyển về region cũ không, khi nào, cách đồng bộ dữ liệu mới và không tạo split-brain.

### 10.3. Ví dụ runbook high-level cho region DR

```yaml
# Mẫu vận hành mô phỏng; không phải API/ROS template chạy được.
incident_id: INC-DR-EXAMPLE
source_region: ap-southeast-1
target_region: eu-central-1
mode: cold-standby
recovery_point_utc: "2026-11-29T10:20:00Z"
rto_target_minutes: 180
rpo_target_minutes: 30
authority:
  incident_commander: sre-oncall
  data_owner: order-platform
  security_approver: security-team
preconditions:
  - source_write_fenced
  - target_region_quota_checked
  - kms_key_access_verified
  - backup_replication_complete_for_selected_points
stages:
  - restore_identity_and_network
  - restore_rds_and_object_data
  - restore_ack_volumes_and_workloads
  - verify_business_invariants
  - canary_then_cutover
validation:
  - no_dual_writer
  - order_count_and_payment_reconciliation
  - invoice_objects_accessible
  - error_rate_and_latency_within_slo
```

Không coi chỉ số RTO/RPO trên YAML là bảo đảm nhà cung cấp. Chỉ **diễn tập theo tải/khối lượng dữ liệu thật** mới chứng minh được khả năng đạt mục tiêu.

## 11. Cross-region: replication không đồng nghĩa backup độc lập

### 11.1. Cloud Backup cross-region backup

Theo tài liệu Cloud Backup, một **source backup vault** có thể sao chép backup sang **replication target vault** ở region khác, theo mô hình **asynchronous**. Replication target phục vụ restore DR và có ràng buộc về vault type, retention, encryption. RPO **không bằng 0 theo mặc định**; kiểm tra thời gian bản sao cuối cùng đã đồng bộ.

Chi tiết cần nhớ:

- Với **ECS whole-instance backup**, cross-region replication được cấu hình trong **backup policy** (khác đường thao tác vault replication cho một số nguồn khác).
- Replication target vault thường là **read-only** khi đang replicating; không biến nó thành vault để chạy backup mới tùy tiện.
- Mục tiêu phải dùng encryption method tương thích; backup mã hóa bằng customer KMS key cần đúng key/quyền ở nơi phục hồi.
- Không phải mọi **source type hoặc free trial vault** hỗ trợ cross-region backup.
- Retention, archive tier và stop replication có những quy tắc riêng: không suy bản sao đích được giữ vĩnh viễn.
- Replication chỉ đưa **dữ liệu backup**, không dựng VPC, IAM, ACK, application code hay DNS.

### 11.2. OSS CRR và các thao tác xóa

OSS Cross-Region Replication có thể sao chép object sang bucket đích; điều này hữu ích khi region outage. Tuy nhiên:

- Tùy replication rule, việc xóa hoặc thay object có thể lan tới region đích.
- Bản sao ở đích có thể chưa cập nhật đủ, vì replication bất đồng bộ.
- Versioning/retention và Cloud Backup có thể cần được cấu hình **độc lập** để chống thao tác xóa logic.
- Khi chuyển traffic sang region khác, cập nhật ứng dụng sử dụng đúng bucket/endpoint, RAM/KMS permissions và CORS/policy.

Nếu yêu cầu chống ransomware, cần kế hoạch **tách quyền/quản trị** và chính sách chống xóa/immutability theo sản phẩm, không chỉ một bản copy có cùng quyền với nguồn.

## 12. Hệ thống sự kiện: chống replay và dữ liệu hai chiều sai lệch

Một vấn đề ít được nhìn thấy: database đã phục hồi tới 10:20 nhưng queue còn giữ message phát sinh đến 10:30. Nếu cho consumer chạy ngay, hệ thống có thể **thực hiện lại thanh toán, gửi email hai lần hoặc tạo đơn trùng**.

Các kiểm soát cần thiết:

1. **Fencing producers/consumers** khi failover, đảm bảo chỉ một môi trường được quyền phát sự kiện/ghi dữ liệu.
2. Ghi **idempotency key/business event ID**, xử lý duplicate an toàn.
3. Sử dụng transactional outbox hoặc cơ chế tương đương để đối soát DB commit và publish.
4. Kiểm tra **offset/ack/retry/dead-letter queue** và retention trước khi tiếp tục consumer.
5. Xác định khoảng `[recovery_point, failover_time]` cần replay hoặc reconciliation.
6. Với giao dịch quan trọng (payment/invoice), có bước **đối soát với hệ thống bên ngoài**, vì khôi phục DB không hoàn tác giao dịch đã hoàn thành bên thứ ba.

Ví dụ:

```text
09:59  Order #123 committed in RDS
10:00  Event payment.requested published
10:01  Payment provider confirmed charge
10:02  Order status updated to PAID
10:05  RDS backup point
10:10  Incident; RDS restored to 10:05

Nếu event payment.requested còn trong queue và được tiêu thụ lại,
consumer phải nhận biết cùng idempotency key để không charge lần hai.
```

Không khẳng định “exactly once end-to-end” chỉ vì broker có transaction/ack; tính đúng nghiệp vụ thường cần idempotency và reconciliation ở application layer.

## 13. Quy trình phục hồi an toàn: restore-to-new trước, cutover sau

### 13.1. Mẫu phục hồi từng thành phần

```mermaid
flowchart TD
    INC["Tài nguyên có lỗi"] --> SEL["Xác định exact resource/version/recovery point"]
    SEL --> TEST["Restore-to-new vào môi trường cô lập"]
    TEST --> CHECK["Checksum/schema/business validation"]
    CHECK --> OK{"Dữ liệu hợp lệ?"}
    OK -->|Không| ALT["Chọn điểm khác / điều tra backup"]
    ALT --> TEST
    OK -->|Có| MERGE["Plan merge hoặc cutover, backup hiện trạng"]
    MERGE --> CHG["Approval + thực hiện có kiểm soát"]
    CHG --> VER["Verify read/write + monitoring"]
    VER --> DONE["Đóng incident, ghi lessons learned"]
```

**Lý do chọn restore-to-new:** không phá hủy dữ liệu được ghi sau backup, có thời gian để xem bản backup và giảm nhầm resource. Tuy nhiên restore-to-new tạo thêm tài nguyên/cost, có thể cần quotas và thời gian khởi tạo, nên phải tính vào RTO.

### 13.2. Các cửa sổ kiểm chứng

**Kiểm chứng kỹ thuật:**

- Backup job status, source/target ID đúng, checksums và size hợp lý.
- Filesystem mount, database schema/tables, Kubernetes PVC attach, phiên bản ứng dụng/image digest.
- KMS decrypt và Secrets Manager role đúng; API không trả access denied.
- Không có hai active writers, không có dữ liệu phục hồi ghi vào production ngoài kế hoạch.

**Kiểm chứng nghiệp vụ:**

- Đọc được đơn hàng và hóa đơn liên quan, business invariant pass.
- Số lượng/tổng tiền/tình trạng thanh toán được đối soát.
- Job và message consumer không phát side effect trùng.
- Tỷ lệ 5xx, latency p95/p99 và error logs trong SLO.
- Người chịu trách nhiệm dữ liệu xác nhận các giao dịch quan trọng đủ.

**Kiểm chứng sau cutover:**

- Routing, TLS, DNS, CORS, cache, allowlists đúng region mới.
- Backup mới đã chạy/được lên lịch, monitoring/alerts đã chuyển.
- Old primary được giữ ở trạng thái không ghi cho đến khi failback/retire có phê duyệt.

## 14. Bảo mật và tuân thủ khi phục hồi

| Vấn đề | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Backup có PII/credentials** | Người quản trị restore có thể đọc dữ liệu ngoài quyền | RAM tối thiểu, audit, data masking trong staging |
| **KMS key bị disable/deleted** | Ciphertext tồn tại nhưng không giải mã được | Bảo vệ key, backup/DR khả thi, test decrypt định kỳ |
| **Vault/bucket cùng quyền với production** | Ransomware/xóa nhầm ảnh hưởng cả backup | Phân tách role, retention/backup lock/immutability khi hỗ trợ |
| **Cross-region dữ liệu nhạy cảm** | Vi phạm residency và chính sách dữ liệu | Kiểm tra region, encryption, legal review trước replication |
| **Restore về public VPC/SG** | Làm lộ database, bucket hoặc dịch vụ nội bộ | Target cô lập, kiểm tra SG, bucket ACL/policy, endpoint |
| **Old backup chứa image/OS lỗi thời** | Lỗ hổng xuất hiện lại sau restore | Patch/scan và kiểm soát egress trước khi mở traffic |
| **Logs/ticket chứa snapshot metadata** | Lộ secret và resource IDs | Redact, lưu evidence ở nơi hạn chế quyền |
| **Backup chứa dữ liệu bị nhiễm** | Restore tái đưa mã độc vào hệ thống | Quét trong môi trường cô lập trước khi cutover |

Đối với khóa customer-managed KMS: có thể tạo bản sao ciphertext nhưng **không thể giải mã nếu thiếu key material và quyền phù hợp**. Đảm bảo kế hoạch bảo vệ khóa có RTO/RPO tương ứng với data layer, không chỉ có backup object/disk.

**Không test ransomware bằng cách chạy mã độc thật** trong môi trường của tổ chức. Dùng fault injection hoặc mẫu dữ liệu được kiểm soát để diễn tập an toàn.

## 15. Tính chi phí và đánh đổi RTO/RPO

### 15.1. Thành phần chi phí

- **Cloud Backup:** software/backup storage, vault replication/cross-region, restore resources tùy feature.
- **ECS Snapshots:** snapshot storage, replication/transfer và disk/instance clone mới.
- **RDS:** backup retention/log backup storage, instance được tạo khi restore và data transfer.
- **OSS:** mọi historical version/storage, API requests, egress/restore, CRR và backup.
- **ACK Backup Center:** feature có thể không tính phí riêng nhưng tiêu thụ OSS snapshots, Cloud Backup, compute/storage.
- **Warm/active DR:** ECS/ACK/RDS ở region khác hoạt động sẵn, network/DNS và monitoring; chi phí cao hơn cold standby.
- **KMS/keys:** key instance/quota/request và vận hành key cross-region.
- **Diễn tập:** môi trường staging, thử nghiệm restore, kỹ sư/on-call và chi phí gián đoạn có kiểm soát.

**Không có một mức giá USD chung** cho mọi backup/restore; kiểm tra bảng giá theo region, class, edition, retention và network transfer hiện hành.

### 15.2. Công thức ước lượng đơn giản

Giả định có 2 TB dữ liệu quan trọng, thay đổi 100 GB/ngày, lưu 30 ngày, mỗi quý diễn tập restore. Ước lượng ngân sách cần tách:

```text
monthly_backup_cost ≈
  snapshot_or_vault_storage
  + backup_software_usage
  + cross_region_replication_and_traffic
  + data_transfer_and_api_requests
  + restore_drill_compute_and_storage
  + monitoring_and_key_management

RTO_budget >=
  detection_and_approval
  + infrastructure_provisioning
  + data_restore_duration
  + integration_validation
  + traffic_cutover

RPO_actual = failure_time - latest_business_consistent_recovery_point
```

Không chỉ tính dung lượng raw: snapshots incremental, deduplication, compression, retention của historical versions, provisioned throughput và phí cross-region làm chi phí thực tế khác. **RTO tổng thường bị chi phối bởi chặng chậm nhất hoặc chặng tuần tự phụ thuộc**, không chỉ thời gian copy 2 TB.

### 15.3. Ma trận mức bảo vệ ví dụ

| Lớp dịch vụ | RTO mục tiêu mẫu | RPO mục tiêu mẫu | Chiến lược |
| --- | --- | --- | --- |
| API stateless | 30 phút | 0 cho code/config ở Git/ACR | Rebuild ACK + GitOps từ image digest |
| Worker ECS có file tạm | 2 giờ | 1 giờ | Cloud Backup ECS/file hoặc tái tạo từ IaC, xác định file nào thực sự stateful |
| RDS nghiệp vụ | 2 giờ | 15 phút | Backup + PITR, DR region theo nhu cầu |
| OSS hóa đơn | 4 giờ | 1 giờ | Versioning + scheduled backup/CRR theo policy |
| Toàn hệ thống | 4 giờ | 30 phút | Recovery set nhất quán và runbook DR có kiểm chứng |

Số liệu trong bảng là **giả định đào tạo**, không phải SLA Alibaba Cloud. Nếu mục tiêu toàn hệ thống RPO 30 phút nhưng một lớp chỉ bảo đảm RPO 1 giờ, **toàn hệ thống không thể hứa chắc RPO 30 phút** nếu thiếu cách reconcile dữ liệu của lớp đó.

## 16. Runbook xử lý lỗi phổ biến

| Triệu chứng | Nguyên nhân phổ biến | Cách kiểm tra/ứng xử |
| --- | --- | --- |
| ECS restore in-place không cho chạy | Instance chưa Stop hoặc có backup job đang chạy | Kiểm tra instance status và active jobs, không ép bằng API khác |
| Restore instance xong mất dữ liệu gần đây | Đã rollback mọi protected disks về point cũ | Rà recovery point, PITR dữ liệu độc lập, đối soát mất mát |
| Clone ECS chạy nhưng service không truy cập được | IP/vSwitch/SG/DNS khác, certificates/identity thiếu | So network/SG, SLB target, application config |
| Disk clone mount sai | Nhầm device/AZ, filesystem, encrypted key | Dùng `lsblk -f`, kiểm tra disk ID và KMS, mount read-only |
| RDS không có lựa chọn thời điểm | Không bật log backup, hết retention, engine/edition không hỗ trợ | Xác minh data backup và binlog chain |
| RDS mới đọc được nhưng app lỗi | Endpoint, whitelist/VPC, account, schema version khác | Kiểm tra Secrets, JDBC URL, schema migrations, permissions |
| OSS object đã xóa, không thấy historical version | Versioning chưa bật hoặc noncurrent version đã bị xóa | Kiểm tra Cloud Backup/replica; không giả định có recycle bin |
| OSS restored object bị 403 | ACL/bucket policy/RAM/KMS không được restore | Reapply policy theo IaC và kiểm tra quyền |
| OSS backup không thấy file Archive | Backup feature không hỗ trợ storage class đó | Kiểm tra limits, lựa chọn cách truy xuất/archive phù hợp |
| ACK manifests có nhưng PVC trống | Chỉ backup YAML, volume data chưa được bảo vệ | Kiểm tra Backup Center data protection job/snapshot |
| PV không attach vào ACK mới | AZ/CSI/StorageClass hoặc disk đang gắn nơi khác | Xem VolumeAttachment, driver, zone, fencing |
| Argo CD phục hồi sai phiên bản | Desired Git trỏ release mới hơn backup | Pin revision/digest theo recovery set, review sync |
| Restore xong queue phát trùng thanh toán | Consumer replay không có idempotency | Dừng consumer, đối soát external payment, sửa handler |
| DR region không chạy được | Thiếu quotas, KMS key, VPC, ACR image hoặc DNS | Kiểm tra dependency map và diễn tập thường kỳ |
| Backup báo Completed nhưng dữ liệu lỗi | Crash consistency, backup bị corrupt, app schema mismatch | Restore-to-new và kiểm tra integrity/business invariants |
| Cross-region vault không có điểm mong muốn | Replication lag/retention/archive limits | Xem replication status và backup time tại đích |
| Chi phí tăng sau diễn tập | ECS/RDS clone và snapshots chưa dọn | Cleanup theo quyền, giữ evidence và tránh xóa backup cần thiết |

## 17. Diễn tập phục hồi: chứng minh RTO/RPO bằng phép đo

### 17.1. Lịch kiểm thử

| Diễn tập | Tần suất mẫu | Mục đích |
| --- | --- | --- |
| Restore một OSS object/version | Hằng tháng | Chứng minh versioning và checksum |
| Restore file ECS sang instance mới | Hằng quý | Kiểm tra client, permission, recovery window |
| RDS PITR sang instance mới | Hằng quý | Đo RPO, thời gian provision và data validation |
| ACK PVC + manifests sang namespace test | Hằng quý | Đảm bảo Backup Center bảo vệ cả YAML và volume |
| ECS instance backup clone | Hằng quý/nửa năm | Kiểm tra boot/network/application |
| Full-system DR simulation ở region khác | Nửa năm/năm hoặc theo risk | Đo end-to-end RTO/RPO và thiếu dependencies |
| Failback rehearsal | Sau diễn tập DR lớn | Chứng minh ngăn split-brain và đồng bộ dữ liệu mới |

Tần suất chỉ là **mẫu**; các tổ chức có yêu cầu cao hơn phải tăng cường. Không diễn tập bằng cách xóa dữ liệu production khi thiếu kế hoạch bảo đảm.

### 17.2. Các mốc thời gian cần ghi

```text
T0  Incident detected
T1  Incident declared, scope + authority confirmed
T2  Recovery point selected and writers fenced
T3  Target network/identity/KMS ready
T4  Restore jobs completed
T5  Technical integrity checks passed
T6  Business validation passed
T7  Traffic cutover completed / service accepted
T8  New backup and monitoring enabled

Observed RTO = T7 - T0
Observed RPO = T0 - data timestamp restored consistently
Total data restore duration = T4 - T3
Business validation duration = T6 - T4
```

Lưu ý **RPO** dùng timestamp của dữ liệu có thể khôi phục nhất quán, không dùng giờ job backup kết thúc một cách mù quáng. Có thể có replication lag và ứng dụng ghi nhiều dữ liệu sau snapshot.

### 17.3. Evidence cho mỗi bài test

- Các backup job IDs, policy, retention, protected resources, volume types.
- Mốc UTC, vùng và instance IDs có quyền hạn; Git SHA và image digest.
- Checksums, row counts, sampling logic, business tests và reconciliation report.
- KMS/RAM access checks, cloud network checks, trạng thái restore job.
- Lỗi gặp và thời gian giải quyết, chi phí phát sinh.
- Kết luận RTO/RPO đạt/chưa đạt và **action items có owner/deadline**.

Một kiểm tra `Backup job succeeded` **không thể thay** bằng chứng đã thật sự phục hồi vào môi trường thử và ứng dụng xử lý dữ liệu đúng.

## 18. Bài thực hành theo hai mức phục hồi

### Phần A — thiết kế

1. Vẽ dependency graph cho Java `order-api` gồm VPC, ECS/ACK, RDS MySQL, OSS, RAM/KMS, ACR, DNS/ALB và event queue.
2. Xác định RTO/RPO mục tiêu theo nhóm thành phần và **toàn hệ thống**.
3. Chỉ định backup mechanism và recovery point catalog với owner/retention/region.
4. Giải thích khi nào chọn restore-to-new, khi nào bắt buộc in-place và ai được phê duyệt.

### Phần B — khôi phục thành phần: OSS

1. Trong **bucket lab private có versioning bật từ trước**, tải lên một file text với checksum.
2. Ghi đè bằng nội dung mới; tìm version ID của bản cũ.
3. Restore bản cũ vào **key mới**, đọc lại và so checksum.
4. Khi đã xác minh, thử sao chép version cũ để trở thành current version trong môi trường test.
5. Ghi tác động của lifecycle/retention và quyền RAM, tuyệt đối không permanent-delete version cần giữ.

### Phần C — khôi phục thành phần: RDS hoặc giả lập

1. Tạo bảng nhỏ trong RDS MySQL **staging** hoặc dataset giả lập với các rows có business IDs.
2. Xác minh có backup gốc và log backup/PITR được cấp phép; ghi timestamp transaction.
3. Thực hiện **restore-to-new** tại thời điểm trước khi sửa/xóa dữ liệu ở lab (nếu engine/edition hỗ trợ).
4. Chạy các câu SQL chỉ đọc, so kết quả với baseline và giải thích cách merge dữ liệu mới.
5. Không thực hiện full rollback production; nếu chưa có quyền, mô tả plan và đánh dấu kết quả “mô phỏng”.

### Phần D — ECS/ACK

1. Chọn Cloud Backup ECS instance/disk hoặc ACK Backup Center theo workload lab.
2. Tạo backup mới, ghi job ID, consistency mode và protected volumes.
3. Clone/restore sang instance/namespace mới; kiểm tra OS/app hoặc PVC data.
4. Đối chiếu đúng volume được phục hồi, permissions, network và application health.
5. Ghi thời gian restore và chi phí resource phát sinh trong diễn tập.

### Phần E — full-system DR tabletop

1. Giả lập **region outage** vào thời điểm T0.
2. Liệt kê thứ tự phục hồi identity/network/data/workloads/routing.
3. Chọn recovery points cho RDS và OSS sao cho row DB ↔ object version nhất quán.
4. Tính RPO thực tế từ **thời gian dữ liệu**, ghi RTO theo từng mốc T0–T8.
5. Mô tả fencing producers/consumers, khôi phục KMS/Secrets, chuyển DNS/ALB và failback.
6. Chạy kiểm chứng bằng checklist; ghi những phần không thể khôi phục chỉ nhờ bản backup sẵn có.

**Tiêu chí đạt:** phân biệt được toàn hệ thống và từng thành phần theo blast radius; chọn đúng recovery point, biết backup nào có thể ghi đè dữ liệu; nêu được sự khác nhau giữa ECS instance/file/disk, RDS PITR, OSS versioning và ACK volume backup; có business validation, quyền, KMS, cross-region constraints, chống message replay và bằng chứng đo RTO/RPO.

## 19. Câu hỏi ôn tập

1. Vì sao xóa một object OSS không nên dẫn đến rollback toàn bộ RDS và ECS?
2. Nếu ECS direct restore từ 10:20 lúc 10:30, điều gì xảy ra với dữ liệu ghi từ 10:20 đến 10:30?
3. Khác biệt giữa clone disk ECS và restore in-place là gì?
4. Vì sao crash-consistent snapshot chưa đủ đảm bảo một database Java/MySQL đang ghi giao dịch sẽ khôi phục nhất quán?
5. RDS MySQL PITR cần những loại backup nào, và nên chọn thời điểm nào trước một `DROP TABLE` nhầm?
6. Versioning OSS có phục hồi được version đã bị permanent-delete hay không?
7. Vì sao bật CRR không tự bảo đảm backup chống thao tác xóa hoặc ransomware?
8. ACK Backup Center sao lưu YAML qua Velero có đồng nghĩa dữ liệu PVC cũng đã được backup không?
9. Điều gì có thể xảy ra khi hai vùng cùng khởi chạy consumers của một queue sau failover?
10. Tại sao GitOps revert Deployment không khôi phục dữ liệu DB/OSS đã bị thay?
11. Nếu thiếu KMS key hoặc quyền RAM ở vùng DR, điều gì xảy ra với ciphertext backup?
12. RTO/RPO mục tiêu khác RTO/RPO đo được khi diễn tập ở những điểm nào?
13. Tại sao phải lập backup mới và bật monitoring tại môi trường DR ngay sau cutover?
14. Những điều kiện nào khiến cần chọn **full-system recovery** thay vì restore một component?

## 20. Tài liệu tham khảo chính thức

- [Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview): bảo vệ file, disk, instance và database trên ECS.
- [Cloud Backup — Back up an ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): backup policy, consistency và giới hạn local disk.
- [Cloud Backup — Restore an ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-an-ecs-instance): restore in-place/clone và dữ liệu bị ghi đè sau backup point.
- [Cloud Backup — Restore a disk](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-a-disk): rollback disk và clone disk riêng.
- [Cloud Backup — Restore files to ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-files-to-an-ecs-instance): source/target instances và backup client.
- [ECS — Manually create a disk snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot): crash-consistent và snapshot policy.
- [ECS — Create application-consistent snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-application-consistent-snapshots-in-the-ecs-console/): flush/quiesce và giới hạn.
- [RDS MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance): khôi phục từ backup sang RDS instance mới.
- [RDS MySQL — Log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature): binlog và PITR.
- [RDS MySQL — Restoration methods](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restoration-1/): toàn bộ DB, table/database, thời điểm và giới hạn.
- [OSS — Versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/): lịch sử object khi ghi đè/xóa.
- [OSS — Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket): copy historical version, delete markers và permanent deletion.
- [OSS — Scheduled backup](https://www.alibabacloud.com/help/en/oss/user-guide/configure-scheduled-backup): Cloud Backup OSS, storage class/ACL limitations.
- [OSS — Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview): versioning, replication và bảo vệ dữ liệu.
- [ACK — Backup Center overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/backup-center-overview/): Velero YAML, disk snapshots, Cloud Backup volume và cross-region.
- [ACK — Back up and restore applications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster): điều kiện, migrate-controller, CSI và thao tác.
- [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup): replication target vault, hỗ trợ dữ liệu và ràng buộc retention.

*Tài liệu biên soạn cho module `CLOUD_PROVIDERS_ALIBABA` và đối chiếu nguồn Alibaba Cloud đến **29/11/2026**. Các tính năng, region, edition, billing, instance types, storage classes và khả năng phục hồi cụ thể thay đổi theo cấu hình thực tế; trước khi làm trong production cần đọc hướng dẫn hiện hành và kiểm tra bằng một lần restore thử. Đây là bước viết knowledge; vòng Content QA học thuật ở bước tiếp theo của quy trình.*

