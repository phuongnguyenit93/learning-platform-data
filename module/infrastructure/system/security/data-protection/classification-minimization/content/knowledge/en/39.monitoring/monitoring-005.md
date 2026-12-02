# Excess retention

## 1. Excess retention là gì và vì sao phải giám sát liên tục?

**Excess retention** là tình trạng **dữ liệu hoặc bản sao dẫn xuất vẫn được lưu, có thể truy cập hoặc tiếp tục sử dụng vượt quá khoảng thời gian, mục đích hay phạm vi lưu giữ đã được phê duyệt**. Đây có thể là bản ghi còn trong database sau ngày hết hạn, object version cũ trong bucket, thông điệp ở dead-letter queue không được dọn, log chứa dữ liệu cá nhân, bản backup vẫn có thể restore, vector index còn embeddings từ bản ghi đã xóa, hoặc dữ liệu tại nhà cung cấp đã hết hợp đồng mà chưa có bằng chứng xử lý.

Một hệ thống có cấu hình TTL không có nghĩa **mọi bản sao đã được xóa đúng lúc**. TTL có thể chỉ ảnh hưởng một collection, không bao gồm replica, cache, event log, backup hoặc bản sao mà người dùng đã download. Ngược lại, một bản ghi vượt tuổi dự kiến **chưa chắc là vi phạm** nếu có **legal hold, nghĩa vụ lưu trữ theo luật/hợp đồng hoặc một trường hợp bảo tồn hợp lệ đã được phê duyệt**. Giám sát tốt phải phân biệt **hết hạn thực sự, được giữ hợp lệ, đã hạn chế truy cập, đang chờ disposition và chưa xác minh**.

Bài **“Excess retention”** nằm trong chương **Monitoring** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu của module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ **kiểm kê, gắn nhãn nhạy cảm, mục đích sử dụng và phạm vi chia sẻ**, sau đó áp **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử** trong toàn vòng đời. Phần giám sát tập trung vào việc **kiểm tra sự chênh lệch giữa chính sách lưu giữ đã duyệt và trạng thái thực tế ở các hệ thống/copies**, không chỉ viết một lịch xóa.

**Quy ước:** mọi mốc thời gian, cấu hình, ngưỡng KPI và quy trình trong ví dụ là **minh họa kỹ thuật**. Retention period thực tế, căn cứ pháp lý, ngoại lệ, yêu cầu báo cáo và quyền xử lý phải được xác định theo **record class, mục đích, hợp đồng, luật hiện hành, legal hold và thẩm quyền của tổ chức**. Không suy một số ngày cố định cho mọi loại dữ liệu.

### Kết quả học tập

Người học có thể:

1. Phân biệt **excess retention**, retention đúng hạn, archive hợp lệ, access restriction, logical deletion và physical disposition.
2. Thiết kế **retention schedule theo record class, purpose, event anchor và jurisdiction/recipient**.
3. Lập **data/copy lineage** từ source đến logs, snapshots, caches, exports, AI, CI và third parties.
4. Mô hình hóa **retention clock**, expiry, holds, corrections, reinstatement và disposal obligations.
5. Nhận diện những **đường tồn tại âm thầm** như object versions, WAL, CDC, DLQ, immutable backups và model context.
6. Thiết kế giám sát **policy drift, overdue copies, failed purges, unknown copies và active access sau expiration**.
7. Phân biệt **bằng chứng kiểm được** với TTL config, deletion API ACK hoặc các cam kết chưa xác minh.
8. Áp **data minimization, restricted hold, deletion propagation và restore-time reconciliation**.
9. Viết **retention registry, policy-as-code, SQL và pseudocode** cho detection/disposition.
10. Xây **test coverage, false positive/negative handling, SLO/KPI và remediation runbook**.
11. Cân bằng **privacy, security, auditability, legal preservation và nghiệp vụ** mà không cho retention vô hạn.
12. Thực hành qua case study, bài tập và checklist.

## 2. Các khái niệm cần tách bạch

| Thuật ngữ | Ý nghĩa | Không được đánh đồng |
| --- | --- | --- |
| **Retention requirement** | Quy định dữ liệu được/cần giữ bao lâu theo purpose/record class | Một TTL chung cho mọi bảng |
| **Retention anchor** | Sự kiện bắt đầu hoặc thay đổi đồng hồ lưu giữ | Chỉ thời điểm INSERT |
| **Expiry/due date** | Mốc phải xem xét hoặc thực thi disposition | Tất cả byte biến mất tức thì |
| **Excess retention** | Giữ/tiếp tục xử lý ngoài phạm vi hợp lệ | Mọi record có tuổi cao |
| **Legal hold** | Bảo tồn có thẩm quyền trong phạm vi vụ việc | Quyền xem/chia sẻ bình thường |
| **Archive** | Bản lưu có purpose/IAM/retention riêng | Thùng chứa miễn xóa |
| **Soft delete** | Đánh dấu bản ghi không còn dùng bình thường | Physical erase ở disk/backup |
| **Hard delete** | Loại bản ghi khỏi store logic hoặc physical target tùy engine | Mọi replica/snapshot đã xóa |
| **Backup expiry** | Bản backup hết thời hạn theo schedule | Xóa một subject khỏi mọi backup ngay |
| **Cryptographic erasure** | Khi điều kiện key/copy cho phép, làm dữ liệu không giải mã được | Chỉ disable một key dùng chung là xong |
| **Data subject erasure** | Workflow xử lý quyền/xóa theo luật và exceptions | Xóa mọi hồ sơ kể cả giữ hợp pháp |
| **Disposition evidence** | Bằng chứng quá trình xử lý một bản sao trong scope | Một log “DELETE requested” |
| **Unknown status** | Chưa đủ visibility xác minh | Automatically compliant hoặc vi phạm |

### 2.1. Quá hạn khác chưa có bằng chứng

Nếu object đã quá due date nhưng connector không truy cập được, trạng thái có thể là **SUSPECTED_OVERDUE/UNKNOWN**. Không khẳng định object đã xóa, cũng không kết luận toàn bộ dữ liệu đã leak. Cần **reconciliation và scoped verification**, với cảnh báo ưu tiên theo risk.

### 2.2. Không truy cập được không có nghĩa đã xóa

Một role bị revoke khỏi database giúp giảm exposure, nhưng table/page/backup vẫn còn bytes. **Access restriction** là điều kiện bảo vệ trong thời gian chờ xử lý, không phải bằng chứng disposal.

### 2.3. Một asset có nhiều đồng hồ

Source record có thể được tạo ngày A, contract đóng ngày B, case kết thúc ngày C, legal hold được cấp ngày D và release ngày E. Chính sách cần mô tả **event anchor có thẩm quyền** và logic hold/retention tương ứng. Không chọn `created_at` làm hết hạn cho mọi purpose.

## 3. Vì sao excess retention nguy hiểm?

Dữ liệu lưu càng lâu và nhiều bản sao, **cửa sổ có thể bị truy cập trái phép** càng lớn, dù không thể suy rủi ro chỉ từ số ngày. Dữ liệu cũ còn có thể **sai về mặt nghiệp vụ** khi trạng thái, quyền và mục đích đã đổi.

| Hậu quả | Ví dụ | Tín hiệu giám sát |
| --- | --- | --- |
| Attack surface tăng | Old customer dump trong S3/CI | Inventory và expiry mismatch |
| Rò rỉ qua credential cũ | Backup vẫn decrypt được bằng admin role | KMS and grant review |
| Phá quyền xóa | Data đã xóa nguồn vẫn trong search/vector | Lineage reconciliation failure |
| Hồ sơ lỗi thời | Credit/fraud status cũ được AI dùng lại | Reuse after expiration |
| Phát tán cho recipient cũ | Partner giữ CSV sau contract end | Vendor disposition overdue |
| Cost/operational drag | DLQ/log vô hạn | Storage bytes, aging distribution |
| Độ chính xác sai | Analytics đọc archived raw history không hợp purpose | Query on expired source |
| Khó chứng minh tuân thủ | Chỉ có TTL config, không readback | Missing evidence coverage |
| Incident lan rộng | Attack lấy years of old data | Volume and age of exposed records |
| Bỏ sót legal hold | Purge nhầm evidence đang giữ hợp lệ | Hold-aware purge test failure |
| Backup restore lỗi | Hồi sinh deleted subjects | Restore-time ledger test |
| Oversharing debug | Heap dump lưu ở SaaS vendor | Diagnostic retention mismatch |

### 3.1. “Ít người thấy” không đủ

Một restricted archive có thể vẫn giữ dữ liệu quá mục đích. IAM đúng không thay retention lawfulness; cần **justification và disposition**. Ngược lại, archive hợp lệ cần **quyền hạn chế, purpose cố định và không dùng lại cho marketing/AI**.

### 3.2. Excess retention là vấn đề của toàn lineage

Nếu source DB xóa nhưng analytics extract, cache, AI trace hoặc external processor vẫn giữ, tổ chức có thể chưa hoàn thành mục tiêu minimization/deletion. **Data lineage và copy register** phải là thành phần giám sát.

## 4. Phân loại dữ liệu làm thay đổi cách giám sát retention

Một nhãn **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN** là input hữu ích nhưng **không tự cho retention duration**. Hai datasets cùng CONFIDENTIAL có thể có lý do và thời hạn khác nhau.

| Category | Ví dụ | Monitoring risk |
| --- | --- | --- |
| Personal contact | Email, phone, address | Linkability, extra copies |
| Identity evidence | ID scan/OCR, biometrics theo ngữ cảnh | Hidden raw files, derived artifacts |
| Financial records | Invoice, payment metadata | Statutory retention vs reuse |
| Authentication secrets | Tokens, keys, recovery codes | Expired credential vẫn active |
| Free-text support | Chat/ticket notes | Hidden PII/health/payment content |
| Operational metadata | Safe status codes, counters | Có thể linkable nếu kèm IDs |
| Audit/security events | Incident logs/forensics | Legal/security necessity vs data minimization |
| Analytics | Cohorts, raw exports, inferred scores | Small groups, attribution/history |
| AI-derived | Embeddings, summaries, tool traces | Source deletion/ACL/consent propagation |
| Test data | Synthetic vs copied real fixture | Provenance và CI artifact lifetime |
| Encrypted backups | Source categories nằm trong ciphertext | Not automatically lower classification |
| Unknown assets | Binaries, obsolete ZIP, unlabeled buckets | REVIEW, no assumption of clean |

### 4.1. Classification ở cả instance và container

Một topic chỉ định INTERNAL nhưng đã từng chứa RESTRICTED event, retention scanning phải xem **effective content history** và source provenance; không hạ topic archive vì current schema không còn field nhạy.

### 4.2. Pseudonymization vẫn cần retention

Hash email, tokenized customer ID hoặc embedding có thể cho phép liên kết; không coi như dữ liệu anonymous theo tên biến. Gắn **derived-data category và copy lineage** để biết khi nào cần xóa/recompute.

### 4.3. Secret expiry không phải data expiry

Access token hết hạn có thể hết khả năng truy cập nhưng bản token trong log vẫn là secret-like artifact hoặc thông tin có rủi ro. **Revoke/rotate** khi bị lộ, đồng thời xử lý raw log copies; retention của audit metadata khác key lifecycle.

## 5. Xây retention schedule có thể kiểm chứng

Retention schedule nên có **policy ID/version, record class, data category, purpose, source authority, anchor event, interval/trigger, scope, dispositions, holds, derived copies, review owners và evidence requirements**.

### 5.1. Ví dụ mô hình schedule (minh họa)

| Record class | Mốc khởi tạo | Quy tắc quyết định | Hành động khi due |
| --- | --- | --- | --- |
| Active order | Đóng giao dịch/contract theo rule | Purpose/business + applicable retention | Archive/restrict/dispose theo approved schedule |
| Support case | Case closure/final action | Ticket purpose, dispute/hold status | Redact/delete nonessential attachments |
| System API logs | Event time | Safe diagnostics retention | Rotate/purge verified sinks |
| User session cache | Session end/revocation | Short operational need | Expire active cache and replicas |
| Fraud evidence | Case disposition/legal hold | Restricted investigative purpose | Scoped hold/review; no general reuse |
| CI test artifact | Job completion | Debugging purpose and fixture type | Automatic artifact expiry |
| AI prompt trace | Request processing/retention contract | Provider/consumer purpose | Delete/disable further use and copies |
| Partner export | Delivery task/window end | Contract/purpose and recipient obligations | Revoke shares, partner follow-up |
| Backup snapshot | Backup creation with DR schedule | Disaster recovery purpose | Backup expiry plus restore-time filter |
| Dataset UNKNOWN | Discovery time | No verified schedule | Restrict/quarantine, owner review |

Không áp các ví dụ như **một số ngày pháp lý cố định**. Thời hạn thực phải lấy từ **approved record class policy**, có nguồn pháp lý/contract khi cần.

### 5.2. Rule cần xác định unit/time zone

Lỗi thường gặp: `retention=30` nhưng không rõ **ngày/tháng, timezone, inclusive/exclusive, end-of-day, calendar vs elapsed duration**. Policy nên lưu **UTC timestamps và semantic anchor**, đồng thời có **clock skew handling**; dùng calendar rules có kiểm chứng khi business yêu cầu.

### 5.3. Anchor là business event, không phải DB update

Một support case được chỉnh typo không làm reset 3 năm retention nếu rule bắt đầu từ **case closed**. Nếu dùng `updated_at` làm anchor, một background job có thể kéo dài retention vô hạn. Phân biệt **last modified** và **last qualifying event**, với provenance/version.

### 5.4. Không để user tự tăng retention bằng payload

Client gửi `retention_until=2099` không được tin. Expiry lấy từ **approved policy và verified event state**, không từ một trường JSON tùy ý nếu không được authorization and validation.

## 6. Retention clocks và disposition states

Một object có thể đi qua **CREATED → ACTIVE → PURPOSE_ENDED → DUE → RESTRICTED → DISPOSITION_PENDING → VERIFIED**, với nhánh **HOLD** hoặc **EXCEPTION**. State rõ ràng giúp monitoring phân biệt **quá hạn hành động**, **chưa đến hạn** và **đang được giữ hợp lệ**.

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> ACTIVE: source and purpose verified
    INVENTORIED --> UNKNOWN: unverified source/policy
    ACTIVE --> DUE: approved retention clock expires
    ACTIVE --> HOLD: authorized case-scoped preservation
    HOLD --> ACTIVE: hold released; recompute current clock
    HOLD --> REVIEW: rule changed or hold expired
    DUE --> RESTRICTED: disable ordinary access
    DUE --> REVIEW: conflict/exception requiring authority
    RESTRICTED --> DISPOSITION_PENDING: approved deletion/return/archive
    DISPOSITION_PENDING --> VERIFIED_IN_SCOPE: observed store/recipient evidence
    DISPOSITION_PENDING --> UNKNOWN: failure, missing provider proof
    REVIEW --> RESTRICTED: decision pending
    REVIEW --> HOLD: approved preservation
    UNKNOWN --> REVIEW: owner and lineage investigation
    VERIFIED_IN_SCOPE --> [*]
~~~

### 6.1. Retention due và operational grace

Một hệ có worker purge theo batch sẽ có **lag** giữa due date và confirmed disposal. SLO/hạn cho phép phải được **record owner/Legal/Privacy phê duyệt**, không tự thêm 90 ngày bằng một monitoring config để biến mọi overdue thành compliant.

### 6.2. State nên lưu reason và version

Một `HOLD` record cần **hold_ref, authority, case scope, effective window, review/withdraw event**; `VERIFIED` cần **store/copy ref, operation, observed state/time/evidence level**. Không lưu raw personal values trong monitoring state.

### 6.3. Reclassification và purpose change

Khi category nhạy hơn hoặc recipient/purpose đổi, phải đánh giá lại **retention/deletion controls, current access và copies**. Không sửa `due_at` âm thầm mà thiếu version/review event.

## 7. Data inventory là mẫu số của giám sát

Không thể đo excess retention trên những nơi chưa được biết. Inventory phải trải từ **production source, cache, file store, message broker, analytics, developer environment đến external processors**.

| Inventory field | Ý nghĩa |
| --- | --- |
| asset_safe_ref | Định danh kỹ thuật an toàn, không raw PII |
| source_and_owner | Source of truth, business/data owner |
| field_category/label | Sensitivity và category đã xác minh |
| purpose/record_class | Rule nào áp dụng |
| policy_version | Thời điểm và authority |
| anchor_event/ref | Mốc tính retention có provenance |
| due_at/review_at | Hạn disposition hoặc xác nhận |
| current_state | Active, due, held, pending, unknown |
| store_kind/location | DB, bucket, Kafka, vector, SaaS, backup |
| recipient/processor | Ai có thể đọc hoặc giữ copy |
| copy_parent/ref | Lineage từ source |
| last_observed_at | Mức độ tươi của scan/readback |
| expiry_mechanism | TTL, lifecycle rule, batch purge, vendor process |
| access_guard | Có chặn normal reads sau due không |
| hold_ref | Hold hợp lệ nếu có |
| disposition_ref/status | Evidence của thao tác và kết quả |
| verification_scope | Những hệ thống nào thực sự đã kiểm |
| exception_owner/expiry | Quyền ngoại lệ có giới hạn |

### 7.1. Phải tìm cả unknown assets

Cloud inventory, schema registries, broker topics, CI artifacts, file indexes và vendor registers có thể lộ **unowned buckets, orphan datasets, undocumented exports hoặc empty policy fields**. Những dòng này thuộc **UNKNOWN** và phải có owner review; không loại khỏi denominator.

### 7.2. Dữ liệu inventory cũng nhạy

Bản đồ lưu các nguồn identity evidence, đường KMS và recipient có thể tiết lộ kiến trúc; áp **IAM, access audit, restricted details và metadata-only identifiers**. Không copy raw record IDs hay full signed object URLs vào dashboard.

### 7.3. Không dùng scan một lần

Nguồn và các copies sinh liên tục từ **new integrations, customer exports, schema changes, SaaS apps, logs, backups**. Discovery phải **định kỳ và trigger-based**, có visibility age và đối chiếu deployment/processing reality.

## 8. Đồ thị bản sao: tìm nơi retention bị kéo dài

Một record có thể biến thành nhiều artifacts, mỗi nơi có retention và ability-to-restore riêng.

~~~mermaid
flowchart TD
    SRC[(Verified source record)] --> API[Task-specific API response]
    SRC --> CDC[(CDC and outbox events)]
    SRC --> LOG[(Application logs and traces)]
    SRC --> OBJ[(Object/file versions)]
    SRC --> EXPORT[(Approved export artifacts)]
    CDC --> QUEUE[(Broker topic, retries and DLQ)]
    QUEUE --> CACHE[(Cache/materialized read model)]
    QUEUE --> WAREHOUSE[(Analytics/BI lake)]
    API --> AI[(AI prompts, summaries, vectors)]
    OBJ --> BACKUP[(Snapshots/backup/DR)]
    EXPORT --> PARTNER[(Third-party processor)]
    WAREHOUSE --> BACKUP
    CACHE --> BACKUP
    LOG --> MONITOR[(SIEM/APM vendor)]
    AI --> PARTNER
    LEDGER[Policy, expiry, hold and deletion ledger] --> SRC
    LEDGER --> QUEUE
    LEDGER --> OBJ
    LEDGER --> CACHE
    LEDGER --> WAREHOUSE
    LEDGER --> AI
    LEDGER --> PARTNER
    LEDGER --> BACKUP
~~~

### 8.1. Lineage edges có quan trọng như nodes

Một source record đã xóa nhưng ETL job chưa nhận deletion event có thể **tiếp tục tái tạo index hoặc export**. Cần theo dõi **copy created/updated/replayed, source version và propagation acknowledgment**, không chỉ check trạng thái mỗi store ở một thời điểm.

### 8.2. One-way transfers

Nếu đối tác có bản tải về ngoài hệ thống của mình, có thể chỉ có **contractual attestations/requests** chứ không readback bytes. Evidence phải phản ánh **phạm vi quan sát**, không tự đánh dấu physical deletion verified.

### 8.3. Derived data không mất nguồn gốc khi biến đổi

Mask, aggregate, embedding hoặc tokenize có thể tạo **new record class** với retention khác; nhưng nếu còn linkable hoặc được tính từ source subject, cần đánh giá **deletion/correction and recomputation obligations**. Không mặc định mọi derived data thuộc PUBLIC.

## 9. Threat model cho retention monitoring

| Threat/gap | Kịch bản | Kiểm soát |
| --- | --- | --- |
| Orphaned dataset | Folder hoặc bucket không owner | Inventory discovery + quarantine |
| Wrong clock | updated_at reset mỗi batch | Versioned business anchor |
| Held data reused | Legal hold giữ rồi marketing đọc | Restricted purpose and access policy |
| Silent TTL failure | Worker job crash nhiều ngày | Expiry-vs-observed reconciliation |
| Wrong timezone | Due_at lệch 7 giờ | UTC/time semantics tests |
| Hidden object versions | Delete current version, old versions còn | Version-aware inventory |
| WORM confusion | Immutable copy giữ quá hạn | Approved schedule and exception |
| Queue growth | DLQ không TTL | Retention, bounded retries and monitoring |
| CDC replay | Xóa rồi consumer tạo lại | Current deletion/ACL ledger |
| Stale search index | Delete source nhưng index còn | Search purge/rebuild reconciliation |
| AI memory | Embedding/summaries giữ data | Derived-copy lifecycle |
| Logs contain secrets | Debug logging full payload | Source minimization and log retention |
| External processor | Hết hợp đồng chưa disposition | Vendor follow-up and evidence states |
| Backup restore | Restore stale access/deleted rows | Isolated restore and reapply |
| Oversized audit store | Forensics giữ raw forever | Minimal evidence and scoped hold |
| Rule downgrade | Chuyển class thành PUBLIC để tránh purge | Trusted approval/provenance |
| Permission bypass | Overdue data vẫn accessible qua admin API | Access after due tests |
| Sensor blind spot | Không thấy encrypted archive | UNKNOWN/unscannable handling |
| Bad automation | Purge nhầm legally held data | Hold checks + approval |
| Data exposure in scanner | Scan log raw values | Metadata-only inspection |
| Clock tampering | Client tự kéo dài due date | Trusted rule/event authority |
| Denominator cheating | Chỉ đo hệ đã có TTL | Discovered/unknown in KPI |

### 9.1. Retention lạm dụng cũng là thay đổi chính sách

Kẻ tấn công hoặc process sai có thể sửa `expires_at` thành tương lai, gắn hold giả hoặc đưa dữ liệu vào archive exempt. Cần **immutable/audited policy change records, approver review và reconciliation tới actual purpose**.

### 9.2. Không đo age một cách ngây thơ

Một record tạo 5 năm trước có thể thuộc hồ sơ cần giữ hợp lệ; một session token 3 ngày có thể quá hạn nghiêm trọng. Công thức đúng là so **approved applicable due date/retention state** với observed copy status, có role/category/risk context.

## 10. Legal holds, preservation và exceptions

Legal hold có thể buộc giữ dữ liệu dù retention clock thông thường đã hết, nhưng chỉ trong **phạm vi case, authority và period hợp lệ**. Hold **không cấp quyền xử lý thông thường**.

### 10.1. Hold record tối thiểu

- `hold_safe_ref`, case/scope, requester/approver authority.
- Record class, subject/asset set, legal purpose và effective time.
- Policy/retention rule bị tạm dừng hoặc override như thế nào.
- Quyền restricted access, allowed processors và no-onward-share.
- Owner, periodic review date, release/expire conditions.
- Disposition action sau release và readback requirement.

### 10.2. Hold phải ngăn purge sai, không ẩn khỏi monitoring

Dashboard cần đếm riêng **valid held copies** và **holds quá review date hoặc không có owner**, thay vì đưa hết vào “không quá hạn”. Một hold không xác minh không được dùng để che retention violation.

### 10.3. Sau release hold, tính lại due date

Không nên tự cộng toàn bộ thời gian hold vào retention nếu policy không quy định. Có thể due date **đã qua trước khi hold kết thúc**; khi release cần đánh giá **current applicable rule, retention anchor và disposition obligation**, không giả clock bắt đầu lại.

### 10.4. Preservation và security incidents

Incident response có thể cần lưu restricted evidence cho forensic/record obligations. Nên **bảo tồn đúng category/fields và hạn truy cập**, không giữ toàn bộ production dump vì một request nhỏ. Khi exception hết lý do, chuyển sang **approved disposition**.

## 11. Quyền xóa dữ liệu và excess retention

Một yêu cầu erasure/correction hợp lệ (tùy luật, exceptions và xác minh quyền) có thể đòi **xử lý source và derived copies** trong phạm vi áp dụng. Retention monitoring cần lắng nghe **deletion/correction/revocation ledger**, không chỉ lịch TTL thông thường.

### 11.1. Hai loại trigger

1. **Time/purpose trigger:** thời hạn đã duyệt đến hạn.
2. **Rights/lifecycle trigger:** subject được xác minh, purpose ngừng, contract đóng, access revoke hoặc privacy request.

Chúng có thể giao nhau; engine phải tính **applicable rule với legal holds/sectoral obligations**, không chỉ lấy due_at nhỏ nhất mà xóa mọi thứ.

### 11.2. “Source delete” không là “consumer delete”

Một CDC consumer có thể vẫn giữ cột trong warehouse; RAG index có chunk cũ; backup có snapshot; vendor có download. Theo dõi **per-copy disposition plan** và trạng thái **QUEUED, ACK, CONFIRMED_IN_SCOPE, RESTRICTED_PRESERVATION, UNKNOWN**.

### 11.3. Phân biệt proof of request và proof of result

Một email yêu cầu processor xóa dữ liệu là **REQUESTED**. Một HTTP 202 là **ACCEPTED**. Chỉ khi có bằng chứng phù hợp trong scope mới nói **CONFIRMED/VERIFIED**; ngay cả vậy có thể còn backup/external downloads chưa quan sát.

### 11.4. Không tiết lộ dữ liệu chủ thể qua monitoring

Dashboard privacy phải dùng **safe case refs, category, status, overdue intervals**, không đưa full customer names, emails hoặc identity documents cho mọi SRE chỉ để hiển thị compliance.

## 12. Database retention: tables, partitions, WAL và indexes

DB chính thường có purge jobs nhưng bản dữ liệu có thể tồn tại trong **history tables, temporal versions, materialized views, archive schemas, replicas, WAL/binlogs, snapshots và exported data marts**.

### 12.1. Quy tắc kiểm khi query dữ liệu đã due

Một monitor có thể kiểm:
- Có rows có **applicable due_at** trước thời điểm cutoff?
- Những rows này có **valid hold/exception** không?
- Có còn accessible qua **normal API/role** không?
- Purge worker đã thực thi **đúng partition/filter/version** chưa?
- DB lịch sử/replica/warehouse có được theo dõi không?
- Transaction/replication lag có khiến due status chưa propagated?
- Restore từ backup có làm row xuất hiện lại không?

### 12.2. Table row count không đủ

Một bảng trống sau `DELETE` không chứng minh **physical pages/WAL/snapshots/backups** hết; DB compaction/VACUUM/mvcc hoạt động khác nhau theo engine. Không báo “physical erasure verified” chỉ từ `COUNT(*)=0`. Ghi rõ **logical current-table disposal** và các stores khác.

### 12.3. Partitioning hỗ trợ, không thay policy

Partition-by-date có thể giúp xóa theo time window, nhưng nếu retention bắt đầu từ **case closure** thay vì event creation, xóa partition theo created_at có thể sai. Tính đúng **anchor/purpose/holds** trước rồi mới chọn partition strategy.

### 12.4. Bản read model và audit tables

Một ứng dụng lưu old record trong audit_history để đáp ứng forensic need, nhưng normal status API không được đọc history tự do. History cần **separate purpose, access policy, schedule, retention and disposition**; không tự coi audit tables miễn dọn.

## 13. Object storage, versioning và lifecycle rules

File/object storage có thể có **noncurrent versions, delete markers, replication, multipart uploads, temporary presigned URLs và object-lock retention**. Một action delete có thể không tương đương xóa mọi object version.

### 13.1. Các trạng thái phải quan sát

| Trạng thái | Risk/gap | Check |
| --- | --- | --- |
| Current object exists overdue | Active over-retention | Rule/hold/last-seen |
| Current deleted, old versions retained | Hidden copy | Version listing and policy |
| Delete marker created | Object invisible via normal GET | Noncurrent versions may remain |
| Replicated object still present | Cross-region residual | Replica lifecycle/evidence |
| Multipart upload abandoned | Temporary data persists | Incomplete upload expiry |
| Presigned URL still valid | Access despite pending delete | Token TTL and object status |
| Object lock/WORM active | Deletion blocked | Authorized hold/retention reason |
| Lifecycle transition to archive | Data still stored | Archive schedule, purpose and restore |
| Unknown bucket owner | No retention governance | Discovery/quarantine |
| Cross-account copy | Processor or account residual | Transfer/copy graph |

### 13.2. Lifecycle config không đủ

Một bucket rule như “expire after N days” là **policy intent**. Cần quan sát **actual versions, rule status, last successful execution, replication lag, exception counts và holds**, đặc biệt với noncurrent versions có lịch riêng.

### 13.3. Signed URL không là identity policy

URL hết hạn có thể giảm khả năng tải nhưng không xóa file hoặc bản đã download. Retention monitoring nên kết hợp **object existence + recipient/share grants + download evidence khi có + copy lifecycle**.

### 13.4. Object metadata cũng có dữ liệu

Filename `customer-name-incident-2026.pdf`, tags và audit traces có thể là personal data. Không chỉ xét file body; metadata indexes và logs có retention riêng.

## 14. Logs, traces, SIEM và diagnostic artifacts

Một lỗi retention phổ biến là **log giữ lâu hơn dữ liệu nghiệp vụ**, đôi khi chứa raw HTTP body, SQL bind values, headers, tokens, customer IDs hoặc full stack trace. Dù primary data đã xóa, SIEM/APM có thể vẫn là bản sao có giá trị nhận diện.

### 14.1. Đo toàn tuyến log

Application stdout → collector → central log service → SIEM → cold archive → vendor support export có thể tạo nhiều **retention domains**. Policy cần map **app fields, collector transforms, index retention, archive/snapshot, external recipient và DR**, không chỉ log file trên node.

### 14.2. Giảm dữ liệu ngay trước khi log

Nếu raw request body đi sang foreign collector rồi mới redact, dữ liệu đã tồn tại ở collector ingest buffer. Sử dụng **safe structured event codes, route templates, count/latency buckets, policy refs và minimal correlation** tại source; collector redaction chỉ là defense-in-depth.

### 14.3. Security audit có thể có lịch khác debug log

Incident evidence có thể được giữ hợp lệ lâu hơn operational debug traces; điều đó không cho phép trộn **full request/response** vào immutable audit store. Dùng **metadata-only audit và scoped restricted evidence** khi cần.

### 14.4. Chú ý snapshots và metrics tags

Log index có retention ngắn nhưng snapshot ở object storage dài hơn. Metrics labels chứa email, full URL, raw customer IDs cũng có thể là dữ liệu liên kết được. Kiểm **source logs, index, archive, snapshot, metrics storage và provider copies** riêng.

## 15. Queues, CDC, retries, compacted topics và DLQ

Broker thường có retention theo tuổi hoặc size, trong khi **retry topics, DLQ, compacted topics, local connector spool và stream state store** có thể giữ payload quá thời hạn.

| Thành phần | Excess retention | Signal |
| --- | --- | --- |
| Main topic | Retention config bị tăng | Effective config/policy drift |
| Compacted topic | Latest value giữ lâu | Tombstone/compaction lag |
| Retry queue | Retry tạo copies kéo dài | Oldest message age |
| DLQ | Poison messages không owner | Age, TTL, backlog |
| CDC | Full before/after images | Field/copy category |
| Outbox | Published entries không purge | Delivered_at vs due_at |
| Replica/archive | Bản tiếp tục tồn tại | Region/version inventory |
| Stream state | Deleted subject còn store | State TTL/refresh status |
| Connector spool | Upload failure giữ raw events | Last-seen age/owner |

### 15.1. Tombstone không chứng minh global erasure

Compacted log có semantics riêng; các segments, replicas, consumer stores và backups có thể giữ bytes cũ. Phân biệt **tombstone produced, compaction observed, consumer state reconciled và historical copy disposition**.

### 15.2. DLQ không phải kho miễn retention

DLQ thường chứa raw failed payload/stack traces. Đặt **category, restricted access, owner, disposition window, bounded retry/redrive và safe error metadata**. Khi không inspect được payload, giữ trong controlled quarantine với review, không mark CLEAN.

### 15.3. Retry có thể reset TTL sai

Nếu mỗi lần retry tạo event có `created_at=now`, TTL có thể kéo dài vô hạn. Giữ **original purpose/record anchor và first_seen_at**, không cho requeue tự gia hạn legal/business retention.

### 15.4. Replay sau deletion

Rebuild từ old CDC hoặc event log phải áp **current deletion/correction/ACL/retention ledger**; old event publish permission không là quyền dùng lại hôm nay.

## 16. Cache, materialized views, search và vector indexes

Cached data thường có TTL riêng; nếu TTL bắt đầu lại sau mỗi read hoặc invalidation không tới consumer, dữ liệu đã hết purpose vẫn được trả.

### 16.1. Cache expiry không vượt source authority

Với cache entries nhạy cảm, policy có thể buộc `cache_expire_at = min(cache_rule_expiry, source_authorized_expiry)`, cùng **on-read authorization** nơi phù hợp. Không để cache refresh tự kéo dài retention ngoài approved anchor.

### 16.2. Search và materialized read model

Source DB DELETE chưa chắc xóa khỏi search index. Giám sát **source deletion event → index update ACK → query visibility readback**, đồng thời thử **backfill/reindex/DR restore** để phát hiện resurrection.

### 16.3. Vector embeddings và chunks

Embedding/chunk text, metadata/source refs có thể vẫn linkable; cần **classification, source version, purpose, expiry, access, deletion và provider copy mapping**. Không gắn anonymous chỉ vì là float vector.

### 16.4. Browser/CDN/offline caches

Client cache, service workers, mobile offline store và CDN có vùng hạn quan sát riêng. Kết hợp **minimal payload, Cache-Control/no-store khi cần, short-lived capability, origin auth checks** và báo rõ những copies không thể kiểm thực tế.

### 16.5. Hai câu hỏi khác nhau

**Bytes còn tồn tại?** và **normal user có thể đọc được không?** là hai controls khác nhau. App role bị deny không chứng minh storage xóa; current table trống không chứng minh backup/snapshot trống.

## 17. Analytics, BI, lakehouse và machine learning datasets

Raw/bronze, clean/silver, aggregate/gold, feature store, notebook exports, model training/evaluation và data mart là **các copies khác nhau** với mục đích/retention riêng.

### 17.1. Cost thấp không là retention rationale

Cold archive raw PII vẫn có khả năng bị truy cập/khôi phục. Kiểm **dataset owner, purpose, source/subject linkage, partition expiry, warehouse time-travel, lake object versions, query result exports và backups**.

### 17.2. Aggregation chưa chắc anonymous

Small cohorts, repeated slicing hoặc rare attribute combinations có thể suy ra dữ liệu cá nhân. Retention policy cho aggregate có thể khác raw dataset **sau assessment**, không auto PUBLIC bởi tên bảng `daily_counts`.

### 17.3. ETL có thể phục hồi dữ liệu đã xóa

Job catch-up từ snapshot trước erasure có thể nạp lại customer vào gold layer. Filter **current deletion ledger và source access state** trước publish; kiểm lineage từ raw đến derived assets.

### 17.4. Model training/copies

Một training dataset cũ có thể còn trong feature store, evaluation set, checkpoint và downloaded notebooks. Data lifecycle cần đánh giá **models/provider controls, training-source version, retraining/unlearning feasibility và evidence limits**, không suy xóa CSV là đã “quên” hoàn toàn.

## 18. AI agents, prompt traces và memory retention

Một ứng dụng AI có thể giữ **raw prompt, tool-result data, chat history, uploaded files, retrieved chunks, vector index, agent long-term memory, evaluation traces và provider caching/backups**.

### 18.1. Prompt input và response có lifecycle khác

Output đã redact không sửa được input raw đã đưa tới model. Giảm dữ liệu tại **source query/tool projection**, kiểm stored prompts/traces và provider recipient policy.

### 18.2. Agent memory cần anchor/tenant/purpose

Memory entry nên có **source safe ref/version, category, tenant/actor ACL, purpose, last authorized use, expiry và deletion lineage**. Task kết thúc không được tự trở thành lý do giữ customer note mãi để cá nhân hóa vô thời hạn.

### 18.3. Provider feature và account có thể đổi retention

Một product có API inference, enterprise tenant, file upload, eval store và personal account; không suy “không train” là zero retention. Cần xác minh **exact tenant/provider/feature/region, data-use terms, expiry, deletion controls và subprocessors**.

### 18.4. Không tự claim model erasure

Xóa dữ liệu input không chắc xóa mọi ảnh hưởng từ model đã huấn luyện; thực hiện **applicable assessment, vendor inquiry, model lineage và technical remediation** theo case. Báo phạm vi verified, pending và unknown trung thực.

## 19. Local development, CI và dữ liệu thử nghiệm

Development pipelines có **local DB, Docker volumes, IDE history, Git history/LFS, test snapshots, CI logs, issue tickets và cloud sync**.

### 19.1. Synthetic-first

Test fixtures nên dùng **synthetic data đủ edge cases**; filename `sample.csv` không chứng minh content fake. Theo dõi **provenance, file category, allowed dev workspace và artifact expiry**.

### 19.2. CI runner và artifacts

Một CI report có thể được download hoặc gửi sang third-party test service. Monitor **runner teardown, caches, artifact retention, remote copies, screenshots và support exports**.

### 19.3. Container stop không xóa volumes

Docker/Podman named volume, VM snapshot hoặc local database vẫn còn sau container removal. Cleanup phải **scoped, owner-verified, hold-aware**; không dùng global purge để làm đẹp KPI.

### 19.4. Incident evidence trên ticket

HAR, stack trace, heap dump, screenshots và notebook outputs có thể chứa real PII/credential. Giám sát **attachment close→expiry, user download, vendor access, metadata-only reporting**, và restricted case evidence khi có authority.

## 20. Third-party, SaaS và international copies

Retention schedule của source không tự đồng bộ với **processors, subprocessors, backup vendors, AI services, remote support và external exports**.

### 20.1. Bằng chứng ngoài hệ thống

| Evidence status | Ý nghĩa |
| --- | --- |
| TRANSFER_APPROVED | Có quyền chia sẻ trong scope |
| SENT | Attempt thực hiện |
| ACKNOWLEDGED | Transport/recipient chấp nhận |
| DISPOSITION_REQUESTED | Đã yêu cầu xử lý |
| PROVIDER_ATTESTED | Provider xác nhận theo contract |
| VERIFIED_IN_SCOPE | Có readback/evidence phù hợp |
| RESTRICTED_PRESERVATION | Hold/retention obligation hợp lệ |
| UNKNOWN_RESIDUAL | Không đủ khả năng xác minh |

Một HTTP 202 không tương đương verified deletion; provider attestation cũng không nhất thiết chứng minh mọi offline downloads đã biến mất.

### 20.2. Onward processors

Một vendor có thể dùng storage, analytics, AI, support và DR ở nhiều nơi. Transfer/copy map phải gắn **exact entities, categories, purpose, retention, subprocessor changes, recipient follow-up**; không xem endpoint vendor đầu là toàn bộ scope.

### 20.3. Contract end

Khi kết thúc contract, **block new exports, revoke keys/share grants, request return/deletion, check preservation obligations và backups, track receipt and evidence**. Không lấy contract expiration làm bằng chứng bytes đã bị xóa.

### 20.4. Luật phải do owner chuyên trách xác định

Legal/Privacy review các yêu cầu retention, exceptions và cross-border obligations theo **record type, jurisdiction, recipient và ngày hiệu lực**, không tạo universal TTL theo tên quốc gia trong application.

## 21. Kiến trúc giám sát excess retention

Phân tách **policy control plane, metadata collectors, comparison engine, triage, approved disposition workers và evidence ledger**.

~~~mermaid
flowchart TD
    CATALOG[Trusted data classification inventory] --> PDP[Retention policy decision engine]
    RULES[Approved schedules and business anchors] --> PDP
    HOLDS[Hold, exception and rights ledgers] --> PDP
    DB[Database metadata collector] --> OBS[Observed copy inventory]
    OBJ[Object versions and backup inventory] --> OBS
    MQ[Broker, retries, DLQ, CDC] --> OBS
    IDX[Cache, search, AI, analytics] --> OBS
    EXT[External processor evidence] --> OBS
    PDP --> DIFF[Expected vs observed retention state]
    OBS --> DIFF
    DIFF -->|Compliant/held| DASH[Coverage and risk dashboard]
    DIFF -->|Overdue/unknown| TRIAGE[Owner review and severity]
    TRIAGE --> RESTRICT[Restrict normal access as appropriate]
    TRIAGE --> PLAN[Approved scoped disposition plan]
    PLAN --> WORKER[Least-privileged store-specific worker]
    WORKER --> VERIFY[Readback and residual-copies review]
    VERIFY --> EVIDENCE[Metadata-only evidence ledger]
    EVIDENCE --> DASH
~~~

### 21.1. Scan không cần đọc raw payload mọi lần

Ưu tiên **asset ref, class/category, anchor/due times, owner, copy kind, last observation, hold, storage TTL, source version và disposition state**. Content scanning chỉ khi cần, đúng quyền và môi trường restricted để tránh tạo PII lake trong monitoring.

### 21.2. Separation of duties

Collector chỉ có **metadata read**, worker xóa có **scoped IAM/plan/version checks**, dashboard viewer không cần quyền raw record. Với external vendor, thực thi qua approved contractual/API process, không giả delete privilege.

### 21.3. Coverage gaps không được che giấu

Unsupported store, connector expired hoặc provider unknown phải ra trạng thái **UNKNOWN**, có owner và review deadline. Không đổi thành COMPLIANT khi không quét được.

## 22. Tín hiệu phát hiện và phân loại cảnh báo

| Signal | Nguồn | Ý nghĩa |
| --- | --- | --- |
| active && due_at đã qua | Source/catalog | Candidate overdue, check hold |
| purge worker last_success quá cũ | Scheduler | Stalled disposition |
| overdue backlog size/age | Queue/worker | SLO breach risk |
| noncurrent object versions | Storage | Hidden copies |
| oldest DLQ/retry message | Broker | Forgotten payloads |
| source deletion chưa lan index | Search/CDC | Copy propagation lag |
| stale vector memory | AI pipeline | Source-derived data persists |
| observed API read after purpose end | Access audit | Active unauthorized reuse |
| hold review overdue | Hold registry | Stale preservation exception |
| unknown owner/assets | Inventory | Coverage/authority gap |
| cross-region backup copy | DR catalog | Long retention/recipient scope |
| external erasure request pending | Vendor register | Third-party residual |
| policy/config drift | IaC/runtime | TTL disabled/changed |
| scan freshness missing | Collector health | Incomplete coverage |
| schema/category upgrade | Data catalog | New retention requirements |
| restore resurrected record | DR test | Current ledger not reapplied |

### 22.1. Alert phải có severity và confidence

Một CONFIDENTIAL raw dataset còn active nhiều ngày sau due có thể ưu tiên hơn một synthetic artifact đang chờ cleanup. Đánh giá **classification, excess duration, volume, actor accessibility, copies/recipients và confidence**. Score là triage guideline, không phán định pháp lý.

### 22.2. Hold hợp lệ được ghi riêng

Đừng ẩn toàn bộ held records khỏi dashboard; đo **valid scoped holds, review overdue, missing authority, normal-access violations**. Hold bảo tồn không cho phép tiếp tục phục vụ bình thường.

### 22.3. Cảnh báo “read after expiry”

Trường hợp expired data vẫn **được đọc/đưa vào AI/marketing/export** đáng chú ý hơn chỉ tồn tại dưới restricted storage đang chờ xử lý. Ghi safe event codes, actor/task refs và purpose để phục vụ incident triage.

## 23. Cadence, sensor freshness và UNKNOWN handling

Không có một scan cadence phù hợp cho mọi store. Short-lived session cache có thể cần **event-driven invalidation**; backup DR kiểm theo schedule và restore drills; vendor confirmations theo hợp đồng.

| Asset | Event-driven | Scheduled |
| --- | --- | --- |
| DB records | Case close/subject erasure | Overdue rows vs approved rules |
| Redis/cache | Access revoke/deletion | TTL drift |
| Object versions | Delete/replicate/version event | Version age and lifecycle readback |
| DLQ/retries | Error/requeue | Oldest age/owner/TTL |
| AI memory/index | Purpose end/source correction | Provenance and expiry audit |
| Analytics | ETL/rebuild | Layer/partition lifecycle |
| CI artifacts | Job end | Aging inventories |
| Backup/DR | Snapshot/restore | Retention and revalidation drills |
| External vendors | Rights/contract end | Attestation and residual review |
| Hold ledger | Issue/release | Authority/review deadlines |

### 23.1. Alert fatigue và SLO

Risk-based severity, aggregation, owner routing, re-alert only on meaningful changes. Một grace/operational lag được phép phải có **approved scope/SLO**, không tự tăng ngưỡng cho dashboard xanh.

### 23.2. UNKNOWN có tuổi và trách nhiệm

Lưu **last_observed_at, failure reason, owner, expected cadence, review_due, last approval**. Không tính unknown vào numerator “compliant”. Khi rủi ro cao, có thể **restrict further exports hoặc manual review** đến khi visibility hồi phục.

## 24. SQL minh họa: tìm bản sao đã quá hạn mà không đọc raw PII

Truy vấn giám sát nên chạy trên **metadata retention index được kiểm soát**, không quét `SELECT *` mọi bảng khách hàng và chuyển dữ liệu thô sang dashboard. Một index minh họa có: `asset_safe_ref`, `source_version`, `record_class`, `policy_ref`, `anchor_at`, `due_at`, `store_kind`, `copy_parent_ref`, `observed_state`, `last_observed_at`, `disposition_state` và `owner_safe_ref`.

### 24.1. Candidate overdue, loại trừ hold đang hợp lệ

~~~sql
-- PostgreSQL-style SQL minh họa trên retention metadata store.
-- :as_of và :min_observed_at phải là trusted bound parameters.
-- Query CHỈ tạo candidate alerts, không tự ra lệnh DELETE.
SELECT
    a.asset_safe_ref,
    a.record_class_code,
    a.policy_ref,
    a.store_kind,
    a.due_at,
    a.owner_safe_ref,
    a.observed_state,
    a.last_observed_at
FROM retention_asset_index AS a
WHERE a.due_at IS NOT NULL
  AND a.due_at < :as_of
  AND a.last_observed_at >= :min_observed_at
  AND a.observed_state IN ('PRESENT', 'READABLE', 'COPY_PRESENT')
  AND a.disposition_state NOT IN ('VERIFIED_IN_SCOPE')
  AND NOT EXISTS (
      SELECT 1
      FROM authorized_retention_hold AS h
      WHERE h.asset_safe_ref = a.asset_safe_ref
        AND h.hold_state = 'ACTIVE'
        AND h.valid_from <= :as_of
        AND (h.valid_until IS NULL OR h.valid_until > :as_of)
        AND h.approval_state = 'VERIFIED'
  )
ORDER BY a.due_at ASC, a.asset_safe_ref ASC
LIMIT :approved_batch_size;
~~~

**Giới hạn:** Query không chứng minh **retention schedule/categorization** của mọi row đúng và không biết external provider copies ngoài index. `valid_until IS NULL` chỉ hợp lệ nếu chính sách cho hold không định ngày cuối với periodic review; thiếu thời hạn hoặc approval có thể là **UNKNOWN**, không tự coi hold vĩnh viễn.

### 24.2. Tìm assets thiếu rule, owner hoặc observation

~~~sql
SELECT
    asset_safe_ref,
    store_kind,
    record_class_code,
    policy_ref,
    owner_safe_ref,
    last_observed_at
FROM retention_asset_index
WHERE policy_ref IS NULL
   OR owner_safe_ref IS NULL
   OR due_at IS NULL
   OR last_observed_at IS NULL
   OR last_observed_at < :freshness_cutoff
ORDER BY last_observed_at NULLS FIRST
LIMIT :approved_batch_size;
~~~

Tập này là **coverage gap cần triage**, không phải danh sách mặc định có thể xóa. Một policy có retention trigger phụ thuộc event chưa xảy ra có thể có `due_at` rỗng hợp lệ, nhưng phải có **approved pending anchor state**, không nhầm với missing classification.

### 24.3. Tìm lag giữa source deletion và derived copies

~~~sql
SELECT
    c.copy_safe_ref,
    c.source_safe_ref,
    c.store_kind,
    c.last_observed_at,
    s.deletion_request_safe_ref
FROM derived_copy_index AS c
JOIN source_lifecycle_ledger AS s
  ON s.source_safe_ref = c.source_safe_ref
WHERE s.current_state = 'DELETED_OR_RESTRICTED'
  AND c.current_state IN ('PRESENT', 'READABLE')
  AND NOT EXISTS (
      SELECT 1
      FROM authorized_retention_hold AS h
      WHERE h.asset_safe_ref = c.copy_safe_ref
        AND h.hold_state = 'ACTIVE'
        AND h.approval_state = 'VERIFIED'
  )
ORDER BY c.last_observed_at ASC
LIMIT :approved_batch_size;
~~~

Trong hệ thống thật cần **same tenant/source version/scope joins, destination-specific retention và preservation exceptions**, không tự kết luận mọi held source phải xóa derived copy.

### 24.4. Không lấy timestamp từ client làm source of truth

Một app client có thể gửi `last_modified` khác lịch business. Query phải dùng **trusted retention index** được build từ approved source events và policy registry. Với historical migrations phải lưu **timestamp provenance** và tránh đồng nhất `migration_time` với `created_at`.

### 24.5. Query cũng cần access minimization

Monitor không cần full customer ID, body, passport hoặc record content. Dùng **opaque safe refs**, hạn quyền read-only đối với retention metadata, lưu **safe aggregations** và tách restricted case evidence. Không in bind parameters chứa sensitive identifiers vào SQL diagnostics.

## 25. Policy-as-code cho excess retention monitoring

YAML dưới đây là **mô hình registry nội bộ minh họa**, không phải cấu hình chuẩn của PostgreSQL, S3, Kafka, Redis, Elasticsearch, Azure, OpenTelemetry hay vendor DLP. Một declaration không tự bật TTL hoặc xóa dữ liệu. Cần **adapter per store, approved owner, runtime policy enforcement và evidence readback**.

~~~yaml
policy_id: excess-retention-monitoring-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
topic: Excess retention

sources_of_truth:
  data_inventory: verified-asset-source-field-and-copy-registry
  classification: approved-category-label-and-provenance-catalog
  processing_purpose: current-purpose-and-recipient-authority
  retention_schedule: records-approved-versioned-rules
  business_anchor: trusted-record-lifecycle-events
  legal_hold: case-scoped-authorized-hold-ledger
  deletion: current-erasure-correction-revocation-ledger
  role_authorization: approved-actuator-and-operator-permissions
  transfer_ledger: approved-processor-subprocessor-copy-register

defaults:
  unknown_asset_owner: RESTRICT_AND_REVIEW
  missing_classification: UNKNOWN_NOT_COMPLIANT
  missing_retention_rule: UNKNOWN_NOT_COMPLIANT
  ambiguous_anchor: REVIEW_NO_AUTO_DELETE
  absent_or_stale_store_observation: UNKNOWN
  unverified_hold: REVIEW_NO_AUTO_DELETE
  verified_hold: PRESERVE_WITH_RESTRICTED_ACCESS
  active_use_after_expiry: ALERT_HIGH_AND_CONTAIN
  expired_without_hold: DISPOSITION_REVIEW
  scan_failure: REPORT_COVERAGE_GAP
  deletion_ack_only: NOT_VERIFIED
  provider_attestation_only: ATTESTED_NOT_RAW_BYTE_PROOF
  hard_delete_outside_approved_scope: DENY
  raw_payload_log_on_error: DENY
  restore_without_current_policy_replay: DENY_SERVING

record_class_rules:
  - id: session-cache
    owner_ref: identity-session-owner
    data_category: linkable_session_state
    purpose_ref: active-session-only
    anchor_event: verified-session-expiry-or-revocation
    retention_rule_ref: approved-session-lifecycle
    permitted_store_classes:
      - app-cache
      - session-index
    prohibited_long_term_copies:
      - general-debug-logs
      - generic-data-lake
    disposition:
      source: EXPIRE_OR_REVOKE
      dependent_caches: INVALIDATE
      monitoring: VERIFY_NON_READABLE_AND_EXPIRY

  - id: support-case
    owner_ref: approved-support-records-owner
    data_categories:
      - personal_contact
      - unstructured_personal_content
    purpose_ref: resolve-scoped-customer-support-case
    anchor_event: verified-case-closure
    retention_rule_ref: approved-case-record-schedule
    special_checks:
      - free-text-and-attachments-provenance
      - separate-evidence-hold-ledger
      - restricted-external-vendor-copy-register
    disposition:
      normal_copy: DELETE_OR_REDACT_ACCORDING_TO_RULE
      held_copy: PRESERVE_RESTRICTED
      search_and_ai: DELETE_OR_REBUILD_APPROVED_DERIVED
      evidence: VERIFY_PER_STORE

  - id: operational-logs
    owner_ref: observability-owner
    data_category: operational-metadata
    anchor_event: event-written-to-approved-source-log
    retention_rule_ref: approved-diagnostics-log-schedule
    field_contract:
      allow:
        - safe-event-code
        - route-template
        - error-class
        - duration-bucket
        - policy-version
      deny:
        - raw-http-body
        - live-authentication-secret
        - full-sql-bind-values
        - identity-document
        - raw-signed-url
    copies:
      - node-agent
      - log-index
      - cold-archive
      - siem-processor
    monitoring: CHECK_EVERY_COPY_AND_LOG_SCHEMA

  - id: ai-support-derived
    owner_ref: approved-ai-product-owner
    data_categories:
      - derived-sensitive
      - linkable-identifier
    anchor_event: verified-source-purpose-or-conversation-end
    retention_rule_ref: approved-ai-request-and-memory-schedule
    copy_types:
      - prompt
      - tool-response
      - model-trace
      - vector-chunk
      - agent-memory
      - provider-cache
    disposition:
      on-source-revocation: RECHECK_ACL_AND_DELETE_OR_RESTRICT
      on-purpose-end: APPLY_APPROVED_RULE
      external_copies: FOLLOWUP_AND_REPORT_EVIDENCE_LEVEL

  - id: backup-snapshot
    owner_ref: disaster-recovery-owner
    purpose_ref: approved-disaster-recovery
    anchor_event: snapshot-creation
    retention_rule_ref: approved-backup-rotation
    required_checks:
      - source-category-and-key-access
      - region-and-copy-location
      - immutability-and-hold
      - full-and-incremental-dependency
      - restore-reapplies-current-deletion-ledger
    disposition:
      expire_according_to_backup_policy: true
      no_claim_per-subject-physical-delete_without_evidence: true

copy_inventory:
  required_fields:
    - asset_safe_ref
    - source_safe_ref_and_version
    - record_class_and_category
    - approved_purpose_ref
    - store_kind_and_location_ref
    - copy_parent_ref
    - owner_safe_ref
    - expiry_rule_and_anchor_ref
    - hold_ref_if_applicable
    - last_observed_at
    - disposition_state_and_evidence_ref
  discovery_sources:
    - database-tables-and-archive-manifests
    - object-version-inventories
    - broker-topic-retry-dlq-catalog
    - cache-and-search-index-metadata
    - analytics-feature-and-ai-asset-catalog
    - ci-artifact-and-developer-copy-register
    - cloud-backup-and-snapshot-inventories
    - vendor-processor-register

monitoring:
  expected_check_types:
    - expiry-versus-observed-present
    - current-access-after-purpose-end
    - scheduler-job-health-and-purge-lag
    - invalid-or-unreviewed-legal-holds
    - object-noncurrent-versions-and-replicas
    - dlq-oldest-age-and-retry-reset
    - source-to-copy-deletion-propagation
    - restore-data-resurrection
    - retention-policy-config-drift
    - unverified-processor-disposition
    - inventory-and-connector-freshness
  risk_factors:
    - effective-data-category
    - overdue-duration
    - accessible-after-expiry
    - data-volume
    - number-and-type-of-recipients
    - evidence-confidence
    - unknown-copies
  cadence:
    event_triggers:
      - source-purpose-ended
      - account-or-token-revoked
      - privacy-rights-request-verified
      - new-copy-created
      - legal-hold-issued-or-released
      - backup-restore-or-replay
    periodic:
      - owner-approved-risk-based-schedule
  unknown_state:
    never_report_as_compliant: true
    assign-owner-and-review-deadline: true
    block-sensitive-new-use-if-risk-requires: true

disposition_enforcement:
  require-current-owner-and-task: true
  require-rule-version-and-source-anchor: true
  require-verified-hold-check: true
  require-exact-target-and-record-scope: true
  require-store-specific-worker-grants: true
  require-idempotency-and-concurrency-fencing: true
  prevent-global-wildcard-cleanup: true
  require-observed-post-action-state: true
  keep-raw-payload-out-of-audit: true
  unknown-external-copies-remain-open: true

evidence_states:
  - DISCOVERED
  - ACTIVE
  - DUE
  - RESTRICTED
  - DISPOSITION_REQUESTED
  - ACKNOWLEDGED
  - VERIFIED_IN_SCOPE
  - RESTRICTED_PRESERVATION
  - PENDING_EXTERNAL
  - UNKNOWN_RESIDUAL

change_review:
  triggers:
    - new-record-class-category-or-source
    - new-expiry-anchor-or-retention-rule
    - new-object-versioning-backup-region-or-snapshot-policy
    - new-schema-log-field-broker-topic-or-dlq
    - new-analytics-ai-feature-or-provider
    - new-data-export-processor-or-subprocessor
    - new-legal-hold-or-data-rights-rule
    - scan-connector-visibility-degraded
    - retention-breach-or-restore-resurrection
~~~

### 25.1. Policy-as-code cần compiled enforcement

Mỗi `retention_rule_ref` phải mapping tới **approved schedule với duration/anchor/condition**; adapter cho object storage, DB, broker và vendor có semantics khác. Không coi `state: APPROVED_POLICY` là chứng cứ runtime TTL job đang chạy.

### 25.2. Scope theo source, recipient và purpose

Một record class có thể có nhiều copies với lịch khác: **operational copy, archived financial evidence, restricted legal hold, backup và external recipient**. Không áp một `expire_at` toàn cục mà không rõ nguồn/purpose/authority.

### 25.3. UNKNOWN là outcome hợp lệ, không là lỗi phải ép xanh

Nếu policy bị thiếu, sensor mất quyền, object encrypted không đọc được hoặc vendor chưa xác nhận, ghi **UNKNOWN** và review. Không tự bật “compliant=true” để tránh alert.

## 26. Pseudocode: phát hiện excess retention từ metadata

Mã giả Python bên dưới có các service interface minh họa; không chạy trên production. Logic làm rõ **nguồn thời gian/retention đáng tin, observation freshness, hold authority, actor access và policy version**. Cần thêm transaction isolation, distributed scheduling, error retries và authn khi triển khai thật.

~~~python
def classify_retention_observation(asset, now_utc, services):
    catalog = services.data_catalog.verified_current(asset.safe_ref)
    if catalog is None:
        return {"state": "UNKNOWN", "reason": "catalog_missing"}

    owner = services.owners.current_for(catalog)
    if owner is None:
        return {"state": "UNKNOWN", "reason": "owner_missing"}

    rule = services.retention_rules.current_approved_rule(
        catalog.record_class, catalog.purpose_ref, catalog.source_ref
    )
    if rule is None:
        return {"state": "UNKNOWN", "reason": "schedule_missing"}

    anchor = services.lifecycle.trusted_anchor(
        catalog.source_ref, rule.anchor_event_ref
    )
    if anchor is None:
        return {"state": "REVIEW", "reason": "anchor_unverified"}

    observed = services.store_observations.current_metadata(asset.safe_ref)
    if observed is None or not services.sensors.is_fresh(
        observed, rule.monitoring_cadence_ref, now_utc
    ):
        return {"state": "UNKNOWN", "reason": "observation_stale"}

    hold = services.holds.current_verified_hold(
        asset.safe_ref, catalog.source_ref, now_utc
    )
    if hold is not None:
        if not services.holds.is_scoped_and_reviewed(hold):
            return {"state": "REVIEW", "reason": "hold_review_required"}
        return {
            "state": "RESTRICTED_PRESERVATION",
            "safe_hold_ref": hold.safe_ref,
        }

    if services.holds.has_unverified_hold_candidate(asset.safe_ref):
        return {"state": "REVIEW", "reason": "hold_authority_unknown"}

    expiry = services.retention_rules.calculate_applicable_expiry(
        rule=rule,
        trusted_anchor=anchor,
        source_state=catalog.lifecycle_state,
        now_utc=now_utc,
    )
    if expiry is None:
        return {"state": "REVIEW", "reason": "clock_unresolved"}

    if services.rights.current_restriction_requires_earlier_action(
        catalog, asset, now_utc
    ):
        # Không bỏ qua legal holds và record-specific obligations;
        # quyền xóa cần quyết định có thẩm quyền.
        expiry = services.rights.approved_earlier_disposition_date(
            catalog, asset, expiry
        )

    if now_utc < expiry:
        return {"state": "WITHIN_APPROVED_RETENTION"}

    if observed.state in ("ABSENT_VERIFIED", "DISPOSED_VERIFIED"):
        return {"state": "VERIFIED_IN_SCOPE",
                "evidence_ref": observed.safe_evidence_ref}

    if observed.state in ("PRESENT", "READABLE", "COPY_PRESENT"):
        risk = services.risk.assess_metadata_only(
            category=catalog.categories,
            overdue_duration=now_utc - expiry,
            recipient_count=asset.recipient_count,
            accessible=observed.readable_by_normal_role,
            evidence_confidence=observed.confidence,
        )
        return {
            "state": "OVERDUE_PRESENT",
            "risk_tier": risk.safe_tier,
            "owner_ref": owner.safe_ref,
            "rule_ref": rule.safe_ref,
        }

    return {"state": "UNKNOWN", "reason": "observation_ambiguous"}
~~~

### 26.1. Cần tính đúng luật/calendar

`calculate_applicable_expiry` là một **abstraction**, không phải cứ `anchor + 30*86400`. Một rule có thể dựa **calendar months, local business date, contract close hoặc end of legal hold**. Test time zones, DST, leap years và rule versions.

### 26.2. Readback chỉ trong scope

`ABSENT_VERIFIED` từ object store A không chứng minh SaaS B đã xóa. Evidence phải chỉ rõ **copy IDs, region/store, observation time, identity/permission scope**, và Unknown external copies giữ trạng thái riêng.

### 26.3. Không tự xóa khi engine trả OVERDUE_PRESENT

Detection là **candidate finding**. Phải đi qua **owner/hold check, approved disposition, store-specific action, concurrency/version revalidation và evidence readback** trước khi ghi hoàn thành.

## 27. Pseudocode: disposition có scope, hold check và readback

Detection và deletion phải là hai workflows tách biệt. Một worker tự động có thể gây mất dữ liệu hợp pháp nếu **hold xuất hiện giữa lúc scan và purge**, record class thay đổi, tenant bị nhầm, hoặc một dataset cần giữ để điều tra.

~~~python
def execute_approved_retention_disposition(
    actor, approved_plan_ref, services
):
    identity = services.identity.require_authenticated(actor)
    plan = services.disposition_plans.current_approved(approved_plan_ref)
    if plan is None:
        return {"status": "DENIED", "reason": "plan_not_approved"}

    if not services.authz.can_execute_scoped_disposition(identity, plan):
        return {"status": "DENIED", "reason": "actor_not_authorized"}

    asset = services.copy_ledger.get_verified_asset(plan.asset_safe_ref)
    if asset is None:
        return {"status": "REVIEW", "reason": "asset_not_found"}

    # Fencing: plan không được dùng sau khi bản ghi, policy,
    # owner hoặc store/tenant scope đã thay đổi.
    if not services.disposition_plans.still_matches_current_state(
        plan=plan,
        asset=asset,
        expected_source_version=plan.source_version,
        expected_policy_version=plan.policy_version,
        exact_store_ref=plan.store_ref,
        exact_tenant_ref=plan.tenant_ref,
    ):
        return {"status": "REVIEW", "reason": "plan_stale"}

    # Lần kiểm cuối trước hành động destructive.
    if services.holds.has_verified_or_unresolved_candidate(
        asset, plan.evaluation_time_utc
    ):
        services.copy_ledger.restrict_normal_processing_if_approved(asset)
        return {"status": "PRESERVE_OR_REVIEW", "reason": "hold_present"}

    if not services.retention_rules.disposition_currently_due(
        asset, plan, services.clock.trusted_now_utc()
    ):
        return {"status": "REVIEW", "reason": "due_state_changed"}

    if not services.stores.exact_target_is_owned_and_in_scope(
        asset.safe_ref, plan.store_ref, plan.tenant_ref
    ):
        return {"status": "DENIED", "reason": "target_scope_unknown"}

    if plan.action not in services.disposition.allowed_actions(asset, plan):
        return {"status": "DENIED", "reason": "action_unapproved"}

    with services.operations.idempotent_scoped_operation(
        operation_ref=plan.safe_operation_ref
    ) as operation:
        if operation.readback_verified_in_scope:
            return {"status": "ALREADY_VERIFIED_IN_SCOPE"}

        services.access.restrict_normal_access_if_applicable(asset, plan)
        requested = services.store_specific_worker.execute_exact_action(
            asset_ref=asset.safe_ref,
            store_ref=plan.store_ref,
            action=plan.action,
            expected_version=plan.source_version,
            delete_scope=plan.explicit_targets,
        )
        services.copy_ledger.record_request_metadata_only(
            asset.safe_ref,
            requested.safe_operation_ref,
            requested.safe_result_code,
        )

    # Không dùng request.ack làm bằng chứng disposal.
    observed = services.store_observations.readback_in_approved_scope(
        asset.safe_ref, plan
    )

    if observed is None:
        services.copy_ledger.mark_pending_or_unknown(asset.safe_ref)
        return {"status": "PENDING_VERIFICATION"}

    if services.evidence.confirmed_disposition_in_scope(plan, observed):
        services.copy_ledger.mark_verified(
            asset.safe_ref, observed.safe_evidence_ref
        )
        services.derived_copies.queue_reconciliation(
            asset.source_safe_ref, plan
        )
        return {"status": "VERIFIED_CURRENT_TARGET_ONLY"}

    services.copy_ledger.mark_residual_or_failed(
        asset.safe_ref, observed.safe_status_code
    )
    return {"status": "RESIDUAL_OR_FAILED"}
~~~

### 27.1. Pseudocode không tự triển khai secure erase

Mỗi store có semantics khác: **SQL logical delete/MVCC, object version delete, queue tombstone, cache invalidation, provider API, cryptographic erasure**. Store-specific adapter phải có approved operations, safeguards và limitations; không viết một `delete(path)` cho mọi loại dữ liệu.

### 27.2. Recheck hold ngay trước hành động

Nếu hold mới xuất hiện sau scan, một scheduled purge không được tiếp tục theo approval cũ. Cần **atomicity/fencing** trong kiến trúc để tránh race giữa hold issue và delete; trong nhiều hệ này cần transactions, locks hoặc coordination, không chỉ hai hàm if.

### 27.3. Không cho monitoring tự nâng quyền

Một dashboard không nên có API xóa wildcard trên storage. Worker dùng **least-privileged service identity** cho đúng store/tenant/record class và owner-approved operation; lưu trace metadata-only.

### 27.4. External processors cần workflow riêng

Nếu copy ở vendor, `execute_exact_action` có thể chỉ là **contractual deletion request**, không là delete trên disk. Phân biệt **request sent, provider acknowledged, evidence verified và residual unknown**; không gắn `VERIFIED` chỉ vì HTTP 200.

### 27.5. Tính idempotent quan trọng

Job có thể retry sau timeout. Dùng **stable operation refs, expected version, completion state** để tránh xóa thêm bản không nằm trong plan hoặc báo hai lần. Các retries không được làm reset due date.

## 28. Evidence model: biết điều gì được xác minh

Một retention system mạnh ghi lại **intended rule, observed state, action và evidence confidence**. Không thể kết luận từ một Boolean `deleted=true`.

### 28.1. Các cấp bằng chứng

| Cấp | Ví dụ | Kết luận hợp lý |
| --- | --- | --- |
| POLICY_INTENT | Bucket có lifecycle rule | Có cấu hình dự kiến |
| REQUESTED | Purge API đã nhận request | Thao tác được yêu cầu |
| ACKNOWLEDGED | Store trả accepted | Hành động được nhận theo semantics |
| LOGICAL_READBACK | Normal query không còn row | Current logical view không phục vụ row |
| STORE_VERSION_READBACK | Các version/target đã kiểm không còn | Verified trong object/version scope |
| COPY_CHAIN_RECONCILED | Các derived stores identified được kiểm | Phạm vi đã map được xử lý |
| PROVIDER_ATTESTED | Vendor xác nhận bằng process | Phụ thuộc provider evidence, không tự thấy bytes |
| RESTORE_REVALIDATED | DR test áp deletion/ACL ledger | Không resurrect trong test scope |
| RESIDUAL_UNKNOWN | Không kiểm external/download/backup | Không thể claim toàn bộ copies xóa |

### 28.2. Mẫu evidence JSON minh họa

~~~json
{
  "evidence_id": "retention-check-safe-00017",
  "asset_safe_ref": "copy-opaque-214",
  "source_safe_ref": "record-opaque-933",
  "record_class_ref": "support-case-record",
  "policy_ref": "approved-retention-schedule-v8",
  "anchor_event_ref": "verified-case-close-event",
  "applicable_due_at": "2026-09-30T00:00:00Z",
  "evaluation_as_of": "2026-11-30T00:00:00Z",
  "store_class": "search-index",
  "observed_state": "ABSENT_IN_APPROVED_READBACK_SCOPE",
  "disposition_operation_ref": "safe-disposition-op-88",
  "disposition_status": "VERIFIED_IN_SCOPE",
  "verification_method": "scoped-query-and-source-version-check",
  "last_observed_at": "2026-11-30T00:00:00Z",
  "remaining_copy_states": {
    "primary_search_index": "VERIFIED_IN_SCOPE",
    "backup_snapshot": "RESTRICTED_RETENTION_REVIEW",
    "external_processor": "UNKNOWN_RESIDUAL"
  },
  "safe_owner_ref": "approved-support-records-owner",
  "evidence_access_class": "INTERNAL_RESTRICTED_METADATA"
}
~~~

Mốc ngày trong JSON là **số liệu minh họa**, không phải retention bắt buộc hay trạng thái của một subject thật.

### 28.3. Bằng chứng cần chữ ký/integrity theo risk

Với chứng cứ compliance quan trọng, bảo vệ **integrity, time source, auditor access, versioned source of truth và tamper-evident log** theo policy. Bằng chứng không nhất thiết lưu raw data; đủ **safe refs, stable content-free hashes khi phù hợp và signed operation metadata**, tránh biến evidence store thành archive PII mới.

### 28.4. Khi kết luận VERIFIED_IN_SCOPE

Phải nêu rõ **which copies/stores and APIs were actually inspected**, thời điểm readback, permission of verifier và known omissions. “Verified at primary DB” không tương đương “all backups and vendor copies verified”.

### 28.5. Evidence retention cũng cần schedule

Một audit ledger giữ bản ghi monitoring quá lâu có thể thành excess retention mới. Thiết kế **minimal fields, category, purpose, retention và scoped preservation**; không lưu full SQL payload/screenshots chỉ để chứng minh xóa.

## 29. Monitoring dashboard và alert triage

Một dashboard có giá trị ra quyết định, không chỉ số đỏ/xanh. Nên hiển thị **phạm vi được quan sát, mức overdue, khả năng truy cập, loại dữ liệu, hold, owner và trạng thái copies**.

### 29.1. Views đề xuất

1. **Retention coverage:** % assets/flows có rule, category, owner, anchor và recent observation.
2. **Due/overdue:** số lượng và tuổi asset chưa disposition, group by store/class/risk.
3. **Active data reuse:** post-expiry reads/exports/AI processing theo safe event codes.
4. **Copy lineage gaps:** source-deleted but derived copy still present/pending.
5. **Purge worker health:** errors, age of oldest pending, retries, last success.
6. **Hold governance:** valid holds, stale review, holds không verified.
7. **External copies:** processors due, vendor attestations, pending/unknown.
8. **Restore risk:** backups/DR copies và source deletion replay status.
9. **Policy drift:** TTL disabled/extended, schema fields thay category, new stores.
10. **Unknown visibility:** stale sensors, unowned datasets, vendor/region gaps.

### 29.2. Một alert nên trả lời gì?

Ví dụ an toàn:

~~~json
{
  "event_code": "RETENTION_OVERDUE_PRESENT",
  "safe_asset_ref": "asset-opaque-93",
  "store_class": "dlq",
  "record_class": "support-case-event",
  "category_code": "unstructured_personal_content",
  "policy_ref": "approved-case-retention-v8",
  "overdue_age_bucket": "30_to_90_days",
  "copy_status": "PRESENT",
  "accessibility": "RESTRICTED_REQUIRED",
  "owner_safe_ref": "messaging-records-owner",
  "hold_status": "NO_VERIFIED_HOLD",
  "sensor_freshness": "WITHIN_APPROVED_WINDOW",
  "next_action": "REVIEW_AND_RESTRICT",
  "payload_included": false
}
~~~

Alert không chứa raw message body, phone/email, signed URLs hay personal identifiers. Nếu safe refs còn linkable, dashboard permissions/retention vẫn phải kiểm.

### 29.3. Alert ưu tiên theo incident potential

- **Critical/high:** active secrets/identity evidence vẫn accessible sau due, uncontrolled recipient export, current source deletion bypass.
- **Elevated:** large raw PII archives overdue, repeated purge failures, massive DLQ backlog, external processor beyond approved period.
- **Review:** UNKNOWN source/hold, stale sensor, minor low-risk late jobs trong approved window.
- **Informational:** within-window lag, valid preservation, scheduled archive with proof.

Các tier là **phác thảo**, không áp cứng severity cho mọi tổ chức. Điều kiện thực do data owner/Security/Privacy chọn.

### 29.4. Avoid duplicate alerts bằng issue correlation

Một source record có 10 copies có thể tạo 10 findings nhưng nên có **parent incident/asset lineage** để điều phối; vẫn giữ **per-copy disposition evidence**. Không suppress một vendor copy UNKNOWN chỉ vì primary database đã xóa.

### 29.5. Dashboard phải có status UNKNOWN riêng

Một “green” view có 99% observed nhưng bỏ toàn bộ unknown backup locations sẽ gây false assurance. Hiển thị **coverage denominator, last checked, data owners và pending external confirmations**.

## 30. KPI, SLO và ví dụ tính toán

| KPI | Cách tính | Giới hạn diễn giải |
| --- | --- | --- |
| **Retention policy coverage** | Assets có verified applicable rule / discovered assets | UNKNOWN cần nằm mẫu số |
| **Anchor provenance coverage** | Assets có trusted anchor / applicable assets | Missing business event có thể hợp lệ pending |
| **Observed-copy coverage** | Copies có fresh observation / discovered copies | Không tự chứng minh all copies discovered |
| **Overdue-present rate** | Verified overdue copies vẫn present / observed due copies | Held copies tách riêng |
| **Overdue data age** | Percentiles/days past due cho due copies | Severity cần category/access |
| **Purge lag** | Time từ approved due đến verified disposition | Operational allowance cần được duyệt |
| **Failed disposition rate** | Failed/unknown operations / attempted operations | Request ACK không là success |
| **Post-expiry access events** | Authorized/unauthorized normal use sau due | Sensor blind spots |
| **Hold freshness** | Valid reviewed holds / active holds | Hold không là normal processing right |
| **Copy propagation completion** | Source deletion có derived-copy reconciliation / scoped deletions | Unknown recipients còn |
| **DLQ/queue overdue share** | Messages quá rule / inventoried messages | Compaction/retry semantics khác |
| **Object noncurrent backlog** | Old versions beyond approved policy | Lifecycle config ≠ actual state |
| **Backup restore compliance** | DR drills reapply deletion/ACL / tested drills | Một drill không bao phủ mọi snapshot |
| **Processor disposition latency** | Request→provider confirmation/readback | Provider ACK không luôn verified |
| **Unknown asset rate** | Missing category/owner/purpose/rule/observation / discovered | Zero when scanner blind là sai |
| **False positive rate** | Valid exceptions mislabeled overdue / reviewed alerts | Cần adjudication labels |
| **Sensitive copy volume** | Bytes/objects by category past due | Bytes ít vẫn có credential |
| **Rule drift detection time** | Change→observed alert | Runtime paths có thể bypass |
| **Business task correctness** | Valid archival/finance/incident workflows succeed | Deny-all không là tuân thủ |
| **Evidence completeness** | Per-copy verified/pending/unknown states present / tracked copies | Proof class phải nêu |

### 30.1. Ví dụ coverage có mẫu số trung thực

Giả sử inventory phát hiện **500 data-copy classes/assets**: **300** có owner, policy, classification, trusted anchor và observation mới; **80** có rule nhưng chưa kiểm job/TTL thực; **50** vendor/AI copies chỉ có attestation cũ; **40** legacy datasets thiếu owner; **30** encrypted/unsupported assets chưa biết content. **Verified monitoring coverage = 300/500 = 60%**. Không được báo 300/300 = 100% bằng cách bỏ 200 assets chưa xác minh khỏi mẫu.

### 30.2. Ví dụ tính overdue và hold riêng

Trong **200 copies đến hạn** (giả định không có chồng lắp state), **120** đã được xác minh disposition, **25** có hold hợp lệ và access restricted, **30** vẫn PRESENT vượt hạn, **15** đang pending verification, **10** UNKNOWN vì sensor fail. Không ghi “145/200 disposed”. Báo **120 verified**, **25 lawfully preserved**, **30 overdue present**, **15 pending**, **10 unknown**; compliance interpretation cần dựa policy của từng class.

### 30.3. Độ trễ cần xem cùng category

Một job chậm 12 giờ với anonymous synthetic fixture và một identity scan bị truy cập sau due 10 phút có rủi ro khác nhau. Tính **overdue age, data category, accessibility, number of copies, recipient risk**, không chỉ rank theo số ngày.

### 30.4. SLO không là pháp lý

Một operational SLO như “purge job trong cửa sổ bảo trì đã duyệt” không tự thay retention deadline pháp lý. SLO được **business/Records/Legal phê duyệt** cần nối với obligations thực; nếu SLO và luật xung đột, phải sửa control, không sửa dashboard threshold để hợp thức hóa.

### 30.5. Cumulative copies

Một source có 1 primary record nhưng 12 downstream copies làm exposure lớn hơn. Có thể đo **copies per source, % with owner/retention, % due/verified, % external unknown**, tránh chỉ đếm source rows.

## 31. False positives, false negatives và chất lượng dữ liệu giám sát

Monitoring có thể sai nếu mapping retention thiếu hoặc sensors không đủ tầm nhìn. Cần **confidence và human review** phù hợp trước destructive action.

### 31.1. False positives

- Record được giữ đúng luật/hợp đồng nhưng metadata thiếu **verified hold**.
- Anchor khác `created_at`, ví dụ case chưa đóng.
- Object backup phải giữ do incremental dependency và approved schedule.
- Sensor nhìn thấy delete marker/version khác với actual effective copy.
- Timezone/calendar calculation nhầm mốc.
- Owner được duyệt exception nhưng chưa sync registry.
- APM index đã xóa, nhưng metadata catalog chưa cập nhật observation.

Khắc phục bằng **trusted source-of-truth events, hold/exception reconciliation và store-specific evidence**, không disable toàn policy.

### 31.2. False negatives

- Dữ liệu raw nằm trong **new vendor SaaS/CI/AI tool** chưa inventoried.
- Deleted record vẫn nằm trong **noncurrent object versions** hoặc backups.
- Masked dataset được đánh nhãn PUBLIC dù có thể re-identify.
- DLQ requeue reset created timestamp.
- Purge worker tự báo SUCCESS trước readback.
- Connector không có quyền list object versions hoặc archive.
- Logs collector giữ raw payload trước redaction.
- Old backup restore nạp lại data deleted.
- One-off export ở Downloads/personal cloud không có lineage.

Khắc phục bằng **discovery expansion, integration tests, sampling đúng quyền, copy graph và UNKNOWN reporting**; không giả 0 detected = 0 risk.

### 31.3. Human-in-the-loop

Reviewer cần xem **approved schedule, owner, purpose, hold, data category, observed store/copy state và impact**. Hạn chế raw data exposure trong review UI; nếu cần inspect content, dùng **restricted workflow** với authorization.

### 31.4. Calibration bằng synthetic cases

Sinh test fixtures có **valid hold, expired hold, missing anchor, overlapping rules, noncurrent version, DLQ stale, deleted source with live search document, delayed provider ACK, UTC edge cases** để đo precision/recall của detector. Không tải raw production personal data vào monitoring CI để kiểm.

### 31.5. Sampling phải nói rõ phạm vi

Nếu chỉ sample 1% rows của một lake, zero violations trong sample không chứng minh 100% compliant. Dashboard ghi **sampling strategy, coverage, confidence, last scan**, phân biệt policy enforcement và probabilistic detection.

## 32. Incident response khi phát hiện excess retention

Khi phát hiện dữ liệu nhạy cảm bị lưu quá mục đích, cần phản ứng có kiểm soát để **giảm tiếp xúc, giữ evidence hợp lệ và sửa nguyên nhân**. Không tự động xóa vô tội vạ nếu có legal hold hoặc incident preservation.

### 32.1. Runbook mười bước

1. **Confirm signal:** asset/copy safe refs, record class, actual due rule/version, anchor.
2. **Check classification:** personal identifiers, identity evidence, secrets, financial, linked derived data.
3. **Check holds/authority:** legal hold, statutory/contract obligations, active exceptions.
4. **Contain risky use:** restrict normal access, disable unapproved exports/AI usage if justified.
5. **Map lineage:** primary, replica, cache, search, queue, AI, logs, backups, vendors.
6. **Assess exposure:** who accessed/read/exported after due and what sensor coverage exists.
7. **Plan disposition:** owner/Legal/Privacy/Security approve store-specific actions.
8. **Execute/reconcile:** target-by-target scoped purge/redaction/return/restrict as applicable.
9. **Verify outcomes:** readback in supported stores, vendor confirmations, restore tests and residuals.
10. **Fix cause:** policy mapping/TTL, schema, logging, worker failure, permissions, orphan copy pathways.

### 32.2. Secret-specific response

Nếu expired archived log chứa **live credentials**, cần đánh giá **revoke/rotate, access/use logs và copy exposure**; xóa log chưa chắc vô hiệu hóa credential. Không paste secret vào incident chat để “minh họa”.

### 32.3. Data subject/legal notification

Có thể phát sinh nghĩa vụ thông báo/báo cáo theo luật/hợp đồng tùy hoàn cảnh. **Privacy/Legal/IR** quyết định, không tự suy mọi over-retention là data breach phải thông báo hoặc không phải breach. Báo **facts, uncertainties, impacted categories, actions and evidence**.

### 32.4. Gốc rễ thường ở kiến trúc

Một retention rule đúng nhưng dataset vẫn tồn tại có thể vì **consumer ignored deletion event, IAM denied purge, topic copied payload to DLQ, restore job lacked deletion ledger, or vendor contract didn't define backup expiry**. Khắc phục cả **source-to-copy lifecycle**, không chỉ chạy lại DELETE.

### 32.5. Post-incident confirmation

Kết thúc case phải có **verified/pending/held/unknown copies, data access restrictions, owner, timeline và re-test results**. Không đóng chỉ vì alert biến mất khỏi dashboard sau sensor disconnect.

## 33. Governance và ownership

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Record class, purpose, necessity, approved retention/disposition |
| **Records/Legal/Privacy** | Retention obligations, holds, exceptions, rights requests |
| **Data steward** | Inventory, lineage, classifications và schedule version |
| **Engineering owner** | Source lifecycle events, correct anchors, application behavior |
| **DBA/Storage team** | SQL/object versions, backup/compaction semantics |
| **Messaging team** | Kafka/queue/DLQ retention, replay, state stores |
| **Analytics/AI owners** | Derived datasets, embeddings, prompts and training copies |
| **Cloud/Platform** | Regions, IAM, snapshots, lifecycle and DR |
| **Vendor/Procurement** | Processor/subprocessor copies, contractual disposition |
| **Security/IAM** | Access restrictions, credential incidents, abuse detection |
| **SRE/Monitoring** | Collectors, alerting, freshness, SLO and dashboard |
| **Compliance assessor** | Evidence scope, auditability, exception governance |
| **Incident response** | Containment and follow-up across multiple copies |

### 33.1. Retention rule changes cần approval

Không tự tăng retention vì “storage rẻ” hoặc đổi due anchor từ **case closure** sang **last modified** để dashboard xanh. Change có **owner, business purpose, legal/records review, affected datasets, existing copies, version và migration plan**.

### 33.2. Scan/actuator privileges phải khác nhau

Monitoring collector không nhất thiết cần quyền đọc full customer data. Purge worker chỉ được xóa đúng owner-approved targets; Legal hold authority chỉ cấp cho nhóm có thẩm quyền. Audit mọi role/exception/privileged action, tránh một superuser script quản mọi hệ.

### 33.3. Review triggers

- Data category/label/schema/source thay đổi.
- Mở new SaaS, third-party export, cloud region, AI feature, backup/DR strategy.
- DLQ retention, object versioning hoặc log pipeline đổi.
- New legal hold, rights request, record purpose hoặc applicable law/contract change.
- Connector mất quyền và scan coverage giảm.
- Purge lag vượt approved SLO hoặc incident.
- Data restored/replayed from historical snapshot.
- Data owner biến mất hoặc asset orphaned.

### 33.4. Không tạo shadow retention để tránh incident

Nếu monitoring bắt đầu tìm ra copies cũ, team không nên đổi tên dataset thành `archive_legacy` để ẩn. Cần **register, restrict, assign owner, triage and fix**, với fact-based report.

## 34. Ma trận kiểm thử âm/dương cho Excess retention

Kiểm thử phải bao phủ **policy lookup → anchor resolution → hold validation → observation → alert → restriction → disposition → readback → copy propagation → restore**. Chỉ kiểm job DELETE chạy thành công là chưa đủ. Dùng synthetic fixtures, tuyệt đối không đưa production personal data vào CI chỉ để kiểm detector.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | ACTIVE có due trong tương lai | WITHIN_APPROVED_RETENTION |
| T02 | PRESENT quá due và không có hold | OVERDUE_PRESENT |
| T03 | Record lâu năm, business anchor chưa xảy ra | Không auto-delete |
| T04 | Case closure sửa typo, updated_at đổi | Không reset clock |
| T05 | Record thiếu owner hoặc approved schedule | UNKNOWN/REVIEW |
| T06 | Classification UNKNOWN | Không tính compliant |
| T07 | Client gửi retention_until=2099 | Ignore untrusted override |
| T08 | Rule version mismatch sau migration | REVIEW/no destructive action |
| T09 | Field mới chứa identity document | Reclassification/retention review |
| T10 | Verified legal hold trước due | RESTRICTED_PRESERVATION |
| T11 | Hold thiếu approval/scope | REVIEW, không tự purge |
| T12 | Hold quá kỳ review | Governance alert |
| T13 | Hold release khi due đã qua | Recompute applicable expiry |
| T14 | Hold xuất hiện giữa scan và delete | Fencing ngăn purge |
| T15 | Held evidence bị marketing đọc | Access denied |
| T16 | Overlapping statutory/contract rules | Correct authoritative resolution |
| T17 | Calendar month khác 30 elapsed days | Correct clock semantics |
| T18 | Leap year/timezone/DST edge | Correct time handling |
| T19 | Worker clock skew | Trusted time controls |
| T20 | Current DB row deleted, archive table còn | Derived copy alert |
| T21 | Primary DB row deleted, replica còn | Separate replica readback |
| T22 | COUNT=0 nhưng WAL/snapshot có copy | No physical-erasure claim |
| T23 | Object current deleted, noncurrent remains | Version-aware detection |
| T24 | Lifecycle rule configured nhưng worker disabled | Runtime drift alert |
| T25 | Replica vùng khác chưa expire | Separate copy state |
| T26 | Abandoned multipart upload | Source object inventory |
| T27 | Object lock hold valid | Restricted preservation |
| T28 | Object lock không có approved authority | Escalate/review |
| T29 | Kafka tombstone nhưng archive còn | Partial only |
| T30 | DLQ giữ raw event quá hạn | Overdue alert |
| T31 | Retry tạo event mới và reset timestamp | Original source anchor wins |
| T32 | Main topic hết retention, stream state còn | Lineage residual |
| T33 | CDC before/after payload kéo dài | Sensitive transport review |
| T34 | Outbox delivered rows không purge | Due detection |
| T35 | Cache re-access reset TTL quá source due | Reject/min source expiry |
| T36 | Search index vẫn trả deleted customer | Active-exposure finding |
| T37 | Reindex từ old snapshot hồi sinh record | Current deletion ledger filter |
| T38 | Vector chunk còn sau source deletion | Derived disposal pending |
| T39 | AI agent memory giữ case sau purpose | Retention review |
| T40 | Provider nhận delete request nhưng chưa readback | Pending/attested |
| T41 | AI output sạch, prompt input log raw | Input retention violation |
| T42 | Gold aggregate nhóm quá nhỏ/linkable | Classification review |
| T43 | Raw lake quá hạn ở cold storage | Overdue despite archive |
| T44 | Training dataset cũ trên external notebook | Copy register finding |
| T45 | CI artifact chứa real support screenshot | Sensitive test-data exposure |
| T46 | Docker container down nhưng named volume còn | Volume still present |
| T47 | Git working tree sạch, LFS/history còn | Residual copy |
| T48 | Vendor contract hết mà copy chưa disposition | External pending/overdue |
| T49 | Vendor đổi subprocessor không cập nhật registry | Recipient drift |
| T50 | Scanner mất IAM permission | UNKNOWN, not green |
| T51 | Encrypted archive không inspect được | UNKNOWN/restricted review |
| T52 | Normal API deny row nhưng disk copy còn | ACCESS_RESTRICTED, not erased |
| T53 | Post-expiry read thành công | High-priority containment |
| T54 | Job exit 0 nhưng readback PRESENT | Failed or residual |
| T55 | Delete API trả HTTP 202 | ACK only |
| T56 | Retry same purge operation | Idempotent and version-fenced |
| T57 | Wrong tenant asset trong plan | Reject target |
| T58 | Wildcard cleanup trên mọi buckets | Deny |
| T59 | Source/policy changed after plan | Stale plan rejected |
| T60 | Rights request chưa identity verified | No unauthorized erasure |
| T61 | Corrected source nhưng index stale | Propagation alert |
| T62 | DR restore có revoked permissions | Reapply current ACL |
| T63 | Backup giữ do documented incremental chain | Correct preservation review |
| T64 | Monitoring metric label là real email | Privacy telemetry failure |
| T65 | Alert payload chứa raw SQL bind | Fail metadata-only contract |
| T66 | New store không có connector | Coverage UNKNOWN |
| T67 | Synthetic fixture dọn đúng task/session | Verified positive cleanup |
| T68 | Valid held financial evidence, restricted access | Positive preservation |
| T69 | Source và derived copies verified in scope | Positive reconciliation |
| T70 | Vendor cung cấp evidence scope rõ | Accurate attested/verified label |
| T71 | Legitimate archive vẫn truy vấn đúng quyền | Positive business utility |
| T72 | Rule change có approval/version/test | Positive governance |
| T73 | Legacy records không có anchor mapping | UNKNOWN, no mass deletion |
| T74 | Monitoring scanner yêu cầu full raw personal data | Deny excessive collection |
| T75 | Parent source có một downstream UNKNOWN | Không đóng global case |

### 34.1. Fixtures và negative tests

Sử dụng **hai tenants giả, source status ACTIVE/DELETED/HELD, multiple retention anchors, expired holds, object versions, DLQ, stale index, AI memory, external provider ACK, time-zone boundaries, DR restore và orphan datasets**. Các giá trị giống secret phải là synthetic markers vô hiệu, không dùng live credentials.

### 34.2. Concurrency tests

Mô phỏng hold cấp **đúng lúc worker định xóa**, source record bị cập nhật sau approval, duplicate retry, tenant record ID được tái sử dụng, connector fail sau một phần batch và restore diễn ra cùng lúc deletion. Kết quả phải **version-fenced**, không xóa nhầm và không ghi VERIFIED khi thiếu readback.

### 34.3. Positive tests bảo vệ utility

- Financial archive giữ đúng nghĩa vụ được duyệt mà normal API không được đọc ngoài purpose.
- Security/forensics evidence được hold hợp lệ, restricted và có review date.
- Short-lived session cache invalidate sau revoke.
- Analytics report vẫn chính xác với allowed aggregate thay raw history.
- Deletion propagation đến search/AI/derived stores hoạt động trong test scope.
- DR phục hồi service mà không hồi sinh revoked data.
- Business workflow không bị phá vì giám sát chỉ nhìn tuổi record.

### 34.4. Báo cáo test phải nêu giới hạn

Nếu chỉ test database source, không kết luận Kafka, object store, Redis, AI hoặc vendors đạt. Báo **adapter versions, store scope, verification method, test coverage, effective permissions và unknown paths**; 0 findings không là 100% compliant.

## 35. Kế hoạch triển khai theo giai đoạn

### 35.1. Giai đoạn A — Inventory và policy

1. Xác định **record classes, categories, owners, purposes và schedules**.
2. Chuẩn hóa **business anchors, approved due semantics, legal holds và exceptions**.
3. Lập copy graph đủ **DB, file/object versions, queue, logs, AI, CI, SaaS và backup**.
4. Gắn **safe asset refs, source version, recipient, class/label**.
5. Đánh dấu UNKNOWN/unsupported stores, giao owner.
6. Phê duyệt **metadata-only evidence fields và evidence retention**.
7. Ưu tiên nguồn nhạy cảm và nơi có normal post-expiry access.

### 35.2. Giai đoạn B — Observe-only

1. Triển khai collectors read-only, tránh đọc raw PII thừa.
2. Resolve **approved retention rules + trusted anchors**.
3. So **expected due state vs observed copy state**.
4. Tách **within, held, overdue, pending và unknown**.
5. Theo dõi **sensor freshness/permissions** và job purge health.
6. Kiểm false positives/negatives bằng synthetic fixtures.
7. Đo baseline coverage, overdue, unknown, lag và ảnh hưởng nghiệp vụ.

### 35.3. Giai đoạn C — Controlled disposition

1. Restrict risky normal access theo thẩm quyền.
2. Xác minh holds/overlapping obligations sát thời điểm action.
3. Tạo **exact asset/store/tenant/version scoped plan**.
4. Dùng store-specific workers có least privileges.
5. Ghi request/ACK không tự coi verified.
6. Quan sát readback và reconcile derived copies.
7. Với vendors, track request/attestation/pending/unknown.
8. Review toàn bộ failed/residual/held copies theo owner.

### 35.4. Giai đoạn D — Continuous assurance

1. Bổ sung object versions, DLQ, backup, vector, external SaaS.
2. Re-run khi **purpose, source, classification, schema, recipient, hold** đổi.
3. Kiểm DR restore/replay chống data resurrection.
4. Theo dõi post-expiry access và policy config drift.
5. Review schedules/holds/exception approvals và aging.
6. Báo coverage denominator gồm unknown.
7. Kiểm correctness business workflows, tránh shadow retention.
8. Duy trì owner/Records/Legal/Security review theo rủi ro.

### 35.5. Không bật global purge khi data map chưa đủ

Trong giai đoạn đầu nên **detect/restrict/review** trước; chỉ tự động hóa khi store semantics, target scope, business anchor và hold racing đã kiểm. Không dùng script wildcard xóa mọi file cũ vì có thể phá hồ sơ cần giữ hợp lệ.

## 36. Case study: dữ liệu giao hàng vẫn tồn tại sau xóa

### 36.1. Bối cảnh

Một sàn thương mại điện tử dùng Spring Boot, PostgreSQL, Redis, Kafka, object storage, OpenSearch, analytics warehouse, AI Support và cloud DR. Data owner có approved retention schedule theo **order/claim/identity record class**. Nhưng các team áp lịch khác nhau:
- PostgreSQL primary order table được purge đúng batch.
- Redis order details TTL lại reset khi mỗi request.
- Kafka DLQ giữ raw failed events không TTL.
- Object ID scan có noncurrent versions sau delete.
- Search index vẫn còn customer address.
- Analytics raw layer lưu full order exports vì “sau này phân tích”.
- AI tool traces/vector giữ free-text support notes.
- SIEM thu HTTP body và SQL bind parameters.
- Carrier SaaS giữ CSV sau khi delivery purpose kết thúc.
- DR backup có old records/ACL; chưa có replay deletion ledger.

Một data subject yêu cầu xóa theo workflow hợp lệ. Team kiểm primary DB `COUNT(*)=0` và báo xong, nhưng search API vẫn trả old customer note.

### 36.2. Sơ đồ phát hiện và xử lý

~~~mermaid
flowchart TD
    SRC[(Verified order source)] --> RET[Approved record-class retention]
    SRC --> DB[(PostgreSQL current and history)]
    SRC --> MQ[(Kafka, retries and DLQ)]
    SRC --> OBJ[(Object versions/replicas)]
    SRC --> IDX[(Redis, search and vector)]
    SRC --> BI[(Analytics/AI traces)]
    SRC --> LOG[(SIEM and HTTP logs)]
    SRC --> EXT[(Carrier processor)]
    SRC --> DR[(DR backups)]
    RET --> MON[Expected-vs-observed monitor]
    DB --> MON
    MQ --> MON
    OBJ --> MON
    IDX --> MON
    BI --> MON
    LOG --> MON
    EXT --> MON
    DR --> MON
    MON --> CHECK[Holds, source authority and purpose checks]
    CHECK --> PLAN[Per-copy restricted disposition plan]
    PLAN --> VERIFY[Readback, vendor follow-up and restore test]
    VERIFY --> REPORT[Verified, held, pending and unknown]
~~~

### 36.3. Ma trận phát hiện

| Copy | Quan sát | Trạng thái | Hướng kiểm soát |
| --- | --- | --- | --- |
| Primary DB | Row absent | LOGICAL_VERIFIED_IN_SCOPE | Audit history/WAL/backup riêng |
| Redis | Trả data sau due | ACTIVE_EXPOSURE | Restrict + TTL/source-deletion invalidation |
| Kafka DLQ | Raw order event còn | CANDIDATE_OVERDUE | Hold/owner check, scoped cleanup |
| Object versions | ID scan version còn | REVIEW/OVERDUE | Version/lock/replica-aware handling |
| Search index | Address/note cũ searchable | POST_EXPIRY_READ | Remove/reindex and test |
| Warehouse | Raw full exports ngoài purpose | RETENTION_REVIEW | Minimalize, dispose/hold by rule |
| AI vector/trace | Source-derived content còn | DERIVED_PENDING | Source-to-copy reconciliation |
| SIEM | Raw request/SQL parameters | LOGGING_VIOLATION | Fix logging + retention cleanup |
| Carrier SaaS | Chưa có confirmation | UNKNOWN_EXTERNAL | Contractual follow-up |
| DR backup | Chưa restore test | UNKNOWN_RESTORE_RISK | Revalidation before serve |

Những trạng thái là **minh họa**; kết luận quá hạn cuối cùng cần **verified rule/anchor, source category, holds và actual evidence**.

### 36.4. Root cause

Primary DB dùng **business closure anchor**, Redis dùng time since last read, DLQ dùng time of last retry, object versions có lifecycle riêng, vendor chưa có follow-up. Không có **copy lineage** và trung tâm retention policy/evidence, nên mỗi team tưởng “đã bật TTL là đủ”.

### 36.5. Kế hoạch remediation

1. Xác minh rule/hold/rights request với owner/Privacy.
2. Contain **post-expiry search/cache/AI serving**.
3. Lập inventory mọi copies, cả backup và external processor.
4. Cập nhật **cache expiry không vượt source-authorized due**.
5. Cấu hình DLQ owner/TTL/quarantine, không reset anchor khi retry.
6. Xử lý object noncurrent versions theo version/lock/replication.
7. Purge index/vector và validate no resurrection khi reindex.
8. Sửa logs ở source để không giữ full bodies/bind params.
9. Áp retention/copy lineage cho analytics/AI snapshots.
10. Đánh giá provider CSV return/deletion/hold với evidence.
11. Kiểm DR restore dùng current deletion/ACL/label ledger.
12. Viết synthetic end-to-end tests, owner follow-up và KPI.
13. Kết thúc case khi từng copy có **verified/held/pending/unknown** rõ.

### 36.6. Báo cáo mẫu

“Trong 12 copy groups được xác định, 7 đã verified disposition trong scope, 2 được restricted preservation theo hold hợp lệ, 1 chờ provider confirmation, 2 còn UNKNOWN do backup và legacy connector. Những route normal API được test không còn trả record đã xóa. Đã sửa bug TTL reset và bổ sung DLQ retention.” **Không tuyên bố đã xóa mọi byte** khi provider/backup copy chưa kiểm được.

## 37. Bài tập thực hành và đáp án định hướng

### 37.1. Đề bài

Một nền tảng học trực tuyến có những nguồn và bản sao:

- **A — Student profiles:** email, phone, date of birth, identity evidence.
- **B — Enrollments:** course ref, completion, cancellation, state transitions.
- **C — Billing:** invoice, refund, dispute và payment metadata.
- **D — Support:** ticket text, chat attachments, screenshots.
- **E — Sessions:** refresh tokens, cache, login audit.
- **F — Messaging:** Kafka events, CDC, retries, DLQ, state stores.
- **G — AI/Search:** embeddings, learning progress, prompt/tool traces.
- **H — Analytics:** raw activity, aggregate cohorts, feature datasets.
- **I — Development/CI:** synthetic fixtures, imported real case, build artifacts.
- **J — Third parties/DR:** CRM, vendor support, backup and replica.

Owner có approved schedules theo **course completion, case closure, invoice finalization hoặc session revocation**, không nhất thiết từ INSERT. Một sinh viên gửi erasure request hợp lệ; đồng thời một **legal hold chỉ áp cho một hóa đơn liên quan dispute**, không áp cả hồ sơ sinh viên. Primary profile đã được xử lý trong scope, nhưng search/vector, object versions, DLQ, CI artifact và vendor copies đang chờ kiểm. Khi DR restore, student profile cũ tái xuất hiện.

**Yêu cầu:**

1. Phân biệt **excess retention, archive hợp lệ, access restriction, logical delete và physical disposition**.
2. Lập **copy lineage graph** đủ A–J.
3. Xác định category/label/owner/purpose và bản sao cho ít nhất 8 assets.
4. Chọn đúng business **retention anchor** của mỗi record class.
5. Nêu vì sao `updated_at` có thể làm reset retention sai.
6. Thiết kế **hold scope** hẹp cho invoice evidence, không mở normal access.
7. Xây metadata register có source version, rule, due, hold, last observation và evidence.
8. Viết SQL metadata-only tìm due copies **không có verified hold**.
9. Phân biệt candidate overdue với confirmed overdue và sensor UNKNOWN.
10. Kiểm object versions, lock, replication, multipart uploads và archive.
11. Giải thích tombstone Kafka không bằng xóa consumer store.
12. Thiết kế TTL/retry policy không reset original business anchor.
13. Thiết kế Redis cache expiry không vượt source-authorized due.
14. Kiểm deletion/correction propagation tới search, vector, BI và AI.
15. Phân biệt vendor REQUESTED, ACKNOWLEDGED, ATTESTED, VERIFIED, UNKNOWN.
16. Viết DR restore test chống deleted subject resurrection.
17. Phác thảo exact-target disposition plan có hold/version/tenant recheck.
18. Chọn ít nhất 20 negative tests và 5 positive tests.
19. Xây KPI coverage/lag/post-expiry-access/unknown backlog với mẫu số trung thực.
20. Viết status report tách verified, valid preservation, pending và residuals.

### 37.2. Đáp án định hướng

**Câu 1–4:** Dữ liệu già không tự quá hạn; phải resolve **approved rule/record class, purpose, source/anchor, applicable exceptions và observed copies**. Graph gồm DB history, object versions, CDC, DLQ, Redis, search/vector/AI, analytics, CI, vendor và backups.

**Câu 5–7:** Sửa typo sau case closure không tự gia hạn retention. Hold chỉ giữ **invoice/copies thuộc scope dispute**, có owner, legal authority và review date. Metadata index dùng **safe refs, classification codes và timestamps**, không raw StudentEntity.

**Câu 8–10:** SQL trên safe metadata trả candidate, không chạy DELETE. Nếu sensor stale, báo UNKNOWN. Object current absent không chứng minh noncurrent versions/replicas absent.

**Câu 11–14:** Tombstone, cache TTL và delete source là controls khác nhau. Requeue không được reset original anchor. Search, AI/vector và analytics cần **deletion/correction ledger, producer-to-copy lineage và readback**.

**Câu 15–17:** Provider ACK khác verified in scope. Restore phải **reapply current deletion/ACL/label/retention before serving**. Purge worker recheck exact target/tenant/source version/hold, có idempotency.

**Câu 18–20:** Test races, wrong tenant, orphan copies, stale connector, DLQ, AI, backup restoration và holds. KPI có UNKNOWN trong denominator; báo per-store evidence, không hứa universal erasure.

## 38. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Hướng đúng |
| --- | --- | --- |
| “Có TTL là đạt retention.” | Job có thể fail hoặc chỉ một store | Actual readback |
| “Record tạo lâu là quá hạn.” | Business anchor/hold khác | Approved schedule |
| “Một hạn dùng cho mọi PII.” | Legal/record purposes khác | Per-record class rules |
| “updated_at luôn là clock đúng.” | Update nhỏ kéo dài vô hạn | Trusted qualifying event |
| “CONFIDENTIAL nghĩa xóa sau X ngày.” | Label không quyết thời hạn | Category+purpose |
| “Có legal hold thì được dùng bình thường.” | Preserve khác processing | Restricted preservation |
| “Hold không bao giờ cần review.” | Authority/scope có thể hết | Hold governance |
| “Delete current object là xóa all versions.” | Noncurrent/replica còn | Version-aware inventory |
| “Delete marker là secure erase.” | Chỉ ẩn current view | Store-specific evidence |
| “DB COUNT=0 là mọi byte mất.” | WAL/MVCC/snapshots/backup khác | Scope-based proof |
| “Container down đã xóa DB.” | Named volumes còn | Volume readback |
| “Kafka tombstone xóa mọi copy.” | Consumer/replica/archive còn | Lineage |
| “DLQ chỉ là lỗi, không cần TTL.” | Raw payload vẫn nhạy | Owner/expiry |
| “Cache refreshed luôn tốt.” | Có thể vượt source due | Bound expiry |
| “Không thấy trên API tức đã erased.” | Access restriction khác delete | Both tracked |
| “Embedding không là personal data.” | Có thể linkable | Source classification |
| “Model output sạch nghĩa prompt không lưu.” | Input logs/trace có thể raw | Prompt minimization |
| “Vendor HTTP ACK = deleted.” | Request khác actual outcome | Evidence levels |
| “Immutable backup miễn quản trị.” | Cần approved schedule/hold | DR lifecycle |
| “Xóa key là xóa mọi plaintext.” | Surviving copies/keys khác | Crypto erasure analysis |
| “0 alerts = 0 excess retention.” | Scanner blind spots | Coverage/freshness |
| “UNKNOWN nên tính compliant.” | Thiếu evidence | Review/escalate |
| “Chỉ monitor primary DB.” | Downstream copies | Copy graph |
| “Alert đỏ thì xóa ngay.” | False positive/hold có thể có | Fenced approval |
| “Exit code 0 nghĩa xóa xong.” | Chưa readback | Verify result |
| “Xóa source tự xóa search/AI.” | Propagation có thể fail | Consumer tests |
| “Superuser scanner là tiện nhất.” | Blast radius/privacy | Least privilege |
| “Chụp raw evidence là cần thiết.” | Tạo thêm sensitive copy | Metadata-only |
| “Tăng SLO để hết overdue.” | Không sửa nghĩa vụ | Fix controls |
| “Aggregate luôn vô hại.” | Small groups/inference | Risk review |
| “Contract hết thì vendor tự xóa.” | Residual downloads/backups | Follow-up |
| “Blocked normal access nghĩa disposed.” | Storage vẫn còn bytes | State separation |
| “Archive không phải retention.” | Archive vẫn có dữ liệu | Dedicated policy |
| “Reclassification làm thay đổi nội dung.” | Đổi nhãn không đổi bytes | Provenance/approval |
| “Hold invoice cho phép giữ toàn profile.” | Hold chỉ có case scope | Narrow preservation |
| “Restore tự giữ current ACL.” | Backup có old permissions | Reapply ledger |
| “YAML policy tự chạy cleanup.” | Cần store adapters/PEP | Runtime tests |
| “Số ngày overdue là risk duy nhất.” | Category/actor/recipient matters | Risk tier |
| “Sửa một lần thì xong.” | Copies liên tục phát sinh | Continuous assurance |

## 39. Checklist triển khai Excess retention monitoring

- [ ] Record classes có owner, approved purpose và retention schedule/version.
- [ ] Classification/category và provenance được xác minh.
- [ ] Business anchors được định nghĩa rõ; không lạm dụng created_at/updated_at.
- [ ] UTC/calendar, leap-year/timezone boundary được test.
- [ ] Authorized legal hold/exception registry có scope, approver, review/release.
- [ ] Held data không được đưa vào normal business/AI/export theo mặc định.
- [ ] UNKNOWN owner/source/rule/anchor không được đánh compliant.
- [ ] Inventory gồm DB current/history, replicas, WAL và snapshots.
- [ ] Inventory gồm object versions, delete markers, lock và replication.
- [ ] Inventory gồm CDC, broker topics, retries, DLQ và connector spools.
- [ ] Inventory gồm Redis, search/materialized read models và vector stores.
- [ ] Inventory gồm AI prompt/tool traces, memory, datasets và provider copies.
- [ ] Inventory gồm logs/APM/SIEM, metric tags và crash artifacts.
- [ ] Inventory gồm developer/CI/test data, Docker volumes, Git/LFS và sync.
- [ ] Inventory gồm analytics warehouses, archive layers, backups và DR.
- [ ] Inventory gồm external SaaS/subprocessors/exports và contract copies.
- [ ] Mỗi copy có parent source/version, category, location, owner, due, hold, recipient.
- [ ] Sensors có last_observed_at, permission/coverage và freshness checks.
- [ ] Collector ưu tiên metadata-only, không tạo monitoring raw PII lake.
- [ ] Comparator dùng trusted rule + anchor + hold, không chỉ asset age.
- [ ] Alert phân biệt overdue present, access after due, valid hold, pending, unknown.
- [ ] Alert không chứa raw values, secrets, signed URLs hoặc full error payloads.
- [ ] Cảnh báo ưu tiên theo category, access, volume, duration và confidence.
- [ ] Post-expiry access/AI processing/exports kích hoạt containment review.
- [ ] Object version lifecycle được đọc thật, không chỉ config.
- [ ] Kafka tombstone không tự đánh all copies verified.
- [ ] Cache TTL không kéo dài vượt source-authorized due.
- [ ] Reindex/backfill/replay không hồi sinh deleted source.
- [ ] AI and analytics copies có source-to-copy deletion propagation.
- [ ] Vendor ACK, attested và verified được biểu diễn riêng.
- [ ] Backups/restore áp current deletion/ACL/label trước normal serve.
- [ ] Purge worker có least privilege/exact targets và owner-approved plan.
- [ ] Trước destructive action kiểm source/policy version, tenant, hold lần cuối.
- [ ] Disposition operations idempotent, có concurrency fencing.
- [ ] Không thực hiện wildcard cleanup hoặc auto-delete khi anchor ambiguous.
- [ ] API success không tự gắn VERIFIED nếu chưa store-specific readback.
- [ ] Evidence nêu copy IDs/scope/time/method, giữ metadata tối thiểu.
- [ ] Monitoring evidence cũng có IAM và retention policy riêng.
- [ ] KPI coverage có mẫu số gồm unowned/legacy/UNKNOWN/unsupported assets.
- [ ] Hold preservation, overdue, pending và verified không bị gộp vào một số.
- [ ] Test false positives/negatives bằng synthetic fixtures, không raw prod.
- [ ] Test hold/delete concurrency, wrong tenant, timestamp resets, stale sensors.
- [ ] Test backup restore, DLQ replay, object noncurrent versions và AI memory.
- [ ] Positive tests giữ đúng business finance/forensics/archival outcomes.
- [ ] Governance review khi thêm data source, SaaS, AI feature, backup, schema.
- [ ] Incident runbook phân biệt rights/legal duties và technical remediation.
- [ ] Exceptions có authority, purpose, timebox, owner và disposition.
- [ ] Report không tuyên bố global erasure khi external/download/backup còn unknown.

## 40. Tổng kết: retention monitoring phải dựa trên hiện trạng và bằng chứng

**Excess retention monitoring** không đơn giản là truy vấn `NOW() - created_at > N`. Dữ liệu cũ có thể đang được giữ hợp lệ theo hồ sơ/case, trong khi một dữ liệu mới lại đã hết purpose. Phải biết **record class, approved schedule, trusted anchor, category, owner, hold, source version và toàn bộ copy lineage** rồi mới so sánh **expected state** với **observed state**.

Hệ thống cần bao phủ **source DB, history, object versions, broker/CDC/DLQ, cache, search/vector/AI, logs, analytics, CI, third-party processors và backups**. Khi gặp quá hạn, phải **kiểm hold/authority, hạn chế normal access khi cần, tạo scoped disposition plan, thực thi với least privilege/idempotency và readback**, không đánh COMPLETED chỉ vì lệnh DELETE thành công. Những nơi chưa kiểm được phải báo **UNKNOWN**, với owner và follow-up, không bị bỏ khỏi mẫu số.

**Ghi nhớ:** **TTL, lifecycle config, job exit code hoặc HTTP ACK không tự chứng minh dữ liệu đã được xóa.** Hãy **đối chiếu chính sách lưu giữ với trạng thái thật của từng copy, kiểm purpose và legal holds, phát hiện truy cập sau hạn**, và phân biệt **VERIFIED_IN_SCOPE, RESTRICTED_PRESERVATION, PENDING và UNKNOWN**. Chỉ tuyên bố đã xử lý trong **phạm vi có bằng chứng thực tế**, đồng thời tiếp tục quản trị những copy và recipient chưa quan sát được.




