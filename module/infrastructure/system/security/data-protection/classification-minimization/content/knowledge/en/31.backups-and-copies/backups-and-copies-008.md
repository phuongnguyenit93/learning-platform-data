# Disaster recovery copy: bản sao phục hồi thảm họa an toàn trong vòng đời dữ liệu

## 1. Disaster recovery copy là gì?

**Disaster recovery copy (DR copy)** là bản sao dữ liệu và/hoặc trạng thái hệ thống được chuẩn bị để **khôi phục dịch vụ khi môi trường chính không thể tiếp tục hoạt động** do mất hạ tầng, lỗi vùng triển khai, phá hoại, tấn công mã hóa dữ liệu, sai cấu hình diện rộng hoặc sự kiện gián đoạn nghiêm trọng. Bản sao này có thể nằm ở **vùng khác, tài khoản bảo mật khác, kho backup có cách ly, storage ngoại tuyến hoặc môi trường dự phòng** tùy thiết kế.

Trong chương **Backup và bản sao**, cần hiểu DR copy không chỉ là “thêm một bản dữ liệu để an toàn”. Nó làm tăng **số nơi lưu giữ dữ liệu**, **khả năng giải mã**, **quyền truy cập**, **bề mặt tấn công** và **nguy cơ hồi sinh dữ liệu đã được xóa**. Vì vậy DR copy phải được quản trị cùng các chính sách **phân loại, tối thiểu hóa dữ liệu, giới hạn mục đích và chia sẻ, masking, retention, xóa, kiểm soát log/backup/test** trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**.

Ví dụ: nền tảng đặt lịch lưu số điện thoại, lịch hẹn, ghi chú hỗ trợ và trạng thái thanh toán. Hệ thống cần bản sao phục hồi để tiếp tục phục vụ khi vùng chính mất. Điều đó **không có nghĩa** mọi log debug, file CSV tạm, tin nhắn đã hết hạn hoặc dataset thử nghiệm đều phải được nhân bản vô thời hạn sang vùng DR.

> **Nguyên tắc:** DR copy phải đủ để khôi phục **khả năng nghiệp vụ đã phê duyệt**, nhưng chỉ chứa **dữ liệu và cấu hình thực sự cần**, có **owner, quyền, key, nơi đặt, retention, lịch kiểm thử và quy trình xóa/đối soát khi restore**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **DR copy, backup, replica, snapshot, archive, export và immutable/offline copy**.
2. Xác định **recovery scope, dependency graph, RPO, RTO, mức tối thiểu của dữ liệu và tính nhất quán**.
3. Thiết kế **copy inventory**, phân loại dữ liệu và ranh giới **tenant, region, account, recipient, purpose**.
4. Áp dụng **least privilege, encryption, KMS/HSM, key availability, segregation of duties và chống ransomware**.
5. Chọn **hot/warm/cold recovery, point-in-time recovery, incremental/full backup, immutable hoặc air-gapped protection** theo threat model.
6. Kết nối **retention, legal hold, deletion ledger và restore reconciliation** để không hồi sinh dữ liệu đã xóa.
7. Thiết kế **failover/failback, restore validation, integrity checking, DR drills và incident handling**.
8. Xây policy **YAML**, copy registry **JSON**, ví dụ **SQL, Java/Spring Boot, Mermaid và Gherkin**.
9. Đánh giá **coverage, evidence, RPO/RTO đạt được, privacy risks, chi phí và tính thực thi** mà không đưa dữ liệu thật vào môi trường thử nghiệm.

## 2. DR copy khác backup, replica và archive như thế nào?

| Cơ chế | Mục đích chính | Đặc tính | Không nên mặc định |
| --- | --- | --- | --- |
| **DR copy** | Khôi phục một dịch vụ hoặc năng lực nghiệp vụ sau thảm họa. | Có playbook, phụ thuộc phục hồi, vùng dự phòng, RPO/RTO và kiểm thử. | Mọi DR copy đều immutable hoặc phục hồi được khi nguồn bị xâm nhập. |
| **Backup** | Tạo điểm khôi phục dữ liệu sau lỗi/xóa/ransomware. | Full, incremental, differential, PITR, lịch retention. | Có backup nghĩa là toàn bộ application vận hành được ở vùng khác. |
| **Replica** | Sao chép cập nhật để tăng khả dụng/đọc nhanh/failover. | Đồng bộ hoặc bất đồng bộ, thường gần thời gian thực. | Replica bảo vệ khỏi xóa nhầm hoặc mã hóa độc hại được replicate. |
| **Snapshot** | Điểm trạng thái của volume/database/object tại thời điểm. | Có thể copy-on-write, crash-consistent hoặc app-consistent. | Mọi snapshot đều độc lập khỏi nguồn hoặc đã quiesce transaction. |
| **Archive** | Lưu dữ liệu ít truy cập vì nghĩa vụ hoặc mục đích còn hiệu lực. | Lưu lâu, chi phí truy cập có thể cao. | Archive tự là DR copy hoặc luôn có thể restore nhanh. |
| **Export** | Trích xuất phục vụ trao đổi/báo cáo/migration. | CSV, SQL dump, PDF, object bundle. | File export có đủ consistency, permissions và dependencies để DR. |
| **Immutable/WORM copy** | Giảm nguy cơ sửa/xóa trong thời hạn khóa. | Retention lock theo cấu hình nền tảng. | Dữ liệu đã hết mục đích được xóa ngay trong mọi trường hợp. |
| **Offline/air-gapped copy** | Giảm khả năng attacker từ hệ đang chạy phá bản sao. | Tách đường quản trị/kết nối, có quy trình đưa vào–lấy ra. | Tuyệt đối không có đường truy cập, lỗi vận hành hoặc lộ vật mang tin. |

### Replica giúp tính sẵn sàng nhưng có thể nhân bản lỗi

Nếu một thao tác **DELETE thiếu điều kiện WHERE** được áp vào primary, một replica đồng bộ có thể nhận cùng thao tác. Nếu ransomware chạy dưới quyền database service và sửa toàn bộ dữ liệu, replica cũng có thể lưu bản mã hóa/sai lệch. Do đó **replication không thay thế các recovery points độc lập**, và DR plan cần mô tả **logical corruption/ransomware** khác **mất hạ tầng vật lý**.

### Backup tồn tại chưa chắc phục hồi dùng được

Một snapshot có thể chứa database nhưng thiếu **application secrets, schema migrations, network routing, IAM, DNS, certificate, KMS recovery path hoặc thứ tự khởi động**. Khả năng phục hồi phải được chứng minh bằng **restore drill và business-level validation**, không chỉ bằng trạng thái “backup job succeeded”.

## 3. Disaster recovery là một workflow, không chỉ là file

DR copy là một thành phần của **disaster recovery plan** bao gồm:

1. **Business Impact Analysis (BIA):** dịch vụ/chức năng nào cần phục hồi, tác động nếu ngừng.
2. **Dependency inventory:** database, event broker, API, object store, IAM, KMS, DNS, network, config và integrations.
3. **Recovery objectives:** RPO và RTO cho từng nhóm workload.
4. **Copy strategy:** loại bản sao, tần suất, consistency, encryption, site và lifecycle.
5. **Security boundaries:** ai có thể tạo, đọc, liệt kê, xóa, restore hoặc decrypt bản copy.
6. **Recovery runbook:** cách kiểm chứng nguồn, chọn recovery point, chuẩn bị môi trường và phục hồi đúng thứ tự.
7. **Data protection controls:** classification, minimization, masking, deletion/hold reconciliation, recipient limitations.
8. **Verification:** test integrity, application behavior, unauthorized access, retention và restored data correctness.
9. **Failover/failback:** chuyển traffic, tránh split-brain, tái đồng bộ và tiếp tục lịch backup.
10. **Evidence and improvement:** log metadata tối thiểu, review, drills, incident remediation và cập nhật policy.

~~~mermaid
flowchart LR
    B["Business purpose / BIA"] --> S["Define recovery scope and RPO/RTO"]
    S --> M["Minimal classified copy manifest"]
    M --> C["Create protected DR copies"]
    C --> I[("DR copy inventory / retention")]
    C --> T["Integrity and isolated restore drills"]
    T --> D{"Recovery point valid?"}
    D -- "No" --> F["Remediate / rebuild safe recovery points"]
    D -- "Yes" --> R["Restore into controlled environment"]
    R --> P["Reapply current deletion, IAM and purpose rules"]
    P --> V["Business validation and safe cutover"]
    V --> A["Failback / reconcile / cleanup"]
    A --> I
    F --> C
~~~

**Mũi tên “restore → reapply deletion” rất quan trọng:** một bản snapshot cũ có thể hợp lệ để DR nhưng chứa dữ liệu đã bị xóa hợp lệ sau ngày snapshot. Không được mở hệ thống cho người dùng hoặc consumer đọc bản cũ trước khi **đối soát deletion/permission hiện hành** trong phạm vi yêu cầu.

## 4. Threat model: DR copy bảo vệ khỏi điều gì và có thể gây hại thế nào?

| Tình huống | DR cần đáp ứng | Rủi ro mới từ bản sao |
| --- | --- | --- |
| **Hỏng ổ đĩa/nút** | Phục hồi từ replica, snapshot hoặc backup đúng consistency. | Backup được cấp IAM rộng, không có retention. |
| **Mất toàn vùng triển khai** | Có bản copy ở failure domain khác và dependencies sẵn sàng. | Cross-region transfer ngoài policy/contract hoặc thiếu KMS key. |
| **Sai lệnh xóa hàng loạt** | PITR/backup trước lỗi, lựa chọn point phù hợp. | Restore nguyên snapshot làm sống lại dữ liệu hết retention. |
| **Ransomware** | Recovery point sạch, cách ly khỏi quyền xóa/sửa của attacker. | Snapshot online cùng account có thể bị attacker xóa. |
| **Data corruption âm thầm** | Integrity check, nhiều recovery points và app-level validation. | Backup chứa corruption từ trước nhưng job vẫn “green”. |
| **Mất khóa hoặc KMS outage** | Có recovery path được phê duyệt cho key/material cần thiết. | Key escrow quá rộng hoặc key copy không bảo vệ. |
| **Compromised backup admin** | SoD, immutable policy, log và emergency access. | Admin có thể lấy plaintext hoặc xóa toàn bộ snapshots. |
| **Replicated credential compromise** | Khôi phục cấu hình sạch, rotate secrets. | DR copy chứa chính token/secret đã bị lộ. |
| **Privacy deletion yêu cầu** | Chặn future reads, xóa theo schedule, reconcile khi restore. | Bản DR kéo dài vòng đời dữ liệu bị xóa. |
| **External recipient abuse** | Kiểm soát copy ngoài tổ chức hoặc contract follow-up. | DR copy được chia sẻ cho vendor ngoài purpose. |

### Hai nguy cơ đối lập

- **Mất dữ liệu do DR không đủ:** backup không restore được, key không mở, RPO/RTO vượt nhu cầu.
- **Giữ hoặc lộ dữ liệu do DR quá rộng:** duplicate raw data ở nhiều account/region, key và access quá rộng, bản sao không có owner/deletion.

Không giải quyết nguy cơ đầu tiên bằng cách **“copy tất cả mọi thứ mãi mãi”**. Phải thiết kế theo **business recovery purpose** và rủi ro của từng loại asset.

## 5. RPO, RTO, consistency và thứ tự ưu tiên

**Recovery Point Objective (RPO)** là mục tiêu về **khoảng thời gian dữ liệu có thể bị mất** khi phục hồi; **Recovery Time Objective (RTO)** là mục tiêu về **thời gian khôi phục dịch vụ** sau sự cố. Đây là **mục tiêu được thẩm định**, không phải số đo thực tế chỉ vì được ghi trong YAML.

| Khái niệm | Câu hỏi | Ví dụ minh họa, không phải SLA chung |
| --- | --- | --- |
| **RPO** | Nếu vùng chính ngừng, bản sao mới nhất hợp lệ có thể cách thời điểm sự cố bao xa? | Đơn hàng đang giao đặt mục tiêu mất không quá vài phút dữ liệu. |
| **RTO** | Sau tuyên bố sự cố, chức năng được phục vụ trở lại trong bao lâu? | API trạng thái quan trọng cần chạy lại trong một khoảng giờ đã duyệt. |
| **Recovery consistency** | Database, event và object có phản ánh trạng thái logic nhất quán không? | Payment state không được lệch order state khi khôi phục. |
| **Recovery granularity** | Phải phục hồi một field/tenant hay cả database? | Xóa nhầm một message không nên buộc rollback toàn nền tảng. |
| **Recovery dependency order** | Service nào phải sẵn trước? | Identity/KMS/DB trước ứng dụng cần decrypt. |
| **Actual recovery achieved** | Drill thực tế đạt RPO/RTO nào? | Được đo từ timestamps/evidence và case test cụ thể. |

### RPO không chứng minh tính riêng tư

RPO rất thấp có thể cần **replication gần thời gian thực**. Nhưng replica có thể tiếp tục lưu dữ liệu hết retention, chia sẻ sang region không được duyệt hoặc đồng bộ cả sự cố xóa nhầm. Vì vậy **RPO/RTO và data-protection goals** phải được đánh giá đồng thời.

### Một vài ví dụ đánh đổi

- **Synchronous replication** giảm nguy cơ mất cập nhật nhưng có thể tăng latency, phụ thuộc network và copy cả lỗi logic.
- **Asynchronous replication** giảm ràng buộc latency nhưng có replication lag và một khoảng dữ liệu có thể chưa đến DR.
- **Periodic PITR/full snapshots** cung cấp điểm quay lại trước lỗi nhưng phục hồi có thể chậm và thiếu các thay đổi sau điểm khôi phục.
- **Cold/offline copy** thường tách biệt tốt hơn khỏi môi trường đang bị tấn công nhưng cần thời gian vận chuyển, mount, key recovery và khởi động.

**Không chọn công nghệ chỉ từ một con số RPO/RTO.** Phải xét corruption model, tính nhất quán, chi phí, quyền, geography, retention, key availability và thời gian kiểm chứng.

## 6. Phân tầng workload theo giá trị phục hồi và mức dữ liệu

Không phải mọi bảng/log/file cùng cần DR ở mức cao nhất.

| Tầng minh họa | Nhiệm vụ | Dữ liệu cần xem xét | Định hướng |
| --- | --- | --- | --- |
| **Tier A – critical operations** | Đặt/giao dịch đang hoạt động. | Trạng thái đơn, lịch, reference, key metadata. | Recovery point chặt, consistency rõ, kiểm thử thường xuyên. |
| **Tier B – supporting operations** | Support, báo cáo vận hành bắt buộc. | Case records còn purpose, minimal attachments. | RPO/RTO tương xứng, bảo vệ nhãn và retention. |
| **Tier C – rebuildable derived data** | Cache, search index có thể tái tạo. | Index/chunk/preview dẫn xuất. | Cân nhắc rebuild thay lưu raw copy riêng, nhưng phải đo thời gian/cost. |
| **Tier D – temporary/transient** | Export tạm, debug payload, CI artifacts. | Bản có TTL ngắn hoặc dữ liệu test. | Thường không replicate sang DR trừ khi business justification rõ. |
| **Separately held records** | Hồ sơ còn nghĩa vụ giữ/hold hợp lệ. | Bản scope riêng. | Access hạn chế, lịch giữ/khôi phục có kiểm soát, không mở quyền đại trà. |

### Copy only what recovery needs

Để khôi phục **trạng thái lịch hẹn**, một số **indexes/caches** có thể được rebuild từ primary. Không nhất thiết copy **full contact cache** sang DR. Ngược lại, nếu phục hồi message attachments mà chỉ sao DB rows, hệ có thể chạy nhưng file không mở được. Quyết định phải dựa vào **dependency map và restore drills**.

### Dữ liệu đã được xóa có nên nằm trong recovery point cũ?

Một immutable backup có thể tiếp tục chứa dữ liệu đã xóa hợp lệ theo **backup retention đã thẩm định**. Đây là một trade-off cần **hạn chế truy cập, không sử dụng ngoài DR, expiry và anti-resurrection khi restore**, không được diễn giải rằng giữ ở backup nghĩa là dữ liệu được phép sống lại ở production.

## 7. Data inventory và copy registry cho DR

Một **DR copy registry** giúp xác định bản nào đang được giữ, vì sao, ở đâu, với quyền nào và đến khi nào.

| Thuộc tính | Mục đích |
| --- | --- |
| **copy_ref / source_asset_ref** | Định danh bản sao và nguồn. |
| **owner / recovery_service_ref** | Ai chịu trách nhiệm và phục hồi chức năng nào. |
| **classification / scope** | Mức nhạy cảm, tenant, field/category và excluded data. |
| **copy_type / consistency** | Replica, snapshot, PITR, immutable, object copy; app/crash-consistent. |
| **source_version / recovery_point** | Source snapshot/log position hoặc mốc khôi phục được kiểm chứng. |
| **location / failure_domain** | Region, zone, account, isolated vault, environment. |
| **recipient/access scope** | Workload/admin nào có thể list, create, delete, restore, decrypt. |
| **encryption/key_ref** | Key identity/scope và khả năng recovery khi primary mất. |
| **immutability/retention** | Lock mode, start/end, lifecycle expiry và điều kiện hold. |
| **dependencies** | KMS, DNS, config, schema, application, secrets, queues. |
| **integrity evidence** | Checksum/manifest verification và kết quả restore drill. |
| **deletion/restore reconciliation** | Ledger/tombstone version, obligations sau restore. |
| **cost/egress controls** | Dung lượng, access, replication, retrieval budget. |

### Copy registry JSON minh họa

~~~json
{
  "copy_ref": "dr-copy-demo-041",
  "source_asset_ref": "booking-primary-db",
  "recovery_service_ref": "booking-critical-flow",
  "owner_ref": "booking-data-owner",
  "classification_ref": "confidential-booking-data",
  "copy_type": "PITR_RECOVERY_SET",
  "recovery_point_ref": "pitr-demo-2026-11-30T08",
  "consistency_ref": "database-transaction-consistent",
  "destination_ref": "isolated-dr-account-region-demo-b",
  "failure_domain_ref": "separate-account-and-region",
  "encryption_key_ref": "approved-dr-key-ref",
  "key_recovery_plan_ref": "dr-key-access-playbook-v2",
  "immutability_ref": "approved-immutable-copy-window",
  "retention_ref": "critical-service-dr-schedule",
  "current_lifecycle_state": "PROTECTED",
  "restore_requires_deletion_ledger_ref": "current-deletion-ledger",
  "last_integrity_check_ref": "integrity-check-demo-021",
  "last_restore_drill_ref": "restore-drill-demo-014"
}
~~~

**Toàn bộ định danh và giá trị là giả.** Registry không lưu raw personal data hay keys. Metadata có thể tiết lộ vị trí hệ thống, loại dữ liệu và lịch backups nên vẫn cần IAM, encryption, access logging và retention riêng.

## 8. Data lineage: một bản sao có thể mang nhiều lớp dữ liệu

Một recovery image của service có thể chứa **database, attachments, runtime configuration, environment variables, log files, temp exports, connection strings, cached session tokens, TLS keys, search results hoặc debug dumps**. Đây là **copy được tạo qua hạ tầng**, không nhất thiết là bản sao “database only”.

~~~mermaid
flowchart TD
    SRC["Classified production sources"] --> DB[("Database + PITR logs")]
    SRC --> OBJ[("Attachments / object versions")]
    SRC --> MSG[("Broker + offsets / DLQ")]
    SRC --> CF["Config / manifests / dependency versions"]
    SRC --> LOG[("Logs / traces / diagnostics")]
    DB --> DR[("Protected DR recovery set")]
    OBJ --> DR
    MSG --> DR
    CF --> DR
    LOG -. "Only if necessary and approved" .-> DR
    DR --> STG["Isolated restore environment"]
    STG --> CLR["Reapply current deletion / IAM / retention"]
    CLR --> APP["Validated recovery service"]
~~~

### Ba rủi ro lineage

1. **Thêm nguồn không được duyệt:** deployment mới lưu session/token trong volume vốn được snapshot; dữ liệu nhạy cảm tự lọt sang DR.
2. **Mất nguồn bắt buộc:** backup DB thành công nhưng thiếu object storage/manifest nên restore không hoạt động.
3. **Bản sao dẫn xuất không được quản lý:** search embeddings, PDF previews hoặc file tạm đã bị xóa ở primary nhưng vẫn ở DR image.

Để giảm rủi ro, quản trị **backup selection rules, file exclusions, data contract và versioned manifests**; kiểm tra qua **restore drill và inventory scan có quyền**, không chỉ đọc tên backup job.

## 9. Classification, sensitivity và phạm vi bản sao DR

DR copy thường **thừa hưởng mức phân loại của dữ liệu nguồn**, và đôi khi có **tác động lớn hơn** vì tập hợp nhiều tenant hoặc nhiều lĩnh vực nghiệp vụ.

| Nhãn minh họa | Ví dụ | Kiểm soát khi copy sang DR |
| --- | --- | --- |
| **Public** | Dữ liệu đã được duyệt công bố. | Integrity, provenance, availability, kiểm tra không lẫn phiên bản chưa công bố. |
| **Internal** | Metrics, cấu hình nghiệp vụ không chứa secret. | IAM, source/version control, vùng DR được duyệt. |
| **Confidential** | Customer contact, lịch hẹn, địa chỉ. | Encryption, purpose/region restrictions, restore IAM, audit và retention. |
| **Restricted** | Authentication secrets, key material, hồ sơ đặc biệt nhạy cảm. | Tránh nhân bản không cần; secret manager/KMS chuyên dụng và approval tăng cường. |
| **Unlabeled/unknown** | File mới, log không phân loại. | Không tự coi Public; classify/hold hoặc áp bảo vệ tạm ở mức phù hợp. |

**Taxonomy là ví dụ**; dùng hệ thống nhãn thực tế của tổ chức. Bản copy đã mã hóa không tự trở thành Public; recipient hay DR operator có thể có quyền giải mã.

### Khi copy gom nhiều tenant

Một snapshot DB có thể chứa toàn bộ tenant A, B, C dù nhu cầu phục hồi thử chỉ liên quan tenant A. Người vận hành restore **full production snapshot vào staging** có thể vô tình cấp quyền đối với dữ liệu của các tenant khác. Cần **separate restore workspace, controlled access, masking/synthetic test data và no production copies into lower-trust environments** trừ workflow đặc biệt có căn cứ.

### Aggregate impact

Một DR vault tập trung **mọi đơn hàng, cuộc trò chuyện và billing references** có blast radius lớn hơn từng bảng riêng lẻ. Cần hạn quyền, chia miền dữ liệu/khóa khi khả thi, monitoring truy cập và kế hoạch ứng cứu mất DR credentials.

### Có nên lưu bản raw hay bản đã tối thiểu?

Nếu DR nhằm **phục hồi hoạt động nghiệp vụ hợp lệ**, dữ liệu nguồn cần thiết có thể phải được backup ở mức có thể phục hồi chính xác. Nhưng **log payload, PII trong temporary exports, token cache, test fixtures** không tự được backup. Với **derived dataset**, có thể backup **schema/lineage/build recipe** và tái tạo thay vì sao chép nguyên raw content, nếu RTO/RPO và dependencies cho phép.

## 10. Purpose-to-copy mapping và data minimization

Hãy lập ma trận **mục đích khôi phục × loại dữ liệu × phương pháp phục hồi**. Không lấy retention hoặc scope của production DB áp tự động cho mọi bản sao.

Ký hiệu: **R = Required**, **C = Conditional**, **D = Derivable/Rebuildable**, **N = Not Needed**.

| Asset category | Khôi phục đặt lịch | Khôi phục hỗ trợ | Khôi phục báo cáo | DR drill không dùng dữ liệu thật |
| --- | --- | --- | --- | --- |
| **Appointment references/status/time** | R | C | D | Synthetic fixture |
| **Contact phone/email** | C theo use case thật | C theo case hợp lệ | N | N, dùng giả lập |
| **Payment reference đã giảm nhạy cảm** | C | N | C nếu phù hợp | Synthetic fixture |
| **Payment secret/credential raw** | N nếu hệ nên dùng vault riêng | N | N | N |
| **Support notes** | N | C nếu retention còn hiệu lực | N | Synthetic fixture |
| **Attachments chưa hết retention** | C theo workflow | C | N | Synthetic fixture |
| **Search/analytics index** | D | D hoặc C nếu RTO đòi | D | Rebuild giả lập |
| **Broker offsets, outbox/inbox states** | C/R theo consistency | C | C | Fixture |
| **Temporary CSV/PDF exports** | N nếu có thể tạo lại | N trừ nhu cầu đặc biệt | N | N |
| **Debug logs chứa body** | N theo mặc định | N | N | N |
| **Audit metadata cần giữ** | C theo lịch/obligation | C | C | Synthetic events |
| **Deletion ledger/tombstones** | R cho chống resurrection | R | R nếu liên quan | Synthetic ledger |

**R không có nghĩa được phép sao chép đến mọi region**; vẫn cần data owner, classification, legal/contract conditions, IAM và lifecycle.

### Các phương án giảm dữ liệu

1. **Exclude:** bỏ temporary exports, build artifacts, unneeded debug dumps.
2. **Separate:** đưa secrets vào quản lý khóa/secret riêng với DR procedure riêng, không kèm vào DB dump.
3. **Rebuild:** tái dựng search/cache/analytics từ nguồn đã được restore và lọc deletion state.
4. **Project:** backup một data product đủ phục hồi tác vụ cụ thể nếu kiến trúc cho phép, thay vì full entity export.
5. **Expire:** áp TTL/lifecycle cho backup generation và bản copy phát sinh từ DR drills.
6. **Protect:** bản bắt buộc phải giữ được encryption, IAM, integrity và access evidence phù hợp.

### Không loại trừ dữ liệu chỉ vì “ít được dùng”

Một attachment hiếm dùng có thể là **bằng chứng giao dịch còn retention**, hoặc một metadata outbox nhỏ là thiết yếu để tránh gửi đơn hai lần khi failover. Minimization phải dựa vào **business dependency và nghĩa vụ**, không chỉ tần suất truy vấn.

## 11. DR topology: hot, warm, cold và isolated backup

| Mô hình | Mô tả | Điểm mạnh | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Hot standby** | Hạ tầng gần như sẵn chạy, dữ liệu replicate liên tục. | Khả năng phục hồi nhanh nếu kiểm chứng tốt. | Chi phí, rủi ro replicate corruption, access surface rộng. |
| **Warm standby** | Một phần hạ tầng sẵn, cần scale/restore bổ sung. | Cân bằng tốc độ và chi phí. | Phụ thuộc deployment/keys/network và playbook. |
| **Cold standby** | Lưu recovery artifacts, dựng hạ tầng khi có sự cố. | Có thể giảm chi phí và runtime exposure. | RTO dài hơn, phải xác minh IaC và key readiness. |
| **Cross-zone replica** | Replica ở failure zone khác trong cùng khu vực. | Chống lỗi zone và hỗ trợ HA. | Không bảo đảm DR khi mất cả region. |
| **Cross-region DR copy** | Sao lưu/replicate sang region khác. | Chống mất region, tùy dữ liệu và kiến trúc. | Residency/transfer policies, cost, lag và KMS locality. |
| **Isolated immutable vault** | Copy trong account/permission boundary khác với retention lock. | Chống xóa/sửa từ quyền production bị xâm nhập. | Quyền admin/root, khóa, cấu hình lock và recovery phải được kiểm thử. |
| **Offline/air-gapped backup** | Copy không thường xuyên kết nối vào môi trường chính. | Hạn chế lateral movement/ransomware blast radius. | Lịch đồng bộ, vận chuyển/bảo quản, test integrity và RTO. |

### Chọn theo threat model, không theo tên gọi

Một “DR region” chạy dưới **cùng organization admin credentials** có thể vẫn bị attacker xóa nếu quyền quản trị bị xâm nhập. Một “immutable backup” không giúp nếu **key bị xóa** hoặc retention lock được cấu hình sai. Một “cold backup” không hữu ích khi **restore tool/config đã hết tương thích**.

### Nhiều điểm phục hồi

Recovery plan có thể dùng **replication** cho lỗi hạ tầng nhanh và **independent recovery points** cho corruption/ransomware. Các bản này cần **retention và access khác nhau**; không nhân bản tất cả recovery points đến vô hạn. Kết hợp nhiều lớp chỉ có ích khi **đường tấn công/lỗi không phá tất cả cùng lúc**.

## 12. Consistency: snapshot, PITR, transaction và event boundaries

Độ nhất quán của bản DR quyết định **ứng dụng có thể khởi động đúng nghiệp vụ hay không**.

### Các mức nhất quán cần phân biệt

| Mức | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| **Crash-consistent** | Trạng thái tương tự hệ bị mất điện tại một thời điểm. | Ứng dụng cần recovery journal, chưa đảm bảo workflow đa hệ nhất quán. |
| **Application-consistent** | Ứng dụng/DB đã phối hợp để chốt điểm khôi phục hợp lệ. | Vẫn có thể thiếu transaction xuyên DB, broker, object storage. |
| **Transaction-consistent DB** | DB phục hồi các transaction theo cơ chế của nó. | Không tự có event/object versions tương ứng. |
| **Point-in-time recovery (PITR)** | Restore base backup rồi replay logs đến điểm được chọn. | Cần continuous log coverage, integrity và selection không phá deletion obligations. |
| **Cross-system consistent checkpoint** | Mốc điều phối theo workflow/outbox/inbox, manifests và recovery order. | Cần protocol riêng; không tự có global ACID. |

### Ví dụ quan hệ booking–payment–notification

~~~text
T0  Booking stored: state=PENDING.
T1  Payment provider accepted payment reference.
T2  Booking updated: state=CONFIRMED.
T3  Outbox event written for notification.
T4  Notification consumer sent reminder.
T5  DR snapshot of DB taken while broker is at another offset.
~~~

Nếu restore DB ở T2 nhưng broker replay từ trước T3, có thể **gửi trùng notification** hoặc mất event xác nhận. Thiết kế cần **idempotency, outbox/inbox, reconciliation với external system, offsets/position và replay rules**, không chỉ “backup cả database và Kafka”.

### PITR và deletion

PITR quay về thời điểm trước một thao tác xóa nhầm có thể là một cách khắc phục lỗi, nhưng nếu quay về trước **xóa hợp lệ theo privacy/retention**, cần **reapply current deletion ledger và purpose/authorization** trước khi phục vụ. Không dùng “khôi phục nguyên bảng” như một quyền tự động đảo ngược mọi deletion.

### Checkpoint phù hợp

Một recovery set nên ghi **DB recovery point, broker offsets/watermarks, object version refs, schema version, application build/config version, key refs, deletion-ledger watermark**. Những ref này là metadata nhạy cảm; cần bảo vệ và tránh chứa access tokens.

## 13. Snapshot/PITR pipeline: bảo vệ tính toàn vẹn và selection

Một pipeline backup/DR nên có các giai đoạn sau:

1. **Classify and select** các asset theo recovery plan.
2. **Capture consistent point** bằng cơ chế DB/storage phù hợp; ghi transaction/log position.
3. **Export to staging protected channel** mà không tạo file plaintext kéo dài không cần.
4. **Encrypt and authenticate** bản copy, quản lý key refs/versions.
5. **Verify transfer integrity** qua checksum/manifest, không chỉ kiểm tra HTTP success.
6. **Record inventory**: copy_ref, location, scope, retention/lock, key, recovery point.
7. **Apply access boundary**: backup writer không tự có quyền xóa bản immutable hoặc decrypt mọi snapshot.
8. **Lifecycle older copies** theo lịch và hold đúng scope.
9. **Test restore in isolation** với dữ liệu synthetic hoặc trong môi trường bảo vệ phù hợp.
10. **Review corruption/ransomware indicators** trước khi chọn điểm khôi phục cho production.

### Hash/checksum không đủ thay encryption

Checksum có thể giúp phát hiện lỗi truyền tải hoặc thay đổi bytes, nhưng **không giữ bí mật**. Nếu attacker có khả năng thay cả file và checksum, cần **authenticated manifest/signature hoặc provenance controls** phù hợp. Hash của dữ liệu ít entropy có thể bị dò; không public raw hash của dữ liệu cá nhân nếu có nguy cơ liên kết/đoán.

### Nguồn không đáng tin sau incident

Khi primary bị nghi compromise, việc tiếp tục copy **toàn bộ dữ liệu/runtime image** sang DR có thể đưa cả malware, token và dữ liệu bị sửa. Cần **recovery point triage**: đánh giá snapshot sạch, integrity, image provenance, rotate credentials và khôi phục vào môi trường cô lập.

## 14. Cross-region, cross-account và điều kiện chia sẻ

Một DR copy ở vùng khác là **hành động chia sẻ/chuyển lưu trữ** giữa các ranh giới, dù vẫn thuộc cùng tổ chức.

| Ranh giới | Câu hỏi cần trả lời |
| --- | --- |
| **Region/country** | Asset được xử lý/lưu ở đâu, điều kiện data location/cross-border đã thẩm định chưa? |
| **Cloud account/subscription** | Ai là owner, có shared global admin hoặc cross-account role quá rộng không? |
| **Provider/vendor** | Nhà cung cấp nào xử lý dữ liệu, điều kiện hợp đồng/onward access là gì? |
| **Tenant** | Có gom nhiều tenant vào một DR vault? Restore/testing có row isolation không? |
| **Environment** | Production data có bị copy sang development/test không? |
| **KMS boundary** | Key ở region/account nào; khi mất primary, DR có quyền và khả năng decrypt theo scope không? |
| **Network/egress** | Data copy di chuyển qua kênh nào, có TLS, endpoint validation và traffic controls không? |

### Không suy luật cụ thể chỉ từ kỹ thuật

Việc dữ liệu được mã hóa ở region B **không tự chứng minh** thỏa mọi điều kiện chuyển dữ liệu giữa khu vực/quốc gia. Cần đánh giá **loại dữ liệu, vai trò các bên, mục đích, hợp đồng, điều kiện xử lý và quy định thực sự áp dụng**. Bài này không đặt ra một danh sách luật phổ quát.

### DR không phải kênh mở rộng quyền nghiệp vụ

Một provider hoặc DR administrator có trách nhiệm phục hồi hạ tầng **không mặc nhiên** có quyền xem nội dung customer messages hoặc xuất customer database. Kỹ thuật **IAM, role separation, encryption, key grants và monitored break-glass** phải giữ rõ ranh giới giữa **khả năng sao chép/khôi phục** và **quyền đọc dữ liệu nghiệp vụ**.

## 15. Encryption và khả năng phục hồi khóa

Một bản backup được mã hóa nhưng không còn khóa sử dụng được là **không phục hồi được**; ngược lại, một backup được giải mã dễ dàng bởi nhiều account làm tăng nguy cơ rò rỉ.

### Kiến trúc khóa cần cân bằng

~~~mermaid
flowchart TD
    PROD["Classified primary data"] --> CAP["Approved backup writer"]
    CAP --> ENC["Envelope encryption / authenticated copy"]
    ENC --> VAULT[("Isolated DR copy vault")]
    KEY["Approved KMS/HSM key hierarchy"] --> ENC
    KEY --> REC["Scoped key recovery path"]
    VAULT --> REST["Isolated DR restore role"]
    REC --> REST
    REST --> VERIFY["Integrity / permission / deletion checks"]
    VERIFY --> SVC["Recovered authorized service"]
    AUD[("Safe key and restore audit")] -. "Events" .- KEY
    AUD -. "Events" .- REST
~~~

### Kiểm soát then chốt

| Nội dung | Kiểm soát |
| --- | --- |
| **Encryption at rest** | Snapshot/objects/backup media và metadata nhạy cảm được bảo vệ. |
| **Encryption in transit** | TLS và endpoint verification trên đường copy/restore. |
| **Key hierarchy** | DEK/KEK phù hợp, tránh một key bao trùm quá nhiều tài sản không liên quan khi có thể. |
| **Key availability** | DR có recovery path được kiểm thử nếu primary KMS/region mất. |
| **Key IAM** | Backup writer không mặc nhiên decrypt; restore role cần approval và scope. |
| **Key rotation/recovery** | Tương thích với backup generations; không hủy key còn cần để khôi phục dữ liệu hợp lệ. |
| **Audit** | Metadata của KMS/restore, không log raw DEK/KEK, secrets hoặc key material. |
| **Crypto-erasure** | Chỉ đánh giá khi key scope/copies/retention đáp ứng; revoke quyền khác destruction. |

### Sao chép key một cách mù quáng là rủi ro

Không đưa **private key, root secret, raw environment variables** vào DR image rồi cho mọi backup admin đọc. Với cơ chế KMS đa region hoặc key replication (nếu nền tảng hỗ trợ), phải xác định **đường quản trị và recovery**, không giả định keys tự có ở mọi vị trí.

### Điều gì xảy ra khi mất cả primary KMS?

DR drill cần thử **trường hợp primary KMS không thể truy cập**, không chỉ failover network trong lúc keys vẫn được lấy từ vùng chính. Nếu recovery phụ thuộc key ở failure domain đang mất, RTO thực tế có thể không đạt dù database copy còn nguyên.

## 16. IAM, SoD và quyền destructive action trên DR copy

Các quyền **create copy, list inventory, restore, decrypt, change retention, delete, rotate key, approve DR activation** nên được tách theo vai trò và risk.

| Role | Quyền cần thiết | Quyền không tự có |
| --- | --- | --- |
| **Backup writer** | Tạo bản sao theo policy vào vault đã duyệt. | Delete/shorten immutable retention, đọc plaintext. |
| **Backup inventory reader** | Xem metadata cần vận hành. | Truy cập nội dung snapshot hoặc keys. |
| **DR restore operator** | Khởi động restore đã được phê duyệt trong môi trường cô lập. | Mọi tenant, mọi backup generation hoặc production data export. |
| **Key custodian** | Quản lý key policy/recovery theo SoD. | Đọc message/customer data vì có quyền quản trị key. |
| **Security reviewer** | Xác minh incident, compromise và restore authorization. | Thay dữ liệu tùy ý hoặc nới quyền không audit. |
| **Data/privacy owner** | Đánh giá dữ liệu/phạm vi/retention/deletion và khu vực được duyệt. | Trực tiếp override hạ tầng không qua change workflow. |
| **Retention worker** | Thực thi lifecycle với policy/manifest và hold checks. | Xóa tất cả DR copies không có limit. |
| **Audit/control owner** | Kiểm tra copy inventory, drills, outcomes, pending gaps. | Xem raw PII nếu không cần. |

### Separation of duties

Một attacker chiếm **backup writer token** không nên có thể **xóa toàn bộ recovery points**. Một operator có quyền restore không mặc nhiên được **đưa production snapshot vào laptop/dev tenant**. Với hành động có tác động cao, có thể cần **dual control, just-in-time access, step-up, approval và break-glass có hậu kiểm**.

### Break-glass không phải bypass mặc định

Khi DR được tuyên bố, có thể kích hoạt **emergency workflow** để cho phép key/restore operation có phạm vi, incident ref, expiry, logs và hậu kiểm. Không dùng sự khẩn cấp để bỏ **tenant isolation, recipient verification, hard prohibition hoặc data deletion obligations**.

### Đừng quên root-level control

Một số cơ chế immutable/backup vault có thể bị phá bởi **quyền quản trị cấp organization/root hoặc thay đổi cấu hình trước khi khóa**. Threat model phải đánh giá **control plane compromise, account recovery, policy mutations và dependency vào email/MFA** chứ không chỉ runtime service role.

## 17. Ransomware resilience: immutable, isolated và clean recovery points

Một DR copy chỉ thực sự giúp khi **không bị cùng đường tấn công làm hỏng như nguồn**. Ransomware có thể:

- Mã hóa/ghi đè dữ liệu primary, đồng thời lỗi dữ liệu được **replicate**.
- Xóa hoặc rút ngắn retention backup trong cùng account nếu attacker có quyền.
- Phá **backup catalogs, manifests, keys, IAM hoặc hệ thống quản trị**.
- Chèn dữ liệu độc hại/credential vào recovery images.
- Làm hỏng **PITR log chain** hoặc khiến bản mới nhất là snapshot đã nhiễm.
- Đánh cắp plaintext qua backup/export ngay cả khi backup vẫn còn nguyên.

### Kiểm soát phòng thủ theo lớp

| Lớp | Vai trò |
| --- | --- |
| **Immutable retention/lock** | Hạn chế sửa/xóa recovery points trong cửa sổ được duyệt. |
| **Separate account/control plane** | Giảm khả năng prod credentials có quyền phá copy. |
| **Offline/air-gap copy** | Giảm đường lateral movement trong một số mô hình. |
| **Independent keys and recovery plan** | Khôi phục được khi KMS/credentials của nguồn bị ảnh hưởng. |
| **Multiple validated points** | Chọn mốc trước corruption thay vì chỉ bản mới nhất. |
| **Integrity/provenance verification** | Phát hiện bản copy bị sửa hoặc công cụ restore bị tráo. |
| **Monitoring destructive API calls** | Cảnh báo xóa snapshot, sửa retention/lock, export lớn, đổi key policy. |
| **Regular isolated restore drills** | Chứng minh bản sao thật sự giải mã và chạy ứng dụng được. |

### Immutability và data deletion có thể xung đột

Một bản copy **được khóa không thể xóa sớm** có thể chứa dữ liệu sau đó hết mục đích hoặc có yêu cầu xóa hợp lệ. Phải thẩm định **retention lock window, phương pháp hạn chế sử dụng, expiry và restore reconciliation** ngay từ lúc tạo vault. Không chọn thời hạn khóa kéo dài tùy tiện rồi viện lý do không thể xóa; cũng không bỏ bảo vệ ransomware bằng cách cấp quyền rút ngắn lock cho mọi operator.

### Không phục hồi từ bản mới nhất khi chưa kiểm chứng

**Newest backup ≠ clean backup.** Cần điều tra timeline compromise, dữ liệu bị sửa/đánh cắp, điểm trước sự cố, khóa/cấu hình và khả năng replay các giao dịch hợp lệ sau khi phục hồi. Khôi phục vào **isolated environment** để scan/check trước khi cutover.

## 18. Retention của DR copy: không phải thời hạn của dữ liệu nguồn

**Source retention**, **DR copy retention**, **object-version retention**, **audit retention** và **hold** có thể khác nhau, nhưng phải được định nghĩa và thẩm định cùng nhau.

| Asset | Nhu cầu giữ | Giới hạn cần ghi rõ |
| --- | --- | --- |
| **Live customer record** | Purpose và các điều kiện xử lý/giữ tại nguồn. | Field-level deletion, object lifecycle, access. |
| **Periodic DR snapshot** | Khả năng rollback/restore trong recovery window. | Expiry, immutability period, key scope, region, copy owner. |
| **PITR logs/WAL** | Khôi phục giữa các mốc snapshot. | Retention/log chain, encryption, log contamination. |
| **Replica** | HA và khôi phục lỗi vùng/nút. | Replication of deletes/corruption, no historical recovery guarantee. |
| **Temporary restore workspace** | Thực hiện drill hoặc incident recovery. | TTL ngắn theo workflow, privileged IAM, cleanup. |
| **Diagnostic image** | Incident triage nếu thật sự cần. | Nguy cơ chứa secrets/PII, hold/expiry rõ, isolation. |
| **Deletion ledger** | Ngăn phục hồi dữ liệu đã xóa và đối soát. | Metadata tối thiểu, retention dài đủ theo restore horizon. |
| **Backup audit evidence** | Chứng minh backup/restore/lifecycle. | Không chứa raw payload; retention độc lập. |

### Cửa sổ phục hồi và cửa sổ chống resurrection

Nếu tổ chức giữ **backup cũ** trong một khoảng thời gian, **deletion state** cần có khả năng áp lại khi bất kỳ bản trong khoảng đó được phục hồi. Độ dài lưu **tombstone/deletion ledger** phải được thiết kế theo **restore horizon, log retention và reuse/replay risk**, không tự xóa metadata ngay khi primary hard-delete xong.

### Không tự suy từ “không có bản sao online”

Một backup có thể đã chuyển sang **cold archive** hoặc một bản cũ tồn tại trong **object versioning**. Inventory phải theo được **storage class, account, generation và lifecycle job outcome**; nếu chỉ nhìn bucket hiện hành, dễ bỏ sót bản cần hết hạn.

### Chỉ giữ khi có lý do

RTO/RPO không phải lý do để giữ **mọi snapshots từ nhiều năm**. Với backup generations, phải có **policy retention window và expire/recycle jobs** được chứng minh, cùng ngoại lệ có expiry/owner nếu có hold. Dữ liệu thử nghiệm/restore drill không được dùng làm bản lưu vô hạn ngoài schedule.

## 19. Deletion và legal hold: backup bất biến xử lý ra sao?

Các quy trình xóa cần tách **ngừng sử dụng dữ liệu ở production** khỏi **điều kiện kỹ thuật của immutable DR copies**.

### Trạng thái nên theo dõi

| Trạng thái | Diễn giải |
| --- | --- |
| **SOURCE_DELETE_COMPLETED** | Target nguồn đã xóa theo phạm vi được xác minh. |
| **MANAGED_ACTIVE_COPIES_PURGED** | Các bản hoạt động/caches/indexes được quản lý đã xử lý xong. |
| **DR_COPY_PRESENT_UNTIL_APPROVED_EXPIRY** | Bản DR còn trong cửa sổ bảo vệ có hạn và hạn quyền sử dụng. |
| **RESTORE_RECONCILIATION_REQUIRED** | Mọi restore từ copy này phải đối soát deletion state hiện hành. |
| **DR_COPY_EXPIRED_AND_PURGED** | Lifecycle đã loại target DR theo cơ chế/evidence được định nghĩa. |
| **DEFERRED_BY_VALID_HOLD** | Việc xóa bị hoãn bởi hold có căn cứ và đúng scope. |
| **UNKNOWN_OR_PARTIAL** | Chưa đủ bằng chứng về một hoặc nhiều targets; không báo full completion. |

### Legal hold khác quyền đọc/chia sẻ

Một hold có thể yêu cầu giữ một nhóm dữ liệu nhất định, **không tự cấp quyền cho operator, tester hoặc đối tác** xem nội dung đó. Khi hold được giải phóng, hệ thống phải **recalculate retention eligibility** và tiến hành cleanup theo policy, tránh hold trở thành trạng thái vĩnh viễn không có owner.

### Không tuyên bố “đã xóa mọi bản sao” quá sớm

Trong các kiến trúc có immutable backup, báo cáo trung thực có thể là: **“Dữ liệu không còn phục vụ trong các target hoạt động đã kiểm chứng; bản DR còn trong retention window được bảo vệ và sẽ expire theo lịch; mọi restore áp current deletion ledger trước khi mở dịch vụ.”** Điều này khác **physical erasure ngay lập tức khỏi mọi media**.

### Nếu policy thực sự đòi xóa trước khi lock hết?

Đây là vấn đề cần **governance/risk/privacy/legal review** và lựa chọn công nghệ phù hợp. Không tự phá WORM lock hoặc xóa shared key làm mất dữ liệu hợp lệ. Có thể cân nhắc **granular encryption/key scope, selective backup design, short eligible immutable windows, restricted restore + future expiry** theo điều kiện áp dụng. Không khẳng định một giải pháp kỹ thuật duy nhất luôn đáp ứng mọi nghĩa vụ.

## 20. Deletion ledger và restore anti-resurrection

**Resurrection** xảy ra khi một bản snapshot cũ chứa record đã được xóa hợp lệ và khi khôi phục, record lại trở thành **ACTIVE** và được API/worker phục vụ.

~~~text
T0  Customer message M-042 còn hợp lệ và được backup tại snapshot S1.
T1  Retention kết thúc, message M-042 bị xóa có căn cứ.
T2  Deletion ledger L2 ghi source_ref, version, effective time.
T3  Region chính gặp sự cố, restore từ S1.
T4  Nếu bỏ L2, M-042 có thể hiện lại hoặc bị event replay tái tạo.
T5  Apply L2 và current policy trước public serving;
    M-042 vẫn nonservable, cleanup diễn ra tại restored targets.
~~~

### Hai nguồn thông tin không thể thay thế nhau

- **Backup snapshot** nói trạng thái dữ liệu **ở thời điểm được chụp**.
- **Current deletion/retention/permission ledger** nói dữ liệu **hiện được phép tồn tại, phục vụ và xử lý ở đâu**.

Restore phải dùng **cả hai**, không coi snapshot là nguồn quyền hiện hành.

### Trình tự restore an toàn về dữ liệu

1. Xác định **recovery point** và độ tin cậy của bản copy.
2. Tạo **isolated restore environment**, chưa gắn public endpoint hoặc consumer egress.
3. Khôi phục database/object/broker theo consistency plan.
4. Nạp **current deletion ledger/tombstones** từ nguồn tin cậy không bị rollback cùng backup, hoặc cơ chế chứng minh tương đương.
5. Apply **do-not-serve flags, purge actions, updated retention/hold rules** và đối soát object/version.
6. Revalidate **current actor/tenant permissions, partner assignments, grants và key policies**.
7. Rebuild **search/cache/materialized views** từ tập dữ liệu đã được lọc deletion state.
8. Chặn **event replay/job retry** mang dữ liệu đã xóa hoặc quyền cũ.
9. Chạy **privacy/security/business validation** và ghi coverage/evidence.
10. Chỉ mở public traffic/partner egress sau khi các hard gates đạt.

### Cẩn trọng với deletion ledger trong cùng backup

Nếu ledger bị **rollback cùng snapshot S1**, nó không biết các xóa từ T1–T2. Cần **durable independent history/reconciliation source** và recovery procedure đảm bảo ledger đạt watermark đủ mới trước khi phục vụ. Nếu nguồn ledger hiện hành không sẵn, hệ có thể phải **hold/quarantine phục hồi** thay vì cho phép stale data hiển thị.

## 21. Restore permissions và grants cũng cần đối soát

Không chỉ nội dung dữ liệu có thể cũ: **IAM grants, session tokens, external sharing links, approval records, service credentials, partner assignments và policy versions** trong snapshot cũng có thể bị khôi phục về trạng thái lỗi thời.

| Tài sản phục hồi | Rủi ro | Hành động cần làm |
| --- | --- | --- |
| **User roles/grants** | Người đã bị thu hồi quyền lại được phép đọc. | Reconcile với trusted identity/authorization current state. |
| **Recipient allowlist** | Đối tác hết hợp đồng được chia sẻ lại. | Verify recipient registry/contract và disable stale flows. |
| **API tokens/sessions** | Token cũ còn hiệu lực hoặc leaked secret quay lại. | Rotate/revoke, không restore token blindly. |
| **KMS grants/key policies** | DR role mở rộng quyền decrypt không cần. | Apply current key policies và scoped restore roles. |
| **DLP exceptions** | Exception hết hạn trở lại ACTIVE. | Re-evaluate current policy, expiry và approval version. |
| **Retention/hold** | Bản ghi hết retention được dùng lại; hold cũ không được review. | Apply current schedule, hold decisions và deletion ledger. |
| **Queue/outbox jobs** | Gửi lại dữ liệu cho người nhận cũ. | Reauthorize, idempotency và replay guard. |

### Chống fail-open do phụ thuộc bên ngoài

Trong disaster, IdP hoặc policy registry có thể không sẵn. Không lấy đó làm cớ tự chuyển mọi endpoint sang **allow all**. Thiết kế **approved emergency authorization**, scoped roles và safe degradation cho chức năng không đòi plaintext. Nếu không thể kiểm tra ràng buộc bắt buộc, phần dữ liệu rủi ro cao nên ở trạng thái **hold/restricted** theo policy.

### Audit khả năng giải mã sau DR

Một key custodian có thể mở khóa để **khôi phục DB**, nhưng điều đó không trao business permission cho reviewer xem phone/address của mọi customer. Ghi nhận **key operation metadata, restore actor, scope và purpose** mà không log raw keys hoặc data.

## 22. DR drill: kiểm thử mà không phát tán dữ liệu production

**DR drills** rất quan trọng, nhưng một cách làm sai là copy full production dataset sang staging/shared test account rồi cho đội phát triển truy cập.

### Bốn phương án kiểm thử theo mức rủi ro

| Phương án | Dữ liệu | Khi phù hợp |
| --- | --- | --- |
| **Synthetic workload restore** | Dữ liệu giả, fake identifiers và test keys. | Kiểm tra workflow, automation, schema, permission và basic RTO. |
| **Masked/tokenized derivative** | Bản được biến đổi có căn cứ, mapping/key hạn quyền. | Kiểm tra logic với cấu trúc gần thực; cần đánh giá rủi ro tái nhận diện. |
| **Isolated production-data restore drill** | Dữ liệu thật trong vùng bảo vệ tương đương/hơn production. | Khi phải chứng minh khôi phục thực sự, có approval, IAM, no-egress, retention/cleanup. |
| **Tabletop/simulation** | Không cần dữ liệu thật, xem runbook và quyết định. | Kiểm tra trách nhiệm, dependency/failure scenarios; không thay physical restore. |

### Checklist isolated production drill

1. **Phê duyệt scope, reason, actors, environment, data categories và time window.**
2. Restore trong **account/network bị cô lập**, không public endpoints.
3. Dùng **least-privilege JIT access**, ghi audit và hạn chế decrypt.
4. **Không chạy thật** email/SMS/payment/export/webhook consumers; dùng sink an toàn hoặc chặn egress.
5. Đối soát **current deletion/retention/hold** trước khi test data được truy vấn.
6. Cấm **debug body logging**, screenshot/export có raw data ngoài workspace.
7. Dùng **synthetic probe records** để đo các luồng có thể quan sát.
8. Kiểm tra **restore consistency, application health, business invariant**, không chỉ DB start.
9. Kết thúc drill phải **xóa temporary volumes, snapshots, object exports, caches, keys/session grants và logs theo schedule**.
10. Ghi **evidence và limitations**, không lưu full production data làm minh chứng.

### Synthetic test không chứng minh mọi điều của production

Synthetic data giúp tránh rò rỉ, nhưng có thể không đại diện **volume, schema drift, key compatibility, real backup artifacts và cross-system consistency**. Nên kết hợp loại drill khác **theo risk và permission**, không tự khẳng định kiểm thử synthetic đủ chứng minh mọi yêu cầu DR.

## 23. Failover và failback không được phá dữ liệu hoặc mục đích

**Failover** chuyển dịch vụ sang DR environment. **Failback** đưa hoạt động trở lại môi trường chính hoặc một primary mới khi ổn định. Đây là các thời điểm có thể **ghi dữ liệu đồng thời ở hai nơi**, gây split-brain, duplicate notifications và conflict.

### Trình tự failover tham khảo

1. Tuyên bố **disaster** theo authority/incident plan, xác định phạm vi.
2. Đánh giá **source compromise** và chọn recovery point sạch/khả dụng.
3. Chuẩn bị **identity, KMS, network, data copy, application version** ở site DR.
4. Đảm bảo **chỉ một write authority** hoặc protocol conflict handling đã thẩm định.
5. Khôi phục và **apply current deletion/permission/retention rules**.
6. Quarantine/disable **outbound side effects** cho tới khi state/idempotency được kiểm tra.
7. Chạy validations và kiểm tra RPO/RTO thực tế.
8. Chuyển traffic với monitoring, rate limits và rollback criteria.
9. Ghi **promotion time, authority epoch/term, recovery watermark**, owner và evidence.

### Split-brain

Nếu primary cũ chưa thực sự ngừng writes nhưng DR đã mở ghi, hai hệ có thể tạo **các cập nhật xung đột**. Khi failback, việc merge sai có thể làm dữ liệu bị xóa xuất hiện trở lại hoặc gửi duplicate event. Cần **fencing/leader epoch/lease protocol hoặc cơ chế consensus/cutover tương đương** theo hệ thống; không chỉ đổi DNS và hy vọng primary cũ tắt.

### Failback cần reconcile, không copy đè toàn bộ

Khi trở về primary, phải reconcile **new writes tại DR, deletion tombstones, recipient grants, external side effects, schema versions và event offsets**. Không dùng snapshot cũ của primary ghi đè bản DR mà bỏ qua các xóa hoặc giao dịch hợp lệ đã diễn ra trong thời gian failover.

### Notifications, payments và partner actions

Một reminder hoặc payment capture được thực hiện tại site DR **không nên bị chạy lại** do event replay khi failback. Cần **business idempotency keys, external reconciliation và consumer watermark**. Nếu một message chứa contact đã hết quyền chia sẻ, replay của consumer sau DR không được gửi lại cho partner dựa trên approval cũ.

## 24. DR copy retirement: cleanup sau phục hồi và sau drill

Sau DR hoặc drill, có thể còn:

- **Temporary restored DB volumes, snapshots và clones**.
- **Recovered application instances** với caches và logs.
- **Files giải nén/decrypted staging artifacts**.
- **Object versions, exports, search indexes và report snapshots**.
- **Temporary IAM roles, credentials, service accounts, signed URLs và key grants**.
- **Broker retry/DLQ và replay checkpoints**.
- **Test evidence** có thể vô tình chứa raw data.

### Cleanup workflow

1. Lập **manifest của resources đã tạo** trong DR run, owner và classification.
2. Tắt **active workloads** và outbound connectors.
3. Thu hồi **temporary IAM/session/key grants** và rotate secrets nếu đã dùng trong recovery.
4. Xóa/cloak **restored datasets, volumes, file exports, cache/indexes** theo retention và hold.
5. Kiểm tra **object versions/snapshots/replicas** còn lưu trong managed scope.
6. Đối soát **backup retention** để không vô tình xóa recovery points nền tảng còn cần.
7. Dọn **audit/log copies** theo schedule đã duyệt, không giữ raw diagnostics.
8. Ghi **per-target cleanup outcome**, PENDING/UNKNOWN nếu chưa kiểm chứng.
9. Review **incident lessons và policy drift**, cập nhật runbook.

### Không xóa nhầm bản copy cần cho recovery tiếp

Một operator có thể muốn “dọn DR region sau failback” bằng **xóa toàn bucket**. Điều này có thể phá backup generations và key references còn cần theo policy. Cleanup phải phân biệt **temporary restore artifacts** với **protected DR recovery sets** bằng ref/version/owner, không dựa vào tên thư mục mơ hồ.

## 25. Recovery runbook: ai làm gì và theo thứ tự nào?

Một DR copy hữu ích phải có **runbook được kiểm thử**, không chỉ một trang mô tả kiến trúc.

| Giai đoạn | Nhiệm vụ | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Declare** | Xác định disaster, authority, phạm vi và incident ref. | Quyết định, thời điểm, người có quyền. |
| **Contain** | Chặn write paths không an toàn, kiểm tra compromise, bảo vệ evidence. | Fencing/isolation decision. |
| **Select** | Chọn copy/point phù hợp với RPO và độ sạch/integrity. | Copy_ref, source position, validation. |
| **Authorize** | Cấp JIT restore/key access cho target hẹp. | Grant/expiry, SoD, actor và purpose. |
| **Provision** | Dựng network, IAM, KMS, DB, object store, app version. | IaC/dependency versions. |
| **Restore** | Khôi phục theo consistency/recovery order. | Restore job, checkpoints, errors. |
| **Reconcile** | Áp current deletion ledger, IAM, recipient và retention. | Ledger watermark, outcomes. |
| **Validate** | Kiểm tra business/security và no-egress trước cutover. | Test reports và gaps. |
| **Cut over** | Cấp write authority và chuyển traffic có kiểm soát. | Promotion epoch, health, timestamp. |
| **Fail back/retire** | Đồng bộ dữ liệu và dọn temporary copies/grants. | Cleanup evidence, residual risks. |

Một disaster có thể khiến owner chính không sẵn sàng. Cần **thẩm quyền thay thế có kiểm soát**, emergency approval logic và audit. **Break-glass** không phải quyền phá immutable backups hoặc xuất production data tới địa chỉ tùy ý. Runbook có thể tiết lộ topology, key paths và IAM roles nên cần giới hạn truy cập, không nhúng raw secrets.

## 26. Policy YAML: tạo và sử dụng DR copy theo mục đích

Ví dụ dưới đây là **governance policy dạng dữ liệu**, không phải cấu hình chạy trực tiếp cho một cloud vendor. RPO/RTO và các thời hạn phải do owner phê duyệt cho từng workload.

~~~yaml
policy_id: classified_disaster_recovery_copy
policy_version: 4
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  business: recovery_business_owner
  data: classified_data_owner
  security: data_protection_security
  platform: dr_platform_owner
default_decision: deny
scope:
  environments:
    - production
  allowed_services:
    - approved_booking_service
    - approved_order_service
  asset_selection: from_approved_recovery_manifest
  unknown_classification: hold_for_review
required_preconditions:
  - recovery_purpose_is_documented
  - current_inventory_and_classification
  - purpose_to_asset_and_field_mapping
  - verified_source_and_destination_accounts
  - region_and_recipient_conditions_approved
  - defined_rpo_rto_and_consistency_boundary
  - encryption_key_access_and_recovery_tested
  - retention_and_immutability_compatible
  - deletion_ledger_reconciliation_available
selection:
  include:
    - business_state_required_for_recovery
    - retained_attachments_with_valid_purpose
    - transaction_logs_and_outbox_state_if_needed
    - schema_and_configuration_versions_without_raw_secrets
    - minimal_deletion_and_access_reconciliation_metadata
  exclude_by_default:
    - temporary_plaintext_exports
    - raw_debug_request_response_payloads
    - production_data_cloned_into_tests
    - expired_analytics_derivatives
    - local_session_tokens_and_rebuildable_cache
  exceptions_require_owner_approval: true
protection:
  require_authenticated_copy_transport: true
  require_encryption_at_rest: true
  use_scoped_key_hierarchy: true
  segregate_backup_write_restore_delete_and_decrypt_roles: true
  deny_unapproved_cross_tenant_restore: true
  independent_failure_domain_required: true
  immutability_or_isolation: per_ransomware_threat_model
  prohibit_raw_keys_and_plaintext_in_audit: true
retention:
  schedule_ref: approved_recovery_retention_schedule
  protect_immutable_window: true
  hold_check_required: true
  prevent_unbounded_retention: true
  expire_unneeded_drill_clones: true
restore:
  require_authorized_incident_or_drill_ref: true
  provision_in_isolated_target_first: true
  require_integrity_and_key_validation: true
  enforce_current_deletion_ledger_before_serving: true
  enforce_current_identity_policy_and_recipient_registry: true
  block_outbound_side_effects_until_reconciled: true
  verify_application_business_invariants: true
  require_target_scoped_cleanup: true
monitoring:
  record_copy_and_restore_metadata_only: true
  alert_on_unusual_download_or_delete_attempts: true
  alert_on_backup_failure_or_restore_gap: true
  audit_retention_ref: approved_dr_audit_schedule
  require_restore_drill_evidence: true
review_triggers:
  - new_sensitive_field_or_tenant
  - new_region_account_or_provider
  - key_or_iam_policy_changed
  - rpo_rto_or_dependency_changed
  - deletion_retention_or_hold_policy_changed
  - ransomware_or_data_leak_incident
  - repeated_restore_failure
  - new_backup_generation_format
~~~

### Policy phải được enforce thật

**selection.include/exclude** ánh xạ vào backup jobs/manifests; **key/roles** sang IAM/KMS; **retention/immutability** sang lifecycle/vault; **restore gates** sang orchestration. Một thuộc tính **default_decision: deny** trong YAML không đủ nếu operator vẫn restore raw snapshots tới account bất kỳ.

Khi thêm trường nhạy cảm hoặc chuyển nhãn từ Internal sang Confidential, phải review **new and existing DR copies**, retention và quyền restore theo current policy. Approval cho contract/version cũ không tự mở rộng cho assets mới.

## 27. Recovery manifest: scope và tính toàn vẹn

Một **recovery manifest** ghi các thành phần nhất quán của một recovery set, không chỉ tên file DB dump.

~~~json
{
  "manifest_ref": "dr-manifest-demo-051",
  "manifest_version": 3,
  "recovery_service_ref": "booking-critical-flow",
  "source_environment_ref": "approved-prod-account-A",
  "destination_ref": "isolated-dr-account-B",
  "recovery_point_ref": "consistent-point-demo-051",
  "components": [
    {
      "component_ref": "booking-db-base-backup",
      "type": "DATABASE_BACKUP",
      "consistency_ref": "transaction-consistent",
      "asset_version_ref": "db-position-demo-310"
    },
    {
      "component_ref": "booking-pitr-log-chain",
      "type": "DATABASE_LOG_CHAIN",
      "range_ref": "wal-range-demo-310-420"
    },
    {
      "component_ref": "booking-attachments",
      "type": "OBJECT_VERSION_MANIFEST",
      "version_ref": "object-bundle-demo-018"
    },
    {
      "component_ref": "booking-outbox-state",
      "type": "BUSINESS_DELIVERY_CHECKPOINT",
      "version_ref": "outbox-checkpoint-demo-012"
    }
  ],
  "schema_version_ref": "booking-schema-v18",
  "application_build_ref": "approved-build-demo-202",
  "encryption_key_ref": "dr-keyring-ref-03",
  "current_deletion_ledger_required": true,
  "require_identity_and_recipient_reconciliation": true,
  "integrity_record_ref": "dr-integrity-demo-051",
  "retention_ref": "approved-recovery-schedule",
  "manifest_signature_ref": "protected-manifest-signature-demo",
  "recovery_state": "COPY_VERIFIED_RESTORE_NOT_YET_TESTED"
}
~~~

**Tất cả IDs là giả.** Manifest lưu refs, không chứa keys/ciphertext dump/personal values. Một bản DB ở mốc T cộng object versions tại T+15 phút chưa chắc tạo ra trạng thái nhất quán; cần **recovery positions/watermarks và consistency protocol** rõ.

Checksum giúp phát hiện corruption vô tình, nhưng muốn chống sửa/tráo manifest cần **authenticated provenance/signatures hoặc control tương đương**. Hash không tự chứng minh nguồn đáng tin nếu attacker sửa được cả backup và checksum.

## 28. SQL: copy registry, lifecycle và trạng thái restore

Schema gần PostgreSQL sau là minh họa **metadata inventory**, không lưu raw customer data.

~~~sql
CREATE TABLE dr_copy_registry (
    copy_ref VARCHAR(100) PRIMARY KEY,
    source_asset_ref VARCHAR(120) NOT NULL,
    recovery_service_ref VARCHAR(120) NOT NULL,
    source_scope_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(100) NOT NULL,
    destination_ref VARCHAR(160) NOT NULL,
    failure_domain_ref VARCHAR(100) NOT NULL,
    recovery_point_ref VARCHAR(120) NOT NULL,
    consistency_ref VARCHAR(80) NOT NULL,
    encryption_key_ref VARCHAR(120) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    immutable_until TIMESTAMPTZ,
    eligible_expiry_at TIMESTAMPTZ NOT NULL,
    lifecycle_state VARCHAR(30) NOT NULL,
    manifest_ref VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    last_verified_at TIMESTAMPTZ,
    CHECK (lifecycle_state IN (
      'CREATING', 'PROTECTED', 'RESTORE_ELIGIBLE',
      'RETENTION_EXPIRED', 'PURGE_PENDING', 'PURGED',
      'DEFERRED_BY_HOLD', 'UNKNOWN'
    ))
);

CREATE TABLE dr_restore_operations (
    operation_ref VARCHAR(100) PRIMARY KEY,
    copy_ref VARCHAR(100) NOT NULL
      REFERENCES dr_copy_registry (copy_ref),
    incident_or_drill_ref VARCHAR(120) NOT NULL,
    actor_ref VARCHAR(120) NOT NULL,
    target_environment_ref VARCHAR(160) NOT NULL,
    requested_recovery_point_ref VARCHAR(120) NOT NULL,
    deletion_ledger_watermark_ref VARCHAR(120),
    policy_version_ref VARCHAR(100) NOT NULL,
    state VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    CHECK (state IN (
      'AUTHORIZED', 'RESTORING', 'ISOLATED',
      'RECONCILING', 'VALIDATING',
      'READY_FOR_CUTOVER', 'CUTOVER_COMPLETE',
      'FAILED', 'CLEANUP_PENDING', 'CLOSED'
    ))
);
~~~

### 28.1. Tìm candidates hết retention

~~~sql
-- Chỉ chọn candidate để xem xét, KHÔNG phải lệnh xóa storage.
SELECT copy_ref, destination_ref, manifest_ref
FROM dr_copy_registry
WHERE eligible_expiry_at <= :trusted_now
  AND lifecycle_state IN ('PROTECTED', 'RESTORE_ELIGIBLE')
  AND (immutable_until IS NULL OR immutable_until <= :trusted_now);
~~~

Trước khi xóa, worker phải kiểm tra **current legal hold, owner approval, retention policy và object/version scope**. Query metadata không chứa mọi điều kiện, không cho tự xóa backups chỉ vì hết hạn trong DB.

### 28.2. Chuyển restore sang đối soát

~~~sql
UPDATE dr_restore_operations
SET state = 'RECONCILING',
    deletion_ledger_watermark_ref = :verified_current_watermark,
    updated_at = :trusted_now
WHERE operation_ref = :operation_ref
  AND state = 'ISOLATED';
~~~

**Affected rows = 1** chỉ chứng minh metadata chuyển trạng thái, không chứng minh ledger đã được áp. Bước READY_FOR_CUTOVER đòi **readback/security/business tests**, current IAM và deletion/retention reconciliation.

### 28.3. Multi-tenant isolation

Lookup restore operation phải kiểm tra **authorized service/tenant scope**, không chỉ copy_ref. Một copy ID khó đoán không thay authorization, và quyền admin cũng cần scope/approval theo classification.

## 29. Java/Spring Boot: policy gate trước restore

Ví dụ sau là **thiết kế minh họa**, không phải hệ thống DR production. Các interfaces cần được triển khai bằng identity, registry, storage, KMS và orchestration thật.

### 29.1. DTO

~~~java
package com.example.dr;

public record DrRestoreRequest(
    String copyRef,
    String incidentOrDrillRef,
    String approvedTargetEnvironmentRef,
    String requestedRecoveryPointRef
) {}

public record DrRestoreReceipt(
    String operationRef,
    String state,
    String correlationRef
) {}
~~~

Không cho client tự gửi **actor_ref, is_admin, skip_deletion_reconciliation, decrypt_key_material hoặc restore_to_any_url** rồi coi là quyền hợp lệ.

### 29.2. Workflow service

~~~java
package com.example.dr;

import org.springframework.stereotype.Service;

@Service
public class ScopedDrRestoreService {

    private final DrPolicy policy;
    private final DrCopyRegistry copies;
    private final DrRestoreOperationLedger operations;
    private final IsolatedRestoreOrchestrator orchestrator;
    private final DeletionAndAccessReconciler reconciler;
    private final SafeDrAudit audit;

    public ScopedDrRestoreService(
        DrPolicy policy,
        DrCopyRegistry copies,
        DrRestoreOperationLedger operations,
        IsolatedRestoreOrchestrator orchestrator,
        DeletionAndAccessReconciler reconciler,
        SafeDrAudit audit
    ) {
        this.policy = policy;
        this.copies = copies;
        this.operations = operations;
        this.orchestrator = orchestrator;
        this.reconciler = reconciler;
        this.audit = audit;
    }

    public DrRestoreReceipt requestRestore(
        TrustedActor actor,
        DrRestoreRequest request
    ) {
        VerifiedDrScope scope =
            policy.requireAuthorizedRestore(actor, request);
        DrCopy copy = copies.requireVerifiedCopy(scope);

        DrRestoreReceipt receipt =
            operations.recordIntentIfAbsent(scope, copy);

        // Always begin in approved isolated target environment.
        orchestrator.requestIsolatedRestore(
            scope, copy, receipt.operationRef()
        );

        audit.recordSafeEvent(
            scope, receipt.operationRef(), "RESTORE_REQUESTED"
        );
        return receipt;
    }

    public void validateForCutover(
        TrustedActor actor,
        String operationRef
    ) {
        VerifiedDrScope scope =
            policy.requireCurrentCutoverAuthority(actor, operationRef);

        ReconciliationReceipt result =
            reconciler.requireCurrentStateApplied(scope, operationRef);

        policy.requireValidatedSecurityAndBusinessState(scope, result);
        operations.markReadyForCutover(
            operationRef, result.verifiedWatermarkRef()
        );
        audit.recordSafeEvent(
            scope, operationRef, "CUTOVER_GATES_VERIFIED"
        );
    }
}
~~~

**Không biên dịch độc lập:** TrustedActor, DrPolicy, DrCopyRegistry, DrRestoreOperationLedger, IsolatedRestoreOrchestrator, DeletionAndAccessReconciler, SafeDrAudit, VerifiedDrScope, DrCopy và ReconciliationReceipt là abstractions. Implementation thật cần **durable jobs, idempotency, transaction/outbox, fencing, approvals, key recovery, audit reliability và cleanup**.

### 29.3. Trạng thái accepted khác completed

Một API có thể trả **202 Accepted** sau khi tạo operation. RESTORING chỉ nghĩa job đang chạy; **READY_FOR_CUTOVER** cần đạt integrity, business tests, current deletion/permission reconciliation và approval. Không báo DR successful sau khi mới gửi yêu cầu snapshot restore.

## 30. An toàn khi điều phối async DR jobs

Recovery liên quan nhiều nền tảng nên cần **operation_ref gắn copy/manifest/target/incident/policy**. Nếu request retry vì timeout, đối chiếu ledger trước khi tạo restore workspace thứ hai.

| Tình huống | Sai lầm | Hướng xử lý |
| --- | --- | --- |
| **Restore accepted nhưng API timeout** | Retry tạo nhiều raw clones. | Target receipt, idempotent operation, resource registry. |
| **Primary phục hồi khi DR đã promote** | Hai site cùng nhận writes. | Fencing, leader epoch/lease, controlled failback. |
| **KMS key unavailable** | Tắt encryption hoặc fallback secret. | Hold, approved key recovery, không fail-open. |
| **Deletion ledger unavailable** | Public API chạy ngay vì DB healthy. | Restricted mode, chờ ledger đủ tin cậy. |
| **Retry queue chứa DB dump** | Tạo thêm bản copy không inventory. | Opaque refs, secure orchestration. |
| **Drill cleanup lỗi** | Dữ liệu production tồn tại lâu ở test. | Per-resource cleanup ledger/escalation. |
| **Permission đổi giữa restore** | Dùng stale grant để decrypt/cutover. | Current IAM/policy revalidation trước bước nhạy cảm. |

Nếu dùng broker/outbox, command chứa **operation_ref, target_ref, state, correlation**, không raw snapshot hoặc key. At-least-once delivery cần idempotent consumers, conditional state transitions và durable outcomes; không khẳng định exactly-once xuyên DB/KMS/storage/network khi không có cơ chế bảo đảm.

## 31. Audit và evidence: bảo vệ bí mật của DR copy

Audit DR phải chứng minh **bản copy nào được tạo, ai có quyền, đã thử restore ra sao, kết quả và cleanup** mà không tạo một bản sao personal data thứ hai trong logs.

### Sự kiện DR minh họa

~~~json
{
  "event_ref": "dr-audit-demo-072",
  "operation_ref": "dr-operation-demo-031",
  "event_type": "DR_RECONCILIATION_VERIFIED",
  "actor_ref": "authorized-dr-operator-demo-03",
  "workload_ref": "isolated-dr-orchestrator",
  "incident_or_drill_ref": "approved-dr-drill-demo-12",
  "source_copy_ref": "dr-copy-demo-041",
  "manifest_ref": "dr-manifest-demo-051",
  "recovery_point_ref": "consistent-point-demo-051",
  "target_environment_ref": "isolated-dr-account-B",
  "policy_ref": "classified_disaster_recovery_copy:v4",
  "key_access_ref": "approved-key-grant-demo-032",
  "deletion_ledger_watermark_ref": "current-ledger-watermark-demo",
  "authorization_reconciled": true,
  "recipient_grants_reconciled": true,
  "business_validation_ref": "dr-validation-demo-078",
  "outcome": "ISOLATED_RESTORE_VALIDATED_NOT_YET_CUTOVER",
  "occurred_at": "2026-12-01T08:12:00Z",
  "correlation_ref": "dr-trace-demo-031"
}
~~~

Đây là **metadata giả**, nhưng actor, source copy, environment và timestamps vẫn có thể lộ cấu trúc hạ tầng hoặc liên kết cá nhân. Cần **access controls, integrity, retention, redaction và monitoring** cho audit.

### Phân biệt evidence theo trạng thái

| Event/evidence | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| **BACKUP_JOB_SUCCEEDED** | Job ghi theo API/driver đã hoàn tất. | Bản copy có thể restore thành ứng dụng chạy được. |
| **COPY_INTEGRITY_VERIFIED** | Bytes/manifest khớp theo phương pháp kiểm chứng. | Logic dữ liệu sạch hoặc không có secret/PII thừa. |
| **COPY_IMMUTABLE_UNTIL** | Copy có lock theo cấu hình được quan sát. | Không ai có quyền control-plane bypass hoặc key loss. |
| **RESTORE_STARTED** | Đã khởi tạo job. | Restore hoàn thành. |
| **RESTORE_STORAGE_COMPLETED** | DB/object đã khôi phục. | IAM/deletion/retention hoặc business workflows an toàn. |
| **DELETION_RECONCILED** | Ledger/policy trong scope đã được áp và kiểm chứng. | Mọi external offline copies đã biến mất. |
| **DRILL_VALIDATED** | Test run đạt các check được liệt kê. | Mọi workload/scenario chưa test đều chắc chắn phục hồi được. |
| **CUTOVER_COMPLETED** | Traffic/write authority được chuyển theo runbook. | Failback không còn vấn đề hoặc mọi sự kiện đã đối soát. |
| **CLONE_CLEANUP_CONFIRMED** | Target clones đã được xử lý theo evidence. | Recovery set nền tảng đã bị xóa hoặc mọi remote copy không tồn tại. |

### Không ghi raw data khi restore

**DB dump, access tokens, user messages, phone, address, raw DEK/KEK, object signed URL và diagnostic snapshots** không thuộc general audit. Logs/telemetry/trace cần **safe schemas** chỉ ghi references, outcome, duration và reason codes. Nếu case yêu cầu forensic image chứa raw data, đó là **asset riêng** cần approval/retention/hold và không được tự đồng bộ vào ticket rộng.

### Audit có thể phải chống sửa

Sự cố DR hoặc ransomware có thể do chính privileged actor gây ra. Xem xét **separation of logging plane, integrity protection, access review và immutable evidence** theo threat model. Tuy nhiên immutable audit retention cũng cần có giới hạn, không được dùng làm cớ giữ metadata vô hạn.

## 32. Metrics và mục tiêu chất lượng DR

**Backup count** không phải KPI đủ. Một hệ có 1.000 snapshots chưa chắc phục hồi được nếu keys mất hoặc tất cả snapshots đã chứa corruption.

| Chỉ số | Điều cần đo | Bẫy |
| --- | --- | --- |
| **Recovery copy coverage** | Những services/assets bắt buộc có recovery point hợp lệ. | Không kiểm tra dependencies hoặc copies ngoài inventory. |
| **Actual RPO achieved** | Khoảng cách từ thời điểm ngắt đến recovery point hợp lệ đã khôi phục. | Dùng timestamp backup tạo thay vì committed data watermark. |
| **Actual RTO achieved** | Thời gian từ mốc sự cố được định nghĩa đến service validated/safe. | Dừng đồng hồ khi VM start mà API chưa dùng được. |
| **Restore success rate** | Tỷ lệ drills đạt acceptance criteria. | Chỉ test download file, không test application logic. |
| **Clean recovery point confidence** | Recovery set được scan/validate chống corruption/compromise ở mức nào. | Mặc định bản mới nhất sạch. |
| **DR key availability** | Key/material đúng scope sẵn tại failure domain DR. | Chỉ test khi primary KMS vẫn còn hoạt động. |
| **Copy encryption/immutability coverage** | Tỷ lệ bản bắt buộc được bảo vệ theo policy. | Check cấu hình lock mà không test quyền phá/xóa. |
| **Cross-region and account review coverage** | Copies được phê duyệt đúng data-location/recipient. | Coi encryption là đủ cho mọi điều kiện. |
| **Deletion reconciliation coverage** | Restore đã kiểm tra ledger hiện hành, tombstones và permissions. | Một restore test không chứng minh mọi legacy backups an toàn. |
| **DR copy retention compliance** | Backup/clone có expiry và cleanup owner. | Bỏ qua object versions, cold tiers và drill clones. |
| **Privileged restore audit completeness** | Key decrypt, clone create, data export, restore và cutover có evidence. | Logs chứa raw payload gây rò PII. |
| **Unverified/partial gaps** | Workloads, targets, recipients và drills chưa kiểm chứng. | Gán UNKNOWN thành PASS. |

### Công thức và định nghĩa cohort

~~~text
copy_coverage =
  recovery_required_assets_with_valid_recovery_sets
  / discovered_recovery_required_assets

restore_drill_success_rate =
  drill_runs_meeting_all_declared_acceptance_checks
  / completed_drill_runs_in_same_cohort

deletion_restore_compliance =
  isolated_restores_with_verified_current_deletion_guards
  / isolated_restores_required_to_apply_guards

dr_cleanup_coverage =
  temporary_restore_resources_with_verified_cleanup_or_valid_hold
  / discovered_temporary_restore_resources
~~~

Khi mẫu số bằng 0, dùng **NO_DATA/NOT_APPLICABLE** thay vì 100%. Nêu **cohort, time window, measurement points, workload/tier và uninstrumented paths**.

### RTO và RPO minh họa có mốc đo rõ

Giả sử một workload có **mục tiêu RPO 15 phút, RTO 2 giờ** (chỉ là ví dụ). Nếu vùng chính lỗi lúc **10:00**, recovery point phù hợp cuối cùng phản ánh commit tới **09:50**, và service chỉ bắt đầu an toàn trở lại lúc **11:20**, thì **observed data loss window khoảng 10 phút**, **observed restore time khoảng 80 phút** theo mốc giả định. Điều này có thể đạt mục tiêu trong kịch bản được đo, **nhưng chưa chứng minh** các mục tiêu khi cả KMS bị mất hoặc backup mới nhất chứa corruption.

### KPI không thay data-protection assessment

DR thành công về availability nhưng phục hồi dữ liệu đã xóa hợp lệ là **vi phạm chất lượng vòng đời**. Chỉ gọi **DR validation PASS** khi cả **business functionality, security boundary và deletion/retention** theo scope test đều được đánh giá.

## 33. Failure modes và safe fallback

| Sự cố | Phản ứng phù hợp |
| --- | --- |
| **Backup writer không có quyền** | Job fail rõ, alert; không dùng admin root token rộng. |
| **Primary bị compromise** | Chọn clean copy qua incident review, không auto-promote bản mới nhất. |
| **Copy transfer corruption** | Integrity check fail, chọn recovery point khác hoặc tái tạo. |
| **Backup manifest thiếu attachment** | Mark recovery incomplete, không tuyên bố app restorable. |
| **PITR log chain có gap** | Không giả RPO đạt; ghi earliest safe point và limitation. |
| **DR region unavailable** | Kích hoạt alternative failure domain nếu được thiết kế; không chuyển data trái policy tùy ý. |
| **DR KMS key unavailable** | Hold và dùng approved key recovery; không bỏ encryption/verification. |
| **Restore permission quá rộng** | Chặn JIT grant, review scope, không đưa snapshot vào shared dev account. |
| **Immutable retention bị cấu hình sai** | Escalate, không tuyên bố ransomware-resistant khi chưa kiểm chứng. |
| **Deletion ledger không cập nhật** | Không public serve stale data; restricted/quarantine mode đến khi reconcile. |
| **Old consent/grant/recipient restored** | Revoke/re-evaluate current state trước egress. |
| **Search rebuild tái hiện raw content** | Dừng rebuild, reapply deletion tombstones, kiểm thử lineage. |
| **Replicated secret bị lộ** | Rotate/revoke credentials và điều tra; restore không phục hồi token cũ. |
| **Failover split-brain** | Fencing/chặn writes, reconcile conflicts qua playbook. |
| **External payment/notification chạy trùng** | Idempotency và đối soát với provider; không replay mù. |
| **Drill sinh raw clones ngoài scope** | Contain, ACL restrict, cleanup và incident review nếu cần. |
| **Vault retention expired nhưng job purge lỗi** | Alert/lifecycle retry, không claim deleted khi còn copy. |
| **Backup restore xong chưa có application validation** | Giữ ISOLATED/VALIDATING, không coi storage restore là DR hoàn tất. |

### Phân biệt fail-safe với bỏ luôn nhiệm vụ DR

Nếu không thể restore ngay vì thiếu ledger hoặc KMS, có thể cho **một phần chức năng không truy cập PII** hoạt động theo **preapproved degraded mode**, nhưng không chuyển toàn bộ dữ liệu sang public API mà không kiểm tra quyền. Một **graceful degradation** cần được thiết kế từ trước và kiểm thử, không được ứng biến bằng việc tắt authentication hoặc DLP.

### Bản sao phục hồi cũng có thể là mục tiêu xóa ác ý

Không cho **delete_copy(copy_ref)** từ API người dùng thường hoặc từ script có quyền organization-wide. Destructive actions cần **resource type, owner, approved lifecycle, hold check, exact copy/version và dual-control** ở mức rủi ro tương ứng. Nếu thấy hàng loạt yêu cầu shorten retention hoặc delete immutable copies, coi là **security signal cần triage**.

## 34. Ma trận kiểm thử Disaster recovery copy

Một bản DR đạt yêu cầu khi có thể khôi phục **đúng dữ liệu và chức năng còn được phép**; vì vậy cần test **availability, consistency, integrity, privacy/security và retention**. Những trường hợp sau dùng **fixture dữ liệu giả**, không yêu cầu xóa production hoặc chuyển PII thật vào môi trường không được duyệt.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Copy selection** | Temporary raw CSV không có trong approved manifest. | Không tự copy sang DR; inventory ghi exclusion đúng. |
| **Required dependency** | DB backup tồn tại nhưng attachment manifest bị thiếu. | Recovery set bị đánh dấu INCOMPLETE, không giả thành công. |
| **Unlabeled asset** | New debug volume chưa classification. | Hold/review, không tự copy công khai hoặc bỏ qua silently. |
| **Confidential asset** | DR copy chứa contact records theo approved purpose. | Phân loại giữ nguyên, IAM/key/region/retention đúng scope. |
| **Aggregation risk** | Snapshot tập hợp nhiều tenants. | Blast radius và restore access được review, tenant isolation. |
| **Wrong region** | Destination không có trong approval. | Không tạo bản copy tại region ngoài policy. |
| **Wrong account** | Backup writer bị đổi target tới personal/dev account. | Deny, kiểm tra destination identity. |
| **Cross-tenant restore** | Operator có quyền tenant A yêu cầu restore dataset B. | Deny trước decrypt/copy. |
| **Backup writer IAM** | Writer cố xóa hoặc đọc plaintext snapshot. | Deny theo quyền đã tách. |
| **DR operator IAM** | Restore role chưa có approval đòi export raw data. | Deny; restoration khác business read. |
| **Self approval** | Actor cấp quyền high-impact restore cho chính mình. | SoD policy chặn nếu yêu cầu độc lập. |
| **Expired JIT access** | Grant DR hết hiệu lực trước decrypt. | Revalidate, deny hoặc xin lại theo policy. |
| **KMS primary outage** | Primary region KMS không thể truy cập. | DR key recovery path hoạt động theo approval hoặc fail safely. |
| **Wrong KMS key context** | Ciphertext/DEK context không khớp manifest. | Authenticated decrypt fail, không bỏ integrity validation. |
| **Key destruction** | Shared KEK dùng cho nhiều valid backups. | Không hủy tùy tiện gây mất dữ liệu hợp lệ. |
| **Transport integrity** | Copy transfer bị sửa một phần. | Integrity/provenance check phát hiện, không promote. |
| **Malformed manifest** | Copy manifest bị thêm component trái quyền. | Reject/hold, không restore arbitrary asset. |
| **Snapshot consistency** | Crash-consistent image cần DB recovery. | DB recovered state/invariants hợp lệ hoặc báo failure. |
| **PITR log gap** | Missing WAL/binlog segment trong recovery window. | Không claim RPO đạt, chọn point có evidence. |
| **Cross-system consistency** | DB state và event offsets lệch nhau. | Outbox/inbox, idempotency, reconciliation xử lý duplicate/missing events. |
| **Async replica lag** | DR replica lùi sau source. | Đo actual RPO từ committed data watermark. |
| **Logical corruption replication** | Primary có dữ liệu bị sửa trước khi replicate. | Có clean recovery point độc lập hoặc báo limitation. |
| **Ransomware copy deletion** | Compromised production identity cố xóa DR copy. | Isolated/immutable control chặn trong scope được kiểm chứng. |
| **Control-plane privilege** | Organization/root-like admin cố đổi retention. | Alert/dual control/hard protection theo threat model. |
| **Old backup contains deleted data** | Restore snapshot trước privacy deletion. | Current ledger/tombstones apply trước public serving. |
| **Deletion ledger rollback** | Ledger phục hồi cùng snapshot cũ thiếu records mới. | Reconcile với independent current ledger, không fail-open. |
| **Old authorization** | User role hoặc partner grant từng active, nay revoked. | Restore áp current permissions, không tái mở quyền. |
| **Expired DLP exception** | Backup chứa exception cũ. | Không dùng exception sau restore, policy hiện hành được xác minh. |
| **Replayed notification** | Broker replay event ở DR. | Không gửi email/SMS/payment side effect trùng trái workflow. |
| **Cached token in image** | DR image chứa token đã lộ hoặc hết hạn. | Không dùng lại; rotate/revoke và hạn exposure. |
| **Search reindex** | Dữ liệu đã xóa xuất hiện trong index sau restore. | Reindex áp deletion guard, không phục vụ lại. |
| **Restore to test env** | Operator muốn full prod clone trên shared staging. | Deny hoặc dùng isolated approved workflow; synthetic mặc định. |
| **Egress during drill** | Notification worker ở restore lab gọi provider thật. | Egress bị chặn/mock, không gửi tới khách. |
| **DR drill cleanup** | Temporary DB/object/volume còn sau drill. | Per-target cleanup, owner escalation nếu pending. |
| **Immutable expiry** | Retention hết nhưng object vẫn được giữ. | Lifecycle alert, purge đúng policy/hold, evidence riêng. |
| **Valid legal hold** | DR copy chứa record dưới hold đúng scope. | Không phá data còn nghĩa vụ giữ; access hạn chế. |
| **Hold release** | Hold kết thúc, retention đã qua. | Recalculate expiry và cleanup theo policy. |
| **Failover split-brain** | Primary cũ vẫn nhận writes sau DR promotion. | Fencing/leader epoch chặn hoặc reconcile có cơ chế. |
| **Failback merge** | DR site có writes mới và deletion tombstones. | Không overwrite bằng stale primary snapshot; reconcile. |
| **Audit leakage** | Fixture marker giả xuất hiện trong debug logs. | Test fail, loại raw payload khỏi logs/telemetry. |
| **Partial evidence** | Storage restore pass, business validation fail. | Chưa READY_FOR_CUTOVER, report partial/failure. |
| **Missing cleanup evidence** | API xóa DR drill clone trả 202. | Không claim physical purge tới khi outcome được xác minh. |
| **Emergency access** | Operator break-glass không incident ref/expiry. | Deny hoặc yêu cầu approved emergency workflow. |
| **Production data in CI** | Test job yêu cầu raw customer dataset. | Không cấp; dùng synthetic data/test keys hoặc protected drill scope. |
| **Recipient copy beyond scope** | DR vendor được cấp download không cần thiết. | Revoke/deny, incident/contract follow-up nếu đã nhận. |

### Test thành công của từng tầng

- **Copy-level:** dữ liệu đúng scope, bytes/integrity/provenance có evidence.
- **Restore-level:** database/object/schema/keys được khôi phục và dùng được.
- **Application-level:** business invariant, auth, connectivity và dependencies đúng.
- **Privacy-level:** retention, deletion ledger, grants, DLP, tenant/recipient restrictions được áp trước egress.
- **Lifecycle-level:** temporary clones/grants/logs được cleanup; immutable copies có lịch và owner.

**Không lấy một HTTP 200, snapshot status AVAILABLE hoặc DB ping để chứng minh tất cả tầng đạt.** Với ca DENY, còn phải xác minh **không có clone được tạo, key access, raw export hoặc network egress** ngoài quyền.

## 35. Gherkin: tiêu chí nghiệm thu DR copy an toàn

~~~gherkin
Feature: Classified and privacy-safe disaster recovery copies

  Scenario: Recovery copies contain only approved assets
    Given a booking service has an approved recovery manifest
    And a temporary plaintext CSV export is not required for recovery
    When the backup writer creates a protected recovery set
    Then only authorized assets are included in the copy manifest
    And the temporary export is not copied by default

  Scenario: A backup job succeeded but application recovery is incomplete
    Given the database snapshot exists and passed a storage checksum
    But a required attachment version manifest is missing
    When a DR validation job checks the recovery set
    Then the set is marked incomplete for the declared workload
    And the job does not report a successful full application restore

  Scenario: Backup writer cannot delete independent recovery copies
    Given a backup writer identity can create copies in an isolated vault
    When the same identity attempts to remove a protected copy
    Then the deletion request is denied by the configured control
    And a safe security event is recorded

  Scenario: DR restore requires current authority
    Given an operator has no approved incident or drill scope
    When the operator requests a restore of confidential customer data
    Then the policy gate denies the operation
    And no raw clone or decryption grant is created

  Scenario: Disaster recovery is not dependent on primary KMS
    Given the approved DR design includes an independent key recovery path
    And the primary KMS is unavailable
    When an authorized isolated DR drill begins
    Then the scoped key recovery procedure is evaluated and tested
    And production-wide decrypt access is not granted by default

  Scenario: Old backup cannot resurrect legitimately deleted data
    Given an old DR snapshot contains message M before its approved deletion
    And current deletion history confirms the message is no longer eligible
    When the snapshot is restored to an isolated target
    Then the current deletion history is applied before public serving
    And message M remains nonservable in API, search and cache

  Scenario: Restored grants and recipients are revalidated
    Given partner A's data sharing permission expired after the snapshot
    When the system restores the old policy database
    Then current recipient and permission state is reconciled
    And partner A cannot resume an expired data transfer

  Scenario: An isolated restore drill does not send real notifications
    Given a restore drill uses approved production-like dependencies
    And the environment is configured to block external side effects
    When queued notifications are replayed for validation
    Then no real customer receives an email or SMS from the drill
    And the drill records test outcomes without raw contact data

  Scenario: Corruption in the latest copy requires selecting a clean point
    Given the newest recovery set fails integrity or incident checks
    When the recovery coordinator evaluates candidate copies
    Then the invalid set is not promoted to production
    And the actual achievable recovery point is reported transparently

  Scenario: Failover prevents concurrent active writers
    Given the old primary may still accept writes
    When the DR site is promoted to active service
    Then the documented fencing or leader protocol is applied
    And concurrent conflicting write authority is prevented or safely managed

  Scenario: Immutable retention does not bypass deletion obligations
    Given a legitimate deletion occurred after an immutable DR snapshot
    And the snapshot remains within an approved recovery retention window
    When deletion status is reviewed
    Then the protected copy is restricted to recovery use
    And the expiry and restore reconciliation plan are recorded
    And no global immediate-erasure claim is made without evidence

  Scenario: Recovery workspace is cleaned after a drill
    Given a DR drill created temporary restored volumes and grants
    When the authorized drill ends
    Then temporary resources are retired under an approved manifest
    And each cleanup outcome is verified or tracked as pending
    And protected foundational recovery copies remain intact

  Scenario: Failback preserves DR writes and deletion decisions
    Given new business writes and deletion tombstones occurred at the DR site
    When the team initiates failback to a recovered primary
    Then the reconciliation plan accounts for new writes and tombstones
    And older primary snapshots cannot silently overwrite valid changes

  Scenario: Auditing does not copy confidential content
    Given a synthetic recovery fixture contains a distinctive fake marker
    When a backup and restore drill runs
    Then general audit events contain approved metadata only
    And the marker does not appear in unapproved logs or review tickets
~~~

Các scenario là **acceptance criteria mẫu, chưa phải test đã chạy**. Khi triển khai, phải xác định observability tại copy, KMS, IAM, storage, application, broker, audit và deletion ledger; dùng fixture giả hoặc protected drill được phê duyệt.

## 36. Tình huống xuyên suốt: DR cho nền tảng đặt lịch đa tenant

### 36.1. Bối cảnh

Một nền tảng đặt lịch dùng các service:

- **Appointment Service:** trạng thái đặt lịch, thời gian, địa điểm, tenant và người dùng.
- **Contact Vault:** email/phone được mã hóa, phục vụ notification khi đủ điều kiện.
- **Payment Adapter:** reference/outcome, tích hợp provider ngoài.
- **Messaging/Support Service:** các ticket/hội thoại có body và attachments.
- **Notification Worker:** gửi email/SMS sau khi tạo lịch, có outbox/inbox.
- **Analytics/Search:** index và báo cáo dẫn xuất.
- **Identity/Policy Service:** role/tenant/assignment, purpose, consent/processing state.
- **KMS/HSM:** bảo vệ dữ liệu nhạy cảm và secrets.
- **Object Store + Broker:** file đính kèm, outbox/events, retry/DLQ.
- **Backup Vault/DR Region:** snapshot/PITR và recovery copies.

Data inventory có các trường:

~~~text
appointment_ref, tenant_ref, customer_ref,
appointment_time, location_code, appointment_status,
contact_email, contact_phone, free_text_note,
payment_reference, support_message_ref, attachment_ref,
assigned_venue_ref, created_at, updated_at,
retention_ref, deletion_version
~~~

Một nhóm đề xuất mỗi giờ **clone toàn bộ production database, logs, cache, session data và temporary exports** sang một DR account trong region khác. Mục tiêu là RTO/RPO thấp. Tất cả DR operators có thể tải snapshot về máy để “test nhanh”; chưa có key-recovery drill, deletion ledger tách biệt hoặc cleanup.

### 36.2. Phân tích thiết kế ban đầu

| Quyết định | Vấn đề | Thiết kế lại |
| --- | --- | --- |
| **Copy tất cả data/log/cache** | Đưa raw contact/debug payload/expired exports sang DR. | Purpose-to-asset mapping, exclude transient, rebuild derived. |
| **Mọi operator được tải snapshot** | Mở rộng business read và leakage surface. | JIT isolated restore, owner approval, key separation. |
| **DR account cùng admin credentials prod** | Attacker có thể phá cả nguồn và bản copy. | Failure/control-plane isolation phù hợp threat model. |
| **Không có PITR/event consistency plan** | DB khôi phục nhưng notification/payment bị duplicate/lost. | Recovery positions, outbox/inbox và idempotency. |
| **Key chỉ ở primary KMS** | Region chính mất thì không thể decrypt backup. | Approved DR key recovery path, drill khi primary unavailable. |
| **Không theo dõi deletion history** | Dữ liệu đã xóa hợp lệ sống lại sau restore. | Independent deletion ledger và pre-serving reconciliation. |
| **Không quản lý region/location** | Có thể vi phạm điều kiện chia sẻ/lưu trữ đã duyệt. | Recipient/region/contract governance trước copy. |
| **Drill dùng dữ liệu thật trên staging** | Dữ liệu cá nhân lan sang môi trường kém bảo vệ. | Synthetic mặc định, isolated protected drill khi bắt buộc. |
| **Báo Backup OK là DR OK** | Chưa test key, app, consistency, failover. | Business-level restore drill và evidence. |
| **Không có copy expiry** | Over-retention, storage và key risk. | Retention owner, immutable window, lifecycle evidence. |

### 36.3. Mô hình mục tiêu

Một **Recovery Service Plan** có thể chia thành:

| Service/asset | Khả năng cần phục hồi | Copy strategy |
| --- | --- | --- |
| **Appointment DB** | Lịch còn hiệu lực, trạng thái và transaction consistency. | Protected snapshots + PITR/replica tùy mục tiêu, restore drills. |
| **Contact Vault** | Chỉ field còn purpose và permission sau restore. | Encrypted protected copy, key-recovery plan riêng. |
| **Outbox/inbox state** | Không phát thông báo trùng. | Restore checkpoint + external idempotency/reconciliation. |
| **Attachment objects** | Truy cập file còn retention hợp lệ. | Versioned object manifest, encrypted copy và owner. |
| **Search index/BI cache** | Search/report không được phục hồi nội dung đã xóa. | Ưu tiên rebuild theo ledger; backup nếu RTO yêu cầu và đã thẩm định. |
| **Secret/config** | Service chạy với current credentials. | IaC/schema/config version + secret-manager recovery, không raw env dump. |
| **Temporary exports** | Hầu hết có thể tạo lại hoặc hết mục đích. | Exclude mặc định, exceptional retention chỉ có owner. |
| **Deletion ledger** | Chống resurrection. | Protected current-state/history source độc lập với snapshot được rollback. |

### 36.4. Giả định sự cố

1. **08:00:** primary data còn bình thường, snapshot/PITR hoạt động.
2. **08:20:** một user được xóa dữ liệu message hợp lệ; ledger ghi deletion version và target outcome.
3. **08:40:** venue assignment của một lịch chuyển từ đối tác A sang B, quyền A bị thu hồi.
4. **09:00:** một sự cố nghiêm trọng khiến region chính không khả dụng.
5. **09:10:** team DR chọn copy tại mốc **08:00** vì điểm mới hơn chưa được chứng minh sạch/consistent.
6. **09:30:** copy được phục hồi trong vùng cô lập; **message đã xóa tại 08:20 và assignment cũ của A vẫn có trong snapshot**.
7. **09:40:** reconcile current deletion ledger, identity/partner registry và xử lý updates ngoài snapshot qua recovery protocol được duyệt.
8. **10:15:** business tests đạt; chỉ khi đó mới có thể xem xét cutover theo authority.

**Các mốc chỉ là dữ liệu minh họa**; không phải lời khẳng định có thể thực hiện đúng thời gian trong mọi hệ thống. Nếu **current ledger/assignment state không sẵn**, team phải ghi UNKNOWN và dùng safe/degraded mode thay vì phục vụ dữ liệu cũ cho A.

### 36.5. Sequence khôi phục có gates

~~~mermaid
sequenceDiagram
    actor O as DR operator
    participant PDP as Incident/policy approval
    participant INV as Protected copy inventory
    participant KM as Approved DR key recovery
    participant ENV as Isolated restore environment
    participant LED as Independent deletion/access ledger
    participant TEST as Business/security validators
    participant ROUTE as Traffic/write authority
    participant AUD as Safe audit
    O->>PDP: Request scoped restore for incident
    PDP->>PDP: Verify actor, purpose, tenant and destination
    PDP-->>O: Short-lived authorized operation
    O->>INV: Select verified recovery copy/manifest
    INV-->>O: Copy ref and provenance
    O->>KM: Request scoped key access
    KM-->>O: Approved recovery-key capability
    O->>ENV: Restore copy into isolated target
    ENV->>ENV: Verify integrity and consistent state
    ENV->>LED: Fetch current deletion and grant decisions
    LED-->>ENV: Trusted ledger watermark and current policy
    ENV->>ENV: Apply tombstones, revoke old grants, block replay
    ENV->>TEST: Run business and data-protection validation
    TEST-->>PDP: Results and known gaps
    PDP-->>ROUTE: Authorize fenced cutover only if gates pass
    ROUTE-->>O: Controlled service promotion outcome
    ENV->>AUD: Operation and validation metadata only
~~~

**Không truyền raw DEK qua actor O**; sơ đồ biểu thị authorized capability flow. Thực tế key operations có thể diễn ra trong service/HSM, không lộ key cho người vận hành. Ngoài ra, **kết quả restore** khác **chứng cứ recipient đã xóa bản offline**.

### 36.6. Kết quả trong các biến thể

| Tình huống | Quyết định |
| --- | --- |
| Snapshot chứa contact cần thiết nhưng encryption key không restore được. | Chưa đủ phục hồi; dùng key recovery plan hoặc report blocker. |
| Ledger hiện hành chứng minh message M đã xóa. | Không phục vụ M; purge/guard ở restored DB/search/caches. |
| Đối tác A đã mất assignment. | Không restore sharing grant cũ; không gửi event/reports cho A. |
| Outbox event tại snapshot đã được gửi ở production trước disaster. | Reconcile/idempotency, tránh gửi lại SMS/payment. |
| Immutable copy vẫn chứa record đã xóa tới kỳ hạn. | Hạn quyền recovery-only, ghi expiry và anti-resurrection. |
| Restore lab có network tới nhà cung cấp SMS thật. | Chặn egress hoặc mock; không để drill tự gửi tin tới khách. |
| Primary trở lại và nhận writes trùng. | Fencing/leader protocol; không copy đè hai DB. |
| DR drill kết thúc, clone còn dữ liệu thật. | Cleanup ledger/owner, xóa đúng targets; không để staging clone vô hạn. |

### 36.7. Đánh giá thành công

Không chỉ đo “database khởi động”. Một recovery validation đạt khi **các dịch vụ thuộc mục tiêu chạy với consistency đúng, keys/permission hợp lệ, dữ liệu đã xóa không tái xuất, recipient cũ không nhận dữ liệu, không phát side effects trùng, audit không lưu raw payload và cleanup có owner**.

## 37. Bài tập thực hành: thiết kế DR copy cho dịch vụ đa tenant

### 37.1. Đề bài

Bạn phụ trách một nền tảng thương mại điện tử:

~~~text
order_ref, tenant_ref, customer_ref,
recipient_phone, delivery_address, order_status,
payment_reference, support_note, message_ref,
attachment_ref, partner_assignment_ref,
created_at, updated_at, deletion_version
~~~

Hệ thống sử dụng **PostgreSQL, object storage, Redis, Kafka, search index, KMS, partner API, notification service, audit và backup vault**. Một security assessment yêu cầu:

1. Tiếp tục chức năng order-status và giao hàng sau mất region.
2. Chống mất backup khi production account bị compromise.
3. Không copy secrets, debug payload hoặc expired exports vô căn cứ.
4. Kiểm soát region/tenant boundaries và dữ liệu recipient.
5. Không hồi sinh dữ liệu đã được xóa theo retention.
6. Không gửi lại notification/payment khi broker replay.
7. Chứng minh RPO/RTO **bằng một drill thực**, không chỉ cấu hình.
8. Dọn môi trường restore chứa dữ liệu thật sau khi kết thúc.

Nhóm kỹ thuật đề xuất:

~~~text
1. Replicate toàn bộ database synchronously sang region DR.
2. Không cần backup độc lập vì có replica.
3. Mọi admin có thể decrypt và tải snapshots.
4. Backup logs, cache, temporary CSV và CI artifacts cùng DB.
5. Giữ các copies vô hạn để dự phòng mọi sự cố.
6. Test restore bằng full production clone vào shared staging.
7. Chỉ dùng key của KMS ở primary region.
8. Khi primary mất, mở DR API trước rồi xử lý permissions sau.
9. Restore cả token/recipient grants từ snapshot cũ.
10. Nếu database healthcheck pass, tuyên bố DR thành công.
11. Không cần cleanup vì region DR chỉ dùng cho disaster.
12. Sau failback, copy snapshot primary cũ ghi đè DR.
~~~

### 37.2. Nhiệm vụ

1. Phân tích **ít nhất mười hai rủi ro** trong đề xuất và phân loại **availability, integrity, confidentiality, privacy lifecycle và operations**.
2. Lập **BIA/tier mapping** cho order status, payment, notification, support, search và analytics.
3. Đề xuất **RPO/RTO** có lý do, consistency boundary và thứ tự phục hồi cho từng nhóm workload.
4. Vẽ **dependency/data flow map** chứa DB, KMS, secrets, broker, object store, audit, deletion ledger và recipients.
5. Xây **purpose-to-copy matrix**: Required/Conditional/Derivable/Not Needed, đặc biệt với raw debug logs, cache và temporary export.
6. Chọn **topology**: hot/warm/cold + independent protected recovery point, giải thích threat model ransomware.
7. Thiết kế **copy registry** gồm owner, classification, source, destination, key, recovery point, immutability, retention, last drill.
8. Tạo **YAML policy** cho backup selection, destination, IAM, key scope, retention, current-deletion reconciliation và cleanup.
9. Xây **recovery manifest** cho PostgreSQL PITR, attachment versions, schema/config, outbox/inbox state.
10. Mô tả **restore key** nếu primary KMS outage; không lưu raw key trong backup admin account.
11. Chỉ định **separation of duties** giữa backup writer, restore operator, key custodian và reviewer.
12. Xử lý **immutable copy** chứa một message đã bị xóa hợp lệ: trạng thái, hạn quyền, expiry, restore guard và evidence.
13. Đề xuất **independent deletion ledger** và trình tự áp trước khi public serving.
14. Thiết kế **failover/failback** chống split-brain và tránh replay các thông báo đã gửi.
15. Viết **SQL metadata registry** và workflow conditional state transition cho restore operation.
16. Viết pseudocode **Spring Boot** thực thi authorization trước restore và validate trước cutover.
17. Lập kế hoạch **isolated DR drill** dùng synthetic fixtures, cộng một protected production-like drill nếu thật sự cần.
18. Xác định **cleanup manifest** sau drill, phân biệt temporary clones với foundational backups.
19. Viết **ít nhất 15 test cases** gồm wrong region/tenant, KMS outage, missing log chain, ransomware, deletion resurrection, revoked grants, duplicate notification, unsafe staging và cleanup.
20. Thiết kế dashboard đo **actual RPO/RTO, restore validation, key readiness, current-deletion compliance, copy coverage/retention và known gaps**.
21. Viết incident runbook khi phát hiện **snapshot mới nhất bị corruption hoặc compromised**, nêu cách chọn clean point.
22. Giải thích vì sao **mã hóa và replica không đủ** để chứng minh vừa phục hồi được vừa bảo vệ quyền dữ liệu.

### 37.3. Gợi ý câu trả lời tối thiểu

| Asset | Có cần trong DR không? | Cách làm đúng hướng |
| --- | --- | --- |
| **Order state và reference** | R | Snapshot/PITR consistency, restore validation. |
| **Customer contact đang cần cho giao hàng** | C | Encrypted scope, key recovery, current assignments. |
| **Payment authorization secret** | Không để raw trong DB/export tùy tiện. | Secret manager/provider-specific recovery, no extra copies. |
| **Attachments hợp lệ** | C/R theo nghiệp vụ. | Version manifest, encryption, retention, restore drill. |
| **Search cache** | D thường xuyên. | Rebuild từ state đã reconcile xóa. |
| **Outbox/inbox/consumer checkpoints** | C/R theo consistency model. | Idempotency, recovery point coordination. |
| **Temporary CSV/debug body logs** | N mặc định. | Exclude, governed exception nếu thật sự cần. |
| **Current deletion ledger** | R | Independent protected history, restore guard. |
| **Audit metadata cần giữ** | C | Retention riêng, không copy raw payload. |

### 37.4. Đầu ra mong đợi

Người học nên nộp một **recovery design sheet**, **copy inventory**, **BIA/RPO/RTO decision table**, **YAML policy**, **JSON manifest**, **Mermaid architecture**, **restore runbook có gates**, **test matrix**, **cleanup plan** và **audit/evidence schema**.

Một lời giải tốt giải thích được **nếu primary và primary KMS đều mất, bản DR nào có thể được giải mã để phục hồi business state**, đồng thời chứng minh **message/PII đã hết retention và quyền đối tác đã bị revoke không được phục vụ lại**.

## 38. Anti-pattern: bản DR có nhiều nhưng không an toàn hoặc không dùng được

| Anti-pattern | Hậu quả | Cải thiện |
| --- | --- | --- |
| **“Có replica là đủ DR.”** | Logical delete/corruption/ransomware lan sang replica. | Independent clean recovery points và restore drills. |
| Backup nhiều nhưng **không test restore**. | Không biết schema/key/dependency có khả dụng. | Full application-level validation theo RPO/RTO. |
| **Copy mọi thứ** vì sợ thiếu. | Over-retention, raw logs và secrets lan sang DR. | Purpose-to-copy mapping, exclude/rebuild, owner approval. |
| Copy full production data sang **shared staging**. | Mở rộng người đọc và rò tenant/PII. | Synthetic mặc định, isolated protected drill khi cần. |
| Không có **copy registry/owner**. | Không biết copy nào hết hạn, chứa gì, ở đâu. | Inventory, classification, manifest/version, retention evidence. |
| **Backup writer** có quyền delete/decrypt tất cả. | Một credential compromise có thể phá hoặc lộ mọi bản. | Segregated roles, JIT, least privilege. |
| DR copy nằm cùng control plane/keys không cách ly. | Attacker prod dễ phá DR. | Threat-model-based account/key/retention isolation. |
| **WORM** tự được gọi chống ransomware tuyệt đối. | Key/control plane hoặc cấu hình lock vẫn có lỗ hổng. | Kiểm tra destructive permissions, key recovery và drill. |
| Giữ immutable backup **vô thời hạn**. | Data đã hết purpose còn tồn tại, tăng rủi ro. | Có retention được phê duyệt và expiry controls. |
| Xóa sớm **shared key** để xóa một record. | Mất khả năng phục hồi các records hợp lệ khác. | Key scope và lifecycle review, granular crypto-erasure nếu phù hợp. |
| Không có phương án khi **primary KMS mất**. | Backup còn nhưng không decrypt được. | Approved DR key-recovery process được thử thực tế. |
| Lưu raw **DEK/KEK/secret** cùng snapshot. | DR copy trở thành kho khóa và dữ liệu. | KMS/secret manager, scoped access, separate protection. |
| **Encryption at rest** được coi là bảo vệ mọi insider. | Operator có decrypt IAM vẫn tải plaintext. | Object/field authorization, SoD và audit. |
| **Checksum** được coi chứng minh bản copy không bị tráo. | Attacker sửa cả bytes và checksum. | Protected provenance/authenticated manifests. |
| Coi **newest backup** luôn sạch. | Restore corruption/malware/compromised token. | Incident time analysis, isolated clean-point selection. |
| **PITR logs không được giữ đủ**. | Không restore được tới recovery point yêu cầu. | Log chain coverage và validity checks. |
| Snapshot DB không có **object versions**. | App chạy nhưng file đính kèm không mở được. | Component-level manifest và cross-system validation. |
| Dùng **DB healthcheck** làm DR acceptance. | IAM/key/event/recipient sai hoặc thiếu. | Security, privacy và business tests. |
| **RTO đo khi VM start**, không phải service usable. | KPI đẹp nhưng người dùng chưa phục vụ được. | RTO point được định nghĩa và đo nhất quán. |
| **RPO dùng timestamp file** thay committed watermark. | Báo sai mất dữ liệu thực. | DB/event recovery positions, measured data loss. |
| Không xét **transaction/outbox consistency**. | Duplicate payment/notification sau replay. | Idempotency và cross-system recovery protocol. |
| Restore snapshot cũ rồi **mở public API ngay**. | Dữ liệu đã xóa và quyền đã revoke sống lại. | Independent deletion/IAM/recipient reconciliation trước cutover. |
| Deletion ledger nằm **duy nhất trong snapshot cũ**. | Ledger cũng bị rollback, không biết deletion mới. | Independent current deletion history/watermark. |
| **Legal hold** được coi là quyền đọc mọi bản. | Lộ dữ liệu được giữ cho case độc lập. | Hold và access policy tách biệt. |
| Xóa record ở source và nói **đã xóa mọi backup**. | Immutable/cold copy vẫn chứa dữ liệu. | Per-target status, retention expiry, restore guard. |
| Restore IAM grants, sessions và partner permissions nguyên trạng. | Stale quyền có thể cho truy cập trái phép. | Current access and recipient policy revalidation. |
| **Region khác** tự được coi hợp lệ về điều kiện xử lý. | Sai recipient/location obligations. | Data-location/contract governance riêng. |
| Bất kỳ backup admin nào có thể **download raw dump**. | Exfiltration từ DR vault. | Deny export, monitor, JIT isolated restore. |
| Drills cho phép **SMS/email/payment thật**. | Side effects và dữ liệu sai đến user/provider. | No-egress/mock, replay/idempotency tests. |
| Failover không có **fencing**. | Split-brain, conflicting writes. | Leader epoch/lease hoặc cutover protocol. |
| Failback bằng **overwrite old primary**. | Mất writes/deletions mới ở DR. | Data/ledger/event reconciliation trước chuyển. |
| Không cleanup restored clones. | Production plaintext sống lâu ở DR/test account. | Resource manifest, expiry và deletion evidence. |
| Dọn DR bằng **xóa cả vault/bucket**. | Phá foundational recovery copies còn cần. | Scoped cleanup theo owner/version/retention. |
| Audit ghi full **DB dump/phone/secret**. | Tạo kho sensitive data mới. | Metadata-only audit, protected evidence. |
| Không ghi **UNKNOWN/PARTIAL** khi target lỗi. | Báo cáo sai, bỏ sót lỗ hổng. | Per-target outcomes và escalation. |
| Chỉ tập trung RTO/RPO, bỏ **privacy tests**. | Availability đạt nhưng data lifecycle bị phá. | Deletion/authorization/retention gates là điều kiện PASS. |
| Không review khi **thêm field mới**. | Nhãn/phạm vi backup tự mở rộng. | Schema/data inventory triggers và contract tests. |

## 39. Checklist xây dựng và vận hành Disaster recovery copy

### A. Business recovery và chọn dữ liệu

1. **Dịch vụ nào cần DR?** Có owner, BIA và scope rõ không?
2. **RPO/RTO đã được phê duyệt theo workload chưa?** Có đo mốc thực tế không?
3. **Đã xác định consistency boundary chưa?** DB, broker, object, external side effects?
4. **Dependency inventory đầy đủ chưa?** Identity, KMS, secrets, DNS, IaC, config, attachments?
5. **Đã phân loại assets và fields chưa?** Unknown/unlabeled có policy?
6. **Có purpose-to-copy mapping R/C/D/N không?** Chỉ copy dữ liệu cần phục hồi?
7. **Cache/search/analytics có thể rebuild không?** Nếu backup, lý do RTO/RPO rõ chưa?
8. **Temporary exports, debug payload, secrets/test data có bị loại theo mặc định không?**
9. **Multi-tenant aggregate impact đã được đánh giá chưa?** Có ranh giới restore?

### B. Vị trí, bảo vệ và khóa

10. **Destination account/region/failure domain được phê duyệt chưa?**
11. **Điều kiện xử lý/contract/data location có được review chưa?**
12. **Source và recipient identity trên đường copy có được xác minh không?**
13. **Encryption in transit và at rest có phù hợp không?**
14. **Key scope/DEK/KEK có giảm blast radius không?**
15. **DR key recovery path có hoạt động khi primary KMS mất không?**
16. **Không có raw secrets/keys trong manifests/logs/backup scripts chứ?**
17. **Backup writer, restore operator, delete admin, key custodian đã tách quyền chưa?**
18. **High-risk restore/decrypt có SoD, JIT, step-up và audit khi cần không?**
19. **Immutable/isolated backup đã được test theo threat model ransomware chưa?**
20. **Một compromised prod identity có thể xóa copy hoặc thay retention không?**

### C. Copy integrity, retention và deletion

21. **Copy registry có copy_ref, owner, scope, key, retention và last drill không?**
22. **Recovery manifest có DB position, PITR chain, object versions và config không?**
23. **Checksum/provenance được kiểm chứng bằng nguồn tin cậy chưa?**
24. **Có nhiều clean recovery points khi primary chứa corruption không?**
25. **Mỗi DR copy có expiry/immutability window/hold policy rõ chưa?**
26. **Không giữ DR snapshots hoặc clones vô hạn chỉ vì “dự phòng” chứ?**
27. **Dữ liệu đã xóa hợp lệ có ledger/tombstone độc lập đủ bền không?**
28. **Restore có áp current deletion/retention/hold trước khi serving không?**
29. **Restore grants/recipients/roles có đối soát trạng thái hiện hành không?**
30. **Backup lifecycle có xử lý object versions/cold tiers và key dependencies không?**
31. **Crypto-erasure có chứng cứ về key scope và plaintext copies khi sử dụng không?**

### D. Restore, kiểm thử và ứng cứu

32. **Runbook có decision authority và recovery order không?**
33. **Restore bắt đầu trong isolated environment/no-egress theo policy chưa?**
34. **Có thử primary KMS outage, region loss và ransomware/corruption scenario không?**
35. **Drill có business/security/privacy validations ngoài DB healthcheck không?**
36. **Event replay có idempotency cho payment, email, SMS và partner API không?**
37. **Failover có fencing/leader epoch hoặc cơ chế chống split-brain không?**
38. **Failback có reconcile DR writes và deletion tombstones không?**
39. **Quyền public serving/partner egress chỉ mở sau required gates chưa?**
40. **Nếu ledger/policy/key không sẵn, safe fallback đã định nghĩa và kiểm thử chưa?**
41. **Có test không leak raw data trong audit/log/trace và CI không?**
42. **Có inventory và cleanup các clones/volumes/grants/temp files sau drill không?**
43. **Cleanup có phân biệt temporary restore assets và protected foundational copies không?**
44. **RPO/RTO thực đạt có số liệu/evidence và biết các gaps không?**
45. **Có alert cho backup failures, retention drift, unauthorized restore/download/delete không?**
46. **Các kết quả UNKNOWN/PARTIAL được công bố đúng không?** Không tự tuyên bố all copies deleted/restorable?
47. **Khi thêm region, field, partner, backup class hoặc KMS policy, có review triggers không?**
48. **Có incident runbook khi một bản DR đã được dùng để rò dữ liệu hoặc phục hồi data hết hạn không?**

## 40. Tổng kết

**Disaster recovery copy** không chỉ là một snapshot ở vùng khác. Nó là **một tài sản dữ liệu có mục đích phục hồi, phân loại, owner, vị trí, key, quyền, consistency, retention, evidence và đường khôi phục đã kiểm thử**. Một bản copy có thể làm tăng availability nhưng cũng tăng bề mặt rò rỉ hoặc giữ dữ liệu ngoài nhu cầu nếu không được quản trị.

Thiết kế tốt bắt đầu từ **BIA, RPO/RTO, dependency map và purpose-to-copy mapping**, sau đó chọn **replica, snapshot, PITR, hot/warm/cold, immutable hoặc isolated backup** theo failure/threat model. **Replicas có thể lan lỗi logic**, backup không có key phục hồi thì không dùng được, và **backup job succeeded không đồng nghĩa business recovery đạt**.

Quan trọng nhất đối với **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** là **không biến khôi phục thảm họa thành cách hồi sinh dữ liệu đã xóa hoặc quyền đã thu hồi**. Mỗi restore cần đối soát **deletion ledger độc lập, current retention/hold, IAM, partner assignments và policy**, rồi mới phục vụ người dùng hoặc phát side effects ra ngoài. Dữ liệu trong **logs, temporary exports, test clones, search, backup generations, object versions và recipient copies** phải có lifecycle riêng; token/link hết hạn không phải physical erasure, và immutable backup cần expiry/giới hạn sử dụng có căn cứ.

Một chương trình DR có trách nhiệm **chứng minh được vừa phục hồi đúng chức năng, đúng thời hạn và đúng trạng thái nhất quán, vừa bảo vệ dữ liệu khỏi truy cập quá quyền, giữ quá hạn và khôi phục sai mục đích**. Khi chưa đủ bằng chứng về một target, recovery point hoặc bản copy, hãy ghi **PARTIAL/UNKNOWN cùng owner và kế hoạch xử lý**, thay vì công bố một kết quả tuyệt đối không được kiểm chứng.
