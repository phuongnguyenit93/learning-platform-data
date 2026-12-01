# Test data subject flow: Kiểm thử vòng đời yêu cầu của chủ thể dữ liệu từ tiếp nhận đến xác minh hoàn tất

> **Chương:** Testing  
> **Chủ đề:** Test data subject flow  
> **Mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **data subject flow** và phạm vi kiểm thử các yêu cầu liên quan đến dữ liệu của một cá nhân, từ tiếp nhận, xác minh, đánh giá đến thực thi, thông báo và bằng chứng.
2. Tách **quyền theo quy định/hợp đồng/chính sách áp dụng** khỏi việc triển khai kỹ thuật; không giả định mọi chủ thể có cùng quyền hay mọi request phải được chấp nhận và xử lý trong một thời hạn cố định.
3. Viết ma trận test **request type × actor × subject × tenant × source/derived copies × processor × retention/hold × outcome** với expected results có thể kiểm chứng.
4. Kiểm thử **xác minh danh tính theo rủi ro**, quyền đại diện, account recovery, nhiều định danh và giới hạn dữ liệu cần thu khi xử lý yêu cầu.
5. Thiết kế test flows cho **truy cập/bản sao dữ liệu, sửa sai, xóa, hạn chế xử lý, phản đối, rút lại chấp thuận, di chuyển dữ liệu** và các tình huống không đủ điều kiện.
6. Theo vết dữ liệu ở **database, object storage, logs, caches, search/OCR, analytics, AI/RAG, events, backups, test environments và third parties**, thay vì chỉ kiểm tra bảng nguồn.
7. Phân biệt **REQUEST_ACCEPTED, REQUEST_APPROVED, WORK_APPLIED, TARGET_VERIFIED và RESPONSE_DELIVERED**; phát hiện kết luận hoàn tất giả do ACK hoặc chỉ thực thi một bước.
8. Kiểm thử **retention exception, preservation hold, identity conflicts, shared records, stale replay, retry/idempotency, concurrency, failure recovery và restore reconciliation**.
9. Thực hành **SQL metadata ledger, JSON event contract, Java/Spring Boot workflow skeleton, policy-as-code YAML và JUnit tests** với dữ liệu hoàn toàn hư cấu.
10. Đánh giá **an ninh của response**, nguy cơ lộ dữ liệu người khác, minimization của audit logs và tiêu chí dừng xử lý khi scope chưa rõ.
11. Xây dựng **regression suite và synthetic end-to-end case study** cho một hệ thống giao vận đa tenant.
12. Lập checklist release, đo coverage và ghi **PARTIAL/UNKNOWN** khi chưa chứng minh kết quả tại từng target.

## 1. Test data subject flow là gì?

**Test data subject flow** là kiểm thử toàn bộ chuỗi xử lý một yêu cầu của người có dữ liệu được tổ chức xử lý, chẳng hạn yêu cầu được xem dữ liệu, sửa dữ liệu sai, xóa dữ liệu trong phạm vi được phép hoặc phản đối một mục đích sử dụng. Trọng tâm không phải một endpoint trả mã HTTP đúng, mà là **đúng người, đúng quyền, đúng dữ liệu, đúng quyết định, đúng xử lý, đúng người nhận và đúng bằng chứng**.

Một yêu cầu có thể đi qua:

~~~text
Intake / request registration
  -> identity and representation verification
  -> determine applicable right and scope
  -> inventory & resolve subject identifiers
  -> evaluate retention, hold, conflicts and exemptions
  -> execute on each authorized data target
  -> verify effective changes and downstream copies
  -> send minimal secure response
  -> keep scoped decision/evidence and review leftovers
~~~

Ví dụ một người muốn xóa contact data của đơn hàng đã kết thúc. Một service xóa phone khỏi bảng **customers** nhưng còn phone trong **shipment_events, PDF evidence, support tickets, search index, BI export và vendor cache** thì không được tự kết luận mọi dữ liệu liên quan đã được xử lý. Kết quả có thể là **PARTIAL** hoặc cần exception có căn cứ.

### 1.1. Flow khác API operation đơn lẻ

| Thành phần | Có thể kiểm tra riêng | Chưa chứng minh |
| --- | --- | --- |
| HTTP POST /subject-requests | Request nhận được, validation và response code | Danh tính hợp lệ, phạm vi đầy đủ |
| Identity verifier | Actor có bằng chứng đủ trong case | Quyền pháp lý tự động được duyệt |
| Policy engine | Có decision kèm lý do | Downstream đã thực thi |
| Deletion worker | Một target báo xóa | Caches/backups/vendor đã được xử lý |
| Email notification | Có gửi status tới contact | Đúng subject, secure delivery, không lộ dữ liệu |
| Audit ticket | Có bằng chứng một số bước | Toàn bộ request đã hoàn thành |
| Dashboard green | Các metrics không báo lỗi | Các target ngoài inventory không tồn tại |

### 1.2. Data subject flow không chỉ là xóa dữ liệu

Người học cần kiểm tra **truy cập thông tin, sửa sai, giới hạn xử lý, phản đối, di chuyển dữ liệu và rút lại chấp thuận** trong trường hợp các quyền hoặc thao tác đó áp dụng. Xóa nhầm một hồ sơ đang cần sửa có thể gây hại, còn chia sẻ bản export sai người có thể tạo sự cố nghiêm trọng hơn việc từ chối một yêu cầu không rõ danh tính.

### 1.3. Không đồng nhất “request hợp lệ” với “được xóa hết”

Một yêu cầu hợp lệ có thể dẫn tới **thực hiện đầy đủ, thực hiện một phần, từ chối có lý do, chờ bổ sung thông tin hoặc hạn chế xử lý trong khi đánh giá**. Cần xem quy định, hợp đồng và trường hợp cụ thể. Không tự đặt luật bắt buộc xóa mọi log, giao dịch, bản chứng cứ hoặc backup ngay lập tức.

## 2. Phạm vi quyền và giả định pháp lý khi viết test

Những khái niệm như **access, rectification, erasure, restriction, objection, portability, withdrawal of consent** xuất hiện trong các hệ thống quyền dữ liệu ở nhiều nơi, nhưng **điều kiện, giới hạn, ngoại lệ, thời hạn và hình thức thực hiện có thể khác nhau** tùy luật, vai trò tổ chức, quan hệ hợp đồng, data category và hoàn cảnh.

### 2.1. Phân loại rule nguồn

| Rule source | Ví dụ nội dung có thể cần xét | Cách dùng trong test |
| --- | --- | --- |
| Applicable law/regulation | Quyền/điều kiện, response time, ngoại lệ, notification | Gắn legalRuleRef được legal/privacy xác nhận |
| Contract/data processing agreement | Nghĩa vụ hỗ trợ, bên có trách nhiệm, subprocessor | Gắn contractRef/processorRef |
| Internal policy | Data retention, classification, verification method | PolicyVersion và owner |
| Business workflow | Giao hàng, tranh chấp, hóa đơn, support | PurposeRef, caseRef, expected state |
| Security controls | Tenant isolation, authentication, audit | Technical acceptance criteria |
| Data lifecycle decisions | Deletion hold/correction/retention exception | Current authoritative decision ledger |

**Không** suy rằng chỉ vì giao diện có nút "Delete my data" thì mọi request phải được xóa ngay, hoặc chỉ vì một bảng có retention job thì đáp ứng đủ yêu cầu của chủ thể.

### 2.2. Mục tiêu kiểm thử là tuân theo rule được cấu hình và duyệt

Ví dụ:

~~~yaml
rule_context:
  jurisdiction_ref: LEGAL_REVIEW_REQUIRED
  applicable_rights_ref: SUBJECT_RIGHTS_POLICY_V4
  response_time_policy_ref: TIME_POLICY_V4
  verification_policy_ref: IDENTITY_ASSURANCE_V3
  retention_exception_ref: DATA_RETENTION_DECISIONS
  responsible_owner_ref: PRIVACY_OPERATIONS
~~~

Đây là **metadata giả định**, không khẳng định nghĩa vụ thực tế của bất kỳ quốc gia nào. Test sẽ xác minh hệ thống chọn đúng version/case và trả decision đúng policy. Nghiệp vụ và pháp lý phải phê duyệt các expected outcomes trước khi test.

### 2.3. Quyền được xác nhận ở phạm vi nào?

Một người có thể được truy cập dữ liệu của chính mình nhưng không tự có quyền xem **ghi chú nội bộ của nhân viên, thông tin cá nhân của người khác, tài liệu có bảo mật riêng hoặc secrets vận hành**. Một yêu cầu sửa contact không phải quyền sửa trường payment settlement. Test không để **subjectRef** trở thành bypass của authorization.

### 2.4. Thời hạn xử lý không phải số ngày mặc định

Nếu chính sách áp dụng nêu deadline, tính từ **mốc có thẩm quyền** và xem điều kiện gia hạn, tạm dừng, thời gian xác minh hoặc các ngày đặc biệt theo luật/chính sách. Không đưa số 30/60/90 ngày thành kết luận phổ quát; bài sẽ minh họa với **deadlinePolicyRef** và injected clock.

## 3. Vòng đời chuẩn: Intake, verify, decide, execute, verify, respond

~~~mermaid
flowchart TD
    A[Receive request] --> B[Validate format and minimum metadata]
    B --> C[Verify identity and authority]
    C --> D[Resolve rights, scope, jurisdiction and policy]
    D --> E[Discover data assets and copies]
    E --> F[Evaluate conflicts, retention and holds]
    F --> G{Decision}
    G -->|Approved| H[Execute per target]
    G -->|Needs more information| I[Safe clarification channel]
    G -->|Not approved| J[Reasoned response according to policy]
    H --> K[Verify effective target outcomes]
    K --> L{All required targets resolved?}
    L -->|Yes| M[Deliver scoped secure response]
    L -->|No| N[Track partial/unknown and escalate]
    N --> K
    M --> O[Retain minimal audit and review]
    I --> C
~~~

### 3.1. Sáu điểm cần test

1. **Intake:** Không thu thêm CCCD, ảnh giấy tờ hoặc phone nếu chưa cần; có requestRef và idempotency.
2. **Verification:** Người yêu cầu thực sự có quyền đại diện cho dữ liệu/đối tượng; phương thức đủ theo rủi ro.
3. **Decision:** Xác định đúng quyền/mục đích, phạm vi, các bản ghi và ngoại lệ.
4. **Execution:** Mỗi hệ thống nhận nhiệm vụ đúng operation/record/field/version.
5. **Verification:** Có bằng chứng hiệu lực tại đúng target, không chỉ nhận ACK.
6. **Response and evidence:** Thông báo đúng người qua kênh an toàn và lưu audit tối thiểu.

### 3.2. Một yêu cầu có nhiều nhánh kết quả

Trong một request xóa, **bảng contact** có thể xử lý, **chứng từ kế toán** có thể bị giữ theo rule áp dụng, **analytics store** cần kiểm tra, còn **vendor backup** có evidence hạn chế. Một Boolean "deleted=true" là quá thô và dễ dẫn tới trả lời sai.

### 3.3. Tách trạng thái tiến trình và trạng thái dữ liệu

**REQUEST_APPROVED** không phải **DATA_DELETED**. **DELETE_APPLIED** không phải **DELETE_VERIFIED**. **NOTIFICATION_SENT** không phải **NOTIFICATION_RECEIVED**. Cần lưu cả workflow state và per-target disposition/verification state.

## 4. Các vai trò và trust boundaries

| Vai trò | Công việc | Rủi ro cần test |
| --- | --- | --- |
| Data subject | Người liên quan trực tiếp đến dữ liệu | Account hijack, stale identity |
| Representative/guardian/agent | Yêu cầu thay người khác nếu có căn cứ | Quyền đại diện hết hạn, sai phạm vi |
| Privacy/case officer | Đánh giá và quyết định theo policy | Overprivileged access, approval ngoài thẩm quyền |
| Identity service | Xác minh mức đủ cho case | Over-collection giấy tờ, verification bypass |
| Data owner | Xác định asset/retention/correction | Không biết các data copies |
| Subject resolution service | Nối identifiers tới asset | Nhầm người cùng tên/phone, cross-tenant |
| Execution worker | Thực hiện sửa/xóa/restrict/export | Idempotency, scope, retries |
| Processor/third party | Thực hiện phần được giao và phản hồi | Bản sao tại vendor và subprocessor |
| Evidence verifier | Kiểm tra outcomes | Claim vượt coverage |
| Response gateway | Gửi thông báo/bản sao dữ liệu | Sai recipient, link bearer, content leakage |
| Security/audit | Theo dõi quyền và hành vi | Alert/log chứa raw PII |
| SRE/recovery | Khôi phục hệ thống khi lỗi | Restore resurrect deleted data |

### 4.1. Thẩm quyền của actor là dữ liệu có phiên bản

Một authorization quyết định trước đây có thể hết hiệu lực khi user đổi tenant, đại diện hết hạn hoặc tài khoản bị khóa. Test cần **current effective permissions**, không reuse approvals từ tháng trước cho request mới mà không kiểm tra.

### 4.2. Người xem hồ sơ và người duyệt không nhất thiết là một

Theo policy tổ chức, có thể cần separation of duties cho yêu cầu có dữ liệu nhạy cảm hoặc tác động lớn. Test **role permissions, override approval, break-glass audit**; không mặc định một nhân viên support có quyền xóa mọi tenant data.

### 4.3. External processor không tự là data owner

Một vendor xử lý ticket của người dùng có thể phải chuyển yêu cầu tới organization có thẩm quyền, chứ không tự quyết định mọi quyền. Test **routing và data-handling obligations theo hợp đồng**, không suy quy định pháp lý từ tên vendor.

## 5. Inventory và lineage: Yêu cầu chạm những tài sản nào?

Một subject flow có thể trải qua nhiều nơi hơn bảng **users**:

| Target | Dữ liệu có thể có | Điểm kiểm thử |
| --- | --- | --- |
| Identity/auth DB | AccountRef, email, MFA devices | Scope, security metadata và revoke |
| Order/service DB | Contact, address, orders, notes | Per-field update/delete |
| Document/object store | Signed proof, PDF, images, attachments | Text layer, versions và ACL |
| OCR/search index | Extracted text, thumbnails, tokens | Derived-copy consistency |
| Cache/Redis | Recent profile, status, session mapping | Invalidate đúng key/tenant |
| Event broker/outbox/DLQ | Old raw message, before/after, retry | No stale replay/data resurrection |
| BI/analytics | Export rows, joined identifiers, aggregates | Linkability/retention |
| CRM/support tickets | Conversation, attachments, agent notes | Mixed data/third-party interests |
| Logs/APM/SIEM | Raw request, tokens, trace baggage | Purpose/hold/access |
| AI/RAG/vector store | Prompt, chunks, embeddings | Source/derived deletion scope |
| Email/SMS/notifications | Contact copies, delivery history | Recipient, purpose and retention |
| Test/staging | Production-derived snapshots, screenshots | No unauthorized copies |
| Backup/DR | Snapshots and replicas | Current-policy restore gate |
| Cloud/SaaS partners | Operational and subprocessor copies | Per-recipient contracts/evidence |

### 5.1. Data graph quan trọng hơn table name

Một record **orderRef** có thể xuất hiện trong document path, Kafka key, CRM note và invoice export. Đọc theo **lineage/asset mapping và current scope**, không chỉ DELETE FROM customer WHERE email=... rồi đánh dấu xong.

### 5.2. Các mốc thay đổi dữ liệu cũng phải track

Data bị chỉnh sửa có thể còn trong **event history, change-data-capture, object versions, search cache**. Test cần phân biệt **historical event audit được phép giữ theo rule** với **cache/serving projection** phải cập nhật ngay hoặc theo semantics đã duyệt.

### 5.3. Inventory chưa đầy đủ thì trạng thái phải trung thực

Nếu chưa biết vendor hỗ trợ backup deletion ra sao, đừng tự tuyên bố xóa toàn bộ. Ghi **target UNKNOWN, owner, reason, next review step và evidence limits**.

## 6. Intake: Tiếp nhận yêu cầu mà không thu thập quá mức

Một cổng yêu cầu dữ liệu thường rất dễ yêu cầu người dùng tải giấy tờ, nhập thông tin liên hệ hoặc mô tả chi tiết trước khi biết có cần hay không. **Data minimization áp dụng cho cả quy trình thực thi quyền**.

### 6.1. Metadata tối thiểu gợi ý

~~~json
{
  "requestRef": "DSR-SYN-041",
  "requestType": "ACCESS",
  "requesterSessionRef": "SYN-SESSION-01",
  "submittedChannel": "AUTHENTICATED_PORTAL",
  "requestedScopeRef": "SELF_ACCOUNT_DATA",
  "policyVersion": "SUBJECT-FLOW-V4",
  "receivedAt": "2026-11-30T09:00:00Z"
}
~~~

Các refs là dữ liệu giả. DSR (data subject request) là ký hiệu minh họa; không mang luật áp dụng mặc định. SessionRef hoặc requestRef vẫn có thể linkable, cần ACL và retention.

### 6.2. Các test intake

- Request hợp lệ thiếu trường tùy chọn vẫn được tiếp nhận nếu không có lý do bắt buộc.
- Không chèn **full identity document** vào audit log.
- Không đặt subject email/phone ở URL query hoặc metrics labels.
- Không tạo nhiều tickets khi client retry cùng idempotency key.
- Không trả thông tin về tài khoản/người khác khi người dùng gửi unknown identifier.
- Hạn payload size, content type và số attachments theo policy.
- Không tự gửi raw request body tới external monitoring/AI tool.
- Không cho requester tự chọn tenant/subjectRef không thuộc quyền bằng JSON.
- Có accessible alternative channel khi product policy yêu cầu, nhưng xác minh tương ứng.
- Khi identity chưa xác thực, response không xác nhận có account thuộc số phone/email nào.

### 6.3. Không dùng một mẫu form cho mọi loại yêu cầu

Yêu cầu cập nhật địa chỉ từ authenticated session có thể không cần tải giấy tờ giống với yêu cầu nhận bản sao dữ liệu nhạy cảm qua kênh mới. Áp **verification proportional to risk** thay auto-thu thêm tất cả giấy tờ.

## 7. Xác minh danh tính và quyền đại diện

Xác minh là hàng rào quan trọng nhất trước khi cấp bản sao dữ liệu hoặc sửa/xóa hồ sơ. Tuy nhiên nếu luôn yêu cầu **ảnh định danh, selfie, số tài khoản, lịch sử địa chỉ** dù account đã được xác thực phù hợp, bản thân flow trở thành **excess collection**.

### 7.1. Ma trận ngữ cảnh

| Tình huống | Test | Điều không được giả định |
| --- | --- | --- |
| Authenticated self-service | Request thuộc subject/session đã xác thực | Login luôn đủ cho mọi loại export |
| Password reset gần đây | Step-up hoặc risk review theo policy | Account takeover là bất khả thi |
| Anonymous email request | Verify qua kênh đáng tin trước disclosure | Reply address chứng minh identity |
| Đại diện doanh nghiệp/cá nhân | Authority document/ref và scope | Một lần ủy quyền vô thời hạn |
| Parent/guardian | Eligibility theo rule áp dụng | Quan hệ tự suy từ họ tên |
| Account compromised | Hold high-risk actions/recovery | Yêu cầu xóa chắc hợp lệ |
| Multiple linked accounts | Resolve subject with evidence | Same phone luôn same person |
| Similar names | Disambiguate không tiết lộ người khác | Full name là unique key |
| User no longer controls email | Approved recovery path | Gửi export vào email cũ |
| Tenant transfer | Re-evaluate ownership | Actor có quyền mọi tenant |
| Third-party DSR forwarded | Verify processor role/handoff | Vendor có thẩm quyền quyết định mọi bước |

### 7.2. Test chống account enumeration

Khi requester không xác thực hỏi “email X có dữ liệu không?”, API nên tránh lộ sự tồn tại của tài khoản người khác. Dùng **generic status/secure verification** theo policy. Không log raw sensitive input để triage.

### 7.3. Data subject identity không chỉ là email

Một người có thể có nhiều email/phone theo thời gian; email tái sử dụng hoặc số phone đổi chủ. Liên kết identities phải dựa trên **trusted account relationships and authoritative mapping**, không bulk join bằng cùng tên/phone khi thiếu evidence.

### 7.4. Proof of authority có vòng đời

Đại diện có thể được cấp quyền cho **một yêu cầu** nhưng không được tự cấp quyền cho export trong tương lai. Test **scope, validity, revocation, approval version và audit**, cùng cách xử lý bản sao giấy tờ xác minh sau khi purpose kết thúc.

## 8. Threat model của data subject flow

| Rủi ro | Ví dụ hư cấu | Kiểm soát/test cần có |
| --- | --- | --- |
| Unauthorized access export | Người A lấy export B | Identity + row/tenant policy |
| Over-verification | Bắt mọi requester tải ID scan | Progressive/minimal proof |
| Enumeration | API tiết lộ email có account | Generic response |
| Inaccurate identity graph | Ghép hai người cùng phone | Disambiguation/provenance |
| Overinclusive discovery | Trả cả agent notes và người thứ ba | Field policy/redaction |
| Wrong-person deletion | Xóa user B vì trùng tên | Stable verified subject binding |
| Partial deletion hidden | Worker chỉ xóa users table | Per-target ledger/evidence |
| Retention/hold bypass | Xóa financial record đang phải giữ | Decision and restricted preserve |
| Infinite hold misuse | Giữ mọi data vì nhãn hold chung | Scoped hold and review |
| Stale replay | Kafka V1 chứa contact được phát lại | Current policy/version reconciliation |
| Vendor ACK mistaken as complete | SaaS trả 202 | Per-target verification |
| Backup resurrection | Restore snapshot cũ | Reapply current deletion/correction |
| Data leak in response | CSV export có B tenant | Secure recipient + content inspection |
| Audit log leakage | Ticket ghi raw ID/card data | Metadata-only evidence |
| Excess copy in test | QA dùng production snapshot | Synthetic fixtures/source controls |
| Race condition | DELETE và UPDATE đồng thời | Lock/version/idempotency |
| Unbounded deadlines | Chưa xử lý mà ghi CLOSED | SLA clock and exception states |
| Revocation failure | Pending AI training tiếp tục dùng | Purpose processing suspension |
| Opaque external copy | Vendor subprocessor unknown | Honest UNKNOWN + contract review |

### 8.1. Data subject flow là security-sensitive workflow

Hành động **xuất dữ liệu** và **xóa dữ liệu** đều có tác động lớn. Một lỗi access có thể làm lộ PII, một lỗi delete có thể phá dữ liệu của người khác hoặc evidence đúng phải giữ. Test cả **confidentiality, integrity, availability và purpose restrictions**.

### 8.2. Đối tượng yêu cầu chưa chắc có quyền trong mọi domain

Một customer có thể xem thông tin giao hàng của mình nhưng không được tùy ý chỉnh sửa field kế toán, employee notes, fraud intelligence hoặc thông tin của người nhận khác. Cần **field-specific access and exclusion/redaction** theo rule áp dụng.

## 9. Dataset synthetic và data graph để kiểm thử

Không sử dụng hồ sơ của người thật, production backup, PDF chứng minh giao hàng thật hoặc contact có thể gọi. Tạo **identities, tenants, assets và copies hoàn toàn hư cấu**, trong môi trường có network isolation.

### 9.1. Bộ fixture mô phỏng

~~~yaml
fixtureSetRef: SYN-DATA-SUBJECT-FLOW-V3
sourceDataUsed: false
moduleRef: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

subjects:
  - subjectRef: SYN-PERSON-A
    tenantRef: SYN-TENANT-A
    accountRef: SYN-ACCOUNT-A
    currentContactMarker: SYN-CONTACT-A
  - subjectRef: SYN-PERSON-B
    tenantRef: SYN-TENANT-B
    accountRef: SYN-ACCOUNT-B
    currentContactMarker: SYN-CONTACT-B

orders:
  - tenantRef: SYN-TENANT-A
    orderRef: SYN-ORDER-041
    subjectRef: SYN-PERSON-A
    status: DELIVERED
  - tenantRef: SYN-TENANT-B
    orderRef: SYN-ORDER-041
    subjectRef: SYN-PERSON-B
    status: IN_TRANSIT

assetCopies:
  - targetRef: PRIMARY-DB
  - targetRef: OBJECT-PROOF
  - targetRef: SEARCH-INDEX
  - targetRef: KAFKA-OUTBOX
  - targetRef: TEST-SUPPORT-SAAS
  - targetRef: BACKUP-SNAPSHOT

cases:
  - caseRef: SYN-DSR-ACCESS-A
    requestType: ACCESS
    requesterRef: SYN-PERSON-A
  - caseRef: SYN-DSR-DELETE-B
    requestType: DELETE
    requesterRef: SYN-PERSON-B

liveRecipientEgress: forbidden
productionCredentials: forbidden
cleanupPolicyRef: SYNTHETIC-LAB-LIFECYCLE
~~~

Đây là **fixture minh họa**, không phải cấu hình seed có thể chạy nguyên văn. Trong integration test, seed đủ FK/constraints và data version để kiểm tra transitions mà không cần sản xuất vài trăm nghìn hồ sơ.

### 9.2. Cần collision có chủ đích

Hai tenants có thể có **cùng local orderRef**. Nếu test chỉ có globally unique identifiers, một query thiếu tenant predicate có thể vẫn PASS. Test cần chứng minh actor A **không nhìn/xóa/sửa** bản ghi B dù orderRef giống nhau.

### 9.3. Một ít case nhưng đúng tính chất

Fixture nên có **active account, closed account, corrected contact, expired purpose, lawful hold synthetic, pending vendor copy, stale Kafka event, object version cũ, unknown backup status**, thay vì nhiều hàng lặp vô nghĩa.

### 9.4. Synthetic không tự có nghĩa Public

Manifest, internal field maps và kết quả test có thể tiết lộ kiến trúc, credentials giả, source policy. Hạn quyền và retention theo mục đích kiểm thử. Đặc biệt **không cho test email/SMS gửi tới người thật**.

## 10. Test matrix: Request type × context × expected outcome

| Request/context | Expected business decision (minh họa) | Điều cần xác minh |
| --- | --- | --- |
| Authenticated self ACCESS | Evaluate scope and provision allowed export | Không có dữ liệu tenant khác |
| Anonymous ACCESS without verification | Verification needed | Không lộ record existence |
| Valid RECTIFY current contact | Correct approved fields | History/derived copies cập nhật hợp lệ |
| RECTIFY another tenant | Deny | Không sửa bất kỳ record sai |
| DELETE eligible profile data | Execute scoped targets | Per-target data absence/effect |
| DELETE held record | Preserve/restrict according to rule | Không xóa mù hoặc tiếp tục use |
| RESTRICT purpose while disputed | Suspend designated processing | Scheduled export/AI job bị hạn |
| OBJECT analytics purpose | Evaluate grounds and stop where applicable | Không stop unrelated necessary processing |
| WITHDRAW_CONSENT for a purpose | Disable that purpose when applicable | Không mặc định xóa mọi lawful records |
| PORTABILITY eligible subset | Approved machine-readable export | Không lộ third-party records/secrets |
| Duplicate request | Idempotent handling | Không nhân đôi irreversible jobs |
| Correction during deletion | Concurrency policy and version | Không hồi sinh dữ liệu |
| Processor unavailable | PENDING/PARTIAL + escalation | Không báo toàn bộ VERIFIED |
| Restore after deletion | Reapply current decisions | Không phục vụ old content |
| Vendor says deleted | Track evidence level | ACK khác verified removal |

**Các quyết định trong bảng là ví dụ**, không thay rule pháp lý/chính sách thực tế. Kỳ vọng đúng phải lấy từ **approved rights/retention policy** cho từng loại request và context.

### 10.1. Định nghĩa thành công theo đúng loại request

Một test ACCESS không nhất thiết cần xóa gì; một test DELETE không nên trả toàn bộ PII cho requester; một test RESTRICT có thể giữ dữ liệu trong vault nhưng **không được tiếp tục processing ngoài ngoại lệ được duyệt**.

### 10.2. Không chỉ test happy path

Các case có rủi ro cao là **sai người, sai tenant, định danh mơ hồ, request lặp, hold conflicts, processor timeout, stale replay và gửi export sai kênh**. Nếu chỉ test "xóa một row" thì flow chưa được nghiệm thu.

## 11. Test quyền truy cập và nhận bản sao dữ liệu (access flow)

Yêu cầu truy cập thường nhằm biết thông tin được xử lý và nhận phần dữ liệu được phép theo **quy định/chính sách áp dụng**. Kiểm thử không được biến một tính năng “Download my data” thành đường xuất dữ liệu người khác hoặc cả hệ thống.

### 11.1. Trình tự kiểm thử

~~~text
Authenticated actor -> Request ACCESS
  -> Identity/representation verification
  -> Determine rights, purpose and applicable scope
  -> Subject-to-asset resolution and tenant checks
  -> Field inclusion, exclusion and redaction decisions
  -> Versioned export, secure delivery and expiry
  -> Verify actual bytes/rows/recipient and temp cleanup
~~~

### 11.2. Ma trận access

| Tình huống | Kết quả mong muốn |
| --- | --- |
| User A yêu cầu thông tin thuộc A | Chỉ A authorized assets/fields |
| A và B trùng local orderRef | Không có row B |
| Anonymous email hỏi thông tin account | Không lộ account existence trước verification |
| Representative chỉ có quyền case X | Chỉ export case X |
| Representative đã bị thu hồi quyền | Deny |
| Shared ticket chứa dữ liệu nhiều người | Redact/exclude third-party data phù hợp |
| PDF có hidden text/metadata của người khác | Binary/content validation |
| Internal fraud notes hoặc secret | Không auto-export vì cùng customerRef |
| JSON/CSV export có unknown columns | Fail contract/schema test |
| Email nhận export bị đổi | Verify recipient/channel lần nữa |
| Link export được chia sẻ cho actor B | B bị từ chối truy cập |
| Job tạo export bị timeout giữa chừng | Không gửi file thiếu như complete |
| Source thay đổi trong lúc export | Consistency/version policy |
| Export link hết hạn | Không cho đọc mới, vẫn track copies |
| User phản ánh thiếu dữ liệu | Review lineage/coverage/decision |

### 11.3. Test file bytes, không chỉ API status

Kiểm tra **nested JSON, hidden XLSX sheets, PDF text layer, comments, ZIP entries, signed URLs, data-version manifest, field labels và tenant identifiers**. Một status HTTP 200 không chứng minh nội dung đúng người. Không đưa raw export vào logs hoặc gửi qua kênh chưa xác minh.

### 11.4. Minimal secure delivery

Export chỉ nên được nhận qua **authenticated recipient, đúng channel, quyền/timebound theo policy**, có audit metadata. Nếu file đã tải thì link expiry không thu hồi bản tải xuống. Thông báo “file ready” khác với “subject received file”.

### 11.5. Không mọi field cùng một quyền

Một customer có thể được phép xem thông tin giao hàng của mình, nhưng không tự được export **secrets, dữ liệu người khác, ghi chú điều tra hoặc records có xử lý ngoại lệ**. Exclusion/redaction cần căn cứ và được kiểm thử, không đơn thuần blacklist tên field.

## 12. Test sửa và cập nhật dữ liệu sai (rectification flow)

Rectification là cập nhật dữ liệu chính xác và nhất quán tại các nguồn có thẩm quyền cùng projection đang phục vụ; không có nghĩa được sửa tùy ý **record bất biến, hóa đơn hay evidence phải bảo toàn**.

### 12.1. Data targets liên quan

Ví dụ sửa recipientPhone giả trong đơn giao vận có thể ảnh hưởng **Account DB, Shipment DB, courier assignment, cache, notification lookup, search index, support SaaS, event queue**. Cần xác định target nào cần update, invalidate, notification hoặc giữ lịch sử có bảo vệ.

### 12.2. Ma trận test

| Case | Expected |
| --- | --- |
| A sửa field A được phép | Update correct source/field |
| A sửa contact của B | Deny, không chạm B |
| User cố sửa immutable payment settlement | Review/deny theo policy |
| Pending notification chứa contact cũ | Recheck current state before send |
| Cache/search còn old phone | Reconcile/invalidate |
| Two concurrent corrections | Version/conflict handling |
| Same correction submitted twice | Idempotent result |
| Vendor ACK 202 correction | Applied/verification state riêng |
| Offline courier sync stale value | Resolve current value/version |
| Historical protected proof | Retain/restrict hoặc add correction link khi phù hợp |
| Requester thiếu proof | Clarify tối thiểu, không disclose |
| Event replay old value | Không overwrite corrected value |

### 12.3. Kiểm tra optimistic locking

Một worker đọc profileVersion=4 nhưng version đã lên 5 không được ghi đè lặng lẽ. Test **compare-and-set, authorization, conflict response và safe retry**, đặc biệt khi correction và deletion đồng thời.

### 12.4. Audit tối thiểu

Audit có thể lưu **fieldCategory, decisionRef, versionBefore/versionAfter, targetRef, status** thay vì raw old/new phone trong SIEM chung. Nếu cần lịch sử giá trị, lưu trong restricted vault có quyền và retention riêng.

### 12.5. Không tự khẳng định mọi bản cũ phải bị sửa

Một số records lịch sử có thể phải giữ đúng lịch sử và cần annotation/correction linkage, thay vì sửa bytes âm thầm. Quy tắc phụ thuộc data category, purpose, nghĩa vụ và policy đã duyệt.

## 13. Test xóa dữ liệu (erasure/deletion flow)

Một DELETE request được duyệt phải được dịch thành **operation và target scope cụ thể**, thay vì chỉ chạy câu SQL xóa account rồi trả "done".

### 13.1. Những operation khác nhau

| Operation | Đã làm gì | Chưa chứng minh |
| --- | --- | --- |
| Hard delete | Xóa row một target | Mọi bản sao đã sạch |
| Soft delete | Đánh dấu inactive | Không còn raw đọc được |
| Masking | Ẩn với audience | Data source đã xóa |
| Restrict processing | Chặn một mục đích | Data đã xóa |
| Anonymization/aggregate | Đổi representation | Không còn linkability |
| Crypto-erasure | Hạn khả năng decrypt theo key path | Plaintext copies biến mất |
| Expire TTL | Chờ policy storage xử lý | Immediate physical erasure |
| Stream tombstone | Đổi state theo semantics broker | DLQ/backup/subscriber sạch |
| Revoke URL/token | Ngăn access mới | Downloads cũ biến mất |
| Delete derived copy | Xử lý index/OCR/chunk | Source được xử lý |

### 13.2. Ví dụ quyết định theo từng target

~~~text
DSR DELETE SYN-PERSON-A:
  account DB          APPLIED, verified field absent
  active cache        INVALIDATED, effective read denied
  search/OCR index    PENDING verification
  retained invoice    EXCEPTION with scoped policyRef
  vendor SaaS         ACK_ONLY
  backup snapshot     RESTORE_RECONCILIATION_PENDING

Overall: PARTIAL; not "all personal data erased"
~~~

Đây là mô hình giả, không chỉ định record nào buộc phải giữ/xóa theo luật.

### 13.3. Test retention và preservation hold

- Hold có đúng **asset/field/purpose/time scope** hay bị áp cho toàn bộ account?
- Có reason và authorized approver?
- Data giữ lại có restricted access, không tiếp tục marketing/AI ngoài quyền?
- Phần dữ liệu không thuộc hold vẫn được xử lý theo decision?
- Hold bị gỡ/hết hạn có trigger review và workflow tiếp theo?
- Response có phản ánh outcome/exception ở mức phù hợp mà không lộ dữ liệu người khác?

### 13.4. Chống hồi sinh sau delete

Test **Kafka V1 replay, CDC backfill, restore backup, mobile offline sync, old vendor cache, search reindex từ snapshot cũ và duplicate delete event**. Mỗi đường cần **current decision ledger + idempotent/ordering guard + serving verification**.

### 13.5. ACK khác xóa

**REQUESTED → APPLIED_REPORTED → TARGET_VERIFIED** là các mốc khác nhau. Không báo verified khi chỉ có HTTP 202, queue ACK hoặc số rows ảnh hưởng ở một database. Nếu target không thể độc lập xác minh, ghi giới hạn và evidence loại nào đã có.

## 14. Test hạn chế xử lý (restriction flow)

Restriction (nếu áp dụng) thường hạn **purpose hoặc operation** mà không nhất thiết xóa dữ liệu. Đây là trạng thái độc lập với **classification label Restricted**.

### 14.1. Scope minh họa

~~~text
Subject: SYN-PERSON-A
Contested address:
  analytics use          STOP
  marketing export       STOP
  ordinary serving       REVIEW pending correction
  restricted evidence    preserve if policy permits
  security recovery      evaluate separately
~~~

Đây là ví dụ, không phải các quyền mặc định của mọi subject.

### 14.2. Những đường cần xác minh

- API/BI không sử dụng field đang bị restrict cho purpose cấm.
- Scheduled export/marketing job rechecks restriction trước khi gửi.
- AI/RAG tool không retrieve dữ liệu bị hạn vào context.
- Search/materialized views/caches có current restriction flags.
- Vendor/subprocessor được thông báo hoặc thực thi tương ứng khi rule yêu cầu.
- Admin/bulk-export path không bypass.
- Sau release restriction, đúng purpose mới tiếp tục; không mở tất cả.
- Old event/replay không ghi đè trạng thái restriction.
- Quarantine/hold giữ đúng access và retention.

### 14.3. Test trạng thái thay đổi

Restriction có thể chuyển theo correction, quyết định mới hoặc expiry điều kiện. Test **effective timestamp, authenticated approver, policy version, conflict/precedence và old queue**; không coi một checkbox từ client là authority.

## 15. Test phản đối và rút lại chấp thuận (objection/withdrawal)

Một objection hoặc withdrawal khi áp dụng thường gắn với **purpose và điều kiện xử lý**, không tự biến thành yêu cầu xóa mọi record.

### 15.1. Ma trận purpose

| Case | Kỳ vọng |
| --- | --- |
| Withdrawal consent analytics (nếu xử lý dựa consent) | Stop future analytics theo scope |
| Objection marketing được chấp nhận | Disable marketing export/campaign for subject |
| Cùng field dùng trong necessary fulfillment | Evaluate separately, không xóa vô căn cứ |
| Queued email marketing chưa gửi | Check latest decision before send |
| SaaS audience đã sync | Downstream suppression/removal as applicable |
| Mobile SDK offline events | Không flush events bị cấm bởi current rules |
| Re-consent sau withdrawal | New effective/versioned decision |
| Purpose A withdrawn, B vẫn hợp lệ | Không global stop B |
| Agent action không có authority | Deny |
| Consent flag bị mất khi restore | Reapply current decision ledger |

### 15.2. State machine purpose-specific

~~~text
PURPOSE_CONSENT_ACTIVE
  -> WITHDRAWAL_REQUESTED
  -> VERIFIED_REQUESTER_AND_RIGHT
  -> PURPOSE_DISABLED_IN_SOURCE
  -> DOWNSTREAM_PROPAGATION_PENDING
  -> PER_TARGET_VERIFIED
~~~

Nếu một request bị từ chối có lý do hoặc không áp dụng, workflow theo policy riêng. Không tự bật lại consent khi background sync mang flag cũ.

### 15.3. Không giữ raw contact chỉ để suppress marketing

Có thể cần **suppression reference** để tránh gửi lại, nhưng cấu trúc phải tối thiểu, purpose-bound, có security/retention controls. Suppression list không phải giấy phép thu thêm toàn bộ contact profile hoặc chia sẻ cho mọi vendor.

### 15.4. Withdrawal không có nghĩa lịch sử được tự sửa lại

Việc xử lý dữ liệu đã thu trước thời điểm rút chấp thuận phụ thuộc rule áp dụng. Test **future collection, ongoing processing, downstream obligations và retention exceptions** riêng; không bịa một nghĩa vụ hồi tố tuyệt đối.

## 16. Test di chuyển dữ liệu (portability/export flow)

Khi quyền portability áp dụng, hệ thống có thể cần xuất tập dữ liệu **đúng người, đúng trường, đúng định dạng và đúng kênh**. Không nên dùng full database dump cho mọi loại request.

### 16.1. Contract export minh họa

~~~json
{
  "exportRef": "SYN-PORT-041",
  "subjectRef": "SYN-PERSON-A",
  "scopeRef": "APPROVED_PORTABLE_FIELDS",
  "format": "application/json",
  "schemaVersion": "SUBJECT-EXPORT-V3",
  "dataVersionRef": "SYN-SNAPSHOT-V5",
  "intendedRecipientRef": "VERIFIED-SUBJECT",
  "temporaryArtifactPolicyRef": "EXPORT-TEMP-LIFECYCLE"
}
~~~

Đây chỉ là descriptor giả. Field set thực tế phải do **applicable rights policy** xác định.

### 16.2. Test output integrity và privacy

- JSON/CSV chứa đúng fields, types, format và machine-readable structure nếu cần.
- Không có data của tenant khác dù local IDs trùng nhau.
- Không có internal secrets, support notes hoặc third-party data ngoài scope.
- Hidden XLSX sheets, PDF text layer, ZIP metadata, temp files được kiểm tra.
- Export time window và snapshot consistency có phiên bản.
- Approved recipient được verify lại ngay trước delivery.
- Link không dùng raw subject ID/token trong query string; expiry và ACL có hiệu lực.
- Wrong-recipient download thực sự DENY.
- Job lỗi không gửi một partial file với status COMPLETE.
- Downloaded copies và vendor transfers được theo dõi theo phạm vi.
- Expired temp files được dọn theo policy.
- Re-run không nhân đôi dữ liệu hay chia sẻ sang nhiều người nhận.

### 16.3. Access khác portability

Hai quyền có thể có field selection và điều kiện khác nhau. Dù dùng cùng export engine, cần **contract riêng cho requestType**, không một query SELECT * cho tất cả.

## 17. Dữ liệu dẫn xuất, quan hệ nhiều chủ thể và linkability

Data subject flow phải nhận diện không chỉ raw account fields mà cả **OCR text, search index, support ticket, analytics tables, vector embeddings, pseudonymous keys và các tài liệu nhiều người liên quan**.

~~~mermaid
flowchart LR
    A[Subject SYN-A] --> B[(Account/Order DB)]
    B --> C[Proof PDF / OCR]
    B --> D[Broker/outbox]
    B --> E[Support SaaS]
    C --> F[Search/vector index]
    D --> G[BI warehouse]
    B --> H[Courier partner]
    I[Current subject decision ledger] --> B
    I --> C
    I --> D
    I --> E
    I --> F
    I --> G
    I --> H
~~~

### 17.1. Synthetic subject graph

Một fixture nhỏ nên có **source order, versioned PDF, OCR document text, search record, BI projection, Kafka event và vendor copy** liên kết cùng subjectRef. Test không cần production data; chỉ cần refs và relationships có thể kiểm tra được.

### 17.2. Pseudonym không tự anonymous

Recipient-scoped token, hashed customerRef hoặc HMAC mapping có thể còn linkable. Test **mapping vault access, token reuse giữa vendors, retention của mapping và derived copy**. Việc xóa direct name không tự làm mọi bản sao trở thành vô danh.

### 17.3. Dữ liệu chung của nhiều người

Một support conversation có thể chứa khách A, nhân viên B và tài xế C. Export/xóa cả thread có thể làm lộ hoặc mất dữ liệu người khác. Cần **field/paragraph-level redaction, exclusion rationale, case scope và preservation policy**.

### 17.4. Aggregate không tự miễn kiểm thử

Một thống kê zone có chỉ một subject hoặc có khả năng differencing qua nhiều truy vấn có thể vẫn linkable. Xác định **risk, output sensitivity và rights scope** theo policy trước khi loại aggregate khỏi inventory.

### 17.5. Vector indexes và AI caches

Xóa PDF trong object store không xóa chắc chunks, embeddings, prompts/completions hoặc provider caches. Test **derived-copy lineage, provider requests, index query results, deletion confirmation và restore behavior**.

## 18. Identity resolution khi nhiều tài khoản và identifiers thay đổi

Một phép tìm dữ liệu bằng WHERE email = :input rất dễ thiếu hoặc trộn hồ sơ.

| Case | Rủi ro | Kỳ vọng |
| --- | --- | --- |
| Hai subject có cùng tên | Cross-subject join | No auto merge |
| Phone được tái cấp | Old/new owner nhầm | Temporal ownership proof |
| Email thay đổi | Mất data cũ | Approved identity history mapping |
| Nhiều accounts cùng người | Incomplete retrieval | Scoped resolution graph |
| Shared household address | Dính data người khác | Field/record disambiguation |
| Tenant transfer | Stale references | Current authoritative mapping |
| Legacy order không có account | Resolver miss | Case-based verified relation |
| Vendor dùng customer alias khác | Processor data bỏ sót | Recipient mapping/lineage |
| Representative chỉ xử lý 1 request | Overbroad account mapping | Scope-limited authority |
| Request trùng từ mobile/web | Duplicate worker runs | Trusted dedupe |
| Account bị chiếm quyền | Unauthorized export/delete | Step-up/recovery |
| Resolver tìm 2 candidates | Delete wrong person | STOP/NEEDS_REVIEW |

### 18.1. Test precision và completeness độc lập

Resolver tìm 20 records không chứng minh 20 records đó thuộc subject; tìm đúng 1 record không có nghĩa đã tìm đủ data ở vendor, backup hoặc support. Nên đo **wrong-subject inclusion** và **known-fixture coverage** riêng.

### 18.2. Khi identity mơ hồ phải xử lý an toàn

Không chọn candidate đầu tiên rồi xóa/sửa. Có thể yêu cầu thêm bằng chứng tối thiểu theo policy và không tiết lộ danh tính/có account của các candidates khác qua thông báo làm rõ.

### 18.3. Không dùng identity proof làm raw audit

Nếu cần ảnh ID để xử lý một case có rủi ro cao, hạn **field/số lần thu, người xem, thời gian lưu, đối tác scan**; không copy ảnh ID vào logs/support ticket công khai.

## 19. Processor, vendor và third-party flow tests

Một chủ thể có thể có dữ liệu tại **CRM SaaS, courier partner, payment processor, email service, outsourced support, AI/OCR vendor**. Trách nhiệm xử lý và quyền truy cập khác nhau theo contract/applicable rule.

### 19.1. Hợp đồng nhiệm vụ đối với vendor

| Trường | Mục đích |
| --- | --- |
| processorRef + accountRef | Đích chính xác |
| agreement/roleRef | Bối cảnh quyền và nghĩa vụ |
| purposeRef | Mục đích xử lý ban đầu |
| subjectMappingRef | Alias liên kết đúng chủ thể |
| targetAssetRef | Đúng file/record/index |
| requestedOperation | ACCESS/CORRECT/DELETE/RESTRICT... |
| decisionRef/version | Source authorization hiện hành |
| idempotencyKey | Không thực hiện trùng |
| retention/holdRef | Scope ngoại lệ |
| responseStatus | ACK/APPLIED/FAILED/UNSUPPORTED |
| verificationEvidenceRef | Bằng chứng theo target |
| subprocessorRefs | Onward recipients cần xem |
| escalationOwner | Người chịu trách nhiệm khi vendor không hỗ trợ |

### 19.2. Test trạng thái vendor async

~~~text
Our system SEND DELETE task to Vendor A
  -> Vendor returns HTTP 202: ACCEPTED
  -> Callback says APPLIED
  -> Backup/subprocessor status not verified

Local state:
  VENDOR_ACK = true
  VENDOR_MAIN_DATA_APPLIED = reported
  OVERALL = PARTIAL / UNKNOWN where evidence missing
~~~

HTTP 202 hoặc ticket "resolved" không chứng minh xóa vật lý mọi bản. Test phải **ghi loại evidence và giới hạn coverage**.

### 19.3. Không có API không đồng nghĩa bỏ qua target

Nếu vendor chỉ xử lý qua manual support, workflow có thể tạo **MANUAL_REVIEW_REQUIRED với caseRef, owner, next step**; không giả mạo APPLIED. Đánh giá provider/subprocessor copy theo contract thay vì tự phát minh endpoint.

### 19.4. Minimize control messages

Một deletion/correction event chỉ cần **opaque reference, target, operation, decisionVersion và authorization proof phù hợp**, không gửi lại full phone/address. Chính workflow bảo vệ dữ liệu có thể tạo over-sharing nếu chứa raw PII trong event.

### 19.5. Partner offboarding

Revoke OAuth grants, external users, API credentials, scheduled exports, object shares và legacy integration paths; xác minh effective deny. Một partner bị tắt account không tự xóa downloaded exports.

## 20. Backup, restore, logs và giữ dữ liệu có kiểm soát

Backup và bảo toàn chứng cứ tạo thách thức riêng cho correction/delete/restriction. Test nên chứng minh **dữ liệu sau restore tuân theo quyết định hiện hành**, không mặc định xóa ngay mọi bản lưu vật lý.

### 20.1. Restore gate

~~~text
RESTORE_COMPLETED
  -> Load authoritative current subject decisions
  -> Identify stale records affected by correction/delete/restrict
  -> Apply target-specific reconciliation and ACL policy
  -> Verify effective serving/access and outgoing jobs
  -> Open traffic only after required checks
~~~

**Restore thành công về mặt kỹ thuật không có nghĩa privacy lifecycle đã được reconcile.**

### 20.2. Các test liên quan

- Backup chứa old contact nhưng restored API không phục vụ lại.
- Kafka replay không tái lập consent flag đã bị withdraw.
- Search reindex từ snapshot tuân theo delete/correction version.
- Cached tokens/signed URLs cũ không mở quyền ngoài scope.
- Log audit có retention/hold riêng, không tự chia sẻ raw proof.
- Vendor backup còn pending được báo rõ.
- Security/legal hold không thành lý do giữ tất cả marketing copies.
- KMS key revoke không được xem là xóa plaintext đã xuất.
- Stale retention policy trong backup không override current ledger.
- Test phục hồi thực tế theo policy, không chỉ kiểm tra config.

### 20.3. Đánh giá giữ và xóa riêng từng bản

Source DB có thể VERIFIED, backup bản cũ còn trong chu kỳ xử lý hợp lệ với **restore restrictions đã xác minh**, còn SaaS provider chỉ ACK. Trạng thái chung không nên là hoàn tất tuyệt đối khi có targets chưa giải quyết.

### 20.4. Audit là dataset cần bảo vệ

Để chứng minh xử lý một yêu cầu, không cần log **full passport scan, old/new phone, entire export hoặc all affected rows**. Dùng **requestRef, actor role category, rule version, targetRef, action/outcome, evidenceRef**; audit vẫn cần phân loại, ACL, retention và access logs.

### 20.5. Hold và expiry phải theo nguồn có thẩm quyền

Một hold được đặt, gia hạn, thu hồi có thể là một phần policy domain. Test **ownership, reason, scope, expiration review và non-hold targets**; không để một Boolean global hold chặn cả flow vô thời hạn.

## 21. Retention exception, legal hold và quyết định có điều kiện

Một số dữ liệu có thể phải **được bảo toàn/hạn chế/xử lý khác** theo rule áp dụng, ngay khi có yêu cầu xóa. Trong test, phải phân biệt **ngoại lệ hợp lệ có phạm vi** với **cách trì hoãn xử lý vô hạn**.

### 21.1. Ma trận xung đột

| Dữ liệu/trạng thái | Khi request DELETE | Test result kỳ vọng |
| --- | --- | --- |
| Marketing profile đã hết purpose | Có thể eligible for deletion | Scope approved, copy targets verified |
| Invoice cần giữ theo retention rule | Có exception nếu policy áp dụng | Preserve narrowly + restrict unrelated use |
| Open fraud investigation | Có thể giữ evidence được cho phép | Access confined, review/expiry |
| Support note không thuộc hold | Không bị hold lây sang | Apply approved disposition |
| Backup chưa thể xóa riêng record | Restore/process safeguards | Timebound plan và per-target state |
| Wrong tenant asset | Không thuộc requester | Never touch |
| Data của người thứ ba trong same doc | Cần selective handling | Do not erase/disclose blindly |
| Object bị double-classified | Policy conflict | Review with evidence, no silent global allow |
| Retention expired but hold applied | Hold may override deletion for approved scope | Policy precedence documented |
| Hold released | Trigger next review | Không tự để dormant forever |

### 21.2. Test decision explanation

Một exception nên có **ruleRef, affectedTargetRef, field/category scope, reasonCode, owner, effective period, review trigger và allowedOperations**. Không lưu raw sensitive justification trong rộng audit. Test response có nêu kết quả theo mức được phép, không phơi lộ confidential details.

### 21.3. Preservation và access là hai quyền khác

Dù tài liệu cần giữ trong evidence vault, **marketing job, AI training, BI export hoặc support viewer** không tự được tiếp tục truy cập. Test cross-purpose denial khi hold active.

### 21.4. Không ghi số ngày retention giả định

Retention/response deadlines cần **policy có thẩm quyền**, không một hằng 30 ngày cho mọi data subject request. Các ví dụ dùng **deadlinePolicyRef/retentionPolicyRef** vì điều kiện thực phụ thuộc quyền và luật áp dụng.

## 22. Kênh trả lời và tối thiểu hóa thông tin phản hồi

Một request được xử lý đúng ở backend nhưng **bản export hoặc thông báo đi sai người** vẫn thất bại nghiêm trọng. Kiểm thử response cần coi là một **data-sharing flow**.

### 22.1. Các kịch bản

- Export gửi qua email đã cũ hoặc không thuộc requester.
- Link tải file không ràng authenticated actor.
- Signed URL chứa token xuất hiện trong log, ticket, email forward.
- Một link có thể dùng nhiều lần bởi người nhận không được phép.
- JSON response chứa tài khoản B vì join thiếu tenant.
- Error message tiết lộ subject khác tồn tại.
- Representative nhận toàn bộ tài liệu dù chỉ được ủy quyền case X.
- Reply-all tới support group chứa raw requester identity proof.
- File CSV có extra fields, XLSX hidden sheets, PDF annotations.
- Completion email nói "all deleted" trong khi SaaS chưa verified.
- Response trước khi job thật hoàn thành.
- Request status endpoint cho phép enumeration bằng sequential ID.

### 22.2. Một mẫu response tối thiểu

~~~json
{
  "requestRef": "DSR-SYN-041",
  "requestType": "DELETE",
  "decisionState": "APPROVED_FOR_SCOPED_TARGETS",
  "overallProcessingState": "PARTIAL",
  "availableResultRef": "VERIFIED-PORTAL-CASE-041",
  "nextActionCode": "DOWNSTREAM_REVIEW_PENDING",
  "policyVersion": "SUBJECT-FLOW-V4"
}
~~~

Đây là response minh họa, không gồm PII hoặc thông báo pháp lý chuẩn. Với người dùng, cần giải thích **mức đã xử lý, phần bị giữ theo căn cứ, bước tiếp theo và kênh hỗ trợ** theo policy áp dụng, không expose internal vendor assets quá mức.

### 22.3. Secure recipient verification

Trước khi phát export/response nhạy cảm, xác minh **current authenticated actor, representation authority, requested delivery channel và expiry**. Một service-to-service correlation ID không thay quyền của người nhận cuối.

### 22.4. Audit là bằng chứng có phạm vi

Ghi việc gửi, recipientRef, messageRef, resultCode và access event khi có. **Message accepted by provider** không chứng minh subject đã đọc; link tải tạo thành công cũng không có nghĩa file đã được tải.

## 23. State machine: Tách workflow, decision và target outcomes

Một state machine tối thiểu nên thể hiện các mốc **intake, verified identity, decision, work dispatch, apply, verify, respond**, cùng các nhánh cần làm rõ hoặc exception.

~~~mermaid
flowchart TD
    A[RECEIVED] --> B[IDENTITY_REVIEW]
    B -->|Pass| C[POLICY_EVALUATION]
    B -->|Needs proof| D[NEEDS_CLARIFICATION]
    D --> B
    B -->|Not authorized| E[DENIED_WITH_REASON]
    C -->|Approved| F[DISCOVERY_AND_PLANNING]
    C -->|Not applicable| E
    F --> G[EXECUTION_IN_PROGRESS]
    G --> H[PER_TARGET_VERIFICATION]
    H -->|All required verified| I[READY_TO_RESPOND]
    H -->|Partial/pending| J[PARTIAL_AND_ESCALATION]
    J --> H
    I --> K[RESPONSE_DELIVERY]
    K --> L[CLOSED_WITH_EVIDENCE]
    E --> K
~~~

### 23.1. State của ticket khác của target

| RequestState | TargetState | Có thể kết luận |
| --- | --- | --- |
| EXECUTION_IN_PROGRESS | NOT_STARTED | Task chưa xử lý |
| EXECUTION_IN_PROGRESS | REQUESTED | Đã dispatch |
| VERIFICATION | APPLIED | Target báo tác động |
| VERIFICATION | VERIFIED | Có evidence hiệu lực tại target |
| PARTIAL | EXCEPTION | Có phần giữ có căn cứ |
| PARTIAL | UNKNOWN | Thiếu evidence |
| RESPONSE_DELIVERY | VERIFIED | Có thể trả phần đã verify, theo policy |
| CLOSED_WITH_EVIDENCE | VERIFIED/EXCEPTION | Phạm vi đã quyết định/giải thích |
| CLOSED_WITH_LIMITATIONS | UNKNOWN/EXTERNAL_PENDING | Không được nói universal complete |

**CLOSED** không đồng nghĩa "mọi bản vật lý xóa" nếu policy cho phép đóng với giới hạn. Test status reporting phải phân biệt.

### 23.2. Chống race condition

Nếu một DELETE job đã lên kế hoạch mà source được sửa, hoặc một ACCESS export đang snapshot trong lúc restriction mới có hiệu lực, cần **data version/decision version checks**, lock/optimistic concurrency và review precedence. Không để worker cũ ghi đè current decision.

### 23.3. Idempotency cần scoped key

Một yêu cầu lặp có thể giữ cùng requestRef/idempotencyKey và trả state hiện có. Nhưng **actor khác** không thể dùng idempotency key của người A để nhận response A. Scope key theo **trusted requester+operation+subject+context**, lưu outcome có thời hạn phù hợp.

### 23.4. Partial là trạng thái có ý nghĩa

Một processor timeout hoặc backup chưa có verification không nên chuyển thẳng FAILED/COMPLETE. Dùng **PENDING, FAILED_RETRYABLE, EXCEPTION, UNKNOWN, PARTIAL** với owner và điều kiện tiếp tục; alert on stalled tasks.

## 24. Deadline, escalation và đồng hồ chính sách

Testing data subject flow phải kiểm chứng **thời gian thực hiện đúng rule áp dụng**, không tự bịa một universal SLA. Deadline còn phụ thuộc cách tính theo time zone, ngày, điều kiện tạm dừng, bổ sung thông tin và quy trình escalation.

### 24.1. Dữ liệu deadline gợi ý

~~~yaml
deadlineTracking:
  requestReceivedAt: "2026-11-30T09:00:00Z"
  policyRef: SUBJECT-REQUEST-TIME-V4
  clockZoneRef: APPROVED_LEGAL_CONTEXT
  identityVerificationCompletedAt: null
  clarificationRequestedAt: null
  policyDeadlineAt: null
  extensionDecisionRef: null
  escalatedAt: null
  status: AWAITING_POLICY_CALCULATION
~~~

Các timestamps và references minh họa. Không dùng **đồng hồ client** làm thẩm quyền cho deadline; test với injected time source.

### 24.2. Test thời gian

| Case | Expected |
| --- | --- |
| Request nhận gần nửa đêm/time-zone boundary | Rule-aware deadline |
| Leap day/daylight-saving theo vùng áp dụng | Accurate calendar arithmetic |
| Clarification requested | Suspend/resume nếu policy cho phép |
| Identity proof tới trễ | Không tự thay mốc sai |
| Extension approved | Evidence/version and notification |
| No response by deadline | Escalation/alert |
| Processor SLA chậm | Internal owner notified |
| Reviewer account offboarded | Ownership reassigned |
| Duplicate request | Không reset clock ngoài policy |
| Data subject withdraws request | Clear closure/side effects per rule |
| System clock skew | No order inversion |
| Restore/replay old ticket | Do not reset deadline/decision |

### 24.3. Monitoring deadlines không được tạo data hoard

Dashboard chỉ cần **requestRef, category, owner, deadline band, risk status và outcome**, không cần raw identity docs hoặc full source records. Dùng aggregate metrics nhưng vẫn bảo vệ requestRefs và role access.

### 24.4. Retry và response phải phân biệt

Task tới vendor vẫn PENDING nhưng subject cần nhận status update theo rule. Test **response granularity, truthful partial information, limitation explanations và secure channel**, không đợi mọi backup đến vô hạn rồi báo hoàn thành giả.

## 25. Java 17: Model trạng thái và quyết định ở mức domain

Các đoạn Java dưới đây là **khung minh họa**, không phải service hoàn chỉnh, không chạy build trong STEP 4. Chúng giúp tách request state, target outcome và policy decision, tránh dùng một cờ boolean.

### 25.1. Enums và records

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

enum SubjectRequestType {
    ACCESS,
    RECTIFY,
    DELETE,
    RESTRICT,
    OBJECT,
    WITHDRAW_CONSENT,
    PORTABILITY
}

enum SubjectRequestState {
    RECEIVED,
    IDENTITY_REVIEW,
    NEEDS_CLARIFICATION,
    POLICY_EVALUATION,
    DISCOVERY_AND_PLANNING,
    EXECUTION_IN_PROGRESS,
    PER_TARGET_VERIFICATION,
    PARTIAL_AND_ESCALATION,
    READY_TO_RESPOND,
    RESPONSE_DELIVERY,
    CLOSED_WITH_EVIDENCE,
    DENIED_WITH_REASON
}

enum TargetOutcome {
    NOT_STARTED,
    REQUESTED,
    APPLIED_REPORTED,
    VERIFIED,
    FAILED_RETRYABLE,
    EXCEPTION_APPROVED,
    PENDING_EXTERNAL,
    UNKNOWN
}

record SubjectCaseRef(
        String requestRef,
        String subjectRef,
        String tenantRef,
        SubjectRequestType type,
        String policyVersion,
        Instant receivedAt) {}

record TargetCaseResult(
        String targetRef,
        String operationRef,
        TargetOutcome outcome,
        String evidenceRef,
        String decisionVersion) {}

record SubjectFlowDecision(
        String decisionRef,
        boolean approved,
        String reasonCode,
        String decisionVersion,
        List<String> authorizedTargetRefs) {}
~~~

### 25.2. Không tự điền subjectRef từ input

Nếu requester gửi JSON subjectRef, giá trị đó chỉ là **claim**. Server phải xác minh subject binding, actor identity và tenant ownership từ nguồn đáng tin trước khi tạo SubjectCaseRef có quyền. Không dùng sessionId trong HTTP query làm proof đủ.

### 25.3. Hàm tổng hợp không được đánh đồng ACK với VERIFIED

~~~java
import java.util.List;

public final class SubjectTargetStatus {
    public static boolean allRequiredVerified(
            List<TargetCaseResult> results) {
        if (results == null || results.isEmpty()) {
            return false;
        }
        return results.stream().allMatch(
            item -> item.outcome() == TargetOutcome.VERIFIED);
    }

    public static boolean anyUnresolved(
            List<TargetCaseResult> results) {
        return results == null || results.isEmpty()
                || results.stream().anyMatch(item ->
                    item.outcome() == TargetOutcome.UNKNOWN
                    || item.outcome() == TargetOutcome.PENDING_EXTERNAL
                    || item.outcome() == TargetOutcome.FAILED_RETRYABLE
                    || item.outcome() == TargetOutcome.REQUESTED
                    || item.outcome() == TargetOutcome.APPLIED_REPORTED);
    }
}
~~~

Đây là quy tắc **cố tình bảo thủ** để minh họa. Trong nghiệp vụ thật, một target có **EXCEPTION_APPROVED** có thể được coi là xử lý xong theo policy; cần tính **required target set, exception approval, disposition semantics và verified evidence** riêng. Không tự cho enum VERIFIED nghĩa erasure tuyệt đối.

### 25.4. Phải test exhaustiveness và version

Một target mới được thêm vào inventory không được tự rơi ra khỏi expected target set mà vẫn cho CLOSED. Khi quy tắc quyền hoặc classification đổi, cần review **policyVersion, decisionVersion và mapping**.

## 26. Java/Spring Boot: Orchestration tách verify, decide và execute

Một Spring Boot controller chỉ nên tiếp nhận yêu cầu và điều phối **domain service đã xác minh identity/rights**. Không nên cho controller nhận trực tiếp query DELETE với tenantRef từ client.

### 26.1. Các interface ranh giới

~~~java
// Java 17, schematic interfaces: not a complete runnable app.
record RequesterPrincipal(
        String actorRef,
        String authenticatedTenantRef) {}

record IntakeCommand(
        SubjectRequestType type,
        String requestedScopeRef,
        String idempotencyKey) {}

record VerifiedSubjectContext(
        String actorRef,
        String subjectRef,
        String tenantRef,
        String verificationRef) {}

interface SubjectIdentityVerifier {
    VerifiedSubjectContext requireVerified(
            RequesterPrincipal actor,
            IntakeCommand command);
}

interface SubjectRightsPolicy {
    SubjectFlowDecision evaluate(
            VerifiedSubjectContext verified,
            SubjectRequestType type,
            String requestedScopeRef);
}

interface TargetPlanner {
    java.util.List<String> planTargets(
            VerifiedSubjectContext verified,
            SubjectFlowDecision decision);
}

interface SubjectCaseRepository {
    SubjectCaseRef createOrGet(
            VerifiedSubjectContext verified,
            IntakeCommand command,
            SubjectFlowDecision decision);
}

interface SubjectJobDispatcher {
    void dispatch(SubjectCaseRef request,
                  SubjectFlowDecision decision,
                  java.util.List<String> targetRefs);
}
~~~

### 26.2. Orchestration service

~~~java
public final class SubjectFlowService {
    private final SubjectIdentityVerifier verifier;
    private final SubjectRightsPolicy rightsPolicy;
    private final TargetPlanner planner;
    private final SubjectCaseRepository repository;
    private final SubjectJobDispatcher dispatcher;

    public SubjectFlowService(
            SubjectIdentityVerifier verifier,
            SubjectRightsPolicy rightsPolicy,
            TargetPlanner planner,
            SubjectCaseRepository repository,
            SubjectJobDispatcher dispatcher) {
        this.verifier = verifier;
        this.rightsPolicy = rightsPolicy;
        this.planner = planner;
        this.repository = repository;
        this.dispatcher = dispatcher;
    }

    public String submit(
            RequesterPrincipal actor,
            IntakeCommand command) {
        VerifiedSubjectContext verified =
                verifier.requireVerified(actor, command);
        SubjectFlowDecision decision =
                rightsPolicy.evaluate(
                    verified,
                    command.type(),
                    command.requestedScopeRef());

        if (!decision.approved()) {
            // A real implementation records and returns
            // a safe reasoned outcome; no data operation.
            return "DECISION_NOT_APPROVED";
        }

        var targets = planner.planTargets(verified, decision);
        if (targets.isEmpty()) {
            return "NO_AUTHORIZED_TARGETS_REVIEW";
        }

        SubjectCaseRef subjectCase =
                repository.createOrGet(
                    verified, command, decision);
        dispatcher.dispatch(subjectCase, decision, targets);
        return subjectCase.requestRef();
    }
}
~~~

Đây là **pseudocode dạng Java minh họa interface/domain**, không xử lý transactions, Kafka outbox, idempotent dispatcher, access logs, deadline, exception, response, controller security hoặc retry. Một implementation thật cần **atomic case+outbox write, trusted tenant binding, per-target idempotency, authorization refresh, audit metadata-only và monitoring**.

### 26.3. Không gửi decisionRef của request A cho requester B

RequestRef/idempotencyKey do client cung cấp không thể dùng thay **authenticated owner and current permission**. Mọi API getStatus/downloadExport/retry phải kiểm tra actor và subject binding lại.

### 26.4. Phân biệt quyết định và thực thi

Một task thực thi chỉ nhận **authorized subjectRef, operation, targetRef, expected dataVersion/policyVersion**. Worker không tự mở rộng target set theo SELECT * hoặc lặp lại raw identity proof từ intake.

### 26.5. Cần test những path controller bỏ qua service

Một admin/internal endpoint, scheduled job hoặc queue consumer có thể truy cập thẳng Repository. Kiểm tra **effective IAM, trusted event identity, policy enforcement point và bypass paths**, không chỉ MockMvc happy path.

## 27. SQL PostgreSQL: Metadata-only ledger với khóa và version

Một ledger có thể theo dõi request và từng target, nhưng phải hạn field chứa PII. Ví dụ sau là thiết kế sandbox để thảo luận, không phải migration production sẵn có.

### 27.1. Request metadata

~~~sql
CREATE TABLE subject_request_case (
    request_ref       TEXT PRIMARY KEY,
    requester_ref     TEXT NOT NULL,
    subject_ref       TEXT NOT NULL,
    tenant_ref        TEXT NOT NULL,
    request_type      TEXT NOT NULL,
    policy_version    TEXT NOT NULL,
    decision_ref      TEXT,
    request_state     TEXT NOT NULL,
    request_version   BIGINT NOT NULL DEFAULT 1,
    received_at       TIMESTAMPTZ NOT NULL,
    updated_at        TIMESTAMPTZ NOT NULL,
    CHECK (request_version > 0),
    CHECK (request_type IN (
        'ACCESS', 'RECTIFY', 'DELETE', 'RESTRICT',
        'OBJECT', 'WITHDRAW_CONSENT', 'PORTABILITY'
    ))
);

CREATE TABLE subject_target_result (
    request_ref       TEXT NOT NULL
                      REFERENCES subject_request_case(request_ref),
    target_ref        TEXT NOT NULL,
    operation_ref     TEXT NOT NULL,
    decision_version  TEXT NOT NULL,
    target_state      TEXT NOT NULL,
    evidence_ref      TEXT,
    attempt_count     INTEGER NOT NULL DEFAULT 0,
    updated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (request_ref, target_ref, operation_ref),
    CHECK (attempt_count >= 0)
);
~~~

Các refs trong bảng **vẫn là metadata có thể linkable**, nên áp ACL, retention, audit và encryption theo policy. Không lưu full user document, phone, raw export, bearer token hoặc old/new value trong bảng ledger.

### 27.2. Atomic compare-and-set cho state transition

~~~sql
UPDATE subject_request_case
SET request_state = 'EXECUTION_IN_PROGRESS',
    request_version = request_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE request_ref = :request_ref
  AND request_version = :expected_version
  AND request_state = 'DISCOVERY_AND_PLANNING';
-- Require exactly 1 affected row, otherwise retry/review current state.
~~~

Đây là ví dụ **optimistic locking**. Nó không tự xử lý giao dịch nhiều DB, external providers hay policy authorization; cần orchestrator/outbox và tests.

### 27.3. Không coi hàng target tồn tại là verified

~~~sql
SELECT target_ref, operation_ref, target_state,
       decision_version, evidence_ref
FROM subject_target_result
WHERE request_ref = :request_ref
ORDER BY target_ref, operation_ref;
~~~

Một hàng **APPLIED_REPORTED** khác **VERIFIED**; một target **EXCEPTION_APPROVED** chỉ được coi giải quyết theo policy khi có review và evidence. Test phải đối chiếu **expected target inventory** (được chụp ở approved planning step) với actual ledger, không chỉ đếm rows hiện có.

### 27.4. Query an toàn vẫn cần tenant/role policy

Ngay cả SELECT metadata chỉ theo request_ref có thể lộ request của người khác nếu requestRef đoán được. API/DB cần **trusted actor-to-requester and tenant authorization**, không coi opaque ID là capability tự thân.

### 27.5. Không trực tiếp DELETE tài sản business bằng SQL demo

Các thao tác trên subject data phải dùng **domain workflow có reason/hold/retention**, không chạy DELETE FROM orders WHERE subject_ref = ... từ một UI test. Với lab, dùng ephemeral test database và cleanup scoped tới fixtures synthetic.

## 28. Policy-as-code cho Test data subject flow

Pseudo YAML này mô tả các rule cần test; **không phải cấu hình chạy trực tiếp của Spring Security, privacy automation vendor hoặc legal engine**.

~~~yaml
policy_id: test_data_subject_flow
version: 4
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_request_type: review
  missing_verified_identity: deny_data_disclosure
  unverified_representation: deny_acted_for_subject
  unknown_subject_mapping: needs_clarification
  ambiguous_subject_mapping: stop_and_review
  client_supplied_tenant_authority: forbidden
  broad_export_all_fields: forbidden
  raw_identity_proof_in_logs: forbidden
  policy_unavailable: queue_for_safe_review
  external_ack_as_completed: forbidden
  missing_target_inventory: partial_or_unknown
  restore_without_current_decision_reconciliation: forbidden

request_rules:
  - type: ACCESS
    require:
      - verified_subject_binding
      - approved_field_and_record_scope
      - secure_recipient_delivery
    verification:
      - correct_tenant_and_subject
      - exact_export_bytes_and_fields
      - temp_file_retention

  - type: RECTIFY
    require:
      - authorized_editable_field
      - current_data_version
      - downstream_projection_review
    verification:
      - authoritative_source_updated
      - stale_cache_reconciled

  - type: DELETE
    require:
      - approved_per_target_decision
      - retention_and_hold_review
      - current_replay_restore_guard
    verification:
      - target_effectiveness_evidence
      - external_copy_status
      - no_wrong_subject_deletion

  - type: RESTRICT
    require:
      - purpose_operation_scope
      - authorized_decision
    verification:
      - blocked_processing_and_exports
      - permitted_preservation_separate

  - type: OBJECT
    require:
      - applicable_rights_rule_ref
      - processing_purpose_ref
    verification:
      - purpose_bound_outcome
      - downstream_propagation

  - type: WITHDRAW_CONSENT
    require:
      - consent_source_of_truth
      - verified_requester
      - applicable_purpose_ref
    verification:
      - future_processing_disabled_if_applicable
      - old_queue_and_sdk_flush_review

  - type: PORTABILITY
    require:
      - applicable_rights_rule_ref
      - approved_machine_readable_field_set
      - verified_delivery_destination
    verification:
      - export_content_and_scope
      - secure_expiry_and_cleanup

assurance:
  synthetic_multitenant_fixtures: required
  test_same_local_id_cross_tenant: true
  test_identity_collision_and_representation: true
  test_idempotency_and_concurrent_updates: true
  test_retention_hold_precedence: true
  test_external_processors_and_subprocessors: true
  test_backup_restore_reconciliation: true
  test_minimal_audit_and_safe_responses: true
  require_per_target_evidence_and_limitations: true
  deadline_policy_from_approved_rule: required
~~~

### 28.1. Default deny không nghĩa từ chối quyền hợp lệ tùy tiện

Khi identity chưa đủ, một response có thể **yêu cầu xác minh bổ sung bằng kênh phù hợp** thay vì tự từ chối vĩnh viễn. Policy nên định nghĩa **NEEDS_CLARIFICATION/REVIEW**, cũng như cách tiếp tục và deadline tracking, không làm khó subject bằng yêu cầu bằng chứng không cần.

### 28.2. Field và asset decisions có thể khác nhau

Request ACCESS được phép trên profile subset không tự được phép xuất full support notes. Request DELETE có thể áp dụng với marketing profile nhưng không với một chứng cứ đang phải giữ. Policy tests phải phản ánh **per-category/per-target decision**.

### 28.3. Số version là một phần evidence

Một decision được thực thi khi policyVersion=4 và sourceVersion=5 cần được ghi rõ; nếu luật/chính sách/recipient thay đổi trước khi job gửi, có thể cần **re-evaluate current authorized scope**. Test không chấp nhận stale policy snapshot một cách vô điều kiện.

## 29. Messaging/event contract: Mở rộng control plane mà không lộ raw data

Một flow trải nhiều hệ thống thường phát **SubjectActionRequested, SubjectActionApplied, VerificationResult**. Sự kiện không nên chứa raw personal data hoặc ID document proofs.

### 29.1. Event request tối thiểu

~~~json
{
  "eventType": "SubjectTargetActionRequested",
  "eventRef": "SYN-DSR-EVT-041",
  "requestRef": "SYN-DSR-041",
  "targetRef": "SYN-SUPPORT-SAAS",
  "operation": "RESTRICT",
  "subjectMappingRef": "SYN-PARTNER-ALIAS-041",
  "decisionRef": "SYN-DECISION-041",
  "decisionVersion": "V4",
  "idempotencyRef": "SYN-OP-041"
}
~~~

Không có phone/address, bearer token hoặc full source record. SubjectMappingRef có thể vẫn linkable, nên **recipient-scoped, access-controlled và retention-bound**.

### 29.2. Validate consumer authority

Consumer phải xác minh **trusted producer/workload, request/target scope, decision version và operation permission** trước khi delete/restrict bất kỳ record. Không lấy event do client tự gửi rồi xóa theo ID không xác thực.

### 29.3. Idempotency trên từng target

Cùng operationRef có thể được phát lặp vì at-least-once delivery; worker cần idempotent semantics và evidence. Nhưng operation cùng subjectRef với **decisionVersion mới** có thể là công việc mới và không nên bị bỏ qua vì global dedup quá rộng.

### 29.4. Out-of-order correction/deletion

Test **CORRECT V4 đến sau DELETE V5**; không cho correction cũ hồi sinh data. Chọn rule precedence theo domain authoritative ledger, không chỉ so message timestamp/clock của mỗi service.

### 29.5. Dead-letter queue và inbox là copies

Nếu DLQ lưu toàn bộ original payload, nó có thể giữ raw data bị cấm. Dùng **minimal event body, safe error code, scoped retries/TTL/ACL**, đồng thời kiểm thử replay không vi phạm current lifecycle decisions.

## 30. JUnit: Test state aggregation và conflict behavior

Đoạn sau dùng JUnit Jupiter với classes ở mục 25. Đây là **unit test của policy aggregation**, không chứng minh DB, Kafka, vendor hay backup đã hoạt động đúng.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class SubjectTargetStatusTest {

    private TargetCaseResult result(
            String target,
            TargetOutcome outcome) {
        return new TargetCaseResult(
            target,
            "DELETE",
            outcome,
            "SYN-EVIDENCE-" + target,
            "V4");
    }

    @Test
    void allVerifiedOnlyWhenEveryRequiredTargetVerified() {
        var outcomes = List.of(
            result("SOURCE_DB", TargetOutcome.VERIFIED),
            result("SEARCH", TargetOutcome.VERIFIED));

        assertTrue(
            SubjectTargetStatus.allRequiredVerified(outcomes));
        assertFalse(
            SubjectTargetStatus.anyUnresolved(outcomes));
    }

    @Test
    void vendorAckIsNotCompletion() {
        var outcomes = List.of(
            result("SOURCE_DB", TargetOutcome.VERIFIED),
            result("VENDOR", TargetOutcome.APPLIED_REPORTED));

        assertFalse(
            SubjectTargetStatus.allRequiredVerified(outcomes));
        assertTrue(
            SubjectTargetStatus.anyUnresolved(outcomes));
    }

    @Test
    void noTargetsIsNotFullSuccess() {
        assertFalse(
            SubjectTargetStatus.allRequiredVerified(List.of()));
        assertTrue(
            SubjectTargetStatus.anyUnresolved(List.of()));
    }

    @Test
    void unknownBackupMustStayUnresolved() {
        var outcomes = List.of(
            result("SOURCE_DB", TargetOutcome.VERIFIED),
            result("BACKUP", TargetOutcome.UNKNOWN));

        assertTrue(
            SubjectTargetStatus.anyUnresolved(outcomes));
    }
}
~~~

### 30.1. Tối thiểu cần thêm integration tests

- Verified identity binding và representative authority từ identity source.
- Cross-tenant A/B có cùng local orderRef.
- Dynamic target planner không bỏ sót source/derived assets.
- HTTP response không có PII ngoài scope.
- Database transaction/optimistic lock bị conflict.
- Kafka duplicate/out-of-order/replay.
- Processor timeout/HTTP ACK và per-target states.
- Restore from snapshot trước deletion.
- Recipient link download unauthorized bị DENY.
- Actual search/index/AI/SaaS copy processing.
- Minimal logs/APM và CI artifacts.

### 30.2. Không dùng synthetic unit PASS làm legal compliance claim

JUnit chỉ cho biết **hàm trong phạm vi fixture hoạt động đúng**. Nó không chứng minh legal rights, deadline, real vendor capabilities hay completeness của inventory. Các quyết định về quyền và ngoại lệ phải xuất phát từ policy được duyệt.

### 30.3. Không chạy build trong bước này

STEP 4 là nhiệm vụ viết bài Markdown. Ví dụ Java/SQL là **hướng dẫn minh họa**, không phải thay đổi dự án thực; build, môi trường integration và Content QA sẽ thuộc quy trình thích hợp về sau.

## 31. API contract và secure response test

Một API quản lý data subject request cần rõ **input type, identity boundary, allowed operations, idempotency và response visibility**. Một OpenAPI/JSON Schema đúng shape chưa chứng minh quyền của người gọi.

### 31.1. Request envelope gợi ý

~~~json
{
  "requestType": "ACCESS",
  "requestedScopeRef": "MY_ACCOUNT_DATA",
  "clientRequestRef": "SYN-CLIENT-041"
}
~~~

Không để caller tự gán **verifiedSubjectRef, serverTenantAuthority, policyDecision=APPROVED**. Server resolve các thông tin này từ nguồn tin cậy sau verification.

### 31.2. JSON Schema minh họa

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "SubjectDataRequestV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "requestType",
    "requestedScopeRef",
    "clientRequestRef"
  ],
  "properties": {
    "requestType": {
      "enum": [
        "ACCESS",
        "RECTIFY",
        "DELETE",
        "RESTRICT",
        "OBJECT",
        "WITHDRAW_CONSENT",
        "PORTABILITY"
      ]
    },
    "requestedScopeRef": {
      "type": "string",
      "maxLength": 80,
      "minLength": 1
    },
    "clientRequestRef": {
      "type": "string",
      "maxLength": 100,
      "minLength": 1
    }
  }
}
~~~

Đây là schema đầu vào cho một mẫu case; RECTIFY thực tế có thể cần **separate field-change contract và secure evidence attachments**, không nhét raw fields bất kỳ vào một envelope chung. **additionalProperties:false** giúp chặn extra fields ở parser được cấu hình; authorization vẫn riêng.

### 31.3. HTTP behavior cần test

| API | Cần kiểm chứng |
| --- | --- |
| POST /data-requests | Validate input, identity, idempotency, no raw logging |
| GET /data-requests/{ref} | Only authorized requester/representative |
| POST /data-requests/{ref}/evidence | Bounded permitted proof, restricted storage |
| POST /data-requests/{ref}/clarification | No account enumeration/cross-subject leak |
| GET /data-requests/{ref}/export | Authenticated, current scope, correct bytes |
| POST /data-requests/{ref}/cancel | Policy-defined cancellation, not erase history blindly |
| Internal dispatch endpoint | Trusted workload, no client spoof |
| Processor callback endpoint | Authenticated sender and scoped operation/version |
| Admin reviewer decision | Correct role/separation and audit |
| Retry/reprocess endpoint | Must not bypass current policy/hold |

Các endpoint chỉ là **ví dụ thiết kế**, không phải API đã tồn tại. Không mặc định HTTP 202 = processed; phản hồi nên nói **accepted/pending** và cung cấp requestRef đúng quyền.

### 31.4. Negative API tests

- A gọi GET request của B cùng path: DENY.
- Client đặt fake subjectRef/tenantRef trong JSON: ignored/reject; không dùng authority.
- Vô tình đưa passport image vào ordinary comment: limit/quarantine.
- Client gửi X-Forwarded-User/trace baggage giả: không cấp quyền.
- Duplicate POST với cùng idempotency nhưng actor B: không lộ kết quả A.
- Export URL bị copy sang browser khác: effective deny theo scope.
- Response status endpoint trả toàn bộ affected records: FAIL.
- Query parameter chứa email/identity proof đi vào access logs: FAIL.
- Processor callback thiếu signature/mTLS/workload verification: DENY.
- File attachment vượt quota/unsupported type: safe error, no secret logging.

## 32. Test oracle và chất lượng dữ liệu: Định nghĩa điều gì là PASS

**Test oracle** là cách biết kết quả nào đúng, độc lập với implementation đang được kiểm thử. Nếu chỉ tin service trả COMPLETED, test rất dễ che lỗi.

### 32.1. Các lớp oracle

| Oracle | Nguồn kỳ vọng | Có thể xác minh |
| --- | --- | --- |
| Rights oracle | Approved legal/policy decision fixture | Request eligible/exclusion theo context |
| Identity oracle | Synthetic actor-subject mapping | Không truy cập/chỉnh/xóa người khác |
| Data graph oracle | Seed manifest relationships | Expected source/derived targets |
| Field oracle | Approved export/correction contract | Exact included/excluded fields |
| State oracle | Transition table | Không nhảy REQUESTED→VERIFIED sai |
| Version oracle | Data/decision versions | No stale overwrite/replay |
| Timing oracle | Deadline policy/injected Clock | Calendar/extension/escalation |
| Delivery oracle | Independent test sink | Export/notification đúng nơi |
| Lifecycle oracle | Scoped per-target state and observations | Retention/hold/disposition |
| Security oracle | Effective IAM/tenant checks | Unauthorized access denied |

### 32.2. Tránh oracle trùng logic implementation

Nếu test và production code cùng gọi một hàm tính eligibility rồi so giá trị với nhau, có thể cả hai cùng sai. Tạo **expected decisions từ bảng fixture do policy owner duyệt**, và assert outcome đối chiếu independent sink/DB state.

### 32.3. Test completeness và correctness tách biệt

Một access export có thể có mọi field được phép nhưng **thiếu vendor copy cần bao phủ**; hoặc có mọi sources nhưng lẫn thông tin subject khác. Đo **known-fixture target coverage**, wrong-subject inclusion và unsupported targets riêng.

### 32.4. Golden snapshots chứa dữ liệu gì?

Golden dataset nên là **synthetic schema/dataset**, không snapshot production. Nếu migration đổi cột, cập nhật golden assertions sau data-owner review; không cho toàn bộ entity fields mới tự xuất hiện trong export.

### 32.5. Metamorphic testing

Một kỹ thuật hữu ích là thay synthetic tenant/actor nhưng giữ cấu trúc data giống nhau:

- Thay actor A thành B mà không đổi requestRef: B không có quyền.
- Thêm unrelated tenant C records: Export A không đổi.
- Thêm Restricted field vào source: Access export A không tự thêm field nếu chưa approved.
- Thêm processor copy mới: Planner phải mark new target hoặc UNKNOWN chứ không bỏ qua.
- Đổi dataVersion giữa verify và execute: Worker không overwrite.
- Thêm unrelated retention hold cho B: Delete A vẫn được xử lý.

Các phép biến đổi này bắt lỗi mà happy-path fixture đơn giản thường bỏ sót.

## 33. Observability, metrics và evidence mà không tạo PII mới

Khi quản trị data subject requests, **các dashboard, alerts và forensic evidence** rất dễ trở thành một nguồn dữ liệu cá nhân thứ hai. Thiết kế telemetry tối thiểu.

### 33.1. Audit event minh họa

~~~json
{
  "eventRef": "SYN-DSR-AUDIT-041",
  "requestRef": "SYN-DSR-041",
  "requestType": "DELETE",
  "stateTransition": "EXECUTION_TO_VERIFICATION",
  "policyVersion": "SUBJECT-FLOW-V4",
  "targetCategory": "SEARCH_INDEX",
  "outcomeCode": "PENDING_VERIFICATION",
  "evidenceRef": "SYN-EVID-041",
  "eventAt": "2026-11-30T09:00:00Z"
}
~~~

Không có requester email, raw identity proof, full export, old/new contact hay token. **RequestRef có thể vẫn liên kết tới người**, nên audit cần restricted access và retention.

### 33.2. Những metrics nên xem

| Metric | Mục tiêu | Giới hạn |
| --- | --- | --- |
| Requests by type/state | Workload/backlog | Không tự chứng minh completion |
| Identity verification pending | Phát hiện bottleneck | Không log raw proof |
| Unresolved subject mappings | Chất lượng identity graph | Có thể là legitimate ambiguity |
| Deadline at-risk by policy band | Escalation | Không một deadline chung |
| Per-target applied vs verified | Chất lượng thực thi | Target inventory có thể thiếu |
| Processor ACK-only count | External evidence gaps | Vendor visibility khác nhau |
| Retention exception age | Xem stale holds | Ngoại lệ có thể hợp lệ |
| Replay-after-delete blocks | Resurrection defense | Zero chưa chắc coverage đủ |
| Wrong-tenant negative tests | Authorization regression | Synthetic tests không exhaustive |
| Export delivery failures | Channel security | Provider ACK khác recipient access |
| Partial/unknown states | Minh bạch backlog | Phải có owner |
| Reopen-after-close count | Detect false completion | Cần root-cause review |
| No-PII audit test rate | Telemetry minimization | Regex có false negatives |
| Restore reconciliation outcomes | Recovery readiness | Backup retention riêng |

### 33.3. Không dùng high-cardinality personal labels

Prometheus/APM label không nên chứa **customerId, email, phone, raw requestRef hoặc documentRef** khi không thật sự cần. Dùng **requestType, owner team, policyVersion, stage, target category, outcome, risk band**, và access restricted case view khi cần triage.

### 33.4. Trạng thái không có coverage phải ghi UNKNOWN

Dashboard có thể có 100% requests ở trạng thái CLOSED nhưng vendor copy targets chưa inventory. Cần hiển thị **inventory coverage, verification type, age của evidence và pending downstream**, không chỉ completion rate.

### 33.5. Alert an toàn

Một alert “SYN-DSR-041 pending at vendor” có thể hữu ích; nhưng alert đính kèm full passport scan/old address là lỗi dữ liệu. Dùng **safe evidenceRef/owner/runbook**, không raw attachment trong chat/on-call pages.

## 34. Kiểm thử an ninh âm tính cho data subject flow

Một chức năng cấp bản sao hoặc thực hiện xóa dữ liệu thường hấp dẫn người tấn công, nên regression suite phải gồm nhiều case **không được phép**.

### 34.1. Security matrix

| Rủi ro | Negative test | Pass criteria |
| --- | --- | --- |
| Account takeover | Recent password reset + high-risk export | Policy step-up/review |
| User enumeration | Unknown email/account | No existence disclosure |
| IDOR | GET requestRef của người khác | DENY |
| Cross-tenant collision | Same orderRef A/B | No cross-subject operation |
| Mass assignment | Client sets approved=true | Ignored/rejected |
| Replay callback | Old vendor applied event | Current version validation |
| Forged callback | External caller says deleted | Auth proof required |
| Broken delegation | Expired representative uses old token | DENY |
| Consent forgery | Client posts GRANTED directly | Trusted source of truth |
| Policy bypass | Internal job skips approval | Effective authorization enforced |
| Bulk export | One request reveals whole customer table | Row/field limits |
| Export link theft | Browser B uses A URL | Effective auth/expiry |
| Race on correction | Update after DELETE version | Reject/reconcile |
| Retry double-delete | Duplicate task delivery | Idempotent and scoped |
| Wrong-tenant delete via subject alias | Alias maps to B | Deny |
| Log exfiltration | Raw proof in APM | Telemetry test FAIL |
| Excess verification | ID document demanded without need | Verification minimization review |
| Path traversal | Export file name contains ../ | Safe handling |
| CSV formula injection | User text interpreted as formula | Output encoding test |
| Request flood | Many tickets/downloads | Rate/quota/abuse detection |
| Restore bypass | Reopen API before reconciliation | Gate denies |
| Overbroad service account | Worker can delete unrelated target | IAM and policy deny |

### 34.2. Đừng dùng data thật trong penetration-like tests

Dùng accounts/tenants synthetic và lab environment có quyền. Không thực hiện cross-user exports, xóa record thật hoặc thử brute force trên production systems chỉ để lấy bằng chứng. Security testing phải có authorization và scope phù hợp.

### 34.3. DLP không thay kiểm soát quyền

DLP có thể scan file export nhưng không biết subjectRef trong file thuộc người nhận hay không. Test **identity, authorization, field/row scoping và DLP/content checks** như các lớp khác nhau.

### 34.4. Client-side masking chưa đủ

UI ẩn phone không ngăn backend/API có thể trả raw phone trong JSON export. Test **network bytes, download files, server projections, DB roles, caches, logs và vendor recipient**, không chỉ screenshot giao diện.

## 35. Lỗi bất đồng bộ, retry, recovery và rollback an toàn

Một data subject workflow nhiều targets hiếm khi là một transaction ACID xuyên cloud vendors, broker, SQL và object storage. Thiết kế phải chấp nhận **partial failure** mà không làm sai dữ liệu hoặc báo sai cho requester.

### 35.1. Failure injection

| Failure | Test kỳ vọng |
| --- | --- |
| DB commit thành công nhưng response timeout | Retry returns same requestRef |
| Identity verifier timeout | No export/delete; NEEDS_RETRY/REVIEW |
| Policy registry unavailable | No unconditional APPROVE |
| Planner only returns one of known targets | Coverage check fails/partial |
| Outbox publish fails | Durable retry without raw PII |
| Vendor HTTP 202 then silence | PENDING_EXTERNAL, escalation |
| Vendor returns ambiguous 500 after apply | Idempotency/status query |
| Search delete asynchronously lagging | Not VERIFIED before evidence |
| Cache invalidate fails | Serving read not considered clean |
| Backup restore mid-request | Current decision reconciliation |
| Deadline timer fires twice | No duplicate harmful actions |
| Correction and delete overlap | Version/precedence handling |
| App deploy changes schema mid-export | Export contract version pinned |
| Reviewer approval expired | No stale execution |
| Notification delivery fails | Accurate response_delivery state |
| Legal hold arrives after planning | Re-evaluate before destructive action |
| Partial report created | Don't deliver as complete export |

### 35.2. Saga-style control với versioned operations

Có thể dùng workflow engine/saga theo nguyên tắc **durable steps + idempotency + explicit per-target outcome + retry/backoff + compensating process khi hợp lệ**. Nhưng một DELETE không thể luôn được “undo” bằng cách tạo lại raw data; **compensation** phải được xác định theo business policy, không khôi phục bản sao đã xóa trái quyết định mới.

### 35.3. Timeouts không đồng nghĩa chưa áp

Một API vendor timeout có thể đã xử lý server-side; gửi task DELETE lần nữa phải **idempotent, scoped và versioned**. Không tự tạo một request mới với operation khác để “chắc ăn”, vì có thể tác động nhầm resource.

### 35.4. Rollback code không được mở lại dữ liệu

Deployment rollback có thể đưa API về version thiếu restriction guard hoặc serializer export full entity. Test **safe rollback path, policy compatibility, old code gating và restore data decisions** trước khi coi hệ thống phục hồi.

### 35.5. Khi nào cần báo partial cho requester?

Cách và thời điểm trả lời phụ thuộc rule áp dụng. Về kỹ thuật, cần **khả năng biểu đạt partial/unresolved, escalation, next action và reasoned exception** trung thực, thay vì bắt mọi workflow chỉ có SUCCESS/ERROR.

## 36. Playbook khi flow xử lý sai hoặc có nguy cơ lộ dữ liệu

Data subject flow có thể tạo **security/privacy issue** ngay cả khi yêu cầu do người dùng thật gửi. Ví dụ một export ACCESS sai tenant, xóa nhầm bản ghi của người khác hoặc worker báo hoàn tất trong khi vendor vẫn dùng dữ liệu.

### 36.1. Trình tự triage và containment

1. **Tiếp nhận finding:** RequestRef, type, state, actor category, affected target, reported failure.
2. **Phân biệt mức evidence:** Test sandbox, actual production event, suspected error hay verified unauthorized exposure.
3. **Xác minh subject binding:** Requester, representative, tenant, resource, verificationRef và policyVersion.
4. **Chặn tiếp diễn:** Suspend export link, stop unsafe queue/replay, revoke grants, pause delete job hoặc quarantine artifact.
5. **Thu hẹp quyền vào evidence:** Metadata-only ticket; raw chỉ trong restricted vault với purpose và audit.
6. **Inventory affected data copies:** Primary DB, cache, API export, email recipient, object file, broker/DLQ, support/analytics vendor, backups.
7. **Xác định lỗi tại stage:** Identity, eligibility/policy, discovery, execution, verification, response delivery, restore.
8. **Đánh giá data quality:** Có sửa/xóa sai chủ thể, mất record, sai consent/hold state?
9. **Khôi phục đúng quyền:** Nếu có sai lầm, hành động correction/recovery phải được phê duyệt; không tự tạo lại data đã xóa hợp lệ.
10. **Xem credentials/links:** Rotate/revoke nếu secret bị lộ; link expiry không thu hồi downloaded copies.
11. **Khắc phục root cause:** Tenant predicates, policy version, idempotency, role permission, egress/serializer, restore gate.
12. **Kiểm thử regression:** Original synthetic scenario + adjacent negative/security cases.
13. **Xử lý downstream:** Contact processor/vender theo scope, không gửi raw info qua channel rộng.
14. **Đánh giá nghĩa vụ thông báo:** Theo luật/hợp đồng/chính sách áp dụng, không tự bịa deadline/ngưỡng.
15. **Đóng với giới hạn:** Confirmed outcome, partial/unknown targets, evidence type, owner và next review.
16. **Ngăn tái phát:** CI/schema gates, monitoring/alerts, casebook updates và policy owners.

### 36.2. Một mẫu finding an toàn

~~~json
{
  "findingRef": "SYN-DSR-FINDING-041",
  "requestRef": "SYN-DSR-041",
  "requestType": "ACCESS",
  "failureStage": "RESPONSE_DELIVERY",
  "reasonCode": "WRONG_RECIPIENT_SUSPECTED",
  "classificationCategory": "PERSONAL_CONTACT",
  "impactState": "UNDER_INVESTIGATION",
  "evidenceRef": "SYN-EVID-RESTRICTED-041",
  "policyVersion": "SUBJECT-FLOW-V4",
  "ownerRef": "PRIVACY-OPERATIONS"
}
~~~

Không có email, passport image, request body, full export hay contact data. Đây là ví dụ hư cấu.

### 36.3. Không gọi tất cả finding là data breach ngay lập tức

Một test synthetic thất bại ở lab có thể chỉ là defect; production export delivered tới recipient sai có thể là incident nghiêm trọng. Cần phân loại theo **actual exposure, sensitive categories, recipient, scope và quyền**, không dựa một chỉ số cố định.

### 36.4. Recovery có thể xung đột với deletion

Nếu một worker xóa nhầm record, không nên tự restore toàn bộ backup cũ mà bỏ qua các deletion/consent decisions khác. Recovery phải có **current policy reconciliation và scoped evidence**, tránh ảnh hưởng subject không liên quan.

## 37. Ma trận kiểm thử end-to-end cho Test data subject flow

| Tình huống | Kỳ vọng |
| --- | --- |
| ACCESS từ authenticated subject A | Approved scope và verified output |
| ACCESS từ anonymous email chưa xác minh | Không tiết lộ account existence |
| A request với requestRef của B | DENY |
| A và B trùng local orderRef | Không đọc/xóa/sửa B |
| Client tự gửi tenantRef=B | Không dùng làm authority |
| Client tự đặt identityVerified=true | Bỏ qua/reject |
| Account takeover vừa reset mật khẩu | Step-up/risk review theo policy |
| Representative có quyền case X | Chỉ case X |
| Representative scope đã hết hạn | DENY |
| Representative có thể xem request status của người khác | DENY |
| Identity graph tìm hai ứng viên cùng phone | NEEDS_REVIEW, không chọn tự động |
| Email cũ thuộc người khác | Không dùng làm proof |
| Subject có hai accounts hợp lệ | Correct mapping và inventory |
| User no account nhưng có order lịch sử | Case-based identity proof/resolution |
| Actor gửi request hai lần | Idempotent, không double execute |
| B dùng idempotencyKey của A | Không lấy state hoặc export của A |
| Unknown request type | REVIEW/validation, không default DELETE |
| Rights policy missing | Không unconditional approve |
| RequestType ACCESS có extra fields | Input schema reject/controlled projection |
| RequestType RECTIFY thay field không editable | Review/deny theo scope |
| Rectify field A được phép | Source và required copies cập nhật |
| Rectify update chạy sau version conflict | No stale overwrite |
| Rectify pending notification dùng old phone | Current value/version check |
| Rectify search index không cập nhật | Target remains pending/fail |
| DELETE eligible contact field | Scoped source/derived targets xử lý |
| DELETE affectedRowCount=1 | Không tự coi all targets done |
| DELETE nhầm subject B | Security/data-integrity FAIL |
| DELETE gặp hold có căn cứ | Exception + restricted preserve |
| DELETE hold chung che mọi records | Hold scope test FAIL |
| DELETE không có hold nhưng planner bỏ sót OCR | Completeness FAIL/PARTIAL |
| DELETE search index đã xử lý nhưng backup pending | Overall PARTIAL |
| DELETE vendor HTTP 202 | ACK_ONLY, not VERIFIED |
| DELETE event retried twice | Idempotent results |
| DELETE trước CORRECT stale message | No resurrection |
| RESTRICT analytics purpose | Analytics query/export denied |
| RESTRICT không được ngăn preserving evidence khi hợp lệ | Purpose-specific decision |
| RESTRICT bị bỏ qua bởi background BI | FAIL |
| RESTRICT release không có approval | DENY |
| OBJECT marketing purpose nếu hợp lệ | Purpose decision + downstream update |
| OBJECT một purpose không liên quan security processing | Other purpose evaluated separately |
| WITHDRAW analytics consent | Future analytics collection/forwarding disabled when applicable |
| WITHDRAW rồi mobile offline flush | Current purpose policy applied |
| WITHDRAW rồi stale restore | Consent flag không trở lại GRANTED |
| Re-consent được ghi nhận | New version và scope, no implicit retroactive use |
| PORTABILITY valid request | Machine-readable approved subset |
| Portability export có hidden XLSX sheet B | FAIL |
| Portability export lộ raw JWT | FAIL |
| Portability email gửi sai người | Secure delivery FAIL |
| ACCESS output chứa support notes người thứ ba | Exclusion/redaction review FAIL |
| ACCESS file link không cần auth | Effective ACL test FAIL |
| ACCESS link hết hạn nhưng cache còn public | FAIL/target still pending |
| Export worker timeout sau tạo partial file | Not deliver as complete |
| Data subject request status IDOR | Deny |
| Data subject request status endpoint enumeration | Generic/safe response |
| Deadline tới hạn theo policy | Escalation/notification, no false completion |
| Deadline gần midnight/leap day | Calendar-aware time test |
| Clarification có tạm dừng clock theo rule | Correct state/evidence |
| Processor không hỗ trợ DELETE API | Manual target state, not fake applied |
| Processor alias mapping sai subject | Deny/incident finding |
| Processor callback giả mạo | Verify identity/signature |
| Processor ACK nhưng không có evidence | Partial/unknown as scoped |
| New subprocessor giữ copy | Onward inventory/review |
| CRM/support ticket chứa mixed person records | Do not export/delete other-person data |
| Object PDF visible text sạch nhưng OCR hidden có PII | Derived scan/lineage |
| AI vector store còn text sau source delete | Target incomplete |
| Hash contactRef vẫn linkable | Classification/mapping review |
| BI aggregate small cell | Inference review |
| Kafka outbox raw contact trong action event | Control-plane minimization FAIL |
| Kafka retry V1 sau DELETE V2 | Current decision blocks resurrection |
| DLQ còn raw event | Copy tracked/disposition |
| Backup restore mở serving trước reconciliation | Gate FAIL |
| Backup restore giữ hold-specific evidence | Access/restriction policy respected |
| Test account bị offboard nhưng still access exports | Effective revoke FAIL |
| DSR audit có passport image | Logging minimization FAIL |
| SIEM label dùng customer email | Observability privacy FAIL |
| CI test dùng production snapshot | Fixture/provenance FAIL |
| Test email recipient có thể nhận thật | No-live-contact sandbox control |
| Deletion worker dùng DB superuser không kiểm soát | Least-privilege review FAIL |
| API input nested metadata chứa raw ID | Input minimization/security FAIL |
| JSON Schema valid nhưng wrong subject | Authorization test FAIL |
| Response says all done while processor pending | Truthful reporting FAIL |
| Current source clean nhưng vendor historical copy UNKNOWN | Overall PARTIAL/UNKNOWN |
| New source asset added after planner version | Inventory coverage review |
| Review closure thiếu owner/evidenceRef | Governance FAIL |
| Test pass tại sandbox nhưng vendor production khác API | Scope/coverage caveat |
| Global all-green dashboard trong khi targets unknown | Monitoring acceptance FAIL |

### 37.1. Given–When–Then: Cross-tenant access

~~~text
Given:
  - SYN-PERSON-A and SYN-PERSON-B
  - tenants SYN-A and SYN-B share local orderRef "041"
  - A is authenticated only for SYN-A resources
When:
  - A requests ACCESS for own data
Then:
  - export excludes all B records and identifiers
  - A cannot get B export via requestRef change
  - audit stores safe metadata without raw contact
~~~

### 37.2. Given–When–Then: Retention exception

~~~text
Given:
  - subject A has an eligible marketing contact record
  - a separate invoice asset has approved preservation requirement
When:
  - DELETE request is approved for eligible targets
Then:
  - contact target is disposed and verified in scope
  - invoice retains restricted access under decisionRef
  - support/export/analytics don't keep using deleted contact
  - response reflects scoped decisions, not universal erasure
~~~

### 37.3. Given–When–Then: Async vendor và backup

~~~text
Given:
  - source DB deletion verified
  - vendor returns HTTP 202
  - backup restore verification not completed
When:
  - aggregate workflow state is computed
Then:
  - vendor is ACK/PENDING, not VERIFIED
  - backup is PENDING or UNKNOWN by evidence
  - overall remains PARTIAL
  - deadline/escalation and next owner are tracked
~~~

### 37.4. Given–When–Then: Stale replay và correction

~~~text
Given:
  - contact V3 is corrected to V4
  - later approved deletion decision V5 exists
  - a delayed event replays V3 from broker
When:
  - consumer processes the delayed event
Then:
  - it consults authoritative current policy/version
  - does not recreate old contact or undo deletion
  - records idempotent/rejected outcome with safe evidence
~~~

### 37.5. Test kết quả theo hành vi, không theo thông báo

Một test DELETE chỉ nhìn UI ghi "success" mà không query target, recipient, cache/index hoặc decisions có thể bỏ sót tác động. Test cần **independent target observer, effective access probes, content/field verification và per-target evidence** trong sandbox.

## 38. Case study: Data subject request tại nền tảng giao vận đa tenant

### 38.1. Kiến trúc giả định

~~~text
Customer portal
  -> Identity and request intake
  -> Privacy request orchestrator (Spring Boot)
  -> Account/Order/Shipment databases
  -> File/Object proof-of-delivery store
  -> Outbox/Kafka and retry/DLQ
  -> Search/OCR/AI/RAG
  -> Analytics/BI warehouse
  -> Courier, CRM, notification SaaS
  -> Retention/hold and backup/restore workflow
~~~

Người dùng yêu cầu **truy cập dữ liệu giao hàng của mình**, sau đó **sửa thông tin liên lạc** và cuối cùng **xóa một nhóm dữ liệu khi purpose kết thúc**. Đây là các request khác nhau, không dùng cùng một nút DELETE mọi record.

### 38.2. Dữ liệu synthetic và policy

| Asset | SYN-A | SYN-B | Expected scope |
| --- | --- | --- | --- |
| Account | SYN-ACC-A | SYN-ACC-B | Subject-specific |
| Order localRef | 041 | 041 | Tenant+resource key |
| Phone marker | SYN-CONTACT-A | SYN-CONTACT-B | Only approved contact path |
| Proof PDF | SYN-PROOF-A | SYN-PROOF-B | Correct subject/version |
| Search record | SYN-INDEX-A | SYN-INDEX-B | Derived-copy lifecycle |
| Kafka event | SYN-EVENT-A-V1 | SYN-EVENT-B-V1 | Current version guard |
| Courier alias | SYN-PARTNER-A | SYN-PARTNER-B | Recipient-scoped mapping |
| Invoice | SYN-INVOICE-A | SYN-INVOICE-B | Hold/retention review |
| SaaS record | SYN-CRM-A | SYN-CRM-B | Processor callback/verification |
| Backup snapshot | SYN-SNAPSHOT-V3 | SYN-SNAPSHOT-V3 | Restore reconciliation |

### 38.3. Flow 1 — ACCESS

1. A đăng nhập hợp lệ, gửi requestRef mới.
2. Verifier xác thực A và account relationship.
3. Planner tìm Account/Order/Proof/Support assets đúng scope.
4. Exporter tạo **JSON/CSV field list đúng policy**.
5. Kiểm tra nội dung PDF và loại bỏ trường belonging B/unapproved internal fields.
6. Link có quyền theo session/reverification phù hợp.
7. Test browser B tải link A: DENY.
8. Response/audit không chứa raw full export.
9. Export temp file có lifecycle và scope.
10. Record actual delivery/expiry evidence, không suy user đã đọc file.

### 38.4. Flow 2 — RECTIFY

1. A yêu cầu cập nhật contact marker A.
2. Policy xác nhận editable field và version của source.
3. Account source commit dữ liệu V4.
4. Notification/courier cache cần current mapping.
5. Một Kafka notification V3 bị delay.
6. Consumer kiểm tra current dataVersion thay vì gửi old marker.
7. Search/index projection cập nhật; vendor SaaS có ACK chờ verify.
8. Không đụng contact của B dù cùng local orderRef.
9. Audit fieldCategory/version mà không log full old/new marker.
10. Partial nếu vendor không có evidence áp hiệu lực.

### 38.5. Flow 3 — DELETE

1. A kết thúc purpose trên một nhóm contact/marketing fields.
2. Legal/retention rule xác định invoice evidence cần giữ hạn quyền.
3. Deletion plan nêu rõ primary DB, cache, index, event/derived copies, CRM/vendor và backup guard.
4. Worker xóa/cấm serving approved targets với versioned operations.
5. Một target báo timeout sau commit; retry idempotent.
6. Vendor chỉ trả 202; state không tự VERIFIED.
7. Old Kafka V1 replay bị current decision chặn/re-project.
8. Restore snapshot trước delete phải áp decision ledger trước phục vụ.
9. Privacy case trả result đúng theo verified/held/pending scope.
10. Không báo “tất cả dữ liệu bị xóa” khi còn external unknown.

### 38.6. Sơ đồ thực thi

~~~mermaid
flowchart TD
    A[Verified synthetic subject] --> B[Request type and purpose decision]
    B --> C[Authoritative subject-to-asset graph]
    C --> D[Scoped per-target plan]
    D --> E[(Primary DB)]
    D --> F[Cache and search/OCR]
    D --> G[Outbox, Kafka and DLQ]
    D --> H[CRM/courier processors]
    D --> I[Backup/restore gate]
    J[Retention and hold policy] --> B
    J --> D
    E --> K[Independent verifiers]
    F --> K
    G --> K
    H --> K
    I --> K
    K --> L[Per-target evidence ledger]
    L --> M[Truthful secure response]
~~~

### 38.7. Kết quả nghiệm thu giả định

~~~text
IDENTITY_AND_REPRESENTATIVE_VERIFICATION: VERIFIED
ACCESS_EXPORT_TENANT_SCOPE:             VERIFIED
ACCESS_SECURE_DELIVERY:                 VERIFIED
CORRECTION_SOURCE_VERSION:              VERIFIED
CORRECTION_SEARCH_REINDEX:              VERIFIED
DELETION_SOURCE_TARGET:                 VERIFIED
DELETION_REPLAY_GUARD:                  VERIFIED
INVOICE_HOLD_SCOPE:                     VERIFIED_EXCEPTION
VENDOR_CRM_DISPOSITION:                 ACK_ONLY
BACKUP_RESTORE_RECONCILIATION:           PENDING
OLD_ANALYTICS_EXPORT:                   UNKNOWN
OVERALL:                                PARTIAL
~~~

Đây là **kết quả mô phỏng**, không phải sự thật về một hệ thống có thật. Điểm quan trọng là backend có nhiều bước VERIFIED nhưng **overall vẫn PARTIAL** khi vendor/copy chưa có bằng chứng.

### 38.8. Câu hỏi thực hành

1. Vì sao một ACCESS export đúng email nhưng có record tenant B vẫn FAIL?
2. Xác minh danh tính quá mức tạo rủi ro gì?
3. Yêu cầu xóa và yêu cầu hạn chế xử lý khác nhau thế nào?
4. Tại sao hold không tự cho phép mọi purpose tiếp tục đọc record?
5. Khi nào source correction không nên sửa bản chứng cứ lịch sử?
6. Làm sao phân biệt user có nhiều account với hai người dùng chung phone?
7. Vì sao deleted=true không đủ cho 10 targets?
8. Retry sau HTTP timeout của vendor cần bảo đảm điều gì?
9. Một PDF đã xóa nhưng OCR/vector store còn cần test gì?
10. Vì sao tokenized ID có thể vẫn thuộc scope request?
11. Khi nào cần re-evaluate một representative grant?
12. Để export đúng, cần test file bytes ở những định dạng nào?
13. Source DB đã sạch nhưng vendor backup UNKNOWN thì báo thế nào?
14. Vì sao stale Kafka event có thể hồi sinh phone?
15. Deadline cần dựa trên nguồn rule nào?
16. Khi nào được ghi CLOSED_WITH_LIMITATIONS thay VERIFIED?
17. Một dashboard 100% tickets closed có thể che lấp dữ liệu nào?
18. Data subject event có nên chứa raw identity proof không?

## 39. Checklist kiểm thử Test data subject flow

- **Metadata:** MODULE/SERVICE và topic Test data subject flow được hiểu đúng.
- **Applicable rules:** Legal/contract/policy refs đã có owner, không tự bịa quyền/deadline.
- **Request types:** ACCESS/RECTIFY/DELETE/RESTRICT/OBJECT/WITHDRAW/PORTABILITY theo applicability.
- **Identity:** Verification phù hợp rủi ro, không excess collection.
- **Representative:** Quyền đại diện có scope, expiry, revocation.
- **Enumeration:** Không lộ account existence qua anonymous intake.
- **Tenant:** Actor/subject/resource mapping lấy từ trusted source.
- **Collisions:** Synthetic A/B có cùng local IDs để test.
- **Inventory:** Đủ source/derived/cache/broker/vendor/backup targets.
- **Lineage:** OCR/PDF, search, AI/vector, BI, support tickets và onward copies.
- **Purpose:** Decision theo operation và data category, không global privilege.
- **Field and row scope:** Không SELECT */full entity export mặc định.
- **Data minimization:** Intake/request attachments chỉ chứa thông tin cần.
- **Classification:** Unknown/Restricted labels và mismatch được review.
- **Access/export:** JSON/CSV/PDF file bytes, recipient ACL và link expiry.
- **Rectification:** Authorized editable fields, version, cache/vendor sync.
- **Deletion:** Per-target outcomes, no false all-deleted claims.
- **Restriction:** Purpose/action-specific enforcement, không nhầm label.
- **Objection/withdrawal:** Consent/purpose source of truth và queued jobs.
- **Portability:** Scope, machine-readable output và secure delivery nếu áp dụng.
- **Retention:** Approved holds/exceptions, partial disposition đúng.
- **Identity graph:** Multiple accounts, shared contacts, ambiguity xử lý an toàn.
- **Third parties:** Processor roles, callbacks, subprocessor copies và ACK limits.
- **Messaging:** Authenticated consumer, minimal event body, idempotency.
- **Concurrency:** Delete/correction overlap và expected version checks.
- **Replay:** Old events không hồi sinh dữ liệu đã restrict/delete.
- **Restore:** Reapply current subject decisions trước serving.
- **Audit:** Không raw ID proof, phone, exports, JWT trong logs/metrics.
- **Deadline:** Dựa vào policy và injected Clock; escalation rõ.
- **Response:** Đúng người, đúng channel, truthful partial states.
- **Evidence:** REQUESTED/APPLIED/VERIFIED/EXCEPTION/PARTIAL/UNKNOWN tách biệt.
- **Test data:** Synthetic, no production PII/credentials/live contact.
- **Negative tests:** Wrong tenant, forgery, IDOR, stale representative, old links.
- **CI:** Schema/policy/processor/SDK changes trigger regression.
- **Operational failures:** Timeout, backpressure, retry, rollback an toàn.
- **Coverage:** Missing target/unknown vendor không được mặc định PASS.
- **Incident:** Có owner, containment, restricted evidence, recovery plan.
- **Closure:** Đúng phạm vi quyền, giới hạn và residual risks được báo rõ.

## 40. Tổng kết

**Test data subject flow** là kiểm thử toàn bộ vòng đời xử lý yêu cầu liên quan đến dữ liệu của một người, không phải bài test đơn lẻ cho endpoint xóa hoặc xuất file. Hệ thống phải chứng minh **đúng chủ thể, đúng quyền và điều kiện áp dụng, đúng dữ liệu/tenant/field, đúng quyết định đối với từng target, đúng xử lý, đúng xác minh và trả lời an toàn**. Mỗi loại yêu cầu có kết quả khác nhau: access, correction, deletion, restriction, objection, withdrawal và portability không thể gộp thành một API “manage personal data”.

Quy trình phù hợp là **approved rights/policy và data classification → identity/representation verification tối thiểu → subject resolution và asset/lineage discovery → per-field/record/purpose/retention decision → versioned execution theo từng target → independent verification gồm processors và copies → secure truthful response → minimal audit/monitoring → lifecycle reconciliation khi retry/replay/restore**. Hệ thống kiểm thử nên dùng **fixtures synthetic đa tenant có collisions**, kiểm tra các nhánh thành công lẫn lỗi, concurrency, hold, correction và external dependencies.

Một yêu cầu được tiếp nhận, một worker chạy xong, một callback vendor trả HTTP 202 hay một bảng nguồn không còn row **không tự chứng minh flow đã hoàn tất trên mọi hệ thống**. Khi target chưa rõ, vendor chỉ ACK, backup restore chưa reconcile hoặc data copy chưa xác minh, kết quả cần được ghi **PENDING, PARTIAL hoặc UNKNOWN** có owner và bằng chứng thay vì tuyên bố hoàn thành tuyệt đối. Đây là nền tảng để việc phân loại, giảm thu thập, masking, quyền truy cập, retention và deletion hoạt động nhất quán trong toàn bộ vòng đời dữ liệu.







