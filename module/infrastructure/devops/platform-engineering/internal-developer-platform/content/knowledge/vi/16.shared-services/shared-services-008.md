# Quản lý migration và chuyển giao dữ liệu có phê duyệt

Trong vòng đời của một Internal Developer Platform (IDP), dữ liệu và workload thường phải di chuyển giữa hệ thống, môi trường hoặc nhóm vận hành. Một database có thể chuyển từ máy chủ tự quản sang managed database; service có thể đổi cloud account, region hoặc cluster; một nhóm phát triển có thể bàn giao service và dữ liệu cho nhóm khác; dữ liệu thử nghiệm có thể được chuyển sang kho lưu trữ phục vụ phân tích. Những thao tác này tác động trực tiếp đến tính toàn vẹn dữ liệu, tính sẵn sàng, quyền truy cập, chi phí và trách nhiệm vận hành.

Migration là quá trình chuyển dữ liệu hoặc workload từ nguồn sang đích. Chuyển giao (handover) là quá trình chuyển quyền sở hữu, quyền vận hành, kiến thức và trách nhiệm để một nhóm hoặc hệ thống khác tiếp tục quản lý. Hai hoạt động thường đi cùng nhau nhưng không đồng nghĩa: dữ liệu có thể đã được sao chép mà ownership chưa chuyển; một service có thể được bàn giao mà dữ liệu vẫn ở nguyên hệ thống cũ.

Vì migration có thể gây mất dữ liệu, gián đoạn dịch vụ hoặc thay đổi phạm vi truy cập, IDP cần một workflow có phê duyệt. Workflow phải ghi rõ nguồn, đích, phạm vi dữ liệu, owner, phương án nhất quán, cửa sổ cutover, điều kiện rollback và người chịu trách nhiệm. Approval cần gắn với một kế hoạch cụ thể và có thể kiểm chứng; việc được phê duyệt không thay thế kiểm tra kỹ thuật trước, trong và sau migration.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, platform cung cấp quy trình self-service có kiểm soát để yêu cầu, lập kế hoạch, phê duyệt, thực thi và xác nhận migration. Platform chuẩn hóa workflow, identity, audit, policy và automation; data owner cùng service owner quyết định dữ liệu nào được chuyển, ai được truy cập và khi nào hệ thống đích đủ điều kiện nhận trách nhiệm.

## 1. Phân biệt migration và chuyển giao

Một yêu cầu có thể bao gồm một hoặc nhiều hoạt động:

- **Data migration:** chuyển bản ghi, file, object, schema hoặc event từ nguồn sang đích.
- **Workload migration:** chuyển ứng dụng hoặc runtime sang cluster, VM, container platform, account hay region khác.
- **Database migration:** chuyển engine, version, topology, storage hoặc managed service.
- **Environment migration:** chuyển cấu hình và resource giữa development, staging, production hoặc giữa tenant.
- **Ownership handover:** chuyển owner, quyền truy cập, on-call, runbook và trách nhiệm hỗ trợ.
- **Data handover:** bàn giao dataset cùng schema, lineage, classification, retention và quyền sử dụng.
- **Archive/retention transfer:** chuyển dữ liệu sang kho lưu trữ có chính sách truy cập và xóa khác.

Ví dụ, chuyển database từ VM sang managed PostgreSQL có thể bao gồm data migration, workload configuration change, secret rotation, DNS/endpoint change và ownership handover cho nhóm vận hành database.

| Hoạt động | Đối tượng được chuyển | Kết quả cần xác nhận |
|---|---|---|
| Data migration | Nội dung dữ liệu | Dữ liệu đích đầy đủ, nhất quán và có thể đọc |
| Workload migration | Process, image, config và dependency | Ứng dụng chạy đúng trên runtime mới |
| Ownership handover | Trách nhiệm và quyền hạn | Nhóm nhận bàn giao chấp nhận vận hành |
| Data handover | Dataset, metadata và quyền sử dụng | Owner, lineage, classification và access được xác định |
| Retirement | Hệ thống hoặc bản dữ liệu cũ | Nguồn cũ được ngừng an toàn theo retention policy |

Không nên coi “copy xong” là migration hoàn tất. Cần xác nhận cả dữ liệu, ứng dụng, quyền truy cập, monitoring, backup và ownership sau chuyển đổi.

## 2. Nguyên tắc thiết kế migration có phê duyệt

Một quy trình tốt cần giữ các nguyên tắc sau:

1. **Có owner và authority rõ ràng:** biết ai sở hữu dữ liệu nguồn, ai chấp nhận dữ liệu đích và ai có quyền phê duyệt.
2. **Có phạm vi xác định:** chỉ rõ dataset, table, bucket, tenant, partition, service và khoảng thời gian được chuyển.
3. **Có kế hoạch kỹ thuật:** chọn chiến lược copy, replication, CDC, cutover và validation phù hợp.
4. **Có tiêu chí thành công đo được:** định nghĩa completeness, consistency, latency, downtime và acceptance criteria.
5. **Có thể phục hồi:** checkpoint, retry, audit, rollback hoặc forward-recovery plan được chuẩn bị trước.
6. **Bảo vệ dữ liệu:** classification, encryption, access control, retention và data residency được áp dụng ở cả nguồn, đường truyền và đích.
7. **Tách biệt quyền hạn:** người yêu cầu không tự phê duyệt mọi thay đổi nhạy cảm nếu policy yêu cầu separation of duties.
8. **Có kiểm tra sau migration:** dữ liệu, ứng dụng, security và vận hành được xác minh trước khi đóng yêu cầu.
9. **Không xóa nguồn quá sớm:** chỉ retire source sau khi hết rollback window, được chấp thuận và đáp ứng retention.
10. **Lưu bằng chứng:** kế hoạch, approval, execution, validation và acceptance được liên kết bằng một migration ID.

## 3. Xác định nguồn, đích và phạm vi dữ liệu

Trước khi chọn công cụ, cần lập inventory nguồn và đích.

### 3.1. Thông tin nguồn

- Hệ thống, account, project, region hoặc cluster nguồn.
- Loại datastore, engine và version.
- Schema, table, collection, topic, bucket hoặc file path.
- Dung lượng, số bản ghi, tốc độ ghi và tăng trưởng.
- Quan hệ khóa chính/khóa ngoại và dependency.
- Data owner, service owner và technical contact.
- Data classification, retention và legal hold.
- Quyền truy cập hiện tại và audit requirement.
- Backup gần nhất, restore test và known data quality issue.
- Downtime hoặc maintenance window được phép.

### 3.2. Thông tin đích

- Hệ thống, account, project, region hoặc cluster đích.
- Datastore, engine/version, storage tier và capacity.
- Schema compatibility và extension cần thiết.
- Network path, private connectivity và DNS.
- Identity, role, secret và encryption key.
- Backup, replication, retention và recovery configuration.
- Monitoring, alert, quota và support owner.
- Data residency, policy và approval constraints.

### 3.3. Phạm vi dữ liệu

Migration request cần chỉ rõ dữ liệu nào được chuyển và dữ liệu nào bị loại trừ. Ví dụ, chỉ chuyển các tenant đang hoạt động, bỏ dữ liệu hết retention, giữ audit log trong archive riêng và không chuyển secret cũ.

Không dùng mô tả mơ hồ như “chuyển database orders”. Nên ghi schema/table cụ thể, tenant filter, thời điểm snapshot, dữ liệu phát sinh trong lúc migration và quy tắc xử lý bản ghi đã xóa.

### 3.4. Data contract và lineage

Mỗi dataset cần có mô tả về:
- Schema và version.
- Ý nghĩa field và đơn vị đo.
- Primary key hoặc natural key.
- Nullability và constraint.
- Encoding, timezone và collation.
- Data classification và allowed purpose.
- Producer, consumer và lineage.
- Retention và deletion policy.
- Quality rule và owner.

Data contract giúp nhóm nhận biết nội dung có thay đổi ngữ nghĩa hay không. Hai bảng có cùng tên và cùng số cột vẫn có thể không tương thích nếu timezone, đơn vị tiền tệ, meaning của status hoặc semantics của null khác nhau.

## 4. Đánh giá rủi ro và độ phức tạp

Không phải migration nào cũng cần cùng mức phê duyệt. Mức rủi ro phụ thuộc vào dữ liệu, workload và tác động khi sai.

Các yếu tố cần đánh giá:

- Data classification: public, internal, confidential hoặc regulated.
- Dung lượng và tốc độ thay đổi của dữ liệu.
- Downtime cho phép và traffic pattern.
- Yêu cầu consistency và transaction boundary.
- Khả năng rollback hoặc khôi phục dữ liệu.
- Mức độ tương thích giữa source và destination.
- Thay đổi region, account, tenant hoặc trust boundary.
- Ảnh hưởng đến consumer, API và downstream pipeline.
- Khả năng phát sinh chi phí hoặc license mới.
- Rủi ro duplicate, missing record hoặc stale read.
- Khả năng truy cập dữ liệu của nhóm nhận.
- Legal hold, retention và deletion obligation.

### 4.1. Phân loại rủi ro minh họa

| Mức | Ví dụ | Kiểm soát thường cần |
|---|---|---|
| Thấp | Dataset synthetic nhỏ trong môi trường dev | Owner xác nhận, automated validation |
| Trung bình | Chuyển service nội bộ hoặc database không chứa dữ liệu nhạy cảm | Source/destination owner, change window, rollback plan |
| Cao | Production database, customer data hoặc thay đổi account/region | Data owner, service owner, security/privacy review, tested recovery |
| Rất cao | Dữ liệu regulated, cross-border hoặc ảnh hưởng hệ thống trọng yếu | Approval theo governance chuyên biệt, legal/compliance nếu áp dụng, evidence và staged cutover |

Đây là mô hình tham khảo. Policy tổ chức phải định nghĩa ngưỡng và approver thực tế. Không tự gán một migration vào mức thấp chỉ vì dung lượng nhỏ; dữ liệu nhạy cảm có thể làm rủi ro cao dù chỉ có vài bản ghi.

## 5. Chọn chiến lược migration

Chiến lược phụ thuộc vào downtime, consistency, quy mô, khả năng replication và độ phức tạp của schema.

| Chiến lược | Cách làm | Phù hợp khi | Rủi ro/giới hạn |
|---|---|---|---|
| Offline/big-bang | Dừng ghi, export, import, validate rồi chuyển traffic | Dataset nhỏ hoặc downtime chấp nhận được | Downtime kéo dài theo thời gian copy |
| Snapshot + replication | Copy snapshot ban đầu, sau đó đồng bộ thay đổi | Dataset lớn, cần giảm downtime | Cần replication và theo dõi lag |
| CDC (Change Data Capture) | Phát và áp dụng thay đổi từ transaction log hoặc event stream | Database hỗ trợ CDC, cần đồng bộ liên tục | Schema change, ordering và duplicate cần xử lý |
| Logical replication | Replicate bảng hoặc publication theo engine | Chuyển database tương thích | Có giới hạn với DDL, sequence hoặc object đặc thù |
| Export/import theo batch | Chuyển từng partition hoặc file manifest | Dữ liệu phân vùng hoặc object lớn | Cần checkpoint và manifest rõ |
| Dual-run/parallel read | Chạy source và destination song song để so sánh | Cần kiểm chứng trước cutover | Tăng chi phí và phức tạp; tránh dual-write tùy tiện |
| Phased/strangler | Chuyển từng tenant, service hoặc dataset | Hệ thống lớn, có thể phân vùng | Cần routing và ownership theo từng phần |

### 5.1. Offline migration

Offline migration đơn giản về mặt consistency nếu có thể dừng ghi hoàn toàn trong suốt quá trình copy. Quy trình thường là:
1. Thông báo maintenance window.
2. Chặn write hoặc đưa service vào read-only.
3. Tạo snapshot/backup nhất quán.
4. Export và transfer dữ liệu.
5. Import vào destination.
6. Chạy validation.
7. Chuyển endpoint hoặc routing.
8. Mở write ở destination.
9. Theo dõi và giữ source theo rollback policy.

Cần ước lượng thời gian dừng dựa trên tốc độ copy, restore, index build và validation, không chỉ dung lượng file.

### 5.2. Snapshot kết hợp replication

Với dataset lớn, có thể tạo snapshot nhất quán ở thời điểm T0, nạp vào đích trong khi source tiếp tục nhận ghi, rồi áp dụng các thay đổi phát sinh sau T0 bằng replication hoặc CDC.

Cần biết snapshot tương ứng với log position, transaction ID hoặc offset nào. Nếu không có mốc liên kết, có thể bị mất hoặc áp dụng trùng thay đổi ở ranh giới giữa snapshot và stream.

### 5.3. CDC

CDC đọc transaction log hoặc change stream để chuyển insert, update và delete. Hệ thống cần:
- Lưu vị trí đọc (LSN, binlog position, offset hoặc token tương đương).
- Bảo đảm ordering trong phạm vi cần thiết.
- Xử lý duplicate delivery bằng idempotency hoặc deduplication.
- Theo dõi replication lag.
- Xử lý schema evolution.
- Bảo đảm delete và tombstone được chuyển.
- Có checkpoint và khả năng resume.
- Kiểm tra retention của log nguồn đủ lâu cho thời gian migration.

CDC không tự động đảm bảo destination tương đương source. Cần kiểm tra transaction boundary, DDL, sequence, trigger, generated column và semantics đặc thù của database.

### 5.4. Phased migration

Nếu dữ liệu được phân vùng theo tenant hoặc domain, có thể chuyển từng phần. Cần có routing map xác định tenant nào đọc/ghi ở source hoặc destination. Tránh tình trạng cùng một entity được ghi đồng thời ở hai nơi mà không có conflict resolution.

Phased migration giảm blast radius nhưng làm hệ thống tồn tại trong trạng thái lai lâu hơn. Monitoring, ownership và rollback phải theo dõi từng partition.

## 6. Đảm bảo tính nhất quán dữ liệu

Tính nhất quán là câu hỏi trung tâm của migration. Cần định nghĩa điều gì được coi là cùng một trạng thái giữa source và destination.

### 6.1. Snapshot consistency

Snapshot cần phản ánh một điểm nhất quán. Với database transaction, có thể dùng snapshot isolation, consistent backup hoặc cơ chế vendor cung cấp. Với nhiều datastore, cần xác định có cần một snapshot đồng thời hay chấp nhận các mốc thời gian khác nhau.

Nếu migration nhiều bảng có quan hệ, việc export từng bảng ở thời điểm khác nhau có thể tạo trạng thái không hợp lệ, ví dụ bản ghi order đã chuyển nhưng payment reference chưa được chuyển.

### 6.2. Transaction ordering và idempotency

Replication/CDC thường có thể gửi lại event sau retry. Consumer cần idempotent theo event ID hoặc khóa nghiệp vụ và checkpoint. Nếu event được áp dụng hai lần, kết quả phải được xử lý theo semantics đã định nghĩa.

Không giả định thứ tự toàn cục giữa các partition hoặc topic. Nếu một entity cần thứ tự, partition key hoặc ordering rule phải giữ được thứ tự đó.

### 6.3. Delete và tombstone

Một số pipeline chỉ chuyển insert/update nên destination vẫn giữ record đã bị xóa ở source. Cần định nghĩa delete propagation, soft-delete, tombstone và retention. Nếu destination có policy lưu trữ dài hơn, phải phân biệt dữ liệu còn tồn tại do retention hợp lệ với dữ liệu bị sót.

### 6.4. Dual-write

Dual-write là ghi cùng một thay đổi vào source và destination từ ứng dụng. Nếu một lần ghi thành công còn lần kia thất bại, hai hệ thống lệch nhau. Retry cũng có thể tạo duplicate hoặc thứ tự khác nhau.

Chỉ dùng dual-write khi có protocol giải quyết partial failure, idempotency, reconciliation và conflict resolution rõ ràng. Thường nên ưu tiên một write authority tại mỗi giai đoạn, còn CDC hoặc outbox chuyển thay đổi sang hệ thống còn lại.

### 6.5. Định nghĩa consistency target

Migration plan nên chỉ rõ:
- Strong consistency hay eventual consistency.
- Replication lag tối đa chấp nhận được.
- Có cho phép stale read trong giai đoạn chuyển đổi không.
- Thứ tự event cần giữ ở phạm vi nào.
- Xử lý transaction đang mở tại cutover.
- Conflict policy nếu source và destination cùng nhận write.
- Điều kiện dừng replication và chuyển write authority.

## 7. Tương thích schema và expand-contract

Schema migration có thể nguy hiểm hơn việc copy dữ liệu. Ứng dụng cũ và mới có thể cùng chạy trong giai đoạn rollout, nên schema cần tương thích qua các bước.

Mẫu expand-contract:

1. **Expand:** thêm field/table/index mới theo cách tương thích ngược.
2. **Deploy compatible application:** phiên bản ứng dụng mới có thể đọc/ghi theo schema mở rộng mà không phá phiên bản cũ.
3. **Backfill:** điền dữ liệu cho field mới theo batch có checkpoint.
4. **Switch reads:** chuyển đọc sang field hoặc cấu trúc mới sau khi validation.
5. **Stop old writes:** ngừng ghi field cũ sau khi mọi producer đã nâng cấp.
6. **Contract:** xóa field/index cũ ở một release sau, khi không còn consumer.

~~~mermaid
flowchart LR
    A[Current schema and app] --> B[Expand schema]
    B --> C[Deploy compatible app]
    C --> D[Backfill and validate]
    D --> E[Switch reads/writes]
    E --> F[Observe compatibility window]
    F --> G[Contract old schema]
~~~

Không gộp expand và contract vào cùng một deployment nếu ứng dụng cần rolling upgrade. Giữ schema tương thích trong toàn bộ thời gian có version cũ hoạt động.

### 7.1. Backfill an toàn

Backfill nên:
- Chạy theo batch có giới hạn.
- Có checkpoint/cursor bền vững.
- Có thể resume sau lỗi.
- Idempotent khi một batch được chạy lại.
- Không vượt capacity của database.
- Có rate limit và pause control.
- Theo dõi số bản ghi đã xử lý và lỗi.
- Có validation trước/sau mỗi partition.

Backfill không nên cạnh tranh quá mức với workload production. Cần thử trên dữ liệu đại diện và đặt budget cho I/O, CPU và replication lag.

## 8. Bảo vệ dữ liệu trong quá trình transfer

Dữ liệu cần được bảo vệ tại nguồn, trong đường truyền, trong vùng staging và tại đích.

### 8.1. Mã hóa và identity

- Dùng TLS hoặc kênh truyền được mã hóa tương đương.
- Mã hóa dữ liệu lưu tạm và dữ liệu tại destination.
- Dùng workload identity hoặc credential ngắn hạn.
- Cấp quyền read source và write destination theo phạm vi tối thiểu.
- Không nhúng password hoặc access key trong script, manifest hay log.
- Quản lý encryption key và key access riêng với dữ liệu.
- Ghi audit ai đọc, export, import và xác nhận dữ liệu.

### 8.2. Manifest và checksum

Với file/object transfer, tạo manifest chứa object key, size, checksum, version và metadata cần thiết. Destination kiểm tra checksum sau truyền để phát hiện thiếu hoặc hỏng file.

Checksum xác nhận tính toàn vẹn byte-level; nó không xác nhận ngữ nghĩa dữ liệu. Với database, cần thêm kiểm tra số lượng, constraint và business invariant.

### 8.3. Transfer lớn và khả năng resume

Dữ liệu lớn nên được chia thành chunk hoặc partition. Mỗi chunk cần ID, checksum, trạng thái, retry count và source range. Khi transfer bị gián đoạn, worker có thể tiếp tục từ chunk chưa hoàn tất.

Không xóa file staging cho đến khi import và validation hoàn tất. Staging cần TTL, encryption và access control; sau migration, dữ liệu tạm phải được dọn theo retention policy.

### 8.4. Data minimization

Chỉ chuyển dữ liệu cần thiết cho mục đích đã phê duyệt. Không sao chép production PII sang sandbox nếu không có căn cứ và kiểm soát phù hợp. Có thể mask, tokenize hoặc dùng synthetic data cho test.

## 9. Quy trình phê duyệt

Approval cần xem xét cả mục đích, dữ liệu, tác động và khả năng phục hồi. Một nút “Approve” chung chung không đủ để tạo bằng chứng.

### 9.1. Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Requester | Tạo yêu cầu, mô tả mục đích, scope và thời gian |
| Source owner | Xác nhận quyền trích xuất, trạng thái và điều kiện của nguồn |
| Destination owner | Chấp nhận dữ liệu, capacity, schema và vận hành tại đích |
| Data owner/steward | Xác nhận mục đích sử dụng, classification, retention và quality |
| Service owner | Đánh giá ảnh hưởng ứng dụng, consumer và cutover |
| Security/privacy reviewer | Đánh giá quyền truy cập, encryption, data exposure và policy |
| Platform operator | Kiểm tra workflow, automation, quota, dependency và recovery |
| Change approver | Phê duyệt change window và rủi ro theo policy |
| Receiving team | Chấp nhận runbook, SLO, on-call và trách nhiệm sau handover |

Không phải migration nào cũng cần tất cả vai trò. Policy xác định approver theo data class, environment, region, impact và loại thao tác.

### 9.2. Nội dung cần phê duyệt

Approval record nên gắn với:
- Migration ID và request revision.
- Source/destination identity.
- Dataset/resource scope.
- Data classification và purpose.
- Strategy và consistency target.
- Planned start/end, maintenance window.
- Expected downtime và user impact.
- Validation criteria.
- Rollback/forward-recovery plan.
- Access roles và credential scope.
- Retention và source retirement decision.
- Owner, approver, timestamp và approval expiry.

Nếu kế hoạch thay đổi đáng kể sau approval, ví dụ chuyển sang region khác, thêm dataset hoặc tăng downtime, cần re-approval theo policy. Approval cũ không nên được dùng cho một scope mới.

### 9.3. Separation of duties

Với production hoặc dữ liệu nhạy cảm, requester không nên tự phê duyệt hành động của chính mình nếu policy yêu cầu độc lập. Người thực thi có thể khác người phê duyệt; automation identity chỉ được thực hiện đúng operation đã được duyệt.

Approval cần có thời hạn. Nếu cửa sổ migration đã qua hoặc source/destination revision thay đổi, approval có thể hết hiệu lực và yêu cầu review lại.

## 10. Workflow migration trong IDP

IDP nên cung cấp một request object có lifecycle rõ ràng, thay vì một script không có trạng thái.

Trạng thái tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Requester đang soạn kế hoạch |
| Submitted | Đã gửi để đánh giá |
| Assessing | Đang inventory và phân tích rủi ro |
| AwaitingApproval | Đang chờ các approver cần thiết |
| Approved | Kế hoạch và revision đã được phê duyệt |
| Scheduled | Đã đặt change window |
| Preparing | Kiểm tra capacity, access, backup và precondition |
| Copying | Đang copy snapshot/bulk data |
| Replicating | Đang đồng bộ thay đổi liên tục |
| Validating | Đang kiểm tra dữ liệu và ứng dụng |
| ReadyForCutover | Đã đạt tiêu chí trước cutover |
| CuttingOver | Đang chuyển write authority/traffic |
| Monitoring | Đang theo dõi sau chuyển đổi |
| Completed | Đã xác nhận thành công và handover |
| RollingBack | Đang thực hiện rollback |
| Failed | Dừng do lỗi cần xử lý |
| Cancelled | Request được hủy trước hoặc theo quy trình an toàn |
| NeedsReview | Kết quả không xác định hoặc plan cần phê duyệt lại |

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted
    Submitted --> Assessing
    Assessing --> AwaitingApproval
    AwaitingApproval --> Approved
    AwaitingApproval --> Draft: changes requested
    Approved --> Scheduled
    Scheduled --> Preparing
    Preparing --> Copying
    Copying --> Replicating
    Copying --> Validating
    Replicating --> Validating
    Validating --> ReadyForCutover
    ReadyForCutover --> CuttingOver
    CuttingOver --> Monitoring
    Monitoring --> Completed
    Preparing --> Failed
    Copying --> Failed
    Replicating --> Failed
    Validating --> NeedsReview
    CuttingOver --> RollingBack
    RollingBack --> Failed
    RollingBack --> Monitoring
    NeedsReview --> Assessing
    Completed --> [*]
    Cancelled --> [*]
~~~

State machine cần xác định transition hợp lệ và actor được phép thực hiện. Không cho worker tự chuyển Approved khi chưa có approval record hợp lệ; không cho requester tự đặt Completed.

### 10.1. Approval gate nằm trước side effect

Các bước thu thập inventory và tạo plan có thể chạy trước approval nếu chỉ đọc. Các thao tác tạo destination, copy dữ liệu nhạy cảm, thay đổi routing hoặc xóa source phải được gate theo policy.

Worker khi bắt đầu cần xác minh:
- Approval còn hiệu lực.
- Request revision khớp revision đã duyệt.
- Source/destination không thay đổi ngoài dự kiến.
- Change window đang mở.
- Identity và permission đúng scope.
- Precondition và backup đã đạt.

### 10.2. Checkpoint và idempotency

Mỗi step cần lưu trạng thái, input/output reference, attempt, operation ID và checkpoint. Nếu worker restart, workflow đọc trạng thái bền vững để tiếp tục. Một thao tác copy hoặc import có thể được retry, vì vậy cần batch ID, manifest và idempotency.

Không dùng message queue làm nguồn trạng thái duy nhất. Migration registry hoặc workflow store phải giữ trạng thái có thẩm quyền; queue chỉ đánh thức worker.

## 11. Thực thi migration theo các giai đoạn

Một migration production thường có các giai đoạn sau.

### 11.1. Prepare

- Xác nhận approval và revision.
- Kiểm tra source/destination health.
- Kiểm tra capacity, quota và network throughput.
- Tạo destination resource và cấu hình baseline.
- Cấu hình identity, encryption và access.
- Xác minh backup/restore source.
- Chụp baseline metrics và dữ liệu.
- Gửi thông báo đến stakeholder.

### 11.2. Initial copy

- Tạo snapshot hoặc export tại mốc đã ghi nhận.
- Ghi snapshot ID, timestamp và log position.
- Transfer qua kênh mã hóa.
- Import theo batch/partition.
- Lưu checkpoint và checksum.
- Theo dõi tốc độ copy, lỗi và capacity.

### 11.3. Incremental sync

Nếu source vẫn nhận ghi, tiếp tục đồng bộ thay đổi bằng CDC/replication. Theo dõi lag, event ordering, duplicate và failed record. Không cho cutover khi lag vượt ngưỡng đã duyệt.

### 11.4. Pre-cutover validation

- So sánh record count theo partition.
- Kiểm tra checksum hoặc aggregate.
- Kiểm tra foreign key và business invariant.
- Kiểm tra query/API trên destination.
- Kiểm tra index, sequence và permissions.
- Kiểm tra replication lag và error backlog.
- Diễn tập cutover/rollback nếu yêu cầu.

### 11.5. Cutover

Một quy trình cutover thường gồm:
1. Thông báo bắt đầu maintenance window.
2. Chặn hoặc tạm dừng write ở source.
3. Chờ transaction đang mở hoàn tất hoặc xử lý theo policy.
4. Ghi final log position/offset.
5. Chờ destination áp dụng hết thay đổi đến mốc cuối.
6. Chạy final validation.
7. Chuyển write authority sang destination.
8. Cập nhật connection string, endpoint, routing hoặc service discovery.
9. Mở traffic theo kế hoạch.
10. Theo dõi error, latency, data consistency và business metric.

### 11.6. Post-cutover monitoring

Trong rollback window, theo dõi:
- Request success/error và latency.
- Connection pool, saturation và throttling.
- Replication status nếu còn giữ chiều ngược.
- Data quality và business reconciliation.
- Consumer lag và failed event.
- Cost, quota và provider health.
- Security event và access audit.

Chỉ kết thúc migration khi acceptance criteria đạt và receiving owner chấp nhận.

## 12. Validation: chứng minh dữ liệu đã chuyển đúng

Không có một phép kiểm tra duy nhất chứng minh mọi migration đều đúng. Nên kết hợp nhiều lớp.

### 12.1. Kiểm tra số lượng

So sánh record count theo table, partition, tenant hoặc time window. Với dữ liệu có filter, count cần dùng cùng predicate ở source và destination.

### 12.2. Checksum và hash

Có thể tính checksum theo partition hoặc theo nhóm khóa. Cần chuẩn hóa serialization, encoding, null, timezone và field order trước khi hash. Checksum toàn bộ dataset có thể tốn CPU/I/O; có thể dùng Merkle tree hoặc partition checksum cho dataset lớn.

### 12.3. Referential integrity

Kiểm tra foreign key, parent-child relationship, orphan record và uniqueness. Nếu constraint bị disable trong quá trình bulk load, phải chạy kiểm tra trước khi mở traffic.

### 12.4. Business invariant

Ví dụ:
- Tổng số tiền theo currency và ngày không đổi ngoài sai số được định nghĩa.
- Mỗi order có trạng thái hợp lệ và liên kết payment phù hợp.
- Số account active theo tenant khớp với nguồn.
- Dataset event không bị thiếu sequence trong phạm vi cần đảm bảo.
- Các aggregate quan trọng giữ đúng semantics.

### 12.5. Application-level validation

Chạy truy vấn hoặc API đại diện trên destination bằng identity của ứng dụng. Kiểm tra query plan, index, permission, transaction behavior và latency. Dữ liệu có thể khớp về số lượng nhưng ứng dụng vẫn lỗi do collation, timezone, type conversion hoặc permission.

### 12.6. Acceptance record

Validation result cần lưu:
- Rule/version đã chạy.
- Source và destination snapshot/version.
- Count, checksum và aggregate.
- Sai lệch được chấp nhận và lý do.
- Người review và timestamp.
- Kết luận pass/fail.
- Link đến log/report.

Không chỉnh số liệu validation bằng tay để làm migration đạt. Nếu phát hiện sai lệch, mở finding, xác định nguyên nhân và chạy lại quy trình đã phê duyệt.

## 13. Cutover và chuyển write authority

Cutover là thời điểm hệ thống chuyển sang dùng destination. Đây thường là bước có rủi ro cao nhất vì client, connection pool và background worker có thể vẫn ghi vào source.

Cần xác định một write authority tại mỗi thời điểm. Nếu source và destination cùng nhận write, phải có cơ chế conflict resolution được thiết kế rõ. Trong nhiều migration database, cách an toàn là dừng write source, chờ replication catch up, rồi mới mở write destination.

Các phương án routing:
- Cập nhật connection string hoặc secret reference.
- Thay DNS record/endpoint.
- Chuyển load balancer hoặc service discovery mapping.
- Dùng proxy/router có thể đổi backend.
- Chuyển tenant/partition routing từng phần.

DNS TTL không đảm bảo mọi client đổi ngay; cache, connection pool và long-lived connection có thể giữ endpoint cũ. Cần có quy trình drain connection, restart hoặc refresh client config phù hợp.

### 13.1. Tránh split-brain

Split-brain xảy ra khi hai hệ thống cùng được coi là primary hoặc write authority. Có thể dùng maintenance lock, fencing token, leader/primary role, database read-only mode hoặc control-plane gate để ngăn writer cũ tiếp tục ghi.

Một migration plan cần chỉ rõ:
- Ai có quyền chuyển primary.
- Bằng chứng source đã ngừng nhận write.
- Cách xác nhận destination đã bắt kịp.
- Cách ngăn worker cũ ghi sau cutover.
- Điều kiện cho phép rollback hoặc failback.

## 14. Rollback và forward recovery

Rollback không phải lúc nào cũng là “đổi DNS về nguồn cũ”. Sau khi destination đã nhận write mới, source có thể bị stale. Chuyển traffic ngược mà không đồng bộ dữ liệu phát sinh sẽ làm mất giao dịch.

### 14.1. Xác định rollback window

Trước cutover, định nghĩa:
- Khoảng thời gian có thể quay lại source.
- Những thao tác nào được phép trên destination trong window.
- Có replication ngược hoặc journal để bảo toàn write mới không.
- Điều kiện rollback và người quyết định.
- Điểm không thể quay lại (point of no return).
- Cách xử lý request đang chạy và transaction mở.

### 14.2. Rollback trước khi destination nhận write

Nếu chưa mở write ở destination, rollback thường đơn giản hơn: giữ source làm authority, khôi phục routing và dừng migration. Vẫn cần kiểm tra client đã quay về endpoint cũ và dữ liệu nguồn không bị thay đổi ngoài dự kiến.

### 14.3. Sau khi destination đã nhận write

Có ba lựa chọn thường gặp:
- **Reverse replication:** chuyển thay đổi từ destination về source nếu engine và topology hỗ trợ.
- **Forward recovery:** sửa lỗi trên destination, giữ destination làm authority và tiếp tục vận hành.
- **Restore/rebuild:** khôi phục một bên từ backup hoặc dựng lại destination theo quy trình có kiểm soát.

Không được giả định reverse replication dễ dàng hoặc an toàn; sequence, schema và conflict có thể khác nhau. Nếu không có phương án reverse sync đã kiểm thử, forward recovery có thể an toàn hơn việc quay lại source.

### 14.4. Rollback decision

| Điều kiện | Hành động cân nhắc |
|---|---|
| Destination chưa nhận write và validation lỗi | Quay về source, dừng cutover |
| Destination đã nhận write, lỗi ứng dụng nhỏ | Forward fix nếu data integrity còn đảm bảo |
| Destination đã nhận write, lỗi nghiêm trọng và reverse sync đã thử | Thực hiện failback theo runbook |
| Data consistency không xác định | Đóng băng write, bảo toàn log và chuyển NeedsReview |
| Source đã retire hoặc không còn đủ dữ liệu | Không rollback mù; dùng recovery plan đã phê duyệt |

## 15. Chuyển giao ownership và vận hành

Khi migration chuyển dữ liệu hoặc service sang nhóm khác, cần một handover rõ ràng. Nhóm nhận phải biết họ đang nhận dữ liệu gì, có quyền gì, cam kết gì và xử lý sự cố như thế nào.

Handover package nên có:
- Service/dataset description và business purpose.
- Data contract, schema và lineage.
- Source/destination identity và migration history.
- Data classification, retention và deletion rules.
- Owner, steward, consumer và support contact.
- Access matrix, workload identity và break-glass process.
- Backup/restore procedure và kết quả restore test.
- SLO, alert, dashboard và on-call.
- Runbook, known issue và dependency.
- Cost center, quota và budget owner.
- Open incident, exception và technical debt.
- Acceptance record và ngày ownership có hiệu lực.

### 15.1. Receiving team acceptance

Nhóm nhận nên xác nhận:
- Có thể truy cập bằng identity đã cấp.
- Có thể vận hành và quan sát service/dataset.
- Hiểu backup, restore và recovery.
- Biết cách xử lý incident và escalation.
- Có đủ capacity, quota và budget.
- Đã nhận runbook, documentation và dependency map.
- Chấp nhận trách nhiệm theo thời điểm hiệu lực.

Không chuyển ownership chỉ bằng cách đổi một tag owner. Access, on-call, escalation, billing và data governance cần chuyển đồng bộ.

### 15.2. Source owner không tự mất trách nhiệm ngay khi copy xong

Trong giai đoạn chuyển tiếp, source owner có thể vẫn phải duy trì backup, access và support cho đến khi destination được xác nhận. Handover record cần nêu rõ ngày kết thúc trách nhiệm nguồn và điều kiện retire.

## 16. Bảo mật, privacy và quản trị dữ liệu

Migration có thể mở rộng phạm vi người hoặc hệ thống có khả năng đọc dữ liệu. Cần đánh giá quyền truy cập trước khi transfer.

- Áp dụng least privilege cho source reader và destination writer.
- Dùng credential ngắn hạn và workload identity.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Không đưa dữ liệu nhạy cảm vào log, report hoặc ticket.
- Mask/tokenize dữ liệu nếu mục đích không cần bản gốc.
- Xác minh data residency và region boundary.
- Giữ audit trail cho export, transfer, import, query và delete.
- Xác định retention của bản sao, snapshot và staging file.
- Bảo vệ encryption key và tách quyền key admin khỏi data operator.
- Có quy trình legal hold và data subject deletion nếu áp dụng.
- Xóa credential tạm sau migration.
- Xác nhận nguồn cũ được giữ hoặc xóa theo policy, không tự ý.

Nếu dữ liệu được chuyển sang môi trường có mức bảo vệ thấp hơn, cần đánh giá lại quyền sử dụng. Việc cùng một tổ chức sở hữu cả hai hệ thống không tự động cho phép mọi nhóm truy cập dataset.

## 17. Quan sát migration và tiêu chí dừng

Migration cần dashboard riêng để người vận hành biết tiến độ, backlog và rủi ro.

| Chỉ số | Ý nghĩa |
|---|---|
| Data volume copied | Dung lượng đã copy so với tổng |
| Records/objects migrated | Số record/object đã chuyển |
| Copy throughput | Tốc độ transfer hoặc apply |
| Replication lag | Độ trễ giữa source và destination |
| Failed batch/event count | Batch hoặc event lỗi |
| Retry count | Số lần thử lại |
| Validation mismatch | Số sai lệch qua các rule |
| Cutover duration | Thời gian từ bắt đầu đến hoàn tất cutover |
| Downtime | Thời gian service không đáp ứng |
| Error rate/latency | Tác động lên ứng dụng |
| Source/destination capacity | CPU, memory, I/O, connection và quota |
| Cost variance | Chênh lệch chi phí dự kiến và thực tế |
| Approval age | Thời gian approval còn hiệu lực |
| Handover acceptance | Trạng thái chấp nhận của nhóm nhận |

### 17.1. Điều kiện pause/abort

Migration plan nên định nghĩa ngưỡng dừng trước khi chạy, ví dụ:
- Replication lag vượt ngưỡng trong thời gian xác định.
- Validation mismatch lớn hơn tolerance.
- Error rate hoặc latency vượt SLO.
- Source/destination hết capacity.
- Credential hoặc encryption path không còn hợp lệ.
- Approval hết hạn hoặc scope thay đổi.
- Có incident hoặc security finding mới.
- Không thể chứng minh write authority duy nhất.

Pause phải bảo toàn checkpoint và trạng thái. Abort cần chỉ rõ source/destination đang ở đâu, dữ liệu nào đã chuyển và có cần cleanup hay không.

## 18. Ví dụ: chuyển database đơn hàng sang managed database

Một service orders-api đang dùng PostgreSQL trên VM. Platform team muốn chuyển database sang managed PostgreSQL để chuẩn hóa backup, patching và failover. Database chứa dữ liệu đơn hàng nội bộ và có yêu cầu downtime ngắn.

### 18.1. Assessment và approval

Requester tạo migration request với:
- Source VM/database ID và engine version.
- Destination managed instance profile.
- Schema/table scope và dung lượng.
- Data classification và owner.
- Downtime mục tiêu.
- CDC/replication strategy.
- Validation rule.
- Cutover window và rollback plan.

Source owner, data owner, service owner và destination owner xác nhận scope. Security reviewer kiểm tra network, identity, encryption và key management. Change approver phê duyệt cửa sổ cutover. Approval gắn với request revision cụ thể.

### 18.2. Copy và replication

1. Tạo managed database theo profile đã duyệt.
2. Cấu hình subnet/private access, encryption, backup và monitoring.
3. Kiểm tra version, extension và parameter compatibility.
4. Tạo consistent snapshot và lưu log position.
5. Nạp snapshot vào managed database.
6. Khởi chạy logical replication/CDC từ source.
7. Theo dõi lag, failed event và resource saturation.
8. Chạy validation theo table, tenant và aggregate.

### 18.3. Cutover

1. Bắt đầu maintenance window và thông báo client.
2. Chặn write vào source.
3. Chờ transaction đang mở hoàn tất.
4. Ghi final log position và chờ destination apply đến vị trí đó.
5. Chạy final record count, checksum và business invariant.
6. Cập nhật secret/connection endpoint qua IDP.
7. Mở write trên destination và khởi động lại hoặc refresh connection pool.
8. Theo dõi request success, latency, database error và business metrics.

### 18.4. Rollback và handover

Giữ source read-only trong rollback window theo kế hoạch. Nếu destination chưa nhận write và validation lỗi, có thể quay lại source. Nếu destination đã nhận write, chỉ failback khi reverse replication hoặc recovery plan đã được kiểm thử; nếu không, ưu tiên forward recovery.

Sau khi đạt acceptance criteria, destination owner nhận backup/restore, alert, runbook và on-call. Service catalog cập nhật database relationship và endpoint. Source chỉ được retire sau khi rollback window kết thúc, data owner xác nhận và retention policy cho phép.

~~~mermaid
sequenceDiagram
    participant Dev as Requester
    participant IDP as Migration workflow
    participant Approver as Owners and reviewers
    participant Src as Source database
    participant Dst as Destination database
    participant App as orders-api

    Dev->>IDP: Submit migration plan
    IDP->>Approver: Request scoped approvals
    Approver-->>IDP: Approve request revision
    IDP->>Dst: Provision and configure destination
    IDP->>Src: Create consistent snapshot
    Src-->>IDP: Snapshot and log position
    IDP->>Dst: Bulk load snapshot
    IDP->>Src: Start CDC/replication
    Src-->>Dst: Stream changes
    IDP->>Dst: Validate data and constraints
    IDP->>Src: Freeze writes at cutover
    IDP->>Dst: Apply final changes and validate
    IDP->>App: Switch endpoint and credentials
    App->>Dst: Read/write on destination
    IDP->>Approver: Present post-cutover evidence
    Approver-->>IDP: Accept handover
~~~

## 19. Những sai lầm thường gặp

### 19.1. Copy dữ liệu mà không xác định write authority

Nếu hai nơi cùng nhận write, dữ liệu có thể phân kỳ. Cần quy định một authority tại từng giai đoạn hoặc thiết kế conflict resolution đầy đủ.

### 19.2. Coi record count là đủ

Số lượng bằng nhau không chứng minh nội dung đúng. Cần checksum, referential integrity, aggregate và application-level validation.

### 19.3. Không chuyển delete event

Destination có thể giữ dữ liệu đã bị xóa ở source. Phải định nghĩa delete propagation, tombstone và retention.

### 19.4. Chạy CDC mà không theo dõi log retention

Nếu source transaction log bị truncate trước khi CDC bắt kịp, có thể phải tạo lại snapshot. Cần tính tốc độ phát sinh log, replication lag và thời gian outage tối đa.

### 19.5. Thay schema và chuyển dữ liệu cùng lúc không có compatibility window

Application version cũ có thể không đọc được schema mới. Dùng expand-contract và kiểm thử backward/forward compatibility.

### 19.6. Phê duyệt một kế hoạch rồi thực hiện scope khác

Approval phải gắn với request revision, dataset, source/destination và change window. Thay đổi đáng kể cần review lại.

### 19.7. Xóa nguồn ngay sau cutover

Destination có thể chưa được xác minh đầy đủ hoặc cần rollback. Giữ source theo retention và rollback policy đã phê duyệt.

### 19.8. Chuyển ownership chỉ bằng cách đổi tag

Nhóm nhận cần quyền, runbook, monitoring, budget, backup/restore và on-call. Handover phải có acceptance record.

### 19.9. Đưa dữ liệu production sang sandbox không kiểm soát

Cần data minimization, masking, purpose limitation và approval phù hợp. Dữ liệu thử nghiệm không mặc nhiên được phép chứa bản sao customer data.

### 19.10. Không kiểm thử restore và rollback

Một backup chưa được restore test không chứng minh có thể phục hồi. Một rollback plan chưa diễn tập không chứng minh có thể quay lại an toàn.

## 20. Lộ trình triển khai năng lực migration trong IDP

1. **Chuẩn hóa request schema:** migration ID, source, destination, data scope, owner, classification và purpose.
2. **Thiết lập policy/approval:** xác định approver theo data class, environment, region và impact.
3. **Tạo inventory và dependency map:** liên kết dataset, service, consumer, identity và catalog.
4. **Xây strategy catalog:** offline, snapshot, CDC, batch, phased và supported engine path.
5. **Chuẩn hóa validation:** count, checksum, constraints, business invariant và application tests.
6. **Xây workflow engine:** state machine, approval gate, checkpoint, retry, pause và cancellation.
7. **Tích hợp secrets và audit:** workload identity, encryption, key management và event history.
8. **Tạo cutover/rollback runbook:** write freeze, final sync, routing, rollback window và point of no return.
9. **Xây handover acceptance:** runbook, SLO, on-call, cost owner, backup/restore và catalog update.
10. **Pilot trên dataset ít rủi ro:** đo throughput, downtime, validation và operator effort.
11. **Mở rộng theo profile:** hỗ trợ thêm database engine, storage và transfer pattern khi có owner.
12. **Diễn tập định kỳ:** kiểm tra failover, rollback, worker restart và recovery của migration workflow.

Bắt đầu bằng những migration có scope rõ, dữ liệu không nhạy cảm và destination đã được platform hỗ trợ. Sau khi workflow, audit và validation ổn định, mới mở rộng sang production và dữ liệu có mức phân loại cao hơn.

## 21. Checklist trước khi thực hiện migration

- [ ] Source, destination và resource identity được xác định chính xác.
- [ ] Dataset/table/object/tenant scope và exclusion được ghi rõ.
- [ ] Source owner, destination owner, data owner và service owner đã xác nhận.
- [ ] Data classification, purpose, residency và retention đã được đánh giá.
- [ ] Schema, version, encoding, timezone và data contract tương thích.
- [ ] Chiến lược snapshot/CDC/batch/phased phù hợp với downtime và consistency target.
- [ ] Write authority và conflict policy được xác định.
- [ ] Destination capacity, quota, network và permission đã được kiểm tra.
- [ ] Backup/restore source và destination đã được xác minh.
- [ ] Encryption, identity, key và staging storage được cấu hình.
- [ ] Validation criteria và acceptance threshold có thể đo được.
- [ ] Approval gắn với đúng request revision và còn hiệu lực.
- [ ] Change window, notification và stakeholder contact đã sẵn sàng.
- [ ] Cutover, rollback/forward recovery và point of no return được ghi rõ.
- [ ] Monitoring, pause threshold và incident escalation đã sẵn sàng.
- [ ] Receiving team đã có runbook, SLO, budget và on-call plan.
- [ ] Source retirement chỉ diễn ra sau approval và retention/rollback window.

## 22. Nguyên tắc thực hành

- Phân biệt data migration, workload migration, ownership handover và data handover.
- Xác định source, destination, data scope, owner và authority trước khi chọn công cụ.
- Chọn offline, snapshot, CDC hoặc phased migration theo dung lượng, consistency và downtime.
- Định nghĩa snapshot boundary, ordering, duplicate, delete propagation và write authority.
- Dùng expand-contract cho schema cần tương thích với nhiều phiên bản ứng dụng.
- Bảo vệ dữ liệu bằng least privilege, workload identity, encryption, checksum và retention.
- Gắn approval với request revision, scope, strategy, cutover window và rollback plan.
- Gate mọi side effect nhạy cảm sau approval; kiểm tra approval còn hiệu lực khi worker bắt đầu.
- Lưu checkpoint và idempotency cho copy, backfill, CDC và cutover.
- Validate bằng count, checksum, referential integrity, business invariant và application test.
- Không xóa source cho đến khi rollback window kết thúc và data owner chấp thuận.
- Chuyển ownership cùng runbook, access, SLO, backup/restore, on-call và cost responsibility.
- Theo dõi replication lag, validation mismatch, downtime, error rate và handover acceptance.
- Diễn tập rollback, recovery và migration workflow trước khi dùng cho dữ liệu quan trọng.

Quản lý migration và chuyển giao dữ liệu có phê duyệt giúp IDP biến một thay đổi hạ tầng rủi ro thành quy trình có thể theo dõi và kiểm chứng. Request xác định rõ nguồn, đích và mục đích; data owner cùng các bên liên quan phê duyệt phạm vi và rủi ro; workflow thực thi theo checkpoint; validation chứng minh dữ liệu và ứng dụng hoạt động đúng; receiving team chấp nhận trách nhiệm trước khi nguồn cũ được retire. Khi approval, consistency, security và handover được thiết kế cùng nhau, tổ chức có thể thay đổi nền tảng mà vẫn bảo vệ dữ liệu và duy trì tính liên tục của dịch vụ.

