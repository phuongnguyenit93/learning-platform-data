# Đã xác định purpose: Checklist production trước khi thu thập, xử lý và chia sẻ dữ liệu

> **Chương:** Checklist production  
> **Chủ đề:** Đã xác định purpose  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Đánh giá tiêu chí **“Đã xác định purpose”** như một **production release gate có bằng chứng**, không chỉ một ô checkbox trong ticket.
2. Viết purpose statement **cụ thể, tách biệt, hiểu được, kiểm thử được và có người chịu trách nhiệm** cho từng hoạt động xử lý dữ liệu.
3. Phân biệt **purpose, business objective, legal basis/điều kiện áp dụng, consent, technical capability, use case, feature và processing operation**.
4. Lập **purpose-to-asset/field/record/precision/frequency/recipient/retention matrix** và giải thích vì sao những dữ liệu khác không được xử lý mặc định.
5. Xác định **nguồn thẩm quyền cho purpose**, owner/steward/security/privacy/legal approvals và trạng thái khi thiếu/phát sinh xung đột.
6. Chuyển purpose đã duyệt thành **điểm thực thi kỹ thuật** tại frontend SDK, Spring Boot API, SQL/DB, Kafka, BI/AI, exports, SaaS và telemetry.
7. Định nghĩa **bằng chứng release** gồm contract version, actual emitted bytes, effective permission probes, synthetic negative tests và target/copy coverage.
8. Phân biệt việc có **mục đích hợp lệ ở source** với sự **tái sử dụng cho purpose mới hoặc chia sẻ cho recipient khác**; đánh giá thay đổi khi schema/SDK/vendor đổi.
9. Liên kết purpose với **classification, minimization, retention, restriction, data subject rights, delete, backup/restore và exception/hold**.
10. Thực hành **YAML policy-as-code, PostgreSQL catalog/decision ledger, Java 17 service authorization, JUnit tests và end-to-end release checks**.
11. Đề xuất tiêu chí **GO / CONDITIONAL / NO-GO**, owner của finding, deadline theo policy và residual UNKNOWN khi thiếu dữ liệu kiểm chứng.
12. Vận dụng **case study nền tảng giao vận đa tenant**, ma trận kiểm thử production và checklist ký duyệt release.

## 1. “Đã xác định purpose” có ý nghĩa gì khi lên production?

**Purpose** là mục đích cụ thể mà tổ chức định dùng dữ liệu cho một hoạt động xử lý. Một purpose đáng tin cậy phải trả lời **vì sao xử lý dữ liệu, để tạo ra kết quả nào, cho ai, trong bối cảnh nào và đến khi nào**, đủ rõ để data owner, kỹ sư, người kiểm thử và người chịu trách nhiệm về điều kiện áp dụng có thể đánh giá **data need, permitted operations và giới hạn**.

Trong checklist production, xác nhận **“Đã xác định purpose”** là kiểm tra rằng:

- Một hoặc nhiều purpose của feature/data flow đã được **mô tả rõ và gắn stable purposeRef/version**.
- Purpose có **business owner**, phạm vi dữ liệu và hoạt động xử lý được liệt kê.
- Những **điều kiện sử dụng/phê duyệt theo policy/pháp lý/hợp đồng** đã được rà soát bởi đúng vai trò.
- Mỗi field, dataset, dữ liệu dẫn xuất và recipient được **đối chiếu với purpose** thay vì đưa vào vì tiện.
- **Data collection, query, access, export, sharing, retention và lifecycle controls** áp dụng đúng purpose ở runtime.
- Có **test và evidence** để chứng minh claim trong scope của release.
- Có cơ chế **ngăn sử dụng ngoài purpose** và kích hoạt review khi use case thay đổi.

Một dòng tài liệu ghi **purpose=business_operation** hoặc “để cải thiện trải nghiệm” mà không biết data categories/recipient/output thường **chưa đạt** gate.

### 1.1. Tại sao kiểm tra purpose phải xảy ra trước release?

Sau production, dữ liệu thừa có thể lan vào **database, logs, APM, message queues, analytics, AI, SaaS, QA exports và backups**. Chặn new overcollection tại nguồn thường dễ kiểm soát hơn việc phải thu hồi historical copies từ nhiều bên sau khi phát hành.

### 1.2. “Đã ghi purpose” khác “đã chứng minh purpose”

Có description trên ticket là **DOCUMENTED**. Được owner và reviewers đánh giá là **APPROVED_FOR_SCOPE**. API/SDK/database thực thi đúng restriction là **IMPLEMENTED**. Test và runtime evidence chứng minh đúng trong scope là **VERIFIED_FOR_RELEASE**. Không gộp bốn trạng thái thành true.

### 1.3. Một release có thể có nhiều purposes

Một ứng dụng giao vận có thể xử lý contact để **giao đơn đang hoạt động**, status để **tra cứu đơn**, aggregates để **phân tích tỷ lệ trễ**, và record category riêng để **bảo toàn bằng chứng theo chính sách áp dụng**. Mỗi purpose cần **scope và rules riêng**; không lấy “vận hành giao hàng” làm một super-purpose bao trùm mọi dữ liệu.

### 1.4. Không mặc định có cùng luật, deadline hay vai trò trên mọi tổ chức

Mục đích và điều kiện được phép xử lý phải được xác nhận theo **jurisdiction, organization role, luật/hợp đồng/chính sách có hiệu lực và data category**. Tài liệu này đưa **production engineering checklist**, không khẳng định một legal basis, consent form, retention period hay deadline cụ thể áp dụng cho mọi hệ thống.

## 2. Acceptance criteria của production gate

Release reviewer cần thấy **artifacts có thể tra cứu**, chứ không chỉ người phụ trách nói “purpose đã rõ”. Bảng sau là gate mẫu cần điều chỉnh theo risk policy của tổ chức.

| Check | Câu hỏi nghiệm thu | Evidence kỳ vọng | Nếu thiếu |
| --- | --- | --- | --- |
| P-01. Purpose identity | Có purposeRef và version? | Catalog entry/decisionRef | REVIEW |
| P-02. Specificity | Có đầu ra, actor, context, giới hạn rõ? | Statement được duyệt | NO-GO cho new processing |
| P-03. Owner | Có owner quyết định purpose? | Current owner assignment | REVIEW/ESCALATE |
| P-04. Applicability | Có đánh giá rule/authority cần thiết? | Policy/legal/privacy reviewRef | NO-GO nếu phụ thuộc bắt buộc |
| P-05. Data necessity | Mỗi field/copy có lý do? | Field-purpose matrix | Không thu field chưa duyệt |
| P-06. Scope | Tenant/subject/record/action/precision? | Data contract và negative tests | NO-GO khi risk cao |
| P-07. Recipients | Internal/external users, apps, vendor? | Recipient contract/data flow | Chặn destination unknown |
| P-08. Source control | SDK/form/API chỉ thu đúng fields? | Actual emitted-payload tests | FAILED |
| P-09. Access | Purpose/role/tenant controls có hiệu lực? | ABAC/DB probes | FAILED |
| P-10. Derived flows | Logs, events, search, BI/AI/copies mapped? | Lineage target list | PARTIAL/REVIEW |
| P-11. Retention | End event/retention/hold theo purpose? | PolicyRef và disposal design | REVIEW/NO-GO tùy rule |
| P-12. Subject rights | Access/correct/restrict/delete impact? | Target plan and tests | REVIEW |
| P-13. Verification | Effective tests đúng version/scope? | CI/E2E evidence | NOT_VERIFIED |
| P-14. Monitoring | Có drift alerts và owner review trigger? | Runtime monitoring plan | REVIEW |
| P-15. Change control | New purpose/field/vendor có gate? | Schema/SDK/recipient checks | REVIEW |
| P-16. Release decision | GO/NO-GO có owner và giới hạn? | Signed metadata-only review | Không tự GO |

### 2.1. Không phải ô nào cũng áp cùng mức severity

Việc thiếu purpose cho **sensitive data truyền sang vendor mới** có thể là NO-GO. Thiếu mô tả của một metric tổng hợp nội bộ có thể cần review theo policy. Tuy nhiên, không được **tự hạ severity** để bỏ qua requirement hoặc quyền phê duyệt bắt buộc.

### 2.2. Không có evidence không được tô xanh

Nếu source API đã PASS nhưng mobile SDK egress hoặc vendor retention chưa được test, release state có thể là **PARTIAL/NOT_VERIFIED** và cần quyết định có thẩm quyền về **exposure, mitigation và rollout scope**. Không dùng “có test trong backlog” như bằng chứng PASS.

### 2.3. Tách design sign-off và operating sign-off

Một data owner có thể chấp thuận purpose/field scope; kỹ thuật chứng minh implementation; QA/security kiểm thử hiệu lực; privacy/legal/records kiểm tra điều kiện chuyên biệt. Một tên trong ticket không tự thay thế mọi mắt xích.

## 3. Mẫu viết purpose statement đủ cụ thể

Một statement dùng được để triển khai production nên mô tả **hành động xử lý, đối tượng dữ liệu, đầu ra nghiệp vụ, đối tượng được hưởng, giới hạn và end condition**, không chỉ tính từ mơ hồ.

### 3.1. Mẫu gợi ý

~~~text
Mục đích:
  [Động từ xử lý] [loại dữ liệu/đối tượng]
  để [đầu ra chức năng/obligation có thể chứng minh]
  phục vụ [actor/subject/customer segment được xác định]
  trong [bối cảnh giao dịch/quan hệ/feature],
  với [field/row/precision/time scope tối thiểu],
  bởi [service/team/recipient có thẩm quyền].
Điều kiện kết thúc hoặc review:
  [lifecycle event hoặc policy reference].
Không bao gồm:
  [purpose/recipient/operation bị loại trừ].
Owner và rule applicability:
  [ownerRef, authority/policy decisionRef].
~~~

### 3.2. Các ví dụ yếu và có thể nghiệm thu

| Purpose mơ hồ | Purpose cụ thể hơn |
| --- | --- |
| Cải thiện trải nghiệm | Trả trạng thái và ETA theo đơn đã được customer xác thực |
| Phục vụ kinh doanh | Đồng bộ trạng thái đã giao tới partner được giao quản lý shipment |
| Làm phân tích | Tính tỷ lệ giao trễ theo regionZone/timeBucket từ aggregate được duyệt |
| Chống gian lận | Đánh giá một tập event/indicator có định nghĩa cho case review được phê duyệt |
| Debug vận hành | Ghi event type, errorCode, traceRef để chẩn đoán lỗi status API |
| Tối ưu AI | Đánh giá mô hình trên bộ synthetic route scenarios để đo accuracy đã định |
| Lưu compliance | Bảo toàn nhóm transaction evidence theo retention policy/hold có thẩm quyền |

Đây là **purpose statements mẫu**, không phải xác nhận tính hợp pháp của xử lý trong một tình huống thực. Cần kiểm tra applicability, categories, actual necessity và quyền liên quan.

### 3.3. “Why” phải gắn được vào “What”

Nếu purpose nói “gửi trạng thái đơn”, nhưng data contract cho phép **recipientPhone, paymentToken và fullDeliveryNote**, purpose không biện minh cho tất cả fields. Cần mapping **purpose-to-field** và kiểm chứng hoạt động.

### 3.4. Tiêu chí phân biệt hai purposes

Tách riêng khi **đầu ra, actor/recipient, categories, điều kiện áp dụng, retention hoặc rights** khác đáng kể. Ví dụ **operational status lookup** và **marketing profiling** không nên chia một purposeRef vì cùng đọc bảng Customer.

## 4. Purpose không đồng nghĩa legal basis, consent hoặc chức năng kỹ thuật

Một trong các lỗi production phổ biến là lưu một trường purpose="consent" hoặc purpose="legitimate_interest", rồi coi đã mô tả mục đích. Cần tách các khái niệm.

| Khái niệm | Trả lời | Ví dụ |
| --- | --- | --- |
| Purpose | Vì sao và để làm gì? | Cung cấp trạng thái đơn cho người có quyền |
| Business goal | Giá trị kỳ vọng | Giảm yêu cầu hỗ trợ về tiến độ |
| Processing activity | Hành động lên dữ liệu | Collect, store, query, export, aggregate |
| Legal basis/applicability | Điều kiện pháp lý có thể cho phép xử lý | Do authority có thẩm quyền xác nhận |
| Consent/preference | Một cơ chế/ý chí của chủ thể khi áp dụng | Status và scope có version |
| Technical feature | Cách phần mềm hoạt động | Spring REST handler, Kafka consumer |
| Security control | Cách giảm rủi ro | ABAC, projection, KMS, DLP |
| Data owner decision | Ai xác nhận purpose và necessity? | DecisionRef theo domain |
| Retention policy | Giữ đến khi nào vì điều gì? | Trigger+exception được phê duyệt |
| Disclosure notice | Thông tin cung cấp tới chủ thể theo rule | Version/language/channel phù hợp |

### 4.1. Có consent không tự cho mọi purpose

Một sự đồng ý cho **nhận một loại thông tin cụ thể** không tự mở quyền **training AI, quảng cáo, định vị liên tục hoặc chia sẻ mọi provider**. Kiểm tra **scope, granularity, validity, withdrawal/changes và actual applicable rules**.

### 4.2. Có mục đích cụ thể không tự hợp pháp

Purpose cụ thể là điều kiện cần cho review, nhưng **không tự đủ** nếu policy/contract/law yêu cầu các điều kiện khác. Tổ chức cần các vai trò có thẩm quyền làm rõ **applicability, allowed operations, restrictions và notices**.

### 4.3. Role “internal” không phải purpose

Một nhân viên có role Support có thể chỉ được đọc dữ liệu trong **case được phân công**. “Internal access” không giải thích vì sao dùng dữ liệu, không thay subject/tenant/record scope.

### 4.4. Không lẫn bảo mật với mục đích sử dụng

Encrypt dữ liệu giúp giảm disclosure risk, nhưng không làm data tự trở nên **necessary**. Dữ liệu được mã hóa gửi cho vendor ngoài approved purpose vẫn có thể là processing không được duyệt.

## 5. Purpose catalog: Tạo nguồn xác thực trước khi code phụ thuộc nó

Một production platform cần **nguồn quản trị purpose đã được duyệt**; UI checkbox không đủ nếu service/SDK không sử dụng cùng semantics.

### 5.1. Thuộc tính nên có

| Thuộc tính | Nội dung |
| --- | --- |
| purposeRef | Stable identifier, không chứa raw PII |
| purposeVersion | Phiên bản semantics/conditions |
| statement | Purpose cụ thể dễ hiểu |
| processingActivities | Collect/read/transform/export/... |
| businessOutput | Feature, report, obligation |
| subjectsCategories | Những đối tượng dữ liệu liên quan |
| assetRefs | Sources, files, events, derived data |
| allowedFieldSetRefs | Fields/nested paths, precision |
| rowScopeRef | Tenant/assignment/case/time window |
| recipientRefs | Services, roles, vendors, projects |
| collectionPointRefs | Form/SDK/API/ingest |
| category/classificationRefs | Sensitivity mapping |
| requiredReviewRefs | Security/privacy/legal/records approval theo risk |
| applicabilityDecisionRef | Căn cứ/rules được thẩm định khi cần |
| ownerAssignmentRef | Người có authority |
| dataContractVersionRefs | DTO/SQL/event/API/SDK schema |
| retentionPolicyRef | Start/end/hold decisions |
| lifecycleOperationRefs | Restrict/correct/dispose/restore |
| effectiveFrom/expiresAt | Effective scope hoặc review policy |
| status | PROPOSED/APPROVED/SUSPENDED/RETIRED |
| evidenceIndexRef | Tests và operating outcomes |
| changeTriggers | New field/vendor/purpose/source/AI tool... |

### 5.2. Một purposeRef không nên bị tái sử dụng với nghĩa mới

Nếu purposeRef **shipment_status_sync** được đổi nghĩa để bao gồm **marketing personalization**, consumers cũ sẽ thực thi grants sai. Semantic change cần **version mới/explicit migration và reassessment**, không sửa label rồi coi mọi old approval vẫn hợp lệ.

### 5.3. Catalog không chứa raw customer data

Purpose catalog chỉ cần **category, field paths, safe references, policy version, owner, review/evidence pointers**. Đưa raw phone, addresses, identity document scans hoặc unredacted prompts vào catalog tạo một bản sao PII khác.

### 5.4. APPROVED purpose không tự là authorization cho actor

Một catalog entry cho phép **giao hàng dùng contact** không nghĩa bất kỳ partner nào khai purposeRef đó đều đọc được contact. Current **identity, assignment, row/tenant/resource mapping và allowed action** phải được kiểm tra riêng.

## 6. Mô hình purpose-to-processing-activity

Một mục đích có thể dẫn tới nhiều hoạt động xử lý, mỗi hoạt động cần **boundary và control** riêng. Nếu chỉ review dữ liệu ở database, bỏ qua egress và derived copies.

### 6.1. Activity matrix

| Activity | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| COLLECT | Thu fields nào và từ đâu? | Schema/form/SDK egress |
| VALIDATE | Có chạm/lưu raw invalid input? | Gateway/error-path test |
| STORE | Lưu raw hay transformed, ở đâu? | DB/object schema and ACL |
| READ | Ai có quyền đọc field/record nào? | Authz/row scope probes |
| UPDATE | Ai có quyền sửa và đồng bộ derived? | Versioned correction tests |
| AGGREGATE | Có giữ direct IDs/low-cardinality groups? | BI query and inference review |
| SHARE | Gửi tới recipient/project nào? | Contract and actual sink bytes |
| LOG | Audit/monitoring cần metadata nào? | Telemetry capture test |
| INFER/AI | Prompt/tool/provider có nhận raw data? | Retrieval/context boundary tests |
| RESTRICT | Purpose nào ngừng được dùng? | Effective denied purpose test |
| DELETE | Target nào phải xử lý khi end? | Per-target evidence |
| BACKUP/RESTORE | Old data có hồi sinh không? | Current-decision restore gate |

### 6.2. Mỗi operation có thể cần restrictions khác nhau

READ một trường đã được masking không tự cho phép **EXPORT, BULK_READ, SHARE_EXTERNAL hoặc AI_TRAIN**. Purpose mapping phải có **operation** và **recipient** để policy không biến một allow decision thành super-access.

### 6.3. Bản sao ngoài use case ban đầu phải được ghi nhận

API status có thể tạo **request logs, errors, Kafka event, search index, BI extract và vendor webhook**. Một purpose được xác định đúng ở API nhưng secondary logging giữ raw request cho “debug sau” là **một processing path cần review riêng**.

### 6.4. Error path cũng là activity

Khi parse JSON lỗi, gateway hoặc framework có thể log body. Một test HTTP 400 chưa chứng minh không thu dữ liệu thừa; cần kiểm tra **pre-validation collection and downstream telemetry**.

## 7. Trọng tâm gate: Mapping purpose-to-field và necessity

Một statement chuẩn vẫn không đủ nếu chưa chỉ rõ **mỗi field hoặc loại dữ liệu phục vụ mục đích đó như thế nào**. Đây là điểm kết nối trực tiếp với data minimization.

### 7.1. Mẫu decision matrix cho giao vận

| Field | Courier giao đơn đang active | Customer status lookup | Status partner | BI on-time analytics |
| --- | --- | --- | --- | --- |
| partnerShipmentRef | Có thể cần | Theo authorized scope | Có | Không raw nếu aggregate |
| shipmentStatus | Có | Có | Có | Aggregate/category |
| occurredAt | Có thể | Có thể | Có | Time bucket |
| recipientPhone | Theo assignment/task | Không mặc định | Không | Không |
| deliveryAddress | Theo assignment/task | Không mặc định | Không | Không |
| recipientName | Có thể cần | Không mặc định | Không | Không |
| deliveryNote free-text | Chỉ task được duyệt | Không | Không | Không |
| exactGPS | Chỉ có approved operational purpose | Không | Không | Không mặc định |
| regionZone | Có thể | Có thể | Có thể | Có |
| proofDocument bytes | Restricted evidence task | Không trực tiếp | Không | Không |
| JWT/credential | Auth boundary | Auth boundary | Auth boundary | Không bao giờ data field |
| tenantRef | Trusted auth context | Trusted resource scope | Recipient scoping | Không làm public identifier |

Bảng là **ví dụ nghiệp vụ giả định**, không xác nhận requirements của mọi doanh nghiệp giao vận. Owner phải review **classification, applicable rules, accepted precision và data source** theo service thực.

### 7.2. Evidence “field cần thiết”

Một dòng field-purpose matrix nên có **business requirementRef, output dependency, alternative đánh giá, expected record/precision/frequency và reviewer decision**. Không cần copy production records vào ticket để chứng minh.

### 7.3. “Hiện đang dùng” khác “cần dùng”

Một report SELECT recipientPhone vì query viết SELECT * không biến phone thành necessary. Ngược lại một trường ít được truy cập có thể liên quan **dispute/legal evidence được phê duyệt**; activity metrics chỉ là signal, không thay retention decision.

### 7.4. Chọn mức dữ liệu nhỏ hơn trước khi mã hóa/masking

Nếu dashboard chỉ cần **zone và status counts**, tốt hơn không đưa raw address/phone vào BI. Encryption, tokenization, pseudonymization và masking có giá trị trong đúng trường hợp nhưng **không tự biện minh cho collection thừa**.

## 8. Purpose scope phải bao phủ row, precision, frequency, thời gian và copies

**Tối thiểu hóa** không chỉ là số cột. Một field có thể cần cho đúng purpose nhưng **quá nhiều rows hoặc quá chính xác** so với đầu ra.

| Dimension | Ví dụ đúng scope | Failure mode |
| --- | --- | --- |
| Row/subject | Chỉ đơn được phân công | Service lấy mọi tenant |
| Precision | RegionZone cho analytics | Exact GPS mọi giây |
| Frequency | On-change status event | Continuous full profile snapshot |
| History window | TimeBucket theo approved report | Raw history vô hạn |
| Access operation | Read current status | Bulk export entire account |
| Recipient | Assigned courier/approved partner | Mọi SaaS connector |
| Derived copy | Approved aggregate dataset | Full CDC raw lake vô chủ |
| Retention | Purpose end + approved policy | Giữ cho “có thể dùng sau” |
| Evidence | Category/result/version | Full contact record ở CI logs |

### 8.1. Test dữ liệu cùng local ID khác tenant

Sử dụng **SYN-TENANT-A** và **SYN-TENANT-B** cùng localOrderRef để xác minh authorization không tin ID client hoặc chỉ lọc theo orderRef. Purpose “tra cứu trạng thái đơn của mình” chưa đủ nếu subject resolution trả sai tenant.

### 8.2. Lựa chọn nguồn dữ liệu với privacy impact thấp

Có thể dùng **precomputed status projection** thay full OrderEntity; **aggregate query** thay raw ETL; **current-on-demand retrieval** thay tích trữ lâu dài. Cần đánh giá performance/availability, nhưng không biến optimization thành quyền thu thêm mặc định.

### 8.3. Kiểm chứng ở những nơi user không nhìn thấy

UI hiển thị masked phone không chứng minh API/network/SDK/warehouse không nhận raw phone. Kiểm thử phải quan sát **actual data boundaries and copies**, không chỉ màn hình.

### 8.4. Purpose của security monitoring cũng cần scope

Audit/incident controls có mục đích chính đáng nhưng **không nhất thiết cần raw request body hoặc Authorization header**. Test safe metadata, retention và restricted forensic exceptions.

## 9. Purpose-to-recipient: Ai thực sự nhận và dùng dữ liệu?

Một purpose nói đúng business outcome nhưng không nêu **recipient và onward processors** có thể cho phép dữ liệu đi sai chỗ. Production checklist cần phân biệt **source owner, internal consumer owner, external processor/vendor, audience và actual destination account/project**.

### 9.1. Recipient-specific mapping

| Thuộc tính | Yêu cầu tối thiểu |
| --- | --- |
| purposeRef | Mục đích được phê duyệt |
| sourceAssetRef | Dữ liệu nguồn và classification |
| recipientRef | Actor/service/vendor/account/project cụ thể |
| transferOperation | Read, webhook, export, async topic, tool call |
| fieldContractRef | Trường/nested paths được phép |
| rowScopeRef | Tenants, assignments, cases, time range |
| recipientPurposeRef | Mục đích thực sự của consumer |
| contractualRoleRef | Vai trò/điều kiện xử lý được thẩm định |
| region/processorRefs | Vị trí/subprocessor khi có ý nghĩa |
| retentionPolicyRef | Lifecycle ở phía nhận |
| onwardTransferRules | Có thể chuyển tiếp không, điều kiện gì |
| evidenceRefs | Network/payload/ACL/processor checks |
| reviewTriggers | New recipient/project/field/purpose |

### 9.2. Internal không đồng nghĩa được dùng chung

Một dataset nằm trong cùng doanh nghiệp vẫn có thể được dùng cho **marketing profiling, AI training hoặc incident forensics** khác mục đích thu thập. Internal service cần **approved consumer purpose và least-privilege data contract**, không đơn giản “đã có quyền trong VPC”.

### 9.3. Vendor contract khác technical field authorization

Một hợp đồng xử lý dữ liệu có thể ràng buộc cách sử dụng, nhưng không biến mọi field thành cần thiết. API/webhook phải gửi **đúng fields được phê duyệt và đúng recipient account**. Test **actual payload bytes, nested metadata, Kafka key/header, query params, error logs và retries**.

### 9.4. Đường chuyển tiếp làm purpose scope thay đổi

Nếu SaaS SDK bật session replay hoặc gửi telemetry tới subprocessor mới, data flow có thể mở rộng ngoài approved purpose. New destination/region/subprocessor là **review trigger**, không tự dùng lại approval chỉ vì endpoint chính không đổi.

### 9.5. Offboarding không xóa historical copies

Revoke OAuth grant hoặc ngắt partner chỉ ngăn access tương lai. Export/download đã phát, caches và processor archives có thể còn. Production checklist phải xác định **retention/disposition responsibility và evidence giới hạn**, không hứa xóa tuyệt đối khi chưa có chứng cứ.

## 10. Tái sử dụng purpose: Khi nào cần đánh giá lại?

Việc data hiện có sẵn không chứng minh purpose mới được phép. **Purpose compatibility** cần được đánh giá theo chính sách và điều kiện áp dụng trước khi dùng lại, thay vì đặt tên mới cho cùng raw dataset rồi xem như không thay đổi gì.

### 10.1. Các dấu hiệu thay đổi purpose

- Status event ban đầu chỉ phục vụ courier, nay dùng **marketing personalization**.
- CRM customer profile chuyển sang **LLM fine-tuning hoặc embeddings**.
- Log lỗi vận hành chuyển sang **behavioral analytics**.
- Invoice evidence được sao vào **general support knowledge base**.
- Location cần tính ETA chuyển thành **tracking liên tục**.
- Analytics aggregate chuyển thành **individual risk score**.
- Vendor fulfillment đổi thành **ad measurement processor**.
- Internal report chuyển thành **public dashboard hoặc downloadable CSV**.
- Data được giữ sau khi feature ngừng hoạt động để “có thể làm AI sau”.

### 10.2. Checklist trước khi tái sử dụng

1. **Purpose mới có khác output/recipient/action/data category không?**
2. Rule applicability và các điều kiện được phê duyệt **có cho phép việc dùng lại** không?
3. Có thể dùng **aggregate, synthetic hoặc ít fields hơn** không?
4. Dữ liệu đã thu trước đó có đúng phạm vi được phép dùng cho purpose mới không?
5. Có **notice/choice/consent/contract updates** nào cần thiết theo rule?
6. Classification/sensitivity, re-identification và risks có thay đổi không?
7. Có thêm vendor, region, model provider hoặc human audience không?
8. Retention/subject rights/holds có cần decision mới không?
9. Có test nào chứng minh **new purpose boundary** và không có bypass?
10. Ai có thẩm quyền **approve/reject/hold**, decisionRef nào ghi nhận?

### 10.3. Đừng đổi purpose string tại client rồi xem là hợp lệ

Nếu một API cho client truyền purposeRef=marketing mà backend chỉ kiểm tra có chuỗi khác rỗng, attacker hoặc consumer có thể tự cấp purpose. Cần **trusted purpose catalog, actor/recipient grants, allowed operations, asset and record scope, policy version**.

### 10.4. Migration và dual-use

Một service có thể vừa phục vụ old và new purposes trong transition. Thiết kế **separate contracts/grants/logs và rollout flags**, không mở toàn bộ data theo union của hai purposes cho mọi client. Test new feature OFF vẫn không thu mới.

### 10.5. Purpose retirement

Khi purpose kết thúc, dữ liệu có thể cần **delete, restrict, preserve scoped evidence hoặc chuyển sang approved new purpose** theo điều kiện áp dụng. Không tự kéo dài old purposeRef để tránh lifecycle xử lý.

## 11. Classification gắn purpose, nhưng không được thay purpose

Sensitivity labels hỗ trợ lựa chọn controls, trong khi purpose xác định **vì sao và bao nhiêu dữ liệu cần dùng**. Một field Internal có thể vẫn thừa, còn Restricted field có thể cần trong **operation được ủy quyền và có safeguards**.

### 11.1. Purpose-classification matrix

| Data category | Purpose ví dụ | Điều cần đánh giá |
| --- | --- | --- |
| Personal contact | Assigned delivery | Assignment/tenant scope, masking, expiry |
| Exact location | Active route guidance | Necessity, precision/frequency, recipient |
| Status event | Customer/partner lookup | Field/row scope, integration contract |
| Payment/financial evidence | Approved settlement/records | Separate purpose and retention holds |
| Identity proof | Step-up verification when necessary | Avoid excess collection/storage |
| Support free-text | Active customer support case | Sensitive content/third-party data |
| Security audit metadata | Investigating a bounded incident | Restricted purpose/retention |
| Synthetic test fixtures | Contract and security regression | Provenance, no live recipients |
| OCR/vector embedding | Approved search/retrieval | Derived classification and deletion |
| Raw SQL debug output | Incident troubleshooting exception | Approval, restricted access, cleanup |

### 11.2. Unknown label hoặc unknown purpose

Không suy unknown/unclassified = Public; không suy scanner không tìm match = dữ liệu vô hại. Production gate nên **restrict/review theo policy**, nhất là trước external egress và khi new nested fields xuất hiện.

### 11.3. Data derivatives cần kế thừa bối cảnh

Một PDF proof được OCR và chunked thành vector store có thể giữ data subject linkage. Purpose của **indexing, retrieval và model/provider access** phải được ghi trong lineage. Bản gốc được duyệt lưu không tự làm mọi derived copy hợp lệ.

### 11.4. Purpose conflict với label-based controls

Nếu purpose được duyệt nhưng classification/taxonomy yêu cầu controls chưa triển khai, **APPROVED_PURPOSE không override classification**. Cần reconciliation theo owners và required security/privacy approvals.

### 11.5. Thay đổi nhãn kích hoạt review

Khi một trường hoặc dataset đổi từ Internal sang Restricted, phải đánh giá lại **SDK events, API DTOs, column grants, logs, exports, processors, backup ACL và AI retrieval** đang áp dụng purpose đó.

## 12. Frontend form, mobile SDK và collection tại nguồn

Một backend strict DTO không ngăn **browser/mobile SDK thu raw form state, device IDs hoặc GPS** trước khi server nhận request. Production checklist phải xem **collection point thực**.

### 12.1. Các test trường hợp thường gặp

| Collector | Purpose phải làm rõ | Test hiệu lực |
| --- | --- | --- |
| Checkout form | Từng field cho fulfillment | Field necessity and optionality |
| Courier GPS | Route/ETA task được duyệt | Precision, rate, start/stop boundaries |
| Analytics SDK | Event/metric outcome cụ thể | Exact emitted body/headers/destination |
| Session replay | Necessity for troubleshooting | Input masking/not collected and retention |
| Crash reporter | Debugging reliability | No contact/credential in crash uploads |
| Browser tag | Allowed events/consumers | New third-party destination denied |
| Offline mobile queue | Time-bounded work and current policy | Stale events not flushed after changes |
| Device telemetry | Technical diagnostics | Avoid persistent linkable identifiers |
| Photo upload | Proof of delivery task | Metadata/EXIF/category review |
| Customer support widget | Case resolution | No broad contact-autosync without need |

### 12.2. “Optional field” có thể vẫn là overcollection

Một field optional nhưng UI mặc định bật, SDK tự capture hoặc client được khuyến khích nhập thì **vẫn là collection**. Cần xem actual events và user experience, không chỉ database nullable column.

### 12.3. Chặn trước egress

Nếu purpose analytics cần latencyBucket, SDK nên **chỉ tạo event với screenRef/latencyBand được duyệt**, không gửi raw input rồi hy vọng vendor bỏ. Test bằng fake sensitive marker và isolated sink.

### 12.4. Remote config và dependency upgrade

Production config có thể bật session replay hoặc autocapture qua remote flags khác staging. Evidence ghi **SDK version, remote config version, environment, feature flags, destination và observation window**. Change gate phải kiểm tra upgrade và rollback.

### 12.5. Offline replay với purpose đã thay đổi

Một client giữ event cũ trong queue rồi gửi sau khi user withdrawal/restriction hoặc shipment assignment kết thúc phải được **current policy check** ở sending/ingestion boundaries. Event timestamp/old purpose string không tự là authority.

## 13. Spring Boot API: Binding purpose với resource authorization

API xử lý theo purpose cần **trusted identity + current purpose policy + resource/tenant authorization + minimal data projection**. Một request chứa purposeRef do client điền không tạo quyền.

### 13.1. Anti-pattern thường thấy

~~~java
// Ví dụ anti-pattern: KHÔNG dùng cho production.
@GetMapping("/orders/{orderId}")
public OrderEntity getOrder(
        @PathVariable String orderId,
        @RequestParam String purpose) {
    // purpose được nhận nhưng không kiểm tra quyền.
    return orderRepository.findById(orderId).orElseThrow();
}
~~~

Một endpoint trả full OrderEntity vì client khai purpose="status" là sai ranh giới. Nó có thể làm rò **phone, address, payment, support notes và field mới sau schema migration**.

### 13.2. Contract khả kiểm

~~~text
Authenticated principal
  -> Trusted tenant and resource membership
  -> Purpose assignment and applicability check
  -> Operation authorization
  -> Field/row/precision projection
  -> Typed DTO/outbound serializer
  -> Restricted telemetry
  -> Recipient-specific sink
~~~

### 13.3. Điểm kiểm soát bắt buộc

- Source identity không được là **role string từ request body**.
- PurposeRef phải có **registry + version + role/recipient constraints**.
- Resource tenant/case/assignment phải lấy từ **trusted source**, không direct client claim.
- Query **minimum columns/rows**, không SELECT * mặc định.
- DTO tách khỏi persistence entity; nested object/unknown keys cần kiểm tra.
- Error handling không log raw request body hoặc SQL bind PII.
- Exports/files/streams phải dùng **same authorization semantics**.
- New operation BULK_EXPORT không được tự thừa kế READ_VIEW.
- Retry/queue callbacks cần recheck **current state**.
- Có negative tests wrong tenant, wrong purpose, expired grant, old link.

### 13.4. API schema pass không phải purpose pass

OpenAPI/JSON Schema có thể đảm bảo shape nhưng không biết **user A có quyền order B** hoặc analytics consumer có legitimate use. Cần **business policy và effective authorization tests**.

### 13.5. Khi thiếu purpose hay policy service unavailable

Không tự default purpose="generic_business" hoặc ALLOW mọi data. Risk policy có thể chọn **deny, restrict, defer hoặc safe degraded mode**, có escalation rõ. Production checklist phải xác định behavior khi dependency lỗi.

## 14. SQL/database: Chứng minh purpose tối thiểu hóa tại data access

Một database có thể đáp ứng các feature khác nhau, nhưng việc cấp quyền SELECT toàn bảng cho mọi workload khiến purpose-bound data use chỉ còn là ý định.

### 14.1. Ma trận data access

| Workload/purpose | Query/view dự kiến | Không nên được |
| --- | --- | --- |
| Customer status lookup | Status+authorized opaque reference | Unrelated tenant contacts |
| Assigned courier delivery | Active case contact/address projection | Historical bulk customer export |
| Partner status sync | Status-only projection | Payment/contact/free text |
| Analytics reporting | Aggregate zone/time bucket | Raw phone, raw exactGPS |
| Support ticket | Assigned case scoped view | All customer profiles |
| Financial evidence review | Restricted approved record view | Marketing use |
| Incident forensics | Approved restricted evidence | Unbounded raw query by default |

### 14.2. Practical SQL projection

~~~sql
-- Ví dụ minh họa, tham số lấy từ trusted authorization context.
SELECT partner_shipment_ref, delivery_status, status_updated_at
FROM shipment_status_view
WHERE tenant_ref = :verified_tenant_ref
  AND partner_ref = :authenticated_partner_ref
  AND assignment_state = 'ACTIVE'
  AND shipment_ref = :verified_shipment_ref;
~~~

**:verified_tenant_ref** và **:verified_shipment_ref** phải từ trusted auth/resource lookup; nếu truyền thẳng từ client thì predicate chưa đủ bảo vệ.

### 14.3. Database role còn quan trọng

Một query ít field nhưng workload role vẫn có SELECT trên raw customer_table có thể bị bypass qua path khác. Test **effective DB role/column/view privileges, RLS/session context, connection pool reuse và bulk export**.

### 14.4. Purpose catalog không cần trở thành SQL comment

Một SQL comment /* purpose=status */ không cấp quyền hoặc chặn việc tái sử dụng. Purpose binding phải có **authenticated workload/authorization decision + tested query/view/roles**.

### 14.5. DB optimization không hợp thức hóa overfetch

Nếu ORM eager-load CustomerEntity để render một status field, đây là **excess read**, ngay cả khi response được redacted. Review **query execution/read sets** và cân nhắc source projection, index hoặc prepared view.

## 15. Kafka, CDC, webhooks và async purpose drift

Dữ liệu phát qua broker có thể đến **nhiều consumers với purposes khác nhau**, gồm retry, DLQ, replay, mirrors và BI sinks. Producer không nên dùng một “universal customer event” nếu các consumers cần ít dữ liệu hơn.

### 15.1. Purpose-bound status event

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "partnerShipmentRef": "SYN-PARTNER-SHIPMENT-041",
  "status": "IN_TRANSIT",
  "occurredAt": "2026-11-30T09:00:00Z",
  "schemaVersion": "STATUS-V2"
}
~~~

Event này **không chứa recipientPhone, fullDeliveryNote, exactGPS, identity proof hoặc raw authorization tokens**. Đây là ví dụ hư cấu; bản thân event vẫn có thể linkable và cần đúng controls.

### 15.2. Broker-specific checks

- Payload, **key, header** đều có field contract.
- Topic role/ACL chặn subscriber không có purpose/grant.
- Consumer chỉ nhận records theo tenant/case/partner assignment phù hợp.
- Retry/DLQ/error stack không giữ raw entity ngoài retention policy.
- CDC raw lane không được mở chung cho status/BI consumers.
- New optional schema fields cần **purpose/recipient review** dù backward-compatible.
- Mirrors/cross-region recipients có mapping và authority.
- Replay không làm sống lại dữ liệu đã delete/restrict/correct.
- Lifecycle jobs có idempotency và per-target evidence.
- Old event purposeRef không bypass **current decisions**.

### 15.3. ACK không phải chứng minh recipient dùng đúng

Kafka ACK chỉ nói message được chấp nhận ở mức broker/protocol. Nó không chứng minh consumer của vendor áp field scope, retention hay deletion. **Producer payload test + consumer role + destination evidence** là các lớp khác nhau.

### 15.4. Event history và end-of-purpose

Có các mục đích hợp lệ để giữ event history, nhưng việc **preserve immutable record** khác quyền **replay raw event cho analytics hoặc phục vụ user**. Purpose và retention phải phân biệt archive/forensic với operational serving.

### 15.5. Concurrency của purpose change

User withdrawal, reassignment, retention hold hoặc deletion quyết định mới có thể xảy ra khi queue đang đầy. Test **version ordering, idempotency, current policy check** và không cho event cũ làm mở quyền mới.

## 16. Third-party SaaS và cross-boundary purpose alignment

Một integration đến SaaS/vendor là production boundary quan trọng vì sau khi dữ liệu đã gửi, tổ chức nguồn có thể **không tự kiểm soát mọi copies**.

### 16.1. Điều kiện release đối với recipient

| Check | Kỳ vọng |
| --- | --- |
| Approved purpose | PurposeRef rõ, đúng business requirement |
| Data contract | Allowed fields và nested attributes |
| Recipient identity | Đúng account/project/client/workload |
| Vendor/processor review | Contractual role và obligations phù hợp |
| Subprocessors/region | Known và được review khi cần |
| Security | Authenticated channel, least privilege, key grants |
| Logging | No raw payloads trong gateway/vendor telemetry ngoài decision |
| Retention | Purpose-end handling và processing restriction |
| Data subject flows | Correction/deletion/restriction propagation khi áp dụng |
| Offboarding | Revoke access và historical copy review |
| Evidence | Synthetic sink bytes, callback/ack interpretation |
| Change trigger | SDK/vendor/product/region/field/contract version |

### 16.2. Purpose của source không tự là purpose của recipient

Source có quyền xử lý phone cho assigned courier không tự cho marketing SaaS dùng phone. Recipient phải có **business function và approved use riêng**, cùng field contract phù hợp.

### 16.3. DPA/hợp đồng không làm full payload cần thiết

Ngay cả khi có DPA hoặc thỏa thuận xử lý, full CustomerEntity gửi tới provider status vẫn có thể **quá phạm vi**. Egress tests phải xác minh bytes thật và recipient scope.

### 16.4. ACK, APPLIED và VERIFIED là ba điều khác nhau

Vendor trả HTTP 202 khi xóa hoặc sửa chỉ là **task accepted** theo protocol, không chứng minh đã áp ở mọi subprocessor/backup. Production lifecycle design cần **state model phản ánh được PENDING/UNKNOWN và owner follow-up**.

### 16.5. New vendor hoặc new AI provider

Đổi account, project, data region, vendor model API hoặc subprocessors có thể làm purpose assessment khác đi, dù DTO không đổi. **Review before new egress**, không rely chỉ vào shared OAuth token hoặc name của vendor.

## 17. Analytics, BI và AI/RAG: Purpose không tự mở quyền với dữ liệu nguồn

Analytics và AI thường có lợi ích chưa định lượng đủ khi dự án mới khởi động. Production checklist cần **tách mục đích đã được xác định và đánh giá** với câu “sau này data hữu ích”, đồng thời kiểm tra xem **đầu ra có thể đạt được bằng ít data hơn không**.

### 17.1. BI/analytics purpose readiness

| Câu hỏi | Điều cần thấy |
| --- | --- |
| Báo cáo hoặc quyết định nghiệp vụ là gì? | Output metrics/kpis đã xác định |
| Ai tiêu thụ kết quả? | Audience và roles cụ thể |
| Có cần subject-level data? | Counterfactual/aggregate evaluation |
| Có dùng join nhiều nguồn? | Linkability/inference review |
| Cần exact location/time không? | Precision choice |
| Có bulk export hoặc researcher notebook không? | Access/retention/export rules |
| Có external analytics SDK/provider không? | Recipient/region/processing contract |
| Khi source correction/delete thì sao? | Reconciliation and lifecycle |
| Experiment kết thúc khi nào? | End/review trigger và disposal |

### 17.2. AI-specific mapping

Một use case **trả lời tình trạng shipment** có thể dùng authorized **status projection**, không full customer profile. Tool access và prompt context cần thiết kế trước khi đưa dữ liệu vào model.

~~~mermaid
flowchart LR
    A[Authenticated user/task] --> B[Purpose and resource policy]
    B --> C[Minimal tool query]
    C --> D[Allowed fields/context]
    D --> E[AI provider or model]
    E --> F[Authorized response]
    G[Classification/recipient policy] --> C
    G --> D
    H[Safe telemetry metadata] --> B
    H --> E
~~~

### 17.3. Output filtering không chặn input overcollection

Nếu LLM được dặn “đừng tiết lộ phone” nhưng prompt đã chứa phone, data vẫn đã được đưa vào model/provider. Test **tool query, prompt context bytes, provider request policy, output authorization và provider logs**; không dùng một redaction regex ở cuối làm bằng chứng đủ.

### 17.4. Embeddings không tự anonymous

Vector embeddings, chunks và OCR metadata có thể còn linkable và subject-related. Inventory ghi **source lineage, classification, purpose, access, retention, correction/deletion path**. Không tự hạ sensitivity vì một field đã được băm.

### 17.5. Purpose của training khác của inference

Model inference cho hỗ trợ khách hàng và model training/evaluation có thể có **different recipients, retention, consent/conditions, scope và data copies**. Không tự lấy production prompts hoặc support tickets làm training corpus chỉ vì inference đã được duyệt.

### 17.6. Thử nghiệm AI với synthetic data

Đối với một hypothesis chưa được kiểm chứng, hãy cân nhắc **synthetic scenarios, minimized curated samples, offline evaluation, no-live recipients và time-bounded experiment**. Khi mở rộng collection cho model mới, trigger **new purpose review and deployment checks**.

## 18. Logs, audit, observability và security telemetry cũng phải có purpose

Các nhóm vận hành có thể có nhu cầu quan sát hệ thống; nhưng **raw request body, Authorization headers, phone, support notes, location và AI prompts** thường không phải field bắt buộc để biết lỗi gì xảy ra.

### 18.1. Purpose-specific telemetry design

| Mục tiêu | Dữ liệu có thể đủ | Không nên mặc định lưu |
| --- | --- | --- |
| Đếm lỗi API | endpoint category, statusCode, errorCode | Full JSON body |
| Đo latency | traceRef, latencyBucket, serviceVersion | Customer phone/email |
| Điều tra failed webhook | recipientRef, operationRef, retryCount | Raw profile/secret |
| Thống kê abuse | Safe indicator, risk bucket, event type | All raw messages |
| DLP alerts | ruleRef, fieldCategory, action, evidenceRef | Matched raw substring |
| AI inference latency | modelRef, token count band, toolRef | Full prompt/completion |
| SQL performance | queryFingerprint, duration band | Sensitive bind params |
| Data deletion verification | targetRef, outcome, version | Entire deleted record |
| Forensic exception | Case-scoped restricted evidence | Global always-on full capture |

### 18.2. Safe event minh họa

~~~json
{
  "eventRef": "SYN-PURPOSE-OBS-041",
  "purposeRef": "shipment_status_sync",
  "collectorRef": "STATUS-API-APM",
  "policyVersion": "PURPOSE-V5",
  "outcome": "UNEXPECTED_FIELD_REJECTED",
  "fieldCategory": "personal_contact",
  "unexpectedFieldCount": 1,
  "evidenceRef": "SYN-OBS-EVIDENCE-041"
}
~~~

Event giả định này không ghi phone, token hay nguyên HTTP body. Các opaque refs vẫn có thể liên kết với hệ thống nội bộ và cần access/retention.

### 18.3. Debugging exception cũng phải time-bound và có owner

Nếu bắt buộc raw evidence phục vụ incident, cần **approved case, narrow data scope, restricted vault, actor/reason/time limit, audit, disposal/hold policy**. Không bật raw body logging cho tất cả user trong nhiều tháng vì “phòng khi cần debug”.

### 18.4. Collector order có thể phá minimization

Một API có thể reject unknown field nhưng gateway/APM đã capture full input trước controller. E2E cần kiểm tra **pre-validation capture points, error logs, traces, exceptions và external telemetry sink**, không chỉ HTTP response.

### 18.5. False sense of compliance

DLP zero-alert khi scanner offline không phải proof không có PII. Unsupported encrypted formats hoặc nested metadata phải report **UNSCANNABLE/UNKNOWN**, không CLEAN. Purpose gate ghi limitations của detection method.

## 19. Purpose liên kết retention, end event và deletion ngay từ thiết kế

Purpose có thể được xác định rất cụ thể, nhưng production vẫn chưa sẵn sàng nếu **không biết khi nào mục đích kết thúc, dữ liệu nào còn được giữ vì nghĩa vụ khác và bản sao nào phải xử lý**.

### 19.1. Retention decision fields

| Field | Ý nghĩa |
| --- | --- |
| purposeRef/version | Mục đích hiện hành |
| assetRef/fieldScopeRef | Dữ liệu nào |
| startEventRef | Mốc để áp retention rule |
| purposeEndEventRef | Khi business purpose kết thúc |
| retentionPolicyRef | Policy được review theo role có thẩm quyền |
| preservationHoldRef | Exception/hold có scope |
| allowedOperationsWhenHeld | Preserve khác serve/share |
| dispositionStrategyRef | Delete/restrict/aggregate/archive... |
| targetInventoryRef | DB/cache/search/BI/vendor/backup... |
| verificationMethodRef | Cách xác nhận từng target |
| reviewer/ownerRef | Authority và trách nhiệm |
| nextReviewTrigger | Policy change, case resolution, hold release... |

### 19.2. Không đặt số ngày phổ quát

Một invoice/evidence có thể có retention khác app analytics event. Thời hạn, start event, quyền và ngoại lệ phụ thuộc **legal/contract/policy applicability đã được người có thẩm quyền xác nhận**. Không tự mặc định “90 ngày” cho mọi category hoặc coi end-of-purpose = instant hard delete mọi bản vật lý.

### 19.3. End-of-purpose phải là event có thể kiểm thử

Các sự kiện gợi ý: **shipment fulfilled and active task ended, support case closed, approved experiment expired, partner integration retired, consent/preference changed khi áp dụng**. Event chỉ là signal để **đánh giá current policy**, không luôn tự tương đương phải xóa.

### 19.4. One purpose end không làm mọi obligations biến mất

Dữ liệu contact phục vụ giao hàng có thể ngừng cần nhưng một phần transaction evidence có approved preservation scope. Cần **field/record/asset-specific decision**, không giữ toàn bộ CustomerEntity vì một invoice hold.

### 19.5. State per target

~~~text
Purpose: shipment_status_sync
Purpose end: INTEGRATION_RETIRED

Primary source status projection:      VERIFIED_RESTRICTED
Cache and read model:                  VERIFIED_INVALIDATED
Kafka retry/DLQ:                       PENDING
Partner SaaS historical copies:        ACK_ONLY
Search/derived index:                  VERIFIED_DISPOSED
Backup restore reconciliation:         UNKNOWN
Approved financial evidence:          SCOPED_EXCEPTION

Aggregate state: PARTIAL
~~~

Đây là kết quả mô phỏng. ACK/worker success không tự đồng nghĩa mọi copies được xóa; thông báo cần trung thực theo scope.

## 20. Data subject rights và thay đổi purpose trong runtime

Khi một yêu cầu của chủ thể dữ liệu được tiếp nhận, hệ thống cần hiểu **mỗi purpose đang xử lý gì** để xác định ảnh hưởng phù hợp. Không phải mọi yêu cầu đều có quyền áp dụng hoặc kết quả giống nhau; legal/privacy authority phải xác nhận applicability và exceptions.

### 20.1. Phối hợp quyền với purpose

| Request type có thể áp dụng | Vai trò purpose mapping |
| --- | --- |
| ACCESS | Xác định sources/fields/recipients và excluded third-party data |
| RECTIFY | Xác định authoritative fields và derived copies |
| DELETE | Tìm eligible targets và preservation exceptions |
| RESTRICT | Dừng operations cho purpose bị hạn |
| OBJECT | Đánh giá purpose liên quan theo rule |
| WITHDRAW_CONSENT | Xác định processing dựa trên consent khi áp dụng |
| PORTABILITY | Approved data subset và secure format/delivery |
| REQUEST_STATUS | Bảo vệ requester/tenant và truthful per-target state |

### 20.2. Consent withdrawal và active queues

Một mobile event được tạo dưới policy V2, nhưng consent/purpose đã rút trước khi queue flush theo rule áp dụng. Consumer cần **current purpose policy**, không tin payload cũ. Test **offline replay, retry, stale cache và data copy reconciliation**.

### 20.3. Purpose không được dùng làm lý do blanket-deny rights

Một mục đích có thể có exceptions nhưng không có nghĩa “vì giao hàng nên không hỗ trợ xóa/sửa/truy cập gì cả”. Quyền và exceptions cần **case review, per-field/purpose decision và evidence**.

### 20.4. Identity proof collection phải tối thiểu

Request flow có thể tự tạo PII mới nếu buộc upload passport ảnh cho mọi case. Cần purpose **identity verification** rõ scope, risk-adapted methods và retention của proof, không tự biến evidence thành data lake.

### 20.5. Response production phải phản ánh sự thật

Không trả “all data deleted” khi vendor còn PENDING hoặc backup UNKNOWN. Có thể báo **scoped verified dispositions, approved exceptions, unresolved downstream steps** theo quy định và disclosure constraints.

## 21. Backup, DR và restored data không được hồi sinh purpose cũ

Backup phục vụ availability có thể cần thiết, nhưng **backup data preservation** khác quyền **phục vụ old values cho user, partner, BI hoặc AI** sau khi purpose đã hết hoặc subject đã restrict/delete/correct.

### 21.1. Checklist backup-purpose

- Backup purpose/retention policyRef được phê duyệt.
- Source/asset/category/owner và snapshot versions được inventory.
- Destination region/account/recipient của DR có authority.
- Encryption/key grants/access đúng sensitivity và operation.
- Backup contains historical values có lifecycle/hold review.
- Restore không tự mở old IAM grants hoặc old public object ACL.
- Current deletion/correction/restriction decisions được reapply trước serving.
- Search/index/BI/Kafka consumers sau restore không tái ingest old raw.
- Restore test dùng synthetic data và isolated environment.
- Per-snapshot/target evidence có limitation, không claim universal erasure.

### 21.2. Sơ đồ restore decision gate

~~~mermaid
flowchart TD
    A[Restore snapshot to isolated environment] --> B[Load current authoritative decisions]
    B --> C[Reconcile corrections, restrictions, deletions]
    C --> D[Reapply role/tenant/purpose scopes]
    D --> E[Rebuild approved projections and indexes]
    E --> F[Effective access and output tests]
    F --> G{Required checks pass?}
    G -->|Yes| H[Serve scoped traffic]
    G -->|No| I[Hold affected data and escalate]
~~~

### 21.3. Backup job PASS khác restore privacy PASS

SUCCESS backup nghĩa snapshot tạo được. RESTORE_COMPLETED nghĩa dữ liệu được khôi phục theo thao tác kỹ thuật. **PURPOSE_RECONCILED** chỉ được ghi khi current policy và actual serving được kiểm tra. Một mục tiêu RTO/RPO không cho phép bỏ qua authorization hoặc subject decisions.

### 21.4. Không tự tuyên bố xóa mọi backup

Một source DELETE không xóa ngay old immutable snapshots. Scope, retention, restrictions, restore handling và exceptions phải được quyết định bởi policy có thẩm quyền, với report **what was verified vs unknown**.

## 22. Data owner, product, privacy/legal và technical custodian: Ai ký gate?

Production purpose readiness là quyết định liên chức năng. Người viết API không nên tự xác định **legal applicability** hoặc cấp quyền bulk data use, nhưng business owner cũng không nên nhận trách nhiệm một mình kiểm tra từng Kafka header.

### 22.1. RACI tham khảo

| Hoạt động | Business data owner | Product | Steward | Platform | Security/privacy/legal |
| --- | --- | --- | --- | --- | --- |
| Mô tả business purpose | A | R | C | C | C theo rule |
| Field necessity | A | R/C | R | C | C |
| Data inventory/lineage | A cho scope | I | R | R | C |
| Classification proposal | A | C | R | C | C |
| Applicable rules review | C/A theo charter | C | C | I | A/R theo authority |
| DTO/SQL/event contract | A cho data scope | C | C | R | C |
| IAM/tenant enforcement | A cho business scope | C | C | R | R/C |
| SDK/vendor/AI sharing | A cho purpose | R/C | R/C | R | Required reviews theo risk |
| Retention/hold decision | A cho data scope | C | R | C | Legal/records authority khi cần |
| E2E/privacy/security tests | A nhận outcome | C | R/C | R | R/C/independent verification |
| Production release sign-off | Theo release charter | R | C | R | Approval dependencies |

**RACI chỉ là ví dụ**; vai trò controller/processor/DPO, approval chain và accountability pháp lý không được suy tự động từ chức danh data owner nội bộ.

### 22.2. Có đủ người ký nhưng sai quyền vẫn không đạt

Hai approvals từ cùng người hoặc delegate hết hạn không tạo independent review. Gate cần **role authority, current owner assignment, delegation scope/expiry, required reviewers, decision version và conflict handling**.

### 22.3. Unknown owner là blocker cần triage

Nếu một asset/collector không có owner, không tự gán developer là approver hợp lệ rồi release new sensitive sharing. Theo policy, **restrict, assign interim accountable authority, review hoặc no-go**, có documented reason.

### 22.4. Steering discussion không là evidence

Họp thống nhất “thu đủ dữ liệu để linh hoạt” không thay **approved purpose statement, field scope, privacy assessment và test results**. Chỉ dùng meeting note như một trong các decision artifacts, không tự làm runtime pass.

## 23. Control mapping: Nối requirement tới production evidence

Purpose gate chỉ có thể kiểm toán nếu có đường nối từ **purpose statement/requirement** đến **technical controls và bằng chứng thực thi**. Một control hiện diện trong YAML không chứng minh hiệu lực nếu bypass ở SDK hoặc vendor.

### 23.1. Traceability chain

~~~mermaid
flowchart TD
    A[Purpose and applicability approval] --> B[Data necessity and classification]
    B --> C[Field, row, precision and recipient contract]
    C --> D[Frontend / API / DB / event / vendor controls]
    D --> E[Deployed implementation/version]
    E --> F[Synthetic positive and negative tests]
    F --> G[Effective evidence per target]
    G --> H{Scope verified?}
    H -->|Yes| I[Release sign-off with monitoring]
    H -->|No| J[Remediation or approved limited rollout]
    J --> F
~~~

### 23.2. Ví dụ mục tiêu và kiểm soát

| Objective | Preventive | Detective/verification |
| --- | --- | --- |
| Partner chỉ thấy status | DTO+schema+recipient ABAC | Test sink emitted bytes |
| Không cross-tenant | Trusted tenant predicate/RLS | A/B same orderRef test |
| Analytics không lấy contact | Aggregate SQL view/column grants | Reporting role access probe |
| AI không overfetch | Tool query projection/ACL | Prompt and retrieval inspection |
| SDK không autocapture | Config/field allowlist | Network/remote config test |
| Logs không raw PII | Structured metadata logging | Fake marker absent in APM |
| Data hết purpose được xử lý | Retention/restriction/deletion workflow | Per-target outcomes |
| Restore không hồi sinh old data | Reconciliation gate | Restore drill and API probes |
| Vendor không nhận extra fields | Recipient-specific egress policy | Independent vendor test sink |

### 23.3. Approved nhưng chưa verified vẫn là gap

Một requirement **P-07 recipients approved** có thể là PASS về governance, nhưng webhook thực gửi thêm contact. Khi đó **P-08 implementation/effective sharing verification FAIL**, release state không thể tổng hợp thành VERIFIED toàn scope.

### 23.4. Mỗi evidence phải có giới hạn

Unit test DTO kiểm field names không biết **runtime APM captures**. DB permission probe không chứng minh **downloaded CSV copies**. Lưu **controlRef, targetRef, method, environment, configVersion, observedAt, negative cases và limitations**.

### 23.5. DLP chỉ phát hiện không tự ngăn

Nếu DLP alert matched personal.contact nhưng receiver đã nhận dữ liệu, **prevention objective FAIL**. Purpose test phải nhìn **actual data movement**, không chỉ scanner matched status.

## 24. Decision states và GO / NO-GO với purpose gate

Một checkbox Yes/No duy nhất thường giấu phần thiếu evidence. Production readiness nên có trạng thái minh bạch cho **purpose documented, approved, implemented, verified, exceptions và unresolved dependencies**.

### 24.1. State machine minh họa

~~~mermaid
flowchart TD
    A[PROPOSED] --> B[PURPOSE_REVIEW]
    B --> C{Specific and approved?}
    C -->|No| D[REJECTED / CLARIFICATION]
    C -->|Yes| E[APPROVED_FOR_SCOPE]
    E --> F[IMPLEMENTATION_PENDING]
    F --> G[DEPLOYED_PENDING_VERIFICATION]
    G --> H{Effective tests?}
    H -->|Pass for full required scope| I[VERIFIED_FOR_RELEASE]
    H -->|Fail| J[FAILED / REMEDIATION]
    H -->|Incomplete| K[PARTIAL / UNKNOWN]
    I --> L[MONITOR_AND_REVIEW]
    L --> B
    D --> B
    J --> F
    K --> G
~~~

### 24.2. Release decision table

| Tình trạng | Quyết định gợi ý | Lưu ý |
| --- | --- | --- |
| No explicit purpose for new sensitive collection | NO-GO | Không tự thu để “review later” |
| Purpose cụ thể nhưng required legal review thiếu | NO-GO | Phụ thuộc rule/charter |
| Purpose/fields approved, implementation chưa có | NO-GO cho path đó | Documented != deployed |
| Runtime egress vượt allowed fields | NO-GO/containment | Không che bằng owner sign-off |
| Cross-tenant negative test FAIL | NO-GO | High-risk authorization defect |
| Vendor/SDK mới chưa được xác định | HOLD/NO-GO new egress | Review recipient/copy path |
| Một noncritical path chưa test | CONDITIONAL chỉ nếu policy cho phép | Có scope, mitigation, owner và expiry |
| Full required scope tests/evidence PASS | GO trong scope đã kiểm | Không bảo đảm mọi tương lai |
| Historic vendor copies còn UNKNOWN khi rollout limited | Decision theo risk/obligation | Không report universal VERIFIED |

### 24.3. Conditional release phải cụ thể

Nếu cho rollout hẹp, ghi **enabled tenants, feature flags, data categories, recipients, expiry/review trigger, rollback plan, compensating controls, monitoring thresholds và owner approval**. Không dùng CONDITIONAL như cách mặc định vượt NO-GO.

### 24.4. NO-GO không phải dự án thất bại

Một gate phát hiện purpose mơ hồ hoặc collector gửi PII thừa **trước production** đã giảm rủi ro rất lớn. Dùng finding để sửa requirement/architecture hoặc chọn smaller dataset, không cần “ký ngoại lệ” vô thời hạn.

### 24.5. Phân biệt current vs historic scope

Một new SDK đã được sửa để không gửi raw phone, nhưng old provider archive chưa xác minh. Có thể có **future egress VERIFIED cho phiên bản hiện tại** và **historical copies PARTIAL**, thay vì một green badge chung cho cả hệ thống.

## 25. YAML policy-as-code: Purpose registry và release gate

YAML sau là **mẫu thiết kế** để thảo luận về purpose, field necessity, recipient scope, control bindings và release requirements. Đây **không phải** format native của Spring Security, IAM, Kafka, một cloud product hoặc phần mềm GRC.

~~~yaml
policy_id: production_purpose_defined_gate
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_purpose: deny_new_processing
  purpose_not_approved: review_or_deny
  unknown_field: reject_before_collection
  unknown_recipient: deny_new_egress
  client_supplied_tenant_as_authority: forbidden
  missing_required_review: no_go
  unverified_effective_control: not_verified
  raw_personal_data_in_evidence: forbidden
  stale_policy_version: recheck_current_policy
  stale_event_replay: re_evaluate_current_decision
  missing_target_disposition: partial_or_unknown

purposes:
  - purpose_ref: shipment_status_sync
    purpose_version: 3
    owner_role_ref: LOGISTICS-DATA-OWNER
    statement: >
      Cung cấp trạng thái và thời điểm cập nhật cho đối tác
      được phép theo shipment đang được phân công.
    processing_activities:
      - READ_STATUS
      - SHARE_STATUS
    asset_ref: SHIPMENT-STATUS-DATASET
    subject_scope_ref: ASSIGNED_ACTIVE_SHIPMENTS
    classification_policy_ref: SHIPMENT-LABELS-V4
    approved_fields:
      - partnerShipmentRef
      - deliveryStatus
      - occurredAt
    denied_categories:
      - personal_contact
      - precise_location
      - unstructured_delivery_note
      - identity_document
      - credential
    recipient_refs:
      - SYN-STATUS-PARTNER
    retention_policy_ref: PARTNER-STATUS-LIFECYCLE
    end_event_ref: PARTNER_INTEGRATION_RETIRED
    required_reviews:
      - OWNER_SCOPE_APPROVAL
      - RECIPIENT_SECURITY_REVIEW
    implementation_refs:
      - ORDER-SERVICE-PROJECTION-V2
      - PARTNER-WEBHOOK-DTO-V2
    required_test_refs:
      - TEST-PARTNER-MINIMAL-PAYLOAD
      - TEST-WRONG-TENANT
      - TEST-UNAPPROVED-PURPOSE
      - TEST-PARTNER-EGRESS-RECIPIENT

  - purpose_ref: delivery_quality_analytics
    purpose_version: 2
    owner_role_ref: ANALYTICS-DATA-OWNER
    statement: >
      Tính tổng số đơn giao theo trạng thái, khu vực và
      nhóm thời gian cho dashboard chất lượng giao vận.
    processing_activities:
      - AGGREGATE
      - READ_AGGREGATE
    asset_ref: DELIVERY-QUALITY-AGGREGATE
    approved_fields:
      - regionZone
      - statusCategory
      - timeBucket
      - aggregateOrderCount
    denied_categories:
      - raw_customer_identifier
      - personal_contact
      - precise_location
      - unbounded_free_text
    recipient_refs:
      - SYN-INTERNAL-BI
    aggregation_inference_review: required
    retention_policy_ref: ANALYTICS-AGGREGATE-LIFECYCLE
    required_test_refs:
      - TEST-REPORTING-ROLE-DENY-RAW-CONTACT
      - TEST-SMALL-CELL-REVIEW
      - TEST-AGGREGATE-OUTPUT

  - purpose_ref: approved_transaction_evidence
    purpose_version: 2
    owner_role_ref: FINANCE-RECORDS-DATA-OWNER
    statement: >
      Bảo toàn nhóm tài liệu giao dịch được xác định
      theo chính sách lưu hồ sơ áp dụng và quyết định liên quan.
    processing_activities:
      - PRESERVE
      - RESTRICTED_REVIEW
    asset_ref: APPROVED-INVOICE-EVIDENCE
    retention_policy_ref: AUTHORIZED-RECORDS-RETENTION
    hold_review_required: true
    denied_uses:
      - GENERAL_MARKETING_EXPORT
      - DEFAULT_AI_TRAINING
    required_reviews:
      - RECORDS_LEGAL_AUTHORITY
    required_test_refs:
      - TEST-HOLD-SCOPE
      - TEST-PRESERVED-ASSET-ACCESS

production_gate:
  require_current_approved_purpose: true
  require_field_to_purpose_decisions: true
  require_recipient_and_row_scope: true
  require_current_owner_assignment: true
  require_applicability_review_when_required: true
  require_actual_source_egress_tests: true
  require_effective_access_tests: true
  require_derived_copy_inventory: true
  require_retention_and_subject_lifecycle_plan: true
  require_safe_telemetry: true
  require_evidence_scope_and_version: true
  review_triggers:
    - NEW_FIELD
    - NEW_COLLECTION_POINT
    - SDK_OR_MODEL_CHANGE
    - NEW_RECIPIENT_OR_SUBPROCESSOR
    - PURPOSE_CHANGE
    - CLASSIFICATION_CHANGE
    - RETENTION_OR_HOLD_CHANGE
    - DATA_SUBJECT_REQUEST
    - INCIDENT
    - BACKUP_RESTORE
~~~

### 25.1. YAML nên được validate cả cú pháp và semantics

Một schema/linter có thể kiểm tra **purposeRef uniqueness, approved field existence, owner assignment, recipientRef, valid operations, requiredReviewRefs, expiry/version compatibility**. Nhưng linter không chứng minh **actual emitted payload hoặc effective DB privileges**.

### 25.2. Client không được tự cấp purpose

Client gửi purposeRef=approved_transaction_evidence không có quyền đọc invoice nếu không có **trusted identity, role, case, approved operation và current policy**. Purpose registry phải được bind với authorization service, không dùng làm nhãn tùy chọn cho logging.

### 25.3. Scope runtime phải nhất quán

Version của data contract, implementation và evidence cần khớp. Một DTO V2 test PASS không chứng minh production đã deploy V2; remote SDK config hoặc alternate consumer có thể khác. Nêu rõ **environment, deployment hash/config version, observation time và exclusions**.

### 25.4. Approval và verification không có cùng authority

Owner duyệt business purpose; team kỹ thuật enforce; verifier kiểm tra. YAML không tự tạo quyền legal hoặc tự là một legal basis. Những decision refs cần **trusted writer/ACL và audit**.

## 26. PostgreSQL: Purpose catalog, data flow bindings và evidence

Một bản ghi purpose không nên chỉ là String trong mỗi service. Có thể dùng **catalog read model** để liên kết purpose với processing paths, recipient và evidence. SQL sau là schema minh họa, không phải migration production hoàn chỉnh.

### 26.1. Purpose decision và binding

~~~sql
CREATE TABLE governance_purpose (
    purpose_ref         TEXT NOT NULL,
    purpose_version     BIGINT NOT NULL,
    statement           TEXT NOT NULL,
    owner_role_ref      TEXT NOT NULL,
    approval_state      TEXT NOT NULL,
    policy_ref          TEXT NOT NULL,
    effective_from      TIMESTAMPTZ,
    review_due_at       TIMESTAMPTZ,
    PRIMARY KEY (purpose_ref, purpose_version),
    CHECK (purpose_version > 0),
    CHECK (approval_state IN (
      'PROPOSED','REVIEW_REQUIRED','APPROVED',
      'SUSPENDED','RETIRED'
    ))
);

CREATE TABLE governance_purpose_binding (
    binding_ref         TEXT PRIMARY KEY,
    purpose_ref         TEXT NOT NULL,
    purpose_version     BIGINT NOT NULL,
    asset_ref           TEXT NOT NULL,
    actor_role_ref      TEXT NOT NULL,
    operation_ref       TEXT NOT NULL,
    field_contract_ref  TEXT NOT NULL,
    row_scope_ref       TEXT NOT NULL,
    recipient_ref       TEXT,
    implementation_ref  TEXT,
    implementation_version TEXT,
    binding_state       TEXT NOT NULL,
    FOREIGN KEY (purpose_ref, purpose_version)
      REFERENCES governance_purpose(
        purpose_ref, purpose_version
      )
);

CREATE TABLE governance_purpose_evidence (
    evidence_ref        TEXT PRIMARY KEY,
    binding_ref         TEXT NOT NULL
                         REFERENCES governance_purpose_binding(binding_ref),
    test_case_ref       TEXT NOT NULL,
    environment_ref     TEXT NOT NULL,
    implementation_version TEXT NOT NULL,
    result_code         TEXT NOT NULL,
    observation_method_ref TEXT NOT NULL,
    observed_at         TIMESTAMPTZ NOT NULL,
    limitation_ref      TEXT,
    CHECK (result_code IN (
        'PASS','FAIL','PARTIAL','UNKNOWN','SKIPPED'
    ))
);
~~~

### 26.2. Tìm bindings không có implementation

~~~sql
SELECT b.binding_ref, b.purpose_ref, b.asset_ref,
       b.operation_ref, b.recipient_ref
FROM governance_purpose_binding AS b
JOIN governance_purpose AS p
  ON p.purpose_ref = b.purpose_ref
 AND p.purpose_version = b.purpose_version
WHERE p.approval_state = 'APPROVED'
  AND (
      b.implementation_ref IS NULL
      OR b.implementation_version IS NULL
      OR b.binding_state IN (
          'REVIEW_REQUIRED','IMPLEMENTATION_PENDING'
      )
  );
~~~

Đây là **triage query** cho những bindings đã biết; nó không phát hiện **shadow SDK collectors, unregistered event consumers hay toàn bộ obligations chưa catalog**.

### 26.3. Tìm bindings chưa có PASS đúng implementation

~~~sql
SELECT b.binding_ref, b.purpose_ref,
       b.asset_ref, b.implementation_version
FROM governance_purpose_binding AS b
WHERE NOT EXISTS (
    SELECT 1
    FROM governance_purpose_evidence AS e
    WHERE e.binding_ref = b.binding_ref
      AND e.result_code = 'PASS'
      AND e.implementation_version =
          b.implementation_version
);
~~~

Query này chỉ là **screening**, chưa đánh giá **environment, required test suite completeness, evidence freshness, target/field scope, signature và fail case khác**. Một PASS trong sandbox không tự đủ cho production.

### 26.4. Tìm purpose quá thời điểm review

~~~sql
SELECT purpose_ref, purpose_version,
       owner_role_ref, approval_state
FROM governance_purpose
WHERE approval_state = 'APPROVED'
  AND review_due_at IS NOT NULL
  AND review_due_at < CURRENT_TIMESTAMP
ORDER BY review_due_at;
~~~

Quá kỳ review không tự làm dữ liệu cần bị xóa ngay; nó cần **review/expiry semantics theo policy**. Đừng dùng database query này để chạy mass delete, hoặc auto cấp quyền mới.

### 26.5. Bảo vệ governance metadata

Ngay cả purposeRef, assetRef, workflow evidence có thể tiết lộ tổ chức và data flows. Registry cần **ACL, limited writers, change history, retention và metadata-only logging**, tránh raw customer records, credentials, health/identity docs trong ledger.

## 27. Java 17: Enforce purpose trước truy vấn status

Ví dụ Java theo kiểu Spring Boot domain service dưới đây minh họa cách **bind purpose đã duyệt với actor và resource được xác thực**, rồi chỉ trả một DTO tối thiểu. Đây là **design skeleton**, không phải endpoint bảo mật production hoàn chỉnh.

### 27.1. Các records và ports

~~~java
import java.time.Instant;
import java.util.Optional;
import java.util.Set;

record TrustedActor(
        String authenticatedActorRef,
        String authenticatedTenantRef,
        Set<String> effectiveRoleRefs) {}

record ApprovedPurpose(
        String purposeRef,
        long version,
        boolean active,
        Set<String> allowedOperations) {}

record AuthorizedShipment(
        String shipmentRef,
        String tenantRef,
        String partnerShipmentRef,
        String assignmentRef) {}

record StatusProjection(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}

record PartnerStatusResponse(
        String partnerShipmentRef,
        String status,
        Instant occurredAt) {}

interface PurposeCatalog {
    Optional<ApprovedPurpose> current(String purposeRef);
}

interface ShipmentAuthorizer {
    Optional<AuthorizedShipment> resolve(
        TrustedActor actor,
        String shipmentRef,
        String purposeRef);
}

interface StatusProjectionRepository {
    Optional<StatusProjection> load(
        AuthorizedShipment authorized);
}
~~~

### 27.2. Service kiểm purpose và resource scope

~~~java
import java.util.Optional;

public final class StatusPurposeService {
    public static final String PURPOSE =
            "shipment_status_sync";
    public static final String OPERATION =
            "READ_STATUS";

    private final PurposeCatalog purposes;
    private final ShipmentAuthorizer authorizer;
    private final StatusProjectionRepository repository;

    public StatusPurposeService(
            PurposeCatalog purposes,
            ShipmentAuthorizer authorizer,
            StatusProjectionRepository repository) {
        this.purposes = purposes;
        this.authorizer = authorizer;
        this.repository = repository;
    }

    public PartnerStatusResponse getStatus(
            TrustedActor actor,
            String shipmentRef) {

        if (actor == null
                || actor.authenticatedActorRef() == null
                || actor.authenticatedTenantRef() == null
                || shipmentRef == null) {
            throw new SecurityException("UNTRUSTED_CONTEXT");
        }

        ApprovedPurpose policy = purposes.current(PURPOSE)
            .orElseThrow(() -> new SecurityException(
                "PURPOSE_NOT_APPROVED"));

        if (!policy.active()
                || !policy.allowedOperations().contains(OPERATION)) {
            throw new SecurityException(
                "OPERATION_OUTSIDE_PURPOSE");
        }

        AuthorizedShipment resource =
            authorizer.resolve(actor, shipmentRef, PURPOSE)
                .orElseThrow(() -> new SecurityException(
                    "RESOURCE_NOT_AUTHORIZED"));

        if (!actor.authenticatedTenantRef()
                .equals(resource.tenantRef())) {
            throw new SecurityException(
                "TENANT_SCOPE_MISMATCH");
        }

        StatusProjection row = repository.load(resource)
            .orElseThrow(() -> new SecurityException(
                "NOT_FOUND_OR_NOT_AUTHORIZED"));

        return new PartnerStatusResponse(
            row.partnerShipmentRef(),
            row.status(),
            row.occurredAt());
    }
}
~~~

### 27.3. Tại sao không truyền purposeRef từ client?

Trong ví dụ, purpose **gắn với endpoint/use case đã duyệt**. Nếu một service phục vụ nhiều purposes, lựa chọn purpose phải được **authenticate/authorize theo workload và operation**, không tin string từ query/body. Current catalog phải là **nguồn có authority**, có cache/version/expiry handling được thiết kế.

### 27.4. Các ranh giới chưa được ví dụ bao phủ

- **Authentication implementation** và token/session validation.
- Role/partner/grant/tenant/resource assignment trong hệ thống thật.
- Operation authority theo current delegated grants.
- Legal/policy applicability được phê duyệt.
- DB column/row grants, SQL query implementation và caching.
- Recipient-specific outbound egress policy và webhook DTO.
- Exception/legal hold, concurrency và audit/monitoring.
- Multi-region/provider state, TTL, purpose version egress.
- Error sanitization và rate limiting.

Không coi service sample production-ready chỉ vì nó dùng record bất biến và một số security exceptions.

### 27.5. Gắn annotation Spring Boot ở lớp ngoài

Một controller nên lấy **TrustedActor từ SecurityContext đã được validate**, gọi service và trả DTO. Không cho request JSON tùy ý truyền authenticatedTenantRef hoặc effectiveRoleRefs. Integration test cần chứng minh **real HTTP serialization, identity provider bindings và repository projections** tương ứng.

## 28. JUnit: Positive và negative tests cho purpose gate

Một gate phải chứng minh cả **đúng purpose được dùng** lẫn **sai purpose/actor/tenant bị từ chối**. Các tests sau dùng Java 17/JUnit Jupiter và records từ mục 27, với giả lập các ports để rõ logic.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class StatusPurposeServiceTest {

    private TrustedActor actor() {
        return new TrustedActor(
            "SYN-USER-A",
            "SYN-TENANT-A",
            Set.of("AUTHORIZED_STATUS_VIEWER"));
    }

    private ApprovedPurpose approved() {
        return new ApprovedPurpose(
            StatusPurposeService.PURPOSE,
            3L, true,
            Set.of(StatusPurposeService.OPERATION));
    }

    @Test
    void approvedPurposeReturnsMinimalFields() {
        PurposeCatalog catalog = ref ->
            Optional.of(approved());

        ShipmentAuthorizer auth = (actor, shipment, purpose) ->
            Optional.of(new AuthorizedShipment(
                shipment, "SYN-TENANT-A",
                "SYN-PARTNER-041", "SYN-ASSIGNMENT-A"));

        StatusProjectionRepository db = scope ->
            Optional.of(new StatusProjection(
                "SYN-PARTNER-041", "IN_TRANSIT",
                Instant.parse("2026-11-30T09:00:00Z")));

        var result = new StatusPurposeService(
            catalog, auth, db).getStatus(
                actor(), "SYN-SHIPMENT-A-041");

        assertEquals("IN_TRANSIT", result.status());
        assertEquals(3,
            PartnerStatusResponse.class.getRecordComponents().length);
    }

    @Test
    void unapprovedPurposeNeverQueriesData() {
        PurposeCatalog catalog = ref -> Optional.empty();
        ShipmentAuthorizer shouldNotRun = (a, s, p) -> {
            fail("authorization should not run");
            return Optional.empty();
        };
        StatusProjectionRepository db = scope -> {
            fail("data query should not run");
            return Optional.empty();
        };

        var service = new StatusPurposeService(
            catalog, shouldNotRun, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-A-041"));
    }

    @Test
    void wrongTenantDeniedBeforeQuery() {
        PurposeCatalog catalog = ref ->
            Optional.of(approved());

        ShipmentAuthorizer auth = (a, s, p) ->
            Optional.of(new AuthorizedShipment(
                s, "SYN-TENANT-B",
                "SYN-PARTNER-B-041", "SYN-ASSIGNMENT-B"));

        StatusProjectionRepository db = scope -> {
            fail("wrong-tenant DB query must not run");
            return Optional.empty();
        };

        var service = new StatusPurposeService(
            catalog, auth, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-B-041"));
    }

    @Test
    void wrongOperationCannotReuseApprovedPurpose() {
        PurposeCatalog catalog = ref ->
            Optional.of(new ApprovedPurpose(
                StatusPurposeService.PURPOSE,
                3L, true,
                Set.of("ANALYZE_AGGREGATE")));

        ShipmentAuthorizer auth = (a, s, p) -> {
            fail("resource auth must not run");
            return Optional.empty();
        };
        StatusProjectionRepository db = scope -> Optional.empty();

        var service = new StatusPurposeService(
            catalog, auth, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-A-041"));
    }

    @Test
    void suspendedPurposeCannotBeUsed() {
        PurposeCatalog catalog = ref ->
            Optional.of(new ApprovedPurpose(
                StatusPurposeService.PURPOSE,
                3L, false,
                Set.of(StatusPurposeService.OPERATION)));
        ShipmentAuthorizer auth = (a, s, p) -> Optional.empty();
        StatusProjectionRepository db = scope -> Optional.empty();

        var service = new StatusPurposeService(
            catalog, auth, db);

        assertThrows(SecurityException.class, () ->
            service.getStatus(
                actor(), "SYN-SHIPMENT-A-041"));
    }
}
~~~

### 28.1. Tests này chứng minh điều gì?

Chúng chứng minh logic **purpose phải active, operation đúng, authorization/resource tenant phải khớp và DTO nhỏ** trong phạm vi unit test. Không kiểm tra **Spring SecurityContext, actual SQL grants, Kafka payload, serializer, APM, remote SDK hoặc vendor**.

### 28.2. Các integration tests nên nối tiếp

- HTTP controller lấy trusted principal thay request claims.
- Real repository chỉ truy vấn allowed columns/rows theo correct DB role.
- JSON response không có extra/nested PII, kể cả sau schema migration.
- Errors/trace logs không chứa raw contact hoặc fake auth token.
- Broker event và partner webhook dùng same approved purpose/contract.
- Cross-tenant actor A/B có cùng localOrderRef bị chặn.
- Old links/permissions sau revoke có effective denial.
- Current purpose policy sau changes/replay được rechecked.

### 28.3. Không dùng production data trong kiểm thử purpose

Dùng synthetic marker, test fixtures và isolated sinks; không sao chép raw customer profile hoặc real credentials vào CI logs/artifacts. Purpose của **testing** cũng cần data minimization và lifecycle.

### 28.4. Vì sao không chạy build ở bước này?

Bài đang ở **STEP 4 viết Markdown knowledge**, không phải yêu cầu sửa code production hoặc chạy Gradle/Java. Các snippets là ví dụ minh họa cần được đánh giá trong vòng QA chuyên môn sau đó. Không tuyên bố chúng đã được build/test trong môi trường thực.

## 29. Production E2E: Test oracle độc lập với policy implementation

Một unit test gọi hàm isPurposeAllowed() rồi lấy chính kết quả của hàm đó làm expected value chỉ chứng minh **hàm đồng ý với bản thân nó**. E2E readiness cần oracle độc lập từ **approved purpose/field/recipient matrix**, kèm synthetic fixtures và test sink.

### 29.1. Bộ fixture mẫu

~~~yaml
fixtureSetRef: SYN-PURPOSE-PRODUCTION-GATE-V4
sourceDataUsed: false
liveRecipientsAllowed: false

tenants:
  - tenantRef: SYN-TENANT-A
    accountRef: SYN-ACCOUNT-A
  - tenantRef: SYN-TENANT-B
    accountRef: SYN-ACCOUNT-B

shipments:
  - resourceRef: SYN-SHIPMENT-A-041
    localOrderRef: "041"
    tenantRef: SYN-TENANT-A
    status: IN_TRANSIT
    contactMarker: SYN-CONTACT-A
    assignmentRef: SYN-ASSIGNMENT-A
  - resourceRef: SYN-SHIPMENT-B-041
    localOrderRef: "041"
    tenantRef: SYN-TENANT-B
    status: DELIVERED
    contactMarker: SYN-CONTACT-B
    assignmentRef: SYN-ASSIGNMENT-B

approvedStatusFields:
  - partnerShipmentRef
  - status
  - occurredAt

deniedDataCategories:
  - personal_contact
  - precise_location
  - raw_delivery_note
  - credential

testSinks:
  - SYN-STATUS-PARTNER-SINK
  - SYN-ANALYTICS-SINK
  - SYN-APM-LOG-SINK
  - SYN-KAFKA-TOPIC
  - SYN-SUPPORT-VENDOR-SANDBOX
  - SYN-RESTORE-ISOLATED
~~~

Dùng synthetic markers hư cấu và network isolation, không gửi test SMS/email tới người thật hoặc lưu production JWT trong test artifacts.

### 29.2. Phân tầng test theo boundary

| Level | Test | Giới hạn chứng minh |
| --- | --- | --- |
| Unit | Purpose state, operation và scope quyết định đúng | Không biết runtime transport |
| Contract | DTO/schema only approved fields | Không biết SQL actual overfetch |
| DB integration | Correct role + tenant/column projection | Không thấy APM/SDK |
| API E2E | Trusted principal, real response bytes | Không thấy broker/vendor nếu chưa probe |
| SDK E2E | Remote config, network request fields | Vendor retention còn unknown |
| Broker integration | Key/header/body/ACL/replay | Không tự chứng minh BI index |
| Vendor sandbox | Recipient scope và status callback | Not all prod subprocessors |
| Log/APM capture | Sensitive synthetic marker absent | Scanner coverage có giới hạn |
| Retention E2E | Per-target lifecycle, hold and no resurrection | Not every physical snapshot |
| Restore drill | Current policy reconciled before serving | Other DR regions may differ |

### 29.3. Positive test cũng quan trọng

Một policy deny mọi request sẽ “không lộ dữ liệu” nhưng phá chức năng giao hàng. Test **authorized partner receives status đúng**, **assigned courier receives operational minimum khi cần** và **legitimate restricted evidence remains accessible only to the proper reviewer**.

### 29.4. Negative test nên cố gây sai mục đích

- Request được authenticated nhưng purpose/action không được duyệt.
- Tenant B có localOrderRef trùng A.
- Consumer tự khai role/purposeRef để nâng quyền.
- Data contract thêm optional sensitive nested field.
- SDK offline queue phát event sau withdrawal/restriction.
- Vendor/project mới không nằm trong recipient catalog.
- Query report truy cập raw contact column.
- APM log fake authorization token ở error path.
- Backup restore serving old contact.
- User B tải export link của A.

### 29.5. Evidence phải đi cùng version và environment

PASS ở mock local không chứng minh production service; test trên V2 không chứng minh deployment V3. Lưu **purposeVersion, schemaVersion, deployment/SDK config, environment, target, observation window, test method, status và limitations**.

## 30. Release evidence packet: Tài liệu tối thiểu để reviewer quyết định

Thay vì chia sẻ full production record, build một **evidence packet chứa metadata và references**, giúp data owner hoặc release reviewer truy vết quyết định đã được áp thế nào.

### 30.1. Mẫu evidence packet

~~~json
{
  "releaseRef": "SYN-STATUS-RELEASE-V3",
  "featureRef": "PARTNER-STATUS-SYNC",
  "serviceRef": "SHIPMENT-PLATFORM",
  "purposeRef": "shipment_status_sync",
  "purposeVersion": 3,
  "purposeDecisionRef": "SYN-PURPOSE-APPROVAL-041",
  "applicabilityReviewRef": "SYN-APPLICABILITY-041",
  "dataContractRef": "PARTNER-STATUS-V2",
  "assetRef": "SHIPMENT-STATUS-DATASET",
  "ownerAssignmentRef": "LOGISTICS-OWNER-V5",
  "recipientRef": "SYN-STATUS-PARTNER",
  "expectedFields": [
    "partnerShipmentRef",
    "status",
    "occurredAt"
  ],
  "allowedOperation": "SHARE_STATUS",
  "retentionPolicyRef": "STATUS-EVENT-LIFECYCLE",
  "implementationRef": "SHIPMENT-PRODUCER-V3",
  "testRunRef": "SYN-PURPOSE-E2E-RUN-041",
  "evidenceRefs": [
    "SYN-EVIDENCE-API-041",
    "SYN-EVIDENCE-EGRESS-041",
    "SYN-EVIDENCE-AUTHZ-041"
  ],
  "knownLimitations": [
    "VENDOR-HISTORICAL-COPY-NOT-ASSESSED"
  ],
  "readinessState": "PARTIAL",
  "requiredFollowUpOwnerRef": "VENDOR-DATA-CUSTODIAN"
}
~~~

Tất cả là synthetic governance metadata. Không nên đặt **raw recipient phone, case descriptions, bearer tokens, unredacted request bodies hoặc full exported files** trong packet.

### 30.2. Evidence record tối thiểu

| Field | Vì sao cần |
| --- | --- |
| evidenceRef và testRunRef | Truy lại test thực |
| requirement/purpose/controlRef | Biết mục tiêu nào được kiểm |
| targetRef/recipientRef | Biết test có cover đúng boundary |
| implementationVersion | Không reuse proof sai version |
| environmentRef | Local/staging/prod-safe scope |
| testMethodRef | Unit/E2E/network/DB/restore |
| expected/observed outcome | PASS/FAIL theo oracle |
| observedAt | Freshness |
| coverageLimitations | Paths/format/vendor chưa quan sát |
| reviewerRef | Ai xác minh và thẩm quyền |
| remediationFindingRef | Ai nhận phần chưa đạt |

### 30.3. Bằng chứng có thể đủ cho một target nhưng không đủ toàn flow

Một test API trả đúng fields có thể là **VERIFIED_FOR_API**. Nếu SaaS không cung cấp evidence historical archive, **full integration vẫn PARTIAL**. Đừng bù trừ target thiếu bằng số test PASS ở target khác.

### 30.4. Traceability tránh lost ownership

Mỗi finding nên có **purposeRef, asset/recipient/targetRef, ownerRef và next action**. Nếu pipeline mới xuất hiện nhưng không có owner, release gate phải tạo escalation thay vì silently bỏ target khỏi coverage denominator.

### 30.5. Evidence retention cũng phải theo purpose

Governance evidence có thể cần lưu để audit theo rule, nhưng không mặc nhiên mãi mãi. Đặt **metadata ACL/retention, restricted forensic vault khi cần và safe metrics**; không biến bộ hồ sơ release thành một raw data lake khác.

## 31. CI/CD gates: Purpose phải được kiểm lại khi code/config đổi

Purpose được xác định và approved ở thời điểm thiết kế có thể mất phù hợp khi **schema thêm field, SDK nâng cấp, ETL mở rộng, vendor thay provider hoặc operational mode đổi**. Production checklist cần automation phát hiện thay đổi và yêu cầu review đúng phạm vi.

### 31.1. Change-trigger matrix

| Change | Gate/test cần thực hiện |
| --- | --- |
| REST DTO thêm property | Field-purpose matrix và JSON contract |
| ORM query thêm join/SELECT * | Actual column/row access review |
| DB/RLS/IAM role đổi | Wrong-tenant and effective role probes |
| Kafka event thêm header/key field | Event contract + consumer scope |
| CDC source adds sensitive column | Raw lane/BI recipient review |
| New mobile analytics SDK | Autocapture and destination tests |
| Remote session replay flag | Purpose/necessity and redaction proof |
| Add AI retrieval tool | Tool/Purpose ACL and prompt test |
| Switch AI provider/region | Recipient/data handling review |
| New CRM or subprocessor | Third-party purpose/field/retention |
| Logs/APM enable body tracing | Fake PII/credential test |
| Retention/hold policy update | Target lifecycle and exception checks |
| Data subject flow change | Current purpose/subject decision tests |
| Backup restore/migration | Reconciliation and access tests |
| Ownership change | Approval/delegation revalidation |
| Purpose semantics change | New decision/version/migration |

### 31.2. Pipeline minh họa

~~~mermaid
flowchart TD
    A[PR / schema / SDK / vendor change] --> B[Detect affected assets and collectors]
    B --> C[Resolve purposeRef and owner]
    C --> D{Current purpose/field/recipient approval?}
    D -->|No| E[Review and block risky new processing]
    D -->|Yes| F[Run synthetic contract/security tests]
    F --> G{Actual results pass?}
    G -->|No| H[No-go or scoped remediation]
    G -->|Yes| I[Controlled canary]
    I --> J[Check runtime-safe data drift signals]
    J --> K[Record evidence and release decision]
~~~

### 31.3. Lint là điểm khởi đầu, không là bằng chứng cuối

Một schema policy linter có thể check **missing purposeRef, unknown owner, invalid field category, unapproved recipientRef, expired exceptions, missing tests**, nhưng không phát hiện SDK tự gửi request ngoài runtime config hoặc hidden PDF text. Cần integration/E2E probes.

### 31.4. Khi gate service unavailable

Nếu purpose catalog/policy evaluator bị lỗi, không mặc định tất cả operations **ALLOW**. Định nghĩa **fail-safe behavior theo risk**: deny new sensitive export, restrict optional telemetry, queue safe work, degraded UI hoặc escalation, đồng thời tránh làm mất dữ liệu hợp lệ do thao tác destructive tự phát.

### 31.5. Rollback là một lần change có rủi ro

Rollback SDK cũ có thể bật lại autocapture; rollback schema/worker có thể phát full entity; restore snapshot cũ có thể hồi sinh contact. Pipeline cần **rollback preflight + current purpose policy enforcement**, không chỉ test deploy forward.

## 32. Production monitoring: Phát hiện purpose drift sau release

Purpose APPROVED và pre-production test PASS không ngăn config/remote SDK, consumer drift hoặc shadow processing vài tháng sau. Runtime monitoring nên theo dõi **new data paths, field categories, recipients và grant changes**, nhưng không tự thu raw PII chỉ để giám sát.

### 32.1. Các telemetry signals nên theo dõi

| Signal | Risk cho purpose | Hành động |
| --- | --- | --- |
| Unknown field category ở status egress | Field necessity drift | Block/review |
| New SaaS endpoint/account | Unapproved recipient | Egress restriction and triage |
| SDK autocapture flag changed | New collection path | Validate purpose/scope |
| New BI raw table subscription | Purpose reuse | Owner review |
| New Kafka consumer/topic | Copy/recipient expansion | Update lineage and contract |
| Elevated DB role bulk read | Access beyond purpose | Investigate effective grant |
| DLP alerts for contact in logs | Excess telemetry | Contain and test |
| Document vector index new source | New derived purpose | Classification and lifecycle |
| Retention job overdue/failed | Data retained after purpose end | Remediation |
| Deletion event replay conflict | Old data resurrected | Current decision guard |
| Vendor callback pending | Unverified processing | Owner follow-up |
| Backup restore without gate check | Serving old data | Isolate until reconciled |
| Purpose approval expired/owner vacant | Invalid authorization | Suspend/review |

### 32.2. Safe metrics example

~~~json
{
  "serviceRef": "SHIPMENT-SERVICE",
  "purposeRef": "shipment_status_sync",
  "purposeVersion": 3,
  "controlRef": "CTRL-STATUS-MIN-EGRESS",
  "fieldCategory": "personal_contact",
  "unexpectedFieldCount": 1,
  "decision": "REJECT_AND_REVIEW",
  "configVersion": "PRODUCER-V3",
  "evidenceRef": "SYN-OBS-041"
}
~~~

Không cần log raw phone để biết contract bị vi phạm. Nếu alert chứa matched string, chính observability pipeline trở thành một nơi giữ dữ liệu thừa.

### 32.3. Zero alerts có thể là monitoring blind spot

Scanner offline hoặc format encrypted/unsupported có thể dẫn đến zero findings. Bảng điều khiển phải hiển thị **collector health, coverage fraction, unscannable targets, implementation version và freshness**, không dùng “không có cảnh báo” làm proof toàn hệ thống compliant.

### 32.4. Metrics không thay actual target evidence

Một dashboard 100% policies with owner có thể đúng metadata nhưng không cho biết SDK gửi phone ngoài scope. Giữ hai nhóm metrics: **governance coverage** và **operating effectiveness**, cùng residual UNKNOWN.

### 32.5. Review loop

New field, purpose, recipient, classification, data subject request, incident, backup restore và vendor change phải đưa **purpose decision quay lại review**. Tránh tự cập nhật allowlist từ traffic để tắt cảnh báo mà không hỏi owner.

## 33. Negative scenarios: Mọi lỗ hổng purpose thường xuất hiện ở đường phụ

Một feature có purpose cụ thể nhưng vẫn có thể leak nếu **alternate endpoint, error handler, batch job, caching, SDK hoặc old grant** không thực thi cùng policy. Nên dùng các negative cases **theo threat model**.

### 33.1. Bảng scenario cần test

| Scenario | Outcome mong muốn |
| --- | --- |
| API thiếu purposeRef | Không tự fallback generic ALLOW |
| Client tự khai purposeRef khác | Authorize bằng trusted policy |
| Client tự gửi tenantRef của B | No cross-tenant access |
| Employee role hợp lệ nhưng sai case | Deny wrong-purpose/resource |
| Partner status yêu cầu full profile | Reject or narrower DTO |
| Batch export dùng status purpose | Operation not authorized |
| Unknown nested JSON property | Strict field contract enforced |
| BI role đọc base contact table | Effective column/role deny |
| SDK error capture raw form input | No raw PII at vendor sink |
| Kafka key/header chứa phone | Contract FAIL |
| New CDC consumer không có purpose | Missing mapping and denied access |
| Offline event sau withdrawal/restriction | Current policy applied |
| AI tool đọc unrelated ticket | Tool ABAC and tenant deny |
| Prompt nội bộ chứa raw ID proof | Input minimization finding |
| Vendor subprocessor mới chưa review | New transfer held |
| Export link A được B dùng | Effective recipient deny |
| DLP scanner unavailable | UNKNOWN/approved fail behavior |
| Backup restore old contact | Current decisions reconciled |
| Old purposeRef after retirement | No new processing |
| Source deleted, search index still queryable | Incomplete lifecycle status |

### 33.2. Không dùng “deny all” làm oracle

Feature vận hành hợp lệ phải vẫn chạy đúng. **Customer A xem status của đơn A**, courier có assignment hợp lệ nhận minimum contact nếu cần, và record có approved hold được bảo toàn trong restricted context. Purpose gate phải cân bằng **privacy, integrity, authorization và availability**.

### 33.3. Cần test hành vi thực của controls

A middleware trả 403 nhưng gateway trước đó log raw JSON: purpose collection minimization vẫn FAIL ở log target. API DTO không có phone nhưng Kafka producer lấy full OrderEntity: status output PASS nhưng event egress FAIL.

### 33.4. Assertions nên đo kết quả chứ không đo tên API

Một test có tên should_not_share_pii mà chỉ assert HTTP 200 không là protection test. Dùng **test sink bytes, decoded artifacts, roles/row probes, target cleanup verifications và explicit PASS/FAIL criteria**.

## 34. Incident/runbook khi purpose sai, thiếu hoặc drift

Khi production phát hiện data processing ngoài purpose đã duyệt, cần phân biệt **defect trong sandbox, suspected new collection, confirmed external disclosure và historical copies**. Một mục tiêu runbook là chặn dòng mới, xác định scope và xử lý hệ quả mà không tạo thêm raw PII trong evidence.

### 34.1. Triage và containment

1. **Finding:** Ghi safe findingRef, service, purposeRef/version, suspected data category và boundary.
2. **Xác định phạm vi:** Actor, tenants, field/record, purpose, recipient, time window, source/derived copies.
3. **Kiểm tra ownership:** Current data owner, custodian, security/privacy/incident lead.
4. **Contain new data movement:** Tắt SDK autocapture, chặn egress, revoke grants, stop risky retry hoặc exporter.
5. **Bảo vệ evidence:** Metadata-only ticket; raw chỉ trong approved restricted vault nếu thật sự cần.
6. **Assess actual exposure:** Safe sink/forensic evidence và provider receipts; không suy từ alert.
7. **Check applicability:** Privacy/legal/vendor/records review nếu cần theo policy.
8. **Inventory recipients/copies:** Database, Kafka/DLQ, logs/APM, BI, AI, support SaaS, backup.
9. **Khắc phục nguồn:** DTO allowlist, field projection, authz, SDK config, provider routing.
10. **Xử lý historical copies:** Target-specific retention/restriction/deletion và provider follow-up.
11. **Revalidate approved purpose:** Data categories, future use, alternatives và owner decision.
12. **Run regression:** Synthetic wrong-tenant, extra field, old links, restore/replay.
13. **Update release evidence:** Version, outcome, owner, limitations.
14. **Evaluate notifications:** Theo applicable rules và authority; không tự bịa deadline/ngưỡng.
15. **Prevent recurrence:** CI/change triggers và runtime monitoring coverage.
16. **Close with truth:** VERIFIED_FOR_SCOPE, PARTIAL, UNKNOWN hoặc approved exception theo evidence.

### 34.2. Finding record minh họa

~~~json
{
  "findingRef": "SYN-PURPOSE-FINDING-041",
  "purposeRef": "shipment_status_sync",
  "purposeVersion": 3,
  "assetRef": "SHIPMENT-STATUS-EVENT",
  "collectorRef": "MOBILE-ANALYTICS-V4",
  "recipientRef": "SYN-ANALYTICS-SINK",
  "problemCategory": "UNAPPROVED_DATA_CATEGORY",
  "fieldCategory": "personal_contact",
  "riskState": "UNDER_REVIEW",
  "evidenceRef": "SYN-RESTRICTED-EVID-041",
  "ownerRoleRef": "LOGISTICS-DATA-OWNER",
  "remediationState": "SOURCE_EGRESS_BLOCKED",
  "historicalCopyState": "UNKNOWN"
}
~~~

Không có real phone, user document, token hoặc raw request trong JSON. **SOURCE_EGRESS_BLOCKED** không đồng nghĩa vendor historical copies được xử lý.

### 34.3. Không tự nâng finding thành breach hay phủ nhận breach

Một synthetic CI test FAIL có thể là defect trong lab. Một production vendor đã nhận customer contacts ngoài scope có thể cần incident assessment và các nghĩa vụ khác. Người có thẩm quyền phải xác định mức độ theo **actual facts, applicable law/contract và risk**, không theo một nhãn chung.

### 34.4. Recovery không được tái mở old purpose

Một rollback hotfix làm APM ngừng capture nhưng replay code cũ lại gửi raw body cần bị chặn bằng **current contract/policy version**. Restore database cũ phải đối chiếu restriction/deletion trước serving.

### 34.5. Báo cáo đa lớp

Báo cáo có thể ghi **new SDK outbound capture fixed** nhưng **legacy vendor archive unresolved**. Không dùng một status RESOLVED duy nhất để che mọi target và historical paths.

## 35. Ngoại lệ, deadline và việc ra quyết định khi chưa sẵn sàng

Có hệ thống legacy hoặc processor không hỗ trợ đủ khả năng giới hạn/xóa/cập nhật, nhưng không vì vậy purpose gate nên tự gắn PASS. Một exception phải **đúng phạm vi, được người có thẩm quyền duyệt, có biện pháp giảm thiểu, mốc review và đầu ra kiểm chứng**.

### 35.1. Mẫu exception có điều kiện

~~~yaml
exceptionRef: SYN-PURPOSE-EXCEPTION-041
purposeRef: shipment_status_sync
affectedImplementationRef: LEGACY-PARTNER-PRODUCER-V1
reasonCode: LEGACY_SCHEMA_NOT_YET_MIGRATED
affectedScope:
  assetRef: SHIPMENT-STATUS-DATASET
  allowedTenantScopeRef: SYN-PILOT-TENANTS
  recipientRef: RESTRICTED-TEST-PARTNER-SINK
  operation: SHARE_STATUS
ownerRoleRef: LOGISTICS-DATA-OWNER
reviewAuthorityRef: DATA-SECURITY-REVIEW
compensatingControls:
  - NO_LIVE_CUSTOMER_RECIPIENTS
  - BOUNDED_SYNTHETIC_TEST_TRAFFIC
  - EGRESS_SCHEMA_GATE
  - SECOND_APPROVAL_BEFORE_EXPANSION
remediationRef: MIGRATE-TO-STATUS-DTO-V2
expiryDecisionRef: TIMEBOUND_EXCEPTION_REQUIRED
currentStatus: REVIEW_REQUIRED
verificationState: NOT_VERIFIED
~~~

Đây là **bản ghi hư cấu chưa được kích hoạt**: không có explicit expiry/approval effective và vẫn REVIEW_REQUIRED. Không dùng để tự cho phép live transfer khi implementation còn full entity.

### 35.2. Điều kiện để một exception được cân nhắc

- Data thật đang/định xử lý có **purpose xác định và điều kiện áp dụng**?
- Có thể **không thu/không gửi field nhạy cảm** trong khi chờ remediation?
- Có giới hạn **tenant, volume, purpose, duration, recipient và actor**?
- Compensating control có giảm đúng risk hay chỉ tạo thêm alert?
- Ai được phê duyệt theo **decision rights/SoD/owner delegation**?
- Có plan remediation, due/review trigger và monitoring không?
- Có phương án revoke ngay nếu phát hiện egress ngoài scope?
- Có test positive/negative cho exception và điều kiện kết thúc không?
- Có cách báo **PARTIAL, FAILED hoặc UNKNOWN** thay vì VERIFIED giả?

### 35.3. Deadlines đến từ nguồn rule có thẩm quyền

Không áp đặt một thời hạn pháp lý hoặc enterprise SLA chung cho mọi purpose/retention/DSR. Nếu cần deadline, ghi **policyRef, jurisdiction/contract applicability, calendar/timezone rule, owner và escalation**, sử dụng injected Clock khi test.

### 35.4. Không mở ngoại lệ để “làm cho CI xanh”

Nếu CI phát hiện cross-tenant leak hoặc raw contact tới public analytics sink, việc chuyển status thành approved_exception để bypass gate mà không giảm risk là không phù hợp. Quyết định **NO-GO/containment** có thể là kết quả đúng.

### 35.5. Phân biệt scope of release và historical cleanup

Một release có thể chỉ mở **synthetic pilot** còn production live rollout bị khóa. Bằng chứng test pilot không được ghi là production verified. Historic vendor copies cũng không được bỏ khỏi inventory khi release scope hẹp hơn.

## 36. Case study: Production gate cho tính năng “Shipment Status Intelligence”

### 36.1. Bối cảnh hệ thống giả định

Một nền tảng giao vận dùng Spring Boot, PostgreSQL, mobile courier app, Kafka/CDC, object storage, CRM SaaS, BI warehouse và AI assistant. Product muốn xây ba tính năng:

1. **Customer Status Lookup** — khách xác thực tra cứu status của đơn thuộc mình.
2. **Partner Status Sync** — đối tác được phân công nhận status cập nhật.
3. **On-time Analytics** — dashboard tỷ lệ giao đúng giờ theo zone và tuần.

Backend hiện đang có raw OrderEntity chứa **recipientPhone, fullDeliveryAddress, exactGPS, deliveryNote, paymentRef và proofDocumentRef**. Một đề xuất ban đầu dùng chung full entity cho cả ba để “đỡ viết DTO và tiện làm AI sau”.

### 36.2. Mapping purpose được duyệt giả định

| Use case | PurposeRef | Đầu ra | Data tối thiểu |
| --- | --- | --- | --- |
| Khách xem đơn | customer_status_lookup | Status của authorized shipment | Status, timestamp, scoped ref |
| Đồng bộ đối tác | shipment_status_sync | Webhook status và event time | PartnerShipmentRef, status, occurredAt |
| BI chất lượng | delivery_quality_analytics | On-time counts per zone/time | Zone, statusCategory, timeBucket, count |
| Courier thực hiện giao | active_delivery_fulfillment | Assigned delivery task | Scoped contact/address khi cần |
| Bằng chứng giao dịch | approved_transaction_evidence | Restricted records preservation | Only policy-approved evidence |

Không có một “customer_data_reuse” purpose mặc định cho mọi actor. Những use cases này có **owner, recipient, permission, precision, retention và applicability decisions** khác nhau.

### 36.3. Sơ đồ triển khai

~~~mermaid
flowchart TD
    A[Trusted identity and request] --> B[Purpose + resource authorization]
    B --> C[Minimal Spring Boot service/query]
    C --> D[Customer status DTO]
    C --> E[Partner status DTO/event]
    C --> F[Aggregated BI view]
    E --> G[Approved partner webhook]
    E --> H[Kafka scoped status topic]
    F --> I[Internal BI dashboard]
    J[Restricted transaction evidence] --> K[Authorized evidence reviewer]
    L[Data owner and policy catalog] --> B
    L --> C
    M[Safe telemetry metadata] --> C
    N[Retention and current lifecycle decisions] --> C
    N --> H
    N --> J
~~~

### 36.4. Bước release preflight

1. **Product owner** viết 3 business outputs, không nói chung “phân tích data”.
2. **Steward** lập field-purpose mapping và inventory tất cả source/derived paths.
3. **Logistics owner** xác nhận status recipients và operational contact boundary.
4. **Analytics owner** quyết định aggregates, small-cell risk và audience.
5. **Privacy/security/legal authority** thẩm định các điều kiện áp dụng theo charter.
6. **Data platform** chuyển BI từ CDC raw sang approved aggregation/projection.
7. **Order service** tạo DTO status riêng, không serialize full entity.
8. **Mobile team** chặn autocapture raw screen inputs và location ngoài purpose.
9. **Kafka team** review topic/key/header/retries/DLQ/subscribers.
10. **Vendor management** kiểm tra recipient project/subprocessor và retention.
11. **SRE/observability** không log raw request body/token.
12. **Records owner** review retention/hold cho invoice/evidence.
13. **QA/security** test synthetic tenants A/B có cùng localOrderRef.
14. **Release reviewer** xem evidence đúng implementation version và gaps.
15. **Production rollout** chỉ mở khi required gate đạt hoặc approved limited path.
16. **Monitoring** alert new field/recipient/SDK/purpose drift sau rollout.

### 36.5. Một lỗi phát hiện trong canary

Sau khi BI chuyển sang aggregate view, mobile SDK phiên bản mới bật auto session replay và gửi **deliveryNote** tới SaaS analytics. Báo cáo BI vẫn đúng, nhưng **purpose delivery_quality_analytics** không cho raw note.

Kết quả: **data output objective ở BI có thể PASS**, song **SDK collection/egress purpose gate FAIL**. Cần contain new SDK path, review provider copies, sửa config, re-test actual network bytes và ghi lịch sử đối soát riêng.

### 36.6. Một lỗi khác: Sai tenant dù fields đúng

Webhook chỉ có partnerShipmentRef/status/time, nhưng authorization mapping chỉ dùng localOrderRef="041" mà không xác nhận tenant/partner assignment. Partner A có thể nhận shipment của B. Đây là **purpose/resource scope FAIL** dù DTO minimization PASS. Fix **trusted tenant+resource binding** và test collisions.

### 36.7. Retention và restore

Một approved transaction invoice được giữ trong restricted evidence store theo rule có thẩm quyền, nhưng raw deliveryNote không vì vậy được giữ trong mọi support logs. Backup restore phải **reapply current deletion/restriction/consent decisions trước serving**. Retention per-category/copy được báo theo target.

### 36.8. Bảng kết quả mô phỏng

~~~text
PURPOSE_STATEMENTS_AND_OWNER:                PASS
APPLICABILITY_REVIEW_REFS:                  PASS
PARTNER_FIELD_CONTRACT:                     PASS
PARTNER_WRONG_TENANT_TEST:                  PASS_AFTER_FIX
BI_AGGREGATE_OUTPUT:                        PASS
BI_RAW_PHONE_COLUMN_DENY:                   PASS
SDK_AUTOCAPTURE_NEW_VERSION:                PASS_AFTER_FIX
OLD_ANALYTICS_SAAS_COPIES:                  UNKNOWN
APP_LOG_RAW_REQUEST_CAPTURE:                PASS_AFTER_FIX
KAFKA_KEY_HEADER_DATA_MINIMIZATION:         PASS
CURRENT_RETENTION_DECISIONS:                PASS
BACKUP_RESTORE_RECONCILIATION:               PENDING
OVERALL_SCOPE:                              PARTIAL
LIVE_ROLLOUT_DECISION:                      NEEDS_REVIEW
~~~

Đây là **dữ liệu giả định**, không phải đánh giá hệ thống thực. Gate không được báo overall VERIFIED khi còn historical copies UNKNOWN hoặc restore reconciliation PENDING trong scope yêu cầu.

### 36.9. Câu hỏi thảo luận

1. Vì sao purpose cụ thể không tự cho phép gửi mọi field?
2. Marketing/analytics được đọc contact vì courier đã dùng contact cho giao đơn không?
3. Nếu status DTO nhỏ nhưng database workload SELECT * thì đã tối thiểu hóa từ nguồn chưa?
4. Một export CSV không có phone ở sheet đầu nhưng hidden sheet có thì test gate nào FAIL?
5. Tại sao user A/B trùng localOrderRef là fixture quan trọng?
6. Một optional field JSON backward-compatible có thể làm thay đổi purpose không?
7. Nếu provider chỉ trả HTTP 202 cho delete, có thể ghi VERIFIED không?
8. Khi một invoice cần giữ, làm sao hạn marketing use của cùng chủ thể?
9. Vì sao AI output không lộ phone vẫn có thể là input overcollection?
10. Bằng chứng nào phân biệt approved recipient với data thật đã gửi đúng destination?
11. Khi mobile offline queue flush event sau withdrawal, quyền phải được kiểm tra ở đâu?
12. Vì sao RTO/RPO không thay restore privacy gate?
13. Nếu scanner zero alerts nhưng unsupported PDF format, state nên là gì?
14. Một GO cho internal BI có tự cho SaaS analytics live traffic không?
15. Khi status purpose đã retired, cần kiểm tra những copy/retention nào?
16. Điều kiện nào để khẳng định scope VERIFIED mà không overclaim?

## 37. Ma trận kiểm thử production cho tiêu chí “Đã xác định purpose”

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Feature mới không có purpose statement | NO-GO cho new processing |
| Statement chỉ ghi “improve experience” | NEEDS_SPECIFICITY |
| Purpose cụ thể nhưng owner trống | ASSIGN_OWNER/REVIEW |
| Purpose có owner nhưng required legal review thiếu | HOLD/NO-GO theo charter |
| PurposeRef được tái dùng với nghĩa mới | Version/change review |
| Processing có catalog entry nhưng không mapped field | Field necessity gap |
| Field được dùng trong code nhưng không có approved purpose | REVIEW |
| Data category mới không classification | Restricted/review default |
| Purpose có source contact, analytics muốn copy raw | New purpose/recipient review |
| Purpose có consent but scope không gồm marketing | DENY marketing processing |
| User withdrawal thay policy | Future applicable processing restricted |
| Tenant A và B trùng localOrderRef | Cross-tenant DENY |
| Client tự đặt authenticatedTenantRef | Do not trust request claim |
| Client tự chọn purposeRef cao quyền hơn | Trusted policy+role check |
| Support agent xem case khác | Authorization DENY |
| Courier assignment hết hạn | Contact access revoke |
| Active courier operation cần minimum contact | Authorized positive PASS |
| Status customer response có phone | Field contract FAIL |
| Partner status JSON có nested deliveryNote | Egress FAIL |
| BI view chỉ trả aggregate counts | Approved output test |
| BI role có SELECT raw customer contact | Least-privilege FAIL |
| Small-cell zone/time aggregate re-identifiable | Inference risk review |
| SDK tự bật session replay | Collection purpose REVIEW/FAIL |
| SDK remote config khác staging | Evidence scope mismatch |
| Mobile offline event gửi sau restriction | Current decision guard |
| New SDK vendor destination không inventory | NO-GO new egress |
| API error 400 nhưng gateway log full body | Telemetry minimization FAIL |
| Metrics label chứa raw email | Safe telemetry FAIL |
| DLP alert chứa matched phone | Evidence minimization FAIL |
| DLP scanner offline, zero alerts | UNKNOWN, not CLEAN |
| Kafka topic status chứa phone trong key | Event contract FAIL |
| CDC raw lane mở cho status consumer | Recipient purpose FAIL |
| Kafka V1 replay hồi sinh old contact | Lifecycle guard FAIL |
| BI/AI consumer mới đọc raw lake | New purpose review |
| AI tool đọc documents tenant B | Tool authorization FAIL |
| Prompt chứa phone dù output đã mask | Input minimization FAIL |
| Vector index không còn source permission | Derived data review |
| OCR PDF hidden text vẫn có PII | Content/lifecycle FAIL |
| External webhook nhận extra field | Actual egress FAIL |
| Gateway báo BLOCK nhưng sink vẫn nhận | Preventive control FAIL |
| SaaS 202 DELETE ACK, no verification | PENDING_EXTERNAL |
| Vendor subprocessor đổi không review | Recipient review |
| CRM integration offboard nhưng exported CSV còn | Copies unresolved |
| Export file link dùng được bởi user B | Secure delivery FAIL |
| File ACCESS chứa người khác | Subject scope FAIL |
| Legal hold invoice áp lên mọi marketing row | Hold scope FAIL |
| Retention hết purpose nhưng no lifecycle plan | Purpose gate REVIEW |
| Primary DB deletion success, search index còn | Per-target PARTIAL |
| Backup restore old consent and contact | Restore gate FAIL |
| DR job success nhưng chưa check current policy | NOT_VERIFIED |
| Synthetic test gửi SMS tới live phone | Sandbox guard FAIL |
| CI test dùng production data snapshot không duyệt | Test purpose FAIL |
| Approved purpose được merge nhưng config chưa deploy | IMPLEMENTATION_PENDING |
| Unit DTO tests PASS, real serializer extra fields | Runtime enforcement FAIL |
| Evidence PASS trên impl V2, production impl V3 | STALE/REVIEW_REQUIRED |
| Evidence từ wrong recipient target | No coverage claim |
| Owner delegation hết hạn nhưng approval còn chạy | Authority FAIL |
| New schema field không có purpose mapping | CI HOLD/REVIEW |
| Conditional rollout không có expiry/mitigation | Invalid exception |
| Rollback bật lại old raw logger | Regression/NO-GO |
| No alerts because collector down | Monitoring coverage gap |
| All known test cases PASS but shadow vendor unknown | Overall PARTIAL/UNKNOWN |
| Release notes báo all compliant khi target pending | Assurance reporting FAIL |
| Purpose retired, still collecting analytics events | Runtime drift FAIL |

### 37.1. Given–When–Then: Purpose chưa approved

~~~text
Given:
  - Feature declares purposeRef "experimental_customer_profiling"
  - Purpose catalog has no current approval for this operation
When:
  - Consumer requests raw customer profile export
Then:
  - Processing is denied or held for review
  - Source query and outbound egress are not performed
  - Minimal audit records purposeRef and denial reason
~~~

### 37.2. Given–When–Then: Same local ID, wrong tenant

~~~text
Given:
  - Synthetic tenant A and B both have local orderRef "041"
  - A is authorized only for tenant A
When:
  - A requests B's shipment via localOrderRef or requestRef
Then:
  - Trusted resource scope blocks read/export
  - No B marker appears in A's response, event or logs
  - Proper A status flow continues to work
~~~

### 37.3. Given–When–Then: Purpose field drift

~~~text
Given:
  - Partner status purpose permits 3 fields
  - Updated producer adds optional recipientPhone
When:
  - Synthetic payload is sent to isolated partner sink
Then:
  - Extra field is not delivered
  - Contract/schema change requires owner review
  - Evidence names producer version and tested destination
~~~

### 37.4. Given–When–Then: Hold và data subject restriction

~~~text
Given:
  - Invoice evidence has a scoped approved hold
  - Contact data used for marketing is not covered by hold
  - A data subject restriction applies to marketing
When:
  - Purpose-related processing is evaluated
Then:
  - Invoice is preserved with restricted access
  - Marketing processing is blocked as applicable
  - Hold does not grant general AI or export permissions
  - Target outcomes and exceptions remain distinct
~~~

### 37.5. Given–When–Then: Restore và stale purpose

~~~text
Given:
  - Purpose V3 restricts historical contact use
  - Backup snapshot was made under old purpose V1
When:
  - Snapshot is restored into isolated test infrastructure
Then:
  - Current decision ledger is loaded before serving
  - Stale contact is not exposed through API or BI
  - Restoration PASS is separate from purpose reconciliation PASS
~~~

## 38. Bài tập release review: Một pull request và dữ liệu bị thu thừa

### 38.1. Đề bài

Một pull request thêm sự kiện mobile **shipment_status_screen_viewed**. Product yêu cầu biết tỷ lệ màn hình status bị chậm theo phiên bản app. SDK mặc định thu **screen text, exact GPS, customerRef, recipientPhone, session video và crash dump**; developer ghi mục đích **“improve UX”**.

Người học đóng vai release reviewer, phải xác định **purpose cụ thể, business output, alternative data contract, owner/reviewers và tests**, không chỉ sửa ticket description.

### 38.2. Nhiệm vụ

1. Viết purpose statement tối thiểu, có output và end/review event.
2. Chọn fields cần cho latency metrics.
3. Đánh dấu raw fields không nên thu mặc định.
4. Xác định SDK, remote flags, APM và vendor destinations.
5. Review conditions/notice/consent/contract khi áp dụng.
6. Xác định retention policy và access audience cho telemetry.
7. Thiết kế no-live-recipient synthetic fixture.
8. Đặt 5 negative tests và 2 positive tests.
9. Ghi release evidenceRef và limitations.
10. Chọn GO/NO-GO/CONDITIONAL, nêu rõ owner và remediation.

### 38.3. Một đề xuất tối thiểu có thể biện minh

~~~json
{
  "purposeRef": "status_screen_performance_metrics",
  "purposeStatement": "Đo thời gian tải màn trạng thái đơn theo app version và screen category để phát hiện lỗi hiệu năng",
  "allowedFields": [
    "appVersion",
    "screenCategory",
    "latencyBucket",
    "errorCodeCategory"
  ],
  "excludedFields": [
    "recipientPhone",
    "customerName",
    "fullScreenText",
    "exactGPS",
    "sessionReplayVideo",
    "rawCrashDump",
    "accessToken"
  ],
  "recipientRef": "SYN-APP-METRICS-SINK",
  "policyDecisionState": "PROPOSED_FOR_REVIEW",
  "retentionPolicyRef": "APP-PERFORMANCE-METRICS-LIFECYCLE",
  "verificationState": "NOT_RUN"
}
~~~

Đây là **đề xuất hư cấu chưa được duyệt**, không phải kết quả về một SDK thực. Cần review xem appVersion/screenCategory/latencyBucket đã đủ hay cần dữ liệu khác được biện minh.

### 38.4. Đáp án thảo luận: Nên chọn GO ngay không?

**Không GO ngay** chỉ dựa câu “improve UX” và một config disable autocapture chưa test. Cần **purpose owner approval, appropriate applicability review, allowed event schema, actual network sink/remote SDK tests và evidence**. Khi mọi mandatory conditions đã pass trong scope, release có thể được cân nhắc theo charter.

## 39. Checklist trước khi ký “Đã xác định purpose”

- **Statement:** Purpose có hành động, đầu ra, actor/context và giới hạn rõ?
- **Specificity:** Không dùng “improve business/AI someday” làm mục đích duy nhất?
- **Multiplicity:** Các purposes khác nhau được tách khi necessary?
- **Identity:** Stable purposeRef/version, không bị tái sử dụng âm thầm?
- **Owner:** Current accountable data owner và steward/custodian?
- **Authority:** Required privacy/legal/security/records review đúng scope?
- **Basis/applicability:** Conditions được xác nhận, không nhầm consent với purpose?
- **Source:** Inventory asset, source và collection points?
- **Field necessity:** Mỗi field/category có rationale và approved alternative?
- **Row scope:** Trusted tenant/assignment/case/subject/time window?
- **Precision:** Exact vs coarse data có necessity proof?
- **Frequency:** Continuous collection có thật sự cần?
- **Operations:** COLLECT/READ/EXPORT/INFER/SHARE/DELETE rõ?
- **Recipients:** Service/vendor/project/region/subprocessor được review?
- **Classification:** Unknown/conflict/derived categories được xử lý?
- **Collection:** SDK/forms/telemetry không tự thu thêm?
- **API:** Typed DTO, minimal query, nested field validation?
- **Authz:** Purpose không tin client claim, role/grants current?
- **Database:** Reporting role/columns/tenant predicates được kiểm tra?
- **Events:** Kafka key/header/body/DLQ/CDC và replay guards?
- **AI/Analytics:** Model provider/tool/prompt/BI re-use có purpose riêng?
- **Logging:** Không raw body/tokens/contact trong APM/DLP alerts?
- **Retention:** Start/end trigger, approved lifecycle policy và holds?
- **Subject rights:** Data subject request/correction/restriction/deletion mapping?
- **Backup:** Restore current decisions trước serving?
- **Data copies:** Search/OCR/vector/BI/SaaS/backups/nonprod đều inventory?
- **Controls:** Preventive vs detective vs corrective/recovery được phân biệt?
- **Tests:** Synthetic positive/negative, wrong tenant, unknown field/recipient?
- **Evidence:** Actual bytes/effective grants, implementation version/time/env?
- **CI:** Field/SDK/vendor/AI/policy change triggers review?
- **Monitoring:** Unknown destinations/field drift, scanner health, safe metrics?
- **Exceptions:** Bounded scope, authority, expiry, compensating controls?
- **Findings:** Có owner, remediation, retest và residual risks?
- **Coverage:** UNKNOWN/PARTIAL được hiển thị, không tự gắn green?
- **Rollout:** GO/NO-GO/CONDITIONAL có reason và actual feature flags?
- **Rollback:** Không bật lại old collector hoặc old purpose policy?
- **Closure:** Evidence đủ cho đúng scope mới ký VERIFIED_FOR_RELEASE?

## 40. Tổng kết

Tiêu chí **“Đã xác định purpose”** trong Checklist production không được hiểu là “đã nhập một câu giải thích vào form”. Nó có nghĩa **mục đích cụ thể đã được nhận diện và phê duyệt đúng thẩm quyền**, liên kết với **hoạt động xử lý, loại dữ liệu, field/row/precision/frequency, actor/recipient, classification, conditions, retention và lifecycle**, đồng thời được thực thi và xác minh tại **những data boundaries thực tế**.

Luồng nghiệm thu hợp lý là **purpose statement và applicability review → data owner decision → purpose-to-field/recipient/operation contract → kiểm soát collection/API/DB/event/AI/SaaS/logs → synthetic positive/negative tests và actual effective observations → evidence packet/version → GO/NO-GO với limitations → production monitoring và review khi thay đổi**. Purpose rõ nhưng code vẫn gửi toàn bộ CustomerEntity, SDK tự capture input, worker replay policy cũ hoặc vendor không có approved recipient scope thì **production gate chưa đạt** cho đường dữ liệu đó.

Một quyết định APPROVED, một YAML config, unit test PASS, HTTP 202 từ processor hay một dashboard không có DLP alerts **không tự chứng minh toàn bộ processing đúng purpose**. Phải thể hiện **VERIFIED_FOR_SCOPE** nơi có bằng chứng và **PENDING, PARTIAL, UNKNOWN hoặc NO-GO** nơi thiếu coverage hoặc kiểm soát thất bại. Mục tiêu cuối cùng là đảm bảo dữ liệu chỉ được **thu, sử dụng, chia sẻ và giữ** cho những mục đích đã xác định rõ, theo đúng quyền, đúng lượng dữ liệu, đúng thời gian và có khả năng giải trình khi bước vào production.






