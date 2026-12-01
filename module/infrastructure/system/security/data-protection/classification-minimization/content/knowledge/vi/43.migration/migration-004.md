# Source classification

Trong chương **Migration** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Source classification** là quá trình **nhận diện, mô tả, đánh giá và gắn những thuộc tính quản trị phù hợp cho từng nguồn dữ liệu trước khi chuyển đổi hoặc di chuyển**, từ cơ sở dữ liệu, object storage, file share, log, message topic, SaaS export đến data warehouse và tập dữ liệu AI. Mục tiêu không chỉ là chọn nguồn nào được import: hệ thống phải biết **dữ liệu của ai, thuộc loại nhạy cảm nào, được sử dụng vì mục đích gì, ai có quyền đọc/chia sẻ, các nghĩa vụ retention/hold/deletion nào đang tồn tại và nơi nào sẽ nhận bản sao mới**.

Ngữ cảnh của module: *thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời*. Vì vậy, trong migration, phân loại nguồn phải được thực hiện **trước khi trích xuất dữ liệu**, duy trì qua staging, transformation và cutover, tiếp tục bảo vệ **log, snapshots, DLQ, temporary files, backups, exports, test data và dữ liệu bên thứ ba**, đồng thời có bằng chứng thực tế rằng hệ đích không hạ mức bảo vệ.

Ví dụ giả lập: doanh nghiệp chuyển một ứng dụng quản lý giao hàng từ cơ sở dữ liệu PostgreSQL cũ sang kiến trúc có services, Kafka, warehouse, search index và cloud object storage. Hệ nguồn có orders, delivery status, recipientPhone, supportNote, paymentCredentialRef và các CSV exports. Nếu đội migration đánh dấu toàn bộ source database là “Internal” vì nằm trong VPC, rồi cho job ETL xuất mọi bảng ra bucket có quyền đọc rộng, nhãn từ trường **Restricted/Confidential** đã bị mất và dữ liệu có thể bị chia sẻ trái mục đích. Source classification đúng phải xem **field- và record-level attributes**, các đường đi/copies, quyền thực và những vùng Unknown; sau đó áp mapping bảo vệ phù hợp cho từng target asset.

> **Nguyên tắc:** Migration không hợp thức hóa việc thu thập/chia sẻ thêm dữ liệu. **Đọc nguồn có quyền, trích xuất đúng phần cần, không hạ nhãn do thiếu metadata, bảo toàn purpose/recipient/retention/hold, khóa quyền ở hệ đích và kiểm chứng bằng data-plane evidence.** “Bytes copied”, “table migrated”, “ETL job SUCCESS” hay “target schema giống source” không tự chứng minh dữ liệu được phân loại và bảo vệ chính xác.

Tất cả mức nhãn, cadence, policy IDs, sample fields, ngưỡng, code và chiến lược trong bài là **ví dụ giáo dục**, không phải policy, định nghĩa pháp lý hoặc kết luận compliance áp chung. Đội triển khai phải xác minh luật/hợp đồng hiện hành, source owner, data/security/privacy/records owners và đặc tính kỹ thuật của từng provider. Trường SPECIAL_NOTE của bài được giao **rỗng**, nên không có ràng buộc bổ sung nào cần suy đoán.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích **Source classification** trong migration và phân biệt nó với phân loại ứng dụng/code, inventory, data profiling và data quality.
2. Xây **source register** ghi owner, environment, region, data forms, provenance, label hierarchy, purpose, access, retention, copies và extraction constraints.
3. Phân biệt **source type/technical role, data sensitivity, C/I/A impact, trust/provenance, business criticality, legal/contract obligations và migration eligibility**.
4. Lựa chọn phạm vi phân loại ở cấp **source, dataset, table, column/field, document, record, event và field–copy/recipient edge**.
5. Xử lý nhãn **Unknown, inherited, proposed, verified, stale, conflicted, overridden và downgraded** một cách có kiểm soát.
6. Thiết kế **policy-aware mapping source→staging→target** gồm trường được phép, transformation, encryption, ABAC/masking, retention, lineage và expected dispositions.
7. Chặn di chuyển không cần thiết theo **purpose, minimization, lawful/contract basis và data subjects' rights**, không mặc định SELECT * hoặc copy entire backups.
8. Đánh giá trust ở nguồn và chất lượng extraction: CDC events, schema drift, data quality, duplicate records, timestamp versions và authorization.
9. Chọn cơ chế migration: batch, CDC, dual-write, backfill, shadow read, cutover và rollback với bảo đảm tương xứng.
10. Xử lý log/trace/debug, object versions, cache, DLQ, SaaS partners, development/test fixtures, AI/RAG index và backups khi migration sinh bản sao.
11. Xây data contracts, rule YAML, manifest JSON, SQL schema/query, Java/Spring Boot skeleton và Mermaid workflow.
12. Kiểm thử **classification preservation, source-to-target lineage, purpose/actor rights, retention/hold, copy cleanup, error handling và restore safety**.
13. Theo dõi **coverage, unresolved/Unknown/conflict, label fidelity, sensitive excess, migration verification, stale source snapshots và residual copies**.
14. Lập decision/exception register, escalation, runbook và acceptance criteria cho migration an toàn.

## 2. Source classification là gì và không phải gì?

Từ “source” có thể bị hiểu theo nhiều nghĩa; trong bài này, đó là **nguồn dữ liệu đầu vào hoặc nguồn authoritative/replicated trong kế hoạch migration**, không phải phân loại source code. Một source classification record cần nói **dữ liệu đang tồn tại ở đâu, bản chất/nhãn gì, nguồn có đáng tin với thuộc tính nào, ai chịu trách nhiệm và những điều kiện nào cho phép di chuyển/biến đổi/sử dụng**.

| Khái niệm | Câu hỏi | Không tự chứng minh |
|---|---|---|
| Source inventory | Đang có nguồn nào? | Data owner hoặc nhãn đã đúng |
| Technical source category | DB, stream, file, SaaS, backup, API? | Sensitivity của nội dung |
| Data classification | Dữ liệu Public/Internal/Confidential/Restricted hay loại khác? | Đã giảm data fields/copies |
| Trust/provenance | Nhãn và dữ liệu đến từ đâu, ai attest? | Data còn đúng theo thời gian |
| Data profiling | Field types, counts, nulls, anomalies? | Được phép copy |
| Purpose classification | Được dùng cho mục đích/action nào? | Recipient bất kỳ được quyền |
| Lifecycle/record class | Retention, hold, disposal nào? | Backup/replica đã tuân thủ |
| Migration readiness | Có thể extract/transform/load an toàn? | Target đã verified |
| Target classification | Target mang attributes/control nào? | Source/copies cũ đã xóa |
| Evidence/verification | Kết quả được quan sát bằng cách nào? | Mọi đường đi ngoài scope đều an toàn |

### 2.1. Nơi lưu không quyết định nhãn

Một source database trong private subnet vẫn có thể chứa Restricted payment credentials. Một file đang public không có nghĩa nội dung được approved Public. Classification dựa vào **dữ liệu, use case, impact và obligations**, không chỉ storage path.

### 2.2. Migration thành công không đồng nghĩa migrated safely

Nếu 100% rows được copy nhưng label bị rơi, IAM bucket rộng, source expired records cũng được đưa sang target, kết quả kỹ thuật đủ bytes nhưng governance thất bại.

### 2.3. Source code classification khác nhiệm vụ này

Phân loại repository license/secret scan có thể liên quan khi migration chuyển configuration, nhưng chủ đề trực tiếp là **phân loại nguồn dữ liệu trong pipeline migration**. Không xem README hoặc Gradle project type là dữ liệu được phép đi vào target.

## 3. Các chiều phân loại khác nhau phải tách

Một nguồn có thể vừa **batch DB**, vừa **Confidential**, vừa **business-critical**, vừa **not trusted as authority for consent**, vừa **subject to legal hold**. Không gộp các chiều này vào một enum HIGH/LOW.

| Chiều | Giá trị ví dụ | Tác dụng |
|---|---|---|
| Source technology | RDBMS/object/event/SaaS/log | Adapter, snapshot/CDC, format |
| Authoritative role | System-of-record, cache, derived, backup | Data trust/repair priority |
| Sensitivity | Public, Internal, Confidential, Restricted, Unknown | Minimum access and egress controls |
| C/I/A impact | Confidentiality/Integrity/Availability tiers | Risk/cutover/DR design |
| Purpose | Delivery status, payment reconciliation | Field, row and recipient allowlist |
| Subject/tenant scope | Tenant partition, legal entity, region | Isolation and residency |
| Data quality | Validated, partial, inconsistent, stale | Quarantine and migration gating |
| Provenance trust | Owner-attested, rule-derived, vendor-claimed | Review and verification effort |
| Lifecycle | Active, expired, held, tombstoned, archived | Eligibility, retention, disposition |
| Movement rights | Allowed, review-required, prohibited, unknown | Extract/block/quarantine |
| Access mode | Restricted read, masked, export-approved | Job principal and output rights |
| External recipients | Approved processor/consumer identities | Sharing governance |
| Copy count/lineage | Primary, replica, search, vendor, backup | Cleanup and restore |

### 3.1. C/I/A không thu gọn về Confidentiality

Di chuyển sai payment balance/consent status ảnh hưởng Integrity dù output không public. Phá backup để “minimize” có thể ảnh hưởng Availability. Source review cần risk dimensions và appropriate recovery tests.

### 3.2. Unknown không có nghĩa Low

Nếu scan chưa đọc được encrypted archive hoặc dynamic JSONB, phải ghi Unknown + owner/next action và conservative access; không tự gắn Public để migration qua gate.

### 3.3. Authoritative system không tự là nguồn nhãn tin cậy

Một CRM có thể là source of truth cho số điện thoại nhưng không có thẩm quyền quyết label của regulated document; classification registry/owner và provenance có thể nằm nơi khác.

## 4. Các loại source thường gặp trong migration

| Source type | Dữ liệu có thể chứa | Bẫy classification |
|---|---|---|
| SQL relational | Columns, JSONB, audit, LOB | SELECT *; schema alias; history tables |
| NoSQL/document DB | Nested arrays, dynamic keys | Unknown fields, polymorphic versions |
| Object storage | CSV, Parquet, PDF, images | Object tags, metadata, versions, ACLs |
| File share/drive | Email, docs, spreadsheets | Multiple shares, inherited labels, links |
| SaaS export/API | CRM, support, marketing data | Contract, vendor/local permissions |
| Kafka/event bus | Payload, key, headers, DLQ | Schema history, replays, consumers |
| CDC/outbox | Before/after images, tombstones | Full row snapshots, event retention |
| Logs/APM/SIEM | Request body, tokens, trace attrs | Raw secret copied by debugging |
| Cache/search index | Materialized fields, TTL | Stale raw contact, query paths |
| Data warehouse/lake | Wide tables, derived attributes | Missing lineage and re-identification |
| Backup/DR snapshots | Old versions, keys, deleted data | Holds, restore resurrection |
| CI/test/local copy | Fixtures, dumps, screenshots | Unapproved production PII |
| Analytics/AI/RAG | Chunks, embeddings, prompts | Source ACL/purpose lost |
| External archives | Partner CSV, email attachments | Unmanaged copies, unknown retention |

### 4.1. Đừng chỉ inventory primary production DB

Một migration thường có tiện ích “dump database then upload”, sinh local dumps, transport object, staging bucket, query temp tables và logs. Các bản đó có thể nhạy cảm như nguồn gốc.

### 4.2. File/attachment cần classification theo nội dung

Một PDF có label Internal trong metadata nhưng scan text/image thấy identifiers; label có thể stale/conflicted. OCR/NER còn false negatives và có thể không đọc encrypted layers, nên không coi no-match là verified Public.

### 4.3. Event và CDC chứa dữ liệu ở đường phụ

Message headers, key, error payload, DLQ, replay snapshots hoặc old schema versions có thể mang full PII dù main body v2 đã được giảm.

## 5. Tập đối tượng và granularity

Source classification có thể bắt đầu từ asset level nhưng thường phải đi sâu khi data hỗn hợp.

| Granularity | Ví dụ | Lợi ích |
|---|---|---|
| Environment/account | Cloud account/cluster | Controls mặc định |
| Data source | Old CRM database | Ownership and region |
| Dataset/table | customer_orders | Purpose, record family |
| Column/field | recipientPhone | Field minimization, masking |
| Nested schema path | $.customer.contact.phone | JSON/Avro/GraphQL |
| Row/record | Legal-hold record | Retention/eligibility |
| Document/file | Support attachment | Sensitivity of unstructured content |
| Event type/version | DeliveryStatusChanged v1/v2 | Schema drift and consumers |
| Object/version | Export CSV v12 | Physical disposition |
| Field–recipient edge | rawPhone → partner | Sharing scope |
| Field–copy edge | supportNote → RAG chunk | Propagation/copy risk |

### 5.1. Source-level label là floor, không luôn đủ

Một table có name/address/credential fields; gắn toàn table Restricted để bảo vệ thì an toàn hơn low default, nhưng chưa trả lời field nào có thể được loại trước migration. Cần field-level necessity/projections.

### 5.2. Mixed-class datasets

Một dataset chứa Public product descriptions và Restricted seller secrets. Nếu target chỉ phục vụ catalog public, có thể migration **chọn lọc** Public fields thay vì copy full Restricted table.

### 5.3. Record-specific restrictions

Một vài records có legal hold hoặc deletion tombstone; schema-level label không đủ quyết move. Cần record family, identity mapping, hold lookup và disposition/eligibility trước từng batch.

### 5.4. Stable identities

Canonical fieldRef/recordFamilyRef phải ánh xạ xuyên alias/rename và versions; không dùng raw email/phone, customer IDs hoặc secret values làm measurement keys, metrics labels hay ticket titles.

## 6. Source classification record tối thiểu

Một source register nên lưu **attributes để định hướng policy**, không nhất thiết lưu giá trị dữ liệu.

| Field | Nội dung | Lý do |
|---|---|---|
| sourceRef / sourceVersion | Opaque ID, schema/version | Reproducibility |
| sourceType / environment | SQL, files, SaaS; prod/nonprod | Extraction restrictions |
| authoritativeRole | primary/replica/derived/backup | Truth priority |
| businessOwnerRef / stewardRef | Accountability | Approval/escalation |
| technicalOwnerRef | Adapter/infra on-call | Implementation |
| tenantRegionScope | Tenant/region reference | Boundary/residency |
| sensitivityLabelRef | Trusted label or Unknown | Baseline protection |
| provenance / evidenceRef | How label was confirmed | Confidence/freshness |
| recordFamilyRef | Data family for retention | Purpose and lifecycle |
| purposeRefs | Allowed processing purposes | Need-to-know filter |
| approvedActorActionRefs | Read/Export/Transform | Migration account grants |
| recipientAllowlistRef | Target/consumer scopes | Egress governance |
| retentionRuleRef / holdRef | Deletion constraints | Transfer/copy lifecycle |
| fieldsAndLineageRef | Canonical columns/schema | Projection/mapping |
| copyInventoryRef | Storage/replica/external | Residual risk |
| lastScanAt / scanMode | Coverage and freshness | Unknown distinction |
| qualityState / conflictState | Inconsistent mappings | Quarantine/review |
| migrationEligibility | APPROVED/REVIEW/BLOCKED | Gate |
| exceptionRef / expiry | Authorized special case | Not automatic compliance |

### 6.1. Ownerless data

Một source chưa có owner không thể tự approved Public. Đặt OWNER_UNKNOWN và route accountable governance group; với active risk có thể cần containment theo incident policy.

### 6.2. Metadata bản thân cũng nhạy cảm

Tên bucket, source path, vendor list và evidenceRef có thể tiết lộ sơ đồ dữ liệu. Registry cần access, export authorization, audit và retention; không paste raw matches vào tickets.

### 6.3. Label provenance bắt buộc

Một auto-label từ regex hoặc ML là proposal nếu policy yêu cầu owner approval; metadata đã được chép qua nhiều lần không tự authoritative khi source thay.

## 7. Mô hình trạng thái classification cho nguồn

Trạng thái cần tách **đã phát hiện** khỏi **được xác minh** và **đủ điều kiện migration**.

~~~mermaid
flowchart TD
    A["DISCOVERED_SOURCE"] --> B["INVENTORIED"]
    B --> C["CLASSIFICATION_PROPOSED"]
    C --> D{"Owner/evidence sufficient?"}
    D -->|No| E["UNKNOWN_OR_PARTIAL"]
    E --> F["Restricted intake and review"]
    F --> C
    D -->|Yes| G["CLASSIFICATION_VERIFIED"]
    G --> H["PURPOSE_AND_LIFECYCLE_REVIEW"]
    H --> I{"Migration scope permitted?"}
    I -->|No| J["BLOCKED_OR_HELD"]
    I -->|Conditional| K["APPROVED_WITH_CONSTRAINTS"]
    I -->|Yes| L["APPROVED_FOR_SPECIFIC_TARGET"]
    K --> M["Migration plan and gates"]
    L --> M
    M --> N["SOURCE_TO_TARGET_VERIFIED"]
    N --> O["POST_CUTOVER_MONITORING"]
    O --> P{"Schema/policy/recipient changed?"}
    P -->|Yes| C
    P -->|No| O
~~~

### 7.1. Verified classification ≠ authorized export

Owner xác nhận source Restricted chỉ nói data class. Migration export còn cần purpose, actor action, recipient, location/region, retention và security controls approval.

### 7.2. Unknown không tạo auto-allow

Nếu scanner không đọc được source, policy có thể yêu cầu hold migration, quarantine/isolated staging hoặc manual review theo authority; không ép một quyết định tự động chung cho mọi trường hợp.

### 7.3. Kiểm tra target riêng

SOURCE_TO_TARGET_VERIFIED chỉ được ghi sau actual readback of target label/ACL/purpose/retention và lineage. Source label verified không có nghĩa các metadata được migrate chính xác.

## 8. Quy trình tổng quát source classification trước migration

Một workflow hợp lý:

1. Khóa phạm vi nguồn từ **authoritative inventory**, thêm discovered shadow data/copies.
2. Xác định **source/technical type**, authoritative role và access capabilities.
3. Lấy **schema/field/record/document/event inventory**, gồm aliases, dynamic paths, version/headers.
4. Xác định **owner, purpose, recipients, data subjects/tenant/region và retention**.
5. Quét/phân tích **sensitivity, confidence, unknowns** bằng metadata, rules, sampling/controlled content review khi authorized.
6. Resolve **label conflicts, inheritance, policy changes, stale evidence** và risk review.
7. Chốt **migration eligibility**, allowed fields/rows, transformations, target controls, holds/deletion rules.
8. Duyệt **migration manifest, mapping, data contracts, processor/recipient rights**.
9. Thử nghiệm với **synthetic data** và kiểm validation/completeness/negative auth.
10. Stage/extract trong controlled enclave với least privilege, encrypted transport/storage nếu phù hợp.
11. Verify labels, allowed fields, effective access, records, lineage và per-copy disposition.
12. Cutover qua gated criteria, monitor drift/rollback, settle staging/temp/source copies theo approved schedule.

### 8.1. Classification là đầu vào chứ không phải phần trang trí

Policy phải **enforce** quyết định: ví dụ source Restricted nhưng target Public bucket thì fail gate, không chỉ tạo warning gửi mail.

### 8.2. Không dùng một công việc migration để cấp quyền mới vô hạn

Service account dùng cho extract cần scope READ/EXPORT đúng dataset/fields/records và window, credential rotation/audit; không dùng admin token suốt thời gian vô hạn.

## 9. Source inventory và data discovery thực tiễn

### 9.1. Kết hợp control plane và data plane

Control plane: catalog, schemas, object tags, role grants, retention schedules, vendor configuration. Data plane: actual queries, fields, ACL effective checks, content classifiers khi được phê duyệt, sampled event shapes và transform outputs. Hai nguồn có thể bất đồng.

### 9.2. Phân loại dựa trên schema và content

Regex/keyword/NER/checksum/structured data discovery giúp đề xuất classes. Nhưng field name "secret" có thể là example, một free text thiếu keywords vẫn chứa PII, và encrypted object không quét được. **No match ≠ Public**, confidence không thay owner approval.

### 9.3. Scan boundaries và sampling

Một scan sample 1% rows không chứng minh 99% còn lại không có PII; khi risk cao hoặc schema heterogeneous cần approved verification strategy. Ghi scanMode, supported modalities, pagination, lastHealthyAt và false-negative caveats.

### 9.4. Source connector 403/429/timeout

Không coi empty result do permission denied là source empty. Mở SOURCE_UNOBSERVABLE finding, giữ trong denominator, assigned platform/data owner, review access/security.

### 9.5. Data discovery có thể tạo bản sao nhạy cảm

Một công cụ classifier gửi raw rows cho external API tạo egress mới; classification pipeline cũng cần purpose/recipient/retention, field projection, least privilege và no raw logs.

## 10. Phân loại nguồn theo purpose và necessity

Migration không phải cơ hội “copy mọi thứ vì sau này có thể hữu ích”. Mỗi target dataset/consumer cần **purposeRef** đã duyệt, danh sách necessary fields, scope records, granularity và retention.

| Flow | Necessary data ví dụ | Tránh move | Lý do |
|---|---|---|---|
| Order status read model | orderRef/status/ETA | full address, raw payment ref | Customer viewing |
| Courier task | taskRef + contact in active task | global customer riskScore | Limited task purpose |
| BI delivery trends | date, zone, aggregate status counts | recipientPhone/email | Aggregate analytics |
| Payment reconciliation | scoped transaction refs | full supportNote | Financial accuracy |
| Security operations | route template, decision, time, actorRef | raw Authorization headers | Diagnostic/audit |
| Search index | approved searchable fields | private comments by default | Least exposure |
| RAG support | authorized status summary | unrestricted support tickets | Current ACL/purpose |
| Synthetic nonprod | invented order/status data | production customer dumps | Test isolation |

### 10.1. Source classification và target use-case cần gặp nhau

Source Restricted không đồng nghĩa cấm mọi migration; có thể migrate đúng scope sang target được phép với controls tương ứng. Ngược lại source Internal không đồng nghĩa mọi target được đọc: thiếu purpose thì field vẫn thừa.

### 10.2. Data quality và nghĩa vụ xóa ảnh hưởng eligibility

Một row đã bị yêu cầu xóa hoặc accuracy correction không nên được backfill từ snapshot cũ rồi phục hồi vào hệ mới. Phải áp tombstone/correction registry và review holds/contract scope.

### 10.3. Required-field completeness

Bỏ raw recipientPhone khỏi customer status view là đúng nhưng nếu bỏ deliveryStatus khiến feature hỏng thì migration không đạt acceptance. Kiểm positive business behavior cùng negative privacy tests.

## 11. Trusted label và provenance trong migration

Một nhãn có ích khi người nhận biết **ai, bằng quy tắc nào, vào thời điểm nào và trên phiên bản dữ liệu nào** xác nhận nhãn. “Đã có tag Confidential trong CSV header” không đủ chứng minh việc phân loại đúng.

### 11.1. Các nguồn nhãn có độ tin cậy khác nhau

| Nguồn phân loại | Ưu điểm | Hạn chế | Cách xử lý |
|---|---|---|---|
| Data owner attestation | Context và purpose chính thức | Có thể stale nếu source đổi | Version/freshness checks |
| Approved catalog policy | Tính thống nhất | Coverage phụ thuộc inventory | Check source binding |
| Deterministic detector | Reproducible for known patterns | False negatives/positives | Controlled review, calibrate |
| ML/NER classifier | Nhận diện unstructured patterns | Non-deterministic, confidence | Proposal/reviewer gating |
| Inherited parent label | Fast propagation | Label có thể rơi trên copy | Trust chain validation |
| Vendor-provided claim | Có khả năng giải thích source | Không luôn audit được | Contract/provenance limitations |
| Manual operator override | Giải case exception | Có thể over-broad/downgrade | Reason, approver, expiry |
| Historical migration manifest | Có lineage | Policy và source schema có thể đổi | Revalidate against current |

### 11.2. Label state không chỉ là string

Hỗ trợ VERIFIED, PROPOSED, INHERITED_VALID, STALE, CONFLICTED, UNKNOWN, OVERRIDE_PENDING và EXCEPTION_APPROVED. Không coi nhãn tồn tại là verified; kiểm state/provenance/policy version.

### 11.3. Confidence và impact tách biệt

Một classifier cho confidence 0.62 trên public object có dấu hiệu credential không nên bị gán Low chỉ vì xác suất chưa cao. Có thể yêu cầu restricted staging/incident assessment trước owner review theo approved risk policy.

### 11.4. Snapshot freshness

Một nguồn có nhãn đúng vào tháng trước nhưng schema vừa thêm free-text field cần review mới. Ghi sourceSchemaVersion, dataFingerprint/provenanceRef, verifiedAt, reviewedActorRef và policyVersion.

### 11.5. Không đưa raw matched value vào manifest

Label evidence chỉ cần ruleID, category, fieldRef, confidence band, scan scope và controlled evidenceRef. Nếu reviewer cần xem raw sample, phải qua approved evidence vault và current access decision.

## 12. Label inheritance và propagation qua pipeline

Classification có thể kế thừa từ dataset/table/folder sang field/object/conversion, nhưng phải có quy tắc rõ cho cả **nâng độ nhạy cảm** và **biến đổi có thể giảm khả năng liên kết**.

### 12.1. Preserve by default

Nếu Restricted source field được copy raw sang target, target không được tự hạ xuống Internal. Field alias, data format conversion, compression, encryption, partitioning hoặc backup không làm nội dung bớt sensitive.

### 12.2. Union/merge nhiều sources

Khi target table kết hợp customer source Confidential và payment event Restricted, cả target dataset/control boundary phải đáp ứng **những nghĩa vụ của dữ liệu đóng góp**; không dùng nhãn target tĩnh thấp hơn để override.

### 12.3. Split/extract có thể giảm footprint

Nếu chỉ đưa orderRef/status/ETA sang status read model, target không chứa raw payment credential. Khi đó output profile có thể có label phù hợp theo fields thật và re-identification context, nhưng **không** hạ label nguồn gốc.

### 12.4. Derived data chưa chắc Public

Hashed email, pseudonymous customerRef, risk score, embedding, aggregate nhóm nhỏ hoặc contact summary vẫn có thể nhạy cảm/linkable. Chỉ declassify khi transformation được approved và có evidence, threat/inference review tương xứng.

### 12.5. Label propagation không luôn tự động trong vendor system

CSV export có thể mất object tags, Parquet metadata khác schema registry, broker consumers bỏ header label, ETL bỏ catalog associations. Migration cần verify target metadata + enforcement, không chỉ theo lineage assumptions.

### 12.6. Field vs dataset labels

Target dataset có field Public và Restricted; dataset-wide Restricted floor giúp ngăn oversharing nhưng field-level profiles vẫn cần để minimize authorized use. Hệ đích không hỗ trợ field labels phải dùng compensating controls/segregation theo approval.

## 13. Conflict resolution: source và target không đồng nhãn

Một xung đột có thể phát sinh khi hai sources disagree về classification, field provenance, owner, purpose hoặc retention. Không giải quyết bằng “lấy nhãn dễ dùng nhất”.

| Conflict | Ví dụ | Cách xử lý |
|---|---|---|
| Label lower downstream | Source Restricted, target Internal | Block/quarantine, authoritative review |
| Multiple source classes | Public catalog + Confidential CRM | Reconcile per-field/per-flow |
| Owner mismatch | CRM owner vs data lake steward | Identify accountable decision owner |
| Purpose mismatch | Delivery operations → marketing | Block unless approved basis |
| Retention mismatch | Source 30 days vs target indefinite | Approved schedule mapping, TTL |
| Hold conflict | Source held, target purge job running | Hold-aware disposition guard |
| Classification stale | New supportNote v5 unreviewed | Reclassify before raw transfer |
| Vendor claim not verifiable | Provider says “encrypted” | Record limitation; no silent trust |
| Masking mismatch | Source masked API, target raw DB | Verify representation/access |
| Residency mismatch | Data constrained region A, target B | Legal/contract review before transfer |

### 13.1. Conservative temporary controls

Trong khi owner resolution chưa xong, cách an toàn thường là **hạn quyền và không đưa dữ liệu nhạy cảm sang target ngoài approved scope**. Không mặc định blocking mọi case không cần thiết; authority cân nhắc Availability/critical services.

### 13.2. Không suy highest label là toàn bộ lời giải

Nếu source có hold và target có expiry, chỉ lấy sensitivity max không giải quyết được nghĩa vụ retention. Attributes có thể phải kết hợp bằng **constraint conjunction** và exception-specific logic chứ không chỉ một thứ tự Public<Internal<Confidential<Restricted.

### 13.3. Human approval và history

Label downgrade hoặc conflict resolution cần approverRef, reasonCode, evidenceRef, affected field/record/copy scope, occurredAt và policy version. Tránh sửa history cũ để metric green.

### 13.4. Không tự ngụy tạo xác suất classification

Một “trust score” nội bộ có thể hỗ trợ ưu tiên kiểm nhưng không phải legal certainty hoặc probability of data breach. Kết luận cuối phụ thuộc owner/approved policy.

## 14. Unstructured sources và metadata khó tin

Nguồn migration thường có PDF scans, images, emails, chat messages, spreadsheets, zipped attachments, binary dumps hoặc free-text notes. Static schema không đủ phân loại content.

### 14.1. Phân lớp kiểm tra

1. Content type từ trusted detection, không chỉ extension.
2. Container metadata: document author, tags, revision history, embedded links.
3. Extracted text/OCR/NER với coverage và confidence.
4. Attachments/embedded objects: spreadsheets có hidden sheets, PDF annotations, images có EXIF.
5. Access/sharing state: public links, recipients, tenant roles.
6. Record-specific retention/holds và legal processing purposes.

### 14.2. Không dựa vào file extension

Một file .csv có thể chứa free text PII; .png có thể chụp screen credentials; .zip encrypted có thể unreadable. Ghi content-scanner support state và Unknown nếu thiếu quyền giải mã/khả năng kiểm.

### 14.3. OCR/NER là công cụ, không phải chứng thực toàn bộ

Một classifier đọc được 80% documents không chứng minh 20% còn lại Public. Unscannable objects phải vào review backlog với owner, high-risk fallback controls và explicit coverage.

### 14.4. Hidden metadata không biến mất khi render redacted

Một PDF nhìn đã che phone nhưng text layer/comments/metadata còn raw. Khi migrate/redact, test extracted and exposed content ở target; đừng chỉ kiểm screenshot.

### 14.5. Source retention vs derivative retention

Một email có support attachment có thể bị hold, trong khi extracted plain text/search index cần lifecycle khác. Copy ledger theo source document/version → derivatives và approved disposition.

## 15. Phân loại mức sẵn sàng migration (migration eligibility)

Một source verified Confidential có thể được phép chuyển đúng target với bảo vệ phù hợp. Một source Internal không có approved purpose cho migration có thể bị chặn. Vì vậy eligibility có các điều kiện bổ sung.

| Eligibility | Ý nghĩa | Hành động |
|---|---|---|
| APPROVED_FOR_TARGET_SCOPE | Allowed fields/records/recipient rõ | Migrate with gates |
| APPROVED_WITH_TRANSFORMATION | Must mask/aggregate/filter | Transform and verify |
| REVIEW_REQUIRED | Owner/purpose/label/evidence thiếu | Quarantine/limit access |
| BLOCKED_BY_POLICY | Purpose/region/recipient prohibited | Do not extract into target |
| HELD_WITH_CONSTRAINTS | Hold/retention requires preservation | Approved scope and access |
| DELETION_PENDING | Record subject to disposition | Apply tombstones, hold review |
| UNKNOWN_SOURCE_SCOPE | Connector cannot enumerate | No false full-completion |
| EXCEPTION_APPROVED_EXPIRING | Timebound scoped deviation | Separate residual risk and review |

### 15.1. Gate không tự áp dựa vào YAML tag

Chỉ gắn migrationEligibility APPROVED trong catalog chưa đủ nếu ETL job vẫn có SELECT * và write raw into unrestricted bucket. Enforcement phải có service/IAM/data contracts và tests.

### 15.2. Data subject requests và holds ưu tiên theo nghĩa vụ

Nếu một row deletion pending, đừng blindly copy from historical snapshot. Nếu hold áp dụng hợp lệ, đừng xóa trái quyết định; xử lý held record theo access/restore restrictions và next review.

### 15.3. Purpose thiếu là trạng thái review

Không dùng “business wants all data” như purpose statement. Mô tả specific task, data attributes, actor/recipient, necessity, lifetime và approval.

## 16. Source-to-target mapping và classification contract

Một mapping phải chuyển cả data fields lẫn **control metadata** hoặc tạo target controls tương đương. Mapping mỗi column name/type là chưa đủ.

| Source aspect | Mapping cần thiết | Verify target |
|---|---|---|
| Canonical fieldRef | Source column → target path | Rename/alias lineage |
| Data class | Confidential/Restricted/Unknown | Label and enforcement |
| PurposeRef | Allowed tasks/flows | Field/record policy |
| Tenant/subject scope | TenantRef, region, partition | No cross-tenant joins |
| Actor/action | READ, EXPORT, MASK/REVEAL | Effective authorization |
| Transformation | Drop, mask, tokenize, aggregate | Actual representation |
| RetentionRuleRef | TTL/record schedule | Effective lifecycle controls |
| Hold/tombstone | Preserve/delete restrictions | No unauthorized resurrection |
| Provenance/evidence | Source schema and policy version | Audit chain |
| Copy inventory | Staging/export/backup/target | Post-cutover disposal |
| Data quality invariants | Keys, referential integrity | Positive functional tests |
| Target storage/region | Approved recipient and residency | Provider effective config |

### 16.1. Target label không phải chuỗi sao chép mù

Nếu target có taxonomy khác, mapping cần semantic equivalence và owner approval, không lấy case-insensitive string map “RESTRICTED→internal” chỉ vì target không có level tương ứng.

### 16.2. Giữ fieldRef qua transform

Một encrypted/tokenized derived field có thể vẫn linkable tới source person. Lineage mapping giúp xóa/correction, audit và ABAC phù hợp. Không loại sourceRef khi tạo surrogate key mà không có controlled mapping.

### 16.3. Không copy field thừa vào staging “tạm”

Nếu staging raw full database chỉ để sau đó bỏ 70% fields ở target, migration vẫn đã tạo extra sensitive copy. Tốt hơn áp source projection/minimal extraction khi feasible và authorized; nếu cần raw staging, có explicit risk approval, TTL, IAM, encryption và cleanup.

### 16.4. Target owner phải chấp nhận nghĩa vụ

App owner/hệ đích chịu trách nhiệm enforce label/purpose/retention, không chỉ “nhận file”. Data owner xác định semantics; platform security verifies effective controls.

## 17. Minimization ở từng bước migration

Một migration có nhiều data boundaries:

~~~mermaid
flowchart LR
    S["Classified source"] -->|authorized projection| E["Extraction service"]
    E -->|scoped transport| T["Restricted staging"]
    T -->|approved transform| V["Validation/quarantine"]
    V -->|minimal load| D["Target data store"]
    D --> P["Authorized serving profiles"]
    E -. "audit metadata" .-> A["Metadata-only evidence"]
    T -. "TTL / copy ledger" .-> C["Lifecycle controller"]
    V -. "reject opaque refs" .-> Q["Error queue with safe payload"]
    D -. "label/ACL readback" .-> R["Verifier"]
    P -. "negative auth tests" .-> R
~~~

### 17.1. Collection/read minimization

SELECT necessary columns and rows, filter tenant/purpose early, resolve deletion/hold eligibility. If source is API, use endpoint field masks/projections rather than bulk dump when supported and authorized.

### 17.2. Transport minimization

Không đưa raw identifiers vào filenames, signed URLs, message keys hoặc cloud audit parameters. Encryption in transit and at rest protects confidentiality but **does not make unnecessary collection permissible**.

### 17.3. Staging minimization

Một staging bucket được đặt TTL 24h minh họa không đảm bảo thực tế xóa physical versions/backups; cần per-copy lifecycle outcome, object versioning/replication semantics, monitoring cleanup failures.

### 17.4. Transform và output

Nếu target chỉ dùng tổng hợp, aggregate ở boundary sớm nhất phù hợp. Nếu masking/tokenization, phân biệt representation change và actual field removal; lookup table/key scope cần approval.

### 17.5. Error handling minimization

Reject row có raw supportNote lỗi parse không được đẩy full payload vào shared DLQ/log/support ticket. Dùng opaque recordRef, bounded reason codes, controlled reprocess vault khi cần.

## 18. Retention, holds, deletion và corrections khi di chuyển nguồn

Một migration có nguy cơ **kéo dài vô hạn vòng đời** của dữ liệu khi copy sang target với TTL mới mặc định, hoặc **hồi sinh** dữ liệu từng bị xóa.

### 18.1. Retention anchor cần semantic continuity

Nếu source record createdAt đã 2 năm và retention policy tính từ eventAt, target không được reset age bằng importedAt rồi giữ thêm cả chu kỳ; cần approved retention anchor và mapping, trong giới hạn nghĩa vụ thực.

### 18.2. Legal hold cần scoped enforcement

Một subset records đang hold không đồng nghĩa toàn database được retain vô hạn; cũng không được bỏ hold khi data sang target. HoldRef/authority, access restrictions, time of review và release trigger cần mapping.

### 18.3. Tombstone/replay

CDC hoặc import snapshot cũ có thể reinsert records đã deleted. Migration phải áp current tombstone/deletion log hoặc equivalent source-of-truth snapshot/sequence guard, kiểm no resurrection trước cutover.

### 18.4. Data corrections

Nếu tên/địa chỉ đã được sửa gần đây, một old warehouse export có thể overwrite correct source value; dùng source authority, version ordering, correction manifest và record-level consistency verification.

### 18.5. Backups và immutability

Một backup immutable có thể giữ dữ liệu hợp lệ theo recovery/hold policy; không tự xóa shared encryption key chỉ để báo complete. Restrict access, restore gates và planned disposition khi được phép; report HELD/RETAINED_APPROVED thay vì VERIFIED_DISPOSED.

### 18.6. Dữ liệu phải xóa trước migration

Nếu record đã expired và không có hold/obligation khác, policy có thể yêu cầu disposition thay vì transfer; không mặc định lưu thêm dưới tên target để “phòng khi cần”.

## 19. Quyền truy cập nguồn, target và tài khoản migration

### 19.1. Least privilege theo action

Principal đọc source phải có đúng READ/EXPORT được duyệt; target writer chỉ được ghi đúng collections/fields/tenant scope; validation reviewer không có quyền bulk raw export khi không cần.

### 19.2. Tách human và service identities

Migration runner có ephemeral credentials/timebound access, identity được kiểm chứng, audit actions; tránh dùng shared root DB account hoặc credentials copy vào pipeline YAML/logs.

### 19.3. ABAC/PDP ở target

Source label, record tenant, actor purpose và action có thể cần PDP/PEP enforcement. Không tin header do client khai “classification: PUBLIC”; resolve trusted metadata tại server.

### 19.4. Field-level reveal khác read

READ_MASKED không cấp REVEAL_RAW, COPY_RAW, EXPORT hoặc DELETE. Một support user có thể thấy masked phone trên app nhưng không tải full CSV; test authorized and denied combinations.

### 19.5. Signed URL và resource ACL

Đặt target bucket private chưa đủ nếu old public object versions, signed URLs dài hạn, CDN caches hoặc external shared links còn truy cập. Copy review cần effective access readback.

### 19.6. SoD và break-glass

High-risk migration có thể cần independent approval; break-glass account phải scoped, expiry/audit và post-use review. Không mặc định bypass labels cho toàn migration window.

## 20. Chia sẻ và external recipients trong source migration

Migration thường gửi data tới cloud service, SaaS importer, managed ETL, external consultant hoặc partner. Mỗi recipient là một data flow mới hoặc mở rộng flow cũ.

### 20.1. Recipient review

Xem approved recipient, purpose, region, subprocessors, contractual processing terms, field allowlist, retention, deletion API, access model và onward transfers theo authority.

### 20.2. Data class không tự cho phép export

Một source Internal có thể chỉ dành cho order operations; export sang vendor analytics khác purpose vẫn cần approval. Confidential data có thể được phép chuyển qua authorized processor với controls phù hợp.

### 20.3. Vendor says Accepted không phải Verified

Provider trả HTTP 202 Accepted khi nhận deletion request nhưng có thể chưa xóa. Ghi Pending/Recipient-reported cho tới khi có proof theo available scope; unknown copies có sponsor và next action.

### 20.4. Migration tool telemetry

Một ETL SaaS có thể lưu query text, job samples, failed rows, debug traces hoặc connector secrets. Phân loại tool output/log recipients, không chỉ data plane target.

### 20.5. Unmanaged exports

Một engineer tải full export về laptop hoặc email vendor để “nhanh”, tạo bản sao ngoài inventory. Chỉ dùng approved channels/roles; nếu incident đã xảy ra, tạo copy ledger và remediation, không bỏ qua vì data eventually imported successfully.

## 21. Batch migration, CDC, dual-write và classification drift

Không có một cơ chế chuyển dữ liệu đúng cho mọi nguồn. Mỗi cách có những cửa ngõ nơi labels, timestamps, access scope và copies có thể bị mất.

| Kiểu di chuyển | Cách hoạt động | Rủi ro source classification |
|---|---|---|
| One-time batch | Snapshot rồi import | Snapshot stale, old deletion replay |
| Incremental batches | Partition/window changes | Gaps, duplicate windows, policy drift |
| CDC | Stream inserts/updates/deletes | Before images có PII, tombstone lag |
| Dual-write | Old and new both written | Divergent labels/retention/consent |
| Shadow read | Read target alongside old | Raw debug payload, extra exposure |
| Bulk export to SaaS | File import externally | Unknown recipient copies/retention |
| Reindex/search rebuild | Recompute derived index | ACL/label/tombstones lost |
| Lakehouse migration | Copy Parquet partitions | Hidden columns/object metadata |
| Backup/restore | Restore physical snapshot | Old rights/deleted records revived |

### 21.1. Batch snapshot

Snapshot phải có consistent read boundary và source watermark; label/hold/purpose registry được version pinning hoặc reconciled. Nếu copy kéo dài nhiều giờ, source policy có thể thay giữa batches: lưu policyVersion per chunk và revalidate before publish.

### 21.2. CDC before/after images

Change event có thể ghi cả old và new raw values; broker, DLQ, schema registry, third-party connector có retention riêng. Dù target chỉ cần 3 fields, raw before image không nên được phát cho consumer ngoài purpose.

### 21.3. Dual-write divergence

Nếu application ghi dữ liệu vào cả source và target, một phía có thể fail auth/label/TTL update nhưng phía kia thành công. Cần mismatch metrics, version conflict resolver, safe retry và no silent fallback to more permissive target.

### 21.4. Idempotency và duplicate events

Repeated CDC event không tạo extra copies/records hoặc nhãn khác nhau. Use stable migration eventRef/recordRef with transaction/outbox/replay windows, nhưng không đưa personal identifier làm Kafka key nếu policy cấm.

### 21.5. Không dùng “last write wins” cho mọi attribute

Một old event tới muộn có thể hạ classification, xóa hold hoặc overwrite corrected address. Metadata control thường cần policy-authoritative precedence/version checks, khác giá trị business data.

## 22. Mapping classification qua thay đổi schema

Source column name/type không nhất thiết khớp target; migration manifest phải nêu **canonical field concept và transformation semantics**.

| Source field | Target field | Transformation | Classification caution |
|---|---|---|---|
| recipient_phone | courierContactRef | Approved tokenization | Lookup remains linkable |
| delivery_status | status | Enum mapping | Preserve correctness |
| created_at | eventOccurredAt | Time normalization | Retention anchor unchanged |
| support_note | not imported | Drop from status read model | Source/copies still exist |
| payment_ref | not imported | Exclude | Prevent accidental debug output |
| customer_email | notificationDestination | Scoped projection | Purpose/action-specific |
| city | geographicRegion | Normalize | Small group inference possible |
| entire_customer_json | NOT_ALLOWED | No arbitrary JSON map | Unknown nested fields |
| old_classification | target_label_ref | Trusted semantic mapping | No downgrade by string |
| legal_hold_ref | target_hold_constraint | Preserve scoped hold | No automatic expiry reset |

### 22.1. Column rename vs removal

Nếu source phone đổi tên thành mobileNumber, **semantic field vẫn tồn tại**; dashboard không được nói “một PII field đã xóa”. Canonical lineage giúp source-to-target reconciliation.

### 22.2. Nested/dynamic fields

JSONB/Avro unions/GraphQL dynamic projections có thể có field mới không trong catalog; không dùng open-ended dynamic map để copy raw fields vượt allowlist. Unknown dynamic path phải review/deny/quarantine theo policy.

### 22.3. Type conversion có thể tạo Integrity issues

Money decimal sang double có thể mất precision; timestamp chuyển local/UTC sai ảnh hưởng retention anchor; encoding có thể biến masked value. Classification kiểm confidentiality nhưng migration validation cần Integrity và Availability.

### 22.4. Blank/null không phải thật sự xóa field

Nếu target giữ rawPhone key nhưng null, schema-level field count vẫn tồn tại; source may still be read/logged. Distinguish OMIT, NULL, MASK, TOKENIZE, DROP, DELETE_SOURCE và DISPOSE_COPY.

## 23. Migration staging: nơi rủi ro tăng nhanh

Staging thường tồn tại “tạm thời” nhưng permissions rộng, snapshots khó xóa hoặc job debug tạo raw dumps không có owner.

### 23.1. Thiết kế staging hợp lệ

- Network/storage boundary dành riêng, không public by default.
- Dedicated least-privilege service identity và encrypted transport/storage theo sensitivity.
- Dataset/field labels và immutable provenance refs liên kết source.
- TTL/retention/hold policy đã phê duyệt, backup/versioning reviewed.
- Bounded object names/metadata không chứa customer IDs hoặc secrets.
- Job logs chỉ chứa counts/codes/opaque batchRef, không raw rows.
- Error quarantine có ACL/retention riêng, không email failed CSV.
- Source/target permissions được review trước job run.
- Staging copy ledger cho object/version/replica/temporary tables.
- Cleanup có actual readback và exception/failure escalation.

### 23.2. TTL không đồng nghĩa đã xóa mọi bản

Một bucket lifecycle job có thể chỉ thêm delete marker khi versioning active. Cần provider-specific behavior, noncurrent versions, replication và recovery copies khi báo disposed.

### 23.3. Sampling dữ liệu thật để test

Không mặc định sử dụng production snapshot trên laptop/staging. Dùng synthetic trước; nếu real data thật sự cần, phải có business/security approval, field minimization, access, region, expiry, copy tracking và cleanup.

### 23.4. Quarantine khi classification mismatch

Nếu row thuộc Restricted trong một batch đã declare Internal, dừng/suspend publish cho affected scope, restrict quarantine và re-evaluate mapping. Không tự “repair” bằng cách hạ source label.

## 24. Cutover và rollback dưới góc nhìn data protection

Cutover đổi đường phục vụ dữ liệu, nên không chỉ kiểm traffic/success rate; phải kiểm **effective rights, metadata, retention, read paths, copies và khả năng quay về trạng thái an toàn**.

### 24.1. Pre-cutover gates

- Inventory và data/field class coverage đạt approved acceptance.
- Migration mapping/purpose/recipient scope được owner approve.
- Target policy enforcement, IAM/ABAC/masking, export controls đã test.
- No high-risk unresolved Unknown gây exposure ngoài scope.
- Source-to-target validation theo row/field/tenant/record family.
- Legal hold, retention, tombstones, correction versions được đồng bộ.
- Backups/restoration, source re-enable và rollback safety có plan.
- Monitoring có source/target watermark, label drift và DLP alerts.
- Staging/copy ledger, cleanup owner và approved deadlines rõ.

### 24.2. Canary rollout

Chỉ chuyển một scoped tenant/dataset cohort và kiểm controlled representations cùng negative auth/field tests. Không dùng real personal data ở public canary; nếu production canary cần, owner/risk approval và minimal probes.

### 24.3. Rollback không tự được phép

Quay về source có thể làm sống lại public v1 endpoint, cũ hơn về nhãn/retention/consent. Rollback gate phải reapply current policy/tombstones, audit và restrict old egress paths.

### 24.4. Dual-read không tạo log so sánh raw

Shadow compare có thể ghi cả old/new payload vào APM debug. Thay bằng keyed field-level counts/hashes an toàn và controlled diff vault khi thật cần; hashes có thể linkable nên cũng cần bảo vệ.

### 24.5. Decommission source

Không xóa source khi chưa có verification/records hold/recovery approval; nhưng cũng không giữ source vô hạn “để phòng” mà không owner/retention. Khi decommission, kiểm admin accounts, credentials, backups, replicas, object versions và third-party exports.

## 25. Source-to-target verification matrix

Một migration thực chất cần chứng minh cả **data completeness** và **policy fidelity** theo scope.

| Assertion | Evidence gợi ý | False pass cần tránh |
|---|---|---|
| Allowed rows migrated | Counts per tenant/partition with snapshotRef | Count equal nhưng records khác |
| Required fields preserved | Schema/functional tests | Count bằng nhưng null sai |
| Unnecessary fields absent | Contract and data-plane scans | UI hide nhưng JSON raw |
| Sensitivity labels mapped | Target label readback | Metadata CSV chưa applied |
| Trust/provenance intact | Lineage refs/checksums | Alias rename xem như removed |
| Purpose enforced | PDP/ABAC negative tests | Comment trong policy file |
| Tenant boundary intact | Cross-tenant access/row tests | Same test user only |
| Mask/export actions correct | READ_MASKED/EXPORT_RAW tests | UI masking alone |
| Retention anchor preserved | Compare approved record lifecycle metadata | Reset TTL at import |
| Holds respected | Hold-aware write/disposition tests | Hold copied as free-text note |
| Tombstones applied | Restore/replay negative test | Source query missing row only |
| Existing copies tracked | Copy inventory and versioning | Cleanup one object only |
| Vendor obligations retained | Contract/receipt/disposition | HTTP 202 Accepted |
| Logging minimized | Synthetic canary across sinks | App logger alone clean |
| Monitoring healthy | Connector watermark/coverage | Zero findings on outage |
| Recoverability verified | Isolated restore positive test | Destroy backup key to minimize |

### 25.1. Bytes and row counts không đủ

Một million records được load nhưng wrong tenant ACL hoặc missing classification có thể là high-impact failure. Row counts cần per-category/tenant/record family, source snapshot anchor và integrity checks.

### 25.2. Count=0 không chứng minh không có data

Nếu source connector 403 hoặc target scanner thiếu permissions, “0 sensitive fields” là UNKNOWN_NOT_OBSERVED, không verified absence.

### 25.3. Verification cần actual target state

Policy file ghi target_label Restricted nhưng target object/column tags hoặc ABAC enforcement chưa áp; đánh pending/unverified, không chỉ tin plan.

### 25.4. Một negative auth test có phạm vi

GET từ user A trả 403 cho record B chỉ chứng minh actor/action/path đó; bulk export, partner service identity hoặc old signed link có thể khác. Coverage matrix phải explicit tested profiles.

## 26. Manifest JSON mô tả source classification và migration

Manifest phải mô tả **nguồn, phiên bản, owners, nhãn/nguồn chứng cứ, purpose, target/recipient, ánh xạ field, lifecycle và verification plan**, nhưng không đưa raw PII hoặc credential vào JSON.

~~~json
{
  "manifestRef": "MIG-DEMO-2026-004",
  "sourceRef": "orders-legacy-production",
  "sourceSchemaVersion": "orders-v5",
  "sourceType": "POSTGRESQL_RELATIONAL",
  "authoritativeRole": "SYSTEM_OF_RECORD",
  "environment": "production",
  "tenantScopeRef": "scoped-business-tenant-set",
  "sourceOwnerRoleRef": "orders-data-owner",
  "classificationState": "VERIFIED_WITH_KNOWN_GAPS",
  "sourceSensitivityRef": "CONFIDENTIAL_WITH_RESTRICTED_FIELDS",
  "classificationPolicyVersion": "DATA-LABELS-V5",
  "purposeRef": "CUSTOMER_VIEW_DELIVERY_STATUS",
  "migrationEligibility": "APPROVED_WITH_TRANSFORMATION",
  "recipientRef": "order-status-read-model",
  "targetRef": "order-status-v2",
  "sourceSnapshotRef": "snapshot-opaque-2026-11-30",
  "sourceWatermarkRef": "wal-position-opaque",
  "fieldMappings": [
    {
      "canonicalFieldRef": "ORDER_REF",
      "sourcePath": "orders.order_ref",
      "targetPath": "status.orderRef",
      "action": "COPY",
      "required": true
    },
    {
      "canonicalFieldRef": "DELIVERY_STATUS",
      "sourcePath": "orders.delivery_status",
      "targetPath": "status.deliveryStatus",
      "action": "COPY",
      "required": true
    },
    {
      "canonicalFieldRef": "RECIPIENT_PHONE",
      "sourcePath": "orders.recipient_phone",
      "targetPath": null,
      "action": "EXCLUDE",
      "required": false
    },
    {
      "canonicalFieldRef": "PAYMENT_CREDENTIAL_REF",
      "sourcePath": "orders.payment_credential_ref",
      "targetPath": null,
      "action": "EXCLUDE",
      "required": false
    }
  ],
  "retentionRuleRef": "ORDER_STATUS_APPROVED_RETENTION",
  "holdRuleRef": "CHECK_RECORD_LEVEL_HOLDS",
  "deletionTombstoneSourceRef": "approved-deletion-ledger",
  "stagingPolicyRef": "RESTRICTED_TEMP_COPY",
  "copyInventoryRef": "migration-copy-ledger-demo",
  "sourceScanCoverage": "SCHEMA_PLUS_APPROVED_RUNTIME_SAMPLE",
  "unresolvedPaths": ["orders.dynamic_metadata"],
  "reviewerRoleRef": "data-security-review",
  "reviewDecisionRef": "decision-controlled-004",
  "verificationPlanRef": "verify-order-status-v2",
  "lastReviewedAt": "2026-11-30T08:00:00Z",
  "containsRawValues": false
}
~~~

### 26.1. VERIFIED_WITH_KNOWN_GAPS không phải full-source approval

Nếu còn unresolvedPaths, không có phép full-source migration mặc định. APPROVED_WITH_TRANSFORMATION chỉ có nghĩa exact extraction allowlist được phê duyệt và unknown path bị exclude/quarantine theo chính sách.

### 26.2. Manifest không tự cấp quyền

Caller sửa targetRef/fieldMappings hoặc classificationState trong request không làm thay approved policy. Backend giải actor, version, policy owner, target mapping từ trusted registry và kiểm integrity.

### 26.3. CDC watermark không phải UTC timestamp

WAL position, Kafka offset, vendor cursor có semantics riêng. Ghi source-specific checkpoint, consistency guarantees, schema/policy version và reconciliation strategy.

### 26.4. Metadata cần permission

Source path/field names có thể tiết lộ system architecture hoặc identity. Catalog/manifest phải có bounded access, export review, audit và retention; evidenceRef không là long-lived bearer link.

## 27. YAML policy-as-code cho classification gate

Chính sách minh họa sau cần evaluator/adapters và approvals trước khi có hiệu lực; chỉ lưu file YAML không bảo đảm runtime migration obey policy.

~~~yaml
policy_id: SOURCE_CLASSIFICATION_MIGRATION_EXAMPLE
version: 3
approval_state: illustrative_not_approved
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
lesson: Source classification

governance:
  source_inventory_ref: APPROVED_SOURCE_AND_COPY_CATALOG
  classification_registry_ref: TRUSTED_LABEL_AND_PROVENANCE
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  recipient_registry_ref: APPROVED_TARGETS_AND_PROCESSORS
  retention_registry_ref: APPROVED_RETENTION_HOLD_DISPOSITION
  deletion_registry_ref: CURRENT_TOMBSTONES_AND_CORRECTIONS
  owner_attestation_for_high_risk: required
  independent_security_review_for_downgrade: required

source_discovery:
  include_primary_replica_backup_export_test_ai: true
  scan_nested_dynamic_unstructured_data: when_capable
  unsupported_content: UNKNOWN_AND_OWNER_REVIEW
  unreachable_connector: BLOCK_FULL_SOURCE_CERTIFICATION
  source_field_identity_mode: CANONICAL_WITH_LINEAGE
  never_default_unknown_to_public: true
  store_raw_sensitive_match_in_manifest: prohibited

eligibility:
  required_facts:
    - verified_source_identity_and_owner
    - target_recipient_and_purpose_approved
    - canonical_field_mapping_and_label_provenance
    - necessary_field_and_record_projection
    - retention_hold_tombstone_decisions
    - target_effective_access_and_region_controls
    - staging_copy_inventory_and_cleanup_plan
    - source_and_target_evidence_plan
  unknown_or_conflicted_label: REVIEW_OR_QUARANTINE
  source_restricted_target_public: BLOCK_UNLESS_APPROVED_TRANSFORMATION
  unapproved_new_purpose: BLOCK
  expired_record_without_hold: EVALUATE_DISPOSITION_NOT_COPY
  legal_hold_active: ENFORCE_SCOPED_PRESERVATION
  vendor_only_reports_accepted_deletion: PENDING_NOT_VERIFIED

controls:
  migration_identity: SCOPED_TIMEBOUND_SERVICE_ACCOUNT
  source_extraction: FIELD_AND_ROW_ALLOWLIST
  target_schema: STRICT_CONTRACT
  arbitrary_dynamic_keys: DISALLOW_WITHOUT_REVIEW
  raw_data_in_file_names_logs_metrics: prohibited
  source_to_target_label_mapping: SEMANTIC_WITH_OWNER_APPROVAL
  target_access: ENFORCE_RECORD_FIELD_ACTION_ABAC
  target_export: SEPARATE_AUTHORIZATION
  temporary_staging: RESTRICTED_WITH_APPROVED_LIFECYCLE
  rollback: REAPPLY_CURRENT_POLICY_TOMBSTONES
  source_decommission: AFTER_VERIFIED_AND_APPROVED

verification:
  metadata_label_readback: required
  data_plane_field_and_tenant_tests: required
  positive_business_correctness: required
  held_or_expired_records_check: required
  log_event_gateway_sink_canaries: when_applicable
  copy_ledger_reconciliation: required
  external_receipts: TRACK_LIMITATIONS
  independent_verifier_high_risk: required
  no_universal_erase_claim_without_scope: true

metrics:
  - classification_coverage_by_source
  - unknown_and_conflicted_fields
  - migration_eligibility_by_risk
  - target_label_fidelity
  - current_excess_fields_at_target
  - required_field_completeness
  - unapproved_recipient_flows
  - outstanding_staging_copies
  - deletion_tombstone_replay_failures
  - connector_health_and_snapshot_age

invalidation_triggers:
  - schema_version_changed
  - source_or_target_label_changed
  - new_recipient_or_region
  - purpose_or_access_policy_changed
  - retention_hold_deletion_state_changed
  - restore_or_replay
  - connector_lost_visibility
  - vendor_subprocessor_changed
  - ai_pipeline_or_test_data_copy_added
~~~

### 27.1. Policy source of truth

YAML chứa rules minh họa, nhưng rights/legal schedules cần approved authoritative registry. Không hứa một level Restricted có cùng nghĩa ở mọi nhà cung cấp hoặc jurisdiction.

### 27.2. Semantic mapping thay vì string mapping

Một unrestricted map trực tiếp tên nhãn có thể làm Restricted→Internal vì tên khác nhau; policy engine cần explicit reviewed equivalence, source labels và destination controls.

### 27.3. Raw values không có chỗ trong policy

Không embed production secrets, customer IDs, PII sample payload, keys hoặc signed export URLs trong file YAML đưa lên repository/CI. Dùng synthetic tests và controlled evidence refs.

## 28. PostgreSQL: source registry, field classes và mapping

DDL minh họa PostgreSQL. Production cần tenant-aware FKs/RLS/ABAC, typed state constraints, audit, proper indexes và versioned transactions; các bảng chưa thay một service quản trị.

~~~sql
CREATE TABLE migration_sources (
    source_ref             TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    source_type            TEXT NOT NULL,
    authoritative_role     TEXT NOT NULL,
    environment_ref        TEXT NOT NULL,
    owner_role_ref         TEXT,
    purpose_policy_ref     TEXT,
    current_schema_ref     TEXT NOT NULL,
    classification_state   TEXT NOT NULL,
    migration_eligibility  TEXT NOT NULL,
    label_policy_ref       TEXT NOT NULL,
    retention_policy_ref   TEXT,
    copy_inventory_ref     TEXT,
    source_scan_mode       TEXT NOT NULL,
    last_scan_at           TIMESTAMPTZ,
    last_owner_review_at   TIMESTAMPTZ,
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE migration_field_classifications (
    source_ref             TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    schema_version_ref     TEXT NOT NULL,
    sensitivity_label_ref  TEXT NOT NULL,
    label_state            TEXT NOT NULL,
    label_provenance_ref   TEXT,
    purpose_profile_ref    TEXT,
    owner_review_ref       TEXT,
    conflict_reason_code   TEXT,
    observed_at            TIMESTAMPTZ,
    verified_at            TIMESTAMPTZ,
    PRIMARY KEY (
      source_ref, canonical_field_ref, schema_version_ref
    ),
    FOREIGN KEY (source_ref)
      REFERENCES migration_sources(source_ref)
);

CREATE TABLE migration_target_mappings (
    mapping_ref            TEXT PRIMARY KEY,
    source_ref             TEXT NOT NULL,
    source_schema_ref      TEXT NOT NULL,
    target_ref             TEXT NOT NULL,
    target_schema_ref      TEXT NOT NULL,
    approved_recipient_ref TEXT NOT NULL,
    approved_purpose_ref   TEXT NOT NULL,
    mapping_policy_ref     TEXT NOT NULL,
    approval_decision_ref  TEXT,
    required_verified_at   TIMESTAMPTZ,
    last_verified_at       TIMESTAMPTZ,
    state                  TEXT NOT NULL,
    FOREIGN KEY (source_ref)
      REFERENCES migration_sources(source_ref)
);

CREATE TABLE migration_mapping_fields (
    mapping_ref            TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    source_path_ref        TEXT NOT NULL,
    target_path_ref        TEXT,
    transformation_code    TEXT NOT NULL,
    required_for_purpose   BOOLEAN NOT NULL,
    target_label_ref       TEXT,
    verification_state     TEXT NOT NULL,
    evidence_ref           TEXT,
    PRIMARY KEY (mapping_ref, canonical_field_ref),
    FOREIGN KEY (mapping_ref)
      REFERENCES migration_target_mappings(mapping_ref)
);
~~~

### 28.1. Tenant scope và primary keys

Foreign keys only source_ref/mapping_ref không tự ngăn child tenant B gắn parent tenant A khi app bug. Production cần composite tenant keys/constraints, verified actor context và RLS; không tin tenant supplied in HTTP request.

### 28.2. Classification state từ trusted evaluator

Label_state=VERIFIED phải được dựng từ trusted owner/policy/provenance/actual source evidence, không nhận client tự đánh True. Database giữ outcome và phải có audit trail riêng.

### 28.3. Schema version là phần của field identity

Một field cùng tên sau type/semantic change cần re-review; không overwrite old label history và mất khả năng truy xuất why a prior migration allowed it.

### 28.4. Metadata review cũng có lifecycle

Catalog, scan results và migration manifests có retention/hold/exports/permissions; không tự giữ mọi field names và recipient paths vô thời hạn.

## 29. PostgreSQL: ledger cho copies và verification

Các bản sao tạm, target, log, DLQ, backup và external processor cần trạng thái riêng. Không thể suy “source migrated” nghĩa là mọi copy có same disposition.

~~~sql
CREATE TABLE migration_copy_ledger (
    migration_ref         TEXT NOT NULL,
    copy_ref              TEXT NOT NULL,
    source_ref            TEXT NOT NULL,
    tenant_scope_ref      TEXT NOT NULL,
    copy_type             TEXT NOT NULL,
    copy_version_ref      TEXT,
    recipient_ref         TEXT NOT NULL,
    sensitivity_label_ref TEXT NOT NULL,
    purpose_ref           TEXT NOT NULL,
    retention_rule_ref    TEXT NOT NULL,
    hold_ref              TEXT,
    copy_state            TEXT NOT NULL,
    disposition_state     TEXT NOT NULL,
    actual_evidence_ref   TEXT,
    last_verified_at      TIMESTAMPTZ,
    PRIMARY KEY (migration_ref, copy_ref),
    FOREIGN KEY (source_ref)
      REFERENCES migration_sources(source_ref)
);

CREATE TABLE migration_verification_events (
    event_ref             TEXT PRIMARY KEY,
    migration_ref         TEXT NOT NULL,
    source_ref            TEXT NOT NULL,
    tenant_scope_ref      TEXT NOT NULL,
    target_ref            TEXT,
    verification_type     TEXT NOT NULL,
    decision_code         TEXT NOT NULL,
    verifier_role_ref     TEXT NOT NULL,
    policy_version_ref    TEXT NOT NULL,
    evidence_ref          TEXT,
    occurred_at           TIMESTAMPTZ NOT NULL
);
~~~

### 29.1. Per-copy states cần chính xác

PENDING/FAILED/UNKNOWN chưa thể coi disposed; HELD cần scoped hold approval/restore protection; VERIFIED_DISPOSED cần evidence actual in scope. Provider HTTP 202 Accepted chỉ chứng minh yêu cầu đã nhận.

### 29.2. Empty ledger có thể là blind spot

No rows trong copy ledger không chứng minh no copies. Kiểm expected sources, object versions, vendor limits, file sync/caches và source connector health.

### 29.3. Opaque copyRef không mặc định vô hại

Object path có customer IDs không nên là metrics labels hoặc inbox content; mapping tới provider ở vault/copy inventory có authorization.

## 30. SQL: thấy Unknown/conflicts trước approval

Truy vấn tổng hợp theo current source schema, chỉ minh họa sau khi service đã xác thực tenant/source scope.

~~~sql
SELECT
    s.source_ref,
    s.classification_state,
    s.migration_eligibility,
    COUNT(f.canonical_field_ref) AS known_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.label_state IN ('UNKNOWN','STALE','CONFLICTED')
         OR f.sensitivity_label_ref = 'UNKNOWN'
    ) AS unresolved_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.label_state = 'VERIFIED'
        AND f.sensitivity_label_ref = 'RESTRICTED'
    ) AS restricted_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.label_provenance_ref IS NULL
    ) AS missing_label_provenance
FROM migration_sources s
LEFT JOIN migration_field_classifications f
  ON f.source_ref = s.source_ref
 AND f.schema_version_ref = s.current_schema_ref
WHERE s.source_ref = :authorized_source_ref
  AND s.tenant_scope_ref = :authorized_tenant_scope_ref
GROUP BY
    s.source_ref,
    s.classification_state,
    s.migration_eligibility;
~~~

### 30.1. Không giải conflict bằng alphabet

MAX(label_name) không biết sensitivity taxonomy, purpose, retention hay semantic equivalence. Resolve theo trusted policy và owner review; label conflicts là first-class finding.

### 30.2. Source schema and scan health

Nếu f thiếu rows vì dynamic paths hoặc schemaVersion mismatch, count thấp giả. Báo expected vs observed fields, source last scan/watermark và Unknown, không 0 unresolved=100% trusted.

### 30.3. Không tự approve từ số đếm

Một source có 0 Restricted theo scanner mất quyền vẫn không chứng minh Public. Migration eligibility đòi owner/purpose/recipient/hold/lineage và runtime verification.

## 31. SQL: tìm mapping chưa xác minh ở target

Một target mapping có thể APPROVED trên giấy nhưng có fields chưa verified. Query dưới lấy only authorized migration mappingRef và trả trạng thái từng transformation.

~~~sql
SELECT
    m.mapping_ref,
    m.source_ref,
    m.target_ref,
    m.state,
    COUNT(f.canonical_field_ref) AS mapped_field_facts,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.required_for_purpose = TRUE
        AND f.target_path_ref IS NULL
    ) AS missing_required_target_paths,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.transformation_code = 'COPY_RAW'
        AND f.target_label_ref IS NULL
    ) AS raw_field_without_target_label,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.verification_state <> 'VERIFIED'
    ) AS unverified_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.transformation_code = 'EXCLUDE'
    ) AS excluded_source_fields
FROM migration_target_mappings m
JOIN migration_mapping_fields f
  ON f.mapping_ref = m.mapping_ref
WHERE m.mapping_ref = :authorized_mapping_ref
GROUP BY m.mapping_ref, m.source_ref, m.target_ref, m.state;
~~~

### 31.1. Excluded fields không có nghĩa source/copies deleted

Field EXCLUDE chỉ bỏ khỏi target mapping. Legacy source, snapshot staging, backup và downstream exports vẫn có thể tồn tại; giữ copy ledger và retention/deletion obligations riêng.

### 31.2. Required target path null là lỗi

Nếu field cần cho nghiệp vụ mà mapping không có target path, không nâng số “minimized fields” như thành tích. Review functional correctness và data integrity.

### 31.3. Không lấy SQL field label string làm authoritative

Target_label_ref có giá trị không đảm bảo label được apply đúng ở provider/data plane; phải đọc lại actual target label/ACL, compile/run contracts và kiểm access.

### 31.4. Query dùng left/right join tùy population

Inner join ở đây chỉ hiển thị mapping có field facts. Một mapping với 0 facts phải được kiểm separately là inventory/schema coverage gap, không approved theo blank result.

## 32. SQL: ví dụ extract theo field/purpose và tenant scope

Ví dụ nguồn PostgreSQL có read model orders. Đây là **query shape minh họa**, không có dữ liệu thật hoặc executor quyền production trong bài học.

### 32.1. Anti-pattern: dump quá rộng

~~~sql
-- Không phù hợp cho một status read model:
SELECT *
FROM legacy_orders;
~~~

Nó có thể đọc recipientPhone, paymentCredentialRef, supportNote và các tenant không thuộc approved migration, sinh raw staging copies.

### 32.2. Projection và row filter

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM legacy_orders AS o
WHERE o.tenant_scope_ref = :verified_tenant_scope_ref
  AND o.lifecycle_state = 'ACTIVE'
  AND o.migration_eligible = TRUE
  AND o.order_ref >= :approved_lower_bound
  AND o.order_ref < :approved_upper_bound;
~~~

### 32.3. LIMIT hay range không thay authorization

Một approved row range từ caller input vẫn phải được kiểm authenticated tenant/scope. Partitioning nên dựa stable opaque recordRef/watermark, có safeguards không chuyển sang tenant khác và no raw identifiers in logs.

### 32.4. Lifecycle predicate không thể chỉ là một boolean

migration_eligible=TRUE là materialized decision ví dụ. Trong production phải xác định từ current data owner/purpose/retention/hold/deletion/correction, và revalidate gần cutover. Không dùng một boolean stale để bỏ qua hold.

### 32.5. Retention/hold logic có thể không map trực tiếp vào WHERE

Nếu records legal-held cần preserved in authorized archive nhưng không được serve cho customer, cần tách active-serving target và held archive target. Không xóa hoặc bỏ hold chỉ vì status read model không muốn row.

### 32.6. Hash/checksum để reconcile

Có thể dùng checksum trên normalized/synthetic or scoped fields và per-tenant counts để kiểm integrity, nhưng hashing personal identifiers có thể vẫn linkable; không đưa raw/hashed identifiers vào low-privilege log/metric series.

## 33. Java: policy evaluator kiểm source trước extraction

Ví dụ Java 17+ dưới là **logic minh họa**; booleans bắt buộc được dựng từ trusted inventory, owner approvals, current policy registry và verification services. Không cho client tự khai “verified=true”.

~~~java
import java.util.Objects;

enum MigrationDecisionType {
    ALLOW_SCOPED_EXTRACTION,
    HOLD_FOR_REVIEW,
    BLOCK
}

record SourceClassificationFacts(
    String sourceRef,
    String schemaVersionRef,
    boolean sourceOwnerVerified,
    boolean extractedFieldScopeClassified,
    boolean labelProvenanceCurrent,
    boolean classificationConflictsResolved,
    boolean purposeAndRecipientApproved,
    boolean fieldsAndRowsMinimized,
    boolean retentionAndHoldChecked,
    boolean deletionAndCorrectionGateReady,
    boolean sourceConnectorCoverageSufficient,
    boolean accessGrantScopedAndValid
) {}

record TargetControlFacts(
    String targetRef,
    boolean targetIdentityApproved,
    boolean targetLabelMappingVerified,
    boolean targetFieldAndTenantPolicyConfigured,
    boolean targetRegionAndRecipientApproved,
    boolean stagingLifecycleApproved,
    boolean copyLedgerInitialized
) {}

record MigrationGateDecision(
    MigrationDecisionType type,
    String reasonCode
) {
    boolean canExtract() {
        return type == MigrationDecisionType.ALLOW_SCOPED_EXTRACTION;
    }
}

public final class SourceClassificationGate {
    public MigrationGateDecision evaluateBeforeExtraction(
        SourceClassificationFacts source,
        TargetControlFacts target
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(target, "target");

        if (!source.sourceOwnerVerified()) {
            return review("OWNER_UNKNOWN");
        }
        if (!source.sourceConnectorCoverageSufficient()) {
            return review("SOURCE_OBSERVABILITY_PARTIAL");
        }
        if (!source.extractedFieldScopeClassified()) {
            return review("EXTRACTED_FIELDS_UNKNOWN");
        }
        if (!source.labelProvenanceCurrent()
            || !source.classificationConflictsResolved()) {
            return review("LABEL_CONFLICT_OR_STALE_PROVENANCE");
        }
        if (!source.purposeAndRecipientApproved()) {
            return block("PURPOSE_OR_RECIPIENT_NOT_APPROVED");
        }
        if (!source.fieldsAndRowsMinimized()) {
            return block("EXCESSIVE_EXTRACT_SCOPE");
        }
        if (!source.retentionAndHoldChecked()
            || !source.deletionAndCorrectionGateReady()) {
            return block("LIFECYCLE_GATE_NOT_VERIFIED");
        }
        if (!source.accessGrantScopedAndValid()) {
            return block("EXTRACTION_ACCESS_NOT_APPROVED");
        }
        if (!target.targetIdentityApproved()
            || !target.targetRegionAndRecipientApproved()) {
            return block("TARGET_NOT_AUTHORIZED");
        }
        if (!target.targetLabelMappingVerified()
            || !target.targetFieldAndTenantPolicyConfigured()) {
            return block("TARGET_CONTROL_NOT_READY");
        }
        if (!target.stagingLifecycleApproved()
            || !target.copyLedgerInitialized()) {
            return block("STAGING_OR_COPY_CONTROLS_MISSING");
        }
        return new MigrationGateDecision(
            MigrationDecisionType.ALLOW_SCOPED_EXTRACTION,
            "APPROVED_FOR_SPECIFIC_TARGET_AND_SCOPE"
        );
    }

    private static MigrationGateDecision review(String reason) {
        return new MigrationGateDecision(
            MigrationDecisionType.HOLD_FOR_REVIEW, reason
        );
    }

    private static MigrationGateDecision block(String reason) {
        return new MigrationGateDecision(
            MigrationDecisionType.BLOCK, reason
        );
    }
}
~~~

### 33.1. Scope của source facts quan trọng hơn booleans

extractedFieldScopeClassified có thể true nếu dynamic fields được **loại khỏi extraction chắc chắn** và remaining extracted fields đã verified. Không có nghĩa unknown fields toàn nguồn tự Public hoặc được phép copy.

### 33.2. Đây không phải policy engine production

Mẫu không có verified identity, DB transactions, key/row authorization, source-specific legal rules, snapshot consistency, generated SQL policy binding hoặc provider readback. Không đưa nguyên boolean từ untrusted HTTP request vào evaluator.

### 33.3. Gate mở trước extraction không là final approval

Sau copy cần target actual readback, sample/data fidelity, ACL, retention/hold, tombstone, copy ledger và independent verifier theo risk. Trạng thái “canExtract” chỉ cho phép bước extraction có phạm vi.

### 33.4. Unknown có thể cần incident review

Một source scan bị chặn vì connector 403 có thể chứa active public Restricted exposure; HOLD_FOR_REVIEW không được dùng để trì hoãn incident containment theo severity.

### 33.5. SoD và approval

Người viết ETL không nên tự xác nhận sourceOwnerVerified/recipientApproved cho High risk nếu policy yêu cầu approver độc lập. Decision metadata có actorRef, policyVersion/evidenceRef, expiry khi applicable.

## 34. Spring Boot: service thực thi kiểm soát và audit

Một service skeleton minh họa có thể load facts từ adapters trusted và quyết định trước khi tạo extraction job. **Không có SQL, IAM hay provisioning thực được chạy bởi code ví dụ.**

~~~java
import org.springframework.stereotype.Service;

interface ApprovedMigrationFactProvider {
    SourceClassificationFacts loadSourceFacts(String migrationRef);
    TargetControlFacts loadTargetFacts(String migrationRef);
}

interface AuthorizedMigrationCaller {
    void requirePreparePermission(String migrationRef);
    String currentActorRef();
}

interface ControlledMigrationPlanner {
    String createScopedPlan(String migrationRef);
}

interface MigrationAuditWriter {
    void appendGateDecision(
        String migrationRef,
        String actorRef,
        String reasonCode
    );
}

record MigrationPrepareResult(
    boolean approved,
    String reasonCode,
    String preparedPlanRef
) {}

@Service
public final class SourceMigrationPreparationService {
    private final ApprovedMigrationFactProvider facts;
    private final AuthorizedMigrationCaller caller;
    private final ControlledMigrationPlanner planner;
    private final MigrationAuditWriter audit;
    private final SourceClassificationGate gate;

    public SourceMigrationPreparationService(
        ApprovedMigrationFactProvider facts,
        AuthorizedMigrationCaller caller,
        ControlledMigrationPlanner planner,
        MigrationAuditWriter audit,
        SourceClassificationGate gate
    ) {
        this.facts = facts;
        this.caller = caller;
        this.planner = planner;
        this.audit = audit;
        this.gate = gate;
    }

    public MigrationPrepareResult prepare(String migrationRef) {
        caller.requirePreparePermission(migrationRef);
        SourceClassificationFacts source =
            facts.loadSourceFacts(migrationRef);
        TargetControlFacts target =
            facts.loadTargetFacts(migrationRef);

        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(source, target);

        audit.appendGateDecision(
            migrationRef,
            caller.currentActorRef(),
            decision.reasonCode()
        );

        if (!decision.canExtract()) {
            return new MigrationPrepareResult(
                false, decision.reasonCode(), null
            );
        }

        String planRef =
            planner.createScopedPlan(migrationRef);
        return new MigrationPrepareResult(
            true, decision.reasonCode(), planRef
        );
    }
}
~~~

### 34.1. Correctness under concurrency

Policy/hold/owner/access có thể đổi giữa read facts và planner.createScopedPlan. Production cần policy version pinning, locks/optimistic version and revalidation near extract/cutover, plus abort/retry semantics.

### 34.2. Audit và transaction boundaries

Một audit append fail không được bị nuốt; source facts/decision/plan creation có transaction/outbox và idempotent ref để tránh plan không có audit hoặc double planned extraction.

### 34.3. Query builder không tự trust planRef

Extraction runner đọc approved plan server-side, verify plan signature/version/expiry, actor and target; không cho caller thay SQL hoặc target bucket bằng raw request parameters.

### 34.4. Credentials và logs

Migration caller/currentActorRef không phải raw access token. Tránh log request body, SQL binds, export filenames có customer identities; use controlled reason codes và opaque IDs.

### 34.5. Test source/target cross-tenant

Nếu user thuộc tenant A yêu cầu prepare migrationRef tenant B, requirePreparePermission phải deny trước khi load raw facts; không dùng request tenantRef làm authority.

## 35. Pseudocode cho incremental migration có guardrails

Đây là workflow thuật toán để dạy thứ tự đúng, không phải runnable script. Đặc biệt, việc migrate records đang được chỉnh sửa và đồng bộ holds/deletions cần consistent checkpoints.

~~~text
prepare(sourceRef, targetRef, purposeRef):
    assert authenticated migration actor and approved scope
    load trusted classification, owner and retention policy
    resolve field/row allowlist by purpose and actor/action
    require target recipient/region authorization
    require target ACL, labels, lifecycle and copy ledger
    capture approved source snapshot/watermark
    create idempotent migration plan and safe audit reference

for each eligible partition:
    revalidate relevant policy version and source watermark
    read only allowed fields and rows
    apply record-level hold, deletion and correction checks
    if unknown/conflict detected:
        quarantine scoped reference, not raw payload in logs
        record review finding, do not publish affected rows
        continue or abort according to approved failure policy
    normalize approved values with versioned mapping
    write to protected staging with per-copy ledger entry
    verify staging label/ACL/retention
    write to target using idempotent record/version semantics
    verify field-level target representation and tenant rights
    record counts, versions, bounded error code and evidenceRef
    advance checkpoint only after verified durable state

before cutover:
    reconcile remaining CDC events and tombstones
    require validation of required fields, labels, ACLs
    compare source and target per scoped snapshot
    check outstanding unknown/held/pending copies
    require approved cutover decision with rollback plan

after cutover:
    monitor schema/label/permission and recipient drift
    remove or restrict temporary copies per approved schedule
    verify actual disposition and archive/restore gates
    decommission source only with recovery/records approval
~~~

### 35.1. At-least-once extraction

Nếu retry sau partial failure, idempotent keys/version and checkpoint are necessary. Không coi lần write ACK là data policy verified; target commit + validation outcome cần durable.

### 35.2. Quarantine không được trở thành kho raw data không hạn

Có thể cần preserve a bad record để điều tra, nhưng có trusted access, purpose, retention/hold, encrypted storage theo risk và cleanup; không đẩy full raw event sang public error queue.

### 35.3. Delete/correction race

Delete request có thể tới sau snapshot nhưng trước target publish. Apply current tombstones before serving, replay corrections after watermark, và kiểm transaction ordering. Đừng copy rồi cho clients thấy record đã bị xóa.

### 35.4. Pause/resume và scope version

Khi source label/purpose change, resume job phải revalidate policy/target mapping, không chỉ tiếp tục checkpoint cũ; audit decision fields, version và work scope.

## 36. Evidence contract trước và sau migration

Evidence không chỉ là ảnh chụp “100% imported”. Phải chứng minh nguồn/thời điểm và các conditions trong scope.

| Phase | Evidence | Verification outcome |
|---|---|---|
| Discovery | Source inventory, connector health | Known/unknown sources |
| Classification | Owner decision, label provenance, fieldRef | Verified/proposed/conflicted |
| Purpose | Necessary fields and authorized recipients | Approved/review/blocked |
| Mapping | Source→target transformations, schemaVersions | Target contract ready |
| Staging | IAM/label/retention/copy ledger readback | Protected/restricted/unknown |
| Extraction | Scoped query/plan and snapshotRef | Bound to approved records |
| CDC | Watermark, replays, delete events | Consistent/lagged/unknown |
| Target | Actual label, ACL, field subset, functional tests | Verified within scope |
| Hold/retention | Effective metadata/policy and restore gates | Held/approved/pending |
| Partner | Recipient approval and copy status | Verified/pending/unknown |
| Cleanup | Per-copy disposition evidence | Disposed/restricted/held/failed |
| Monitoring | Last success/coverage/drift alerts | Healthy/partial/unreachable |

### 36.1. Evidence authority

Owner attestation và verification phải tới từ trusted identity/workflow, không cho ETL code tự ghi “COMPLETE” ngay sau successful upload. Independent reviewer có thể được yêu cầu cho High/Restricted.

### 36.2. Evidence freshness

Evidence thuộc source schema v4 không đủ cho migration v5 có dynamic fields mới. PolicyVersion, deploymentVersion, sourceWatermark và observedAt phải liên kết expected scope.

### 36.3. No raw payload in audit logs

Recorded evidence nên là counts, bounded codes, opaque refs, hashes có controlled treatment, schema diffs không nhạy cảm. Những content samples thực sự cần phải ở vault theo quyền, không nhét Jira/Slack.

### 36.4. Limitations khi third-party không có readback

Partner có thể chỉ gửi statement hoặc API Accepted; mark RECIPIENT_REPORTED/PENDING và explicit limitation, không khẳng định actual universal erasure.

## 37. Metric contract đo chất lượng source classification

Một chương trình migration cần đo **độ bao phủ và tính đúng**, không chỉ MB/s hoặc records copied.

| Metric | Population/định nghĩa | Không tự chứng minh |
|---|---|---|
| Inventoried source coverage | Known registered / expected in-scope sources | Every source fully scanned |
| Source classification coverage | Verified scoped source/field identities / eligible identities | Target enforcement correct |
| Unknown/partial fields | Unresolved fieldRefs theo source/version | Risk level necessarily low |
| Conflicted/stale labels | Field labels conflicting/stale | Conflict resolved |
| Owner coverage | Sources with accepted owner / eligible | Owner authorized for every field |
| Migration eligibility | Approved/review/blocked by target/purpose | Runtime job adheres |
| Field minimization count | Baseline fields verified omitted in target | Source/copies deleted |
| Required field completeness | Required current fields / required approved | Business correctness all cases |
| Label fidelity | Verified target mappings matching approved semantics / eligible mappings | Target ACL grants correct |
| Sensitive excess fields | Target fields outside recipient purpose allowlist | Historical copies not exposed |
| Tenant access negative tests | Correct denials in tested paths / applicable tests | Every path covered |
| CDC sync lag | Source→target watermark delay under defined semantics | No stale classification |
| Tombstone apply failures | Delete/correction events not reflected by target | Entire restore safety |
| Copy cleanup completion | Known required copies with valid disposition / eligible | No unknown copies |
| Missing hold mapping | Held records without target constraint | All holds identified |
| Source scan health | Expected connector capabilities healthy | Content detector perfect |
| Staging age | Temporary copies overdue under own policy | Immutable archive deleted |
| Approved recipient coverage | Flows with approved processor/purpose / eligible | Vendor has deleted past exports |
| Post-cutover regression | Fields/ACL/retention drift since verify | No future incidents |

### 37.1. Đừng loại Unknown khỏi denominator

Nếu planned sources=10 nhưng scanner chỉ thấy 8, reporting 8/8=100% classification coverage là sai population. Có thể báo 8 sources verified, 2 unknown, 80% coverage trên planned scope; classification field coverage trên observed scope riêng.

### 37.2. Label fidelity ratio

Với tập \(M\) target mappings cần kiểm và tập \(V\subseteq M\) actual target label/semantics đã verified:

\[
F_{\mathrm{label}}=\frac{|V|}{|M|},\quad |M|>0.
\]

Nếu \(|M|=0\) thì N/A. Label fidelity không chỉ tên chuỗi giống nhau: tương đương semantics, effective enforcement và applicable purpose constraints phải được xác minh.

### 37.3. Field minimization có unit riêng

Nếu source có 15 fields, target chỉ 4 và approved 11 exclusions, số này là 11 **ở đúng target boundary/schema version** khi actual absence verified. Nó không chứng minh những source fields đã xóa vật lý hoặc warehouse/backup có count tương ứng.

### 37.4. Risk-weighted reporting

Một dư Restricted field có thể quan trọng hơn 100 Public fields bị bỏ. Báo số unknown/high-risk/active leaks và reviewed source limits, không biến weighted score thành xác suất tổn thất.

## 38. Prometheus/PromQL: theo dõi coverage và drift

Exporter nên xuất gauges **tổng hợp theo bounded dimensions** như environment, source_type, classification_state, risk_tier, verification_state. Không đưa customer IDs, field paths chứa PII, migrationRef, ticketRef hoặc raw URLs làm labels.

~~~text
migration_expected_sources{environment="production",source_type="database"} 10
migration_verified_sources{environment="production",source_type="database"} 8
migration_unobservable_sources{environment="production",source_type="database"} 2
migration_eligible_target_fields{environment="production",boundary_type="status_read_model"} 4
migration_verified_target_field_mappings{environment="production",boundary_type="status_read_model"} 4
migration_target_excess_sensitive_fields{environment="production",risk_tier="restricted"} 0
migration_copy_pending{environment="production",copy_type="staging"} 2
migration_copy_unknown{environment="production",copy_type="external_vendor"} 1
migration_source_snapshot_timestamp_seconds{environment="production",source_type="database"} 1796040000
~~~

### 38.1. Source coverage ratio

~~~promql
sum by (environment, source_type) (
  migration_verified_sources
)
/
sum by (environment, source_type) (
  migration_expected_sources
)
~~~

Chỉ so ratio từ cùng snapshot/population, nếu denominator 0 hiển thị N/A. Ghi source inventory/connector version và planned known limits.

### 38.2. Verified field mapping ratio

~~~promql
sum by (environment, boundary_type) (
  migration_verified_target_field_mappings
)
/
sum by (environment, boundary_type) (
  migration_eligible_target_fields
)
~~~

Một mapping eligible theo registry nhưng chưa được kiểm runtime phải nằm denominator và không nằm numerator.

### 38.3. Stale source snapshot

~~~promql
time()
-
migration_source_snapshot_timestamp_seconds{
  environment="production",
  source_type="database"
}
~~~

Threshold phụ thuộc approved freshness objective và source change frequency; không có một mốc pháp lý mặc định cho mọi migration.

### 38.4. Gauge không dùng rate như counter

Số verified sources/field mappings có thể giảm khi scope thay, connector fail hoặc classification invalidated. Nếu đo “migrations completed per hour”, cần counter event idempotent riêng, không dùng rate(gauge) làm throughput.

### 38.5. Zero không là an toàn khi exporter chết

Nếu source data stream mất, zero high-risk fields có thể là false green. Dashboard cần sourceHealth, last scrape, expected population và an explicit UNKNOWN section.

## 39. Alerts và escalation trong migration

| Alert | Trigger theo approved policy | Phản ứng |
|---|---|---|
| RESTRICTED_TO_PUBLIC_TARGET | Raw Restricted field tới low-control destination | Block, security escalation |
| UNAPPROVED_TARGET_RECIPIENT | Target region/vendor chưa approved | Stop egress, owner review |
| SOURCE_LABEL_CONFLICT | Source/target metadata disagreement | Quarantine exact scope |
| UNKNOWN_EXTRACTED_FIELD | Dynamic field outside allowlist | Fail contract, classify |
| MISSING_OWNER | Source không accountable owner | Governance escalation |
| CONNECTOR_UNREACHABLE | 403, 429, partial scan | Coverage unknown, repair |
| POLICY_VERSION_CHANGED | Approved purpose/retention modified | Revalidate migration plan |
| CDC_DELETE_LAG | Tombstones lag relative to serving | Block publish/reconcile |
| SOURCE_TO_TARGET_ACL_DRIFT | Effective policy mismatch | Restrict target, incident if active |
| RAW_LOG_CAPTURE | Sensitive canary in migration logs | Stop capture and review copies |
| STAGING_COPY_OVERDUE | Temporary copy beyond approved lifecycle | Investigate holds, disposition |
| PROVIDER_COPY_UNKNOWN | External export acknowledgment only | Sponsor follow-up |
| RESTORE_RESURRECTION | Deleted record re-served after restore | Block serving, incident response |
| MISSING_LABEL_EVIDENCE | “VERIFIED” without provenance | Re-review, prevent cutover |
| REQUIRED_FIELD_MISSING | Business correctness failure | Halt cutover/recovery |
| DUPLICATE_CDC_APPLY | Version inconsistent, replays | Replay safely and verify |
| UNEXPECTED_SCHEMA_CHANGE | New field while job running | Rebase/deny unknown paths |

### 39.1. Incident không chờ batch hoàn tất

Một staging bucket chứa Restricted data và bị public phải vào incident containment theo policy, không đợi ETL report hoặc weekly governance meeting.

### 39.2. Alert metadata-only

Use sourceRef/boundaryType/category/severity/ownerRole and controlled evidenceRef, không đưa raw phone, secret, full URL chứa subject ID hoặc full failed record payload vào chat/email.

### 39.3. Không giải quyết alert bằng tắt scanner

Một detector nhiều false positives cần QA/calibration, nhưng suppress phải có scope, reason và expiry. Không tắt mọi DLP để report migration green.

### 39.4. Source health là first-class

Một source connector ngừng scan trong lúc migration vẫn chạy nguy hiểm hơn một dashboard có 0 new findings. Alert on silence, partial pagination, unmatched schema versions và field lineage gaps.

## 40. JUnit: gate logic chỉ cho phép scope đã xác minh

Các tests minh họa JUnit Jupiter dùng Java records và gate ở mục 33. Mọi IDs đều synthetic. Không thực thi SQL, calls production hoặc cleanup destructive.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class SourceClassificationGateTest {
    private final SourceClassificationGate gate =
        new SourceClassificationGate();

    private SourceClassificationFacts source(
        boolean coverage,
        boolean extractedClassified,
        boolean purposeApproved
    ) {
        return new SourceClassificationFacts(
            "source-synthetic",
            "schema-synthetic-v3",
            true,                  // owner
            extractedClassified,   // scope fields classified
            true,                  // provenance
            true,                  // conflicts resolved
            purposeApproved,       // purpose/recipient
            true,                  // minimized
            true,                  // retention/hold
            true,                  // tombstones/corrections
            coverage,              // connector coverage
            true                   // scoped grant
        );
    }

    private TargetControlFacts target() {
        return new TargetControlFacts(
            "target-synthetic",
            true, // approved
            true, // target labels
            true, // field/tenant enforcement configured
            true, // recipient/region
            true, // staging lifecycle
            true  // copy ledger
        );
    }

    @Test
    void unknownExtractedFieldsNeedReview() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, false, true),
                target()
            );
        assertEquals(
            MigrationDecisionType.HOLD_FOR_REVIEW,
            decision.type()
        );
        assertEquals(
            "EXTRACTED_FIELDS_UNKNOWN",
            decision.reasonCode()
        );
    }

    @Test
    void connectorOutageDoesNotMakeSourcePublic() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(false, true, true),
                target()
            );
        assertFalse(decision.canExtract());
        assertEquals(
            "SOURCE_OBSERVABILITY_PARTIAL",
            decision.reasonCode()
        );
    }

    @Test
    void unapprovedPurposeIsBlocked() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, true, false),
                target()
            );
        assertEquals(
            MigrationDecisionType.BLOCK,
            decision.type()
        );
    }

    @Test
    void onlyVerifiedScopeMayStartExtraction() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, true, true),
                target()
            );
        assertTrue(decision.canExtract());
        assertEquals(
            "APPROVED_FOR_SPECIFIC_TARGET_AND_SCOPE",
            decision.reasonCode()
        );
    }

    @Test
    void missingTargetControlsBlockExtraction() {
        TargetControlFacts unsafeTarget =
            new TargetControlFacts(
                "target-synthetic", true, false,
                true, true, true, true
            );
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, true, true),
                unsafeTarget
            );
        assertFalse(decision.canExtract());
        assertEquals(
            "TARGET_CONTROL_NOT_READY",
            decision.reasonCode()
        );
    }
}
~~~

### 40.1. Unit tests không chứng minh dữ liệu thật

Chỉ có 10 booleans được set bằng tay; test kiểm decision tree. Production cần trusted adapters, scenario tests với actual runtime schema/control readback, version pinning, label ownership, ACL, retention và independent review.

### 40.2. Spring wiring

SourceClassificationGate là class Java thuần. Nếu inject vào Spring service ở mục 34, ứng dụng cần khai báo bean @Bean hoặc @Component thích hợp; các snippets không phải một ứng dụng Spring Boot self-running.

### 40.3. Negative tests quan trọng hơn “all true”

Một source public but target Confidential có thể được approved nếu proper purpose/control, nhưng Restricted data trên Public target phải fail. Mở rộng test target labeling, dynamic paths, unapproved recipient, stale owner, hold race và failed audit writer.

### 40.4. Không copy production data vào unit tests

Tests dùng synthetic recordRefs và fake data; không đưa raw customer records vào CI artifacts để chứng minh classification.

## 41. Kiểm thử tích hợp: data, security và lifecycle

### 41.1. Contract/schema tests

- Source schema diff phát hiện new field và invalidates classification.
- Field renamed được map canonical, không tính removed giả.
- Strict target contract reject unknown JSON keys/dynamic fields.
- Required fields retained và transformed type/value fidelity.
- Source/target label semantic equivalence có approved metadata.
- Untrusted/Unknown content bị quarantine/owner review.
- Event key/header/DLQ payload có rules riêng.

### 41.2. Authorization tests

- Cross-tenant source extraction bị deny.
- Role VIEW_MASKED không được EXPORT_RAW.
- Import principal chỉ ghi target dataset, không arbitrary bucket.
- Signed link revoke/expiry và object versions có scope.
- Provider/OAuth scope mới trigger recipient approval.
- Target effective permissions đúng dù source IAM khác.
- Break-glass use có audit/expiry and owner review.

### 41.3. Lifecycle tests

- Expired record không được silently resurrect ở target.
- Held record không bị purge trái hold.
- Retention anchor source được giữ khi target importedAt mới.
- Kafka CDC delete tombstones áp trước serving.
- Backup isolated restore re-applies deletion/correction.
- Temporary staging/object versions có approved cleanup.
- Vendor Accepted status không marked verified disposal.
- CI/test fixtures synthetic; no raw logs/screenshots.

### 41.4. Resilience and failures

- Connector 403/timeout/partial scan → Unknown not Public.
- Multi-node migration retry idempotent, no duplicate field/copies.
- Wrong label mapping aborts affected publish.
- Staging write success, target write fail → recover without raw leak.
- Audit outbox fail prevents false confirmed state.
- Policy changes midway trigger revalidation.
- Dual-write drift detected before cutover.
- Rollback does not restore old public rights.
- Insufficient evidence blocks verified cutover.

## 42. Ma trận kiểm thử Source classification migration

| Test case | Kết quả kỳ vọng |
|---|---|
| Source schema được đăng ký nhưng owner trống | OWNER_UNKNOWN, review |
| Source chứa mixed Public/Restricted fields | Field-level review và target projection |
| Source trong private subnet | Không tự Internal/Public |
| Unknown source file format | UNKNOWN_UNSCANNABLE, conservative controls |
| Scanner 403 | No verified classification |
| Scanner pagination incomplete | PARTIAL, not complete |
| Dynamic JSON key không đăng ký | Fail/allowlist/quarantine |
| Field source bị đổi tên | Canonical lineage preserved |
| Label từ ML mới proposed | Không tự verified nếu owner required |
| Regex no-match trên encrypted PDF | Không auto Public |
| Source Verified nhưng scan trước schema change | STALE, trigger re-review |
| Label Restricted→Internal không approver | Block/approval gap |
| Target taxonomy khác source | Semantic mapping required |
| Raw Restricted field đi public target | Reject/incident assessment |
| Source Internal, target vendor purpose unapproved | Reject even low sensitivity |
| Unapproved new SaaS subprocessor | Recipient review |
| Target copy có label nhưng no ACL | Effective authorization test fails |
| Source role READ_MASKED, extraction wants EXPORT_RAW | Denied |
| Application user tenant A extracts tenant B | Denied |
| Signed URL reused after expiry | Access control fail |
| Client-supplied classification=PUBLIC | Ignored/rejected |
| SQL SELECT * trong minimal status migration | Excessive extraction gate |
| Client status DTO excludes phone, SQL still reads phone | Separate DB-read finding |
| Masked phone transferred via target as raw | Transformation policy fail |
| Phone renamed mobileNumber | No semantic removal counted |
| CONCAT(name, phone) | Still contains sensitive concepts |
| Hash email then call anonymous | Reidentification review |
| Tokenized contact with open lookup table | Access/linkability finding |
| Empty/null field counted as removed | Metric semantics fail |
| Required deliveryStatus accidentally omitted | Functional completeness fail |
| Money converted decimal→double | Integrity validation fail |
| Timestamp converted wrong timezone | Retention/business test fail |
| Staging bucket public | Containment/incident path |
| Staging TTL configured, old versions remain | Copy disposition unresolved |
| Staging job logs raw rejected record | Logging/remediation finding |
| Kafka message key holds phone | Sensitive envelope classification |
| CDC before image contains raw credential | Producer/recipient review |
| CDC delete event arrives after snapshot | Tombstone gate prevents resurrection |
| Dual-write one side fails | Drift detected; safe recovery |
| CDC event replay twice | Idempotent outcome |
| Out-of-order updates overwrite correction | Version/authority guard fails |
| Old classification event overwrites new label | Policy precedence prevents |
| Source held record moved then target TTL purges | Hold enforcement fail |
| Expired records imported with new TTL | Retention anchor failure |
| Backup restore reintroduces deleted record | Restore gate block |
| Backup destroyed while active hold | Availability/compliance failure |
| Partner HTTP 202 Accepted | Pending, not verified disposed |
| Vendor reply missing | Unknown, internal sponsor action |
| External export file on laptop | Copy ledger/incident assessment |
| AI RAG index source ACL lost | Target retrieval access test fail |
| Training dataset purpose change | Owner/recipient review |
| CI staging fixture uses production PII | Test-data protection fail |
| Object tags preserved but policy not enforced | Readback/access test fail |
| Target fields same number but changed semantics | Lineage/quality failure |
| Source count equals target but rows mismatched | Identity/integrity mismatch |
| Classifier has zero alerts due connector outage | Source health alert, not safe |
| Rollback serves old raw endpoint | Cutover/rollback policy fail |
| Source decommission with unapproved backup copies | Lifecycle blocked/review |
| Metrics labels contain customerRef | Metadata/privacy violation |
| Manifest ref reveals raw customer email | Minimize identifiers |
| Approval evidence signed bearer URL long-lived | Evidence access violation |
| Verifier equals executor for high risk when SoD required | Gate rejects |
| All migration data copies unknown | No universal deletion claim |
| Target policy changes after verification | Reverify/invalidate proof |
| New third-party consumer added | Purpose/recipient review |
| No source row but hidden archival object | Source inventory gap |
| Data record under hold not eligible for serving | Hold-specific target scope |
| Negative auth test passes but legitimate query fails | Positive functionality regression |
| Sensitive field excluded only at UI | Backend output not minimized |
| Incident in migration window | Containment separate from batch |
| One Restricted excess after 95% reduction | Risk priority independent of ratio |
| Entire source field-map no rows due schema mismatch | Unknown/gap, not 100% valid |
| Two migration runners race on same checkpoint | Idempotent locking and audit |
| Error queue rejected payload includes secrets | Safe reason/opaqueRef only |
| Temporary copy cleanup job reports 202 | Verify actual provider status/versions |

### 42.1. Tests thực hiện theo approved environments

Dùng fake phone, fake credentials, synthetic tenants và isolated stores. Không gửi real customer data/production token ra CI hoặc partner sandbox chỉ để tạo failure sample.

### 42.2. Negative và positive tests bổ sung nhau

Không chỉ chứng minh user sai bị 403; còn phải chứng minh legitimate courier/payment/order-status use cases hoạt động đúng. Nếu migration “deny all” làm business unavailable thì chưa đạt acceptable design.

### 42.3. Case coverage phải có version

Một test cho v2 không chứng minh v1 còn active hoặc error response mới được bảo vệ. Ghi source/target schema version, actor/action/tenant profile, environment và current policyRef.

## 43. Case study: từ Order DB cũ sang status read model mới

### 43.1. Dữ liệu nguồn giả lập

Source PostgreSQL legacy_orders chứa **14 canonical field identities**:

| Field | Dùng trong customer status read model? | Classification ví dụ | Action |
|---|---|---|---|
| order_ref | Có | Internal/Linkable | COPY |
| delivery_status | Có | Internal | COPY |
| estimated_delivery_at | Có | Internal | COPY |
| last_updated_at | Có | Internal | COPY |
| recipient_name | Không | Confidential | EXCLUDE |
| recipient_phone | Không | Confidential | EXCLUDE |
| shipping_address | Không | Confidential | EXCLUDE |
| customer_email | Không | Confidential | EXCLUDE |
| payment_credential_ref | Không | Restricted | EXCLUDE |
| support_note | Không | Unknown/unstructured | EXCLUDE |
| internal_risk_score | Không | Derived/Restricted | EXCLUDE |
| notification_preferences | Không | Confidential | EXCLUDE |
| raw_partner_metadata | Không | Unknown/dynamic | EXCLUDE |
| internal_agent_notes | Không | Confidential/free text | EXCLUDE |

Data owner phê duyệt **purpose=VIEW_DELIVERY_STATUS** và target consumer có permission đọc chỉ status records thuộc tenant/customer hợp lệ. Source còn phục vụ courier/payment workflows, nên không xóa các fields globally.

### 43.2. Source classification review

Ban đầu catalog gắn toàn DB Internal, nhưng content/schema review thấy Restricted payment_credential_ref và dynamic raw_partner_metadata chưa thể phân loại. Quyết định:

1. Preserve Restricted floor cho extraction có thể chứa raw payment field.
2. Exclude toàn bộ 10 fields không cần từ DB query đã approved, **bao gồm Unknown dynamic field**.
3. Chỉ chuyển 4 source fields thuộc allowlist, kiểm field identity/tenant/purpose.
4. Để nguồn gốc giữ own retention/hold/access, không đổi label toàn DB thành Public.
5. Target thêm một trường derived deliveryWindow có approved transformation/business correctness tests.
6. Stage/copy ledger chỉ lưu 4 projected fields + derived data theo target policy.

### 43.3. Số liệu và phép tính

- Baseline source schema fields: **14**.
- Old fields retained in target: **4**.
- Old fields **verified excluded from target boundary**: **10**.
- Approved new derived field deliveryWindow: **1**.
- Total current target schema fields: **5**.
- Net decrease in field count: **14 − 5 = 9**.
- Verified baseline field reduction: **10/14 ≈ 71,43%** nếu actual target field absence đã xác minh.
- Necessary current field completeness: **5/5** theo approved target contract.
- Unknown labels in source: **2 candidate fields**, nhưng chúng **không xuất hiện trong allowed extraction**, với runtime enforcement và evidence; source classification coverage không được nói 100%.

Chênh lệch giữa **10 fields removed** và **9 fields net decrease** đến từ một field mới được approved. Đây là lý do không được tính minimized count chỉ bằng baseline total trừ current total.

### 43.4. Dạng output target hợp lệ

~~~json
{
  "orderRef": "ORDER_FAKE_123456",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryAt": "2026-11-30T12:00:00Z",
  "lastUpdatedAt": "2026-11-30T10:00:00Z",
  "deliveryWindow": "AFTERNOON"
}
~~~

### 43.5. Những vấn đề chưa được giải quyết tự động

| Boundary/copy | Kết quả | State |
|---|---|---|
| Target status API | 5 approved fields, runtime tests pass | VERIFIED_IN_SCOPE |
| Source legacy_orders | 14 fields còn cho legitimate purposes | RETAINED_APPROVED_BY_SOURCE_POLICY |
| Historical Kafka v1 events | raw phone trong old payload | PENDING_RETENTION_REVIEW |
| API gateway/APM | old query values có thể stored | PARTIAL_UNKNOWN |
| Redis cache | v1 responses còn TTL | PENDING_INVALIDATION |
| BI warehouse | raw recipient table còn accessible | SEPARATE_PURPOSE_REVIEW |
| Partner CSV | vendor đã tải file | EXTERNAL_COPY_UNKNOWN |
| Backup snapshot | immutable under approved schedule | HELD_OR_RETAINED_APPROVED |
| RAG support index | support notes may be indexed | LINEAGE_ACL_REVIEW |
| CI fixtures | synthetic output only | VERIFIED_IN_TEST_SCOPE |

### 43.6. Cutover decision

Đội chỉ public target status endpoint sau khi source extraction, target labels, role/tenant tests, required-field correctness, tombstone/replay gate và data-plane readback đạt approved acceptance. Nhưng old copies/partner/backup phải có owner và obligations riêng; không nói tất cả raw data erased.

### 43.7. Thông báo kết quả chính xác

“Trong scope customer status read model, 10/14 fields nguồn đã được exclude có xác minh và 5/5 target fields cần thiết hoạt động đúng. Các nguồn/copies lịch sử như Kafka v1, Redis, partner CSV, RAG và immutable backup **còn theo dõi riêng**; hai source fields Unknown đã được exclude khỏi phép extract nhưng chưa được phân loại nguồn.” Đây là cách báo đúng phạm vi, không dùng “all source PII eliminated”.

## 44. Runbook: phát hiện source classification sai khi migration đang chạy

1. **Giữ evidence an toàn:** migrationRef, sourceRef, fieldRef/schemaRef, detector category, source watermark, risk tier, affected target/copyRefs. Không paste raw PII/secret vào ticket.
2. **Dừng hoặc cách ly đúng scope:** pause affected batch/stream/partition, restrict staging and target serving; với active public Restricted leak kích hoạt incident response.
3. **Xác định quyền/owner:** trusted data owner, app/platform/security reviewer, records/legal nếu hold/retention cần.
4. **Kiểm classifier/connector health:** scan coverage, 403/429, sampling, encrypted/unstructured limitations, schema/version mismatch.
5. **Tái lập field lineage:** field source semantics, alias/transform, nested keys, target recipients, retained copies, policy versions.
6. **Kiểm purpose/necessity:** field có được phép đi target không, record tenant scope và applicable obligations.
7. **Đánh giá affected records/copies:** staging versions, old events/DLQ, warehouse, logs/APM, SaaS recipients, backup/restore.
8. **Chọn hành động phù hợp:** correct label, change projection, strengthen ABAC/masking, revoke link, quarantine row, remediation/incident follow-up theo authority.
9. **Không xóa trái retention/hold:** đối chiếu current holdRef, recovery plan và affected copy dispositions trước destructive action.
10. **Sửa root cause:** source classification policy/owner attestation, schema mapping, adapter, CI contract, recipient controls và monitoring.
11. **Revalidate test và data plane:** positive business flows, negative unauthorized field/tenant access, actual target label/retention readback, source/tombstone consistency.
12. **Mở lại migration gate:** run on current policy/manifest/version and approved scope; không tiếp tục old plan blindly.
13. **Thực hiện cleanup/restriction các copies cũ:** record Verified/Pending/Held/Failed/Unknown per-copy outcomes.
14. **Báo cáo rõ giới hạn:** active exposure contained vs root cause fixed vs historical data affected; không nói universal erase khi còn unknown partner copy.
15. **Thêm recurrence checks:** alert on new schema, label downgrade, rollback, recipient changes, delayed CDC and restoration.

### 44.1. Priority khác batch efficiency

Một high-risk source leaked credential không chờ hoàn tất 1 triệu rows để báo success. An toàn dữ liệu và incident process có precedence theo approved severity rules.

### 44.2. Không “xóa để sạch log”

Nếu cần forensics evidence, việc xóa logs bừa bãi có thể phá audit và không xử lý actual copies. Dùng containment, evidence vault và retention/hold governance; dữ liệu sensitive trong logs cũng cần minimization.

### 44.3. Patch nhanh chưa là Verified

Sửa ETL config hoặc PR merged chỉ là progress. Rerun with synthetic test, readback target ACL/label, verify no raw fields and copies before re-enable serving.

## 45. Anti-patterns thường gặp

| Anti-pattern | Hậu quả | Cách tránh |
|---|---|---|
| Private VPC = Internal label | Sai sensitivity | Data/content/owner classification |
| One label per whole database only | Bỏ field-specific sensitivity | Field-level sources and lineage |
| No-match regex = Public | False negatives | Unknown, review, detector QA |
| ML confidence thấp = Low risk | Under-triage high-impact exposure | Risk floor and manual review |
| Không biết owner nhưng auto approve | Governance bypass | Ownership escalation |
| Copy all source data to staging then drop | Extra sensitive copy | Early projection and bounded staging |
| SQL SELECT * | Read unnecessary PII | Field/row allowlist |
| Move data because future usefulness | Purpose drift | Approved necessity and recipients |
| Migrate raw data to test by default | CI/laptop exposure | Synthetic-first |
| Mapper converts Restricted→Internal | Data downgrade | Semantic policy mapping |
| Rename phone field counted as removed | False minimization | Canonical identity |
| Hash email = anonymous | Linkability remains | Reidentification review |
| Mask UI but JSON raw | Client exposed | Server-side representation |
| Source label tag present = target protected | Runtime ACL absent | Actual readback |
| Only check row counts | Rights, labels, data wrong | Policy fidelity + integrity |
| Event body minimal, key has phone | Sensitive leak | Full envelope coverage |
| CDC old event resurrects deleted row | Rights violation | Tombstone/replay gate |
| Retention resets at importedAt | Over-retention | Preserve approved anchor |
| Legal hold dropped on target | Premature purge | Hold-aware controls |
| Backup key deleted to pass cleanup | Availability/hold damage | Scoped retention/recovery |
| Provider 202 = disposed | False completion | Pending until evidence |
| Signed URL revoke = downloaded copy erased | External copies remain | Recipient ledger |
| Migration log contains rejected raw row | Secondary data breach | Opaque refs/bounded codes |
| Staging TTL means all versions gone | Invisible noncurrent versions | Provider-aware readback |
| Unknown connector excluded from denominator | False 100% coverage | Explicit Unknown scope |
| Merge fields into free text counted lower | Sensitive content remains | Semantic lineage |
| Source/target consent conflict ignored | Unauthorized processing | Purpose/consent governance |
| Target uses service account with admin forever | Excess privilege | Scoped/timebound identities |
| On rollback restore old public endpoint | Regression | Policy-aware rollback |
| Decommission source before DR verified | Unrecoverable loss | Independent cutover gates |
| Compliance report based only on job SUCCESS | Missing actual evidence | Data-plane verification |
| Raw field IDs as Prometheus labels | Metadata leak/cardinality | Aggregate bounded labels |
| Every conflict auto resolves by max string | Wrong taxonomy meaning | Trusted owner decision |
| Self-approved High-risk migration | Weak SoD | Independent approval |
| Debug export emailed to vendor | Unmanaged third-party copy | Approved channels and cleanup |

## 46. Bài tập tình huống

### A. Internal database chứa raw credential

**Hỏi:** Được copy sang Public data lake vì cùng mạng nội bộ?

**Gợi ý:** Không. Storage location không quyết định sensitivity; field classification, recipient/purpose/controls và access approval phải rõ.

### B. Scanner no-match trên encrypted ZIP

**Hỏi:** Có thể gắn Public để nhanh migrate?

**Gợi ý:** Không. Coverage Unknown, owner review, restricted/quarantine handling theo risk.

### C. Source 14 fields, target 5 với một approved new field

**Hỏi:** Verified fields removed là bao nhiêu nếu 10 baseline fields được exclude có evidence?

**Gợi ý:** 10, net decrease 9, reduction=10/14≈71,43%, current necessary completeness=5/5.

### D. Một Restricted field bị rename

**Hỏi:** Count loại một field được không?

**Gợi ý:** Không khi semantics/raw exposure còn. Canonical lineage và source-to-target mapping.

### E. Source có row deleted nhưng snapshot cũ vẫn chứa

**Hỏi:** Làm sao tránh hồi sinh?

**Gợi ý:** Apply current tombstones/deletion/correction registry at cutover/restore/replay, verify before serving.

### F. Partner nói deletion request accepted

**Hỏi:** Copy disposition gì?

**Gợi ý:** Pending/recipient-reported, chưa verified disposed; evidence limitations và sponsor action.

### G. Target TTL 365 ngày từ importedAt

**Hỏi:** Có đúng khi source retention tính eventAt đã 2 năm?

**Gợi ý:** Không tự đúng. Preserve approved retention anchor and policy, hold review, avoid accidental extension.

### H. SDK tự thêm debug body logs

**Hỏi:** Schema target còn minimal, sao vẫn có finding?

**Gợi ý:** Logging/APM là recipient/copy riêng. Fix capture source + old logs according to lifecycle.

### I. Target label correct, access policy grants every tenant

**Hỏi:** Migration verified chứ?

**Gợi ý:** Chưa. Effective access must enforce actor/tenant/field/action; negative cross-tenant tests.

### J. Data migration canary passes but v1 endpoint still active

**Hỏi:** Can claim all API outputs minimized?

**Gợi ý:** Không. Declare tested scope/versions, review old paths/cache/CDN and consumer migration.

### K. Data subject correction tới giữa batch

**Hỏi:** Last-write-wins theo target ingestion time ổn chứ?

**Gợi ý:** Không mặc định; source authority/version ordering/correction events và cutover revalidation.

### L. Developer muốn copy whole database sang local để tăng test fidelity

**Hỏi:** Lựa chọn thay thế?

**Gợi ý:** Synthetic dataset, bounded approved subset nếu thật cần, privacy/owner approval, access/retention/copies.

### M. Source label Unknown được excluded from status read model

**Hỏi:** Có thể báo full source classified?

**Gợi ý:** Không. Status target extraction scoped approved có thể pass nếu actual exclusion verified; source coverage vẫn Unknown.

### N. Backup đang under hold

**Hỏi:** Có xóa backup vì migration done?

**Gợi ý:** Không. Held/retained, approved restore gate và release-trigger disposition.

### O. Policy version đổi sau verify

**Hỏi:** Evidence cũ còn đủ không?

**Gợi ý:** Có thể stale; diff affected fields/sources, trigger re-evaluation and current readback.

### P. Metric risk-tiers show 0 Restricted nhưng connector 403

**Hỏi:** Có thể báo safe?

**Gợi ý:** Không. Unknown/source health alert, no false green.

## 47. Lộ trình triển khai source classification trong migration

### 47.1. Giai đoạn 0 — chưa có nguồn tin cậy

Nhóm chỉ có danh sách DBs và CSVs, không biết owner/labels/purpose. Bắt đầu từ authoritative inventory, data contracts, recipient/retention registers, ownership assignment và permission-safe discovery. Không chuyển raw data rồi hy vọng phân loại sau.

### 47.2. Giai đoạn 1 — classification và minimization plan

Xây source-level và field-level facts, label provenance, approved purpose/recipient profile, schema mapping và exclusions. Chủ động tách Unknown; dùng synthetic fixtures kiểm strict target contracts.

### 47.3. Giai đoạn 2 — extraction/staging có controls

Least privilege/timebound service account, query projection, encrypted appropriate transport, bounded staging, safe logs/error handling, copy inventory và idempotent batch state.

### 47.4. Giai đoạn 3 — policy fidelity validation

Target label/ACL/retention/hold readback, event versions/CDC tombstones, required field completeness, cross-tenant negative tests và approved cutover checklist. Tách source correctness khỏi target safety.

### 47.5. Giai đoạn 4 — post-cutover continuous governance

Monitor schema drift, new recipients, source scan health, delayed CDC, copy cleanup, restoration, vendor statements và hold expiration. Reopen findings khi controls regress.

### 47.6. Ưu tiên theo exposure

Bắt đầu từ high-impact source/recipient pairs, public exports, raw logs, Restricted records, external processors và active deletion obligations; mở rộng sang stable low-risk assets, nhưng không bỏ Unknown khỏi portfolio.

## 48. Checklist preflight và cutover cho migration

### 48.1. Inventory và classification

- [ ] Sources/copies/recipients có inventory và stable identities.
- [ ] Technical source category và authoritative role không bị nhầm sensitivity.
- [ ] Source owner/steward/security/records roles rõ.
- [ ] Field/record/document/event classes có provenance và policyVersion.
- [ ] Source scan coverage/health/last watermark được ghi.
- [ ] Unknown/unscannable/dynamic paths không auto Public.
- [ ] Conflicting labels, stale classifications và downgrades có review/approval.
- [ ] C/I/A, legal/contract requirements và residency được xem riêng.

### 48.2. Purpose, mapping và scope

- [ ] Business purpose, actor/action, recipient/region approved.
- [ ] Extraction chỉ chọn necessary fields/rows/tenant scope.
- [ ] Canonical field identity xuyên aliases/transformations.
- [ ] Strict target schema rejects arbitrary fields.
- [ ] Derived/hashed/tokenized outputs được review linkability.
- [ ] Label semantics preserved, không downgrade by string.
- [ ] Required fields/functional business acceptance được kiểm.
- [ ] Target effective ABAC/masking/export quyền đã test positive/negative.

### 48.3. Lifecycle và copies

- [ ] Retention anchors không reset từ importedAt tùy ý.
- [ ] Legal holds scoped và enforced ở target.
- [ ] Deletion/correction tombstones áp trước serving.
- [ ] CDC/DLQ/replay/backfill versions có plan.
- [ ] Staging/temporary objects/error quarantine có copy ledger.
- [ ] Source/target backups/restore gates đúng Recovery và retention.
- [ ] Vendor copies/processor obligations có sponsor.
- [ ] Disposition dùng Verified/Pending/Failed/Held/Unknown chính xác.
- [ ] Cleanup không phá backups under hold hoặc legitimate DR.
- [ ] Decommission source cần records/recovery/security approval.

### 48.4. Security, correctness và operations

- [ ] Migration principals scoped and timebound.
- [ ] Source-to-target labels và ACL có actual readback.
- [ ] Signed URLs, storage versions, external links được review.
- [ ] Logs/APM/CI không chứa raw secrets/personal data.
- [ ] Monitoring có connector health và schema drift alerts.
- [ ] Checkpoint/idempotency/retry/error handling được test.
- [ ] Cross-tenant/role negative tests pass, allowed business flows pass.
- [ ] Rollback không khôi phục old policies/deleted records.
- [ ] Cutover decision có owner, verifier, evidenceRef và limitations.
- [ ] Source/target policies versioned, audit history immutable theo process.

## 49. Checklist hậu migration và tổng kết

### 49.1. Sau khi target bắt đầu phục vụ

- [ ] Confirm actual target data classification and enforcement under production roles.
- [ ] Reconcile approved fields/record counts, source-to-target lineage và versions.
- [ ] Monitor sensitive extra fields, raw event/log/AI exposures.
- [ ] Review temporary staging/copy cleanup theo retention/hold.
- [ ] Check source credential revocation/decommission plan.
- [ ] Track vendor copies/old DLQ/cache/backups and their dispositions.
- [ ] Verify restoration/replay cannot re-serve deleted/incorrect data.
- [ ] Handle Unknown/partial/failed connectors as accountable findings.
- [ ] Record exact scope of verified outcome and remaining limitations.
- [ ] Audit migration/verification records have appropriate access, export and retention.
- [ ] Revalidate classification after new schema/recipient/purpose/policy changes.
- [ ] Separate migration technical success from security/privacy approval and content QA.

### 49.2. Các câu hỏi để tự kiểm

1. Phân loại source khác target classification như thế nào?
2. Vì sao source network private không tự có nhãn Internal?
3. Nếu không biết data class của encrypted attachments, có được tự Public không?
4. Sự khác biệt giữa Restricted content và approved migration recipient là gì?
5. Source SELECT * nhưng target DTO chỉ 3 fields có giảm source exposure chưa?
6. Vì sao CDC before image, Kafka key/header và DLQ cần review?
7. Khi nào schema field rename không là field minimization?
8. Vì sao giữ retention anchor và deletion tombstone qua migration quan trọng?
9. Vì sao same row count và job SUCCESS không chứng minh policy fidelity?
10. Một partner nhận deletion request thành công đã xóa hết copies chưa?
11. Legal hold tác động tới cutover, rollback, cleanup và backup thế nào?
12. Khi nào được phát biểu “verified” và phải liệt kê limits gì?

### 49.3. Kết luận

**Source classification** trong migration là mắt xích nối **ngữ nghĩa và nghĩa vụ ở nguồn** với **nhãn, quyền, purpose, retention và lifecycle tại hệ đích**. Thành công không phải chỉ copy đủ bytes/rows: cần owner có trách nhiệm, field-level provenance, trusted label mapping, explicit Unknown/conflict handling, minimal row/field extraction, least-privilege migration identity, protected staging, verified target controls, hold/tombstone continuity và copy-level evidence.

**Điểm cần ghi nhớ:** **Migration thành công về dữ liệu không đồng nghĩa migration an toàn về bảo vệ dữ liệu.** Mọi nguồn cần được phân loại theo **loại kỹ thuật, sensitivity, C/I/A, trust/provenance, purpose/recipient, record lifecycle, residency và trạng thái migration eligibility**; không dùng vị trí lưu hoặc tag cũ để tự hạ nhãn. Dữ liệu chỉ được đi qua **approved projection và target controls**, có kiểm chứng bằng **field/record/tenant tests, labels/ACL readback, retention/hold/correction/tombstone gates, copy inventory và source health**. Đừng gọi raw field đã “xóa mọi nơi” khi mới exclude khỏi một target; **Pending, Held, Unknown và vendor Accepted phải được báo đúng nghĩa**. Kết quả tốt là **đủ dữ liệu cho tác vụ hợp lệ, không dư cho người nhận không cần, bảo toàn nguồn gốc và nghĩa vụ pháp lý, kiểm chứng được trong phạm vi rõ ràng và không hồi sinh dữ liệu sau cutover/restore**.





