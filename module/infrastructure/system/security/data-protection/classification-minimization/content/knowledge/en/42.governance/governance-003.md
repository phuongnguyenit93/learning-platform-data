# Data owner accountability: Trách nhiệm giải trình của chủ sở hữu dữ liệu trong phân loại và tối thiểu hóa

> **Chương:** Governance  
> **Chủ đề:** Data owner accountability  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **data owner accountability** và phân biệt người chịu trách nhiệm giải trình với **data steward, technical custodian, service owner, security/privacy team và các vai trò pháp lý**.
2. Xác định owner cho **dataset, domain, field, purpose, processing activity, consumer/recipient và bản sao dẫn xuất**, tránh trường hợp “có người quản lý server nhưng không ai quyết định dữ liệu có cần thiết không”.
3. Xây dựng **ownership registry, RACI, decision rights, delegated approval, fallback/escalation** và nguyên tắc tránh xung đột lợi ích.
4. Thiết kế workflow để owner phê duyệt **classification, field necessity, collection scope, access, internal reuse, third-party sharing, retention, deletion và exceptions**.
5. Phân biệt **owner approval** với **technical enforcement** và **independent verification**; không dùng một chữ ký hoặc ticket DONE để kết luận mọi hệ thống đã tuân thủ.
6. Liên kết quyết định của owner với **policy version, source/recipient/purpose/field/record scope, hiệu lực, thời điểm review và bằng chứng**.
7. Kiểm thử owner accountability qua **schema drift, SDK autocapture, raw logs, database overfetch, CDC, AI/RAG, analytics, SaaS và backup/restore**.
8. Đánh giá trách nhiệm khi xử lý **yêu cầu của chủ thể dữ liệu, incident, quyền truy cập khẩn cấp, legal hold, retention exception và external processors**.
9. Thiết kế **decision ledger, audit metadata tối thiểu, policy-as-code YAML, SQL PostgreSQL, Java/Spring Boot và JUnit** với ví dụ hư cấu.
10. Đo hiệu quả governance bằng **ownership coverage, quyết định quá hạn, unapproved fields, exception age, target verification và residual unknowns**, không chỉ đếm số tickets được đóng.
11. Thực hành case study logistics đa tenant và xây dựng checklist cho owner khi phê duyệt thay đổi dữ liệu.
12. Phân biệt chuẩn mực điều hành nội bộ với **nghĩa vụ pháp lý/hợp đồng áp dụng**; không suy mọi tổ chức có một cấu trúc chức danh hay thời hạn phê duyệt cố định.

## 1. Data owner accountability là gì?

**Data owner accountability** là cơ chế một người hoặc vai trò được tổ chức chỉ định **có thẩm quyền đưa ra hoặc chịu trách nhiệm cuối cùng cho những quyết định về dữ liệu trong phạm vi đã xác định**, với lý do, giới hạn và bằng chứng có thể kiểm tra. Nó không nhất thiết nghĩa người đó **tạo, sở hữu tài sản pháp lý, trực tiếp lưu trữ, thực thi SQL hay chịu mọi nghĩa vụ pháp luật cá nhân**.

Trong module này, câu hỏi cốt lõi của data owner là:

> “Dữ liệu này phục vụ mục đích gì, cần đến mức nào, ai được xử lý/chia sẻ trong bao lâu, và bằng chứng nào cho thấy quyết định đã được thực hiện?”

Một đội platform có thể vận hành PostgreSQL rất tốt nhưng không biết **recipientPhone có cần cho dashboard trạng thái giao hàng**. Một data scientist có thể dùng đúng service account nhưng vẫn chọn **toàn bộ hồ sơ khách** khi chỉ cần tổng số đơn. Trách nhiệm owner cần **kết nối business purpose với controls kỹ thuật**.

### 1.1. Một quyết định owner có ba phần

1. **Justification:** Mục đích được duyệt, tác dụng nghiệp vụ, đánh giá sensitivity và field/record necessity.
2. **Authorization:** Ai có quyền dùng dữ liệu nào, cho operation và recipient nào, trong thời hạn/điều kiện nào.
3. **Assurance:** Kết quả thực thi, nguồn evidence, giới hạn quan sát và thời điểm phải xem xét lại.

Chỉ có phê duyệt trên giấy chưa đủ. Nếu SDK analytics vẫn gửi raw phone, owner approval cho “tối thiểu hóa” là **ý định**, còn hệ thống chưa chứng minh tuân thủ.

### 1.2. Accountability không phải một cờ isOwner

Một Boolean trong bảng dữ liệu như ownerApproved=true không nói **ai duyệt, được duyệt cho mục đích nào, data version nào, người nhận nào, có ngày hết hạn không, quyết định có xung đột hay bằng chứng thực thi chưa**. Cần một **decision record có phạm vi** và workflow phù hợp.

### 1.3. Governance không thay trách nhiệm pháp lý

Trong một số hệ sinh thái, thuật ngữ “data controller”, “processor” hoặc “DPO” có ý nghĩa pháp lý riêng. Chức danh **data owner nội bộ** không tự đồng nghĩa các vai trò đó, và được chỉ định owner không giải phóng tổ chức khỏi trách nhiệm được luật/hợp đồng quy định. Bài tập trung vào **operating governance**; những điều kiện pháp lý cụ thể cần được xác nhận cho từng tình huống.

## 2. Phân biệt data owner với steward, custodian và các vai trò khác

| Vai trò | Quyết định/chịu trách nhiệm chính | Điều không được suy |
| --- | --- | --- |
| **Business data owner** | Mục đích sử dụng, nhu cầu fields, phân loại/chia sẻ/retention trong thẩm quyền | Tự vận hành database hoặc tự duyệt ngoại lệ pháp lý |
| Data steward | Duy trì định nghĩa, chất lượng, inventory, data contract, thực hiện review | Được tự nâng nhãn hoặc mở recipient ngoài delegated scope |
| Technical custodian/platform | Lưu trữ, mã hóa, backup, IAM, pipelines và kỹ thuật thực thi | Được tự cho phép mọi data collection chỉ vì có admin access |
| Service/product owner | Tính năng, SLA, hoạt động service, trách nhiệm triển khai | Đồng nghĩa owner mọi dataset được service đọc |
| Security team | Risk assessment, guardrails, incident response, độc lập kiểm tra controls | Thay business owner xác định utility của từng field |
| Privacy/legal | Quy tắc pháp lý, quyền data subject, hold/exception và tư vấn/approval khi được giao | Tự biết mọi technical copies nếu không có lineage |
| Compliance/audit | Review chứng cứ, kiểm tra process và adequacy | Người phê duyệt mọi request nghiệp vụ |
| Data engineer | ETL, schema, quality, lineage và projection | Có thể tự quyết định chia sẻ raw PII cho BI |
| Domain architect | Boundaries và integration design | Tự gán classification “Public” vì API là public |
| Processor/vendor | Xử lý theo contractual scope/role | Chủ sở hữu quyết định của tổ chức với mọi data |

### 2.1. Owner không phải “người có nhiều quyền nhất”

Một DBA có đặc quyền kỹ thuật để đọc/xóa records nhưng không tự có **business purpose** cho hành động đó. Ngược lại, owner có quyền phê duyệt scope nhưng **không nên có quyền bypass mọi kiểm soát** hoặc trực tiếp xem raw secrets.

### 2.2. Steward và owner phối hợp thế nào?

Steward chuẩn bị **inventory, field descriptions, access reports, lineage, proposed classifications, change impacts**. Owner xem xét **purpose và need-to-know** rồi quyết định hoặc chuyển đúng approver. Custodian triển khai **DTO/SQL view/IAM/retention jobs**, verifier kiểm tra **effective state**. Một người có thể kiêm nhiều vai trò trong tổ chức nhỏ, nhưng phải **ghi rõ separation/compensating review** cho quyết định rủi ro cao.

### 2.3. Không chỉ định owner theo tên cột “created_by”

Người tạo bảng hoặc người tải file đầu tiên thường không phải business owner suốt vòng đời. Owner cần có **quyền quyết định trong domain và trách nhiệm hiện hành**, có quy trình thay người khi đổi đội hoặc nghỉ việc.

## 3. Ranh giới ownership: Data asset, purpose, recipient và lifecycle

Một “Customer” entity có thể được dùng cho checkout, delivery, support, analytics và legal evidence. Nếu gán một global owner nhưng không chia rõ **decision rights theo context**, owner có thể duyệt quá rộng hoặc không chịu trách nhiệm cho downstream copies.

### 3.1. Nhiều chiều cần mô tả

| Chiều | Câu hỏi |
| --- | --- |
| Data asset/domain | Chủ chịu trách nhiệm business meaning của Order/Customer/Payment là ai? |
| Field/category | recipientPhone, GPS, deliveryNote, image evidence thuộc classification nào? |
| Purpose/processing | Fulfillment, anti-fraud, marketing, AI support có được sử dụng field không? |
| Record scope | Tenant/case/assignment/time-window nào được áp? |
| Collection point | Form, SDK, API, OCR, event producer, ETL có thu những gì? |
| Consumer/recipient | Service, team, vendor/project/account nào được nhận? |
| Operations | Read, update, export, infer, share, delete, restrict khác nhau không? |
| Retention/hold | Mốc bắt đầu và chính sách lưu/ngoại lệ theo asset/copy? |
| Derived/backup targets | Ai chịu trách nhiệm về search index, analytics, DLQ, backups? |
| Region/subprocessor | Data đi đâu, ai có quyền approve transfer? |
| Version/time | Decision có hiệu lực đến khi nào hoặc cần re-review vì thay đổi nào? |

### 3.2. Data owner không thể chịu trách nhiệm nếu không có scope

“Head of Data owns everything” mà không có **scope, delegated decision table, owner backup, tài sản được quản lý và evidence paths** khó vận hành. Thiết kế owner theo **assetRef + domainRef + purposeRef + decisionType** ở mức đủ chi tiết để tránh vùng trống.

### 3.3. Một subject record có thể có nhiều chủ sở hữu quyết định

OrderStatus có thể thuộc Logistics, PaymentSettlement thuộc Finance, customer consent thuộc Privacy/Marketing policy owner; một event tổng hợp cả ba không được tự cấp quyền theo người “own API endpoint”. Hãy xác định **contributing owners** và cách giải quyết xung đột trong data contract.

## 4. Data owner accountability xuyên vòng đời

~~~mermaid
flowchart TD
    A[Asset inventory and lineage] --> B[Assigned accountable owner]
    B --> C[Classification and purpose decisions]
    C --> D[Minimize fields, rows, precision and copies]
    D --> E[Access and sharing contracts]
    E --> F[Enforce in API, DB, events and SDK]
    F --> G[Observe drift and actual use]
    G --> H[Retention, holds and subject requests]
    H --> I[Deletion, restrictions and restore controls]
    I --> J[Per-target evidence and review]
    J --> C
~~~

### 4.1. Owner không chỉ xuất hiện ở bước approval

- **Trước thu thập:** Xác định phải thu field nào, ở precision/tần suất nào.
- **Khi lưu/đọc:** Phân loại, ai có quyền, làm sao cô lập tenant.
- **Khi chia sẻ:** Recipient-specific field/row allowlist và purpose.
- **Khi biến đổi:** Derived data, search/AI/analytics có còn linkable không.
- **Khi retention hết:** Giữ/xóa/restrict theo policy và ngoại lệ.
- **Khi có yêu cầu/sự cố:** Quyết định scope, phối hợp kỹ thuật, kiểm tra copies.
- **Khi hệ thống thay đổi:** Re-review schema, new SDK, vendor, data type, restore.
- **Khi kết thúc xử lý:** Chấp nhận/đánh dấu residual UNKNOWN và bằng chứng đúng phạm vi.

### 4.2. Trách nhiệm giải trình không đồng nghĩa tự mình làm mọi thao tác

Owner có thể giao stewards chuẩn bị review và data engineers triển khai. Nhưng **delegation phải có phạm vi và accountability có thể truy nguyên**; không chuyển hết trách nhiệm sang người viết SQL sau khi owner phê duyệt một data flow rộng.

### 4.3. Nguyên tắc “approved but not verified”

Một request được duyệt không có nghĩa production đã phát đúng fields. Data owner phải có **feedback loop từ enforcement và monitoring**, nhất là ở các đường khó nhìn: SDK analytics, APM, CDC, vendor và AI tool.

## 5. Xây dựng data ownership registry

Không có ownership registry, một privacy incident thường trở thành chuỗi chuyển ticket giữa các team. Catalog tối thiểu nên có đủ thông tin **ai được yêu cầu quyết định và ai xác minh**.

### 5.1. Fields gợi ý

| Field | Ý nghĩa |
| --- | --- |
| assetRef / domainRef | Data object hoặc nhóm được quản trị |
| ownerRoleRef / accountableOwnerRef | Vai trò/người hiện hành chịu trách nhiệm |
| backupOwnerRef | Người thay thế có quyền trong phạm vi |
| stewardRef | Người duy trì metadata và điều phối |
| technicalCustodianRef | Team vận hành storage/processing |
| classificationPolicyRef | Taxonomy và mức nhạy cảm |
| purposeCatalogRefs | Mục đích sử dụng đã duyệt |
| collectionContractRefs | Forms/SDK/API/ingest boundaries |
| allowedFieldSetRefs | Fields và nested paths theo purpose |
| dataSubjectCategoryRef | Loại dữ liệu và quyền liên quan |
| consumerRecipientRefs | Internal roles/vendors/projects |
| retentionPolicyRefs | Retention and hold policies |
| lineageGraphRef | Sources, derived targets, copies |
| exceptionRegisterRef | Những ngoại lệ có scope và expiry |
| decisionPolicyRef/version | Quyền quyết định của owner |
| lastReviewedAt/reviewTrigger | Evidence freshness |
| evidenceIndexRef | Link tới decision và verification results |
| ownershipState | ACTIVE/DELEGATED/VACANT/IN_DISPUTE |
| securityPrivacyReviewRef | Vai trò kiểm tra theo risk |

### 5.2. Tránh lưu raw sensitive data trong catalog

Catalog có thể lưu **field names/categories, purpose, source, schema version, lineage refs** mà không lưu ảnh giấy tờ, phone, email hoặc full CustomerEntity. Ngay cả metadata về một dataset nhạy cảm cũng cần quyền và retention.

### 5.3. Registry cần được dùng bởi hệ thống thật

Nếu service vẫn hardcode một danh sách fields khác, ownership registry chỉ là documentation và sẽ drift. Thiết kế links tới **CI data contracts, IAM/PDP, DLP monitoring, retention workers và privacy request workflows**; tuy vậy **policy stored != policy enforced**.

### 5.4. Unknown owner là trạng thái cần xử lý

Một dataset mới chưa rõ owner không nên được tự coi Public hoặc automatically approved for export. Có thể **restrict collection/sharing, yêu cầu triage và giao accountable assignment**, với exception khi business continuity cần quyết định có kiểm soát.

## 6. Quy trình gán owner và chấp nhận trách nhiệm

Một email thông báo “bạn là data owner” chưa tạo khả năng giải trình nếu người được chỉ định không biết assets, quyền và công cụ theo dõi.

### 6.1. Quy trình gợi ý

1. **Identify asset:** Domain, source/consumer, field categories, purpose và copies.
2. **Propose accountable role:** Chọn bên có thẩm quyền quyết định mục đích và nhu cầu business.
3. **Validate scope:** Gắn owner theo dataset/purpose/decisionType, không nói chung chung.
4. **Confirm supporting roles:** Steward, custodian, security/privacy, backup owner.
5. **Accept ownership:** Người có thẩm quyền xác nhận assets và authority được giao.
6. **Review baseline:** Classification, field need, sharing, retention, exceptions, backlog.
7. **Connect workflows:** Assign approval queues, alert/on-call, data subject requests.
8. **Publish registry:** Versioned metadata và effective date; ACL phù hợp.
9. **Set review triggers:** New field, change purpose, new vendor, ownership transfer, incident.
10. **Transfer responsibly:** Handover pending decisions, exceptions, incidents và copies.

### 6.2. Khi owner chuyển công tác

Không để approval đã gửi tới account không còn hoạt động trở thành auto-approve. Test **deprovisioned owner, backup delegation, reassign open requests, expire old approvals** và ghi history. Một owner mới phải xem **pending risks và existing exceptions**, không chỉ nhận danh sách assets.

### 6.3. Khi nhiều team tranh ownership

Nếu Customer/Order cross-domain, không để ticket vô chủ. Tạo **interim accountable owner/escalation path** theo governance charter, tách business decision owner từng field/purpose và technical custodian của shared infrastructure.

### 6.4. Khi không có owner thực sự

**VACANT/UNKNOWN_OWNER** là finding có risk và owner of escalation, không phải cớ để data engineer tự duyệt gửi raw data tới vendor. Hạn các operations rủi ro cho đến khi có review theo policy.

## 7. RACI và decision rights thực dụng

RACI giúp làm rõ **Responsible (thực hiện), Accountable (chịu trách nhiệm kết quả), Consulted, Informed**, nhưng mỗi bước cần nêu decision type, approval scope và điểm escalation.

### 7.1. Ví dụ RACI cho dịch vụ giao vận

| Quyết định/công việc | Data owner | Steward | Platform | Security/privacy | Product |
| --- | --- | --- | --- | --- | --- |
| Phê duyệt mục đích và field cần thu | A | R | C | C | R/C |
| Duy trì inventory/classification proposal | A | R | C | C | I |
| Triển khai API/DB allowlist | A cho scope | C | R | C | C |
| Kiểm thử cross-tenant data access | A cho data contract | C | R | C/R | I |
| Phê duyệt recipient-specific sharing | A | R | C | C/R theo policy | C |
| Thiết lập/enforce log minimization | A cho dữ liệu | C | R | C/R | I |
| Duyệt retention/exception theo quyền được giao | A cho scope | R | C | C/R hoặc approval khác | C |
| Thực thi deletion/restriction | A cho decision | C | R | C/R | I |
| Verify per-target evidence | A nhận kết quả | R | R | C/independent review | I |
| Triage data incident | A cho business scope | R/C | R | R/incident lead | I |

**RACI này chỉ minh họa**, không quy định security/legal phải đóng vai trò nào ở mọi tổ chức. Nếu operation yêu cầu pháp lý hoặc quyền phê duyệt khác, **charter đã duyệt phải ghi rõ**. Một chữ A trong bảng không tự cấp quyền override mọi policy.

### 7.2. Một accountable owner cho mỗi quyết định

Ở những quyết định có nhiều domain, xác định **một nơi chịu trách nhiệm điều phối và quyết định cuối theo charter**, với consulted/required approvers rõ; không biến “5 người cùng A” thành không ai thực sự phải ra quyết định. Khi legal/security approval bắt buộc, lưu cả **approval dependencies** chứ không dùng RACI lược bỏ.

### 7.3. Steward được delegate gì?

Owner có thể cho steward **classify proposals, review known-safe fields trong allowlist, điều phối evidence**. Nhưng không nên tự suy steward được duyệt **new Restricted recipient, extended retention hoặc bulk export**. Delegation có **scope, amount/risk limit, expiry, re-review và revoke**.

## 8. Quyền quyết định có điều kiện và giới hạn phê duyệt

Một owner phê duyệt dữ liệu không nhất thiết được duyệt mọi mục đích. Quyền phải được phân theo **action × asset × purpose × recipient × sensitivity × time**, và đáp ứng các review dependencies đã duyệt.

### 8.1. Decision rights matrix

| Action | Decision criteria | Các phụ thuộc cần xác minh |
| --- | --- | --- |
| Approve new field collection | Purpose, necessity, category, precision | Privacy/security review theo risk |
| Lower classification | Evidence actual content/risk | Taxonomy/policy authority |
| Approve bulk export | Record/tenant scope, recipient, expiry | IAM, third-party contract, DLP |
| Enable SDK session replay | Fields masked/collected, vendor | Privacy/security/technical controls |
| Approve AI prompt context | Data categories and tool scope | Provider/retention/rights |
| Extend retention | Justification, hold/obligations | Legal/privacy or records authority |
| Approve hold exception | Specific assets, reason, expiry | Authorized legal/security process |
| Revoke vendor access | Access and copy impact | Service owner/processor management |
| Approve deletion outcome | Targets and exception evidence | Technical verifier, current decisions |
| Approve owner delegation | Recipient role, limits, expiration | Governance charter |

### 8.2. Approval phải gắn thời gian và version

Một quyết định duyệt “chia sẻ recipientPhone cho courier đang được phân công” không tự cho phép **mọi courier trong tương lai** hoặc **mọi vendor analytics**. Khi assignment/purpose hết hoặc contract version đổi, cần re-evaluate.

### 8.3. Emergency/break-glass không phải quyền vô hạn

Trong khẩn cấp, có thể cần truy cập hẹp có phê duyệt theo quy trình. Test **actor, reason, target, expiry, audit, post-use review và actual effect**; không tắt classification/tenant isolation cho tất cả người dùng.

### 8.4. Xung đột phải có đường đi

Nếu business owner muốn giữ một dữ liệu lâu hơn nhưng retention policy được legal xác nhận không cho phép, owner **không thể tự override** bằng ticket. Cần **escalate, document rationale, choose compliant alternatives và verify**.

## 9. Accountability đối với classification và labels

Classification là nền để phân quyền, masking, DLP, sharing và retention. Nhưng một nhãn “Confidential” không có owner, version và quyết định có thể không phản ánh nội dung thực tế.

### 9.1. Owner cần duyệt điều gì?

- Data categories và sensitivity theo taxonomy tổ chức.
- Field/column/doc labels, nested metadata và free-text paths.
- Purpose và recipients tương ứng với mỗi label.
- Default handling cho **unclassified/unknown fields**.
- Propagation sang CSV/PDF/ETL/event, search index, AI chunks.
- Label conflict giữa content classifier và source metadata.
- Reclassification khi purpose/record context thay đổi.
- Effective date/version và downstream policy impact.
- Evidence cho việc labels đã được áp ở runtime.
- Regular review khi taxonomy/vendor/technology đổi.

### 9.2. Nhãn không là quyền sử dụng

Một field có nhãn Internal vẫn có thể **không cần** trong status analytics; field Restricted có thể được dùng trong một task có authorization nhưng không có quyền chia sẻ rộng. Owner phê duyệt **minimum necessary processing** riêng với sensitivity label.

### 9.3. Khi classifier và owner bất đồng

Nếu automated classifier báo Restricted còn catalog ghi Public, hệ thống cần **conflict state, restricted temporary handling theo policy, reviewer và evidence**. Không lặng lẽ chọn nhãn thấp hơn chỉ để CI xanh.

### 9.4. Derived data cần re-evaluate

OCR extracted text, vector embeddings, aggregate counts hoặc tokenized IDs có thể còn linkable. Không tự gỡ owner/classification khi data được băm, masking hoặc đưa vào BI.

## 10. Accountability với purpose và field necessity

Một chức năng có thể hoạt động dù thu thêm nhiều fields. Owner cần chứng minh **mỗi field và mức chi tiết thật sự cần thiết** cho business outcome đã duyệt, không viện “có thể dùng sau”.

### 10.1. Ma trận field-purpose ví dụ

| Field | Giao hàng cho courier được phân công | Tra cứu status | Status analytics |
| --- | --- | --- | --- |
| orderRef opaque | Có, đúng assignment | Có, với authorization | Không raw ref nếu không cần |
| deliveryStatus | Có | Có | Event/latency category nếu cần |
| recipientPhone | Có thể, đúng nhiệm vụ | Không | Không |
| deliveryAddress | Có thể, đúng nhiệm vụ | Không | Không |
| recipientName | Có thể, theo task | Không | Không |
| exactGPS | Chỉ nếu approved precision | Không | Không mặc định |
| deliveryNote free-text | Có thể theo task | Không | Không |
| proofDocument | Chỉ nếu authorized task | Không | Không |
| proofAvailable boolean | Có thể | Có thể | Không mặc định |
| accessToken | Auth boundary only | Không trong data output | Không |
| statusUpdatedAt | Có thể | Có thể | Bucket/time band nếu cần |
| tenantRef | Internal trusted auth scope | Internal auth scope | Không làm raw client label |

Đây là **ma trận minh họa**, không phải yêu cầu cố định cho mọi hãng giao vận. Owner phải hỏi **case nào, tại sao, ai được nhận, khi nào hết cần và điều gì sẽ hỏng nếu field bị bỏ**.

### 10.2. Kiểm tra row, precision, frequency và retention

- **Row scope:** Một courier cần assigned orders, không toàn tenant.
- **Precision:** Zone/coarse ETA có thể đủ thay exact GPS.
- **Frequency:** On-change update có thể đủ thay tracking liên tục.
- **History:** Current status có thể không cần toàn lịch sử.
- **Copy count:** Không cần full request body ở app log và APM.
- **Retention:** Xử lý sau purpose kết thúc phải theo policy.
- **Recipient:** Partner status chỉ cần status, không full contact.
- **Unknown fields:** Không tự thu trước rồi review sau.

### 10.3. Evidence của field necessity

Một quyết định nên tham chiếu **user story, domain invariant, report requirement, expected behavior test, field/row scope và approved alternatives**. Không cần ghi raw customer examples để chứng minh field cần thiết; dùng **synthetic fixture hoặc aggregated metadata**.

### 10.4. Chứng cứ “chúng tôi đã luôn thu thế này” không đủ

Historical schema là nguồn phát hiện drift/backlog, không phải approved baseline. Data owner cần có quyền **deprecate fields, yêu cầu migrate contracts, stop collection và loại copies**.

## 11. Trách nhiệm owner khi thiết kế collection points

Data không chỉ được thu ở biểu mẫu. SDK, gateway, APM, mobile sensors, browser tags, OCR, event broker và batch importer có thể thu dữ liệu **trước khi business service kịp áp projection**.

### 11.1. Checklist cho một collection point mới

| Câu hỏi owner phải giải quyết | Evidence tối thiểu |
| --- | --- |
| Feature/purpose cần dữ liệu gì? | Approved purposeRef, business output |
| Field/row/precision/frequency có tối thiểu? | Contract và negative tests |
| Người dùng/đối tác cung cấp dữ liệu qua boundary nào? | Source/collector inventory |
| Data có được đọc từ thiết bị/third party không? | SDK/tool/connector config |
| Raw content đi vào logs/APM/analytics không? | Safe telemetry design và test |
| Data gửi tới provider/region nào? | RecipientRef và contract |
| Khi purpose kết thúc thì xử lý thế nào? | Retention/deletion and copy map |
| Thay version SDK có làm auto-capture thêm không? | Versioned network test |
| Có unknown field hoặc nested attributes không? | Schema allowlist/default-deny |
| Có owner approve và verifier độc lập chưa? | DecisionRef, test evidence |

### 11.2. Ví dụ SDK analytics

Một product owner yêu cầu đo thời gian mở màn hình status. Mobile SDK bật autocapture và gửi **full form state**, gồm phone và delivery note. Data owner của domain shipment cần phối hợp **product/service owner, SDK steward và security** để xác định event chỉ cần screenRef/latencyBand; **đội mobile chịu trách nhiệm triển khai** allowlist, còn owner chịu trách nhiệm **duyệt scope và xem evidence actual emitted bytes**.

### 11.3. Không chỉ test inbound schema

Một API status có request/response schema đúng nhưng application logger vẫn in CustomerEntity. Owner review cần bao phủ **processing and copies**, không chỉ DTO được trả cho người dùng.

### 11.4. New field lifecycle

~~~text
Proposal for new field
  -> Purpose and necessity proof
  -> Category/classification decision
  -> Data owner approval + required reviews
  -> Contract/schema/IAM/retention update
  -> CI and synthetic negative tests
  -> Controlled rollout + runtime drift monitoring
  -> Periodic review and field deprecation
~~~

Một field tự xuất hiện trong production trước bước quyết định không tự được công nhận chỉ vì hệ thống đã ingest thành công.

## 12. Accountability với access control và authorization

Owner quyết định **những ai nên truy cập phần nào của dữ liệu**, còn custodian/security triển khai và kiểm thử **đúng quyền thực tế**. Cần tách **business need-to-know** và **technical privilege**.

### 12.1. Quyết định access cần có

- Actor role/principal category, service/workload identity.
- Purpose/task: hỗ trợ ticket, giao hàng, kế toán, analytics...
- Asset/field categories được phép, nested/masked views.
- Row scope: tenant, assigned case, region và thời gian.
- Operation: read, search, export, update, delete, infer.
- Context: device, network, risk, approval lifetime khi phù hợp.
- Delegation/grant expiry và thu hồi.
- Exception/break-glass và independent review.
- Evidence của **effective** IAM/DB/API policy, không chỉ request grant.

### 12.2. Rủi ro quyền theo service account

Một worker được cấp SELECT toàn Customer table vì xử lý status events có thể tải contact không cần. Owner nên phê duyệt **least privilege table/view/projected columns, trusted tenant predicates và limited export**; platform thực thi. Nếu DB role có quyền rộng do cơ chế vận hành, cần **compensating service-level controls và audit**.

### 12.3. Kiểm tra quyền đã thu hồi

Khi courier assignment kết thúc, quyền contact của courier cần được revoke theo policy. Test **session/token cache, pending exports, indexed copies, delegated roles và effective download denial**. Ticket REVOKE_DONE không có nghĩa token cũ không còn dùng được.

### 12.4. Một owner không phê duyệt mọi special access

Đối với privileged access, emergency recovery hoặc protected evidence, charter có thể yêu cầu security/legal approval. Owner cung cấp **business scope**, không tự skip mốc kiểm soát độc lập.

## 13. Trách nhiệm đối với tái sử dụng dữ liệu nội bộ

Dữ liệu được thu đúng cho giao hàng không tự được dùng đúng cho **marketing, model training, fraud analytics, BI exploration hoặc experiment**. Chuyển purpose là một quyết định governance mới.

### 13.1. Phân biệt source owner và consumer owner

Một dataset Customer thuộc Logistics có thể được BI team dùng. **Logistics data owner** quản trị nguồn và điều kiện chia sẻ; **BI/analytics consumer owner** chịu trách nhiệm cho purpose, transformation, audience, access và downstream copies của use case được duyệt. Quyết định của hai bên cần **contract/linkage**, không chỉ chữ ký một phía.

### 13.2. Internal use checklist

| Question | Kết quả owner cần |
| --- | --- |
| Mục đích mới đã được duyệt? | purposeRef và legal/privacy assessment khi cần |
| Có thể dùng aggregate/coarse data? | Necessity alternatives |
| Có cần direct identifiers? | Field-by-field justification |
| Join nhiều datasets có tăng linkability? | Re-identification risk review |
| Ai xem dashboard hoặc export? | Access/recipient scope |
| Có downstream AI/vector/search? | Derived copy inventory |
| Retention của consumer khác source? | Separate policy and disposal path |
| Consumer có bulk read/SELECT * không? | Projection query and permissions |
| Có automated pipeline nào ngoài catalog? | Lineage/runtime discovery |
| Khi subject correction/delete thì sao? | Sync and replay reconciliation |

### 13.3. Internal không đồng nghĩa unrestricted

Kênh nội bộ có thể gửi sang SaaS analytics với subprocessor hoặc rộng hơn team có nhu cầu. “Chỉ trong công ty” chưa đủ; cần **actor, purpose, field, tenant, operation và actual recipients**.

### 13.4. Data contract phải test được

Owner có thể duyệt **statusEvent V2 chứa partnerShipmentRef/status/time** thay vì raw OrderEntity. CI schema test và broker payload capture trong sandbox chứng minh **producer không phát thêm phone/address**. Một optional field backward compatible không tự là purpose-compatible.

## 14. Ownership đối với chia sẻ bên thứ ba

Một vendor “đã ký hợp đồng” chưa tự có quyền nhận mọi dữ liệu trong domain. Owner cần xác định **minimum shared fields, row/time scope, purpose, onward use, retention và offboarding** theo từng integration.

### 14.1. Recipient-specific contract

| Property | Ví dụ giả định |
| --- | --- |
| recipientRef | SYN-STATUS-PARTNER |
| purposeRef | shipment_status_sync |
| ownerRef | LOGISTICS-DATA-OWNER |
| permittedFields | partnerShipmentRef, status, occurredAt |
| deniedCategories | personal.contact, exact_location, free_text |
| rowScope | assigned shipments in approved tenant |
| transport | approved webhook via authenticated connector |
| retentionPolicyRef | PARTNER-STATUS-LIFECYCLE |
| onwardUsePolicyRef | approved processing only |
| verificationRefs | schema, network and recipient tests |
| reviewTriggers | new field/partner/region/subprocessor/purpose |

Đây là **mô hình minh họa**, không phải contract pháp lý hoặc endpoint có thật. Tổ chức phải có **owner và legal/vendor governance** phù hợp với agreement.

### 14.2. Test đường truyền thực

Owner không nên chấp thuận chỉ dựa spreadsheet mapping nếu producer thực gửi thêm fields hoặc gateway/APM chụp raw body. Cần kiểm tra **request/response bytes, nested properties, HTTP headers, Kafka keys, file exports, retry/DLQ và vendor test sink** trong môi trường synthetic.

### 14.3. Vendor/subprocessor được thay đổi thì ai quyết định?

Vendor management và security/legal có thể phụ trách đánh giá hợp đồng/processor; owner chịu trách nhiệm **ảnh hưởng đến data categories, fields, purposes và sharing contract** trong domain. Không bỏ qua review chỉ vì vendor đổi endpoint mà API payload vẫn giống.

### 14.4. Offboarding khác xóa copies

Tắt OAuth token hoặc xóa user vendor ngăn access mới nhưng không tự thu hồi **downloaded CSV, archived files hoặc subprocessor backups**. Owner cần nhận **per-target evidence và limitations** trước khi xác nhận closure.

## 15. Owner phải bao phủ storage, copies và dữ liệu thử nghiệm

Một data asset có thể được nhân bản qua **primary DB, read replica, cache, event outbox, DLQ, object versions, BI, search index, AI embeddings, QA snapshot, log và backup**. Nếu registry chỉ ghi primary database, owner không thể giải trình về dữ liệu thực tế.

### 15.1. Copy responsibility mapping

| Data copy | Operational custodian | Owner accountability |
| --- | --- | --- |
| Primary DB | Database team | Approved fields/rows/retention/access |
| Cache | App/SRE | TTL, invalidation, sensitive data scope |
| Event broker and DLQ | Messaging platform | Event contract and replay/retention decisions |
| CDC raw lane | Data platform | Who can subscribe, projection and copies |
| Analytics warehouse | BI/data platform | Purpose, aggregate vs raw, access/retention |
| Search/OCR index | Search/media team | Derived text and deletion/correction |
| AI/RAG vector store | AI platform | Scope, tool access, provider/log lifecycle |
| Customer support SaaS | Vendor admin | Approved synced fields and processor obligations |
| Test/staging clone | QA/platform | Synthetic/source restrictions and cleanup |
| Backups/DR | Infrastructure | Restore controls and retention policy |
| Logs/APM | Observability/SRE | Metadata-only telemetry, data category controls |

### 15.2. Source owner và derived owner

Nếu raw proof-of-delivery PDF được OCR rồi index, **source data owner** quyết định classification/eligible use, còn **search/AI consumer owner** chịu trách nhiệm hiệu quả cho index/embedding data paths. Định nghĩa **co-ownership responsibilities** để không ai nói “đó là copy của team khác”.

### 15.3. Production data trong nonprod

Một data owner phải tham gia quyết định **có cần dữ liệu nguồn để test không, synthetic có đủ không, masking/tokenization nào thực sự an toàn, ai có quyền, giữ bao lâu**. Đừng mặc định test DB được miễn classification và retention. Một “masked” production clone vẫn có thể linkable.

### 15.4. Copy inventory là dữ liệu sống

CI deploy, new integration, restore, SDK release hoặc incident có thể tạo targets mới. Owner cần **review triggers và lineage drift signals**; đừng chờ một đợt kiểm kê hằng năm để phát hiện unapproved raw data lake.

## 16. Accountability với logs, telemetry và DLP

Observability và security monitoring có nhu cầu chính đáng, nhưng thu **raw phone, Authorization header, full request body, prompt, PDF OCR** một cách mặc định có thể trở thành excess collection.

### 16.1. Quyết định owner cần đưa ra

- Những **event categories** nào cần audit cho mục đích bảo mật/vận hành.
- Có cần raw values hay chỉ **field category, event type, outcome, policy/version**.
- Chỉ số nào có thể được aggregate thay per-user telemetry.
- Trace/metric labels có chứa identifiers linkable không.
- Which vendor/APM/SIEM receives data and onward processors.
- Ai có quyền xem evidence, investigation vault và raw excerpts nếu bắt buộc.
- Retention/hold tương ứng cho application logs và security logs.
- DLP alert có tự đính kèm matched sensitive substring không.
- Error path/request body instrumentation sau SDK upgrade.
- Các test kiểm tra effective redaction ở production-like sandbox.

### 16.2. Quy tắc “giám sát không sinh thêm rò rỉ”

Thay vì log phone người dùng để chứng minh field bị thu, telemetry có thể ghi:

~~~json
{
  "eventRef": "SYN-OBS-041",
  "collectionPointRef": "STATUS-API-V2",
  "policyVersion": "DATA-MIN-V5",
  "violationCategory": "personal.contact",
  "unexpectedFieldCount": 1,
  "decision": "REJECT",
  "evidenceRef": "SYN-EV-041"
}
~~~

Đây là event minh họa. **eventRef/evidenceRef** vẫn có thể linkable và cần quyền/retention, nhưng tránh tạo bản sao raw phone trong SIEM rộng.

### 16.3. DLP match không chứng minh policy thành công

Một scanner báo “Restricted detected” nhưng file đã tới external sink là **enforcement FAIL**. Owner nhận kết quả review cần tách **detected, decision, enforced, recipient received, copies disposed**, không chỉ số alerts.

### 16.4. Khi muốn mở raw debugging

Nếu phải điều tra sự cố, dùng **justification, approved restricted environment, narrow time window, access audit và retention**. Không bật request-body logging toàn production vô thời hạn để lấy thêm mẫu.

## 17. Owner accountability trong analytics và AI/RAG

Một dự án AI có thể muốn thu thêm user profile, tickets, documents và conversation history; nhưng có AI model không làm một mục đích tự động hợp lệ. Data owner cần phê duyệt **what/why/how long/which provider**, rồi kiểm tra code/tool thực tế.

### 17.1. Các lớp dữ liệu AI phải inventory

| Target | Nguy cơ | Câu hỏi owner |
| --- | --- | --- |
| Prompt/context | Full profile được gửi provider | Có thể dùng minimal context? |
| Retrieval tool | Search cross-tenant documents | Tool authority/row scope? |
| RAG chunks | Raw sensitive sections | Có chunk/index scope? |
| Vector embeddings | Linkability/inference | Còn subject-related data không? |
| Model traces | Raw prompts/completions | Có thể metadata-only? |
| Evaluation/benchmark | Copy production tickets | Có thể dùng synthetic approved data? |
| Training/fine-tuning | Retention/consent/purpose mới | Có approved processing basis/purpose? |
| Multimodal OCR/images | Hidden text/GPS/identity | Có cần toàn file/pixel không? |
| Provider caches | Onward processors/retention | Data handling contract? |
| Agent tool history | Bulk retrieval beyond task | Scoped tools and event records? |

### 17.2. Tool permission và output redaction khác nhau

Một LLM được dặn “đừng trả phone” vẫn có thể đã **nhận phone trong prompt**. Owner phải phê duyệt và kiểm chứng **field/row projection trước model**; output DLP chỉ là defense-in-depth.

### 17.3. AI-derived data không tự rơi khỏi ownership

Embeddings hoặc aggregates có thể còn linkable. Chỉ được hạ classification hoặc loại khỏi subject lifecycle khi có **documented assessment và evidence**, không dựa vào tên “vector”.

### 17.4. Model/provider change là change event

Đổi LLM vendor, bật prompt logging, dùng new tool connector hoặc chuyển dữ liệu sang region/subprocessor khác đều có thể ảnh hưởng quyết định. Trigger **owner/other required approval** trước rollout, kèm CI/integration tests.

## 18. Retention ownership và quyết định giữ dữ liệu

Retention không phải chỉ là TTL trong cơ sở dữ liệu. Owner chịu trách nhiệm **tương thích giữa purpose, business lifecycle, các chính sách áp dụng và bản sao thực tế**, nhưng không tự có quyền override nghĩa vụ pháp lý.

### 18.1. Retention decision record

| Thuộc tính | Ý nghĩa |
| --- | --- |
| asset/field/targetRef | Data nào, ở đâu |
| purposeRef | Vì sao được giữ |
| startEventRef | Tính retention từ mốc nào |
| retentionPolicyRef | Versioned approved policy |
| dataCategory/classification | Sensitivity và restrictions |
| exception/holdRef | Bằng chứng giữ ngoại lệ |
| allowedOperations | Preserve vs serve/process/share |
| downstreamCopies | Backup, search, vendor, logs |
| disposalMethodRef | Delete/restrict/crypto-erasure theo system |
| verificationMethodRef | Target-level evidence |
| owner/approverRef | Quyền quyết định |
| nextReviewAt/trigger | Thời điểm đánh giá lại |

### 18.2. Không đặt thời hạn tùy tiện

Một “30 ngày cho mọi thứ” có thể sai. Chính sách phải xét **quy định, hợp đồng, hoạt động, loại hồ sơ, hold và điều kiện tính thời gian**. Trong bài, dùng policyRefs thay khẳng định mọi doanh nghiệp phải giữ/xóa trong X ngày.

### 18.3. Retention exception phải hẹp và hết hạn/review được

Nếu giữ một invoice do dispute, không nên giữ luôn **analytics copies và app logs** chỉ vì cùng subject. Owner cùng legal/records authority theo charter xác định **scope, reason, expiry/review trigger, restricted use và deletion plan**.

### 18.4. Retention config != actual disposition

Storage TTL có thể không xóa object versions, backups hay DLQ ngay. Owner cần **evidence từ technical custodian** về targets đã xử lý, chưa xử lý và unknowns; không ký closed chỉ vì lifecycle policy file tồn tại.

## 19. Accountability đối với deletion, restriction và restore

Khi dữ liệu không còn cần hoặc có quyết định xóa/hạn chế xử lý, owner chịu trách nhiệm phê duyệt **đúng target và mục đích**, phối hợp legal/security khi cần, rồi theo dõi **per-target results**.

### 19.1. Target-by-target outcome

~~~text
Owner-approved scoped deletion:
  profile contact field       VERIFIED at source
  cache/session               VERIFIED invalidation
  search/OCR                   PENDING reindex
  analytics warehouse         APPLIED_REPORTED
  courier SaaS                 ACK_ONLY
  retained invoice            APPROVED_EXCEPTION
  backup/restore gate         UNKNOWN

Overall: PARTIAL, not "everything deleted"
~~~

Các trạng thái giả định minh họa việc không đánh đồng DONE ở source với done trên toàn data graph.

### 19.2. Owner không tự chạy mass delete

Xóa/ẩn có thể ảnh hưởng hồ sơ, chứng cứ và những người khác. Owner phê duyệt **scope/condition**, worker áp có **authorization, idempotency, versioning, tenant checks và audit**, verifier độc lập kiểm tra theo policy. Không nên cho owner qua một nút xóa toàn database mà không có guardrails.

### 19.3. Restrict use khác xóa

Nếu một field bị hạn mục đích marketing, dữ liệu có thể vẫn cần cho giao hàng hoặc protected evidence tùy rule. Owner cần **purpose-specific processing decision**, không dùng một isDeleted flag cho mọi state.

### 19.4. Restore chống hồi sinh dữ liệu

Sau restore backup cũ, phải reapply **current deletion/correction/consent/restriction decisions** trước khi phục vụ. Owner chấp nhận architecture và test **restore gate**, custodian thực thi; một recovery thành công về mặt DB không chứng minh privacy lifecycle đã an toàn.

### 19.5. Thiếu evidence không được tô xanh

Một vendor chỉ trả HTTP 202 hoặc backup chưa kiểm chứng vẫn là **PENDING/UNKNOWN**. Tổ chức có thể đưa ra quyết định đóng với hạn chế theo policy, nhưng không nên tuyên bố “đã xóa hoàn toàn mọi bản vật lý” nếu không có cơ sở.

## 20. Accountability trong yêu cầu của chủ thể dữ liệu

Các yêu cầu truy cập, sửa sai, xóa, hạn chế, phản đối, rút chấp thuận hoặc di chuyển dữ liệu (khi áp dụng) đòi hỏi phối hợp nhiều domain owners. Data owner **cung cấp hiểu biết về asset/purpose/retention**, chứ không đơn phương quyết định toàn bộ quyền theo luật.

### 20.1. Phân định trách nhiệm

- **Privacy/case operations:** Intake, verification, applicability, notice/response theo policy.
- **Data owner:** Xác định source/field/lineage, scope cần xử lý, purpose conflicts, business risks.
- **Steward:** Mapping identifiers, asset inventory, review exceptions, evidence aggregation.
- **Technical custodian:** Execute scoped access/correction/delete/restrict/retention operations.
- **Vendor manager/processor owner:** Downstream tasks và contractual evidence.
- **Security:** Authorization, audit, incident risk, unsafe disclosure checks.
- **Verifier:** Independent target-by-target outcome checks.
- **Accountable case owner:** Trạng thái và response trung thực, xử lý pending/unknown.

### 20.2. Một case có thể cần nhiều data owners

Khách yêu cầu xóa dữ liệu liên hệ, nhưng invoice cần giữ và fraud evidence có review riêng. **Logistics/Finance/Security owners** có decisions khác nhau trong từng phạm vi. Case orchestrator phải ghi **decision provenance và conflict resolution**, không áp quyết định rộng nhất lên mọi record.

### 20.3. Identity verification cũng cần minimization

Không bắt người dùng tải giấy tờ định danh cho mọi request khi có cách xác minh ít dữ liệu hơn phù hợp rủi ro. Data owner cùng privacy/security có thể review **identity proof collection và retention** vì chính request flow có thể thu thêm PII.

### 20.4. Không tự đặt một deadline pháp lý

Response deadlines, exceptions và notification obligations phụ thuộc **applicable rule**. Owner vận hành cần phối hợp deadline tracking theo policy đã phê duyệt, không dùng hằng số chung hoặc coi vendor timeout là lý do auto-close.

### 20.5. Report kết quả theo evidence

Một request được chấp thuận nhưng source đã sửa, search index chưa sync và vendor chưa có proof nên response cần phản ánh **đã xử lý, còn hạn chế/ngoại lệ, bước tiếp theo** ở mức an toàn và phù hợp rule; không gửi raw internal details hoặc khẳng định toàn bộ đã verified.

## 21. Lifecycle review: Owner phải chủ động xem lại quyết định

Ownership không phải thao tác gán tên một lần. Quyết định có thể trở nên sai khi **feature đổi mục đích, dữ liệu đổi category, nhân viên thay vai trò, bên thứ ba thay subprocessor hoặc backend thêm data copies**.

### 21.1. Các trigger cần xem lại

| Trigger | Câu hỏi cần hỏi |
| --- | --- |
| Schema adds field | Field có need và classification mới không? |
| New analytics/AI experiment | Purpose mới hợp lệ và tối thiểu không? |
| SDK/observability upgrade | Có auto-capture raw body, screen text, location không? |
| New vendor or region | Recipients/processors và contract khác gì? |
| IAM role change | Ai có quyền read/bulk export ngoài scope? |
| Retention/hold change | Mốc lưu/xóa và exceptions có còn đúng? |
| Subject request or deletion event | Derived copies nào cần cập nhật? |
| Incident or DLP finding | Business impact và controls cần sửa gì? |
| Backup restore or migration | Quyết định cũ có bị hồi sinh không? |
| New classification signal | Label/purpose/field mapping xung đột? |
| Personnel/reorganization | Owner/backups/delegations có hợp lệ không? |
| Unused field/feature retirement | Có thể dừng thu và xử lý historical data? |

### 21.2. Cadence theo rủi ro và biến động

- **Mỗi thay đổi có ảnh hưởng:** Review trước release.
- **Theo sự kiện:** Owner vacancy, incident, new purpose/vendor, classification drift.
- **Theo kỳ đã duyệt:** Asset/classification/retention/exception revalidation.
- **Sau remediation:** Nhận kết quả effective enforcement và disposition.
- **Sau restore/replay:** Confirm current decisions restored correctly.

Không có chu kỳ 30 ngày hoặc hằng quý áp dụng cho mọi loại dữ liệu; quyết định cadence phải dựa **risk, criticality và governance policy**.

### 21.3. Review phải kết thúc bằng quyết định

Một cuộc họp không có **owner, field/action scope, evidence và follow-up** chỉ là thảo luận. Kết quả có thể là **KEEP_WITH_REASON, MINIMIZE, RESTRICT, RECLASSIFY, DEPRECATE, DELETE, ESCALATE** với plan/target và version.

### 21.4. Review historical drift

Một pipeline luôn thu full raw address trong log từ lúc ra mắt không biến nó thành acceptable baseline. Owner nên xét **purpose necessity và available minimization alternatives** rồi xử lý backlog/copies có thẩm quyền.

## 22. Workflow phê duyệt có stage và độc lập kiểm chứng

Một quyết định governance nên đi qua **proposal → risk assessment → approval → enforcement → verification → periodic review**, thay vì proposal được approve rồi đóng ticket ngay.

~~~mermaid
flowchart TD
    A[Change proposed] --> B[Identify asset owner and purpose]
    B --> C[Field/row/category/recipient assessment]
    C --> D{Required privacy/security reviews?}
    D -->|Yes| E[Consult and obtain scoped approvals]
    D -->|No| F[Owner decision]
    E --> F
    F --> G{Approved with conditions?}
    G -->|No| H[Denied / needs clarification]
    G -->|Yes| I[Implement policy and data contract]
    I --> J[Validate CI and sandbox emitted data]
    J --> K[Observe effective production rollout]
    K --> L{Scope enforced and evidence adequate?}
    L -->|Yes| M[Decision verified and scheduled review]
    L -->|No| N[Partial / remediate / escalate]
    N --> I
~~~

### 22.1. Các approval gates cần rõ

| Stage | Output | Không được suy |
| --- | --- | --- |
| PROPOSED | Business request | Collection permitted |
| OWNER_REVIEWED | Owner xem necessity | All required approvals obtained |
| CONDITIONAL_APPROVAL | Scope, expiry, conditions | Can launch without checks |
| APPROVED | Authorized decision | Implemented in production |
| ENFORCEMENT_REQUESTED | Task tạo | Worker đã hoàn tất |
| ENFORCEMENT_APPLIED | Config/code được triển khai | Bypass path không tồn tại |
| VERIFICATION_PARTIAL | Một số targets có evidence | All recipients verified |
| VERIFIED_FOR_SCOPE | Đúng boundary/target/time được chứng minh | Universal safety |
| REVOKED/EXPIRED | Decision không còn hiệu lực | Old copies đã xóa |
| REVIEW_REQUIRED | Policy/asset change | Auto-approval by prior owner |

### 22.2. Owner phê duyệt change, không phê duyệt raw payload

Có thể review **schema diff, synthetic examples, class labels, purpose, recipient and sensitivity**, không cần gửi 100.000 production records cho owner để họ bấm Approve. Quyền inspect raw evidence phải riêng, có giới hạn.

### 22.3. Technical verification độc lập với decision

Owner đánh giá necessity và scope; team thực thi đảm bảo API/SQL/SDK phù hợp; QA/security/steward đối chiếu **actual emitted fields, effective permissions và copy targets**. Một chữ “approved” không thể là PASS cho enforcement test.

### 22.4. Vòng lặp từ monitor đến quyết định

Khi runtime phát hiện field unknown, owner phải chọn **ngừng thu, phân loại và duyệt use case mới, hoặc giới hạn technical capture**. Không để anomaly detector tự cập nhật allowlist để tắt cảnh báo.

## 23. Decision record có thể truy nguyên và không chứa PII thừa

Một decision ledger giúp trả lời ai đã cho phép **data nào, dùng làm gì, chia sẻ ở đâu, trong điều kiện nào, tới bao giờ và đã xác minh chưa**.

### 23.1. Mẫu decision JSON

~~~json
{
  "decisionRef": "SYN-OWNER-DECISION-041",
  "assetRef": "SHIPMENT-STATUS-DATASET",
  "decisionType": "THIRD_PARTY_FIELD_SHARING",
  "ownerRoleRef": "LOGISTICS-DATA-OWNER",
  "delegationRef": null,
  "purposeRef": "shipment_status_sync",
  "recipientRef": "SYN-STATUS-PARTNER",
  "allowedFieldSetRef": "PARTNER-STATUS-V2",
  "rowScopeRef": "ASSIGNED_SHIPMENTS",
  "classificationPolicyVersion": "CLASS-V5",
  "decisionPolicyVersion": "GOV-V4",
  "decisionState": "APPROVED_WITH_CONDITIONS",
  "approvalEvidenceRef": "SYN-APPROVAL-041",
  "requiredReviewRefs": [
    "SYN-SECURITY-REVIEW-041"
  ],
  "effectiveFrom": "2026-11-30T09:00:00Z",
  "expiresAt": null,
  "reviewTriggerRefs": [
    "SCHEMA_CHANGE",
    "PURPOSE_CHANGE",
    "NEW_SUBPROCESSOR"
  ],
  "enforcementState": "PENDING_VERIFICATION"
}
~~~

Đây là **ví dụ hư cấu**, không phải schema sản phẩm hiện hữu. Các refs là dữ liệu governance vẫn cần **ACL, audit, retention và tránh dùng raw identifiers**.

### 23.2. Phân biệt evidence

- **Decision evidence:** Reason/approval/authority.
- **Implementation evidence:** CI config diff, contract version, deployment reference.
- **Effective access evidence:** Real IAM/DB permission probe, API negative test.
- **Data movement evidence:** Safe test sink và emitted-field check.
- **Lifecycle evidence:** Per-target deletion/restriction/retention outcomes.
- **Independent review evidence:** Scope và phương pháp kiểm chứng.

Không dùng một URL ticket “Approved” thay cả sáu loại.

### 23.3. Không ghi raw subject data vào ledger

Ledger chỉ cần asset/purpose/categories/fields refs, owner decision và test outcomes. Không có lý do mặc định lưu **full phone, passport scan, raw delivery note, JWT hay entire CustomerEntity**. Nếu có investigation evidence nhạy cảm, để trong **restricted vault riêng**, với policy lưu/xem có thẩm quyền.

### 23.4. Decision invalidation

Nếu owner bị thu hồi quyền, source field đổi classification, contract recipient hết hạn hoặc hold mới được áp, decision cũ có thể phải **revoke/suspend/review**. Điều này cần event/version và consumer enforcement, không chỉ sửa label trong dashboard.

## 24. Versioning, delegation và expiration

Approval có thể tồn tại nhiều năm trong hệ thống nếu không có cơ chế thay đổi. Data owner accountability cần biết **quyết định nào đang có hiệu lực**, thay vì scan ticket history rồi lấy bản “approved” gần nhất không kiểm tra.

### 24.1. Các phiên bản liên quan

| Version | Được dùng để làm gì |
| --- | --- |
| assetSchemaVersion | Fields, nested paths và data shape |
| classificationPolicyVersion | Category/label meaning |
| purposePolicyVersion | Mục đích và processing restrictions |
| ownerAssignmentVersion | Ai chịu trách nhiệm và quyền ra quyết định |
| delegationVersion | Quyền steward/backup owner được cấp |
| recipientContractVersion | Allowed destination/payload |
| retentionPolicyVersion | Hold/expiry/disposition |
| enforcementConfigVersion | SDK/API/IAM/DB policy đang chạy |
| decisionVersion | Quyết định cụ thể và hiệu lực |
| evidenceMethodVersion | Cách xác minh/coverage |

### 24.2. Quyền delegation không nên tích lũy vô thời hạn

Một delegated steward có thể được duyệt **review thay owner trong một tháng hoặc cho fields không nhạy cảm**, không được vĩnh viễn approve new vendors. Test **expired delegation, revoked delegation, same person conflict, bypass via old session and inherited admin roles**.

### 24.3. Effective time và race

Một data export được phê duyệt trước khi subject restriction có hiệu lực có thể đang chờ gửi trong queue. Trước egress, worker cần **re-evaluate relevant current decisions**, không gửi dữ liệu chỉ vì event chứa old approvalVersion.

### 24.4. Quorum không tự đủ

Hai approvals từ người không có quyền hoặc cùng một người dùng hai accounts không thành two-person control. Xác minh **role/identity independence, scope, required reviewers và conflict-of-interest rules** theo governance charter.

## 25. Khi nhiều owners bất đồng hoặc data thuộc nhiều domain

Một shared dataset có thể liên quan logistics, finance, marketing, security. Không nên xử lý xung đột theo kiểu owner có chức vụ cao nhất mặc nhiên override sensitivity và nghĩa vụ pháp lý.

### 25.1. Một số xung đột thường gặp

| Xung đột | Hướng xử lý |
| --- | --- |
| Logistics cần phone để giao, Analytics muốn full phone | Tách purpose/recipient-specific contract, aggregate alternative |
| Finance muốn giữ invoice, Customer muốn xóa mọi thứ | Applicable retention and data subject decision review |
| BI owner muốn join hai databases, security thấy re-ID risk | Assess necessity/linkage, minimize, escalate |
| Product muốn SDK autocapture, privacy muốn disable | Require field/network evidence và purpose review |
| SaaS vendor đổi subprocessors, data owner chưa nhận báo | Pause new transfers/review contract theo risk |
| Data owner muốn label Public, classifier thấy secret | Restrict pending review, not silent downgrade |
| Two teams cùng claim “owner” | Charter-based decision rights và arbitration |
| Không team nào nhận responsibility cho backup | Assign custodian/owner-of-escalation, track unknown |

### 25.2. Quy trình giải quyết

1. Ghi các asset/purposes/recipients bị ảnh hưởng.
2. Chỉ rõ source rule và giới hạn thẩm quyền của từng actor.
3. Phân biệt **business utility** với **legal/security constraints**.
4. Tạo options: minimize/coarsen, split dataset, restrict target, defer risky feature.
5. Xin review/approval bắt buộc, không tự vượt quyền.
6. Lưu decisionRef và rationale metadata.
7. Deploy với gates và verify.
8. Reassess khi tình huống thay đổi.

### 25.3. Không có quyết định không có nghĩa tự ALLOW

Khi xung đột chưa giải quyết, các operations nhạy cảm như **new vendor sharing hoặc widening fields** thường cần bị giữ để review theo policy, thay vì tự được phép vì deadline release. Phải có business continuity path đã duyệt cho các tình huống đặc biệt.

### 25.4. Quyết định từ chối cũng phải giải trình

Nếu owner không duyệt một change hợp pháp, ghi **reasonCode, alternatives, review channel và decision policy**, không chỉ comment “not allowed” không có căn cứ. Điều này giúp tránh workaround ngầm và alert fatigue.

## 26. Audit và assurance: Chứng minh đúng trách nhiệm, không chỉ có chữ ký

Audit có thể kiểm tra owner đã **đưa quyết định đúng quyền, đúng phạm vi, được thực thi và được review theo sự kiện** chưa. Không nhất thiết cần lưu raw data để đạt điều này.

### 26.1. Evidence chain

~~~text
AssetRef + owner assignment/version
  -> Proposed purpose/field/recipient change
  -> Business and required-review decisions
  -> Approved data contract and policies
  -> CI/implementation change and effective config
  -> Runtime/synthetic verification
  -> Per-target monitoring and lifecycle outcomes
  -> Periodic/event-triggered re-review
~~~

### 26.2. Bằng chứng không đồng nghĩa tuyệt đối

| Evidence | Điều có thể chứng minh | Giới hạn |
| --- | --- | --- |
| Signed owner decision | Có approval theo recorded scope | Không chứng minh tech đã triển khai |
| CI schema test | Contract không thêm fields trong test scope | Không bao phủ SDK/vendor ngoài test |
| DB privilege probe | Effective role grant tại thời điểm kiểm | Không bao phủ cache/export copies |
| DLP alert | Một detector quan sát match | Chưa chắc egress bị chặn |
| Vendor 202 ACK | Task đã nhận ở mức protocol | Chưa xác nhận xử lý |
| Deletion job success | Một operation báo success | Backups/search/third parties có thể còn |
| Restore drill | Gate/reconciliation hoạt động trong test | Không bảo đảm mọi snapshot thực |
| Risk review note | Đã nhận diện risk | Không tự thay implementation/evidence |

### 26.3. Audit logs là dữ liệu cần được quản trị

Một evidenceRef có thể liên kết tới subject hoặc incident; metrics labels không nên chứa email/phone/customer ID. Đặt **RBAC, retention, region/recipient review và sanitization** riêng cho governance platform.

### 26.4. Không có evidence nghĩa phải ghi giới hạn

Nếu data owner không thể biết vendor có subprocessor copy hay không, ghi **UNKNOWN_TARGET/NEEDS_VENDOR_REVIEW**, assign owner và ngày xem xét. Đừng chuyển toàn bộ dataset sang một scanner mới không được duyệt để “có evidence”.

## 27. Policy-as-code cho owner accountability

Pseudo YAML dưới đây minh họa cách mô hình hóa **authority, delegated scope, required reviews và verification conditions**. Nó **không phải cấu hình có thể nạp trực tiếp** vào một IAM/Spring Security/DLP product.

~~~yaml
policy_id: data_owner_accountability
version: 4
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_asset_owner: restrict_and_escalate
  unknown_purpose: deny_new_collection
  unclassified_field: restrict_and_review
  missing_recipient_contract: deny_new_transfer
  owner_approval_without_effective_verification: pending
  expired_delegation: deny
  self_approval_for_sensitive_exception: review
  missing_target_evidence: partial_or_unknown
  retention_policy_conflict: escalate_to_authority
  raw_personal_data_in_approval_ledger: forbidden

roles:
  - role_ref: LOGISTICS-DATA-OWNER
    accountable_for:
      - SHIPMENT-OPERATIONAL-DATA
    allowed_decisions:
      - classification_proposal_approval
      - field_necessity_approval
      - recipient_sharing_within_scoped_contract
      - lifecycle_review
    required_reviews:
      high_risk_external_sharing:
        - SECURITY-REVIEW
        - PRIVACY-REVIEW

  - role_ref: LOGISTICS-STEWARD
    delegated_activities:
      - inventory_maintenance
      - evidence_collection
      - schema_change_proposal
    disallowed_decisions:
      - new_unreviewed_restricted_recipient
      - override_retention_hold
      - blanket_bulk_export

assets:
  - asset_ref: SHIPMENT-STATUS-DATASET
    accountable_role_ref: LOGISTICS-DATA-OWNER
    steward_ref: LOGISTICS-STEWARD
    custodian_ref: ORDER-PLATFORM
    classification_policy_ref: SHIPMENT-LABELS-V3
    purpose_refs:
      - shipment_status_lookup
      - shipment_status_sync
    field_contract_refs:
      - STATUS-API-V2
      - PARTNER-STATUS-V2
    retention_policy_ref: SHIPMENT-LIFECYCLE
    review_triggers:
      - FIELD_CHANGE
      - PURPOSE_CHANGE
      - SDK_CHANGE
      - VENDOR_CHANGE
      - SUBJECT_REQUEST
      - INCIDENT
      - BACKUP_RESTORE

approvals:
  require_decision_ref: true
  require_current_owner_assignment: true
  require_purpose_and_field_scope: true
  require_recipient_and_row_scope_for_transfer: true
  require_evidence_for_effective_enforcement: true
  require_per_target_disposition_results: true
  require_delegation_scope_and_expiry: true

audit:
  allow:
    - decisionRef
    - assetRef
    - purposeRef
    - policyVersion
    - ownerRoleRef
    - targetCategory
    - state
    - evidenceRef
  deny:
    - rawCustomerProfile
    - recipientPhone
    - identityDocumentImage
    - accessToken
    - rawAiPrompt
    - unredactedSupportNote
  retention_policy_ref: GOVERNANCE-METADATA-LIFECYCLE
~~~

### 27.1. YAML là hợp đồng quản trị, không phải enforcement

Nếu owner role chỉ ghi trong YAML nhưng API/admin vẫn cho anonymous export, governance FAIL. Cần **policy binding tới code/IAM/pipeline và test effective outcome**. Đừng tự động nâng quyền của user vì tên role khớp string trong JSON.

### 27.2. Policy còn thiếu gì?

Một implementation thật cần **actor authentication, grant/contract catalog, signing, storage transaction, database migration, organizational role management, legal applicability, escalation và audit retention**. Những refs trong ví dụ chỉ là dữ liệu giả.

### 27.3. Không phát quyền từ client input

Client tự POST ownerRoleRef=LOGISTICS-DATA-OWNER không làm họ trở thành owner. Quyền phải lấy từ **trusted identity and current role assignments**; mọi quyết định cần kiểm tra asset/action/purpose/expiry.

## 28. SQL PostgreSQL: Ownership registry và decision ledger

Một bảng metadata có thể quản lý assignment/decision/outcome mà **không lưu raw customer data**. Ví dụ sau là schema minh họa cho lab, không phải migration production hoàn chỉnh.

### 28.1. Owner assignment

~~~sql
CREATE TABLE governance_owner_assignment (
    asset_ref          TEXT NOT NULL,
    owner_role_ref     TEXT NOT NULL,
    steward_ref        TEXT NOT NULL,
    custodian_ref      TEXT NOT NULL,
    assignment_version BIGINT NOT NULL DEFAULT 1,
    assignment_state   TEXT NOT NULL,
    effective_from     TIMESTAMPTZ NOT NULL,
    review_due_at      TIMESTAMPTZ,
    PRIMARY KEY (asset_ref, assignment_version),
    CHECK (assignment_version > 0),
    CHECK (assignment_state IN (
        'ACTIVE', 'DELEGATED', 'VACANT',
        'IN_DISPUTE', 'RETIRED'
    ))
);
~~~

Không có unique constraint bảo đảm chỉ có **một ACTIVE assignment** mỗi asset trong mẫu này; thực tế cần **transactional uniqueness hoặc exclusion/partial unique index và concurrent change handling**, cùng role authority. Test ambiguity thay vì coi một SELECT ORDER BY latest là đúng đương nhiên.

### 28.2. Decision và target verification

~~~sql
CREATE TABLE governance_data_decision (
    decision_ref       TEXT PRIMARY KEY,
    asset_ref          TEXT NOT NULL,
    owner_role_ref     TEXT NOT NULL,
    purpose_ref        TEXT NOT NULL,
    decision_type      TEXT NOT NULL,
    field_scope_ref    TEXT NOT NULL,
    recipient_scope_ref TEXT,
    policy_version     TEXT NOT NULL,
    owner_assignment_version BIGINT NOT NULL,
    decision_state     TEXT NOT NULL,
    approved_at        TIMESTAMPTZ,
    expires_at         TIMESTAMPTZ,
    evidence_ref       TEXT,
    decision_version   BIGINT NOT NULL DEFAULT 1,
    CHECK (decision_version > 0)
);

CREATE TABLE governance_target_verification (
    decision_ref       TEXT NOT NULL
                       REFERENCES governance_data_decision(decision_ref),
    target_ref         TEXT NOT NULL,
    target_state       TEXT NOT NULL,
    verification_ref   TEXT,
    updated_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (decision_ref, target_ref)
);
~~~

Tránh mở decisionType/decisionState tự do trong sản phẩm thật nếu cần enforce enum/versioned semantics. Quyền cho INSERT/UPDATE/DELETE phải **qua authenticated service/policy**, không cấp toàn domain owners quyền sửa ledger trực tiếp.

### 28.3. Optimistic concurrency

~~~sql
UPDATE governance_data_decision
SET decision_state = 'REVIEW_REQUIRED',
    decision_version = decision_version + 1
WHERE decision_ref = :decision_ref
  AND decision_version = :expected_version
  AND decision_state = 'APPROVED';
-- Require exactly one affected row; re-read decision on conflict.
~~~

Không tin :expected_version/:decision_ref từ client là đủ quyền; lớp application phải kiểm tra **actor authority, asset ownership và policy**. Một update thành công chỉ thay **decision metadata**, không tự revoke external data access.

### 28.4. Query backlog không chứa PII

~~~sql
SELECT asset_ref, owner_role_ref, decision_state,
       COUNT(*) AS decision_count
FROM governance_data_decision
WHERE decision_state IN (
    'REVIEW_REQUIRED', 'PENDING_VERIFICATION'
)
GROUP BY asset_ref, owner_role_ref, decision_state
ORDER BY decision_count DESC;
~~~

Báo cáo governance vẫn có thể tiết lộ dự án/asset nhạy cảm nên cần permission và aggregation phù hợp.

### 28.5. Không dùng DELETE FROM ledger để “sửa số liệu”

Nếu decision bị revoke/hết hiệu lực, ghi state/version và history có kiểm soát; không xóa audit trails trái policy. Đồng thời không giữ metadata vô thời hạn chỉ vì là audit: áp retention/hold theo nguồn có thẩm quyền.

## 29. Java/Spring Boot: Ranh giới kiểm tra owner authority

Ví dụ Java 17 sau trình bày **một service kiểm tra authority đã xác thực** trước khi tạo decision; không phải hệ thống IAM/PDP hoàn chỉnh hay endpoint production.

### 29.1. Domain records

~~~java
import java.time.Instant;
import java.util.Set;

record GovernanceActor(
        String authenticatedActorRef,
        Set<String> effectiveRoleRefs) {}

record OwnerAssignment(
        String assetRef,
        String ownerRoleRef,
        long assignmentVersion,
        boolean active) {}

record OwnerDecisionCommand(
        String assetRef,
        String purposeRef,
        String fieldScopeRef,
        String recipientScopeRef,
        String decisionType,
        long expectedAssignmentVersion) {}

record OwnerDecisionResult(
        String decisionRef,
        String state,
        String reasonCode) {}

interface AssignmentRepository {
    OwnerAssignment currentForAsset(String assetRef);
}

interface DecisionPolicy {
    boolean actionAllowed(
        GovernanceActor actor,
        OwnerAssignment assignment,
        OwnerDecisionCommand command);
}

interface OwnerDecisionRepository {
    OwnerDecisionResult recordPendingVerification(
        GovernanceActor actor,
        OwnerAssignment assignment,
        OwnerDecisionCommand command);
}
~~~

### 29.2. Kiểm tra authority và scope

~~~java
public final class OwnerDecisionService {
    private final AssignmentRepository assignments;
    private final DecisionPolicy policy;
    private final OwnerDecisionRepository decisions;

    public OwnerDecisionService(
            AssignmentRepository assignments,
            DecisionPolicy policy,
            OwnerDecisionRepository decisions) {
        this.assignments = assignments;
        this.policy = policy;
        this.decisions = decisions;
    }

    public OwnerDecisionResult approveScoped(
            GovernanceActor actor,
            OwnerDecisionCommand command) {

        if (actor == null || command == null) {
            return new OwnerDecisionResult(
                null, "DENIED", "MISSING_CONTEXT");
        }

        OwnerAssignment a =
            assignments.currentForAsset(command.assetRef());

        if (a == null || !a.active()
                || a.assignmentVersion()
                   != command.expectedAssignmentVersion()) {
            return new OwnerDecisionResult(
                null, "REVIEW_REQUIRED", "OWNER_STATE_CHANGED");
        }

        if (!actor.effectiveRoleRefs()
                  .contains(a.ownerRoleRef())) {
            return new OwnerDecisionResult(
                null, "DENIED", "NOT_OWNER");
        }

        if (!policy.actionAllowed(actor, a, command)) {
            return new OwnerDecisionResult(
                null, "DENIED", "OUTSIDE_APPROVAL_SCOPE");
        }

        return decisions.recordPendingVerification(
            actor, a, command);
    }
}
~~~

### 29.3. Phạm vi minh họa

Đoạn code không tự kiểm tra **authn implementation, separation of duties, delegated expiry, second approval, legal constraints, current tenant, downstream/hold policies, transactionality hoặc database CAS**. Đây là **skeleton**, không phải production-ready secure approval service.

### 29.4. PENDING_VERIFICATION là chủ đích

Sau phê duyệt, kết quả chỉ là **decision recorded**, không phải actual API/DB/vendor state. Worker enforcement và verifier tiếp tục riêng. Nếu một downstream target chưa có evidence, overall phải PARTIAL/UNKNOWN theo policy.

### 29.5. Owner role có trong JWT không đủ

Role claims có thể stale sau khi ownership transfer/revoke. Cần **current assignment/version và policy authority** ở thời điểm phê duyệt, với token/caching design phù hợp.

## 30. JUnit và kiểm thử âm tính cho quyền owner

Test không chỉ đảm bảo owner hợp lệ có thể duyệt, mà phải ngăn **wrong owner, stale version, owner vacancy, recipient outside scope và approval without evidence**. Ví dụ JUnit dưới dùng implementation trong mục 29.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Set;
import org.junit.jupiter.api.Test;

class OwnerDecisionServiceTest {
    private OwnerDecisionCommand cmd(long v) {
        return new OwnerDecisionCommand(
            "SHIPMENT-STATUS-DATASET",
            "shipment_status_sync",
            "PARTNER-STATUS-V2",
            "SYN-STATUS-PARTNER",
            "SHARING_APPROVAL",
            v);
    }

    private OwnerDecisionService service(
            OwnerAssignment assignment,
            boolean allowed) {
        AssignmentRepository repo = asset -> assignment;
        DecisionPolicy policy = (actor, a, c) -> allowed;
        OwnerDecisionRepository decisions =
            (actor, a, c) -> new OwnerDecisionResult(
                "SYN-DECISION-041",
                "PENDING_VERIFICATION",
                "RECORDED");
        return new OwnerDecisionService(repo, policy, decisions);
    }

    @Test
    void authorizedOwnerRecordsPendingNotVerified() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 4L, true),
            true);

        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-A",
                Set.of("LOGISTICS-DATA-OWNER")),
            cmd(4L));

        assertEquals("PENDING_VERIFICATION", result.state());
    }

    @Test
    void wrongOwnerCannotApprove() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 4L, true),
            true);

        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-B",
                Set.of("ANALYTICS-DATA-OWNER")),
            cmd(4L));

        assertEquals("DENIED", result.state());
    }

    @Test
    void staleAssignmentRequiresReview() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 5L, true),
            true);
        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-A",
                Set.of("LOGISTICS-DATA-OWNER")),
            cmd(4L));
        assertEquals("REVIEW_REQUIRED", result.state());
    }

    @Test
    void deniedPolicyCannotBeOverriddenByRole() {
        var service = service(
            new OwnerAssignment(
                "SHIPMENT-STATUS-DATASET",
                "LOGISTICS-DATA-OWNER", 4L, true),
            false);
        var result = service.approveScoped(
            new GovernanceActor(
                "SYN-ACTOR-A",
                Set.of("LOGISTICS-DATA-OWNER")),
            cmd(4L));
        assertEquals("OUTSIDE_APPROVAL_SCOPE",
                     result.reasonCode());
    }
}
~~~

### 30.1. Unit test chưa kiểm tra authorization thật

Trong unit tests, role đến từ fixture. Cần integration tests với **real identity provider/role service, token revocation, delegated grants, concurrent assignments và actor spoofing**, trong sandbox. Không dùng JUnit PASS để tuyên bố approvals đã an toàn trên production.

### 30.2. Không dùng dữ liệu thật cho policy fixtures

Dùng SYN-OWNER/ASSET/RECIPIENT, không chép customer data hoặc internal secret vào YAML, SQL seed, logs hoặc CI artifacts. Một approval workflow để quản trị privacy không nên tạo PII mới trong testing.

### 30.3. Kiểm thử effective enforcement riêng

Sau service trả PENDING_VERIFICATION, E2E cần kiểm tra **API field allowlist, database roles/row scope, vendor test sink, log minimization, retention and deletion**. Phê duyệt đúng actor là **một tầng**, không phải toàn bộ result.

## 31. Đo hiệu quả owner accountability bằng metrics có nghĩa

Một governance dashboard có thể báo “100% datasets đã gán owner” trong khi nhiều data copies, purposes và approval decisions vẫn thiếu người chịu trách nhiệm. Cần đo **coverage, timeliness, quality, actual enforcement và unverified outcomes**.

### 31.1. Chỉ số vận hành

| Metric | Ý nghĩa | Caveat |
| --- | --- | --- |
| Assets with active accountable owner / total known assets | Ownership coverage | Inventory thiếu làm denominator sai |
| Data copies with owner/custodian | Coverage của derived and backup paths | Có thể chưa phát hiện shadow copies |
| New field changes reviewed before release | Preventive governance | CI bypass/SDK defaults chưa cover |
| Unclassified fields with open review | Data classification debt | Zero không có nghĩa classifier chính xác |
| Approved purposes with field necessity evidence | Minimization quality | Documented purpose vẫn có thể thiếu rationale |
| Data sharing contracts with recipient-specific allowlist | Egress scope | Need actual payload verification |
| Owner decisions expiring/overdue | Backlog và expiry control | Có ngoại lệ được duyệt hợp lệ |
| Owner vacancy/delegation conflicts | Continuity risk | Needs escalation |
| Effective privilege discrepancies | IAM/ABAC enforcement drift | Probe coverage theo DB/service |
| Raw PII in telemetry findings | Excess collection signals | Content scanning có false negatives |
| Unapproved SDK/vendor destinations | Shadow data movement | Egress discovery may be incomplete |
| Retention holds overdue for review | Exception governance | Hold hợp pháp có thể dài |
| Deletion/restriction target verification rate | Lifecycle completion evidence | ACK không phải verified |
| Unknown vendor/backup copy outcomes | Residual risk visibility | Not all targets independently inspectable |
| Time from approved change to verified enforcement | Quality of handoff | Large changes need staged rollout |
| Owner decision reopen/reversal count | Policy quality/drift | Một số reopen là review đúng |
| Regretted approvals/incidents | Risk learning | Có reporting bias |
| Synthetic negative test pass rate | Guardrail assurance | Test coverage chưa exhaustive |

### 31.2. Không chỉ tính số lượng phê duyệt

Tối ưu chỉ số “approve nhanh nhất” có thể thúc đẩy owner chấp thuận quá rộng. Đặt mục tiêu **đúng scope, đủ evidence, giảm dữ liệu thừa và không còn unowned risks**; cần xem chất lượng ngoài tốc độ.

### 31.3. Đo theo scope và thời gian

Một quyết định đúng ở API gateway tuần trước không chứng minh **SDK mới không auto-capture** hôm nay. Metrics nên có **policyVersion, deployment/collectorVersion, observation window, covered targets và blind spots**. Không dùng labels với raw customer IDs.

### 31.4. Trạng thái UNKNOWN là tín hiệu cần hành động

Một tỷ lệ unknown thấp có thể là do inventory chưa nhận diện vendor; không xóa trạng thái UNKNOWN chỉ để dashboard xanh. Owner phải thấy **unknown count + inventory confidence + assigned follow-up**.

## 32. Data incident: Ai chịu trách nhiệm khi dữ liệu bị thu/chia sẻ thừa?

Giả sử analytics SDK tự gửi recipientPhone tới external provider trong nhiều ngày. Một phản ứng tốt không phải đổ lỗi cho mobile developer hoặc một data owner duy nhất; cần tách **business decision, configuration, controls và downstream exposure**.

### 32.1. Playbook phân trách nhiệm

1. **Intake finding:** DLP, user report, security monitoring hoặc vendor message.
2. **Define scope:** Category, purpose, SDK/version, affected endpoints, recipients và time window.
3. **Locate accountable owner:** Data asset/purpose/recipient registry; nếu chưa có, governance escalation.
4. **Contain current flow:** SDK autocapture off, DTO allowlist, logging sanitized, egress restrictions.
5. **Assess effective exposure:** Provider/sink thực sự nhận gì, có retries/log copies không?
6. **Check applicable duties:** Legal/privacy/security incident lead review notification/contract needs nếu phù hợp.
7. **Inventory derived targets:** Analytics, BI, vendor, APM, queues, backups, support exports.
8. **Owner decision:** Approved minimally necessary future fields and disposition scope; required reviewers sign.
9. **Technical remediation:** Platform/mobile/data team implement and deploy.
10. **Independent verification:** Synthetic network captures, DB/API/recipient probes, policy version and no bypass.
11. **Downstream disposition:** Vendor/processor cleanup, retention exceptions and target evidence.
12. **Communication:** Safe status and limits, không gắn raw PII vào broad incident channel.
13. **Root cause:** Vì sao owner review/CI/SDK policy/monitoring không phát hiện trước?
14. **Governance correction:** Update owner registry, contracts, review triggers và training.
15. **Closure:** Verified targets và residual PARTIAL/UNKNOWN rõ ràng.

### 32.2. Owner phải nhìn thấy actual enforcement

Một patch code loại phone khỏi analytics event nhưng **offline mobile queue và vendor historical copies** vẫn còn: owner cần nhận bản trạng thái **new collection blocked, old copies pending**. Không ký incident closed hoàn toàn chỉ vì release deployed.

### 32.3. Quản trị emergency exceptions

Khi service outage gây nhu cầu export rộng để khôi phục, có thể có emergency workflow theo charter. Test **reason, asset, actor, exact scope, expiry, logging, post-review và cleanup**, không bật raw data lake chung cho tất cả operators.

### 32.4. Không tự suy nghĩa vụ thông báo

Mức độ incident, deadline và bên phải được thông báo phụ thuộc luật/hợp đồng và hoàn cảnh; owner phối hợp bộ phận có thẩm quyền đánh giá. Không kết luận “không có breach vì vendor hợp đồng” hoặc “có breach vì một alert” mà chưa xác minh exposure.

## 33. Change management và CI/CD: Quyết định phải đi vào hệ thống

Một data governance policy lưu trong catalog chỉ hữu ích khi **schema, infrastructure-as-code, authorization, SDK config và runtime collectors** được kết nối để phát hiện drift.

### 33.1. Những thay đổi cần yêu cầu owner review

| Change | Test/gate cần có |
| --- | --- |
| API/DTO thêm field | Field-purpose necessity và schema diff |
| ORM fetch thêm nested relation | Actual SELECT/read projection |
| Kafka event thêm key/header | Producer contract, subscriber scope |
| CDC connector thêm table | Raw lane/field scope và consumers |
| SDK analytics update | Autocapture/session replay network test |
| S3/object bucket ACL đổi | Effective unauthorized read probe |
| Vendor SaaS OAuth scope tăng | Recipient/purpose approval |
| AI tool truy cập CRM mới | Tool authorization và minimal context |
| Logging/APM config bật body capture | Sensitive field/credential negative tests |
| Retention job/hold change | Per-target disposition semantics |
| Backup restore/migration | Current decision reconciliation |
| Owner role transfer | Pending approvals and delegates revalidated |
| Policy classification changed | Downstream deny/masking/sharing tests |
| Data subject request workflow changed | Scope/identity/race/response test |

### 33.2. Release gate có điều kiện

Một change thêm Restricted field có thể **backward compatible** về schema nhưng không hợp lệ cho status analytics purpose. CI phải kiểm tra **approved policy scope**, không chỉ JSON parse/ABI compatibility.

### 33.3. Rollout bằng synthetic verification

Sử dụng **synthetic tenants A/B, marker hư cấu và test sinks** để xác minh actual emitted bytes, wrong-tenant denial, TTL/restore policies. Không gửi raw customer contact sang test partner để “tập” DLP.

### 33.4. Policy drift là vấn đề owner

Nếu producer V3 khác contract V2, owner quyết định **migrate, narrow projection hoặc stop field**, không tự cho registry học từ production traffic rồi sửa allowlist một cách im lặng.

### 33.5. Rollback cũng cần review

Rollback về SDK cũ có thể bật lại autocapture; restore backup có thể làm sống dữ liệu bị xóa. Release plan cần **safe rollback, decision/version checks và current policy enforcement**.

## 34. Các anti-pattern khiến data owner mất khả năng giải trình

**Anti-pattern 1 — Data owner là tên trên slide.** Không có asset scope, decision rights, alerts hoặc owner backup.

**Anti-pattern 2 — Technical admin làm owner mặc định.** Server admin biết quyền SQL nhưng không tự có business purpose cho từng field.

**Anti-pattern 3 — Một owner cho tất cả domain.** Cross-domain decisions thiếu người chịu trách nhiệm từng field/recipient.

**Anti-pattern 4 — Approval theo entity, không theo purpose.** Duyệt CustomerEntity cho status API khiến contact/address đi quá rộng.

**Anti-pattern 5 — Dùng classification thay need-to-know.** Data Internal có thể vẫn thừa, Restricted có thể được dùng đúng task với quyền.

**Anti-pattern 6 — “Internal nên ALLOW.”** Internal SaaS/BI/data lake vẫn có recipients, linkability và retention risk.

**Anti-pattern 7 — Ghi “owner approved” nhưng không verify.** Gateway/API/SDK thực tế vẫn phát raw fields.

**Anti-pattern 8 — Approval không có expiry/review trigger.** New vendor/SDK/field dùng quyết định cũ.

**Anti-pattern 9 — Steward được giao mọi quyền vô hạn.** Không phân biệt đề xuất với phê duyệt sensitive change.

**Anti-pattern 10 — Reviewer chính là người tạo bằng chứng.** Thiếu độc lập ở quyết định rủi ro cao.

**Anti-pattern 11 — Dùng global allowlist cho mọi recipient.** Courier vs analytics có field needs khác nhau.

**Anti-pattern 12 — Bỏ qua dữ liệu dẫn xuất.** OCR, AI embeddings, logs và exports vẫn linkable.

**Anti-pattern 13 — Từ chối mọi yêu cầu xóa vì có một legal hold.** Hold cần scope; data không thuộc hold có thể phải xử lý.

**Anti-pattern 14 — Coi vendor 202 là xóa xong.** ACK, applied, verified có các giới hạn khác nhau.

**Anti-pattern 15 — Tự downgrade nhãn để test xanh.** Classification conflict cần review.

**Anti-pattern 16 — Cho raw PII vào decision tickets.** Chính governance tạo kho dữ liệu mới.

**Anti-pattern 17 — Dashboard chỉ đo 100% assigned.** Hidden copies và unknown recipients không được tính.

**Anti-pattern 18 — Không thu hồi quyền sau ownership transfer.** Stale token/delegation tiếp tục approve.

**Anti-pattern 19 — Hệ thống tự mở rộng field set khi schema thay đổi.** Approval scope không còn đúng.

**Anti-pattern 20 — Rollback không kiểm tra lifecycle.** SDK cũ hoặc backup phục hồi old data/access.

**Anti-pattern 21 — DLP thay producer-side minimization.** Data đã thu/copy trước khi scanner chặn.

**Anti-pattern 22 — Test bằng dữ liệu production.** QA gây phát tán PII sang CI artifacts/test sinks.

**Anti-pattern 23 — Một owner kiêm legal/controller theo suy đoán.** Vai trò pháp lý phải được xác nhận độc lập.

**Anti-pattern 24 — Không ghi lý do từ chối.** User/team tìm workaround không minh bạch.

**Anti-pattern 25 — Bản sao có custodian nhưng không có purpose owner.** Platform giữ data không ai quyết định có nên giữ.

## 35. Onboarding, handover và kiểm tra năng lực owner

Data owner có thể có thẩm quyền nghiệp vụ nhưng chưa quen data lineage, DLP, pseudonymization hoặc retention. Governance phải hỗ trợ **tools và năng lực ra quyết định**, không chỉ trừng phạt sau sự cố.

### 35.1. Checklist khi nhận ownership

- Tôi có danh sách **assets và data categories** thực sự chịu trách nhiệm không?
- Có **purpose catalog** cho từng collector/consumer không?
- Field necessity, row scope và retention đã có evidence nào?
- Có raw data trong logs, APM, AI, BI, test/backup không?
- Ai là **steward/custodian/security/privacy** hỗ trợ?
- Các decisions đang APPROVED/REVIEW/PARTIAL nào chưa hoàn tất?
- Delegated approvals nào còn hiệu lực, ai đã nghỉ việc?
- Có new vendor/subprocessor/region nào chưa review?
- Tôi có quyền xem **metadata dashboards và evidence** mà không cần đọc raw PII không?
- Khi phát hiện conflict/incident, tôi chuyển cho ai?
- Một request của chủ thể dữ liệu cần phối hợp owners nào?
- Có cách thử **negative tests** trên synthetic fixtures không?

### 35.2. Handover là một workflow

Khi owner chuyển đội: **freeze/reassign pending sensitive approvals, inventory active exceptions, revoke old decision grants, publish new ownerVersion, notify downstream workflow, verify effective permission và audit history**. Không chỉ đổi một tên trong catalog.

### 35.3. Owner thay thế và khi không có người

Backup owner nên có **delegation scope/time, approval constraints và review queue**. Nếu cả primary/backup unavailable, có thể escalate tới governance body; không tự bật global auto-approval cho hết backlog.

### 35.4. Đào tạo bằng synthetic scenario

Cho owner xem request duyệt analytics status có field recipientPhone và hỏi **business purpose, alternative fields, recipient contract, retention, monitoring, required reviewers và evidence**. Không cần xuất production contact để tập huấn.

## 36. Bài tập thực hành: Từ yêu cầu business tới owner decision

### 36.1. Bối cảnh

Product team đề xuất một dashboard “đánh giá chất lượng giao hàng theo vùng”. Họ muốn ingest **CustomerEntity, deliveryAddress, recipientPhone, deliveryNote, exact GPS, proof PDF** vào analytics SaaS để “phân tích linh hoạt sau này”.

Data owner của domain shipment phải xem nhu cầu thật: dashboard cần **số đơn theo zone, status và time band**, không cần mỗi người nhận là ai.

### 36.2. Nhiệm vụ người học

1. Xác định data assets và owners của các fields.
2. Chọn **approved purpose và output** có thể đo lường.
3. Lập field necessity matrix, phân biệt raw, coarsened, aggregate.
4. Đề xuất recipient-specific schema tối thiểu.
5. Nhận diện SaaS vendor và subprocessors cần review.
6. Xác định data classification/retention/hold implications.
7. Nêu security/privacy reviewers cần có theo charter giả định.
8. Đặt conditions cho approval và expiry/review triggers.
9. Liệt kê tests: wrong tenant, extra field, free text, SDK logging.
10. Nêu downstream copy inventory/backup/restore constraints.
11. Thiết kế metadata-only decision record.
12. Chỉ rõ metrics và evidence cần trước khi chuyển VERIFIED.

### 36.3. Một phương án đầu ra

~~~json
{
  "decisionRef": "SYN-OWNER-EXERCISE-041",
  "purposeRef": "delivery_quality_zone_analytics",
  "proposedRecipientRef": "SYN-ANALYTICS-VENDOR",
  "approvedOutput": [
    "regionZone",
    "statusCategory",
    "timeBucket",
    "aggregateOrderCount"
  ],
  "excludedFields": [
    "recipientPhone",
    "recipientName",
    "deliveryAddress",
    "deliveryNote",
    "exactGPS",
    "proofDocumentBytes"
  ],
  "rowScopeRef": "AUTHORIZED_AGGREGATION_ONLY",
  "decisionState": "CONDITIONAL_APPROVAL",
  "conditions": [
    "VENDOR_REVIEW_REQUIRED",
    "SYNTHETIC_NETWORK_TEST_REQUIRED",
    "RETENTION_AND_DELETION_PLAN_REQUIRED"
  ],
  "evidenceRef": "SYN-EVID-OWNER-041"
}
~~~

Đây là **lựa chọn giả định**, không phải phán quyết rằng mọi aggregate đều ẩn danh hoặc mọi vendor đều được phép. Với small-cell data và khả năng re-identification, cần đánh giá thêm.

### 36.4. Các câu hỏi mở

- Nếu dashboard chỉ dùng zone, tại sao exact GPS vẫn là excess collection?
- Nếu courier cần phone, analytics vendor có quyền phone theo cùng service không?
- Khi SDK tự ghi raw deliveryNote trong crash report, owner chịu trách nhiệm phần nào?
- Nếu BI dùng approved aggregate nhưng retention kéo dài không hạn, quyết định có còn đúng không?
- Khi owner nghỉ việc trước khi vendor triển khai, approval có tự còn hiệu lực không?
- Nếu classification chuyển sang Restricted, data sharing contract phải xử lý thế nào?
- Nếu vendor xóa main record nhưng không biết backup, closure nên được báo ra sao?
- Nếu không có legal/processor owner trong charter, owner có nên tự ký toàn bộ không?

## 37. Ma trận kiểm thử end-to-end cho data owner accountability

| Tình huống | Kỳ vọng |
| --- | --- |
| Dataset có ACTIVE owner đúng scope | Decision routing tới owner phù hợp |
| Dataset mới không có owner | Restrict/review, không silent allow |
| Data owner role vừa bị revoke | Old actor không còn approve |
| Backup owner có delegation còn hiệu lực | Approve chỉ đúng scope |
| Delegation hết hạn | DENY/re-review |
| Owner/technical custodian không trùng | Authn và decision rights riêng |
| Steward tạo proposal | Không tự bypass owner sign-off |
| External vendor sharing cần review thứ hai | Conditional approval không launch sớm |
| Owner tự approve ngoại lệ trái charter | Required review/SoD FAIL |
| A duyệt asset B khác domain | DENY |
| Owner A và B cùng claim asset | IN_DISPUTE, escalation |
| Owner không phản hồi đến review deadline | Escalation, no implicit approval |
| Data field mới không có purpose | Collection gate/review |
| Data field Internal nhưng thừa | Still reject/remove |
| Restricted field cho assigned courier | Purpose and assignment checks |
| Same field trong analytics status | Not automatically allowed |
| New nested JSON property | CI schema/policy drift |
| ORM đổi sang SELECT * | Overfetch review |
| Raw CDC topic có extra columns | Subscriber/field contract review |
| Kafka key chứa phone | Contract guard FAIL |
| Replayed old event có field bị cấm | Current policy re-projection/deny |
| Partner webhook thêm recipientPhone | DLP/field contract FAIL |
| Same partner changes project/account | Destination governance review |
| Vendor thêm subprocessor | Required transfer/processor review |
| Vendor chỉ ACK deletion | Remains not verified |
| External access revoked | Effective old tokens/links denied |
| Source data đã xóa nhưng search còn | Overall PARTIAL |
| Backup restored old user data | Current decision reconciliation |
| Analytics SDK bật autocapture | New purpose/field review and test |
| APM logs raw request | Minimization alert, technical fix |
| DLP alert chứa raw match | Evidence privacy FAIL |
| AI tool retrieves all tenant profiles | Tool scope/owner review |
| Embedding chứa linkable data | Derived ownership retained |
| Product đề nghị tăng retention chung | Specific scope/authority review |
| Hold chỉ cho invoice nhưng áp lên marketing copy | Hold scope FAIL |
| Request delete trong khi hold active | Separate eligible vs retained targets |
| User access request cần multiple domains | Coordinated owners/field rules |
| Support case contains third-party data | Redaction/exclusion decisions |
| New owner accepts without reviewing active exceptions | Handover incomplete |
| Owner transfer leaves old approval token | Effective revoke FAIL |
| Reviewer self-approves two-person control | Independence FAIL |
| CI detects new field; owner rejects | No deployment/collection of field |
| CI detects new field; owner approves | Must still verify actual emitted bytes |
| Owner decision stored; API bypasses policy | Enforcement FAIL |
| Owner approved; only some targets verified | PARTIAL, not all-green |
| Unknown vendor backup handling | UNKNOWN with assigned follow-up |
| Owner dashboard claims 100% when lineage incomplete | Coverage caveat |
| Decision record logs full customer profile | Audit minimization FAIL |
| RequestRef used as metrics label per customer | Privacy observability review |
| Production data used in routine governance test | Synthetic fixture policy FAIL |
| Owner offboarding in middle of review | Reassign and re-evaluate grants |
| Exception has no expiry/review | Governance FAIL |
| Old owner approval on new purpose | Fresh approval/compatibility review |
| Public label conflicts with sensitive content scan | Review/restrict, not auto-downgrade |
| New consumer reads derived data | Ownership and purpose contract review |
| Emergency bulk export | Scoped break-glass and post-review |
| Rollback deploys old SDK | Effective collection guard check |
| Decision policy registry unavailable | No unconditional allow |
| Reviewer and owner disagree | Escalate by charter, no shortcut |
| Data cleared in source but vendor copy pending | Accurate report, per-target evidence |

### 37.1. Given–When–Then: Sai quyền phê duyệt

~~~text
Given:
  - SHIPMENT-STATUS-DATASET owner is LOGISTICS-DATA-OWNER version 4
  - ANALYTICS-DATA-OWNER does not have delegated authority
When:
  - Analytics owner attempts approval for recipientPhone export
Then:
  - decision service denies approval
  - no field contract is widened
  - audit records role/category/reason only
~~~

### 37.2. Given–When–Then: Approval đúng nhưng chưa thực thi

~~~text
Given:
  - Proper owner approves minimal status field set
  - API producer V1 still serializes whole CustomerEntity
When:
  - synthetic network test sends status event
Then:
  - unwanted fields are detected
  - enforcement verification fails or stays pending
  - overall decision is not VERIFIED for the production path
~~~

### 37.3. Given–When–Then: Owner chuyển nhiệm vụ

~~~text
Given:
  - Owner A was assigned asset version 4
  - Assignment moves to owner B version 5
When:
  - A uses old session/approval token
Then:
  - authority/version check rejects stale approval
  - open decisions are reassigned and reviewed
  - owner history remains auditable
~~~

### 37.4. Given–When–Then: Retention và downstream copies

~~~text
Given:
  - Owner approves deletion of eligible contact field
  - Invoice data has scoped approved preservation hold
  - Vendor responds only with ACK
When:
  - deletion execution and verification run
Then:
  - eligible source/contact is processed
  - invoice is restricted and held only in approved scope
  - vendor target remains pending/unverified
  - overall status stays PARTIAL with reason and owner
~~~

### 37.5. Test oracle phải độc lập

Test expected outcomes nên lấy từ **approved decision rights matrix và synthetic asset graph**, không gọi cùng production approver logic làm oracle. Effective permission probes, safe egress test sink và per-target verification cần độc lập với chữ “approved” trong ticket.

## 38. Case study: Logistics data owner và dự án “Status Intelligence”

### 38.1. Bối cảnh giả định

Một nền tảng logistics đa tenant có:

~~~text
Customer and Shipment databases
  -> Status REST API / mobile courier app
  -> Kafka event and CDC pipeline
  -> Business intelligence dashboard
  -> Support SaaS and evidence document store
  -> OCR/search/AI assistant
  -> APM/logging/analytics SaaS
  -> Backup/restore and retention workflows
~~~

Product team muốn tạo “Status Intelligence” cung cấp dashboard trạng thái và tỷ lệ giao trễ cho đối tác. Data engineer ban đầu đề xuất gửi full **OrderEntity** sang analytics SaaS vì “sau này tiện mở rộng”.

### 38.2. Ownership registry tối thiểu

| Asset | Accountable owner | Steward/custodian | Decision boundary |
| --- | --- | --- | --- |
| ShipmentOperational | Logistics owner | Logistics steward/order service | Purpose, contact/address necessity |
| DeliveryProof | Logistics/evidence domain theo charter | Media storage team | Document/OCR access/retention |
| InvoiceSettlement | Finance owner | Finance/DB platform | Retention/settlement evidence |
| MarketingPreferences | Marketing/privacy domain theo charter | CRM team | Consent/purpose restrictions |
| BIStatusAggregates | BI consumer owner | Data platform | Aggregate use, joins and sharing |
| APM/Logs | Observability custodian + domain data decision | SRE | Raw telemetry risk |
| SupportSaaSExport | Logistics/Support processing owners | Vendor team | Recipient/purpose contract |
| BackupSnapshot | Relevant data owners + Infra custodian | SRE/DR | Restore guard and hold scope |

### 38.3. Field necessity và decision

| Field | Courier assignment | Status partner | Analytics dashboard |
| --- | --- | --- | --- |
| partnerShipmentRef | Có thể | Cần theo contract | Không cần raw nếu aggregate |
| deliveryStatus | Có | Có | Enum/aggregate |
| recipientPhone | Có thể cần | Không | Không |
| deliveryAddress | Có thể cần | Không | Coarse zone nếu đủ |
| exact GPS | Theo task có duyệt | Không | Không mặc định |
| deliveryNote | Khi đúng case | Không | Không |
| proofDocument | Theo nhiệm vụ có quyền | Không | Không |
| statusUpdatedAt | Có thể | Có thể | Time bucket |
| delayBand | Có thể | Có thể | Có |
| tenantRef | Trusted auth context | Recipient-scoped | Internal aggregation scope |

Owner chấp thuận **aggregate zone/status/timeBand/delayBand** thay vì full CustomerEntity, yêu cầu **recipient-specific projection và retention plan**, với review mới nếu team muốn dữ liệu chi tiết hơn.

### 38.4. Approval stage và thực thi

1. Product nêu câu hỏi nghiệp vụ, source và output cần.
2. Steward lập inventory và đề xuất field/row scopes.
3. Logistics owner duyệt business necessity theo domain.
4. BI consumer owner chịu trách nhiệm join/aggregate/downstream copies.
5. Security/privacy/vendor management đánh giá recipient và rules liên quan.
6. Data platform tạo view/projection thay SELECT *.
7. SDK/mobile giảm autocapture theo allowed event fields.
8. Kafka producer phát status-only event schema.
9. AI tool retrieval chỉ truy cập case-bound chunks nếu được duyệt.
10. Logs/APM không dump raw request/prompt.
11. CI/gateway test verify emitted bytes và wrong-tenant cases.
12. Monitor deployment/schema/SDK/recipient drift.
13. Retention/deletion/restore plans gắn owner và target refs.
14. Evidence verifier kiểm tra mỗi path/copy.
15. Owner nhận PASS/PARTIAL/UNKNOWN và điều kiện tái review.

### 38.5. Một thay đổi ngoài dự kiến

SDK V3 tự bật session replay và vendor analytics nhận deliveryNote từ form state. Đây là **new collection path không thuộc approved purpose** dù output dashboard vẫn chỉ là aggregate. Security monitor phát hiện field category drift; owner yêu cầu **containment và disposition review**, mobile team sửa SDK, vendor team xác minh copies, SRE kiểm tra APM và CI thêm regression.

### 38.6. Quy trình xử lý

~~~mermaid
flowchart TD
    A[Owner approves minimal analytics scope] --> B[Deploy data contract and SDK]
    B --> C[Monitor schema and destination drift]
    C --> D{Unexpected deliveryNote collection?}
    D -->|No| E[Periodic owner review]
    D -->|Yes| F[Contain SDK and stop new egress]
    F --> G[Identify vendor/APM/offline copies]
    G --> H[Owner + required reviewers decide actions]
    H --> I[Fix producer and retention paths]
    I --> J[Independent synthetic and target verification]
    J --> K[Report VERIFIED/PARTIAL/UNKNOWN]
    K --> E
~~~

### 38.7. Bảng evidence outcome minh họa

~~~json
{
  "caseRef": "SYN-STATUS-INTELLIGENCE-041",
  "ownerAssignmentVersion": 4,
  "approvedPurposeRef": "delivery_quality_zone_analytics",
  "decisionRef": "SYN-OWNER-DECISION-041",
  "targets": [
    {
      "targetRef": "BI-AGGREGATE-VIEW",
      "outcome": "VERIFIED",
      "evidenceRef": "SYN-EV-BI-041"
    },
    {
      "targetRef": "MOBILE-SDK-V4",
      "outcome": "VERIFIED",
      "evidenceRef": "SYN-EV-SDK-041"
    },
    {
      "targetRef": "APM-LEGACY-LOGS",
      "outcome": "PARTIAL",
      "evidenceRef": "SYN-EV-APM-041"
    },
    {
      "targetRef": "ANALYTICS-VENDOR-HISTORICAL",
      "outcome": "UNKNOWN",
      "evidenceRef": null
    },
    {
      "targetRef": "BACKUP-RESTORE",
      "outcome": "PENDING",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Đây là **kết quả hư cấu**. Owner có thể xác nhận **future SDK field minimization** nhưng không được kết luận toàn hệ thống đã xử lý xong historical vendor/APM copies.

### 38.8. Câu hỏi tự luyện

1. Vì sao owner của API endpoint không tự là owner mọi field trong CustomerEntity?
2. Data steward có thể tự duyệt raw customer contacts cho AI provider không?
3. Khi nào cần phê duyệt khác biệt giữa courier và analytics partner?
4. Việc data field có nhãn Internal có chứng minh cần thiết không?
5. Tại sao DLP PASS không thay kiểm thử producer-side projection?
6. Một SDK upgrade có thể làm owner approval cũ mất phù hợp thế nào?
7. Nếu vendor nhận dữ liệu nhưng chỉ báo HTTP 202, kết luận nào phù hợp?
8. Retention hold cho invoice có tự cho giữ marketing copy không?
9. Ai chịu trách nhiệm ở bước technical enforcement và ai chấp nhận scope?
10. Owner nghỉ việc nhưng approval cũ chưa hết hạn, cần kiểm tra gì?
11. Cách nào báo owner unknown mà không mở implicit approval?
12. Vì sao cần synthetic A/B tenants có cùng local orderRef?
13. Metadata ledger có thể chứa raw phone để tiện audit không?
14. Nếu vector index vẫn chứa contact text sau source delete, ownership có hết không?
15. Khi một decision đúng nhưng runtime sai, state nên là gì?
16. Tại sao một dashboard 100% assigned owners có thể gây tự tin sai?
17. Rule nào xác định retention legal hold theo luật áp dụng?
18. Điều kiện nào để đánh dấu VERIFIED chỉ cho một target?

## 39. Checklist dành cho data owner và governance team

- **Asset scope:** Có assetRef/domainRef, source/copy inventory rõ.
- **Assignment:** Accountable owner và backup owner có hiệu lực, version/expiry.
- **Steward/custodian:** Vai trò hỗ trợ, không đồng nghĩa quyền approval.
- **Purpose:** Mỗi collector/consumer có purposeRef đã duyệt.
- **Classification:** Data category/label, unknown/conflict review.
- **Field necessity:** Explicit fields và nested paths, không SELECT * theo thói quen.
- **Row scope:** Tenant/case/assignment/time window từ nguồn tin cậy.
- **Precision/frequency:** Bounded và phù hợp output.
- **Collection points:** Web/mobile SDK/API/OCR/telemetry có inventory.
- **Access:** Role/action/purpose grants, privileged access và revoke tests.
- **Internal reuse:** New analytics/BI/AI purpose phải review.
- **Sharing:** Recipient-specific allowed fields, contracts và subprocessors.
- **Data contracts:** Schema/version/field allowlist và CI drift alerts.
- **Logs/DLP:** Không raw phone/token/prompt/identity proof trong alerts.
- **AI/RAG:** Minimal tool retrieval, provider/data handling, embeddings lifecycle.
- **Nonprod:** Synthetic fixtures, production-derived snapshots hạn chế.
- **Copies:** Cache, CDC, Kafka, DLQ, support SaaS, search, BI, backup.
- **Retention:** PolicyRefs, start events, exceptions, restricted holds.
- **Deletion:** Per-target plan và verified results, không ACK=complete.
- **Restore:** Current policy/subject decisions re-applied trước serving.
- **Subject rights:** Privacy/case flow hợp tác nhiều owners theo applicability.
- **Delegation:** Scope/time/approval limits và revoke checks.
- **SoD:** Required reviews độc lập khi risk cao.
- **Owner transfer:** Handover pending decisions, exceptions, old grants revoke.
- **Approval:** DecisionRef với purpose, field, recipient, classification và expiry.
- **Enforcement:** Implementation/config/probe/test độc lập với sign-off.
- **Review:** Trigger sau schema, SDK, vendor, legal policy, incident, restore.
- **Metrics:** Owner coverage và unknown copies, expired decisions, drift.
- **Audit:** Metadata-only evidence, ACL/retention, no raw PII.
- **Incidents:** Accountable owner + security/legal/privacy escalation phù hợp.
- **Policy conflict:** Resolution/alternative ghi nhận, không implicit ALLOW.
- **Testing:** Negative cross-tenant, stale owner/delegation, new fields, vendor sinks.
- **Residual risk:** PARTIAL/UNKNOWN có owner và next action.
- **Closure:** Phân biệt approved, implemented, verified và historical copies.

## 40. Tổng kết

**Data owner accountability** không chỉ là gán một chức danh cho dataset. Đó là năng lực **xác định và chịu trách nhiệm về quyết định dữ liệu ở đúng phạm vi**, có authority rõ, cân nhắc mục đích và tính cần thiết của từng field/row/precision/recipient, phối hợp những phê duyệt bắt buộc và kiểm tra xem hệ thống thực tế có vận hành như quyết định hay không.

Quy trình bền vững đi từ **inventory và owner assignment → classification, purpose và minimization → scoped approvals/RACI/delegation → technical enforcement ở API/DB/SDK/events/vendor → privacy-safe monitoring → retention/hold/correction/deletion/restore → per-target evidence → event-driven review và escalation**. Chủ sở hữu dữ liệu không thay thế security, privacy, legal, steward hay technical custodian; trách nhiệm giải trình mạnh là **phối hợp đúng ranh giới, không tự vượt thẩm quyền và không để dữ liệu vô chủ**.

Một chữ ký, một ticket Approved, một commit triển khai, một DLP alert hay một vendor ACK **không tự chứng minh dữ liệu đã được xử lý đúng ở mọi nơi**. Khi asset chưa có owner, quyết định hết hiệu lực, vendor copy chưa rõ hoặc verification thiếu coverage, hệ thống phải báo **REVIEW_REQUIRED, PENDING, PARTIAL hoặc UNKNOWN** kèm owner và bước tiếp theo, thay vì tô xanh giả tạo. Đây là cầu nối giữa governance và các kiểm soát phân loại, tối thiểu hóa, masking, access, sharing, logging, data subject requests và lifecycle của toàn mô-đun.




