# Cloud Backup và lập chính sách bảo vệ workload

## 1. Vì sao cần chính sách bảo vệ workload?

Một ứng dụng trên **Alibaba Cloud** có thể hoạt động qua nhiều lớp: API Spring Boot trên ECS hoặc Container Service for Kubernetes (ACK), ApsaraDB RDS lưu giao dịch, Object Storage Service (OSS) lưu hóa đơn, Apsara File Storage NAS lưu tệp chia sẻ và EventBridge/Message Queue xử lý tác vụ nền. Khi xảy ra xóa nhầm, mã độc, lỗi cập nhật ứng dụng, hỏng dữ liệu hoặc sự cố region, việc tạo lại máy chủ chỉ là một phần nhỏ của phục hồi. Dữ liệu, quyền truy cập, cấu hình và thứ tự khởi động dịch vụ đều cần được bảo vệ.

**Cloud Backup** là dịch vụ sao lưu, khôi phục và quản lý vòng đời bản sao lưu do Alibaba Cloud cung cấp. Dịch vụ hỗ trợ nhiều nguồn dữ liệu trên cloud và tại chỗ, với các tính năng như lịch sao lưu, retention, backup vault, backup replication, mã hóa, immutable backup và khôi phục theo recovery point. Tính năng cụ thể thay đổi theo loại nguồn dữ liệu và region.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học đang thiết kế hạ tầng an toàn, mở rộng, giám sát được và kiểm soát chi phí. Bài thuộc chương **Sao lưu và khôi phục**, tập trung vào khả năng xây dựng **chính sách bảo vệ workload**, thay vì chỉ bật một tác vụ backup.

Sau bài học, người học có thể:

- Phân loại dữ liệu và xác định **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)** cho từng workload.
- Chọn cơ chế sao lưu thích hợp cho **ECS instance, ECS files, OSS, NAS, Tablestore, database trên ECS, ACK** và phân biệt với backup riêng của RDS.
- Thiết kế backup policy: nguồn, tần suất, thời gian bắt đầu, retention, special retention, archive, replication, bảo mật và người sở hữu.
- Hiểu sự khác nhau giữa **backup vault** và **snapshot của ECS instance**; không nhầm snapshot với một bản sao độc lập ở region khác.
- Giới hạn quyền RAM, dùng mã hóa/KMS và immutable backup đúng mục đích.
- Thiết kế **restore drill**, kiểm tra tính nhất quán dữ liệu và đo RPO/RTO thực tế.
- Theo dõi job, phát hiện tài nguyên chưa được bảo vệ, xử lý lỗi và tối ưu chi phí lưu trữ.

## 2. Định nghĩa mục tiêu khôi phục trước khi chọn dịch vụ

### 2.1. RPO và RTO là hai cam kết khác nhau

**RPO** mô tả mức mất dữ liệu tối đa có thể chấp nhận, đo bằng khoảng thời gian từ điểm phục hồi cuối cùng có thể dùng đến thời điểm xảy ra sự cố. **RTO** mô tả thời gian tối đa chấp nhận để khôi phục dịch vụ về mức hoạt động đã xác định.

Ví dụ hệ thống bán hàng có:

| Workload / dữ liệu | RPO mục tiêu (giả định) | RTO mục tiêu (giả định) | Ý nghĩa |
| --- | --- | --- | --- |
| MySQL đơn hàng | 15 phút | 60 phút | Không được mất quá 15 phút dữ liệu, cần giao dịch trở lại trong 1 giờ |
| Hóa đơn PDF trên OSS | 4 giờ | 4 giờ | Có thể tạo lại hóa đơn mới hơn 4 giờ từ nguồn khác nếu quy trình cho phép |
| Dữ liệu chia sẻ trên NAS | 24 giờ | 8 giờ | Chấp nhận điểm khôi phục từ ngày trước, phục hồi chậm hơn |
| ECS chứa mã ứng dụng | 24 giờ | 2 giờ | Code/config có thể tái triển khai, còn dữ liệu cục bộ phải xét riêng |
| Môi trường dev dùng dữ liệu tổng hợp | 48 giờ | 24 giờ | Ưu tiên chi phí thấp hơn production |

Các số liệu trong bảng là **yêu cầu kinh doanh minh họa**, không phải RPO/RTO mặc định do Cloud Backup cam kết.

Nếu chỉ sao lưu **mỗi 24 giờ**, workload thông thường không thể kỳ vọng RPO 15 phút chỉ từ chính sách đó. Nhưng đặt lịch mỗi 15 phút cũng **không tự động đảm bảo RPO 15 phút**: job có thời gian chạy, có thể thất bại, bị bỏ qua nếu job trước còn chạy, dữ liệu cuối cùng có thể chưa nhất quán và replication off-site là bất đồng bộ.

~~~text
07:00         07:15         07:30         07:35
|-------------|-------------|-------------X  Sự cố
 Bản backup    Backup chạy    Job chờ/lỗi
 hoàn tất      nhưng chưa có
               điểm hợp lệ

Recovery point mới nhất dùng được: 07:00
RPO thực tế theo thời gian: 35 phút
~~~

**RTO** bao gồm phát hiện sự cố, quyết định khôi phục, cấp quyền, lấy dữ liệu từ Standard/Archive, restore, kiểm tra tính đúng đắn và đưa lưu lượng trở lại. Một job "restore completed" không đồng nghĩa hệ thống nghiệp vụ đã đạt RTO.

### 2.2. Workload criticality và yêu cầu lưu giữ

Trước khi lập policy, phân loại:

- **Mức quan trọng:** doanh thu trực tiếp, hệ thống hỗ trợ, test/dev, dữ liệu chỉ có thể tái tạo.
- **Độ thay đổi:** dữ liệu tăng nhanh, ít thay đổi, có thể tái tạo từ nguồn chính hay không.
- **Tính nhất quán:** snapshot của disk có đủ hay cần database-aware backup, transaction log, điểm nhất quán ứng dụng.
- **Phạm vi sự cố cần chống chịu:** xóa một file, lỗi một ECS, lỗi account, ransomware hay mất cả region.
- **Lưu giữ theo nghiệp vụ/pháp lý:** phải giữ bao lâu, ai cho phép xóa, có cần immutable/WORM hay không.
- **Vị trí dữ liệu và quyền truy cập:** backup nằm region nào, có được replicate ra ngoài không, ai có quyền khôi phục.
- **Chi phí/hiệu năng:** dữ liệu cần đọc nhanh để restore hay có thể chờ khôi phục từ Archive.

**Một chính sách chung cho mọi workload thường không phù hợp.** Giao dịch nhạy cảm cần recovery point dày và kiểm tra dữ liệu; môi trường lab có thể chỉ cần nightly backup hoặc cơ chế tái dựng IaC.

## 3. Cloud Backup gồm những thành phần nào?

### 3.1. Backup source, client, plan, policy và vault

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Backup source** | Nguồn dữ liệu cần bảo vệ | File của ECS, bucket OSS, NAS, Tablestore, database trên ECS |
| **Backup client** | Phần mềm thu thập và phục hồi dữ liệu ở một số loại nguồn | Client trên ECS để backup file/database |
| **Backup policy** | Quy tắc chung về lịch, retention và các khả năng bảo vệ bổ sung | Backup hằng ngày, giữ 30 ngày, cross-region nếu có |
| **Backup plan/association** | Gắn một nguồn dữ liệu với chính sách hoặc cấu hình bảo vệ | Bucket hóa đơn gắn policy `invoice-daily` |
| **Recovery point** | Điểm dữ liệu có thể dùng để restore theo job đã hoàn tất | Bản sao tối 23:00 ngày 28/11 |
| **Backup vault** | Kho Cloud Backup chứa dữ liệu sao lưu theo loại nguồn; có Standard/Archive | General Backup Vault dùng cho ECS file/OSS/NAS |
| **Replication target/mirror vault** | Bản sao vault ở region khác theo tính năng tương ứng | Vault phục hồi khi region nguồn không khả dụng |
| **Restore job** | Công việc đưa dữ liệu từ recovery point về nguồn hoặc đích khác | Restore thư mục sang ECS mới |

Đối với đa số file/object/database backup, dữ liệu đi vào **backup vault** phù hợp với loại nguồn. Riêng **ECS instance backup (toàn bộ instance)** hiện dựa trên **snapshot cloud disk của ECS**, và **không yêu cầu tạo backup vault**; storage/snapshot và replication được tính theo chính sách của loại hình này. Không dùng kết luận về vault để suy ra hành vi của instance snapshots.

~~~mermaid
flowchart LR
  SRC["ECS files / OSS / NAS / CPFS"]
  TAB["Tablestore"]
  DB["MySQL / Oracle / SQL Server trên ECS"]
  ACK["Ứng dụng ACK / PV"]
  ECSP["Toàn bộ ECS instance"]
  POLICY["Cloud Backup Policy Center<br/>(cho nguồn được hỗ trợ)"]
  V1[("General / specific backup vault")]
  V2[("Database backup vault")]
  V3[("Container backup vault")]
  VT[("Tablestore backup vault")]
  SNAP[("ECS snapshot / snapshot group")]
  REMOTE[("Mirror vault hoặc snapshot region khác")]
  RESTORE["Restore / recovery drill"]
  SRC -->|"plan + policy được hỗ trợ"| POLICY
  POLICY --> V1
  TAB -->|"plan + policy được hỗ trợ"| POLICY
  POLICY --> VT
  DB -->|"DB backup workflow"| V2
  ACK -->|"ACK application backup / Cloud Backup integration"| V3
  ECSP -->|"instance backup policy"| SNAP
  V1 -.->|"replication theo hỗ trợ"| REMOTE
  SNAP -.->|"snapshot cross-region replication"| REMOTE
  V1 --> RESTORE
  V2 --> RESTORE
  V3 --> RESTORE
  VT --> RESTORE
  SNAP --> RESTORE
~~~

Sơ đồ **khái niệm**: backup ACK có **container backup vault** và thao tác quản lý từ ACK console, trong khi Tablestore dùng loại vault tương ứng. Không có nghĩa mọi loại backup đều được cấu hình qua Policy Center hoặc hỗ trợ cross-region replication. Các loại vault/nguồn có giới hạn khác nhau; cần kiểm tra tính năng thực tế trước khi triển khai.

### 3.2. Các kiểu backup

- **Full backup:** đọc toàn bộ dữ liệu để tạo điểm nền; thường nặng hơn lần đầu.
- **Incremental backup:** lưu phần đã thay đổi từ lần trước; tần suất cao hơn nhưng cần quan tâm chuỗi dependency nếu công nghệ không tổng hợp recovery point.
- **Incremental-forever:** lần đầu full, các lần sau chỉ gửi dữ liệu thay đổi, Cloud Backup tổng hợp các điểm khôi phục như full point theo loại nguồn hỗ trợ (ví dụ OSS/NAS).
- **Application-consistent backup:** dữ liệu ở trạng thái phù hợp với ứng dụng/transaction; khác **crash-consistent** snapshot vốn thường tương tự trạng thái disk khi máy mất điện bất ngờ.
- **PITR/transaction-log backup:** phù hợp database cần khôi phục gần một thời điểm cụ thể, **chỉ khi** sản phẩm/loại DB và cấu hình thực tế hỗ trợ.

Không đặt tên file hoặc bản snapshot là "application-consistent" nếu chưa có cơ chế quiesce, transaction coordination hay kết quả kiểm chứng phù hợp.

## 4. Chọn cơ chế bảo vệ theo workload Alibaba Cloud

| Workload | Cách bảo vệ liên quan | Khả năng/giới hạn cần đánh giá |
| --- | --- | --- |
| **ECS nguyên instance** | Cloud Backup **ECS Instance Backup** (snapshot) | Snapshot disk, consistency group tùy hỗ trợ; **không sao lưu local disk**; không dùng backup vault |
| **File trên ECS** | ECS File Backup Essential / Standard | Essential có lịch cố định; Standard hỗ trợ policy tùy chỉnh, đường dẫn, băng thông và các tính năng enterprise |
| **Database tự quản trên ECS** | Cloud Backup ECS Database Backup | MySQL, Oracle, SQL Server; cần đăng ký/precheck, account DB và quyền backup; restore thử |
| **OSS bucket/object** | Cloud Backup OSS Backup | Cấu hình bucket/prefix, backup plan; không thay thế OSS versioning hay kiểm soát truy cập |
| **File Storage NAS / CPFS** | Cloud Backup theo loại file system | Chọn file system/đường dẫn, quyền và loại dữ liệu, client nếu yêu cầu |
| **Tablestore** | Cloud Backup Tablestore Backup | Chọn bảng, lịch full/incremental hỗ trợ; kiểm tra cấu hình theo policy |
| **ACK stateful workload** | ACK application backup và Cloud Backup integration | Backup manifest ứng dụng, PV theo loại storage; thao tác backup/restore chủ yếu trong **ACK console**, Cloud Backup console hiển thị dữ liệu container backup |
| **ApsaraDB RDS managed database** | **Cơ chế backup/PITR của RDS**, và đánh giá DBS nếu có yêu cầu thêm | Không nhầm với ECS Database Backup cho MySQL/Oracle/SQL Server **tự quản trên ECS** |
| **Function Compute / Event-driven** | Bảo vệ OSS/RDS/NAS/Tablestore và lưu cấu hình trong IaC/Git | Function code, env, trigger, secret cần có quy trình tái triển khai; không mặc định "backup Function Compute instance" |
| **VMware/on-premises** | Cloud Backup VM/file/database theo connector phù hợp | Bandwidth, client, network, encryption, retention và time-to-restore |

### 4.1. ECS Instance Backup và disk snapshot

Cloud Backup tạo bản snapshot của cloud disk, tùy instance/disk mà có thể tạo **consistent snapshot group** và dùng application-consistent snapshot khi cấu hình và loại disk đáp ứng yêu cầu. Với instance chỉ dùng ESSD theo loại hỗ trợ, service có cơ chế nhất quán phù hợp; với cấu hình khác có thể chỉ tạo crash-consistent snapshot trên từng disk. Cần đọc kết quả snapshot thực, không giả định đa disk luôn nhất quán transaction.

Các điểm cần chú ý:

1. **Local disk không được ECS Instance Backup bảo vệ.** File/databases trên local disk cần kế hoạch backup riêng.
2. Có thể lựa chọn bảo vệ tất cả disk hiện tại và disk gắn trong tương lai; khi không bảo vệ tất cả, phải theo dõi disk mới để tránh lỗ hổng.
3. Khi dùng ECS snapshot native đồng thời với Cloud Backup instance snapshot trên cùng disk, có thể phát sinh xung đột lịch; nên chọn quy trình sở hữu chính và kiểm chứng.
4. ECS instance backup tính phí sử dụng phần mềm Cloud Backup và storage snapshot ECS; cross-region replication có thể thêm phí network và snapshot tại đích.
5. **Instance backups không dùng chung general backup vault** như ECS file/OSS/NAS.

### 4.2. ECS File Backup: Essential hay Standard?

Theo mô tả dịch vụ năm 2026:

- **Essential Edition** phù hợp bảo vệ file đơn giản, lịch **một lần mỗi ngày**, giữ **30 ngày**, ít tùy chỉnh và không có đầy đủ khả năng enterprise.
- **Standard/Advanced Edition** cho cấu hình source paths, lịch, retention, mã hóa/vault, cross-region và các tùy chọn khác theo phạm vi hỗ trợ.

Nếu yêu cầu business là RPO dưới 24 giờ, chính sách 1 lần/ngày của Essential **không đáp ứng trực tiếp**. Với các thư mục ứng dụng, phải xác định tập dữ liệu cần backup, file lock, symlink, ACL, quyền truy cập và dữ liệu nhạy cảm trong đường dẫn.

### 4.3. OSS, NAS và database

**OSS:** backup data object từ bucket/prefix được chọn, có thể dùng policy ở region hỗ trợ. Dữ liệu object thay đổi giữa hai lần backup vẫn có thể mất nếu sự cố xảy ra trước backup tiếp theo. Với bucket dùng versioning/retention/WORM, phải thiết kế cả cơ chế đó và Cloud Backup, không giả định chúng thay thế nhau. Khi có rất nhiều object, việc quét và tạo recovery point cần đo thời gian thực.

**NAS/CPFS:** chọn file system và đường dẫn cần bảo vệ, bảo đảm backup client/service role đọc được dữ liệu. Nếu workload tạo file liên tục hoặc file lớn, đánh giá sự nhất quán giữa metadata và payload. Đo thời gian restore toàn bộ thư mục chứ không chỉ một file nhỏ.

**Database trên ECS:** cần **precheck**, credential DB được bảo vệ, chọn full/incremental/real-time theo loại nguồn, quan tâm transaction log và kiểm thử khôi phục có tính nhất quán. Với một database chạy **trong container**, tính năng ECS Database Backup theo tài liệu có giới hạn; cân nhắc cơ chế database-native backup/ACK phù hợp thay vì giả định agent sẽ hỗ trợ.

### 4.4. ACK và giới hạn dữ liệu container

ACK có tính năng **application backup** gồm định nghĩa workload và dữ liệu persistent volume theo công nghệ phù hợp; tài liệu về **Cloud Backup Container Backup** chủ yếu mô tả backup cho **OSS/NAS PV** và cho phép xem trạng thái tại Cloud Backup console, trong khi thao tác backup/restore nằm ở **ACK console**. Với **disk snapshot backup**, dùng tính năng ACK tương ứng tùy Kubernetes/CSI version.

Phải kiểm kê:

- Kubernetes resource YAML/Helm values, Secret và ConfigMap (lưu bí mật riêng), service account/RAM role.
- PVC/PV và **storage type**, reclaim policy, volume snapshot support, consistency.
- RDS/OSS/NAS bên ngoài cluster nhưng được ứng dụng phụ thuộc.
- Ingress/ALB, DNS, event triggers, network policy và thứ tự restore.

Backup một Pod hoặc Deployment manifest **không tự bảo vệ database bên ngoài**; backup volume **không tự tạo lại đúng quyền IAM/secret/KMS**.

## 5. Thiết kế backup policy trong Policy Center

### 5.1. Policy khác nguồn và job

Cloud Backup **Policy Center** cho phép định nghĩa lịch, retention và các tùy chọn bảo vệ rồi **gắn policy với nhiều nguồn dữ liệu** thuộc loại được hỗ trợ. Tài liệu cập nhật tháng 10/2026 giới hạn Policy Center cho **ECS File Backup, ECS Instance Backup, OSS, Alibaba Cloud NAS, on-premises NAS, Tablestore, CPFS và local file backup** tại **những region có hỗ trợ**. Các loại nguồn như ECS Database Backup hoặc ACK container backup có workflow/chính sách riêng; không cố gắn một policy chung khi sản phẩm không hỗ trợ.

Chính sách có hai nhóm:

- **General Backup Policy**: nguồn dạng file/object/NAS/Tablestore/CPFS, ghi vào backup vault thích hợp.
- **ECS Instance Backup Policy**: chỉ dành cho ECS instance backup, dữ liệu backup dựa trên snapshot; không ghi vào backup vault của general policy và **không cho retention vĩnh viễn**.

Một **policy** có thể gắn với nhiều nguồn (cùng kiểu được phép), nhưng từng ECS instance chỉ có thể gắn **một** backup policy. Khi đổi policy, cần xác minh nguồn nào đang được liên kết và các job được tạo theo lịch mới.

### 5.2. Các trường quan trọng khi tạo chính sách

| Nhóm | Trường/ý nghĩa | Điều cần kiểm chứng |
| --- | --- | --- |
| **Identity** | Policy name, policy type, owner, account, region | Tên không gây nhầm dev/prod; chọn đúng policy type |
| **Execution Plan** | Backup frequency (hourly/daily/weekly/monthly), first execution time, interval | Múi giờ, xung đột với batch/tải, băng thông và độ dài job |
| **Lifecycle** | Retention period tính từ thời điểm backup hoàn tất | Giữ đủ nhu cầu pháp lý/khôi phục, không gây chi phí quá cao |
| **Special Retention** | Giữ lâu hơn cho backup đầu tuần/tháng/năm | Không coi tất cả backup đều có retention dài |
| **Keep At Least One Backup** | Giữ ít nhất một recovery point theo khả năng policy | Không để không còn bản khôi phục, theo dõi chi phí lưu giữ lâu |
| **Auto Archive** | Số ngày ở Standard rồi chuyển sang Archive | Đáp ứng thời gian restore; có giới hạn lưu tối thiểu Archive |
| **Backup Vault** | Vault hoặc auto-create, encryption method | Cloud Backup-managed hay KMS; quyền key/decrypt và key lifecycle |
| **Cross-region** | Destination region/replica vault, retention đích | Replication bất đồng bộ; giới hạn loại nguồn/vault, network và phí |
| **Data Security** | Backup Lock/immutable backup, virus detection theo loại nguồn | Khóa backup không thể tắt; virus scan không hỗ trợ mọi loại backup |
| **Associated Resources** | Nguồn tài nguyên cụ thể hoặc resource tags theo loại được hỗ trợ | Tag/association đúng account, không bỏ sót resource mới |

**Giới hạn cụ thể cần nhớ:**

- Job trước còn chạy khi tới lịch mới có thể làm **job tiếp theo bị bỏ qua** và chờ lịch kế tiếp. Tần suất "mỗi giờ" không bảo đảm có 24 recovery point mỗi ngày.
- Khi sửa một policy, cấu hình mới thường có hiệu lực từ **lần chạy backup tiếp theo**, không tự tạo lại các recovery point cũ.
- Auto Archive chỉ dùng cho các nguồn được hỗ trợ. Theo chính sách hiện hành, khi chuyển sang **Archive tier**, dữ liệu phải giữ ở Archive **ít nhất 60 ngày**; vì thế tổng retention phải đủ dài (ví dụ 30 ngày Standard + 60 ngày Archive = ít nhất 90 ngày).
- **ECS Instance Backup Policy không dùng retention Permanent**, do giới hạn/quota snapshot; đặt retention cố định.
- **Tag association** chỉ hỗ trợ một số nguồn (ECS instance/file, OSS, NAS, Tablestore theo tài liệu). Không suy rằng mọi tài nguyên có tag đều tự động được bảo vệ.

### 5.3. Minh họa một chính sách (không phải mẫu API)

~~~yaml
# MÔ HÌNH HỌC TẬP, không phải YAML có thể nhập trực tiếp vào Cloud Backup.
policyName: shop-oss-prod-daily
policyType: GENERAL
account: prod-account-approved
region: ap-southeast-1
dataSources:
  - type: OSS
    bucket: shop-invoices-prod
    prefix: invoices/
execution:
  frequency: DAILY
  firstExecutionTime: "01:00 Asia/Ho_Chi_Minh"
  interval: "1 day"
retention:
  standardDays: 30
  archiveAfterDays: 30
  totalDays: 90
  keepAtLeastOne: true
  specialMonthly: "if required and supported"
security:
  vaultEncryption: KMS
  immutableBackup: "requires explicit approval"
crossRegion:
  enabled: "depends on region and vault type"
operations:
  owner: team-platform
  restoreTestCadence: quarterly
  alertOnJobFailure: true
~~~

Giá trị trên để **thảo luận quyết định chính sách**, không tạo hay sửa tài nguyên. Đặc biệt, việc chọn **Backup Lock** là hành động có tác động lâu dài không thể tắt sau khi bật, phải được duyệt theo retention và chi phí. Thời điểm thực thi thực tế cần cấu hình đúng timezone/kiểu giờ của console/Policy Center và kiểm tra preview của lịch.

### 5.4. Các bước cấu hình trên console

1. Xác minh **AccountId/RAM role** đang sử dụng, chọn đúng **region** trong Cloud Backup console.
2. Kiểm tra region có **Policy Center** và loại dữ liệu cần backup được hỗ trợ.
3. Chọn **Backup > Policy Center > Create Backup Policy**, chọn **Policy Type**.
4. Cấu hình schedule, first execution time, interval, retention và special retention nếu cần.
5. Chọn các tùy chọn **archive, vault encryption, backup lock, virus detection và replication** nếu phù hợp và được phê duyệt.
6. Gắn **data source** hoặc resource tags theo phạm vi loại nguồn được hỗ trợ, xác minh danh sách resource ID thực tế.
7. Chạy backup đầu tiên/`Execute Immediately` nếu phù hợp rồi đợi **job thành công**; kiểm tra recovery point thực sự xuất hiện.
8. Lập cảnh báo, owner, restore drill và kiểm tra backup coverage định kỳ.

**Chỉ "Create Policy" chưa tạo ra bảo vệ có ích** nếu không có nguồn liên kết, không có job thành công hoặc không thể phục hồi.

## 6. Ma trận chính sách theo mức quan trọng của workload

Các giá trị trong bảng **là phương án minh họa** để luyện thiết kế, không phải khuyến nghị áp dụng không điều chỉnh.

| Lớp bảo vệ | Workload | RPO mục tiêu | Lịch/retention gợi ý | Bảo vệ tăng cường |
| --- | --- | --- | --- | --- |
| **Gold** | Đơn hàng, dữ liệu khách hàng có giao dịch | ≤15 phút | DB-native/real-time log backup khi hỗ trợ, daily full/appropriate incrementals; retention theo quy định | KMS, khóa quyền xóa, điểm off-site, restore drill thường xuyên |
| **Silver** | Hóa đơn OSS, tài liệu nghiệp vụ, NAS dùng chung | 4–24 giờ | 4–24 giờ tùy runtime; 30–90 ngày, monthly/yearly special retention nếu cần | General vault, cross-region nơi được hỗ trợ, kiểm tra object restore |
| **Bronze** | ECS stateless, lab/test có dữ liệu tổng hợp | 24–48 giờ | Snapshot theo nhu cầu hoặc tái dựng IaC, retention ngắn | Template/code/secret được quản lý riêng, restore drill theo thay đổi lớn |

**Phải chứng minh mỗi công cụ đáp ứng RPO:** nếu backend database tự quản cần RPO 15 phút thì chỉ bật ECS instance snapshot hằng ngày là thiếu. Nếu business chấp nhận tái tạo file ứng dụng bằng image/IaC thì dùng snapshot dày cho root disk có thể không hiệu quả bằng bảo vệ dữ liệu stateful thật.

### 6.1. Ma trận yêu cầu cho một hệ thống thương mại điện tử

| Thành phần | Phục hồi từ đâu? | Dữ liệu/điều kiện kèm theo | Người sở hữu |
| --- | --- | --- | --- |
| API Spring Boot trên ACK | Container image + manifest/IaC + ACK application backup khi cần | DNS, ALB/Ingress, RAM role, secret, KMS và readiness | Platform/SRE |
| RDS managed MySQL | Cơ chế backup/PITR của RDS theo edition | Thời gian log, quyền restore, endpoint, transaction reconciliation | DBA |
| OSS hóa đơn | Cloud Backup OSS + OSS versioning nếu phù hợp | Prefix, version/retention, signed URL và quyền giải mã | App + storage owner |
| NAS tệp nội bộ | Cloud Backup NAS | File permission, mount point, dependency application | Platform/storage |
| ECS worker có file local | ECS File Backup hoặc snapshot disk phù hợp | Local disk không có trong ECS Instance Backup, cần kế hoạch riêng | Platform |
| Queue/event | Replay/DLQ, chính sách retention của queue, idempotent consumer | Không coi message queue được backup chỉ vì worker ECS được backup | Backend owner |
| Secret và key | Secret manager, KMS key governance, backup của cấu hình an toàn | Không đưa secret plaintext vào bản backup thử hoặc Git | Security |

## 7. Bảo vệ bản sao: mã hóa, quyền và immutable backup

### 7.1. Vault encryption và quyền truy cập

General backup vault có thể dùng mã hóa do **Cloud Backup quản lý** hoặc mã hóa dựa trên **KMS** theo cấu hình được hỗ trợ. Khi dùng KMS, phải quản lý key lifecycle, quyền decrypt của role phục hồi, chính sách xóa/disable và khả năng khôi phục khi account gặp sự cố. **Backup đã mã hóa nhưng mất khóa giải mã thì có thể không phục hồi được.**

Thiết kế tối thiểu:

- **Backup operator:** được tạo policy/backup job trong phạm vi cần thiết, không mặc định có quyền xóa vault hoặc thay quyền KMS.
- **Restore operator:** có quyền đọc recovery point và restore đến môi trường đã được duyệt; tránh quyền ghi đè production rộng.
- **Security admin:** quản trị key policy, IAM và các cơ chế chống xóa; không cần đọc plaintext dữ liệu nghiệp vụ.
- **Auditor:** được xem trạng thái job, thay đổi cấu hình và audit log; không có quyền xóa hoặc restore dữ liệu nhạy cảm.
- **Break-glass:** quyền khẩn cấp có kiểm soát, thử định kỳ và lưu vết.

Quyền cloud backup, IAM của data source, quyền KMS và đường đích phục hồi đều phải được xem xét; một restore job có thể lỗi vì key, vault, resource ID, network hoặc role không còn hiệu lực.

### 7.2. Immutable backup và Backup Lock

**Immutable Backup/Backup Lock** dựa trên nguyên tắc **WORM (write once, read many)**: bản backup sau khi lưu không được sửa/xóa trước khi hết retention. Theo tài liệu Cloud Backup năm 2026:

- Khi **Backup Lock đã bật, không thể tắt**; trong thời hạn giữ, ngay cả principal có quyền cũng không thể xóa backup được bảo vệ.
- Backup sẽ được hệ thống xóa sau khi hết retention theo quy định của loại vault/policy.
- Nếu replication off-site được cấu hình, cần kiểm tra hiệu lực lock ở vault/backup đích.
- Hạn chế và vùng hỗ trợ khác nhau theo loại backup/vault. Cần xác minh trước khi bật ở production.

Không sử dụng Backup Lock để "sửa" thiết kế retention chưa rõ; khóa một policy có retention quá dài có thể giữ dữ liệu và chi phí lâu hơn cần thiết. Cần thử nghiệm bằng dữ liệu giả, có phê duyệt từ chủ dữ liệu và security.

### 7.3. Mã độc và ransomware

Cloud Backup hỗ trợ **backup point virus detection** cho một số nguồn (ví dụ ECS files, local files, OSS/NAS theo phiên bản được hỗ trợ). Việc quét phục vụ tìm dấu hiệu rủi ro nhưng không bảo đảm bản backup **sạch tuyệt đối**; trước khi restore production phải xem cảnh báo, chọn điểm đủ tin cậy và kiểm tra hệ thống đích.

Một bản backup "hôm qua" có thể đã chứa file mã hóa bởi ransomware bắt đầu tấn công hai ngày trước. Thiết kế retention và cách xác định **last known good recovery point** quan trọng không kém việc bật quét.

## 8. Replication khác với backup; cross-region khác với cross-account

### 8.1. Các lớp chống chịu sự cố

| Cơ chế | Bảo vệ được gì? | Không tự đảm bảo |
| --- | --- | --- |
| High Availability / failover | Giảm thời gian ngừng dịch vụ khi một node/zone lỗi | Không hoàn tác xóa nhầm hoặc dữ liệu bị mã hóa bởi ứng dụng |
| OSS versioning / DB logs | Truy xuất phiên bản hoặc điểm trong quá khứ tùy cấu hình | Không thay thế off-site backup trước hỏng region/account |
| Backup cùng region | Phục hồi khi file/disk/instance bị xóa hoặc hỏng | Khả năng restore nếu cả region không sẵn sàng |
| Cross-region backup | Có dữ liệu ở region khác | Không tự chuyển DNS, app, quyền IAM hoặc bảo đảm RPO bằng 0 |
| Cross-account backup | Tách quản trị/ủy quyền sao lưu theo account | Không mặc nhiên là một bản sao ở region độc lập |
| Immutable backup | Giảm nguy cơ backup bị xóa/sửa trong retention | Không ngăn kẻ tấn công dùng dữ liệu plaintext đã được phép đọc |

**Cross-region backup** với general vault sử dụng **mirror/replication target vault** theo điều kiện nguồn/vault, dữ liệu đồng bộ **bất đồng bộ**. Đối với **ECS Instance Backup**, replication là **snapshot cross-region** cấu hình trong policy thay vì tạo general vault. Một số vault type như database/container/archival hoặc trial vault có giới hạn replication; phải tra bảng hỗ trợ trước khi cam kết DR.

### 8.2. Độ trễ replication và RPO off-site

Giả sử:

~~~text
01:00  Backup hoàn tất tại region A
01:20  Replication của recovery point này hoàn tất ở region B
01:25  Region A gặp sự cố

Recovery point mới nhất tại region B: 01:00
Off-site RPO theo dữ liệu hợp lệ: 25 phút (giả định)
~~~

Trong thực tế, cần đo **replication lag thật**, nhất là khi dữ liệu lớn hoặc băng thông biến động. Nếu recovery point mới chưa xuất hiện ở region B, **không được lấy giờ tạo backup tại region A để báo RPO của DR**.

### 8.3. Tính khả dụng ở region đích

Sở hữu bản sao dữ liệu ở region B mới là điều kiện cần. Runbook còn phải có:

1. Region B có quota ECS/ACK/RDS/NAS và khả năng tạo resource tương ứng.
2. KMS key/secret/role/permission có thể sử dụng ở đích; không giả định key ID gốc giải mã được tại region khác.
3. IaC/network: VPC/vSwitch, route, SG, DNS, certificate và kết nối liên dịch vụ sẵn sàng.
4. Thứ tự phục hồi: dữ liệu → service dependencies → ứng dụng → ingress/traffic.
5. Dữ liệu kiểm tra và phương thức chuyển traffic có thể chạy thử độc lập với production.

## 9. Giám sát backup coverage, job và recovery point

Cloud Backup console có trang **Overview** và thống kê backup policies, vault capacity, job success/failed/running theo khoảng thời gian, số nguồn được bảo vệ theo loại và vùng. Nhưng **số nguồn hiện trên dashboard không tự chứng minh coverage đầy đủ**: nếu đội chưa đăng ký một database hoặc bucket mới, nó có thể không xuất hiện trong protected resources.

### 9.1. Chỉ số cần theo dõi

| Metric / sự kiện | Câu hỏi | Hành động |
| --- | --- | --- |
| **Protected source coverage** | Bao nhiêu workload bắt buộc đã có policy/plan? | So CMDB/Resource Center/inventory với protected list |
| **Last successful backup** | Recovery point cuối cùng hoàn tất khi nào? | Cảnh báo khi vượt ngưỡng tuổi recovery point |
| **Backup job failures/skips** | Có job lỗi, bị bỏ qua do job trước chạy lâu không? | Điều tra client, quyền, network, quota, schedule |
| **Recovery point count/age** | Có ít nhất một điểm khôi phục còn hợp lệ theo retention? | Kiểm tra Keep At Least One và lifecycle |
| **Restore success** | Bản sao có restore thật được không? | Lập lịch kiểm thử, đo checksum/data/SLI |
| **Vault storage/Archive usage** | Có tăng bất thường so với thay đổi dữ liệu? | Review retention, deduplication, archive cost |
| **Replication status/lag** | DR region đã nhận bản sao mới? | Cảnh báo khi backup đích quá cũ |
| **Policy/key changes** | Có thay schedule, vault, retention, RAM/KMS? | Audit, review theo change ticket |

Giám sát có thể dựa trên Cloud Backup console/job status, EventBridge/CloudMonitor và API/log được hỗ trợ. Mỗi loại nguồn có API/event khác nhau; cần kiểm tra khả năng subscription và thông tin thực tế thay vì giả định một tên metric chung cho mọi dịch vụ.

### 9.2. Công thức kiểm tra RPO của recovery point

~~~text
actualBackupAge = nowUtc - latestVerifiedSuccessfulRecoveryPointTimestamp

if noVerifiedRecoveryPoint:
    state = CRITICAL
else if actualBackupAge > RPO_TARGET:
    state = VIOLATION
else:
    state = WITHIN_TARGET
~~~

Đây là **kiểm tra tuổi điểm khôi phục**, chưa phản ánh transaction consistency hoặc replication ở region đích. Đối với dữ liệu đang thay đổi liên tục, phải bổ sung kiểm tra transaction/DB log; đối với DR, dùng **timestamp của điểm khôi phục ở đích**, không lấy timestamp của source.

### 9.3. Phân tích lỗi backup phổ biến

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy resource trong policy association | Sai account/region, loại nguồn chưa hỗ trợ hoặc thiếu quyền | Xác minh STS, region và scope hỗ trợ |
| Backup job lỗi khi chạy | Client offline, quyền bucket/DB sai, network, quota/bandwidth | Kiểm tra job log, precheck, policy quyền, kết nối |
| Recovery point không xuất hiện đúng lịch | Job trước chạy chưa xong, backup bị skip, schedule không đúng timezone | Đọc execution history, thời lượng job, điều chỉnh lịch |
| Disk mới trên ECS không được backup | Chỉ chọn disk cụ thể, không bật protect all disks | Rà soát disk mới và phạm vi backup policy |
| Không restore được do key | KMS key bị disable/xóa, role không có quyền decrypt | Kiểm tra key lifecycle/quyền, runbook khôi phục |
| Off-site RPO vượt ngưỡng | Replication bị chậm hoặc vault type không hỗ trợ | Kiểm tra trạng thái replication và giải pháp DR khác |
| Backup điểm có dấu hiệu độc hại | Dữ liệu nguồn đã bị tấn công trước backup | Chọn last known good point, quét/test trong môi trường cô lập |
| Phí tăng mạnh | Retention dài, backup interval dày, Archive retrieval, snapshot và cross-region | Phân tích cost theo nguồn/vault/region, tối ưu phù hợp RPO/RTO |

## 10. Restore drill: chứng minh sao lưu dùng được

**Backup success không đồng nghĩa recoverability.** Chỉ có một lần **khôi phục thực sự** mới cho biết bản sao có đọc được, giải mã được, không hỏng, đúng quyền và đủ thành phần để đưa workload trở lại.

### 10.1. Các cấp kiểm thử

| Cấp | Nội dung | Phạm vi xác minh |
| --- | --- | --- |
| **Level 1 — Metadata** | Liệt kê recovery point và trạng thái job | Có bản sao hợp lệ, đủ retention |
| **Level 2 — Sample restore** | Restore vài file/object hoặc bảng dữ liệu sang đích riêng | Quyền, dữ liệu mẫu, hash/checksum |
| **Level 3 — Workload restore** | Khôi phục đầy đủ DB/PV/files và chạy app | Schema, transaction, service dependency |
| **Level 4 — Region DR drill** | Restore từ bản sao tại region khác | Quota, KMS, VPC/DNS, traffic switch, đo RPO/RTO end-to-end |

Tần suất drill nên dựa vào criticality và thay đổi kiến trúc. Ví dụ Gold có thể chạy test khôi phục dữ liệu hằng tháng và diễn tập DR định kỳ; Silver theo quý; Bronze sau thay đổi lớn hoặc theo quý/nửa năm. Tần suất minh họa phải được chủ dịch vụ phê duyệt.

### 10.2. Quy trình restore tách khỏi production

1. **Chốt mục tiêu:** resource IDs, ứng dụng, dữ liệu cần restore, recovery point/time, đích cô lập và tiêu chí thành công.
2. **Chọn điểm khôi phục tin cậy:** so backup timestamp, retention, virus-detection result, cross-region lag và tính nhất quán.
3. **Kiểm tra điều kiện đích:** quota, storage/network, RAM role, KMS key và quyền, năng lực xử lý và khả năng phát sinh phí.
4. **Khôi phục dữ liệu vào đích riêng:** không ghi đè production nếu chỉ đang diễn tập; tài khoản, VPC và bucket test phải giới hạn truy cập.
5. **Khôi phục service dependencies:** database trước, tiếp theo worker/API, rồi ingress/DNS/traffic theo runbook.
6. **Kiểm tra kỹ thuật và nghiệp vụ:** checksum file, count record, schema, truy vấn quan trọng, quy trình tạo đơn hàng thử, kiểm tra idempotency.
7. **Đo RPO/RTO:** RPO đo từ dữ liệu cuối có thể phục hồi, RTO từ mốc khai báo sự cố tới khi SLI đạt mức phục vụ đã thống nhất.
8. **Dọn thử nghiệm có kiểm soát:** có plan và owner cho bản restore, tránh xóa nhầm backup gốc hoặc tài nguyên dùng chung.

### 10.3. Các kịch bản dễ bị đánh giá thiếu

- **Chỉ restore database mà không restore secrets:** ứng dụng không kết nối được.
- **Dữ liệu nằm trên local disk:** ECS Instance Backup không có bản sao local disk.
- **Restore dữ liệu trước upgrade nhưng API vẫn chạy schema mới:** incompatibility khiến giao dịch lỗi.
- **KMS key bị vô hiệu hóa:** ciphertext còn nhưng không giải mã được.
- **Archive tier:** cần thời gian/chi phí retrieval trước khi restore, có thể không đáp ứng RTO ngắn.
- **Đích DR thiếu quota:** không khởi tạo được ECS/RDS/ACK dù backup đã replicate.
- **Replicated data chưa có recovery point mới:** RPO off-site thực tế dài hơn kỳ vọng.
- **Queue/event đã được xử lý một phần:** replay sai cách làm trùng thông điệp/giao dịch.

## 11. Runbook mẫu: mất file hóa đơn và phục hồi từ Cloud Backup

**Giả định:** bucket `shop-invoices-prod` có các object hóa đơn theo prefix `invoices/`. OSS backup policy chạy hằng ngày và đã có điểm khôi phục hợp lệ. Một job lỗi xóa nhầm một nhóm object lúc 14:00.

### 11.1. Đánh giá và ra quyết định

~~~text
Incident: hóa đơn bị mất sau thao tác ứng dụng sai
Scope: bucket + prefix + object keys + tenant liên quan
Nguồn cần kiểm: OSS versioning nếu bật, Cloud Backup recovery points
RPO target: 24 giờ (giả định)
RTO target: 4 giờ (giả định)
Không được thực hiện: restore toàn bucket ghi đè dữ liệu mới chưa đánh giá
~~~

Kiểm tra xem OSS versioning có thể phục hồi trực tiếp object version bị xóa không; nếu không, chọn recovery point Cloud Backup gần nhất **trước khi lỗi xảy ra**. Phải xác minh prefix và object cần khôi phục, tránh overwrite phiên bản hóa đơn mới được tạo sau 14:00.

### 11.2. Kế hoạch thực hiện

1. **Preflight:** xác minh account/region, bucket owner, policy backup, backup job hoàn tất và tên object cần lấy.
2. **Ưu tiên restore sang bucket/prefix tạm** có IAM chặt để xác nhận data bằng checksum/metadata và kiểm tra nội dung đúng tenant.
3. **Đối chiếu bản gốc với dữ liệu mới:** chủ ứng dụng quyết định object nào cần sao lại production.
4. **Ghi nhận thao tác restore:** change ID, operator, recovery point ID, object key list, kết quả, thời gian.
5. **Kiểm tra ở ứng dụng:** API ký URL hóa đơn, phân quyền theo tenant, truy cập object, log lỗi và phản hồi của người dùng.
6. **Hậu kiểm:** sửa nguyên nhân xóa nhầm, bổ sung guardrail, đánh giá backup RPO và quy trình khôi phục.

Các bước là **runbook minh họa**, không mô tả một lệnh CLI xóa/restore có thể chạy nguyên xi. Tên thao tác cụ thể cần xác nhận theo console/SDK bản đang sử dụng.

### 11.3. Bảng bằng chứng sau restore

| Kiểm tra | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Recovery point | Hoàn tất trước thời điểm lỗi | Recovery point ID, timestamp, job status |
| Object restored | Đúng file hóa đơn được phép khôi phục | Key list, checksum/size, owner xác nhận |
| IAM | Tenant A không đọc được invoice của tenant B | Integration/API test |
| KMS | Role restore dùng đúng key và không cấp quyền rộng | Log access/Key policy |
| RPO | Khoảng mất dữ liệu trong ngưỡng được duyệt | Dữ liệu mới nhất được phục hồi |
| RTO | Người dùng truy cập lại được hóa đơn trong ngưỡng | Timestamps từ incident đến app SLI |

## 12. Chi phí và vòng đời lưu trữ

Cloud Backup có nhiều cấu phần tính phí: **dung lượng backup vault/Archive**, phần mềm hoặc client theo loại nguồn, job/đối tượng tùy sản phẩm, **snapshot ECS**, **replication traffic**, storage tại region đích, KMS và **Archive retrieval/khôi phục**. Chi phí chính xác phải tra bảng giá và điều kiện khu vực, không thể tính chỉ từ số GB ban đầu.

| Quyết định | Giảm chi phí theo cách nào? | Nguy cơ nếu tối ưu quá mức |
| --- | --- | --- |
| Tăng interval | Ít lần backup/công việc I/O hơn | RPO xấu đi |
| Giảm retention | Ít recovery point giữ lại | Không còn điểm trước thời điểm phát hiện lỗi |
| Special retention | Giữ mốc tuần/tháng/năm chọn lọc | Cần thiết kế đúng để không thiếu điểm mong muốn |
| Archive sau số ngày | Standard storage giảm | Restore chậm và có retrieval cost, giới hạn min 60 ngày ở Archive |
| Compression/dedup | Giảm dung lượng backup theo khả năng source | Không thay đổi mục tiêu consistency/RPO |
| Cross-region replication | Tăng khả năng DR | Thêm network/storage, off-site lag và workload ở đích |
| Immutable backup | Bảo vệ không xóa trước expiry | Không thể tắt, chi phí retention có thể tồn tại lâu |
| ECS File vs ECS Instance | Chỉ backup dữ liệu thực sự cần | Bỏ sót system state/local disk nếu thiết kế chưa đầy đủ |

Theo mô hình tăng trưởng, phải ước tính **dữ liệu thay đổi mỗi ngày**, số ngày retention, tỷ lệ nén/dedup thực tế, archive và replication. Sau triển khai, đo **dung lượng và chi phí hóa đơn thực** để điều chỉnh. Đặc biệt với backup vào trial vault, cần kiểm tra trạng thái hết hạn trial để không mất khả năng khôi phục.

## 13. Tổ chức vận hành và kiểm toán

### 13.1. Chính sách phải có owner và vòng đánh giá

Mỗi workload cần record tối thiểu:

~~~yaml
# MẪU QUẢN TRỊ (không phải cấu hình nhập trực tiếp vào Cloud Backup).
workloadId: order-service-prod
owner: team-order
accountId: ACCOUNT_ID_DA_XAC_MINH
region: ap-southeast-1
criticality: GOLD
dataSources:
  - managed-rds-mysql
  - oss-invoices
  - ack-persistent-volumes
rpo: "15 minutes for order DB; 4 hours for invoices"
rto: "60 minutes for order API"
backupPolicy:
  database: "RDS native backup/PITR according to RDS edition"
  oss: "Cloud Backup OSS policy"
  ack: "ACK application backup workflow"
crossRegion:
  required: true
  availabilityVerified: false
security:
  encryption: "KMS where supported"
  immutableBackupApproved: false
restoreDrill:
  cadence: quarterly
  latestResult: NOT_RUN
alarms:
  backupStaleness: true
  jobFailure: true
  replicationLag: true
~~~

Mẫu thể hiện chính sách **theo workload** có thể kết hợp nhiều dịch vụ, bởi một Policy Center backup policy không bao trùm RDS, ACK, IAM và dependency của ứng dụng. Các giá trị `false` hoặc `NOT_RUN` phải được xử lý trước khi khẳng định đã đáp ứng khả năng DR.

### 13.2. Checklist trước khi tuyên bố workload được bảo vệ

1. Có inventory đủ nguồn dữ liệu, bao gồm bucket/prefix, database, disk, PV, NAS và thành phần ngoài cloud.
2. Có RPO/RTO và retention được business/data owner duyệt.
3. Loại backup/policy đúng nguồn và region, backup plan association đúng resource ID.
4. Có ít nhất một **successful recovery point** được kiểm chứng; backup status đang hoạt động.
5. Encryption/KMS, RAM, vault lock/immutability và cross-region được cấu hình trong phạm vi cần thiết.
6. Monitoring/cảnh báo tuổi backup, failed jobs, skips, restore tests và replication lag hoạt động.
7. Có runbook phục hồi, người chịu trách nhiệm và bằng chứng **restore drill** gần nhất.
8. Có kiểm tra chi phí, lưu giữ pháp lý, ngày xem lại policy và quy trình xử lý thay đổi hạ tầng.

### 13.3. Khi nào phải đánh giá lại policy?

- Khi thêm database, bucket, disk, PV hoặc thay đổi tên/region/account của nguồn dữ liệu.
- Khi chuyển ECS sang ACK, thay storage class hoặc tái cấu trúc data flow.
- Khi SLO, dữ liệu khách hàng hoặc yêu cầu pháp lý thay đổi.
- Khi đổi KMS key, policy RAM, backup operator hoặc account DR.
- Khi backup job dài hơn khoảng lịch dẫn tới skip, retention thiếu, restore quá RTO.
- Sau lỗi khôi phục, ransomware, incident hoặc thay đổi phí lớn.

## 14. Thực hành: thiết kế chính sách bảo vệ một ứng dụng Alibaba Cloud

**Bối cảnh:** một hệ thống thương mại điện tử có:

- API và worker chạy trên ACK, dùng 3 replica ở nhiều node;
- ApsaraDB RDS MySQL lưu đơn hàng và thông tin thanh toán;
- OSS bucket lưu hóa đơn PDF, khoảng 2 triệu object, thay đổi hằng ngày;
- NAS chứa file báo cáo nội bộ;
- một ECS hỗ trợ xử lý batch có thư mục `/data/export`;
- một số job phát sự kiện qua Message Queue/EventBridge.

**Yêu cầu giả định:** RPO đơn hàng 15 phút, RTO khôi phục nghiệp vụ 1 giờ; RPO hóa đơn 4 giờ, RTO 4 giờ; dữ liệu báo cáo RPO 24 giờ và giữ ít nhất 90 ngày. Cần chịu được lỗi region và hạn chế ransomware.

### Nhiệm vụ 1 — Inventory và phân loại dữ liệu

Lập bảng resource ID, account/region, loại dữ liệu, tốc độ thay đổi, owner, IAM/KMS, RPO/RTO và mức độ quan trọng. Phân biệt database trên **RDS managed** với database **tự quản trên ECS**. Xác định dữ liệu nào là stateful trong ACK và nguồn nào có thể tái dựng từ image/IaC.

### Nhiệm vụ 2 — Chọn backup method

Ánh xạ từng nguồn tới **Cloud Backup General/Instance**, cơ chế RDS-native/PITR hoặc ACK application backup. Nêu rõ nguồn nào **không** thuộc Policy Center và vì sao; đánh giá local disk, PV và event replay.

### Nhiệm vụ 3 — Viết policy và ma trận retention

Cho từng nguồn được Policy Center hỗ trợ, ghi tên policy/type, lịch, region, retention, auto archive, special retention, vault encryption, replication và owner. Chọn **backup interval dựa trên RPO**, kiểm tra job duration/skip để tính tuổi recovery point thực.

### Nhiệm vụ 4 — Đề xuất bảo mật và DR

Thiết kế IAM tách backup/restore/audit, lựa chọn KMS, kiểm soát key lifecycle, quyết định Backup Lock với người duyệt, cross-region backup nếu được hỗ trợ, và IaC tái dựng app/network. Không khẳng định có cross-region backup cho mọi vault type.

### Nhiệm vụ 5 — Diễn tập restore

Chọn một object hóa đơn, một thư mục NAS và một recovery point dữ liệu DB. Phục hồi vào môi trường cô lập, xác minh checksum, transaction, quyền truy cập và thời gian thực. Xây dựng phương án DR nếu region nguồn không sẵn sàng.

### Nhiệm vụ 6 — Theo dõi và bàn giao

Tạo dashboard/checklist về source coverage, last successful backup, job failure, skipped jobs, retention, replication lag, restore result và monthly storage cost. Ghi người xử lý khi một nguồn mới không có backup policy.

**Sản phẩm cần nộp**:

| Artifact minh họa | Nội dung |
| --- | --- |
| `workload-inventory.md` | Danh sách nguồn, owner, account/region, dữ liệu và phụ thuộc |
| `backup-policy-matrix.md` | RPO/RTO, phương thức backup, lịch, retention, archive/replication |
| `security-controls.md` | IAM, KMS, immutable backup, phân tách quyền |
| `restore-runbook.md` | Quy trình recovery, restore đích cô lập, tiêu chí xác minh |
| `backup-monitoring.md` | Chỉ số và cảnh báo, người trực, lịch review |

Đây là tên các file **bàn giao minh họa trong bài tập**, không phải chỉ thị tạo file ngoài phạm vi bài học.

## 15. Câu hỏi tự kiểm tra và lỗi thiết kế thường gặp

**Câu hỏi:**

1. Một policy chạy mỗi 1 giờ nhưng job thường mất 75 phút. Tại sao RPO thực tế có thể lớn hơn 1 giờ?
2. Vì sao ECS Instance Backup không đủ bảo vệ dữ liệu nằm trên local disk?
3. Khác biệt giữa **General Backup Policy** và **ECS Instance Backup Policy** là gì?
4. Khi một backup vault dùng KMS key và key bị xóa, retention dài có còn giúp restore dữ liệu được không?
5. Tại sao mirror vault ở region B không đảm bảo business RTO nếu VPC/ACK/RDS và IAM chưa sẵn sàng?
6. Backup Lock có tắt được sau khi bật không? Cần quyết định điều gì trước khi kích hoạt?
7. Vì sao không được dùng ECS Database Backup để mặc định bảo vệ RDS managed MySQL?
8. Bạn đo **RPO thực tế** và **RTO thực tế** bằng những timestamp và bằng chứng nào?
9. Tại sao backup ACK manifest khác backup dữ liệu RDS nằm ngoài cluster?
10. Thế nào là một restore drill thành công nếu file đã khôi phục nhưng user vẫn nhận HTTP 403?

**Lỗi thường gặp:**

- Chỉ tạo policy trên console nhưng không gắn nguồn hoặc chưa có job backup thành công.
- Dựa vào tên policy `prod-daily` để suy RPO/region/permission đúng mà không kiểm tra lịch chạy thực.
- Tưởng snapshot ECS bảo vệ **local disk**, database consistency và mọi dependency.
- Tưởng bật Cloud Backup cho một ACK workload tự sao lưu RDS/OSS ngoài cluster.
- Dùng một lịch/retention chung cho dữ liệu kinh doanh, file thử nghiệm và dữ liệu cần lưu dài hạn.
- Coi HA/replication là bản backup chống xóa nhầm hoặc ransomware.
- Bật immutable backup trước khi duyệt retention, chi phí và loại dữ liệu.
- Dùng cross-region replication nhưng không theo dõi **RPO của bản sao đích**.
- Chỉ kiểm tra backup job thành công, không có **restore drill** và tiêu chí kiểm tra dữ liệu nghiệp vụ.
- Quên mật khẩu/KMS key, DNS, network, quota hoặc role của môi trường restore.
- Giảm retention để tiết kiệm chi phí mà không hỏi owner/legal/compliance.

## 16. Tài liệu tham khảo chính thức

Những tài liệu Alibaba Cloud dưới đây giúp xác minh hành vi theo region, phiên bản và loại nguồn dữ liệu; nên tra lại trước khi triển khai thực tế:

1. [Cloud Backup — What is Cloud Backup?](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-hbr).
2. [Cloud Backup — Basic concepts and vault types](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/basic-concepts).
3. [Cloud Backup — Vault types and storage tiers](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/storage-vault-types).
4. [Cloud Backup — Policy Center / Manage backup policies](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies).
5. [Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview).
6. [Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances).
7. [Cloud Backup — ECS file backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-file-backup-overview).
8. [Cloud Backup — ECS database backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-hosted-database-overview).
9. [Cloud Backup — OSS backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/oss-backup-overview).
10. [Cloud Backup — NAS backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-a-nas-file-system).
11. [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup).
12. [Cloud Backup — Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup).
13. [Cloud Backup — Overview and job statistics](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cloud-backup-overview).
14. [ACK — Back up and restore applications in a cluster](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/back-up-and-restore-applications-in-an-ack-cluster).
15. [Cloud Backup — ACK container backups](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/view-cluster-backups).
16. [Cloud Backup — Special retention periods](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/special-retention-periods-of-granular-recent-backups-with-long-term-sparse-retention).

**Kết quả mong đợi:** chính sách bảo vệ workload phải nối được **mục tiêu kinh doanh → phân loại dữ liệu → RPO/RTO → phương thức backup → policy/retention và bảo mật → recovery point đã kiểm chứng → restore drill và đo kết quả → giám sát/chi phí → owner**. Một workload chỉ nên được đánh dấu "đã bảo vệ" khi có **bằng chứng khôi phục dùng được** trong mục tiêu đã thống nhất.
