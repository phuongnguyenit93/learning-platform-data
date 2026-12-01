# Ưu tiên hành động bảo vệ dữ liệu khi nghi ngờ mất tính toàn vẹn

Một API trả về HTTP 200 không chứng minh dữ liệu đã được ghi đúng. Một request timeout cũng không chứng minh giao dịch chưa commit. Khi phát hiện số dư không khớp, đơn hàng trùng, bản ghi biến mất, quyền truy cập bị thay đổi hoặc queue phát lại một event nhiều lần, đội ứng cứu phải xem đây là nguy cơ **data integrity** và hành động để ngăn thiệt hại tiếp diễn trước khi tìm cách khôi phục dịch vụ.

**Ưu tiên hành động bảo vệ dữ liệu khi nghi ngờ mất tính toàn vẹn** là kỹ năng nhận diện dấu hiệu dữ liệu có thể sai, xác định phạm vi và mức độ rủi ro, chọn biện pháp containment an toàn, bảo toàn bằng chứng và đưa đúng chuyên gia vào Incident Command. Mục tiêu ban đầu là bảo vệ trạng thái dữ liệu có thể còn đúng, ngăn ghi sai/ghi trùng/ghi đè thêm, giữ khả năng điều tra và phục hồi, đồng thời tránh một thao tác vội vàng làm hỏng dữ liệu hoặc bằng chứng.

Không phải mọi bất thường đều là corruption; có thể là độ trễ đồng bộ, cache stale, projection chưa cập nhật hoặc báo cáo sai mẫu số. Nhưng khi có dấu hiệu đáng tin về mất, sửa sai, trùng lặp, sai thứ tự, unauthorized mutation hoặc trạng thái giao dịch không xác định, cần chuyển cấp theo policy và áp dụng các biện pháp bảo vệ có thẩm quyền. **Không chờ root cause hoặc đếm đủ bản ghi bị ảnh hưởng mới bắt đầu containment.**

Bài học thuộc chương **Tiếp nhận và đánh giá** của module `DEVOPS_INCIDENT_MANAGEMENT`. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung này tập trung vào quyết định ưu tiên bảo vệ dữ liệu ở giai đoạn intake/triage; nó không thay thế quy trình chuyên biệt của Security, Privacy, Database, Payment, Legal hoặc Data Governance.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các dấu hiệu nghi ngờ mất tính toàn vẹn: mất, sai, trùng, stale, sai thứ tự, unauthorized mutation và trạng thái không xác định.
2. Phân biệt data integrity issue với availability, latency, replication lag và cache inconsistency.
3. Đánh giá impact theo data class, business object, tenant, operation, thời gian và khả năng lan rộng.
4. Ưu tiên containment để ngăn ghi sai tiếp diễn, retry/replay gây trùng hoặc tác vụ tự động ghi đè trạng thái.
5. Phối hợp đúng authority trước khi pause writer, quarantine, disable feature, isolate credential hoặc failover.
6. Bảo toàn logs, audit trail, snapshots, backups và metadata phục vụ điều tra/khôi phục.
7. Phân biệt containment, evidence preservation, repair, restore, reconciliation và recovery verification.
8. Ghi facts, hypotheses, unknowns, actions, owner và next update trong incident handoff.
9. Xác nhận phục hồi bằng business invariants và reconciliation, không chỉ bằng health check/API success.

## 1. Data integrity là gì trong incident response?

Data integrity là mức độ dữ liệu giữ được tính đúng đắn, đầy đủ, nhất quán, có nguồn gốc và chỉ bị thay đổi bởi các hoạt động được phép trong suốt vòng đời của nó. Tùy hệ thống, các thuộc tính quan trọng có thể gồm:

- **Accuracy:** giá trị phản ánh đúng sự kiện/nghiệp vụ.
- **Completeness:** không thiếu bản ghi, event, field hoặc quan hệ cần thiết.
- **Consistency:** các bản sao, bảng, service và ledger tuân thủ cùng quy tắc.
- **Uniqueness:** không tạo duplicate ngoài semantics được phép.
- **Ordering:** các event/state transition diễn ra đúng thứ tự.
- **Validity:** dữ liệu thỏa schema, constraint và business invariant.
- **Authorization/provenance:** thay đổi được thực hiện bởi actor/quy trình hợp lệ và có audit.

Một sự cố có thể vi phạm một thuộc tính mà vẫn giữ các thuộc tính khác. Ví dụ:

- Bản ghi có đủ field nhưng amount sai (accuracy).
- Event được publish nhưng consumer bỏ sót (completeness).
- Hai hệ thống có trạng thái khác nhau (consistency).
- Retry tạo hai order cho một logical operation (uniqueness).
- Event chuyển sang trạng thái refunded trước captured hoặc closed trước created (ordering).
- Một role không được phép sửa trường owner nhưng vẫn sửa được (authorization).

### 1.1. Vì sao integrity thường nguy hiểm hơn một lỗi hiển thị?

Lỗi giao diện có thể biến mất khi reload; dữ liệu sai có thể tồn tại sau khi service đã xanh. Một timeout có thể khiến client retry trong khi transaction gốc đã commit. Một job replay có thể ghi đè trạng thái mới bằng dữ liệu cũ. Một replica lag có thể làm người dùng đọc nhầm dữ liệu stale và đưa ra quyết định sai.

Do đó, data integrity response cần trả lời hai câu hỏi song song:

1. **Làm sao ngăn thêm dữ liệu sai hoặc làm mất trạng thái đúng?**
2. **Làm sao giữ đủ bằng chứng để xác định và sửa phần đã bị ảnh hưởng?**

## 2. Nhận diện tín hiệu nghi ngờ integrity

Không cần xác nhận corruption mới chuyển cấp. Các tín hiệu sau cần được đánh giá theo policy và business context.

| Nhóm tín hiệu | Ví dụ | Câu hỏi đầu tiên |
|---|---|---|
| Missing data | Order/payment/event không xuất hiện ở nơi mong đợi | Bản ghi chưa tới, bị xóa hay chỉ chưa được project? |
| Incorrect value | Amount, owner, status hoặc timestamp sai | Nguồn chuẩn nào xác nhận giá trị đúng? |
| Duplicate | Hai order/payment/event cho một thao tác | Đây là retry hợp lệ hay duplicate side effect? |
| Unauthorized mutation | Actor/role sửa dữ liệu ngoài quyền | Có cần Security/Privacy escalation ngay? |
| Invalid transition | Trạng thái refunded trước captured hoặc closed trước created | State machine/invariant nào bị vi phạm? |
| Partial write | Header có nhưng line items thiếu | Transaction boundary/commit path ra sao? |
| Cross-system mismatch | Ledger khác order DB hoặc report | Hệ nào là system of record? |
| Unexpected deletion | Record/partition/file không còn | Có TTL, retention, lifecycle hay delete event? |
| Stale data | UI/report hiển thị trạng thái cũ | Cache/replica lag hay nguồn chuẩn cũng sai? |
| Corrupt artifact | Backup/export/file checksum mismatch | Có bản sao độc lập và kiểm chứng được không? |
| Audit gap | Không có actor/change record như yêu cầu | Logging bị trễ, thiếu hay bị can thiệp? |
| Schema/encoding issue | Truncate, parse sai, timezone/currency conversion sai | Dữ liệu gốc và transform nào gây sai lệch? |

### 2.1. Tín hiệu từ business invariant

Business invariant là quy tắc phải luôn đúng theo nghiệp vụ. Ví dụ:

- Tổng số tiền phân bổ bằng tổng tiền giao dịch, trong cùng currency và rounding rule.
- Một logical order chỉ có một trạng thái terminal hợp lệ.
- Tổng debit/credit cân bằng theo quy tắc ledger.
- Một event ID chỉ được áp dụng một lần cho consumer có semantics exactly-once ở tầng nghiệp vụ.
- Mỗi child record phải tham chiếu parent hợp lệ.
- Inventory không âm nếu business model không cho phép.
- Một user/tenant không thể đọc hoặc sửa object ngoài phạm vi quyền.

Khi invariant vi phạm, ghi tên invariant, nguồn kiểm tra, phạm vi, thời gian và số mẫu. Đừng chỉ ghi “data looks wrong”.

### 2.2. Tín hiệu từ nhiều nguồn độc lập

Một dashboard có thể lấy dữ liệu từ cùng projection đang lỗi. Đối chiếu với nguồn độc lập phù hợp:

- Primary ledger và provider settlement.
- Source database và downstream projection.
- Producer event log và consumer offset.
- Audit log và business object history.
- Snapshot/checksum và backup catalog.
- Customer report và server-side trace.

Không coi hai dashboard cùng đọc một bảng là hai nguồn độc lập.

## 3. Phân biệt integrity issue với trạng thái chưa đồng bộ

Một số tình huống trông giống corruption nhưng có thể là consistency delay. Điều này không làm giảm yêu cầu bảo vệ nếu hậu quả tiềm tàng lớn; nó chỉ giúp chọn cách kiểm tra đúng.

| Hiện tượng | Có thể là | Cách phân biệt |
|---|---|---|
| Report thiếu bản ghi mới | Projection lag | So sánh source commit, consumer lag và freshness contract |
| UI hiện trạng thái cũ | Cache stale | Đối chiếu system of record và cache invalidation |
| Replica chưa có write | Replication lag | Xem replication position/LSN/GTID và consistency guarantee |
| Request timeout, không có response | Commit outcome unknown | Tra transaction/ledger/idempotency record trước khi retry |
| Hai event giống nhau | At-least-once delivery hợp lệ | Kiểm tra event ID, deduplication key và side effect |
| Bản ghi bị xóa theo lịch | Retention/lifecycle policy | Kiểm tra policy, actor và audit event |
| Tổng số liệu khác nhau | Window/currency/rounding mismatch | Đồng nhất thời gian, timezone, đơn vị và quy tắc tính |

### 3.1. Unknown commit outcome

Đây là trường hợp quan trọng trong payment/order:

1. Client gửi thao tác.
2. Service ghi transaction thành công.
3. Response bị mất hoặc timeout.
4. Client không biết thao tác đã commit hay chưa.
5. Retry không có idempotency có thể tạo side effect thứ hai.

Vì vậy, trạng thái phải là **pending/unknown** cho tới khi tra cứu theo idempotency key, transaction ID hoặc ledger. Không biến timeout thành failed definitive và không khuyến khích retry mù.

### 3.2. At-least-once delivery không đồng nghĩa corruption

Queue có thể giao lại message sau crash hoặc timeout. Đây là semantics bình thường ở nhiều hệ thống. Vấn đề integrity xuất hiện khi consumer tạo side effect trùng vì thiếu idempotency/deduplication hoặc xử lý state transition sai.

Kiểm tra:

- Message ID và logical operation ID.
- Delivery count, redelivery reason và consumer offset.
- Idempotency key/unique constraint.
- Side effect đã commit chưa?
- Deduplication record còn trong retention không?

## 4. Phân loại rủi ro và ưu tiên bảo vệ

Mức độ ưu tiên không chỉ phụ thuộc số bản ghi. Một thay đổi sai trên một ledger hoặc một tenant có thể có hậu quả nghiêm trọng hơn nhiều lỗi hiển thị không trọng yếu.

Đánh giá theo:

- **Data class:** financial ledger, identity/access, personal data, health/safety, configuration, analytics, cache.
- **Business criticality:** giao dịch, quyền lợi, fulfillment, regulatory reporting, audit.
- **Integrity property:** sai giá trị, thiếu, trùng, unauthorized, sai thứ tự, không truy vết.
- **Scope:** tenant, account, region, object, partition, time window.
- **Propagation:** downstream systems, exports, notifications, external partners.
- **Reversibility:** có thể tái tạo từ source of record hay không.
- **Time sensitivity:** đang tiếp tục ghi sai? Backup/retention sắp bị ghi đè/hết hạn?
- **Confidence:** nguồn nào xác nhận, phần nào còn unknown?

### 4.1. Tình huống cần chuyển cấp ngay

Theo policy, gọi IC và domain owner ngay khi có dấu hiệu:

- Unauthorized access hoặc unauthorized mutation.
- Financial ledger/payment/order state không rõ hoặc có duplicate.
- Dữ liệu bị xóa/sửa hàng loạt hoặc đang tiếp diễn.
- Mất audit trail, backup hoặc khả năng khôi phục.
- Một job/consumer tiếp tục ghi sai lên nhiều partition/tenant.
- Có khả năng dữ liệu sai đã được export/chia sẻ ra ngoài.
- Safety-critical hoặc regulatory records có thể sai.
- Primary và replica/backup có thể cùng bị ảnh hưởng.

Không chờ hoàn tất impact count. Chuyển cấp trước, tiếp tục định lượng sau.

### 4.2. Đánh giá mức độ theo policy hiện hành

Handoff nên nêu impact, data class, business invariant bị vi phạm, scope, propagation, reversibility và confidence. IC cùng Security/Data/Payment/Privacy owner quyết định severity theo policy. Bài học này không tự đặt ngưỡng SEV hoặc thay thế quy định pháp lý/ngành.

## 5. Nguyên tắc ưu tiên: bảo vệ trước, sửa sau

Khi nghi ngờ integrity, thứ tự tư duy hữu ích là:

1. **Stop further harm:** ngăn thao tác có khả năng tiếp tục ghi sai, xóa, nhân bản hoặc lan truyền.
2. **Protect known-good state:** bảo vệ nguồn dữ liệu, backup, replica và checkpoint có thể còn đúng.
3. **Preserve evidence:** giữ audit, logs, offsets, snapshots, job state và metadata.
4. **Bound the scope:** xác định object/tenant/partition/time range và downstream propagation.
5. **Choose a safe repair path:** reconciliation, replay, restore hoặc compensation có kiểm soát.
6. **Verify invariants:** chứng minh dữ liệu và business outcomes đã trở lại trạng thái đúng.

Không phải lúc nào cũng thực hiện theo một chuỗi cứng. Security incident có thể cần containment tức thời; database owner có thể phải giữ nguyên hiện trạng trước một thao tác có thể làm mất evidence. IC và domain owner điều phối thứ tự theo rủi ro thực tế.

## 6. Containment: ngăn dữ liệu sai tiếp tục phát sinh

Containment là biện pháp giới hạn thiệt hại trong lúc điều tra. Nó có thể làm giảm availability hoặc throughput tạm thời; trade-off phải được IC/owner đánh giá và truyền thông.

### 6.1. Các dạng containment thường gặp

| Biện pháp | Mục đích | Điều phải xác minh |
|---|---|---|
| Pause/stop writer hoặc consumer | Ngăn ghi sai tiếp tục | Phạm vi, queue retention, side effect đang chạy |
| Quarantine một tenant/partition/object | Cô lập dữ liệu/cohort nghi ngờ | Có ảnh hưởng tenant khác hoặc shared partition không |
| Disable feature/automation | Ngăn code path tạo mutation | Flag propagation và trạng thái runtime |
| Disable destructive job | Ngăn delete/overwrite/backfill tiếp diễn | Job scheduler, in-flight tasks và owner |
| Restrict write permission | Chặn actor/path nghi ngờ | Quyền break-glass, service accounts và recovery access |
| Rate limit hoặc shed load | Giảm áp lực lên hệ thống dữ liệu | Ưu tiên critical operations, retry behavior |
| Isolate external integration | Ngăn event/command sai lan ra ngoài | Callback, reconciliation và external state |
| Freeze risky migration | Dừng thay đổi schema/data tiếp diễn | Transaction/lock state và compatibility |

### 6.2. Chọn containment nhỏ nhất có hiệu quả

Ưu tiên containment giới hạn ở failure domain đã có evidence:

- Một tenant bị ảnh hưởng: xem xét quarantine tenant theo policy.
- Một consumer group tạo duplicate: pause group đó nếu an toàn, không dừng toàn broker mặc định.
- Một batch job đang overwrite dữ liệu: dừng job/partition phù hợp sau khi xác định in-flight work.
- Một feature flag mở code path sai: disable cohort phù hợp sau khi IC/change owner phê duyệt.

Nếu scope chưa rõ và mutation đang lan rộng, có thể cần biện pháp rộng hơn. Ghi rõ lý do, tác động availability và điều kiện gỡ containment.

### 6.3. Pause không có nghĩa dữ liệu đã an toàn

Khi dừng writer:

- Transaction đang chạy có thể vẫn commit.
- Worker khác có thể tiếp tục ghi.
- Queue có thể vẫn nhận message.
- External provider có thể đã thực hiện side effect.
- Scheduled job hoặc retry queue có thể chạy lại.
- Replica có thể tiếp tục apply log.

Xác minh các đường ghi liên quan và trạng thái in-flight; đừng chỉ nhìn một process đã dừng.

## 7. Quyền hạn và phối hợp trước thao tác bảo vệ dữ liệu

Các thao tác như pause writer, revoke credential, promote replica, restore backup, disable integration hoặc quarantine tenant có thể ảnh hưởng lớn. Phải tuân thủ authority và emergency procedure của tổ chức.

| Vai trò | Trách nhiệm |
|---|---|
| Incident Commander | Điều phối, ưu tiên, phân cấp và quyết định theo authority/policy |
| Database/Data Platform Owner | Đánh giá transaction, consistency, backup, replication và recovery |
| Service Technical Lead | Xác định code path, writers, consumers, retries và in-flight work |
| Data Owner/Steward | Xác định system of record, invariant, data class và semantics |
| Payment/Finance Owner | Xác minh ledger, settlement, duplicate và reconciliation |
| Security/Privacy | Điều tra unauthorized access/mutation, bảo toàn evidence và containment |
| SRE/Platform | Hỗ trợ hạ tầng, snapshot, storage, access và runtime controls |
| Scribe | Ghi timeline, action, approval, evidence và ownership |
| Comms/Support | Truyền thông theo scope đã xác minh và nội dung được duyệt |

### 7.1. Câu hỏi trước khi dừng writer hoặc consumer

- Chính xác writer/consumer/job nào đang tạo mutation?
- Có transaction in-flight hoặc batch đang chạy không?
- Pause có làm mất message, timeout transaction hoặc phá ordering không?
- Queue retention/TTL đủ để chờ xử lý không?
- Có downstream writer khác hoặc manual process không?
- Ai phê duyệt, ai thực hiện, ai xác minh?
- Stop condition và cách resume an toàn là gì?

### 7.2. Câu hỏi trước khi thay đổi quyền/credential

- Actor/credential nào bị nghi ngờ và evidence nào hỗ trợ?
- Credential đó dùng chung cho service/tenant nào?
- Có break-glass path an toàn và được audit không?
- Rotation/revocation có làm các service khác mất khả năng hoạt động không?
- Security/Privacy owner đã được thông báo theo quy trình chưa?

Không đưa secret vào incident channel. Dùng secret manager và quy trình access có audit.

## 8. Bảo toàn bằng chứng và trạng thái dữ liệu

Containment không được phá hủy khả năng xác định chuyện gì đã xảy ra. Bảo toàn evidence là một workstream riêng, phối hợp với Data/Security owner.

### 8.1. Các loại evidence cần cân nhắc

- Database transaction/audit logs và change history.
- Application logs, traces, request/correlation IDs.
- Queue offsets, message IDs, delivery count, consumer checkpoints.
- Job scheduler history, run IDs, input/output manifests.
- Backup catalog, snapshot IDs, restore points và retention metadata.
- Replication position/lag và replica topology.
- Schema/migration version, constraint và index state.
- IAM/access audit, actor identity và permission changes.
- Checksums, row counts, object version IDs và manifest.
- Provider receipts, settlement files và webhook/callback history.

### 8.2. Ghi metadata thay vì sao chép dữ liệu nhạy cảm

Incident record nên chứa:

- Evidence ID và vị trí lưu được phân quyền.
- Thời điểm capture và timezone.
- Nguồn, hệ thống, cluster, tenant/partition.
- Snapshot/backup/checkpoint identifier.
- Hash/checksum và phương pháp tạo nếu áp dụng.
- Người thu thập, người xác minh và chain-of-custody theo policy.
- Giới hạn, retention và trạng thái access.

Không paste raw PII, payment credentials, private keys hoặc secret vào chat/ticket không được phép. Chỉ tham chiếu evidence store được phê duyệt.

### 8.3. Snapshot không tự động là backup có thể phục hồi

Snapshot có thể:

- Không nhất quán nếu không phối hợp transaction/log state.
- Không bao gồm object store, queue hoặc external system.
- Bị lỗi quyền truy cập hoặc encryption key.
- Đã chứa dữ liệu sai trước thời điểm capture.
- Có retention ngắn hoặc cùng failure domain với primary.

Xác minh loại snapshot, consistency guarantee, restore procedure, key access và tính độc lập. Đừng tuyên bố “đã có backup an toàn” chỉ vì catalog hiển thị một snapshot.

## 9. Bảo vệ backup, replica và bản sao có thể còn đúng

Khi integrity bị nghi ngờ, backup/replica cũng có thể bị ảnh hưởng bởi replication hoặc retention.

### 9.1. Replica không phải lúc nào cũng là bản sao tốt

- Synchronous replica có thể đã nhận cùng dữ liệu sai.
- Asynchronous replica có thể chậm nhưng chứa trạng thái trước một mutation.
- Một replica có thể đã apply delete/update sai.
- Failover có thể promote một node chưa đủ log hoặc đã có corruption.

Trước promote/failover, Data Platform Owner phải xác minh replication position, consistency, write history và policy.

### 9.2. Bảo vệ restore points

Kiểm tra:

- Backup/snapshot trước thời điểm nghi ngờ đầu tiên.
- Immutable/WORM retention nếu tổ chức hỗ trợ.
- Backup catalog và quyền xóa/thay đổi.
- Encryption key và khả năng giải mã.
- Offsite/cross-account/cross-region copy.
- Restore test gần nhất và known limitations.

Không tự xóa, overwrite, rotate hoặc expire bản sao có thể cần cho điều tra. Nếu nghi ngờ credential compromise, phối hợp Security/Storage owner để bảo vệ backup account và audit.

### 9.3. Chọn mốc dữ liệu cần giữ

Ghi rõ:

- Earliest plausible corruption time.
- Latest known-good checkpoint.
- First known-bad observation.
- Backup/snapshot/replica positions quanh các mốc.
- Log/CDC/queue retention có thể mất trước khi investigation hoàn tất.

Nếu onset chưa rõ, giữ nhiều restore points hợp lý theo policy thay vì chọn một mốc duy nhất theo phỏng đoán.

## 10. Xác định phạm vi dữ liệu bị ảnh hưởng

Scope cần cụ thể tới đối tượng dữ liệu và đường lan truyền.

### 10.1. Các chiều scope

| Chiều | Ví dụ |
|---|---|
| System of record | Ledger, order DB, identity store |
| Data object | Account, order, payment, inventory item, report |
| Tenant/customer | Tenant ID, account cohort |
| Region/shard/partition | DB shard, queue partition, object prefix |
| Operation | Create/update/delete/transfer/refund/replay |
| Actor/path | Service account, user role, job, API, integration |
| Time | Event time, commit time, first bad, last known good |
| Downstream | Export, analytics, cache, notification, partner |
| Data class | Financial, personal, operational, configuration |

### 10.2. Phân loại trạng thái

- **Confirmed affected:** có bằng chứng trực tiếp invariant hoặc object đã sai/mất/trùng/unauthorized.
- **Likely affected:** thuộc cohort/path nghi ngờ với bằng chứng mạnh nhưng chưa xác minh từng object.
- **Checked unaffected:** đã kiểm tra nguồn phù hợp trong phạm vi và cửa sổ cụ thể.
- **Unknown/unobserved:** thiếu telemetry, retention, access hoặc định nghĩa nguồn chuẩn.
- **Recovered/reconciled:** đã sửa hoặc đối soát và đạt recovery criteria.

Không dùng “unaffected” khi chỉ không có alert. Không gọi “recovered” khi chỉ mới replay hoặc restore mà chưa kiểm tra invariant.

### 10.3. Định lượng mà không làm tăng rủi ro

Ưu tiên query read-only, snapshot hoặc aggregate an toàn. Tránh full-table scan gây tải trong incident nếu chưa được DB owner phê duyệt. Ghi:

- Số object kiểm tra và mẫu số.
- Time window và timezone.
- Filter/partition/tenant.
- Query version và consistency level.
- Sampling/limit và false-negative risk.
- Có tính unique logical object hay raw event/attempt.

Ví dụ:

> Đã xác nhận 42/12.400 payment ledger entries trong shard A có state transition không hợp lệ từ 08:00–09:00 UTC. Chưa kiểm tra shard B/C; không suy ra toàn hệ thống có cùng tỷ lệ.

## 11. Tìm system of record và business invariant

Khi hai hệ thống khác nhau, cần biết nguồn nào có thẩm quyền cho từng thuộc tính.

Ví dụ:

- Payment provider xác nhận capture; internal ledger ghi nhận financial posting.
- Order service quản lý order lifecycle; search index là projection.
- Identity provider là nguồn token; application database lưu profile.
- Inventory ledger quản lý stock movement; dashboard là aggregate.

Không có một system of record duy nhất cho mọi field. Ghi:

- Object/attribute đang kiểm tra.
- Authoritative source cho attribute đó.
- Event/transaction ID liên kết các hệ thống.
- Quy tắc thời gian, currency, rounding, timezone.
- Invariant và trạng thái hợp lệ.
- Owner xác nhận semantics.

### 11.1. Ví dụ: Order và Payment khác trạng thái

Order hiển thị PENDING, provider trả CAPTURED, ledger chưa có posting. Không thể chỉ update order thành PAID dựa trên một response rời rạc. Cần Payment Owner đối chiếu provider reference, ledger, idempotency key và settlement semantics trước khi repair.

### 11.2. Ví dụ: report sai nhưng source đúng

Report projection thiếu event do consumer lag, trong khi source ledger và event log đầy đủ. Đây có thể là processing/reconciliation issue chứ không phải mất dữ liệu nguồn. Containment có thể là pause export/report distribution, bảo vệ event retention và xử lý consumer an toàn.

## 12. Kiểm soát retry, replay và automation

Retry/replay có thể cứu dữ liệu bị bỏ lỡ, nhưng cũng có thể nhân bản side effect hoặc ghi đè trạng thái đúng.

### 12.1. Trước khi retry

- Có biết operation gốc đã commit chưa?
- Có idempotency key ổn định không?
- Key có được giữ trong toàn bộ retry window không?
- Unique constraint/deduplication có hoạt động không?
- Operation có side effect bên ngoài DB không?
- Retry có thể chạy song song hoặc đổi thứ tự không?
- Có thể query trạng thái hiện tại trước khi thử lại không?

### 12.2. Trước khi replay queue/event

- Xác định event range, offset và partition.
- Bảo toàn checkpoint/offset hiện tại.
- Kiểm tra consumer idempotency và schema compatibility.
- Xác định side effects đã thực hiện.
- Chọn replay vào isolated target/staging nếu có.
- Giới hạn batch/rate và theo dõi duplicate/error.
- Có stop condition và owner chịu trách nhiệm.

Không replay toàn bộ queue trong production chỉ để “xem có hết lỗi không”.

### 12.3. Kiểm soát scheduled job và backfill

Khi nghi ngờ một job ghi sai:

- Xác định scheduler, run ID, input manifest và output range.
- Dừng hoặc hold các lần chạy tiếp theo theo authority.
- Kiểm tra các task/partition đang in-flight.
- Giữ logs, checkpoints và output artifacts.
- Không chạy lại job trước khi biết idempotency và write semantics.
- Tạo kế hoạch repair/rebuild với dry-run và review.

## 13. Chọn repair, reconciliation, restore hay compensation

Các phương án này khác nhau và cần owner chuyên môn.

| Phương án | Dùng khi | Điều kiện quan trọng |
|---|---|---|
| Reconciliation | Hai hệ thống lệch trạng thái nhưng có nguồn chuẩn | Authoritative source, matching keys, rules và exception handling |
| Targeted repair | Phạm vi object sai đã xác định | Reviewed mapping, before/after, audit và dry-run |
| Replay/reprocess | Event/job chưa được xử lý đúng | Idempotency, ordering, deduplication và bounded range |
| Restore | Dữ liệu nguồn bị mất/sai và có restore point phù hợp | Consistent backup, PITR/logs, dependency coordination |
| Compensation | Side effect đã xảy ra và không thể rollback trực tiếp | Business approval, ledger trail và idempotent compensation |
| Rebuild projection | Source of record đúng, downstream projection sai | Reproducible inputs, versioned logic và validation |

### 13.1. Không sửa trực tiếp trước khi xác định semantics

Một SQL update có thể làm một dashboard trông đúng nhưng phá ledger, audit hoặc downstream event. Repair phải có:

- Owner nghiệp vụ xác nhận giá trị đúng.
- Data/DB owner xác nhận cách thực hiện.
- Scope và query xác định object.
- Dry-run/count và expected result.
- Approval/change record theo policy.
- Backup/snapshot/evidence phù hợp.
- Audit before/after và verification.
- Kế hoạch dừng/rollback/compensation nếu kết quả lệch.

### 13.2. Restore có thể phục hồi lỗi này nhưng làm mất thay đổi hợp lệ khác

Point-in-time restore về trước corruption có thể bỏ mất các transaction hợp lệ sau mốc đó. Cần xác định:

- Restore scope: toàn cluster, database, table, tenant hay object.
- Các write hợp lệ sau restore point.
- Cách capture và replay các write hợp lệ.
- External side effects không nằm trong database.
- Cross-system consistency và ordering.
- Maintenance window và user impact.

Đừng khôi phục toàn bộ production database chỉ từ một giả thuyết hoặc một backup timestamp.

## 14. Recovery verification: chứng minh dữ liệu đúng trở lại

Service health xanh không phải recovery gate đủ cho integrity.

### 14.1. Các lớp xác minh

1. **Technical:** writers/consumers chạy đúng, error rate và replication state ổn.
2. **Structural:** schema, constraints, references, checksums và object counts hợp lệ.
3. **Business:** invariants, ledger totals, state transitions và reconciliation đạt.
4. **Scope:** tất cả tenant/partition/region bị ảnh hưởng đã được kiểm tra.
5. **Downstream:** cache, projections, exports, notifications và partner systems được cập nhật.
6. **Durability:** backup/checkpoint sau repair được tạo và kiểm chứng theo policy.
7. **Monitoring:** guardrails theo dõi recurrence trong cửa sổ phù hợp.

### 14.2. Recovery criteria phải cụ thể

Ví dụ:

- Không còn unauthorized writer; access audit đã review.
- Mọi payment operation trong phạm vi có final state được đối soát.
- Duplicate logical orders đã được phân loại và compensation theo policy.
- Ledger invariants cân bằng trong các partition liên quan.
- Queue backlog đã xử lý, không còn message quá TTL ngoài kế hoạch.
- Downstream projections đạt freshness contract.
- Snapshot/backup sau repair có thể đọc/restore theo quy trình.

### 14.3. Recovery có thể theo từng cohort

Region A có thể đã đúng trong khi region B chưa replay xong; tenant X đã reconciliation nhưng tenant Y còn unknown. Ghi recovery theo cohort và giữ incident mở/monitoring theo policy cho tới khi các gate cần thiết đạt.

## 15. Phối hợp Incident Command và truyền thông

### 15.1. Handoff cho IC

Gói cập nhật cần có:

> **Data integrity concern:** [object/invariant]. **Confirmed facts:** [nguồn và phạm vi]. **Suspected scope:** [tenant/partition/time]. **Current risk:** [mutation/propagation/retry]. **Containment:** [proposed/approved/applied/effective]. **Evidence preserved:** [IDs]. **Unknowns:** [owner]. **Decision needed:** [pause/quarantine/permission/restore]. **Next update:** [time/trigger].

### 15.2. Phân công workstream

- Containment: ngăn mutation/propagation.
- Evidence: giữ logs, snapshots, audit, checkpoints.
- Scope: định lượng object/tenant/time.
- Data semantics: system of record và invariant.
- Recovery: repair/replay/restore/reconciliation plan.
- Security/Privacy: access/actor/data exposure.
- Communications: stakeholder/customer update.

Một IC có thể điều phối nhiều workstream; mỗi workstream vẫn cần owner và kết quả cụ thể.

### 15.3. Truyền thông thận trọng

Không nói:

- “Không mất dữ liệu” khi chưa đối soát.
- “Mọi giao dịch an toàn” khi có pending/unknown.
- “Đã khôi phục” chỉ vì API trả 200.
- “Không có truy cập trái phép” khi audit chưa được review.

Có thể nói:

> “Chúng tôi đang điều tra sự không nhất quán trong trạng thái [loại dữ liệu/hành trình] ở [phạm vi đã xác minh]. Một số thao tác đang được giữ ở trạng thái cần đối soát. Đội đã áp dụng [containment đã xác nhận] để ngăn tác động tiếp diễn và đang kiểm tra tính toàn vẹn trước khi xác nhận hoàn tất. Cập nhật tiếp theo: [mốc].”

Thông tin công khai, nghĩa vụ thông báo và nội dung pháp lý phải do role được ủy quyền phê duyệt.

## 16. Ví dụ thực hành: payment timeout và trạng thái không xác định

**Bối cảnh giả định:** Checkout gửi payment request. Một số request timeout sau khi provider nhận lệnh. Internal order vẫn PENDING; provider có thể đã capture. Client tự retry.

### 16.1. Rủi ro

- Duplicate capture nếu retry không có idempotency.
- Order và ledger không đồng bộ.
- Customer bị trừ tiền nhưng không thấy order.
- Callback đến muộn hoặc lặp.
- Support khuyên retry làm tăng duplicate.

### 16.2. Hành động ưu tiên

1. Chuyển cấp cho IC và Payment Owner theo policy.
2. Ghi trạng thái pending/unknown, không phân loại failed definitive.
3. Tạm dừng retry tự động hoặc giới hạn path có nguy cơ tạo duplicate, chỉ theo authority và thiết kế hệ thống.
4. Bảo toàn request ID, idempotency key reference, provider reference, callback log và ledger evidence trong kho phù hợp.
5. Đối soát theo logical operation với provider/ledger.
6. Xác định transaction đã capture, declined, chưa nhận hay chưa rõ.
7. Thực hiện compensation/refund hoặc finalize order theo business/payment policy.
8. Xác minh mỗi logical operation chỉ có kết quả hợp lệ và audit trail đầy đủ.

### 16.3. Handoff mẫu

> “Checkout production có 70 logical payment operations pending/unknown trong snapshot 09:15 UTC sau timeout tới provider. Chưa xác nhận provider đã capture hay chưa; không được hướng dẫn retry mù. Payment Owner đang đối soát bằng provider reference và ledger. Retry automation đang được đánh giá để containment theo IC. Evidence IDs: [restricted refs]. Cần IC điều phối Payment/Checkout và quyết định giới hạn retry.”

## 17. Ví dụ thực hành: job backfill ghi sai dữ liệu

**Bối cảnh giả định:** Một backfill chạy trên tenant cohort X, cập nhật sai timezone và ghi đè effective_at của các record. Job vẫn đang chạy.

### 17.1. Ưu tiên

- Xác định job/run ID, code/config version và input range.
- Gọi IC, Data Owner và Database Owner.
- Hold các lần chạy tiếp theo hoặc dừng job theo authority; xác minh in-flight partitions.
- Bảo toàn input manifest, logs, checkpoint, output và audit.
- Xác định record range đã ghi, chưa ghi và có thể bị ghi lại.
- Bảo vệ backup/restore point trước thời điểm đầu tiên có thể sai.
- Không chạy lại backfill với code đã sửa trước khi xác định repair plan.

### 17.2. Repair có kiểm soát

- Xác định timezone semantics và authoritative source.
- Tạo query read-only để đếm scope.
- Tạo dry-run mapping old → new intended value.
- Review mẫu đại diện theo tenant/timezone.
- Phê duyệt change/repair.
- Chạy theo batch nhỏ, có checkpoint và stop condition.
- Đối chiếu invariant và sample sau mỗi batch.
- Cập nhật projection/downstream sau khi source đã đúng.

## 18. Ví dụ thực hành: unauthorized mutation

**Bối cảnh giả định:** Audit log cho thấy một service account sửa owner field của object ngoài tenant được cấp quyền.

### 18.1. Hành động ban đầu

1. Kích hoạt Security/Privacy incident process và thông báo IC theo policy.
2. Bảo toàn audit/access logs, actor ID, session/reference, object IDs trong kho restricted.
3. Phối hợp Security để quyết định revoke/isolate credential hoặc policy; không tự thu hồi credential dùng chung gây outage ngoài dự kiến.
4. Xác định time window, tenant boundary, object scope và downstream access/export.
5. Ngăn mutation tiếp diễn theo phương án được phê duyệt.
6. Giữ nguyên evidence và chain-of-custody.
7. Đánh giá data disclosure, access và nghĩa vụ thông báo với role chuyên trách.

### 18.2. Điều cần tránh

- Xóa log hoặc sửa record để “che” trạng thái bất thường.
- Gửi raw PII/token vào kênh incident chung.
- Revoke một credential shared mà không đánh giá blast radius/authority.
- Tự kết luận không có exfiltration chỉ vì chưa thấy download event.
- Thông báo ra ngoài trước khi nội dung được role có thẩm quyền duyệt.

## 19. Mẫu runbook quyết định bảo vệ dữ liệu

```mermaid
flowchart TD
    A["Có tín hiệu nghi ngờ integrity"] --> B["Ghi object, invariant, source và as-of"]
    B --> C{"Có rủi ro đang tiếp diễn hoặc lan rộng?"}
    C -->|Có| D["Escalate IC và domain owner ngay"]
    C -->|Chưa rõ| D
    D --> E["Đánh giá writer, consumer, job, retry và external side effects"]
    E --> F{"Containment an toàn đã được authority quyết định?"}
    F -->|Có| G["Apply bounded containment; xác minh effective state"]
    F -->|Chưa| H["Giữ nguyên hiện trạng an toàn; xin decision"]
    G --> I["Preserve logs, audit, snapshots, backups, checkpoints"]
    H --> I
    I --> J["Bound scope và xác định system of record/invariants"]
    J --> K["Chọn reconciliation, repair, replay, restore hoặc compensation"]
    K --> L["Review, dry-run, approval và controlled execution"]
    L --> M["Verify invariants, downstream state và durability"]
    M --> N["Theo dõi recurrence, cập nhật scope và truyền thông"]
```

## 20. Mẫu YAML cho data integrity incident intake

Mẫu dưới đây là khung minh họa, không phải schema production. Các giá trị chỉ để giải thích cấu trúc; thay bằng incident system và policy thực tế.

```yaml
incident:
  id: "INC-DATA-EXAMPLE-008"
  service: "checkout"
  environment: "production"
  opened_at: "2026-12-01T09:20:00Z"
  snapshot_as_of: "2026-12-01T09:20:00Z"
  severity: "PENDING_IC_ASSESSMENT"

integrity_signal:
  data_class: "PAYMENT_AND_ORDER_STATE"
  object_type: "logical-payment-operation"
  invariant: "One logical operation must have one reconciled final outcome"
  symptom:
    - "Client request timed out after provider submission"
    - "Internal order remains pending"
  suspected_properties:
    - "COMPLETENESS"
    - "CONSISTENCY"
    - "UNIQUENESS"
  facts:
    - "70 logical operations are pending/unknown in the current snapshot"
  hypotheses:
    - "Provider may have committed operations whose response was lost"
  unknowns:
    - "Final provider state for each operation"
    - "Whether retry created duplicate side effects"

scope:
  confirmed:
    - "Checkout / region-a / 09:10-09:15 UTC"
  likely:
    - "Payment operations sharing the same provider path"
  checked_unaffected: []
  unknown:
    - "Other regions"
    - "Unique customer count"
  magnitude:
    unit: "logical operations"
    started: 1000
    pending_unknown: 70
    time_window: "2026-12-01T09:10:00Z..09:15:00Z"

containment:
  risk_of_further_mutation: "RETRY_MAY_DUPLICATE_SIDE_EFFECT"
  proposed:
    - "Review and bound automatic retry path"
  approved_by: "PENDING_IC_AND_PAYMENT_OWNER"
  applied: []
  effective_state: "NOT_YET_VERIFIED"
  stop_condition: "Any evidence of new duplicate capture or reconciliation mismatch"

evidence:
  - id: "EVD-REQUEST-01"
    type: "TRACE_OR_REQUEST_REFERENCE"
    location: "Restricted evidence store"
    captured_at: "2026-12-01T09:20:00Z"
  - id: "EVD-LEDGER-01"
    type: "PAYMENT_LEDGER"
    location: "Restricted ledger reference"
    captured_at: "2026-12-01T09:20:00Z"
  - id: "EVD-PROVIDER-01"
    type: "PROVIDER_RECONCILIATION"
    location: "Restricted provider reference"
    captured_at: "PENDING"

preservation:
  audit_logs_preserved: "PENDING"
  database_snapshot_reference: "PENDING"
  backup_restore_point_review: "PENDING"
  queue_offsets_or_checkpoints: "NOT_APPLICABLE_OR_UNKNOWN"
  evidence_owner: "Data/Security Owner"

coordination:
  incident_commander: "PENDING"
  service_owner: "Checkout Owner"
  data_owner: "PENDING"
  payment_owner: "Payment On-call"
  security_privacy_owner: "PENDING_IF_TRIGGERED"

recovery:
  chosen_method: "NOT_SELECTED"
  approval: "PENDING"
  dry_run_reference: "PENDING"
  invariants:
    - "One reconciled final state per logical operation"
    - "Ledger/provider/order references agree under defined semantics"
  downstream_verification: "PENDING"
  backup_after_repair: "PENDING"

audit:
  version: 1
  prepared_by: "Triage Responder"
  next_update: "Next IC update or reconciliation result"
```

Không đặt credential, raw payment details hoặc PII vào file YAML nếu vị trí lưu không được phê duyệt. Dùng reference tới evidence store.

## 21. Ví dụ truy vấn read-only để phát hiện bất thường

Các ví dụ sau là pseudocode. Chúng cần được điều chỉnh theo schema, database engine, quyền truy cập và semantics thực tế. Chỉ chạy truy vấn đọc trong phạm vi được phép; query nặng cần DB owner phê duyệt.

### 21.1. SQL: kiểm tra duplicate logical operation

```sql
-- Pseudocode: chỉ đọc, dùng logical operation key đã chuẩn hóa.
SELECT
    tenant_id,
    logical_operation_id,
    COUNT(*) AS record_count,
    COUNT(DISTINCT final_state) AS distinct_final_states
FROM payment_operation_summary
WHERE committed_at >= TIMESTAMP '2026-12-01 08:00:00 UTC'
  AND committed_at <  TIMESTAMP '2026-12-01 10:00:00 UTC'
GROUP BY tenant_id, logical_operation_id
HAVING COUNT(*) > 1
    OR COUNT(DISTINCT final_state) > 1
ORDER BY record_count DESC;
```

Duplicate row chưa tự chứng minh duplicate financial side effect. Đối chiếu provider reference, ledger posting và idempotency record.

### 21.2. SQL: phát hiện state transition không hợp lệ

```sql
-- Pseudocode: transition_rules là bảng quy tắc đã được Data/Business Owner duyệt.
SELECT
    e.tenant_id,
    e.object_id,
    e.previous_state,
    e.new_state,
    e.event_time,
    e.actor_reference
FROM object_state_events e
LEFT JOIN transition_rules r
  ON r.from_state = e.previous_state
 AND r.to_state = e.new_state
WHERE e.event_time >= TIMESTAMP '2026-12-01 08:00:00 UTC'
  AND e.event_time <  TIMESTAMP '2026-12-01 10:00:00 UTC'
  AND r.from_state IS NULL;
```

Chỉ dùng nếu event stream có previous state đáng tin và rule set đúng version. Một số state machine cho phép transition đặc biệt/compensation; xác minh semantics trước khi gắn nhãn corruption.

### 21.3. SQL: đối soát hai nguồn

```sql
-- Pseudocode: đối chiếu tập operation có cùng khóa nghiệp vụ.
SELECT
    COALESCE(l.logical_operation_id, p.logical_operation_id) AS operation_id,
    l.ledger_state,
    p.provider_state,
    CASE
      WHEN l.logical_operation_id IS NULL THEN 'MISSING_LEDGER'
      WHEN p.logical_operation_id IS NULL THEN 'MISSING_PROVIDER_RECORD'
      WHEN l.ledger_state <> p.provider_state THEN 'STATE_MISMATCH'
      ELSE 'MATCH'
    END AS reconciliation_result
FROM internal_ledger_summary l
FULL OUTER JOIN provider_operation_summary p
  ON p.logical_operation_id = l.logical_operation_id
WHERE COALESCE(l.last_updated_at, p.last_updated_at)
      >= TIMESTAMP '2026-12-01 08:00:00 UTC'
  AND COALESCE(l.last_updated_at, p.last_updated_at)
      <  TIMESTAMP '2026-12-01 10:00:00 UTC';
```

Ví dụ này cần xử lý timezone, late-arriving records, provider state mapping, currency/amount, partial settlement và duplicate keys. Không sửa dữ liệu từ kết quả query này.

## 22. Mã giả kiểm tra invariant trên snapshot

Đoạn Python sau minh họa cách báo cáo duplicate logical IDs và trạng thái thiếu trên một tập dữ liệu đã được export an toàn. Nó không kết nối production, không sửa dữ liệu và không thay thế kiểm tra nghiệp vụ.

```python
from collections import Counter, defaultdict


def inspect_operations(rows):
    """
    rows: iterable of reviewed, non-sensitive dictionaries.
    Expected keys: logical_id, state.
    """
    counts = Counter()
    states_by_id = defaultdict(set)

    for row in rows:
        logical_id = row.get("logical_id")
        state = row.get("state")
        if logical_id is None:
            continue
        counts[logical_id] += 1
        if state is not None:
            states_by_id[logical_id].add(state)

    duplicates = [
        key for key, count in counts.items()
        if count > 1
    ]
    conflicting_states = [
        key for key, states in states_by_id.items()
        if len(states) > 1
    ]
    unknown_state = [
        key for key, states in states_by_id.items()
        if not states
    ]

    return {
        "rows_inspected": sum(counts.values()),
        "logical_ids": len(counts),
        "duplicate_ids": duplicates,
        "conflicting_state_ids": conflicting_states,
        "unknown_state_ids": unknown_state,
        "requires_domain_reconciliation": True,
    }


sample = [
    {"logical_id": "op-1", "state": "CAPTURED"},
    {"logical_id": "op-2", "state": "PENDING"},
    {"logical_id": "op-2", "state": "CAPTURED"},
    {"logical_id": "op-3", "state": None},
]
print(inspect_operations(sample))
```

### Giới hạn

- Duplicate ID có thể hợp lệ trong event history nếu rows là events chứ không phải current-state records.
- Nhiều state có thể là lifecycle history, không nhất thiết mâu thuẫn.
- Missing state có thể do export/schema mapping.
- Kết quả phụ thuộc logical key và semantics do domain owner xác nhận.
- Không chạy trên raw PII/payment data nếu không có quyền và môi trường phù hợp.

## 23. Những lỗi nguy hiểm khi xử lý nghi ngờ integrity

| Sai lầm | Rủi ro | Cách làm tốt hơn |
|---|---|---|
| Chờ root cause mới dừng mutation | Corruption tiếp tục lan | Escalate và containment có thẩm quyền sớm |
| Gọi timeout là failed | Retry tạo duplicate | Giữ pending/unknown và đối soát |
| Replay queue toàn bộ ngay | Duplicate/out-of-order side effects | Preserve offsets, bounded replay, idempotency |
| Restore backup theo timestamp gần nhất | Phục hồi cả dữ liệu đã sai hoặc mất write hợp lệ | Xác minh restore point và plan cho valid writes |
| Promote replica mà không kiểm tra | Promote dữ liệu sai/thiếu log | Data owner xác minh consistency/replication position |
| Sửa trực tiếp bằng SQL nhanh | Phá audit/invariants/downstream | Dry-run, review, approval và repair log |
| Dừng một process rồi cho là đã ngăn ghi | Writer khác/in-flight transaction vẫn chạy | Inventory toàn bộ mutation paths |
| Xóa log/dữ liệu lỗi | Mất evidence | Preserve evidence, restricted access |
| Dùng dashboard làm nguồn chuẩn | Projection có thể chính là nơi lỗi | Xác định system of record theo attribute |
| Gọi replica lag là data loss | Chọn containment/restore sai | So sánh replication position và source commit |
| Gọi duplicate delivery là duplicate transaction | Đếm sai impact | Đối chiếu logical operation và side effect |
| Không kiểm tra downstream exports | Dữ liệu sai tiếp tục lan ra ngoài | Map propagation và containment path |
| Quên backup cùng failure domain | Mất khả năng phục hồi | Kiểm tra immutable/offsite/cross-account copies |
| Công bố “không mất dữ liệu” quá sớm | Mất niềm tin, sai nghĩa vụ | Dùng wording theo facts và unknowns |
| Gộp containment với recovery | Đóng incident trước reconciliation | Recovery gate theo invariants và scope |

## 24. Các tình huống thực hành

**Tình huống A — Payment timeout nhưng provider có thể đã capture.** Client retry và một số order vẫn pending.

*Gợi ý:* Chuyển cấp Payment/IC, giữ unknown, giới hạn retry theo authority, bảo toàn provider reference/ledger và reconciliation trước khi finalize.

**Tình huống B — Một job xóa nhầm bản ghi.** Job vẫn chạy trên các partition khác.

*Gợi ý:* Xác định job/run/partition, dừng lần chạy tiếp theo theo authority, kiểm tra in-flight tasks, bảo toàn logs/checkpoints và backup points.

**Tình huống C — Replica lag bị hiểu nhầm là mất dữ liệu.** Primary có record nhưng read replica chưa hiển thị.

*Gợi ý:* Kiểm tra commit position/replication lag và consistency guarantee. Không restore hoặc promote chỉ vì replica chậm.

**Tình huống D — Unauthorized mutation.** Một service account sửa object ngoài tenant.

*Gợi ý:* Security/Privacy escalation, preserve access/audit evidence, xác định scope/propagation và containment credential theo authority.

**Tình huống E — Queue redelivery.** Một consumer xử lý message nhiều lần sau restart.

*Gợi ý:* Phân biệt delivery count với side effect; kiểm tra idempotency, deduplication, transaction boundary và logical IDs.

**Tình huống F — Report sai nhưng ledger đúng.** Consumer lag khiến projection thiếu event.

*Gợi ý:* Xác định source of record, pause export nếu cần, preserve offsets và reprocess có kiểm soát sau khi kiểm tra idempotency.

**Tình huống G — Backup có thể chứa corruption.** Mutation sai bắt đầu từ hôm qua nhưng backup mới nhất được tạo sáng nay.

*Gợi ý:* Tìm earliest plausible corruption, last known-good point, logs/PITR và backup độc lập; không mặc định bản mới nhất là tốt.

**Tình huống H — Repair có thể ghi đè write hợp lệ.** Restore database về trước lỗi nhưng nhiều transaction hợp lệ phát sinh sau đó.

*Gợi ý:* Lập kế hoạch capture/replay valid writes, cross-system consistency và approval trước restore.

**Tình huống I — Duplicate order nhưng payment chỉ capture một lần.**

*Gợi ý:* Phân loại duplicate object và financial side effect riêng; xác định canonical order và compensation theo business owner.

**Tình huống J — Một tenant bị sai timezone.** Backfill ghi đè timestamp trên một cohort.

*Gợi ý:* Quarantine job/cohort, xác định timezone semantics, tạo dry-run old→new và review mẫu trước repair.

**Tình huống K — Cache stale sau khi source đã sửa.**

*Gợi ý:* Xác minh source of record trước, sau đó xử lý cache invalidation/projection; không sửa source lần nữa chỉ để dashboard đổi.

**Tình huống L — Audit log thiếu.** Không rõ mutation do actor nào thực hiện.

*Gợi ý:* Preserve các nguồn độc lập như IAM, database audit, job history, access logs; kích hoạt Security nếu có trigger và ghi rõ attribution unknown.

**Tình huống M — Queue TTL sắp hết.** Consumer bị pause để bảo vệ dữ liệu, nhưng message có nguy cơ hết retention.

*Gợi ý:* Gọi IC/Data owner để quyết định ưu tiên; bảo toàn export/checkpoint nếu quy trình hỗ trợ, không replay tùy tiện.

**Tình huống N — API xanh nhưng invariant chưa đạt.** Error rate bình thường nhưng ledger totals vẫn lệch.

*Gợi ý:* Giữ integrity workstream/incident theo policy; API health không thay recovery gate business.

**Tình huống O — Backup account có dấu hiệu bị truy cập trái phép.**

*Gợi ý:* Security/Storage escalation; bảo toàn access audit, bảo vệ immutable/offsite copies và key access theo quy trình.

**Tình huống P — Một external partner đã nhận file sai.**

*Gợi ý:* Xác định file/version/recipient/time range, ngăn gửi tiếp, bảo toàn manifest/checksum và chuyển Comms/Legal/Privacy/Business owner theo policy trước khi thông báo.

## 25. Checklist ưu tiên bảo vệ dữ liệu

**Nhận diện và chuyển cấp**

- [ ] Đã mô tả object/data class và invariant có thể bị vi phạm.
- [ ] Phân biệt facts, hypotheses, unknowns và các trạng thái pending.
- [ ] Đã đánh giá financial, privacy, security, safety và regulatory risk.
- [ ] Đã gọi IC và Data/DB/Payment/Security owner theo trigger, không chờ root cause.

**Containment**

- [ ] Xác định mọi writer, consumer, job, retry và external mutation path liên quan.
- [ ] Containment có authority, owner, scope, stop condition và verification.
- [ ] Đã xem xét transaction in-flight, queue retention, side effects và shared dependencies.
- [ ] Không tự replay, restore, promote replica, sửa SQL hoặc revoke shared credential ngoài quyền.

**Evidence và backup**

- [ ] Audit/log/trace/offset/checkpoint/snapshot metadata được bảo toàn.
- [ ] Có evidence ID, capture time, owner và restricted location.
- [ ] Backup/replica được đánh giá về consistency, restore point, key và failure domain.
- [ ] Không xóa/overwrite bằng chứng hoặc bản sao có thể cần thiết.
- [ ] Secret/PII/payment data không bị đưa vào kênh không phù hợp.

**Scope và recovery**

- [ ] Scope theo tenant/object/partition/operation/time và downstream được ghi.
- [ ] System of record và business invariant có owner xác nhận.
- [ ] Repair/replay/restore/reconciliation có dry-run, review, approval và audit.
- [ ] Recovery kiểm tra technical, structural, business, downstream và durability.
- [ ] Unknowns có owner và next update; residual risk được ghi rõ.

## Ghi nhớ

**Khi nghi ngờ mất tính toàn vẹn, ưu tiên ngăn dữ liệu sai tiếp tục phát sinh và bảo vệ trạng thái có thể còn đúng.** Chuyển cấp sớm theo policy; xác định writer/consumer/job/retry và external side effects; chọn containment có thẩm quyền; bảo toàn audit, logs, checkpoints, snapshots và backup; sau đó mới chọn reconciliation, repair, replay, restore hoặc compensation.

Đừng xem timeout là thất bại chắc chắn, replica lag là mất dữ liệu, API xanh là dữ liệu đã đúng, hay backup mới nhất là bản tốt. Xác định system of record, business invariant, scope và downstream propagation; thực hiện repair có kiểm soát và xác minh bằng reconciliation. Một incident chỉ được xem là phục hồi khi các tiêu chí dữ liệu và business outcome trong phạm vi liên quan đã được chứng minh, không chỉ khi dịch vụ trả lời request trở lại.
