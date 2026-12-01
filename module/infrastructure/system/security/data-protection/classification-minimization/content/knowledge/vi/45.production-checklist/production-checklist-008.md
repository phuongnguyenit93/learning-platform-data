# Đã tối giản bản sao – Checklist production xác minh dữ liệu chỉ được nhân bản khi cần thiết

**“Đã tối giản bản sao”** là một tiêu chí nghiệm thu production trong quản trị **phân loại và tối thiểu hóa dữ liệu**: hệ thống phải biết **mọi bản sao dữ liệu quan trọng ở đâu, được tạo để phục vụ mục đích gì, có còn cần hay không, ai có quyền truy cập, được giữ đến khi nào, cách xóa/hạn chế, và bằng chứng xác minh đến mức nào**. Nó không có nghĩa luôn giữ đúng **một bản vật lý**; hệ thống vẫn có thể cần **replica cho tính sẵn sàng, backup/DR để phục hồi, bản sao theo nghĩa vụ hợp lệ và một số derived datasets cho mục đích đã duyệt**. Vấn đề là không duy trì **copies ngoài mục đích, ngoài chính sách hoặc không được kiểm kê**.

Ví dụ, một ứng dụng thương mại điện tử dùng Spring Boot và PostgreSQL lưu **orderRef, trạng thái đơn hàng, contactEmail, địa chỉ nhận hàng**. Production có **primary DB, read replica, encrypted backups, CDC topic, Redis cache, search index, analytics warehouse, log aggregator, QA snapshot và support SaaS**. Nếu mỗi bề mặt đều sao chép nguyên bảng customer, số bản sao chứa dữ liệu CONTACT/CONFIDENTIAL tăng mạnh. Một số copies có thể cần thiết, nhưng **log raw request, QA clone không kiểm soát và warehouse raw export giữ vô thời hạn** thường cần được thu hẹp hoặc xử lý. Muốn xác nhận checklist **PASS**, phải có bằng chứng cho từng nơi, không chỉ nhìn database chính.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Checklist production**, bài **Đã tối giản bản sao** giúp người học thiết kế kiểm tra trước go-live và trong vận hành định kỳ. Nội dung bám phạm vi **data inventory, nhãn nhạy cảm, purpose limitation, field minimization, masking, retention, deletion, quyền truy cập, logging, backup, dữ liệu kiểm thử và third-party sharing** xuyên suốt vòng đời.

> **Nguyên tắc:** **Số bản sao ít không tự chứng minh an toàn; số bản sao nhiều không tự chứng minh vi phạm.** Chứng nhận phải dựa trên **nhu cầu thực tế, hiệu lực của control, phạm vi được phép, thời điểm và chứng cứ**. Một bản backup đã được duyệt và bảo vệ có thể hợp lệ; một file CSV duy nhất chứa toàn bộ danh tính khách hàng đặt trên shared drive có thể không hợp lệ.

## 1. “Đã tối giản bản sao” có nghĩa gì ở production?

Một data copy là bất kỳ **representation lưu giữ hoặc tái sử dụng được** của nội dung gốc, dù trực tiếp hay qua biến đổi. Nó có thể là **byte-level replica, snapshot, trích xuất một số field, event before-image, cache, searchable document, embedding, prompt trace, log, file export hoặc third-party record**.

### Bốn điều kiện cốt lõi để một bản sao được coi là có kiểm soát

1. **Justified:** Có mục đích, data/consumer owner, nhu cầu cụ thể; không tồn tại đơn thuần “để dự phòng một ngày nào đó”.
2. **Scoped:** Chỉ chứa **fields/records/populations/precision** cần cho mục đích, label đúng, tenant/purpose/recipient đúng.
3. **Governed:** Có IAM/encryption/region/retention/hold/deletion và hạn chế xử lý như một data asset thực.
4. **Verifiable:** Có lineage, status, effective access tests, copy disposition evidence và danh sách giới hạn chưa xác minh.

### Kết quả nghiệm thu không nên là boolean

| Trạng thái | Ý nghĩa |
| --- | --- |
| **PASS_VERIFIED_IN_SCOPE** | Copy inventory, necessity, controls, lifecycle và tests trong phạm vi đã định đều đạt. |
| **PASS_WITH_APPROVED_RESTRICTED_RETENTION** | Còn bản phải giữ vì record-class retention/valid hold/DR, được giới hạn và review đúng. |
| **PARTIAL_VERIFICATION** | Một số paths có proof, vendor/backup/unknown paths còn hạn chế; chưa khẳng định đầy đủ. |
| **FAIL_EXCESS_COPY** | Copy không có purpose/approval hoặc đã quá trigger nhưng vẫn tồn tại/được dùng. |
| **FAIL_UNAUTHORIZED_EXPOSURE** | Copy được đọc/xuất ngoài tenant/purpose/role/recipient hoặc chứa fields không được phép. |
| **BLOCKED_UNKNOWN_INVENTORY** | Không biết copy owner/đường lưu/hiệu lực quyền hoặc thiếu source coverage quan trọng. |
| **NOT_APPLICABLE_WITH_REASON** | Control không áp cho đối tượng đã chứng minh không tồn tại trong phạm vi. |

**Chỉ đánh dấu checklist “đã tối giản” sau khi có phân loại chứng cứ và chủ sở hữu chấp thuận; không đổi UNKNOWN thành PASS để thuận tiện triển khai.**

## 2. Tại sao một checklist production không thể chỉ đếm số bản sao?

**Raw count** không phản ánh exposure nếu các copies có kích thước, nội dung, quyền truy cập và khả năng phục hồi khác nhau.

| Kịch bản | Số copies | Đánh giá |
| --- | ---: | --- |
| Primary DB + replica cùng policy + DR backup có kiểm soát | 3 | Có thể cần thiết, nếu purpose/rights/restore/retention đã được duyệt. |
| Một CSV raw customer profile trên public bucket | 1 | Không chấp nhận dù chỉ có một bản. |
| 30 replicas chứa aggregate đã privacy-review | 30 | Cần đánh giá necessity/cost/availability và inference risk, không kết luận chỉ từ count. |
| Primary + QA full clone + dashboard exports + raw APM traces | 4 nhóm | Copies ngoài mục đích có thể gây risk concentration. |
| Encrypted backup nhưng nhiều người có decrypt-all privilege | 1 backup | Encryption không thay thế least privilege/minimization. |
| Valid hold archive không được phục vụ cho app | 1 archive | Có thể hợp lệ dù business workflow đã kết thúc. |

### Chỉ số theo nhiều chiều

Theo dõi **unique copy count**, **approved necessary copies**, **unnecessary/outstanding copies**, **copies with excess fields**, **copies with unverified ownership**, **copies still readable after expiry**, **sensitive-data exposure breadth** và **copy-days/byte-days** khi có định nghĩa chính thức.

### Tối giản không đánh đổi availability một cách mù quáng

Không xóa replica, WAL, PITR chain hoặc DR snapshot đang cần để đạt **RPO/RTO, tính nhất quán dữ liệu, legal record retention hoặc khả năng phục hồi được duyệt** chỉ vì muốn một KPI “copy count” thấp.

## 3. Phân loại hệ sinh thái bản sao trong một ứng dụng

| Nhóm bản sao | Ví dụ | Vấn đề cần kiểm |
| --- | --- | --- |
| **Serving primary** | PostgreSQL source of record | Field necessity, approved purpose, record class. |
| **Read replicas/HA** | Synchronous/asynchronous standby | Scope/grants, failover, region, retention. |
| **Backups/DR** | Full/differential/incremental, WAL/PITR | Dependency chain, hold, restore suppression, key/expiry. |
| **Migration/ETL staging** | Temporary CSV/Parquet, Spark spills | TTL, owner, raw sensitive content, cleanup. |
| **Messaging/CDC** | Kafka topic, before-image, retry, DLQ | Copies of old values, replay and consumer egress. |
| **Caches** | Redis, CDN, browser/mobile offline cache | Tenant/actor scope, invalidation, stale refill. |
| **Search/AI derivatives** | Full-text index, OCR, vectors, summaries | Source lineage, inference/linkability, delete propagation. |
| **Analytics** | Warehouse raw/curated layers, BI exports | Approved aggregation, field precision, download copies. |
| **Operational telemetry** | Logs, traces, SIEM, APM, error tracker | Raw payload leakage, vendor copies, data lifecycle. |
| **QA/test** | DB clone, fixtures, CI artifacts, screenshots | Synthetic/masked provenance, access and disposal. |
| **Third-party SaaS** | CRM, ticketing, payment/support provider | Recipient, contract, subprocessors, backup/deletion. |
| **Human exports** | CSV, email attachments, local laptops | Discovery, recipient controls, onward sharing limits. |
| **Incident/audit** | Restricted evidence bundle | Valid purpose/hold, restricted access, review trigger. |

### Mỗi nhóm có thể nhân tiếp

Một read replica có backup riêng, một SaaS có subprocessor và một APM có archive. Hãy xây **graph** thay vì chỉ lưu bảng **data location** một tầng.

## 4. Sơ đồ production: source, copies và vòng đời

~~~mermaid
flowchart TD
  S["Primary system of record"] --> R["HA / read replicas"]
  S --> B["Backup / PITR / DR"]
  S --> M["CDC / event / retry / DLQ"]
  S --> C["Cache / CDN / mobile"]
  S --> I["Search / OCR / vector index"]
  S --> E["ETL / staging / warehouse"]
  S --> L["Logs / traces / APM / SIEM"]
  S --> T["QA / CI / test fixtures"]
  S --> V["SaaS / vendor / subprocessors"]
  E --> X["BI / exports / notebooks"]
  V --> Y["Provider backups and AI features"]
  G["Classification + purpose + retention + holds"] --> D["Copy decisions and lifecycle ledger"]
  P["Deletion and correction decisions"] --> D
  D --> S
  D --> R
  D --> B
  D --> M
  D --> C
  D --> I
  D --> E
  D --> L
  D --> T
  D --> V
  X --> A["Continuous discovery / evidence / unknowns"]
  Y --> A
  D --> A
~~~

### Cách đọc sơ đồ

Đường nối sang các sink biểu diễn **data-flow hoặc copy dependency** chứ không khẳng định mọi hệ thống luôn nhận full payload. **Lifecycle ledger** là một cơ chế quản trị và đối soát, không phải một lệnh DELETE có thể tự xóa tất cả provider backups.

### Điểm mù phải được ghi rõ

**Browser download, vendor internal backup, mobile offline state, manual screenshot** có thể nằm ngoài cơ chế telemetry/discovery hiện tại. Nếu không biết coverage, đánh dấu **UNKNOWN** và lên kế hoạch giải quyết; không gọi hệ thống “đã tối giản mọi bản sao” một cách tuyệt đối.

## 5. Bước preflight: chốt scope, authoritative sources và thời điểm

Trước khi tích checklist, xác định **cái gì đang được đánh giá**, **tại thời điểm nào**, **bởi ai**, **theo policy phiên bản nào**.

| Trường preflight | Ví dụ minh họa | Tại sao |
| --- | --- | --- |
| **serviceRef** | commerce-customer-platform | Không gộp nhầm các hệ thống. |
| **environmentRef** | production + connected QA paths | Không bỏ test/CI copies. |
| **tenant/cohort scope** | Scoped workspaces | Chặn tình trạng một tenant được review thay toàn bộ. |
| **sourceOfTruthRef** | customer-primary-v2 | Biết đâu là dữ liệu authoritative. |
| **dataInventoryVersion** | asset-catalog@17 | Giữ snapshot định nghĩa. |
| **classificationPolicyVersion** | data-labels@8 | Kiểm mức nhạy cảm tại T. |
| **purpose/recipient policy** | processing-purpose@5 | Đánh giá necessity và data sharing. |
| **retention/holds/deletion ledger** | lifecycle@11 | Không xóa nhầm hoặc giữ sai. |
| **reviewAsOf** | UTC instant | Các trạng thái đổi theo thời điểm. |
| **risk owner + evidence reviewer** | Approved roles | Có người chịu trách nhiệm. |

### Chưa chốt scope không thể đánh giá PASS

Một đội nói “production DB đã tối giản” nhưng chưa xét **vendor error tracker** và **QA snapshot sản xuất** thì mới xác nhận **một phạm vi hẹp**, không phải cả data lifecycle của sản phẩm.

## 6. Tạo inventory có lineage và stable copy identity

Mỗi copy phải có **copyRef ổn định** trong khoảng áp dụng. Nếu cùng asset đổi object version, recipient hoặc storage region, cần **version/edge** rõ để không đánh mất tracking.

~~~text
CopyRegistryEntry:
  copyRef / copyVersionRef
  logicalDatasetRef / sourceAssetRef / sourceGenerationRef
  parentCopyRefs / lineageEdgeRefs
  serviceRef / tenantScopeRef / environmentRef
  storageSystemRef / providerRef / regionRef
  dataCategoryRefs / effectiveLabelRef / classificationVersion
  fieldsetRef / dataPopulationRef / transformVersion
  purposeRef / recipientRef / consumerRefs
  createdAt / lastObservedAt / expiryOrReviewTrigger
  ownerRef / approvedDecisionRef / accessPolicyRef
  retentionPolicyRef / recordClassRefs / holdRefs
  deletionAndCorrectionDecisionRefs
  discoveryMethodRef / evidenceRefs / coverageState
  necessityDecision / dispositionState / limitations
~~~

### Định danh theo logic, không bằng tên ngẫu nhiên

Một object path như exports/latest.csv có thể bị overwrite; muốn đối soát historical copies cần **object version/generation, runRef hoặc immutable asset identity**. Không dùng customer email hay token làm copyRef; các opaque identifiers vẫn có thể linkable nên cũng phải có access policy.

### Nguồn phát hiện

Phối hợp **schema/catalog, infrastructure inventory, cloud object versions, broker topic list, backup chain registry, IAM access, application configuration, runtime egress observations, vendor register và controlled owner attestations**. Không có nguồn nào tự bao phủ toàn bộ copies.

## 7. Data discovery: tìm cả bản sao ngoài inventory chính thức

Các copies không được phép thường xuất hiện từ **debugging, migration, incident triage, error handling và manual exports**.

| Bề mặt | Nơi tìm | Tín hiệu thiếu kiểm soát |
| --- | --- | --- |
| **Object storage** | Prefixes, versions, inventory, replicas | Raw CSV không owner/expiry. |
| **DB** | Shadow schemas, history, temp/staging tables, clones | Full table copy từ production. |
| **Streaming** | Topics, partitions, DLQs, CDC connectors | Before-images và old payloads không consumers hợp lệ. |
| **Cloud/compute** | Volumes, VM snapshots, spill files | Forgotten migration/test disks. |
| **Observability** | Stdout, APM traces, raw body capture, SIEM | Full customer profiles trong logs. |
| **Dev tooling** | Notebook, shared drive, CI report, screenshot | Production-derived personal data. |
| **Third parties** | SaaS workspaces, add-ons, subprocessors | New AI recipient chưa review. |
| **Human workflows** | Local export/email attachment/support ticket | Không có recipient/delivery record. |

### Confidence của discovery

Ghi **DISCOVERED_CONFIRMED, PARTIALLY_OBSERVED, PROVIDER_REPORTED hoặc UNKNOWN**. Không lấy “không thấy copy trong query” làm bằng chứng vật lý rằng copy không tồn tại.

### Không mở rộng thu thập để chứng minh thu thập ít

Discovery/scan nên ưu tiên **asset metadata, labels, synthetic canaries, scoped queries**; việc scan raw personal data cũng cần purpose/authority và không được tạo log/export mới không cần thiết.

## 8. Classification: bản sao phải giữ mức bảo vệ theo nội dung

Một CSV export, backup hoặc Kafka event có thể **mất label metadata** nhưng vẫn có CONTACT, IDENTITY, PAYMENT, FREE_TEXT, AUTH_SECRET. Tên môi trường “dev” hoặc prefix “tmp” không hạ mức độ nhạy cảm.

| Thao tác | Điều phải chứng minh |
| --- | --- |
| **Raw copy** | Label/protection floor tương ứng dữ liệu nguồn. |
| **Partial field projection** | Chỉ copied fields cần thiết; còn linkable identifiers? |
| **Masked/pseudonymized** | Mapping vault/key/side-channel và re-identification risk. |
| **Aggregated** | Small-group inference, repeated queries, output recipient. |
| **OCR/index/embedding** | Khả năng suy ra content/subject, source ACL. |
| **Encrypted snapshot** | Decrypt grants, plaintext alternate copies, key scope. |
| **Mixed-category backup** | Bảo vệ theo nội dung nhạy cảm có thể được restore. |

### Label propagation không thay lifecycle

Classification trả lời “mức bảo vệ nào”; retention trả lời “cần giữ đến khi nào và vì sao”. Một record có nhãn RESTRICTED không nhất thiết giữ lâu hơn INTERNAL; thời gian dựa trên **record class/purpose/valid obligations**.

### Unknown label

Khi schema thêm nested field chưa được review, áp **restricted fallback** theo governance policy và tìm owner, không tự gọi copy “safe to export”.

## 9. Purpose/necessity review: tại sao bản sao này còn tồn tại?

Một copy cần có **người sử dụng hoặc nghĩa vụ**. Nêu rõ **purposeRef, allowed actions, required data granularity, alternative design và review trigger**.

| Copy request | Câu hỏi cần phản biện | Phương án tối thiểu hơn |
| --- | --- | --- |
| Full customer table cho analytics | Mục tiêu cần contactEmail/identityDoc? | Day/region aggregate hoặc restricted projection. |
| Full DB clone cho QA | Test có thể synthetic không? | Synthetic fixtures/approved masked subset. |
| Export contacts cho support vendor | Có thể relay per ticket? | Purpose-bound token/contact relay. |
| Raw request logs | Need raw body hay chỉ reasonCode? | Structured metadata, no body logging. |
| Search indexing all fields | User cần tìm gì và role nào? | Narrow indexed fields + ACL at query time. |
| Redis cache full profile | Cần field nào cho response? | Partial cache DTO + short TTL/invalidations. |
| Extra DR backup region | RPO/RTO/residency có cần không? | Approved DR design, controlled backup set. |

### “Có thể hữu ích sau này” không phải mục đích

Không giữ raw copy chỉ vì storage rẻ hoặc debug có thể dễ. Nếu có nhu cầu mới, cần **review data purpose, consent/legal basis nếu áp dụng, recipient và minimization** trước khi tạo copy mới.

## 10. Threat model: rủi ro khi bản sao tăng

Một data copy có thể nhân rủi ro theo **bề mặt quyền, số người đọc, vị trí, thời gian, khả năng export, restore và các vendor**.

| Threat | Ví dụ | Control |
| --- | --- | --- |
| **Unauthorized access** | Shared QA snapshot có raw PII | Restricted access, synthetic data. |
| **Purpose creep** | Analytics export được dùng cho marketing | Purpose/recipient gating, no raw export. |
| **Credential compromise** | Vendor API token đọc full archive | Scope/rotation/egress controls. |
| **Cross-tenant disclosure** | Cached response dùng wrong key | Tenant/actor authorization, negative tests. |
| **Stale data resurrection** | Old backup restore sau deletion | Current decision reconciliation, serving gate. |
| **Uncontrolled replication** | New SaaS AI subprocessor | Feature/recipient inventory, consent/contract review. |
| **Over-deletion** | Xóa backup chứa held invoices | Record-class/hold verification trước purge. |
| **Silent logging copy** | DTO serialized trong APM | Source-side allowlist, synthetic canary tests. |
| **Data localization drift** | Cross-region read replica | Approved residency and remote access assessment. |
| **Excess retention** | Permanent migration exports | Trigger-based disposal and evidence. |

### Tối giản bản sao giảm attack surface, không phải một security guarantee

Một copy đã được loại bỏ đúng cách có thể giảm nơi dữ liệu bị truy cập, nhưng hệ thống còn phải bảo đảm **least privilege, encryption, purpose, retention, breach detection và auditability** đối với các copies còn hợp lệ.

## 11. Mô hình quyết định per-copy: necessity, disposition và evidence

Mỗi **copyRef** cần được đối chiếu ít nhất ba loại quyết định: **necessity**, **lifecycle** và **access**.

| Nhóm quyết định | Giá trị ví dụ | Tiêu chí |
| --- | --- | --- |
| **Necessity** | REQUIRED_FOR_SERVING, REQUIRED_FOR_HA, REQUIRED_FOR_DR, REQUIRED_FOR_VALID_HOLD, OPTIONAL_WITH_JUSTIFICATION, UNNECESSARY, UNKNOWN | Có business/technical/records owner và mục đích thật. |
| **Lifecycle** | RETAIN_CONTROLLED, PURGE_ELIGIBLE, RESTRICT_AND_REVIEW, EXPIRE_AT_TRIGGER, PROPAGATE_CORRECTION, RECONCILE_ON_RESTORE | Dựa retention, hold và quyền hiện hành. |
| **Access** | SERVING_AUTHORIZED, RESTRICTED_RECOVERY, AUDIT_ONLY, QUARANTINED, REVOKED | Actor, tenant, action, purpose, environment và recipient. |
| **Evidence** | VERIFIED_IN_SCOPE, CONFIGURED_NOT_TESTED, PROVIDER_ATTESTED, PARTIAL, UNKNOWN | Nguồn chứng cứ và giới hạn. |

### Các quyết định không loại trừ nhau

Một backup có thể vừa là **REQUIRED_FOR_DR**, **RETAIN_CONTROLLED** và **RESTRICTED_RECOVERY**, nhưng không được phép **public export**. Một log copy không cần nữa có thể đang **PURGE_ELIGIBLE** song do legal hold mới nên chuyển sang **RESTRICT_AND_REVIEW** trước khi thực thi.

### Không tự xóa khi thông tin thiếu

**UNKNOWN** không được suy thành PURGE vì rủi ro **over-deletion**, cũng không được suy thành indefinite RETAIN với broad access vì rủi ro **under-deletion**. Phương án trung gian thường là **quarantine/restrict + owner review**.

## 12. Phân biệt bản sao kỹ thuật cần thiết và bản sao dư thừa

Tính sẵn sàng cao, an toàn dữ liệu, khả năng điều tra và khôi phục yêu cầu một số copies. Production checklist cần **phân biệt redundancy có mục đích với duplication thiếu kỷ luật**.

| Bản sao | Có thể chấp nhận khi | Không nên duy trì khi |
| --- | --- | --- |
| **Synchronous HA replica** | RPO/RTO, latency, controlled failover | Legacy replica không còn consumer/DR requirement. |
| **Read replica** | Read scaling thật, permission scope hẹp | Chỉ được tạo để debug rồi bỏ quên. |
| **Routine backup** | Policy phê duyệt, thử restore, retention/keys rõ | Duplicated manual archives chưa inventory. |
| **Warm DR system** | Business continuity need và region controls | Không có review, overprivileged readers. |
| **Security evidence copy** | Valid case/hold, restricted and timebound | Copy raw incident dump vào tất cả ticketing/chat. |
| **Migration rollback copy** | Approved window, rollback plan và expiry | Migration kết thúc nhưng snapshot giữ vô hạn. |
| **Analytics derived copy** | Nhu cầu approved và field set tối thiểu | Raw table mirror chỉ để “future analysis”. |

### Chuẩn đánh giá một copy kỹ thuật

**What failure does it mitigate? What data and recovery point are necessary? Who may restore/read? Is this capability already covered by another copy? Does it increase region/vendor exposure? When can it be removed?** Không nên xóa một backup chỉ vì trùng bytes khi nó có **failure-domain separation** được chứng minh.

## 13. Primary database, replicas và nguồn sự thật

Kiểm tra tối giản bản sao bắt đầu từ **authoritative store** và quyền ghi.

### Production checklist cho database

- Xác nhận **source of record** cho từng domain/record class và thời điểm hiệu lực.
- Lập danh sách **primary, standby, read replica, materialized view, audit/history, test clone, temp schema**.
- Kiểm schema/field **cần thiết cho approved workflows**, không chỉ số tables.
- Kiểm **row-level/tenant authorization** ở replicas; không cho analytics read-all chỉ vì dữ liệu ở standby.
- Kiểm **replication filters** nếu dữ liệu có restrictions theo region/purpose.
- Kiểm **access to replicas**, read-only role, privileged break-glass và admin sessions.
- Kiểm **failover/recovery** có thể khôi phục đồng bộ data deletion/correction decisions.
- Kiểm **legacy replica** đã retired không tự trở thành uncontrolled shadow DB.

### Một replica không phải bản export analytics

Replica giúp **availability/scaling** thường cần lưu gần giống primary để phục vụ role đó. Nhưng đối với BI consumer, hãy cân nhắc **purpose-bound read models/limited projections** thay vì cấp quyền đọc full replica raw customer data.

### Không tự hạ classification vì dữ liệu read-only

Read-only replica vẫn có thể cho phép export toàn bộ PII. Quyền ghi bị tắt không chứng minh quyền truy xuất đã đủ hẹp.

## 14. Backup/DR: tối giản nhưng không phá khả năng phục hồi

Backup cần được đánh giá theo **approved recovery objectives, retention classes, encryption and key dependencies, restoration authority, geographic constraints và copy lineage**.

### Bốn nhóm câu hỏi

1. **Nhu cầu:** RPO/RTO và fault domain nào cần backup này, có bản khác thực sự thay thế?
2. **Phạm vi:** Full/partial backup chứa các data categories, tenants, system logs và history nào?
3. **Controls:** Storage, KMS, backup account, immutable retention/hold, decrypt/restore/read grants có hạn chế?
4. **Lifecycle:** Trigger expiry, chain dependencies, valid holds, copies in vendor/cloud, restore reconciliation và disposition evidence?

### Không xóa một mắt xích của backup chain tùy tiện

Incremental/PITR có thể phụ thuộc **full base snapshot, differential data, WAL/log segments và key versions**. Xóa một phần để giảm count có thể làm backup khác **không thể restore**. Cần kiểm **recoverability invariant**, sau đó tối ưu retention/chain topology bằng **cơ chế do provider/DB hỗ trợ**, không delete file thủ công.

### Restore suppression là yêu cầu riêng

Backup được phép tồn tại đến khi hết lifecycle không đồng nghĩa được **serve dữ liệu cũ bất cứ lúc nào**. Sau restore phải reconciliate **current deletion, correction, classification, hold và access policies**, đặc biệt khi backup có record đã được xử lý hợp lệ sau snapshot.

## 15. Snapshots, WAL/PITR và bản sao tạm trong phục hồi

Một system có thể lưu **volume snapshot, VM image, transaction logs và disaster recovery clones**. Chúng dễ bị bỏ sót nếu inventory chỉ liệt kê “backup jobs”.

| Artifact | Điều cần kiểm |
| --- | --- |
| **Volume/VM snapshot** | Mounted clones, secrets/swap/logs, KMS, region và retention. |
| **Database base snapshot** | Classification theo datasets thực có thể phục hồi. |
| **WAL/PITR** | Before/after historical values, backup dependencies, point-in-time restore. |
| **Temporary restore clone** | Isolated networks, expiry, subject decision reconciliation, test data cleanup. |
| **Immutable/WORM copy** | Approved retention/hold; không hứa xóa tức thì trái khả năng kỹ thuật. |
| **Cross-account backup** | Account/role/KMS/decrypt permissions và recipient scope. |
| **Recovery metadata/catalog** | Opaque refs, owner, manifest, backup verification records. |

### Recovery copies cũng phải tối thiểu

Nếu DR drill chỉ cần một tập synthetic hoặc một service subset, không tạo **mười full production clones** trong shared QA. Khi phải restore nguyên bản để thử khả năng khôi phục, **restrict isolated environment**, sử dụng authorized reviewers và disposition sau drill.

### “Backup encrypted” chưa đủ

Một KMS key chung cho nhiều backups/record classes có thể tạo **blast radius** lớn. Đánh giá rights/key hierarchy và provider copy paths; không dùng key deletion làm phương pháp xóa granular nếu nó phá các bản có legal hold hoặc DR obligation.

## 16. Retention, deletion và valid holds cho từng copy

**Retention** không được suy ra chỉ từ nhãn bảo mật. Nó dựa trên **record class, purpose, start trigger, applicable obligations, contract và hold decisions**. Một copy của record không tự được cấp một thời hạn mới chỉ vì migration hoặc export.

| Trường hợp | Cách xử lý |
| --- | --- |
| **Source record đủ điều kiện xóa** | Apply approved lifecycle decision, propagation tới copies phù hợp. |
| **Vendor raw copy không còn purpose** | Offboarding/disposition request + verification/attestation scope. |
| **Valid legal hold** | Retain chính xác records và scope cần; restrict use, review. |
| **Backup còn trong approved retention** | Continue controlled retention, restore reconciliation. |
| **Archive có mixed record classes** | Tách/segregate hoặc giữ restricted với justifications; không blanket delete. |
| **Expired temporary staging** | Scoped purge với version/hold checks và evidence. |
| **Log copy chứa PII** | Purpose/record-class review, stop unnecessary future collection. |
| **Unknown provider backup** | UNKNOWN/ASSESS_PROVIDER, không tự tuyên bố all data erased. |

### “Xóa đủ” khác “xóa quá”

Tối giản nhằm tránh **under-deletion** (copies dư không được dispose) nhưng cũng phải ngăn **over-deletion** (hủy invoice/evidence under valid hold, phá restore chain hoặc xóa record thuộc tenant khác).

### Thời gian policy là dữ liệu, không tự đoán

Không áp một thời hạn chung như “mọi copy phải xóa sau 30 ngày”. **Số ngày, retention triggers, hold releases và backup cycle** cần xuất phát từ governance/legal/business requirements đã duyệt. Ví dụ số ngày trong bài chỉ phục vụ học tính toán.

## 17. Deletion/correction propagation và no-resurrection

Tối giản bản sao production còn đòi **không phục hồi giá trị đã được xóa/đính chính hợp lệ** từ copy cũ.

~~~text
T0: Source record A/contactEmail = synthetic-old@example.invalid.
T1: Read replica, backup and Kafka snapshot contain old value.
T2: Current approved deletion/correction decision D(v7).
T3: Primary and serving read models apply D(v7).
T4: Old Kafka UPDATE, cache fill or backup restore arrives.
T5: Gate compares record generation, D(v7), source version and
    purpose/hold/current policy.
Expected: old contact not served again outside valid scope;
          replay rejected, quarantined or reconciled.
~~~

### Dùng decision version và generation

Một identifier có thể được **tái sử dụng cho record generation mới**. Không để deletion decision của generation cũ xóa nhầm bản mới; không để old event overwrite decision mới. Cần **idempotency, version ordering, source of truth, actor authorization và tenant scoping**.

### No-resurrection khác “không còn byte nào”

Một backup được duyệt có thể còn bytes cho đến expiry, nhưng restore path phải **cách ly và áp current restrictions trước serving**. Báo cáo chính xác là **restore suppression verified in tested scope**, không khẳng định physical erasure của backup.

## 18. Staging, ETL, data warehouse và reporting copies

ETL tạo **landing/raw layer, processing/intermediate tables, checkpoints, snapshots, transformations và BI exports**. Tất cả có thể chứa PII ngay cả khi final dashboard chỉ hiển thị tổng hợp.

### Checklist cho pipeline analytics

| Stage | Câu hỏi | Kết quả kỳ vọng |
| --- | --- | --- |
| **Extract** | Có copy full entity hay chỉ fields cần? | Source-side projection/approved extract. |
| **Landing** | Raw data có owner, TTL/retention và ACL? | Restricted, timebound, discoverable. |
| **Transform** | Spill/checkpoint/failed rows chứa raw fields? | Catalogued and cleaned according to policy. |
| **Curated** | Dữ liệu có dùng purpose khác? | Consumer-level fieldset and privacy review. |
| **BI** | Saved views/downloads có raw identifier? | Aggregated/redacted outputs, export controls. |
| **Archive** | Có hợp lệ giữ raw historical copy? | Record-class review and disposition. |

### Đừng tự cho rằng aggregate luôn anonymous

Nhóm nhỏ, nhiều truy vấn liên tiếp hoặc join với dữ liệu công khai có thể khiến **re-identification/inference**. Đánh giá actual output/recipient trước khi hạ nhãn hoặc tăng thời hạn giữ.

### Copies ngoài warehouse

Một query notebook tải về file CSV trên laptop hoặc cloud notebook có thể là **bản sao mới**, không còn dưới vòng đời warehouse. Cần **approved export inventory, recipient controls và cleanup workflow**.

## 19. CDC, event streaming, queues và dead-letter copies

Kafka/CDC thường nhân bản dữ liệu với **raw payload, before-image, tombstone, retries, DLQ và consumer materializations**.

### Một checklist theo event path

- Event contract chỉ chứa **fields/precision** cần cho consumers được duyệt.
- Producer không emit **password/token/identity docs** không liên quan.
- Consumer group có **purpose, region, topic ACL và retention policy**.
- CDC before-image không tự được phép phát cho mọi subscriber.
- Retry/DLQ lưu content theo **record class/hold/retention**, không log thêm full message mỗi lần fail.
- Replay phải kiểm **deletion/correction decision versions và source generation**.
- Tombstone không đồng nghĩa mọi historical broker segments/backups đã biến mất.
- Materialized views/search caches của consumer cũng là copies có owner.
- Khi schema thay, **new field** được classify/minimize trước publish.
- Old producer/consumer sau migration phải **fence/revoke**, không tạo shadow data feed.

### Test case bắt buộc

Gửi **synthetic event v2**, apply deletion/correction **v7**, rồi replay v2. Verify **serving API, search index, cache và exports** không hiện old sensitive value; test cả duplicate và delayed events.

## 20. Object storage: versions, replication, derived assets và capabilities

Một object key có thể có nhiều **versions, soft-delete markers, replicas, previews, OCR text, thumbnails, multipart uploads hoặc downloaded copies**.

| Bề mặt | Điều cần xác minh |
| --- | --- |
| **Current object** | Exact content/label, purpose, owner, tenant, ACL. |
| **Previous versions** | Retention/hold và lifecycle có xử lý đúng phiên bản không? |
| **Cross-region replication** | Residency, backup, access and deletion behavior. |
| **Multipart incomplete uploads** | Không tồn tại orphan raw parts vượt approved lifecycle. |
| **Signed URLs** | Capability expiration/revocation, access and sharing audit. |
| **Derived/OCR/previews** | Classification, consumer purpose, updated source deletion. |
| **External download** | Recipient obligations và limitation của physical deletion proof. |

### Bảo vệ ở đúng lớp

Xóa một **delete marker** hoặc chuyển object sang cold storage không tự làm nội dung đã được tối giản. Phải đánh giá **khả năng vẫn đọc/restore, key grants, copy lineage và thời hạn**, và ghi kết quả theo **provider semantics cụ thể**.

## 21. Cache, CDN, browser/mobile offline và stale-fill

Cache là bản sao khi nó có thể giữ data sau lần xử lý đầu tiên. **Redis, local in-memory cache, CDN, browser, mobile offline storage** đều có thể chứa personal data, ngay cả khi TTL ngắn.

| Cache type | Câu hỏi checklist | Test |
| --- | --- | --- |
| **Redis profile cache** | Có lưu full CustomerEntity thay vì DTO fields cần? | Inspect synthetic keys/values và TTL. |
| **Application in-memory** | Có long-lived objects, keying theo tenant/actor? | Update/correction invalidation test. |
| **CDN/API cache** | Có response chứa PII được public cache? | Cache-Control, Vary, auth/tenant negative test. |
| **Browser storage** | IndexedDB/localStorage giữ bản sao cần thiết? | Logout, account switch, expiry, access after deletion. |
| **Mobile offline** | Data downloaded for offline purpose nào? | Encrypted storage, remote policy sync và limitations. |
| **Vendor edge cache** | Onward copies/region/expiry nào? | Contract scope và provider evidence. |

### Thay full profile cache bằng purpose-specific projection

Trang order-status thường chỉ cần **orderRef, status, ETA bucket**, không cần **identityDocumentRef hoặc toàn địa chỉ giao hàng**. Cache phải chứa đúng output cần cho consumer và preserve ACL mỗi lần truy xuất, không chỉ lúc cache được tạo.

### Test stale-fill sau deletion

1. Lưu synthetic contact v1 vào Redis.
2. Apply correction/deletion decision D(v5), invalidate key.
3. Cho old background job thử refill v1.
4. Verify API/cache không trả v1; old producer bị fence hoặc event bị reject/reconciled.
5. Kiểm tenant B unaffected và valid held records không bị xóa nhầm.

### Giới hạn physical copies

Không thể bảo đảm mọi browser screenshot/download bị xóa vật lý. Report **client capability/TTL/enforcement và unobservable limits** thay vì all-copies-destroyed.

## 22. Search, OCR, embeddings, vector stores và generated summaries

Search và AI tạo **derived copies** có thể trích hoặc suy ra thông tin nguồn. Một chunk vector hoặc summary không tự động anonymous.

### Checklist đặc thù

- Mỗi index/collection có **sourceDocumentRefs, tenant/purpose, effective labels và owner**.
- Chỉ index **fields cần cho search use case**, không thu toàn raw entity.
- Cơ chế query **enforce current source ACL**, không tin old cached permissions.
- Khi source xóa/correct, **index, OCR text, thumbnail, chunk, embedding, summary cache** được review/disposition.
- Nếu vector search có **provider/region/subprocessor**, cập nhật data-flow inventory và contract.
- Tránh log prompts, retrieved passages và tool payloads vào APM như bản sao thứ hai.
- Nếu provider không hỗ trợ granular deletion, có **restricted use/rebuild plan** và evidence limits.
- Đánh giá **small-cohort/inference/re-identification** trước khi coi output không nhạy cảm.

### Một source có nhiều derivatives

~~~text
support_ticket[free_text]
  -> OCR / extracted_text
  -> search_document
  -> chunk_1, chunk_2, ...
  -> vector_embedding
  -> generated_summary
  -> AI evaluation trace

All descendants require lineage, lifecycle review and ACL alignment.
~~~

### Không tối giản bằng việc xóa metadata cần thiết

Một opaque documentRef + source generation có thể cần để **thực hiện deletion propagation**. Tránh xóa lineage quá sớm khiến generated copies trở thành orphan không thể truy vết.

## 23. Logs, telemetry, SIEM, traces và error tracking

Đây là nguồn copy dễ tăng không kiểm soát. **Log toàn bộ payload** có thể tạo các bản sao ở stdout, collector, APM, SIEM, cold archive, support exports và screenshots.

| Anti-pattern | Mức độ copy tăng | Thay thế |
| --- | --- | --- |
| Serialize DTO vào log.info | Full PII nhân theo mọi request | Reviewed eventName/outcome/reasonCode/requestRef. |
| Dump HTTP request/response | Token, body, third-party data | Method/route template/status/duration bucket. |
| Hibernate bind TRACE | Raw SQL parameters | QueryRef, row bucket, latency. |
| Kafka failure log raw event | Retry tạo nhiều copies | eventId/schemaRef/reasonCode. |
| AI prompt+context trace | RAG/passages/tool secrets | Template/version, token count bucket, safe outcome. |
| Full exception message | Rejected values và URLs | Normalized error code and restricted evidence workflow. |

### Production gate

**Không được đánh PASS** nếu chỉ mask trên dashboard mà backend/collector vẫn giữ raw data. Cần **source-side allowlist/no-body capture**, validation configs thực tế, synthetic canary tests ở các sink có thể quan sát và **retention/hold/vendor controls** cho residual logs.

### Security audit là record class khác

Audit có thể cần lưu **actorRef, action, policyDecisionRef, outcome, eventAt**, nhưng không cần full payload. Valid incident hold có thể giữ evidence scoped; không xóa hết security logs hoặc giữ toàn raw data vô thời hạn.

## 24. QA/test/CI: production-derived data phải được xử lý như copy

Một bản clone production trên developer laptop hoặc shared CI có thể **ngoài production IAM, backup policy và deletion workflow**.

| Loại test copy | Cách đánh giá |
| --- | --- |
| **Verified synthetic fixture** | Test logic bằng fake identities và nonfunctional credentials. |
| **Masked/tokenized subset** | Provenance, quality of transform, linkability và residual sensitive data. |
| **Raw production clone** | Necessity/approval/owner/restricted environment/expiry; ưu tiên loại bỏ. |
| **Notebook and screenshots** | Scan content, metadata, artifacts, access, disposal. |
| **Testcontainers volume** | Temp DB and image layers có giữ dữ liệu production-derived không? |
| **Recorded HTTP HAR** | Cookies/tokens/body and vendor exports; clean with verified method. |
| **CI report/log** | Expected/actual JSON may contain raw PII even when tests pass. |

### Quy trình test đúng

Sử dụng **hai tenants synthetic**, đại diện các classification categories, một vài record classes và **deletion/hold scenarios**. Test copies vẫn cần TTL/cleanup và network isolation; fake data nhưng credentials thật có thể gây side effects.

### Không sử dụng production full clone để “test masking”

Một mô hình an toàn hơn là dùng **approved synthetic ground truth**, hoặc scoped production-derived dataset được transform và review khi synthetic không đủ. Nêu rõ **phạm vi dữ liệu và mục đích testing**, không tự giả định masking làm mọi personal data anonymous.

## 25. SaaS, vendor và subprocessors: count phải tính onward copies

Một tích hợp SaaS có thể nhận **CSV sync, event webhooks, API payload, feature telemetry, AI prompts** và lưu backups. Các copy này thường nằm ngoài khả năng truy vấn trực tiếp của engineering.

### Những câu hỏi bắt buộc

1. Vendor nhận **field/category/tenant/purpose** nào, tần suất và khối lượng bao nhiêu?
2. Feature nào đang chạy: core service, analytics, AI add-on, support export, remote support?
3. Vendor và subprocessors ở đâu, có **cross-region processing/backup/remote access** không?
4. Có khả năng **delete, correct, export, restrict, suppress restored data** theo record class không?
5. Retention/backup/valid hold và contract obligations nào áp?
6. Có **evidence loại nào**: observed API status, provider-reported completion, attestation, independent assessment?
7. Sau offboarding còn **retained copies và authorized evidence** nào?
8. Có event-driven review khi **vendor đổi tính năng hoặc subprocessor** không?

### Provider-reported khác verified physical erasure

Không suy từ “delete request accepted” hoặc email “đã xóa” rằng tất cả media, backups, subprocessors đã bị xóa vật lý. Ghi rõ **scope, assurance grade và limitations**; trong trường hợp cần, **restriction/contract review** trong thời gian chờ.

### Copy tối thiểu là copy đúng recipient

Một vendor có thể cần **tokenized contact relay cho ticket cụ thể**, không cần full CustomerEntity. Thiết kế **field allowlist và purpose-bound access** từ source, thay vì gửi full rồi mong vendor tự xóa fields dư.

## 26. IAM, encryption và keys không thay thế yêu cầu tối giản

Một copy encrypted và access-controlled có thể vẫn là **copy thừa** nếu không có purpose. Ngược lại, một copy được giữ hợp lệ phải bảo vệ **decryption, read, export và restore permissions**.

| Kiểm soát | Production checklist |
| --- | --- |
| **IAM/service principals** | Least privilege, tenant/action/data class, JIT when needed. |
| **Read replicas** | Không cấp universal read-all vì chỉ có read-only. |
| **Object access** | Bucket/versions/private links/presigned URLs và export monitoring. |
| **KMS/decryption** | Key use grants theo copy/role/region, secret versions, key custody. |
| **Recovery rights** | Separate backup admin vs application reader; audited restore approvals. |
| **SaaS OAuth** | Purpose-scoped API grants, feature access, refresh token revocation. |
| **CI/QA** | Không có production credentials/routes/uncapped data egress. |
| **Metadata registries** | Protect copyRef/subjectRef/capability pointers khỏi unintended linkage. |

### Crypto-erasure scope

Không hủy shared KMS key để “xóa” một subject nếu key còn bảo vệ **valid held records, backup recovery chains hoặc những bản copy hợp lệ khác**. Crypto-erasure claim cần **key coverage, destruction state, alternate plaintext copies và provider constraints** được chứng minh.

### Đồng bộ quyền sau copy

Một target copy thường không giữ **row-level security** của nguồn tự động. Test actor/tenant/purpose ở **actual sink**; đừng đánh PASS chỉ vì DB source đã có RLS.

## 27. Copy deletion không phải hủy khả năng kiểm toán

Khi loại bỏ raw data copy, có thể cần giữ **metadata tối thiểu** để chứng minh quyết định và hành động trong phạm vi được duyệt.

### Metadata evidence có thể gồm

~~~text
dispositionRef
copyRef / copyVersionRef / sourceLineageRef
dataCategoryRefs / recordClassRefs (not raw values)
decisionRef / approvalRef / holdReviewRef
operationType / affectedScopeRef / expectedCountBucket
observedState / assuranceMethod / verifiedAt
providerReceiptRef / evidenceRef / reviewerRef
limitations / followUpDueAt
~~~

### Audit metadata cũng là dữ liệu cần quản trị

Opaque IDs có thể linkable; retention và quyền đọc riêng. Không lưu raw customer profile trong evidence để chứng minh xóa raw profile, và không đưa screenshot chứa secret lên dashboard project.

### “Missing proof” không đồng nghĩa “not done”

Một copy có thể đã được xóa nhưng **chưa có evidence**. Trạng thái trung thực là **UNVERIFIED/RECONCILIATION_REQUIRED**. Ngược lại, DELETE API trả HTTP 202 có thể chỉ là **accepted for async processing**, chưa chứng minh content absent.

## 28. Phân tích overlap và dedup: tránh đếm sai copies

Nhiều providers tạo nhiều physical replicas cho **một logical dataset**; một logical copy cũng có thể gồm nhiều object versions. Vì vậy metric phải định nghĩa grain.

| Grain | Ví dụ | Mục đích |
| --- | --- | --- |
| **Logical copyRef** | QA full clone | Governance necessity/owner. |
| **Physical artifact/versionRef** | S3 object version, volume snapshot | Disposition completeness. |
| **Data flowRef** | CRM → support SaaS | Recipient and purpose authorization. |
| **ConsumerRef** | BI notebook/service account | Access scope. |
| **Data category/record class** | CONTACT, INVOICE | Retention/hold/label constraints. |
| **Disposal taskRef** | Delete 100 selected object versions | Operational progress, not unique copy count. |

### Many-to-many non-additivity

Một backup chứa cả **CONTACT** và **INVOICE**. Báo cáo count by category có thể ghi 1 CONTACT + 1 INVOICE, nhưng **grand total logical copyRef=1**. Không cộng các nhóm chéo thành tổng tuyệt đối.

### Một logical copy có hàng triệu objects

Nếu chỉ đếm một logical copyRef mà không đo **physical object versions, data volume, population và scope**, có thể che rủi ro. Dashboard nên có **logical count + artifact/volume exposure + verified disposition**, mỗi phép đo ghi grain rõ.

## 29. Phân biệt snapshot count, new copies và copy exposure theo thời gian

Các chỉ số **stock** và **flow** trả lời khác nhau:

| Metric | Định nghĩa |
| --- | --- |
| **Active logical copies at T** | DISTINCT copyRef có data usable/retained tại T theo inventory. |
| **New copies in period P** | DISTINCT mới tạo trong kỳ, phân biệt retry/versions. |
| **Copies disposed in P** | DISTINCT copyRefs được xác minh disposition đúng scope trong kỳ. |
| **Unnecessary active copies at T** | DISTINCT active copies không có necessity/approval hoặc quá policy. |
| **Copy-days** | Tổng khoảng thời gian active của copies trong kỳ (tính 24h). |
| **Sensitive byte-days** | Dung lượng sensitive copy × thời gian; cần quality và version semantics. |
| **Unknown copy count** | Known gaps: artifact chưa owner/lineage/retention. |
| **Restore suppression tested rate** | Approved recovery paths đã được test against current decisions. |

### Ví dụ rõ ràng

Một copy được tạo hôm qua và xóa hôm nay có thể **không xuất hiện tại snapshot cuối kỳ**, nhưng vẫn thuộc **new copies** và **copy-days** của kỳ. Không đánh giá risk chỉ bằng snapshot.

### Không dùng byte-days để chấp thuận mọi copy

Byte-days phụ thuộc compression/dedup/provider semantics, có thể so sánh sai giữa video và database exports. Hãy xem **necessity, data sensitivity, audience, access và lifecycle** song song.

## 30. Migration, rollout và feature release có thể sinh copy mới

Một feature thêm **SaaS, AI, analytics hoặc CDC** thường tạo copy path mới. Checklist “đã tối giản bản sao” phải là **go-live gate và kiểm tra liên tục**, không phải một PDF được ký một lần.

### Release/change triggers

- New field/category, JSON nested property hoặc document upload type.
- New event schema/consumer group, CDC before-image, DLQ store.
- New Redis cache, search index, vector collection, AI evaluation trace.
- New log/APM SDK, client wiretap, support diagnostic capture.
- New vendor/subprocessor, region hoặc SaaS feature toggle.
- Schema migration/temporary staging/QA refresh.
- Change to record-class retention, hold, deletion or restore policy.
- New backup technology/cross-account replication/key model.
- New export tool, dashboard share, notebooks, offline/mobile storage.

### Before/after diff

So **data flow graph, copy count, fieldset, purpose, recipient, region, retention, access, current decision propagation** trước và sau change. Nếu copy path mới chưa có policy/owner, **BLOCK/RESTRICT_AND_REVIEW** theo risk gate, không để feature tự mở egress rồi cập nhật catalog sau.

## 31. Production acceptance gates: điều kiện để đánh “Đã tối giản bản sao”

Một bản checklist hữu ích phải có **gateRef, phạm vi, người xác minh, trạng thái, chứng cứ và xử lý khi chưa đạt**. Bên dưới là **mẫu acceptance matrix**; tổ chức cần thay thế tên role/risk policy cho phù hợp.

| Gate | Tiêu chí PASS | Khi FAIL/UNKNOWN |
| --- | --- | --- |
| **G01 – Copy discovery** | Source-to-sink graph, artifacts/versions/owners đủ theo coverage được định nghĩa | Restrict unknown sensitive flows, discovery backlog. |
| **G02 – Classification** | Effective label/record class theo actual content cho mọi copy trong scope | Restricted fallback và owner review. |
| **G03 – Purpose necessity** | Mỗi copy có approved purpose/recovery/hold justification, fieldset tối thiểu | Disable new unnecessary collection; remediation. |
| **G04 – Recipient/region** | Vendors, subprocessors, data locations và transfer policy đã review | Block unapproved egress/change. |
| **G05 – Lifecycle/retention** | Trigger, valid holds, expiry/review và per-copy disposition đã map | No blanket purge; quarantine pending decisions. |
| **G06 – Least privilege** | Read/export/restore/decrypt quyền đúng actor/tenant/purpose | Restrict grants and negative tests. |
| **G07 – Telemetry/test** | No raw payloads unnecessary, QA/CI synthetic or approved transformed | Source logging fix, restricted cleanup. |
| **G08 – Copy reconciliation** | Active logical/physical copies khớp observed/registry theo as-of | Investigate missing/duplicated/orphan artifacts. |
| **G09 – Deletion/correction** | Current decisions propagate to serving/derivatives; no-resurrection tests | Stop stale writer/replay, reconcile before serving. |
| **G10 – Backup/restore** | Recovery needs approved; backup chain valid; isolated restore respects current policy | Do not blindly delete/release backup. |
| **G11 – Vendor evidence** | Provider evidence với exact scope, timeliness và limits | Partial/attested/unknown, action owner. |
| **G12 – Closure** | Review sign-off, exceptions and limitations recorded, monitoring enabled | Do not report complete. |

### Không biến N/A thành ngoại lệ ẩn

G07 chỉ N/A cho một hệ thống **không có testing/telemetry copies** nếu thực sự đã chứng minh qua inventory; không dùng N/A khi có APM nhưng chưa kết nối được API. Mọi N/A cần **reasonRef và evidenceRef**.

### Gating theo mức rủi ro

Những gaps như **unknown external raw CONTACT egress hoặc fail cross-tenant authorization** có thể là **release blockers** theo policy, còn vendor backup có approved retention và provider-attested evidence có thể ghi **PASS_WITH_LIMITATIONS** nếu scope/authority phù hợp. Không tự quy định một ngưỡng chung cho mọi hệ thống.

## 32. Ownership và separation of duties

“Đã tối giản bản sao” cần **nhiều người xác nhận**, vì một service developer không thể tự chứng minh vendor internal backup, hold validity và decryption rights.

| Vai trò | Trách nhiệm cụ thể |
| --- | --- |
| **Product/data owner** | Necessity theo purpose, field/record populations, approved consumers. |
| **Security/privacy** | Classification, threat model, actor/recipient/cross-tenant controls, exceptions. |
| **Records/legal governance** | Retention, valid holds, deletion/correction applicability, audit obligations. |
| **Platform/DB/backup owner** | Replicas, PITR, DR requirements, encryption/restore evidence. |
| **Data engineering** | CDC, ETL staging, warehouse/read models, copied fields and sinks. |
| **SRE/observability** | Logs/APM/traces, egress/recipients, masking, lifecycle and metric coverage. |
| **App/QA owner** | Test data provenance, CI artifacts, negative tests and synthetic fixtures. |
| **Vendor/procurement owner** | SaaS feature/subprocessor/region/retention/deletion claims. |
| **Release approver/risk owner** | Accept gates, timebound exceptions, unresolved risks and follow-ups. |

### Không tự phê duyệt kết quả của mình khi rủi ro cao

Team thực hiện purge không nên là bên **duy nhất** xác nhận safe scope và valid hold. Áp dụng **approval authority và independent verification** theo risk; không mặc định developer có quyền DB admin sẽ hiểu mọi record-class requirements.

### Cấu trúc báo cáo

Mỗi gate lưu **ownerRef, reviewerRef, evidenceRefs, policyVersion, asOf, state, limitations, remediationRef, dueAt**. Số lượng reviewer/approval layers do governance xác định, không tự đặt một số người phổ quát.

## 33. KPI và công thức: tỷ lệ copy được biện minh và outstanding copies

Định nghĩa các tập hợp tại thời điểm \(T\): \(C_T\) là **active logical copies được phát hiện trong phạm vi**; \(J_T\subseteq C_T\) là copies có **necessity, owner, purpose, lifecycle được phê duyệt và đã xác minh**; \(U_T\subseteq C_T\) là copies không còn justification hoặc quá policy. Các trạng thái **UNKNOWN/UNVERIFIED** phải báo riêng.

\[
\mathrm{VerifiedJustifiedCopyCoverage}(T)=\frac{|J_T|}{|C_T|}
\]

Khi \(|C_T|=0\), tỷ lệ trên là **N/A**, không mặc định 100%. Mẫu số không thể gọi “toàn tổ chức” nếu inventory bỏ qua mobile/vendor/CI copies.

\[
\mathrm{UnnecessaryCopyCount}(T)=|\{c\in C_T:\mathrm{UnneededOrOutOfPolicy}(c,T)\}|
\]

Với \(P=[P_0,P_1)\), một chỉ số **copy-days** là:

\[
\mathrm{CopyDays}(P)=\sum_{c\in C}
\frac{\mathrm{Duration}(\mathrm{ActiveIntervals}(c)\cap P)}{24\ \mathrm{hours}}
\]

### Ví dụ định lượng

Một tập 12 copies được discover: **7 justified verified**, **2 justified but evidence stale**, **1 out-of-purpose**, **1 expired staging** và **1 unknown vendor**. Nếu định nghĩa J chỉ gồm **verified/current controls**, **justified coverage = 7/12 ≈ 58,3%**. Không được báo 9/12 là verified chỉ vì hai records có giấy approval nhưng evidence stale; một dashboard khác có thể hiển thị **9 nominally justified** như metric riêng.

### Risk breadth và denominators

Một bản raw export chứa hàng triệu CONTACT records có thể quan trọng hơn nhiều synthetic test copies. Nên hiển thị **count by sensitivity/tier/recipient, affected volume/population buckets, copy-days, unknown copies, access violations** song song với raw count. Weight nếu dùng phải có **approved risk model version** và limitations; không tự suy điểm 10 nghĩa rủi ro gấp đôi điểm 5.

## 34. YAML checklist contract: áp dụng theo service, policy và copy types

Ví dụ **policy-as-data** này minh họa cách ghi yêu cầu trước go-live; nó **không tự chạy** trong Spring Boot, Kubernetes, PostgreSQL, cloud hoặc SaaS.

~~~yaml
productionCopyMinimizationChecklist:
  contractRef: PRODUCTION_COPIES_MINIMIZED
  version: "5.0"
  serviceRef: commerce-customer-platform
  environmentRef: production
  approvalState: APPROVED
  moduleRef: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owners:
    data: product_data_owner
    security: security_privacy_reviewer
    platformBackup: platform_recovery_owner
    recordsRetention: records_governance
    integrationVendor: vendor_data_owner

  registries:
    dataInventory: ASSET_COPY_CATALOG
    lineage: SOURCE_TO_SINK_COPY_GRAPH
    fieldLabels: CLASSIFICATION_REGISTRY
    purposes: APPROVED_PROCESSING_PURPOSES
    recipients: VENDOR_AND_SUBPROCESSOR_REGISTRY
    retentionAndHolds: RECORD_LIFECYCLE_DECISION_REGISTRY
    subjectDecisions: CURRENT_DELETION_CORRECTION_LEDGER
    backupRecovery: RPO_RTO_AND_BACKUP_CHAIN_CATALOG
    access: IAM_AND_KMS_GRANT_INVENTORY
    evidence: CONTROL_ASSURANCE_REGISTRY

  enumeration:
    canonicalLogicalKey: copyRef
    physicalKey: artifactVersionRef
    requireParentLineageAndSourceGeneration: true
    requireAsOfTimestampAndInventoryVersion: true
    requireUnknownAndUndiscoveredCoverageAccounting: true
    discoverySources:
      - database_primary_read_replicas_history
      - object_versions_and_cloud_replication
      - backup_wal_pitr_and_dr
      - cdc_topics_dlq_and_retry
      - cache_cdn_mobile_storage
      - search_ocr_vector_and_ai_derivatives
      - analytics_staging_exports_and_notebooks
      - logs_traces_apm_siem_error_tracking
      - qa_ci_screenshots_and_test_snapshots
      - saas_vendors_subprocessors

  perCopyDecision:
    requirePurposeOrRecoveryOrValidHold: true
    requireDataOwnerAndRecipient: true
    requireMinimalFieldsetPopulationPrecision: true
    requireClassificationAndRecordClassMapping: true
    requireRetentionTriggerAndHoldReview: true
    requireAccessRegionAndKmsScope: true
    requireDisposalOrReassessmentTrigger: true
    noUnapprovedSecondaryUse: true
    unknownAction: RESTRICT_AND_REVIEW

  mandatoryGates:
    G01_COPY_DISCOVERY: REQUIRED
    G02_CLASSIFICATION: REQUIRED
    G03_PURPOSE_NECESSITY: REQUIRED
    G04_RECIPIENT_REGION: REQUIRED
    G05_RETENTION_HOLD: REQUIRED
    G06_LEAST_PRIVILEGE: REQUIRED
    G07_LOG_QA_CONTROLS: REQUIRED
    G08_COPY_RECONCILIATION: REQUIRED
    G09_DELETION_CORRECTION: REQUIRED
    G10_BACKUP_RESTORE: REQUIRED
    G11_VENDOR_EVIDENCE: REQUIRED_IF_APPLICABLE
    G12_REVIEW_SIGNOFF: REQUIRED

  backupAndRecovery:
    requireApprovedRecoveryObjectives: true
    prohibitBlindDeletionOfDependentBackupSegments: true
    requireRestrictedRestoreEnvironment: true
    requireCurrentSubjectDecisionReconciliationBeforeServing: true
    requireRestoreSuppressionSyntheticTests: true

  observabilityAndTests:
    forbidRawRequestResponseAndSecretLoggingByDefault: true
    requireSyntheticCanariesAcrossDiscoverableLogSinks: true
    requireTestDataProvenanceAndCleanup: true
    requirePositiveAndNegativeTenantTests: true
    requireNoResurrectionForStaleCdcAndCacheFills: true
    requireProviderAssuranceLimitations: true

  metrics:
    unit: DISTINCT_LOGICAL_COPY_REFERENCES
    includePhysicalArtifactVersionExposure: true
    zeroDenominator: NOT_APPLICABLE
    prohibitUnknownAsPass: true
    prohibitSummingManyToManyCategoryBreakdowns: true
    showCurrentEvidenceCoverageAndWatermark: true

  signoff:
    requireExplicitGateStatus: true
    requireEvidenceRefAndReviewer: true
    requireScopeOfAssuranceAndLimitations: true
    requireApprovedOwnerForRiskExceptions: true
    doNotReportAllCopiesErasedWithoutEvidence: true

  reReviewTriggers:
    - schema_or_classification_change
    - new_or_changed_vendor_subprocessor_ai_feature
    - additional_cache_cdc_index_or_log_sink
    - backup_restore_policy_or_region_change
    - retention_hold_or_deletion_rule_change
    - new_export_qa_clone_or_migration_job
    - stale_writer_or_resurrection_detected
    - new_unowned_copy_discovered
~~~

### Những điều YAML chưa làm

Các điều kiện **REQUIRED** là **expectations**, chưa tự enforce runtime. Cần **registry/source evidence, asset discovery, CI checks, release approvals, operation controls và per-copy tests**. Nên version hóa YAML và ghi effectiveDate/as-of khi policy thay đổi để không viết lại lịch sử.

## 35. JSON manifest: một bản xác nhận có thể kiểm toán

Manifest phải chứa **scope và snapshot time**, không chỉ một cờ productionDataMinimized=true. Ví dụ giả lập sau minh họa **5 logical copies** đã biết; không đại diện dữ liệu thật.

~~~json
{
  "assessmentRef": "copy-minimization-test-004",
  "serviceRef": "commerce-customer-platform",
  "scopeRef": "production-and-connected-processing",
  "asOf": "2026-11-30T09:00:00Z",
  "policyContractRef": "PRODUCTION_COPIES_MINIMIZED@5.0",
  "assetInventoryVersion": "ASSET_COPY_CATALOG@17",
  "subjectDecisionVersion": 19,
  "copyCountGrain": "DISTINCT_LOGICAL_COPY_REF",
  "knownLogicalCopies": 5,
  "unknownOrUnobservedPaths": 1,
  "copyStates": {
    "verifiedNecessary": 2,
    "retainedRestrictedWithApprovedHold": 1,
    "verifiedDisposed": 1,
    "providerAttestedWithLimitations": 1
  },
  "copies": [
    {
      "copyRef": "customer-primary",
      "copyType": "AUTHORITATIVE_SERVING",
      "purposeRef": "CUSTOMER_ACCOUNT_OPERATIONS",
      "necessityState": "VERIFIED_NECESSARY",
      "classificationRef": "CONTACT_CONFIDENTIAL",
      "ownerRef": "data-owner-opaque",
      "evidenceRef": "serving-contract-test-opaque"
    },
    {
      "copyRef": "recovery-backup-01",
      "copyType": "APPROVED_DR",
      "necessityState": "VERIFIED_NECESSARY",
      "dispositionState": "RETAIN_CONTROLLED",
      "evidenceRef": "isolated-restore-test-opaque"
    },
    {
      "copyRef": "invoice-hold-archive",
      "copyType": "RESTRICTED_ARCHIVE",
      "necessityState": "VALID_HOLD",
      "dispositionState": "RETAIN_RESTRICTED",
      "evidenceRef": "hold-review-opaque"
    },
    {
      "copyRef": "migration-staging-export",
      "copyType": "TEMPORARY_RAW_EXPORT",
      "necessityState": "UNNEEDED",
      "dispositionState": "VERIFIED_DISPOSED_IN_SCOPE",
      "evidenceRef": "object-version-check-opaque"
    },
    {
      "copyRef": "support-vendor-copy",
      "copyType": "SAAS_EXTERNAL_PROCESSOR",
      "necessityState": "REVIEWED_WITH_LIMITATIONS",
      "dispositionState": "PROVIDER_ATTESTED",
      "evidenceRef": "provider-receipt-opaque",
      "limitations": [
        "NO_DIRECT_VISIBILITY_INTO_PROVIDER_COLD_BACKUPS"
      ]
    }
  ],
  "gates": {
    "G01_COPY_DISCOVERY": "PARTIAL_VERIFICATION",
    "G02_CLASSIFICATION": "PASS_VERIFIED_IN_SCOPE",
    "G03_PURPOSE_NECESSITY": "PARTIAL_VERIFICATION",
    "G10_BACKUP_RESTORE": "PASS_VERIFIED_IN_SCOPE",
    "G11_VENDOR_EVIDENCE": "PROVIDER_ATTESTED_WITH_LIMITATIONS"
  },
  "overall": "PARTIAL_VERIFICATION",
  "reasonCode": "ONE_UNKNOWN_EXTERNAL_COPY_PATH",
  "followUpOwnerRef": "vendor-integration-owner",
  "nextReviewTriggerRef": "vendor-copy-scope-reconciliation"
}
~~~

### Khi đọc manifest

Một copy **VERIFIED_DISPOSED** có thể vẫn có entry lịch sử để chứng minh action; như vậy knownLogicalCopies=5 trong ví dụ là **các identities được đánh giá**, không phải “5 active copies tại asOf”. Không cộng copies đã dispose vào active snapshot. Các trạng thái **retained under hold** và **provider attested** phải được trình bày rõ, không gộp vào DELETED.

### Chân trang của báo cáo

Ghi **metric grain, as-of, data watermark, inventory coverage, scopes excluded, verified methods, provider limitations và reviewer**. Nếu phát hiện thêm một unknown log sink sau báo cáo, phải **reopen/restate** scope hoặc ghi version mới, không giữ PASS cũ như bằng chứng hiện trạng.

## 36. PostgreSQL: catalog logical copies, physical artifacts, decisions và evidence

Schema minh họa dưới đây chỉ chứa **governance metadata**. Nó không chứa customer payload và **không tự xóa production data**. Mô hình thực tế phải bổ sung authority/approval versioning, foreign keys sang registries, tenant/row security, immutable event history và ràng buộc concurrency phù hợp.

~~~sql
CREATE SCHEMA IF NOT EXISTS copy_minimization;

CREATE TABLE copy_minimization.assessment (
    assessment_ref           text PRIMARY KEY,
    service_ref              text NOT NULL,
    scope_ref                text NOT NULL,
    checklist_version_ref    text NOT NULL,
    inventory_version_ref    text NOT NULL,
    data_owner_ref           text NOT NULL,
    reviewer_ref             text NOT NULL,
    assessed_at              timestamptz NOT NULL,
    coverage_state           text NOT NULL,
    outcome_state            text NOT NULL
);

CREATE TABLE copy_minimization.logical_copy (
    copy_ref                 text PRIMARY KEY,
    service_ref              text NOT NULL,
    source_asset_ref         text NOT NULL,
    source_generation_ref    text NOT NULL,
    copy_type_ref            text NOT NULL,
    storage_ref              text NOT NULL,
    provider_ref             text NOT NULL,
    environment_ref          text NOT NULL,
    region_ref               text NOT NULL,
    owner_ref                text NOT NULL,
    purpose_ref              text,
    effective_label_ref      text NOT NULL,
    retention_policy_ref     text,
    access_policy_ref        text,
    first_observed_at        timestamptz NOT NULL,
    last_reconciled_at       timestamptz,
    disposed_at              timestamptz,
    current_copy_state       text NOT NULL
);

CREATE TABLE copy_minimization.physical_artifact (
    artifact_version_ref     text PRIMARY KEY,
    copy_ref                 text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    provider_object_ref      text NOT NULL,
    storage_version_ref      text NOT NULL,
    observed_at              timestamptz NOT NULL,
    artifact_state           text NOT NULL,
    disposition_evidence_ref text
);

CREATE TABLE copy_minimization.copy_lineage (
    parent_copy_ref          text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    child_copy_ref           text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    data_flow_ref            text NOT NULL,
    purpose_ref              text NOT NULL,
    recipient_ref            text NOT NULL,
    PRIMARY KEY (parent_copy_ref, child_copy_ref, data_flow_ref)
);

CREATE TABLE copy_minimization.copy_category (
    copy_ref                 text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    data_category_ref        text NOT NULL,
    record_class_ref         text NOT NULL,
    PRIMARY KEY (copy_ref, data_category_ref, record_class_ref)
);

CREATE TABLE copy_minimization.copy_decision (
    decision_ref             text PRIMARY KEY,
    copy_ref                 text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    decision_version         bigint NOT NULL,
    necessity_state          text NOT NULL,
    disposition_action_ref   text NOT NULL,
    retention_trigger_ref    text,
    hold_decision_ref        text,
    approval_ref             text NOT NULL,
    approved_by_ref          text NOT NULL,
    effective_at             timestamptz NOT NULL,
    review_due_at            timestamptz,
    UNIQUE (copy_ref, decision_version)
);

CREATE TABLE copy_minimization.copy_verification (
    verification_ref         text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES copy_minimization.copy_decision(decision_ref),
    verification_type_ref    text NOT NULL,
    method_ref               text NOT NULL,
    evidence_ref             text NOT NULL,
    assurance_state          text NOT NULL,
    verified_scope_ref       text NOT NULL,
    verified_at              timestamptz NOT NULL
);

CREATE TABLE copy_minimization.gate_result (
    assessment_ref           text NOT NULL
        REFERENCES copy_minimization.assessment(assessment_ref),
    gate_ref                 text NOT NULL,
    gate_state               text NOT NULL,
    reviewer_ref             text NOT NULL,
    evidence_ref             text,
    reason_code              text,
    verified_at              timestamptz,
    PRIMARY KEY (assessment_ref, gate_ref)
);
~~~

### Scope với mixed records

Một backup có thể chứa **nhiều record classes/holds**; bảng copy_category dùng bridge quan hệ nhiều-nhiều, nhưng production còn cần **scopeRef** để quyết định ở mức fields/records cụ thể. Không để một row hold có hiệu lực trên tất cả copies và không suy rằng một logical copy có đúng một policy.

### Không lấy current state làm historical truth

Để tái dựng báo cáo tháng trước khi copy đã bị disposed hôm nay, cần **append-only events hoặc effective-dated state transitions**. Cột current_copy_state chỉ là projection. Ví dụ schema không cung cấp đầy đủ temporal audit; production phải bổ sung.

## 37. SQL: inventory gaps, unneeded copies và missing proofs

Các truy vấn sau **read-only trên governance metadata**. Chúng không được dùng một mình để chứng minh tất cả physical copies đã bị xóa.

~~~sql
-- Snapshot logical copies đang hiện diện theo current projection.
SELECT COUNT(DISTINCT copy_ref) AS active_known_logical_copies
FROM copy_minimization.logical_copy
WHERE current_copy_state IN (
    'ACTIVE', 'RETAIN_RESTRICTED', 'QUARANTINED',
    'PENDING_DISPOSITION', 'UNKNOWN'
);

-- Copy không có owner/purpose/lifecycle đủ xác định.
SELECT
    copy_ref, copy_type_ref, storage_ref,
    owner_ref, purpose_ref, retention_policy_ref
FROM copy_minimization.logical_copy
WHERE owner_ref = 'UNKNOWN'
   OR effective_label_ref = 'UNKNOWN'
   OR purpose_ref IS NULL
   OR retention_policy_ref IS NULL;

-- Decision mới nhất theo version cho mỗi copy (chỉ current view).
WITH latest_decision AS (
    SELECT DISTINCT ON (copy_ref)
        copy_ref, decision_ref, necessity_state,
        disposition_action_ref, hold_decision_ref,
        approval_ref, review_due_at
    FROM copy_minimization.copy_decision
    ORDER BY copy_ref, decision_version DESC
)
SELECT
    c.copy_ref, c.copy_type_ref, c.current_copy_state,
    d.necessity_state, d.disposition_action_ref, d.review_due_at
FROM copy_minimization.logical_copy AS c
LEFT JOIN latest_decision AS d ON d.copy_ref = c.copy_ref
WHERE d.decision_ref IS NULL
   OR d.necessity_state IN ('UNNECESSARY', 'UNKNOWN')
   OR (d.review_due_at < :as_of
       AND c.current_copy_state <> 'VERIFIED_DISPOSED');

-- Physical artifacts chưa có đủ proof disposition.
SELECT
    a.copy_ref, a.artifact_version_ref,
    a.storage_version_ref, a.artifact_state
FROM copy_minimization.physical_artifact AS a
WHERE a.artifact_state IN (
    'UNKNOWN', 'PENDING_DISPOSITION', 'PROVIDER_ACCEPTED'
)
   OR (
     a.artifact_state = 'VERIFIED_DISPOSED'
     AND a.disposition_evidence_ref IS NULL
   );

-- Quyết định chưa có verification trong scope.
SELECT
    d.decision_ref, d.copy_ref, d.necessity_state,
    d.disposition_action_ref
FROM copy_minimization.copy_decision AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM copy_minimization.copy_verification AS v
    WHERE v.decision_ref = d.decision_ref
      AND v.assurance_state = 'VERIFIED_IN_SCOPE'
);
~~~

### Important limitation: stale decisions

Query latest_decision chỉ lấy **version lớn nhất** và không kiểm **effective time/authority/hold updates**, nên chỉ dùng làm **candidate inventory query**. Production cần **signed authoritative effective decisions at asOf**, event timeline và active hold policy; không tự purge theo kết quả này.

### Đếm group không được phép cộng mù

~~~sql
-- Một logical copy nhiều categories sẽ xuất hiện ở nhiều nhóm.
SELECT
    data_category_ref,
    COUNT(DISTINCT copy_ref) AS copies_in_category
FROM copy_minimization.copy_category
GROUP BY data_category_ref
ORDER BY copies_in_category DESC;

-- Grand total logical copyRefs là một truy vấn riêng.
SELECT COUNT(DISTINCT copy_ref) AS known_logical_copies
FROM copy_minimization.logical_copy;
~~~

### Cần thêm nguồn discovery độc lập

Nếu copy không tồn tại trong logical_copy thì các SQL trên không thấy. Reconciliation phải so **provider/infra actual inventories** với governance registry và đưa **unknown source count/coverage** lên dashboard. COUNT=0 findings không tự đồng nghĩa PASS.

## 38. Pseudocode: quyết định tối giản từng bản sao với fail-safe conditions

Logic minh họa bên dưới không tự thực thi DELETE. Nó sinh **kế hoạch được review**, sau đó còn cần exact approvals, current decision checks, action-specific verification và incident/error handling.

~~~text
function assessProductionCopies(serviceRef, actor, asOf):
    assert trustedAuthorization.canReviewCopies(actor, serviceRef)
    scope = approvedAssessmentScope(serviceRef, asOf)
    inventory = discoverAndReconcileCopies(scope)

    if inventory.hasUnobservedCriticalSink or
       inventory.hasUnknownSensitiveCopy:
        openCoverageFindings(inventory)
        doNotMarkChecklistPass()

    for copy in inventory.knownCopies:
        lineage = trustedLineageRegistry.get(copy.copyRef)
        labels = trustedClassification.currentFor(copy, asOf)
        lifecycle = trustedLifecycle.currentFor(copy, asOf)
        approvedUses = trustedPurposeRegistry.forCopy(copy, asOf)
        access = trustedAccessVerifier.forCopy(copy, asOf)
        currentSubjectDecisions = trustedSubjectLedger.forScope(copy, asOf)

        if anyMandatoryFieldUnknown(copy, lineage, labels, lifecycle):
            restrictCopyAndOpenOwnerReview(copy)
            continue

        if lifecycle.hasValidHoldForEntireReviewedScope:
            recordDecision(copy, "RETAIN_RESTRICTED_HOLD",
                           lifecycle.holdDecisionRef)
            requireRestrictedAccessVerification(copy)
            continue

        if lifecycle.hasPartialHold:
            segregateRecordClassesAndReplan(copy)
            continue

        if copy.requiredForApprovedRecovery and
           recoveryObjectivesNeedThisExactCopy(copy):
            recordDecision(copy, "RETAIN_CONTROLLED_RECOVERY")
            requireIsolatedRestoreAndCurrentDecisionReconciliation(copy)
            continue

        if approvedUses.isEmpty or
           copy.containsUnapprovedFieldsOrRecipients(approvedUses):
            recordDecision(copy, "PURGE_OR_MINIMIZE_PENDING_APPROVAL")
            restrictUnapprovedReadAndEgress(copy)
            continue

        if not access.correctlyScoped or
           not currentSubjectDecisions.propagationVerified:
            recordDecision(copy, "REMEDIATE_BEFORE_PASS")
            continue

        recordDecision(copy, "JUSTIFIED_AND_VERIFIED_IN_SCOPE")

    return checklistReportWithEvidenceAndUnknowns(inventory)
~~~

### Không để thứ tự if thay chính sách record class

Nếu một object chứa cả **held invoice** và **unneeded contact**, không coi whole object “RETAIN forever” chỉ vì có một hold. Cần **scoped segregation, approved archive và reassessment**; pure if chain ở trên là dạy logic, không giải quyết mixed row conditions.

### Đặt quality gate trước tính percentage

Chỉ tính verified justified coverage với **known active copy population** đã được định nghĩa; hiển thị **unknowns** và không gọi N/A/UNKNOWN là 0. Mọi destructive plan phải **recheck current holds/decisions ngay trước execution**, tránh race với thay đổi retention.

## 39. Java 17: pure decision model cho checklist per-copy

Mục tiêu là **tách quyết định quản trị khỏi lệnh xóa dữ liệu thật**. Java model dưới đây không truy cập database, object store, KMS hoặc SaaS; các booleans phải đến từ **trusted evidence services**, không phải request client.

~~~java
package com.example.dataprotection.copycheck;

import java.util.Objects;

enum CopyDecisionType {
    REVIEW_UNKNOWN,
    SEGREGATE_MIXED_HOLD,
    RETAIN_RESTRICTED_HOLD,
    RETAIN_RECOVERY_CONTROLLED,
    DISPOSE_ELIGIBLE_PENDING_APPROVAL,
    MINIMIZE_FIELDSET,
    REMEDIATE_ACCESS_OR_LIFECYCLE,
    VERIFIED_NECESSARY_IN_SCOPE
}

record CopyAssessmentInput(
    String copyRef,
    boolean inventoryCompleteForCopy,
    boolean classificationVerified,
    boolean lifecycleVerified,
    boolean hasPartialHold,
    boolean hasValidWholeScopeHold,
    boolean requiredForApprovedRecovery,
    boolean neededForApprovedPurpose,
    boolean fieldsMinimized,
    boolean accessVerified,
    boolean deletionAndCorrectionPropagationVerified
) {
    CopyAssessmentInput {
        Objects.requireNonNull(copyRef);
        if (copyRef.isBlank()) {
            throw new IllegalArgumentException("copyRef required");
        }
    }
}

record CopyAssessmentResult(
    String copyRef, CopyDecisionType decision
) {}

final class ProductionCopyMinimizer {
    private ProductionCopyMinimizer() {}

    static CopyAssessmentResult assess(CopyAssessmentInput input) {
        Objects.requireNonNull(input);
        CopyDecisionType outcome;

        if (!input.inventoryCompleteForCopy()
            || !input.classificationVerified()
            || !input.lifecycleVerified()) {
            outcome = CopyDecisionType.REVIEW_UNKNOWN;
        } else if (input.hasPartialHold()) {
            outcome = CopyDecisionType.SEGREGATE_MIXED_HOLD;
        } else if (input.hasValidWholeScopeHold()) {
            outcome = CopyDecisionType.RETAIN_RESTRICTED_HOLD;
        } else if (input.requiredForApprovedRecovery()) {
            outcome = CopyDecisionType.RETAIN_RECOVERY_CONTROLLED;
        } else if (!input.neededForApprovedPurpose()) {
            outcome = CopyDecisionType.DISPOSE_ELIGIBLE_PENDING_APPROVAL;
        } else if (!input.fieldsMinimized()) {
            outcome = CopyDecisionType.MINIMIZE_FIELDSET;
        } else if (!input.accessVerified()
                   || !input.deletionAndCorrectionPropagationVerified()) {
            outcome = CopyDecisionType.REMEDIATE_ACCESS_OR_LIFECYCLE;
        } else {
            outcome = CopyDecisionType.VERIFIED_NECESSARY_IN_SCOPE;
        }

        return new CopyAssessmentResult(input.copyRef(), outcome);
    }
}
~~~

### Đừng nhầm decision với approval

DISPOSE_ELIGIBLE_PENDING_APPROVAL **không thực thi xóa**. RETAIN_RECOVERY_CONTROLLED là **necessity classification**, không phải PASS nếu IAM/restore policy sai. RETAIN_RESTRICTED_HOLD cũng cần verify **scope, hold authority và restricted access** riêng trước khi ký nghiệm thu.

### Model còn thiếu gì?

Nó chưa biểu diễn **field-level holds, nested copies, actual S3 versions, vendor backup, copy lineage race, current policy version, physical destruction proof**. Production cần **scoped record-class decisions, trusted IAM, transaction/audit, explicit authorizations và provider-specific verification**.

## 40. JUnit 5: test tránh xóa nhầm, tránh giữ bản sao không cần

Các tests dùng Java model ở mục 39, xác minh **ưu tiên hold, approved DR, unknown và minimization**. Đây là ví dụ học thuật, **chưa chạy trong workspace**; PASS unit test không chứng minh production copy đã được dispose.

~~~java
package com.example.dataprotection.copycheck;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductionCopyMinimizerTest {
    private CopyAssessmentInput fixture(
        boolean known,
        boolean partialHold,
        boolean validHold,
        boolean recovery,
        boolean needed,
        boolean minimized,
        boolean access,
        boolean propagation
    ) {
        return new CopyAssessmentInput(
            "synthetic-copy-opaque-1",
            known, known, known,
            partialHold, validHold,
            recovery, needed, minimized, access, propagation
        );
    }

    @Test
    void unknownClassificationNeverAutomaticallyPurges() {
        var result = ProductionCopyMinimizer.assess(
            fixture(false, false, false, false, false, false, false, false)
        );
        assertEquals(CopyDecisionType.REVIEW_UNKNOWN, result.decision());
    }

    @Test
    void partialHoldRequiresSegregationNotBlanketDeletionOrRetention() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, true, false, false, false, false, true, true)
        );
        assertEquals(
            CopyDecisionType.SEGREGATE_MIXED_HOLD, result.decision()
        );
    }

    @Test
    void validWholeScopeHoldPreventsPurge() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, true, false, false, false, true, true)
        );
        assertEquals(
            CopyDecisionType.RETAIN_RESTRICTED_HOLD, result.decision()
        );
    }

    @Test
    void approvedRecoveryCopyIsPreservedForRestrictedRecovery() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, true, false, false, true, true)
        );
        assertEquals(
            CopyDecisionType.RETAIN_RECOVERY_CONTROLLED, result.decision()
        );
    }

    @Test
    void unneededCopyIsOnlyCandidateForApprovedDisposition() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, false, true, true, true)
        );
        assertEquals(
            CopyDecisionType.DISPOSE_ELIGIBLE_PENDING_APPROVAL,
            result.decision()
        );
    }

    @Test
    void necessaryCopyWithExcessFieldsNeedsMinimization() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, true, false, true, true)
        );
        assertEquals(CopyDecisionType.MINIMIZE_FIELDSET, result.decision());
    }

    @Test
    void missingCurrentDeletionPropagationBlocksPass() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, true, true, true, false)
        );
        assertEquals(
            CopyDecisionType.REMEDIATE_ACCESS_OR_LIFECYCLE,
            result.decision()
        );
    }

    @Test
    void necessaryMinimizedAndVerifiedCopyPassesLocalDecision() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, true, true, true, true)
        );
        assertEquals(
            CopyDecisionType.VERIFIED_NECESSARY_IN_SCOPE,
            result.decision()
        );
    }
}
~~~

### Lỗi còn phải test ngoài pure function

Test **tenant B không bị xóa khi tenant A cleanup**, copy mới được tạo giữa inventory và purge, stale hold decision, backup key shared with retained records, invalid vendor status, stale Kafka event và restore-from-before-deletion. Cần **integration/system tests với fake tenants và synthetic markers**, không chạy destructive production commands từ tài liệu.

### Không coi một copy passed là cả hệ thống passed

Danh sách copy inputs có thể thiếu **unknown log sink/SaaS feature**. Bộ tổng hợp phải kiểm **inventory completeness và gate coverage** trước khi cho overall PASS.

## 41. CI/CD gate và vận hành lại khi phát hiện copy mới

~~~mermaid
flowchart TD
  A["New release or scheduled production review"] --> B["Enumerate data flows and copies"]
  B --> C["Compare trusted inventory and observed sinks"]
  C --> D{"Unknown sensitive path or missing owner?"}
  D -->|Yes| Q["Restrict or block; assign discovery owner"]
  D -->|No| E["Classification and purpose / necessity review"]
  E --> F["Retention, hold, backup and access checks"]
  F --> G{"Excess copy or unauthorized data flow?"}
  G -->|Yes| H["Plan scoped minimization or disposition"]
  H --> I["Owner approval and safe operation"]
  I --> J["Per-copy verification and evidence"]
  G -->|No| J
  J --> K["Negative tenant, no-resurrection and isolated restore tests"]
  K --> L{"All mandatory gates and coverage met?"}
  L -->|No| Q
  L -->|Yes| M["Sign off in verified scope and note limits"]
  M --> N["Monitor new copies, versions, vendors and drift"]
  N -->|New source or policy change| B
  Q --> O["Remediate / approve restricted exception / retest"]
  O --> C
~~~

### CI và production có vai trò khác nhau

CI có thể kiểm **schema, allowed fields, banned body logging, migration manifests, known data sinks và synthetic tests**. Nhưng các copies chỉ xuất hiện trong production như **SaaS backups, cloud versions, client offline caches** cần **runtime discovery/assurance**; CI green không đủ để ký toàn bộ.

### Tạo event-driven re-review

Khi **tạo backup mới, bật AI feature, thêm topic/consumer, thay retention/hold hoặc phát hiện unknown raw export**, tự đưa assessment về **REVIEW_REQUIRED** theo policy. Không “giữ trạng thái PASS vĩnh viễn” sau khi graph thay đổi.

## 42. Ma trận kiểm thử E2E cho tiêu chí “Đã tối giản bản sao”

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Có primary DB và approved HA replica | Giữ cả hai theo recovery/availability purpose và controls. |
| Replica không còn consumer/failover role | Necessity review, không tự giữ vô hạn. |
| Backup có chain full + WAL/PITR | Không xóa mắt xích nếu phá restore. |
| Backup đã hết approved lifecycle, không hold | Scoped disposition theo provider và proof. |
| Restore backup trước khi subject deletion | Current deletion ledger applied before serving. |
| Backup có invoice held và contact eligible | Không blanket delete; scope/segregate/restrict. |
| KMS key dùng chung cho hold và backup | Không crypto-shred theo một subject. |
| Backup stored in unapproved region | Residency/access review, không đạt gate. |
| New snapshot xuất hiện sau checklist PASS | Reopen assessment/inventory. |
| S3 current object deleted, old versions remain | Physical artifact checklist chưa complete. |
| Multipart upload chưa hoàn tất chứa raw PII | Stale parts inventoried/disposed theo policy. |
| Signed URL vẫn cho download after access revoke | Capability invalidation/expiry test. |
| Data transfer tạo failed-rows CSV | Register staging copy and lifecycle. |
| ETL copy chỉ cần orderRef/status | Raw customer profile là excess fields. |
| Warehouse raw table tồn tại không purpose | Restrict/purge eligibility review. |
| Aggregate có small group một subject | Privacy inference review, không tự anonymous. |
| BI user download full customer export | New recipient/download copy cần governance. |
| Notebook retains production snapshot | Discover owner/provenance/access/disposition. |
| CDC emits full before-image | Narrow contract + retention/replay controls. |
| DLQ has raw ticket free text | Restricted copy with retention/hold, no raw logging. |
| Kafka v2 replay sau deletion decision v7 | No-resurrection, stale event rejected/quarantined. |
| Producer old system restarts after cutover | Fence old writer/identity/egress. |
| Redis caches full CustomerEntity | Replace with minimal DTO/cache purpose. |
| Redis invalidation followed by stale refill | Reconciliation blocks old content. |
| CDN caches private response publicly | Cross-tenant/access negative FAIL. |
| Browser/mobile offline data remains after logout | Review local policy/sync/capabilities and limits. |
| Search index includes identityDocumentRef without need | Field minimization and reindex. |
| Deleted ticket still appears in OCR preview | Derived-copy deletion propagation FAIL. |
| Vector chunks from restricted document | Source ACL/tenant scope/retrieval tests. |
| AI summary may reveal redacted identifier | Content/linkability and provider review. |
| APM stores full HTTP request body | Source-side logging failure despite masked UI. |
| Hibernate bind TRACE logs contactEmail | Diagnostics copy; disable/clean as approved. |
| CI JUnit report includes production PII | Test-data/CI artifact gate FAIL. |
| QA clone has production read-all role | Restrict/dispose or reviewed exception. |
| Synthetic fixture calls live production webhook | Network/effect control FAIL. |
| Vendor received fields beyond ticket purpose | Unapproved sharing; minimize/contain. |
| SaaS AI add-on creates new recipient | New data-flow assessment before enable. |
| Provider DELETE returns accepted only | Pending/attested state, not verified erased. |
| Vendor cold backups unavailable for direct inspection | Record limitations, don't claim all copies destroyed. |
| Unknown vendor processing region | BLOCKED_UNKNOWN/REVIEW_REQUIRED per risk. |
| Data owner unknown for one raw CSV | Assign owner, quarantine, no blind purge. |
| Valid legal hold scoped to one invoice | Retain only scoped evidence or governed archive. |
| Mixed backup has CONTACT and INVOICE | Classification/retention per class, no broad deletion. |
| Record retention timer incorrectly reset on migration | Trigger/version reconciliation. |
| Copy classified INTERNAL despite source IDENTITY | Label propagation FAIL. |
| Masked copy retains re-identification vault | Linkability/IAM/retention remain in scope. |
| One logical backup contains ten object versions | Count separately for logical and physical metrics. |
| One copy belongs to two categories | Category totals nonadditive, DISTINCT grand total. |
| Copy disposed yesterday remains in audit inventory | Historical identity kept; not active-at-T count. |
| Copy has approved purpose but stale control proof | Nominally justified; verified coverage not PASS. |
| New sensitive field appears in API payload | Schema classification/fieldset review trigger. |
| Schema migration creates new temporary snapshot | Copy created event + expiry/owner. |
| Developer claims no copies because SQL query empty | Independent discovery coverage still required. |
| Critical external sink not discovered | Do not sign overall PASS. |
| Tenant A cleanup deletes tenant B records | Over-deletion, incident/recovery review. |
| Subject identifier reused for new record generation | Old deletion event must not remove new record. |
| Incident evidence under valid hold | Restricted retention; not arbitrary deletion. |
| Access token remains after offboarding vendor | Revoke/negative auth test, source copy gating. |
| Stored file fully encrypted but no purpose | Still excess copy; disposition review. |
| 0 eligible copies and 0 observed flows | Rate N/A, not automatic 100%. |
| Copy newly discovered after report signed | Versioned reassessment and revised coverage. |
| CI policy YAML says PASS but SDK logs raw body | Runtime/E2E check FAIL. |
| Backup restore lacks current policy registry | Quarantine restored system before serving. |
| QA restore includes production OAuth credentials | Revoke/isolate, fail outbound network test. |

### Bốn tầng xác minh

**Contract/unit tests** kiểm field/purpose decisions; **integration** kiểm DB/store/broker/IAM; **E2E** kiểm actor/tenant/export/restore no-resurrection; **governance/vendor assurance** kiểm owner/retention/hold/evidence. Một unit test VERIFIED_NECESSARY không chứng minh mọi sink đã được scan.

### Test data phải an toàn

Sử dụng **synthetic tenant A/B, inert secrets, reserved fake domains và record-class fixtures**, không lấy raw production để kiểm việc giảm raw production copies. Kiểm cả **negative over-deletion** và **under-deletion**.

## 43. Runbook vận hành khi nghiệm thu bản sao trước go-live

### Giai đoạn A – Chuẩn bị và discovery

1. **Khóa scope/time:** service, tenants, environment, purpose, as-of, policy/catalog versions.
2. **Thu inventory:** primary, replicas, backups/WAL, CDC, caches, staging, warehouse, search/AI, QA, log/vendor, exports.
3. **Xây lineage graph:** source parent, transformations, recipients, physical object versions và access paths.
4. **Classify:** effective data categories/record classes theo actual content và linkability.
5. **Xác nhận owner/necessity:** per-copy business/purpose/DR/valid hold evidence, no generic future-use claims.

### Giai đoạn B – Đưa ra quyết định

6. **Minimize fields/populations:** narrow DTO/event contracts, cache contents, extract granularity, index fields, data sent to vendors.
7. **Check lifecycle:** retention triggers, current legal/operational holds, deletion/correction decisions và reviewed exceptions.
8. **Check backup:** RPO/RTO, recovery chain, IAM/KMS, isolated restore và current policy reconciliation.
9. **Check access:** actor/tenant/recipient/region permissions cho mỗi copy, không chỉ source DB.
10. **Plan scoped disposal:** no-purpose copies có owner, approval, exact versions, rollback impact và expected evidence.

### Giai đoạn C – Hành động và proof

11. **Stop unnecessary future collection** (full payload logs, old CDC producer, excess vendor sync).
12. **Restrict risky active copies**, disable broad reads/export, revoke unneeded credentials.
13. **Execute approved actions** cho exact eligible copies, giữ valid hold/recovery assets có kiểm soát.
14. **Verify copies** theo effective-read probes, object version inventories, DLQ/index checks, vendor receipts/assurance.
15. **Run synthetic E2E** cho cross-tenant, correction/deletion no-resurrection, backup restore và logging canary.

### Giai đoạn D – Chốt và vận hành liên tục

16. **Calculate metrics** với defined grain/denominator/unknowns.
17. **Review G01–G12**, nêu PASS/PARTIAL/FAIL/N/A và source/evidence freshness.
18. **Assign outstanding owners** và timebound remediation review; không dùng count nhỏ để che high-risk copy.
19. **Sign off đúng phạm vi** với risk/data/records/platform approvers thích hợp.
20. **Watch for drift:** new SaaS AI feature, copy versions, backup job changes, schema change, revoked rights restored, stale CDC replay.

### Khi không thể quan sát một bản sao

Đánh dấu **PROVIDER_ATTESTED/PARTIAL/UNKNOWN** với **what was tested, what was not tested, who owns next step**. Không gộp kết quả không xác minh vào **VERIFIED_DISPOSED**.

## 44. Xử lý khi phát hiện bản sao thừa hoặc đã để lộ dữ liệu

Một **unnecessary copy** chưa chắc là sự cố thông báo, nhưng **raw IDENTITY export ở vendor ngoài scope, API key log ra APM hoặc cross-tenant cache leak** có thể cần incident/security/privacy triage.

### Quy trình ứng phó

1. **Classify finding:** copy excess fields, unauthorized purpose, expired retention, data leak, valid hold conflict, unknown provider.
2. **Contain active exposure:** stop collection/export, restrict IAM/links/network; không xóa evidence có hold một cách mù.
3. **Establish scope:** source/derivatives/recipient/region/tenant/fieldset/version, current data classifications.
4. **Credential handling:** rotate/revoke exposed secrets, review sessions/keys và unauthorized use.
5. **Retention and legal review:** xác định eligible purge, required archives, incident evidence, recipient duties và obligations liên quan.
6. **Per-copy action:** stop source logging, minimize target fields, purge eligible artifacts or restrict retained data.
7. **Verify:** negative read/authorization, object versions, provider status/attestation, no-resurrection and current decisions.
8. **Report limitations:** unknown vendor backup, external downloaded copies, provider-owned evidence gaps.
9. **Correct root cause:** DTO full serialization, automatic full profile sync, overly broad IAM, missing TTL.
10. **Reassess checklist:** update inventory version, gates, evidence and next review; retain historical findings truthfully.

### Không tự gọi cleanup là incident closed

Một DELETE response không chứng minh all copies physically erased; provider may still hold lawful backup. Việc incident classification, notification hoặc reporting timeline phụ thuộc **facts, governance và applicable requirements**, không tự đặt số ngày chung.

### Chứng cứ phải tối thiểu

Lưu **findingRef, copyRef, dataCategory, decision, scope, verification, recipientRef, time, limitations** thay vì dán raw PII vào ticket. Restricted evidence phải có access/audit/retention tương ứng.

## 45. Tình huống thực hành: go-live kiểm tra dữ liệu customer có quá nhiều bản sao

Một doanh nghiệp triển khai hệ thống **commerce-customer-platform** với Spring Boot, PostgreSQL, Redis, Kafka/CDC, Elasticsearch-compatible search, warehouse, managed observability và support SaaS. Đội platform tuyên bố **“đã tối giản bản sao”** vì database chính không chứa field thừa. Team data protection muốn kiểm toàn bộ **copy graph**, những nơi dữ liệu có thể được đọc/restore và những cách lưu giữ được phê duyệt.

### Phạm vi và nguồn dữ liệu giả lập

~~~text
Domain:
  customer:
    tenantRef, customerRef, contactEmail, contactPhone,
    shippingAddress, identityDocumentRef, preferences
  order:
    tenantRef, orderRef, orderStatus, deliveryRegion
  invoice:
    tenantRef, invoiceRef, financialEvidence

Approved needs:
  customer SoR: purpose-scoped account data
  order status API: orderRef, orderStatus, ETA bucket
  support SaaS: approved ticket-scoped contact relay
  warehouse: day/region aggregates, no raw contact
  high availability: primary and read replica
  disaster recovery: approved backup and WAL chain
  hold: restricted invoice case evidence

Constraints:
  record class / retention / legal hold are separate decisions
  subject A contact deletion decision D(v7) is current
  tenant B must not be affected by tenant A cleanup
  vendor internal backup cannot be directly inspected
~~~

### Inventory tại thời điểm T

Tổng cộng **14 canonical logical copy identities** đã ghi nhận. Trong đó **13 đang active hoặc retained**, một bản **đã verified disposed** và còn **một đường AI chưa có copyRef** được phát hiện ngoài inventory.

| Ref | Copy type/nội dung | Trạng thái tại T | Necessity và chất lượng chứng cứ |
| --- | --- | --- | --- |
| **A** | Customer primary DB | ACTIVE | **Verified necessary**: serving đúng purpose/fields và quyền. |
| **B** | HA/read replica | ACTIVE | **Verified necessary**: approved HA + access. |
| **C** | Encrypted DR base backup | RETAINED | **Verified necessary**: approved recovery chain + isolated test. |
| **D** | WAL/PITR chain | RETAINED | **Verified necessary**: phụ thuộc vào C, restricted restore. |
| **E** | Restricted invoice hold archive | RETAINED | **Verified necessary**: scoped valid hold + restricted IAM. |
| **F** | Redis cache full CustomerEntity | ACTIVE | **Excess fields**: status UI chỉ cần limited DTO. |
| **G** | Search index full profile | ACTIVE | **Excess fields**: lookup không cần identityDocumentRef. |
| **H** | CDC topic full before-image | ACTIVE | **Excess fields**: consumer chỉ cần order/status refs. |
| **I** | APM raw HTTP request logs | ACTIVE | **Unnecessary raw payload copy**; no approved debug purpose. |
| **J** | Migration CSV staging export | ACTIVE | **Expired temporary raw copy**; no hold/rollback need. |
| **K** | QA full production-derived clone | ACTIVE | **Unapproved test copy**; test có thể synthetic. |
| **L** | Support SaaS copy | ACTIVE | **Nominally justified**, vendor provides attestation only, backup/AI scope unverified. |
| **M** | Warehouse day/region aggregate | ACTIVE | **Verified necessary**, privacy review and access pass. |
| **N** | Older migration snapshot | VERIFIED_DISPOSED | Historical entry có verification; không active tại T. |

### Đường phát hiện bổ sung

**O: managed AI support-summary feature** có thể gửi **ticket content** tới một new subprocessor; không có copyRef, processing region, retention hay assurance. **O không thuộc 14 registered identities**, nhưng là **critical discovery gap** cần owner và có thể là unapproved data flow nếu thực tế đang hoạt động.

### Những tranh luận của team

1. SRE muốn xóa cả **C và D** để giảm số copy về mức thấp nhất, dù DR policy vẫn cần.
2. Engineering muốn giữ **F, G, H** nguyên raw schema vì “chạy tốt hơn”.
3. QA nói copy K nằm ở test environment nên không tính.
4. Security thấy raw logs I đã được masked trên APM dashboard nên cho PASS.
5. Data owner muốn dùng **invoice valid hold E** để giữ cả legacy customer dataset.
6. Vendor L trả email “data protected” nhưng không chứng minh feature AI/backups.
7. App team nói N đã disposed nhưng muốn cộng nó vào số active vì vẫn trong registry.
8. Một developer đề xuất xóa contacts tenant A trong **C/D physical backup** ngay, bất kể chain dependency.
9. Release manager muốn ký PASS vì không thấy SQL rows của O.
10. Data subject deletion D(v7) chưa được test với old CDC replay và isolated restore.

### Nhiệm vụ dành cho người học

1. Xác định **count grain**, inventory scope và trạng thái nào được đưa vào active-at-T.
2. Tính **known active/retained count**, số registered disposed và số unknown paths.
3. Tính **verified justified copy coverage** trên active known population.
4. Phân biệt **nominally justified nhưng provider-attested-only** và **verified necessary**.
5. Đếm **unnecessary/excess copies** và phân loại **purge eligible** so với **minimize fieldset**.
6. Giải thích vì sao **C/D không được xóa tùy ý**, và E phải giữ đúng scoped hold.
7. Đề xuất **Redis/cache DTO, search index allowlist, CDC event contract** để giảm sensitive fields.
8. Đưa ra cách xử lý **I raw APM, J CSV và K QA clone** cả future collection và existing copies.
9. Thiết kế **vendor/AI review** cho L/O và cách ghi assurance limitations.
10. Kiểm quyền **actor/tenant/recipient/export/KMS** trên từng bản sao, không chỉ primary.
11. Tạo **JSON assessment manifest và G01–G12 gate states**.
12. Viết SQL/metric queries để phát hiện **physical artifact versions, no-owner copies, stale/absent decisions**.
13. Thiết kế **no-resurrection tests** cho D(v7) với CDC replay, cache refill và isolated backup restore.
14. Mô tả **anti-over-deletion test** giữ nguyên tenant B và invoice held records.
15. Nêu **những phần không thể tuyên bố physical deletion verified** khi provider không cung cấp direct proof.
16. Trình bày **kế hoạch remediation có thứ tự**, người sở hữu, proof và điều kiện tái nghiệm thu.

## 46. Hướng giải chi tiết và các con số phải khớp

### Bước 1 – Xác định mẫu số đúng

**Registered logical identities = 14** (A–N), trong đó **N = VERIFIED_DISPOSED**, còn **known active/retained = 13** (A–M). **O = một unknown external AI path** chưa có copyRef, không được tính là “zero risk”; nó nằm ngoài observed denominator nhưng làm **coverage chưa đầy đủ**.

### Bước 2 – Chia từng nhóm

| Nhóm | CopyRefs | Số lượng |
| --- | --- | ---: |
| **Verified justified/necessary** | A, B, C, D, E, M | **6** |
| **Nominally justified, evidence insufficient** | L | **1** |
| **Unnecessary hoặc excess fields** | F, G, H, I, J, K | **6** |
| **Registered but verified disposed** | N | **1**, không tính active |
| **Unknown external data-flow path** | O | **1 discovered gap**, chưa vào active known |

**Kiểm tổng active:** 6 + 1 + 6 = **13**. **Kiểm registry:** 13 active/retained + 1 disposed = **14**. Unknown O **không làm số active=14** cho đến khi được xác minh, cấp canonical identity và trạng thái.

### Bước 3 – Tính metric và giới hạn

\[
\mathrm{VerifiedJustifiedCopyCoverage}
=\frac{6}{13}\approx 0.4615=46.15\%
\]

**Nominally justified = 7/13 ≈ 53,85%** nếu tính L với một trạng thái **đã có justification nhưng thiếu proof**; đây là **metric riêng**, không được đổi nhãn thành verified. **Known unnecessary/excess = 6/13 ≈ 46,15%**. Tỷ lệ chỉ áp dụng **13 known active/retained copies**, không phải tất cả physical copies trên mọi vendor.

### Bước 4 – Phương án cho nhóm được giữ

- **A**: phục vụ account operations đúng field/purpose, verify authorization và subject lifecycle.
- **B**: giữ HA/read scale theo objective; không trao read-all ngoài purpose, kiểm region/failover.
- **C/D**: giữ approved DR backup/WAL chain, review retention/KMS/decrypt grants, test isolated restore áp **current D(v7)** trước serving; không tự xóa WAL tùy ý.
- **E**: giữ **invoice record class** đúng valid hold, restrict access, không mở rộng hold sang toàn CONTACT dataset.
- **M**: duy trì aggregate có approved analytics purpose, re-identification/aggregation controls và lineage.

### Bước 5 – Phương án cho excess but still needed functions

- **F Redis**: thay full CustomerEntity bằng **orderRef/status/ETA** cache DTO đúng UI, TTL/tenant scope và stale-fill tests.
- **G search**: chỉ index **allowlisted fields**; reindex/rebuild, kiểm old index aliases/segments/previews, deletion/correction propagation.
- **H CDC**: thay raw before-image bằng **minimal event contract** theo consumer, tách DLQ history và xử lý stored historical data theo retention/hold. Kiểm stale producer/replay v2 sau D(v7).

Các copy F/G/H **có thể tiếp tục tồn tại như logical copies sau remediation**, nhưng với nội dung tối thiểu hơn; không yêu cầu xóa chúng chỉ để giảm copy count.

### Bước 6 – Phương án cho copies không còn cần

- **I APM**: stop raw request body collection at source, map index/collector/backups/provider; review current logs/valid holds, dispose eligible copies và test synthetic canary.
- **J CSV**: kiểm object versions/region/recipient và no-hold/rollback requirements, approved scoped purge và proof.
- **K QA**: ngừng refresh từ production; thay bằng synthetic fixtures hoặc masked subset nếu đã review, restrict clone hiện tại và dispose theo plan, kiểm CI screenshots/volumes.

### Bước 7 – L/O không thể đóng chỉ bằng email của vendor

**L** có business justification nhưng provider evidence chưa chứng minh **AI add-on/onward backup/region**. Ghi **PROVIDER_ATTESTED_WITH_LIMITATIONS / REVIEW_REQUIRED**. **O** chưa có canonical ref; cần **discover exact vendor feature/recipient/purpose/field/region**, chặn unapproved raw sharing theo policy trước khi ký PASS.

### Bước 8 – Kế hoạch kiểm thử

Seed **synthetic tenant A/B** với contact v1; apply current deletion D(v7); thử **Kafka old event v2, Redis stale fill, search refresh, recovery snapshot restore** ở môi trường cô lập. Verify **old contact không xuất qua allowed API/BI/SaaS paths**, tenant B và held invoices vẫn nguyên. Không sao chép raw production data để tạo test.

### Bước 9 – Trạng thái checklist tại T

**Overall = FAIL_EXCESS_COPY + BLOCKED_UNKNOWN_INVENTORY / PARTIAL_VERIFICATION**, tùy cách tổ chức hiển thị nhiều nguyên nhân. Không thể đánh overall PASS vì **F/G/H excess, I/J/K unneeded, L thiếu verification và O unknown**, dù A/B/C/D/E/M đã đạt. Mỗi gate cần findingRef/owner/expected remediation/evidence và recheck.

### Bước 10 – Ví dụ mục tiêu sau remediation

Nếu **I, J, K** được verified disposed, **F, G, H** được verified minimized và vẫn cần cho serving, **O đã được xác minh rồi xử lý theo policy**, còn **L có evidence phù hợp**, thì known active population có thể còn **10** (A–H, L, M); **10/10 justified verified trong scope** là kết quả có thể báo **nếu mọi gate, inventory và negative tests thực sự PASS**. Đây là **scenario giả định**, không phải kết luận từ dữ liệu tại T.

### Bước 11 – Không nhầm “ít hơn” với “tốt hơn” tuyệt đối

Giữ **C/D** có thể làm copy count cao hơn nhưng bảo vệ recovery; giảm **fields/recipients/ttl/access** của F/G/H có thể giảm rủi ro mạnh dù count không đổi. Báo cáo nên có **unnecessary copies, breadth of sensitive fields, high-risk external recipients, retention/hold coverage, restore suppression, provider limitations**.

## 47. Anti-pattern khi xác nhận “Đã tối giản bản sao”

| Anti-pattern | Vì sao checklist bị sai | Cách thay thế |
| --- | --- | --- |
| Chỉ đếm bảng ở primary DB | Bỏ qua log, cache, QA, backup, vendor | Source-to-sink copy graph. |
| Coi ít copies luôn tốt | Có thể phá DR/availability/hold | Necessity theo failure domain và policy. |
| Coi nhiều copies luôn cần | Debug/migration copy thừa được hợp thức hóa | Per-copy purpose and review. |
| Đếm 1 object key như 1 physical copy | Object version/replica/multipart còn | Logical + physical grain. |
| Đếm mọi backup segment như logical DB copy khác | Thổi count và phá hiểu biết chain | Backup chain semantics and artifact-level exposure. |
| Cộng COUNT category làm total | Một copy chứa nhiều categories | DISTINCT canonical copyRef. |
| Cộng N disposed vào active | Historical identities không còn hiện diện | Effective-time active snapshot. |
| Không phân biệt created vs active | Temporary copy không nằm snapshot vẫn đã tồn tại | Stock + flow + copy-days. |
| Unknown paths coi như không tồn tại | Inventory coverage thấp | UNKNOWN và discovery owner. |
| SQL query trả 0 gọi PASS | Không bao phủ external SaaS/caches | Independent discovery + actual probes. |
| Classification theo tên folder tmp/dev | Content vẫn chứa personal data | Effective label theo actual content. |
| Mask một trường rồi coi entire copy anonymous | Linkability/vault/free text | Transform risk assessment and classification. |
| Encrypt full dataset là đã tối giản | Fields và purpose có thể không cần | Minimize collection, not only encrypt. |
| Read-only replica là vô hại | Bulk export vẫn có thể xảy ra | Actor/tenant/recipient access review. |
| Chỉ kiểm admin access source | Target copies có ACL khác | Sink-specific negative authorization tests. |
| Dùng một retention period cho mọi copy | Record classes/purposes/holds khác | Lifecycle decisions by class/scope. |
| Reset retention trigger khi migration | Kéo dài lưu không có cơ sở | Preserve original trigger/provenance. |
| Copy phục hồi hợp lệ thì dùng cho analytics | Recovery không cấp secondary use | Restricted backup access and purpose. |
| Xóa WAL để giảm count | Phá chain recovery | Approved backup maintenance design. |
| Crypto-shred shared KMS key cho một subject | Phá held evidence và other backups | Key-to-asset dependency validation. |
| Backup có bytes cũ nên xóa ngay bất kể hold | Over-deletion/DR failure | Retention-aware restricted backup. |
| Cứ có hold thì giữ toàn customer DB mãi | Scope creep và excess data | Record-class/subject segregation. |
| Restore rồi phục vụ ngay dữ liệu cũ | Resurrection of deleted/corrected records | Isolated restore + current policy reconciliation. |
| Cache invalidated một lần là đủ | Stale writer có thể refill old data | Version-aware write/serving gate. |
| Search alias đổi là old index sạch | Old segments/previews vẫn tồn tại | Derived copy lifecycle verification. |
| Embedding tự được coi anonymous | Semantic/linkability risks | Source ACL and risk review. |
| CDC tombstone nghĩa history bị xóa | DLQ/broker segments/backups còn | Broker lifecycle/retention/replay tests. |
| Event schema publish full entity cho mọi consumer | Nhiều recipients nhận fields không cần | Consumer-specific projection. |
| Redact log ở dashboard là tối giản | Raw bytes đã vào collector/APM | Source-side no-body logging. |
| QA production clone không tính | Test environment cũng là copy | Synthetic/test provenance and cleanup. |
| CI screenshot không tính là dữ liệu | Có thể có PII/token | Artifact inventory and restricted lifecycle. |
| Vendor có DPA nên được nhận full profile | DPA không thay necessity/feature scopes | Minimal field contracts and recipient review. |
| Provider báo xóa là all bytes gone | Internal backups/subprocessors chưa quan sát | Evidence grade/limitations. |
| Tắt OAuth là vendor đã mất dữ liệu | Ingested records có thể còn | Offboarding/disposition process. |
| AI summary là sản phẩm mới không phải copy | Có thể chứa raw personal data | Derivative lineage/retention/recipient. |
| Tạo bản backup để test deletion | Có thể tạo thêm raw production copy | Synthetic isolated recovery fixtures. |
| Copy đã xóa nhưng không lưu evidence | Không thể audit outcome | Minimal metadata/evidenceRef. |
| Giữ raw payload trong evidence để proof deletion | Tạo một bản sao raw nữa | Scoped evidence without raw content. |
| N/A cho sink không kiểm được | Che unknown risk | N/A only with justified nonapplicability. |
| 100% tasks closed là 100% copies sạch | Task coverage khác asset discovery | Denominator/unknowns/per-copy proof. |
| One verification from last year là current | SDK/policy/feature đã đổi | Time/version-bounded assurance. |
| Signed URL hết hạn sẽ xóa downloaded bytes | Copies outside control còn | Scope-limited proof and recipient policy. |
| Có copy được approved nhưng fieldset không review | Approval rộng tạo dư thừa | Data-field necessity and transform tests. |
| Dùng raw emails làm copy IDs/metric labels | Registry/metrics tạo PII copies | Opaque refs and protected mapping. |
| Công bố vendor/tenant slice rất nhỏ | Inference/disclosure | Restricted dashboard and aggregation. |
| Ký một lần rồi không kiểm lại | Release/feature tạo copy mới | Event-driven reassessment and drift monitoring. |
| Tự tạo exception để vượt mandatory gate | Governance/authority bị bypass | Timebound authorized review, no retrospective cover. |
| Purge tất cả khi không rõ owner | Có thể xóa valid hold/record | Quarantine, assign owner and decide. |
| Giữ tất cả khi không rõ owner | Có thể để raw PII vô hạn | Restrict, discover, set review trigger. |
| Gọi outcome VERIFIED khi chỉ có HTTP 202 | Async delete chưa hoàn tất | Follow provider state and scope proof. |
| Tối ưu count bằng thay model định nghĩa | KPI đẹp giả do denominator drift | Version metric contract/restate history. |
| Không test actor tenant B sau cleanup tenant A | Over-deletion/cross-tenant bugs | Negative and positive tenant fixtures. |
| Coi failure không xảy ra nếu canary scan clean | Có thể thiếu sinks/test paths | Data quality and coverage states. |

### Quy tắc khi phát hiện một anti-pattern

Không chỉ viết “xóa bản sao” vào backlog. Ghi **copyRef, data category, purpose/recipient, risk, retention/hold impact, action proposed, actor authorization, evidence requirement và owner**. Một copy quan trọng nhưng **chứa fields dư** có thể cần **rebuild minimal projection**, không phải xóa toàn bộ.

## 48. Checklist cuối cùng: có thể ký production “Đã tối giản bản sao” chưa?

### A. Phạm vi, inventory và lineage

- Tôi xác định rõ **assessmentRef, serviceRef, tenant/environment, as-of, data/policy versions**?
- Tôi biết authoritative **source of record** cho từng domain/record class?
- Tôi đã lập **copy graph** từ source tới replica, backup, CDC, cache, search, warehouse, logs, QA và vendors?
- Tôi có **stable logical copyRef** và physical artifact version identities?
- Tôi có owner và **discovery method/evidence** cho từng path?
- Tôi đã tìm các **hidden copies**: failed-row CSV, object versions, notebook, mobile offline, CI screenshot, error tracker?
- Tôi phân biệt **known/observed, provider-reported, partial và unknown**?
- Tôi không coi query không thấy records là physical deletion proof?
- Tôi không tự cộng các subgroup many-to-many làm grand total?
- Tôi dùng **as-of time**, phân biệt historical disposed records với active snapshot?

### B. Classification và mục đích tối thiểu

- Mọi copy có **effective classification theo actual content**, không theo tên folder?
- Tôi biết **nested JSON/free text/images/OCR/embeddings** còn sensitive data?
- Tôi đã review **purpose, necessity, fieldset, population, precision và recipient** của từng copy?
- Tôi loại bỏ **fields không cần ở source-side projection** trước khi tạo copy?
- Tôi đã xem **consumer-specific DTO/event/cache/index/warehouse outputs**?
- Tôi không tự coi encryption/masking/aggregation là anonymization?
- Tôi xác minh transform có **provenance, mapping/key linkability**?
- Tôi không giữ dataset vì mục đích mơ hồ “có thể hữu ích sau này”?
- Tôi kiểm **new fields/schema changes** không làm copy lộ PII ngoài scope?

### C. Hạ tầng, backup, DR và migration

- Tôi xác nhận **HA/read replicas** cần thiết theo availability/recovery objectives?
- Tôi kiểm đúng **backup base/incremental/WAL/PITR chain dependencies**?
- Tôi có **restore test trong môi trường cô lập**, theo current policies?
- Tôi không hủy **key/shared backup** gây mất valid held records?
- Tôi có backup expiry/review, storage region, KMS/restore IAM và copy lineage?
- Tôi đã dọn **migration staging, temporary snapshots, failed rows và old connectors** theo approved dispositions?
- Tôi test **old CDC producer/replay** không hồi sinh dữ liệu đã xóa?
- Tôi phân biệt **restricted recovery copy** với ordinary serving/analytics copy?
- Tôi có lifecycle cho **object versions, replicas, multipart parts và signed URLs**?

### D. Cache, logs, analytics, test và third parties

- Redis/cache chỉ chứa **purpose-bound fieldsets** với TTL/tenant authorization đúng?
- Browser/CDN/mobile paths có cache controls, invalidation và limitations?
- Search/OCR/vector/AI copies có **lineage, ACL và deletion propagation**?
- Logs/APM/SIEM không copy **full payload/bind values/secrets** theo mặc định?
- QA/CI datasets có **synthetic hoặc reviewed masking provenance**, expiry/cleanup?
- Warehouse/staging/raw layer không chứa **unnecessary personal fields** ngoài purpose?
- BI exports/notebooks có **recipient/retention/access controls**?
- Support SaaS/vendors/subprocessors có **approved fields, region, feature, deletion and retention**?
- Tôi phân biệt **vendor attestation** với trực tiếp verify physical erasure?
- Tôi có review **new AI features** và prompts/tool/context output retention?

### E. Retention, holds, rights và destructive safety

- Tôi có **record-class retention triggers**, không tự reset khi tạo copy?
- Valid holds được áp **đúng scope**, không giữ toàn database vô hạn?
- Subject deletion/correction decisions đã đi tới **serving/derived copies** phù hợp?
- Tôi có test **stale cache/CDC/backup restore** theo decision version?
- Tôi có **negative test** bảo vệ tenant/record classes khác khỏi over-deletion?
- Mọi purge/disable/revoke action được **approved đúng quyền, exact target và version**?
- Tôi xác minh **actual state** thay vì chỉ nhận API accepted/queued?
- Evidence metadata có **classification, IAM và retention** riêng?
- Tôi có các trạng thái **RETAIN_RESTRICTED, VERIFIED_DISPOSED, ATTESTED, UNKNOWN** tách biệt?
- Không ai tuyên bố “all bytes gone” vượt khỏi coverage chứng cứ?

### F. Go-live và vận hành tiếp diễn

- G01–G12 có **PASS/PARTIAL/FAIL/N/A có lý do**, owner và evidenceRef?
- Tôi biết **logical count vs physical artifact count** và denominators chính xác?
- Tôi báo **verified justified coverage, unnecessary count, outstanding copies, unknown paths**?
- Tôi có high-risk external recipients, evidence freshness/assurance grade trong dashboard?
- Nghiệm thu được ký theo **scope/time/version**, không phải trạng thái vĩnh viễn?
- Tôi có alert cho **new copy, retention expiry, unknown recipient, stale publisher, restore drift**?
- Nếu một control quan trọng FAIL, tôi biết cách **restrict/contain/review** thay vì “tick PASS”?
- Tôi có remediation owner, target, evidence acceptance criteria và re-test plan?
- Tôi chỉ dùng **synthetic canary/test data**, không tạo raw PII copies để kiểm dữ liệu đã tối giản?
- Tôi có thể giải thích **vì sao một approved backup vẫn còn**, nhưng một raw CSV export phải được xử lý?

### Bốn artifact bắt buộc cho nghiệm thu

1. **Copy inventory và source-to-sink graph:** stable copyRef, artifact versions, labels, purpose, owners, recipients, regions và discovery gaps.
2. **Per-copy decision ledger:** necessity/backup/hold/retention/correction/deletion decisions, approval versions, action and risk/limitations.
3. **Verified test/evidence package:** SQL metadata queries, synthetic E2E and negative tenant tests, IAM/restore/replay probes, vendor evidence with scope.
4. **Signed production report and monitoring:** 12 gate states, as-of, denominator, known/unknown copy counts, remediation owners, next review/change triggers.

Thiếu **(1)** không biết có bao nhiêu copies; thiếu **(2)** không biết copies nào cần giữ; thiếu **(3)** không thể phân biệt giấy approval với runtime controls; thiếu **(4)** kết luận sẽ nhanh chóng lỗi thời khi sản phẩm thay đổi.

### Kết quả học tập mong đợi

Người học có thể **xây checklist production cho việc tối giản bản sao** theo cách kiểm toán được, không nhầm “ít bản” với “đúng chính sách”; thiết kế **source/copy/derivative graph, per-copy necessity and lifecycle decisions, classification và purpose-limited fields, retention/valid hold, backup/DR reliability, deletion/no-resurrection tests**; sử dụng **YAML policy, JSON manifest, SQL governance queries, Java/JUnit, Mermaid, ma trận E2E, metrics, runbook và case study** để ghi nhận **PASS/FAIL/UNKNOWN cùng evidence limitations**.

**Kết luận:** **Đã tối giản bản sao** chỉ là kết luận có giá trị khi **những bản sao phục vụ mục đích, recovery hoặc nghĩa vụ hợp lệ được giữ đúng phạm vi và kiểm soát**, những bản không cần được **ngừng thu thập, thu hẹp hoặc xử lý theo chính sách**, và việc xác minh bao phủ **các hệ thống nguồn, bản dẫn xuất, logs, backup, QA, vendor và quyền truy cập**. Một báo cáo production đáng tin phải nói rõ **đã kiểm gì, còn unknown gì, giữ gì và vì sao, xóa gì với bằng chứng nào, ai chịu trách nhiệm và khi nào phải kiểm lại**.
