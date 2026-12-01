# Đối soát bản sao

Trong chương **Backup và bản sao** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **đối soát bản sao** (*data copy reconciliation*) là quá trình có kiểm soát nhằm xác định **những bản dữ liệu nào theo chính sách phải tồn tại, được phép tồn tại hoặc phải được xóa**, sau đó so sánh với **những bản sao thực tế có thể quan sát và kiểm chứng được** trong hệ thống. Mục tiêu không chỉ là xác nhận backup hoạt động, mà còn phát hiện bản thừa, bản thiếu, bản không có owner, sai classification, sai quyền truy cập, sai retention hoặc vẫn còn sau khi dữ liệu đã được xử lý xóa.

Một đơn hàng có thể được giữ trong database chính, read replica, bản backup, snapshot, object storage, search index, cache, log, data warehouse, môi trường test, file export, attachment và hệ thống đối tác. Nếu khách hàng được xử lý yêu cầu xóa hợp lệ, xóa một row ở database chính **không đảm bảo** các bản kia đã ngừng được phục vụ hoặc đã bị xóa theo chính sách. Ngược lại, backup hoặc chứng từ đang được giữ theo nghĩa vụ hợp lệ cũng không nên bị xóa chỉ vì pipeline đối soát phát hiện chúng “cũ”.

Bài này đặt hoạt động đối soát trong toàn bộ vòng đời mà module đề cập: **kiểm kê, phân loại, nhãn, C/I/A, purpose limitation, masking, giảm thu thập, hạn chế chia sẻ, retention, deletion và bảo vệ log, backup, test data**. Bài dùng mô hình kỹ thuật và thời hạn minh họa, **không áp đặt thời hạn lưu hay kết luận pháp lý chung** cho tất cả dữ liệu; data owner và các vai trò có thẩm quyền cần xác nhận các nghĩa vụ cụ thể.

> **Nguyên tắc:** Đối soát không phải “đếm xem có bao nhiêu file giống nhau”. Nó là việc so khớp **policy-desired state**, **observed state**, **danh tính/phiên bản của bản sao**, **nhãn và nghĩa vụ**, **bằng chứng kỹ thuật**, **độ tin cậy/giới hạn quan sát** và **kế hoạch khắc phục an toàn**. Không tìm thấy một bản sao qua một query bị thiếu quyền **không chứng minh bản đó đã được xóa**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **copy reconciliation**, backup integrity, restore test, data discovery, lineage, retention review và deletion verification.
2. Xây dựng sơ đồ bản sao cho **database replica, snapshot, backup, file export, cache, index, log, BI, object versions, test data và recipient-controlled copies**.
3. Xác định **authoritative sources**, policy version và desired state của từng record family/copy category.
4. Thiết kế **copy inventory, copy ledger và evidence metadata** đủ để so khớp mà không nhân bản raw payload.
5. Phân biệt **MISSING_EXPECTED, UNEXPECTED_COPY, VERSION_MISMATCH, LABEL_DRIFT, ACCESS_DRIFT, RETENTION_DRIFT, DELETION_PENDING, UNKNOWN** và trạng thái hợp lệ.
6. Hiểu hạn chế của **snapshots, immutable backups, object versioning, CDC lag, cache TTL, asynchronous replication và offline endpoints**.
7. Thiết kế đối soát dựa trên **data identity, scope, version/lineage, timestamp, digest, location, owner, classification và effective access**.
8. Áp dụng **retention, legal hold, correction, deletion tombstones** và chính sách restore không hồi sinh dữ liệu đã xóa hợp lệ.
9. Tạo **reconciliation plan**, kiểm soát destructive remediation, idempotency, retry, evidence và human review.
10. Viết ví dụ **SQL, YAML policy, Java/Spring Boot, pseudocode và Mermaid** mô tả pipeline.
11. Thiết kế chỉ số coverage, độ trễ, drift, restore test, kiểm thử bảo mật và tình huống ứng phó.
12. Báo cáo kết quả một cách trung thực, phân biệt bản đã kiểm chứng với bản **chưa quan sát được hoặc do bên nhận ngoài quyền quản trị**.

## 2. Khái niệm: bản sao và đối soát bản sao

Một **bản sao dữ liệu** là một biểu diễn có thể tồn tại độc lập hoặc được phục vụ từ một tài sản dữ liệu khác, ví dụ record trong replica, object snapshot, file CSV, index document, cache entry, lưu trữ của đối tác hoặc bản phục hồi. Không phải mọi biểu diễn đều có nội dung byte-identical: có bản raw, bản masked, aggregate, transformed, compressed, encrypted, pseudonymous hoặc chỉ chứa metadata.

**Đối soát bản sao** hỏi bốn câu:

- **Expected:** Theo nghiệp vụ và chính sách hiện hành, bản nào phải hoặc được phép tồn tại?
- **Observed:** Các hệ thống báo đang có những bản nào, ở phiên bản nào, dưới quyền và retention nào?
- **Difference:** Bản nào thừa/thiếu/sai và kết quả quan sát đáng tin đến mức nào?
- **Action:** Ai được phép sửa/xóa/khôi phục/giới hạn quyền, và làm sao xác minh kết quả?

### 2.1. Không mặc định nhiều bản sao là sai

Read replica có thể phục vụ availability; backup cần cho recovery; một hồ sơ đang hold có thể cần bảo toàn. Vấn đề là **bản sao có mục đích/owner/TTL/nhãn/quyền rõ không**, chứ không phải cứ có hơn một bản là vi phạm.

### 2.2. Không phải bản sao nào cũng giống bản gốc

Một daily aggregate có thể là output dẫn xuất, không chứa raw phone; nhưng vẫn có thể suy ngược ở nhóm nhỏ. Một HMAC ID có thể liên kết với dữ liệu cá nhân khi biết key. Cần theo dõi representation, lineage và khả năng tái nhận diện.

### 2.3. Đối soát là quá trình liên tục

Một lần scan có thể cho kết quả đúng lúc 09:00, nhưng 09:05 job mới tạo export hoặc replication chưa kịp cập nhật. Cần lịch, trigger, watermark và phân loại trạng thái chờ, không dựa vào một ảnh chụp như chân lý vĩnh viễn.

## 3. Khác biệt với backup, replication, inventory và deletion

| Hoạt động | Câu hỏi chính | Kết quả | Không đủ để kết luận |
|---|---|---|---|
| **Backup** | Có bản dữ liệu giúp khôi phục không? | Backup set/snapshot | Mọi bản sao đều đúng retention |
| **Restore test** | Có khôi phục đọc/sử dụng được không? | Evidence về recoverability | Không còn dữ liệu đã bị xóa hợp lệ |
| **Replication** | Có đồng bộ dữ liệu sang nơi khác không? | Replica state/lag | Replica có quyền/nhãn đúng |
| **Discovery** | Dữ liệu tồn tại ở đâu? | Candidate assets/copies | Có đầy đủ lineage và nghĩa vụ |
| **Copy inventory** | Những bản nào được ghi nhận? | Catalog/ledger | Registry phản ánh thực tế hoàn toàn |
| **Reconciliation** | Expected khác observed thế nào? | Diff + evidence + action | Một API thành công nghĩa mọi bản đều xong |
| **Deletion verification** | Bản có scope đã xóa/ngừng phục vụ thật chưa? | Actual outcome theo copy | Mọi bản không quan sát được đã xóa |
| **Retention review** | Bản còn căn cứ giữ bao lâu? | Schedule/hold/disposition decision | Vị trí lưu tự tạo quyền giữ |
| **DLP/content discovery** | Có nội dung nhạy cảm hoặc hành vi chia sẻ cần kiểm soát? | Finding/alert | Biết đủ mọi copy hoặc đã xóa |

### 3.1. Backup chạy xanh không thay đối soát

Một backup job thành công có thể chụp cả tệp export raw không còn purpose hoặc chứa record đã delete đang chờ rotation. Cần inventory scope, retention, restore gate và các bản không mong muốn.

### 3.2. Xóa source không làm bản sao biến mất tự động

Database delete có thể propagate tới read replicas theo thời gian, nhưng backup snapshot/CDC DLQ/BI extract hoặc local file có thể giữ bản cũ. Đối soát xác định phạm vi và trạng thái từng nơi.

### 3.3. Đối soát không tự cấp quyền xóa

Một hệ thống phát hiện bản thừa không nên lập tức xóa chứng cứ đang legal hold. Detection/diff và quyết định destructive remediation phải được phân quyền và kiểm soát riêng.

## 4. Tập hợp nơi tồn tại bản sao

| Bề mặt | Bản sao hoặc biểu diễn | Điều cần đối soát |
|---|---|---|
| Primary database | Bản ghi hiện hành và version lịch sử | Source version, policy, deletion state |
| Read replicas | Record replication | LSN/watermark, lag, ACL |
| Standby/failover | Dữ liệu phục hồi vận hành | Snapshot/role/permission state |
| PITR/WAL/archive logs | Thay đổi lịch sử | Recovery window và retention |
| Snapshot/backup | Dataset point-in-time | Object set, immutability, restore gate |
| Object storage | Raw/derived objects, versions, replicas | Buckets, versions, tags, retention |
| Search index | Documents, highlights, OCR text | Deletion/update propagation và ACL |
| Caches | Key-value, CDN, application response | TTL, invalidation, stale data |
| Data warehouse/BI | Snapshots/materialized views/exports | Lineage, field profile, copy owner |
| Events/queues | Payloads, replay log, DLQ | TTL, retention, consumer replay |
| Logs/APM | Raw request/response, traces | Logging minimization, log copies |
| Dev/test/CI | Database dump, fixtures, screenshots | Data sanitization, access/retention |
| Endpoint | Local download, synced files | Device management/observability limits |
| Collaboration/email | Attachments, shared links, versions | Recipients, permissions, holds |
| AI/ML | Prompts, context, vector indexes, eval data | Provider/derivative/retention scope |
| Partners/vendors | Received payloads, downstream processing | Contracts, statements, limits |

### 4.1. Backup có thể chứa nhiều bản sao của cùng dữ liệu

Full backup, incremental backup, differential, WAL/logs và remote replicas có cách phục hồi khác nhau. Một record có thể được tái dựng từ nhiều pieces; không được suy nó đã hết khỏi backup chỉ vì không xuất hiện trong một manifest đơn lẻ.

### 4.2. Dữ liệu tạm cũng là bản sao

Staging files, ETL spill, cached previews, error dumps và temporary restores có thể chứa raw. Nếu không có owner/TTL, chúng dễ tồn tại qua nhiều release.

### 4.3. Không quan sát được phải được ghi rõ

Một file đã tải về unmanaged laptop hoặc forward tới recipient ngoài tổ chức có thể không có telemetry. Đối soát cần trả **UNKNOWN/OUTSIDE_CONTROL**, không biến thiếu dữ liệu thành “không có bản sao”.

## 5. Authoritative sources và nguồn sự thật cho đối soát

Không có một nguồn duy nhất biết mọi bản sao. Nên định nghĩa **nguồn có thẩm quyền theo loại sự thật**:

| Loại sự thật | Nguồn điển hình |
|---|---|
| Business state và record identity | Hệ thống nguồn nghiệp vụ/transaction |
| Purpose và retention schedule | Data owner, approved governance registry |
| Classification/C/I/A/obligation | Data catalog và label registry đã phê duyệt |
| Actor/tenant/group/assignment | IAM và domain authorization service |
| Deletion/correction/hold state | Registry/workflow có thẩm quyền |
| Backup sets và restore points | Backup control plane, manifest và repository evidence |
| Object/version existence | Storage provider inventory/API có quyền kiểm tra |
| Replica lag và sync progress | Database/replication metrics và watermarks |
| Search/index copy | Index catalog và query kiểm chứng có scope |
| Export và recipients | Export registry, download/share audit |
| External received copies | Partner contract/case, receipt/attestation |
| Actual deletion/retrieval outcome | Provider-specific verifications và audit |

### 5.1. Registry không tự là hiện thực

Export registry có thể ghi DELETE_REQUESTED trong khi blob còn nguyên. Storage inventory có thể trễ; kiểm tra cần xem thời gian và chất lượng evidence.

### 5.2. Không để client input định nghĩa mục đích

Caller không thể gửi purpose="AUDIT" để tự hợp thức hóa một bản sao đang sai scope. Policy resolution phải từ nguồn phê duyệt, actor verification và workflow/case.

### 5.3. Định nghĩa priority của dữ liệu mâu thuẫn

Nếu catalog bảo Confidential nhưng object metadata Public, **không tự downgrade** theo tag của bucket. Tạo LABEL_DRIFT và xử lý quyền bảo thủ trong lúc review. Nếu deletion registry báo Disposed nhưng backup có thể restore record, giữ trạng thái chưa hoàn tất về phục vụ/restore guard.

## 6. Desired state, observed state và reconciliation finding

**Desired state** là trạng thái chính sách cho một copy hoặc loại bản sao trong một khoảng thời gian. **Observed state** là kết quả các nguồn kiểm tra đã trả.

| Desired | Observed | Finding có thể xảy ra |
|---|---|---|
| Required backup exists | Có backup hợp lệ, verify được | IN_SYNC |
| Required backup exists | Không thấy backup, observation complete | MISSING_EXPECTED |
| Required backup exists | Scanner không có quyền/timeout | UNVERIFIED/UNKNOWN, chưa kết luận mất |
| No extra export after expiry | Vẫn có file ngoài hold | UNEXPECTED_COPY / RETENTION_DRIFT |
| Copy must be deleted | Object còn readable theo scope | DELETION_NOT_PROPAGATED |
| Copy must be deleted | Delete API accepted, chưa verify | DELETION_PENDING |
| Copy permitted with Restricted label | Tag Public và ACL rộng | LABEL_DRIFT + ACCESS_DRIFT |
| Replica should match source version | LSN chưa bắt kịp | REPLICATION_LAG_WITHIN_OR_OUTSIDE_BUDGET |
| Copy must be retained on hold | Object mất | MISSING_HELD_EVIDENCE / INCIDENT |
| Copy was corrected | Downstream còn version cũ | STALE_COPY |
| Copy must be restricted to one tenant | Group external xem được | ACCESS_DRIFT |
| Copy may be disposed | Provider WORM lock còn hiệu lực | RETENTION_LOCK_REVIEW |
| Recipient must confirm deletion | Không có response | PENDING_EXTERNAL_CONFIRMATION |

### 6.1. Desired có thể là range hoặc constraint

Không nhất thiết một record phải có chính xác ba bản sao. Chính sách có thể yêu cầu “có đủ replica để đáp ứng RPO/RTO”, “không có raw export vượt TTL” hoặc “mọi active copies đều có owner/label/ACL”. Dùng constraints chứ không chỉ đếm.

### 6.2. Observation có freshness

Một inventory scan từ tuần trước không nên chứng minh bản đang tồn tại hôm nay. Mỗi observation có observedAt, scanCoverage, connectorHealth, sourceVersion/watermark và confidence.

### 6.3. Chưa đồng bộ không luôn là vi phạm

Async replication có grace window. Khi replica lag nhưng trong approved budget, có thể là PENDING_CONVERGENCE; vượt budget là DRIFT và escalation theo RPO/impact. Không dùng fixed sleep rồi kết luận đồng bộ.

## 7. Vòng đời của một copy trong reconciliation

~~~mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Expected: policy resolved
    Expected --> Observed: discovery evidence
    Expected --> Unknown: scanner partial/unavailable
    Observed --> InSync: identity + policy + integrity match
    Observed --> Drifted: mismatch or forbidden copy
    Drifted --> Triage: assign owner and severity
    Unknown --> Triage: review coverage / retry
    Triage --> RemediationPlanned: authorized change
    RemediationPlanned --> Remediating: safe action
    Remediating --> VerificationPending: provider action applied
    VerificationPending --> InSync: reobserve + validate
    VerificationPending --> Drifted: failed/partial
    InSync --> Expected: next trigger / periodic recon
    InSync --> DispositionPending: legitimate retention expiry
    DispositionPending --> DisposedVerified: all in-scope evidence
    DispositionPending --> Held: approved scoped hold
    Held --> DispositionPending: release + reevaluate
    DisposedVerified --> [*]
~~~

### 7.1. Copy state và job state phải tách

Một reconciliation run có thể COMPLETED_WITH_FINDINGS trong khi nhiều copies vẫn DRIFTED hoặc PENDING_DELETE. Không báo hệ thống clean chỉ vì batch job chạy xong.

### 7.2. Không xoá finding khi có retry

Nếu scanner timeout rồi chạy lại, giữ record lịch sử/timeline và trạng thái hiện hành theo audit policy; không xóa mất dấu vì một lần query mới trả no-match.

### 7.3. Khi bị hold

Một copy có hold hợp lệ có thể ở trạng thái Held, nhưng vẫn phải được phân loại, kiểm soát quyền, kiểm tra integrity và hạn lưu khi release. Hold không tự là tình trạng kỹ thuật hoàn hảo.

## 8. Thiết kế copy inventory và ledger

Một ledger cần mô tả bản sao, nguồn, phiên bản, trạng thái và bằng chứng mà **không lưu raw business payload**.

~~~json
{
  "copyRef": "COPY-SYNTHETIC-2048",
  "sourceAssetRef": "orders",
  "sourceRecordRef": "OPAQUE-ORDER-REF",
  "sourceVersion": "record-v17",
  "copyCategory": "OBJECT_BACKUP_VERSION",
  "locationRef": "CONTROLLED-OBJECT-REF",
  "copyVersionRef": "OPAQUE-VERSION-ID",
  "parentCopyRef": "COPY-SYNTHETIC-ROOT",
  "representation": "ENCRYPTED_FULL_BACKUP",
  "classification": {
    "effectiveLabel": "CONFIDENTIAL",
    "compartment": "APPROVED_ORDER_RECOVERY",
    "labelPolicyVersion": "label-v4"
  },
  "lifecycle": {
    "purposeRef": "APPROVED_RECOVERY",
    "retentionRuleRef": "BACKUP-SCHEDULE-APPROVED",
    "holdRefs": [],
    "deletionState": "ACTIVE",
    "restoreGateRequired": true
  },
  "security": {
    "accessPolicyRef": "BACKUP-RESTRICTED-OPS",
    "keyPolicyRef": "MANAGED-BACKUP-KEY"
  },
  "observation": {
    "status": "OBSERVED",
    "observedAt": "2026-11-30T08:00:00Z",
    "connectorRef": "APPROVED-STORAGE-RECONCILER",
    "coverage": "VERSION_METADATA_VERIFIED",
    "integrityRef": "CONTROLLED-DIGEST-EVIDENCE"
  }
}
~~~

### 8.1. Logical identity khác storage identity

Một recordRef là business identity. Cùng record có thể xuất hiện trong một ZIP snapshot, 20 WAL segments, một data mart aggregate hoặc object version. Không coi string file key là danh tính dữ liệu duy nhất.

### 8.2. Không dùng raw identifiers làm khóa registry

Phone/email/order notes trong object key, metric label hoặc ledger query là bản sao mới. Dùng opaque IDs và mapping có quyền; bản thân recordRef cũng cần kiểm soát vì vẫn có thể liên kết.

### 8.3. Record-level lineage không phải lúc nào có trong backup

Một full database snapshot có thể không lập danh sách từng record vì chi phí/quyền. Ledger có thể ghi phạm vi dataset/partition/time và **capability để phục hồi**, kết hợp deletion tombstones và restore gate. Không tự nói một backup không chứa một cá nhân khi chưa có kỹ thuật xác minh phù hợp.

### 8.4. Một record có thể có nhiều versions

Không đếm nhầm version của một object thành bản independent nếu mục tiêu là recovery copies; cũng không bỏ qua noncurrent versions khi mục tiêu là deletion. Xác định rõ unit of comparison cho từng policy.

## 9. Danh tính bản sao: version, digest, lineage và representation

Để đối soát chính xác cần trả lời: hai references có cùng nội dung, cùng nguồn, cùng business meaning hay chỉ trùng tên?

### 9.1. Không dùng tên file làm chứng cứ duy nhất

File backup-orders-2026.zip có thể bị overwrite, đổi region hoặc chứa snapshot khác. Cần object/version ID, manifestRef, source version, tạo lúc nào, storage inventory và digest/size nếu phù hợp.

### 9.2. Content hash có giới hạn

Hash bytes trùng nhau gợi ý content byte-identical; khác hash không chắc khác thông tin vì compression/encryption/serialization đổi. Hash không chứng minh approved purpose/retention và không tự là proof deletion.

### 9.3. Encryption/deduplication

Backup deduplicated chunks có thể phục vụ nhiều snapshots. Xóa một backup reference không chắc xóa ngay các chunks vì các restore points khác còn tham chiếu. Đối soát phải dựa vào provider backup semantics và reference inventory.

### 9.4. Partial extracts

Một export chỉ có 5 field và 100 records không thể so byte-to-byte với source toàn bảng. Cần match **scope, projection, business key, counts/manifest, transform version**.

### 9.5. Không coi hash phone là identifier vô danh

Hash của miền giá trị nhỏ có thể bị brute-force/link. Để đối soát subject-level copies có thể cần controlled matching trong trusted zone, nhưng không nên phát hash raw ra metrics hoặc nhiều downstream systems.

## 10. Kiến trúc tổng thể của reconciliation pipeline

~~~mermaid
flowchart TD
    A["Data inventory + authoritative source events"] --> D["Expected-state builder"]
    B["Approved classification / C-I-A / purpose"] --> D
    C["Retention, holds and deletion registry"] --> D
    E["Backup + object + DB + index inventories"] --> F["Observed-state collectors"]
    G["Export, endpoint and partner evidence"] --> F
    H["Connector health + scan coverage"] --> F
    D --> I["Identity/version/lineage matching"]
    F --> I
    I --> J["Diff engine + evidence confidence"]
    J --> K{"Match / drift / unknown?"}
    K -->|Match| L["In-sync with timestamp"]
    K -->|Drift| M["Owner triage + approved remediation plan"]
    K -->|Unknown| N["Retry / access review / coverage gap"]
    M --> O["Scoped action: restrict, refresh, delete, restore"]
    O --> P["Reobserve and verify actual outcome"]
    P --> J
    J --> Q["Minimal audit, metrics and trend"]
~~~

### 10.1. Không chuyển raw data vào diff engine nếu không cần

Nhiều đối soát có thể dùng object metadata, manifests, versions, counts, ACL, classification tags, source event refs và digests. Chỉ đọc raw fields trong workflow được phê duyệt, đúng scope và trong vùng tin cậy.

### 10.2. Connector là một trust boundary

Connector tới backup vault hoặc third-party SaaS có thể có quyền rộng. Quản lý workload identity, mTLS/API credentials, least privilege, rate limits, telemetry và logs. Không cho người chạy reconciliation xem raw mọi bản chỉ để đếm.

### 10.3. Diff chưa phải quyết định sửa

Một finding UNEXPECTED_COPY cần xem purpose, hold, retention và copy owner. **Tự xóa** chỉ phù hợp những trường hợp được policy phê duyệt rõ, có bảo vệ và bằng chứng.

## 11. Phạm vi và độ sâu đối soát

Không mọi hệ thống đều hỗ trợ record-level reconciliation giống nhau.

| Mức | Có thể xác minh | Giới hạn |
|---|---|---|
| **Location-level** | Bucket/volume/table tồn tại | Không biết record bên trong |
| **Dataset-level** | Backup set/partition/manifest | Không biết mọi record cụ thể |
| **Object-version-level** | Exact object versions và metadata | Không biết raw content có đúng |
| **Record-level** | RecordRefs/versions được quản lý | Tốn cost, privacy và quyền |
| **Field-level** | Sensitive fields/projection | Cần trusted schema/content |
| **Recipient-level** | File đã gửi/nhận và confirmation | Bản ngoài quản lý chưa chắc biết |
| **Restore-level** | Có thể khôi phục và reapply deletion | Không tự chứng minh hiện tại hoàn hảo |

### 11.1. Chọn mức tương ứng rủi ro

Một backup dùng để DR có thể cần dataset-level integrity + restore tests; một file chứa credential bị xuất sai cần copy-level/recipient-level triage sâu hơn. Không quét mọi byte production thường xuyên nếu không phục vụ mục đích.

### 11.2. Coverage cũng là dữ liệu

Ghi scanner ability (format support, archive depth, permissions, API pagination, delta lag, time window). Nếu quan sát chỉ 60% objects, không xuất kết luận 100% copies in sync.

### 11.3. Không trộn sampled và full results

Một sample không thấy phone trong backup không chứng minh toàn backup không có phone. Tách sampling_scope và full_coverage trong report.

## 12. Expected-state policy: cần tồn tại, được phép và bị cấm

Desired state không luôn là binary present/absent. Có thể định nghĩa theo copy class.

### 12.1. Required copies

- Backup set cần tồn tại đủ restore points theo recovery policy.
- Read replica/failover theo topology đã duyệt.
- Hồ sơ đang legal hold được bảo toàn đúng phạm vi.
- Chứng từ nghiệp vụ có retention obligation.

### 12.2. Permitted copies

- Export tạm với TTL/recipient rõ.
- Cache có thời gian ngắn và invalidation.
- BI aggregate sau classification/inference review.
- Synthetic/test copy không chứa raw ngoài scope.

### 12.3. Forbidden or expired copies

- Debug dump raw sau khi purpose kết thúc.
- File export ngoài approved recipient.
- Test database chứa production secrets không được phép.
- Link Public/anyone-with-link tới restricted records.
- Raw cache đã hết retention.
- Search index phục vụ record đã được xóa hợp lệ.

### 12.4. Required and forbidden có thể cùng tồn tại theo scope

Một immutable backup có thể được phép giữ theo rotation trong khi bản raw ở serving index phải xóa ngay. Cùng một subject có trạng thái khác giữa storage tiers; **restore gate** phải bảo đảm bản đã được xử lý xóa không tái xuất khi snapshot cũ phục hồi.

## 13. Classification, C/I/A và obligation tags trong đối soát

Đối soát cần xem **mức bảo vệ có được duy trì ở bản sao không**, ngoài sự hiện diện của bytes.

### 13.1. Confidentiality drift

Một snapshot nguồn Restricted bị copy vào bucket Internal có ACL rộng. Object tồn tại đúng nhưng **ACCESS_DRIFT/LABEL_DRIFT** nghiêm trọng.

### 13.2. Integrity drift

Một file backup có manifest nhưng checksum không khớp, thiếu chunk hoặc không parse được schema. Bản sao có thể không phục hồi đúng ngay cả khi object tồn tại.

### 13.3. Availability drift

Replica không đạt lag budget, backup thiếu restore point, key không thể truy xuất hay cold tier không đáp ứng RTO. Data tồn tại nhưng không có nghĩa khả dụng theo policy.

### 13.4. Obligation drift

Export ở đối tác vượt retention, hold chưa release, data copied sang region chưa duyệt, hoặc bản test raw không còn purpose. Không thể quyết định chỉ bằng classification label.

### 13.5. Nhãn nguồn không tự bị hạ

Nếu label missing trên bản copy hoặc scanner no-match, không tự coi Public. Reconcile provenance và effective label qua approved catalog, xử lý Unknown theo baseline bảo thủ.

## 14. IAM, effective ACL và dữ liệu nằm đúng nơi nhưng sai quyền

Một copy có thể có đúng checksum và TTL nhưng được share rộng.

### 14.1. Những quyền cần kiểm tra

- Bucket/object IAM và access policies.
- Shared links, anonymous access, direct grants.
- Inherited folder/group permissions.
- Nested groups và guest/external identities.
- Service-account access và API credentials.
- Signed URL hoặc access token còn hiệu lực.
- Endpoint local filesystem ACL khi quản lý được.
- Data warehouse/table/view grants.
- Restore/replay role và break-glass scope.

### 14.2. Deny của current viewer không đủ kiểm tra deletion

Một người không có quyền đọc object sẽ thấy 403/404; điều đó không chứng minh bản đã xóa. Verification đòi connector có quyền kiểm tra trạng thái **mà vẫn không cần đọc raw nếu không cần**.

### 14.3. Quyền admin vận hành khác quyền dữ liệu

Backup operator có thể quản lý job/recovery mà không được xem mọi hồ sơ khách. Dùng separation of duties và controlled break-glass, audit theo scope, không đồng nhất backup-admin với business-reader.

## 15. Backup set reconciliation

Backup thường có full/incremental/differential/transaction logs, metadata, encryption keys và restore chains. Đối soát phải xem **khả năng phục hồi có điều kiện**, không chỉ số tệp.

### 15.1. Checkpoints

- Backup schedule và actual completed runs.
- Backup set ID, source snapshot/LSN và consistency.
- Chain dependencies: full + incremental + logs.
- Storage location, region, durability/redundancy.
- Digest/manifest/chunk references và integrity.
- Encryption key status/recoverability.
- Retention/lock, expired sets, orphan chunks.
- Recovery scope, RPO/RTO và restore test evidence.
- Dữ liệu có trạng thái deletion/hold hiện hành khi restore.

### 15.2. Có backup nhưng không restore được

Một full backup có thể tồn tại nhưng incremental chain bị thiếu, KMS key bị xóa hoặc database schema không tương thích. Finding phù hợp có thể là BACKUP_UNRESTORABLE dù file hiện diện.

### 15.3. Không dùng bản backup làm nơi query dữ liệu quá hạn

Khi backup tồn tại chỉ vì recovery/rotation theo policy, nó không nên trở thành nguồn phục vụ thông thường cho những records đã hết quyền sử dụng. Restore gate, ACL và processing restrictions là trọng tâm.

### 15.4. RPO/RTO không tự có giá trị từ số backup

RPO đo mức dữ liệu có thể mất theo recovery point, RTO đo khoảng thời gian khôi phục. Cần kiểm thử end-to-end theo yêu cầu đã duyệt; “có backup mỗi ngày” không tự chứng minh cả hai đạt.

## 16. Snapshot và object versions

Một tệp có thể có nhiều versions, delete markers, noncurrent versions, replicas và locks. Cần version-aware enumeration.

### 16.1. Delete marker không tự xóa noncurrent versions

Với một số object storage, lệnh xóa key có thể chỉ tạo delete marker khiến file ẩn khỏi listing thông thường, trong khi versions cũ còn. Đối soát phải dùng inventory/version APIs phù hợp và đủ quyền.

### 16.2. Snapshot references và dedup chunks

Nhiều restore points có thể dùng chung blocks/chunks. Xóa một snapshot không chứng minh mọi bytes chứa record đã biến mất, vì các snapshots khác còn tham chiếu. Cần dùng lifecycle semantics và kiểm tra của backup platform.

### 16.3. WORM/Object Lock

Immutability có thể là yêu cầu hợp lệ cho hồ sơ hoặc backup nhưng cũng cản xóa. Desired state cần chỉ rõ retention/hold scope, authority và release review. Không bypass locks chỉ để tạo bảng đối soát “xanh”.

### 16.4. Snapshot từ nhiều môi trường

Một bản snapshot production được restore sang staging/test có thể nằm ngoài inventory ban đầu. Reconciliation cần theo dõi event restore/new instance và policy về data sanitization, TTL và người được truy cập.

## 17. Read replica, CDC, message queues và eventual consistency

Đối soát theo kiểu so hai bảng ngay lập tức sẽ tạo false positive khi replication async.

### 17.1. Replication watermark

Ghi source commit version/LSN, replica applied watermark, observedAt và approved lag budget. Một mismatch trong khi replica chưa bắt kịp có thể là PENDING_CONVERGENCE; vượt budget hoặc stuck là DRIFT.

### 17.2. Deletion/tombstone propagation

Nếu source đã xóa một record, replica/CDC sink cần nhận deletion event hoặc mechanism tương đương. Một consumer bỏ qua tombstone, transform thành insert-only hoặc replay sai có thể hồi sinh record.

### 17.3. DLQ và retry payloads

Một message bị lỗi có thể nằm lâu trong DLQ với raw personal data. Message broker retention có thể khác DB; đối soát inventory các queues/topics quan trọng, DLQ TTL và lý do lưu.

### 17.4. Dual writes và consistency

Nếu app ghi DB và data lake trong hai transaction khác nhau, một luồng có thể nhận update còn bên kia không. Cần outbox/event idempotency/saga hoặc reconciliation theo per-system capabilities, không giả định đồng bộ nguyên tử.

### 17.5. Reprocessing dữ liệu lịch sử

Khi replay CDC hoặc event logs để rebuild index, phải áp current deletion/retention/label policies, không phục vụ dữ liệu đã được xử lý xóa chỉ vì event INSERT cũ còn trong log.

## 18. Search index, cache và các bản sao dẫn xuất

Một ứng dụng có thể xóa primary row nhưng search index vẫn trả snippet, hoặc cache vẫn chứa response raw.

### 18.1. Search index

Đối soát theo documentRef/version/sourceRef, label, tenant ACL, content provenance và deletion state. Một search index có thể còn previous version/segment, vì vậy cần phân biệt **khả năng serving** và **physical storage lifecycle** theo cơ chế index.

### 18.2. Application và CDN caches

Kiểm tra TTL, invalidation event, cache key scope, replication, edge purge và stale-while-revalidate behavior. Một purge API accepted không chắc mọi edge đã xử lý.

### 18.3. Thumbnails/OCR/previews

Preview có thể chứa raw text từ PDF, ảnh giấy tờ hoặc contact details. Xóa file gốc không tự xóa OCR extraction và thumbnail. Theo dõi derivativeCopyRef và cleanup.

### 18.4. State phải được đo ở đúng thời điểm

Một cache đã nhận invalidation nhưng chưa hết stale window có thể vẫn phục vụ dữ liệu. Test actual responses theo controlled principal và visibility, không chỉ nhìn queue acknowledgement.

### 18.5. Index có thể chứa dữ liệu đã được mask ở UI

Nếu backend indexing lưu raw phone rồi UI che bằng CSS, chỉ nhìn UI không phát hiện. Reconciliation phải biết **representation** thực của index và quyền truy vấn.

## 19. File export, tải xuống, email và collaboration

Một bản export được tạo đúng lúc nhưng lưu quá hạn hoặc chuyển cho người nhận sai vẫn là bản sao không phù hợp.

### 19.1. Export registry và download events

Một export nên có exportRef, sourceAssetRef/recordScopeRef, fieldProfileRef, classification, approvedPurpose, recipients, file/object versions, createdAt/expiresAt và copy links. Đối soát với object storage, download grants, cloud drive và hệ thống email quản lý khi được phép.

### 19.2. Revoke link không xóa file đã tải

Signed URL hết hạn, ACL revoke hoặc xóa một blob chỉ giới hạn khả năng truy cập mới và những bytes trong scope. Local Downloads, forwarded attachments hoặc partner copies có thể tồn tại, cần ghi trạng thái UNKNOWN/PENDING_EXTERNAL nếu không có evidence.

### 19.3. Managed cloud drive

Các bản thường có file ID, previous versions, inherited folder ACL, guest recipients, sync clients, recycle bin, preview caches. Xóa vào trash không tự là physical erasure; kiểm tra provider semantics và holds.

### 19.4. BI reports và workbook

Một workbook có thể chứa hidden sheet, pivot cache, cached query results. Một báo cáo tổng hợp có thể còn rủi ro small-group inference. Đừng chỉ đối soát nguồn và tên workbook; xem output representation/field profile và lineage.

### 19.5. Export đúng mục đích nhưng quá hạn

Một CSV được phép gửi hôm qua vẫn có thể là UNEXPECTED_COPY sau purpose completion nếu TTL đã hết và không có approved hold. Reconciliation phải đọc retention rule hiện hành chứ không chỉ nhãn Sensitive.

## 20. Logs, observability, test và môi trường phụ

Một copy inventory chỉ liệt kê primary/backup có thể bỏ sót nhiều bản raw do debugging.

### 20.1. Logs và tracing

Phát hiện request/response bodies, SQL bind values, crash dumps, APM traces, metrics labels và session replay chứa raw contact/secret. Nếu logging code tạo dữ liệu thừa, sửa tại nguồn; cleanup log cũ theo scope/retention.

### 20.2. CI/CD và test artifacts

Pipeline có thể tạo database dump, test report, screenshot, fixture, build artifact hoặc container layer chứa production data. Reconcile theo environment owner, expiration, access grants, artifact registry và approved use-case.

### 20.3. Synthetic không đồng nghĩa dữ liệu gốc đã xóa

Một test dataset được tạo bằng biến đổi production có thể vẫn còn linkability. Không tự coi anonymized; cần privacy/inference review và data lineage. Synthetic được tạo độc lập có profile rủi ro khác nhưng cũng có lifecycle quản lý.

### 20.4. Quarantine và detector evidence

DLP/scanner có thể copy full attachment sang incident queue hoặc quarantine store. Đối soát cả nơi chứa evidence và retention của nó; mục đích an ninh không phải giấy phép lưu raw vô hạn.

### 20.5. Debug export mới phát sinh khi khắc phục

Khi đang điều tra lỗi reconciliation, không yêu cầu nhân viên sao full database vào laptop hoặc chat để “đối chiếu nhanh”. Dùng manifest, counts, controlled refs và inspection trong trusted boundary.

## 21. AI/RAG, embeddings và bản sao do model workflow tạo

Data đi qua AI có thể tồn tại ở context snapshots, prompts, provider logs, RAG chunks, vector stores và evaluation datasets.

### 21.1. Data lineage trong RAG

Từ sourceDocumentRef → chunkRef → vector index entry → retrieval result → prompt payload → provider endpoint. Đối soát cần xem labels, tenant/ACL và deletion propagation theo bản sao đã quản lý, không chỉ tồn tại source PDF.

### 21.2. Không mặc định embeddings vô danh

Vector và identifiers có thể giữ thông tin liên kết. Nếu source subject bị xử lý deletion theo policy, index/metadata có thể phải rebuild hoặc xóa, tùy phương pháp và nghĩa vụ.

### 21.3. Provider scope là một ranh giới

Một uploaded file bị xóa qua provider API có thể không đồng nghĩa logs/training/evaluation artifacts đều biến mất. Dựa vào khả năng và điều khoản thực đã đánh giá; ghi verified vs provider-reported vs unknown.

### 21.4. Restore vector index có thể tái hiện dữ liệu cũ

Nếu rebuild từ snapshot trước deletion, cần kiểm tra deletion registry/tombstones và current ACL/labels trước khi index được phục vụ. Áp policy tại cả ingestion và retrieval.

### 21.5. Cách giảm reconciliation cost là giảm dữ liệu đưa ra AI

ACL trước RAG retrieval, minimal context trước model call, log redaction và approved provider scope làm ít bản sao cần đối soát hơn.

## 22. Recipient-controlled copies và giới hạn kỹ thuật

Khi dữ liệu ra bên ngoài phạm vi sở hữu, đối soát không thể kiểm tra như một bucket nội bộ.

### 22.1. Recipient ledger

Một receipt nên liên kết eventRef, exportRef, recipient identity/tenant, purpose, file schema/version, approved fields, share channel, retention obligation, copy/forward constraints nếu có, deletion requestRef và confirmation evidence.

### 22.2. Các mức chứng cứ

- SEND_CONFIRMED: đã phát.
- DELIVERY_ACKNOWLEDGED: đầu nhận báo nhận.
- RECIPIENT_REPORTED_PRESENT: bên nhận khai đang giữ.
- DELETION_REQUESTED: đã yêu cầu.
- RECIPIENT_REPORTED_DELETED: bên nhận báo xóa theo scope.
- TECHNICALLY_VERIFIED: có cơ chế xác minh phù hợp trên scope cụ thể.
- UNKNOWN_DOWNSTREAM: không rõ bản forward/subprocessor.

Không xem recipient acknowledgment là chứng minh physical erasure ở mọi hệ thống.

### 22.3. Retention của recipient có thể độc lập

Một đối tác có thể cần giữ chứng từ theo nghĩa vụ hợp lệ riêng. Không tự yêu cầu phá hủy mọi bản trái authority. Cần đánh giá contracts/obligations, hạn chế xử lý và review.

### 22.4. Ngoài phạm vi không có nghĩa bỏ khỏi báo cáo

Unknown copies cần owner, limitation, next action và risk statement. Không biến các trường hợp khó thành danh sách không có findings.

## 23. Retention reconciliation: đồng hồ và event trigger

Retention quyết định các bản sao được giữ trong bao lâu cho một purpose/record family. **Storage lifecycle tự động không thay approved retention schedule.**

### 23.1. Những mốc phải ghi

- Record family và purpose.
- Retention trigger: case closed, transaction reconciled, account terminated hoặc event được duyệt.
- TriggerTime chính xác với timezone và nguồn.
- Duration hoặc điều kiện disposition.
- Policy version tại thời điểm tạo và effective rules khi xử lý.
- Hold/exception refs và owner.
- Expiry/nextReviewAt và actual disposal state.

### 23.2. Cùng record, retention khác nhau theo copy

Một order record có thể còn nghĩa vụ đối soát, nhưng raw support export và debug log đã hết purpose. Đối soát ở **copy category/representation**, không áp một ngày hết hạn cho tất cả.

### 23.3. Missing retention rule

Nếu một bản sao không có owner hoặc retention rule, không tự lấy “vĩnh viễn” hay “xóa ngay”. Chuyển REVIEW_REQUIRED, hạn chế access theo policy và có SLA để quyết định.

### 23.4. Trigger đến trễ

Hệ thống có thể nhận case-closed event muộn. Đồng hồ phải dựa vào business event đã kiểm chứng, không chỉ message ingestion time; xử lý reprocessing/idempotency và timezones.

### 23.5. Xung đột nghĩa vụ

Không đơn giản lấy ngày hạn lớn nhất cho mọi bản khi có legal hold/deletion rights và purpose limitations. Data owner cùng thẩm quyền phù hợp xác minh scope và cách xử lý.

## 24. Deletion reconciliation: phát hiện bản còn và ngăn hồi sinh

Một bản đã được xử lý xóa ở source có thể vẫn nằm trong backups/snapshots. Reconciliation phải nhìn **trạng thái sử dụng và khả năng phục vụ**, đồng thời trung thực về lưu vật lý theo policy và nền tảng.

### 24.1. Ba lớp trạng thái

1. **Business/source state:** record đã được sửa/xóa/hạn chế xử lý theo workflow được xác minh.
2. **Serving/derived state:** search, cache, BI, API, export có còn phục vụ raw hay không.
3. **Recovery/backup state:** backup còn chứa phiên bản lịch sử đến khi rotation/hold; restore có ngăn tái phát hành bản đã xóa không?

### 24.2. Tombstone/deletion registry

Một deletion registry có thể lưu opaque recordRef, version/caseRef, effectiveDeletionAt, policyVersion, subject scope, disposition state và minimal audit. Khi phục hồi/replay, phải áp registry trước khi cho consumers đọc.

### 24.3. Không tự coi backup chứa bytes là vi phạm luôn

Trong một số chính sách được phê duyệt, immutable backups có rotation và access restrictions; không thể sửa từng record an toàn. Reconciliation đánh giá **đúng nghĩa vụ, không phục vụ ngoài scope và thời hạn rotation**, không bịa yêu cầu xóa vật lý tức thì ở mọi backup.

### 24.4. Nhưng backup không là kho giữ trá hình

Không lấy dữ liệu đã hết purpose từ backup ra phục vụ nghiệp vụ mới. Restore gate, IAM và disclosure restrictions vẫn cần có hiệu lực.

### 24.5. Deleted không đồng nghĩa purged

Một logical delete marker, object delete marker, database tombstone hoặc UI removal khác physical erasure. Evidence nên ghi đúng method/status, copy versions và nghĩa vụ/giới hạn còn lại.

## 25. Legal hold và bảo vệ hồ sơ phải giữ

Hold được duyệt có thể tạm ngưng disposition cho đúng records/copies trong một case cụ thể.

### 25.1. Hold metadata

~~~yaml
hold_ref: HOLD-DEMO-2048
case_ref: CONTROLLED-CASE
status: illustrative_pending_approval
requester_role: authorized_case_counsel
scope:
  source_asset: orders
  record_refs: [OPAQUE-ORDER-REF]
  copy_categories: [approved_evidence_archive]
  derived_copies: require_review
effective_from: null
review_at: null
approved_by: null
access_profile: scoped_evidence_review
release_requires_review: true
~~~

Ví dụ này **chưa là hold có hiệu lực**, vì chưa có approval/effective timestamp.

### 25.2. Missing held copy là sự cố khác unwanted copy

Nếu hồ sơ cần bảo toàn đã mất hoặc checksum hỏng, reconciliation phải ưu tiên integrity/availability và incident, không tự mừng vì “ít bản sao hơn”.

### 25.3. Hold không mở quyền

Một admin storage có thể quản lý keys/backup mà không được đọc raw case evidence. Hold chỉ điều chỉnh disposition trong scope; việc truy xuất cần authorization riêng.

### 25.4. Khi release hold

Recompute expiration theo schedule và obligations còn lại, rồi disposition có thẩm quyền. Một held copy đã quá hạn có thể cần xóa thay vì trở về Active vĩnh viễn.

## 26. Restore/replay gate: không biến backup thành nguồn sống lại dữ liệu

Restoring từ snapshot cũ có thể hồi sinh records đã xóa hoặc quyền đã thu hồi. Đây là **control bắt buộc cần kiểm thử**.

### 26.1. Quy trình khôi phục có kiểm soát

~~~mermaid
flowchart TD
    A["Approved restore request"] --> B["Verify archive/backup integrity + keys"]
    B --> C["Restore into isolated quarantine zone"]
    C --> D["Load current deletion/correction registry"]
    D --> E["Reapply current classification/obligations"]
    E --> F["Reapply tenant/record/field IAM and ACL"]
    F --> G["Filter/omit deleted or no-longer-allowed records"]
    G --> H["Rebuild indexes/caches with current rules"]
    H --> I["Synthetic/controlled verification"]
    I --> J{"No unauthorized resurrection?"}
    J -->|No| K["Contain, investigate, fix"]
    J -->|Yes| L["Approve serving exposure"]
    L --> M["Audit + temporary-copy cleanup"]
~~~

### 26.2. Current policy là nguồn quyết định

ACL từ snapshot cũ có thể cấp quyền cho người đã offboard. Reapply verified current IAM/ABAC và field policies trước phục vụ.

### 26.3. Dữ liệu đã sửa không được quay về giá trị sai

Correction registry/authoritative record version phải được áp trong restore hoặc xử lý bằng controlled remediation; không silently overwrite nguồn hiện hành bằng bản cũ.

### 26.4. Quarantine restore tạo bản sao mới

Restore rehearsal có thể tạo raw temp database, indices và logs. Cần owner, TTL, security, cleanup và tracking. Test RTO/RPO không được biến thành rò dữ liệu test.

### 26.5. Tombstone ledger cũng cần phục hồi

Nếu deletion registry bị mất trong DR, snapshot cũ có thể mở lại dữ liệu. Thiết kế high-availability/recovery cho deletion state và thứ tự restore đúng.

## 27. Thuật toán đối soát: normalization → match → diff → triage

Đối soát cần kết hợp quan sát từ nhiều connectors có format và độ trễ khác nhau.

### 27.1. Chuẩn hóa

Đưa mỗi observed item về logical assetRef, copyRef/version, copyCategory, locationRef, source watermark/time, label/ACL/retention/hold, current state và evidence. Không đổi raw data thành plaintext ở mọi nơi để tiện so sánh.

### 27.2. Matching có kiểm soát

Dùng exact references khi có; dùng manifest/lineage mapping cho snapshot/derived copies; dùng content digest chỉ khi các bên cùng representation/canonicalization. Không match bằng file name hoặc hash phone một cách tùy tiện.

### 27.3. Diff theo nhóm

| Nhóm | Điều kiện tổng quát | Bước tiếp |
|---|---|---|
| PRESENT_AND_COMPLIANT | Expected, observed và obligations phù hợp | Mark in sync với thời điểm |
| MISSING_EXPECTED | Required absent, scan complete | Triage recovery/integrity |
| UNEXPECTED_COPY | Observed không có approved purpose | Contain và review disposition |
| STALE_VERSION | Copy chưa nhận correction/deletion mới | Refresh/purge/rebuild |
| LABEL_DRIFT | Copy label thấp hơn trusted source | Restrict access, review |
| ACCESS_DRIFT | Effective readers rộng hơn permitted | Revoke/restrict theo quyền |
| RETENTION_DRIFT | Past approved expiry/no hold | Plan delete |
| BACKUP_CHAIN_GAP | Missing dependency/restore point | DR remediation |
| INTEGRITY_MISMATCH | Digest/manifest/schema mismatch | Quarantine/investigate |
| PENDING_CONVERGENCE | Lag trong budget | Follow-up theo watermark |
| UNKNOWN_COVERAGE | Scan timeout/permission denied | Retry/owner escalation |
| HELD | Approved hold đang hiệu lực | Preserve/review controls |

### 27.4. Không tự xóa khi mismatch cao

Một object không có trong catalog có thể là orphan cần cleanup hoặc chứng từ hold chưa đăng ký. Đối soát gắn owner/risk; destructive actions phải có authority và kiểm tra live state.

### 27.5. Báo hiệu lực theo thời gian

Một finding có detectedAt, expectedSnapshotAt, observedAt, scanner freshness và resolvedAt. Không gán InSync vô thời hạn.

## 28. SQL: schema ledger và observation minh họa

DDL giả định dùng SQL phổ biến; production cần type/timestamps theo DB, constraints, indexes, tenant-scoped authorization, encryption và migration được kiểm tra.

~~~sql
CREATE TABLE governed_copy_ledger (
    copy_ref             VARCHAR(160) PRIMARY KEY,
    tenant_ref           VARCHAR(160) NOT NULL,
    source_asset_ref     VARCHAR(200) NOT NULL,
    source_record_ref    VARCHAR(200),
    source_version_ref   VARCHAR(120),
    parent_copy_ref     VARCHAR(160),
    copy_category       VARCHAR(100) NOT NULL,
    location_ref        VARCHAR(240) NOT NULL,
    copy_version_ref    VARCHAR(200),
    representation      VARCHAR(100) NOT NULL,
    effective_label     VARCHAR(80) NOT NULL,
    purpose_ref         VARCHAR(180) NOT NULL,
    retention_rule_ref  VARCHAR(180) NOT NULL,
    current_state       VARCHAR(80) NOT NULL,
    policy_version      VARCHAR(100) NOT NULL
);

CREATE TABLE observed_copy_state (
    observation_ref     VARCHAR(160) PRIMARY KEY,
    copy_ref            VARCHAR(160) NOT NULL,
    tenant_ref          VARCHAR(160) NOT NULL,
    scan_run_ref        VARCHAR(160) NOT NULL,
    observed_at         TIMESTAMP NOT NULL,
    coverage_state      VARCHAR(80) NOT NULL,
    observed_state      VARCHAR(80) NOT NULL,
    observed_label      VARCHAR(80),
    observed_acl_ref    VARCHAR(180),
    observed_version    VARCHAR(200),
    evidence_ref        VARCHAR(180),
    FOREIGN KEY (copy_ref)
      REFERENCES governed_copy_ledger(copy_ref)
);

CREATE TABLE reconciliation_findings (
    finding_ref        VARCHAR(160) PRIMARY KEY,
    copy_ref           VARCHAR(160) NOT NULL,
    tenant_ref         VARCHAR(160) NOT NULL,
    run_ref            VARCHAR(160) NOT NULL,
    discrepancy_type   VARCHAR(100) NOT NULL,
    confidence_state   VARCHAR(80) NOT NULL,
    owner_role         VARCHAR(100) NOT NULL,
    resolution_state   VARCHAR(80) NOT NULL,
    evidence_ref       VARCHAR(180)
);
~~~

### 28.1. Không chỉ dùng bảng observed với FK tới ledger

Schema trên giúp minh họa known-copy observations; nhưng **unexpected/orphan copy chưa có ledger entry** không thể ghi nếu FK bắt buộc. Production cần một **discovered_unregistered_copies** staging/inventory table riêng, rồi review và map trước khi thêm ledger. Nếu bỏ bước này sẽ bỏ sót loại drift quan trọng nhất.

### 28.2. State theo phiên và scan run

Một copy có thể có hàng trăm observations. Query đối soát nên chọn observation gần nhất của scan run đã hoàn tất, **không join toàn lịch sử** rồi đếm nhầm copies.

### 28.3. Không lưu payload raw

Các bảng chỉ chứa opaque refs, categories, policy versions và evidence refs. Metadata vẫn có thể linkable; phân quyền, audit và retention của ledger cũng cần thiết kế.

### 28.4. Tenant ref phải đáng tin

Quyền trên ledger phải dùng verified tenant scope và server authorization, không tự cho người gọi SELECT/DELETE theo tenant_ref bất kỳ.

## 29. SQL: so desired và observed theo bản mới nhất

Ví dụ minh họa chọn observation mới nhất cho một reconciliation run đã được xác minh complete. Cần phân biệt FULLY_OBSERVED, PARTIAL và TIMEOUT.

~~~sql
WITH ranked_observations AS (
    SELECT
        o.copy_ref,
        o.tenant_ref,
        o.observed_state,
        o.coverage_state,
        o.observed_label,
        o.observed_version,
        o.observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY o.tenant_ref, o.copy_ref
            ORDER BY o.observed_at DESC, o.observation_ref DESC
        ) AS rn
    FROM observed_copy_state o
    WHERE o.tenant_ref = :verified_tenant_ref
      AND o.scan_run_ref = :approved_scan_run_ref
)
SELECT
    l.copy_ref,
    l.copy_category,
    l.current_state AS expected_state,
    o.observed_state,
    o.coverage_state,
    CASE
      WHEN o.copy_ref IS NULL
        THEN 'NOT_OBSERVED_IN_THIS_RUN'
      WHEN o.coverage_state <> 'FULLY_OBSERVED'
        THEN 'UNKNOWN_COVERAGE'
      WHEN l.current_state = 'REQUIRED'
           AND o.observed_state = 'ABSENT_VERIFIED'
        THEN 'MISSING_EXPECTED'
      WHEN l.current_state = 'DISPOSED'
           AND o.observed_state = 'PRESENT'
        THEN 'DELETION_NOT_PROPAGATED'
      WHEN l.effective_label <> o.observed_label
        THEN 'LABEL_REVIEW_REQUIRED'
      ELSE 'REVIEW_OTHER_CONSTRAINTS'
    END AS initial_finding
FROM governed_copy_ledger l
LEFT JOIN ranked_observations o
  ON l.tenant_ref = o.tenant_ref
 AND l.copy_ref = o.copy_ref
 AND o.rn = 1
WHERE l.tenant_ref = :verified_tenant_ref;
~~~

### 29.1. Không coi NULL = bản vắng

Không có observation trong run có thể do scanner không đi qua vùng đó. Kết quả phải là NOT_OBSERVED, cần xem scanner coverage trước khi gọi MISSING_EXPECTED.

### 29.2. Cần check theo policy constraints ngoài SQL này

Ví dụ chỉ so label bằng chuỗi sẽ không hiểu classification taxonomy, compartments hoặc fields. Kiểm tra actual effective ACL, retention/hold và permitted location tại policy engine trước kết luận.

### 29.3. Unexpected copies không xuất hiện trong LEFT JOIN từ ledger

Phải đối chiếu thêm observed unregistered staging và lập finding UNEXPECTED_COPY; không chỉ dùng bảng known ledger làm nguồn duy nhất.

### 29.4. Cẩn thận với scan run chưa kết thúc

Một run PARTIAL hoặc async connector chưa đồng bộ có thể bỏ nhiều rows; không tạo Missing findings từ đó. Nên có scan_run status/coverage watermark và completeness check.

## 30. SQL: phát hiện bản sao không đăng ký và lag

Giả sử staging lưu những objects đã được scanner khám phá nhưng chưa map vào approved ledger.

~~~sql
SELECT
    u.discovery_ref,
    u.tenant_ref,
    u.location_category,
    u.discovery_run_ref,
    u.observed_at
FROM discovered_unregistered_copies u
WHERE u.tenant_ref = :verified_tenant_ref
  AND u.discovery_run_ref = :completed_discovery_run_ref
  AND NOT EXISTS (
      SELECT 1
      FROM governed_copy_ledger l
      WHERE l.tenant_ref = u.tenant_ref
        AND l.location_ref = u.controlled_location_ref
        AND l.copy_version_ref = u.copy_version_ref
  );
~~~

### 30.1. LocationRef phải canonical và version-aware

Một URI có alias hoặc cùng object key khác version. Nếu chỉ so string, có thể nhầm orphan với known copy. Cần canonicalization theo provider và region, không bỏ tenant/container scope.

### 30.2. Không mở quyền đọc raw qua dashboard

Query trả IDs/metadata về assets mới phát hiện. Việc mở actual file cần review; không hiện phone/email trong tên key nếu metadata bẩn, nên sanitize display.

### 30.3. RPO/lag metrics

Một query hoặc API monitoring riêng có thể so source LSN với replica LSN và alert khi vượt approved budget. Không đánh đồng LSN numeric với timestamp cho mọi engine; dùng native replication status của DB.

## 31. YAML: policy-as-code đối soát bản sao

Cấu hình này **là mẫu thiết kế minh họa**, không phải cú pháp của một backup product hay file INFO YAML của bài học. Các giá trị retention/RPO/RTO phải tham chiếu lịch/số liệu được duyệt, không bịa.

~~~yaml
policy_id: COPY-RECONCILIATION-ILLUSTRATIVE
version: 1
status: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

governance:
  accountable_data_owner_role: order_data_owner
  steward_role: data_inventory_steward
  reconciliation_operator_role: secure_copy_reconciler
  security_review_role: data_security
  privacy_legal_review: when_applicable
  independent_approval_for:
    - deleting_held_or_required_records
    - cross_tenant_bulk_disposition
    - changing_backup_retention
    - overriding_source_classification

scope:
  source_assets:
    - orders
    - approved_support_evidence
  copy_categories:
    - primary_records
    - database_replicas
    - backups_and_snapshots
    - object_versions_and_replicas
    - cache_and_search_indexes
    - managed_exports
    - approved_bi_derivatives
    - managed_test_data
    - event_logs_and_dlq
    - known_partner_copies
  unknown_destinations: RECORD_COVERAGE_GAP
  raw_content_scan: only_if_scoped_and_approved

sources_of_truth:
  identity: verified_iam
  source_state: approved_business_record_service
  classification: approved_catalog
  retention: approved_retention_schedule
  holds: authorized_hold_registry
  deletion: trusted_deletion_registry
  expected_backup_topology: approved_recovery_plan

observations:
  require:
    - connector_identity
    - scan_run_ref
    - scan_scope
    - observed_at
    - coverage_state
    - copy_location_ref
    - version_or_manifest_ref_when_available
    - actual_access_profile
    - actual_retention_state
  freshness_policy: configured_per_copy_category
  no_observation_means_absent: false
  partial_scan_means_clean: false

match:
  use_controlled_logical_identity: true
  require_tenant_and_copy_category: true
  include_version_and_lineage: true
  hash_does_not_prove_deletion: true
  distinguish_full_vs_derived_representation: true
  record_unmatched_discoveries: true

drift_categories:
  - MISSING_EXPECTED
  - UNEXPECTED_COPY
  - STALE_VERSION
  - LABEL_DRIFT
  - ACCESS_DRIFT
  - RETENTION_DRIFT
  - DELETION_NOT_PROPAGATED
  - BACKUP_CHAIN_GAP
  - INTEGRITY_MISMATCH
  - REPLICATION_LAG
  - UNKNOWN_COVERAGE
  - HELD_FOR_REVIEW

remediation:
  always_recheck_current_policy_before_destructive_action: true
  deny_unapproved_cross_tenant_scope: true
  preserve_authorized_holds: true
  allow_low_risk_auto_repair_only_when_preapproved: true
  unknown_evidence_requires_owner_review: true
  verify_actual_provider_outcomes: true
  idempotent_per_copy_actions: true
  record_limitations_and_pending_external_copies: true

restore:
  isolate_before_serving: true
  reapply_current_iam_and_labels: true
  apply_deletion_and_correction_registry: true
  prevent_deleted_record_resurrection: true
  verify_temp_copy_cleanup: true

evidence:
  include:
    - run_ref
    - copy_ref
    - policy_version
    - expected_and_observed_state
    - coverage_state
    - detector_or_connector_ref
    - actual_outcome
    - controlled_evidence_ref
  raw_payload_in_normal_logs: false
  raw_contact_in_metric_labels: false
  retention_rule_ref: approved_reconciliation_evidence_schedule

review_triggers:
  - new_storage_or_backup_provider
  - data_label_or_purpose_changed
  - schema_or_copy_category_changed
  - new_vendor_or_recipient
  - new_replication_or_restore_topology
  - legal_hold_or_deletion_update
  - incident_or_unexpected_copy
  - sustained_connector_coverage_gap
~~~

### 31.1. Configuration không tự tạo kiểm chứng

Phải mapping YAML sang real connectors, IAM, policy versions, observations, provider APIs và tests. Không suy rằng một policy đã khai báo “version_aware” nghĩa version scan thực đã đủ quyền.

### 31.2. Có owner cho Unknown

Unknown không được giữ mãi mà không xử lý. Mỗi unknown gap có owner, reason, next attempt/escalation và thời hạn review theo risk, không biến “không biết” thành “đã đối soát”.

### 31.3. Không tự auto delete mọi orphan

Một orphan object có thể là hồ sơ evidence có hold, hoặc catalog sync failed. Auto-remediation destructive chỉ được áp cho scope rõ, risk/authority đã được phê duyệt và current policy recheck.

## 32. Java/Spring Boot: contracts cho reconciliation

Các kiểu sau là **mô hình minh họa**, không phải SDK cụ thể và chưa có integration với storage/backup provider.

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedReconciler(
    String workloadRef,
    String authorizedTenantRef,
    String purposeRef
) {}

public record CopyIdentity(
    String sourceAssetRef,
    String sourceRecordRef,
    String copyRef,
    String copyVersionRef
) {}

public record DesiredCopy(
    CopyIdentity identity,
    String category,
    String desiredState,
    String approvedLabel,
    String retentionRuleRef,
    String policyVersion
) {}

public record ObservedCopy(
    CopyIdentity identity,
    String observedState,
    String actualLabel,
    String actualAccessRef,
    String coverageState,
    String evidenceRef,
    Instant observedAt
) {}

public enum DriftType {
    IN_SYNC,
    MISSING_EXPECTED,
    DELETION_NOT_PROPAGATED,
    LABEL_DRIFT,
    ACCESS_REVIEW_REQUIRED,
    UNKNOWN_COVERAGE,
    UNEXPECTED_COPY,
    REVIEW_REQUIRED
}

public record CopyFinding(
    CopyIdentity identity,
    DriftType type,
    String policyVersion,
    String evidenceRef
) {}

public record ReconciliationReport(
    String runRef,
    List<CopyFinding> findings,
    boolean scanComplete
) {}
~~~

### 32.1. CopyIdentity không nên chứa raw phone/email

Dùng refs opaque có quyền, còn mapping subject cần đặt ở service riêng. Hash của một phone không tự là anonymous hoặc đủ chống liên kết.

### 32.2. desiredState là policy-resolved

Đừng cho request truyền desiredState=DISPOSED để hệ thống tự xóa. Policy engine phải xác minh lifecycle, hold, source và user/workload authority.

### 32.3. Chỉ có Java record chưa tạo quyền

VerifiedReconciler phải do trusted authentication tạo, không từ JSON client truyền thẳng. Đồng thời DB/storage connectors phải thực thi tenant/copy scope ở runtime.

## 33. Java/Spring Boot: service tạo findings an toàn

Service minh họa **so desired và observed theo một run đã xác minh**, không xóa bản sao hoặc khôi phục dữ liệu một cách tự động.

~~~java
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class CopyReconciliationService {
    private final CopyReconciliationAuthorizer authorization;
    private final DesiredCopyRegistry desiredRegistry;
    private final CopyObservationGateway observationGateway;
    private final SafeReconciliationAudit audit;

    public CopyReconciliationService(
        CopyReconciliationAuthorizer authorization,
        DesiredCopyRegistry desiredRegistry,
        CopyObservationGateway observationGateway,
        SafeReconciliationAudit audit
    ) {
        this.authorization = authorization;
        this.desiredRegistry = desiredRegistry;
        this.observationGateway = observationGateway;
        this.audit = audit;
    }

    public ReconciliationReport reconcile(
        VerifiedReconciler actor,
        String runRef
    ) {
        authorization.requireApprovedRun(actor, runRef);

        List<DesiredCopy> desired =
            desiredRegistry.loadWithinTenant(
                actor.authorizedTenantRef(), runRef
            );

        List<ObservedCopy> observed =
            observationGateway.loadVerifiedRunObservations(
                actor.authorizedTenantRef(), runRef
            );

        boolean complete =
            observationGateway.runCoverageIsComplete(runRef);

        List<CopyFinding> findings = new ArrayList<>();

        for (DesiredCopy expected : desired) {
            ObservedCopy seen =
                observationGateway.findExactCopyVersion(
                    observed, expected.identity()
                );

            if (seen == null) {
                // No observation does not prove physical absence.
                findings.add(new CopyFinding(
                    expected.identity(),
                    DriftType.UNKNOWN_COVERAGE,
                    expected.policyVersion(),
                    null
                ));
                continue;
            }

            if (!"FULLY_OBSERVED".equals(seen.coverageState())) {
                findings.add(new CopyFinding(
                    expected.identity(),
                    DriftType.UNKNOWN_COVERAGE,
                    expected.policyVersion(),
                    seen.evidenceRef()
                ));
                continue;
            }

            DriftType state = resolveInitialDrift(expected, seen);
            findings.add(new CopyFinding(
                expected.identity(),
                state,
                expected.policyVersion(),
                seen.evidenceRef()
            ));
        }

        // Unexpected/unregistered discoveries must be handled
        // by a separate observation-to-ledger reverse join.
        // Not modeled in the loop above.
        audit.recordSummaryMetadataOnly(runRef, findings.size(), complete);

        return new ReconciliationReport(runRef, findings, complete);
    }

    private DriftType resolveInitialDrift(
        DesiredCopy d, ObservedCopy o
    ) {
        if ("REQUIRED".equals(d.desiredState())
            && "ABSENT_VERIFIED".equals(o.observedState())) {
            return DriftType.MISSING_EXPECTED;
        }
        if ("DISPOSED".equals(d.desiredState())
            && "PRESENT".equals(o.observedState())) {
            return DriftType.DELETION_NOT_PROPAGATED;
        }
        if (!d.approvedLabel().equals(o.actualLabel())) {
            return DriftType.LABEL_DRIFT;
        }
        return DriftType.REVIEW_REQUIRED;
    }
}

interface CopyReconciliationAuthorizer {
    void requireApprovedRun(VerifiedReconciler actor, String runRef);
}

interface DesiredCopyRegistry {
    List<DesiredCopy> loadWithinTenant(
        String tenantRef, String runRef
    );
}

interface CopyObservationGateway {
    List<ObservedCopy> loadVerifiedRunObservations(
        String tenantRef, String runRef
    );

    boolean runCoverageIsComplete(String runRef);

    ObservedCopy findExactCopyVersion(
        List<ObservedCopy> observed, CopyIdentity id
    );
}

interface SafeReconciliationAudit {
    void recordSummaryMetadataOnly(
        String runRef, int candidateCount, boolean fullCoverage
    );
}
~~~

### 33.1. Giới hạn của code

- Không giải quyết đầy đủ policy combining, effective ACL, retention, hold, labels taxonomy hoặc ownership.
- Không thực hiện observed-only reverse join để tìm unexpected copies; production **phải có bước đó**.
- Trả REVIEW_REQUIRED cho nhiều trường hợp để tránh tự tuyên bố IN_SYNC từ vài field.
- Không mô tả pagination/streaming, timeout, stale scan, batching hoặc atomicity.
- Không triển khai destructive remediation.
- Chưa xử lý missing expected ở cấp dataset khi scan complete nhưng không có item: cần coverage proof đủ theo phạm vi.

### 33.2. Không phải mọi mismatch đều lập tức xóa

Nếu một backup required bị thiếu, hành động có thể là tạo backup/recovery. Nếu version sai do lag, chờ/recheck trong approved window; nếu label sai thì hạn quyền/reclassify. Remediation theo type và authority.

### 33.3. Khi muốn kết luận IN_SYNC

Phải xác minh đầy đủ constraints của loại copy, gồm version/integrity, actual access, retention, location, purpose và coverage. Code chưa làm đầy đủ, nên cố ý không trả IN_SYNC.

## 34. Pseudocode reconciliation theo phạm vi và bằng chứng

Một cách thiết kế tổng thể là tách bốn bước: **tập expected**, **tập observed**, **diff có nhận thức về coverage**, **plan khắc phục được phê duyệt**.

~~~text
function reconcileCopies(request):
    actor = identity.verifyReconciler(request.workload)
    policy = policyRegistry.loadApproved(request.policyVersion)

    if not authorization.canReconcile(
        actor, request.assetScope, request.purpose
    ):
        return DENIED

    run = runRegistry.startIdempotentRun({
        scope: request.assetScope,
        policyVersion: policy.version,
        startedBy: actor.workloadRef
    })

    desired = expectedStateBuilder.resolve({
        assetScope: request.assetScope,
        currentLabels: catalog.currentLabels(),
        currentRetention: retentionRegistry.currentRules(),
        effectiveHolds: holdRegistry.currentHolds(),
        deletionState: deletionRegistry.currentTombstones(),
        backupTopology: recoveryPlan.requiredCopies()
    })

    observations = []
    for connector in approvedConnectorsFor(request.assetScope):
        observation = connector.scanMetadataWithLimits({
            scope: request.assetScope,
            timeout: policy.scanTimeout,
            dataMinimization: true
        })

        observations.add({
            connectorRef: connector.id,
            coverageState: observation.coverage,
            scanWatermark: observation.watermark,
            observedAt: observation.time,
            observedCopyRefs: observation.controlledRefs,
            failures: observation.errorCategories
        })

    normalized = normalizeAndDeduplicate(observations)
    matches = compareDesiredWithObserved({
        desired, normalized,
        requireVersion: true,
        respectLagBudget: true,
        noObservationMeansDeleted: false
    })

    findings = []
    for item in matches:
        finding = classifyDifferenceWithEvidence(item)
        findings.add(finding)

        if finding.isHighRisk():
            containmentQueue.routeToAuthorizedOwner(finding)

        if finding.requiresDestructiveAction():
            remediationPlanner.requireCurrentHoldAndOwnerReview(
                finding
            )

    // Reverse join catches observed copies without a registry entry.
    findings.addAll(
        detectUnregisteredCopies(normalized, desired)
    )

    safeLedger.storeFindingsMetadataOnly(run.ref, findings)
    metrics.recordAggregateCoverage(run.ref, normalized)
    runRegistry.completeWithCoverageAndLimitations(
        run.ref, findings, observations
    )

    return REPORT_WITH_GROUNDED_FINDINGS_AND_UNCERTAINTY
~~~

### 34.1. Tập desired không phải dữ liệu “nguyên vẹn mọi lúc”

Retention, hold hoặc deletion state có thể thay đổi ngay khi run đang chạy. Lưu policy snapshot/version và **revalidate current state trước destructive remediation**. Không dùng snapshot cũ của policy như quyền xóa vĩnh viễn.

### 34.2. Collectors không nên xuất raw

Metadata-first giảm rủi ro. Khi cần deep validation hoặc content matching, dùng workflow riêng có quyền, resource bounds, no-raw-logging và evidence refs.

### 34.3. Unexpected copies cần reverse matching

Nếu thuật toán chỉ duyệt entries trong desired registry, những file test/export vô chủ không bao giờ xuất hiện. Phải có discovery-based observations rồi so ngược lại.

### 34.4. Run completion không chứng minh compliance

Một run có thể hoàn tất với 20 findings, 5 unknown connectors và 2 pending hold reviews. Trạng thái của run và trạng thái của copies là hai lớp khác nhau.

## 35. Scheduling, watermarks và eventual consistency

Không phải mọi copy cần đối soát với cùng tần suất. Chọn lịch theo **mức tác động, tốc độ thay đổi, mục đích và độ tin cậy quan sát**.

### 35.1. Các kiểu trigger

- **Event-driven:** new export, dataset replication enabled, label raised, access grant changed, deletion event, hold release, restore, partner transmission.
- **Scheduled:** scan backup inventory, validate retention, checksum/manifest reconciliation, review temp files và expired artifacts.
- **Risk-based:** deep scan nơi có Unknown, lỗi điều tra hoặc sensitivity cao.
- **On-demand controlled:** data owner/incident requester phê duyệt một phạm vi.
- **Post-change:** cloud migration, new storage tier, schema/format đổi hoặc connector upgrade.

### 35.2. Không so những snapshot có thời điểm không nhất quán

Nếu source state đọc ở 10:00 còn replica observation là 09:55, mismatch có thể do delay. Định nghĩa comparisonWindow/sourceWatermark và trạng thái PENDING_CONVERGENCE cho trường hợp trong approved lag budget.

### 35.3. Khi đã vượt lag budget

Nếu replica không bắt kịp quá ngưỡng đã duyệt, tạo DRIFT/availability risk. Không cộng vô hạn thời gian grace chỉ để dashboard luôn xanh.

### 35.4. Observation TTL

Một scan “In sync” từ tuần trước không chứng minh hôm nay. Có observedAt, expiry/freshness class, last healthy scan và next review. Một connector bị mất quyền phải gây coverage alert.

### 35.5. Incremental reconciliation và full baseline

Delta events giúp nhanh nhưng có thể mất do queue/connector gaps; cần full baseline hoặc periodic independent inventory phù hợp để phát hiện drift không quan sát được bởi CDC.

## 36. Remediation playbook theo loại drift

Một engine có thể phát hiện sai lệch nhưng **không được chọn hành động phá hủy một cách tùy tiện**.

| Finding | Hành động đề xuất | Điều kiện trước khi làm |
|---|---|---|
| Required backup missing | Kiểm tra chain, tạo backup/restore plan | Recovery owner, RPO/RTO impact |
| Backup corrupt | Quarantine evidence, verify alternate copies | Không tự xóa bản cuối cùng |
| Unexpected raw test copy | Hạn quyền, review deletion | Data owner, hold, current policy |
| Label lower than source | Thu hẹp access, sửa tag/provenance | Label authority và downstream review |
| ACL too broad | Revoke unauthorized grants | Verify business recipients và actual ACL |
| Replica stale within budget | Follow-up theo watermark | Approved convergence window |
| Replica stale beyond budget | Escalate replication issue | Availability/integrity owner |
| Expired file still present | Plan disposition | Retention/hold per copy |
| Deleted source still served by index | Block serving, remove/rebuild index | Current deletion state |
| Object version retained under legal hold | Preserve/review scope | Hold authority và review date |
| Unknown external copy | Contact custodian, report limitation | Recipient mapping, evidence |
| Scanner permission denied | Repair access least-privilege | Không mở raw access đại trà |
| Manifest mismatch | Quarantine, reconcile source | Không ghi InSync chỉ từ hash |
| Restoration resurrected deleted data | Contain restored environment | Tombstone/current IAM reapply |

### 36.1. Ưu tiên containment khi có rò dữ liệu

Nếu có cloud bucket public chứa raw Restricted, việc chờ đối soát đầy đủ mọi byte có thể kéo dài exposure. Tùy authority và incident policy, ưu tiên thu hẹp ACL/share nhanh, sau đó mới hoàn thiện inventory, deletion plan và evidence.

### 36.2. Auto-remediation chỉ cho scope rõ

Một cache key đã hết TTL có policy tự xóa có thể xử lý tự động. Xóa final backup copy, WORM evidence, cross-tenant data hoặc source record có nghĩa vụ giữ cần approval và safety checks cao hơn.

### 36.3. Không rollback bằng tạo lại bản raw trái policy

Nếu đã xóa được một export không hợp lệ nhưng downstream index cleanup lỗi, đừng khôi phục export để đồng bộ trạng thái. Tiếp tục xử lý phần chưa xong theo idempotent workflow.

### 36.4. Owner và review deadlines

Mỗi finding cần owner, severity, detectedAt, nextAction, reviewDeadline, actualStatus, evidenceRef và reason nếu không thể xử lý. Không để Unknown hay Hold trở thành nơi ẩn công việc mãi mãi.

## 37. Chất lượng bằng chứng và mức độ tin cậy

Đối soát dựa vào observations có thể sai do **thiếu quyền, API lỗi, stale inventory, partial scan hoặc semantics của provider**.

### 37.1. Evidence tiers

| Loại | Ví dụ | Giá trị |
|---|---|---|
| DECLARED | Catalog tự khai copy tồn tại | Tín hiệu, chưa xác minh actual |
| API_OBSERVED | Provider list objects/versions | Có hiện diện trong scope API ở thời điểm đó |
| MANIFEST_VERIFIED | Object/backup manifest đã kiểm tra | Có chứng cứ integrity/scope hơn |
| RESTORE_TESTED | Restore và kiểm tra dữ liệu/sơ đồ thành công | Chứng cứ recoverability theo test scope |
| DELETION_REQUESTED | Delete job accepted | Chưa xác minh đã xóa |
| DELETION_VERIFIED | Exact version/copy được xác minh theo provider semantics | Kết quả cho scope đó |
| RECIPIENT_REPORTED | Bên nhận báo trạng thái | Không độc lập xác minh toàn bộ |
| PARTIAL/UNKNOWN | Connector không đầy đủ | Không kết luận có/không |

### 37.2. NotFound không tự có nghĩa Deleted

Một 404 có thể là wrong bucket/region, object key khác version, permission filtering hoặc API behavior. Cần xác minh đúng location/version và capability của connector.

### 37.3. Bằng chứng không cần full payload

Store runRef, copyRef, snapshot/manifest ID, policy version, actual state, provenance, observedAt, connector status và controlled evidence refs. Raw contact/credentials trong case hoặc logs gây rò dữ liệu mới.

### 37.4. Bằng chứng cũng có retention

Ledger, metrics, findings và incident files cần owner, label, ACL và retention/delete policy. Không giữ toàn bộ dữ liệu khách trong một “audit archive” chỉ để có kết quả đối soát.

## 38. Vận hành bảo mật và failure isolation

Đối soát cần quyền metadata rộng để biết những nơi có bản, nhưng không mặc định cần **đọc raw toàn hệ thống**.

### 38.1. Least privilege

- Workload identity scoped theo asset/tenant/connector.
- Discovery/read-metadata riêng với read-payload/delete.
- Scoped service accounts với rotation và audit.
- Separation of duties giữa operator, data owner, deletion approver và key custodian.
- Không đưa tokens/secret/object paths nhạy cảm vào log hoặc URL.
- Quyền tamper-resistant với reconciliation evidence nếu cần chứng cứ.

### 38.2. Kết quả quét không thể tùy tiện mở quyền truy cập

Một nhân viên xem dashboard reconciliation không tự có quyền click mở raw file Restricted. Controlled evidenceRef phải đi qua IAM/ABAC ở source hoặc vault.

### 38.3. Bảo vệ khi connector compromise

Connector bị chiếm quyền có thể trả false healthy, tạo copy mới hoặc xóa ngoài scope nếu quyền quá rộng. Dùng independent observations, scoped credentials, rate limits, separation of read/delete và alerts cho policy drift.

### 38.4. Destructive action cần current-state check

Một hold hoặc legal obligation có thể xuất hiện giữa thời điểm phát hiện và remediation. Trước DELETE phải re-evaluate source authority, hold, retention, version và copy scope, dùng locks/CAS khi phù hợp.

### 38.5. Không scan production bằng dump sang laptop

Để đối chiếu một backup, không cần tự tạo thêm raw copy ngoài managed zone. Sử dụng controlled restore tests, metadata manifests, field-projected samples và secure disposal của temporary environments.

## 39. Performance, chi phí và khả năng mở rộng

Reconciliation có thể đọc hàng tỷ object metadata, lấy ACL của nhiều providers và so nhiều partitions. Cần tối ưu nhưng không đánh đổi tính đúng.

### 39.1. Strategy theo mức chi tiết

1. Scan catalog và storage inventory.
2. So dataset-level/partition-level expected counts/versions.
3. Drill-down các partitions có drift.
4. So object-version-level tại vùng rủi ro.
5. Chỉ đọc payload/field nếu cần và được phép.
6. Quarantine/remediate/reverify.
7. Lưu evidence tối thiểu và có retention.

### 39.2. Không chỉ đối soát bằng COUNT

Số object bằng nhau có thể che thiếu một bản và thừa một bản khác. Kết hợp identity/version/reference và policy constraints, không xem equal counts là đồng bộ.

### 39.3. Cost contributors

- Storage listing requests/API quotas.
- Delta/scan compute, parser/manifest checks.
- Deep restore/retrieval từ cold tier.
- Cross-region egress và backup rehydration.
- Catalog/ledger storage.
- Audit, legal hold review và incident handling.
- Monitoring collectors/agents.

Chi phí phải dựa trên thông số/giá thực ở thời điểm triển khai, không đặt fixed giá trong kiến trúc minh họa.

### 39.4. Sampling có giới hạn rõ

Sample có thể đánh giá chất lượng data và phát hiện xu hướng, không chứng minh tất cả copies absent. Ghi sampled percentage, sampling method, confidence và phần chưa được inspect.

### 39.5. Throttle không tạo blind spot vĩnh viễn

Quét chậm/định kỳ có thể hợp lý, nhưng dữ liệu Restricted public share hoặc deletion failures cần event-triggered checks/alerts để giảm exposure window.

## 40. Metrics và báo cáo đối soát

Dashboard nên phản ánh **mức bao phủ, kết quả và độ chắc chắn**, không chỉ trạng thái run đã chạy thành công.

| Metric | Ý nghĩa | Tránh hiểu nhầm |
|---|---|---|
| % critical asset families có copy map | Governance coverage | Có map không đồng nghĩa đúng |
| % connectors healthy | Năng lực quan sát | Health không chứng minh full coverage |
| % eligible copies fully observed | Coverage thực | Partial không thành 100% |
| Required copies missing | Recovery risk | Cần verify đủ nguồn |
| Unexpected copy findings | Data minimization gap | Có thể cần hold review |
| Retention drift count | Copies vượt schedule | Bản held hợp lệ phải tách |
| Access/label drift | Confidentiality risk | Không chỉ so metadata text |
| Deletion propagation lag | Thời gian copy stale sau delete | Phụ thuộc hệ thống |
| Restore resurrection incidents | Dữ liệu đã xóa được phục vụ lại | Cực kỳ quan trọng |
| Backup chain/restore test failures | Availability/integrity | Có file ≠ restore được |
| Expired but not disposed | Workflow backlog | Đúng policy cần xem holds |
| Unknown/unmanaged copies | Giới hạn kiểm chứng | Không được bỏ khỏi mẫu số |
| Finding resolution time | Vận hành remediation | Tách severity |
| Scoped verified deletions | Actual outcome | Không nói universal erasure |
| Copy ledger orphan rate | Quality mapping | Cần independent discovery |
| High-risk unapproved raw test copies | Secondary exposure | Sửa cách tạo copy |
| Raw evidence leaks to logs/tickets | Overcollection của công cụ | Log vẫn là copy |
| Approved owner/review coverage | Governance | Không chỉ có technical owner |

### 40.1. “Không tìm thấy bản sao sai” có hai nghĩa

Có thể tất cả đều tuân thủ, hoặc scanner bị tắt/thiếu quyền. Report cần hiển thị **coverage denominator, scan recency, connector health và unknown count**.

### 40.2. Định nghĩa mẫu số

Phần trăm fully observed là trên những copies **eligible/in-scope theo policy**, và phải nói rõ có tính unknown locations/recipients hay không. Không tự chọn mẫu số nhỏ để đạt 100%.

### 40.3. Metrics cũng có thể nhạy cảm

Đừng dùng raw phone/email/token làm metric labels; lượng data trên nhóm một người cũng có thể tiết lộ sự hiện diện. Dùng bucketing/aggregation và dashboard access control.

## 41. Tình huống xuyên suốt: đối soát bản sao dữ liệu giao hàng

### 41.1. Bối cảnh

Giả sử hệ thống Order API, Delivery App, Support Portal, read replica, backup vault, search, BI, object storage, log aggregator và một partner vận chuyển. Asset chính có:

~~~text
order_ref                  INTERNAL
delivery_status           INTERNAL
recipient_phone           CONFIDENTIAL
shipping_address          CONFIDENTIAL
payment_credential        RESTRICTED
support_note              UNKNOWN_MIXED
completed_order_evidence  label by approved record family
~~~

Tất cả nhãn/tên ở ví dụ đều giả định, không đại diện chính sách một doanh nghiệp cụ thể.

### 41.2. Desired state

- Primary orders chứa dữ liệu đang active theo mục đích.
- Read replica cần theo approved replication lag.
- Backup sets được giữ theo approved recovery/retention schedule và cần restore gate.
- Search index không phục vụ records đã được xử lý deletion.
- BI chỉ có field profiles/aggregates được duyệt.
- Support CSV export hết hạn theo ticket purpose khi không có hold.
- Test environment dùng synthetic/approved transformed data.
- Log không chứa raw payment credentials.
- Partner chỉ được dùng contact đúng giao việc, theo recipient obligations.

### 41.3. Quan sát thực tế tại một lần đối soát

| Copy | Expected | Observed | Phân loại |
|---|---|---|---|
| Read replica | Within lag budget | Applied watermark gần source | IN_SYNC nếu các checks khác đạt |
| Backup chain | Restore point bắt buộc | Thiếu một incremental chunk | BACKUP_CHAIN_GAP |
| Search index | Deleted order không được serve | Query synthetic kiểm tra còn doc | DELETION_NOT_PROPAGATED |
| Support CSV | Expired/purpose completed | Object version vẫn có | RETENTION_DRIFT |
| Cloud share | Chỉ specific recipient | Anyone-with-link grant | ACCESS_DRIFT |
| Test DB | Không raw production contact | Phát hiện contact-like data | SENSITIVE_COPY_REVIEW |
| Log sink | Không có credential raw | Secret signature hit | HIGH_RISK_REVIEW/INCIDENT |
| Partner | Confirmation after purpose ends | Không có response | PENDING_EXTERNAL |
| Backup restore | Reapply tombstones | Run chưa có evidence | UNKNOWN_RECOVERY_CONTROL |

### 41.4. Triage và hành động

1. Lập run scope theo owner/tenants và policy versions.
2. Lấy desired từ data catalog, retention, holds, source/deletion registry và recovery plan.
3. Lấy observed từ backup control plane, object version inventory, index, ACL, logs/test và export recipient ledger.
4. Phân biệt lag được phép với bản stale thật.
5. Ưu tiên containment access drift public link và log secret theo incident policy.
6. Sửa index để không phục vụ deleted record; áp tombstones trên restore.
7. Rebuild backup chain/recovery plan theo quyền; không xóa bản recovery cuối.
8. Review support CSV expired, hold, source retention; xóa managed versions hợp lệ.
9. Với partner, gửi scoped deletion request và ghi mức xác nhận, không tự mark verified.
10. Reobserve exact copies và actual states; ghi coverage/limitations.
11. Sửa source workflow để không tạo raw test/log/export copies thừa.
12. Lập lịch reconciliation tiếp và regression tests.

### 41.5. Vì sao việc kiểm đếm không đủ?

Hệ thống có thể luôn có đúng bảy copies như chính sách, nhưng một copy sai recipient, một copy bị hỏng checksum và một bản chứa trường Restricted không cần thiết. **Copy count đúng không tương đương data protection đúng.**

## 42. Ma trận kiểm thử đối soát bản sao

| Test case | Kết quả mong đợi |
|---|---|
| Primary và expected read replica khớp version/ACL | IN_SYNC nếu đủ constraints |
| Required backup không có | MISSING_EXPECTED sau full observation |
| Backup chain thiếu incremental | BACKUP_CHAIN_GAP |
| Backup set có nhưng key bị mất | Restore/recoverability failure |
| Snapshot cũ vẫn giữ theo approved rotation | Không tự đánh vi phạm nếu access và restore gate đúng |
| Full backup chứa record đã xử lý xóa | Reconcile retention/restore gate, không tự báo bytes erased |
| Restore snapshot phục vụ deleted record | INCIDENT/FAIL restore gate |
| Replication lag trong approved budget | PENDING_CONVERGENCE |
| Replication lag vượt budget | LAG_DRIFT/alert |
| Source update, index còn version cũ | STALE_VERSION |
| Source deletion, search still serves | DELETION_NOT_PROPAGATED |
| Cache còn raw sau invalidation | Pending cleanup/serving risk |
| Cloud folder gắn anonymous link | ACCESS_DRIFT |
| Snapshot tag Public, source Restricted | LABEL_DRIFT |
| Copy có Unknown label | Review/baseline bảo thủ |
| Asset có valid hold nhưng sắp bị xóa | Stop destructive action |
| Hold release, retention đã hết | Reevaluate disposition |
| Required hold evidence bị mất | MISSING_HELD_EVIDENCE |
| Object current version bị delete marker | Không coi old versions gone |
| Noncurrent object version ngoài retention | Version-specific review |
| Replica ở region khác chưa verify | Partial/Unknown |
| Data warehouse có raw field ngoài approved profile | UNEXPECTED/ACCESS/LABEL review |
| BI aggregate nhóm quá nhỏ | Inference classification review |
| API log chứa raw secret | Security finding, source fix |
| Dev/test clone chứa raw contact | SENSITIVE_COPY_REVIEW |
| CI artifact chứa export | Cleanup/owner/retention review |
| OCR preview còn sau file deletion | Derived copy pending |
| DLP quarantine giữ full attachment | Evidence lifecycle review |
| Partner nhận file nhưng chưa confirm delete | Pending external |
| Partner báo xóa bằng email | Recipient-reported, không verified universally |
| AI uploaded file xóa nhưng vector index còn | Derived copy mismatch |
| Source Deleted, backup restore quyền cũ | IAM/deletion state failure |
| One scan returns empty due to 403 | UNKNOWN, không ABSENT |
| List API pagination thiếu trang | PARTIAL, không complete |
| Connector offline nhưng dashboard xanh | Coverage/health test fail |
| Stale inventory cũ một tuần | Freshness failure |
| Same file copied dưới tên khác | Matching/version/lineage review |
| Same name but khác bytes/version | Không coi cùng copy |
| File hash đúng nhưng thiếu business lines | Business completeness fail |
| Multiple snapshots share dedup chunks | Không suy physical erase từ xóa một ref |
| Copy registry không có orphan object | Reverse discovery tìm UNEXPECTED_COPY |
| Delayed CDC tombstone | Theo watermark và lag budget |
| Delete job trả API Accepted | Pending, chưa verified |
| Backup WORM policy còn hold | HELD, không bypass |
| Object đã xóa mà audit chứa raw phone | Evidence overcollection fail |
| Query tenant A thấy copy tenant B | Access isolation fail |
| New field Restricted được thêm vào export | Profile/label drift |
| Reconciliation service thiếu quyền scan | UNKNOWN + owner, không giả Clean |
| Concurrency: hold xuất hiện khi delete | Revalidate và ngăn xóa |
| Scan sampled không thấy data | Không tuyên bố toàn bộ clean |
| Temporary restore quá TTL | UNEXPECTED_COPY/RETENTION_DRIFT |
| Source timestamps lệch timezone | Trigger normalization review |
| All managed copies verified, unmanaged unknown | Report scoped success + limitation |

### 42.1. Test đường đúng

Không chỉ kiểm thử lỗi: các backup, replicas và evidence cần thiết phải được giữ, đọc được, có quyền đúng và khôi phục được trong mục tiêu. Một detector luôn báo drift có thể gây nhiễu và tự tạo destructive recommendations.

### 42.2. Test đường Unknown

Thiếu quyền, timeout, partial inventory, encrypted archives và partner không phản hồi phải ra trạng thái trung thực, không phải InSync hoặc Missing một cách vô căn cứ.

### 42.3. Test đa phiên bản và bất đồng bộ

Chạy source update/delete song song với read replica, index rebuild, snapshot và retention job. Xác minh watermark semantics, version match, idempotency và race với hold.

### 42.4. Dùng synthetic fixtures

Không gửi contact khách thật hoặc production secret tới máy cá nhân/ngoài tổ chức để chứng minh scanner hoạt động. Dùng test datasets đã đánh giá, controlled canaries và isolated restore zones.

## 43. Sự cố: bản sao không mong muốn bị lộ

Giả sử reconciliation phát hiện một database dump sản xuất trong bucket test có anonymous access và tên object chứa customer ID.

### 43.1. Quy trình ứng phó

1. Xác minh finding, exact object/version, scope và effective ACL.
2. Contain theo thẩm quyền: chặn anonymous access và new downloads.
3. Xác định source, dữ liệu/labels, thời gian phơi nhiễm và recipients có thể truy cập.
4. Kiểm tra access events và copy lineage, không tự kết luận không ai tải vì log trống.
5. Xác minh có legal hold/retention obligation hoặc evidence cần giữ không.
6. Tách forensic evidence có quyền/retention nếu cần theo incident procedure.
7. Disposition bản sai scope sau policy review, xác minh versions/replicas/cache.
8. Sửa root cause: export/test provisioning, IAM, names, automated copy creation.
9. Kiểm tra các bucket/environments tương tự bằng scope được phê duyệt.
10. Ghi finding resolution, actual outcomes, remaining unknowns và preventive tests.

### 43.2. Không forward full dump cho mọi reviewer

Một incident ticket chỉ cần metadata và controlled evidenceRef ban đầu. Nếu điều tra cần raw, cấp quyền truy cập trong vùng cách ly, có audit và TTL.

### 43.3. Không báo "đã xóa khỏi tất cả thiết bị"

Nếu anonymous link từng hoạt động, người ngoài có thể đã download. Đóng exposure ở nguồn không thể chứng minh xóa remote copies. Báo rõ known vs unknown.

## 44. Các anti-pattern thường gặp

| Anti-pattern | Rủi ro | Cách khắc phục |
|---|---|---|
| Đối soát bằng số lượng file | Bỏ qua version/quyền/retention | Identity, metadata và constraints |
| Chỉ nhìn backup dashboard xanh | Không biết raw copies/thời hạn | Copy inventory đa bề mặt |
| Không thấy qua API = đã xóa | Thiếu quyền/scan partial | Coverage-aware states |
| Xóa source là xóa backup | Snapshot/logs còn | Restore gate và rotation |
| Xóa một object key là hết versions | Noncurrent versions còn | Version-aware checks |
| Copy nào trùng byte thì an toàn | Sai mục đích/recipient | Policy context |
| Hash phone coi anonymous | Linkability | Controlled refs, risk review |
| Dùng scanner admin để đọc full raw | Tăng access risk | Metadata-first least privilege |
| Không kiểm tra restored permissions | Offboarded users có quyền | Reapply current IAM |
| CDC replay không xét tombstone | Hồi sinh deleted records | Current deletion registry |
| Bỏ Unknown khỏi dashboard | Ảo giác compliance | Explicit coverage denominator |
| Auto delete mọi orphan | Xóa chứng cứ/backup cần | Owner/hold review |
| Hold mọi bản vô hạn | Over-retention | Scoped holds/review |
| Không scan test/CI/logs | Hidden raw copies | Environment inventory |
| DLP evidence chứa full attachments | Scanner tạo bản copy | Evidence minimization |
| Chỉ scan current object versions | Bỏ noncurrent copies | Provider version inventory |
| Chỉ kiểm tra ACL strings | Bỏ group/guest effective permissions | Effective ACL evaluation |
| So source và replica ngay lập tức | False drift vì async lag | Watermark/lag budget |
| Auto ignore lag lâu | Che availability risk | Bounded convergence windows |
| Bỏ backup chain dependencies | Restore thất bại | Recovery tests |
| Không test KMS restore | Bytes vô dụng | Key recovery controls |
| Scan full payload mọi ngày | Cost/quyền/overcollection | Tiered risk-based scan |
| Ledger không lưu provenance/version | Không giải thích mismatch | Evidence refs and versions |
| Không so ngược discovered → ledger | Không tìm orphan | Reverse reconciliation |
| Partner email xác nhận = proof tuyệt đối | Scope không kiểm chứng | Evidence tier |
| Mất connector mà run vẫn clean | Blind spot | Health/coverage gating |
| Không theo dõi temp restores | Raw copy tồn lâu | TTL và registry |
| Không có owner cho drift | Finding không được xử lý | Workflow, SLA |
| Archive/dataset lạnh tự có retention | Lưu sai thời hạn | Schedule and triggers |
| Tính checksum để chứng minh xóa | Hash không là erasure proof | Provider deletion verification |
| Rollback restore raw để sửa lỗi xóa | Tăng copies sai | Idempotent remediation |

## 45. Bài tập tình huống

### Tình huống A — Backup thành công nhưng thiếu một phần chain

Backup dashboard báo Success, nhưng restore test không thể phục hồi vì thiếu incremental chunk.

**Câu hỏi:** Vì sao cần reconciliation ngoài việc kiểm đếm jobs?

**Gợi ý:** Phải xem dependencies, manifest, integrity và khả năng restore theo RPO/RTO; job status không đủ.

### Tình huống B — Search index còn bản ghi đã xóa

Order đã có deletion tombstone ở source, nhưng search trả customer contact sau một tuần.

**Câu hỏi:** Sai lệch nào và cần sửa gì?

**Gợi ý:** DELETION_NOT_PROPAGATED/STale derived copy; contain serving, xử lý index và fix event propagation, test restore.

### Tình huống C — Một người giữ nhiều bản sao là sai?

Một đơn có primary, read replica, backups và archive evidence hợp lệ.

**Câu hỏi:** Có nên giảm tất cả xuống một bản?

**Gợi ý:** Không mặc định. Review mục đích, retention, C/I/A và recovery; chỉ loại bản thừa/không phù hợp.

### Tình huống D — Scanner thấy 0 objects

Một connector cloud scan trả kết quả rỗng nhưng audit ghi API 403 do credential hết hạn.

**Câu hỏi:** Báo sạch hay sai?

**Gợi ý:** UNKNOWN_COVERAGE, chưa xác minh absence; repair scoped access và rerun.

### Tình huống E — Snapshot đang giữ legal hold

Job tự động phát hiện object "hết hạn" và muốn xóa immutable snapshot đang hold hợp lệ.

**Câu hỏi:** Cần kiểm tra gì?

**Gợi ý:** Scope/authority/effective hold/retention, không bypass; khi release thì re-evaluate.

### Tình huống F — File export đã chuyển đối tác

Cloud object đã xóa nhưng partner chưa xác nhận, người dùng muốn hệ thống báo “xóa toàn bộ”.

**Câu hỏi:** Kết luận hợp lệ?

**Gợi ý:** Scoped managed copies verified, external pending/unknown; không hứa universal erasure.

### Tình huống G — Bản test chứa raw contact

Một QA environment dùng DB clone production để debug, dữ liệu có raw phone và tồn tại lâu hơn TTL.

**Câu hỏi:** Đối soát phát hiện và xử lý gì?

**Gợi ý:** UNEXPECTED/SENSITIVE_COPY/RETENTION_DRIFT, containment, owner, xóa/sanitize theo policy, sửa test data provisioning.

### Tình huống H — Read replica chậm

Source commit vừa xong, replica lag trong budget vài giây, mismatch xuất hiện.

**Câu hỏi:** Có nên kết luận dữ liệu bị mất?

**Gợi ý:** Không; so watermark, approved convergence budget và recheck. Nếu vượt budget thì escalate.

### Tình huống I — Hash của hai file giống nhau

Một bản encrypted backup và một bản raw export có cùng business contents nhưng khác bytes; người viết tool muốn dùng hash để match mọi loại.

**Câu hỏi:** Vì sao nguy hiểm?

**Gợi ý:** Hash byte khác do representation/compression/encryption; match bằng lineage/manifest/projection, không chỉ digest.

### Tình huống J — Restore từ backup cũ

Một test restore đem records đã xóa và ACL cũ vào app staging đang được nhiều người dùng truy cập.

**Câu hỏi:** Control nào thiếu?

**Gợi ý:** Isolated restore gate, current tombstones, labels/IAM, temporary copy TTL, verify before serving.

### Tình huống K — Label Public trên replica

Source có label Restricted, replica metadata bị map thành Public; content detector không thấy pattern.

**Câu hỏi:** Có thể coi an toàn không?

**Gợi ý:** Không. LABEL_DRIFT/ACCESS_REVIEW; trusted label/purpose vẫn áp dụng, scanner no-match không declassify.

### Tình huống L — Đối soát chạy xong nên công bố compliance

Run Completed với 20 Unknown locations và 3 pending delete requests.

**Câu hỏi:** Báo thế nào?

**Gợi ý:** CompletedWithFindings và coverage limitations; không công bố 100% synchronized.

### Tình huống M — Có đúng ba copies nhưng một bản bị share public

Chính sách dự kiến primary, read replica và backup; thực tế đúng ba object nhưng backup bị public.

**Câu hỏi:** Vì sao count-based reconciliation thất bại?

**Gợi ý:** Mức bảo vệ theo ACL/label/recipient quan trọng như identity và số lượng.

### Tình huống N — Copy orphan chưa có ledger

Scanner phát hiện object lạ trong bucket test, nhưng thuật toán chỉ lặp entries đã có trong expected ledger.

**Câu hỏi:** Sửa thuật toán thế nào?

**Gợi ý:** Reverse join observed-to-ledger, staging unregistered discoveries, owner/policy review.

## 46. Checklist thiết kế và vận hành đối soát bản sao

### 46.1. Governance và phạm vi

- [ ] Có data inventory, owner/steward, record families và purpose được duyệt.
- [ ] Liệt kê primary, replica, backup/snapshot, object versions, caches/indexes, BI, exports, logs, test và partner copies.
- [ ] Có nguồn authoritative cho business state, label/C/I/A, retention, holds, deletion và identity.
- [ ] Có expected-state policy theo copy category/representation.
- [ ] Có tiêu chí desired: required, permitted, expired/forbidden và review-required.
- [ ] Không coi không có observation là không tồn tại.
- [ ] Có mapping những nơi scanner không thể quan sát.

### 46.2. Copy ledger và phát hiện sai lệch

- [ ] Copy identity gồm scope, tenant, assetRef, version và lineage.
- [ ] Metadata/reference tránh raw phone, secret và payload thừa.
- [ ] Observations có connector, thời điểm, watermark và coverage.
- [ ] Phân biệt scan full/partial/timeout/permission denied.
- [ ] So expected-to-observed và observed-to-expected, phát hiện orphan.
- [ ] Có policy classification/ACL/retention/integrity/availability riêng.
- [ ] Có dedup theo unit so sánh; không nhầm versions với records.
- [ ] Có trạng thái Unknown/Partial không bị ẩn khỏi report.
- [ ] Có expected/actual copy state và evidence refs đủ tái kiểm.

### 46.3. Backup, deletion và restore

- [ ] Backup chain, manifests, key recoverability và restore tests được theo dõi.
- [ ] Replica lag được đo theo native watermarks và budget.
- [ ] Object storage dùng version-aware inventory và provider semantics.
- [ ] Expired copies được đánh giá retention/hold trước xóa.
- [ ] Legal holds có scope, authority, review và release.
- [ ] Tombstone/deletion registry có độ tin cậy và khả năng khôi phục.
- [ ] Search/cache/BI/exports có deletion propagation checks.
- [ ] Backups có rotation/restore restriction theo policy, không tuyên bố erasure thiếu evidence.
- [ ] Restore/replay được cách ly và tái áp labels, ACL, deletion/correction trước serving.
- [ ] Temporary restores có TTL và cleanup verification.

### 46.4. Bảo mật, remediation và evidence

- [ ] Scanner principal dùng least privilege và metadata-first.
- [ ] Không cung cấp raw data trong dashboard/normal logs/metrics.
- [ ] Có separation of duties giữa detection và destructive action.
- [ ] Recheck current hold/retention/authority trước DELETE.
- [ ] Có process contain high-risk access drift nhanh theo incident policy.
- [ ] Remediation idempotent, có retry/owner/escalation và actual verification.
- [ ] Đối tác/recipient copies có request/response evidence và trạng thái giới hạn.
- [ ] Deletion/restore không tự tạo lại bản raw không được phép.
- [ ] Evidence/ledger có access, retention và deletion lifecycle.
- [ ] Không dùng hash/404/API Accepted để tự tuyên bố xóa toàn bộ.

### 46.5. Kiểm thử và vận hành

- [ ] Có unit/integration/E2E tests bằng synthetic data.
- [ ] Test full/partial/offline/permission-denied connectors.
- [ ] Test backup chain gaps, corrupted manifest và mất KMS key.
- [ ] Test eventual consistency/watermark và lag quá budget.
- [ ] Test source deletion + index/cache/backup restore.
- [ ] Test object versions, replication và WORM/hold.
- [ ] Test ACL inheritance, guest groups, cross-tenant denial.
- [ ] Test unexpected unregistered copies và copy ledger drift.
- [ ] Có metrics coverage, freshness, unknown, remediation lag và false confidence.
- [ ] Có owner và runbook cho high-risk drift và incidents.
- [ ] Có periodic review khi schema, provider, key, retention hoặc recipient thay đổi.
- [ ] Báo cáo có actual outcomes, scan scope và giới hạn được kiểm chứng.

---

**Điểm cần ghi nhớ:** **Đối soát bản sao** là so sánh trạng thái **phải có/được phép có/phải xóa** với trạng thái **thực tế quan sát và xác minh** của từng loại bản sao, cùng nhãn, quyền, phiên bản, tính toàn vẹn, retention và nghĩa vụ. **Backup tồn tại không đồng nghĩa restore được; xóa nguồn không đồng nghĩa các bản dẫn xuất biến mất; không tìm thấy qua một scanner không đồng nghĩa bản sao đã được xóa.** Muốn làm đúng phải có **inventory/lineage, expected-state policy, observed evidence có coverage, đối soát hai chiều, remediation theo thẩm quyền, deletion tombstones và restore gate**. Chỉ báo cáo thành công **trong phạm vi có bằng chứng**, nêu rõ Unknown/Held/Pending/External và ưu tiên giảm tạo bản raw thừa từ đầu.


