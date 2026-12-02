# Đã gán data owner: checklist production xác minh quyền sở hữu và trách nhiệm dữ liệu

## Mục tiêu học tập

Sau bài học **Đã gán data owner**, người học có thể:

1. Giải thích vì sao **có data owner thực sự được xác minh** là một production gate cho chương trình phân loại và tối thiểu hóa dữ liệu, khác với ô owner không rỗng.
2. Phân biệt **data owner**, business/process owner, data steward, technical/system owner, security lead, privacy officer, legal/DPO khi áp dụng, vendor owner và production incident commander.
3. Xây dựng **owner registry** với stable principal/group reference, organizational authority, domain, asset/copy scope, effective dates, delegate, backup, acceptance và evidence.
4. Đo **coverage của ownership** trên data inventory độc lập, bao gồm bảng/cột, events, exports, logs, search, analytics, AI/RAG, SaaS, backup, test clones và dữ liệu derived.
5. Thiết kế quy trình **assignment, owner acknowledgement, challenge, attestation, escalation, revalidation và succession** cho assets có nhiều team hoặc không còn chủ sở hữu.
6. Kiểm tra data owner có thực sự xác nhận **classification, necessity, purpose, recipient, access policy, retention/legal hold, deletion và copy lineage** hay không; không đẩy mọi quyết định pháp lý/kỹ thuật lên một chức danh.
7. Tạo **go/no-go criteria** cho production release, migration, new schema, recipient, AI feature và decommission; phân biệt chưa có owner, owner chưa xác nhận, owner không có authority và owner hết hiệu lực.
8. Minh họa với **Mermaid, SQL, YAML, Java/Spring Boot-style pseudocode, Gherkin, synthetic scenarios và dashboard metrics**.
9. Phát hiện các anti-pattern như **orphaned data, shared inbox/alias làm owner, auto-approve, owner mặc định cho tất cả, không có delegate, vendor bị nhầm là accountable owner, owner tự sign off high-risk exception**.
10. Chuẩn bị **runbook production readiness, incident/on-call, ownership transfer, exception expiry và periodic assurance** với evidence không làm lộ dữ liệu cá nhân.

> **Tiêu chí cốt lõi:** “Đã gán data owner” chỉ đạt khi một authority được xác minh **chấp nhận trách nhiệm cho đúng tập dữ liệu và hoạt động xử lý**, có quyền ra quyết định trong phạm vi được giao, có kênh liên hệ/escalation thực tế và có evidence còn hiệu lực. Một trường dữ liệu ownerName khác NULL **không** đủ để chứng minh production-ready.

Bài thuộc chương **Checklist production** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, mục đích sử dụng, phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa và bảo vệ logs/bản sao/dữ liệu thử nghiệm trong suốt vòng đời.

**Giới hạn:** Vai trò và quyền quyết định của data owner phụ thuộc tổ chức, quy định, hợp đồng và hệ thống. “Data owner” trong bài là một **vai trò accountability được tổ chức định nghĩa**, không mặc nhiên là controller/processor theo pháp luật hoặc chủ thể có quyền sở hữu pháp lý đối với dữ liệu cá nhân. Các thời hạn, labels, mẫu policy và ví dụ là học liệu; phải được người có thẩm quyền phê duyệt trước khi áp dụng production. Nội dung không khuyến khích đọc raw dữ liệu ngoài quyền để xác minh owner.

## 1. Checklist production “Đã gán data owner” nghĩa là gì?

Một điều kiện readiness yêu cầu mỗi **data asset hoặc processing flow trong scope** phải được liên kết với người/nhóm có trách nhiệm **được công nhận, còn hoạt động và có quyền quyết định phù hợp**, không để dữ liệu trôi nổi giữa team product, engineering và vendors.

### 1.1. Owner là trách nhiệm, không chỉ metadata

Tên trong data catalog dùng để biết hỏi ai. Nhưng nếu người đó chưa chấp thuận, đã nghỉ việc, không có quyền quyết định classification/retention hoặc không biết asset là gì, gate chưa đạt.

### 1.2. Kiểm đúng phạm vi

Một người sở hữu Orders domain không tự sở hữu support attachments, raw Kafka replay, vendor AI logs hoặc backup phục hồi. Registry cần rõ asset/field/copy/processing scopes và owners phối hợp.

### 1.3. Không đồng nhất với “đã gán người vận hành”

Database administrator có thể backup/restore, nhưng không nhất thiết có thẩm quyền quyết business purpose hay dữ liệu nào cần xóa theo luật. Technical operator và accountable data owner có thể khác.

### 1.4. Production gate khác compliance certificate

Một ownership gate đạt là **đầu vào quản trị quan trọng**; nó không chứng minh data được thu đúng mục đích, control đã thực thi, vendor đã xóa mọi bản sao hoặc toàn tổ chức tuân thủ mọi luật.

### 1.5. Tại sao chủ đề quan trọng?

Khi customer yêu cầu xóa dữ liệu, DLP phát hiện field mới, logs rò PII hoặc team muốn dùng tickets để AI training, không có owner khiến review bị treo, exception vượt scope hoặc dữ liệu bị copy để “giải quyết tạm”.

### 1.6. Output phải reviewable

Một kết quả tốt gồm assetRef, accountableOwnerRef, delegation/backup, scope, acceptedAt, verified authority, reviewed purposes/labels/retention, copy coverage, approval version, reviewDueAt và unresolved findings.

## 2. Các câu hỏi PASS/FAIL trước go-live

| Câu hỏi | Evidence tối thiểu | Khi nào chưa đạt |
|---|---|---|
| Có inventory assets/flows thuộc scope? | Independent source list + catalog diff | Chỉ liệt kê tables mà quên outputs/copies |
| Mỗi asset có accountable owner? | Approved owner registry | ownerRef NULL/placeholder |
| Owner là thực thể hợp lệ? | Directory/HR role hoặc authority registry được phép | User nghỉ việc, deactivated, group vô chủ |
| Owner đã biết/chấp nhận? | Explicit acknowledgement, effective scope | Chỉ auto-assign từ người tạo table |
| Owner có thẩm quyền? | Role/mandate, delegation | Developer tự approve lawful purpose |
| Owner hiểu dữ liệu? | Reviewed semantic categories/fields | Không biết field chứa gì |
| Mục đích có owner quyết? | Processing activity and necessity record | “Just in case” không được challenge |
| Label và data handling được review? | Label version/owner decision | Blanket PUBLIC/UNKNOWN |
| Retention/hold có authority? | Approved lifecycle references | TTL theo tag chung không có legal review |
| External recipients/copies có owner? | Data-flow and vendor schedule | SFTP/SaaS logs không ai quản |
| Có operational contact/deputy? | Working escalation/channel | Single ex-employee address |
| Có effective evidence? | Runtime/API/DB/egress/lifecycle test refs | Policy được ký nhưng gateway gửi thừa |
| Có kế hoạch revalidation? | Review triggers and due dates | Assign một lần rồi bỏ |
| Exception được kiểm soát? | Scope/approver/expiry/mitigation | Tạm bỏ owner requirement vô hạn |

### 2.1. Một câu hỏi có thể có nhiều mức kết quả

Dùng PASS_VERIFIED, PASS_WITH_LIMITATIONS, FAIL_BLOCKER, REVIEW_REQUIRED, NOT_APPLICABLE_WITH_REASON và UNKNOWN. Không nhồi mọi thứ thành bool ownerAssigned=true.

### 2.2. PASS không có nghĩa mọi risk bằng không

Nếu provider internal backups không xem trực tiếp, owner có thể chịu trách nhiệm theo dõi contractual/attested scope. Report limitations thay vì tự nhận đã verify từng byte.

### 2.3. Risk-based gate

Một product launch thu new sensitive categories hoặc chuyển raw data sang vendor cần stricter ownership/evidence so với một static public help page đã review. Không phải vì risk thấp mà bỏ authority.

### 2.4. Release còn có các gates khác

Ownership gate không thay vulnerability, privacy-by-design, consent/legal assessment, fieldset tests, security review, incident readiness, accessibility hay business quality checks.

### 2.5. Evidence phải time-bound

Một owner chấp nhận vào T1 không tự chứng minh vẫn phù hợp sau reorg, schema V2, new AI purpose, new subprocessor hoặc ngày hết delegation.

## 3. Data owner là ai, làm gì và không làm gì?

### 3.1. Accountable owner cho một data domain/asset

Data owner có thể là người đại diện nghiệp vụ có quyền xác định domain semantics, data quality objectives, classification, use requirements và quyết định disposition theo quy trình được tổ chức giao.

### 3.2. Các trách nhiệm thường gặp

- Xác nhận **dữ liệu nào thuộc phạm vi**, semantics và nguồn tạo.
- Gắn với processing activities và accountable business owners.
- Review data categories, sensitivity labels, field-level needs.
- Phản biện overcollection, unnecessary copies, irrelevant fields.
- Tham gia phê duyệt/đề xuất access, sharing recipients và acceptable projections theo authority.
- Phối hợp legal/privacy về retention, holds, deletion và subject rights.
- Duy trì owner/delegate khi org changes.
- Định hướng remediation khi incident xảy ra.
- Cung cấp attestations và evidence cho audit/review.

### 3.3. Không tự là data subject “chủ sở hữu dữ liệu”

Một công ty gọi nhân viên là data owner **không** xóa quyền của subject hoặc nghĩa vụ của organization/controller. Data owner chịu accountability **nội bộ**, không có quyền tùy ý bán/chia sẻ personal data.

### 3.4. Không nhất thiết viết SQL/policy

Engineering/SRE có thể thực thi; data steward quản catalog; security thiết kế PEP/controls; owner chịu trách nhiệm quyết định chuyên môn/nguồn lực theo charter và hợp tác xác minh.

### 3.5. Không tự quyết legal validity

Legal/DPO khi áp dụng xác định/đánh giá nghĩa vụ; approval nội bộ không tạo lawful basis hoặc miễn mandatory rights/holds. Data owner phải tìm đúng function có thẩm quyền.

### 3.6. Không tự đọc mọi raw records

Accountability không cấp READ_ALL. Owner có thể xác nhận thông qua metadata, data dictionary, protected/synthetic samples và scoped evidence; raw read theo least privilege.

## 4. Phân biệt các vai trò lân cận

| Vai trò | Trách nhiệm chính | Không thay thế |
|---|---|---|
| Data owner | Accountable semantics, ownership và domain data decisions theo charter | Legal controller, system admin |
| Business/process owner | Mục đích nghiệp vụ/necessity và outcome | Field classification reviewer khi thiếu expertise |
| Data steward | Catalog, quality, label maintenance, phối hợp owners | Final authority nếu chưa được ủy quyền |
| System/application owner | Dịch vụ, availability, deployment, app lifecycle | Data-purpose/retention decision |
| Database/platform owner | Hạ tầng, backup, permissions technical | Data subject/legal requirements |
| Security control owner | Threats, IAM, DLP, incident containment | Business necessity |
| Privacy officer | Advice/challenge, governance, incident/rights coordination | Owner của mọi dataset |
| DPO nếu được bổ nhiệm | Nhiệm vụ riêng theo luật áp dụng | Người tự quyết mọi business purposes |
| Legal counsel/compliance | Nghĩa vụ pháp lý, contracts, holds | Technical runtime enforcement |
| Vendor/procurement owner | Terms, contract lifecycle/subprocessors | Full visibility của provider internals |
| Processor/operator | Xử lý theo role/instructions phù hợp | Accountable controller business purpose |
| Incident commander/on-call | Điều phối ứng phó vận hành | Permanent data owner designation |

### 4.1. Một người có thể giữ nhiều vai trò?

Có thể trong tổ chức nhỏ nếu charter và independence/conflict rules cho phép. Đối với high-risk approval cần separation-of-duties hoặc compensating review; đặc biệt lưu ý statutory DPO constraints khi áp dụng.

### 4.2. Không có data owner vì “có DBA” là lỗi phổ biến

DBA biết restore process nhưng không phải người quyết schema field cần thiết cho marketing, retention của support attachment hoặc vendor training terms.

### 4.3. Không có data owner vì “privacy team đã duyệt” cũng sai

Privacy review không tự biến privacy officer thành owner của toàn domain. Business owner vẫn phải giải trình purpose và trách nhiệm.

### 4.4. Vendor làm operator không đồng nghĩa owner nội bộ

Vendor giữ dữ liệu hoặc cung cấp SaaS API không có nghĩa tổ chức được miễn owner cho flow đó. Contract roles phải được đánh giá độc lập theo thực tế và luật.

### 4.5. Reviewer, requester và approver phải xác định

Người tạo asset không nên tự ghi “reviewed by data owner” nếu owner chưa acknowledged hoặc không có authority. Audit cần identity đã xác minh và nguồn approval.

## 5. Owner khác contact, assignee và operator

### 5.1. Named owner chưa đủ

ownerEmail=user@example.invalid có thể là demo, alias cũ, forwarding mailbox hoặc không còn user trong directory. Validation phải kiểm **principal/group identity và role**.

### 5.2. Team/group owner khi nào hợp lý?

Một accountable team có thể hợp lệ nếu governance charter cho phép và có:
- Named accountable lead/authority.
- Group membership/maintainers được kiểm.
- Working on-call/delegate route.
- Escalation path và service ownership.
- Ownership acceptance trên đúng scope.
- Review when lead/membership changes.

Group string “team-data” không có authority/liveness evidence thì chưa đủ.

### 5.3. Contact vs accountable

Contact hỗ trợ routing ticket; accountable owner chịu quyết định/giải trình. Một Slack channel có thể là contact, không thể tự ký legal/data disposition.

### 5.4. Operator vs decision maker

Migration engineer thực thi approved fieldset; backup admin vận hành restore; data owner xác nhận dữ liệu cần thiết và lifecycle cùng legal/business. Không tách vai trò dễ tạo self-approval.

### 5.5. Delegation

Owner có thể ủy quyền data steward review labels trong scope, nhưng delegation phải có authority, validity, permitted actions, evidence, expiry và owner accountability rõ.

### 5.6. Owner escalation khi mất liên lạc

Nếu owner không còn active, không chọn người cuối cùng commit vào repo làm owner tự động. Tạo owner_reassignment finding, restricted interim processing và escalation tới business governance authority.

## 6. Scope gán ownership: một owner cho cái gì?

### 6.1. Có nhiều đối tượng cần owner

~~~text
Business domain / processing activity
Source application and operational dataset
Database schema/table/view/field family
Event topic, payload schema and consumer
Object bucket/prefix/versioned archive
ETL job, derived dataset and warehouse model
Export CSV, report and external recipient
Logs/APM, search index and cache
Test clone, staging and CI artifacts
Backup, DR, snapshot and restore
AI prompts, RAG index, embeddings and outputs
Vendor-hosted processing and subcontracted copies
Data deletion/retention lifecycle
~~~

### 6.2. Ownership hierarchy

Domain owner có thể làm accountable mặc định cho assets con nếu **định nghĩa và verify inheritance**, nhưng exceptions/field-specific owners phải rõ. Không tự quy mọi child và copies cho parent khi business purpose khác.

### 6.3. Asset/copy có thể khác technical operator

Orders DB thuộc data owner Commerce; Logs/APM service do SRE vận hành; customer export do Support sử dụng và vendor giữ. Có thể cần một accountable data/business owner cho original data **và** operational owner cho secondary processing.

### 6.4. Một dataset dùng nhiều purposes

Customer data phục vụ order fulfillment và security audit có processing owners khác nhau. Data-owner registry phải hỗ trợ mapping tới activities/recipient, không dùng một name để cho mọi purpose.

### 6.5. Field cấp cao rủi ro

Một bảng có status và identityToken; data owner của Orders có thể phải tham vấn Payments/security steward về token handling, nhưng release không thể coi entire table safe vì status thấp.

### 6.6. Historical owners

Để phân tích giao dịch xảy ra tại T1, cần biết owner/authority ở T1, không chỉ current owner. Không overwrite history khi reassignment.

## 7. Data inventory là mẫu số của ownership coverage

### 7.1. Không đếm owner nếu chưa biết assets

Một data catalog có 300 assets và owner cho đủ 300, nhưng CMDB/cloud/broker scan cho thấy còn 80 unknown assets. Báo “100% owner assigned” mà không ghi independent source coverage là false green.

### 7.2. Independent inventory sources

- Cloud resource accounts/project inventories.
- CMDB, application/service manifests.
- Database schemas/views/catalogs.
- Object storage buckets/versions.
- Broker topics, CDC connector configs, DLQs.
- Scheduled jobs/ETL, BI data products.
- Logs, APM, search/vector stores.
- Backup/DR/tape inventories.
- SaaS contract/account/feature registry.
- File shares, SFTP, export jobs, test clones.
- Data discovery sensor health and access scope.

### 7.3. Metadata-first

Tìm owners qua tags, IAM, job owner, source docs, lineage, historical change records và business process contacts. Không phải full-export raw customer tables để xác định ai phụ trách.

### 7.4. Discovery results có uncertainty

Một source connector 403 không chứng minh không có data/owner; mark UNREACHABLE, owner assignment pending và independent denominator gap.

### 7.5. Có cả assets mới trong release

Một schema V2 thêm field contactAddress hoặc new event consumer phải được map owner/purpose trước go-live. Không dựa “parent object đã có owner” nếu new sensitivity/purpose material khác.

### 7.6. Inventory freshness

Ngay trước cutover, diff source/target schema và asset manifests với approved baseline. Tags/owners trong catalog có thể stale do reorg hay emergency exports.

## 8. Ownership coverage: mẫu số, phạm vi và chất lượng

### 8.1. Không chỉ đo tỷ lệ khác NULL

Một công thức ban đầu:

\[
\operatorname{OwnerCoverage}_{\mathrm{verified}} =
\frac{\#\{\text{in-scope assets có owner hiệu lực, có thẩm quyền và đã chấp nhận}\}}
{\#\{\text{in-scope assets được nhận diện qua inventory độc lập}\}}
\]

Chỉ số cần thời điểm, owner scope, inclusion criteria và source visibility; nếu denominator chưa đáng tin, báo coverage limits.

### 8.2. Coverage có nhiều lớp

| Layer | Câu hỏi |
|---|---|
| Discovered coverage | Các assets nào đã thấy? |
| Owner reference coverage | Có ownerRef không? |
| Directory validity | Owner identity còn active? |
| Authority coverage | Có quyền với domain/action? |
| Acceptance coverage | Owner đã nhận? |
| Classification coverage | Semantics/labels được review? |
| Purpose coverage | Activities và necessity có owner? |
| Lifecycle coverage | Copies/retention/deletion có trách nhiệm? |
| Effective control coverage | PEP có thực thi decisions? |
| Escalation coverage | Có deputy/contact và fallback? |

### 8.3. Ví dụ minh họa

~~~text
Independent source inventory: 25 systems
Reachable and enumerated: 21
Known assets found: 1,200
Has ownerRef: 1,150
Verified active and authorized owners: 1,060
Accepted and current scope: 940
Unreachable systems: 4
Unknown copies/recipient paths: tracked separately
Result: not full production ownership coverage
~~~

Số liệu giả lập, không phản ánh hiện trạng thật. Không lấy 940/1,150 rồi gọi toàn bộ data estate đã hoàn tất.

### 8.4. Một denominator có thể thay đổi

Khi discovery tìm thêm shadow dataset, tỷ lệ có thể giảm dù owner program tốt lên. Report absolute counts, independent new discoveries, last scan success và unexplored areas.

### 8.5. Criticality weighting

Có thể theo dõi critical/high sensitivity source coverage riêng để ưu tiên; đừng làm mất số lượng orphan assets low-risk trong báo cáo tổng.

### 8.6. Không thưởng KPI bằng gán bừa

Nếu thưởng 100% ownerRef non-null, teams có thể gán ADMIN_DEFAULT cho mọi asset. Đo acceptance, authority, behavior và unresolved obligations.

## 9. Evidence để kết luận “đã gán”

### 9.1. Những thông tin tối thiểu

~~~text
OwnerAssignmentRef
AssetRef / ProcessingActivityRef / CopyRef
BusinessDomain and source system
AccountableOwnerPrincipalRef or verified group authority
OwnerRole/MandateRef
OwnershipScope / decisions allowed / known exclusions
AcceptanceRef and acceptedAt
EffectiveFrom / EffectiveUntil
Steward/technical operator/deputyRefs
Data classification and purpose reviewRefs
Retention/hold/deletion and vendor/recipient reviewRefs
EscalationContact and fallback authority
LastVerifiedAt / ReviewDueAt
SourceSchemaVersion / PolicyVersion
EvidenceKind and protected EvidenceRef
KnownUnknowns and exceptional handling
~~~

### 9.2. Acceptance phải mang tính chủ động

“Đã gán” không phải chỉ create metadata row. Owner acknowledgement có thể qua governed workflow, signed change request, approved committee record hoặc authoritative service charter.

### 9.3. Evidence loại nào đáng tin?

- **DECLARED:** Developer điền owner string.
- **DIRECTORY_VALIDATED:** Verified active principal/group.
- **AUTHORITY_CONFIRMED:** Role/domain scope hợp lệ.
- **ACCEPTED:** Owner acknowledgement về asset/processing scope.
- **REVIEWED:** Purpose/labels/lifecycle decisions trong scope.
- **CONFIGURED:** Runtime control gắn owner approval.
- **OBSERVED:** Runtime tests/effective access trong scope.
- **ATTESTED:** Vendor/third-party reports có scope.
- **UNKNOWN/PARTIAL:** Không đủ visibility.

Không tự nâng DECLARED thành ACCEPTED hay CONFIGURED thành OBSERVED.

### 9.4. Evidence cần giới hạn privacy

Lưu opaque assetRef, owner role, policyRef, decisionRef; không lưu raw customer emails, full document scans hoặc production access tokens trong ownership register.

### 9.5. Tình trạng stale evidence

Một owner acceptance năm trước không tự bao trùm new AI training feature, new vendor export hoặc new legal conditions. Review due/trigger và approval binding tới version.

### 9.6. Bằng chứng sống

Test routing escalation contact, owner membership validity và incident communication; một alias tồn tại trên giấy nhưng không ai nhận được email là operational gap.

## 10. Data owner phải xác nhận dữ liệu gì và vì sao

### 10.1. Không chỉ ký cho một tên bảng

Owner nên xem:
- Asset/field semantics và business criticality.
- Data subject categories, sensitivity và privacy harm.
- Source systems/lineage và derived representations.
- Processing purpose/necessity, lawful review needs.
- Authorized access/action/recipient/tenant scopes.
- Retention trigger, legal hold, deletion and restore.
- Quality/fidelity for legitimate use.
- Vendor, AI, analytics, SFTP and logs copies.
- Change/succession conditions.

### 10.2. Necessity matrix minh họa

| Use case | Owner cần xác nhận | Không mặc nhiên cần |
|---|---|---|
| Order status notice | orderRef, status, approved channel | Full customer profile |
| Delivery assignment | Minimal stop/contact for assigned order | Payment token, fraud note |
| Case support | Assigned ticket safe excerpt | Entire tenant CRM |
| Revenue dashboard | Approved time bucket/aggregate | Raw personal identities |
| Security audit | ActorRef/action/time/reason minimal | Full request bodies |
| Synthetic testing | Generated fixtures with relationships | Production clone |
| AI summary | Scoped ticket excerpt/recipient | Raw attachments/model training by default |

### 10.3. Owner không tự đặt lawful basis

Business/data owner giải thích purpose và necessity; legal/appropriate authority xác định nghĩa vụ theo luật và contracts khi cần. Không thay phân tích bằng một checkbox “legal=true”.

### 10.4. Overcollection cần được challenge

“Có dữ liệu nên lưu để dùng sau” chưa phải business justification. Owner có thể yêu cầu omit/aggregate/tokenize, purpose review và retention plan.

### 10.5. Protected handling của dữ liệu bắt buộc

Data minimization không được xóa records cần lưu hợp lệ hoặc phá business continuity; owner phối hợp legal và kỹ thuật để giữ đúng scope, hạn chế use không cần.

### 10.6. Một owner có thể yêu cầu tư vấn chuyên môn

Owner của Orders không bắt buộc tự xác định secrets rotation hoặc luật retention từng quốc gia; trách nhiệm là bảo đảm các quyết định được chuyển tới đúng function và theo dõi outcome.

## 11. RACI cho readiness và toàn vòng đời dữ liệu

RACI minh họa với **DO** = data owner, **BO** = process/business owner, **DS** = data steward, **ENG** = engineering/platform, **SEC** = security, **PO** = privacy, **LEG** = legal, **VEND** = vendor management, **EXEC** = risk/executive authority. **A** accountable, **R** responsible, **C** consulted, **I** informed. Chọn A cuối cùng theo charter/authority đúng, không coi bảng là luật bắt buộc.

| Hoạt động | A | R | C | I |
|---|---|---|---|---|
| Gán owner cho data domain | Governance executive | Data governance/BO | DO, PO | SEC |
| Chấp nhận ownership asset | DO được bổ nhiệm | DO, DS | BO, ENG | PO |
| Kiểm kê fields/copies | DO theo policy | DS, ENG | SEC, PO | BO |
| Xác định business purpose | BO | BO | DO, LEG, PO | ENG |
| Phân loại semantics/labels | DO | DS, DO | PO, SEC, BO | ENG |
| Chọn minimal fieldset | BO | BO, ENG | DO, PO | SEC |
| Quyết định nghĩa vụ retention/hold | Đúng authority theo luật/charter | LEG, BO, DO | PO, ENG | SEC |
| Thực thi retention/deletion | Lifecycle technical owner | ENG/SRE | DO, LEG, PO | BO |
| Phê duyệt external recipients | Đúng authority theo hoạt động | BO, VEND, LEG | DO, PO, SEC | ENG |
| Thiết kế RBAC/ABAC/PEP | Security/technical owner | ENG, SEC | DO, PO | BO |
| Kiểm test negative/positive | QA/test owner | QA, ENG | DO, SEC, PO | BO |
| Phát hiện owner mất hiệu lực | Data governance owner | Directory sync, DS | DO, ENG | BO |
| Reassign owner | Governance executive/authority | BO, DS | PO, SEC | ENG |
| Emergency containment | Incident commander | SEC/SRE | DO, PO, LEG | EXEC |
| External risk acceptance hợp lệ | Authorized risk owner | Requesting BO | PO, LEG, SEC, DO | Audit |

### 11.1. Một data owner không thể là A cho mọi hoạt động

Data owner có thể accountable domain semantics; nhưng việc khai báo purpose, chấp nhận legal risk hoặc điều phối incident thuộc những authorities khác theo charter.

### 11.2. Mỗi flow cần ma trận nhỏ

Một API đẩy customerEmail sang vendor phải ghi ai sở hữu source, ai quyết định purpose, ai phê duyệt recipient, ai vận hành gateway, ai theo dõi deletion. Chỉ có một dòng owner cho database chưa đủ.

### 11.3. Tách chấp thuận ownership khỏi phê duyệt use

Owner chấp nhận Orders table không đồng nghĩa duyệt một use case AI training mới. Cần approval version/scope cụ thể.

### 11.4. Kiểm xung đột lợi ích

Người yêu cầu mở READ_ALL không nên tự tạo grant, approve exception và verify policy của mình trong high-risk case; bổ sung independent reviewer hoặc compensating control.

### 11.5. Operational escalation

Khi primary DO offline, deputy có thể xử lý severity triage trong scope; legal decisions vẫn phải tới legal authority, không mặc nhiên chuyển mọi quyền cho deputy.

### 11.6. RACI là sống

Reorg, team split, merger, vendor transfer, new platform owner hoặc decommission đều trigger review bảng RACI và effective contacts.

## 12. Shared datasets: nhiều bên dùng, ai là accountable owner?

### 12.1. Một data asset có thể phục vụ nhiều hoạt động

Customer profile được Orders, Support, Fraud và Analytics sử dụng. Nếu mỗi team tự nhận data owner cho toàn dataset, classification và retention decisions có thể xung đột.

### 12.2. Mô hình parent data owner + processing owners

Một accountable source data owner cho semantic integrity/master data; các processing owners chịu trách nhiệm purpose/recipient/fieldsets riêng. Định nghĩa boundary và escalation nếu disagree.

### 12.3. Owner theo data product

Với data mesh hoặc data product, team xuất bản có thể chịu trách nhiệm schema/quality/access contracts; bên tiêu thụ chịu trách nhiệm use purpose và derived copies. Không tự tuyên bố ownership của source chuyển hoàn toàn khi share.

### 12.4. Không chọn đồng sở hữu mơ hồ

Hai người cùng ghi A mà không biết ai quyết khi conflict tạo deadlock. Chỉ định final decision authority cho **mỗi decision type**; multiple reviewers/consulted vẫn hợp lý.

### 12.5. Shared retention

Support records và security audit events trong cùng database có retention anchors khác. Nếu chỉ có owner cho database, thiếu owners cho purpose-dependent schedules dẫn đến delete sai.

### 12.6. Khi team bất đồng

Escalate qua governance charter và record dissent, alternatives, legal constraints, accepted scope/time. Không dùng last-writer-wins trên metadata registry để quyết privacy obligations.

## 13. Derived datasets, ETL và data product ownership

### 13.1. Owner không tự được inherit mù quáng

Một Orders source qua ETL thành marketing audience, BI aggregate hoặc ML features. Source data owner vẫn liên quan lineage, nhưng downstream purpose, recipients và derived retention cần accountable owners riêng.

### 13.2. Lineage sơ đồ

~~~mermaid
flowchart LR
    A["Orders source owner"] --> DB[("Raw Orders")]
    DB --> ETL["ETL / transformation owner"]
    ETL --> W[("Warehouse raw landing")]
    W --> BI["Approved aggregates / BI owner"]
    W --> ML["ML features / model activity owner"]
    DB --> EV[("Events and CDC")]
    EV --> V["External recipient / activity owner"]
    B["Processing purpose owners"] --> BI
    B --> ML
    B --> V
~~~

### 13.3. Metadata nên đi cùng dữ liệu

assetRef, source ownerRef, transformVersion, owner of output, classification state, purpose/recipient, retention, copy locations, last verified date. Không nhét raw personal identifiers vào lineage registry.

### 13.4. Derived không luôn là public

Pseudonyms, embeddings, summaries và small-cohort aggregates có thể vẫn liên quan cá nhân. Downstream owner phải đánh giá linkability, re-identification và allowed use.

### 13.5. Owner của ETL job khác owner dữ liệu

Data engineer vận hành job có thể chịu trách nhiệm retry/availability; nhưng không tự có thẩm quyền dùng raw source cho mục đích mới. Technical handover và data approval khác nhau.

### 13.6. Khi output chưa có owner

Nếu AI feature output chứa personal data mà không có owner/purpose/retention policy, production gate có thể phải giữ feature ở synthetic-only hoặc restricted review mode, thay vì tự gán owner của source.

## 14. Events, topics, CDC và queues: ownership không chỉ ở database

### 14.1. Event có producer và consumer

Producer sở hữu schema/fieldset; consuming team sở hữu processing activity/copy/recipient; platform team quản broker; source data owner xác nhận data categories/meaning.

### 14.2. Đừng dùng topic owner = platform admin

SRE có thể tạo Kafka topic, không quyết raw before-image được gửi cho third-party consumer nào. Gắn data/processing owner và platform operator riêng.

### 14.3. Metadata tối thiểu

~~~text
TopicRef / SchemaVersion / ProducerOwnerRef
ConsumerGroupRef / ProcessingOwnerRef
AllowedDataCategories / ApprovedFieldsetRef
Tenant/Audience and ResourceScope
Retention/Compaction/ReplayPolicyRef
DLQ/Retry and ArchiveOwnerRefs
ExternalConnectors/RecipientPolicyRefs
SchemaReviewAt / IncidentEscalationRoute
~~~

### 14.4. CDC có lịch sử nhạy cảm

Before-images có thể chứa values đã đổi/xóa. Data owner phải cùng platform/lifecycle owner xem replay/delete/retention; source classification không tự bảo vệ broad topics.

### 14.5. Consumer drop sau poll không phải bảo vệ

Nếu unapproved consumer nhận raw bytes trước khi drop, exposure đã xảy ra. Trách nhiệm phải đặt tại producer/channel permissions và approved minimal event contract.

### 14.6. Schema v2 trigger ownership review

New field contactPhone trong event đã có owner ở v1 không có nghĩa field v2 được phép export. Bind labels and approvals to versioned schema.

## 15. Files, object storage, exports và shadow data

### 15.1. File share không có owner là failure

SMB/NFS, old SFTP directory hoặc object bucket chứa CSV exports có thể được tạo bởi người đã nghỉ. Không gán owner là “file system” hay một email alias không ai duy trì.

### 15.2. Storage owner khác data owner

Cloud storage platform owner quản encryption/versioning, data owner quyết dataset semantics/purpose, export owner quản recipients và lifecycle. Có thể cùng một người ở quy mô nhỏ, nhưng phải ghi vai trò cụ thể.

### 15.3. Object versioning tạo nhiều copies

Object current version đã masked nhưng older versions còn raw fields. Owner assignment phải cover copy/retention/restore và known restrictions; không tự nói file “đã sạch” từ current tag.

### 15.4. SFTP recipients

File export có destination, contract and approval owner. Khi partner hết hợp đồng, data owner cùng vendor owner xác định return/delete/retention scope; không chỉ delete source file.

### 15.5. Metadata không đủ cho mọi file

Filename có thể đánh lạc hướng; file contents/attachments cần protected sampling khi approved. Nếu chưa inspect, mark content UNKNOWN và assign investigation owner, không tự classify PUBLIC.

### 15.6. Decommission shadow stores

Một dataset không có owner và không có usage 90 ngày không tự được delete; cần retention/legal hold review. Cũng không được move sang new data lake vì không ai phản đối.

## 16. Logs, telemetry, support và incident evidence

### 16.1. Ai sở hữu logs?

Application/product owner chịu trách nhiệm data content generated; SRE/platform vận hành logging pipeline; security vận hành SIEM; privacy/legal xem purpose/retention obligations. Một log service tag INTERNAL không trả lời full responsibilities.

### 16.2. Log fieldsets

Safe telemetry thường dùng eventRef, action, service, policyVersion, resultCode; cần avoid full Authorization header, customer email, raw error body, SQL bind parameters hoặc attachments theo policy.

### 16.3. Error path là một producer khác

App success path đã minimal nhưng exception middleware dump RequestEntity. Data owner/source app owner phải nhận responsibility for hidden copy và review logging contracts khi deploy changes.

### 16.4. Incident evidence cần custodian

Raw forensic evidence nếu thật cần phải thuộc protected evidence store với case owner, access, retention and hold. Không đưa toàn production dump vào general governance board.

### 16.5. Support ticket có unstructured personal data

Ticket owner/team có thể là process owner, nhưng source data semantics, attached documents, viewers, forwarding email và closure retention phải được kiểm; không dùng status “owner exists” để bỏ kiểm recipient.

### 16.6. Privacy officer không phải default owner của mọi logs

PO có vai trò điều phối risk; technical logs content owners và security/ops owners cần chịu trách nhiệm controls, không dồn tất cả về privacy officer rồi không ai sửa code.

## 17. Backups, snapshots và disaster recovery ownership

### 17.1. Backup có operator riêng

DR team chịu recoverability/key/restore procedure; data/business owner chịu trách nhiệm dữ liệu, retention/holds cần được legal/lifecycle authority review. Mỗi snapshot phải có source owner lineage.

### 17.2. Không xóa owner khi app đã retire

Old backups/tapes có thể còn trong approved recovery window và chứa personal records. Duy trì lifecycle/DR owner hoặc chuyển owner đến governance archive function có authority.

### 17.3. Restoration can resurrect outdated rights

Old snapshot có deleted records, revoked permissions hoặc outdated labels. DR owner áp current deletion/restriction/hold state trước phục vụ; data owner review semantics và fallout.

### 17.4. Evidence levels cho backup

BACKUP_CATALOGED, RESTORE_TESTED, RETENTION_CONFIGURED, PER_TARGET_VERIFIED, PROVIDER_ATTESTED, UNVERIFIED không phải cùng một trạng thái.

### 17.5. Legal holds

Owner không tự override scoped valid hold để giảm storage. Chính sách cần xác định preservation decision authority, subject/request handling và release of hold, không mặc định forever.

### 17.6. Third-party backup internals

Nếu SaaS không expose byte-level deletion, owner vẫn phải theo dõi contract/assurance và unknown residual scope. Không phát hành chứng nhận “mọi bản sao đã xóa” chỉ vì vendor API trả 202.

## 18. Test, staging và developer copies ownership

### 18.1. TEST không có nghĩa không có personal data

Database được restore từ production vào staging vẫn có real content. QA/test owner chịu vận hành environment; data owner/source owner cùng privacy/security phải approve creation/sanitization and retention.

### 18.2. Synthetic-first

Ưu tiên fixtures tự tạo với fake subjects/tenants, nonworking secrets, dummy domains và business relations; không copy raw production để test classification cho nhanh.

### 18.3. Nếu buộc dùng production-derived subset

Cần authorized purpose, owner decision, source-side transform, row/field scope, isolated access, provenance, retention và cleanup. Test environment owner không tự bypass source data obligations.

### 18.4. CI artifacts cũng là copies

Logs, screenshots, failed test reports, crash dumps, pipeline caches có thể giữ personal data. Build/release owner và data owner phải biết scope, copies, cleanup/incident paths.

### 18.5. Ownership handoff khi QA project đóng

Test clone không còn team nhưng vẫn trong cloud project là orphaned sensitive data. Có cleanup authority và per-target verification trước closure.

### 18.6. Positive utility

Sanitized fixtures phải giữ field/relationships cần cho unit/integration tests; test data controls quá thô có thể làm chất lượng QA thấp và team tìm workarounds.

## 19. SaaS, external vendors và subprocessors

### 19.1. Không gán vendor thành data owner nội bộ rồi bỏ việc

Tổ chức vẫn cần accountable owner cho processing activity và contract controls, bên cạnh vendor's responsibilities theo từng role/terms thực tế.

### 19.2. Từng feature có thể tạo bản sao khác

CRM, analytics dashboard, AI inference, optional training, support screenshots và provider telemetry có data categories/retention khác. Owner của CRM ticket use không tự approve AI training.

### 19.3. Vendor processing schedule

| Metadata | Owner evidence |
|---|---|
| Vendor/feature | Exact service and plan |
| Data categories/subjects | Source owner attestation |
| Business purpose | BO decision |
| Permitted actions | Contract/purpose schedule |
| Recipient/subprocessors/regions | Vendor/legal review |
| Logs/backups/AI use | Feature-specific capability evidence |
| Retention/return/delete | Contract and per-target outcome |
| Security/incident contacts | Effective escalation paths |
| Change notifications | Named internal owner, deadlines |
| Exit/decommission | Accountable cleanup/verification owner |

### 19.4. Khi vendor đổi terms/subprocessor

Trigger a fresh processing owner review, contract/legal engagement và effective config confirmation. Không chỉ email “FYI” cho nhóm đã nghỉ.

### 19.5. Limited provider visibility

Provider-managed logs/backups có thể chỉ được attested, không direct verified. Ghi scope, effective version và unknowns; owner vẫn chịu follow-up, không invent evidence.

### 19.6. Cross-border processing

Storage region, remote support access, subprocessors và inference endpoints có thể khác nhau. Data owner phối hợp legal/vendor/platform, không tự kết luận transfer lawfulness từ label/cloud region picker.

## 20. AI/analytics derived data ownership

### 20.1. Prompt, retrieval, embedding và model output là assets

Một AI ticket summary có thể tạo prompts, inference logs, cached completions, embeddings, evaluation data và training datasets với owners/recipients khác. Không chỉ giao "model owner" và bỏ source data owner.

### 20.2. RAG access

Knowledge base chứa docs của tenant A/B. AI owner chịu retrieval pipeline; source/data owner xác định document class/permissions; service auth phải enforce current tenant/record/field access trước khi chunk vào model context.

### 20.3. Inference không đồng nghĩa training

Business owner của support có thể approve scoped summarization; separate training/evaluation purpose cần authority, legal/vendor terms và lifecycle review. AI feature owner không tự upgrade permissions.

### 20.4. Derived data vẫn linkable

Embeddings/hash/aggregate có thể tái định danh trong một số bối cảnh. Downstream data owner không tự declare anonymous; cần reviewer/assurance phù hợp actual data and use.

### 20.5. Data deletion và model limitations

Xóa source rows không tự chứng minh model checkpoints đã quên dữ liệu từng train. Owner cần factual ability matrix và provider/evaluation constraints, không tự cam kết universal erasure.

### 20.6. Production gate cho feature AI

Trước enable raw customer content: verify accountable source/processing/AI owners, approved fieldset, actual recipient, safe logs, model terms, retrieval ACL, retention/deletion, positive and negative synthetic tests.

## 21. Orphaned data: owner không tồn tại hoặc không nhận trách nhiệm

### 21.1. Dấu hiệu orphaned

- ownerRef trỏ tới principal DISABLED/DELETED.
- Owner là shared mailbox không có accountable lead.
- Asset vẫn active nhưng team đã giải thể.
- Source table hoặc data product xuất hiện ngoài catalog.
- Vendor exit completed nhưng export/backup không còn internal contact.
- Owner được auto-assign từ deployer và chưa acknowledged.
- Mỗi team đều nói "team khác phụ trách".

### 21.2. Triage trước production

~~~mermaid
flowchart TD
    A["Asset / processing flow discovered"] --> B{"Valid accepted owner in scope?"}
    B -- "Yes" --> C["Verify purpose, label, lifecycle and controls"]
    B -- "No" --> D["Create orphan finding and assign governance triage"]
    D --> E["Identify business process, source and downstream users"]
    E --> F["Propose verified owner with authority"]
    F --> G{"Owner accepts exact scope?"}
    G -- "No" --> H["Escalate; restrict risky new use; define interim owner"]
    G -- "Yes" --> C
    C --> I{"Production gates complete?"}
    I -- "No" --> H
    I -- "Yes" --> J["Scoped go-live with evidence and re-review"]
~~~

### 21.3. Không tự xóa orphan data

Owner không biết không có nghĩa data hết purpose/retention. Kiểm holds, law, downstream obligations và availability trước disposal. Restricted archive/quarantine có thể là interim treatment khi hợp lệ.

### 21.4. Tìm owner bằng metadata

CMDB, contract, repo/team service manifests, historical access/job metadata và data lineage là clues. Người cuối sửa ETL chưa chắc có business authority.

### 21.5. Interim ownership

Một governance authority có thể chỉ định interim accountable coordinator trong thời gian điều tra, nhưng không tự biến interim contact thành người được phê duyệt new raw external sharing. Ghi boundary, duration, escalation.

### 21.6. Production decision

New high-risk processing với owner UNKNOWN là blocker cho hoạt động chưa có authority. Existing critical service cần containment/continuity plan theo charter; không tắt bừa toàn bộ production và cũng không tiếp tục xuất raw không được phép.

## 22. Authority validation: owner có thẩm quyền thật không?

### 22.1. Identity validity không đủ

Principal active trong directory vẫn có thể là intern, consultant hoặc engineer không được giao quyền quyết mục đích của payroll. Cần role/mandate scope.

### 22.2. Authority matrix

| Decision | Required authority type | Ghi chú |
|---|---|---|
| Accept source asset ownership | Data governance/business domain mandate | Owner aware and accountable |
| Confirm field semantics/classification | Verified data owner/steward delegation | Consult privacy/security |
| Determine business purpose/necessity | Accountable processing owner | Không đồng nghĩa lawful basis |
| Review legal/notice/transfer duties | Authorized legal/privacy/DPO role where required | Không thay bằng owner checkbox |
| Approve external recipient use | Designated business/legal/vendor authority | Contract/feature-specific |
| Accept residual operational risk | Designated risk authority | Cannot override mandatory laws |
| Grant technical IAM access | IAM control authority under approved business policy | Check purpose/tenant/action |
| Apply retention/deletion | Lifecycle operators using approved policy | Holds and per-target evidence |
| Restore a backup | DR/recovery authority and data restrictions | Reconcile current state |
| Release production feature | Authorized release owner after all required gates | Owner alone not enough |

### 22.3. Delegation phải có scope

A delegate có thể review documentation nhưng không có quyền approve unrestricted exports. Registry cần delegationRole, allowedDecisionTypes, asset/processing scope, effectiveFrom/Until.

### 22.4. Hợp lệ theo thời gian

Nếu owner được luân chuyển department trước cutover, acceptance cũ có thể không còn authority. Check current directory + role/organizational mandates với point-in-time evidence.

### 22.5. Không tin dữ liệu từ client

Request body ownerRef=CEO hoặc approvedBy=security không tạo authorization. Resolve owner and approver từ trusted source, authenticated principal và policy service.

### 22.6. Kiểm conflict of interest

Owner có thể đề xuất broad access vì deadline, nhưng high-impact exceptions phải có independent privacy/security/legal review khi policy yêu cầu. Owner approval không tự xóa finding.

## 23. Owner acceptance workflow và attestation

### 23.1. Các bước chuẩn

1. Asset được discover với schema/source/copy graph.
2. Governance xác định candidate owner từ authoritative organizational domain.
3. Hệ thống gửi assignment scope an toàn (không raw personal data).
4. Người được đề nghị kiểm asset/processing mapping và quyền hạn.
5. Owner accept, reject hoặc request clarification.
6. Nếu accept, review classification/processing purposes/retention dependencies.
7. Approval workflow ghi verified identity, acceptedAt và effective policy version.
8. Technical controllers bind owner data vào change/release review.
9. Periodic re-attestation hoặc triggered review khi scope thay đổi.
10. Handover khi owner chuyển role/leave.

### 23.2. Không auto-accept để tăng coverage

Auto-populate candidate từ source repository OWNER file hoặc cloud tag có thể hữu ích nhưng state phải là PROPOSED hoặc DIRECTORY_VALIDATED, không phải ACCEPTED nếu chưa có accepted authority.

### 23.3. Định nghĩa một acknowledgement hữu ích

~~~text
AssignmentRef: DEMO_OWNER_ASSIGNMENT_A
AssetRef: ORDERS_DATASET
ActivityScope: ORDER_FULFILLMENT
SourceSchemaVersion: V3
OwnerPrincipalRef: DEMO_ORDER_DOMAIN_OWNER
AuthorityRef: APPROVED_DOMAIN_MANDATE_V2
Accepted: YES, via verified internal identity
AcceptedAt: synthetic timestamp
ClassificationReviewRef: DEMO_LABEL_REVIEW_A
PurposeReviewRef: DEMO_PURPOSE_REVIEW_A
LifecycleReviewRef: DEMO_RETENTION_REVIEW_A
EffectiveUntil: per policy
ExcludedScopes: third-party AI training, unrelated CRM datasets
~~~

### 23.4. Owner có quyền reject assignment

Nếu người được gán không sở hữu dataset, cho reject với lý do và proposed authoritative route. Không ép người không có quyền ký để giải quyết blocker trên dashboard.

### 23.5. Attestation không chứng minh runtime security

Owner đã ký DATA_CORRECT nhưng gateway có thể serialize extra fields. Technical controls cần independent integration tests và observed evidence.

### 23.6. Evidence không phải một file scan raw

Metadata, decisionRefs, protected case evidence, synthetic fixtures và safe test sinks đủ cho đa số review; raw data access khi cần phải scoped và auditable.

## 24. Data classification và label ownership readiness

### 24.1. Owner biết fields nào?

Một bảng có orderRef, status, customerEmail, fraudNote và authToken. Owner phải xác nhận data semantics hoặc engage stewards, không chỉ gắn table=INTERNAL.

### 24.2. Classification acceptance questions

- Có approved taxonomy version?
- Source/nested fields mới đã discover?
- Có semantic category và sensitivity phù hợp không?
- Có UNKNOWN/DISPUTED/STALE fields?
- Data owner có xử lý trường hợp detector FP/FN?
- Labels có propagate theo lineage sang events/exports/copies?
- Có output-specific labels sau aggregate/pseudonymize?
- Có content/attachment notes nằm ngoài known schema?
- Có actual enforcement ở API/DB/DLP ngoài catalog không?

### 24.3. Conservative container protection

Raw mixed dataset có thể cần high-protection storage label, nhưng purpose-specific status view vẫn chỉ xuất approved safe fields. Owner không được chọn một label cho mọi purpose rồi bỏ kiểm.

### 24.4. Candidate không tự approved

Một PII detector báo contact-like string hoặc orderRef nhầm gov ID cần verified owner/oracle review. Cũng không tự downgrade high-risk data vì một false positive.

### 24.5. Tạm thời UNKNOWN

Nếu new field chưa review, external raw egress thường phải restrict/defer theo approved policy. Ghi review owner/deadline, không dùng UNKNOWN như exemption vĩnh viễn.

### 24.6. Positive utility

Over-masking legitimate orderRef có thể phá support; cần positive and negative synthetic tests. Owner xác nhận business fields thực sự cần, security xác minh không mở cổng cho sensitive data.

## 25. Purpose, necessity và allowed recipient ownership

### 25.1. Cùng data class có nhiều uses

Một contactEmail được xử lý cho transactional message, support, marketing hoặc AI training là các hoạt động khác nhau. Owner assignment cần map activityRef và decision authorities, không coi source ownership là approval mọi use.

### 25.2. Checklist processing activity

~~~text
ActivityRef and business outcome
Business/process owner, data owner
Data subjects/types/categories
Purpose and necessity matrix
Legal/notice/consent or other condition reviews as applicable
Source/derived assets and fieldsets
Permitted actions, tenants and subjects
Recipients, processors, subprocessors, regions
Retention/hold/deletion handling
Security, masking, logging and testing controls
Change review and exception process
~~~

### 25.3. Source owner và recipient owner

Owner của Orders source xác nhận field semantics; owner của Notification pipeline xác nhận approved minimal message và vendor recipient policy. Không tự dùng source ownerRef để chứng minh vendor terms hợp lệ.

### 25.4. Not necessary fields không được migrate “phòng khi cần”

Data owner/business owner challenge full-profile export; thay bằng source-side aggregate, token, minimal projection hoặc no collection nếu đạt legitimate outcome.

### 25.5. Consent/subject restrictions thay đổi theo thời gian

Owner cần biết system xử lý revoked permissions, opt-outs, assignment changes, queue retries. Sensitivity label không tự encode eligibility.

### 25.6. New purpose = new review

AI training, profiling, third-party enrichment hoặc marketing analytics không mặc nhiên kế thừa approval của order fulfillment; gate phản ánh current versioned activity scope.

## 26. Access authorization và data owner involvement

### 26.1. Owner xác nhận who-needs-what

Owner có thể đề xuất roles/fieldsets theo nghiệp vụ, nhưng identity/IAM/ABAC logic phải do security/engineering triển khai và test.

### 26.2. Một role cần resource/tenant scope

SUPPORT_ROLE đọc assigned ticket không đồng nghĩa toàn CRM; ORDER_OWNER đọc own order status không đọc order khác cùng INTERNAL label.

### 26.3. Access review evidence

~~~text
Principal/WorkloadRef
Action: READ_STATUS / READ_CASE / EXPORT / SHARE / RESTORE
ResourceRef and tenant/relationship policy
Approved purpose and fieldset
Data sensitivity/classification version
Approved recipient or destination
GrantedBy authority, grantedAt, expiresAt
LastUsed / observed effective permissions
Review owner and nextReviewAt
~~~

### 26.4. READ không bằng EXPORT

Một người có quyền xem một ticket có thể vẫn không được CSV export, send to Slack hoặc enable AI provider. Data owner/business owner phải phân biệt operations.

### 26.5. Break-glass

Emergency scoped access cần purpose/case, duration, authorized approval, observed audit, post-use review và revocation. Owner consent chưa tự cho phép root shell dump.

### 26.6. Owner self-access

Một data owner không cần superuser mặc định để ký reviews. Use metadata/protected evidence and JIT scoped access when necessary, tránh tạo privileged path không kiểm soát.

## 27. Retention, deletion và legal hold owner readiness

### 27.1. Owner phải biết lifecycle obligations

Dữ liệu có thể ở primary, replica, cache, search, warehouse, queue/DLQ, logs, SFTP export, SaaS, test clone và backup. Owner assignment cần accountability cho full lifecycle, dù từng backend có operator riêng.

### 27.2. Retention không phải một TTL theo nhãn

Purpose, data category, time anchor, exception, hold và copy type quyết định schedule; legal authority review khi cần. Gắn owner rồi đặt retention=FOREVER không phải kiểm soát.

### 27.3. Legal hold

Nếu approved hold gắn một subset, owner/LEGAL/technical phải preserve đúng scope nhưng restrict ordinary use; không hủy hold để đạt cleanup metric.

### 27.4. Deletion request

Data owner tham gia xác định source/derived targets, processors và limitations; privacy ops/legal xác định rights/conditions, platform thực thi và verify. Một DELETE 202 không chứng minh all backups erased.

### 27.5. Restore reconciliation

DR owner phục hồi historical snapshot có thể mở revoked grants hoặc data đã xóa. Current deletion/restriction/consent/label policies phải được áp trước phục vụ.

### 27.6. Closure evidence

Ghi per target VERIFIED_ACTIVE_DELETED, RESTRICTED, PROVIDER_ATTESTED, BACKUP_RESIDUAL, UNKNOWN; có owner theo dõi residuals, không báo universal physical erasure chưa chứng minh.

## 28. Production change triggers: khi phải revalidate owner

| Trigger | Vì sao cần owner review |
|---|---|
| New source/table/field | New semantics/sensitivity |
| New nested JSON key | May bypass approved schema |
| New ETL transform/data product | New derived purpose/owner |
| New Kafka consumer/CDC | Expanded recipients/replay |
| New SaaS/AI feature | Contract, logging/training uses |
| New region/subprocessor | Transfer/recipient scope |
| New production test clone | Raw data proliferation |
| New backup/restore pipeline | Retention and current restrictions |
| Data subject rights/deletion change | Lifecycle ownership |
| New role/tenant access pattern | Over-broad authorization |
| Department reorg/team split | Existing owner authority stale |
| Owner leaves/suspension | Need succession |
| New legal hold/release | Preservation and disposition |
| Incident or audit finding | Remediation owner and review |
| Migration/cutover/decommission | Transfer ownership/copies |
| Long-lived exception expiry | Review current risk/controls |

### 28.1. Trigger detection nên tự động hóa metadata

Schema diff, directory events, infrastructure inventory, contract notices, IAM changes và owner acceptance due dates tạo review tasks. Nhưng outputs cần người có authority quyết semantic/legal conditions.

### 28.2. Changes không tự cập nhật scope

Một source owner cho dataset V1 chưa chấp thuận output dataset V2 cho marketing; do not silently add to approved registry.

### 28.3. Risk-tier review

Low-risk change có thể dùng standard approved patterns; high-impact processing requires deeper review. No blanket waive for critical unknown sensitive transfers.

### 28.4. CI gate và runtime monitor khác

Code review không thấy manual SFTP, cloud console export hoặc vendor toggle. Ownership drift cần continuous monitoring ngoài Git.

### 28.5. Handover trước deploy

Nếu owner không thể review release và không có delegate, có thể defer high-risk feature hoặc dùng constrained safe baseline. Không tự assign bất kỳ developer có mặt để ký.

### 28.6. Timeline thực tế

Business deadlines không làm legal restrictions biến mất. Đưa alternatives: synthetic pilot, minimal feature, restricted staging hoặc phased release theo authority.

## 29. Production go/no-go model cho owner assignment

### 29.1. States nên tách

~~~text
NOT_DISCOVERED
DISCOVERED_OWNER_UNKNOWN
OWNER_PROPOSED
OWNER_DIRECTORY_VALIDATED
OWNER_AUTHORITY_PENDING
OWNER_ACCEPTANCE_PENDING
OWNER_ACCEPTED
OWNER_SCOPE_REVIEW_REQUIRED
OWNER_VERIFIED_CURRENT
OWNER_EXPIRED_OR_REVOKED
OWNER_CONFLICTED
REASSIGNMENT_IN_PROGRESS
EXCEPTION_TIMEBOXED
NOT_APPLICABLE_WITH_APPROVED_REASON
~~~

### 29.2. OwnerVerified không phải chỉ check một state

Gate còn cần matching asset/schema/processing scope, accessible escalation route, high-risk review obligations, no unresolved severe finding và effective config evidence theo risk.

### 29.3. Go-live decision table

| Owner state | Processing risk/scope | Candidate outcome |
|---|---|---|
| VERIFIED_CURRENT + required approvals/tests pass | Approved current flow | ALLOW_SCOPED |
| OWNER_PROPOSED chưa accept | New external sensitive transfer | BLOCK/DEFER |
| OWNER_EXPIRED | New high-risk use | BLOCK + reassign |
| OWNER_UNKNOWN | Existing critical service | Escalate + interim safe continuity |
| Owner accepted, new schema unreviewed | Additional fields export | BLOCK_NEW_FIELDS |
| Valid delegated owner, current scope | Standard internal use | ALLOW under approved policy |
| Vendor internal copy not directly visible | Existing contracted feature | ATTESTED/UNKNOWN + follow-up |
| Scoped exception approved, current and legal | Explicit narrow handling | CONDITIONAL with expiry |
| Exception request violates mandatory condition | Any | REJECT |
| All owner data valid but PEP test fail | Any material risk | FAIL technical release gate |

### 29.4. No unconditional allow by metadata

Boolean ownerAssigned=true does not open raw transfer without current purpose/recipient/fieldset/authorization.

### 29.5. No unconditional shutoff of legitimate production

If a low-impact catalog contact changes, operationally critical approved flows may use bounded fallback under policy; high-risk new uses must not silently fail-open.

### 29.6. Gate evidence should be contextual

DecisionRef, sourceSnapshot/schemaVersion, ownerAssignmentRef, verified role, purposeRef, recipientRef, policyVersion, testRefs, exceptions, current date and unverified scopes.

## 30. Owner exception management

### 30.1. Khi nào dùng exception?

Ví dụ một legacy asset có business purpose bắt buộc nhưng authority handover đang chờ; temporary restricted archive may be necessary. Một exception **không** làm unknown owner trở thành verified owner.

### 30.2. Record yêu cầu

~~~text
ExceptionRef and requester
DataAsset/Activity/Recipient exact scope
Missing ownership requirement and reason
Interim accountable coordinator / escalation authority
Risk/sensitivity, business necessity and legal review
Compensating controls (restrict access/export/retention)
Authorized approver, separation of duties
EffectiveFrom, ExpiresAt, review trigger
Remediation owner and due date
Actual technical enforcement evidence
Temporary copies/deletion/cleanup plan
~~~

### 30.3. Không hợp thức hóa wrong purpose

Risk authority không thể cho phép processing trái luật chỉ bằng “exception accepted”. Legal/contract obligations vẫn áp dụng.

### 30.4. Exception không được vĩnh viễn

Một owner.UNKNOWN exemption có expiry, tracking và forced reassessment. “Migration only” phải ghi destination, fields, retention/holds và rights trong scope.

### 30.5. Independent review

Requester không nên tự approve exception high-impact. PO/SEC/LEGAL challenge tùy risk và policy; final authority theo charter.

### 30.6. Closure phải verify backend

Exception EXPIRED nhưng old service IAM grant vẫn có thể hoạt động. Reconcile actual permissions, recipients và prior raw copies, không chỉ update registry.

## 31. SQL: data asset và owner registry

Đây là **PostgreSQL-like schema minh họa** cho metadata. Không lưu raw personal records, credentials hay contract secrets; production cần thêm IAM, row-level authorization, unique active scopes, audit immutability, migrations, concurrency/temporal rules, foreign keys và legal retention.

### 31.1. Independent asset registry

~~~sql
CREATE TABLE governed_data_asset (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_system_reference VARCHAR(180) NOT NULL,
    asset_kind VARCHAR(100) NOT NULL,
    source_schema_version VARCHAR(120),
    source_inventory_reference VARCHAR(180) NOT NULL,
    data_classification_state VARCHAR(80) NOT NULL,
    discovery_state VARCHAR(80) NOT NULL,
    last_discovered_at TIMESTAMPTZ NOT NULL
);
~~~

### 31.2. Owner identity and authority

~~~sql
CREATE TABLE governed_owner_authority (
    authority_reference VARCHAR(180) PRIMARY KEY,
    principal_reference VARCHAR(180) NOT NULL,
    role_reference VARCHAR(120) NOT NULL,
    organizational_domain_reference VARCHAR(180) NOT NULL,
    delegation_authority_reference VARCHAR(180),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    directory_validation_state VARCHAR(80) NOT NULL,
    authority_state VARCHAR(80) NOT NULL
);
~~~

### 31.3. Ownership acceptance with exact scope

~~~sql
CREATE TABLE data_owner_assignment (
    assignment_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES governed_data_asset(asset_reference),
    owner_authority_reference VARCHAR(180) NOT NULL
        REFERENCES governed_owner_authority(authority_reference),
    processing_activity_reference VARCHAR(180),
    ownership_scope_reference VARCHAR(180) NOT NULL,
    owner_state VARCHAR(80) NOT NULL,
    accepted_by_principal_reference VARCHAR(180),
    accepted_at TIMESTAMPTZ,
    evidence_reference VARCHAR(180),
    approved_scope_version VARCHAR(120) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ
);
~~~

### 31.4. Không coi principal_reference là free-form email

Trong hệ thống thật, principal_ref resolve tới directory identity đã xác thực. Email/alias có thể thay đổi hoặc tái sử dụng; không dùng display name làm durable owner key.

### 31.5. Có thể cần multiple assignments

Shared dataset có process-specific owner và source owner; production cần rules về primary accountable owner per decision scope, uniqueness và conflict resolution.

### 31.6. Không cho update lịch sử bằng overwrite

Khi owner chuyển team, lưu prior assignment effectiveUntil/history và create new version. Để audit T1 phải biết authority tại T1.

## 32. SQL: owner acceptance, metadata gaps và hiệu lực

### 32.1. Tìm assets không có current accepted assignment

~~~sql
SELECT a.asset_reference, a.asset_kind, a.source_system_reference
FROM governed_data_asset a
WHERE a.discovery_state = 'DISCOVERED'
  AND NOT EXISTS (
    SELECT 1
    FROM data_owner_assignment o
    JOIN governed_owner_authority auth
      ON auth.authority_reference = o.owner_authority_reference
    WHERE o.asset_reference = a.asset_reference
      AND o.owner_state = 'ACCEPTED'
      AND o.accepted_by_principal_reference IS NOT NULL
      AND o.accepted_at IS NOT NULL
      AND o.evidence_reference IS NOT NULL
      AND o.effective_from <= :trusted_now
      AND (o.effective_until IS NULL OR o.effective_until > :trusted_now)
      AND auth.effective_from <= :trusted_now
      AND (auth.effective_until IS NULL OR auth.effective_until > :trusted_now)
      AND auth.directory_validation_state = 'ACTIVE_VERIFIED'
      AND auth.authority_state = 'VALID'
  );
~~~

**Giới hạn:** Đây là candidate gap report, chưa kiểm owner_scope phù hợp activity, source schema version, conflicts, re-review triggers và approval authority thực. Không dùng nguyên truy vấn làm single authorization PEP.

### 32.2. Owner assignments hết hạn

~~~sql
SELECT assignment_reference, asset_reference, owner_state,
       owner_authority_reference, effective_until, review_due_at
FROM data_owner_assignment
WHERE (
    effective_until IS NOT NULL
    AND effective_until <= :trusted_now
) OR (
    review_due_at IS NOT NULL
    AND review_due_at <= :trusted_now
);
~~~

Review due không mặc nhiên làm legal ownership vô hiệu, nhưng cần governance process quyết có block, restricted mode hay re-attestation.

### 32.3. Candidate owner inactive

~~~sql
SELECT o.assignment_reference, o.asset_reference,
       auth.principal_reference, auth.directory_validation_state
FROM data_owner_assignment o
JOIN governed_owner_authority auth
  ON auth.authority_reference = o.owner_authority_reference
WHERE o.owner_state = 'ACCEPTED'
  AND auth.directory_validation_state <> 'ACTIVE_VERIFIED';
~~~

### 32.4. Không xóa asset chỉ vì owner không hợp lệ

Tạo orphan finding; preserve source/lineage metadata theo retention, restrict risky new use và assign reassignment authority.

### 32.5. Số lượng asset có owner và nguồn chưa quét

Query registry chỉ biết assets đã ghi. Đối chiếu independent source inventory/connector health để không quảng cáo 100% khi shadow datasets nằm ngoài denominator.

### 32.6. SQL readiness check không thay policy

Trusted role/mandate, scope evaluation, purpose, recipient and fieldset version phải được kiểm ở service/PDP; SQL filter hiện tại chỉ hỗ trợ audit.

## 33. SQL: processing owner, copy responsibility và evidence

### 33.1. Processing activities

~~~sql
CREATE TABLE governed_processing_activity (
    activity_reference VARCHAR(180) PRIMARY KEY,
    business_owner_reference VARCHAR(180) NOT NULL,
    approved_purpose_reference VARCHAR(180) NOT NULL,
    lawful_review_reference VARCHAR(180),
    approved_fieldset_reference VARCHAR(180),
    recipient_policy_reference VARCHAR(180),
    retention_policy_reference VARCHAR(180),
    activity_state VARCHAR(80) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ
);
~~~

### 33.2. Asset/activity/copy responsibility

~~~sql
CREATE TABLE governed_data_flow_responsibility (
    responsibility_reference UUID PRIMARY KEY,
    activity_reference VARCHAR(180) NOT NULL
        REFERENCES governed_processing_activity(activity_reference),
    source_asset_reference VARCHAR(180) NOT NULL
        REFERENCES governed_data_asset(asset_reference),
    derived_or_copy_asset_reference VARCHAR(180)
        REFERENCES governed_data_asset(asset_reference),
    data_owner_assignment_reference UUID NOT NULL
        REFERENCES data_owner_assignment(assignment_reference),
    technical_operator_reference VARCHAR(180),
    recipient_reference VARCHAR(180),
    responsible_action VARCHAR(80) NOT NULL,
    copy_evidence_state VARCHAR(80) NOT NULL,
    verified_at TIMESTAMPTZ
);
~~~

### 33.3. Tìm flows có owner source nhưng chưa có owner copy

~~~sql
SELECT
    r.activity_reference,
    r.source_asset_reference,
    r.derived_or_copy_asset_reference,
    r.copy_evidence_state
FROM governed_data_flow_responsibility r
WHERE r.derived_or_copy_asset_reference IS NOT NULL
  AND (r.technical_operator_reference IS NULL
       OR r.copy_evidence_state IN ('UNKNOWN', 'UNVERIFIED'));
~~~

Không yêu cầu technical operator riêng trong mọi mô hình; query chỉ là cue review nếu org policy cần. Accountable data owner và execution owner phải phân biệt.

### 33.4. Evidence references không nên chứa raw data

Storage location/contract fields có thể business sensitive; dùng role-scoped protected reference, không log S3 signed URLs hoặc actual secrets.

### 33.5. Multi-tenancy of registry

Một shared governance service cần authorization cho organizations/tenants và decision types; metadata của tenant B không tự hiển thị cho A dù cả hai cùng classification INTERNAL.

### 33.6. Temporal consistency

Khi kiểm một export xảy ra tại T1, resolve owner/grants/purpose/decision versions đúng hiệu lực tại T1; không dùng current approvals để hợp thức hóa actions trong quá khứ.

## 34. YAML: production readiness gate cho data owner

Đây là **policy-as-code mẫu** để minh họa, không phải cấu hình native của một framework compliance hay bằng chứng đã được deploy.

~~~yaml
policy_id: DATA_OWNER_PRODUCTION_READINESS_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Checklist production
lesson: Đã gán data owner
approval_state: NEEDS_REVIEW

scope:
  inventory_ref: APPROVED_INDEPENDENT_SOURCE_MAP_V1
  include:
    - SOURCE_DATABASES_AND_FIELDS
    - NESTED_JSON_AND_UNSTRUCTURED
    - EVENTS_CDC_RETRY_AND_DLQ
    - FILE_EXPORTS_AND_EXTERNAL_RECIPIENTS
    - LOGS_APM_SUPPORT_AND_SEARCH
    - BI_ANALYTICS_AI_AND_DERIVED_OUTPUTS
    - TEST_PROD_DERIVED_COPIES
    - BACKUP_DR_AND_RESTORED_COPIES
    - SaaS_AND_VENDOR_PROCESSING
  unreachable_source: REPORT_UNKNOWN_AND_OWNER_TRIAGE

owner:
  authoritative_principal_registry_ref: VERIFIED_ORG_DIRECTORY_V1
  mandate_registry_ref: APPROVED_OWNER_ROLE_CHARTER_V1
  require_domain_scope_match: true
  require_explicit_acceptance: true
  require_effective_assignment_version: true
  require_working_contact_and_escalation: true
  require_deputy_for_high_criticality: true
  candidate_assignment_not_approved: true
  shared_alias_without_authority_not_sufficient: true
  inactive_or_expired_owner: BLOCK_NEW_HIGH_RISK_USE

reviews:
  classification_ref: APPROVED_FIELD_LABEL_CATALOG_V1
  business_purpose_ref: APPROVED_PROCESSING_PURPOSE_REGISTRY_V1
  legal_review_required_when_applicable: true
  retention_and_hold_ref: APPROVED_LIFECYCLE_POLICY_V1
  recipient_and_vendor_ref: APPROVED_RECIPIENT_FEATURES_V1
  prohibit_blanket_permission_from_owner_name: true
  unknown_field_external_egress: RESTRICT_AND_REVIEW

release:
  new_high_risk_activity_without_owner: BLOCK
  new_unapproved_recipient: BLOCK
  source_schema_drift: REQUIRE_REVIEW
  require_positive_business_tests: true
  require_negative_data_disclosure_tests: true
  require_actual_test_sink_activation: true
  owner_only_not_sufficient_for_release: true
  allow_safe_standard_patterns_with_current_approval: true

exceptions:
  decision_authority_required: true
  conflict_of_interest_review_required: true
  scoped_asset_activity_and_recipient: true
  expiry_and_remediation_owner_required: true
  cannot_override_mandatory_law: true
  reconcile_effective_permissions_on_expiry: true

lifecycle:
  owner_for_primary_and_downstream_copies: true
  preserve_valid_scoped_legal_holds: true
  do_not_reset_retention_anchor_at_migration: true
  deletion_reconcile_search_cache_queue_log_and_vendor: true
  restore_apply_current_restrictions: true
  provider_internals_not_automatically_verified: true

evidence:
  no_raw_personal_data_in_owner_registry: true
  distinguish_declared_validated_accepted_observed_unknown: true
  record_owner_scope_policy_and_schema_version: true
  include_connector_health_and_independent_denominators: true
  report_missing_owner_and_stale_assignments: true

review_triggers:
  - OWNER_LEAVES_OR_ROLE_CHANGES
  - ORGANIZATIONAL_RESTRUCTURE
  - NEW_ASSET_FIELD_OR_DATA_PRODUCT
  - NEW_PURPOSE_RECIPIENT_OR_AI_FEATURE
  - NEW_COPY_LOG_BACKUP_OR_VENDOR
  - RETENTION_HOLD_DELETION_OR_DSAR
  - INCIDENT_OR_CONTROL_DRIFT
  - EXCEPTION_EXPIRY
  - CUTOVER_OR_DECOMMISSION
~~~

### 34.1. Không coi YAML status là quyền

approval_state NEEDS_REVIEW có nghĩa mẫu chưa được duyệt. Runtime phải hỏi trusted owner/authority/purpose registries, không tin payload x-privacy-approved=true.

### 34.2. Block rule nên bám actual data flow

Nếu control chỉ kiểm dashboard nhưng exporter không kết nối PDP, policy không ngăn leakage. Kiểm producer/consumer/serializer/side effects ở actual test sinks.

### 34.3. Lifecycle có nhiều owners

Data owner không nhất thiết tự execute snapshots purge; cần DR/platform operators và evidence/reporting, tránh status ownerAssigned PASS nhưng deletion unknown.

### 34.4. Lawfulness không thể mã hóa thành string tự đặt

Internal APPROVED không tự thay legal requirements; legal/DPO/contract authority theo jurisdiction phải tham gia khi cần.

### 34.5. Bảo đảm positive workflow

Đặt owner requirement strict nhưng có safe fallback cho authorized critical internal operations theo policy, để không gây outage do HR directory tạm unavailable; không được fail-open new high-risk export.

## 35. Java/Spring Boot-style: verify owner assignment

### 35.1. Trusted models

~~~java
// Conceptual records, not built-in Spring classes.
record DataAssetScope(
    String assetReference,
    String schemaVersion,
    String activityReference,
    String recipientReference
) {}

record VerifiedWorkloadIdentity(
    String servicePrincipalReference,
    String tenantReference
) {}

record OwnerAttestation(
    String assignmentReference,
    String ownerPrincipalReference,
    String mandateReference,
    String approvedScopeReference,
    String reviewVersion,
    boolean accepted
) {}
~~~

### 35.2. Readiness check

~~~java
// Pseudocode; project-defined ports.
public OwnerReadiness verifyCurrentOwnership(
        VerifiedWorkloadIdentity workload,
        DataAssetScope target) {

    var inventory = catalog.requireDiscoveredAsset(
        target.assetReference(), target.schemaVersion());

    var assignment = ownerRegistry.requireCurrentAssignment(
        inventory.assetReference(),
        target.activityReference());

    var owner = authorityDirectory.requireCurrentPrincipalAndMandate(
        assignment.ownerPrincipalReference(),
        assignment.mandateReference());

    if (!assignment.isAcceptedBy(owner.principalReference())
            || !assignment.matchesSourceSchema(target.schemaVersion())
            || !assignment.covers(target.activityReference())) {
        return OwnerReadiness.reviewRequired(
            inventory.assetReference(), "OWNER_SCOPE_NOT_VERIFIED");
    }

    return OwnerReadiness.verified(
        assignment.reference(), owner.principalReference(),
        assignment.approvedScopeReference());
}
~~~

### 35.3. Không tự suy việc đã verify auth từ class name

VerifiedWorkloadIdentity phải được tạo từ trusted auth context, không deserialize trực tiếp untrusted JSON. Principal/mandate resolution cần current directory và policy validation.

### 35.4. Ownership gate không phải egress allow

Một return VERIFIED chưa đủ cho transfer; purpose, legal/recipient, classification, access, retention và actual payload controls cần gates khác.

### 35.5. Invalid owner and operational fallback

Nếu registry unavailable, log safe status UNKNOWN; áp approved decision về defer, restricted internal mode hoặc signed cached review có revocation/time bounds. Không tự phát hành raw data ra external recipient.

### 35.6. Concurrency/time-bound state

Owner có thể bị revoked giữa approval và side-effect; với queued exports cần re-check current grant và policy khi gửi, hoặc thiết kế transactional authorization/revocation semantics.

## 36. Java: kết hợp ownership và data-flow gate

### 36.1. Tách các loại quyết định

~~~java
record ApprovedTransferPlan(
    String activityReference,
    String dataAssetReference,
    String fieldsetReference,
    String recipientReference,
    String policyVersion
) {}
~~~

### 36.2. Sample orchestrator

~~~java
// Conceptual only; external effects must be idempotent and authorized.
public TransferReceipt sendMinimalOrderStatus(
        VerifiedWorkloadIdentity actor,
        String orderReference) {

    var decision = processingPolicy.requireApprovedActivity(
        actor, "ORDER_STATUS_NOTIFICATION");

    var ownership = ownerReadiness.verifyCurrentOwnership(
        actor,
        new DataAssetScope(
            decision.sourceAssetReference(),
            decision.sourceSchemaVersion(),
            decision.activityReference(),
            decision.recipientReference()));

    ownership.requireVerifiedOrApprovedScopedException();

    var allowed = recipientPolicy.requireCurrentAllowedFieldset(
        decision, actor, orderReference);

    var payload = orderProjection.readAuthorizedMinimal(
        allowed.tenantReference(), orderReference, allowed);

    dataClassGate.requireApprovedDataCategories(
        allowed, payload.outputSchema());

    var receipt = approvedTestOrProductionGateway.sendWithIdempotency(
        allowed.recipientReference(), payload,
        allowed.deliveryReference());

    safeAudit.recordTransferMetadata(
        ownership.assignmentReference(),
        decision.activityReference(), receipt.safeSummary());

    return receipt;
}
~~~

### 36.3. Missing owner không là missing data

Nếu owner verification fail, không xuất full source entity để tiếp tục workflow. Deny/defer particular unsafe side effect, preserve legitimate safe operations theo plan nếu có.

### 36.4. Không lấy owner do caller chỉ định

Thay vì read ownerRef từ HTTP request, resolve authoritative assignment by asset/activity/scope/version. Client không được ký giả mạo owner acceptance.

### 36.5. Không đủ nếu validator chạy sau send

Owner policy và data field gates phải chạy trước irreversible external transfer. Async outbox/retry phải đảm bảo grant còn hiệu lực theo policy tại thời điểm delivery.

### 36.6. Code chỉ là pseudocode

Classes, repositories, exceptions, transaction handling, IAM, PDP, test gateway và Spring wiring chưa được hiện thực. Không tự coi code snippet đã deploy hoặc đã đáp ứng luật.

## 37. JUnit-style: owner gate tests

### 37.1. Owner missing blocks new sensitive export

~~~java
@Test
void missingOwnerBlocksUnapprovedSensitiveExport() {
    var fixture = SyntheticOrders.withSensitiveMarker(
        "FAKE_OWNER_GATE_RESTRICTED_A");

    ownerRegistryTestDouble.setOwnerUnknown(fixture.assetRef());

    var outcome = testMigrationOrExport.attempt(fixture);

    assertThat(outcome.isDeniedOrDeferred()).isTrue();
    assertThat(externalTestSink.contains(
        "FAKE_OWNER_GATE_RESTRICTED_A")).isFalse();
}
~~~

### 37.2. Valid owner does not automatically authorize broad transfer

~~~java
@Test
void validOwnerStillRequiresMinimalFieldset() {
    var fixture = SyntheticOrders.withApprovedOwnerAndExtraFields();

    var receipt = testGateway.sendApprovedOrderStatus(fixture);

    assertThat(receipt.wasDeliveredToApprovedRecipient()).isTrue();
    assertThat(testSink.fields()).containsExactly(
        "orderReference", "statusCode");
    assertThat(testSink.containsSensitiveExtraFields()).isFalse();
}
~~~

### 37.3. Owner impersonation fails

~~~java
@Test
void callerCannotSelfDeclareOwner() {
    var request = SyntheticRequests.withUntrustedOwnerHeader(
        "DEMO_EXECUTIVE_PRINCIPAL");

    var outcome = testClient.attemptNewProcessingUse(request);

    assertThat(outcome.isDeniedOrReviewRequired()).isTrue();
    assertThat(ownerRegistry.approvedAssignmentCount()).isZero();
}
~~~

### 37.4. Inactive owner triggers reassignment

~~~java
@Test
void staleOwnerIsNotProductionReady() {
    directoryFixture.disablePrincipal("DEMO_OLD_OWNER");
    ownerAssignmentFixture.acceptedBy("DEMO_OLD_OWNER");

    var result = readinessEvaluator.evaluateCurrentAsset();

    assertThat(result.state()).isEqualTo("OWNER_REASSIGNMENT_REQUIRED");
    assertThat(governanceFindingSink.hasEscalation()).isTrue();
}
~~~

### 37.5. Positive critical internal workflow

~~~java
@Test
void validOwnershipSupportsLegitimateStatusRead() {
    var order = SyntheticOrders.forTenant("DEMO_TENANT_A");
    var response = testClient.asAuthorizedOwnerOfOrder(order)
        .getStatus(order.orderRef());

    assertThat(response.isSuccess()).isTrue();
    assertThat(response.statusCodeValue()).isEqualTo("SHIPPED");
    assertThat(response.containsRawPaymentToken()).isFalse();
}
~~~

### 37.6. Test harness activation

Negative marker absence không đủ nếu gateway/source không chạy. Positive synthetic event chứng minh active connector, data flow và observer trước khi kiểm no-leak.

### 37.7. Không dùng raw production subjects

Fixtures có fake orders, fake tenants, inert tokens và dummy domains. Tests cần enforce semantics thật nhưng không tạo production data copies mới.

## 38. Ma trận 90 tình huống kiểm thử production ownership

Bảng này là **test specification** với nguồn, principals và records synthetic. Nó không khẳng định các tests đã chạy, cũng không thay đánh giá pháp lý hay vận hành của hệ thống thật.

| ID | Tình huống | Expected result |
|---|---|---|
| OA01 | Source database có trong CMDB nhưng không catalog | Inventory gap/owner triage |
| OA02 | Catalog có 100 assets owner, independent inventory có 130 | Không báo 100% estate coverage |
| OA03 | Connector bị 403 nhưng báo zero orphan assets | Health/coverage FAIL |
| OA04 | Scanner mới tìm một hidden object bucket | Assign responsible triage owner |
| OA05 | OwnerRef NULL | NOT_READY |
| OA06 | ownerRef string UNKNOWN_OWNER | Không coi verified |
| OA07 | ownerRef trỏ nhân viên đã nghỉ | Reassignment required |
| OA08 | Owner là mailing list không có named lead | Authority/acceptance gap |
| OA09 | Owner group có verified accountable lead và active delegation | Allowed per charter |
| OA10 | Directory principal active nhưng không có domain mandate | AUTHORITY_PENDING |
| OA11 | Owner được auto-assign từ last Git committer | PROPOSED not ACCEPTED |
| OA12 | Owner reject vì không biết dataset | Re-triage |
| OA13 | Owner accepts đúng asset, current scope | Ownership evidence PASS |
| OA14 | Owner accepts Orders V1 nhưng V2 thêm sensitive field | Re-review |
| OA15 | Owner approval hết hiệu lực trước release | Block new high-risk use |
| OA16 | Owner được chuyển team không còn authority | Reassignment |
| OA17 | Owner accepted nhưng contact unreachable | Escalation readiness FAIL |
| OA18 | Primary owner out, valid scoped deputy active | Continuity path allowed |
| OA19 | Deputy được giao label review nhưng approve vendor raw export | DENY authority mismatch |
| OA20 | Client gửi header ownerApproved=true | Untrusted, cannot authorize |
| OA21 | Developer trực tiếp insert APPROVED state | Protected workflow enforcement |
| OA22 | Hai owner cùng accountable A cho same decision | Resolve governance conflict |
| OA23 | Source data owner rõ, AI output owner không có | Derived activity review pending |
| OA24 | Orders DB DBA được ghi là business owner | Role mismatch |
| OA25 | Privacy officer là default owner mọi dataset | Accountable business ownership gap |
| OA26 | Legal reviews retention, data owner tracks obligations | Complementary roles recorded |
| OA27 | Vendor là ownerRef thay mọi nội bộ | Need internal accountable owner |
| OA28 | Orphan support archive có legal hold | Preserve scoped; do not auto-delete |
| OA29 | Old inactive data product có unknown purpose | Restricted triage/disposition |
| OA30 | Standard public reference asset has reviewed owner and policy | Valid lightweight PASS |
| OA31 | Single owner of shared dataset, processing owners mapped separately | Scope PASS |
| OA32 | Sales team tự dùng customer data cho new purpose | Separate purpose approval |
| OA33 | Source owner accepts source, third-party copy ownership missing | Downstream gap |
| OA34 | ETL job operator được coi là AI training decision maker | Wrong authority |
| OA35 | Broker platform admin owns topic but not payload semantics | Missing data owner |
| OA36 | Kafka new consumer outside approved scope | Recipient review |
| OA37 | New event field added without owner semantic review | Field review gate |
| OA38 | DLQ retains raw before-image without lifecycle owner | Copy ownership finding |
| OA39 | Shared topic leaks tenant B to A | Authorization gate fail |
| OA40 | Kafka consumer discards B only after delivery | Not confidentiality proof |
| OA41 | SFTP export owner expired contract | Recipient/exit review |
| OA42 | File share inherited broad access; data owner exists | Security gate still FAIL |
| OA43 | Object old version contains raw PII | Version/copy responsibility |
| OA44 | Object public tag from uploader used as authority | Do not trust |
| OA45 | SQL table classified INTERNAL but secret field present | Owner label review |
| OA46 | Label candidate high-confidence but no approval | CANDIDATE state |
| OA47 | Owner reviewed false-positive orderRef regex | Narrow rule remediation |
| OA48 | High-risk positive fixture after FP tuning | Sensitive detection preserved |
| OA49 | Support agent reads unassigned case due same class | Deny cross-resource |
| OA50 | Assigned agent reads minimal approved case | Positive functionality PASS |
| OA51 | Source owner confirmed; API sends full entity | Technical data minimization FAIL |
| OA52 | Owner approved status-only fieldset | Minimal transfer PASS |
| OA53 | Owner accepts purpose but legal condition not reviewed | Legal gate pending |
| OA54 | Full raw customer profile sent to AI training without new purpose | DENY |
| OA55 | AI inference approved with minimal ticket excerpt | Purpose-scoped PASS |
| OA56 | RAG retrieval brings tenant B data into context | Retrieval ACL FAIL |
| OA57 | Embeddings treated anonymous based solely on absence of names | Linkability review |
| OA58 | Test DB named TEST but derived from production | Provenance/classification |
| OA59 | Synthetic QA fixture with verified provenance | Positive QA path |
| OA60 | CI artifact stores customer JSON outside approved retention | Copy/lifecycle finding |
| OA61 | Error logger copies bearer token to APM | Security/observability owner action |
| OA62 | Scanner finding writes raw PII to ticket | Secondary disclosure FAIL |
| OA63 | Backup metadata owner points old decommissioned service | DR owner succession |
| OA64 | Restore old snapshot with revoked user privileges | Current IAM reconcile |
| OA65 | Restore resurrects subject deleted after snapshot | Current deletion state |
| OA66 | Provider backup internal erasure not inspectable | ATTESTED/UNKNOWN |
| OA67 | Delete primary success, search cache remains | Per-target lifecycle PARTIAL |
| OA68 | Data owner exists but retention lacks anchor | Lifecycle approval pending |
| OA69 | Legal hold one record, cleanup deletes entire archive | Incorrect disposition |
| OA70 | Hold used to keep all records indefinitely | Overbroad retention finding |
| OA71 | DSAR arrives, no owner for downstream export | Routing gap |
| OA72 | DSAR valid request but deadline hardcoded global | Applicable rule review |
| OA73 | New vendor subprocessor feature; owner acceptance stale | Change review |
| OA74 | Different regions/support access routes not mapped | Transfer visibility pending |
| OA75 | Risk owner accepts mandatory unlawful processing | Invalid acceptance |
| OA76 | Requester self-approves high-risk orphan exception | Separation-of-duties FAIL |
| OA77 | Time-boxed exception expires; IAM grant still active | Effective revocation FAIL |
| OA78 | Owner accepted but policyVersion differs effective gateway | Drift finding |
| OA79 | Owner rejects assignment; workflow silently marks accepted | Acceptance audit FAIL |
| OA80 | Directory outage + cached signed bounded owner decision | Safe fallback only by policy |
| OA81 | Directory outage causes allow-all new raw export | FAIL |
| OA82 | Owner changes during async queued external transfer | Revalidate at side effect |
| OA83 | Owner handover without backup for critical pipeline | Continuity finding |
| OA84 | Reorg changes domain mandate and reviewers | Re-attestation trigger |
| OA85 | Decommissioned source but backup/copy remains | Ownership cannot vanish |
| OA86 | Dashboard 100% non-null owner fields, many placeholders | Verified coverage FAIL |
| OA87 | Scanner disabled; no owner issues reported | Health canary FAIL |
| OA88 | Owner validity PASS but positive order workflow always 403 | Functional gate FAIL |
| OA89 | Owner validity PASS but fake sensitive marker leaked | Egress gate FAIL |
| OA90 | Verified scoped ownership + approved use + effective positive/negative tests | Production-ready within scope |

### 38.1. Ba lớp oracle

- **Owner oracle:** Authority/identity/acceptance/assetScope hiện hành.
- **Policy oracle:** Purpose/fieldset/recipient/legal/retention đã duyệt.
- **Runtime oracle:** Actual API/DB/broker/test sink/traces/deletion outcomes.

Một test pass lớp đầu không suy hai lớp còn lại pass.

### 38.2. Synthetic-first

Sử dụng fake subject IDs, inert credentials, dummy emails thuộc example.invalid, fake tenants. Đừng lấy real customer data để test lookup của owner.

### 38.3. Positive controls bắt buộc

Gate block mọi data dù owner chưa ký làm negative pass; test legitimate approved flow phải có source hoạt động, recipient nhận đúng minimal payload và owner authority hợp lệ.

### 38.4. False negatives ở ownership catalog

Scanner chỉ liệt kê known assets, bỏ shadow data; owner coverage 100% trở thành false green. So independent denominator, last successful scan và unverified areas.

### 38.5. Classification khác ownership

Một source đã có data owner không có nghĩa tất cả fields đã được gắn nhãn đúng hoặc every purpose legal. Test separate gates, tránh owner-only permit.

### 38.6. Test coverage theo boundaries

Database, file shares, SaaS, provider internal backups và AI models có capabilities khác nhau. Nếu chưa trực tiếp test, báo NOT_RUN/ATTESTED/UNKNOWN, không ghi PASS nhờ mocked provider.

## 39. Gherkin: owner production-readiness gate

~~~gherkin
Feature: Every material production data flow has accountable ownership

  Scenario: A missing data owner blocks a new sensitive export
    Given a synthetic data asset is classified restricted
    And no current accepted owner exists for its activity
    When an application attempts a new external export
    Then the transfer is blocked or deferred
    And a safe orphan-owner finding is created

  Scenario: An owner name alone is not sufficient
    Given a catalog has ownerName for a critical dataset
    But the principal is inactive and no authority is verified
    When production readiness is evaluated
    Then the owner assignment fails current verification
    And a reassignment workflow is requested

  Scenario: A verified owner cannot authorize data outside approved purpose
    Given a current accepted data owner exists for order fulfillment
    But no approval exists for customer-data model training
    When the team enables AI training on the same data
    Then the new use is denied pending authorized purpose review
    And fulfillment can continue through its approved minimal flow

  Scenario: Domain-owner assignment does not cover a new derived copy automatically
    Given source Orders has a verified owner
    And a new BI raw landing dataset has no effective downstream responsibility
    When the warehouse pipeline is reviewed for production
    Then the derived copy is marked ownership-review-required
    And raw transfer is restricted until scope and controls are resolved

  Scenario: Producer and consumer ownership are separately recorded
    Given a message producer owns the approved event schema
    And an independent consumer proposes a new processing activity
    When the consumer requests access to the event topic
    Then the consumer activity owner and recipient policy are verified
    And source ownership alone cannot grant the requested consumer access

  Scenario: A valid group owner includes accountability and a working deputy
    Given a service team is an authorized group owner under the charter
    And its accountable lead, delegation and escalation route are current
    When a standard internal data-change review occurs
    Then ownership may be accepted within the group's approved scope
    And no unrestricted external transfer is implicitly granted

  Scenario: A caller cannot impersonate a data owner
    Given an HTTP request declares the executive as its data owner
    And no trusted acceptance record exists for this asset
    When the ownership gate evaluates the change
    Then the untrusted declaration is ignored
    And no owner acceptance is created

  Scenario: An expired owner exception does not leave old grants active
    Given a narrow temporary owner exception expired
    And an API export grant was issued under it
    When the exception reconciliation workflow runs
    Then the effective export grant is revoked or the issue escalated
    And old copies are tracked separately

  Scenario: An owner review survives neither schema drift nor reorganization
    Given a verified owner accepted schema V1 under a former domain mandate
    When a restricted field is added in V2 after reorganization
    Then the new scope requires current authority and semantic review
    And the new field cannot enter an unapproved external fieldset

  Scenario: Required business use remains functional
    Given an order status activity has current ownership and approved controls
    And the requester owns the synthetic order
    When the authorized status API is called
    Then the requester receives the correct minimal order status
    And unrelated sensitive fields are omitted

  Scenario: Missing scanner visibility cannot produce a green owner dashboard
    Given one expected data source is unreachable
    And no owner findings can be collected from it
    When governance coverage is reported
    Then the source is recorded as unverified
    And zero findings does not count as zero unowned assets

  Scenario: Decommissioning cannot abandon backup ownership
    Given an old application is retired
    And a legal-hold-related backup remains within approved retention
    When ownership handover is evaluated
    Then a valid archive and DR owner is recorded
    And restoration must apply current restrictions before serving

  Scenario: Subject deletion reaches all known copies with appropriate owners
    Given a valid synthetic deletion request has approved scope
    And source, cache, search, provider and backup responsibilities are mapped
    When the lifecycle workflow executes
    Then each target has a separately recorded outcome
    And unverified backend residuals are not reported as physically erased

  Scenario: A valid owner does not hide a failing enforcement gate
    Given a data owner is current and accepted
    And an API serializer includes an unapproved secret field
    When production integration tests observe actual payload bytes
    Then the overall release readiness fails
    Even though the owner assignment check succeeds

  Scenario: Incident escalation is routed when the primary owner is unavailable
    Given a current owner is unreachable during an incident
    And a verified deputy and incident commander route exist
    When a sensitive data disclosure is suspected
    Then the case is escalated to effective responders
    And raw evidence remains in a protected case store
~~~

### 39.1. Đây là đặc tả chưa tự chạy

Cần step definitions, test registry/directory, authorization evaluator, synthetic fixtures, safe broker/HTTP/file sinks và policy-controlled exceptions. Mock-only tests không chứng minh hiệu lực production.

### 39.2. Không coi mock owner là legal authorization

Một fixture "legalApproved=true" chỉ mô phỏng decision đã được approved; luật, hợp đồng và quyền data subjects thực tế vẫn cần người có thẩm quyền đánh giá.

### 39.3. Sink activation phải có chứng cứ

Nếu transfer không chạy, negative "no secret leaked" không xác minh policy. Một positive marker có mục đích rõ phải đi qua pipeline kiểm thử hoạt động.

### 39.4. Không biến production tests thành dữ liệu mới phải bảo vệ

Log test metadata/opaque references; không đính raw real PII/credentials vào CI, support tickets hay báo cáo governance.

## 40. Metrics và dashboard ownership readiness

### 40.1. Một tỷ lệ ownerRef != NULL không đủ

Tách **gán**, **xác minh identity**, **authority**, **acceptance**, **policy scope**, **technical enforcement**, **visibility** để tránh dashboard xanh giả.

### 40.2. Các metrics minh họa

| Metric | Denominator/ý nghĩa |
|---|---|
| Discovered asset coverage | Independent expected source inventory |
| Non-null owner reference share | Discovered assets; chỉ là sơ bộ |
| Verified active owner share | Identity + authority validated |
| Accepted ownership share | Correct current asset/activity scopes |
| High-sensitivity owner gaps | Critical/high-impact assets |
| Orphaned data assets | No currently accountable owner |
| Unreachable/unscanned sources | Outside actual observation |
| Time to assign/accept owner | Pending governance workflow |
| Stale assignments | Review due/expired/invalid directory |
| Ownership handover completion | Reorg/exit/cutover assets |
| Purpose and necessity mapped | Active processing activities |
| Field label review coverage | Discovered in-scope fields |
| Downstream copy owner coverage | ETL/BI/AI/log/vendor/backup copies |
| Unapproved new data flows blocked | Production negative test outcomes |
| Legitimate flows retained | Positive business test outcomes |
| IAM/egress drift | Runtime vs approved policies |
| Retention/hold owner coverage | Per-purpose/copy schedules |
| Deletion target coverage | Verified vs residual vs unknown |
| Exception age and expiry | Temporary ownership risk |
| Owner escalation response health | Contact/deputy operational readiness |

### 40.3. Mẫu công thức

\[
\operatorname{VerifiedOwnerCoverage} =
\frac{\text{in-scope assets có current accepted owner có authority}}
{\text{independently discovered in-scope assets}}
\times 100\%
\]

Công thức không thể đo invisible assets; báo separate source discovery gaps/last scans/unknowns.

### 40.4. Owner liveness không đo bằng ticket count

Contact response time, current role, acceptance và successful escalation routing quan trọng hơn chỉ số "có ai trong channel".

### 40.5. Zero orphan findings có thể đáng ngờ

Nếu scanner không truy cập broker hay SaaS, zero không chứng minh mọi source có owner. Canary + connector health and independent reconciliation.

### 40.6. Quality không chỉ số owner

Nhiều owners nhưng mọi source tự gán same executive mặc định có thể không đạt governance. Review actual domain authority, owner acknowledgements, decisions và high-risk sample audits.

## 41. CI/CD và release gates cho data ownership

### 41.1. Gate thiết kế

~~~mermaid
flowchart TD
    C["Product, schema, vendor or data-flow change"] --> I["Independent inventory and schema diff"]
    I --> O["Resolve active owner authority and acceptance"]
    O --> P{"Exact scope and activity covered?"}
    P -- "No/unknown" --> X["Owner triage, restricted mode or defer"]
    P -- "Yes" --> R["Check purpose, classification, retention and recipients"]
    R --> T["Positive business and negative privacy integration tests"]
    T --> G{"All required production gates pass?"}
    G -- "No" --> X
    G -- "Yes" --> D["Versioned controlled release"]
    D --> M["Runtime drift, owner validity and lifecycle monitoring"]
~~~

### 41.2. Pre-merge

Schema diff new fields, owner metadata validity, purpose-to-field contract, no full-entity serialization fallback, test fixtures, DLP/masking class. Không tạo friction không cần thiết cho purely unrelated code changes.

### 41.3. Pre-deploy

Owner authority/acceptance re-check, deployment schema/dataset inventory, recipient policy/contract, signed decisions, access permissions, staging/test-data provenance, retention/deletion/DR readiness.

### 41.4. After deploy

Runtime checks of actual egress, effective policy IAM, connector health, new vendor toggle, unowned copies, and unresolved exceptions. Git CI không thấy console/manual data exports.

### 41.5. Production gate must be typed

OWNERSHIP_PASS không thay PRIVACY_PASS, LEGAL_PASS, SECURITY_PASS, BUSINESS_FUNCTION_PASS; mỗi gate có evidence and scope, final release decision combines them.

### 41.6. Emergency change

Có thể dùng documented emergency process với authorized incident/release command, timeboxed risk treatment và retrospective review, không giả owner assignment completed nếu chưa biết.

### 41.7. False positive handling

Một scanner gán sai data owner (false ownership gap) cần evidence để resolve đúng scope, không disable global owner checks. Giữ synthetic cases phát hiện real orphan assets.

## 42. Runbook W1: kiểm tra owner trước khi mở production

### 42.1. Đầu vào bắt buộc

- Release/featureRef và business outcome.
- Asset/source/derived/copy inventory, schema versions.
- Current owner assignments và authority registry.
- Processing purposes, recipients và data fieldsets.
- Classification/labels và unknown fields.
- Retention, holds, deletion and backup/restore plans.
- Latest source scan health và test evidence.
- Exception register, risk owners, incident contacts.

### 42.2. Trình tự

1. Xác minh release thực sự chạm dữ liệu hay chỉ thay đổi không liên quan.
2. Đối chiếu independent inventory với data catalog, tìm orphan assets/copies.
3. Validate active owner principal/group, role/mandate, scope và expiry.
4. Check explicit owner acceptance and current schema/purpose version.
5. Confirm source and downstream processing/copy owner mapping.
6. Check purpose/necessity/recipient authority, legal/privacy review khi cần.
7. Review classification UNKNOWN, sensitive fields, access and masking.
8. Verify retention/time anchors/legal holds/deletion/copy responsibility.
9. Check synthetic positive + negative tests at actual data boundaries.
10. Check live monitoring, incident routing and available deputy.
11. Evaluate unresolved findings and timeboxed exceptions.
12. Produce signed decision record and release readiness, with limitations.

### 42.3. Production gate output

~~~text
ReleaseRef: DEMO_ORDER_STATUS_V3
InventoryScope: ORDERS_V3 + NOTIFICATION_EVENT_V2
SourceOwner: VERIFIED_CURRENT / ACCEPTED
ProcessingOwner: VERIFIED_CURRENT
RecipientOwner: VERIFIED_CURRENT
Classification: REVIEWED_FIELDS / UNKNOWN_NONE_IN_EXPORT
Retention: REVIEWED_WITH_COPY_MAP
SecurityPEP: OBSERVED_IN_INTEGRATION_TEST
PositiveBusinessTest: PASS
NegativeLeakTest: PASS
VendorInternalBackups: ATTESTED_OR_UNKNOWN
UnresolvedHighRisk: NONE_IN_DECLARED_SCOPE
Readiness: CONDITIONAL_TO_DECLARED_SCOPE
DecisionAuthorityRef: DEMO_RELEASE_AUTHORITY
~~~

Đây là báo cáo synthetic, không chứng nhận hệ thống thật; trạng thái CONDITIONAL cần conditions được ghi và theo dõi.

### 42.4. Khi phát hiện orphan

Không tự cho phép external transfer. Gắn governance coordinator, evidence, owner candidate, deadline và interim restriction; xử lý existing critical flows theo authority/runbook.

### 42.5. Khi owner đã ký nhưng runtime test fail

Release vẫn fail. Owner assignment chỉ là một gate; actual leakage, excessive access hoặc legitimate workflow breakage phải khắc phục riêng.

### 42.6. Handover evidence cho operations

SRE, security, privacy and business owners cần biết runbooks, escalation, current fields/recipients, known residuals và how to stop unsafe egress without deleting required data.

## 43. Runbook W2: bàn giao owner khi nhân sự hoặc tổ chức thay đổi

### 43.1. Trigger

Owner nghỉ/chuyển team, service được bán/chuyển, dữ liệu merge/split domains, data product chuyển nền tảng, third party exit hoặc legal/entity responsibility đổi.

### 43.2. Bước bàn giao

1. Ghi effective date of role change và assets/activities/copies affected.
2. Snapshot assignments, mandates, approvals, unresolved issues and sensitive classifications.
3. Xác định candidate successor có thực quyền trong domain.
4. Kiểm current access/role và độc lập reviewers.
5. New owner xem scope, purposes, sensitive fields, retention, held data, recipients, incidents và vendor obligations.
6. New owner accepts through authorized workflow, không chỉ trả lời chat.
7. Update data ownership map, escalation/deputy, asset catalog/lineage and processing contracts.
8. Kiểm old owner privileges revoked/scoped as needed.
9. Reconcile pending subject rights, legal holds, deletion/backup duties.
10. Re-run high-risk owner gate and actual positive/negative tests khi cần.
11. Record old/new effective windows, evidence, risk and follow-up.
12. Tránh gap: nếu chưa có successor, assign interim governance handling with limits và escalation.

### 43.3. Không xóa old records

Owner history là chứng cứ cho quyết định tại thời điểm cũ. Lưu theo approved governance retention; không overwrite acceptedBy để mọi quyết định quá khứ trông như người mới ký.

### 43.4. Không cho new owner tự inherit broad access

Một successor chấp nhận accountability không tự được access raw PII. IAM grants vẫn theo least privilege, purpose and action scope.

### 43.5. Pending owners

Nếu new owner chưa accept, mark REASSIGNMENT_IN_PROGRESS; new high-risk purposes deferred. Không gán full production system PUBLIC hoặc stale owner mặc định.

### 43.6. Proof of continuity

Test escalation route/on-call, authority signature and one synthetic change-review path. Một email forwarding đang hoạt động không chứng minh quyền quyết định hợp lệ.

## 44. Runbook W3: xử lý sự cố khi owner không rõ

### 44.1. Ví dụ sự cố

Một old SFTP job vẫn gửi khách hàng CSV cho external vendor, nhưng data catalog ghi owner là nhân viên đã nghỉ và không có contract owner.

### 44.2. Ứng phó

1. Tạo incident/finding with source, time, classification candidate, recipient và observed evidence.
2. Không copy raw CSV vào ticket/Slack để tìm owner.
3. Nhờ security/incident commander đánh giá containment: stop unsafe transfer, revoke credentials hoặc restrict path theo authority.
4. Xác định business process/source through lineage and independent inventory.
5. Lấy legal/vendor/privacy review khi data disclosure hoặc contract issues có khả năng.
6. Assign accountable incident/temporary coordinator, không giả đó là permanent data owner.
7. Tìm current business data owner, verify mandate and acceptance.
8. Reconstruct data categories, affected subjects/recipients, scope và copies.
9. Remediate source/export/permissions, evaluate historical vendor copies, backups and logs.
10. Chạy synthetic positive/negative tests: approved business transfer vẫn làm được, raw forbidden fields không đi.
11. Record confirmed/suspected/unknown facts, residuals, owner and next actions.
12. Update ownership registry, controls, contract/retention and release gates.

### 44.3. Điều chưa rõ phải được báo

Nếu old recipients đã download CSV nhưng không thể kiểm nội dung nội bộ của họ, report provider-confirmed/attested/unknown, không bảo “đã xóa hoàn toàn” dựa internal source cleanup.

### 44.4. Owner recovery khác breach determination

Owner missing là governance gap; disclosure assessment cần facts. Không kết luận mỗi orphan asset là privacy breach, nhưng không trì hoãn containment khi có credible risk.

### 44.5. Legal hold và evidence

Bảo toàn đúng scoped evidence under authority, không xóa logs chỉ vì muốn sửa dashboard. Restrict ordinary use, retention/deletion quyết theo proper roles.

### 44.6. Sau sự cố

Review RACI, catalog discovery, release gates, owner liveness, shared vendor contacts và unknown copies. Không chỉ thay ownerEmail rồi đóng ticket.

## 45. Runbook W4: reassessment định kỳ và tránh stale ownership

### 45.1. Cadence gợi ý theo risk

- Critical/high-impact flows: event-driven review và periodic attestation ngắn hơn.
- Standard internal data products: review theo change cycle/regular governance.
- Retired source: lifecycle ownership đến khi last obligations/copies kết thúc.
- High-impact outsourced/AI activity: review khi provider terms/feature/data categories change.

Không có một chu kỳ ngày universal theo luật; xác định trong approved governance policy, risk/operational capacity.

### 45.2. Dữ liệu kiểm tra định kỳ

~~~text
Owner effective and accepted?
Authority/domain/current group lead?
Primary/deputy escalation route works?
Asset/field/processing schema changed?
New consumers/exports/log/backup copies?
Classification/purpose/retention decisions current?
Unresolved legal holds/DSARs/incidents?
IAM and actual egress aligned with approved policies?
Vendor terms/subprocessors/region changed?
Pending exceptions expired and grants revoked?
Scanner source coverage/health accurate?
~~~

### 45.3. Review bằng data và evidence

Data owner không cần nhận raw PII dump mỗi quý. Dùng metadata diffs, synthetic test results, safe incident summaries, lineage/protected samples.

### 45.4. Không ép ký attestations khi không đủ evidence

Nếu provider internal backup không xem được hoặc source scanner bị 403, owner ghi limitation, evidence kind và follow-up; không ký “fully verified”.

### 45.5. Mẫu kết quả

~~~text
Ownership check: ACCEPTED_AND_CURRENT
Scope check: CURRENT_EXCEPT_NEW_AI_FEATURE
Escalation: VERIFIED
Source visibility: PARTIAL (1 external source unreachable)
Classification: REVIEW_REQUIRED_FOR_NEW_FIELD
Retention: CURRENT
Production new AI feature: DEFERRED
Existing approved order status: ALLOWED_WITH_SCOPED_POLICY
Next actions: owner + technical control deadlines
~~~

### 45.6. Metrics gắn hành động

Backlog age, high-risk orphan flows, expiry and recipient drift nên có owner, due dates, priorities; không chỉ báo dashboard pie chart.

## 46. Case study: go-live Order Platform có nhiều owner và bản sao

### 46.1. Bối cảnh synthetic

Một Order Platform gồm Spring Boot Orders API, PostgreSQL-like Orders DB, Kafka events, reporting warehouse, customer support CRM, Redis cache, object attachments, SaaS notification provider, APM logs, backup/DR và AI support summary.

### 46.2. Lúc đầu team báo “PASS: đã gán data owner”

~~~text
orders.ownerEmail: orders-team@example.invalid
orders.ownerAssigned: true
warehouse.ownerEmail: platform-team@example.invalid
notifications.owner: SaaS_PROVIDER
AI owner: team-ai
backups.owner: NULL
staging owner: QA
retention owner: "DEFAULT"
source inventory coverage: NOT_RECORDED
~~~

Các chuỗi là synthetic. Vấn đề: aliases chưa có accepted principal/authority, vendor không thay business owner, backups không có owner, default retention chưa reviewed.

### 46.3. Independent inventory phát hiện

| Asset/processing | Phát hiện | Missing owner dimension |
|---|---|---|
| Orders source database | Raw status, contact, payment token references | Domain acceptance/schema review |
| OrderUpdated event | v2 thêm shippingAddress | Schema/recipient review |
| Warehouse raw landing | Personal fields | Derived/processing owner |
| KPI aggregate | Reviewed counts | BI data-product owner |
| Support CRM | Text attachments and support exports | Business/contract owner |
| AI summary | Prompts, context, vendor output | Feature/purpose/retention owner |
| Redis cache/search | Copies of orders | Lifecycle/technical operator |
| APM error logs | Potential raw request fragments | Log content and platform owner |
| DR snapshot | Old revoked roles/deleted records | Backup recovery + data owner |
| QA staging | Production-derived clone | Provenance and cleanup owner |
| Old partner SFTP | Still scheduled | Recipient and decommission owner |

### 46.4. Nhu cầu nghiệp vụ

Khách hàng xem own order status, support xử lý assigned cases, delivery partner nhận minimal status/stop, analytics cần approved aggregates, AI có thể summary case nếu review riêng. Không use new model training mặc định.

### 46.5. Ownership graph

~~~mermaid
flowchart TD
    B["Business/process owner: Orders"] --> D["Accountable data owner: Orders source"]
    D --> DB[("Orders DB and fields")]
    DB --> E["Event producer / schema owner"]
    E --> C["Consumers with processing owners"]
    DB --> W["Warehouse raw landing: data product owner"]
    W --> A["Aggregate KPI: analytics owner"]
    DB --> X["Cache/search: lifecycle operators"]
    DB --> DR["Backups: DR operator + retained data owner"]
    S["Support case owner"] --> CRM[("CRM tickets and attachments")]
    CRM --> AI["AI feature processing owner"]
    G["Privacy/legal/security reviews"] --> B
    G --> S
    G --> AI
~~~

### 46.6. Mapping sau remediation

| Scope | Accountable owner | Technical operator | Review |
|---|---|---|---|
| ORDERS_SOURCE_V3 | Orders domain owner verified | Orders API/DB | Labels, purpose, retention |
| ORDER_STATUS_VIEW_V2 | Orders processing owner | Orders API | Fieldset/tenant authorization |
| DELIVERY_EVENT_V2 | Delivery activity owner | Kafka producer/gateway | Recipient/data categories |
| KPI_AGGREGATE_V2 | Analytics data-product owner | ETL/warehouse | Aggregation/linkability |
| CRM_SUPPORT_CASE | Support data/process owner | CRM SaaS operator | Retention/attachments/rights |
| SUPPORT_AI_INFERENCE | Support AI activity owner | AI service | Inference terms/RAG ACL |
| RAW_LOGS_APM | Application data owner with SRE | SRE platform | Safe logging/retention |
| ORDER_BACKUP_DR | Orders domain lifecycle owner | DR team | Restore/delete reconciliation |
| STAGING_PROD_CLONE | Source owner + QA processing owner | QA/platform | Sanitization/cleanup |
| LEGACY_SFTP_EXPORT | Contract/process owner | Batch operator | Recipient/cutover closure |

### 46.7. Chấp thuận ownership mẫu

~~~text
AssignmentRef: DEMO_OWN_ORDERS_V3
OwnerPrincipal: DEMO_ORDERS_DOMAIN_LEAD
MandateRef: APPROVED_ORDERS_MANDATE
AssetScope: ORDERS_SOURCE_V3
ProcessingScope: FULFILLMENT_AND_STATUS
ExplicitExcludedPurpose: AI_TRAINING
AcceptedAt: synthetic timestamp
ReviewEvidence: DATA_DICTIONARY_V3 + LABEL_REVIEW_V3
EffectiveState: CURRENT
Deputy: DEMO_ORDER_DEPUTY
CutoverRequirement: revalidate Kafka V2 and backup handling
~~~

### 46.8. Những điểm vẫn blocker sau owner mapping

- Kafka v2 có shippingAddress chưa được duyệt recipient fieldset.
- AI feature chưa rõ provider logging/training terms.
- Old test clone chưa có proof sanitization.
- Backup restore chưa kiểm current deletion/role restrictions.
- SFTP job cũ còn active sau cutover.

OwnerAssigned có thể PASS cho một số assets, nhưng overall go-live chưa đủ PASS cho new sensitive flows.

### 46.9. Technical fixes

- Typed minimal DTO cho status/assigned delivery.
- Producer-side field projection, broker ACL/tenant isolation.
- Source-side aggregation, raw warehouse restricted.
- Safe logger allowlist và failure-path tests.
- Synthetic QA fixtures thay clone, cleanup theo authorized runbook.
- DR restore gated by current IAM/deletion/retention state.
- AI feature synthetic-only until specific approval.
- Old vendor SFTP removed or documented/approved according to lifecycle.

### 46.10. Synthetic acceptance cases

1. Owner of Orders active, accepted, correct V3 scope.
2. Vendor listed but internal accountable processor owner verified.
3. Support actor A cannot fetch tenant B tickets.
4. Customer sees approved own status, no payment token fields.
5. Delivery test sink receives minimal fields, nothing extra.
6. AI training endpoint receives no raw support tickets.
7. Metadata/source inventory finds orphan old SFTP export.
8. Ownership reassign on old maintainer disable.
9. Old backup restored in isolated mode, current deletion/permissions applied.
10. Legitimate business operations continue after field/owner gates.
11. DLP/log tests detect fake sensitive marker on negative routes.
12. Metrics show unverified provider backup rather than 100% green.

### 46.11. Báo cáo release ví dụ

~~~text
Scope: ORDER_PLATFORM_MIGRATION_V3
Owner coverage: VERIFIED_FOR_CORE_ASSETS
Data processing owner coverage: PARTIAL_NEW_AI_AND_EXPORT
Classification and fieldsets: VERIFIED_FOR_ORDER_STATUS
Positive order function: PASS_SYNTHETIC_INTEGRATION
Negative forbidden field transfer: PASS_IN_TEST_SINK
Historical SFTP job: PENDING_RETIREMENT
Staging prod clone: PENDING_CLEANUP_EVIDENCE
Vendor AI training: NOT_APPROVED
DR restore/deletion reconciliation: PENDING_TEST
Overall readiness: PARTIAL / BLOCK_NEW_HIGH_RISK_FEATURES
~~~

### 46.12. Bài học

Gán owner không phải cuối quy trình mà là **đầu mối xác định ai có quyền phản biện, quyết định và chịu trách nhiệm** khi dữ liệu mới, bản sao, mục đích hay rủi ro phát sinh. Một production release chỉ đạt trong scope được verify, không phải vì mọi bảng đều có chuỗi email owner.

## 47. Các trường hợp biên khi xác định owner

### 47.1. Một data domain có nhiều legal entities

Một group company có thể dùng shared platform với separate controllers/processing roles. Owner nội bộ phải map đúng entity/processing activity/contract, không chọn một company-wide executive rồi suy thay mọi responsibilities.

### 47.2. Shared data product giữa nhiều regions

Có thể có global source data owner và regional process owners do local purposes/recipients khác. Reporting line và escalation khi conflicting policy cần rõ; không có một owner string để tự cho cross-border transfer.

### 47.3. Delegated stewardship và outsourced governance

External consultant có thể quản catalog hoặc đề xuất labels, nhưng organizational accountable authority và legal role phải có evidence. Không tự chuyển toàn bộ obligations sang hợp đồng vendor.

### 47.4. Data chủ yếu là public nhưng có personal logs

Một public product catalog vẫn có author/editor metadata, access logs hoặc subscriber activity. Một owner cho public content có thể chưa đủ cho analytics log data; cần phân biệt related assets.

### 47.5. Đối tượng chỉ tồn tại theo thời gian thực

Transient request body, streaming event, ephemeral cache hoặc in-memory inference prompt cũng là processing/copy paths. Owner assignment theo activity/schema và service boundaries thay vì cố tạo catalog row cho từng event.

### 47.6. Asset đồng nhất có inherited owner hợp lệ

Không bắt buộc named owner riêng cho từng CSV file khi policy đã quy định owner inheritance trên well-scoped folder/data product, có bounded semantics, runtime evidence và exceptions. Test inheritance gaps và source drift.

### 47.7. Owner có thể là nhóm nhưng không phải “mọi người”

Một governance-approved team/group owner có named accountable lead và delegation, thời hạn và deputy. Một alias data-team@example.invalid được điền mặc định cho mọi asset không đủ.

### 47.8. Chủ sở hữu tạm trong sự cố

Incident commander có thể điều phối containment trước khi xác định permanent business owner, theo quyền được giao. Interim owner không tự có quyền approve unrelated marketing exports.

### 47.9. Backup immutable

Không có granular deletion không có nghĩa không có owner. DR, business data owner và legal authority cần retention/restore constraints, residual windows và honest physical erasure limitations.

### 47.10. Tài sản không còn dùng nhưng vẫn có nghĩa vụ

Không có active API calls không có nghĩa được xóa. Data owner/lifecycle archive owner phải tiếp tục tồn tại cho records trong retention hoặc legal hold.

### 47.11. Phân biệt ownership và property rights

Trường hợp "data owner" có thể gây hiểu nhầm rằng công ty sở hữu dữ liệu cá nhân theo nghĩa tuyệt đối. Trong tài liệu governance, giải thích đây là accountability role; quyền/obligations của subjects/organizations vẫn áp dụng.

### 47.12. Khi legal/designation không rõ

Privacy officer/DPO/legal counsel involvement phải dựa áp dụng thực tế, không tự tuyên bố statutory compliance. Ghi UNKNOWN với responsible qualified reviewer, không điền approved để qua gate.

## 48. Đánh giá audit: chứng minh cái gì và không chứng minh cái gì?

### 48.1. Các cấp bằng chứng

| Evidence | Có thể chứng minh | Không thể tự chứng minh |
|---|---|---|
| OwnerName non-null | Metadata đã khai báo | Identity/current authority |
| Directory ACTIVE | Principal còn active | Domain mandate |
| MandateRef approved | Delegation có phạm vi | Owner đã tiếp nhận asset |
| AcceptedAt signed | Owner đã đồng ý trong scope | Classification/purpose đúng |
| Data dictionary reviewed | Semantics được xem | Gateway fieldset thực thi |
| PurposeRef approved | Một activity có decision | Mọi third-party use được phép |
| IAM configured | Policy được cấu hình | Effective runtime permissions |
| Integration negative test | Forbidden marker không lộ trong test scope | Không có mọi leak production |
| Positive test | Business minimal flow hoạt động | Không có hidden backup copies |
| Vendor attestation | Provider xác nhận trong stated scope | Byte-level self-verification |
| Source scan healthy | Connector hoàn thành declared scope | Unseen shadow assets không tồn tại |
| Closure review | Known findings xử lý theo evidence | Zero future risk |

### 48.2. Audit packet tối thiểu

~~~text
AssessmentRef and release scope
Source asset/field/copy and activity inventory version
Owner assignment, verified mandate and acceptance
Delegations, deputies and escalation routes
Classification/necessity/purpose review references
Recipient, vendor and contract review references
Retention/hold/deletion and backup responsibility map
Positive and negative runtime test evidence
Source scan health and independent denominator
Exceptions, risks, owner decisions and expiry
Unverified provider/legacy copies with follow-up
Authorized release decision and next review
~~~

### 48.3. Evidence phải được bảo vệ

Owner metadata và data-map paths có thể tiết lộ business structure; không đính customer names, government IDs, credentials, real raw payloads vào audit packet.

### 48.4. Sampling vs exhaustive proof

Review 20 high-risk records có thể tạo bằng chứng trong sample, không chứng minh all 20 million rows không có unsupported fields. Report sampling method, limits và synthetic corroboration.

### 48.5. External provider claims

Vendor report về hosting security không tự chứng minh deletion/training settings cho exact product feature. Scope/effective date và gaps cần người phụ trách.

### 48.6. Không dùng green label thay result

Một release có owner READY nhưng legal/provider/technical UNKNOWN thì overall state phải cho thấy partial readiness và decision required.

## 49. Anti-pattern production khi gán data owner

| Anti-pattern | Hệ quả | Khắc phục |
|---|---|---|
| Chỉ kiểm ownerRef không NULL | Fake coverage | Authority/acceptance verification |
| Gán owner mặc định cho tất cả assets | Không ai chịu domain thực | Business ownership mapping |
| Last committer = owner | Nhầm operator và decision authority | Mandate and acceptance |
| Data owner = DBA | Purpose/retention không rõ | RACI |
| Data owner = privacy officer cho mọi dataset | Governance role bị quá tải | Domain owners |
| Vendor là owner duy nhất | Internal accountability bị thiếu | Processing/vendor owner |
| Không cho owner từ chối assignment | Rubber-stamp | Reject/reassign workflow |
| Owner group không có lead | Escalation dead end | Verified team authority |
| Owner active nhưng role không có quyền | False approval | Validate mandate |
| Owner nghỉ việc không cập nhật | Stale approval | Directory/reorg triggers |
| Accepted V1 áp luôn V2 | Schema creep | Versioned scope |
| Source owner áp mọi derived output | AI/BI purpose creep | Downstream ownership |
| DB owner mà bỏ topic/DLQ | Unowned raw copies | Lineage and broker map |
| Data owner không rõ retention | Over/under-retention | Owner + legal/lifecycle policy |
| Một label cho mọi fields | Wrong masking/access | Field-level review |
| Không có owner thì delete ngay | Hold/records harm | Authorized disposition |
| Không có owner thì copy hết | Overcollection | Restricted triage |
| Owner có READ_ALL mặc định | Secondary exposure | Least privilege |
| Owner tự ký mọi exceptions | Conflict of interest | Separation of duties |
| Group owner shared mailbox hết hạn | Silent orphan | Operational contact tests |
| Owner assignment không có expiry/review | Role drift | Event-driven re-attestation |
| CI chỉ đọc owner.yml | Console/SaaS exports unseen | Runtime monitoring |
| Owner accepted = legal basis | Wrong authority | Separate legal review |
| Owner accepted = production ready | Security controls chưa test | Typed release gates |
| Label candidate = approved | FP/FN propagate | Reviewed oracle |
| Consent thay đổi không update workflow | Purpose misuse | Eligibility checks |
| Old backup không owner sau migration | Resurrection/retention gaps | DR handover |
| Test clone được gọi synthetic | Raw production copies | Provenance verification |
| Logs/APM không có data owner | Uncontrolled telemetry | Data-flow ownership |
| AI model owner phê duyệt raw training | Secondary use | Separate activity review |
| Vendor backup API trả 202 = erased | Unsupported claim | Scoped assurance |
| Scanner 403 nhưng dashboard 0 orphan | False green | Health and denominator |
| Production test chỉ check deny | Deny-all passes | Positive business tests |
| QA dùng raw customer data | New privacy incident risk | Synthetic-first |
| Owner signing không lưu versions | Không audit past decisions | Immutable-ish history |
| Exception expiry chỉ sửa DB row | IAM grant còn | Effective reconciliation |
| Decommission source xóa owner | Copies mồ côi | Lifecycle closure |
| Handover bằng email không authority | Untrusted acceptance | Verified approval workflow |
| KPI thưởng 100% gán owner | Gán bừa | Weighted verified coverage |
| Nhiều owner đều là A | Decision deadlock | One authority per decision scope |

## 50. Bài tập thực hành: tạo production ownership gate

**Bối cảnh:** Một hệ thống Spring Boot Commerce đa tenant có Orders, CRM SupportTickets, Kafka events, BI, SFTP delivery partner, model summarizer, APM logs, nightly database snapshots và staging copy từ production. Catalog hiện có ownerName ở database level nhưng chưa có accepted mandate.

### 50.1. Nhiệm vụ

1. Viết khác biệt giữa DataOwner, BusinessOwner, DataSteward, TechnicalOwner và PrivacyOfficer.
2. Tạo independent inventory từ CMDB/database/broker/buckets/vendor registry.
3. Xác định những assets/copies không thể catalog trực tiếp và evidence limits.
4. Chọn stable ownerPrincipalRef, mandateRef, acceptedAt/effectiveUntil.
5. Thiết kế owner group lead/delegate và liveness probe.
6. Tạo hai synthetic tenants và minimal classification matrix.
7. Mapping owners cho source Orders, support CRM, BI output và Kafka consumers.
8. Xây processing purpose/necessity matrix cho STATUS/DELIVERY/AI.
9. Xác định owner của logs, backups, staging và vendor exit.
10. Thiết kế RACI cho deletion/subject rights/retention/holds.
11. Viết SQL governed_data_asset, owner_authority, assignment và missing-owner query.
12. Viết YAML gate cho high-risk new external transfer.
13. Viết Java pseudocode verify owner before egress.
14. Test untrusted owner header bị bỏ qua.
15. Test owner DISABLED và owner acceptance V1 không áp schema V2.
16. Test one valid owner nhưng unapproved purpose vẫn bị deny.
17. Test legitimate approved order status endpoint remains functional.
18. Test cross-tenant resource authorization và sensitive field omission.
19. Test Kafka DLQ/raw event copy owner và retention.
20. Test AI training feature không kế thừa inference approval.
21. Thiết kế temporary orphan exception với authority/expiry.
22. Viết 3 Gherkin negative cases và 3 positive cases.
23. Lập dashboard metrics, including unreachable sources.
24. Lập incident runbook khi old SFTP job phát hiện owner inactive.
25. Viết go/no-go report có evidence levels và residual copy limitations.

### 50.2. Gợi ý đáp án

~~~text
Source ownership:
  verified accountable domain owner + accepted versioned scope
Processing:
  business owner decides purpose; legal review when required
Copy/operations:
  ETL/AI/SaaS/log/backup/test operators with explicit responsibility
Controls:
  source-side minimal fieldsets, tenant/resource authorization
Lifecycle:
  purpose/retention/hold/deletion ledger and restore reconciliation
Technical gate:
  owner verification AND purpose/recipient AND security tests
Unknown owner:
  defer new high-risk use; triage with interim restricted controls
Evidence:
  identity + authority + acceptance + versions + test scope
Testing:
  positive legitimate status and negative PII/tenant/vendor checks
Reporting:
  independent inventory denominator, scanner health, unknowns
~~~

### 50.3. Tiêu chí nghiệm thu

- No default fake owner or untrusted client owner approval.
- Acceptance from verified authority for exact asset/activity/version.
- Owner responsibility distinct from technical operator/legal decisions.
- Orphan or stale ownership triggers defined governance workflow.
- Source and downstream data copies mapped.
- Purpose, labels, retention and recipient decisions independently reviewed.
- No unauthorized raw external egress and no deny-all functional regression.
- Current owner, policy and deletion state considered at side effects/restore.
- Source and provider visibility limits reported honestly.
- No real personal data used in test fixtures.

## 51. Checklist production: Đã gán data owner

Checklist áp dụng theo **asset/processing/copy scope** của release; một kết quả PASS chỉ có nghĩa trong phạm vi và thời điểm đã chứng minh.

### 51.1. Discovery và phạm vi

- [ ] Business release/activity scope đã xác định.
- [ ] Có independent asset inventory, không chỉ catalog tự khai báo.
- [ ] Database, fields/nested paths và unstructured contents trong scope.
- [ ] Events/CDC/DLQ và consumer data flows được xét.
- [ ] BI/analytics/AI/RAG outputs có copy/lineage map.
- [ ] Logs/APM/support attachments và test artifacts được xét.
- [ ] Backups, DR, snapshots và restored copies được xét.
- [ ] External SaaS/vendor/SFTP recipients có owner contact.
- [ ] Source scan health và unreachable sources được báo.
- [ ] Asset/schema/policy versions recorded.

### 51.2. Identity và authority

- [ ] Mỗi material asset có owner principal/group reference.
- [ ] Directory identity đang active/được xác minh.
- [ ] Owner có organizational/domain mandate hiện hành.
- [ ] Scope ownership khớp asset, processing activity và decision type.
- [ ] Owner đã accept rõ ràng, không auto-assign rồi PASS.
- [ ] EffectiveFrom/Until và review due được ghi.
- [ ] Không dùng ownerName placeholder/default global.
- [ ] Group owner có named accountable authority/maintainer.
- [ ] Có escalation route/backup/deputy phù hợp criticality.
- [ ] Owner không có default READ_ALL chỉ vì chức danh.
- [ ] Không tự giả mạo owner approval qua client headers.
- [ ] Có conflict-of-interest review cho high-risk decisions.
- [ ] Có owner succession khi personnel/org changes.
- [ ] Có history để biết decision owner tại thời điểm trước.

### 51.3. Data governance decisions

- [ ] Field semantics và classification có owner review.
- [ ] UNKNOWN/UNLABELED không tự PUBLIC.
- [ ] Business purpose có BO và necessity matrix.
- [ ] Source data owner khác downstream processing owner khi cần.
- [ ] Approved fieldsets/recipients theo purpose and action.
- [ ] Legal/notice/consent/transfer assessment được thực hiện khi áp dụng.
- [ ] Data owner approval không tự được coi legal basis.
- [ ] Access per tenant/record/field/action/recipient.
- [ ] Masking/redaction phù hợp utility và sensitivity.
- [ ] Data collection tối thiểu, không copy full entity mặc định.
- [ ] New vendor/AI training purpose được review riêng.
- [ ] Data lineage và derived copies có accountability.
- [ ] Contract/subprocessor/region changes có review triggers.

### 51.4. Retention, deletion và recovery

- [ ] Có retention policy với anchor, purpose, data class và authority.
- [ ] Legal holds có scope, review và preservation handling.
- [ ] Deletion workflow có per-target owner và evidence.
- [ ] Cache/search/queue/log/warehouse copies trong lifecycle graph.
- [ ] Backup/DR operator và data owner trách nhiệm riêng được xác định.
- [ ] Restore áp current restrictions, IAM và deletion/consent status.
- [ ] Test/staging clone provenance, sanitization và cleanup được review.
- [ ] Vendor internal copies hạn chế visibility được ghi ATTESTED/UNKNOWN.
- [ ] Không claim physical erase chưa được verify.
- [ ] Decommission source không làm orphan retention backups.

### 51.5. Enforcement và production verification

- [ ] Release owner assignment/current scope gate đạt.
- [ ] Egress gateway/API/DB/broker áp policy thực tế.
- [ ] Synthetic negative tests không tiết lộ forbidden data.
- [ ] Synthetic positive tests vẫn có legit business output.
- [ ] Cross-tenant checks hoạt động.
- [ ] Test harness xác nhận actual source and sink activation.
- [ ] Error, retry, DLQ và log paths được kiểm.
- [ ] Owner/recipient/fieldset approval gắn version.
- [ ] Current IAM/export grants được đối chiếu approved policy.
- [ ] Async side effects xem xét revocation/ownership timing.
- [ ] Scanner health và independent coverage denominator rõ.
- [ ] Exceptions có scope/approver/expiry/cleanup verification.
- [ ] Incident on-call/owner escalation đã kiểm thông.
- [ ] Report tách DECLARED/ACCEPTED/OBSERVED/UNKNOWN.
- [ ] No unresolved material blocker/owner gap within approved scope.
- [ ] Go/no-go signoff bởi đúng release/risk authority.
- [ ] Học liệu này chưa được coi là chứng nhận production/legal QA.

## 52. Tổng kết

**“Đã gán data owner”** là một điều kiện **quản trị có thể chứng minh** trước khi đưa luồng dữ liệu vào production. Nó đòi hỏi nhiều hơn một tên người hoặc nhóm trong bảng metadata: phải có **inventory, identity, mandate, acceptance, scope, continuity, processing decisions và evidence thực tế**.

Mười nguyên tắc ghi nhớ:

1. **Tìm đủ tài sản trước khi đếm owners.** Independent inventory và source health quyết định coverage có đáng tin không.
2. **Chọn đúng trách nhiệm.** Data owner không đồng nghĩa DBA, technical operator, privacy officer, DPO hay legal controller.
3. **Xác minh authority và acceptance.** Email/group tag hoặc last commit chỉ là candidate, không tự là quyền phê duyệt.
4. **Gắn owner vào scope và thời gian.** Asset, fieldset, processing activity, recipient, copy, policy version và effective dates phải rõ.
5. **Đảm bảo downstream ownership.** Kafka, BI, SaaS, AI, logs, test clones và backups không tự được covered chỉ vì source DB có owner.
6. **Đặt purpose và data minimization riêng.** Có owner không tự cho phép collect/export/training/retention tùy ý.
7. **Kiểm control thực tế.** Owner approval không chứng minh source serializer, tenant auth, retention job hay vendor egress an toàn.
8. **Phòng owner stale/orphan.** Reorg, departure, new fields và decommission phải trigger reassignment/review.
9. **Giữ business continuity và security cùng lúc.** Block unapproved high-risk transfers nhưng test legitimate minimal flows, không dùng deny-all để tạo dashboard xanh.
10. **Báo đúng evidence.** Đã khai báo, đã chấp nhận, đã cấu hình, đã quan sát và chưa kiểm được là những mức khác nhau.

**Ghi nhớ:** Khi kiểm production và thấy cột owner đã có giá trị, chưa thể đánh dấu ngay **“Đã gán data owner: PASS”**. Hãy hỏi: **“Ai thực sự có trách nhiệm và thẩm quyền cho đúng asset/processing scope này, người đó đã chấp nhận và còn hiệu lực không, có ai chịu trách nhiệm các bản sao/recipients, những quyết định về purpose/classification/retention nào đã được review, tests nào chứng minh hệ thống đang làm đúng và ai sẽ xử lý khi điều kiện thay đổi?”**. Chỉ khi có câu trả lời với evidence và escalation phù hợp, ownership mới là **một production control sống**, không phải một ô đánh dấu trong bảng checklist.
