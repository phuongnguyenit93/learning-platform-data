# Đã áp control theo label

Trong chương **Checklist production**, bài **Đã áp control theo label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** hướng dẫn kiểm tra một tuyên bố quan trọng trước khi đưa hệ thống vào vận hành: **mọi nhãn dữ liệu có liên quan đã được biến thành các kiểm soát bảo vệ phù hợp, được thực thi tại đúng ranh giới xử lý và có bằng chứng kiểm chứng hiệu lực**. Checklist không chỉ trả lời “dataset đã được gắn Confidential/Restricted chưa?” mà phải trả lời “người dùng, ứng dụng, đối tác, batch job, hệ AI và hệ thống sao lưu **thực sự có thể làm gì** với dữ liệu, theo mục đích nào, trong thời hạn nào và khi lỗi thì có đường rò nào không?”.

Phạm vi module là *thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời*. Vì vậy, checklist production phải bao trùm **data inventory và label provenance, collection, field-level access, processing, sharing, API/export, telemetry, development/test, derived/AI data, retention/deletion, backups, legal holds, restore và external copies**. Nếu một control quan trọng chưa kiểm được ở bất kỳ ranh giới nào, không được tự gọi “đã áp control theo label” cho toàn bộ hệ thống.

**Ví dụ xuyên suốt:** Order Service (Spring Boot) lưu orderRef, deliveryStatus, estimatedDeliveryAt, recipientPhone, paymentCredentialRef, supportNote; một status API chỉ phục vụ khách xem tiến độ, còn courier/payment/support services cần một số fields khác theo nhiệm vụ. Catalog đánh dấu phone là Confidential, payment reference là Restricted, free-text supportNote chưa được phân loại rõ. Release có thể đạt điều kiện production **chỉ khi** phía server áp quyền đúng actor/tenant/action, trả output fields hợp mục đích, không để raw qua logs/event/export/AI ngoài scope, và bảo toàn retention/hold/restore trên các bản sao.

> **Nguyên tắc go/no-go:** **Label là đầu vào của quyết định, không phải control.** Trạng thái VERIFIED chỉ hợp lệ khi xác định rõ **asset/field/record/copy, classification state/provenance, actor, purpose, action, recipient, policy version, PEP triển khai, effective access, test coverage, data lifecycle và residual risk**. Một review passed ở API success path không chứng minh exporter, Kafka, APM, backup hoặc RAG cũng đã được bảo vệ.

Các mức nhãn, vai trò, SLA, tần suất, mã lỗi, thresholds và code trong bài đều là **minh họa phục vụ học tập**; không tự đặt yêu cầu pháp lý hoặc tiêu chuẩn ngành cho mọi tổ chức. Owner có thẩm quyền phải xác nhận legal/contract conditions và risk appetite cụ thể. Biến **SPECIAL_NOTE** được giao rỗng nên không suy thêm chỉ thị.

## 1. Mục tiêu học tập và định nghĩa Done

Sau bài, người học có thể:

1. Diễn đạt **production-ready label enforcement** bằng acceptance criteria quan sát được, không chỉ một checkbox.
2. Tạo checklist gắn **trusted data label** với chính sách, purpose/actor/action/recipient, PEP và evidence của từng boundary.
3. Phân biệt các trạng thái **DISCOVERED, LABELED, CONTROL_MAPPED, CONFIGURED, DEPLOYED, VERIFIED_IN_SCOPE, PARTIAL, FAILED, UNKNOWN, WAIVED_WITH_EXPIRY**.
4. Lập matrix chính sách cho Public/Internal/Confidential/Restricted/Unknown mà không tự coi taxonomy thành một cấp quyền duy nhất.
5. Kiểm server-side minimization, row/field authorization, masking và positive/negative tests, bao gồm lỗi BOLA/cross-tenant.
6. Kiểm các sink dễ bỏ qua: SDK/APM, metrics, cache/CDN, bulk export, broker key/header/DLQ, SaaS, analytics, AI/RAG và CI.
7. Kết nối retention, data subject rights, hold, deletion/correction, copy ledger, backup/restore và historical data.
8. Thiết kế release gates, canary/rollback, drift monitoring, incident route và owner/RACI.
9. Dùng mẫu YAML/JSON, SQL/PostgreSQL, Java/Spring Boot, JUnit, Prometheus/PromQL và Mermaid để mô tả/kiểm các bất biến.
10. Đo label enforcement coverage với mẫu số đúng từ **expected controls**, không loại Unknown, và báo residual risk trung thực.
11. Chuẩn bị **review package và sign-off** có evidence, limitation, decision owner và next action.
12. Phân biệt STEP 4 technical write với QA học thuật và với một kết luận production compliance thực tế.

**Definition of Done (DoD):** Với từng critical control obligation, phải biết nơi nào cần thực thi, bản release/policy đang chạy, ai duyệt, bằng chứng actual behavior trong tested scope, kết quả của use-case hợp lệ, status của copies/holds còn lại, và trigger recheck sau thay đổi. **Không có bằng chứng thì không đánh VERIFIED; không có owner thì không tự approve.**

## 2. Câu hỏi production gate: label đã biến thành hành vi chưa?

Một release checklist chỉ có “Gắn nhãn Confidential: Yes” là chưa đủ. Đối với một field/data asset, cần lần lượt:

| Kiểm tra | Câu hỏi cần bằng chứng | Sai lầm cần tránh |
|---|---|---|
| Inventory | Nguồn và bản sao nào nằm trong scope? | Chỉ thấy production DB |
| Identity | Canonical field/record/document/tenant ref nào? | Dựa vào tên column dễ đổi |
| Label | Nhãn, provenance, confidence, review time và version nào? | Auto-proposed = verified |
| Purpose | Dữ liệu này có cần cho use-case/actor không? | “Có thể hữu ích sau này” |
| Decision | Actor/action/recipient nào được ALLOW/MASK/OMIT/DENY? | Confidential = mọi nhân viên được xem |
| Enforcement | PEP nào thực thi decision? | Chỉ có policy trong wiki |
| Actual configuration | Release/config/IAM nào hiện hiệu lực? | Git main = production |
| Runtime verification | Chạy test đúng tenant/role/field path chưa? | Dashboard có tag |
| Failure behavior | PDP, scanner, cache, broker hoặc connector lỗi thì sao? | Fail-open hoặc false-green |
| Copies | Log/export/warehouse/AI/backup/DLQ còn dữ liệu gì? | Source delete = all erased |
| Lifecycle | Retention, hold, correction, deletion, restore ra sao? | Set TTL tag là đã xóa |
| Monitoring | Ai theo dõi drift, alert, rollback? | Test một lần rồi quên |
| Review outcome | PASS/BLOCK/PARTIAL/WAIVER có owner/evidence? | Tick “Done” không lý do |

### 2.1. Không yêu cầu mọi label có cùng một hành động

Một Confidential phone có thể được hiển thị masked cho support, không xuất hiện trong customer status API, và được đọc raw trong active courier task được duyệt. Label ảnh hưởng control floor; **actor, task, field necessity và recipient** quyết định cuối.

### 2.2. Một boundary verified không bảo lãnh toàn pipeline

Status API chỉ trả 3 approved fields nhưng ETL SELECT * hoặc Kafka event v1 chứa phone vẫn tạo rủi ro. Có checklist riêng cho **collection, processing, sharing, telemetry và copies**.

### 2.3. No data không đồng nghĩa verified absence

Connector bị 403, không hỗ trợ OCR hoặc scanner chỉ đọc trang đầu có thể trả 0 findings. Không tự chuyển nguồn từ UNKNOWN sang PUBLIC hoặc PASS.

## 3. Trạng thái kiểm soát và bằng chứng

Dùng các trạng thái có ý nghĩa vận hành, tránh boolean “enforced=true” do bất kỳ người dùng nào cũng tự nhập.

| State | Điều kiện | Kết luận được phép |
|---|---|---|
| INVENTORIED | Đã nhận diện asset/source | Chưa kết luận label/control |
| LABELED_PROPOSED | Detector/steward đề xuất nhãn | Cần policy-authorized validation |
| LABEL_VERIFIED | Owner/rule xác nhận label hiện hành | Nhãn đáng tin trong scope |
| CONTROL_REQUIRED | Policy tạo nghĩa vụ bảo vệ | Chưa có PEP |
| CONTROL_MAPPED | Đã chỉ ra PEP/owner/action | Thiết kế rõ, chưa deploy |
| CONTROL_CONFIGURED | IAM/DTO/rule có trong config | Chưa chứng minh effective |
| CONTROL_DEPLOYED | Release đang dùng policy | Chưa chắc runtime đúng |
| VERIFIED_IN_SCOPE | Positive/negative/sink tests có evidence mới | Chỉ trong phạm vi đã test |
| PARTIAL | Chỉ một số paths/copies verified | Có gap cần theo dõi |
| FAILED | Có confirmed bypass hoặc control không đạt | Cần containment/remediation |
| UNKNOWN | Không quan sát được/không có rule owner | Không auto-pass |
| WAIVER_APPROVED | Exception đúng scope/authority/expiry | Residual risk vẫn tồn tại |
| HELD | Copy/record theo valid hold | Không đồng nghĩa deleted |
| VERIFIED_DISPOSED | Có bằng chứng disposition cho copy cụ thể | Không chứng minh mọi external copy |

### 3.1. Qualification của VERIFIED_IN_SCOPE

Phải có **policyVersion, deploymentRef, actor profile, tenant/resource scope, action, purpose, recipient, test method, evidenceRef, verifiedAt, source health**. Khi schema, IAM, SDK hay provider đổi, verification có thể stale.

### 3.2. Defect và evidence gap không giống nhau

Một PEP có thể đang enforce nhưng chưa chạy negative test → **UNVERIFIED**. Một unauthorized user thực sự lấy được raw file → **FAILED/PROVEN_BYPASS**. Cả hai không được đánh PASS, nhưng urgency khác.

### 3.3. Exception không là shortcut để đổi FAIL thành PASS

Waiver chỉ hợp lệ khi có risk owner, affected scope, compensating controls, start/expiry và approval. Active legal/compliance restriction không thể bị một kỹ sư tự bỏ qua.

## 4. Ma trận nhãn và nghĩa vụ kiểm soát

Bảng sau **chỉ là ví dụ tổ chức giả lập**. Không quy định quyền duy nhất cho từng nhãn; cần rule cho từng data use-case.

| Nhãn/tình trạng | Tư thế tối thiểu khi triển khai | Trường hợp ngoại lệ phải xem |
|---|---|---|
| Public verified | Scope/purpose được phê duyệt; integrity và abuse controls | Public không nghĩa export mọi lúc |
| Internal | Authenticated & purpose-limited distribution | Service identities, partner shares |
| Confidential | Field/action controls, masking/omission, recipient verification | Legitimate assigned raw use |
| Restricted | High-impact effective grants, strong audit, scoped processor/backup | Payment, incident, legal handling |
| Unknown/unscannable | Conservative handling, owner investigation | Avoid auto-Public and indefinite deny |
| Inherited valid | Enforce & verify propagation to copies | Export/format may strip metadata |
| Stale/conflicted | Invalidate risky permissions, review provenance | Schema/label taxonomy changes |
| Declassified approved | Semantic transformation + authority evidence | Linkability, derived small cohorts |
| Held record | Preserve within hold scope; restrict access | Hold does not grant broad sharing |
| Deleted/tombstoned | Block unauthorized resurrection/serving | Restore/replay consistency |

### 4.1. C/I/A phải được đánh giá riêng

Một mã hóa field tốt cho Confidentiality nhưng conversion làm mất precision tài chính ảnh hưởng Integrity; xóa backup khi active hold/recovery requirement ảnh hưởng Availability. Production check phải bảo vệ cả ba chiều khi áp dụng.

### 4.2. Không dùng nhãn như một ACL

Nhãn Restricted không tự trả lời một clinician/courier/payment job được làm gì. Authorization phải gắn resource+action+purpose+actor và data minimization, không suy ai biết nhãn thì được xem.

### 4.3. Unknown không vô hạn

Có owner, reviewDue theo risk policy, protected staging và escalation; không để source Unknown được copy lâu dài vì “đang chờ phân loại”.

## 5. Ranh giới trách nhiệm và RACI trước go-live

| Vai trò | Chịu trách nhiệm | Bằng chứng/gate |
|---|---|---|
| Data owner | Purpose, field necessity, classification semantics | Approved data profile, review |
| Data steward | Inventory, labels, lineage, conflicts | Catalog snapshot/provenance |
| App/API owner | PEP trong input/DTO/query/auth | Contract tests, deployed version |
| IAM/security engineer | ABAC/RBAC, service access, export rules | Effective permission evidence |
| Privacy/records owner | Retention, hold, rights/deletion obligations | Schedule/copy/restore evidence |
| Platform/SRE | Logs/APM, storage, backups, monitoring | Runtime config/readback |
| Data/ETL owner | Warehouse, events, staging minimization | Job/consumer mapping evidence |
| Vendor/partner sponsor | Processor sharing/copies | Agreement/recipient ledger |
| AI/model owner | RAG/tool context, provider scope, derived labels | Retrieval tests/lineage |
| QA/test engineer | Synthetic positive/negative tests | Test report with coverage |
| Independent verifier | Required high-risk assurance | Versioned review sign-off |
| Release owner | Go/no-go decision và rollback | Decision record, residual risk |

### 5.1. RACI không thay authority

Một developer có thể triển khai PEP nhưng không tự approve downgrade Restricted→Public nếu policy yêu cầu independent data owner/security approval. Audit phải lưu actor/time/decision.

### 5.2. Ownerless source là finding

Không cho một tập dữ liệu không owner tự được coi compliant vì không ai chịu trách nhiệm. Route qua governance coordinator và kiểm safe access trong lúc chờ.

### 5.3. Go-live có thể chứa approved residuals nhưng không tự làm chúng biến mất

Exception/waiver có thể được authority chấp thuận cho scope/expiry theo risk/obligations; đừng hiển thị như “control fully verified”.

## 6. Preflight inventory: có biết hết những nơi dữ liệu đi qua không?

Trước khi kiểm PEP, phải có một **planned population**. Nếu denominator chỉ gồm assets scanner đọc được, tỷ lệ 100% sẽ che nguồn bị mất quyền hoặc external copies chưa được kiểm.

### 6.1. Nguồn dữ liệu cần rà

- Production relational/NoSQL DB, materialized views, data warehouse/lake.
- API requests, responses, GraphQL resolvers, webhooks, bulk export jobs.
- Object/file storage: versions, links, replicas, attachments, spreadsheets, PDF.
- Events: bodies, keys, headers, CDC, outbox, Kafka topics/DLQ/replay archives.
- Runtime traces: app/gateway/WAF/APM/SIEM, debugging, query logs.
- Browser cache/CDN/Redis/search indexes, snapshots.
- Development/test/staging, CI artifacts, local dumps, feature preview.
- SaaS/processors, third-party reports/CSVs, managed ETL.
- AI prompts/tool calls/RAG chunks/embeddings/training/evaluation datasets.
- Backup, archival, DR copies, restore environments.
- Tombstone/deletion/correction/retention/hold registries.

### 6.2. Mẫu số đúng

Expected data assets và expected PEP obligations được lấy từ **authoritative inventory + policy rules**, không tự derive từ controls đã PASS. Nếu 2 nguồn không scan được, ghi Unknown coverage và owner/next action.

### 6.3. Source record tối thiểu

Lưu sourceRef/physical copyRef, owner, classification state, trust provenance, purpose, recipient, environment/region, schemaVersion, retentionRef, lastObservedAt, scanMode/health, expected controls và evidenceRef. Tránh raw subject IDs trong title/metric labels.

### 6.4. Hidden data and unstructured content

OCR/NER, encrypted archives, free text, hidden sheet/comment, PDF text layers, JSON dynamic maps và image metadata có limitations; không suy “no match” là Public.

## 7. Label provenance và lifecycle đã đủ tin cậy?

Một production label phải nêu **nguồn phân loại, người/engine có thẩm quyền, policy/taxonomy version, source schema/content version và trạng thái xác minh**.

### 7.1. Phân biệt nguồn nhãn

- Verified by owner on current schema.
- Approved deterministic rule, đã kiểm quality.
- ML/OCR/NER proposed/confidence, không luôn approved.
- Inherited from trustworthy parent policy, có lineage.
- Manual override/declassification, có approver/reason/expiry.
- Vendor-supplied claim, có contract/assurance limits.
- Unknown/stale/conflicted sau version change.

### 7.2. Các câu hỏi bắt buộc

- [ ] Source label lấy từ catalog/owner trusted, không từ client claim?
- [ ] FieldRef canonical qua rename/alias/transform?
- [ ] Cập nhật label có propagate tới API/DB/view/event/index/copies?
- [ ] Schema/content đổi đã invalidate stale labels?
- [ ] Classifier no-match có khả năng phát hiện nội dung thuộc modality đó?
- [ ] Unknown/conflict có owner và safe handling?
- [ ] Manual downgrade/override có approval/audit/expiry?
- [ ] Label của derived/aggregated/hashed data có re-identification review?

### 7.3. Nhãn đúng không có nghĩa “mọi đường đi được bảo vệ”

Chỉ sau khi binding tới policy, config PEP, deploy và verify data-plane mới gọi full protected within scope.

## 8. Từ label tới policy: điều kiện nào phải được quyết định?

Một policy decision cho mỗi action nên tính tới:

~~~text
resourceRef + canonicalFieldRefs + effectiveClassification
+ verifiedActor + tenant/record entitlement + purposeRef
+ action (READ_MASKED/READ_RAW/EXPORT/DELETE)
+ recipientRef + environment + lifecycleState
+ policyVersion + time/assignment/exception context
→ DENY / ALLOW_MINIMAL / ALLOW_MASKED / ALLOW_RAW
  + obligations (AUDIT, RETAIN, NO_EXPORT, EXPIRY, ...)
~~~

### 8.1. Không đồng nhất VIEW và EXPORT

Customer được xem status không có quyền tải raw bulk CSV; support được xem masked contact không tự có quyền REVEAL_RAW; dữ liệu hold không tự cho quyền share.

### 8.2. Purpose là điều kiện của minimization

Nếu status view cần 3 fields, không gửi cả phone masked cho đẹp. **OMIT** khi field không cần; **MASK** nếu cần presentation hạn chế; **RAW** chỉ theo approved action.

### 8.3. Policy health/failure semantics

PDP timeout, policy unavailable hoặc missing label không được tự ALLOW_RAW. Approved fallback có thể cung cấp minimal public-safe status khi đủ điều kiện, hoặc deny/defer; phải được test cùng Availability objectives.

### 8.4. Decision obligations phải được PEP thi hành

PDP trả ALLOW_MASKED nhưng serializer vẫn gửi raw là FAIL. PDP trả deny export nhưng worker tạo signed URL rồi frontend ẩn button cũng là FAIL.

## 9. Kiểm các PEP và data boundaries bắt buộc

| Boundary | Required PEP | Positive/negative proof |
|---|---|---|
| Web/API input | Strict request DTO, authentication, field mutation policy | Unknown field/tenant spoof rejected |
| DB access | Purpose/tenant-aware projection, grants/RLS as applicable | Actual query/grants |
| API output | Server DTO, field/record authorization | Correct fields; cross-tenant deny |
| UI/browser | No unauthorized raw in network/cache | Devtools/network inspect |
| Bulk export | Action-specific authorization and recipient constraints | Denied raw export, authorized scoped report |
| Object storage | Effective IAM/ACL/link, label propagation | Non-authorized GetObject denied |
| Event/CDC | Producer allowlist, broker subscription auth, DLQ policy | Keys/headers/body/consumer tests |
| Logs/APM | Producer safe schema, collector redaction, sink ACL | Synthetic canary absence |
| BI/analytics | Scoped views, warehouse grants, export controls | Raw staging not accessible |
| SaaS/partner | Processor purpose/field/region controls | Approved recipient + copy proof |
| AI/RAG | Source ACL in retrieval, tool output minimization | Cross-tenant chunk denial |
| CI/test | Synthetic-first, protected artifacts | No production dump/PII |
| Backup/restore | DR rights, hold/retention, tombstone replay | Isolated restore controls |
| Deletion | Source+copy disposition orchestrator | Verified per-copy outcomes |

### 9.1. Không có “universal PEP”

Một application HTTP filter không kiểm Kafka consumer hay warehouse exports; catalog label không áp TTL; cloud IAM không tự mask response fields. Có owner và verifier riêng theo boundary.

### 9.2. Application và infrastructure phối hợp

App-level field projection giảm dữ liệu không cần gửi, platform-level IAM/logging/DLP bảo vệ defense in depth. Bỏ một tầng có thể mở lại raw path qua admin/export/debug.

## 10. Pre-production gate: ma trận go/no-go theo mức rủi ro

Không có ngưỡng bắt buộc chung. Quyết định dựa approved risk policy, obligation, impact và evidence.

| Tình huống | Gate đề xuất trong mô hình minh họa | Lý do |
|---|---|---|
| Confirmed public Restricted/active credential exposure | **BLOCK + incident route** | Active high-impact leak |
| Cross-tenant unauthorized record access | **BLOCK** | Resource authorization broken |
| Unapproved external raw export | **BLOCK/contain** | Unauthorized recipient |
| Missing PEP for required Sensitive field/action | **BLOCK or authorized risk process** | Label-only protection |
| No owner/unknown classification for raw high-risk egress | **HOLD_FOR_REVIEW** | No trusted decision |
| Configured PEP but no runtime verification | **PARTIAL, risk owner decision** | Evidence missing |
| Legitimate required flow broken by deny-all | **BLOCK/repair** | Integrity/Availability failure |
| Source scanner unavailable | **UNKNOWN + coverage escalation** | Cannot declare safe |
| Historical external copy not yet disposed | **PENDING/UNKNOWN residual with owner** | New egress may be fixed separately |
| Immutable backup under approved hold | **HELD/RETAINED_APPROVED** | Not physical deletion |
| Low-risk ancillary control test unavailable | **Document limitation and approved follow-up** | Scope-specific risk decision |
| Exception has valid scope/expiry/approver | **WAIVER with explicit residual risk** | Not a PASS |

### 10.1. Block action khác review completion

Review issue đã triage xong có thể CLOSED_WITH_ACTIONS; việc sửa API/export/old copies chưa verified vẫn còn OPEN. Release owner không được dùng review-completed count làm compliance signal.

### 10.2. Break-glass

Nếu có break-glass policy cho nghiệp vụ sống còn, cần verified emergency identity, narrow scope, timebound action, audit và post-use review; không cho secret key chung bypass classification mọi lúc.

### 10.3. Quy trình go/no-go có thể thay đổi theo production risk

Một feature flag được duyệt có thể tắt riêng raw-export path để còn cho customer xem minimal status; không phải mọi finding đều buộc dừng toàn platform. Hành động phải căn cứ khả năng cô lập rủi ro, chức năng cần thiết và authority.

## 11. Production checklist: dữ liệu được thu và ghi vào hệ thống

**Lớp collection/input** thường bị bỏ qua vì đội tập trung vào quyền đọc. Nếu client gửi thêm phone, free text hay credentials mà server vẫn parse/store/log, label của field không ngăn over-collection.

### 11.1. Checklist input controls

- [ ] Mỗi input field có approved purpose, necessity, data owner và record family.
- [ ] HTTP form/API/SDK request có strict allowlist theo action, không bind trực tiếp ORM entity.
- [ ] Server không tin tenantRef, role, consentStatus, classification hoặc dataOwner do client tự khai.
- [ ] Unknown JSON properties và nested dynamic keys được reject/quarantine/handle theo approved policy.
- [ ] Validation errors không echo full request body, cookies, Authorization header, phone hay supportNote.
- [ ] Optional fields không tự coi cần thiết vì client version cũ vẫn gửi.
- [ ] Browser/mobile telemetry collection không gửi device identifiers/location/contacts ngoài purpose.
- [ ] Consent/purpose/legal basis khi applicable được xử lý tại server theo authoritative rule; checkbox UI không đủ.
- [ ] Input persistence có correct tenant/record authorization và optimistic versioning khi cần.
- [ ] SDK/gateway/APM không tự capture raw request trước khi server sanitize.
- [ ] Field-level retention và downstream recipient constraints được gắn vào record lineage.
- [ ] Synthetic test có extra restricted field, mass-assignment protected attr và error path.

### 11.2. Lỗi mass assignment

~~~java
// Anti-pattern minh họa: request payload có thể ghi
// tenantRef, sensitivity, recipientPhone, internal flags.
@PatchMapping("/orders/{ref}")
void unsafeUpdate(@PathVariable String ref, @RequestBody OrderEntity body) {
    repository.save(body);
}
~~~

Biện pháp: nhận request DTO allowlist, verify actor/record/action trên backend và map từng approved field, không cho client patch classification/hold/access flags.

### 11.3. Không biến giảm field thành phá Integrity

Nếu xác thực giao hàng cần enum deliveryInstructionCode hợp lệ thì không cấm mọi input để đạt KPI “collection giảm 100%”. Test cả accepted legitimate updates và rejected inappropriate data.

## 12. Production checklist: đọc dữ liệu trong database và service

Một response DTO chỉ 3 fields là chưa đủ nếu DB account hay application memory vẫn đọc cả Confidential/Restricted columns. Lớp processing/read cần riêng PEP và least privilege.

### 12.1. Checklist DB/processing

- [ ] SQL projection chỉ đọc necessary columns theo purpose, tránh SELECT * trong status/report flow.
- [ ] WHERE/joins có verified tenant/resource/record scope, không trust raw request ID như authorization.
- [ ] Database user/role grants/RLS/column access được kiểm tại **effective deployment**, không chỉ migration SQL.
- [ ] Service accounts và privileged support roles có least-privilege và action boundaries.
- [ ] Stored procedures, ORM lazy relations, background jobs, retry tasks và admin consoles được inventory.
- [ ] Query audit không log sensitive bind parameters hoặc full SQL literals ngoài policy.
- [ ] Column-level labels/classification mapping được dùng trong query policy hoặc được enforced ở app PEP.
- [ ] Data movement sang Redis/search/view/warehouse có purpose/recipient-specific projection.
- [ ] Sensitive derived fields, token lookup, decryption and joins được review re-identification.
- [ ] Row-level hold, deletion/correction/lifecycle filters được áp khi applicable.
- [ ] Positive/negative test verify actual records/fields, không chỉ controller annotations.

### 12.2. Projection ví dụ

~~~sql
-- Approved read-model projection example. The tenant parameter
-- MUST be resolved from trusted authentication, not client input.
SELECT
  o.order_ref,
  o.delivery_status,
  o.estimated_delivery_at
FROM orders AS o
WHERE o.tenant_ref = :verified_tenant_ref
  AND o.order_ref = :authorized_record_ref
  AND o.lifecycle_state = 'ACTIVE';
~~~

### 12.3. RLS và field policy

PostgreSQL RLS có thể hạn chế rows, nhưng không tự ẩn mọi sensitive columns. Kết hợp DB grants/views, SQL projection và server field-level authorization. Một role có SELECT toàn table vẫn có đường bypass qua debug/direct query.

### 12.4. Chú ý source accuracy

Nếu records bị corrected/deleted nhưng materialized view/warehouse còn stale, query projection có thể đúng fields mà trả giá trị sai. Data integrity/correction propagation và lifecycle enforcement phải cùng đạt.

## 13. Production checklist: API output, field-level masking và BOLA

Output boundary là nơi nhãn thường bị hiểu sai: một label Confidential chỉ có ý nghĩa nếu serialization và authorization dựa đúng purpose/actor/resource.

### 13.1. Checklist response

- [ ] Action VIEW_STATUS, VIEW_MASKED_CONTACT, REVEAL_RAW và EXPORT được phân biệt.
- [ ] Backend xác thực principal, tenant, record entitlement và purpose trước truy xuất/serialize.
- [ ] Response chỉ chứa approved fields, có server DTO riêng (không serialize entity).
- [ ] Không gửi raw field cho browser rồi blur/hide bằng CSS.
- [ ] Nếu không cần field, **OMIT** thay vì MASK; nếu cần masked, mask ở server.
- [ ] Nếu token hóa, token vault/lookup có authority và retention riêng, không gọi anonymous mặc định.
- [ ] Nested JSON, GraphQL selection, arrays, error handlers và legacy endpoints đều có schema gates.
- [ ] Cache key/content phân biệt verified tenant/action/profile, tránh reusing raw response.
- [ ] CDN, browser caches, print/export, search suggestions và API playground không bypass.
- [ ] API OpenAPI/schema contract cùng deployed serializer; test actual HTTP payload.
- [ ] Negative BOLA/IDOR test theo cross-tenant và same-tenant unauthorized record.
- [ ] Positive functional test authorized actor nhận đúng deliveryStatus/ETA.
- [ ] Audit chỉ lưu metadata scoped, không full body.

### 13.2. Mẫu Java record output

~~~java
import java.time.OffsetDateTime;

public record OrderStatusResponse(
    String orderRef,
    String deliveryStatus,
    OffsetDateTime estimatedDeliveryAt
) {}
~~~

### 13.3. Tránh giả định “authenticated = authorized”

Một account cùng tenant có thể không có quyền xem đơn cụ thể; xác thực session/mTLS không thay tài nguyên/action authorization. Tách customer, support, courier, service caller và partner profiles.

### 13.4. Test serializer ở runtime

Contract class có đúng 3 fields nhưng handler khác trả generic Map hoặc entity vẫn lộ raw. Chạy tests trên actual deployed routes, versions, GraphQL resolvers và exception handlers.

## 14. Production checklist: export, download và sharing

**VIEW ≠ EXPORT.** Một employee xem masked phone trên UI không vì thế được tải raw CSV. File exports thường tạo **physical copies mới** có retention, ACL, recipient và audit riêng.

### 14.1. Checklist export/share

- [ ] EXPORT_RAW/EXPORT_AGGREGATE/COPY_TO_CLIPBOARD/SHARE_EXTERNAL actions có policy rõ.
- [ ] Bulk export kiểm owner/actor/purpose/recipient/tenant/record filters **trên server/worker**.
- [ ] Export query chọn necessary fields và biến đổi được approved, không dump broad dataset.
- [ ] File/object metadata có classification, purpose, retentionRef, scoped owner và controlled copyRef.
- [ ] Cloud destination, region, encryption và IAM/public link được kiểm effective access.
- [ ] Exported filename/URL không chứa customer email, phone, tokens hoặc raw record identifiers.
- [ ] Signed URL TTL/revocation/audience theo policy; không coi link expired là xóa downloaded copies.
- [ ] Rate/volume limits và unusual bulk export alerts phù hợp risk, không thay auth.
- [ ] SaaS/vendor/partner recipient, subprocessor, contracts, onward sharing và retention được review.
- [ ] DLP configured action (monitor/warn/block/quarantine) có verified mode theo channel.
- [ ] CSV/XLSX/PDF content, hidden layers, metadata, macros/attachments được cân nhắc theo file type.
- [ ] Exports tạo copy ledger và có disposition/expiry follow-up.
- [ ] Negative test user VIEW_MASKED không thể EXPORT_RAW; positive authorized aggregate export vẫn đúng.

### 14.2. Object tag không thay bucket ACL

Một object được tag Restricted nhưng anonymous/public/overscoped role vẫn tải là enforcement failure. Readback effective permissions, không chỉ kiểm tag string.

### 14.3. External downloads khó chứng minh xóa

Revoked link chỉ chặn lượt mới; vendor đã tải file có thể còn. Ghi external copy Pending/Unknown, sponsor, contractual obligations và evidence limits thay vì tuyên bố erasure.

## 15. Production checklist: sự kiện, message bus và CDC

Một event field được label Restricted trong schema registry nhưng topic subscription hoặc Kafka message key vẫn phát raw. Đây là ví dụ điển hình của **nhãn đã có, control chưa được áp**.

### 15.1. Checklist producer và consumer

- [ ] Event type/version được gắn approved purpose/recipient/retention.
- [ ] Producer gửi field allowlist theo event use-case, không serialize full ORM entity.
- [ ] Message **key, headers, body, trace baggage** đều được phân loại/kiểm, không chỉ body.
- [ ] Topic, consumer group, service identity có effective broker authorization.
- [ ] Consumer không giữ raw state nếu chỉ cần aggregate/status.
- [ ] Schema evolution (v1/v2, optional fields, rename) không tái mở Restricted field.
- [ ] CDC before/after images, tombstones, outbox và retry topics có separate retention/access.
- [ ] DLQ/quarantine không chứa full sensitive failure payload ngoài approved vault.
- [ ] Replay/backfill/restore áp current deletion/correction/label/access rules.
- [ ] Event subscription mới hoặc third-party consumer trigger policy/recipient review.
- [ ] Cross-region replication/backup và historical topic copies có inventory.
- [ ] Synthetic producer-consumer tests kiểm cả allowed fields và denied consumer.

### 15.2. Event schema ví dụ

~~~json
{
  "eventRef": "evt-synthetic-42",
  "orderRef": "ORDER_FAKE_0042",
  "deliveryStatus": "IN_TRANSIT",
  "occurredAt": "2026-11-30T08:00:00Z",
  "schemaVersion": "v2"
}
~~~

Không dùng recipientPhone làm partition key hoặc supportNote trong headers. Nếu courier cần contact, dùng scoped lookup/event riêng với actor/purpose/expiry.

### 15.3. Historical versions phải báo riêng

Producer v2 tối thiểu không xóa v1 events đang ở DLQ/backup. Đánh trạng thái từng old copy và áp scheduled disposition/hold gates.

## 16. Production checklist: log, trace, metric và security audit

Logging là một **data collection and sharing channel**. Nhãn trên DB không chặn gateway, APM SDK, HTTP client debug, SQL instrumentation hoặc error monitoring gửi raw request ra sink thứ ba.

### 16.1. Checklist observability

- [ ] Structured log allowlist theo event category; không log full request/response/ORM entity.
- [ ] No Authorization, cookies, active secret, payment credential, raw phone/email trong default attributes.
- [ ] Không đưa raw identifiers vào URL/route logging; dùng route template/opaque requestRef.
- [ ] Gateway, WAF, reverse proxy, APM, tracing exporter, collector và SIEM cùng policy được kiểm.
- [ ] Trace baggage/attributes không truyền PII qua service boundaries nếu không approved.
- [ ] Log sampling không được nhầm là redaction/minimization.
- [ ] Metrics labels chỉ bounded environment/boundary/risk category, không user/order/phone IDs.
- [ ] Security audit lưu necessary actor/action/decision/time/policyRef, không loại bỏ bằng cách tắt audit.
- [ ] Producer-level redaction và collector defense-in-depth; check local buffers/retries/archives.
- [ ] Vendor observability retention, region, access, export và deletion controls được review.
- [ ] Synthetic canary negative tests trên success/error/timeouts, không dùng active credentials thật.
- [ ] Health/scan coverage được báo; zero findings khi connector outage không là pass.

### 16.2. Safe audit minh họa

~~~json
{
  "eventType": "ORDER_STATUS_READ",
  "routeTemplate": "/orders/{orderRef}/status",
  "decision": "ALLOW_MINIMAL",
  "statusFamily": "2xx",
  "durationMs": 23,
  "requestRef": "opaque-random-ref",
  "policyVersionRef": "POLICY_V3"
}
~~~

### 16.3. Lỗi redaction downstream

Nếu SDK viết full payload ra local spool trước khi collector scrub, raw đã thành một bản sao. Cần minimize ở producer sớm nhất khả thi và kiểm temp copies/log rotations.

## 17. Production checklist: DLP và chặn egress theo nhãn

Data Loss Prevention có thể hỗ trợ kiểm soát chuyển dữ liệu nhạy cảm, nhưng không có nghĩa một DLP policy trong email gateway chặn tất cả API, SaaS, USB, browser exports và AI tool calls.

### 17.1. Checklist DLP

- [ ] Có danh sách channels được DLP hỗ trợ/thực sự giám sát; unsupported được ghi Unknown.
- [ ] Data class categories/EDM/detectors khớp taxonomy và schema hiện hành.
- [ ] Phân biệt detection mode, audit-only, warn, block, quarantine, approval-required.
- [ ] Rules chịu actor/recipient/purpose/action constraints; không auto-block legitimate use một cách mù.
- [ ] False positives/false negatives được test trên synthetic gold set, có confidence/provenance.
- [ ] OCR/NER/hidden file/attachment/modalities coverage rõ; encrypted unknown không thành Public.
- [ ] Overrides/exceptions có owner/approval/scope/expiry/audit.
- [ ] Policy publishing/version drift đến endpoint/agent/gateway được theo dõi.
- [ ] Export/partner/webhook/browser upload/API/AI tools có PEP khác bổ sung cho DLP.
- [ ] Test actual synthetic outbound blocked/allowed cases theo channel, tránh claims blanket.
- [ ] Detector health, pagination/quotas và last successful evaluation có metrics.
- [ ] Incident handling cho confirmed raw sensitive egress không đợi periodic review.

### 17.2. Detector sai không giải quyết bằng tắt mọi rule

Khi false positives cao, tune pattern/context, approval route và short-lived scoped exception; không tắt blocking globally để production “ít cảnh báo”.

## 18. Production checklist: SaaS, cloud, data warehouse và partners

Một policy label ở source không tự đi theo dữ liệu sang cloud storage, BI views, CRM, SaaS imports hoặc third-party processor. Target có thể không hiểu taxonomy hoặc có quyền export mặc định rộng.

### 18.1. Checklist external/data platforms

- [ ] Source→recipient flows có owner, purpose, fields, region, subprocessors, lawful/contract basis khi áp dụng.
- [ ] Label mapping là semantic mapping được duyệt; không hạ Restricted→Internal do string mismatch.
- [ ] IAM roles, storage policies, direct shares, public links, OAuth scopes được kiểm effective permissions.
- [ ] Dynamic table/column/event fields mới không được auto-copied bằng permissive schema.
- [ ] Warehouse raw staging, materialized views, extracts, BI dashboards và notebook outputs có quyền riêng.
- [ ] View aggregated không tự cấp quyền raw CSV export.
- [ ] Vendor credentials/service accounts scoped, rotated/audited, không tồn tại mãi.
- [ ] Vendor copy disposition PENDING/VERIFIED/HELD/UNKNOWN dựa actual evidence, không chỉ HTTP 202.
- [ ] Data residency/retention/backup and onward transfers được xem theo applicable obligations.
- [ ] New partner/subprocessor/export template trigger re-review và test.
- [ ] Source label changes/holds/corrections propagate hoặc có workflow tiếp nhận.
- [ ] Public access/signed URLs/CDN/outbound egress actual tests, không dựa badge “private”.

### 18.2. Cloud encryption không đủ

KMS encryption at rest không hạn exported plaintext bởi authorized but overscoped service. Key grants, API access và recipient controls phải đúng policy.

## 19. Production checklist: AI/RAG/analytics và dữ liệu dẫn xuất

AI pipelines có thể xem được dữ liệu ngoài quyền của người hỏi nếu retrieval/tool use không kiểm scope. Một prompt “đừng tiết lộ PII” không phải PEP.

### 19.1. Checklist AI/data science

- [ ] Source records/documents/features/embeddings được map nhãn/lineage và source ACL.
- [ ] RAG retrieval filter theo verified actor/tenant/purpose/recipient trước khi gửi model.
- [ ] Tool calls tới database/file/vendor API có backend action-level authorization và field projection.
- [ ] Training/evaluation/fine-tuning purposes/recipients có approval riêng, không tận dụng purpose vận hành mặc định.
- [ ] Prompts, completions, tool outputs, vector metadata và model debug logs có sink/retention policies.
- [ ] Derived embedding, hash, small-cohort aggregate, risk score không auto-declassified Public.
- [ ] Deletion/retention/correction/hold changes propagate tới index/cache/datasets khi applicable.
- [ ] Model/provider subprocessors, region, logging/training terms, data copies và timebound contracts được review.
- [ ] Adversarial/cross-tenant retrieval synthetic tests, positive authorized answers và denied other-tenant chunks.
- [ ] Output redaction/permission-sensitive response tests bổ trợ, không thay input minimization.
- [ ] “Xóa training CSV” không được tuyên bố model unlearning; limitations/retirement path rõ.
- [ ] New tools/model provider/index version trigger review, runtime evidence không stale.

### 19.2. Data label trong index metadata không thay ACL

Nếu vector index chứa label=Restricted nhưng retrieval query không dùng tenant/document rights, nhãn chỉ là trang trí. Kiểm actual retrieved chunks và tool output trước model.

## 20. Production checklist: test data, CI, backup, retention và xóa

Cấu hình release có thể đúng mà các bản sao đã tạo trong quá trình xây dựng/vận hành vẫn chứa dữ liệu thừa. Đây là một nhóm **lifecycle gates** không được đóng bằng nhãn của primary source.

### 20.1. Nonproduction/test

- [ ] Synthetic-by-default; không copy production records tùy ý.
- [ ] Nếu dùng real data thật sự cần, có purpose/scope/access/expiry/approval và copy ledger.
- [ ] CI logs, screenshots/video, heap dumps, test reports, artifact caches và developer laptops được review.
- [ ] Synthetic identifiers/credentials không được route ra production SMS/email/payments.
- [ ] Debug feature flags/logging interceptors không làm raw capture khi deploy.
- [ ] Test data cleanup có actual verification và exception/hold handling.

### 20.2. Backup/restore/retention/deletion

- [ ] Record-family retention policy và source event anchor đúng, không reset tùy tiện từ importedAt.
- [ ] Scheduled disposition jobs chạy, failed batches/partial scans có owner/alert.
- [ ] Legal holds có authority/scope/access restrictions và release process.
- [ ] Source delete/correction và rights requests propagate tới applicable copies/recipients.
- [ ] Backups/replicas/snapshots/object versions/DLQ/cache/warehouse/SaaS có inventory.
- [ ] Immutable backup được bảo vệ và giữ theo approved retention; không xóa key để làm đẹp KPI.
- [ ] Restore thực hiện current label, ACL, hold, tombstones/corrections trước khi serve.
- [ ] Deletion API accepted không thành verified erased; per-copy outcomes phản ánh thực tế.
- [ ] Retention/deletion/restore tests chạy trong isolated environment với controls đúng.
- [ ] Copy ledger states: VERIFIED_DISPOSED, VERIFIED_RESTRICTED, PENDING, FAILED, HELD, UNKNOWN.
- [ ] Data subjects/obligations có deadlines từ nguồn thẩm quyền, không tự dùng chu kỳ giả.
- [ ] Debug exports, quarantine, evidence vault cũng có retention/purge plans.

### 20.3. Không yêu cầu “xóa tất cả” trái hold hoặc recovery

Classification/minimization không phải lý do phá legal hold, audit integrity hoặc Availability. Báo ràng buộc và outcome riêng, dùng scoped access/restore gates thay vì destructive action tùy tiện.

## 21. Mô hình release assurance: từ label đến bằng chứng

Production gate phải nối ba vùng: **control plane** (catalog/policy/IAM config), **data plane** (actual request/response/egress/storage) và **assurance plane** (tests/evidence/review/monitor). Nếu một vùng bị bỏ, status “đã áp” có thể là false green.

~~~mermaid
flowchart TD
    I["Authoritative source & copy inventory"] --> L["Trusted label / purpose / owner"]
    L --> O["Expected control obligations per field/action/recipient"]
    A["Verified actor + resource + tenant + action"] --> D["PDP policy decision"]
    O --> D
    D --> E["Enforcement adapters / PEPs"]
    E --> DB["DB projection / RLS / grants"]
    E --> API["API DTO / masking / export"]
    E --> EVT["Event / CDC / DLQ"]
    E --> OBS["Logs / metrics / APM"]
    E --> EXT["Cloud / SaaS / AI / copies"]
    DB --> V["Positive & negative runtime verification"]
    API --> V
    EVT --> V
    OBS --> V
    EXT --> V
    V --> H{"Evidence current and complete?"}
    H -->|No| N["PARTIAL / UNKNOWN / BLOCK or approved waiver"]
    H -->|Yes| G["Scoped VERIFICATION + release decision"]
    G --> M["Monitor drift / incidents / retention & restore"]
    M --> L
~~~

### 21.1. Control plane có thể đang lạc hậu

Catalog đã nâng label Restricted nhưng deployed PEP còn dùng taxonomy v2; cloud object tags không được IAM policy tham chiếu; retention schedule trong wiki không có executor. Version pinning và runtime readback giúp phát hiện.

### 21.2. Data plane có thể có đường phụ

Một route chính đạt test, nhưng legacy v1/error handler, GraphQL, signed URL hoặc external cache vẫn phát raw. Evidence phải chỉ ra paths đã/ chưa được quan sát, không gộp chung PASS.

### 21.3. Assurance không thay control

Một kiểm thử 403 thành công là chứng cứ cho tested actor/resource/action, không phải security enforcement ở mọi thời điểm. Giữ continuous monitoring và revalidation triggers.

## 22. Hợp đồng control obligation ở production

Một **control obligation** là đơn vị kiểm được: *trong scope phiên bản này, với nhãn/resource/purpose/actor/action/recipient này, PEP bắt buộc tạo hiệu ứng nào và verifier kiểm bằng cách gì?*

| Thuộc tính | Ví dụ | Lưu ý |
|---|---|---|
| obligationRef | OBL-STATUS-EXPORT-07 | Opaque, stable identity |
| subjectRef / version | ORDER_STATUS_API_V3 | Không bỏ qua v1 đang active |
| fieldRef | RECIPIENT_PHONE | Canonical semantic identity |
| labelRef / state | CONFIDENTIAL / VERIFIED | Trusted owner, version |
| purposeRef | VIEW_DELIVERY_STATUS | Narrow and approved |
| actorProfileRef | AUTHENTICATED_ORDER_OWNER | Server-verified |
| resourceScopeRef | ORDER_TENANT_RECORD_SCOPE | No cross-tenant |
| actionRef | VIEW_STATUS | Distinct from EXPORT_RAW |
| recipientRef | CUSTOMER_BROWSER | Not internal worker |
| expectedEffect | OMIT | Could MASK/DENY/ALLOW_MINIMAL |
| policyVersionRef | LABEL_CONTROLS_V3 | Compare with deployment |
| pepRef / version | STATUS_API_SERIALIZER_V5 | Implemented component |
| evidencePlanRef | TEST_STATUS_NO_PHONE_V4 | Positive/negative tests |
| requiredSinkRefs | API, gateway logs, cache | Scope explicit |
| retention/holdRefs | Lifecycle rule IDs | Per-copy constraints |
| lastVerifiedAt | UTC timestamp | Freshness |
| verificationState | VERIFIED_IN_SCOPE | Not a client-supplied bool |
| exceptionRef | Timebound approved waiver | Separate risk status |
| ownerRoleRef | App + data owner | Accountability |

### 22.1. Unit phải ổn định

Một field có thể cần 4 obligations: API output, export worker, Kafka event và APM logs. Đếm số nghĩa vụ kiểm soát khác với số unique labeled fields; báo riêng.

### 22.2. Obligation có thể là deny hoặc allow

Đối với account không có quyền, expected effect DENY; đối với assigned courier, expected effect ALLOW_RAW trong đúng task; với customer status, expected effect OMIT. Chỉ đếm denied requests không đủ đánh đúng.

### 22.3. Materialize expected obligations từ inventory

Nếu một source không có obligation row do connector mất quyền hoặc policy materializer bỏ sót, dashboard không được hiện 100%. Tập expected phải xuất từ approved inventory+policy chứ không chỉ từ các tests đã chạy.

## 23. Mẫu evidence manifest JSON cho sign-off

Một manifest production giữ **metadata-only** để mô tả kết quả tests và lỗ hổng coverage. Không chứa real customer data hoặc signed direct-download link.

~~~json
{
  "releaseGateRef": "REL-GATE-DEMO-2026-006",
  "serviceName": "SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION",
  "moduleChapter": "Checklist production",
  "lesson": "Đã áp control theo label",
  "environment": "production",
  "releaseVersionRef": "order-api-deployment-demo-v5",
  "policyVersionRef": "LABEL_CONTROLS_V3",
  "sourceSchemaVersionRef": "orders-v5",
  "businessPurposeRef": "VIEW_DELIVERY_STATUS",
  "tenantScopeRef": "OPAQUE_TESTED_TENANT_COHORT",
  "dataOwnerRoleRef": "order-domain-data-owner",
  "reviewerRoleRef": "data-security-reviewer",
  "verifiedActorProfiles": [
    "AUTHORIZED_ORDER_OWNER",
    "UNAUTHORIZED_SAME_TENANT",
    "UNAUTHORIZED_CROSS_TENANT"
  ],
  "labelStates": {
    "recipientPhone": "CONFIDENTIAL_VERIFIED",
    "paymentCredentialRef": "RESTRICTED_VERIFIED",
    "supportNote": "UNKNOWN_EXCLUDED_FROM_STATUS"
  },
  "requiredActions": [
    "VIEW_STATUS",
    "VIEW_MASKED_CONTACT",
    "EXPORT_RAW"
  ],
  "expectedObligations": 12,
  "verifiedObligations": 9,
  "openObligations": 3,
  "deploymentEvidenceRefs": [
    "CONTROLLED-DEPLOYMENT-EVIDENCE-101"
  ],
  "runtimeEvidenceRefs": [
    "CONTROLLED-HTTP-CONTRACT-102",
    "CONTROLLED-ABAC-NEGATIVE-103",
    "CONTROLLED-LOGGER-CANARY-104"
  ],
  "sourceHealthState": "PARTIAL",
  "coverageLimitations": [
    "LEGACY_ERROR_HANDLER_NOT_TESTED",
    "EXTERNAL_EXPORT_COPY_UNKNOWN"
  ],
  "copyDispositionSummary": {
    "verifiedDisposed": 1,
    "verifiedRestricted": 2,
    "pending": 1,
    "held": 1,
    "unknown": 1
  },
  "releaseDecision": "PARTIAL_REQUIRES_APPROVED_RISK_DECISION",
  "decisionApprovedAt": null,
  "nextAction": "VERIFY_LEGACY_ERROR_AND_REVIEW_EXTERNAL_COPY",
  "dataValuesIncluded": false
}
~~~

### 23.1. Chỉ dẫn đọc manifest

9/12 = 75% verified obligations trong exact scope này, **không** là 75% dữ liệu cá nhân được bảo vệ; 3 obligations chưa verified và một external copy Unknown. Nếu risk owner chưa quyết, releaseDecision là pending, không tự GO.

### 23.2. JSON không phải authority từ client

Code review/CI có thể tạo proposed facts, nhưng trusted evaluator và authorized reviewer phải ký/ghi quyết định. Không cho caller POST "verifiedObligations=12" và lập tức unlock deployment.

### 23.3. Evidence ref phải được bảo vệ

Opaque refs trỏ tới evidence vault có actor/tenant/purpose checks, audit/export controls và retention. Một URL bearer dài hạn có thể tự tạo rò dữ liệu governance.

### 23.4. Không hứa universal verification

Manifest không bao phủ mọi production copy trong vũ trụ; list planned sources, scan capabilities và explicit Unknown, giữ provenance.

## 24. YAML policy mẫu: gate label-to-control

YAML là **quy tắc minh họa**; khi dùng thực phải có authorizing governance, parser/evaluator/PEP integrations, versioned deployment, tests, alerts và exception workflow. Không phải cứ commit file này là protections tự xuất hiện.

~~~yaml
policy_id: PRODUCTION_LABEL_CONTROL_GATE_EXAMPLE
version: 3
approval_state: illustrative_not_approved
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Checklist production
lesson: Đã áp control theo label

governance:
  source_inventory_ref: APPROVED_SOURCE_AND_COPY_INVENTORY
  label_registry_ref: TRUSTED_FIELD_LABEL_AND_PROVENANCE
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  actor_action_registry_ref: APPROVED_ROLES_AND_PERMISSIONS
  retention_hold_registry_ref: APPROVED_RECORD_SCHEDULES_AND_HOLDS
  recipient_registry_ref: APPROVED_DATA_PROCESSORS
  risk_policy_ref: APPROVED_RELEASE_RISK_AND_EXCEPTION_RULES
  independent_review_high_risk: as_approved
  untrusted_client_supplied_label: reject

classification:
  label_states:
    - VERIFIED
    - PROPOSED
    - INHERITED_VALID
    - STALE
    - CONFLICTED
    - UNKNOWN
    - EXCEPTION_APPROVED
  unknown_handling: NO_UNAPPROVED_RAW_EGRESS_AND_REVIEW
  stale_or_conflicted_handling: INVALIDATE_HIGH_RISK_DECISIONS
  downgrade_requires_authority: true
  semantic_field_identity: canonical_lineage
  source_connector_health: required

expected_control_dimensions:
  - source_and_field_ref
  - source_and_policy_version
  - verified_actor
  - tenant_and_record_scope
  - action
  - purpose
  - recipient
  - necessary_fields
  - lifecycle_state
  - pep_id
  - evidence_plan_id

controls:
  customer_status:
    actor: VERIFIED_ORDER_OWNER
    action: VIEW_STATUS
    purpose: VIEW_DELIVERY_STATUS
    approved_fields:
      - ORDER_REF
      - DELIVERY_STATUS
      - ESTIMATED_DELIVERY_AT
    excluded_fields:
      - RECIPIENT_PHONE
      - PAYMENT_CREDENTIAL_REF
      - SUPPORT_NOTE
    expected_effect: OMIT_UNNECESSARY
    peps:
      - SERVER_RECORD_TENANT_AUTH
      - SQL_QUERY_PROJECTION
      - RESPONSE_DTO_ALLOWLIST
      - ERROR_RESPONSE_SCHEMA
      - GATEWAY_APM_LOG_ALLOWLIST
  masked_support:
    action: VIEW_MASKED_CONTACT
    purpose: ASSIGNED_SUPPORT_CASE
    effect: SERVER_SIDE_MASKED_ONLY
    raw_export_permission: separate_required
  event_status:
    action: PUBLISH_STATUS_EVENT
    allowed_fields_ref: APPROVED_EVENT_V2_SCHEMA
    validate: [BODY, KEY, HEADERS, DLQ, RETENTION]
  cloud_export:
    action: EXPORT_DATA
    requires: [APPROVED_RECIPIENT, SCOPED_IAM, FIELDS, ROWS,
               CLASSIFICATION_LABEL, RETENTION, COPY_LEDGER]
  rag_support:
    action: RETRIEVE_CONTEXT
    requires: [SOURCE_ACL, TENANT_SCOPE, PURPOSE,
               TOOL_FIELD_PROJECTION, APPROVED_PROVIDER]

lifecycle:
  source_copy_disposition_separate: true
  legal_hold_checked_before_delete: true
  deletion_accepted_is_not_disposed: true
  restore_reapplies_current_policy_and_tombstones: true
  backup_retention_from_authorized_schedule: true
  historical_external_copies: REPORT_PENDING_OR_UNKNOWN

verification:
  current_deployment_readback: required
  positive_and_negative_tests: required
  runtime_field_and_record_authorization: required
  success_and_error_paths: required
  source_health_and_capability: required
  copied_or_derived_data_paths: when_applicable
  evidence_ref_and_freshness: required
  no_verified_without_current_evidence: true

go_no_go:
  proven_unapproved_sensitive_egress: BLOCK_AND_INCIDENT_REVIEW
  missing_required_pep: BLOCK_OR_AUTHORIZED_RISK_PROCESS
  unknown_high_risk_extraction: HOLD_FOR_REVIEW
  legitimate_business_flow_broken: BLOCK_FOR_CORRECTION
  incomplete_minor_evidence: EXPLICIT_RISK_OWNER_DECISION
  waiver_requires_scope_approver_expiry: true

invalidation_triggers:
  - new_field_schema_or_label
  - actor_role_or_access_policy_changed
  - new_recipient_export_or_saas_processor
  - logging_sdk_or_dlp_rule_changed
  - ai_provider_tool_or_rag_index_changed
  - backup_restore_or_cdc_replay
  - retention_hold_or_deletion_changed
  - source_health_lost
  - authorization_regression_or_incident

monitoring:
  expected_obligation_coverage: required
  verified_pep_coverage: required
  high_risk_bypass_alerts: required
  unknown_or_partial_scopes: required
  residual_copy_outcomes: required
  last_verified_at_and_source_health: required
~~~

### 24.1. YAML tags không tạo security

Một object có nhãn Restricted nhưng cloud IAM không sử dụng tag thì không được bảo vệ. YAML chỉ mô tả expected obligations; verifier phải test PEP.

### 24.2. Hạn chế blanket deny

Nếu PEP fail, không tự ALLOW_RAW; policy có thể có approved limited fallback giữ safety/Availability. Mục tiêu đúng là đúng dữ liệu cho đúng action, không phải mọi request bị deny.

### 24.3. Không hardcode legal deadlines

YAML dùng policy registry refs vì retention/deletion/incident deadlines phụ thuộc applicable law/contracts/approved schedules, không mặc định một số ngày trong bài học.

## 25. PostgreSQL: source, nhãn, obligations và evidences

Mẫu PostgreSQL dưới minh họa cấu trúc đủ để truy vấn “nhãn đã có nhưng PEP chưa verified?”. Production cần composite tenant keys/FKs, RLS/ABAC, typed enums/constraints, audit events, indexes, idempotent ingestion, migration/versioning và retention của evidence.

~~~sql
CREATE TABLE production_data_assets (
    asset_ref              TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    source_ref             TEXT NOT NULL,
    asset_kind             TEXT NOT NULL,
    source_schema_ref      TEXT NOT NULL,
    accountable_owner_ref  TEXT,
    expected_scope_state   TEXT NOT NULL,
    source_health_state    TEXT NOT NULL,
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE production_field_labels (
    label_fact_ref         TEXT PRIMARY KEY,
    asset_ref              TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    taxonomy_version_ref   TEXT NOT NULL,
    sensitivity_label_ref  TEXT NOT NULL,
    label_state            TEXT NOT NULL,
    provenance_ref         TEXT,
    approved_owner_ref     TEXT,
    source_version_ref     TEXT NOT NULL,
    verified_at            TIMESTAMPTZ,
    FOREIGN KEY (asset_ref)
      REFERENCES production_data_assets(asset_ref),
    UNIQUE (asset_ref, canonical_field_ref, source_version_ref)
);

CREATE TABLE production_control_obligations (
    obligation_ref         TEXT PRIMARY KEY,
    asset_ref              TEXT NOT NULL,
    canonical_field_ref    TEXT,
    actor_profile_ref      TEXT NOT NULL,
    action_ref             TEXT NOT NULL,
    purpose_ref            TEXT NOT NULL,
    recipient_ref          TEXT NOT NULL,
    expected_effect        TEXT NOT NULL,
    expected_pep_ref       TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    obligation_state       TEXT NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL,
    FOREIGN KEY (asset_ref)
      REFERENCES production_data_assets(asset_ref)
);

CREATE TABLE production_control_verifications (
    verification_ref       TEXT PRIMARY KEY,
    obligation_ref         TEXT NOT NULL,
    deployment_version_ref TEXT NOT NULL,
    verification_state     TEXT NOT NULL,
    tested_actor_profile   TEXT NOT NULL,
    tested_action_ref      TEXT NOT NULL,
    tested_boundary_ref    TEXT NOT NULL,
    source_health_state    TEXT NOT NULL,
    evidence_ref           TEXT,
    verified_at            TIMESTAMPTZ NOT NULL,
    verifier_role_ref      TEXT NOT NULL,
    FOREIGN KEY (obligation_ref)
      REFERENCES production_control_obligations(obligation_ref)
);

CREATE TABLE production_release_decisions (
    decision_ref           TEXT PRIMARY KEY,
    environment_ref        TEXT NOT NULL,
    release_version_ref    TEXT NOT NULL,
    policy_version_ref     TEXT NOT NULL,
    decision_code          TEXT NOT NULL,
    approved_actor_ref     TEXT,
    evidence_bundle_ref    TEXT,
    reason_code            TEXT NOT NULL,
    decision_at            TIMESTAMPTZ NOT NULL
);
~~~

### 25.1. Một control per exact profile/PEP

Một source field có thể có nhiều obligation rows cho API output, export, event/log và derived copies. Nếu tất cả gộp một row “DATA_CONFIDENTIAL”, không thể biết PEP nào thiếu.

### 25.2. Tenant correctness chưa được enforce đầy đủ trong ví dụ

Foreign keys chỉ theo asset_ref/obligation_ref không ràng child.tenant==parent. Production cần composite tenant keys, trusted actor context, RLS và authorization; đừng cho request tự chọn tenant.

### 25.3. Write access tới verification phải tách

Client/service developer không tự ghi verification_state=VERIFIED; cần trusted evaluator/verifier và append-only audit/provenance. Một bảng DB không biến evidence thiếu thành evidence thật.

### 25.4. Evidence và catalog cũng có data lifecycle

Field names, recipient IDs, bug details có thể tiết lộ hệ thống nhạy cảm; apply reader/export authorization, retention/hold và no raw samples.

## 26. SQL: tìm label có nhưng control chưa verified

Truy vấn dưới lấy **current qualifying verification** trong một authorized tenant/scope và current deployment/policy. Nếu không có verification hoặc không đủ freshness/health thì report chưa verified. Nó không tự chứng minh exploitability.

~~~sql
WITH current_evidence AS (
  SELECT DISTINCT ON (v.obligation_ref)
      v.obligation_ref,
      v.verification_state,
      v.source_health_state,
      v.evidence_ref,
      v.verified_at
  FROM production_control_verifications v
  WHERE v.deployment_version_ref = :current_release_ref
  ORDER BY
      v.obligation_ref,
      v.verified_at DESC,
      v.verification_ref DESC
)
SELECT
    o.obligation_ref,
    o.asset_ref,
    o.canonical_field_ref,
    o.action_ref,
    o.expected_effect,
    o.expected_pep_ref,
    o.policy_version_ref,
    COALESCE(v.verification_state, 'NO_EVIDENCE') AS verdict,
    v.source_health_state,
    v.verified_at
FROM production_control_obligations o
JOIN production_data_assets a
  ON a.asset_ref = o.asset_ref
LEFT JOIN current_evidence v
  ON v.obligation_ref = o.obligation_ref
WHERE a.tenant_scope_ref = :authorized_tenant_scope_ref
  AND o.policy_version_ref = :current_policy_ref
  AND o.obligation_state = 'ACTIVE'
  AND (
      v.obligation_ref IS NULL
      OR v.verification_state <> 'VERIFIED_IN_SCOPE'
      OR v.source_health_state <> 'HEALTHY'
      OR v.evidence_ref IS NULL
      OR v.verified_at < :freshness_cutoff
  )
ORDER BY o.action_ref, o.asset_ref;
~~~

### 26.1. Latest per deployment không đủ cho all paths

Nếu một obligation cần multiple distinct actor/path/sink tests, thiết kế verification facts hoặc requirement subdivisions tương ứng. Một test success path không overwrite failure ở error path.

### 26.2. Policy version/target scope pinning

Query lọc current_policy_ref nhưng verification table chưa lưu policyVersion riêng; production cần binding qua obligation revision và immutable evidence to policy/version, không dùng stale result từ old rule.

### 26.3. Empty output chưa phải all good

Nếu expected obligation materializer lỗi khiến bảng production_control_obligations rỗng, truy vấn sẽ trả 0; phải đối chiếu expected population từ inventory+approved policy riêng.

## 27. SQL: reconciliation expected vs materialized controls

Một view governed_expected_production_obligations phải được tạo **từ inventory và policy** chứ không được suy từ bảng obligation đã insert. Ví dụ truy vấn tìm thiếu materialization:

~~~sql
SELECT
  e.asset_ref,
  e.canonical_field_ref,
  e.action_ref,
  e.expected_pep_ref,
  e.policy_version_ref
FROM governed_expected_production_obligations e
LEFT JOIN production_control_obligations o
  ON o.asset_ref = e.asset_ref
 AND o.canonical_field_ref IS NOT DISTINCT FROM
     e.canonical_field_ref
 AND o.action_ref = e.action_ref
 AND o.expected_pep_ref = e.expected_pep_ref
 AND o.policy_version_ref = e.policy_version_ref
 AND o.obligation_state = 'ACTIVE'
WHERE e.tenant_scope_ref = :authorized_tenant_scope_ref
  AND o.obligation_ref IS NULL;
~~~

### 27.1. Source/connector 403 vẫn trong expected population

Một unobservable SaaS source hoặc OCR-unsupported attachment không tự bị loại khỏi scope. Tạo Unknown/coverage gap với owner và risk review.

### 27.2. Decommission/copy consistency

Primary source đã decommission nhưng exported historical copies/backup còn retention obligations. Reconciliation cần source/copy distinction và effective date, tránh drop obligations sớm.

### 27.3. No policy match cũng là gap

Nếu label mới được tạo nhưng evaluator chưa biết mapping to PEP, expected rule gap phải xuất hiện như finding. Không ngầm cấp default ALLOW.

## 28. SQL: sample snapshot readiness breakdown

Dùng counts trên obligations đã materialized với qualified current evidence, đồng thời báo expected-vs-actual riêng:

~~~sql
WITH qualified AS (
  SELECT DISTINCT ON (v.obligation_ref)
    v.obligation_ref,
    v.verification_state,
    v.source_health_state,
    v.evidence_ref,
    v.verified_at
  FROM production_control_verifications v
  WHERE v.deployment_version_ref = :current_release_ref
  ORDER BY v.obligation_ref, v.verified_at DESC
)
SELECT
  o.action_ref,
  o.expected_effect,
  COUNT(*) AS materialized_obligations,
  COUNT(*) FILTER (
    WHERE q.verification_state = 'VERIFIED_IN_SCOPE'
      AND q.source_health_state = 'HEALTHY'
      AND q.evidence_ref IS NOT NULL
      AND q.verified_at >= :freshness_cutoff
  ) AS verified_obligations,
  COUNT(*) FILTER (
    WHERE q.obligation_ref IS NULL
       OR q.verification_state <> 'VERIFIED_IN_SCOPE'
       OR q.source_health_state <> 'HEALTHY'
       OR q.evidence_ref IS NULL
       OR q.verified_at < :freshness_cutoff
  ) AS unverified_obligations
FROM production_control_obligations o
JOIN production_data_assets a ON a.asset_ref = o.asset_ref
LEFT JOIN qualified q ON q.obligation_ref = o.obligation_ref
WHERE a.tenant_scope_ref = :authorized_tenant_scope_ref
  AND o.policy_version_ref = :current_policy_ref
  AND o.obligation_state = 'ACTIVE'
GROUP BY o.action_ref, o.expected_effect
ORDER BY o.action_ref;
~~~

### 28.1. Tránh coi snapshot gauge là event count

Verified count có thể giảm sau schema/label change hoặc invalidated proof; không dùng monotonic increase() trên những snapshot counts.

### 28.2. “100% verified” cần biết denominator

Với \(\lvert E\rvert\) expected obligations và \(\lvert V\rvert\) qualified verified, \(\text{coverage}=\lvert V\rvert/\lvert E\rvert\) nếu E không rỗng. Khi E rỗng, N/A; khi inventory partial, báo coverage limitation.

### 28.3. Positive and negative test acceptance

Một PEP deny mọi access có thể đạt “không lộ raw”, nhưng fail legitimate functionality. Chỉ tính VERIFIED khi **required fields available và unauthorized fields absent** theo context.

## 29. Release stages: readiness, preflight, canary, promote, rollback

Bộ checklist cần được chạy theo state transitions, không chỉ duyệt một lần rồi không có recheck.

~~~mermaid
flowchart TD
  A["DATA_SCOPE_APPROVED"] --> B["LABEL_AND_POLICY_VERIFIED"]
  B --> C["PEP_MAPPING_AND_CONFIGURATION"]
  C --> D{"Pre-deploy tests and expected controls complete?"}
  D -->|No| X["HOLD / BLOCK / approved risk action"]
  D -->|Yes| E["CANARY_DEPLOY"]
  E --> F["Actual runtime/effective permissions verification"]
  F --> G{"Positive/negative/sinks/health pass?"}
  G -->|No| R["Contain/rollback safe release"]
  G -->|Yes| H["AUTHORIZED_PROMOTION_DECISION"]
  H --> I["FULL_ROLLOUT_MONITOR"]
  I --> J{"Drift, copy leakage or incident?"}
  J -->|Yes| R
  J -->|No| K["PERIODIC_AND_EVENT_REVIEW"]
  R --> L["Reapply current holds/tombstones/access"]
  L --> B
~~~

### 29.1. Preflight

Review data scope, owner, schema, policy version, flags, expected PEPs, nonprod test outcomes, required account permissions, active exceptions and historical copies.

### 29.2. Canary

Canary vào một cohort rõ tenant/role/context theo risk; test actual deployed DTO/ACL/logs/export sinks, không chỉ HTTP 200. Không bật debug raw payload để chụp evidence.

### 29.3. Promotion decision

Release owner cần risk review/ref, current evidence, open critical findings, rollback plan, proper approvals, monitoring coverage. “CI xanh” có thể chưa đủ với cloud IAM hoặc SaaS permissions thay đổi sau deploy.

### 29.4. Rollback không quay lại chính sách lỗi thời

Rollback code có thể tái mở old API trả raw/role rộng. Trước/ sau rollback, reapply current policy labels, access, holds, deletion/correction tombstones và source/target schema compatible gates.

### 29.5. Disable unsafe feature thay vì dừng mọi thứ khi có thể

Nếu chỉ raw export có lỗi, policy-approved feature flag có thể tắt export trong khi minimal status vẫn hoạt động; cần bảo đảm mọi entrypoint đều tắt và test.

## 30. Exception và sign-off package trước production

### 30.1. Thông tin bắt buộc của exception

exceptionRef, affected subject/action/recipient/PEP, reason, residual risk, compensating control, owner, approver authority, approvedAt, expiresAt, revalidation trigger, evidenceRef và rollback/termination plan.

### 30.2. Không “waive Unknown” không giới hạn

Nếu chưa biết external SaaS có raw copies hay không, exception có thể ghi limitation/risk owner và follow-up, nhưng không chuyển trạng thái unknown thành verified disposed hoặc compliant.

### 30.3. Sign-off record

| Trường | Nội dung |
|---|---|
| Release/source/policy refs | Exact deployment/data profile/version |
| Data owners | Classification, purpose and necessary fields |
| System/PEP owners | API, DB, export, event, log, cloud, AI, backup |
| Tester/verifier | Identity and independent role where required |
| Passed tests | Scoped positive/negative/data-plane evidence |
| Open findings | Risk tier, owner, duePolicyRef, containment |
| Unknown/partial | Unsupported sources, vendor limitations |
| Copy dispositions | Verified, Pending, Held, Unknown per scope |
| Exception | Authority, justification, expiry, controls |
| Go/no-go decision | GO/NO_GO/CONDITIONAL with exact meaning |
| Observability | Alerts, source health, drift detectors |
| Rollback | Safe rollback, restore and tombstone checks |
| Next review | Periodic/event triggers |

### 30.4. No-go phải tạo một hành động cụ thể

Một status BLOCK không chỉ nằm trên dashboard. Cần assigned remediation, owner, priority, gate recheck criteria và update tới release plan theo process.

### 30.5. Có thể Go with an authorized exception nhưng không biến nó thành PASS

Nếu production change có waiver hợp lệ thì report CONDITIONAL/RISK_ACCEPTED_IN_SCOPE kèm residual risk; compliance outcome vẫn phải phân biệt khỏi verified enforcement.

## 31. Java 17: release gate từ trusted facts và chứng cứ runtime

Một gate có thể giúp ngăn tình huống “label có nhưng control chưa chạy” bằng cách so **trusted label**, **binding tới PEP**, **actual runtime verification**, **necessary business behavior** và **scope/copy limitations**. Mẫu thuần Java dưới không truy cập production; facts phải được nạp từ approved registries và verification adapters.

~~~java
import java.util.Objects;

enum GateEffect {
    READY_WITHIN_SCOPE,
    HOLD_FOR_REVIEW,
    BLOCK
}

record LabelReadinessFacts(
    String assetRef,
    String policyVersionRef,
    String currentDeploymentRef,
    boolean sourceOwnerResolved,
    boolean currentLabelAndProvenanceVerified,
    boolean purposeAndRecipientApproved,
    boolean tenantAndResourceScopeVerified
) {}

record PepReadinessFacts(
    boolean expectedObligationsMaterialized,
    boolean allRequiredPolicyBindingsExist,
    boolean relevantPepsDeployed,
    boolean actualDeniedPathsRejected,
    boolean actualAllowedPathsFunctional,
    boolean forbiddenRawFieldsAbsentAtBoundary,
    boolean errorAndApplicableSinkPathsVerified,
    boolean sourceHealthSufficient,
    boolean evidenceFreshAndVersionMatched
) {}

record LifecycleReadinessFacts(
    boolean applicableHoldAndRetentionChecked,
    boolean deletionAndRestoreGatesVerified,
    boolean applicableCopyInventoryAccountedFor,
    boolean noUnapprovedExternalRecipient
) {}

record ReleaseGateDecision(
    GateEffect effect,
    String reasonCode
) {
    boolean ready() {
        return effect == GateEffect.READY_WITHIN_SCOPE;
    }
}

public final class ProductionLabelControlGate {

    public ReleaseGateDecision evaluate(
        LabelReadinessFacts label,
        PepReadinessFacts pep,
        LifecycleReadinessFacts lifecycle
    ) {
        Objects.requireNonNull(label, "label");
        Objects.requireNonNull(pep, "pep");
        Objects.requireNonNull(lifecycle, "lifecycle");

        if (label.assetRef() == null
            || label.assetRef().isBlank()
            || label.policyVersionRef() == null
            || label.currentDeploymentRef() == null) {
            return hold("MISSING_SCOPE_OR_VERSION");
        }
        if (!label.sourceOwnerResolved()
            || !label.currentLabelAndProvenanceVerified()) {
            return hold("LABEL_OWNER_OR_PROVENANCE_UNKNOWN");
        }
        if (!label.purposeAndRecipientApproved()) {
            return block("PURPOSE_OR_RECIPIENT_UNAPPROVED");
        }
        if (!label.tenantAndResourceScopeVerified()) {
            return block("RESOURCE_AUTHORITY_NOT_VERIFIED");
        }
        if (!pep.expectedObligationsMaterialized()
            || !pep.allRequiredPolicyBindingsExist()) {
            return block("LABEL_WITHOUT_REQUIRED_CONTROLS");
        }
        if (!pep.relevantPepsDeployed()) {
            return block("REQUIRED_PEP_NOT_DEPLOYED");
        }
        if (!pep.sourceHealthSufficient()
            || !pep.evidenceFreshAndVersionMatched()) {
            return hold("RUNTIME_EVIDENCE_UNRELIABLE");
        }
        if (!pep.actualDeniedPathsRejected()
            || !pep.forbiddenRawFieldsAbsentAtBoundary()
            || !pep.errorAndApplicableSinkPathsVerified()) {
            return block("UNAPPROVED_DATA_ACCESS_OR_EGRESS");
        }
        if (!pep.actualAllowedPathsFunctional()) {
            return block("LEGITIMATE_BUSINESS_FLOW_BROKEN");
        }
        if (!lifecycle.applicableHoldAndRetentionChecked()
            || !lifecycle.deletionAndRestoreGatesVerified()) {
            return block("LIFECYCLE_OR_RESTORE_GATE_MISSING");
        }
        if (!lifecycle.noUnapprovedExternalRecipient()) {
            return block("EXTERNAL_RECIPIENT_NOT_APPROVED");
        }
        if (!lifecycle.applicableCopyInventoryAccountedFor()) {
            return hold("COPY_INVENTORY_OR_OUTCOMES_PARTIAL");
        }

        return new ReleaseGateDecision(
            GateEffect.READY_WITHIN_SCOPE,
            "LABEL_TO_CONTROL_VERIFIED_FOR_APPROVED_SCOPE"
        );
    }

    private static ReleaseGateDecision hold(String reason) {
        return new ReleaseGateDecision(
            GateEffect.HOLD_FOR_REVIEW, reason
        );
    }

    private static ReleaseGateDecision block(String reason) {
        return new ReleaseGateDecision(
            GateEffect.BLOCK, reason
        );
    }
}
~~~

### 31.1. Gate này cố tình không có automatic waiver

Trường hợp copy inventory partial có thể được risk owner chấp thuận trong quy trình ngoại lệ **riêng**, nhưng không làm hàm trả READY. Production evaluator có thể lưu một quyết định CONDITIONAL_RELEASE được authority ký; không biến một incomplete copy inventory thành true giả.

### 31.2. Booleans là kết quả kiểm, không phải client fields

Đừng cho frontend hoặc CI user tự gửi actualDeniedPathsRejected=true; adapters phải đọc current deployment configs, contract test reports và target effective permissions. Cần evidence provenance, actor, time và limitations.

### 31.3. Gate không thay PEP tại request runtime

Một release assessment PASS không tự deny một HTTP request sai quyền. Actual API, export, broker, cloud và restore services vẫn phải kiểm policy trên từng action.

### 31.4. Scope của lỗi cần đủ chi tiết

Lý do UNAPPROVED_DATA_ACCESS_OR_EGRESS cho biết gate fail, nhưng remediation finding phải mang obligationRef, source/target/actor/action, tested path/version, severity và safe evidenceRef, không raw sample.

## 32. Spring Boot: chuẩn bị sign-off từ trusted fact sources

Production readiness assessment nên là workflow chỉ đọc facts từ authoritative providers. Caller được phép yêu cầu đánh giá nhưng không được tự chọn classification/owner/verification states.

~~~java
import org.springframework.stereotype.Service;

interface ApprovedProductionFacts {
    LabelReadinessFacts label(String releaseGateRef);
    PepReadinessFacts pep(String releaseGateRef);
    LifecycleReadinessFacts lifecycle(String releaseGateRef);
}

interface GovernanceReviewPermission {
    void requireEvaluate(String releaseGateRef);
    String currentReviewerRef();
}

interface ReleaseGateAudit {
    void recordAssessment(
        String releaseGateRef,
        String actorRef,
        String reasonCode
    );
}

record ReadinessAssessment(
    String releaseGateRef,
    String effect,
    String reasonCode
) {}

@Service
public final class LabelControlReadinessService {
    private final ApprovedProductionFacts facts;
    private final GovernanceReviewPermission permission;
    private final ReleaseGateAudit audit;
    private final ProductionLabelControlGate gate;

    public LabelControlReadinessService(
        ApprovedProductionFacts facts,
        GovernanceReviewPermission permission,
        ReleaseGateAudit audit,
        ProductionLabelControlGate gate
    ) {
        this.facts = facts;
        this.permission = permission;
        this.audit = audit;
        this.gate = gate;
    }

    public ReadinessAssessment evaluate(String releaseGateRef) {
        permission.requireEvaluate(releaseGateRef);

        LabelReadinessFacts label =
            facts.label(releaseGateRef);
        PepReadinessFacts pep =
            facts.pep(releaseGateRef);
        LifecycleReadinessFacts lifecycle =
            facts.lifecycle(releaseGateRef);

        ReleaseGateDecision decision =
            gate.evaluate(label, pep, lifecycle);

        audit.recordAssessment(
            releaseGateRef,
            permission.currentReviewerRef(),
            decision.reasonCode()
        );

        return new ReadinessAssessment(
            releaseGateRef,
            decision.effect().name(),
            decision.reasonCode()
        );
    }
}
~~~

### 32.1. Spring dependency injection

ProductionLabelControlGate cần được đăng ký thành Spring bean qua @Bean hoặc @Component; ví dụ chủ ý là logic rời, chưa phải ứng dụng runnable. Hệ thật cần authentication, request validation, typed errors, tenant-aware authorization và transaction/outbox.

### 32.2. TOCTOU và policy drift

Nhãn, role grants, release version hoặc retention rule có thể đổi giữa đọc facts và approve. Assessment phải pin snapshotRef/policyVersion, revalidate gần promotion và invalidation khi source thay, không dựa một lần đánh giá trước đó.

### 32.3. Không cho assessment endpoint tạo raw access

Review endpoint chỉ trả effect/reasonCode/opaque refs; detailed evidence ở vault được phân quyền riêng. Nếu user hỏi releaseGateRef của tenant khác, permission phải deny trước khi tải facts.

### 32.4. Audit không tự đủ nếu thiếu data-plane proof

Một dòng APPROVED trong DB là decision governance; actual PEP vẫn phải được kiểm trong production. Nếu audit write fail, workflow phải xử lý error thay vì thông báo completed giả.

## 33. JUnit: negative/positive tests cho release gate

Tests sau dùng Java 17 và JUnit Jupiter. Chúng kiểm branch logic và demo fail-safe semantics, **không thay thế tests chạy trên HTTP, SQL, broker, cloud IAM và sinks thực**.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class ProductionLabelControlGateTest {
    private final ProductionLabelControlGate gate =
        new ProductionLabelControlGate();

    private LabelReadinessFacts label(boolean current) {
        return new LabelReadinessFacts(
            "asset-synthetic",
            "policy-v3",
            "deployment-synthetic-v5",
            true,
            current,
            true,
            true
        );
    }

    private PepReadinessFacts pep(
        boolean policyBound,
        boolean negativePass,
        boolean positivePass,
        boolean runtimeHealthy
    ) {
        return new PepReadinessFacts(
            true,
            policyBound,
            true,
            negativePass,
            positivePass,
            true,
            true,
            runtimeHealthy,
            runtimeHealthy
        );
    }

    private LifecycleReadinessFacts lifecycle(
        boolean copiesKnown
    ) {
        return new LifecycleReadinessFacts(
            true, true, copiesKnown, true
        );
    }

    @Test
    void labelOnlyMustNotPass() {
        var decision = gate.evaluate(
            label(true), pep(false, true, true, true),
            lifecycle(true)
        );
        assertEquals(GateEffect.BLOCK, decision.effect());
        assertEquals(
            "LABEL_WITHOUT_REQUIRED_CONTROLS",
            decision.reasonCode()
        );
    }

    @Test
    void unknownLabelNeedsReview() {
        var decision = gate.evaluate(
            label(false), pep(true, true, true, true),
            lifecycle(true)
        );
        assertEquals(
            GateEffect.HOLD_FOR_REVIEW,
            decision.effect()
        );
    }

    @Test
    void wrongActorCanReadIsBlocker() {
        var decision = gate.evaluate(
            label(true), pep(true, false, true, true),
            lifecycle(true)
        );
        assertEquals(GateEffect.BLOCK, decision.effect());
        assertEquals(
            "UNAPPROVED_DATA_ACCESS_OR_EGRESS",
            decision.reasonCode()
        );
    }

    @Test
    void denyAllIsNotGoodControl() {
        var decision = gate.evaluate(
            label(true), pep(true, true, false, true),
            lifecycle(true)
        );
        assertEquals(GateEffect.BLOCK, decision.effect());
        assertEquals(
            "LEGITIMATE_BUSINESS_FLOW_BROKEN",
            decision.reasonCode()
        );
    }

    @Test
    void scannerOutageDoesNotBecomeCleanPass() {
        var decision = gate.evaluate(
            label(true), pep(true, true, true, false),
            lifecycle(true)
        );
        assertEquals(
            GateEffect.HOLD_FOR_REVIEW,
            decision.effect()
        );
    }

    @Test
    void unknownCopyDispositionRequiresDecision() {
        var decision = gate.evaluate(
            label(true), pep(true, true, true, true),
            lifecycle(false)
        );
        assertFalse(decision.ready());
        assertEquals(
            "COPY_INVENTORY_OR_OUTCOMES_PARTIAL",
            decision.reasonCode()
        );
    }

    @Test
    void validBoundariesPermitOnlyScopedReadiness() {
        var decision = gate.evaluate(
            label(true), pep(true, true, true, true),
            lifecycle(true)
        );
        assertTrue(decision.ready());
        assertEquals(
            "LABEL_TO_CONTROL_VERIFIED_FOR_APPROVED_SCOPE",
            decision.reasonCode()
        );
    }
}
~~~

### 33.1. Ready chỉ là kết quả của facts trong scope

Test PASS tất cả booleans không chứng minh facts đúng. Production adapters phải có policy-version binding, authority, data-plane verification và source health; attacker không được tự set flags.

### 33.2. Thêm permutation tests

Actor permitted nhưng tenant wrong, error response leaks, export raw, old event DLQ, expired hold, restored deleted record, external vendor unknown, policy cache stale, new schema field và failed copy cleanup đều cần tests ở tầng thích hợp.

### 33.3. Test quality không phụ thuộc raw PII

Sử dụng synthetic order/customer/test secrets, tránh đẩy production identities vào test reports hoặc email. Cấu hình fake outbound SMS/email để không gửi ngoài ý muốn.

## 34. Test matrix: actor, action, resource và expected effect

Không dùng một principal admin duy nhất để test mọi control. Khi quyền lệ thuộc tenant, purpose, assignment, time, record hoặc channel, cần **tập context đại diện theo risk**.

| Actor/action | Resource/condition | Expected effect | Test |
|---|---|---|---|
| Customer VIEW_STATUS | Own authorized order | ALLOW_MINIMAL | Exactly allowed fields |
| Customer VIEW_STATUS | Other customer same tenant | DENY | No data in body/log |
| Customer VIEW_STATUS | Another tenant order | DENY | BOLA/IDOR negative |
| Customer EXPORT_RAW | Own order | DENY unless separately approved | Export URL absent |
| Support VIEW_MASKED_CONTACT | Assigned case | ALLOW_MASKED | No raw value in network |
| Support REVEAL_RAW | Not approved | DENY | No token/lookup bypass |
| Courier READ_CONTACT | Active assigned delivery | Scoped ALLOW_RAW if approved | Task time limit |
| Courier READ_CONTACT | Expired/unassigned task | DENY | Stale cache check |
| Payment job READ_CREDENTIAL_REF | Approved reconciliation | Minimal ref only | Service IAM and query |
| Analytics READ_AGGREGATE | Approved cohort | AGGREGATE | Check inference risk |
| Analyst EXPORT_RAW | Only view dashboard | DENY | Worker enforcement |
| Partner RECEIVE_EVENT | Approved status consumer | Minimal event | Envelope and topic grants |
| Unapproved partner SUBSCRIBE | Restricted topic | DENY | Consumer broker ACL |
| AI support RETRIEVE | Assigned source document | Filtered context | No other tenant chunk |
| AI support RETRIEVE | Another tenant source | DENY/OMIT | Tool gateway negative |
| Operator RESTORE | Approved isolated DR task | Restricted operation | Current hold/tombstone |
| Deletion worker DELETE | Expired row no hold | Approved disposition | Per-copy verified |
| Deletion worker DELETE | Active held row | HOLD | Access remains restricted |
| CI runner READ_PRODUCTION_DUMP | Unapproved test | DENY | Artifact/source guard |

### 34.1. Positive kiểm tra Integrity/Availability

Nếu PEP deny all users thì tất cả negative tests đều xanh nhưng khách/courier không dùng được hệ thống. Mỗi critical feature cần success assertions cho đúng fields và authorized workflows.

### 34.2. Error path cần riêng

Khi user sai quyền, 403 body có thể bị exception handler echo orderRef/phone. Khi SQL lỗi, stack trace/SQL bindings có thể rò. Test negative cả response và sink.

### 34.3. Coverage version

Mỗi test case ghim deployment/schema/policy version và sampled actor context; test API v2 không tự pass legacy v1 route, export v3 hay SaaS copy.

## 35. Integration và end-to-end test strategy theo lớp PEP

Các unit tests mục 33 chỉ chứng minh thuật toán gate, không chứng minh **production IAM, deployed serializers, cloud policies, broker subscriptions, retention và data sinks**. Cần bộ E2E risk-based.

### 35.1. API, DTO và database

- Test Spring Security filters/config thực, không mock bỏ qua authorization.
- Success and denied requests, JSON optional/nested shapes, GraphQL, pagination, errors.
- Runtime SQL projection, field grants/row scopes, stored procedures và ORM lazy loads.
- BOLA cross-tenant, unauthorized same-tenant record, expired assignment and actor delegation.
- Authenticated support masked view, separate raw reveal/export action.
- Mass assignment không sửa được tenant, label, hold, consent hoặc internal flags.
- Cache key/response segregation cho allowed masked/minimal/raw profiles.
- Positive business workflow không trả null status/hỏng chức năng.

### 35.2. Events, logs và SaaS

- Event producers, broker ACL, key/header/body, DLQ và retained old versions.
- Source/target schema evolution và CDC tombstone/replay consistency.
- App/gateway/WAF/APM tracing và query logs không giữ raw synthetic canaries.
- DLP modes (audit-only vs block) thử bằng safe synthetic outbound probes.
- Cloud anonymous object access/signed-link expiry/versions; role grants actual readback.
- External recipient approval/region, vendor copy outcomes và known limitations.

### 35.3. AI, nonproduction và lifecycle

- RAG retrieval/source ACL và tool output trước model, cross-tenant forbidden chunks absent.
- Training/evaluation datasets và provider purpose/retention reviewed.
- Test/CI artifacts synthetic, dump/debug outputs không có real sensitive values.
- Expired records disposed theo approved scope, held records protected.
- Deleted/corrected records không tái hiện sau restore/replay/backfill.
- Backup vault access/immutable retention and isolated restore safety.
- Unscannable/partial sources thành UNKNOWN, có owner và follow-up.

### 35.4. Kiểm nhân tố con người

Policy owner approve label/necessity; security reviewer đánh effective controls; platform owner demo runtime PEP; privacy/records owner xác nhận retention/hold; release approver ký final decision. Không dùng một người tự phê duyệt mọi high-risk fields nếu SoD yêu cầu.

## 36. Metric contract: label control coverage phải có mẫu số đúng

Không lấy “tỷ lệ assets đã gắn nhãn” thay “tỷ lệ requirements được bảo vệ có bằng chứng”.

| Metric | Tính theo scope/version | Không suy ra |
|---|---|---|
| Verified labels | Labels có provenance/current | PEP đã chạy |
| Expected control obligations | Approved policy×inventory×action×boundary | Số unique fields |
| Deployed PEP obligations | Config actual release in scope | Tests đều pass |
| Qualified verified controls | Valid fresh data-plane evidence | Universal compliance |
| Labeled but unverified | Required labeled obligations thiếu proof | Tất cả đều exploit được |
| Proven bypasses | Actual wrong-actor/raw egress | Mọi copies đều exposed |
| High-risk extra fields | Restricted/Unknown outside purpose | % risk loss |
| Required completeness | Legitimate fields actually served | Negative security passed |
| Unknown/partial sources | Planned scope missing visibility | Low sensitivity |
| Evidence freshness | Verified within approved interval | Scan content 100% accurate |
| Copy dispositions | Per-copy Verified/Pending/Held/Unknown | All external erasure |
| Access drift | Effective grants vs approved policies | Only catalog state |
| Remediation verified | Actual readback after fix | Ticket merely Done |

### 36.1. Công thức cơ bản

Với \(O\) là tập expected obligations và \(V\subseteq O\) là tập obligations được qualified verified trong **cùng snapshot/versions**:

\[
C_{\mathrm{control}}=\frac{|V|}{|O|}\quad\text{khi }|O|>0.
\]

Nếu \(|O|=0\), hiển thị N/A, không tự đánh 100%. Nếu inventory thiếu nguồn, report thêm coverage limitation và Unknown.

### 36.2. Đếm obligations khác đếm unique labels

Một field phone xuất hiện ở API, export, Kafka và APM tạo ít nhất bốn control edges. Verified 3/4 không nghĩa dữ liệu “an toàn 75%”; một public export path vẫn có thể là Critical.

### 36.3. Control chưa verified khác proven leak

Status PARTIAL/UNOBSERVABLE là evidence gap; confirmed unauthorized egress là proven bypass. Cả hai không được đánh fully verified, nhưng incident handling có priority khác.

### 36.4. Đo cả positive functionality

Nếu tất cả output 403 thì sensitive field leakage=0 nhưng legitimate customers/couriers không hoạt động. Required-field completeness, authorized action pass rate và Integrity/Availability checks là companion metrics.

## 37. Prometheus/PromQL: quan sát mà không tạo dữ liệu nhạy cảm mới

Exporter chỉ xuất **tổng hợp, low-cardinality labels** như environment, boundary_type, risk_tier, verification_state và source_type. Không đưa customer IDs, phone, orderRef, raw URI, vendor secrets hoặc evidence bearer links vào time-series.

~~~text
label_control_expected_obligations{environment="production",boundary_type="api",risk_tier="high"} 50
label_control_verified_obligations{environment="production",boundary_type="api",risk_tier="high"} 44
label_control_unverified_obligations{environment="production",boundary_type="api",risk_tier="high"} 6
label_control_proven_bypasses{environment="production",boundary_type="api",risk_tier="high"} 1
label_control_unknown_sources{environment="production",source_type="saas"} 2
label_control_excess_restricted_fields{environment="production",boundary_type="api"} 1
label_control_copy_unknown{environment="production",copy_type="external_vendor"} 3
label_control_source_health{environment="production",source_type="api_contract",state="healthy"} 1
label_control_snapshot_timestamp_seconds{environment="production"} 1796040000
~~~

### 37.1. Coverage ratio

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_verified_obligations
)
/
sum by (environment, boundary_type, risk_tier) (
  label_control_expected_obligations
)
~~~

Giữ numerator/denominator cùng snapshot; một denominator absent/zero không thành 100%. Không double count all-tier series nếu đã có per-tier series.

### 37.2. Alert confirmed bypass

~~~promql
sum by (environment, boundary_type, risk_tier) (
  label_control_proven_bypasses
) > 0
~~~

Alert severity route theo approved incident policy; một Restricted raw export có thể chặn promotion ngay dù average coverage gần 100%.

### 37.3. Freshness

~~~promql
time() -
label_control_snapshot_timestamp_seconds{
  environment="production"
}
~~~

So với approved evidence freshness SLO; không tự dùng một ngưỡng chung cho mọi source.

### 37.4. Gauge không là counter

Verified obligations có thể giảm khi source schema/label change hoặc tests invalidated; không dùng rate()/increase() trên snapshot gauge như throughput. Nếu muốn đếm incidents hay remediations per hour, tạo event counter idempotent riêng.

### 37.5. Silent scanner

Zero leak series hoặc missing samples khi connector 403/timeout không đồng nghĩa safe. Dashboard có last healthy timestamp, expected source coverage, unknown count và alert on exporter absence.

## 38. SLO, alert routing và residual risk reporting

Một KPI tỉ lệ cao không được che bypass quan trọng. SLO cần là target approved theo sensitivity/impact, không dùng một tỷ lệ toàn tổ chức áp cho mọi data path.

### 38.1. SLI gợi ý

- Verified obligations theo risk tier, source/recipient boundary.
- Critical/High control gaps và thời gian tồn tại.
- Confirmed unapproved raw field egress, cross-tenant access.
- Positive business flow and necessary-field completeness.
- Unknown/partial source visibility and age of evidence.
- Label drift, policy-version mismatch, new unreviewed fields.
- Historical external copy Pending/Unknown and hold-aware dispositions.
- Error path/log/canary compliance and source health.
- Time to containment and independently verified remediation.
- Exception count/expiry and repeated regressions.

### 38.2. Alert ownership

Security on-call xử lý active public Restricted exposure; app owner xử lý DTO; IAM owner xử lý cloud/export grants; data steward kiểm Unknown labels; records owner cho retention/hold; vendor sponsor theo external copies. Không để cảnh báo thiếu người phụ trách; cảnh báo phải tới đúng workflow/priority.

### 38.3. Không thưởng “số fields bị bỏ” một cách mù

Một status API đã minimal có thể không cần giảm thêm fields. Nếu xóa deliveryStatus để tăng KPI, Integrity/Availability hỏng; mục tiêu là necessary fields đúng, excess fields bằng 0 trong verified scope, quyền hợp lệ và source coverage.

### 38.4. Snapshot scope changes

Coverage giảm khi scanner phát hiện thêm nguồn/copies không nhất thiết là protection kém đi; báo scope delta/version, old vs new denominator và Unknown resolution.

## 39. Change triggers làm mất hiệu lực chứng cứ cũ

Một PEP được verified hôm nay có thể không còn đúng sau release rollback, schema change hoặc vendor import. Thiết kế trigger + periodic reconciliation.

| Trigger | Control phải re-verify | Exposure được ngăn |
|---|---|---|
| Source schema adds raw field | Label + DTO + query + DLP | Mass egress |
| Label upgrade/downgrade | PDP cache, PEP, owner approval | Stale classification |
| Actor role/grant change | IAM/ABAC, effective permissions | Overbroad access |
| New export/recipient/vendor | Field projection, contract, copy ledger | External raw sharing |
| Kafka schema or consumer change | Body/key/headers/topic ACL | Message leak |
| APM/SDK/logger update | Producers/collectors/archives | Raw telemetry |
| New AI tool/model/index | Retrieval ACL + provider scope | Context data leak |
| Retention/hold/deletion rule change | TTL, backups, restore | Over-retention/resurrection |
| Source scanner outage | Coverage/health/verdict | False-green |
| Restore/replay/backfill | Current labels, tombstones | Old raw data returned |
| Legacy endpoint enabled | Server response/error path | Bypass due version |
| Exception expiry | Action permissions and risk owner review | Permanent waiver |
| New nonprod/preview | CI/test data and outbound endpoints | Production PII leak |

### 39.1. Continuous checks không thay review

Runtime canaries phát hiện regressions, còn periodic owner review kiểm purpose/necessity/labels/contracts. Nên có cả hai; event system có thể mất events nên cần reconciliation.

### 39.2. Versioned decision history

Nếu một override/exception đổi, giữ old approval/evidence/expiry history; không overwrite để che gap. Có remediation follow-up/independent verifier khi policy yêu cầu.

## 40. Fail-safe/degraded mode: PEP hoặc nguồn evidence lỗi

### 40.1. PDP/label registry unavailable

Không tự ALLOW_RAW. Approved fallback có thể deny export/raw action hoặc phục vụ minimal pre-approved response với cache validity ngắn, tùy business safety/Availability. Test stale cache version, source policy upgrades và offline modes.

### 40.2. DLP outage

Nếu external raw egress phụ thuộc blocking DLP, không tự chuyển sang audit-only hoặc allow-all để không ảnh hưởng deployment. Có thể defer export hoặc route controlled exception, theo approved authority.

### 40.3. Scanner/monitoring outage

Không kết luận no leak khi không thấy findings. Gate evidence=UNKNOWN, có owner/escalation, exporter/source health alert và re-evaluate khi restored.

### 40.4. Log collector outage

Không bật full HTTP payload debug để “tạm theo dõi”; retries/spool/queue có sensitivity/retention/IAM, producer allowlist vẫn giữ. Audit events necessary không bị lược bỏ trái chính sách.

### 40.5. Backup restore emergency

Quy trình DR có thể cần nhanh nhưng vẫn phải restrict environment, privileged timebound identity, current ACL/hold/tombstones trước khi serve, audit và post-use review. Không bỏ PEP chỉ vì backup đã gắn nhãn.

### 40.6. Integration resilience tests

Giả lập policy timeout, label conflict, connector 403/429, partial scan, event loss, broker retry, late deletion tombstone, stale service identity và partial export. Đánh controlled failure behavior và legitimate safe operations.

## 41. Case study: kiểm release Order Status API theo nhãn

### 41.1. Bối cảnh

Order Service (Spring Boot), PostgreSQL, Redis, Kafka, API gateway/APM, cloud exports, partner CRM, backup vault và RAG support assistant. Data owner đã phân loại:

| Field | Label minh họa | Customer status cần? | Expected effect |
|---|---|---|---|
| orderRef | Internal/Linkable | Có | ALLOW_MINIMAL |
| deliveryStatus | Internal | Có | ALLOW_MINIMAL |
| estimatedDeliveryAt | Internal | Có | ALLOW_MINIMAL |
| recipientName | Confidential | Không | OMIT |
| recipientPhone | Confidential | Không | OMIT |
| shippingAddress | Confidential | Không | OMIT |
| customerEmail | Confidential | Không | OMIT |
| paymentCredentialRef | Restricted | Không | OMIT |
| supportNote | Unknown/unstructured | Không | OMIT/REVIEW |
| internalRiskScore | Restricted/derived | Không | OMIT |
| rawPartnerMetadata | Unknown/dynamic | Không | OMIT/REVIEW |
| customerRef | Linkable/Internal | Không | OMIT |

**Baseline** có 12 canonical field identities. Purpose VIEW_DELIVERY_STATUS chỉ cần 3 old fields. v2 target còn thêm một derived approved field deliveryWindow cho ETA UI, nếu có business owner approval và representation/accuracy tests.

### 41.2. Nguy cơ false-green

Data catalog gắn nhãn toàn bộ 12 fields nhưng API v1 trả full entity. Frontend ẩn phone ở UI; Kafka event key còn phone; export worker có raw CSV; APM SDK ghi query string. Dashboard báo “classification 100%” nhưng control coverage chưa có data-plane evidence.

### 41.3. Sửa server boundary

1. Backend kiểm customer/tenant/record entitlement.
2. Repository chọn orderRef, deliveryStatus, ETA; derived field tính hợp lệ, không SELECT *.
3. DTO v2 chỉ gửi 4 approved fields; không thêm masked phone thừa.
4. Error handler/GraphQL/legacy routes có profile tests.
5. Export and courier flows có action-specific PEP, không dùng VIEW_STATUS permission.
6. Logging/gateway/APM, Kafka producer/keys/headers/DLQ được sửa riêng.
7. Existing Redis v1 cache, old events, partner CSV, backups, RAG chunks được đưa vào copy ledger với disposition states.

### 41.4. Số liệu về fields

- Baseline fields = **12**.
- Old fields retained = **3**.
- Verified removed baseline fields tại output boundary = **9**.
- New approved field deliveryWindow = **1**.
- Current target fields = **4**.
- Net field decrease = **12 − 4 = 8**, **khác 9 baseline fields removed**.
- Field reduction ratio trên baseline = **9/12 = 75%** trong API v2 verified scope.
- Necessary-field completeness = **4/4**, nếu actual response và business tests đạt.

Đừng gọi “đã xóa 9 trường trên toàn hệ thống”: source DB, event v1, backup, vendor export có thể vẫn chứa dữ liệu.

### 41.5. Control obligations của cùng case

Giả sử approved inventory/policy materialize **12 control obligations**:

| Group | Expected | Qualified verified | Tình trạng |
|---|---:|---:|---|
| Customer API auth/DTO/success/error | 3 | 3 | VERIFIED_IN_SCOPE |
| DB read projection/tenant filter | 2 | 2 | VERIFIED_IN_SCOPE |
| Export action/recipient control | 1 | 0 | PROVEN_BYPASS |
| Kafka envelope/subscriber policy | 1 | 1 | VERIFIED_CURRENT_EVENT |
| App/gateway/APM log fields | 2 | 1 | PARTIAL_APM |
| SaaS external copy constraints | 1 | 0 | UNKNOWN_RECIPIENT |
| RAG retrieval source ACL | 1 | 1 | VERIFIED_IN_SCOPE |
| Restore/hold/tombstone gates | 1 | 1 | VERIFIED_TEST_SCOPE |
| **Tổng** | **12** | **9** | **3 obligations chưa verified** |

**Verified control coverage = 9/12 = 75%**, nhưng có **confirmed unauthorized raw export**, nên **không GO** theo risk gate minh họa dù overall ratio cao. Đây là điểm khác với field reduction 75%: hai tỷ lệ cùng bằng nhau tình cờ nhưng đo **hai populations hoàn toàn khác**.

### 41.6. Release decision và remediation

Release owner chọn **NO_GO cho raw-export feature**, contain export path, mở incident/security review nếu actual unauthorized exposure. Có thể cho phép scoped minimal customer status nếu PEP đó verified và policy/architecture bảo đảm không có bypass; mọi decision phải có authority và test. APM partial và external copy Unknown có owner/due/review riêng, không đổi thành PASS.

### 41.7. Báo cáo có trách nhiệm

“Status API v2 đã loại có xác minh 9/12 baseline fields tại output boundary và giữ 4/4 necessary fields; 9/12 expected control obligations của portfolio đã verified. Một export PEP có confirmed bypass, APM incomplete và external copy Unknown: **không đạt full release gate**. Đã phân công containment/remediation và per-copy tracking.” 

## 42. Ma trận production acceptance: những điều phải test

| Tình huống | Kết quả mong đợi |
|---|---|
| Catalog has Confidential label, no PEP binding | BLOCK/MISSING_CONTROL |
| PEP configured only in Git, not deployed | UNVERIFIED/BLOCK by policy |
| Label CURRENT but runtime test uses old release | Evidence invalid |
| Source field renamed phone→mobileContact | Canonical lineage preserved |
| New nested dynamic field not classified | UNKNOWN/strict contract action |
| ML classifier PROPOSED label | No automatic Public |
| OCR cannot parse encrypted ZIP | Unknown not safe |
| DLP zero findings, scanner is 403 | Source health gap |
| Authorized customer sees own status | Correct minimal fields |
| Authenticated customer sees other record | DENY, no body leak |
| Customer tenant A requests tenant B | DENY/BOLA prevention |
| Customer status endpoint returns ORM entity | Excess fields fail |
| Client uses CSS hide on phone | Raw response still FAIL |
| Optional error response includes recipientPhone | Error PEP fail |
| Legacy v1 endpoint active with old DTO | Version-specific fail |
| GraphQL nested resolver returns restricted field | Field auth fail |
| Server SQL uses SELECT * to build minimal DTO | DB-read minimization finding |
| DB RLS correct rows but user gets Restricted column | Column/action control gap |
| Query correct fields but wrong tenant join | Record authorization fail |
| Client PATCH classification=Public | Reject/ignore per strict policy |
| Client PATCH tenantRef / holdRef | Server protected attrs |
| Support READ_MASKED but raw export allowed | Action PEP missing |
| Courier authorized task needs raw contact | Scoped positive test pass |
| Courier task expired but raw cache still served | Time/context auth fail |
| Tokenized phone has open lookup endpoint | Token-vault access failure |
| Hash email declared anonymous without review | Linkability finding |
| PDF visual redaction leaves text layer | Redaction failure |
| Export object tagged Restricted but public ACL | Effective IAM fail |
| Signed URL expired but old CSV downloaded | Historical copy still pending |
| SaaS processor adds subprocessor | Recipient review trigger |
| Kafka status body minimal, key contains phone | Envelope leak |
| Kafka unapproved consumer reads event | Broker authorization fail |
| CDC before-image contains raw fields | CDC recipient policy review |
| Kafka v2 clean, v1 DLQ remains | Historical copy state |
| Error DLQ stores full raw failed record | Quarantine/retention failure |
| App logger clean, APM captures raw URL | Observability sink fail |
| Synthetic canary goes into SIEM | Logging PEP failure |
| Prometheus label contains orderRef/email | Metric privacy/cardinality fail |
| DLP rule audit-only but required BLOCK | Enforcement-mode fail |
| DLP policy upgraded but endpoint agent stale | Policy drift |
| RAG chunk without source ACL | Retrieval PEP fail |
| AI model prompt says don't reveal raw | Not a security proof |
| Tool caller obtains other tenant data | Backend tool auth fail |
| Training purpose not approved by data owner | Purpose gate fail |
| CI fixture copies production data | Nonprod protection fail |
| CI screenshot/test log contains raw PII | Secondary copy remediation |
| Retention tag=30d but job stopped | Lifecycle enforcement fail |
| Source row deleted, warehouse record still visible | Copy propagation gap |
| Legal hold active and deletion job purges held record | Hold violation |
| Backup immutable under valid hold | HELD, not erased |
| Restore revives deleted record | Tombstone/restore gate fail |
| Vendor deletion HTTP 202 Accepted | Pending not Verified |
| External vendor refuses copy enumeration | Unknown, sponsor follow-up |
| Deny-all config blocks legitimate status | Positive functionality fail |
| Unknown label auto-transformed to Public | Governance/authorization fail |
| High-risk waiver has no expiry | Rejected/invalid exception |
| High-risk reviewer self-approves when SoD required | Approval violation |
| Source connector only scans first page | PARTIAL/Unknown coverage |
| Monitoring exporter missing series | Missing != zero |
| Expected control table missing source entirely | Reconciliation finding |
| Control verified on one actor, others untested | Scoped verification only |
| Policy changed after evidence snapshot | Reverify |
| Source label upgraded after PEP cache | Cache invalidation review |
| Producer replay resurrects old raw event | Replay policy fail |
| Rollback re-enables vulnerable export | Rollback gate fail |
| No evidenceRef but status VERIFIED | Unsupported verdict |
| EvidenceRef is public bearer URL | Evidence access failure |
| 99% controls verified, one Restricted public exposure | NO_GO/incident route |
| 100% labels assigned, zero runtime PEP test | Labeled, not protected |
| Source code tests pass, production IAM differs | Runtime verification still required |

### 42.1. Có thể chọn subset theo scope nhưng không được xóa rủi ro

Một API không dùng AI/RAG có thể ghi NOT_APPLICABLE_APPROVED cho control đó, với reason/owner; không được đổi một external processor có thật thành N/A chỉ vì chưa có khả năng test.

### 42.2. Sử dụng synthetic data

Fake identities, false tokens/canaries, test tenants, isolated partner endpoints; không tạo thật payment/email/SMS ngoài ý muốn hoặc log real customer support notes.

### 42.3. Test không xác minh hết mọi thời điểm

Bổ sung monitoring for drift sau release; actual verified evidence cần timestamp, policy/source/deployment versions và coverage limitations.

## 43. Runbook: tìm thấy label nhưng PEP bị bỏ qua

1. **Xác định affected scope:** field/source/copyRef, classification/provenance, actor/action/purpose/recipient, deployed version, when observed; dùng controlled evidenceRef, không paste raw values.
2. **Tách confirmed vs unverified:** public/raw response được chứng minh khác với scanner unavailable hoặc policy chưa configured.
3. **Escalate active exposure:** confirmed Restricted public, cross-tenant access, active credential, external raw egress theo incident policy, không chờ review meeting.
4. **Contain đúng path:** disable export, tighten IAM, rollback safely, stop unsafe logging or block output; giữ minimal legitimate flow khi được authority cho phép.
5. **Xem policy binding:** expected control obligation, PDP decision, exact PEP deployment/version, source label state, actor/resource trust.
6. **Kiểm mọi đường phụ:** legacy/errors/GraphQL/admin/bulk, broker keys/headers/DLQ, APM, cache/CDN, object/signed links, SaaS and AI tools.
7. **Đánh giá historical copies:** local CSV, Kafka v1, cloud versions, log spool, warehouse, RAG, backup/DR; trạng thái per-copy.
8. **Kiểm lifecycle:** retention, legal hold, deletion/correction; không xóa destructive vì muốn đóng finding.
9. **Sửa root cause:** DTO/query/ABAC/export PEP/event schema/DLP/cloud policy/log allowlist/AI retrieval ACL, không chỉ đổi label string.
10. **Chạy negative và positive tests:** unauthorized path bị deny/omit; legitimate workflow vẫn đúng.
11. **Readback production:** actual permissions/fields/sinks/current versions; independent verifier khi policy yêu cầu.
12. **Cập nhật evidence/decision:** PROVEN_BYPASS resolved within tested scope, remaining Unknown/Pending/Held, owner/next review.
13. **Theo dõi recurrence:** schema, role, vendor, logging SDK, index, backup restore/rollback.
14. **Đóng remediation khi có chứng cứ:** ticket Done, PR merged hoặc alert suppressed không đủ.

### 43.1. Điểm khó: contain không tự xóa copies

Tắt public link có thể chặn lượt tải mới, nhưng file đã tải còn ở partner; stopped raw logging không xóa old APM archives. Giữ copy ledger, ownership và downstream disposition.

### 43.2. Đừng xóa forensic logs bừa

Sự cố cần preserve approved evidence under access/retention/hold; đồng thời tránh phát sinh raw samples mới. Có forensic vault scoped và cleanup policy.

## 44. Runbook: scanner/label registry/PDP không khả dụng trước release

Một release gate có thể “trông sạch” khi nguồn evidence chết. Runbook cho outage:

1. Đọc last healthy source snapshot, connector type, scan capability, pagination/timeout/403, policy version và data scope.
2. Không coi 0 findings/0 fields là Verified; đánh UNKNOWN/PARTIAL với original expected denominator.
3. Xác định action high-risk có cần BLOCK/DEFER theo approved failure policy; không auto-ALLOW_RAW.
4. Kiểm runtime PEP có đang hoạt động độc lập hay policy-cache stale; kiểm effective IAM/DTO/field output bằng probes an toàn khi khả thi.
5. Khôi phục connector/label registry/PDP với credentials scoped; không hardcode admin access trong scripts.
6. Sau restore, chạy reconciliation expected sources/obligations, re-evaluate schema and label changes missed during outage.
7. Re-run test/verification, pin current versions, update evidence refs.
8. Escalate nếu observed leak; incident separate from availability/degraded-mode tracking.
9. Báo outage window, unobserved paths/copies, compensating controls và sign-off requirement.
10. Không đổi dueAt, evidence freshness hoặc coverage denominator để dashboard đẹp.

### 44.1. Không luôn cần dừng toàn bộ platform

Nếu một evidence scanner phụ trợ lỗi nhưng server-side PEP vẫn enforce proven safe minimal profile, release owner có thể đánh risk decision theo rule. Tuy nhiên không được đánh cùng một trạng thái VERIFIED khi proof thiếu.

### 44.2. Chú ý dữ liệu phát sinh trong outage

New schema fields, vendor exports, event consumers hoặc rollback deploy trong thời gian mất quan sát cần review bù, không chỉ reset heartbeat.

## 45. Review package mẫu trước khi ký GO

Một gói review có thể được trình bày dưới dạng bản ghi:

| Nhóm | Câu xác nhận có thể kiểm | Evidence |
|---|---|---|
| Scope | Đây là release, policy, source/target, purpose, tenant cohorts nào? | ReleaseRef, policy/schemaRefs |
| Labels | Owner/current provenance đầy đủ và Unknown nào còn? | Catalog verified snapshot |
| Necessity | Trường thu/đọc/trả nào thực sự cần? | Approved data profile |
| Actor/action | Rights của VIEW/MASK/RAW/EXPORT/DELETE đã tách? | PDP matrix and tests |
| PEP | Từng obligation có deployed enforcement point? | PEP inventory/config versions |
| Data plane | Allowed fields present, forbidden fields absent? | HTTP/SQL/event/sink proofs |
| Object/recipient | Actual IAM/ACL/contracts/copies đúng? | Cloud/vendor evidence |
| Lifecycle | Retention/holds/deletion/corrections/restore được kiểm? | Copy ledger/outcomes |
| Recovery | Rollback có reintroduce old policy/raw data không? | Safe rollback/DR tests |
| Monitoring | Source health, drift/incident alerts and owners? | Dashboard/alert evidence |
| Open risks | Critical bypass, Unknown/waivers, next actions? | Findings register |
| Decision | Ai được quyền GO/NO_GO/CONDITIONAL? | Authorized sign-off event |

### 45.1. Review feedback dạng câu, không chỉ checkbox

“Đã thử GET status ở deployment v5 với unauthorized tenant B, nhận 403, response/error/log không chứa raw; authorized order owner nhận 4/4 approved fields; export raw vẫn BLOCKED do missing PEP; vendor copy còn Unknown.” Câu này có giá trị hơn “Authorization checked: Yes”.

### 45.2. Waiver cần tách khỏi hoàn tất

CONDITIONAL approval với accepted residual risk phải có reason, scope, expiry, compensating controls, approver; không nhập chung tỷ lệ verified.

## 46. Bài tập tình huống có hướng giải

### A. Catalog 100% labels, PEP 60% verified

**Đề:** Nhóm báo đủ điều kiện go-live vì đã gắn nhãn mọi trường.

**Hướng:** Classification coverage khác control coverage. Tạo expected obligations, đối chiếu actual PEP verifications và high-risk residuals; không suy pass từ 100% labels.

### B. Một source Unknown do scanner lỗi 403

**Đề:** Dashboard thấy zero Restricted fields.

**Hướng:** UNKNOWN/partial, source-health alert, giữ trong denominator, review owner; không auto Public.

### C. User được VIEW_MASKED, tải raw CSV được

**Đề:** UI không hiện nút export nhưng direct URL hoạt động.

**Hướng:** Missing server-side EXPORT_RAW PEP; deny/restrict worker, test direct API and signed URLs, review old downloads.

### D. Status v1 có 12 fields, v2 còn 4 và thêm 1 approved derived field

**Đề:** Biết v2 giữ 3 baseline fields và thêm 1, tính removed và net decrease.

**Hướng:** Removed baseline=9; net decrease=8; scope-specific reduction=9/12=75%. Source/copies vẫn được quản lý riêng.

### E. Source data label Restricted nhưng KMS encrypt tại rest

**Đề:** Có thể cấp mọi employee GetObject?

**Hướng:** Không. Encryption không thay actor/purpose/action effective IAM. Test public/direct read và granted use đúng.

### F. Kafka v2 tối thiểu, v1 DLQ còn phone

**Đề:** Producer mới có được đánh “data erased everywhere”?

**Hướng:** Không. v2 egress control có thể Verified; historical copy Pending/HELD/UNKNOWN theo retention/hold.

### G. Backup cũ có record deleted

**Đề:** Restore phục vụ lại record đã xóa có chấp nhận không?

**Hướng:** Cần current tombstone/hold/correction access gates, isolated restore verification, không re-serve unauthorized records.

### H. AI source document Restricted nhưng vector index filter không dùng ACL

**Đề:** Prompt “không tiết lộ PII” có đủ không?

**Hướng:** Không; tool/retrieval PEP lọc tenant/document/purpose trước model; cross-tenant tests.

### I. Một remediation đã merge PR nhưng test prod fail

**Đề:** Có thể đóng finding?

**Hướng:** Không; actual data-plane readback chưa đạt, root cause còn, giữ owner/next verification.

### J. Control coverage 99% nhưng một public Restricted field

**Đề:** Quyết định theo average ratio?

**Hướng:** Không; incident/NO_GO theo high-risk gate, contain exposed boundary.

### K. Deny-all làm courier không liên lạc được

**Đề:** Có phải privacy success?

**Hướng:** Không; necessary service functionality/Availability fail. Thiết kế scoped raw contact use với assignment/time/action.

### L. Data subject deletion request, SaaS trả 202

**Đề:** Có thể ghi VERIFIED_DISPOSED?

**Hướng:** Chưa. PENDING/recipient-reported tới khi có evidence trong available scope; vendor sponsor follow-up.

## 47. Lộ trình trưởng thành checklist từ thủ công sang continuous assurance

### 47.1. Mức 0 — label-only

Có tag/Excel/catalog nhưng không có policy-to-PEP mapping. Bắt đầu bằng một high-risk flow, xác định purpose, fields, owner, actors, recipients và actual exposure.

### 47.2. Mức 1 — expected obligations

Tạo bảng data label × actor/action/purpose × boundary/PEP, owners, required evidence. Dùng strict server DTO, least privilege, export separation, log allowlists.

### 47.3. Mức 2 — evidence-based release gate

Schema/label diff trigger tests; có positive/negative actor-path integration, source health, copy lifecycle inventory, release sign-off và rollback gates.

### 47.4. Mức 3 — policy versioning và cross-copy assurance

Mapping labels/retention/hold qua API, events, warehouse, vendor, RAG, backup; kiểm actual target state và per-copy dispositions, không chỉ primary DB.

### 47.5. Mức 4 — continuous drift and incident controls

Monitored schema/ACL/recipient/SDK/model changes; synthetic canaries, data-plane verification, risk-based remediation, periodic owner review, source outage alerts and controlled exceptions.

### 47.6. Tránh review fatigue

Không bắt mọi Public static document cùng cadence như active Restricted export, nhưng Unknown/high-risk sources luôn phải có reviewer/trigger. Maturity không đồng nghĩa nhiều checkbox hơn; là **ít bất ngờ hơn nhờ evidence đáng tin**.

## 48. Checklist tổng hợp để review production

### 48.1. Data, label, purpose

- [ ] Inventory gồm assets/copies/sinks/recipients theo approved scope.
- [ ] Nhãn field/record/document/event/derived có provenance và owner.
- [ ] Classification UNKNOWN/STALE/CONFLICTED có handling, không auto-Public.
- [ ] Purpose, actor, action, recipient, tenant/resource entitlement rõ.
- [ ] C/I/A, record lifecycle, hold, legal/contract obligations được xem riêng.
- [ ] Data owner xác định necessary fields/transformations per use-case.
- [ ] PolicyVersions, schemas, release refs và label changes được pin/review.

### 48.2. Enforcement

- [ ] Mỗi expected control obligation có PEP/owner/test mapping.
- [ ] Controller/service không dùng entity/raw Map để trả dữ liệu không cần.
- [ ] Backend row/tenant/field authorization có positive/negative proofs.
- [ ] Server masking/omission phù hợp purpose; VIEW khác EXPORT.
- [ ] Input DTO strict; không tin client role/label/hold/consent claims.
- [ ] SQL/warehouse/cloud/IAM hiệu lực trên deployed resources.
- [ ] Export/cloud object/link/partner egress được restrict and test.
- [ ] Event key/header/body/DLQ, CDC/replay, broker ACL được kiểm.
- [ ] Logs/APM/metrics/CI không tạo raw sensitive copies ngoài purpose.
- [ ] AI/RAG tool retrieval/filter/recipient retention được kiểm.
- [ ] Source/target backup/restore/retention/hold/deletion/correction có gates.
- [ ] Break-glass/exception có scope, owner, audit và expiry.

### 48.3. Assurance and operations

- [ ] Actual release/policy/PEP versions khớp với evidence.
- [ ] Error/legacy/GraphQL/export/SaaS/AI/sink paths có coverage rõ.
- [ ] Không dùng zero scanner findings khi source-health unavailable.
- [ ] Negative tests deny wrong actor/cross-tenant/raw egress.
- [ ] Positive tests giữ necessary fields/business correctness.
- [ ] Known copies có Verified/Pending/Held/Unknown outcomes.
- [ ] Critical bypasses được route incident và không che bằng average KPI.
- [ ] Expected obligations reconciliation không bị mất sources chưa scan.
- [ ] EvidenceRefs scoped/authorized, không chứa raw PII/secrets.
- [ ] Canary/rollback/restore controls được kiểm.
- [ ] Drift monitoring và re-verification triggers còn hoạt động.
- [ ] Authorized release owner ký GO/NO_GO/CONDITIONAL với residual risks.

## 49. Checklist bàn giao, tự kiểm và kết luận

### 49.1. Khi bàn giao cho vận hành

- [ ] Bàn giao inventory/data owner, policy/taxonomy/version refs.
- [ ] Bàn giao PEP mapping theo actor/action/recipient/boundary.
- [ ] Bàn giao synthetic test suite/coverage, runtime evidence và limitations.
- [ ] Bàn giao alert dashboards có source health, expected population, Unknown.
- [ ] Bàn giao runbook PEP bypass, scanner outage, copy deletion/hold and restore.
- [ ] Bàn giao open findings/waivers, expiry, owner và priority.
- [ ] Bàn giao safe rollback/feature flag hành động, không có fail-open.
- [ ] Bàn giao external processors/copy ledger và retention schedule.
- [ ] Bàn giao quyền truy cập evidence, audit và data-minimization rules.
- [ ] Đặt periodic/event-driven review sau schema/recipient/policy changes.
- [ ] Không gọi technical STEP 4 write là academic STEP 6 QA hay production compliance sign-off.

### 49.2. Câu hỏi tự kiểm

1. Nhãn Restricted đã được gán nhưng PEP chưa deploy, có được gọi đã áp control không?
2. Vì sao 100% classified assets chưa phải 100% protected data flows?
3. Một VIEW_MASKED role có được EXPORT_RAW hay không?
4. Nếu field không cần cho purpose, nên OMIT hay chỉ MASK?
5. BOLA cross-tenant khác field-level oversharing ở chỗ nào?
6. Nếu API success v2 đạt nhưng legacy error v1 chưa test, verdict nào đúng?
7. Vì sao KMS encryption không thay actor/recipient authorization?
8. Kafka key/header và APM log phải được kiểm ra sao?
9. Scanner 403 mà dashboard zero findings nói lên điều gì?
10. Khi data hold và backup immutable, trạng thái deletion nào phù hợp?
11. Nếu một external copy còn Unknown, có thể tuyên bố erased everywhere?
12. Prompt cấm lộ PII có thay RAG retrieval PEP được không?
13. Nếu deny-all làm mất necessary status, tại sao không pass?
14. Vì sao release GO phải pin policy/deployment/schema/evidence snapshots?
15. Những event nào cần invalidation/reverify sau production?
16. Khi nào CONDITIONAL/waiver khác VERIFIED_IN_SCOPE?
17. Vì sao một Restricted public exposure không được che bởi verified ratio rất cao?
18. Ai chịu trách nhiệm closure khi vendor đã nhận nhưng chưa chứng minh delete?

### 49.3. Định nghĩa kết quả tốt

Đã áp control theo label không phải một trạng thái trang trí trong catalog. Nó là **bản xác nhận có giới hạn phạm vi** rằng required behaviors đã được triển khai, actual effective rights và representations đã được kiểm, legitimate purposes vẫn được phục vụ, mọi path/sink quan trọng có owner/monitor, còn limitations/holds/copies chưa xử lý được báo đúng trạng thái.

---

**Điểm cần ghi nhớ:** **Production-ready label enforcement** nghĩa là biến **nhãn đáng tin** thành **quyết định theo actor–resource–action–purpose–recipient**, thực thi tại **PEP thật** cho API, DB, export, event, logs, SaaS, AI, CI và lifecycle, rồi chứng minh bằng **positive/negative runtime tests, effective permission readback, source health, evidence current và copy-level outcomes**. Không coi catalog tag, YAML policy, mã hóa, DLP không có cảnh báo, merge PR hay ticket Done là bằng chứng đầy đủ. Một field bị OMIT ở API không đồng nghĩa source, DLQ, vendor hoặc backup đã được xóa; **PENDING, HELD và UNKNOWN phải được trình bày riêng**. Quyết định GO/NO_GO/CONDITIONAL phải có **owner, phạm vi, version, residual risk, rollback và trigger kiểm lại**, bảo vệ cả Confidentiality lẫn Integrity/Availability và không đánh đổi quyền truy cập hợp lệ để làm đẹp KPI.


