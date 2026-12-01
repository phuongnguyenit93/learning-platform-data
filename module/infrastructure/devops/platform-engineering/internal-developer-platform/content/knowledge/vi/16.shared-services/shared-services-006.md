# Quy định sao lưu, giữ dữ liệu và phục hồi theo trách nhiệm vận hành

> **Chương:** Dịch vụ phụ trợ  
> **Ngữ cảnh:** Internal Developer Platform (IDP) của Platform Engineering — một sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên, kết nối workload và triển khai theo golden path.  
> **Trọng tâm:** Quy định rõ backup, retention, restore và trách nhiệm của application team, platform team, nhóm dữ liệu/SRE/security và provider khi IDP cung cấp database, cache, queue/event stream và object storage.  
> **Cách đọc:** Các tên offering, API, lịch backup, mốc thời gian và phép tính trong bài là **ví dụ giả định để học thiết kế**, không phải chính sách bắt buộc hoặc cam kết của một nhà cung cấp cụ thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **backup**, **snapshot**, **replication**, **high availability (HA)**, **durability**, **retention**, **archival**, **restore**, **disaster recovery (DR)** và **business continuity (BC)**.
2. Chuyển nhu cầu bảo vệ dữ liệu thành các mục tiêu **RPO/RTO**, retention, phục hồi theo phiên bản/thời điểm, phạm vi dữ liệu và mức hỗ trợ tương ứng.
3. Thiết kế gói dịch vụ tự phục vụ có **backup/retention/recovery contract**, biết rõ tính năng hỗ trợ, giới hạn và điều kiện loại trừ.
4. Xác định đúng **data owner**, operator, người được phép yêu cầu restore, người nghiệm thu dữ liệu và tuyến escalation.
5. So sánh cơ chế backup/restore phù hợp với PostgreSQL/relational DB, cache, work queue, event stream và object storage.
6. Thiết kế chính sách giữ dữ liệu, backup retention, TTL, versioning, legal hold và deletion protection mà không nhập nhằng vòng đời tài nguyên với nghĩa vụ dữ liệu.
7. Xây đường self-service/assisted cho backup và restore với API bất đồng bộ, authorization, idempotency, dữ liệu đầu ra và trạng thái xác minh.
8. Định nghĩa backup security: least privilege, separation of duties, encryption/key lifecycle, chống sửa/xóa, audit và khôi phục khi tài khoản production bị xâm phạm.
9. Lập kế hoạch diễn tập restore, kiểm tra tính nhất quán, cutover, rollback hoặc forward recovery theo từng workload.
10. Xử lý backup thất bại, restore lỗi một phần, provider timeout, nhiều tenant trên cùng instance, và chi phí backup còn tồn sau khi tài nguyên bị xóa.
11. Đo coverage, backup age, restore success, actual RPO/RTO, drill readiness, compliance và thời gian developer nhận tài nguyên sử dụng được.
12. Viết một quy định vận hành có thể kiểm chứng, phân chia trách nhiệm rõ và gắn với service catalog, golden paths, policy-as-code và vòng đời IDP.

## 1. Vì sao nút “Backup enabled” chưa tạo ra một năng lực phục hồi?

Hãy hình dung nhóm **team-orders** tạo PostgreSQL production qua IDP. Trang catalog hiển thị “Backup enabled: Yes”. Một ngày, ứng dụng xóa nhầm bảng giao dịch sau deployment. Khi yêu cầu khôi phục, đội ứng dụng mới phát hiện:

- Không biết backup lưu trong bao lâu và có hỗ trợ **Point-in-Time Recovery (PITR)** không.
- Backup có thể có nhưng quyền truy cập hoặc encryption key không còn.
- Snapshot là của cả instance chứa dữ liệu nhiều team, không thể ghi đè tùy ý.
- Chưa thử restore sang môi trường cô lập nên không biết bản sao có đọc được không.
- Không ai được chỉ định phê duyệt recovery point hoặc xác minh dữ liệu.
- Provider báo restore đã hoàn tất nhưng app chưa kết nối và schema chưa tương thích.
- Queue vẫn xử lý event phát sinh sau thời điểm restore, khiến trạng thái dữ liệu lệch.
- Sau khi incident kết thúc, người dùng không biết backup mới và resource cũ được giữ bao lâu.

**Có backup không đồng nghĩa có khả năng khôi phục được xác minh.** Một IDP có trách nhiệm biến các câu hỏi này thành chính sách và đường vận hành được hỗ trợ.

### 1.1. Ba lời hứa khác nhau

| Lời hứa | Ý nghĩa | Bằng chứng cần có |
| --- | --- | --- |
| **Backup configured** | Hệ thống đã khai báo và bật phương thức sao lưu theo policy | Configuration và policy state |
| **Recoverable** | Có điểm phục hồi đủ mới, dữ liệu và keys sử dụng được, quy trình restore khả thi | Inventory backup, integrity check và restore drill |
| **Recovery objective met** | Phục hồi trong phạm vi mất dữ liệu/thời gian đã cam kết | Measured actual RPO/RTO theo tình huống và mục tiêu |

Một provider có thể báo backup job **SUCCESS** nhưng bản sao chưa đủ để khôi phục một workflow nghiệp vụ xuyên nhiều datastore. Ngược lại, một resource cache dùng dữ liệu có thể tái tạo có thể **không cần** cùng chế độ backup như database giao dịch.

### 1.2. Hợp đồng recovery là phần của offering

Nếu IDP có gói **PostgreSQL Dev Standard** và **PostgreSQL Production Standard**, hai gói nên nói rõ:

- Có backup tự động không, tần suất và cách xác minh?
- Retention của backup và transaction logs là bao lâu?
- Restore tự phục vụ hay phải có phê duyệt/operator?
- Có hỗ trợ PITR không, trong khoảng thời gian nào?
- Có thể restore sang instance mới, cùng hoặc khác vùng không?
- Ai chịu trách nhiệm dữ liệu, khóa mã hóa và chi phí?
- Đã diễn tập restore chưa và mức RPO/RTO nào thực sự được hỗ trợ?
- Điều gì không được cam kết?

Không nên dùng từ “production ready” chỉ vì cloud provider có tính năng backup nếu tổ chức chưa có cơ chế vận hành, kiểm thử, giám sát và hỗ trợ tương ứng.

## 2. Khái niệm cốt lõi: bảo vệ dữ liệu không chỉ là tạo bản sao

| Khái niệm | Định nghĩa thực dụng | Không nên đánh đồng với |
| --- | --- | --- |
| **Backup** | Một bản sao/điểm phục hồi được quản lý theo mục tiêu bảo vệ và retention | Replica, mọi snapshot tạm |
| **Snapshot** | Bản chụp trạng thái tại một thời điểm theo cơ chế provider/engine | Luôn nhất quán ứng dụng |
| **PITR** | Khôi phục tới một thời điểm trong khoảng được hỗ trợ nhờ base backup và logs tương ứng | Restore từ mọi thời điểm trong lịch sử |
| **Replication** | Duy trì bản sao dữ liệu giữa nodes/vùng | Backup độc lập, chống mọi xóa nhầm |
| **HA** | Giảm gián đoạn khi một thành phần lỗi | Chống logic corruption hoặc ransomware |
| **Durability** | Khả năng dữ liệu đã được chấp nhận ghi tồn tại qua các lỗi theo contract | Availability hoặc dữ liệu đúng về mặt nghiệp vụ |
| **Retention** | Chính sách giữ dữ liệu/backup trong khoảng hoặc điều kiện | TTL instance, backup frequency |
| **Archival** | Chuyển dữ liệu ít dùng sang lưu trữ dài hạn theo chính sách | Restore nhanh mặc định |
| **Restore** | Tái tạo dữ liệu/resource từ điểm bảo vệ | Ứng dụng lập tức dùng được |
| **Disaster Recovery** | Khôi phục hệ thống sau sự cố lớn, có phạm vi và phương án vận hành | Chỉ bật tính năng replication |
| **Business Continuity** | Duy trì khả năng thực hiện nghiệp vụ ở mức chấp nhận được khi gián đoạn | Một script restore database |
| **Legal hold** | Nghĩa vụ giữ dữ liệu có thể ngăn xóa thường lệ | Một TTL để tự xóa khi đến hạn |
| **Immutability** | Chống chỉnh sửa/xóa bản sao trong phạm vi tính năng được cấu hình | Bảo vệ khỏi mọi mối đe dọa nếu key/trust sai |

### 2.1. Replica không tự là backup

Nếu một ứng dụng xóa nhầm dữ liệu và thao tác xóa được replication sang replica, cả primary và replica đều có thể mất bản ghi. Một replica có thể giúp giảm một số sự cố hạ tầng, nhưng thường cần cơ chế backup/PITR/versioning riêng để phục hồi khỏi lỗi logic.

### 2.2. Snapshot không bảo đảm consistency nghiệp vụ

Một snapshot filesystem hoặc block storage có thể chỉ phản ánh trạng thái crash-consistent hoặc một mức nhất quán nhất định. Với database, cần biết engine có phối hợp checkpoint/log, trạng thái transaction, write ordering hoặc cơ chế quiesce phù hợp không.

Nếu ứng dụng ghi giao dịch trên database và object storage đồng thời, snapshot từng bên tại hai thời điểm khác nhau không nhất thiết tạo một **điểm phục hồi nhất quán xuyên hệ thống**. Cần xem data flow/outbox, replay, reconciliation và quyền quyết định trong DR plan.

### 2.3. “Backup 7 ngày” có thể có nhiều nghĩa

Cần ghi cụ thể:

- Giữ **mỗi backup** trong 7 ngày sau khi tạo?
- Có thể PITR tới bất kỳ thời điểm nào trong cửa sổ 7 ngày hay không?
- Snapshot cuối được giữ thêm bao lâu sau khi instance deleted?
- Transaction logs có retention khác base backup không?
- Chính sách giữ theo **ngày lịch** hay chính xác theo duration?
- Có minimum retention, immutability window hoặc legal hold?
- Timezone/UTC và thời điểm xóa được tính ở đâu?

Không để người dùng suy luận từ một nhãn “7d retention” thiếu nguồn sự thật.

## 3. Xác định mục tiêu: RPO, RTO, dữ liệu nào và tình huống nào

### 3.1. RPO và RTO

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa được chấp nhận, thường biểu diễn bằng thời lượng. **RTO (Recovery Time Objective)** là mục tiêu thời gian tối đa để khôi phục dịch vụ sau gián đoạn.

~~~mermaid
flowchart LR
    A["Điểm phục hồi còn dùng được"] --> B["Thời điểm sự cố"]
    B --> C["Dịch vụ khôi phục được xác minh"]
    A -. "Khoảng mất dữ liệu cần đánh giá: actual RPO" .-> B
    B -. "Thời gian phục hồi thực tế: actual RTO" .-> C
~~~

Đây là các mục tiêu cần đo theo sự cố, không phải thuộc tính tự sinh từ nút Backup.

### 3.2. Ví dụ định lượng

Giả định ứng dụng bị xóa nhầm dữ liệu lúc **14:00**. Điểm phục hồi cuối hợp lệ thể hiện dữ liệu tới **13:45**. Ứng dụng phục hồi và được nghiệm thu lúc **16:10**.

- **Khoảng trống dữ liệu so với thời điểm sự cố:** 15 phút, nếu chưa có nguồn log/replay khác giúp khôi phục phần dữ liệu giữa hai mốc.
- **Thời gian từ sự cố đến nghiệm thu:** 2 giờ 10 phút.

Nếu offering yêu cầu RPO 10 phút, tình huống này **không đạt** mục tiêu khi thực tế mất 15 phút; nếu RTO 3 giờ thì **đạt** mục tiêu thời gian theo giả định bắt đầu đo lúc 14:00.

Trong thực tế, mốc “dữ liệu cuối còn tồn tại” cần xác minh bằng logs/transaction/reconciliation, không chỉ đọc timestamp backup. Một bản backup được tạo lúc 13:45 không chắc chứa mọi giao dịch tới 13:45.

### 3.3. Cần phân loại tình huống phục hồi

| Tình huống | Điều cần bảo vệ | Điểm mù nếu chỉ có backup |
| --- | --- | --- |
| Xóa nhầm record/table | Đúng dữ liệu theo thời điểm | Không có PITR/logical recovery |
| Node/instance mất | Khả năng phục vụ và dữ liệu | Không có failover/restore path |
| Lỗi engine/upgrade | Schema và compatibility | Backup không dùng được với version mới |
| Key hoặc credential bị lộ | Bản sao không bị thay đổi/xóa | Backup cùng quyền admin bị xâm phạm |
| Region mất khả dụng | Data copy và compute ở vùng khác | Backup nằm cùng failure domain |
| Corruption kéo dài | Xác định bản sạch trong lịch sử | Retention quá ngắn hoặc mọi bản đều nhiễm |
| Ứng dụng triển khai lỗi | Đúng đắn trạng thái xuyên DB/queue/object | Restore một datastore làm lệch bên khác |
| Ransomware/insider | Khả năng khôi phục từ backup cách ly | Attacker xóa/đổi backup vì có quyền quá rộng |
| Bị xóa do lifecycle | Đúng data retention/hold | TTL xóa sai backup hoặc key |

RPO/RTO cần có **scope**: mất node đơn lẻ, instance failure, region outage hay corruption diện rộng? Cùng một gói khó có một con số áp dụng cho tất cả kịch bản mà không nêu assumptions/exclusions.

### 3.4. Không đánh đổi recovery objectives chỉ bằng một công thức đơn giản

Giảm RPO thường đòi log shipping/snapshot dày hơn hoặc replication; giảm RTO có thể đòi warm standby, automation, capacity dự phòng và diễn tập nhiều hơn. Cả hai tác động chi phí, an toàn dữ liệu và độ phức tạp. Một kiến trúc có RPO thấp chưa chắc có RTO thấp.

## 4. Lớp cam kết: provider, offering, workload và nghiệp vụ

Một IDP cung cấp database như sản phẩm nội bộ không thể chỉ dẫn link SLA của provider rồi coi đó là hợp đồng khôi phục toàn hệ thống.

| Lớp | Điều được đo/cam kết | Chủ thể thường liên quan |
| --- | --- | --- |
| **Provider infrastructure** | Durability, availability, backup mechanisms theo sản phẩm | Cloud provider / operator |
| **Platform offering** | Backup policy, access, restore workflow, support, observability | Platform team + data/SRE |
| **Workload service** | Ứng dụng kết nối được và health endpoints đạt sau restore | Application team |
| **Business journey** | Đơn hàng, thanh toán, báo cáo hoặc giao dịch nghiệp vụ đúng | Business/data owner + app team |
| **Governance** | Retention, residency, legal hold, audit và xóa dữ liệu | Data governance/security/compliance |

### 4.1. “Backup success” khác “business recoverable”

Một restore database có thể hoàn tất nhưng:

- API vẫn dùng endpoint cũ.
- Migrations ở deployment hiện tại không tương thích schema đã phục hồi.
- Queue replay gây xử lý trùng.
- File hóa đơn ở object storage không tương ứng trạng thái đơn hàng.
- Encryption keys để đọc object cũ không còn.
- Consumer credentials không được cấp trên instance phục hồi.

**Điều kiện khôi phục hoàn tất** phải được định nghĩa ở cấp phù hợp: resource healthy, binding ready, data validated, application smoke tests và owner sign-off khi cần.

### 4.2. Operational support không thay thế data ownership

Platform team có thể vận hành backup automation mà không có quyền quyết định xóa lịch sử giao dịch khách hàng. Data owner có thể phê duyệt retention nhưng không trực tiếp chạy PITR. Cần ma trận trách nhiệm tách **decision rights** khỏi **technical execution**.

## 5. Chu kỳ dữ liệu và các bản sao có thể tồn tại đồng thời

Một dữ liệu có thể có nhiều bản sao/biểu hiện:

~~~mermaid
flowchart TB
    A["Primary application data"] --> B["Managed backup / snapshots"]
    A --> C["Replica / HA"]
    A --> D["Archive / export"]
    A --> E["Observability / audit logs"]
    B --> F["Backup copy in separate boundary"]
    B --> G["Restored test instance"]
    D --> H["Long-term retention / legal hold"]
    C --> I["Failover target"]
~~~

Một lệnh delete instance không tự xóa tất cả các nhánh. Ngược lại, yêu cầu xóa dữ liệu cũng không thể được thực hiện đúng nếu inventory không biết bản sao ở đâu.

### 5.1. Tại sao data inventory quan trọng?

Trước khi quy định retention, phải biết:

- Dữ liệu gốc thuộc service/owner nào?
- Có những datastore, bucket, logs, exports và bản sao nào?
- Backup nào chứa dữ liệu của nhiều team/tenant?
- Có archive, replication hoặc DR copy xuyên region/account không?
- Có khóa mã hóa riêng hay phụ thuộc key dùng chung?
- Có dữ liệu nhạy cảm, regulated hoặc privacy rights?
- Hệ thống xóa có thể ghi nhận expiry, legal hold và exception không?
- Ai có quyền thực thi purge, restore, export và audit?

Không suy ra toàn bộ bản sao chỉ từ một resource ID trên portal nếu backup/export có thể được tạo ngoài luồng.

## 6. Thiết kế chính sách từ loại dữ liệu và mức rủi ro

Một công ty có thể dùng **data classification** và **business criticality** để tạo các recovery tiers, nhưng không nên tùy tiện gắn “critical” với một con số RPO/RTO chưa chứng minh.

### 6.1. Một bảng phân loại ví dụ

| Tiêu chí | Câu hỏi khi định nghĩa tier |
| --- | --- |
| Data class | Synthetic, internal, confidential, regulated, personal? |
| Criticality | Tạm ngừng bao lâu gây tác động nào? |
| Data loss tolerance | Mất tối đa bao nhiêu giao dịch hoặc thời lượng? |
| Recovery scope | Record/table, DB instance, region, toàn ứng dụng? |
| Data lineage | Còn hệ thống nguồn để tái tạo không? |
| Reconstruction cost | Tái tạo/replay tốn bao lâu và có đủ evidence? |
| Retention obligations | Luật, hợp đồng, kinh doanh, quyền xóa áp dụng gì? |
| Restore authority | Ai được yêu cầu, phê duyệt và nghiệm thu? |
| Operations | Ai trực incident, khả năng thực hiện giờ ngoài hành chính? |
| Budget | Mức chi phí bảo vệ và capacity dự phòng chấp nhận được? |

### 6.2. Các tier minh họa

| Chiều | **Dev/Test Recoverable** | **Production Standard** | **Production Critical** |
| --- | --- | --- | --- |
| Dữ liệu | Synthetic/test theo policy | Production được phép | Data/workload critical theo review |
| Backup | Chính sách dev, có thể ít bản hơn | Lịch backup và restore kiểm chứng | Recovery architecture và diễn tập nâng cao |
| RPO/RTO | Có thể không cam kết số cụ thể | Có mục tiêu khi được xác minh | Mục tiêu chặt hơn nếu đủ năng lực |
| Restore | Có thể assisted | Quy trình được hỗ trợ | Escalation/on-call và DR exercises |
| Retention | Theo nhu cầu test và nghĩa vụ | Theo data governance | Theo yêu cầu chuyên biệt |
| Failure domain | Có thể cùng vùng/hạ tầng | Theo availability tier | Cần phân tích cross-zone/region |
| Backup protection | Access, encryption, audit | Kèm tách quyền/defense in depth | Có thể cần isolation/immutability mạnh hơn |
| Cost | Ưu tiên tiết kiệm và TTL | Chi phí cân bằng rủi ro | Có thể cần dự phòng lớn |

**Ghi chú:** Tên tier không tự bảo đảm HA, PITR, multi-region DR hoặc support 24/7. Các capability phải được viết chi tiết trên service catalog và được phê duyệt theo trách nhiệm thực.

### 6.3. Các câu hỏi không được bỏ qua

- Có backup thì **chứa dữ liệu của ai**?
- Nền tảng có quyền thực hiện restore hay phải qua data owner?
- Backup được giữ tối thiểu/tối đa bao lâu?
- Khi backup job thất bại, điều gì xảy ra với SLO và alert?
- Khi tài nguyên bị delete, backup có bị delete theo không?
- Nếu encryption key bị thu hồi, dữ liệu còn phục hồi được không?
- DR copy ở region khác có được policy residency cho phép không?
- Nếu ứng dụng có ba datastore, checkpoint nào tạo consistency nghiệp vụ?

## 7. Backup policy của một service offering cần những trường nào?

Một **backup policy** là hợp đồng vận hành có version, owner và điều kiện áp dụng; không chỉ một cron schedule.

| Trường | Nội dung cần rõ |
| --- | --- |
| Policy ID/version | Định danh và thay đổi có thể truy vết |
| Applicability | Loại offering, engine, environment, data class |
| Backup method | Snapshot, physical/logical backup, PITR/log shipping, versioning |
| Backup schedule | Frequency/window và trigger sau thay đổi quan trọng |
| Recovery-point range | Earliest/latest có thể khôi phục theo semantics |
| Retention | Minimum/maximum, deletion, exceptions, legal hold |
| Isolation | Region/account/project, encryption/key ownership |
| Immutability | Có hoặc không, scope và thời hạn khóa |
| Verification | Integrity check, test restore và evidence |
| Restore modes | In-place, new instance, table/object-level, alternate region |
| Eligibility | Ai được self-service, ai cần approval |
| RPO/RTO | Mục tiêu theo sự cố, cách đo, assumptions |
| Monitoring | Backup age, failure, restore success, key availability |
| Operations | Support hours, incident escalation và runbooks |
| Cost | Backup GB-month, request, egress, restore compute, retained data |
| Lifecycle | Backup sau delete, expiration, archive, final deletion |
| Exceptions | Quy trình có thẩm quyền, thời hạn, audit |

### 7.1. Ví dụ policy ở dạng YAML

~~~yaml
# Lược đồ minh họa, không phải CRD/chuẩn provider thực tế.
apiVersion: platform.example.org/v1
kind: DataProtectionPolicy
metadata:
  id: postgres-dev-recoverable
  version: "1.0"
  ownerTeam: platform-data
spec:
  appliesTo:
    offerings: [postgresql-dev-standard]
    environments: [dev, test]
    allowedDataClasses: [synthetic, approved-test]
  backup:
    method: provider-managed-snapshot
    frequency: "daily"
    retentionDays: 7
    encryptionRequired: true
    accessProfile: backup-operator-scoped
    crossRegionCopy: false
  restore:
    modes: [restore-to-new-instance]
    accessModel: assisted
    verification:
      - snapshot-visible
      - data-integrity-check
      - app-identity-connectivity
      - owner-validation
  governance:
    resourceDeletionDoesNotOverrideHold: true
    onResourceDelete: retain-backups-per-policy
    auditRequired: true
  monitoring:
    backupAgeAlertRef: alerts/postgres-dev-backup-age
    failedBackupAlertRef: alerts/postgres-dev-backup-failure
  support:
    route: platform-data-help
    hours: business-hours
  limitations:
    productionRpoRtoCommitted: false
    regionOutageRecoveryCommitted: false
~~~

**Đọc đúng:** Daily snapshots/retention 7 ngày là một chính sách giả định cho dữ liệu thử. Nó **không** tự hứa phục hồi về mọi thời điểm trong ngày, hoặc RPO chính xác 24 giờ trong mọi kịch bản, hoặc RTO vài phút.

### 7.2. Policy và offering cần được version hóa riêng

- **Offering version:** hợp đồng người dùng và features, ví dụ hỗ trợ PITR mới.
- **Backup policy version:** lịch, retention, security và restore modes.
- **IaC/provider config version:** cách hiện thực.
- **Runtime engine/version:** kỹ thuật đọc backup, compatibility.
- **Data schema/application version:** ứng dụng có dùng được dữ liệu phục hồi không.

Thay backup retention từ 7 lên 30 ngày có thể ảnh hưởng cost, compliance và quyền, dù API Create không đổi. Cần thông báo và audit theo quy tắc đã đặt.

## 8. Chọn loại backup theo mục tiêu và đặc tính engine

Không thể chỉ bật một backup job giống nhau cho mọi loại datastore.

### 8.1. Physical, logical và snapshot

| Phương pháp | Phù hợp | Đánh đổi cần kiểm tra |
| --- | --- | --- |
| Physical backup | Sao lưu dữ liệu và cấu trúc engine ở cấp vật lý | Engine/version/format compatibility, consistency |
| Logical export | Database/schema/table hoặc dữ liệu có thể trích | Tốn thời gian, restore order, roles/permissions |
| Provider snapshot | Khôi phục instance/volume theo semantics provider | Scope và khả năng truy xuất, restore granularity |
| Transaction/WAL logs | PITR khi engine và policy hỗ trợ | Không mất log segments, base backup hợp lệ |
| Application-level export | Nghiệp vụ/record có cấu trúc | Phải quản lý schema, consistency, dependencies |
| Object versioning | Giữ phiên bản trước của object theo policy | Old versions vẫn tốn phí, không tự chống mọi xóa |
| Replication | Availability/read scale, một số DR paths | Có thể nhân cả lỗi logic, lag và corruption |

### 8.2. Tính nhất quán của backup

Trước khi tuyên bố recoverable, cần hỏi:

- Backup có đảm bảo transaction consistency theo engine không?
- Ứng dụng có cần stop write/quiesce hoặc coordinated checkpoint không?
- Có cần include transaction logs và metadata để phục hồi?
- Secret/keys, grants, extensions, stored procedures, job schedules có được bảo vệ không?
- Dữ liệu bên ngoài DB (object files, queue offsets) có điểm đồng bộ không?
- Có integrity validation/checksum và restore thử được không?

**Backup thành công kỹ thuật không chứng minh đúng đắn nghiệp vụ.** Application owner cần kiểm tra invariant phù hợp: số dư, đơn hàng, checksum, đối soát dữ liệu.

## 9. PostgreSQL/relational database: PITR, role và khôi phục dữ liệu

Database giao dịch là ví dụ điển hình cần cơ chế backup có mục tiêu. Trong PostgreSQL, PITR thường gắn với base backup và WAL archiving liên tục khi triển khai phù hợp; với managed database, provider có thể cung cấp abstraction khác.

### 9.1. Những yêu cầu cần khai báo

- Instance/engine version và data owner.
- Backup method, schedule, start/end time và retention.
- Khả năng PITR, khoảng khả dụng và granularity.
- Backup/transaction logs được mã hóa, key holder và location.
- Replica/HA và failure domain nếu có.
- Restore sang instance mới hay in-place, giới hạn của từng mode.
- DB users/roles, network và TLS khi restore.
- Extensions, schema migrations và client compatibility.
- Quy trình verifying transaction integrity.
- Quy tắc sau cutover đối với instance cũ.

### 9.2. Quy trình PITR minh họa

Giả sử order-api ghi sai dữ liệu lúc 10:34. Người dùng muốn quay về trước thao tác lỗi:

1. Khoanh vùng thao tác lỗi và quyết định recovery point với data owner.
2. Kiểm tra PITR window có chứa mốc đó và logs/base backup còn đủ không.
3. Đánh giá dữ liệu hợp lệ được ghi sau mốc; rollback toàn DB có thể làm mất những bản ghi tốt.
4. Cân nhắc restore sang instance cô lập, truy xuất bản ghi cần thiết hoặc áp compensating changes thay vì ghi đè production.
5. Khôi phục kỹ thuật theo runbook, xác minh integrity và schema.
6. Xác minh kết nối bằng app identity và TLS.
7. Đối soát nghiệp vụ với downstream/queue/object storage.
8. Phê duyệt cutover và ghi audit/incident log.
9. Dọn bản phục hồi, backup tạm và permissions theo retention khi hết cần.

**Không tự chọn thời điểm ngay trước lỗi** nếu chưa đánh giá giao dịch hợp lệ có thể bị loại khi restore.

### 9.3. Quyền và môi trường restore

Một bản copy production phục hồi sang staging có thể chứa dữ liệu nhạy cảm. Không tự cho phép developer staging đọc đầy đủ dữ liệu production chỉ vì tạo instance từ backup.

Các lựa chọn:

- Restore trong private recovery environment với access hạn chế.
- Mask/tokenize dữ liệu theo policy trước khi mở cho người dùng rộng.
- Chỉ cấp quyền cho restore operator và data owner.
- Ghi audit mọi truy cập và export.
- Dọn recovery instance/bản sao sau khi mục đích hoàn thành.

### 9.4. Connection và schema compatibility

Provider có thể khôi phục DB thành công nhưng:

- App deployment hiện tại mong chờ schema mới hơn.
- Role hoặc secret reference đã đổi.
- IP/DNS hoặc certificate mới.
- Connection pool giữ endpoint cũ.
- Migrations hoặc async consumers có side effects.

Do đó **RESTORE_SUCCEEDED** về kỹ thuật khác với **APPLICATION_RECOVERED** và **BUSINESS_VALIDATED**.

## 10. Cache: khi không backup là quyết định có chủ đích

Cache thường chứa dữ liệu có thể tạo lại từ hệ thống nguồn. Vì thế một offering **Cache Dev Ephemeral** có thể công bố **không backup dữ liệu cache** nếu phù hợp với use case, policy và failure tolerance.

### 10.1. Câu hỏi trước khi quyết định

- Dữ liệu cache có được tái tạo hoàn toàn từ nguồn khác?
- TTL/eviction đã được app xử lý chưa?
- Khi cache mất, source DB có chịu nổi cache stampede không?
- Cache có chứa session, lock, job state hoặc dữ liệu không thể tái tạo không?
- Engine có persistence/replication không; gói có cam kết dùng những tính năng đó không?
- Cold start/warm-up cần bao lâu?
- Một cache shared có chứa key của nhiều tenant không?
- Khi cần restore, có yêu cầu khôi phục đến đúng point-in-time không?

### 10.2. Không áp nhãn “ephemeral” cho dữ liệu quan trọng

Nếu một ứng dụng dùng cache như nguồn duy nhất của session/state thanh toán, việc không backup có thể khiến dữ liệu nghiệp vụ mất. Khi đó phải **đánh giá lại kiến trúc lưu trữ**; tăng TTL hoặc bật persistence chưa chắc biến cache thành transaction database.

### 10.3. Recovery có thể là rebuild chứ không restore

Một runbook cache có thể là:

1. Cô lập instance lỗi hoặc tạo instance mới theo offering.
2. Khôi phục network/identity/TLS và binding.
3. Giới hạn client retries và số request vào DB nguồn.
4. Rebuild/warm cache bằng dữ liệu nguồn theo thứ tự ưu tiên.
5. Đo hit rate, latency và source load sau khôi phục.
6. Xác minh key isolation nếu có nhiều tenant.

Trong hợp đồng, cần phân biệt **RTO khôi phục khả năng truy cập cache** với **thời gian warm-up để hiệu năng ứng dụng ổn định**. Hai thời điểm có thể khác nhau.

## 11. Work queue: retention, retry và recovery không đồng nghĩa backup

Queue và broker có cơ chế lưu message, ack, visibility timeout, retry và dead-letter queue (DLQ). Chúng **không mặc nhiên** cung cấp lịch sử để khôi phục mọi trạng thái nghiệp vụ.

### 11.1. Những mục tiêu cần định nghĩa

| Tình huống | Câu hỏi về data protection |
| --- | --- |
| Consumer chết | Message chưa ack được giao lại theo semantics nào? |
| Producer gửi trùng | Consumer có idempotency không? |
| Message xử lý thất bại nhiều lần | Có DLQ, retention và owner không? |
| Queue bị xóa nhầm | Có thể tái tạo message từ source/outbox không? |
| Payload chứa thông tin nhạy cảm | Encryption, TTL và quyền truy cập ra sao? |
| Region/broker lỗi | Retention/replication và failover hỗ trợ đến đâu? |
| Retry sau restore database | Có replay dẫn đến side effect trùng không? |

### 11.2. Một contract cho work queue

Ví dụ:

- Queue có message retention được công bố.
- Retry/backoff và DLQ có default được kiểm soát.
- Producer identity chỉ publish; consumer identity chỉ receive/ack.
- Đội app chịu trách nhiệm xử lý idempotent và business side effects.
- Platform quản lý provisioning/monitoring/ACL và khả năng của broker theo offering.
- Các thao tác purge/delete/rewind cần quyền và quy trình riêng.
- Nếu không có message backup/replay được hỗ trợ, phải nêu thẳng là **không cam kết khôi phục message đã bị xóa**.

Một queue có retention 3 ngày không chứng minh có thể replay messages đã ack và bị xóa trước đó. Phải hiểu engine semantics.

### 11.3. Data safety khi khôi phục database nhưng queue vẫn chạy

Nếu database trở về trạng thái 10:00 nhưng queue đã xử lý đến 10:20, consumer có thể đã gửi email hoặc ghi sang service khác. Khôi phục riêng database có thể tạo chênh lệch.

Cần điều phối:

- Pause/drain producers/consumers khi phù hợp.
- Ghi recovery point và offset/checkpoint theo công nghệ.
- Đánh giá messages cần replay/bỏ qua và quyền thực hiện.
- Dùng idempotency keys, outbox/inbox hoặc reconciliation.
- Kiểm tra side effects không thể undo (email/thanh toán).
- Được business/data owner phê duyệt trước cutover.

**Không hứa transactional consistency xuyên database và queue** nếu không có architecture và recovery procedure tương ứng.

## 12. Event stream: offset, retention và replay có giới hạn

Event stream khác work queue ở khả năng lưu log cho nhiều consumer và replay theo retention, nhưng:

- Log có thời hạn/compaction theo provider và cấu hình.
- Consumer offsets/checkpoints có vòng đời riêng.
- Tăng/giảm partitions có tác động ordering và routing theo công nghệ.
- Schema/event contracts thay đổi theo version.
- Producer cũng có thể phát dữ liệu sai hoặc duplicate.
- Stream retention không thay thế data lineage và archive khi nghĩa vụ cần giữ lâu.

### 12.1. Một yêu cầu khôi phục consumer

Giả sử reporting consumer bị lỗi logic và muốn replay từ thời điểm T:

1. Xác minh dữ liệu từ T còn trong retention.
2. Kiểm tra schema versions của events và khả năng parse.
3. Chọn consumer group/offset riêng khi phù hợp, tránh phá consumer đang hoạt động.
4. Tính chi phí tải replay và ảnh hưởng shared broker.
5. Bảo vệ side effects bằng idempotency.
6. Đo lag và kết quả đối soát.
7. Dọn replay consumer và ghi audit.

### 12.2. Khi cần bảo toàn event dài hạn

Nếu dữ liệu sự kiện có nghĩa vụ audit nhiều năm, có thể cần một **archive/data lake được quản lý theo policy** ngoài retention vận hành của broker. Đường archive phải có owner, encryption, retention, delete/hold và restore-test riêng.

**Retention của stream** và **retention của archive** là hai hợp đồng khác nhau; không dùng một trường “keep forever” để che đi chi phí và khả năng truy xuất.

## 13. Object storage: versioning, retention, archive và xóa có kiểm soát

Object storage thường lưu file, ảnh, chứng từ, dữ liệu export và bản backup. Một bucket có thể chứa nhiều loại dữ liệu với nghĩa vụ giữ khác nhau; vì vậy storage class, versioning, lifecycle và permissions phải được thiết kế theo data policy.

### 13.1. Các cơ chế và giới hạn

| Cơ chế | Giá trị | Điểm cần kiểm chứng |
| --- | --- | --- |
| Versioning | Có thể truy cập object version cũ khi vẫn còn | Version history, delete marker, quyền và chi phí |
| Replication | Sao chép tới một vị trí khác | Replication lag, scope, encryption/key, lỗi logic nhân bản |
| Object retention lock | Ngăn xóa/sửa trong khoảng theo tính năng provider | Lock mode, legal hold, key, thẩm quyền |
| Lifecycle rule | Chuyển storage tier hoặc xóa theo điều kiện | Tag/prefix/version, minimum duration, data class |
| Archive tier | Giảm chi phí lưu giữ trong một số workload | Retrieval delay, request fees, restore workflow |
| Object checksum/integrity | Phát hiện một số lỗi dữ liệu | Thuật toán, dữ liệu kiểm tra, end-to-end verification |
| Bucket IAM/policy | Giới hạn GET/PUT/LIST/DELETE và quản trị | Quyền theo action/prefix, role trust, audit |
| Encryption/key management | Bảo vệ dữ liệu khi lưu và truyền | Key availability, rotation, separation, restore |

### 13.2. Versioning không đồng nghĩa miễn phí và bất biến

Bật versioning có thể làm các phiên bản cũ tồn tại lâu sau khi người dùng thấy object đã bị xóa. Đây là lợi thế khi phục hồi lỗi ghi đè, nhưng là rủi ro lưu dữ liệu ngoài retention và tăng chi phí.

Không tuyên bố **object immutable** chỉ vì đã bật versioning. Immutability cần cơ chế chặn thay đổi/xóa được provider enforce theo cấu hình phù hợp, với quyền quản trị và retention đã được đánh giá.

### 13.3. Một gói object storage cần nói rõ

Ví dụ **Private Object Storage Production** có thể công bố:

- Private access là mandatory, không public theo mặc định.
- Workload identity được PUT/GET đúng bucket/prefix.
- Encryption at rest và TLS theo chính sách.
- Versioning/retention có hoặc không theo data class/tier.
- Lifecycle transition, retrieval và delete behavior.
- Quyền sử dụng presigned URL có điều kiện.
- Backup/copy/replication ngoài vùng có hay không.
- Restore object version nào, ai được làm, cần bao lâu.
- Chi phí cho GB-month, old versions, retrieval, requests và egress.
- Legal hold và policy override không được phép trong đường self-service tiêu chuẩn.

### 13.4. Xóa một bucket là bài toán nhiều bước

Một bucket có thể còn:

- Object hiện hành, các version cũ và delete markers.
- Incomplete multipart uploads.
- Retention/hold ngăn xóa một số versions.
- Cross-region replicas hoặc archive copies.
- Presigned URLs chưa hết hạn, IAM roles còn hiệu lực.
- Access logs/audit data và hóa đơn residual.

**Delete bucket successful** không nên đồng nghĩa “toàn bộ dữ liệu và mọi bản sao đã được xóa” nếu các bước trên chưa được đánh giá theo policy.

## 14. Retention: phải phân biệt tuổi thọ tài nguyên với nghĩa vụ giữ dữ liệu

Trong IDP, người dùng có thể thấy nhiều trường thời gian khác nhau. Chúng phục vụ các câu hỏi khác nhau.

### 14.1. Bảy loại thời hạn thường gặp

| Thời hạn | Đối tượng | Ví dụ ý nghĩa |
| --- | --- | --- |
| **Resource TTL** | Instance dev/preview | Khi nào xem xét thu hồi tài nguyên |
| **Primary data retention** | Dữ liệu nghiệp vụ | Bao lâu dữ liệu phải/được giữ trong ứng dụng |
| **Backup retention** | Snapshot/log/backup copy | Backup nào bị hết hạn, khi nào |
| **PITR window** | Phạm vi mốc thời gian có thể khôi phục | Có thể quay về gần đây đến đâu |
| **Object version retention** | Noncurrent object versions | Version cũ tồn tại bao lâu |
| **Archive retention** | Dữ liệu chuyển cold/archive tier | Khi nào được truy xuất/xóa |
| **Audit/log retention** | Bằng chứng truy cập, sửa/xóa/incident | Bao lâu có thể kiểm chứng lịch sử |

### 14.2. Quan hệ giữa retention và deletion

**TTL 14 ngày** trên database dev có thể cho phép xóa instance sau kiểm tra. Nó không tự cho phép xóa backup nếu chính sách giữ backup 30 ngày. Ngược lại, backup retention 30 ngày không có nghĩa instance phải chạy 30 ngày.

Một yêu cầu xóa dữ liệu của người dùng có thể bị chi phối bởi quy định privacy/hợp đồng, còn backup có cơ chế xử lý trì hoãn hoặc hạn chế phục hồi theo chính sách. Cần Data Governance/Legal review khi nghĩa vụ xung đột, không tự áp một quy tắc cho mọi tổ chức.

### 14.3. Tối thiểu, tối đa và ngoại lệ

Một retention policy hữu ích nên quy định:

- **Minimum retention:** không xóa sớm hơn mốc bắt buộc.
- **Maximum retention:** không giữ lâu hơn mức được phép hoặc cần thiết.
- **Trigger:** thời điểm bắt đầu tính; từ khi tạo, xóa, kết thúc hợp đồng hay sự kiện nghiệp vụ.
- **Scope:** loại dữ liệu, tenant, environment, vùng, backup version.
- **Hold/exception:** có điều kiện nào tạm dừng deletion?
- **Authority:** ai được quyết định và phê duyệt ngoại lệ?
- **Enforcement:** provider lifecycle/policy và job nào thực thi?
- **Evidence:** audit xác minh đã giữ/xóa đúng thời hạn.
- **Residual:** hệ thống nào vẫn còn copy và lý do.

Các mốc retention thực tế phải dựa trên yêu cầu doanh nghiệp và pháp lý được thẩm quyền xác nhận; không suy ra từ một con số mặc định của cloud.

### 14.4. Ví dụ xung đột trong shared bucket

Team-lab lưu ảnh thử cần dọn trong 14 ngày, team-audit lưu tài liệu có nghĩa vụ giữ nhiều năm. Nếu cùng bucket mà lifecycle không tách theo dữ liệu, một rule chung có thể:

- Xóa tài liệu audit sớm.
- Giữ ảnh thử lâu hơn mức cho phép.
- Làm ảnh hưởng việc chuyển storage class và phí retrieval.
- Tạo quyền xóa rộng không phù hợp.

Cách giải quyết có thể là bucket riêng, policy theo prefix/tag nếu provider **enforce đúng** hoặc offering/data tier khác. Không chỉ đặt tên prefix rồi mặc định đã bảo vệ nghĩa vụ dữ liệu.

## 15. Legal hold, immutability và xóa dữ liệu đúng thẩm quyền

Một bản sao được bảo vệ khỏi xóa trái phép giúp chống ransomware hoặc thao tác nhầm, nhưng bảo vệ càng mạnh càng cần quản trị retention và key lifecycle cẩn trọng.

### 15.1. Các giới hạn quyền cần tách

- Quyền tạo backup hoặc thay lịch backup.
- Quyền xem backup inventory và metadata.
- Quyền đọc/export dữ liệu từ bản backup.
- Quyền thực hiện restore sang một môi trường.
- Quyền thay retention/immutability policy.
- Quyền xóa hoặc release hold.
- Quyền quản lý encryption keys.
- Quyền thay đổi IAM của backup operator.
- Quyền tạo hoặc xóa resource gốc.

Không đặt mọi quyền này vào một credential mà application runtime hoặc developer dùng hằng ngày.

### 15.2. Chống xóa/sửa cần tính đến đường tấn công

| Rủi ro | Điều cần cân nhắc |
| --- | --- |
| Production admin account bị xâm phạm | Backup có ở boundary không cùng quyền admin không? |
| Attacker đổi retention để xóa nhanh | Có policy lock/approval và kiểm toán không? |
| Key bị xóa hoặc bị khóa truy cập | Có key lifecycle, recovery và separation of duties không? |
| Snapshot bị corruption | Integrity checks, nhiều recovery points, drill |
| Backup job không chạy nhiều ngày | Alert theo backup age và owner escalation |
| Restore có dữ liệu nhạy cảm | Phạm vi cô lập, role/time-bound và audit |
| Cross-region copy không được phép | Residency/data classification policy |
| Immutability giữ dữ liệu quá lâu | Retention review, capacity và nghĩa vụ xóa |

### 15.3. Không quảng cáo immutability như sự đảm bảo tuyệt đối

Tính năng object lock/immutable backup có các semantics, mức khóa và thẩm quyền khác nhau giữa provider/engine. Nếu account identity hoặc encryption keys vẫn bị phá hủy, bản backup “immutable” có thể không sử dụng được. Nếu backup không bao giờ được kiểm thử, khóa chặt một dữ liệu không nhất quán cũng không bảo đảm recovery.

**Giá trị của cơ chế bảo vệ là chống một tập rủi ro đã nêu**, không phải khẳng định vượt mọi mối đe dọa.

### 15.4. Data minimization và quyền xóa

Một hệ thống có thể cần xóa dữ liệu sau một khoảng thời gian hoặc theo một yêu cầu hợp lệ. Backup immutability/retention phải được thiết kế nhất quán với nghĩa vụ giữ/xóa theo thẩm quyền. Đội platform nên xây cơ chế phân loại, phê duyệt, audit và thời điểm hết hạn; không tự đưa ra kết luận pháp lý thay chủ thể có trách nhiệm.

## 16. Bảo vệ backup bằng identity, network và encryption

### 16.1. Tách quyền ứng dụng và backup operator

~~~mermaid
flowchart TB
    App["Application workload identity"] --> Primary["Primary resource"]
    Operator["Scoped backup operator"] --> Primary
    Operator --> Vault["Backup vault / protected storage"]
    IAM["Policy + Audit + Approval"] --> Operator
    IAM --> Restore["Time-bound restore operator"]
    Restore --> Vault
    Restore --> Recovery["Isolated recovery environment"]
    Key["Managed encryption keys + policy"] --> Vault
    Key --> Recovery
    Recovery -. "Validation / approved cutover" .-> App
~~~

- Runtime workload chỉ cần quyền nghiệp vụ.
- Backup operator có quyền theo resource/backup scope, không mặc nhiên có full application data access.
- Restore operator cần quyền và phê duyệt phù hợp với dữ liệu nhận được khi restore.
- Key managers và người quyết định data retention có thể cần separation of duties.
- Access tới backup inventory và logs cũng có thể tiết lộ metadata nhạy cảm.

### 16.2. Encryption at rest và in transit

Backup policy nên nêu:

- Có mã hóa dữ liệu lúc lưu không?
- Kết nối truyền backup/copy có TLS hoặc cơ chế bảo vệ được hỗ trợ không?
- Key nằm ở tài khoản/vùng nào và do ai sở hữu?
- Key rotation có làm mất khả năng đọc backup cũ không?
- Thời hạn giữ key có ít nhất đáp ứng retention của backup không?
- Restore sang region/account mới có thể truy cập key theo quyền không?
- Có log/audit mỗi lần decrypt/restore hay không?

**Hủy key sai thời điểm có thể khiến backup không thể phục hồi**, dù object/snapshot vẫn hiện diện.

### 16.3. Không gửi backup qua đường không được quản lý

Những cách làm nguy hiểm:

- Download snapshot/database export chứa dữ liệu production về laptop cá nhân.
- Upload backup lên bucket public để dễ chia sẻ.
- Đưa credential/key vào CI logs, chat hoặc ticket.
- Copy backup production vào môi trường dev không có kiểm soát dữ liệu.
- Giữ encryption key và backup cùng một shared admin credential không được bảo vệ.
- Restore sang project có quyền đọc rộng hơn production.

Golden path nên cung cấp đường **approved restore target** và controlled data access, tránh các workaround đó.

## 17. Multi-tenancy: khi một backup chứa dữ liệu nhiều ứng dụng

Chia sẻ instance giúp tiết kiệm nhưng có thể làm tăng độ khó phục hồi riêng một tenant.

### 17.1. Hai vấn đề tách biệt

1. **Isolation of access:** tenant A có đọc backup hoặc dữ liệu tenant B không?
2. **Isolation of recovery:** có thể khôi phục tenant A mà không làm quay lui dữ liệu tenant B không?

Một shared PostgreSQL instance có role/schema isolation tốt vẫn có thể chỉ hỗ trợ snapshot ở cấp toàn instance.

### 17.2. Restore một tenant trên shared database

Ví dụ team-orders và team-billing dùng logical DB riêng trên một instance:

1. Team-orders phát hiện bảng bị xóa nhầm.
2. Không restore snapshot trực tiếp đè lên shared production vì có thể quay lui team-billing.
3. Tạo recovery instance riêng trong boundary được phép.
4. Restore backup và xác minh đủ database/role/schema.
5. Extract dữ liệu team-orders phù hợp với quyền, data classification và ứng dụng.
6. Apply changes/cutover có kiểm chứng tới resource team-orders.
7. Đối soát giao dịch tốt phát sinh sau mốc backup.
8. Xóa recovery copy và thu hồi quyền theo retention.

Nếu engine/provider không có đường an toàn để restore tenant riêng, offering phải công bố **restore assisted/limited** hoặc chọn resource isolation mạnh hơn.

### 17.3. Bảo mật recovery environment

Recovery instance thường giữ dữ liệu ở một thời điểm có thể vẫn chứa thông tin nhạy cảm. Cần:

- Network private và quyền scoped.
- Credential mới, không tái sử dụng admin password cho nhiều team.
- Encryption/key access theo policy.
- Hạn chế export, logs và debug dumps.
- Owner và TTL/lifecycle riêng cho resource restore.
- Giám sát cost và điều kiện cleanup.
- Audit ai truy cập và lấy dữ liệu.
- Negative access tests giữa các tenant nếu phù hợp.

### 17.4. Dedicated không loại bỏ mọi rủi ro phục hồi chung

Hai dedicated instances vẫn có thể:

- Cùng phụ thuộc backup vault hoặc key service.
- Cùng region và identity provider.
- Cùng backup controller với bug chung.
- Cùng đội on-call và process change.

Nên vẽ **failure domains** thực tế, không suy khả năng recovery chỉ từ chữ dedicated.

## 18. Ma trận trách nhiệm: ai quyết định, ai thực hiện, ai nghiệm thu?

Đây là trọng tâm của quy định vận hành. “Backup do platform làm” chưa đủ vì **quyết định dữ liệu** khác **công việc kỹ thuật**.

### 18.1. Mẫu phân trách nhiệm

| Hoạt động | Application owner | Platform team | DBA/SRE/Data services | Security/Governance | Provider |
| --- | --- | --- | --- | --- | --- |
| Phân loại dữ liệu | Nêu loại và mục đích | Kiểm tra trong offering | Tư vấn constraints | Định nghĩa policy/approval | Không quyết định nghĩa vụ nghiệp vụ |
| Chọn recovery tier | Đề xuất RPO/RTO và impact | Catalog/support contract | Đánh giá khả thi | Review khi cần | Cung cấp khả năng kỹ thuật |
| Thiết lập backup | Khai báo intent | Policy/IaC/workflow/audit | Thiết kế và vận hành theo tier | Kiểm soát quyền/retention | Backup API/backend |
| Theo dõi job | Theo dõi ảnh hưởng app | Alert và status | Khắc phục backup engine/job | Review control failures | Provider state |
| Restore request | Nêu dữ liệu, thời điểm, mục đích | Authz, process/status | Preflight, thực thi phục hồi | Phê duyệt dữ liệu nhạy cảm | Restore mechanism |
| Chọn recovery point | Phê duyệt nghiệp vụ | Ghi decision log | Tư vấn khả năng kỹ thuật | Kiểm tra data policy | Available backups/PITR |
| Xác minh DB/schema | Chạy app tests, đối soát | Binding/health refs | Kiểm tra integrity/engine | Kiểm toán khi cần | Restore state |
| Phê duyệt cutover | Chịu trách nhiệm tác động nghiệp vụ | Orchestration/communications | Runbook và kỹ thuật | Theo rủi ro | Resource operations |
| Giữ/xóa bản sao | Xác nhận mục đích | TTL/lifecycle implementation | Xử lý kỹ thuật | Quyết định retention/hold | Provider deletion |
| Key/secret lifecycle | Không lưu credential tùy tiện | Binding và secret integration | Key usage trong restore | Chủ trì key policy/phân quyền | KMS/secret service |
| DR drill | Thử chức năng | Điều phối end-to-end | Thực hiện restore/failover | Kiểm soát bằng chứng | Hạ tầng DR |
| Cost | Giải thích nhu cầu dữ liệu | FinOps, quota, chargeback | Capacity planning | Retention compliance | Billing facts |

Một tổ chức có thể gộp vai trò hoặc dùng provider-managed operations. Dù thế, service catalog cần **một support entrypoint rõ**, sau đó nội bộ có escalation tương ứng.

### 18.2. Quyền yêu cầu không đồng nghĩa quyền thực thi

Developer có thể được phép gửi **restore request** trong team mình, nhưng không tự động được quyền đọc mọi production backup, giải mã dữ liệu hoặc ghi đè production DB. Phải tách:

- Người **đề xuất** recovery.
- Người **phê duyệt** data loss/recovery point.
- Người **thực thi** operation.
- Người **xác minh** dữ liệu/ứng dụng.
- Người **đóng incident và xem lại** chính sách.

Trong tình huống ít rủi ro dev/test, một người có thể thực hiện nhiều bước. Với dữ liệu quan trọng, separation of duties có thể là guardrail bắt buộc.

### 18.3. RACI nên gắn với kết quả

Tránh bảng chỉ ghi “Platform = Responsible” cho mọi thứ. Một ví dụ:

- **Platform** chịu trách nhiệm quy trình được khởi động, kiểm soát và quan sát đúng.
- **DBA/SRE** chịu trách nhiệm thực hiện restore theo phương pháp đã duyệt.
- **Data/Application owner** chịu trách nhiệm xác nhận điểm phục hồi và tính đúng dữ liệu nghiệp vụ.
- **Security/Data Governance** chịu trách nhiệm quy tắc retention và kiểm soát truy cập.
- **Provider** thực thi backend trong phạm vi sản phẩm/hợp đồng.

Nếu thiếu một mắt xích, operation có thể kết thúc về mặt kỹ thuật nhưng không thể công bố **recovered** cho người dùng.

## 19. Self-service khác assisted recovery

Một IDP không cần biến mọi chức năng restore thành một nút tự động một chạm. Tự phục vụ đúng nghĩa còn bao gồm **khả năng gửi yêu cầu, biết trạng thái và không cần đoán đầu mối**.

### 19.1. Ba mức hành động

| Mức | Ví dụ | Điều kiện |
| --- | --- | --- |
| **Self-service standard** | Restore DB dev vào instance mới trong data class được phép | Quyền, quota, backup và scope phù hợp |
| **Self-service with approval** | Restore production vào target riêng sau data-owner sign-off | Có preflight, quyền và audit |
| **Assisted recovery** | PITR production có nhiều datastore, cutover phức tạp, cross-region DR | Incident commander/data owner/DBA/SRE hỗ trợ |

### 19.2. Các loại restore khác nhau

- **Restore to new instance:** ít nguy cơ ghi đè resource đang dùng, nhưng cần dữ liệu/identity/network mới và cleanup.
- **In-place restore:** có thể tác động dữ liệu hiện tại, đòi approval và rollback/recovery plan rõ.
- **Object version recovery:** khôi phục version được phép theo key/version/time.
- **Table/record-level recovery:** cần cơ chế trích và đối soát dữ liệu, không nhất thiết dùng trực tiếp provider API.
- **Cross-region recovery:** đòi key, networking, residency, capacity và support tương ứng.
- **Dry-run/verification restore:** dùng để chứng minh khả năng và integrity, không tự chuyển traffic production.

### 19.3. Policy-as-code áp cho restore

Quyết định có thể dựa trên:

- Caller identity và quyền thuộc owner/team.
- Resource/data classification và environment.
- Backup location, retention/hold, encryption key availability.
- Target environment có đáp ứng data security không?
- Restore type có nguy cơ ghi đè data/consumer khác không?
- Quota/budget và capacity để chạy song song.
- Cần approval nào, ai có quyền ký?
- Có incident/change ID, audit và expiry của recovery environment không?
- Có hỗ trợ operation trong tier này không?

Guardrail phải được thực thi tại API/provider, không chỉ ẩn nút ở portal.

## 20. API bất đồng bộ cho yêu cầu restore

Mỗi restore có thể chạy dài, thất bại từng bước hoặc cần chấp thuận thủ công. Dùng operation state và idempotency phù hợp.

### 20.1. Request giả định

~~~http
POST /v1/data-recovery-requests
Idempotency-Key: restore-orders-dev-20261201-01
Content-Type: application/json
Authorization: Bearer <trusted-requester-token>

{
  "resourceId": "db-orders-dev-01",
  "recoveryMode": "RESTORE_TO_NEW_INSTANCE",
  "recoveryPoint": {
    "type": "SNAPSHOT",
    "snapshotReference": "snap-orders-dev-042"
  },
  "target": {
    "environment": "dev",
    "ownerTeam": "team-orders",
    "networkProfile": "private-dev"
  },
  "purpose": "Verify application recovery",
  "approvalReference": null
}
~~~

Đây là giao diện minh họa. Trong triển khai thật phải xác minh owner từ nguồn đáng tin, không tin hoàn toàn dữ liệu client gửi.

~~~http
HTTP/1.1 202 Accepted
Location: /v1/data-recovery-operations/rec-204
Content-Type: application/json

{
  "operationId": "rec-204",
  "state": "VALIDATING",
  "resourceId": "db-orders-dev-01",
  "statusUrl": "/v1/data-recovery-operations/rec-204"
}
~~~

**202 Accepted không đồng nghĩa backup phù hợp, restore thành công hoặc ứng dụng đã phục hồi.** Nó chỉ nghĩa yêu cầu được tiếp nhận vào workflow.

### 20.2. Status cần phân biệt các bước

~~~json
{
  "operationId": "rec-204",
  "state": "VERIFYING",
  "resourceId": "db-orders-dev-01",
  "targetResourceId": "db-orders-recovery-01",
  "recoveryPoint": {
    "reference": "snap-orders-dev-042",
    "observedValid": true
  },
  "steps": [
    {"name": "authorize-and-policy", "state": "SUCCEEDED"},
    {"name": "backup-integrity", "state": "SUCCEEDED"},
    {"name": "provision-recovery-target", "state": "SUCCEEDED"},
    {"name": "restore-provider-data", "state": "SUCCEEDED"},
    {"name": "apply-identity-and-network", "state": "SUCCEEDED"},
    {"name": "application-data-validation", "state": "RUNNING"}
  ],
  "requestedByTeam": "team-orders",
  "supportRoute": "platform-data-help",
  "recoveryTargetExpiration": "2026-12-04T00:00:00Z"
}
~~~

Response không chứa secret/password. Quyền đọc trạng thái và resource refs cũng phải theo owner/data scope.

### 20.3. Các trạng thái có nghĩa

| State | Ý nghĩa |
| --- | --- |
| REQUESTED | Yêu cầu được ghi bền vững |
| VALIDATING | Kiểm tra scope, owner, policy, backup và key |
| WAITING_APPROVAL | Đợi người có thẩm quyền chấp thuận |
| PROVISIONING_TARGET | Tạo hoặc xác minh recovery environment |
| RESTORING | Provider/engine tái tạo dữ liệu |
| BINDING | Cấu hình IAM/network/secrets |
| VERIFYING | Kiểm tra integrity, schema, app và dữ liệu |
| READY_FOR_CUTOVER | Phục hồi thử đã đạt, chờ quyết định chuyển |
| CUTTING_OVER | Thay endpoint/traffic theo plan |
| RECOVERED | Mục tiêu được xác minh theo hợp đồng |
| FAILED | Lỗi có bước, trạng thái tài nguyên và remediation |
| BLOCKED | Data policy, retention, approval hoặc key chưa đáp ứng |
| CANCELLED | Yêu cầu bị hủy theo semantics an toàn |

Một restore chỉ để kiểm thử có thể kết thúc ở **VERIFIED_TEST_RESTORE** thay vì chuyển production; không nên dùng một trạng thái RECOVERED mơ hồ cho cả hai loại.

### 20.4. Idempotency, retries và concurrency

- Retry request không tạo nhiều recovery instances không kiểm soát.
- Idempotency key gắn với actor/resource/recovery point/target scope và thời hạn.
- Nếu provider timeout, reconcile actual target state trước khi retry.
- Không chạy hai restore ghi đè cùng database đồng thời.
- Kiểm tra resource version và thay đổi policy trong lúc đợi approval.
- Nếu recovery point không còn trong retention khi job chạy, báo BLOCKED/FAILED có căn cứ.
- Không xóa resource production vì restore sang instance mới thất bại.
- Cleanup recovery target phải theo data policy/retention, không mặc định xoá ngay khi có một bước lỗi.

### 20.5. Lỗi có thể hành động

~~~json
{
  "operationId": "rec-204",
  "state": "BLOCKED",
  "error": {
    "code": "RECOVERY_POINT_NOT_AVAILABLE",
    "category": "RETENTION",
    "retryable": false,
    "message": "Recovery point yeu cau nam ngoai cua so duoc ho tro",
    "remediation": "Chon diem phuc hoi con kha dung hoac lien he data owner va support",
    "supportRoute": "platform-data-help"
  }
}
~~~

Không cung cấp cách vượt retention/hold hoặc truy cập bản sao ngoài quyền của requester. Một thông báo hữu ích chỉ cần giải thích giới hạn và đường hỗ trợ hợp lệ.

## 21. Hành trình restore end-to-end: từ phát hiện lỗi tới nghiệm thu nghiệp vụ

Một quy trình recovery phải có **mốc ra quyết định**, không chỉ danh sách lệnh kỹ thuật.

### 21.1. Các giai đoạn

~~~mermaid
flowchart TD
    A["Incident / restore request"] --> B["Triage scope và bảo toàn bằng chứng"]
    B --> C["Xác định data owner, RPO/RTO và recovery point"]
    C --> D["Authz, approval, backup/key verification"]
    D --> E{"Backup phù hợp và đọc được?"}
    E -->|Không| X["BLOCKED + incident escalation + alternatives"]
    E -->|Có| F["Tạo recovery target cách ly"]
    F --> G["Restore data / logs / object versions"]
    G --> H["Integrity, schema, IAM, network checks"]
    H --> I{"Data/application tests đạt?"}
    I -->|Không| J["Giữ cách ly, điều tra, thử point khác nếu được phép"]
    J --> C
    I -->|Có| K["Business owner sign-off"]
    K --> L["Canary / approved cutover"]
    L --> M["Monitor, reconcile downstream, audit"]
    M --> N["Retire old/temporary copies theo policy"]
~~~

### 21.2. Mỗi bước cần đầu vào và điều kiện dừng

| Bước | Đầu vào | Điều kiện hoàn tất/ra quyết định |
| --- | --- | --- |
| Triage | Symptom, incident ID, thời gian, owner | Phạm vi bị ảnh hưởng và mức severity |
| Chọn point | Recovery objective, logs, điểm hiện có | Data owner đồng ý hệ quả mất/chênh dữ liệu |
| Validate backup | Manifest, integrity, keys, location | Backup có thể dùng, không vượt policy |
| Provision target | Region/network, size, IAM, quota | Môi trường phục hồi an toàn và sẵn sàng |
| Restore | Engine/provider operation | Dữ liệu hoàn nguyên theo mốc, không lỗi không xử lý |
| Verify | Checksums, schema, sample queries, app tests | Integrity và application behavior đạt |
| Cutover | Traffic/endpoint/binding plan, approval | Ứng dụng dùng đúng target |
| Reconcile | Downstream events, missing transactions | Business owner xác nhận consistency |
| Closure | Monitoring, costs, temporary resources | Audit, report, cleanup theo retention |

### 21.3. Bảo toàn chứng cứ và tránh sửa sai thêm

Khi dữ liệu bị corruption hoặc xóa nhầm:

- Hạn chế các tác vụ ghi tiếp gây khó xác định recovery point khi cần.
- Ghi nhận log/incident timeline theo quyền và retention.
- Không thao tác trực tiếp trên production mà không có plan.
- Không overwrite bản backup cuối còn hợp lệ.
- Nếu phải tạm dừng consumer, có phương án message retention/backpressure.
- Xác định tác động của side effects không thể hoàn tác.
- Không công bố “không mất dữ liệu” khi chưa đối soát.

### 21.4. Restore point đúng còn phụ thuộc tính nhất quán xuyên dịch vụ

Một hệ thống đặt hàng có thể dùng:

- PostgreSQL cho order state.
- Queue cho email dispatch.
- Object storage cho hóa đơn PDF.
- Cache cho catalog.
- Một payment API bên ngoài.

Restore chỉ PostgreSQL về 10:00 trong khi email đã gửi đến 10:30 có thể làm lặp email khi replay. Cần **business-level reconciliation**, idempotency và dữ liệu nguồn đáng tin thay vì mặc định có transaction xuyên mọi provider.

## 22. Cutover, rollback và giới hạn có thể hoàn nguyên

Một bản dữ liệu đã restore thành công vẫn chưa nên thay ứng dụng đang chạy nếu chưa có quyền và kế hoạch cutover.

### 22.1. Các lựa chọn chuyển

| Cách | Phù hợp khi | Cảnh báo |
| --- | --- | --- |
| Đổi endpoint/binding | App dùng configuration reference có thể chuyển | Connection pool/cert/identity có thể cần refresh |
| Blue/green resource | Hai môi trường song song, validation rõ | Dual-running cost, đồng bộ dữ liệu và routing |
| Canary traffic | Có thể kiểm tra ít traffic đúng phạm vi | Stateful writes cần kế hoạch consistency |
| Read-only recovery | Cần truy vấn/trích dữ liệu mà không ghi đè | Dữ liệu nhạy cảm, permissions và export |
| In-place overwrite | Được phép và có recovery plan chặt | Rủi ro mất dữ liệu hiện tại lớn |
| Forward repair | Chỉ sửa bản ghi sai hoặc replay missing events | Cần biết invariants và idempotency |

### 22.2. “Rollback” không phải lúc nào chỉ đổi DNS

Nếu ứng dụng bắt đầu ghi vào database mới, quay về database cũ có thể mất những giao dịch vừa được chấp nhận. Nếu queue đã ack events theo target mới, đổi broker lại có thể dẫn tới xử lý trùng.

Trước cutover, ghi rõ:

- Mốc cuối còn rollback an toàn.
- Cơ chế đồng bộ ngược nếu có.
- Dữ liệu có thể không phục hồi bằng rollback.
- Ai phê duyệt chuyển sang forward-fix.
- Thời điểm đóng write traffic và xử lý in-flight requests.
- Connection drain, identity và TLS changes.
- Cách quyết định khi metrics/health khác mong đợi.

### 22.3. Verification checklist

- Source/target data có checksum hoặc phép đối soát phù hợp.
- Schema, extensions, users/roles và migrations tương thích.
- Application identity kết nối qua private network và TLS.
- Các action được phép thành công, quyền cấm vẫn bị chặn.
- Queue/outbox/consumer offsets được xử lý theo plan.
- Object references và files tồn tại đúng.
- Customer-facing flows/passive checks đạt.
- Telemetry, backup policy và alert có trên target.
- Cost, residual resources và owner được cập nhật.
- Incident/change log có người chịu trách nhiệm.

## 23. Diễn tập phục hồi: backup chỉ đáng tin khi đã thử

Một **restore drill** nhằm chứng minh khả năng phục hồi trong điều kiện đã định, đo thực tế và phát hiện điểm nghẽn trước incident.

### 23.1. Diễn tập phải đại diện cho rủi ro

| Cấp diễn tập | Cách làm | Giới hạn |
| --- | --- | --- |
| Backup inventory check | Xác minh backup tồn tại, age và metadata | Không chứng minh đọc được dữ liệu |
| Integrity/manifest check | Checksum/verification theo engine | Chưa chứng minh ứng dụng chạy được |
| Restore to sandbox | Dựng instance mới từ bản sao | Chưa chứng minh cutover production |
| Application recovery rehearsal | Binding + smoke tests + đối soát data | Có thể thiếu region/failure-domain tình huống thật |
| Cross-region/DR exercise | Thử quy trình khi một boundary mất khả dụng | Chi phí/rủi ro cao, cần kế hoạch và approval |
| Game day nhiều hệ thống | DB, queue, object, identity và người vận hành | Yêu cầu kiểm soát an toàn và phạm vi rõ |

### 23.2. Một drill plan tối thiểu

~~~yaml
# Mô hình giả định cho bài thực hành.
apiVersion: platform.example.org/v1
kind: RecoveryExercise
metadata:
  id: drill-orders-db-quarterly
spec:
  offeringId: postgresql-production-standard
  resourceReference: db-orders-prod-01
  scenario: accidental-table-deletion-in-sandbox
  scope: restore-to-isolated-environment
  recoveryPoint: approved-snapshot-or-pitr-point
  targets:
    targetEnvironment: recovery-isolated
    dataAccess: restricted
  checks:
    - backup-availability
    - key-access
    - engine-data-integrity
    - app-identity-tls-connectivity
    - schema-compatibility
    - business-invariant-sample
    - cleanup-policy
  measures:
    - actualRecoveryPointGap
    - elapsedTimeToVerifiedRecovery
    - operatorInterventions
    - failedOrManualSteps
  approvals:
    required: [resource-owner, data-owner]
  evidence:
    destination: approved-audit-system
  cleanup:
    retainPerDataPolicy: true
~~~

Tần suất “quarterly” trong ID chỉ là ví dụ; tần suất drill phải dựa trên risk/tier và năng lực hỗ trợ. Một số gói dev có thể ít diễn tập hơn, nhưng nếu tuyên bố có restore thì ít nhất cần bằng chứng thích hợp.

### 23.3. Thực hiện drill

1. Chọn case rủi ro, phạm vi không phá production.
2. Phê duyệt tài nguyên và data class được dùng.
3. Chọn recovery point hợp lệ, ghi timestamps.
4. Khôi phục sang environment được cách ly.
5. Xác minh key, identity, schema, row counts, checksums khi phù hợp.
6. Chạy application smoke tests và invariant checks.
7. Đo thời gian thực ở từng bước, kể cả manual approval.
8. Ghi điều gì không được diễn tập (ví dụ region outage).
9. Ghi lỗi, owner khắc phục và thời hạn theo quy trình.
10. Dọn resource phục hồi theo policy, kiểm tra chi phí.
11. Cập nhật runbook, offering và RPO/RTO claims nếu bằng chứng không đáp ứng.

### 23.4. Thước đo không nên chỉ có “drill passed”

| Chỉ số | Giải thích |
| --- | --- |
| Drill coverage | Bao nhiêu offering/resources/tier đã được thử |
| Last successful drill age | Bao lâu chưa chứng minh khôi phục |
| Actual RTO distribution | Bao lâu để dùng được, không chỉ provider restore |
| Actual recovery point gap | Dữ liệu tới mốc nào còn phục hồi được |
| Manual step count | Mức phụ thuộc vào người chuyên trách |
| Validation failure rate | Lỗi integrity, schema, IAM, app checks |
| Cleanup completion | Recovery instance/key/binding đã được xử lý |
| Evidence completeness | Có đủ owner, mốc thời gian và kết quả để audit |

### 23.5. Không dùng dữ liệu production thật ở sandbox thiếu quyền

Nếu cần thử với dữ liệu thực:

- Environment phải đáp ứng data classification.
- Quyền xem/xuất dữ liệu có scope.
- Có masking/tokenization khi phù hợp.
- Không giữ bản sao vượt retention.
- Logs và screenshots của diễn tập không lộ dữ liệu/secret.
- Recovery keys không được lưu ở tài liệu rộng quyền.

**Diễn tập bảo vệ dữ liệu** không được trở thành nguồn rò rỉ dữ liệu mới.

## 24. Monitoring, SLI và alert cho backup/restore

### 24.1. Backup observability không chỉ nhìn job status

| Chỉ số | Câu hỏi |
| --- | --- |
| Last successful backup age | Bản sao hợp lệ cuối gần đây đến đâu? |
| Backup job success/failure | Job nào lỗi và kéo dài bao lâu? |
| Backup duration | Window sao lưu có ảnh hưởng workload không? |
| Bytes/objects protected | Phạm vi bảo vệ có đúng dữ liệu mục tiêu? |
| PITR/log shipping lag | Có khoảng trống trong recovery window không? |
| Backup copy/replication lag | Bản sao ngoài boundary đã cập nhật chưa? |
| Encryption/key health | Có thể đọc và sử dụng key không? |
| Retention policy compliance | Bản backup được giữ/xóa đúng thời hạn? |
| Backup immutability status | Lock/hold và quyền có đúng không? |
| Verified restore availability | Bao nhiêu resources có drill thành công gần đây? |
| Restore operation failures | Lỗi ở bước nào và owner nào chịu trách nhiệm? |
| Recovery target orphan count | Bản phục hồi tạm nào còn tồn sau job? |

### 24.2. Backup age alert khác provider job alert

Một snapshot job đêm qua báo FAILED nhưng backup hợp lệ ngày trước vẫn đủ RPO cho dev/test có thể tạo cảnh báo warning. Ngược lại, nếu log shipping dừng 20 phút trên một tier có mục tiêu phục hồi chặt, cần escalation theo policy ngay cả khi nightly snapshot job gần nhất báo success.

Vì vậy threshold nên dựa trên **mục tiêu recovery của tier** chứ không phải một ngưỡng chung “24h backup age” cho mọi offering.

### 24.3. Ví dụ SLI/SLO minh họa

> Với offering PostgreSQL Dev Recoverable, theo dõi phần trăm instance đủ điều kiện có ít nhất một backup hợp lệ trong khoảng thời gian đã công bố, backup age không vượt policy và kiểm tra restoration được thực hiện theo lịch đã duyệt. Mọi exclusions, cách xác minh backup hợp lệ và thời gian đo phải được ghi trong metric contract.

Ví dụ viết có mục đích; chưa có con số SLO vì **mục tiêu** phải được quyết định theo khả năng thực sự và mức rủi ro. Nếu muốn cam kết một mức phần trăm, cần nguồn đo, kỳ đánh giá, owner và hậu quả khi không đạt.

### 24.4. Không dùng một trạng thái xanh cho mọi thứ

Một database có thể:

- **HEALTHY** khi ứng dụng truy cập tốt.
- **BACKUP_DEGRADED** vì log shipping trễ.
- **RESTORE_NOT_VERIFIED** vì quá hạn drill.
- **RETENTION_NONCOMPLIANT** vì bản sao không được xóa đúng.
- **KEY_ACCESS_AT_RISK** vì key sắp bị thay quyền.
- **COST_AT_RISK** vì old snapshots đang tích lũy.

Một metric tổng “Database OK” sẽ che các tình huống này. IDP nên có các conditions hoặc status fields rõ, không gán tất cả vào uptime.

### 24.5. Correlation IDs và bảo vệ logs

Một restore operation cần liên kết:

- Request/incident/change ID.
- Resource ID, offering/policy version.
- Snapshot/log reference theo quyền.
- Actor/approver, target ID, thời gian.
- Provider job ID và mã lỗi.
- IAM, key, network, integrity và app validation states.
- Cost/cleanup references.

Không log credential, tokens, encryption key hoặc raw record nhạy cảm. Chỉ cung cấp thông tin cần thiết theo actor và quyền xem.

## 25. Quản lý backup khi tài nguyên được đổi size, upgrade hoặc ngừng dùng

### 25.1. Trước thay đổi có rủi ro dữ liệu

Một engine upgrade hoặc schema migration có thể yêu cầu:

1. Xác định data owner và change scope.
2. Kiểm tra backup/PITR window còn hoạt động.
3. Xem có cần recovery point trước thay đổi không.
4. Xác minh restore compatibility với engine/schema cũ và mới.
5. Ước lượng thời gian khôi phục theo mục tiêu.
6. Chuẩn bị plan khi upgrade một chiều không thể rollback.
7. Thông báo downtime/failover và người hỗ trợ.
8. Lưu operation ID, approvals và audit.

Không coi mọi snapshot trước upgrade là “rollback 1-click” nếu data file format/schema đã thay đổi theo cách không hạ cấp được.

### 25.2. Khi đổi size hoặc storage

Thay size database có thể thay topology, IOPS, backup duration, cost hoặc thời gian restore. Với cache, dữ liệu có thể được rebuild theo source chứ không phải backup. Với queue, retention/disk và DLQ có thể thay đổi. Với object storage, đổi class có thể làm retrieval delay và costs khác.

Nếu một change làm recovery tier không còn đạt mục tiêu, IDP nên **chặn hoặc yêu cầu assisted review**, không tự giữ nhãn supported như cũ.

### 25.3. Khi xóa service instance

Phải phân biệt ba mốc:

- **Resource deletion requested:** owner xin ngừng sử dụng.
- **Resource removed at provider:** instance đã không còn theo provider.
- **Data protection lifecycle resolved:** backup/copies/keys/retention/hold, access và residual cost đã được xử lý đúng.

Ví dụ:

~~~text
Production DB deleted by approved change
  -> database instance removed
  -> final snapshot retained per policy
  -> backup permissions kept with scoped operator
  -> app bindings revoked
  -> cost center still accountable for retained backup
  -> backup expires or hold released by authorized process
  -> final deletion verification + audit
~~~

Không ghi “toàn bộ dữ liệu xóa vĩnh viễn” chỉ vì database instance đã biến mất.

### 25.4. Tombstone cho tài nguyên đã retired

Giữ metadata cần thiết theo policy:

- Resource ID, owner, offering/policy versions.
- Ngày xóa và ai phê duyệt.
- Backup references còn tồn và expiry/hold.
- Encryption key dependency nếu có.
- Chi phí còn phát sinh và cost center.
- Cách liên hệ support khi cần khôi phục.
- Kết quả xác minh delete khi hoàn tất.

**Tombstone không chứa secret value hoặc toàn bộ dữ liệu đã xóa.** Retention của audit metadata phải có giới hạn và quyền phù hợp.

### 25.5. Cleanup phải xử lý backup residual

Một database dev đã deleted nhưng snapshot được giữ ngoài ý muốn sáu tháng có thể gây chi phí và rủi ro dữ liệu. Nên có inventory và cảnh báo:

- Backup không còn parent resource/owner rõ.
- Final snapshot retention vượt policy.
- Recovery environment quá TTL.
- Object versions không còn mục đích.
- KMS key có nguy cơ bị xóa trước backup expiry.
- Cross-region copy còn tồn nhưng chưa được phân loại.
- Quota dự trữ bị chiếm bởi bản sao không cần.

Không tự xóa những bản sao có legal hold/retention ngay cả khi chúng đang tốn phí.

## 26. DR và phục hồi ở boundary khác

### 26.1. Phân biệt high availability và disaster recovery

HA xử lý một số lỗi hạ tầng cục bộ với failover/replication, có thể không đòi restore từ backup. DR giải quyết những sự cố lớn hơn như mất region, corruption diện rộng hoặc compromised control plane, với yêu cầu khôi phục dữ liệu, hạ tầng, identity và ứng dụng.

Không có một kiến trúc DR đúng cho mọi gói. Chọn theo workload, data classification, RPO/RTO, cost và risk appetite.

### 26.2. Các kiểu DR khái niệm

| Mô hình | Đặc điểm | Cần kiểm chứng |
| --- | --- | --- |
| Backup-and-restore | Dựng lại resource từ backup khi sự cố | Restore time, key, network, capacity, logs |
| Pilot light | Một số thành phần/metadata/replicas được giữ ở trạng thái tối thiểu | Phần nào cần khởi động, consistency |
| Warm standby | Môi trường dự phòng có capacity hạn chế | Failover, data lag, scaling |
| Active/active | Nhiều nơi cùng phục vụ theo thiết kế | Consistency/conflict, routing, cost, complexity |

Các tên trên không tự đảm bảo một mức RPO/RTO. Một “warm standby” không có đường auth/network hoặc data validation có thể không phục vụ được ứng dụng sau cutover.

### 26.3. Cần kiểm tra nhiều phụ thuộc chung

Khi target DR ở vùng khác, đừng chỉ kiểm tra dữ liệu đã copy:

- DNS/traffic routing có chuyển được?
- IAM/STS, workload identity có hoạt động ở vùng mới?
- Encryption keys có sẵn và được phép dùng?
- Secrets, certificates và service bindings có được tạo?
- Queue/stream offsets và side effects xử lý thế nào?
- Object references và data residency có hợp lệ?
- Capacity/quota ở vùng đích đủ không?
- Catalog/service ownership/on-call đã cập nhật?
- Có báo cáo actual RPO/RTO và business validation không?

### 26.4. Một DR test có thể tác động production

Chuyển traffic hoặc test failover có thể gây gián đoạn. Cần kế hoạch thử với phạm vi và quyền, giả định, kịch bản rollback/forward recovery, thông báo và mức rủi ro chấp nhận được. Có thể bắt đầu bằng sandbox và verification drills, nhưng phải thừa nhận giới hạn của chúng.

## 27. TCO của data protection và recovery

Backup không phải tài nguyên miễn phí. Chi phí gồm cả dữ liệu giữ lâu và năng lực khôi phục thực tế.

### 27.1. Các thành phần chi phí

| Nhóm | Ví dụ |
| --- | --- |
| Backup storage | GB-month snapshots, database logs, object versions |
| Data movement | Backup copy giữa vùng/account, egress/retrieval |
| Compute | Job export/import, restore instances, warm standby |
| Encryption/keys | KMS usage và key-management operations |
| Monitoring/audit | Job logs, compliance evidence, alerts |
| Labor | Restore drills, incident/on-call, runbook, security review |
| Retention/holds | Bản sao không được xóa trước mốc |
| Migration | Parallel resources, consistency checks và cutover |
| Residual data | Backup còn sau instance delete, archive copies |
| Opportunity cost | Resource/engine downtime hoặc chi phí chờ approval |

### 27.2. Phép tính backup retention minh họa

Giả sử một nhóm có **10 backup đầy đủ**, mỗi bản trung bình **20 GiB**. Đơn giá lưu giả định **0,05 đơn vị tiền/GiB-tháng**, lưu đều trong cả một kỳ, chưa có incremental compression/dedup, metadata overhead hay phí requests.

Tổng dung lượng tính phí giả định:

\[
10\times20=200\ \text{GiB}
\]

Chi phí lưu trong kỳ:

\[
200\times0{,}05=10\ \text{đơn vị tiền}
\]

Nếu giảm số bản lưu từ 10 còn 5, chi phí storage trong mô hình giảm từ 10 xuống 5 đơn vị; **nhưng không được giảm retention chỉ vì tiết kiệm** nếu điều đó khiến recovery objective hoặc nghĩa vụ dữ liệu không đạt.

### 27.3. Retention và chi phí không luôn tuyến tính

- Incremental backup có thể deduplicate dữ liệu.
- Database WAL/log growth phụ thuộc write rate.
- Snapshot copy có thể có phí khác bản chính.
- Immutable/locked copy có thể không xóa được để giảm cost.
- Restore compute phát sinh ngay cả khi storage thấp.
- Object archive tier có retrieval/early-deletion fee.
- Egress, cross-region/network và key operations có thể lớn.

Muốn kết luận tiết kiệm thực phải dùng hóa đơn, usage và policy đã được xác minh.

### 27.4. Đánh giá trade-off theo mục tiêu

Một tier yêu cầu RTO rất thấp có thể cần warm standby luôn chạy, đắt hơn backup-and-restore. Nếu business chấp nhận gián đoạn dài hơn, chọn backup-and-restore có thể hợp lý — nhưng chỉ sau khi application owner xác nhận downtime/data loss tolerance và có drill phù hợp.

**Mục tiêu không phải giảm mọi chi phí backup; mục tiêu là bảo vệ dữ liệu và phục hồi ở mức rủi ro/tài chính đã chấp nhận.**

## 28. Tình huống tổng hợp: khôi phục dịch vụ đặt hàng qua nhiều datastore

**Bối cảnh giả định:** Công ty An Bình có IDP phục vụ 18 nhóm ứng dụng. Nhóm **team-orders** vận hành order-api production, email-worker và invoice-service. Các dependencies:

- PostgreSQL lưu đơn hàng và trạng thái giao dịch.
- Work queue chuyển nhiệm vụ gửi email xác nhận.
- Object storage lưu PDF hóa đơn.
- Cache tăng tốc đọc catalog.
- Một payment service bên ngoài ghi nhận thanh toán.

Offering production PostgreSQL được thiết kế có backup/PITR trong phạm vi đã hỗ trợ, private IAM, dashboard và data owner. Queue có retention/DLQ riêng. Bucket có versioning/retention theo policy. Cache có khả năng rebuild, không cam kết giữ mọi key.

### 28.1. Sự cố

Lúc **11:10**, một deployment sai chạy migration xóa cột cần thiết và làm sai một số bản ghi đơn hàng. Team phát hiện lúc **11:18**.

Các bước đầu tiên:

1. Triage, xác minh mức tác động và mở incident.
2. Giới hạn write traffic hoặc disable thao tác gây lỗi theo runbook.
3. Chặn migration tiếp theo, bảo toàn logs/manifest hiện có.
4. Kiểm tra provider resource health và các backup/PITR points hợp lệ.
5. Hỏi data owner lựa chọn: sửa dữ liệu cục bộ, restore bảng riêng hay phục hồi instance.
6. Xác định những đơn hàng hợp lệ được tạo sau mốc 11:10 và cách giữ chúng.
7. Phối hợp queue, object storage và payment service để không gây side effects trùng.
8. Không xóa production database vì workflow restore vào target khác bị lỗi.

### 28.2. Lựa chọn kỹ thuật

| Phương án | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| Patch dữ liệu/schema tại chỗ | Có thể giữ giao dịch mới, giảm cutover | Cần biết phạm vi lỗi và kiểm thử |
| PITR sang instance cô lập | Có bản trạng thái trước lỗi để đối chiếu | Cần trích dữ liệu, không ghi đè giao dịch tốt |
| Restore toàn production về trước 11:10 | Đơn giản hóa một số tình huống kỹ thuật | Có thể mất giao dịch hợp lệ sau thời điểm đó |
| Phục hồi bảng từ logical export | Phạm vi hẹp hơn nếu công cụ hỗ trợ | Phụ thuộc schema, foreign keys, consistency |
| Replay events/outbox | Có thể tái tạo một số biến đổi | Duplicate, ordering, side effects bên ngoài |

Không có lựa chọn đúng duy nhất; cần dựa vào data consistency, business impact, khả năng recovery và quyền phê duyệt.

### 28.3. Một runbook quyết định

~~~mermaid
flowchart TD
    A["Incident: dữ liệu orders sai"] --> B["Xác định lỗi logic và ngăn lan rộng"]
    B --> C["Đánh giá các recovery points, logs và dữ liệu sau lỗi"]
    C --> D{"Có thể sửa cục bộ và xác minh?"}
    D -->|Có| E["Scoped data repair + tests + audit"]
    D -->|Không| F["Restore vào môi trường cô lập"]
    F --> G["So sánh trạng thái trước/sau lỗi"]
    G --> H["Thiết kế selective merge hoặc cutover"]
    E --> I["Đối soát queue, object, payment"]
    H --> I
    I --> J{"Business owner xác nhận đúng?"}
    J -->|Không| K["Tiếp tục điều tra / recovery path khác"]
    J -->|Có| L["Công bố recovered + monitor + cleanup"]
~~~

### 28.4. Trách nhiệm từng bên

| Bên | Việc chính trong incident |
| --- | --- |
| Application owner | Xác nhận nghiệp vụ, chọn dữ liệu cần giữ và smoke tests |
| Data owner | Phê duyệt recovery point/ảnh hưởng mất dữ liệu, giữ/xóa bản sao |
| Platform team | IDP workflow, IAM, network, status, audit, coordination |
| DBA/SRE | Phân tích engine, PITR/restore, integrity và hỗ trợ cutover |
| Security/Governance | Giám sát truy cập dữ liệu nhạy cảm, retention và evidence |
| Provider | API/resource backup-restore theo giới hạn sản phẩm |

### 28.5. Các bằng chứng cần lưu

- Mốc incident detection và containment.
- Last valid recovery point, actual data gap.
- Backup policy và những điểm phục hồi đã xem.
- Engine/schema version, role/key/network phục hồi.
- Ai chọn recovery plan và những trade-off đã chấp thuận.
- Logs job, kết quả integrity/app/business tests.
- Thời điểm cutover và thời điểm business service được xác minh.
- Queue replay/idempotency, object version decisions.
- Recovery target cleanup/retention và residual cost.
- Điều chỉnh policy/drill/runbook sau incident.

**Kết luận case:** Việc PostgreSQL restore thành công chỉ giải quyết một phần. Giá trị của IDP nằm ở đường phục hồi **đúng quyền, có dữ liệu nhất quán, có người nghiệm thu và không bỏ lại tài nguyên nhạy cảm**.

## 29. Đo chất lượng quy định theo hành trình và theo từng gói

Nếu chỉ báo “100% backup jobs bật”, tổ chức chưa biết developer có thực sự khôi phục ứng dụng được không.

### 29.1. Phân loại nhu cầu

- **Demand:** nhu cầu bảo vệ hoặc phục hồi độc lập theo service/job.
- **Eligible:** nằm trong offering, policy, quyền và recovery mode được hỗ trợ.
- **Adopted:** nhóm sử dụng IDP self-service/standard request path.
- **Accepted:** request được nhận nhưng chưa hoàn tất.
- **Verified restored:** dữ liệu và ứng dụng đạt điều kiện nghiệm thu tương ứng.
- **Self-served:** hoàn tất không cần operator thao tác thay trong những hành trình được phép.
- **Assisted:** hoàn tất với nhóm chuyên trách, có thể là thiết kế đúng cho production.
- **Denied/blocked:** bị chặn hợp lệ do retention/hold/scope/quyền/backup unavailable.
- **Failed:** lỗi workflow/provider hoặc validation không đạt.
- **Unprotected:** resource thuộc phạm vi cần backup nhưng không có backup valid theo policy.

### 29.2. Ví dụ funnel cho self-service restore dev/test

Giả định một kỳ có 100 nhu cầu restore/verify recovery độc lập, đã loại duplicate retries:

- 70 nhu cầu nằm trong scope của gói self-service.
- 56 trong 70 chọn đường IDP.
- 45 trong 56 đạt kết quả cuối được xác minh không cần operator thao tác thay.
- 11 hành trình còn lỗi/quota hoặc cần can thiệp.
- 30 nhu cầu ngoài self-service scope, trong đó có những nhu cầu production cần assisted.

| Chỉ số | Công thức | Giá trị |
| --- | --- | ---: |
| Coverage | 70 / 100 | **70%** |
| Adoption trong scope | 56 / 70 | **80%** |
| Verified completion trên IDP starts | 45 / 56 | **80,4%** |
| Self-service completion trong scope | 45 / 70 | **64,3%** |
| Overall self-served demand | 45 / 100 | **45%** |

Không nên coi 30 nhu cầu production assisted là “lỗi sản phẩm” nếu đó là mode vận hành được thiết kế có trách nhiệm. Cần một metric **assisted outcome** riêng: recovery có hoàn thành, mất bao lâu và rủi ro gì.

### 29.3. Scorecard cân bằng

| Mục tiêu | Metric | Cần phân khúc theo |
| --- | --- | --- |
| Có bản sao hợp lệ | Backup compliance/age, policy coverage | Offering, tier, region, data class |
| Khôi phục được | Restore-drill success, last success age | Resource, restore mode, engine version |
| Đạt mục tiêu | Actual RPO gap và measured RTO | Scenario, tier, recovery scope |
| Developer tự phục vụ | Verified completion, p75 request-to-result | Dev/test vs production, approval path |
| An toàn | Access/policy violations, denied unsafe restore | Actor, environment, data class |
| Vòng đời | Stale backups, recovery targets past TTL | Owner, retention/hold reason |
| Chi phí | Cost per protected GB, cost per drill, residual storage | Provider, tier, resource type |
| Sẵn sàng ứng phó | On-call response, manual steps, runbook freshness | Operator team, scenario |
| Phát hiện rủi ro | Backup copy lag, key rotation risk, restore failures | Failure domain |
| Trải nghiệm | Developer confidence và time to understand policy | New teams, common journeys |

### 29.4. Không tối ưu nhầm chỉ số

- Tăng backup success bằng cách bỏ qua backup verification là sai.
- Giảm cost bằng cách rút retention dưới nghĩa vụ hoặc RPO/RTO là sai.
- Tăng restore completion bằng cách bỏ authorization hoặc cutover checks là sai.
- Giảm incidents bằng cách không thử DR có thể che rủi ro.
- Đếm provider restore success thay application validation có thể tạo false confidence.
- Đo average RTO có thể che một số tail incidents kéo dài.
- Deny một yêu cầu restore trái data policy có thể là hành vi bảo vệ đúng, không phải technical failure.

## 30. Những anti-pattern dễ làm sai quy định backup và recovery

| Anti-pattern | Vì sao nguy hiểm | Giải pháp |
| --- | --- | --- |
| Backup bật là xong | Chưa biết restore được không | Integrity checks, restore drills |
| Dùng replica thay backup | Logic corruption/xóa nhầm được nhân bản | Backup/PITR/versioning phù hợp |
| Đặt một RPO/RTO cho mọi sự cố | Failure modes và scope khác nhau | Scenario- và tier-specific objectives |
| Hứa restore ở mọi thời điểm | Có thể thiếu logs hoặc ngoài PITR window | Công bố valid recovery range |
| Chỉ đo snapshot timestamp | Không chứng minh transaction/data age thực | Verify recovery point và actual data gap |
| Snapshot storage coi luôn application-consistent | Có thể thiếu checkpoint/logs | Engine-aware backup/verification |
| Mọi dữ liệu đều giữ mãi | Cost/privacy/governance rủi ro | Data-specific retention và expiry |
| TTL instance đồng nghĩa xóa mọi backup | Mất dữ liệu trái retention | Tách resource và backup lifecycles |
| Bật versioning rồi coi backup immutable | Version cũ vẫn bị thay/xóa theo quyền | Enforced lock/immutability khi cần |
| Giữ backup và key cùng quyền admin rộng | Attacker xóa/khóa cả hai | Separation of duties, protected boundary |
| Tự động copy production backup xuống dev | Rò dữ liệu nhạy cảm | Isolated recovery và restricted access |
| Restore shared instance đè mọi tenants | Quay lui tenant không liên quan | Isolated restore, selective extraction |
| Chỉ giao DBA vận hành, không có data owner | Không ai chọn recovery point đúng | Business/data sign-off |
| Restore thành công khi provider trả OK | App còn lỗi schema/binding | End-to-end verification |
| Bỏ qua queue sau DB restore | Side effect trùng hoặc lệch trạng thái | Reconciliation/idempotency |
| Hứa rollback chỉ cần đổi DNS | Writes mới có thể mất | Cutover/forward recovery plan |
| Không diễn tập khi engine upgrade | Backup cũ có thể không tương thích | Version-aware restore drills |
| Không đo backup copy lag | DR copy quá cũ | Monitored lag và escalation |
| Không biết restore key còn không | Bản sao không dùng được | Key lifecycle validation |
| Retry RESTORE không có idempotency | Tạo nhiều targets và tăng rủi ro | Durable operations và reconcile |
| Xóa recovery target sau lỗi mà chưa xem data hold | Mất bằng chứng/dữ liệu quan trọng | Retention/approval/cleanup policy |
| Xóa service instance rồi tuyên bố hết phí | Backup/old versions vẫn tính tiền | Residual inventory và FinOps |
| Mọi restore đều self-service một click | Thiếu approval đối với dữ liệu production | Standard/approval/assisted paths |
| Dùng một admin role cho app và backup | Tăng blast radius | Runtime/provisioner/restore identities riêng |
| Log credentials/backup payload | Lộ dữ liệu | Redaction, scoped access và audit |
| Chỉ có tài liệu nhưng không có support owner | Khi incident không ai xử lý | Escalation, runbook và ownership |
| Mục tiêu recovery lấy từ marketing provider | Không phản ánh app/identity/network | Đo actual application recovery |
| Không công bố điều chưa được hỗ trợ | Người dùng kỳ vọng DR sai | Scope, exclusions, support tier |
| Tự động xóa bản sao có legal hold | Vi phạm policy | Hard policy gates và review |

## 31. Bài tập thực hành: xây chính sách phục hồi cho một IDP

**Bối cảnh giả định:** Một công ty có 16 nhóm ứng dụng. IDP cung cấp PostgreSQL Dev Standard, PostgreSQL Production Standard, Cache Dev Ephemeral, Work Queue Standard, Event Stream và Private Object Storage. Có SSO, workload identity, secret manager, IaC, monitoring, backup controller và catalog. Nền tảng mới đưa đường **restore-to-new-instance** vào pilot dev/test.

Một tháng quan sát được:

- 150 nhu cầu restore/recovery verification sau khi loại duplicate retries.
- 105 nhu cầu nằm trong scope của IDP self-service hiện có.
- 84 trong 105 dùng IDP.
- 69 trong 84 đạt target được khôi phục, identity/binding và dữ liệu được kiểm chứng mà không cần operator thao tác thay.
- 15 chưa hoàn tất: 4 thiếu backup hợp lệ, 3 lỗi encryption key/permissions, 3 IAM/network binding, 3 provider timeout, 2 thất bại application validation.
- Có 12 database dev hết hạn TTL nhưng backup chưa được đối chiếu retention.
- Một PostgreSQL production cần PITR tới 09:58 sau khi một batch job sửa sai dữ liệu lúc 10:00; giữa 09:58 và 10:15 cũng có giao dịch hợp lệ.
- Một shared database instance chứa dữ liệu hai team, một team muốn restore về hôm qua.
- Một bucket có versioning và old versions chưa có lifecycle owner.
- Một queue đang có DLQ backlog, ứng dụng muốn replay sau DB restore.

### 31.1. Nhiệm vụ

1. Phân biệt HA, replication, snapshot, backup, PITR, retention, restore và DR bằng những ví dụ riêng.
2. Viết **backup policy** cho PostgreSQL Dev Standard: scope, method, retention, access, restore modes, alert và exclusions.
3. Định nghĩa RPO, RTO và hai ví dụ khi một mục tiêu đạt nhưng mục tiêu kia thất bại.
4. Giải thích vì sao 09:58 không mặc định là điểm có thể quay production về mà không làm mất giao dịch hợp lệ.
5. Thiết kế luồng restore-to-new-instance với trạng thái REQUESTED/VALIDATING/RESTORING/VERIFYING/READY_FOR_CUTOVER.
6. Xây ma trận trách nhiệm app owner, data owner, platform, DBA/SRE, security và provider.
7. Đề xuất cách xử lý khi thiếu encryption key hoặc backup integrity không đạt.
8. Thiết kế strategy cho shared DB để không ghi đè dữ liệu tenant khác.
9. Nêu cách phối hợp replay queue/DLQ và database restore, tránh side effects trùng.
10. Phân biệt backup retention với resource TTL khi 12 dev databases đã hết hạn.
11. Đề xuất lifecycle policy cho bucket versioning, legal hold và old versions.
12. Tính các tỷ lệ coverage, adoption, completion trong IDP starts, self-service completion trong scope và overall self-served demand.
13. Đặt năm metrics liên quan phục hồi và năm guardrails quan trọng.
14. Viết một diễn tập restore có người phê duyệt, data validation và cleanup.
15. Lập TCO sơ bộ gồm backup storage, copy, restore compute, key, audit, on-call và retained backups.
16. Nêu tiêu chí để đánh dấu offering được hỗ trợ ở production thay vì chỉ preview ở dev/test.

### 31.2. Gợi ý tính toán

\[
Coverage=\frac{105}{150}=70\%
\]

\[
Adoption_{\text{scope}}=\frac{84}{105}=80\%
\]

\[
Completion_{\text{IDP starts}}=\frac{69}{84}\approx82{,}1\%
\]

\[
SelfService_{\text{scope}}=\frac{69}{105}\approx65{,}7\%
\]

\[
SelfService_{\text{overall}}=\frac{69}{150}=46\%
\]

Không tuyên bố **82,1% mọi nhu cầu đã được khôi phục**. Con số này chỉ dành cho các hành trình IDP đã bắt đầu. Các nhu cầu assisted production cần được đánh giá thành nhóm riêng; người dùng không nên bị khuyến khích bypass approval để tăng tỷ lệ self-service.

### 31.3. Gợi ý lời giải

**Chính sách PostgreSQL dev:** Một cấu hình có thể định nghĩa backup theo lịch, giữ bản sao theo số ngày được phê duyệt, private/encrypted access và restore-to-new-instance. Nếu chưa có PITR hoặc production RPO/RTO, cần nêu giới hạn.

**Khôi phục production:** Restore tại 09:58 có thể bảo toàn dữ liệu trước batch lỗi nhưng làm mất giao dịch tốt sau mốc đó. Cần restore cô lập, đối soát record, quyết định selective repair hay reconciliation thay vì ghi đè DB đang phục vụ mà chưa có kế hoạch.

**Shared instance:** Không restore toàn snapshot đè lên cả team khác; restore riêng, trích tenant data và kiểm chứng quyền.

**Queue:** Retention/DLQ không tự bảo đảm replay chính xác mọi side effect; dùng idempotent consumer/outbox và đối soát.

**TTL:** Instance expired không cho phép xóa backup trái retention/legal hold. Backup phải có expiry, owner, key lifecycle và residual-cost visibility.

**Mục tiêu pilot:** Sửa lỗi backup availability/key/permission trước khi mở production. Diễn tập và đánh giá mức độ phục hồi thật quan trọng hơn việc chỉ nâng success rate trên API.

## 32. Checklist trước khi công bố backup/retention/restore policy

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đã biết loại dữ liệu và data owner? | Owner, classification, purpose |
| RPO/RTO có phạm vi scenario rõ? | Business impact và target được phê duyệt |
| Provider mechanism đã được đánh giá? | Snapshot/log/PITR, limitations, availability |
| Phân biệt backup với replica/HA? | Kiến trúc và failure-mode review |
| Có backup policy version? | ID, scope, schedule, retention, exclusions |
| Có biết latest/earliest valid recovery point? | Backup inventory và log retention |
| Backup có được kiểm tra integrity? | Evidence và lỗi được cảnh báo |
| Có restore drill thực tế? | Last successful drill và audit |
| Có application/business validation? | Schema, identity, data invariants, sign-off |
| Restore modes có ghi rõ? | New instance, in-place, object version, assisted |
| Có đường tự phục vụ phù hợp risk? | Eligibility, policy và status |
| Có approval cho production/data sensitive? | Decision rights và audit |
| Có idempotency và reconcile timeout? | Không tạo duplicate targets hoặc xóa nhầm |
| Restore status không dừng ở provider OK? | READY/verification và cutover tách biệt |
| Có backup copy/key ở boundary phù hợp? | Trust, encryption, key lifecycle |
| Có separation of duties? | Runtime, backup, restore, delete privileges |
| Có lock/hold khi cần? | Immutability scope, expiry, authority |
| TTL khác retention đã được mô tả? | Resource và data lifecycles riêng |
| Retention có min/max/trigger? | Chính sách hợp lệ và enforcement |
| Có xử lý legal hold? | Delete protection, review và audit |
| Backup sau delete có owner? | Final snapshots và retained cost |
| Có inventory residual data? | Backups, object versions, recovery targets |
| Dữ liệu restore được giữ trong boundary an toàn? | Isolated target, access và TTL |
| Có tính shared multi-tenant restore? | Không làm quay lui tenant khác |
| Queue/stream replay có runbook? | Retention, offsets, DLQ, idempotency |
| Cache recovery có phù hợp tính tái tạo? | Rebuild/warm-up và nguồn dữ liệu |
| Object versioning/lifecycle được kiểm tra? | Noncurrent versions, cost, legal hold |
| Cross-region DR có đủ dependencies? | Keys, DNS, IAM, capacity, residency |
| Có monitoring backup age/lag/failures? | Alert, owner, escalation |
| Có thực đo actual RPO/RTO? | Incident/drill timestamps và outcomes |
| Có tài liệu cho developer? | Catalog card, modes, limits, support |
| Có phiên bản và thay đổi retention được audit? | Change history, approval |
| Có cost model đủ vòng đời? | Storage, copy, restore, keys, labor |
| Đã thử deprovision? | Instance delete không làm mất backup trái policy |
| Có owner của DR exercises? | Schedule, evidence, remediation |
| Có kênh thông báo incident? | Support entrypoint và communication plan |
| Có giám sát policy drift? | Desired vs actual retention/permissions |
| Có chống lộ backup/secret trong logs? | Redaction và quyền xem |
| Pilot đã đạt guardrail? | Recovery test, negative auth, cleanup |
| Không hứa nhiều hơn bằng chứng? | Scope/exclusions và mục tiêu thực tế |

## 33. Ghi nhớ

- **Backup không phải bằng chứng khôi phục thành công.** Một năng lực phục hồi cần bản sao hợp lệ, keys, quyền, runbook, restore drill và dữ liệu ứng dụng được nghiệm thu.
- Phân biệt **backup, snapshot, PITR, replica, HA, durability, archive, retention và DR**; mỗi thứ bảo vệ một tập rủi ro khác nhau.
- **RPO** mô tả mức mất dữ liệu chấp nhận; **RTO** mô tả thời gian phục hồi mục tiêu. Chúng phải gắn với scenario, tier và phép đo actual, không tự suy từ provider SLA.
- Mỗi offering IDP cần có **data protection contract** gồm phương pháp backup, lịch, retention, region/keys, restore modes, hỗ trợ, giới hạn và chi phí.
- **Data owner quyết định về dữ liệu và điểm phục hồi**, trong khi platform/DBA/SRE thực hiện kỹ thuật theo quyền. Provider không tự nhận trách nhiệm về tính đúng đắn nghiệp vụ.
- Database có thể cần PITR/logical recovery; cache có thể rebuild thay vì backup; queue/stream cần hiểu retention/replay/duplicates; object storage cần versioning, lifecycle, permission và key policy.
- **TTL instance, backup retention, archive retention và legal hold là các trục khác nhau.** Không xóa bản sao hoặc giữ dữ liệu trái chính sách chỉ vì một resource đã retired.
- Backup chứa dữ liệu nhạy cảm và cần bảo vệ ngang dữ liệu gốc: **least privilege, encryption, separation of duties, isolated restores và audit**.
- **Shared resource** có thể backup chung nhưng khôi phục một tenant riêng khó. Không overwrite dữ liệu tenant khác khi một team yêu cầu restore.
- Restore là workflow có thể bất đồng bộ và thất bại từng bước. Dùng **operation ID, idempotency, reconciliation, approval, trạng thái rõ và kiểm tra ứng dụng**.
- **Cutover không mặc định rollback được**; phải hiểu dữ liệu mới, queue, object references, side effects và điểm chuyển an toàn.
- Theo dõi backup age, log lag, restore success, last drill, actual RPO/RTO, residual data/cost và policy violations; đừng chỉ đếm job SUCCESS.
- IDP tạo giá trị khi developer biết **dữ liệu nào được bảo vệ, tới mức nào, ai chịu trách nhiệm, phải làm gì khi sự cố và kết quả phục hồi được chứng minh ra sao**.

**Câu hỏi tự kiểm tra:** Một PostgreSQL production có snapshots hằng ngày, streaming replica ở cùng region và object versioning cho hóa đơn; team tuyên bố RPO 5 phút và RTO 30 phút nhưng chưa từng diễn tập restore/cutover. Bạn sẽ yêu cầu những bằng chứng, phân chia trách nhiệm, kiểm tra lưu giữ và thử nghiệm nào trước khi chấp nhận hai mục tiêu này?
