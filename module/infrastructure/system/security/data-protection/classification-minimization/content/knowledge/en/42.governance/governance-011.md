# Control mapping: Ánh xạ yêu cầu bảo vệ dữ liệu tới kiểm soát, thực thi và bằng chứng

> **Chương:** Governance  
> **Chủ đề:** Control mapping  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **control mapping** trong quản trị phân loại và tối thiểu hóa dữ liệu, phân biệt requirement, control objective, control design, implementation, test và evidence.
2. Xây dựng đường truy vết **nghĩa vụ/quy định/chính sách → mục đích xử lý → tài sản/field/bản sao → threat/risk → controls → enforcement points → test → evidence → owner**.
3. Tạo **control catalog và mapping matrix nhiều-nhiều**, thể hiện phạm vi, phiên bản, người chịu trách nhiệm, kỳ review, coverage và external dependencies.
4. Phân biệt **preventive, detective, corrective, recovery** controls; phân biệt việc tồn tại control với hoạt động thực sự, hiệu quả và mức bao phủ được chứng minh.
5. Ánh xạ controls cho **data inventory, sensitivity labels, field/row/precision/frequency minimization, IAM, masking, encryption, purpose-based sharing và retention**.
6. Bao phủ **API, Spring Boot, SQL, SDK, object storage, CDC, Kafka, logs/APM, DLP, SaaS, OCR, AI/RAG, non-production và backups**.
7. Lựa chọn **test oracle, synthetic fixtures, probes tại boundary và evidence metadata tối thiểu** phù hợp với từng loại control.
8. Phát hiện **unmapped requirement, orphan control, duplicate/conflicting mapping, hidden data path, stale evidence, policy drift, failed control và false assurance**.
9. Thiết kế **YAML policy-as-code, PostgreSQL control/evidence ledger, Java 17 policy evaluator và JUnit negative tests** ở mức minh họa.
10. Tổ chức lifecycle review, change-impact analysis, exception/risk acceptance, incident remediation và validation sau restore/replay.
11. Đo **coverage theo risk và actual effectiveness**, không dùng tỷ lệ “đã map” để tuyên bố tất cả dữ liệu đã an toàn.
12. Vận dụng một **case study logistics đa tenant** có ma trận kiểm thử end-to-end, bảng mapping, checklist nghiệm thu và trạng thái UNKNOWN/PARTIAL khi thiếu chứng cứ.

## 1. Control mapping là gì?

**Control mapping** là quá trình liên kết một yêu cầu quản trị/rủi ro/điều kiện xử lý với những **biện pháp kiểm soát được thiết kế và triển khai ở các hệ thống cụ thể**, rồi chỉ ra **phép kiểm thử và bằng chứng nào chứng minh** các biện pháp đó có tác dụng trong phạm vi xác định.

Không thể chỉ lập bảng như “PII → encryption” rồi coi đã hoàn tất. Nếu ứng dụng mã hóa database nhưng gửi toàn bộ recipientPhone tới analytics vendor, đường truyền đó vẫn có thể vượt mục đích. Mapping cần trả lời:

- **Tại sao phải có control?** Requirement, classification, purpose, threat hoặc risk nào?
- **Control bảo vệ cái gì?** Asset, field, record, process, data copy, recipient và khoảng thời gian nào?
- **Control thực thi ở đâu?** UI, SDK, API, Spring Boot service, database, broker, storage, SaaS hay recovery gate?
- **Ai chịu trách nhiệm?** Data owner ra quyết định, custodian triển khai, verifier kiểm tra, reviewer phê duyệt ngoại lệ?
- **Control được xác minh thế nào?** Unit/integration/end-to-end, effective IAM probe, object permissions, actual emitted bytes, restore test?
- **Bằng chứng có giới hạn gì?** Môi trường, phiên bản, coverage, thời điểm, sampling, dữ liệu không quan sát được?
- **Điều gì xảy ra khi không đạt?** Fail behavior, escalation, remediation, compensating control và re-test?

### 1.1. Một mapping chưa đủ nếu chỉ chứa tên sản phẩm

~~~text
Weak mapping:
  Requirement: "Protect personal data"
  Product: "Cloud DLP"
  Status: IMPLEMENTED

Useful mapping:
  Requirement: STATUS-PARTNER-MINIMUM-FIELDS
  Data asset: Shipment status event
  Purpose: shipment_status_sync
  Allowed fields: partnerShipmentRef, status, occurredAt
  Denied fields: recipientPhone, deliveryAddress, deliveryNote
  Enforcement: producer DTO + schema guard + egress policy
  Evidence: CI contract test + synthetic receiver payload inspection
  Owner: Logistics data owner
  Custodian: Order service team
  Result: VERIFIED for status webhook V2 only
~~~

Một cloud DLP product không chứng minh được những đường không đi qua product đó. Control mapping phải mô tả **scope thực**, không suy sản phẩm có khả năng bao phủ mọi nơi.

### 1.2. Control mapping là bản đồ, không phải chứng chỉ

Một mapping hoàn chỉnh là **thiết kế và kế hoạch assurance**; nó chưa phải bằng chứng rằng control chạy đúng. Cần đi tiếp đến **deployment/runtime/effective outcome**. Không dùng nhãn MAPPED như từ đồng nghĩa VERIFIED.

### 1.3. Vai trò trong module

Control mapping nối các nội dung **classification → minimization → masking → purpose/access/sharing → logging và bản sao → retention/deletion → testing/governance** thành một hệ có thể kiểm chứng. Nó giúp phát hiện “kiểm soát đúng về mặt tài liệu nhưng sai ở một replica hay recipient”.

## 2. Những khái niệm phải tách rời trong một bản mapping

| Khái niệm | Câu hỏi nó trả lời | Ví dụ hư cấu |
| --- | --- | --- |
| Requirement/obligation | Cần thỏa điều kiện gì? | Không gửi dữ liệu liên hệ vào status analytics |
| Control objective | Kết quả mong muốn nào? | Chỉ phát data fields cần cho trạng thái |
| Risk/threat | Nếu không làm sẽ sai ở đâu? | SDK/producer gửi raw contact cho vendor |
| Control design | Biện pháp nào được chọn? | Allowlist DTO + schema reject + vendor scope |
| Control implementation | Biện pháp đã cấu hình ở đâu? | Order service producer V2 |
| Enforcement point | Thời điểm dữ liệu bị chặn/hạn | Trước serializer/HTTP send |
| Test/assertion | Kiểm chứng bằng cách nào? | Unknown property FAIL, denied sink nhận 0 bytes |
| Evidence | Kết quả quan sát cùng scope/version | CI runRef, destination test receipt |
| Owner | Ai chịu trách nhiệm quyết định/rủi ro? | Logistics data owner |
| Custodian | Ai triển khai/vận hành? | API/platform team |
| Exception | Trường hợp nào được phép khác chuẩn? | Case-specific recipient grant có hạn |
| Gap | Phần yêu cầu chưa có control/evidence | Offline mobile queue chưa test |
| Residual risk | Nguy cơ còn lại sau kiểm soát | SaaS historical copy chưa xác minh |

### 2.1. Requirement khác risk

Một requirement có thể xuất phát từ **policy, contract, applicable law hoặc business rule**; một risk là tình huống gây hại có thể xảy ra. Chúng liên hệ nhiều-nhiều: một rule bảo vệ nhiều threats, một threat có thể cần nhiều controls. Không đặt tên control như thể đó là chính requirement.

### 2.2. Objective khác implementation

**Không để wrong tenant đọc dữ liệu** là objective. **Row-level security, authenticated tenant mapping và service authorization** là các implementation có thể góp phần. Một công cụ RLS không thay được API-level checks nếu connection/session tenant context sai.

### 2.3. Implementation khác effective enforcement

Một YAML rule đã merge nhưng không được áp ở runtime là **IMPLEMENTATION_CONFIGURED hoặc NOT_VERIFIED**, không phải PASSED. Cần test effective request/response, actual DB grants, network deliveries và exception paths.

### 2.4. Evidence phải có phạm vi

“DLP test PASS” không cho biết chạy trên email hay Kafka, file nào, engine version nào. Một evidence tốt có **controlRef, testCaseRef, targetRef, environment, version, observation window, result và method**.

## 3. Vì sao control mapping phải gắn với data lifecycle?

Nếu mapping chỉ ghi “database encrypted”, người học bỏ qua hành vi **thu thập quá mức** và **các bản sao sinh sau source**. Vòng đời cần thể hiện ít nhất:

| Giai đoạn | Risk phổ biến | Control objective |
| --- | --- | --- |
| Inventory | Không biết dữ liệu/copies tồn tại | Discover and assign owner |
| Classification | Dữ liệu Restricted gắn Public | Correct labels and conflict handling |
| Collection | Thu field/precision/frequency thừa | Collect minimum necessary |
| Ingest/API | Unknown nested PII đi qua | Reject/discard unapproved fields |
| Storage | Raw data quá rộng, lưu vô hạn | Limit, protect and lifecycle-control |
| Access | Cross-tenant/overprivileged reads | Enforce role/purpose/row limits |
| Transformation | Joins/derived data gây linkability | Evaluate classification and minimization |
| Sharing | Vendor nhận full entity | Recipient-specific field/row contracts |
| Monitoring | Logs/alerts chứa PII/tokens | Metadata-only safe telemetry |
| Nonprod | Production clone bị copy sang CI | Synthetic or approved transformed fixtures |
| Retention | Copy và hold không đúng | Per-target lifecycle controls |
| Deletion/rights | Source xóa nhưng index/vendor còn | Propagate/reconcile and verify |
| Backup/restore | Old data/permissions hồi sinh | Reapply current decisions before serving |
| Incident | Không rõ ai/target nào bị ảnh hưởng | Ownership, traceability and evidence |

### 3.1. Mapping theo data path chứ không chỉ application

Một API có thể tạo **request logs, events, DLQ, analytics và vendor payload**. Cùng source field đi qua nhiều path cần **mapping riêng hoặc một mapping có danh sách targets và evidence tương ứng**. Một PASS ở REST response không bao phủ Kafka key.

### 3.2. Chủ dữ liệu và bản sao dẫn xuất

Data owner của Shipment quyết định category/processing scope; BI/search/AI consumer owners chịu trách nhiệm paths phát sinh trong quyền của họ. Mapping gắn **source lineage, derived assetRef, target owner/custodian và deletion/retention obligations**, tránh “bản sao của team khác” không ai xử lý.

### 3.3. Kiểm soát không tự chuyển từ source sang copy

Source được masking trong UI không làm raw PDF/CSV hoặc LLM prompt tự masked. Source database được mã hóa không chứng minh browser cache không chứa contact. Mapping cần xác định **control propagation và independent destination verification**.

## 4. Kiến trúc truy vết: Requirement → Control → Evidence

~~~mermaid
flowchart TD
    A[Applicable rule / policy / contract] --> B[Control objective]
    C[Data asset, classification and purpose] --> B
    D[Threat and failure modes] --> B
    B --> E[Preventive / detective / corrective controls]
    E --> F[Technical implementation points]
    F --> G[Versioned deployment state]
    G --> H[Positive and negative test cases]
    H --> I[Effective observation and evidence]
    I --> J{Coverage and result}
    J -->|Verified for scope| K[Monitor and review trigger]
    J -->|Gap or failure| L[Owner, remediation and retest]
    J -->|Unknown| M[Coverage limitation and follow-up]
    L --> H
    M --> H
    K --> C
~~~

### 4.1. Relationship nhiều-nhiều

- Một requirement **data minimization** có thể map tới **producer DTO, schema validation, IAM, log redaction và DLP**.
- Một control **service authorization** có thể hỗ trợ **access limitation, data subject access, tenant isolation và secure exports**.
- Một kỹ thuật **encryption** có thể dùng ở primary DB, backup và transport, nhưng **key scopes, implementations, tests và evidence** khác nhau.
- Một proof **API returns no phone** không xác minh CDC, APM hoặc mobile offline queue.

Vì vậy catalog thường cần **nhiều bảng/edges** chứ không chỉ một cột controlId trên requirement.

### 4.2. Lớp mục tiêu và lớp kỹ thuật

**Control objective** nên đủ ổn định để không đổi mỗi khi dịch vụ nâng version. **Implementation mapping** mang deploymentRef, SDK/library/config version và supported environment. **Evidence record** mang timestamp và test method. Nếu gộp, mỗi deploy sẽ khiến governance policy bị sửa vô lý.

### 4.3. Tách design effectiveness và operating effectiveness

Một rule nhìn hợp lý trên giấy là **design candidate**. Nó có thể chưa chạy, hoặc chạy sai trên retry path. Bản mapping cần trường riêng cho **DESIGNED, IMPLEMENTED, EFFECTIVE_VERIFIED, PARTIAL, UNKNOWN** theo target.

## 5. Xác định scope: Data, hành động, actor và ranh giới

Một mapping có giá trị phải đủ cụ thể để tester quyết định PASS/FAIL. Scope chỉ ghi “PII” hoặc “Internal apps” thường không đủ.

### 5.1. Scope matrix

| Chiều | Các giá trị cần làm rõ |
| --- | --- |
| Subject/tenant | User/account/tenant/case được xác thực |
| Asset | DB table/view, object, event, document, derived index |
| Data category | Contact, location, identity, secret, document, analytics |
| Field | Exact/nested path, header/key, metadata, attachment |
| Purpose | Fulfillment, support, security, BI, marketing, AI |
| Action | Collect, read, export, transform, share, retain, delete |
| Actor | Role/workload/recipient identity và delegate |
| Destination | Internal service, vendor account/project, region |
| Precision | Exact address vs zone; exact timestamp vs bucket |
| Frequency | Per change, periodic, continuous sampling |
| Record count/time | Assigned records, bounded history, bulk |
| Lifecycle | Source, cache, outbox, logs, backup, restore |
| Version | Schema/policy/SDK/connector/model/runtime version |
| Exceptional context | Hold, emergency, scoped grant, system unavailable |

### 5.2. Hai ví dụ scope không tương đương

- **Approved:** Courier được phân công đọc contact của các đơn đang giao trong giới hạn phiên làm việc.
- **Không suy ra:** Mọi mobile SDK, bất kỳ courier, BI dashboard hoặc partner status webhook được lấy toàn bộ contact lịch sử.

Cùng một field, quyết định có thể khác nhau theo **purpose, actor, recipient, time, precision và row scope**.

### 5.3. Client-supplied scope không phải authority

Nếu API nhận tenantRef hoặc purposeRef trong JSON, đó chỉ là **claim**. Kiểm soát phải xác minh **authenticated principal, authoritative assignments, current data owner decisions và effective grants**. Test với hai tenants có cùng local orderRef để tìm lỗi thiếu tenant predicate.

### 5.4. Scope chưa biết là một trạng thái

Unknown processor, unknown source field hoặc unscannable document không nên mặc định Public/ALLOW. Mapping cần **UNMAPPED/UNKNOWN_WITH_OWNER**, safe fallback theo risk policy và review.

## 6. Từ yêu cầu pháp lý/chính sách tới kiểm soát có thể test

Yêu cầu xuất phát từ **regulation, contract, nội quy, chính sách bảo mật hoặc data-use agreement**. Bài không tự khẳng định một điều khoản cụ thể có hiệu lực cho mọi tổ chức hay một thời hạn xử lý pháp lý chung.

### 6.1. Chuẩn hóa requirement

| Metadata | Tác dụng |
| --- | --- |
| requirementRef | Stable ID, không chứa dữ liệu cá nhân |
| requirementSourceRef | Policy/contract/regulation/version đã được thẩm định |
| applicabilityScope | Vai trò xử lý, khu vực, data category, purpose |
| obligationText/summary | Điều phải đạt, không tự diễn giải vượt thẩm quyền |
| responsibleAuthorityRef | Legal/privacy/owner có thẩm quyền xác nhận |
| effectiveTime/reviewTrigger | Khi nào có hiệu lực/cần cập nhật |
| evidenceExpectation | Loại bằng chứng mong muốn |
| linkedControlObjectiveRefs | Các mục tiêu kiểm soát đáp ứng yêu cầu |
| exceptionRules | Có cho phép ngoại lệ? Ai quyết định? |
| testingFrequencyPolicyRef | Khi nào phải kiểm tra lại |

### 6.2. Chuyển câu mơ hồ thành assertion

“Chỉ giữ dữ liệu cần thiết” quá rộng để test trực tiếp. Tách thành:

1. **Status partner only gets status fields**, không có recipientPhone và deliveryAddress.
2. **Analytics event** chỉ thu event type/screenRef/latencyBand theo approved purpose.
3. **Support agent** chỉ truy vấn case được phân công, không bulk tenant export.
4. **Log collector** không nhận raw Authorization token hoặc request body.
5. **Retention job** xử lý đúng data targets và chỉ giữ exception có scope.
6. **Restore gate** reapply current deletion/consent decisions trước serving.

Mỗi assertion có **expected input/output, negative test và evidence point**.

### 6.3. Không thay văn bản nguồn bằng thuật ngữ rút gọn tùy ý

Một requirement về subject rights có thể có điều kiện/exemption khác rule nội bộ cho delete. Mapping nên chứa **sourceRef và documented interpretation/approval**, không ngầm biến “erase upon request” thành “always hard delete all backups immediately”.

### 6.4. Một requirement có thể cần multi-layer controls

Để “không chia sẻ contact cho analytics vendor”, producer DTO, network egress policy, SDK config và vendor contract đóng các vai trò khác nhau. Chỉ một control **DLP alert** có thể là detective chứ không ngăn data đã phát; design phải xác định **điểm prevention trước egress**.

## 7. Từ threat model tới control objective

Control mapping có giá trị khi bao phủ những failure modes thực tế, không chỉ đối chiếu tên control với tên policy.

| Threat/failure mode | Data path | Control objective | Test ý nghĩa |
| --- | --- | --- | --- |
| Missing tenant predicate | API/SQL | Không cross-tenant read | Same local ID A/B, B denied |
| SDK autocapture | Mobile/web analytics | Không thu raw form state | Inspect actual network bytes |
| DTO serializes full entity | Partner webhook | Allowed fields only | Unknown/nested keys rejected |
| CSV SELECT * | BI export | Row/field subset theo purpose | Actual file/hidden sheet inspection |
| Raw Kafka key/header | Event pipeline | Minimal event payload | Inspect topic key/header/body |
| APM records auth header | Logs | No credentials in telemetry | Synthetic fake token absent in sink |
| OCR carries hidden PII | Document/search | Derived labels and ACLs | Text-layer/OCR extraction checks |
| AI tool retrieves all tenants | RAG | Minimal authorized context | Cross-tenant tool negative test |
| Vendor auto-sync all contacts | SaaS | Recipient-specific sharing | Field mapping plus vendor sink |
| Search copy survives delete | Index/derived | Correct lifecycle propagation | Effective query after deletion |
| Restore old contact | Backup/DR | No resurrection | Restore plus decision replay |
| Scanner unavailable | DLP/file path | Defined safe failure | Explicit UNKNOWN not CLEAN |
| Stale owner approval | Governance | Valid scoped authority | Expired assignment denied |
| Missing processor inventory | Vendor | Complete recipient accountability | Unknown state/escalation |

### 7.1. Nguồn threat không chỉ là tấn công

Nhiều lỗi là **configuration drift, human error, default SDK behavior, retries, bulk exports và thiếu ownership**, không phải người tấn công có chủ đích. Vì thế cần controls phòng ngừa, phát hiện và khắc phục thay vì chỉ kiểm thử security penetration.

### 7.2. Threat mapping phải có coverage thật

Một threat “PII leaked via logs” có thể cần controls tại **app logging, gateway, APM agent, log pipeline, SIEM alerts, external processors**, không gộp là “log masking enabled” khi chỉ code path chính được test.

### 7.3. Residual risk được ghi riêng

Nếu encryption bảo vệ dữ liệu at rest nhưng user có quyền excessive bulk export, đó là **residual access/exfiltration risk** khác. Đừng đánh dấu risk CLOSED chỉ vì một control liên quan có PASS.

## 8. Data inventory và lineage là cơ sở của control mapping

Không có inventory thì khó biết phải map control tới những đâu. Data catalog nên ghi **asset, category, subject linkage, purpose, source, downstream copies, owner, processor, classification, retention**, nhưng không cần lưu raw contents để lập mapping.

### 8.1. Graph lineage minh họa

~~~mermaid
flowchart LR
    A[Customer/Shipment source DB] --> B[Status API]
    A --> C[Kafka events / CDC]
    A --> D[Proof PDF and OCR]
    A --> E[Support SaaS]
    B --> F[Partner webhook]
    C --> G[BI warehouse]
    D --> H[Search / AI vector store]
    A --> I[App logs and APM]
    A --> J[Backup / DR]
    K[Data inventory + owners] --> A
    L[Policy and control catalog] --> B
    L --> C
    L --> D
    L --> E
    L --> I
    L --> J
~~~

### 8.2. Mapping mỗi edge quan trọng

Một edge **source DB → Kafka** có schema, key/header, ACL, retention và subscriber rules riêng. Edge **Kafka → BI** có aggregation, access và join risk. Edge **source → backup** cần retention/restore reconciliation. Mapping một control at source không tự phủ toàn graph.

### 8.3. Phát hiện shadow copies

Những nơi dễ bỏ sót gồm **exception traces, DLQ/retry tables, SQL query logs, object versions, file temp, CI artifacts, browser SDK, email attachments, model evaluation corpora và vendor subprocessor caches**. Monitoring và inventory reconciliation cần đưa copy mới vào mapping.

### 8.4. Khi data graph thay đổi

Một new consumer/topic/region phải trigger **mapping review, owner assignment, recipient/field contract update, effective tests và evidence refresh**. Nếu graph mở rộng nhưng coverage report vẫn 100%, denominator đã stale.

## 9. Thiết kế control catalog và mapping record có phiên bản

Một control catalog nên đủ thống nhất để các team **dùng chung khái niệm**, nhưng implementation phải gắn từng hệ thống, không chỉ một dòng “encryption = yes”. Phân biệt **control definition, objective-to-control mapping, implementation binding và evidence**.

### 9.1. Các thực thể cốt lõi

| Entity | Trường quan trọng | Ghi chú |
| --- | --- | --- |
| Requirement | requirementRef, sourceRef, applicability, version | Đã được thẩm định theo policy/luật/hợp đồng |
| ControlObjective | objectiveRef, desiredOutcome, successCriteria | Không lệ thuộc một vendor |
| Control | controlRef, type, design, failureBehavior | Định nghĩa biện pháp |
| Asset | assetRef, owner, classification, purpose, lineage | Sources và copies |
| ControlMapping | mappingRef, requirementRef, assetRef, objectiveRef, controlRef | Many-to-many có scope |
| Implementation | implementationRef, system/boundary, configVersion, custodian | Deployment cụ thể |
| TestCase | testCaseRef, fixtureRef, expectedResult, testType | Oracle độc lập |
| Evidence | evidenceRef, method, observedAt, scope, result | Không lưu raw PII |
| Exception | exceptionRef, scope, reason, authority, expiry | Không mở rộng vô hạn |
| Review | reviewRef, trigger, owner, decisionVersion | Governance lifecycle |
| Finding | findingRef, risk, gap, remediationOwner, state | Liên kết test/retest |

### 9.2. One mapping = một ý nghĩa đủ kiểm tra

Mapping cho **STATUS-API-V2** cần exact field set, tenant boundaries, source service và test sink. Nếu dùng một mappingRef cho cả status API, email support và AI vendor, trạng thái PASS khó diễn giải vì ba paths có requirements khác nhau.

### 9.3. Stable ID không chứa raw identity

Dùng control IDs như **CTRL-MIN-API-001, CTRL-AUTH-TENANT-002, CTRL-LOG-003**; không tạo ID từ email, phone, customer name hoặc raw orderRef. IDs có thể vẫn tiết lộ cấu trúc data flow, nên catalog cần ACL, retention và change history.

### 9.4. Minimum viable mapping record

~~~yaml
mappingRef: MAP-STATUS-PARTNER-V2
requirementRef: REQ-SHARE-MINIMUM-V3
objectiveRef: OBJ-NO-CONTACT-TO-STATUS-PARTNER
assetRef: SHIPMENT-STATUS-EVENT
sourceClassificationRef: SHIPMENT-LABELS-V4
purposeRef: shipment_status_sync
recipientRef: SYN-STATUS-PARTNER
fieldContractRef: PARTNER-STATUS-V2
rowScopeRef: ASSIGNED_SHIPMENTS
controlRefs:
  - CTRL-PRODUCER-FIELD-ALLOWLIST
  - CTRL-RECIPIENT-SCOPED-AUTHORIZATION
  - CTRL-EGRESS-SCHEMA-CHECK
implementationRefs:
  - ORDER-SERVICE-PRODUCER-V2
  - STATUS-PARTNER-GATEWAY-V2
testCaseRefs:
  - TEST-UNKNOWN-CONTACT-FIELD
  - TEST-WRONG-TENANT-ORDER
  - TEST-EXTERNAL-SINK-PAYLOAD
evidenceState: PENDING_VERIFICATION
dataOwnerRef: LOGISTICS-DATA-OWNER
technicalCustodianRef: ORDER-PLATFORM
reviewTriggers:
  - SCHEMA_CHANGE
  - NEW_RECIPIENT
  - PURPOSE_CHANGE
~~~

Đây là **hồ sơ minh họa**, không phải cấu hình của phần mềm có thật. Liệt kê implementationRefs không chứng minh deployments tồn tại hoặc các tests đã chạy.

## 10. Ma trận mẫu: Requirement ↔ Control ↔ Implementation ↔ Evidence

Bảng sau cho thấy một requirement có thể cần **nhiều controls**, mỗi control có evidence scope khác nhau.

| Requirement/objective | Control design | Enforcement boundary | Test/evidence kỳ vọng |
| --- | --- | --- | --- |
| Không thu contact ngoài purpose | Form/SDK field allowlist | Trước client event send | Synthetic UI + network payload |
| Không serialize extra fields | Strict DTO and schema | API producer/gateway | Unknown/nested JSON rejected |
| Tenant isolation | Trusted tenant auth + row predicate | App/DB | A/B same localRef negative test |
| Giới hạn quyền support | Case assignment ABAC | Service query/export | Unassigned case denied |
| Restricted label propagated | Metadata/tag/derived-review policy | Files/events/index | Tag/content conflict tests |
| Sensitive display reduced | Role-bound masking/view | API/UI/SQL projection | Actual output and permission probe |
| Storage confidentiality | Encryption+key isolation | DB/object/backup | Key policy and decrypt-denial test |
| Partner only gets necessary fields | Recipient-specific contract | Webhook and broker | Test sink bytes/key/header |
| Raw tokens absent from telemetry | Log middleware/redaction | App/agent/APM | Synthetic fake token absent |
| No overbroad AI context | Retrieval filtering/tool IAM | Tool→prompt boundary | Wrong-tenant and field tests |
| Retention/hold respected | Per-target lifecycle policy | DB/object/vendor/backup | Expiry/hold/disposition evidence |
| Deletion does not resurrect | Current-decision restore/replay gate | Rebuild/consumer/DR | Restore/replay regression |
| Nonprod not fed raw production | Synthetic fixture gates | CI/test imports | Provenance and artifact scans |
| Data subject export secure | Verified identity and field subset | Export generator/delivery | Actual file bytes + recipient denial |
| Unknown vendor copy tracked | Recipient inventory/evidence | Contract and processing workflow | Processor status and limitations |

### 10.1. Không đánh dấu một control thay toàn bộ yêu cầu

Một yêu cầu “protect customer contact” có thể được encryption at rest, nhưng vẫn thiếu minimization/outbound restriction. Nếu mapping ghi **REQ-PROTECT-CONTACT = SATISFIED** chỉ vì CTRL-ENCRYPT-DB PASS, đó là **false completeness**.

### 10.2. Nhiều controls cùng objective không tự là defense-in-depth

Ba tools đều dùng cùng unsafe serializer có thể cùng fail trước nested JSON; diversity bề ngoài không bảo đảm độc lập. Đánh giá **common-mode failure, placement và bypass paths**.

### 10.3. Risk priority ảnh hưởng assurance depth

Một token/credential hoặc bulk export nhạy cảm thường cần **negative E2E tests/independent verification** mạnh hơn public catalog. Nhưng không tự đặt thang điểm phổ quát: dùng **risk assessment policyRef và owner approval**.

## 11. Classification và control selection

Classification giúp lựa chọn baseline **encryption, logging, sharing, masking, retention review**, nhưng purpose/actor/recipient/record scope quyết định quyền cụ thể.

### 11.1. Matrix minh họa, không phải chuẩn chung

| Category/label | Controls cần xét | Không được suy |
| --- | --- | --- |
| Public | Integrity/change controls, authorized publication | Không cần retention/ownership |
| Internal | Role access, audit, safe sharing | Mọi employee đều cần đọc |
| Confidential | Least privilege, masking, scoped export, egress review | Encryption alone đủ |
| Restricted | Stronger authorization, explicit recipients, review and evidence | Không thể có legitimate access |
| Unknown/Unclassified | Default review/restrict theo policy | No match = Public |

Nhãn phải khớp **classification taxonomy của tổ chức**, không mặc định tất cả dùng bốn levels.

### 11.2. Label propagation và inference

Copy PDF sang OCR text, CSV, vector chunk hoặc Kafka event có thể **mất tag và tạo data mới**. Mapping cần **source inheritance, transformed-data review, metadata integrity và effective access**, không hạ classification chỉ vì pseudonymized.

### 11.3. Label conflicts

Metadata Public nhưng secret detector hoặc field catalog báo Restricted tạo **CONFLICT_REVIEW**, áp safe handling trong khi đánh giá. Test các nhánh conflict, stale tags, invalid label và changed taxonomy.

### 11.4. Label không tự quyết định retention

Classification mô tả sensitivity, không tự định **lawful hold, retention period hay right to erase**. Mapping nối tới **purpose/lifecycle policyRef** và chỉ thực thi khi điều kiện được xác nhận.

## 12. Collection và frontend SDK control mapping

Thu thập thừa có thể xảy ra **trước backend**: autocapture, session replay, crash reporting, browser tags, GPS, pre-filled forms và offline mobile queues.

| Requirement | Điểm kiểm soát | Test khả thi |
| --- | --- | --- |
| Đo latency màn status | SDK fixed event allowlist | Inspect emitted body/header/query |
| Không thu raw form state | Disable autocapture/session replay input | Synthetic marker absent at sink |
| Chỉ cần coarse zone | Transform before egress | Exact GPS không rời client |
| Không gửi token trong analytics | URL/header sanitization | Fake token absent in APM/network |
| Không flush event hết purpose | Current purpose/consent guard | Offline V1 replay |
| SDK upgrade không tự mở full capture | Config pinning and review | Versioned integration tests |
| Không gửi domain chưa approved | Destination egress policy | Denied sink gets zero bytes |

### 12.1. Field allowlist và content scanning khác nhau

Schema có thể từ chối field recipientPhone nhưng free text chứa phone vẫn lọt nếu field được allow. Ưu tiên **loại free text khi không cần**, DLP kiểm tra các đường không thể loại bỏ hoàn toàn.

### 12.2. Test actual emitted bytes

UI unit test chỉ biết event object ở code; SDK có thể thêm device IDs sau đó. E2E quan sát **network bytes/destination**, kể cả batch flush, retry, offline queue. Không dùng production PII làm marker.

### 12.3. Scope phiên bản và môi trường

Sandbox PASS không tự chứng minh remote config production giống. Evidence cần **SDK version, environment, feature flags, supported OS/channels, destination và observation window**. Unknown channels ghi rõ coverage.

### 12.4. Data owner chịu trách nhiệm cho quyết định nào?

Business owner xác nhận field/precision/purpose, mobile team triển khai cấu hình, security/privacy đánh giá risk theo policy, verifier xem actual network. Không bắt một owner biết mọi SDK internals nhưng cũng không cho phép approval chỉ dựa mô tả tính năng.

## 13. API, Spring Boot và schema validation control mapping

Một API/worker có thể đưa dữ liệu thừa vào **request, persistence, response, outbound webhook và error logs**. “OpenAPI schema valid” chỉ là một phần.

~~~mermaid
flowchart LR
    A[Authenticated caller] --> B[Purpose/resource authorization]
    B --> C[Typed DTO and field contract]
    C --> D[Minimal domain query]
    D --> E[Outbound serializer guard]
    E --> F[Scoped recipient and test sink]
    C --> G[Safe telemetry metadata]
    H[Owner policy/classification] --> B
    H --> C
    H --> E
~~~

### 13.1. Mapping từng control

- **Unknown fields:** reject hoặc controlled omission; không cho Map raw tuỳ ý.
- **Nested extras:** detect debug.customFields.phone ngoài contract.
- **Missing purpose:** authenticated user không tự bypass.
- **Tenant spoof:** client tenantRef không là authority.
- **Overfetch:** ORM eager join/select-all cần review.
- **Response leakage:** không serialize CustomerEntity đầy đủ.
- **Outbound egress:** event/webhook theo recipient allowlist.
- **Error path:** exception/SQL bind/request body không chứa PII.
- **Streaming/multipart:** kiểm tra parser capabilities, body/headers.
- **Retry:** old payload/decision version không được phát lại ngoài scope.

### 13.2. Schema đúng không chứng minh authorization

JSON Schema enforce shape nhưng không biết A có quyền order B hay không. Mapping cần **ABAC/tenant control và field contract**, mỗi cái có evidence riêng.

### 13.3. Kiểm soát đặt sai thời điểm

Nếu unknown property bị reject **sau khi gateway log raw body**, API chưa chấp nhận nhưng log vẫn thu. Test **pre-validation intermediaries và copies**, không chỉ HTTP 4xx.

### 13.4. Không map toàn bộ bằng một interceptor

Spring Web filter có thể sanitize một số requests nhưng background Kafka consumer, batch worker hoặc direct SQL job không đi qua filter. Asset-flow inventory phải xác định **mọi entry/egress boundary**.

## 14. Database, warehouse và row/column controls

Data minimization tại DB gồm **projection, trusted tenant filters, column/row access, role grants, bulk limits và retention**; encryption không tự thay business-purpose restrictions.

| Objective | Control | Effective test |
| --- | --- | --- |
| Support chỉ thấy assigned case | ABAC query mapping | Unassigned case denied |
| Tenant A không đọc B | RLS/trusted tenant predicate | A/B same localRef negative |
| Analytics không đọc phone | Aggregation view/column grants | Reporting role SELECT base phone denied |
| Schema thêm field không tự export | Explicit projection | Schema change regression |
| Không bulk export ngoài scope | Bounded query/export grants | Over-limit deny and audit |
| SQL logs không ghi contacts | Param logging sanitation | Fake marker absent |
| Historical retention đúng | Lifecycle jobs and holds | Per-target evidence |
| Replica giữ cùng permission | Replica IAM/classification review | Effective replica role probe |
| Backup restore không mở data cũ | Current-decision restore gate | Restore drill |

### 14.1. RLS và pooled context

Connection pool giữ tenant context cũ có thể làm RLS sai. Test **transaction/session reset, authenticated principal binding, concurrent tenant access và async worker context**.

### 14.2. View không xóa dữ liệu gốc

View trả zone giảm dữ liệu với consumer, nhưng base table vẫn lưu exact address. Mapping tách **consumer minimization** khỏi **source retention/storage minimization**.

### 14.3. Test bằng actual role

DBA có quyền đọc tất cả không phản ánh quyền service/reporting role. Test với **actual workload identity**, và đánh giá control scan dùng superuser có tạo exposure mới không.

### 14.4. Tính đúng của SQL và dữ liệu trả về

Một WHERE tenant_id = :tenant_id không an toàn nếu :tenant_id lấy từ client. Test **trusted context, resource ownership và actual result rows**, không chỉ kiểm tra string SQL chứa tenant predicate.

## 15. IAM, ABAC, purpose và tenant isolation

IAM/ABAC quyết định ai làm gì trên asset nào. Governance purpose cần **resource/operation/recipient granularity**, không chỉ gán role “trusted employee”.

### 15.1. Attribute fixture

~~~yaml
authorizationContext:
  actorRef: SYN-SUPPORT-A
  authenticatedTenantRef: SYN-TENANT-A
  roleRef: SUPPORT_CASE_AGENT
  operation: READ_CONTACT
  resourceRef: SYN-ORDER-041
  verifiedResourceTenantRef: SYN-TENANT-A
  assignedCaseRef: SYN-CASE-A-041
  purposeRef: active_support_case
  policyVersion: AUTH-DATA-V5
  expectedDecision: ALLOW
~~~

Đây là fixture giả. **verifiedResourceTenantRef và assignedCaseRef phải đến từ trusted source**, không client-supplied JSON.

### 15.2. Negative controls

- A yêu cầu resource localRef trùng với B: DENY.
- Case assignment hết hạn: DENY.
- Role Support nhưng purpose analytics không hợp lệ: DENY.
- Service account status không được đọc full contact.
- Export lớn hơn approved row scope: BLOCK/REVIEW theo policy.
- Download link bị chia sẻ cho actor khác: effective deny.
- Client tự gửi purpose/tenant flags không được làm authority.
- Break-glass có actor/scope/expiry/audit và post-review.

### 15.3. Mapping theo operation

READ masked khác **BULK_EXPORT, DELETE, SHARE_EXTERNAL, TRAIN_AI**. Một permission “access database” quá rộng để chứng minh mỗi operation hợp lệ.

### 15.4. Revocation phải kiểm tra hiệu lực

Role revoke nhưng token/Redis cache còn dùng được là failure. Evidence là **effective denied access after revocation**, không chỉ admin API trả success.

## 16. Masking, redaction, tokenization và giảm độ chi tiết

Masking giảm phơi lộ UI/report nhưng không tự thay **thu thập tối thiểu, authorization và deletion**.

| Control | Objective | Rủi ro/caveat |
| --- | --- | --- |
| UI masking | Ẩn một phần giá trị | Network/DOM/API có raw không? |
| SQL masked view | Role-bound projection | Privileged query bypass? |
| Redaction | Loại nội dung khỏi output | Hidden PDF/CSV metadata còn? |
| Tokenization | Thay identifier bằng token | Mapping vault và linkage |
| Pseudonymization | Giảm direct identification | Có thể reidentify |
| Aggregation | Report nhóm | Small-cell/differencing |
| Coarse location/time | Giảm precision | Raw exact vẫn được thu? |
| Encryption | Confidentiality under key | Recipient decrypt sai purpose? |
| Data omission | Không thu/serialize field | Downstream collector khác còn thu? |

### 16.1. Chọn control đúng objective

Nếu mục tiêu là status analytics không nhận phone, **omit phone tại producer** mạnh hơn encrypt phone rồi gửi analytics. Encryption chỉ bảo vệ dữ liệu trong các ranh giới được thiết kế, không xác định business necessity.

### 16.2. Test output và derivatives

- UI masked nhưng API raw: FAIL API boundary.
- PDF bị che nhưng text layer còn marker: FAIL redaction.
- XLSX hidden sheet chứa phone: FAIL export.
- Event token link được qua mapping vault vendor: đánh giá linkability.
- Aggregate nhóm quá nhỏ: inference review.
- Log middleware redacts sau khi APM capture: FAIL telemetry.
- HTTP response omit contact nhưng Kafka vẫn gửi raw: mapping cho Kafka chưa pass.

### 16.3. Audience khác, controls khác

Courier được phân công có thể cần phone, support tier 1 thấy masked và analytics chỉ nhận status aggregates. Không dùng **global display mask** thay access/purpose-specific projection.

### 16.4. Evidence phải thể hiện không sinh thêm copies

Một redaction engine có thể tạo temporary raw files; audit/log có thể lưu raw match. Test **scanner temp, ACL, TTL và downstream recipients**, không chỉ output final.

## 17. Mapping encryption, key management và confidentiality boundaries

Encryption bảo vệ tính bí mật **trong phạm vi khóa, người có quyền giải mã, transport và storage**. Nó không xác định data có cần được thu, được giữ bao lâu hoặc recipient có được quyền biết nội dung hay không.

### 17.1. Tách encryption use cases

| Boundary | Objective | Control và test |
| --- | --- | --- |
| App→DB | Không lộ dữ liệu trên đường truyền | TLS config, certificate/endpoint validation trong lab |
| DB storage | Bảo vệ media/snapshot at rest | Storage encryption state, key policy |
| Object store | File/attachments hạn quyền | Object KMS, ACL, access probe |
| Backup/DR | Backup và replica theo security baseline | Cross-region key grants/recovery drill |
| Application-level fields | Bảo vệ selected fields trước persistence | Trusted decrypt path, role separation |
| App→partner | Authenticated encrypted channel | mTLS/signing/recipient authorization khi áp dụng |
| Key management | Giới hạn decrypt và rotation | Key grants, rotation/revoke behavior |
| Crypto-erasure | Ngăn decrypt theo phạm vi key | Key/backup/plaintext-copy inventory |

### 17.2. Đừng coi encrypted là minimized

Dữ liệu Restricted được encrypt rồi gửi tới analytics vendor vẫn có thể **vượt purpose** nếu vendor có decrypt access. Mapping phải có **field necessity + recipient policy + encryption controls**, không gộp vào một trạng thái PROTECTED.

### 17.3. Key scope và data scope

Một KMS key dùng chung cho nhiều tenants có thể làm **crypto-erasure per subject** không khả thi. Không kết luận xóa đã hoàn tất nếu có **plaintext exports, cache, vendor copies hoặc backup encryption layers** khác. Review key hierarchy và effective permissions.

### 17.4. Test encryption đúng tầng

Một config ghi encryption enabled không chứng minh **actual backup key permissions, test role decrypt denial hoặc expired token cannot access object**. Evidence gắn deployment/keyRef, data category, environment và role; tránh chụp raw secrets/key material vào report.

## 18. Mapping third-party sharing và recipient controls

Một vendor đã ký hợp đồng không tự có quyền nhận mọi field. Mapping cần **recipient-scoped data contract, identity/project/region, purpose, retention, onward processors, security baseline và offboarding**.

### 18.1. Các control objectives

| Objective | Control implementation | Test/evidence |
| --- | --- | --- |
| Gửi đúng recipient account | Authenticated egress route/destination allowlist | Denied destination blocked |
| Chỉ gửi fields cần cho purpose | Strict projection/event schema | Sink payload/headers/keys inspect |
| Chỉ gửi records được phép | Tenant/assignment authorization | A/B negative cross-tenant |
| Dữ liệu không dùng cho purpose khác | Contract/data-use governance + technical scope khi có | Processor scope review |
| New vendor/subprocessor phải được duyệt | Vendor inventory/change gate | New recipient triggers REVIEW |
| Links/files không public ngoài ý định | Object/URL permissions and expiry | Anonymous access denied |
| Không giữ quá lifecycle | Retention/cleanup decision per processor | Evidence of disposition and exceptions |
| Termination không còn access | Credential/share revocation | Effective download/API deny |
| Historical copies có trạng thái rõ | Processor evidence/attestation ledger | ACK vs APPLIED vs VERIFIED |

### 18.2. Contract là một thành phần, không phải enforcement

Hợp đồng có thể hạn dùng dữ liệu, nhưng payload đã gửi raw phone sang sai project vẫn là exposure cần xử lý. Test **actual test sink behavior**, not only vendor API 200 hoặc contract signed.

### 18.3. Onward transfer và hidden recipients

SDK có thể gửi **device analytics, crash logs, session replay** tới subprocessors ngoài connector chính. Mapping phải liệt kê **direct/indirect recipients và data categories**, còn gaps ghi UNKNOWN chứ không suy “không thấy thì không có”.

### 18.4. Không dùng dữ liệu thật để kiểm tra DLP

Thử nhãn Restricted/phone patterns bằng **synthetic fixtures hoặc vendor-approved test samples**, no-live contacts, isolated accounts và egress restrictions. Production data cần approval riêng và không thuộc routine tests.

## 19. Mapping events, Kafka-like brokers, CDC và asynchronous flows

Event brokers nhân bản data nhanh qua **key, headers, payload, retries, DLQ, compacted topics, mirrors, consumers và warehouse sinks**. Mapping phải biết data được tiếp nhận và lưu ở đâu, không chỉ schema của producer chính.

### 19.1. Control map cho status event

~~~mermaid
flowchart TD
    A[Order service] --> B[Minimal event mapper]
    B --> C[Schema and classification guard]
    C --> D[Authorized producer identity]
    D --> E[Status topic]
    E --> F[Approved partner consumer]
    E --> G[BI aggregate consumer]
    E --> H[Retry / DLQ / archive]
    I[Event field contract and owner policy] --> B
    I --> C
    I --> F
    I --> G
    J[Deletion/restriction decisions] --> H
~~~

### 19.2. Target-specific rules

| Target | Control | Test |
| --- | --- | --- |
| Producer DTO | Explicit allowed field set | Extra recipientPhone causes FAIL |
| Kafka key/header | Minimal non-PII routing refs | Fake token/phone marker absent |
| Topic ACL | Producer/consumer role grants | Unauthorized subscriber DENY |
| Schema registry | Version compatibility + privacy review | New optional PII triggers gate |
| CDC raw lane | Restricted access/field projection | Status consumer cannot read raw lane |
| Retry/DLQ | Limited payload, retention, ACL | Error does not dump raw event |
| Replay | Current policy/consent/deletion lookup | Old V1 cannot resurrect banned field |
| Mirror/cross-region | Classification/encryption/recipient mapping | Permissions and lifecycle parity |
| BI consumer | Aggregated projection and no bulk raw | Query/warehouse role tests |

### 19.3. Backward-compatible không đồng nghĩa privacy-compatible

Một optional contact field có thể không phá parser cũ nhưng lại mở rộng **what recipients can learn**. Control mapping phải liên kết schema diffs với **purpose/field/recipient approval**, không chỉ semver.

### 19.4. ACK và retry

Một broker ACK nghĩa producer đã giao theo protocol, không chứng minh recipient/consumer sử dụng đúng. Worker có thể retry old payload sau policy update; cần **re-project/recheck current decision** và idempotency. Không cho kết quả QUEUED thay VERIFIED.

### 19.5. DLQ là data target

Khi exception text và original event bị đưa vào DLQ, chúng trở thành bản sao có **owner, sensitivity, access, retention và disposal**. Test dead-letter không ghi raw PII vào log hoặc dashboard.

## 20. Mapping logs, telemetry, monitoring và DLP

Một security/compliance platform có thể thu thập dữ liệu nhạy cảm khi quét dữ liệu nhạy cảm. Control mapping cần **giảm thông tin lưu ở quan sát**, không tạo kho PII mới.

### 20.1. Log control matrix

| Điều cần tránh | Control | Cách kiểm chứng |
| --- | --- | --- |
| Raw request/response body | Safe event logging and boundary redaction | Synthetic marker absent in logs |
| Authorization/JWT/cookie | Header allowlist and secret scrub | Fake secret absent in APM |
| Phone/email/orderRef ở metrics labels | Low-cardinality categorization | Metrics schema/config inspect |
| Full SQL bind params | Parameter logging policy | Synthetic query not emitted raw |
| Raw DLP matched excerpts | Alert metadata-only template | Alert sink has ruleCode not value |
| AI prompt/completion logging | Provider/agent log config and DTO | Synthetic secret not duplicated |
| Sensitive exception stack | Safe error code and traceRef | Error path integration test |
| Deep debug capture bật nhầm | Feature/role/timebound controls | No uncontrolled full capture |
| PII ở third-party telemetry | Vendor/egress data policy | Network destination verification |
| Logs giữ quá policy | Retention and hold decisions | Per-target expiry/copy evidence |

### 20.2. Có thể quan sát đủ mà không giữ raw

~~~json
{
  "controlRef": "CTRL-LOG-MIN-003",
  "assetCategory": "shipment_status",
  "policyVersion": "DATA-MIN-V5",
  "outcome": "REJECTED_UNAPPROVED_FIELD",
  "fieldCategory": "personal.contact",
  "unexpectedFieldCount": 1,
  "evidenceRef": "SYN-EVID-LOG-041"
}
~~~

Đây là event hư cấu. Tránh lưu raw value, customerRef hoặc unique orderRef trong labels; các refs vẫn cần phân quyền và retention.

### 20.3. Detector coverage và fail modes

DLP không scan được file mã hóa hoặc nested format thì nên trả **UNSCANNABLE/UNKNOWN**, không “CLEAN”. Zero alerts khi scanner offline không chứng minh zero PII. Mapping chứa **scanner health, coverage, sampling, unsupported formats và escalation**.

### 20.4. Phân biệt detection và prevention

DLP detector MATCH nhưng SMTP test sink vẫn nhận MIME bytes = **enforcement FAIL**, dù alert dashboard có dòng Blocked. Mapping ghi **test cases cho actual delivery outcome**, không chỉ pattern match.

### 20.5. Logging trong incident cần decision riêng

Forensic logging tạm thời có thể cần thiết, nhưng phải có **scope, justification, approved audience, restricted vault, TTL/hold và review**; không bật raw capture vô hạn cho toàn production.

## 21. Mapping AI, RAG, OCR, unstructured data và derived copies

AI/RAG dễ làm xuất hiện bản sao ở **prompt/context, vector embeddings, tool outputs, OCR extracts, evaluation corpora và provider logs**. Control mapping phải bao phủ **ngữ cảnh đầu vào trước model**, không chỉ kiểm tra output.

### 21.1. Control map theo ranh giới

| Data path | Objective | Controls/evidence |
| --- | --- | --- |
| Source→OCR | Chỉ trích xuất cần thiết | Data category review, discard raw when unnecessary |
| OCR→search | Nhãn/ACL đi theo derived text | Test query permissions and delete |
| Search→RAG retriever | Chỉ đúng tenant/case/docs | Scoped retrieval and negative probe |
| Tool→prompt | Không đưa full profile khi chỉ cần status | Field/row context projection |
| Prompt→provider | Approved recipient and purpose | Network/API payload tests, contract |
| Model output→user | Không lộ dữ liệu người khác | Authorization and output DLP |
| Embeddings/chunks | Linkability/lifecycle governed | Index ACL, per-subject delete checks |
| Evaluation/training | Không dùng raw production mặc định | Synthetic fixture/provenance review |
| Telemetry/caches | Prompt text không log raw | Safe logging and provider retention |

### 21.2. Prompt instruction không thay control

Dặn model “đừng trả số điện thoại” không ngăn **số điện thoại đã vào prompt hoặc provider logs**. Test **tool boundary và outbound data flow**, không chỉ xem câu trả lời của model.

### 21.3. Không tự coi embeddings là anonymous

Embeddings có thể còn liên hệ với source và chứa metadata/links; classification, sharing và deletion cần đánh giá. Một token/hash cũng có thể linkable nếu mapping vault còn tồn tại.

### 21.4. OCR hidden layer và binary metadata

File PDF nhìn đã redact nhưng text layer/annotation có marker, hoặc ảnh có EXIF location. Mapping yêu cầu **content/metadata validation** theo format và ghi rõ unsupported scanner capabilities.

### 21.5. Provider change và model version

Đổi model/AI vendor/region/tool integration làm thay đổi recipients và data handling, cần **owner, security/privacy và processor review theo charter**, evidence mới và rollback plan. Không reuse approval cũ ngoài scope.

## 22. Mapping non-production, development và testing data

Non-production có thể chứa **snapshot từ production, CI artifacts, seed datasets, screenshots, test PDFs, monitoring logs và model evaluation examples**. Labels và lifecycle không biến mất khi copy sang test project.

### 22.1. Test data controls

| Requirement | Control | Verification |
| --- | --- | --- |
| Không dùng production PII cho routine tests | Synthetic fixture generator/source gate | Data provenance assertion |
| Không import database clone vô hạn | Approval and restricted sandbox | Environment import logs |
| Dữ liệu biến đổi không re-identify dễ | Risk assessment/mapping separation | Test linkability under scope |
| Test sink không gửi live recipients | Isolated SMTP/HTTP/network egress | No-forward effective probe |
| CI artifacts không chứa raw secrets | Artifact/log minimization | Fake token/PII marker checks |
| Test accounts/roles không dùng production grants | Environment identity isolation | Cross-env access denied |
| QA datasets có retention | Ephemeral cleanup/owner | Per-target disposal evidence |
| Synthetic still classified where appropriate | Fixture metadata/categorization | Role and storage controls |

### 22.2. Không nhầm pseudonymization với anonymization

Thay tên bằng random code mà vẫn giữ **exact address, order history, device IDs** có thể link các records. Nếu buộc dùng data sản xuất dưới scope được duyệt, phải có controls **minimization, approval, restricted access, transformed copy/retention verification**; bài này ưu tiên synthetic.

### 22.3. Test lifecycle của chính tests

Fixture tồn tại sau CI trong object buckets, email sink, quarantine, snapshot hoặc logs cần cleanup. Một suite kiểm tra deletion mà giữ raw test payload vĩnh viễn là thiết kế thiếu nhất quán.

### 22.4. Environment-specific evidence

PASS của local mock chỉ nói unit logic, không chứng minh cloud IAM hoặc external vendor. Nêu rõ **unit/integration/staging/effective production monitoring** và giới hạn riêng; không tự tạo live egress để chứng minh production DLP.

## 23. Mapping retention, hold, correction, deletion và data subject flows

Retention và data subject rights cần **per-target quyết định theo rule áp dụng**, không gộp vào một Boolean delete=true. Không tự đưa hạn pháp lý hoặc nghĩa vụ xóa mọi backup ngay lập tức.

### 23.1. Control objectives và mappings

| Mục tiêu | Controls | Test |
| --- | --- | --- |
| Data giữ đúng purpose và policy | Per-category retention decision | Trigger/age/version test |
| Exception được giữ có giới hạn | Hold/retention exception ledger | Correct asset, reason, access, review |
| Không dùng data đã restrict cho purpose cấm | Purpose-bound authorization | Analytics/AI job denied |
| Correction cập nhật đúng data | Authoritative source + derived reconciliation | Cache/search/vendor consistency |
| Xóa đúng subject/tenant | Verified identity + scoped target plan | Same localRef A/B negative |
| Không xóa protected evidence mù | Applicable exception decision | Preserved narrow copy, no broad access |
| Không hồi sinh data từ stream | Replay guard/current decision | V1 event after deletion rejected |
| Vendor tasks có evidence trung thực | Processor request and callback ledger | ACK vs APPLIED vs VERIFIED |
| Data access export không lộ subject khác | Field/row projection + secure delivery | Actual export bytes/recipient deny |
| Restore tôn trọng quyết định hiện hành | Restore reconciliation gate | Effective serving after restore |

### 23.2. Data subject flow và control mapping

Một request có thể đi qua **identity, policy applicability, subject resolution, field decisions, source/derived copies, processor tasks và secure response**. Mapping nêu actor/owner cho từng control. **Identity verified** không chứng minh **all targets deleted**, giống như **export created** không chứng minh đã gửi đúng người.

### 23.3. Hold có thể ưu tiên hơn một số operations, không mọi purpose

Một invoice phải được bảo toàn theo quyết định có thẩm quyền có thể không được xóa tại một thời điểm, nhưng marketing/AI use liên quan vẫn có thể phải hạn. Test **asset/field/purpose-specific hold**, không global preserve toàn account.

### 23.4. Per-target status

~~~text
Approved scoped request:
  source customer field   VERIFIED
  cache                    INVALIDATED / VERIFIED
  search index             PENDING
  analytics export         APPLIED_REPORTED
  vendor support SaaS      ACK_ONLY
  invoice evidence         APPROVED_EXCEPTION
  backup restore gate      UNKNOWN

Overall result: PARTIAL with owner/evidence limits.
~~~

Vendor ACK hoặc HTTP 202 chưa đủ để nói copies được dispose. State **PARTIAL/UNKNOWN** có giá trị quản trị và phải dẫn tới next action.

### 23.5. Control mapping không thể quyết định quyền pháp lý thay người có thẩm quyền

Applicability, lawful holds, obligations và response deadlines cần **legal/privacy/records-approved policyRefs**. Một control matrix kỹ thuật không thay legal interpretation hoặc contractual decision.

## 24. Mapping backups, replicas, restore và business continuity

Backup/replica là nơi dễ mất nhãn, IAM hoặc current deletion decisions. Cần một mục mapping riêng cho **replication path, destination account/region, key/access policies, retention và restore**.

### 24.1. Backup control matrix

| Risk | Control | Evidence/test |
| --- | --- | --- |
| Backup không encrypt/khác key scope | KMS/key policy and encrypted backup | Key/decrypt role probes |
| Cross-region replica gửi ngoài approval | Destination region/account allowlist | Replication config + effective target |
| Restore mở lại data đã deleted | Current-decision reconciliation before serving | Synthetic restoration drill |
| Snapshot tạo IAM grants cũ | Reapply permissions and audit | Unauthorized actor denied |
| Replica classification mất tag | Label/metadata propagation | Tag and content category checks |
| Retention expired nhưng versions còn | Per-target lifecycle reconciliation | Object versions inventory |
| Backup hold xung đột deletion | Scoped decision and access restrictions | Exception/evidence report |
| DR runbook bỏ qua verification | Release gate before traffic | Verified restoration state |
| Third-party backup status unknown | Processor/custodian evidence | UNKNOWN and escalation |

### 24.2. Restore gate theo policy hiện hành

~~~mermaid
flowchart TD
    A[Restore snapshot] --> B[Load current authoritative data decisions]
    B --> C[Reapply deletion/correction/consent/restriction]
    C --> D[Rebuild minimal projections and access policy]
    D --> E[Verify effective reads, keys and exports]
    E --> F{Coverage and outcome acceptable?}
    F -->|Yes| G[Allow serving scoped data]
    F -->|No| H[Isolate affected targets and escalate]
~~~

### 24.3. Không suy backup deletion từ source deletion

Một API DELETE trên PostgreSQL không xóa ngay object snapshot, vendor archive hoặc downloaded CSV. Mapping cần **method, policy, target, verification capability và timeline rule**, giữ trạng thái UNKNOWN nếu không thể xác nhận.

### 24.4. Restoration evidence khác backup existence

Backup job SUCCESS chứng minh một backup được tạo theo scope, không chứng minh có thể restore đúng privacy state. Test restore có **current policy, tenant/role checks, key control, historical log/queue reconciliation và serving gate**.

### 24.5. RTO/RPO không thay security/privacy controls

Recovery objectives phục vụ availability, nhưng không miễn việc hạn quyền hoặc ngăn data resurrection. Khi conflict business continuity, dùng **approved risk decisions/compensating controls**, không tự mở toàn bộ data sau restore.

## 25. Phân loại preventive, detective, corrective và recovery controls

Mapping cần thể hiện **control làm giảm khả năng xảy ra lỗi**, chỉ **phát hiện**, **khắc phục** hay giúp **phục hồi sau sự cố**. Không lấy control detective làm bằng chứng một nguy cơ đã bị ngăn từ đầu.

### 25.1. Phân loại theo chức năng

| Control family | Ví dụ | Điều nó có thể chứng minh | Không tự chứng minh |
| --- | --- | --- | --- |
| Preventive | Typed DTO, ABAC, field allowlist, egress deny | Unauthorized action có thể bị chặn trước boundary | Không có copies lịch sử |
| Detective | DLP scan, schema drift alert, SIEM rule | Quan sát match/rule violation trong coverage | Bytes chưa rời hệ thống |
| Corrective | Revoke grant, reproject event, sanitize logs | Một lỗi/đường processing được sửa | Vendor archive đã sạch |
| Recovery | Restore policy reconciliation, incident runbook | Tái lập safe state sau lỗi | Mọi snapshot đều đã kiểm tra |
| Compensating | Manual two-person approval khi control chính unavailable | Một risk được hạn trong scope thay thế | Primary control đã được sửa |
| Deterrent/administrative | Training, approved SOP, owner sign-off | Tăng khả năng vận hành có kỷ luật | Actual runtime enforce |
| Monitoring/assurance | Control probes, evidence review, audits | Chứng minh trạng thái trong observation scope | Continuous protection khi chưa có live coverage |

### 25.2. Minh họa với partner webhook

**Preventive:** producer DTO chỉ có status, gateway allowlist, recipient authentication. **Detective:** scan payload và alert unknown fields. **Corrective:** chặn route, xóa extra field, đánh giá vendor copy. **Recovery:** replay/reconcile đúng policy, restore từ snapshot nếu cần và không resurrect data bị xóa.

Một alert của scanner **không thay preventive DTO**; một hotfix mới **không xóa lịch sử đã gửi**.

### 25.3. Không có yêu cầu mọi objective cần mọi loại control

Mức defense-in-depth phụ thuộc **risk, expected impact, cost, latency, criticality và current safeguards**. Một field Public ít linkable có thể không cần cùng review như Restricted ID. Risk owner cần lập luận và evidence thay vì máy móc đếm tools.

### 25.4. Common-mode failure

Nếu schema validation, DLP và logging đều dựa vào một serializer bỏ qua nested fields, ba controls có thể cùng miss. Test **independent observer tại recipient, negative nested fixtures và alternate transport paths** để giảm false assurance.

## 26. Coverage matrix và cách tính control gap

“Mapped 100%” có thể sai nếu denominator chỉ gồm những assets đã biết. Mỗi mapping có thể thiếu **implementation, test, evidence, owner hoặc actual data path**. Nên đo từng lớp.

### 26.1. Những trạng thái độc lập

| Dimension | State values minh họa | Ý nghĩa |
| --- | --- | --- |
| Requirement coverage | LINKED / UNMAPPED / NOT_APPLICABLE_REVIEWED | Có mapping đúng applicability? |
| Asset coverage | INVENTORIED / PARTIAL / UNKNOWN | Có thấy sources/copies? |
| Control design | DRAFT / APPROVED / REJECTED | Design được duyệt? |
| Implementation | NOT_STARTED / DEPLOYED / STALE | Control hiện diện? |
| Verification | NOT_TESTED / PASS / FAIL / UNSUPPORTED | Effective test result |
| Evidence freshness | CURRENT / EXPIRED / UNKNOWN | Kết quả còn phù hợp? |
| Target lifecycle | APPLIED / VERIFIED / PENDING / EXCEPTION | Corrective/delete outcome |
| Exception | NONE / ACTIVE_SCOPED / EXPIRED / IN_DISPUTE | Quyền chấp nhận risk |
| Residual risk | REVIEWED / OPEN / UNKNOWN | Rủi ro còn lại |

Không tạo một Boolean protected=true từ các cột này mà không định nghĩa **pass criteria và dependency**.

### 26.2. Coverage theo nhóm có ý nghĩa

~~~text
Known requirements R = {R1, R2, ..., Rn}
Known applicable asset-paths A = {A1, A2, ..., Am}
Mappings M = specific tuples (requirement, path, purpose, action, target)

Coverage questions:
  1. Every applicable requirement has at least one designed mapping?
  2. Every material data path has required controls?
  3. Every high-risk mapping has current implementation evidence?
  4. Every claimed effective control has passing tests at its boundary?
  5. All exceptions are valid and time/scoped?
  6. Shadow/unknown paths are called out, not assumed absent?
~~~

Nếu cần tỷ lệ, có thể dùng **đếm mapping applicable và verified / tổng applicable đã biết** theo category. Nhưng phải công bố **known-scope denominator và inventory confidence**, không gọi nó là tỷ lệ bảo vệ toàn doanh nghiệp.

### 26.3. Finding classes

- **UNMAPPED_REQUIREMENT:** Rule có hiệu lực nhưng không có control objective/mapping.
- **UNOWNED_ASSET:** Asset/copy tồn tại nhưng owner trống.
- **ORPHAN_CONTROL:** Tool/config tồn tại nhưng không có objective/approved purpose rõ.
- **IMPLEMENTATION_MISSING:** Mapping có design nhưng không triển khai.
- **TEST_MISSING:** Deploy có thật nhưng không có test oracle.
- **EVIDENCE_STALE:** Test PASS trên schema/engine cũ.
- **INEFFECTIVE_CONTROL:** Unit decision PASS nhưng target nhận data không được phép.
- **CONFLICTING_CONTROLS:** Một layer ALLOW, layer khác DENY không có precedence rõ.
- **UNKNOWN_RECIPIENT:** SDK/vendor/subprocessor mới chưa nằm trong inventory.
- **EXCEPTION_EXPIRED:** Risk acceptance hết hạn.
- **UNVERIFIED_COPY:** Source đã sửa/xóa nhưng derived/backup/vendor chưa xác minh.

### 26.4. Những số đo tránh gây hiểu lầm

Đừng cộng **số DLP rules, số IAM roles và số encrypted buckets** rồi coi là assurance score. Một encrypted database với 100 policies nhưng một public export có thể vẫn là gap nghiêm trọng. Ưu tiên **risk-weighted findings, actual control outcomes và unresolved exposure**.

### 26.5. Coverage phải tự mở rộng khi asset graph thay đổi

Khi thêm event consumer/region/SDK plugin, **new path chưa mapping** phải làm coverage state chuyển REVIEW/PARTIAL. Không giữ 100% từ snapshot inventory cũ.

## 27. Test oracle và evidence cho control mapping

Một test oracle cho biết **kết quả nào đúng**, độc lập với hệ thống đang được thử. Kết quả “control enabled” không đủ để chứng minh hạn data use.

### 27.1. Evidence hierarchy minh họa

| Evidence source | Mạnh ở điểm nào | Giới hạn |
| --- | --- | --- |
| Design approval | Scope/risk/authority được duyệt | Chưa vận hành |
| Policy-as-code lint | Syntax/fields hợp lệ | Không biết source purpose đúng |
| Unit test | Function quyết định đúng fixture | Không chứng minh transport |
| Integration test | Adapter/component thực phản ứng đúng | Có thể chưa cover toàn pipeline |
| Independent sink probe | Recipient có nhận bytes hay không | Chỉ đúng sink/time/channel |
| IAM/DB effective access probe | Actor/role bị deny theo scope | Cache/alternate routes còn |
| DLP/monitoring alert | Detector quan sát vi phạm | Scanner may sample/false-negative |
| Storage lifecycle audit | Target báo dispose/retention | Other copies chưa verified |
| Backup restore drill | Gate/reconciliation trong test | Snapshot/region khác chưa cover |
| Vendor confirmation | Thông tin theo agreement và scope vendor | Không tự là independent proof mọi backup |
| Production-safe metrics | Trends/drift/coverage theo runtime | Không nên chứa raw PII, sampling |

### 27.2. Synthetic fixtures phải có ground truth

Dùng **SYN-TENANT-A, SYN-TENANT-B cùng local orderRef, fake token marker, synthetic Restricted PDF, status event extra field và unapproved test recipient**. Không dùng phone thật, production JWT, khách thật hoặc live email address để thử DLP/rights.

### 27.3. Negative test thường quan trọng hơn “normal path PASS”

Một API cho phép A đọc record A là điều kiện cần nhưng **A không đọc record B trùng ID** mới phát hiện lỗ hổng tenant. Tương tự email policy phải kiểm tra **To/Cc/Bcc/group alias**, object ACL kiểm tra anonymous read, DLP kiểm tra encrypted/unsupported file trả UNKNOWN.

### 27.4. Chỉ thử được gì thì tuyên bố nấy

Một test scanner ở sandbox không chứng minh **real SaaS remote config**, một DB permission probe không chứng minh **API cache**, một DELETE source row không chứng minh **vendor copies**. Mapping lưu **assuranceScope, environment, version, method, observedAt và limitations**.

### 27.5. Test evidence không nên là raw data copy

Một screenshot, SQL output hoặc raw HTTP body có thể lộ PII. Dùng **caseRef, fieldCategory, safe action, count/band, evidenceRef, synthetic hash**. Nếu cần forensic raw content, lưu restricted vault với ACL, purpose và retention, không đính kèm vào ticket chung.

## 28. YAML policy-as-code: Control mapping contract

Pseudo YAML này minh họa cách mô tả **mapping rule, technical controls, tests, ownership và failures**. Nó không phải config native của Spring Security, AWS, Kafka hay một công cụ GRC.

~~~yaml
policy_id: classification_minimization_control_mapping
version: 6
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_asset_owner: review_and_escalate
  unknown_data_classification: restrict_pending_review
  missing_approved_purpose: deny_new_collection
  unknown_field: reject_at_boundary
  unknown_recipient: deny_new_egress
  missing_implementation: gap
  missing_effectiveness_test: not_verified
  expired_evidence: review_required
  insufficient_scanner_coverage: unknown
  processor_ack_as_full_deletion: forbidden
  raw_personal_data_in_evidence: forbidden
  current_deletion_decision_before_restore: required

requirements:
  - requirement_ref: REQ-STATUS-MINIMAL-EGRESS
    source_ref: APPROVED-DATA-USE-CONTRACT-V3
    objective_ref: OBJ-PARTNER-STATUS-ONLY
    applicability:
      asset_ref: SHIPMENT-STATUS-EVENT
      purpose_ref: shipment_status_sync
      recipient_ref: SYN-STATUS-PARTNER
    allowed_fields:
      - partnerShipmentRef
      - status
      - occurredAt
    denied_categories:
      - personal.contact
      - precise_location
      - free_text
    required_controls:
      - control_ref: CTRL-PRODUCER-DTO
        kind: preventive
        enforcement_ref: ORDER-SERVICE-PRODUCER-V2
      - control_ref: CTRL-GATEWAY-SCHEMA
        kind: preventive
        enforcement_ref: PARTNER-EGRESS-V2
      - control_ref: CTRL-EGRESS-OBSERVABILITY
        kind: detective
        enforcement_ref: SAFE-DLP-METADATA
    test_case_refs:
      - TEST-UNEXPECTED-CONTACT-FIELD
      - TEST-OTHER-TENANT-SHIPMENT
      - TEST-EXTERNAL-SINK-PAYLOAD

  - requirement_ref: REQ-NO-RAW-CONTENT-LOGGING
    source_ref: APPROVED-LOG-DATA-POLICY-V4
    objective_ref: OBJ-TELEMETRY-METADATA-ONLY
    applicability:
      asset_ref: STATUS-API-OBSERVABILITY
      purpose_ref: operations_and_security_monitoring
    required_controls:
      - control_ref: CTRL-LOG-FIELD-ALLOWLIST
        kind: preventive
      - control_ref: CTRL-DLP-LOG-SCAN
        kind: detective
    test_case_refs:
      - TEST-FAKE-SECRET-ABSENT-APM
      - TEST-NO-RAW-PAYLOAD-ALERT

  - requirement_ref: REQ-NO-DELETION-RESURRECTION
    source_ref: APPROVED-DATA-LIFECYCLE-V3
    objective_ref: OBJ-CURRENT-DECISION-AT-RESTORE
    applicability:
      asset_ref: SHIPMENT-DATA-COPIES
      purpose_ref: restoration_and_recovery
    required_controls:
      - control_ref: CTRL-RESTORE-RECONCILIATION
        kind: recovery
      - control_ref: CTRL-REPLAY-LIFECYCLE-GUARD
        kind: preventive
    test_case_refs:
      - TEST-BACKUP-OLD-CONTACT-RECONCILE
      - TEST-KAFKA-V1-POST-DELETE

owners:
  data_owner_ref: LOGISTICS-DATA-OWNER
  implementation_custodian_ref: ORDER-PLATFORM
  security_review_ref: DATA-SECURITY
  assurance_owner_ref: DATA-GOVERNANCE-QA

assurance:
  require_synthetic_multitenant_cases: true
  require_independent_recipient_observation: true
  require_scope_and_evidence_version: true
  require_per_target_lifecycle_evidence: true
  report_unknown_paths: true
  review_on:
    - FIELD_SCHEMA_CHANGE
    - SOURCE_OR_RECIPIENT_CHANGE
    - CLASSIFICATION_CHANGE
    - PURPOSE_CHANGE
    - SDK_OR_DLP_ENGINE_CHANGE
    - RETENTION_OR_HOLD_CHANGE
    - DATA_SUBJECT_REQUEST
    - INCIDENT
    - BACKUP_RESTORE
~~~

### 28.1. Schema YAML cần được kiểm thử, không chỉ đọc

Một implementation có thể dùng JSON Schema hoặc typed config để validate IDs, enum values, referenced controls, required tests và **referential integrity**. Nhưng nếu policy registry chỉ là documentation, cần mapping tới **actual deployed config và runtime evidence**.

### 28.2. Một mapping chưa có test không được VERIFIED

Trong YAML, một control có **test_case_refs** nhưng chưa có **test result evidence** vẫn là DESIGNED/PLANNED. Không tự chuyển state khi CI tạo test case nhưng chưa chạy trên implementation version tương ứng.

### 28.3. Người quyết định và người triển khai khác nhau

Data owner duyệt purpose/fields, custodian đặt DTO/IAM/Kafka config, QA/security kiểm chứng. Yêu cầu approval chain phải theo charter; YAML không tự cấp quyền admin cho user có roleRef do client điền.

### 28.4. Pseudo configuration không áp mọi công cụ

Không coi các enum giả như restrict_pending_review là literal option của vendor DLP/cloud policy. Team phải viết adapter/translator rõ ràng và test **correct mapping semantics**.

## 29. PostgreSQL: Lưu control mapping, targets và evidence an toàn

Một registry có thể dùng PostgreSQL để quản lý **requirements, controls, mappings và verification outcomes** mà không lưu raw personal data. SQL dưới đây là **thiết kế minh họa**, cần hardening/authorization/migrations khi sử dụng thực.

### 29.1. Definition và mapping

~~~sql
CREATE TABLE governance_control (
    control_ref         TEXT PRIMARY KEY,
    objective_ref       TEXT NOT NULL,
    control_kind        TEXT NOT NULL,
    design_version      TEXT NOT NULL,
    accountable_owner_ref TEXT NOT NULL,
    review_state        TEXT NOT NULL,
    CHECK (control_kind IN (
      'PREVENTIVE','DETECTIVE','CORRECTIVE','RECOVERY','COMPENSATING'
    ))
);

CREATE TABLE governance_control_mapping (
    mapping_ref         TEXT PRIMARY KEY,
    requirement_ref     TEXT NOT NULL,
    asset_ref           TEXT NOT NULL,
    purpose_ref         TEXT NOT NULL,
    target_ref          TEXT NOT NULL,
    control_ref         TEXT NOT NULL
                        REFERENCES governance_control(control_ref),
    scope_version       TEXT NOT NULL,
    implementation_ref  TEXT,
    implementation_version TEXT,
    policy_version      TEXT NOT NULL,
    mapping_state       TEXT NOT NULL,
    owner_ref           TEXT NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE governance_control_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    mapping_ref         TEXT NOT NULL
                        REFERENCES governance_control_mapping(mapping_ref),
    test_case_ref       TEXT NOT NULL,
    environment_ref     TEXT NOT NULL,
    implementation_version TEXT NOT NULL,
    method_ref          TEXT NOT NULL,
    result_code         TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    limitation_ref      TEXT,
    CHECK (result_code IN (
      'PASS','FAIL','PARTIAL','UNKNOWN','SKIPPED'
    ))
);
~~~

### 29.2. Phát hiện mappings thiếu implementation

~~~sql
SELECT mapping_ref, requirement_ref, asset_ref,
       purpose_ref, target_ref, control_ref, owner_ref
FROM governance_control_mapping
WHERE implementation_ref IS NULL
   OR mapping_state IN (
       'DESIGNED', 'IMPLEMENTATION_MISSING',
       'REVIEW_REQUIRED'
   )
ORDER BY owner_ref, asset_ref, mapping_ref;
~~~

Query này chỉ tìm **mappings đã tồn tại nhưng thiếu implementation**. Nó **không** phát hiện requirement không có mapping hoặc shadow asset chưa catalog. Phải đối chiếu với **requirement registry và inventory graph** để tìm unmapped/orphan.

### 29.3. Phát hiện mapping chưa có evidence

~~~sql
SELECT m.mapping_ref, m.requirement_ref,
       m.asset_ref, m.target_ref, m.control_ref
FROM governance_control_mapping AS m
WHERE NOT EXISTS (
    SELECT 1
    FROM governance_control_evidence AS e
    WHERE e.mapping_ref = m.mapping_ref
      AND e.result_code = 'PASS'
      AND e.implementation_version =
          m.implementation_version
);
~~~

Ở đây **scope_version** mô tả phạm vi dữ liệu/purpose, còn **implementation_version** là phiên bản triển khai cần khớp với evidence. Query mới chỉ sàng lọc sự tồn tại của PASS cùng version; sản phẩm thật vẫn phải kiểm tra **freshness, environment, test method, target coverage và negative cases**. Một record PASS có thể stale hoặc không đúng môi trường mà query chưa bắt được.

### 29.4. Query không tự chứng minh hiệu lực

Row mappingState=VERIFIED hoặc evidence PASS có thể bị ghi sai. Ứng dụng thật cần **test provenance, trusted writers, immutable history/versioning, evidence validation**, và role restrictions. Đừng cấp direct INSERT quyền rộng cho mọi owner hoặc CI job.

### 29.5. Không lưu dữ liệu nhạy cảm trong evidence ledger

Các refs có thể linkable và tiết lộ data flows. Dùng **ACL, encrypted storage, retention, access audit, scoped read APIs**. Tránh cột rawPayload, matchedText, documentBytes, customerEmail, jwtToken trong bảng.

## 30. Java 17: Đánh giá trạng thái mapping có điều kiện

Ví dụ Java dưới đây mô hình hóa yêu cầu **scope đã được duyệt, implementation hiện hành và evidence khớp version**. Đây **không phải policy engine hoàn chỉnh**, cũng không tự triển khai controls vào Spring Boot/cloud.

### 30.1. Domain records

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum MappingState {
    DESIGNED,
    IMPLEMENTATION_MISSING,
    PENDING_VERIFICATION,
    VERIFIED_FOR_SCOPE,
    FAILED,
    REVIEW_REQUIRED
}

enum EvidenceResult {
    PASS, FAIL, PARTIAL, UNKNOWN, SKIPPED
}

record ControlScope(
        String assetRef,
        String purposeRef,
        String targetRef,
        String policyVersion) {}

record ControlBinding(
        String controlRef,
        ControlScope scope,
        String implementationRef,
        String implementationVersion,
        boolean ownerApproved,
        boolean currentAssignment) {}

record ControlEvidence(
        String controlRef,
        String targetRef,
        String implementationVersion,
        EvidenceResult result,
        Instant observedAt,
        boolean independentObserver) {}

record MappingAssessment(
        MappingState state,
        String reasonCode) {}
~~~

### 30.2. Hàm đánh giá giản lược

~~~java
import java.time.Instant;

public final class ControlMappingEvaluator {

    public MappingAssessment assess(
            ControlBinding binding,
            ControlEvidence evidence) {

        if (binding == null || binding.scope() == null
                || !binding.ownerApproved()) {
            return new MappingAssessment(
                MappingState.REVIEW_REQUIRED,
                "SCOPE_OR_APPROVAL_MISSING");
        }

        if (!binding.currentAssignment()) {
            return new MappingAssessment(
                MappingState.REVIEW_REQUIRED,
                "OWNER_ASSIGNMENT_STALE");
        }

        if (binding.implementationRef() == null
                || binding.implementationVersion() == null) {
            return new MappingAssessment(
                MappingState.IMPLEMENTATION_MISSING,
                "NO_IMPLEMENTATION");
        }

        if (evidence == null) {
            return new MappingAssessment(
                MappingState.PENDING_VERIFICATION,
                "EVIDENCE_MISSING");
        }

        if (!binding.controlRef().equals(evidence.controlRef())
                || !binding.scope().targetRef().equals(
                    evidence.targetRef())
                || !binding.implementationVersion().equals(
                    evidence.implementationVersion())) {
            return new MappingAssessment(
                MappingState.REVIEW_REQUIRED,
                "EVIDENCE_SCOPE_VERSION_MISMATCH");
        }

        if (evidence.result() == EvidenceResult.FAIL) {
            return new MappingAssessment(
                MappingState.FAILED,
                "CONTROL_TEST_FAILED");
        }

        if (evidence.result() != EvidenceResult.PASS
                || !evidence.independentObserver()) {
            return new MappingAssessment(
                MappingState.PENDING_VERIFICATION,
                "INSUFFICIENT_ASSURANCE");
        }

        return new MappingAssessment(
            MappingState.VERIFIED_FOR_SCOPE,
            "SUPPORTED_BY_TEST_EVIDENCE");
    }
}
~~~

### 30.3. Điểm làm rõ của ví dụ

Hàm này cố tình kiểm **binding, target, implementation version** và yêu cầu observer độc lập trước khi VERIFIED_FOR_SCOPE. Tuy vậy, nó **chưa** kiểm freshness/expiry, expected test suite completeness, environment, operation, recipient, multi-control dependencies, exception, owner charter hay authentic evidence signing.

### 30.4. Scope/version matching không tự đủ

Trong sản phẩm thật, một PASS từ môi trường sandbox không tự là PASS cho production deployment; **evidence.environment và deployment identities** cần được so. Bài giữ ví dụ ngắn để làm rõ logic nhưng không tuyên bố production-ready.

### 30.5. Không thể dùng client-supplied ownerApproved

Boolean ownerApproved và currentAssignment trong record phải được cung cấp bởi **trusted governance/identity services**; nếu client điền true trong JSON thì không có giá trị authority. Tầng API cần authz, transaction, ownerRef/version, audit và anti-replay.

## 31. JUnit: Kiểm thử mapping thiếu, sai và quá hạn scope

Các unit tests minh họa sử dụng JUnit Jupiter, Java records ở mục 30. Chúng không chạy deployment thật, nhưng giúp bảo vệ logic **không gọi VERIFIED khi chỉ có approval/ACK hoặc evidence từ version/target khác**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class ControlMappingEvaluatorTest {

    private final ControlMappingEvaluator evaluator =
            new ControlMappingEvaluator();

    private ControlBinding binding() {
        return new ControlBinding(
            "CTRL-PRODUCER-FIELD-ALLOWLIST",
            new ControlScope(
                "SHIPMENT-STATUS-EVENT",
                "shipment_status_sync",
                "SYN-STATUS-PARTNER",
                "POLICY-V5"),
            "ORDER-SERVICE-PRODUCER",
            "IMPL-V2",
            true, true);
    }

    private ControlEvidence evidence(
            String target,
            String impl,
            EvidenceResult result,
            boolean independent) {
        return new ControlEvidence(
            "CTRL-PRODUCER-FIELD-ALLOWLIST",
            target, impl, result,
            Instant.parse("2026-11-30T09:00:00Z"),
            independent);
    }

    @Test
    void matchingIndependentPassIsVerifiedForScope() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.PASS, true));
        assertEquals(
            MappingState.VERIFIED_FOR_SCOPE,
            assessed.state());
    }

    @Test
    void missingEvidenceCannotBeVerified() {
        var assessed = evaluator.assess(binding(), null);
        assertEquals(
            MappingState.PENDING_VERIFICATION,
            assessed.state());
    }

    @Test
    void staleVersionForcesReview() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V1", EvidenceResult.PASS, true));
        assertEquals(
            "EVIDENCE_SCOPE_VERSION_MISMATCH",
            assessed.reasonCode());
    }

    @Test
    void wrongTargetDoesNotProveCoverage() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-OTHER-VENDOR",
                "IMPL-V2", EvidenceResult.PASS, true));
        assertEquals(
            MappingState.REVIEW_REQUIRED,
            assessed.state());
    }

    @Test
    void nonIndependentPassIsNotEnough() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.PASS, false));
        assertEquals(
            MappingState.PENDING_VERIFICATION,
            assessed.state());
    }

    @Test
    void failedTestRemainsFailed() {
        var assessed = evaluator.assess(
            binding(),
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.FAIL, true));
        assertEquals(MappingState.FAILED, assessed.state());
    }

    @Test
    void unapprovedControlCannotBeVerified() {
        var b = binding();
        var notApproved = new ControlBinding(
            b.controlRef(), b.scope(), b.implementationRef(),
            b.implementationVersion(), false, true);
        var assessed = evaluator.assess(
            notApproved,
            evidence("SYN-STATUS-PARTNER",
                "IMPL-V2", EvidenceResult.PASS, true));
        assertEquals(
            MappingState.REVIEW_REQUIRED,
            assessed.state());
    }
}
~~~

### 31.1. Unit tests không là whole-system tests

Các tests không quan sát actual webhook payload, Kafka key/header hoặc DB authorization. Cần E2E **independent sink observer, negative tenant tests, SDK/trace checks và vendor copy status**.

### 31.2. Gắn test case với requirement

Mỗi assertion nên map tới **controlRef/objectiveRef/requirementRef và targetRef**; nếu test mới không có applicable mapping hoặc mapping không có test, CI cần report gap. Không dựa test class name chung để suy coverage.

### 31.3. Test cả expected ALLOW

Một policy quá chặt có thể gây gián đoạn legitimate workflows. Thêm positive tests cho **approved courier/contact case** và **public status data recipient**; không chỉ chặn mọi dữ liệu có label Restricted.

### 31.4. Không chạy build trong STEP 4

Các ví dụ là tài liệu lý giải, không phải commit code. Hướng dẫn worker **chưa chạy Java/Gradle/Python hoặc STEP6 Content QA**, và không thay đổi file dự án ngoài cặp được giao.

## 32. CI/CD automation và phát hiện control mapping drift

Mỗi thay đổi source code, schema, SDK config, policy, vendor hoặc infrastructure có thể làm mapping không còn đúng. Một automation tốt **đề xuất affected controls/tests** và không auto-approve scope nhạy cảm.

~~~mermaid
flowchart TD
    A[Pull request / deployment / inventory event] --> B[Detect changed assets, fields, purposes]
    B --> C[Find impacted requirement and control mappings]
    C --> D{Mapping and owner valid?}
    D -->|No| E[Block/review unresolved gap]
    D -->|Yes| F[Run relevant synthetic tests]
    F --> G[Verify implementation/config scope]
    G --> H{Evidence current and PASS?}
    H -->|No| I[Fail or hold deployment per risk policy]
    H -->|Yes| J[Controlled rollout]
    J --> K[Runtime-safe coverage and drift monitoring]
    K --> L[Update evidence and owner review]
~~~

### 32.1. CI triggers nên có

- New field hoặc nested property, đặc biệt raw PII.
- Schema backward-compatible nhưng purpose/recipient không duyệt.
- New read model/DB view/SELECT * hoặc RLS change.
- OAuth scope, IAM role, bucket ACL hoặc object share đổi.
- Analytics SDK/autocapture/session replay upgrade.
- Kafka CDC topic, DLQ, key/header or consumer change.
- New AI retrieval tool/model/provider/region.
- Logging/APM configuration bật body capture.
- Retention/hold/backup/recovery pipeline đổi.
- Owner assignment/delegation hoặc risk policy thay đổi.
- Data subject deletion/restriction behavior hoặc vendor integration change.

### 32.2. Reference check trong CI

Một linter có thể phát hiện **mapping trỏ tới missing asset/control, duplicate IDs, unknown enum, expired exception, evidence version mismatch và unapproved recipient**. Nhưng **linter không biết actual field data** khi code bypass gateway; cần integration test phù hợp.

### 32.3. Release gate có risk tier

Một critical data export path sai tenant phải **chặn release/containment**. Một low-risk metadata typo có thể được review theo quy trình. Decision rules phải theo **approved severity/risk policy**, không một threshold bịa đặt cho mọi tổ chức.

### 32.4. Safe rollout và rollback

Canary dùng **synthetic data/test sinks** và privacy-safe monitoring. Rollback code/SDK cũ có thể mở lại autocapture hoặc old retention behavior; mapping phải bao gồm **rollback test và current policy reconciliation**, không chỉ deploy forward.

### 32.5. Evidence freshness

Một test PASS trên impl V2 không đủ cho V3 nếu behavior/recipient/flag đổi. Hệ thống nên đánh dấu **REVIEW_REQUIRED** khi observed/version mismatch hoặc evidence vượt thời điểm review, thay vì tái dùng vô hạn.

## 33. Monitoring, KPIs/KRIs và báo cáo control effectiveness

Governance cần đo **requirements/paths đã phủ, controls đang chạy, những negative tests thực sự pass và khoảng trống cần xử lý**. Đếm số mapping rows hoặc số công cụ bảo mật không đủ.

### 33.1. Các chỉ số gợi ý

| Metric | Diễn giải | Caveat |
| --- | --- | --- |
| Applicable requirements mapped | Requirements đã có mapping trong known inventory | Denominator có thể thiếu luật/contract mới |
| Assets/copies with owner | Ownership coverage | Shadow assets chưa phát hiện |
| Material paths with required controls | Mapping theo path/purpose | Paths mới có thể chưa catalog |
| High-risk controls with current tests | Assurance readiness | Test quality/coverage khác nhau |
| Effective controls passing at boundary | Operating effectiveness | Sampling/window/version giới hạn |
| Evidence stale/expired count | Rủi ro dùng proof cũ | Cần SLA theo risk |
| Unmapped new fields and recipients | Drift backlog | Discovery may be incomplete |
| Exceptions expiring or past review | Risk governance | Some exceptions intentionally scoped |
| Wrong-tenant negative test failures | Authorization regression | Lab fixtures không exhaustive |
| DLP detector coverage and false negatives | Blind-spot risk | Ground truth có hạn |
| Actual external egress violations | Unapproved data movement | Count không phản ánh impact hết |
| Raw PII logging findings | Excess telemetry | Log scanner có thể miss hidden formats |
| Deletion/correction target unresolved | Lifecycle debt | Vendor backup evidence giới hạn |
| Restore reconciliation failures | Data resurrection exposure | Test snapshots khác nhau |
| Time to contain failed control | Incident response | Phụ thuộc severity/criticality |
| Reopened mappings after deployment | Drift and audit quality | Reopen có thể là phát hiện tốt |
| Unknown recipients/processors | External visibility | Zero có thể do inventory yếu |
| Findings closed with retest evidence | Remediation quality | Need independent observer |

### 33.2. Không chấm điểm chỉ dựa số control

Một ứng dụng có 20 rules nhưng quên **cross-tenant authorization** có thể nguy hiểm hơn ứng dụng có 5 controls hiệu lực cao. Severity/criticality và **data exposure potential** phải ảnh hưởng ưu tiên. Không phát minh một enterprise-wide “compliance score” từ số rows.

### 33.3. Monitoring không tạo data hoard

Metric labels nên là **service, objectiveRef, controlCategory, outcome, environment, timeframe, version**; tránh raw customerId, email, phone, token hoặc document path nhạy cảm. Alert chỉ chứa **safe findingRef/evidenceRef và runbook link hạn quyền**.

### 33.4. Coverage confidence phải hiện cùng status

Một dashboard có thể báo 98% PASS trong các test đã chạy, nhưng scanner bỏ qua encrypted PDFs hoặc agent chưa hỗ trợ BYOD. Report cần **supported formats, sampled fraction, unscanned volume, unowned assets và unknown recipients**, không auto biến zero alert thành proof an toàn.

### 33.5. Khi nào báo cáo control mapping phải được xem lại?

- Sau incident/near miss hoặc DLP finding.
- Sau thay đổi mục đích, classification, schema, IAM, SDK, vendor.
- Khi source/derived copy mới xuất hiện.
- Khi quy định/hợp đồng được cập nhật theo owner phê duyệt.
- Khi evidence stale, test environment thay đổi hoặc production version drift.
- Sau restore, replay, retention exception, subject deletion.
- Khi owner/delegation/custodian chuyển người.

## 34. Quản lý exceptions, compensating controls và risk acceptance

Một số biện pháp chưa thể áp đủ vì legacy system, availability requirement, vendor limitation hoặc lawful preservation. Mapping cần ghi **exception có thẩm quyền, phạm vi, hiệu lực và remediation plan**, không tự sửa control state thành PASS.

### 34.1. Exception record minh họa

~~~yaml
exceptionRef: SYN-MAP-EXCEPTION-041
affectedMappingRef: MAP-LEGACY-SUPPORT-EXPORT
reasonCode: LEGACY_EXPORTER_CANNOT_FIELD_FILTER
riskCategory: excess_data_export
approvedScope:
  assetRef: SYN-SUPPORT-DATASET
  purposeRef: approved_case_migration
  recipientRef: RESTRICTED-MIGRATION-SINK
  allowedTimeWindowRef: SYN-MIGRATION-WINDOW
  maxRecordScopeRef: BOUNDED_APPROVED_CASES
compensatingControls:
  - RESTRICTED_OPERATOR_ROLE
  - SECOND_REVIEW_BEFORE_EGRESS
  - EXTERNAL_NETWORK_DENY_EXCEPT_TEST_SINK
  - ENCRYPTED_TEMP_FILE_WITH_EXPIRY
ownerRef: SYN-SUPPORT-DATA-OWNER
reviewAuthorityRef: DATA-SECURITY-REVIEW
expiresAt: null
expiryRuleRef: TIMEBOUND_APPROVAL_REQUIRED
remediationRef: REPLACE-LEGACY-EXPORTER
verificationState: PENDING
~~~

Null expiresAt trong ví dụ này cố tình đi với **TIMEBOUND_APPROVAL_REQUIRED** để biểu thị **bản ghi chưa đủ điều kiện có hiệu lực**, không phải cho phép ngoại lệ vĩnh viễn. Hệ thống thực cần validator ngăn ACTIVE khi thiếu expiry theo risk policy.

### 34.2. Conditions cần kiểm tra

- Ai có thẩm quyền và có **conflict of interest**?
- Exception áp cho đúng **asset/field/purpose/actor/recipient/time**?
- Có **compensating controls** ở boundary còn quan sát được?
- Có expiration/review trigger, remediation owner và reason không?
- Có ngăn dùng exception của A cho B hoặc use case khác?
- Có cách revoke khẩn cấp khi findings tăng không?
- Evidence của compensating control có được test độc lập không?
- Sau expiry, default policy có hiệu lực lại không?

### 34.3. Risk acceptance không xóa finding

Một risk accepted có thể còn tồn tại và cần management reporting; không nên xóa **UNKNOWN data copies, failed tests hoặc stale policy** khỏi dashboard. Phân biệt **ACTIVE_EXCEPTION** với **VERIFIED_CONTROL**.

### 34.4. Legal/retention hold không phải ngoại lệ truy cập vô hạn

Một protected invoice có thể được giữ cho purpose được duyệt nhưng không tự cho phép marketing, AI training hoặc bulk export sử dụng nó. Mapping tách **preserve** và **serve/share/process**.

### 34.5. Compensating control phải giảm đúng risk

Nếu risk là **full PII gửi vendor**, việc thêm alert email cho owner không thay chặn egress. Có thể cần **manual review, destination isolation, limited field projection và bounded approval**. Chọn control thay thế theo risk assessment chứ không chỉ để điền cột “compensating=true”.

## 35. Lifecycle quản trị mapping: Review, retirement và handover

Một control mapping chỉ đúng trong **scope/version/time**. Nó cần quy trình từ đề xuất đến hết vòng đời, không phải workbook tĩnh.

### 35.1. State machine quản trị

~~~mermaid
flowchart TD
    A[DRAFT] --> B[REVIEW_REQUIRED]
    B --> C{Approved design and ownership?}
    C -->|No| D[REJECTED / REMEDIATION]
    C -->|Yes| E[APPROVED_DESIGN]
    E --> F[IMPLEMENTATION_IN_PROGRESS]
    F --> G[DEPLOYED_PENDING_VERIFICATION]
    G --> H{Effective tests and coverage?}
    H -->|Pass for scope| I[VERIFIED_FOR_SCOPE]
    H -->|Failure| J[FAILED / REMEDIATION]
    H -->|Incomplete| K[PARTIAL / UNKNOWN]
    I --> L[MONITOR / CHANGE REVIEW]
    L --> B
    D --> B
    J --> F
    K --> G
    I --> M[RETIRED_WITH_DISPOSITION]
~~~

### 35.2. Review triggers phải có nguồn

Nếu SDK V4 thêm collector mới, mapping đòi **asset/path coverage review**. Nếu source data classification thay đổi, cần kiểm tra **recipient, IAM, masking, retention**. Nếu owner chuyển việc, pending approvals và delegation phải được revalidated. Không auto-renew review timestamp chỉ vì cron job chạy.

### 35.3. Handover giữa data owner và custodian

Một mapping có thể có **business data owner, technical custodian, assurance owner và exception reviewer**. Khi giao lại, cần handover **active controls, implementations, failed tests, external dependencies, exceptions, unresolved copies, upcoming review triggers**; không chỉ sửa ownerRef.

### 35.4. Retire không phải xóa evidence bừa bãi

Khi một API/vender integration bị shutdown, cần verify **egress stops, grants revoked, temp data/exports lifecycle và historical copies** theo policy. Không xóa decision ledger ngay để dashboard trông sạch; cũng không giữ dữ liệu nhạy cảm vô hạn vì mục đích audit.

### 35.5. Control dependencies và thứ tự rollout

Nếu một new policy dựa vào field tags nhưng tag propagation chưa chạy ở Kafka, việc bật enforcement có thể block nhầm hoặc bỏ sót. Mapping nên ghi **prerequisite controls, rollout/rollback plan, migration, shadow tests và safe failure behavior**.

## 36. Playbook khi control mapping sai hoặc control không hiệu lực

Một control có thể **được map đúng nhưng không triển khai**, **được triển khai nhưng sai vùng áp dụng**, hoặc **đã có evidence cũ nhưng runtime đổi**. Phân loại lỗi trước khi khắc phục.

### 36.1. Các loại failure

| Finding | Ví dụ | Next action |
| --- | --- | --- |
| Design gap | Không có objective cho raw prompt logs | Policy/owner review |
| Mapping gap | New Kafka consumer chưa có mapping | Inventory/mapping update |
| Ownership gap | Backup copy không có custodian | Assign and restrict |
| Implementation gap | Policy YAML có nhưng gateway không load | Deployment/config fix |
| Operating failure | Gateway trả BLOCK nhưng sink nhận bytes | Contain/repair adapter |
| Evidence gap | Không có independent E2E test | Add test/verification |
| Freshness gap | Test trên SDK V2, production V3 | Rerun effective tests |
| Policy conflict | Owner allow, security deny | Resolve precedence/escalate |
| Privacy leak in evidence | DLP alert chứa raw phone | Minimize/restrict logs |
| Lifecycle gap | Source deleted, search copy vẫn trả | Per-target remediation |
| Vendor gap | Processor ACK, backup unknown | Evidence limits and follow-up |
| Recovery gap | Restore làm sống old consent | Restore gate fix |

### 36.2. Trình tự incident/remediation

1. **Định danh affected requirement/control/asset/purpose/recipient** theo mappingRef.
2. **Đánh giá data exposure thực** (chỉ synthetic defect hay production risk).
3. **Contain unsafe path**: block new egress, revoke grant, pause scanner bypass, isolate restore traffic.
4. **Không tạo exposure mới khi điều tra**: metadata-only ticket, restricted raw evidence khi cần.
5. **Xác minh root cause**: policy design, catalog stale, auth context, serializer, SDK, collector, vendor.
6. **Đánh giá control dependencies**: cùng serializer/agent có thể ảnh hưởng paths khác.
7. **Xác định actual recipients/copies**: DB, API, broker/DLQ, logs, SaaS, backups, AI index.
8. **Phân công decision owner và technical remediation owner**; bổ sung legal/privacy reviews khi áp dụng.
9. **Sửa đúng boundary**: minimize producer, tighten IAM/schema, change logging, update lifecycle.
10. **Chạy negative/positive regression** bằng synthetic fixtures và independent observations.
11. **Đối soát lịch sử**: provider archives, replay, search, restore, target dispositions.
12. **Cập nhật mapping/evidence** đúng implementation version và time window.
13. **Báo cáo residual PARTIAL/UNKNOWN** và remediation backlog có owner.
14. **Review governance gap**: tại sao new path không được map/kiểm tra trước.
15. **Không đóng chỉ vì alert biến mất**; kiểm tra collector coverage và effect.

### 36.3. Một finding record an toàn

~~~json
{
  "findingRef": "SYN-CONTROL-FINDING-041",
  "mappingRef": "MAP-STATUS-PARTNER-V2",
  "controlRef": "CTRL-EGRESS-SCHEMA-CHECK",
  "assetRef": "SHIPMENT-STATUS-EVENT",
  "riskCategory": "EXCESS_FIELD_SHARING",
  "failureStage": "ENFORCEMENT",
  "observedOutcome": "SYNTHETIC_CONTACT_REACHED_DENIED_SINK",
  "policyVersion": "DATA-MIN-V5",
  "implementationVersion": "GATEWAY-V2",
  "evidenceRef": "SYN-RESTRICTED-EVIDENCE-041",
  "ownerRef": "LOGISTICS-DATA-OWNER",
  "state": "REMEDIATION_REQUIRED"
}
~~~

Đây là **dữ liệu giả định**. Không đặt raw phone, document bytes hoặc bearer token trong ticket/Slack/CI report.

### 36.4. Đừng suy nghĩa vụ pháp lý chỉ từ một finding

Thông báo, hạn xử lý và ngưỡng incident phải do **chính sách pháp lý/hợp đồng áp dụng và authority được giao** xác định. Một synthetic test FAIL khác một verified real-world data disclosure; cần đánh giá source, scope và evidence.

## 37. Case study: Ánh xạ kiểm soát cho “Status Intelligence” của hệ thống giao vận

### 37.1. Hệ thống giả định

Nền tảng Spring Boot đa tenant xử lý **Shipment, Customer, DeliveryProof, courier assignment**. Có REST status API, mobile SDK, Kafka/CDC, BI, support SaaS, AI assistant, APM và backups.

~~~text
Operational source:
  tenantRef, orderRef, status, recipientPhone,
  deliveryAddress, deliveryNote, exactLocation,
  proofDocumentRef, paymentRef

Approved use cases:
  Courier fulfilling assigned delivery:
    bounded contact/address where task requires
  Customer status lookup:
    status and authorized summary
  Partner status sync:
    partnerShipmentRef + status + occurredAt
  Status Intelligence analytics:
    zone + statusCategory + timeBucket + counts
~~~

Trước khi mapping, data engineer định gửi **full OrderEntity** vào analytics SaaS “để dùng dần”. DLP nhận diện contact nhưng chưa chắc ngăn được; APM còn chụp request body.

### 37.2. Requirement và data contract

| RequirementRef | Objective | Scope |
| --- | --- | --- |
| REQ-OWN-001 | Assigned tenant/resource reads only | Courier/support access |
| REQ-MIN-002 | Only needed status fields to partner | Status webhook |
| REQ-MIN-003 | Analytics gets aggregates, no raw contact | BI vendor |
| REQ-LABEL-004 | Sensitive labels follow source/derived | PDF/OCR/search |
| REQ-LOG-005 | No raw phone/tokens in logs | API/APM/DLP |
| REQ-RET-006 | Lifecycle per source and derived target | DB/BI/vendor |
| REQ-DEL-007 | Deletion/restriction propagates | Cache/search/Kafka/SaaS |
| REQ-DR-008 | Restore respects current decisions | DR restore |
| REQ-QA-009 | Nonprod uses synthetic data | CI/staging |

### 37.3. Control mapping table

| Req | Preventive | Detective/recovery | Evidence |
| --- | --- | --- | --- |
| OWN-001 | ABAC tenant+assignment; DB role | Cross-tenant alarm | A/B same orderRef test |
| MIN-002 | DTO/event field allowlist; gateway schema | Unknown field alert | Test sink body/key/header |
| MIN-003 | Aggregation view; no raw column grants | Query/export drift check | BI role cannot read phone |
| LABEL-004 | Metadata/lineage label mapping | Conflict scanner | PDF OCR/index tag checks |
| LOG-005 | Safe logger/header scrub | DLP scan/collector health | Synthetic marker absent |
| RET-006 | Retention/hold workflows | Target lifecycle audit | Per-copy evidence |
| DEL-007 | Current-decision replay gate | Async reconciliation | Deleted contact not rehydrated |
| DR-008 | Restore serving gate | Recovery drill | Restored API denies stale data |
| QA-009 | Synthetic fixture/provenance controls | Artifact/egress scan | No production seed/live sink |

### 37.4. Data graph và ranh giới

~~~mermaid
flowchart TD
    A[Customer and Shipment DB] --> B[Status API with ABAC]
    A --> C[Minimal event mapper]
    C --> D[Kafka status topic]
    D --> E[Partner status sink]
    A --> F[BI aggregate view]
    F --> G[Analytics SaaS]
    A --> H[Proof PDF/OCR]
    H --> I[Search/AI index]
    B --> J[Safe APM metadata]
    A --> K[Backup snapshot]
    L[Control catalog and owner decisions] --> B
    L --> C
    L --> F
    L --> H
    L --> K
    M[Current lifecycle decisions] --> K
~~~

### 37.5. Bộ fixture synthetic

~~~yaml
fixtureSetRef: SYN-STATUS-CTRL-MAP-V4
sourceDataUsed: false
tenants:
  - SYN-A
  - SYN-B
orders:
  - ref: SYN-A-ORDER-041
    localOrderRef: "041"
    tenantRef: SYN-A
    contactMarker: SYN-CONTACT-A
  - ref: SYN-B-ORDER-041
    localOrderRef: "041"
    tenantRef: SYN-B
    contactMarker: SYN-CONTACT-B
files:
  - SYN-RESTRICTED-PROOF-PDF
  - SYN-PDF-HIDDEN-TEXT
sinks:
  - TEST-PARTNER-HTTP-SINK
  - TEST-ANALYTICS-SINK
  - TEST-APM-LOG-SINK
  - TEST-BROKER
noLiveRecipients: true
~~~

Không dùng số phone thật, JWT production hoặc tài liệu khách hàng. Nếu test content DLP yêu cầu pattern có format, dùng **test marker theo rule/vendor test mode** và network isolation.

### 37.6. Một thay đổi gây drift

SDK V3 bật autocapture, gửi **deliveryNote** từ form state tới analytics SaaS; pipeline BI vẫn chỉ sinh aggregate. Bởi vậy control mapping **REQ-MIN-003 → BI view** PASS nhưng **SDK new egress path** UNMAPPED, và kết luận “analytics không nhận raw data” là sai.

Quy trình xử lý: phát hiện destination/field drift → containment SDK → mapping bổ sung collector/recipient → phê duyệt purpose/field scope → sửa cấu hình → synthetic network test → đối soát APM/vendor historical copies → cập nhật trạng thái có giới hạn.

### 37.7. Bảng kết quả giả định

~~~json
{
  "reviewRef": "SYN-STATUS-MAPPING-REVIEW-041",
  "policyVersion": "DATA-MIN-V5",
  "mappingResults": [
    {
      "mappingRef": "MAP-STATUS-PARTNER",
      "outcome": "VERIFIED_FOR_SCOPE"
    },
    {
      "mappingRef": "MAP-BI-AGGREGATION",
      "outcome": "VERIFIED_FOR_SCOPE"
    },
    {
      "mappingRef": "MAP-MOBILE-SDK-TRACKING",
      "outcome": "VERIFIED_AFTER_FIX"
    },
    {
      "mappingRef": "MAP-APM-HISTORICAL-COPIES",
      "outcome": "PARTIAL"
    },
    {
      "mappingRef": "MAP-VENDOR-ARCHIVE",
      "outcome": "UNKNOWN"
    },
    {
      "mappingRef": "MAP-RESTORE-DECISION-GATE",
      "outcome": "PENDING"
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Đây là **case giả định**: future new egress có thể đã được sửa, nhưng không tuyên bố **historical copies** đều sạch.

### 37.8. Câu hỏi thực hành

1. Vì sao encrypted DB không chứng minh raw contact không đến analytics vendor?
2. Một schema backwards-compatible thêm recipientPhone có cần data owner review không?
3. Vì sao RLS PASS ở DB không bảo đảm mobile SDK không leak?
4. Khi nào DLP detector PASS nhưng preventive objective FAIL?
5. Control mapping cần riêng cho Kafka key/header và DLQ không?
6. Một PDF visible redacted nhưng text layer còn marker cần rule gì?
7. Vì sao pseudonymous token có thể vẫn là subject-related data?
8. Ai phê duyệt purpose mới và ai kiểm tra actual bytes?
9. Đo coverage thế nào khi shadow recipient chưa catalog?
10. Khi nào old evidence sau SDK upgrade phải chuyển REVIEW_REQUIRED?
11. Nếu vendor chỉ trả 202, trạng thái nào đúng?
12. Vì sao một restore PASS về availability chưa là privacy-reconciled?
13. Exception có thể ACTIVE khi chưa có expiry theo policy bắt buộc không?
14. Làm sao tránh biến governance evidence thành kho raw PII?
15. Vì sao unit test policy không đủ để tuyên bố recipient sink bị chặn?
16. Một control orphan không gắn objective có tác hại gì?
17. Cách tìm unmapped requirement khác việc tìm mapped control thiếu implementation thế nào?
18. Nếu negative test wrong tenant FAIL, có thể giữ release với owner sign-off đơn giản không?

## 38. Ma trận kiểm thử end-to-end cho Control mapping

| Test scenario | Expected mapping/control result |
| --- | --- |
| Applicable requirement không có control objective | UNMAPPED_REQUIREMENT |
| Requirement có control nhưng không asset/path scope | REVIEW_REQUIRED |
| New API field không có owner/purpose | Block/review data collection |
| New Kafka consumer không có mapping | Inventory/coverage gap |
| Data owner assignment hết hạn | Review authority |
| Control catalog duplicate ID | Lint/reject ambiguous definitions |
| Control implementationRef thiếu | IMPLEMENTATION_MISSING |
| TestCaseRef tồn tại nhưng chưa chạy | PENDING_VERIFICATION |
| Evidence PASS nhưng khác implementationVersion | EVIDENCE_STALE/REVIEW_REQUIRED |
| Evidence đúng version nhưng wrong target | No claim for expected target |
| Evidence unit PASS nhưng E2E delivery FAIL | Operating effectiveness FAIL |
| Scanner unavailable nhưng result CLEAN | Error handling FAIL |
| Zero alerts khi collector offline | Coverage alarm, no all-clear |
| Public label nhưng nested token synthetic | Classification conflict review |
| Restricted label được copy sang PDF/CSV | Propagation/effective access check |
| User A request same local orderRef as B | Tenant isolation DENY |
| User B reuse requestRef of A | Unauthorized access DENY |
| Client sets tenantRef in JSON | Trusted tenant mapping required |
| Support role reads unrelated case | ABAC DENY |
| Export role can SELECT base phone | Least-privilege FAIL |
| ORM SELECT * after field addition | Field scope drift |
| Status API DTO contains recipientPhone | Contract FAIL |
| HTTP 4xx but gateway logged raw body | Telemetry control FAIL |
| Mobile SDK auto captures free text | Collection minimization FAIL |
| Mobile offline queue flushes old data after consent withdrawal | Current purpose gate required |
| Analytics SDK new destination | Recipient mapping REVIEW_REQUIRED |
| Session replay records input values | Mask/collection controls FAIL |
| Status webhook sends contact to denied sink | Egress enforcement FAIL |
| Gateway says BLOCK but test sink receives | Enforced block not verified |
| Unknown nested JSON property | Schema reject/review |
| Kafka key contains synthetic phone | Contract/key policy FAIL |
| Kafka DLQ holds raw rejected event | Copy/retention finding |
| CDC before/after sent to status consumer | Recipient scope FAIL |
| Replayed V1 event reintroduces deleted contact | Lifecycle/replay control FAIL |
| BI query aggregates zone counts | Minimal output check |
| BI role can access raw source table | Data access mapping gap |
| Small-cell analytics can infer person | Linkability review |
| Object storage public-read on Restricted PDF | Effective access FAIL |
| Signed URL revoked but old download exists | Copy target separate |
| PDF redaction visible but text layer has marker | Content validation FAIL |
| OCR index retains source text after deletion | Derived copy unresolved |
| AI tool retrieves unrelated tenant docs | Tool IAM/row scope FAIL |
| AI output safe but prompt contains raw phone | Input minimization FAIL |
| Prompt/completion logged in APM | Logging/privacy FAIL |
| Embedding labeled anonymous without assessment | Classification REVIEW_REQUIRED |
| SaaS vendor switches subprocessor | Recipient/contract review |
| Processor ACK accepted without verification | Target status PENDING/UNKNOWN |
| External OAuth grant revoked but still usable | Effective access FAIL |
| Backup snapshot lacks approved region/key restrictions | Backup control FAIL |
| Backup restore opens old data before reconciliation | Restore gate FAIL |
| Legal hold on invoice extended to marketing copies | Exception scope FAIL |
| Retention job deletes only primary row | Incomplete per-target scope |
| User DELETE request with wrong subject mapping | Identity/tenant control FAIL |
| Data subject export has B records | Field/row isolation FAIL |
| Response says all deleted while copies pending | Assurance reporting FAIL |
| Test fixtures use production PII | Test governance FAIL |
| Test SMTP sink forwards to real inbox | Sandbox egress FAIL |
| DLP alert contains raw matched text | Evidence minimization FAIL |
| Metrics labels include customer email | Monitoring control FAIL |
| Owner signs approval after delegation expiry | Authorization/SoD FAIL |
| Policy linter runs but runtime config never deployed | Implementation evidence missing |
| Two controls share same failing serializer | Common-mode assurance review |
| Risk accepted but no expiry per policy | Exception invalid |
| Exception expiry not restoring default restrictions | Policy enforcement FAIL |
| CI only checks schema syntax, not purpose | Control objective incomplete |
| Policy rollback re-enables legacy SDK | Rollback regression FAIL |
| A new derived data copy appears after 100% report | Denominator/coverage refresh |
| Source field classification changes | Downstream mapping review |
| All known tests PASS but vendor unknown | Overall PARTIAL/UNKNOWN |
| Historical vendor deletion only ACK | Do not assert universal erasure |

### 38.1. Given–When–Then: requirement không có effective control

~~~text
Given:
  - Requirement prohibits contact fields in status partner events
  - Catalog references a producer allowlist
  - Runtime producer version was upgraded
When:
  - An E2E synthetic event is sent
Then:
  - Additional contactMarker cannot reach denied recipient
  - If sink receives marker, effective control FAILS
  - Catalog APPROVED status does not override observation
~~~

### 38.2. Given–When–Then: evidence khác target

~~~text
Given:
  - ControlMapping target is TEST-STATUS-PARTNER
  - Evidence says PASS for TEST-SUPPORT-SAAS
When:
  - Coverage report calculates target effectiveness
Then:
  - It does not count the wrong-target PASS
  - Mapping remains REVIEW_REQUIRED/PENDING
  - The owner receives a test/evidence gap
~~~

### 38.3. Given–When–Then: unknown scanner coverage

~~~text
Given:
  - File scanner supports text-based PDF
  - An encrypted archive is submitted in lab
When:
  - Engine cannot inspect content
Then:
  - Result is SCAN_UNAVAILABLE, never CLEAN
  - Policy chooses BLOCK/REVIEW/QUARANTINE as approved
  - Coverage report marks unsupported format explicitly
~~~

### 38.4. Given–When–Then: deletion và restore

~~~text
Given:
  - Current ledger requires removal of synthetic contact
  - Primary DB disposition verified
  - Backup snapshot still contains older contact
When:
  - Snapshot is restored in isolated test environment
Then:
  - Current ledger is re-applied before serving
  - Unauthorized API read for old contact is denied
  - Historical backups/copies retain scoped lifecycle status
~~~

## 39. Checklist triển khai Control mapping

- **Requirements:** SourceRef, applicability/version và authorized interpretation.
- **Objectives:** Desired outcome và explicit pass criteria.
- **Assets:** Inventory có domain, fields, owners và copy targets.
- **Classification:** Data categories, labels, conflicts và propagation.
- **Purpose:** Collector/consumer có purposeRef; không thu thừa.
- **Scope:** Actor, tenant, record, field, operation, precision, frequency, time.
- **Recipients:** Internal/external vendors, projects, subprocessors, regions.
- **Threats:** Failure modes thực tế, cả human/config/SDK drift.
- **Control types:** Preventive, detective, corrective, recovery không bị nhầm.
- **Control IDs:** Stable identifiers, không raw PII.
- **Mapping records:** Many-to-many requirements/assets/controls/implementations.
- **Implementation:** Enforcement boundary cụ thể, config/runtime version.
- **Ownership:** Data owner, custodian, assurance owner, escalation.
- **Authority:** Role/delegation/required approvals có scope và expiry.
- **API:** Strict DTO/schema, nested fields, auth, no overfetch.
- **Database:** Actual service role, tenant predicates, SQL views/RLS.
- **SDK/mobile:** Autocapture, location precision, offline retry, egress.
- **Masking:** Output bytes, hidden content, mapping vault/linkability.
- **Encryption:** Key grants, decrypt paths, backups và recipient authorization.
- **Sharing:** Recipient-specific contract, actual test sink bytes.
- **Messaging:** Kafka key/header/body, CDC, DLQ, retry/replay.
- **Logs/DLP:** No raw tokens/PII in APM/alerts, scanner coverage.
- **AI/OCR:** Input context, tool permissions, derived indexes, provider logs.
- **Nonprod:** Synthetic fixtures, no live recipients, artifact cleanup.
- **Retention:** Scoped hold/exception and per-target disposition.
- **Data subject rights:** Identity, field/row scope, processor outcomes.
- **Backup/restore:** Current decision reconciliation trước serving.
- **Test oracle:** Independent expected results, negative cases.
- **Evidence:** Environment, target, method, version, time và limitations.
- **Coverage:** Report mapped/designed/deployed/verified separately.
- **Unknown:** Unscanned and unseen paths được ghi rõ, không mặc định PASS.
- **Gap:** Unmapped, orphan, stale, missing test và failed controls.
- **CI/CD:** Schema, SDK, vendor, policy, IAM, lifecycle changes trigger review.
- **Exceptions:** Risk, scope, expiry, authority, compensating controls.
- **Incidents:** Containment, actual copies, per-target re-test và owner.
- **Monitoring:** Coverage confidence, evidence freshness, drift/failed controls.
- **Retirement:** Revoke grants, dispose copies, retain minimal audit.
- **Closure:** VERIFIED chỉ với scope thực đã chứng minh.

## 40. Tổng kết

**Control mapping** là quá trình biến một yêu cầu bảo vệ dữ liệu thành **chuỗi liên kết có thể kiểm chứng**: yêu cầu/chính sách và mục đích → data asset, classification, field/record path và recipient → threat/risk → control objective → biện pháp và enforcement point → implementation version → test oracle → evidence/coverage → owner, exception và lifecycle review.

Trong mô-đun phân loại và tối thiểu hóa, mapping không thể dừng ở “PII được mã hóa” hoặc “DLP được bật”. Cần chứng minh **dữ liệu nào được thu, độ chi tiết nào thực sự cần, ai được đọc/chia sẻ, những bản sao nào tồn tại, retention và deletion hoạt động tới đâu, và những phép kiểm thử âm tính nào bắt được sai tenant hoặc egress thừa**. Mỗi control đóng vai trò khác nhau: preventive chặn trước boundary, detective quan sát, corrective xử lý, recovery bảo đảm khôi phục không mở lại dữ liệu đã bị hạn.

Một policy file, owner approval, CI PASS, scanner alert hay vendor ACK **không tự chứng minh mọi đường dữ liệu đã an toàn**. Khi mapping thiếu asset/recipient, test sai phiên bản, DLP không scan được file, legacy vendor copy chưa xác minh hoặc backup chưa thực hiện restore reconciliation, trạng thái phù hợp là **UNMAPPED, REVIEW_REQUIRED, PENDING, PARTIAL hoặc UNKNOWN**, kèm owner và bước tiếp theo. Control mapping tốt giúp governance trở thành hệ vận hành dựa vào **phạm vi và bằng chứng**, thay vì một bảng đánh dấu tuân thủ không thể kiểm chứng.









