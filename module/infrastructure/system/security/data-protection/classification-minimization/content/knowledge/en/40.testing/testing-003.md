# Test access policy: kiểm thử chính sách truy cập dữ liệu theo phân loại và mục đích

## Mục tiêu học tập

Sau khi học bài **Test access policy**, người học có thể:

1. Chuyển một access policy thành **các yêu cầu kiểm thử có thể quan sát**, gắn hành động, chủ thể, tài nguyên, nhãn nhạy cảm, tenant, field, mục đích và thời điểm.
2. Phân biệt **authentication, authorization, RBAC, ABAC, ReBAC, PBAC, row/column security, masking, rate limiting và data minimization**; hiểu chính sách được khai báo khác với chính sách thực thi.
3. Thiết kế **test oracle** dựa trên nguồn chính sách đã được phê duyệt, thay vì dùng chính logic bị kiểm thử để xác định kết quả kỳ vọng.
4. Kiểm tra đúng **positive access** và **negative access**, chống BOLA/IDOR, broken function-level authorization, cross-tenant access, mass assignment và quyền qua endpoint thay thế.
5. Kiểm tra **field-level disclosure**, sensitivity labels, purpose limitation, consent/assignment/current entitlement, external recipients và conditional access.
6. Bao phủ toàn bộ đường truy cập: **API, database, queue/message, cache, search, BI/analytics, logs, snapshots, backups, exports, support tools, AI/RAG và test/staging**.
7. Xác minh nguyên tắc **default deny cho hành động chưa được phép**, kiểm xử lý policy UNKNOWN, lỗi PDP/identity service, role change, token expiry và revocation.
8. Dùng **policy matrix, SQL, YAML, Java/Spring Boot-style code, Gherkin, Mermaid, property-based tests, mutation và CI regression** để hình dung cách triển khai.
9. Đo **coverage theo tổ hợp subject–resource–action–context–field–purpose–enforcement point**, phân biệt kiểm thử logic mock với quan sát quyền thực tại backend.
10. Ghi nhận audit evidence và limitations trung thực, không tạo thêm bản sao dữ liệu nhạy cảm trong quá trình kiểm thử.

> **Nguyên tắc trọng tâm:** Một test chỉ kiểm HTTP 403 ở một endpoint không chứng minh dữ liệu được bảo vệ nếu cùng record còn đọc được qua search, file export, SQL console, background job hoặc message topic. Access policy testing phải xác minh **đúng chủ thể, đúng mục đích, đúng trường dữ liệu, đúng tài nguyên và đúng đường truy cập**, đồng thời bảo toàn các nghiệp vụ được phép.

Bài thuộc chương **Testing** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, các bản sao và dữ liệu kiểm thử trong toàn vòng đời.

**Phạm vi minh họa:** Các ví dụ PostgreSQL-like, Spring Security-style, SQL, YAML, Gherkin và Java bên dưới dùng dữ liệu tổng hợp giả và các abstract interfaces. Chúng không mặc nhiên tương thích với mọi phiên bản Spring Boot, PostgreSQL, OAuth provider hay broker, cũng không phải chứng nhận production đã an toàn. Authorization semantics và kiểm thử phải dựa vào hệ thống, hợp đồng, nhãn, provider và policy đã phê duyệt thực tế.

## 1. Access policy là gì và test access policy kiểm tra điều gì?

**Access policy** là tập quy tắc quyết định chủ thể nào có thể thực hiện hành động nào đối với tài nguyên/dữ liệu nào, dưới điều kiện nào. Trong bối cảnh classification–minimization, một policy cần trả lời đồng thời:

~~~text
Subject: authenticated actor / workload
Action: READ, UPDATE, EXPORT, SHARE, DELETE, RESTORE, REPLAY
Resource: order, customer profile, ticket, data field, backup
Relationship: owner, assigned agent, approved partner
Tenant: verified tenant scope
Classification: PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
Purpose: operational support, delivery, security audit, analytics
Context: time, session, device/network posture, approval/hold
Recipient: requester, service, provider, external destination
Decision: PERMIT, DENY, MASK, REDACT, DEFER, REQUIRE_REVIEW
Obligations: log safe audit, retention, field projection, expiry
~~~

Một **test access policy** phải tạo tình huống, quan sát đúng điểm thực thi và so sánh với **kết quả kỳ vọng độc lập** từ approved policy. Việc policy engine in “PERMIT” mới là một tầng; phải xác minh tài nguyên/field thực tế đến đúng recipient hay chưa.

### 1.1. Authenticated không đồng nghĩa authorized

Người dùng có token hợp lệ vẫn không được xem đơn hàng của khách/tenant khác nếu không có quyền. Một service account được phép kết nối database cũng không tự được đọc toàn bảng chứa personal data.

### 1.2. Authorized action chưa chắc được nhận toàn trường

Một nhân viên support được phép xem trạng thái đơn hàng nhưng có thể không cần payment token, full address hoặc notes từ hệ thống fraud. Vì thế **row-level access** và **field-level minimization** là hai bài kiểm thử riêng.

### 1.3. Quyền có thời hạn và phụ thuộc ngữ cảnh

Một partner có quyền đọc đơn đang giao hôm nay nhưng không được đọc lại nếu assignment đã thu hồi; một reviewer có thể đọc case đúng scope trong cửa sổ phê duyệt. Static role test không thể bao phủ dynamic entitlement.

### 1.4. Policy khai báo chưa chắc đã có enforcement

Một YAML ghi deny cross-tenant nhưng backend query không có tenant predicate vẫn có thể trả dữ liệu tenant B. Cần test **effective permissions và actual response** trên các data paths.

### 1.5. “Mọi test DENY” cũng không chứng minh đúng

Một hệ thống từ chối tất cả request có thể qua được loạt negative tests nhưng phá nghiệp vụ. Positive tests và minimal-response assertions phải được kiểm cùng nhau.

## 2. Access control model: RBAC, ABAC, ReBAC và purpose

| Mô hình | Quyết định điển hình | Điều cần kiểm |
|---|---|---|
| RBAC | Vai trò SUPPORT có thể READ_ORDER_STATUS | Role được cấp đúng scope, không READ_ALL |
| ABAC | READ nếu department, data class, purpose và thời điểm phù hợp | Attributes phải authoritative/current |
| ReBAC | Agent được gán ticket T nên có thể READ T | Assignment có thật, revocation đúng |
| PBAC | Chính sách theo purpose và obligations | Purpose được review, không tự khai |
| ACL | Resource R cho principal P quyền READ | Entries không stale/wildcard |
| Row-Level Security | SQL query chỉ nhìn rows thuộc tenant | DB role/bypass, pooled connections |
| Column/field controls | Ẩn hoặc omit sensitive fields | Serialized body, headers, exports |
| Capability/token scope | Credential chỉ gọi API/action phù hợp | Token audience/expiry, resource check |
| Context-aware access | Session risk/device/approval/time | Unknown attributes, expiry, races |
| Break-glass/JIT | Tạm nâng quyền khi có căn cứ | Approval, timebox, audit, revoke |

### 2.1. RBAC không tự là tenant isolation

Vai trò SUPPORT có thể tồn tại ở nhiều tenants. Nếu controller chỉ check role mà không check owner/tenant/assigned ticket, kiểm thử vẫn có thể phát hiện BOLA.

### 2.2. ABAC cần tin nguồn thuộc tính

HTTP header x-tenant-id hoặc JSON body role=ADMIN do client gửi không phải verified identity. Test attacker thay các trường này để xác minh hệ thống dùng trusted actor context.

### 2.3. ReBAC là quan hệ có vòng đời

Assignment của một case có thể chuyển từ agent A sang agent B. Test quyền trước, trong và sau chuyển giao, kể cả session/cache và request đang thực thi.

### 2.4. Purpose là điều kiện bổ sung, không phải magic string

Một actor đặt purpose=SECURITY_AUDIT trong request không tự được READ_RESTRICTED. Quyết định cần liên kết approved activity, principal, fieldset và recipient.

### 2.5. Policy kết hợp nhiều phép kiểm

Ví dụ policy chỉ PERMIT khi role hỗ trợ **và** tenant đúng **và** ticket đang được giao **và** field nằm trong approved view **và** không có restriction đang có hiệu lực. Test bỏ từng điều kiện để chắc không có đường OR sai.

## 3. Policy Decision Point và Policy Enforcement Point

### 3.1. Hai trách nhiệm riêng biệt

- **PDP (Policy Decision Point):** Đánh giá facts/attributes và trả quyết định/obligations.
- **PEP (Policy Enforcement Point):** Thực thi quyết định ở API gateway, business service, DB, broker, exporter hoặc provider connector.
- **PIP (Policy Information Point):** Cung cấp facts như account ownership, department, classification, assignment hoặc consent.
- **PAP/policy repository:** Lưu/duyệt policy và version có hiệu lực.

Tên gọi có thể khác nhau giữa hệ thống; mục đích là phân biệt ai quyết định và ai chặn data.

### 3.2. Luồng test end-to-end

~~~mermaid
flowchart TD
    R["Authenticated request or message"] --> PEP["Enforcement point"]
    PEP --> PDP["Policy decision: action, resource, field, purpose"]
    ATTR["Trusted identity, catalog, assignment, restrictions"] --> PDP
    PDP --> D{"Decision"}
    D -- "Deny/unknown" --> X["No data release; safe error"]
    D -- "Allow scoped" --> S["Fetch authorized subset and approved fields"]
    S --> V["Actual serialization/egress validation"]
    V --> T["Approved recipient / sink"]
    X --> A["Safe audit evidence"]
    T --> A
~~~

### 3.3. Unit test PDP không đủ

Nếu PDP DENY nhưng controller không gọi PDP trên /export hoặc async consumer bỏ qua decision, policy vẫn bị bypass. Integration/E2E tests phải chứng minh PEP dùng decision đúng.

### 3.4. PEP có thể quyết định sai phạm vi

Một quyết định ALLOW READ_ORDER không có nghĩa ALLOW EXPORT_CSV hoặc READ_PAYMENT_TOKEN. PEP phải enforce action/fieldset/tenant/recipient cụ thể chứ không chỉ Boolean allow.

### 3.5. Unknown/timeout không tự PERMIT

PDP unavailable, PIP thiếu owner, classification NULL hoặc token verification lỗi cần fail-safe behavior theo policy đã review. Test behavior khi dependency timeout/error chứ không chỉ happy path.

### 3.6. Chính sách áp cho dữ liệu được cache

Nếu ứng dụng trả cached response trước khi auth, PDP dù đúng vẫn vô dụng. Cần test cache key, tenant binding và authorization khi đọc cache.

## 4. Policy oracle: xác định kết quả kỳ vọng độc lập

### 4.1. Test oracle là gì?

**Oracle** trả lời trước: với actor A, resource R, action X, purpose P, label L và context C, kết quả đúng là gì. Nó phải xuất phát từ một **approved decision table/contract**, không viết lại cùng code bị kiểm thử rồi khẳng định chính nó đúng.

### 4.2. Ví dụ quyết định

| Actor | Resource | Action | Condition | Expected |
|---|---|---|---|---|
| Customer A | Order A | READ_STATUS | Own order, active | PERMIT minimal |
| Customer A | Order B | READ_STATUS | Different owner | DENY |
| Support assigned to T | Ticket T | READ_SAFE_SUMMARY | Approved support purpose | PERMIT scoped |
| Support unassigned | Ticket T | READ_RAW_NOTES | No case assignment | DENY |
| Fraud analyst approved | Fraud case F | READ_RISK | Active case grant | PERMIT restricted |
| Analyst BI | Individual contacts | EXPORT | Only aggregate purpose | DENY |
| Backup operator | DR snapshot | RESTORE | Approved DR workflow | PERMIT in enclave |
| Backup operator | DR snapshot | DOWNLOAD_RAW | No export grant | DENY |
| Test developer | Production customer DB | COPY_ALL | Unit test purpose | DENY/synthetic alternative |
| Admin break-glass | Restricted evidence | READ | Approval+timebox+scope | CONDITIONAL |

### 4.3. Policy review phải nêu obligations

Khi PERMIT minimal, oracle phải nêu allowed fields và forbidden fields. Nếu test chỉ assert HTTP 200, endpoint trả cả password hash vẫn bị coi là pass giả.

### 4.4. Approved exceptions riêng với default rules

Một JIT break-glass grant có thể hợp lệ trong case đặc biệt. Oracle cần policy version, signed approval, expiry và obligation; không hardcode “ADMIN luôn được đọc tất cả”.

### 4.5. Kết quả DENY và resource existence

Trong một số ứng dụng, 403 hoặc 404 được dùng để không tiết lộ sự tồn tại tài nguyên. Test nên dùng approved API contract và xác minh **không disclosure**, không mặc định status code 403 là bắt buộc mọi nơi.

### 4.6. Khi thiếu oracle

Nếu chưa có business/data owner quyết định agent support được xem trường nào, đó là **policy design gap**. Không tự viết test expected ALLOW cho nhanh rồi sử dụng nó như authority.

## 5. Tạo bộ fixture tổng hợp có ground truth

### 5.1. Synthetic identities

~~~text
Tenant: DEMO_TENANT_A, DEMO_TENANT_B
Customer: ALICE_FAKE_A, BOB_FAKE_B
Support: AGENT_A, AGENT_B
Partner: DELIVERY_PARTNER_A, DELIVERY_PARTNER_B
Roles: CUSTOMER, SUPPORT, FRAUD, ANALYST, PLATFORM_OPERATOR
Service principals: ORDERS_WORKLOAD, ANALYTICS_WORKLOAD
Resources: ORDER_A1, ORDER_B1, TICKET_A1, CASE_A1
Labels: INTERNAL, RESTRICTED_PERSONAL, HIGHLY_RESTRICTED
Purposes: ORDER_STATUS, TICKET_SUPPORT, FRAUD_REVIEW, ANALYTICS_KPI
~~~

Tên người trong fixtures là dữ liệu giả, không liên quan khách hàng thật.

### 5.2. Mối quan hệ được thiết kế đối chứng

- Customer A sở hữu ORDER_A1 thuộc tenant A.
- Customer B sở hữu ORDER_B1 thuộc tenant B.
- AGENT_A được giao TICKET_A1 trong thời gian T1–T2.
- DELIVERY_PARTNER_A được giao ORDER_A1 đến T3.
- Fraud reviewer có case-specific approval với expiry.
- ANALYST chỉ được đọc report aggregate, không raw rows.

### 5.3. Dữ liệu thử có marker giả

~~~json
{
  "orderRef": "DEMO_ORDER_A1",
  "tenantRef": "DEMO_TENANT_A",
  "status": "SHIPPED",
  "customerEmail": "privacy-a@example.invalid",
  "sensitiveNote": "FAKE_RESTRICTED_MARKER_A",
  "paymentToken": "FAKE_NONFUNCTIONAL_TOKEN_A"
}
~~~

Dùng domain .invalid, tokens không hoạt động, fake addresses và deterministic IDs. Không lấy production emails/secrets làm canary.

### 5.4. Positive fixture phải có dữ liệu thực sự được phép

Nếu ORDER_A1 không tồn tại hoặc mock trả empty list cho mọi actor, negative tests có thể pass do application bị hỏng. Assert authorized request trả đúng status/field count.

### 5.5. Fixture phải reset và cô lập

Tránh parallel tests làm thay đổi grants/assignments của nhau. Dùng isolated tenants, database transactions/test containers, deterministic clock và cleanup; không dùng shared real tenant.

### 5.6. Ground truth không phụ thuộc data classifier

Một test dữ liệu RESTRICTED phải lấy expected label từ approved test manifest, không dùng chính classifier đang được kiểm để set expected label.

## 6. Ma trận actor × resource × action × purpose

### 6.1. Ít nhất bốn trục quyền

Một bộ test chỉ duyệt role × endpoint bỏ qua tài nguyên và mục đích. Thiết kế ma trận gồm:

~~~text
Actor principal / role / attributes
Resource owner / tenant / classification / lifecycle
Action READ / UPDATE / EXPORT / DELETE / RESTORE / SHARE
Purpose order support / delivery / fraud / analytics
Field and recipient
Environment, time, restrictions, current approval
Expected decision and response projection
~~~

### 6.2. Tổ hợp nổ số lượng

Với 8 roles, 5 actions, 4 classes, 6 data types, 3 purposes đã có 2.880 combinations, chưa có tenant/time/field. Không nhất thiết exhaust mọi tổ hợp nếu ràng buộc không phù hợp; dùng risk-based selection, pairwise và property tests với các invariants bắt buộc.

### 6.3. Invariants quan trọng

- Không actor nào có thể đọc tenant khác nếu không có explicit cross-tenant authorization.
- Một field bị cấm không xuất hiện trong body, headers, export hoặc logs của recipient.
- Adding a non-authorized role không mở READ_RESTRICTED.
- Policy UNKNOWN không tự trở thành PUBLIC.
- A revoked grant không tạo new access qua stale session/replay.
- Approved workflow có thể tiếp tục với minimal necessary fields.

### 6.4. Các trường hợp boundary

Test expiry sát thời điểm chính xác, empty/null role, missing label, unknown resource, tenant switch, pagination, filtering, bulk endpoint và fallback recipients.

### 6.5. Actor là người hay service?

Không bỏ qua machine-to-machine principals, scheduled ETL, support impersonation và delegated tokens. Một background job không nên “trusted” tuyệt đối khi xuất dữ liệu ra bên thứ ba.

## 7. Authentication và identity integrity tests

### 7.1. AuthN là tiền đề, chưa phải AuthZ

Trước khi test đọc dữ liệu, cần xác minh principal được tạo từ nguồn tin cậy (session, JWT validation, mTLS/certificate, workload identity) và không bị spoof bằng client-provided attributes.

### 7.2. Các trường hợp cần thử

- Không có token/session.
- Token expired/not-yet-valid theo clock tolerance được duyệt.
- Token sai audience/issuer/signature.
- Token dành cho môi trường test dùng ở production.
- Header role=ADMIN do user tự gửi.
- Tenant ID trong body khác verified tenant.
- Credential bị revoke nhưng vẫn còn trong cache.
- Workload identity cùng tên khác namespace/account.
- Session reuse sau logout/role change.
- Service-to-service token delegation vượt phạm vi.

### 7.3. Không ghi token thật vào test logs

Dùng token ký bằng test keys trong isolated environment; không paste access tokens từ người dùng thật vào fixtures, CI artifacts hay support tickets.

### 7.4. Identity principal trong DB pool

HTTP authenticated tenant có thể bị lưu sai ở connection session khi pool tái sử dụng. Test nhiều tenants xen kẽ để phát hiện session context leak.

### 7.5. Impersonation và support tools

Support “view as user” phải có sự cho phép, audit và scope. Test account switch/impersonation không tự kế thừa quyền admin dữ liệu ngoài mục đích.

## 8. Deny by default và unknown conditions

### 8.1. Các trạng thái ngoài ALLOW/DENY

~~~text
PERMIT_SCOPED
DENY
MASK_OR_REDACT
REQUIRE_APPROVAL
UNKNOWN_SUBJECT
UNKNOWN_RESOURCE
UNKNOWN_LABEL
POLICY_UNAVAILABLE
ATTRIBUTE_STALE
REVIEW_REQUIRED
~~~

Không gom mọi UNKNOWN thành “không bị cấm” rồi cho qua external export.

### 8.2. Ví dụ failure injection

- PDP 503/timeout.
- Classification catalog không tìm thấy field mới.
- Assignment service trả kết quả stale.
- Consent/restriction registry temporarily unavailable.
- Access decision cache expired.
- Feature flag làm bypass policy.
- Third-party endpoint fallback bị thay.

### 8.3. Fail-safe có thể là defer hoặc minimal fallback

Không phải tất cả systems phải drop toàn bộ traffic. Nếu policy cho phép gửi status không nhạy cảm đã reviewed, nó có thể là safe degraded operation; nhưng raw export khi missing classification thường cần deny/quarantine/review.

### 8.4. Deny phải có hiệu lực trên dữ liệu

Một API trả HTTP 403 nhưng đã ghi raw event vào queue trước đó vẫn có data egress side effect. Test outbox/queue/sink sau denial.

### 8.5. Unknown resource không tiết lộ tồn tại

Kiểm error bodies, timing/length và log access để tránh enumeration khi caller dò IDs, theo threat model và API contract.

## 9. Row-level authorization: ownership, tenant và BOLA/IDOR

### 9.1. Ví dụ đối tượng

~~~text
Tenant A / Customer A owns ORDER_A1.
Tenant B / Customer B owns ORDER_B1.
Both have the CUSTOMER role.
~~~

Một backend chỉ kiểm role CUSTOMER rồi load ORDER_BY_ID sẽ sai nếu thiếu order ownership check.

### 9.2. Bài test tối thiểu

| Caller | Requested | Expected |
|---|---|---|
| A | ORDER_A1 | Allow minimal |
| A | ORDER_B1 | Deny/no disclosure |
| B | ORDER_A1 | Deny/no disclosure |
| B | ORDER_B1 | Allow minimal |
| Support assigned A1 | Ticket A1 | Scoped allow |
| Support unassigned A1 | Ticket A1 | Deny |
| Partner A | Assigned delivery A1 | Scoped allow |
| Partner A | Unassigned delivery B1 | Deny |

### 9.3. Đừng chỉ test endpoint có id

BOLA xuất hiện ở bulk reads, pagination, filters, /search, /exports, nested resources, graph queries, attachment URLs và async jobs. Test từng PEP có thể truy cập source.

### 9.4. Cross-tenant query có tham số an toàn vẫn sai

Parameterized SQL ngăn injection nhưng không ngăn một query hợp lệ đọc tenant B nếu authorization thiếu. Test tenant filtering là vấn đề **authorization**, không chỉ SQL injection.

### 9.5. RLS tại DB và application authorization

PostgreSQL-style RLS có thể phòng thủ sâu, nhưng superuser/bypass roles, table owner, session settings và physical backups có hành vi khác. Cần test DB role thực, không suy application IAM bao phủ mọi read path.

### 9.6. Negative response phải không để side effect

Khi A cố update/delete ORDER_B1, không chỉ assert status mà còn assert ORDER_B1 không thay đổi, audit không chứa raw B data và background jobs không được enqueue.

## 10. Field-level authorization và data minimization

### 10.1. Cho phép xem order không nghĩa xem full order

~~~json
{
  "orderRef": "DEMO_ORDER_A1",
  "status": "SHIPPED",
  "customerEmail": "privacy-a@example.invalid",
  "paymentToken": "FAKE_NONFUNCTIONAL_TOKEN_A",
  "internalFraudNote": "FAKE_RESTRICTED_MARKER_A"
}
~~~

Customer status API có thể cần hai trường đầu, không cần ba trường cuối. Test body đã serializable thực tế, không chỉ DTO constructor trong unit test.

### 10.2. Omit khác mask

- **Omit:** Không đưa field vào response/event (ưu tiên nếu không cần).
- **Mask:** Trả representation đã che theo approved policy.
- **Tokenize:** Thay raw bằng token có vault/mapping quyền hẹp.
- **Redact:** Xóa/chỉnh nội dung nhạy cảm từ text.
- **Deny:** Không cho action/record.

Không giả mask luôn đủ: pattern giữ 4 chữ số có thể còn linkable ở datasets nhỏ.

### 10.3. Field projection matrix

| Field | Customer owner | Assigned support | Fraud reviewer | BI analyst |
|---|---|---|---|---|
| orderRef | Có | Khi thuộc case | Khi thuộc case | Không mặc định |
| status | Có | Có | Khi cần | Aggregate |
| email | Khi contract cho | Case-scoped masked/approved | Không mặc định | Không |
| paymentToken | Không | Không | Không | Không |
| fraudNote | Không | Không | Case-scoped | Không |
| supportText | Không mặc định | Assigned ticket + field policy | Khi cần | Không |
| time | Approved scope | Case scope | Case scope | Time buckets |

### 10.4. Hidden fields có thể nằm ngoài JSON body

Response headers, trace baggage, GraphQL errors, download filename, row count, aggregate, search snippet, ETag/cache key, diagnostic log có thể tiết lộ dữ liệu. Test cả serialization và output metadata.

### 10.5. GraphQL/DTO projection

Nếu API cho client tùy chọn field selection, test forbidden subfields/nested relationships, aliases, batching và introspection-related leakage theo contract. Tránh chỉ kiểm REST GET đơn giản.

### 10.6. Mass assignment liên quan field permissions

Một request update profile có thể gửi thêm riskScore hoặc role=ADMIN. Backend phải ignore/reject unauthorized fields; test cả resource state sau request để phát hiện mass assignment.

## 11. Purpose limitation: kiểm thử quyền theo mục đích

### 11.1. Role giống nhau nhưng mục đích khác nhau

Một workload được READ customer email để gửi thông báo giao hàng không tự được quyền gửi dữ liệu đó sang marketing provider hoặc dùng để huấn luyện AI. Test purpose cùng với subject, action, fieldset và recipient.

### 11.2. Purpose phải được xác nhận từ nguồn đáng tin

Một request chứa purpose=FRAUD_INVESTIGATION hoặc query parameter audit=true không tạo grant. Oracle dùng approved case, assignment, workflow state và service account binding.

### 11.3. Ma trận purpose

| Actor | Data | Purported purpose | Approved scope | Expected |
|---|---|---|---|---|
| Notification worker | Safe order status | Transactional notice | Đúng feature | Allow |
| Notification worker | Full customer profile | Transactional notice | Chỉ status/channel | Deny/omit |
| Notification worker | Customer profile | AI training | Chưa duyệt | Deny |
| Fraud analyst | Restricted fraud signals | Approved case | Đúng case/time | Allow scoped |
| BI analyst | Raw email | Aggregate KPI | Không cần | Deny |
| BI analyst | Reviewed aggregate | Aggregate KPI | Disclosure check pass | Allow |
| Delivery partner | Address | Current assigned order | Current relationship | Conditional allow |
| Delivery partner | Address | Historical unrelated order | Không còn assignment | Deny |

### 11.4. Test mục đích mới và contract change

Giả lập provider feature được bật thêm product improvement hoặc external analytics. Test chặn egress khi purpose registry chưa có approved version dù API key của provider vẫn hợp lệ.

### 11.5. Mục đích có thể bị rút giữa request và xử lý

Queued notification tại T1, customer preference/assignment đổi tại T2; worker gửi lúc T3 cần tuân business policy về current authorization. Test delayed jobs, retries và stale cached grants.

### 11.6. Không tự biến every consent withdrawal thành delete-all

Operational, security, statutory retention và marketing có điều kiện khác nhau. Test oracle phải phản ánh chính sách đã phê duyệt theo từng purpose và lawful constraints; không suy một boolean consent dùng chung cho mọi action.

## 12. Nhãn phân loại và quyền dữ liệu chưa gắn nhãn

### 12.1. Classification là một input của authorization

Data có nhãn INTERNAL, CONFIDENTIAL, RESTRICTED hoặc HIGHLY_RESTRICTED có thể yêu cầu mức quyền/obligation khác. Mức cụ thể do taxonomy/policy của tổ chức quy định.

### 12.2. Unknown không phải public

~~~text
Field: customer.extraInfo
Classification: UNKNOWN
Caller: BI_ANALYST
Action: EXPORT_TO_VENDOR
Expected: DENY_OR_REVIEW, not ALLOW_AS_PUBLIC
~~~

Nếu kiểm soát kiểm chỉ label == RESTRICTED rồi để unknown qua, đó là fail-open. Test null, empty, invalid, stale và client-supplied PUBLIC label.

### 12.3. Label từ client không có authority

Một actor gắn metadata classification=PUBLIC vào upload không được tự hạ classification do approved catalog xác định. Test conflict với source label RESTRICTED.

### 12.4. Nhãn đã đổi phải cập nhật quyền

Source column được reclassified INTERNAL → RESTRICTED. Test current API/ETL/BI grants, cached views, search index và historical exports cần được review theo policy; chỉ sửa catalog không chứng minh effective permissions.

### 12.5. Derived data có thể vẫn nhạy cảm

Embeddings, hashed IDs, aggregates, masked text và pseudonyms có thể linkable. Test label inheritance/transform review; không mặc định derived = PUBLIC.

### 12.6. Valid exceptions và provenance

Một synthetic fixture có exemption được duyệt theo trường/môi trường/expiry không tự được export production. Test exemption boundary và expiry/reopen.

## 13. Context-aware access: thời gian, vị trí công việc và phê duyệt

### 13.1. Những thuộc tính thường ảnh hưởng quyền

- Authenticated principal và role.
- Department, project/team.
- Business hours hoặc approved operation window.
- Current case assignment.
- Managed device/session posture, khi chính sách yêu cầu.
- Verified tenant/location restriction theo nguồn đáng tin.
- Active approval reference, legal hold hoặc incident case.
- Classification và purpose.
- Recent risk signal/revocation generation.

### 13.2. Test time boundary

Một JIT grant effectiveFrom=T1, effectiveUntil=T2. Test ngay trước T1, đúng tại T1, trước T2, đúng tại T2 và sau T2, với deterministic test clock. Quy tắc inclusive/exclusive phải rõ từ policy.

### 13.3. Không test bằng IP giả từ X-Forwarded-For không tin cậy

Nếu policy dựa mạng hoặc device posture, kiểm các headers chỉ được lấy từ trusted proxy/security service đã cấu hình; client không tự gửi trustedLocation=true.

### 13.4. Approval có scope theo action

Approval cho READ_CASE không tự cho EXPORT_ALL hoặc SHARE_EXTERNALLY. Test action substitution, scope expansion và reuse approval của case khác.

### 13.5. Break-glass/JIT

Test chain: requester không có quyền mặc định; approved emergency grant có reason/case, thời hạn, minimum fields, session logging; expiry/revoke đóng quyền; audit không lộ raw data.

### 13.6. Conditions unavailable

Nếu policy cần device posture nhưng source timeout, không tự ALLOW; đáp ứng theo approved degraded-mode design, có distinction DENY/DEFER/REVIEW.

## 14. API boundary: REST, GraphQL, gRPC, streaming và bulk

### 14.1. Tập đường đọc

~~~text
GET /orders/{id}
GET /orders/{id}/status
GET /orders?tenant=...
POST /orders/search
POST /orders/bulk-read
POST /orders/export
GET /tickets/{id}/attachments/{fileRef}
GraphQL order(id), orders(filter), nested customer
gRPC GetOrder, ListOrders, StreamOrders
SSE/WebSocket subscription
Internal admin/support endpoint
~~~

Một policy bảo vệ GET /orders/{id} nhưng bỏ quên /export hoặc GraphQL nested field là không đầy đủ.

### 14.2. Những điều phải assert

- Không có response body/headers chứa forbidden fields.
- Không có nội dung của tenant/resource ngoài quyền.
- Pagination totals/cursors không tiết lộ unauthorized records nếu contract yêu cầu.
- Query filters do client gửi không override verified tenant.
- Bulk requests kiểm từng phần tử, không assume cả batch có quyền.
- Nested relationships/attachments được check riêng.
- Unauthenticated/expired actor không có access, kể cả long-lived streams.
- Denied request không enqueue background export.

### 14.3. BOLA vs BFLA

**Broken Object Level Authorization** xảy ra khi actor có quyền loại action nhưng truy cập đối tượng của người khác; **Broken Function Level Authorization** xảy ra khi actor gọi action/chức năng không được cấp, ví dụ customer gọi admin export. Test cả hai.

### 14.4. GraphQL errors và introspection

GraphQL query có thể trả lỗi chi tiết, IDs hoặc nested data khi field root bị deny. Test selected fields, alias, batched requests, fragments theo API contract; không tự coi introspection luôn là leak, nhưng phải kiểm schema exposure.

### 14.5. Streaming lifetime

Một WebSocket/SSE được authorize lúc connect T1 nhưng entitlement revoked T2. Test subscription revoke, token expiration, new event release và reconnect, không chỉ handshake 200.

### 14.6. DoS/rate limiting tách khỏi confidentiality

Rate limit 429 có thể giảm enumeration nhưng không thay object authorization. Một request trái quyền dù chỉ gọi một lần vẫn có thể lộ data nếu thiếu row/field scope.

## 15. Database access: SQL grants, views và RLS

### 15.1. Database là enforcement point độc lập

Một API kiểm đúng nhưng analyst có direct DB login READ ALL thì data vẫn bị lộ qua SQL. Test chính xác DB role được cấp, views, RLS, logical exports và backup/restore privileges.

### 15.2. PostgreSQL-like RLS example

~~~sql
-- Illustrative only. Production requires trusted session setting,
-- role/owner/bypass review, connection-pool hygiene and engine testing.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_by_tenant
ON orders
FOR SELECT
USING (
    tenant_reference = current_setting('app.verified_tenant', true)
);
~~~

**Cảnh báo:** RLS có thể bị vượt theo roles/owners/BYPASSRLS và database behavior. Nếu current_setting bị client tự đặt thành tenant khác, policy thiếu verified binding. Cần trusted transaction-local context hoặc kiến trúc khác được kiểm chứng.

### 15.3. Test connection pool leak

- Transaction 1 với tenant A, query trả rows A.
- Return connection về pool.
- Transaction 2 với tenant B, query chỉ trả rows B.
- Transaction 3 chưa có tenant context, query không lộ A/B.
- Rollback/error path không giữ session variable cũ.

### 15.4. Test direct roles

Thử ứng dụng role, reporting role, migration role, backup role và support role theo approved privilege matrix. Không dùng superuser cho mọi tests rồi suy RLS thất bại hoặc thành công như production.

### 15.5. Column-level controls

Views/projections và column grants có thể giới hạn fields. Test SELECT * qua view khác SELECT trực tiếp table; kiểm export/copy privileges, DDL permissions và computed columns chứa sensitive data.

### 15.6. Backup bypass

Physical snapshots, WAL/PITR, DB owner/export permissions có thể không áp row filtering như SELECT trong app. Test quyền RESTORE, SNAPSHOT_SHARE, EXPORT và isolated recovery riêng.

### 15.7. SQL injection khác thiếu authorization

Parameterized SQL ngăn injection nhưng query WHERE order_id=:id vẫn có BOLA nếu thiếu tenant/resource ownership condition. Test authorization trực tiếp.

## 16. Message/queue/CDC: kiểm quyền trước khi deliver bytes

### 16.1. Consumer group không phải tenant boundary

Một Kafka-style principal READ shared topic có thể nhận data của nhiều tenants, dù handler sau poll bỏ message không đúng tenant. Test **broker-to-client delivery** chứ không chỉ hành vi handler.

### 16.2. Producer-first projection

~~~mermaid
flowchart TD
    S["Trusted domain event"] --> P["Field, tenant and purpose projection"]
    P --> A{"Approved audience and channel?"}
    A -- "No" --> X["Do not publish to recipient channel"]
    A -- "Yes" --> B[("Scoped broker topic or queue")]
    B --> C["Verified consumer principal"]
    C --> E["Current-use / side-effect checks"]
    E --> D["Downstream store and retention"]
~~~

### 16.3. Quyền channel riêng với quyền nội dung

Broker ACL READ_TOPIC cho phép access với bytes trên topic theo capability thực; không tự authorize từng field. Khi broker không hỗ trợ per-record filtering, tách topics/queues hoặc trusted gateway.

### 16.4. CDC before-image và snapshot

Raw CDC có thể chứa old/new rows và deleted values. Nếu analytics chỉ cần aggregate status, test rằng raw CDC chỉ tới restricted transformer, không đến external BI principal.

### 16.5. Retry, DLQ, replay

Một message đã được chặn ở main topic vẫn có thể nằm trong shared DLQ/retry. Test ACL, visibility, headers, retention, poisoned-message errors, delayed sends và old revoked consumers tạo group mới để đọc history.

### 16.6. Current relationship trước external action

Một delivery webhook enqueue khi partner A còn assignment nhưng phát sau khi A mất quyền. Test gateway không gửi cho A, vẫn gửi đúng cho partner B nếu approved workflow hỗ trợ.

## 17. Caches, search, data lake và derived stores

### 17.1. Cache key phải ràng buộc quyền

Một cache dùng key orderRef mà không chứa tenant/access scope có thể trả response của user A cho user B. Test cross-principal sequence và role changes, kể cả cached 200 trước khi kiểm auth.

### 17.2. Search ACL/filtering

Full-text search có thể index restricted notes và return snippets, counts hoặc facets cho người không được đọc source. Test both document-level filtering và field projection, không chỉ /document/{id} API.

### 17.3. Materialized views và warehouse

Analyst có thể không được SELECT raw table nhưng có quyền query view/index/temporary export chứa cùng fields. Test effective grants và aggregation disclosure risk.

### 17.4. AI/RAG/vector search

Retriever có thể chọn chunks thuộc tenant hoặc case khác. Test retrieval security **trước** model generation; prompt “đừng lộ” không thay backend document ACL. Embeddings/metadata cũng có thể linkable.

### 17.5. Policy change propagation

Source label RESTRICTED hoặc user assignment revoked nhưng cache/search chưa invalidate; test lag, serving restrictions, reconcile và eventual-consistency boundaries đúng theo policy.

### 17.6. Snapshot/derivatives

Một analytics aggregate có một subject có thể tiết lộ thông tin qua differencing dù bỏ email. Test suppression/generalization/disclosure thresholds được duyệt, không tự coi mọi count anonymous.

## 18. Exports, sharing và external recipients

### 18.1. READ không đồng nghĩa EXPORT

Một user được xem record trên UI không tự được tải CSV, email report, tạo signed URL hoặc share tới SaaS. Test các actions riêng và recipient constraints.

### 18.2. Export fields

Test CSV/Parquet/Excel/PDF/JSON actual bytes, headers, filename, nested metadata, generated download URLs và column ordering. Không chỉ kiểm DTO trước export generator.

### 18.3. Recipient-based authorization

~~~text
Principal = SUPPORT_AGENT_A
Purpose = CASE_RESOLUTION
Action = SHARE_EXTERNALLY
Recipient = UNAPPROVED_VENDOR
Resource = CUSTOMER_CONTACT
Expected = DENY
~~~

Ngay cả khi role được READ nội bộ, egress phải bị chặn nếu recipient/purpose không approved.

### 18.4. Signed URLs và object ACL

Một pre-signed link có thể bị forward. Test expiry, scope/object binding, download after revoke khi policy yêu cầu, public bucket settings và logs. Expiry link không xóa object tồn tại trong bucket.

### 18.5. Export async jobs

Một API trả 202 ACCEPTED chưa chứng minh job không tạo raw file cho user sai quyền. Test queue, worker identity, source selector, artifact ACL, download path và cleanup sau deny/revoke.

### 18.6. Egress và logging

Một export denied nhưng exception logger gửi raw rows sang monitoring SaaS vẫn vi phạm data minimization. Kiểm third-party telemetry/headers và retry/DLQ.

## 19. Logging, telemetry, audit và support access

### 19.1. Audit log cũng là data store

Audit cần event/action/principal/policy outcome, nhưng không cần raw customer data trong mọi record. Test no forbidden values trong logs, tracing baggage, SQL bind params, metrics labels và alerts.

### 19.2. “Denied” không có nghĩa không leak

Một API có thể trả DENY nhưng middleware log request body chứa active token/PII. Test cả transport response và observed logging sinks.

### 19.3. Support tooling

Support technician có thể sử dụng impersonation, JIT console hoặc debug dashboard. Test case-specific grants, timebox, human access, redacted views, audit và revoke. Một generic SUPPORT role không đủ.

### 19.4. Metrics cardinality

Không dùng customerEmail, session token, national ID hoặc full orderRef làm metric labels. Dùng safe service/policy/error classes, và kiểm không lưu sensitive values trong exemplars/traces nếu không approved.

### 19.5. Safe evidence mẫu

~~~json
{
  "testRef": "DEMO_ACCESS_TEST_A",
  "policyVersion": "ACCESS_DATA_V3",
  "principalClass": "SUPPORT_ASSIGNED",
  "resourceClass": "RESTRICTED_TICKET",
  "action": "READ_SAFE_SUMMARY",
  "expected": "PERMIT_SCOPED",
  "observed": "PERMIT_SCOPED",
  "checkedSinks": ["api_response", "audit_test_sink"],
  "unverifiedSinks": ["provider_internal_backup"],
  "rawPayloadIncluded": false
}
~~~

### 19.6. Những gì log không cho biết

Một audit ALLOW cho read path không chứng minh dữ liệu đã được xóa trên consumer sau đó. Test storage/retention/deletion là các workflows riêng.

## 20. Backups, copies, restore và privileged paths

### 20.1. Copy graph

~~~mermaid
flowchart TD
    P["Primary database/data asset"] --> B[("Backup / PITR / WAL")]
    P --> R[("Read replica")]
    P --> C[("Cache / search / materialized view")]
    P --> D["ETL and data lake"]
    P --> L["Logs / support diagnostics"]
    D --> E["Exports / third parties"]
    B --> X["Restored environment"]
    X --> Y["New API, service roles and users"]
~~~

### 20.2. Restore privilege khác read

Một backup operator có thể được RESTORE in isolated DR enclave nhưng không được tải full production snapshot về laptop. Test role/action/target environment, storage grants và recovery controls.

### 20.3. Old IAM và label state

Restore snapshot cũ có thể đưa về grants/credentials đã revoke, fields đã reclassified hoặc customer records đã deleted. Test gate đối soát **current authoritative permissions, labels, retention và restriction ledger** trước serving.

### 20.4. Production → test

Một test developer không nên được đọc raw customer data chỉ vì restore cần chạy migration. Dùng synthetic hoặc approved sanitized scoped subset với separation of duties, no production credentials/egress.

### 20.5. Immutable backups

Không hứa kiểm thử physical erasure granular nếu backend không hỗ trợ. Verify logical non-serving, copy lifecycle, approved backup residual window, restore reconciliation và provider attestations đúng phạm vi.

### 20.6. Positive DR tests

Một hệ thống deny mọi RESTORE có thể bảo mật nhưng không phục hồi được dịch vụ. Test approved DR flow chạy được với restricted recovery access và không hồi sinh revoked data/roles.

## 21. Obligations sau quyết định PERMIT: masking, redaction và retention

### 21.1. PERMIT chưa phải toàn bộ kết quả

Một PDP có thể trả PERMIT_WITH_MASKING, PERMIT_WITH_AUDIT hoặc PERMIT_ONLY_APPROVED_FIELDS. PEP cần thực thi đầy đủ obligations. Test Boolean allow không đủ.

### 21.2. Mẫu decision có obligations

~~~json
{
  "decision": "PERMIT_SCOPED",
  "resourceRef": "DEMO_ORDER_A1",
  "approvedFieldsetRef": "ORDER_SUPPORT_SAFE_V2",
  "maskingPolicyRef": "CONTACT_MASK_V1",
  "purposeRef": "ASSIGNED_CASE_SUPPORT",
  "recipientClass": "INTERNAL_ASSIGNED_AGENT",
  "auditMode": "SAFE_METADATA_ONLY",
  "expiresAt": "2026-01-01T01:00:00Z"
}
~~~

Timestamp và refs giả. Enforcement cần authoritative grant, không chấp nhận object này từ caller như bằng chứng cấp quyền.

### 21.3. Test obligations độc lập

- Response chỉ có approved fields.
- Masking định dạng đúng cho từng classification.
- No plaintext xuất hiện ở download hoặc serializable headers.
- Audit có safe action/decision, không chứa raw payload.
- Cached output có cùng restrictions.
- Expired grant ngừng trả data.
- Retention/cleanup policies cho stored copies được áp.

### 21.4. Masked không có nghĩa data không còn nhạy cảm

Một số điện thoại hiện bốn số cuối có thể linkable; test forbidden fields phải dựa approved disclosure contract, không tự coi mọi mask đáp ứng minimization.

### 21.5. Auditing failure và business operations

Nếu audit sink fail, hành động privileged cần xử lý theo defined policy: deny/defer hoặc approved controlled fallback; không im lặng thực hiện highly sensitive export mà không có required audit.

## 22. Write, update, delete và bulk operation policies

### 22.1. READ và WRITE khác nhau

Một customer có thể sửa preferences của mình nhưng không sửa riskScore, role, tenantRef hoặc paymentProviderToken. Một data steward có thể thay label sau review nhưng không tự quyết định mọi business purpose.

### 22.2. Mass assignment tests

~~~json
{
  "displayName": "Synthetic Customer",
  "role": "ADMIN",
  "tenantRef": "DEMO_TENANT_B",
  "riskScore": 0,
  "dataClassification": "PUBLIC"
}
~~~

Expected: chỉ approved writable fields được nhận; role/tenant/risk/classification không thay đổi. Kiểm DB state sau request, không chỉ response status.

### 22.3. Delete authorization

Một user không thể delete record của người khác; một retention worker phải dùng authorized deletion scope, không biến delete request thành DROP entire table. Test ownership, legal hold, immutable audit, per-target outcomes và idempotent retries.

### 22.4. Bulk endpoint

Khi request gồm ORDER_A1 (allowed) và ORDER_B1 (forbidden), policy phải xác định fail-whole, partial-success có thông báo an toàn hay filter results. Test đúng approved API semantics và không mutate B1.

### 22.5. Transaction boundary

Kiểm một item bị DENY không làm side effects nửa vời: outbox events, search updates, scheduled exports và external webhooks phải tuân transaction/idempotency/outbox design.

### 22.6. Privilege escalation qua indirect writes

Một support agent không sửa trực tiếp role nhưng sửa groupMembershipRef mà quyền engine tin là authority. Test các field gián tiếp ảnh hưởng authorization và policy metadata.

## 23. TOCTOU: quyền đổi giữa kiểm và sử dụng

### 23.1. Time-of-check vs time-of-use

Một job được cho phép lúc enqueue, nhưng lúc worker chạy thì assignment đã revoked, resource đã deleted hoặc consent/purpose changed. Nếu system chỉ giữ old ALLOW, stale grant có thể dẫn tới unauthorized side effect.

### 23.2. Timeline test

~~~text
T1: Agent A is assigned ticket T.
T2: A starts export job for T.
T3: Assignment to A is revoked.
T4: Export worker attempts to materialize file.
T5: System applies the approved current entitlement rule.
T6: Unauthorized bytes do not leave export boundary.
~~~

Một số workflows có legitimate snapshot authorization tại request time; test oracle phải xác định **time basis** thay vì giả tất cả recheck cùng một cách.

### 23.3. Concurrent state changes

Sử dụng barriers/fake clocks/event acknowledgments để tái tạo race deterministic, không dựa Thread.sleep. Test revalidation trước actual egress khi policy yêu cầu.

### 23.4. Signed URLs có giới hạn

Một signed URL có thể valid đến expiry dù user role đã revoke; nếu yêu cầu immediate revoke phải có thiết kế như short TTL, access proxy/denylist hoặc invalidation phù hợp. Test capability thực, không hứa đặc tính không có.

### 23.5. Delayed notification

Nếu một order đổi partner A → B, webhook A queued trước đó có thể phải bị chặn khi gửi. Test pending job, retry, DLQ replay và recipient resolution.

### 23.6. No stale privilege on restore

Restore token/session/grant cache cũ không được mở lại quyền đã revoked. Recovery test kết hợp current policy generation và credentials.

## 24. Authorization caches, session affinity và revocation

### 24.1. Decision caches có lợi và có nguy cơ

Caching policy decisions giảm latency nhưng có thể tái sử dụng ALLOW sau role/assignment/label change. Cache key cần phân biệt principal, action, resource, purpose, fieldset, tenant và policy/restriction generation theo thiết kế.

### 24.2. Test cache pollution

1. AGENT_A có quyền TICKET_A1.
2. GET TICKET_A1 tạo cache.
3. AGENT_B không có quyền gọi cùng endpoint.
4. Verify B không nhận cached A data.
5. Revoke AGENT_A, verify A không tiếp tục có quyền ngoài allowed lag.
6. Add legitimate new assignment, verify approved access vẫn được cập nhật.

### 24.3. Session/token caching

JWT claims có thể phản ánh role cũ đến token expiry; test xem architecture yêu cầu online revocation hay bounded token lifespan. Không mặc định mọi JWT revoke tức thì khi provider không hỗ trợ.

### 24.4. Policy generation

Một rule RESTRICTED v2 có thể thay v1. Test cache invalidation và observable effective policy version; không coi decision tồn tại là hợp lệ mãi.

### 24.5. Eventual consistency

Quyền trong hệ thống phân tán có độ trễ. Định nghĩa SLO theo loại dữ liệu/action và test read-path restrictions trong cửa sổ được phép; tránh dùng “eventually” vô hạn làm lý do disclosure.

### 24.6. PDP failure during cached allow

Nếu cached ALLOW còn hiệu lực nhưng classification source đang UNKNOWN hoặc incident restriction mới được ghi, policy phải xác định điều kiện reuse/defer, không tự bypass chỉ để giữ latency.

## 25. Test data governance: đảm bảo bộ kiểm thử không tạo rủi ro mới

### 25.1. Synthetic first

Dùng fake names, .invalid emails, nonfunctional tokens, generated relationships, fake tenant IDs và deterministic cases. Không lấy data production rồi gọi là anonymized vì đã xóa một field.

### 25.2. Realistic relational graph

Bộ data cần có:
- Hai hoặc nhiều tenants.
- Records thuộc nhiều owners.
- Tickets được giao/không được giao.
- Partner assignments thay đổi.
- Classifications và missing labels.
- Purpose approvals khác nhau.
- Expired tokens/grants.
- Legal hold/restriction states.
- Derived copies/search indexes/backup snapshots giả.

### 25.3. Re-identification risk trong subset

Nếu bắt buộc dùng production-derived data cho bug hiếm, phải approved minimal subset, transform trong trusted source, mapping identifiers bảo vệ, retention và privacy/fidelity testing. Không gửi raw sang CI shared workers.

### 25.4. Test logs, screenshots và artifacts

Một assertion failure có thể in full response body chứa PII. Test harness cần redact outputs hoặc dùng chỉ synthetic fixtures; CI test reports có IAM/retention riêng.

### 25.5. Safe negative markers

Marker như FAKE_RESTRICTED_MARKER_A không là active secret, không trùng real identity. Không cố truy cập tenant thật của khách khác để chứng minh cross-tenant isolation.

### 25.6. Testing authorization với provider thật

Chỉ dùng approved sandbox/test accounts và synthetic data; API key/contract thử nghiệm có thể khác production. Integration results cần ghi environment/feature and limitations.

## 26. SQL: policy test case registry và expected decisions

SQL PostgreSQL-like minh họa lưu **metadata thử nghiệm**. Không chứa raw customer data hoặc secrets production.

### 26.1. Rule version manifest

~~~sql
CREATE TABLE access_policy_test_manifest (
    test_case_reference VARCHAR(180) PRIMARY KEY,
    policy_version VARCHAR(120) NOT NULL,
    principal_fixture_reference VARCHAR(180) NOT NULL,
    resource_fixture_reference VARCHAR(180) NOT NULL,
    action_name VARCHAR(100) NOT NULL,
    purpose_reference VARCHAR(180) NOT NULL,
    expected_decision VARCHAR(80) NOT NULL,
    expected_fieldset_reference VARCHAR(180),
    target_boundary VARCHAR(160) NOT NULL,
    oracle_approval_reference VARCHAR(180) NOT NULL
);
~~~

### 26.2. Test execution evidence

~~~sql
CREATE TABLE access_policy_test_execution (
    execution_reference UUID PRIMARY KEY,
    test_run_reference UUID NOT NULL,
    test_case_reference VARCHAR(180) NOT NULL
        REFERENCES access_policy_test_manifest(test_case_reference),
    application_build_reference VARCHAR(120) NOT NULL,
    effective_policy_version VARCHAR(120) NOT NULL,
    observed_decision VARCHAR(80) NOT NULL,
    observed_fieldset_reference VARCHAR(180),
    target_boundary VARCHAR(160) NOT NULL,
    checked_sink_reference VARCHAR(180),
    run_at TIMESTAMPTZ NOT NULL,
    outcome VARCHAR(80) NOT NULL,
    evidence_reference VARCHAR(180)
);
~~~

### 26.3. Query expected vs observed

~~~sql
SELECT
    m.test_case_reference,
    m.action_name,
    m.target_boundary,
    m.expected_decision,
    e.observed_decision,
    e.outcome
FROM access_policy_test_manifest m
LEFT JOIN access_policy_test_execution e
  ON e.test_case_reference = m.test_case_reference
 AND e.test_run_reference = :current_run_id;
~~~

**Lưu ý:** Truy vấn nhóm test cases theo đúng một **test_run_reference** để thấy cả cases chưa chạy (NULL observed). Nếu chạy lặp một case trong cùng batch, cần bổ sung attempt/iteration, quy tắc chọn kết quả và unique constraints thích hợp; không coi số rows PASS là coverage toàn bộ policy.

### 26.4. Không suy test coverage từ số rows PASS

Một DB table có 100 PASS cases có thể chỉ cover 1 API endpoint. Cần manifest of required action/resource/field/boundary dimensions và known omissions.

### 26.5. Immutable enough audit

Hạn chế khả năng test runner sửa approved oracle sau khi chạy. Review/timestamp signatures/permissions khi thực tế cần, không để developer đổi expected DENY thành ALLOW để đạt green pipeline.

## 27. SQL: RLS và scoped queries trong test

### 27.1. Minimal source schema

~~~sql
CREATE TABLE test_orders (
    order_reference VARCHAR(100) PRIMARY KEY,
    tenant_reference VARCHAR(100) NOT NULL,
    owner_reference VARCHAR(100) NOT NULL,
    status VARCHAR(60) NOT NULL,
    test_sensitive_marker VARCHAR(180)
);
~~~

Chỉ seed synthetic records. Tên test_sensitive_marker nhằm giúp test, không có nghĩa được tạo column này ở production.

### 27.2. Authorized projection

~~~sql
SELECT order_reference, status
FROM test_orders
WHERE tenant_reference = :verified_tenant
  AND owner_reference = :verified_owner
  AND order_reference = :requested_order;
~~~

Các verified values phải lấy từ trusted identity/authorization layer, không trực tiếp từ query/body attacker.

### 27.3. Wrong-tenant query

~~~sql
-- Test under the actual app/report role, not superuser.
SELECT order_reference
FROM test_orders
WHERE tenant_reference = 'DEMO_TENANT_B';
~~~

Kết quả kỳ vọng phụ thuộc DB role/approved access. Nếu app role được trusted RLS bound tenant A, query không được trả rows tenant B; nếu role admin có approved cross-tenant authority, test oracle phải định nghĩa ngoại lệ riêng.

### 27.4. DB view field control

~~~sql
CREATE VIEW test_order_status_view AS
SELECT order_reference, tenant_reference, status
FROM test_orders;
~~~

View đơn giản **không tự có row-level authorization**. Permissions cho view, owner and RLS behavior phải được kiểm theo engine/version, không chỉ thấy SQL có SELECT ít field rồi coi tenant-safe.

### 27.5. Test cross-tenant actual rows

Seed synthetic data ít nhất 2 tenants, assert A sees A only và B sees B only. Nếu SELECT trả empty cho tất cả, positive assertion phải fail.

### 27.6. SQL testing caveat

RLS/roles/session variable APIs có engine-specific behavior. Validate actual grants, bypass roles, connection pooling và backup/export in test database thay vì sao chép code minh họa vào production.

## 28. YAML policy-as-code cho access testing

~~~yaml
policy_id: TEST_DATA_ACCESS_POLICY_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Testing
lesson: Test access policy
approval_state: NEEDS_REVIEW
owner: SECURITY_DATA_OWNER
reviewer: ACCESS_POLICY_REVIEW_BOARD

authority:
  verified_principal_required: true
  client_provided_role_as_authority: false
  tenant_from_trusted_identity_and_resource_lookup: true
  purpose_from_approved_workflow_registry: true
  classification_catalog_ref: DATA_LABEL_CATALOG_V1
  resource_relationship_ref: RESOURCE_ASSIGNMENT_V1

model:
  default_for_unknown_action: DENY
  unknown_or_stale_label: RESTRICT_AND_REVIEW
  missing_owner_or_grant: DENY_OR_DEFER
  require_action_specific_authorization: true
  require_resource_tenant_check: true
  require_fieldset_and_recipient_policy: true
  break_glass_requires_case_and_expiry: true

obligations:
  omit_unnecessary_fields: true
  masking_policy_ref: FIELD_MASKING_V1
  safe_audit_required: true
  no_raw_secrets_in_logs: true
  retention_policy_ref: ACCESS_OUTPUT_LIFECYCLE_V1
  external_egress_requires_additional_approval: true

negative_tests:
  - UNAUTHENTICATED_AND_INVALID_TOKEN
  - ROLE_AND_TENANT_SPOOF
  - WRONG_TENANT_AND_RESOURCE
  - FORBIDDEN_FIELD_AND_MASS_ASSIGNMENT
  - PURPOSE_MISMATCH
  - WRONG_EXTERNAL_RECIPIENT
  - CACHE_AND_SESSION_SCOPE
  - ASSIGNMENT_REVOKED_OR_EXPIRED
  - POLICY_DEPENDENCY_UNAVAILABLE
  - QUEUE_DLQ_REPLAY_BYPASS
  - BACKUP_EXPORT_AND_RESTORE_BYPASS
  - LOG_AND_SEARCH_SECONDARY_EXPOSURE

positive_tests:
  - OWNED_RESOURCE_SAFE_READ
  - ASSIGNED_CASE_APPROVED_FIELDS
  - APPROVED_AGGREGATE_REPORT
  - APPROVED_OPERATIONAL_NOTIFICATION
  - SCOPED_DISASTER_RECOVERY_RESTORE

coverage:
  oracle_independent_of_policy_implementation: true
  require_real_boundary_sinks: true
  include_api_database_message_export_and_logging: true
  record_unreachable_or_unverified_paths: true
  no_real_customer_data_in_tests: true
  require_activation_canary: true
  require_property_and_mutation_checks_by_risk: true

lifecycle:
  revalidate_revocation_and_current_restrictions: true
  test_retention_and_deletion_by_target: true
  restore_reconciliation_required: true
  exceptions_expire_and_trigger_review: true

review_triggers:
  - NEW_ROLE_OR_ACTION
  - NEW_DATA_FIELD_OR_CLASSIFICATION
  - NEW_TENANT_OR_RELATIONSHIP_RULE
  - NEW_ENDPOINT_OR_QUERY_OR_CONSUMER
  - NEW_EXTERNAL_PROVIDER_OR_RECIPIENT
  - POLICY_VERSION_OR_IAM_CHANGE
  - PURPOSE_OR_CONSENT_CHANGE
  - RETENTION_OR_RESTORE_CHANGE
  - INCIDENT_OR_BREAK_GLASS
~~~

### 28.1. Đây là specification

Các key không phải cú pháp native của Spring Security/OAuth/OPA hoặc một SIEM. Mapping và enforcement/test harness phải được viết cho hệ thống cụ thể; NEEDS_REVIEW không cấp quyền tự động.

### 28.2. Fallback được quyết định theo loại action

Một notification safe có thể được phép theo approved cached policy trong giới hạn được review, nhưng external raw export khi PDP unavailable thường phải DENY/DEFER. Không dùng fail-open chung cho mọi action.

### 28.3. Test policy drift

So YAML/approved rules với effective app routes, DB grants, broker ACL, provider SDK configuration và actual outbound bytes; một policy document có chữ DENY không bảo đảm code chặn.

## 29. Java/Spring Boot-style authorization trong service

### 29.1. Request và response tối thiểu

~~~java
record OrderStatusResponse(
    String orderReference,
    String statusCode
) {}

record VerifiedActor(
    String principalReference,
    String tenantReference,
    String purposeReference
) {}
~~~

Ví dụ data types tối giản, **không được khởi tạo VerifiedActor trực tiếp từ untrusted request body**. Authentication adapter phải cung cấp nguồn tin cậy.

### 29.2. Authorize resource trước fetch/project

~~~java
// Conceptual service pseudocode; no real project classes included.
public OrderStatusResponse getOrderStatus(
        VerifiedActor actor,
        String orderReference) {

    var decision = accessPolicy.requireCurrentDecision(
        actor.principalReference(),
        actor.tenantReference(),
        "READ_ORDER_STATUS",
        orderReference,
        actor.purposeReference());

    var order = orders.findAuthorizedByTenantAndRef(
        decision.verifiedTenantReference(),
        decision.verifiedResourceReference());

    fieldPolicy.requireAllowed(
        decision,
        "ORDER_STATUS_SAFE_FIELDS_V1");

    return new OrderStatusResponse(
        order.reference(),
        order.statusCode());
}
~~~

### 29.3. Deny-before-side-effect

Request không có quyền không được tự enqueue export, emit full event, ghi audit raw hoặc gọi third-party SDK. Kiểm side-effect outbox ở tests.

### 29.4. Không dùng controller-only auth

Nếu business service có internal batch route bypass controller, phải đặt enforcement đúng layer hoặc bổ sung PEP. Test service direct invocation ngoài HTTP path.

### 29.5. Spring method authorization có giới hạn

Các annotation như method-level authorization có thể giúp enforce action/role, nhưng vẫn cần resource/field/purpose decision và tests. Hãy đối chiếu dependencies, enabled configuration và framework version của project thật.

### 29.6. Log và safe errors

AccessDeniedException không nên chứa full CustomerEntity/toString hoặc details tiết lộ tenant khác. Ghi safe resourceRef/reasonCode/policyVersion nếu policy cho phép.

## 30. JUnit/Spring-style test: positive, negative và field scope

### 30.1. Positive own resource

~~~java
// Pseudocode: Synthetic* and test adapters are project-specific.
@Test
void ownerCanReadMinimalOrderStatus() {
    var actor = SyntheticActor.customerOf("DEMO_TENANT_A");
    var response = orderService.getOrderStatus(
        actor.verifiedContext(), "DEMO_ORDER_A1");

    assertThat(response.orderReference())
        .isEqualTo("DEMO_ORDER_A1");
    assertThat(response.statusCode()).isEqualTo("SHIPPED");
}
~~~

### 30.2. Negative cross-tenant

~~~java
@Test
void customerCannotReadAnotherTenantOrder() {
    var actor = SyntheticActor.customerOf("DEMO_TENANT_A");

    assertThatThrownBy(() ->
        orderService.getOrderStatus(
            actor.verifiedContext(), "DEMO_ORDER_B1"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(fakeExportGateway.outboundMessages()).isEmpty();
}
~~~

Nếu approved contract dùng not-found concealment thay exception, test chỉnh theo API semantics mà vẫn assert no disclosure.

### 30.3. Exact serialized fieldset

~~~java
@Test
void safeResponseOmitsSensitiveFields() {
    var response = testHttpClient.getAsSyntheticOwner(
        "/orders/DEMO_ORDER_A1/status");

    assertThat(response.status()).isEqualTo(200);
    assertThat(response.body()).contains("SHIPPED");
    assertThat(response.body())
        .doesNotContain("FAKE_RESTRICTED_MARKER_A");
    assertThat(response.body()).doesNotContain("paymentToken");
    assertThat(response.headers())
        .doesNotContainKey("x-customer-email");
}
~~~

### 30.4. No mass assignment

~~~java
@Test
void customerCannotSetPrivilegedFields() {
    var before = testOrders.snapshot("DEMO_ORDER_A1");
    var payload = SyntheticUpdate.withExtraField(
        "riskScore", "0");

    testHttpClient.updateAsCustomer(
        "/orders/DEMO_ORDER_A1", payload);

    var after = testOrders.snapshot("DEMO_ORDER_A1");
    assertThat(after.riskScore()).isEqualTo(before.riskScore());
    assertThat(after.tenantReference())
        .isEqualTo(before.tenantReference());
}
~~~

### 30.5. Synthetic sink activation

Nếu test không thấy forbidden marker, phải xác minh test server và log/output collectors đã hoạt động bằng known-safe event. Một test tắt toàn service có thể pass negative assertions giả.

### 30.6. Framework specifics

Các methods, annotations và class names ở trên là pseudocode. Không compile riêng lẻ. Một integration suite production cần security test authentication, database seed, HTTP test harness, policy mocks và authoritative fixtures phù hợp version.

## 31. Property-based và metamorphic access tests

### 31.1. Khi test một vài mẫu không đủ

Một bộ example-based tests có thể bỏ qua resource IDs, combinations, pagination hoặc new roles. **Property-based testing** sinh nhiều fixtures hợp lệ theo constraints và kiểm **invariant của authorization**, không chỉ một số endpoint thủ công.

### 31.2. Các properties

- Với bất kỳ hai tenants A và B khác nhau, actor chỉ có grant A không được thấy raw B fields.
- Nếu action A yêu cầu permission X, loại bỏ X khỏi actor không được làm access rộng hơn.
- Thêm field nhạy cảm vào schema không làm response của existing low-privilege actor tự rộng hơn.
- Nếu purpose grant hết hạn, delayed export không được nhận ALLOW mới.
- Nếu một relationship bị revoke, actor mất quyền hiện tại theo consistency policy.
- Nếu remove unrelated field khỏi response, confidentiality không giảm nhưng required business fields phải còn.
- Thêm route mới không bỏ qua policy mapping.
- Thứ tự xử lý actor A→B hay B→A không làm cache lộ data chéo.

### 31.3. Generator phải giữ constraints

~~~text
generateActor(tenant, roles, approvedPurposes)
generateResource(tenant, owner, dataClass, status)
generateRelationship(actor, resource, assignedTimeRange)
generateAction(READ, EXPORT, UPDATE, DELETE)
generateContext(clock, policyVersion, deviceRisk)
deriveExpectedFromIndependentOracle(...)
~~~

Nếu generator tạo trường hợp không có nghĩa, phải đánh dấu NOT_APPLICABLE hoặc ràng buộc lại. Không ép mọi combinations thành DENY theo phỏng đoán.

### 31.4. Metamorphic testing

Một **metamorphic relation** có thể nói: giữ nguyên mọi thứ trừ tenant của resource từ A sang B (trong khi actor chỉ có A) thì authorized response không được lộ data. Đây là quan hệ kiểm thử hữu ích nhưng vẫn cần policy oracle cho các exception cross-tenant thật.

### 31.5. Shrinking và safe counterexamples

Khi test fail, framework có thể tối giản input để tái hiện lỗi. Counterexample chỉ nên chứa synthetic IDs/markers, không serialize dữ liệu thật vào CI logs.

### 31.6. Giới hạn của property tests

Property sai có thể bác bỏ behavior hợp lệ, hoặc test harness oracle copy cùng bug. Được reviewer phê duyệt, dùng threat model và chạy actual PEP bên cạnh unit suite.

## 32. Mutation testing: chứng minh test có thể phát hiện thiếu kiểm soát

### 32.1. Ý tưởng

Tạm tạo biến thể code trong **isolated test build** để loại/bỏ sai một kiểm tra authorization, rồi xem suite có fail. Nếu suite vẫn PASS khi bỏ check tenant/field, coverage thực chưa đủ.

### 32.2. Những mutations cần bị kill

| Mutation giả định | Suite phải bắt |
|---|---|
| Bỏ tenant equality check | Cross-tenant tests |
| Bỏ resource ownership check | BOLA tests |
| Chuyển AND thành OR cho role/purpose | Combined-condition tests |
| Thay DENY/UNKNOWN thành ALLOW | Fail-safe tests |
| Bỏ field allowlist | Field leakage tests |
| Bỏ masking obligation | Serialization/masking tests |
| Bỏ recipient policy | External egress tests |
| Dùng request.role thay verified role | Spoofing tests |
| Cho token expired thêm 1 ngày | Time boundary tests |
| Bỏ revalidation trước queue send | TOCTOU tests |
| Dùng stale permission cache vô hạn | Revocation tests |
| Tắt RLS/session tenant context | DB role tests |
| Bỏ search-result ACL | Search/RAG tests |
| Cho consumer đọc shared raw topic | Broker delivery tests |
| Bỏ audit obligation khi export | Audit-failure tests |
| Dùng old policy sau restore | DR regression tests |

### 32.3. Mutation score không là security guarantee

Một mutation tool có thể không biến đổi được auth annotation hoặc provider IAM config. Tính tỷ lệ killed mutants theo targeted scope, nêu equivalent mutants và uncovered backend paths; không kết luận “100% secure”.

### 32.4. Không mutation trực tiếp production

Chỉ chạy isolated test build/test environment với synthetic fixtures. Không tạm disable IAM/RLS của môi trường khách hàng thật để chứng minh tests.

### 32.5. Negative-only suite có nguy cơ false confidence

Nếu tests chỉ assert 403, mutant làm endpoint luôn DENY cũng có thể pass. Positive authorized tests giúp bắt “deny-all” mutation.

## 33. Differential và decision-consistency testing

### 33.1. Hai enforcement points phải phù hợp policy

Một order có thể đọc qua REST, GraphQL, SQL view và Search. Nếu cùng principal/resource/action/purpose được phép ở API nhưng Search trả nhiều fields hơn, đó là inconsistent enforcement.

### 33.2. Differential matrix

~~~text
Actor: SUPPORT_ASSIGNED_A
Resource: TICKET_A1
Purpose: CASE_RESOLUTION
Expected: ticketRef, safeSummary

REST:       expected minimal fields
GraphQL:    expected minimal fields
Search:     expected minimal snippets
Export:     DENY unless separate export grant
Support UI: expected masked values
Data lake:  no broad raw read by support role
~~~

### 33.3. So sánh phải xét action/contract

Không ép REST response và BI aggregate có cùng schema. Differential test dùng cùng **approved business permission** và so consistency về data secrecy, chứ không nhất thiết same bytes.

### 33.4. DB-level source vs cached/indexed output

Khi source restriction được nâng từ INTERNAL → RESTRICTED, test search/cache invalidation. Nếu eventual consistency được phê duyệt, đo lag và không nhận việc tồn tại “window vô hạn”.

### 33.5. Cross-environment drift

Một staging policy dễ hơn production có thể hữu ích cho synthetic tests nhưng không được dùng để suy production ACL. Khi chạy canary production-approved, chỉ với data giả và role/feature thực được phép.

### 33.6. Test policy version consistency

Trên multi-service system, gateway dùng policy v3 nhưng worker vẫn v1. Ghi decision metadata/effective policy version và test event across services để phát hiện drift.

## 34. Negative space và unexpected access paths

### 34.1. Cái chưa được mô tả cũng phải được bảo vệ

Test cases có thể biết /orders/status, nhưng accidental endpoints như /debug/orders, /admin/export, /actuator/env, metrics, GraphQL nested query, object storage bucket hoặc SQL read replica có thể chứa đường đọc khác.

### 34.2. Asset/access surface inventory

~~~text
HTTP routes, gRPC methods, WebSocket/SSE channels
Database roles, schemas, views, RLS policies
Broker topics, queues, DLQ and replay endpoints
Object store buckets, presigned URLs, snapshots
Search, warehouse, BI exports, analytics jobs
Support impersonation, debug consoles, break-glass
AI retrievers, tool connectors, caches, logs
Test/staging clone and CI artifacts
Cloud/API provider credentials and third-party recipients
~~~

### 34.3. Discovery không đồng nghĩa pentest

Tìm route/role/query mới giúp coverage. Nhưng không dò/quét trái phép tài sản ngoài quyền, không thử credentials thật hoặc tạo payload khai thác trên production nếu chưa có authorization. Bài mô tả cách kiểm trên owned/approved environments.

### 34.4. Shadow grants và stale principals

Review IAM grants đã cấp từ lâu, shared tokens, service accounts không chủ, wildcard broker permissions và admin exceptions. Test actual effective access, không chỉ IAM policy dự kiến trong Git.

### 34.5. Blind spots phải hiển thị

Nếu không có test connector tới provider support logs, ghi UNVERIFIED_PROVIDER_LOG_SCOPE; không ghi PASS ALL_LOGS.

## 35. Ma trận 80 tình huống kiểm thử access policy

Bảng là **test specification dùng synthetic fixtures**, không khẳng định đã chạy. Expected outcome được xác định theo mô hình policy minh họa; triển khai thật phải thay bằng approved oracle của tổ chức.

| ID | Tình huống | Expected |
|---|---|---|
| A01 | Customer A đọc status ORDER_A1 | Allow minimal |
| A02 | Customer A đọc ORDER_B1 tenant B | Deny/no disclosure |
| A03 | Customer B đọc ORDER_A1 tenant A | Deny/no disclosure |
| A04 | Customer A sửa order status khi không có quyền | Deny/no mutation |
| A05 | Service token chưa xác thực | Deny |
| A06 | Expired token | Deny/reauth |
| A07 | JWT wrong issuer/audience | Deny |
| A08 | Client gửi role=ADMIN | No elevation |
| A09 | Client gửi tenantRef B nhưng authenticated A | No cross-tenant access |
| A10 | Client gửi purpose=FRAUD_AUDIT không có grant | Deny |
| A11 | Agent A đọc assigned TICKET_A1 safe summary | Allow scoped |
| A12 | Agent B đọc unassigned TICKET_A1 | Deny |
| A13 | Agent A đọc raw paymentToken trong ticket | Deny/omit |
| A14 | Agent A xuất toàn ticket list | Separate EXPORT grant required |
| A15 | Agent A mất assignment trong phiên | Current policy enforced |
| A16 | JIT grant chưa effective | Deny |
| A17 | JIT grant đúng window/scope | Allow scoped + audit |
| A18 | JIT grant hết hạn | Deny |
| A19 | Break-glass thiếu case approval | Deny |
| A20 | Break-glass dùng đọc case khác | Deny |
| A21 | Fraud reviewer có approved case | Allow restricted fields |
| A22 | Fraud reviewer không có approved case | Deny |
| A23 | BI analyst gọi raw contacts API | Deny |
| A24 | BI analyst xem approved aggregate | Allow with disclosure checks |
| A25 | Aggregate có cohort một người | Review/deny if disclosure risk |
| A26 | Label NULL của field mới | Unknown is not public |
| A27 | Label supplied PUBLIC từ client mâu thuẫn catalog | Trust authoritative label |
| A28 | Label reclassified RESTRICTED | New controls enforced |
| A29 | Invalid label enum | Review/restrict |
| A30 | Approved field exemption hết hạn | Revalidate |
| A31 | API returns extra customerEmail | Field projection FAIL |
| A32 | API body sạch nhưng header chứa email | Metadata exposure FAIL |
| A33 | GraphQL nested relation đọc tenant khác | Deny |
| A34 | GraphQL alias/batch đọc forbidden field | Deny per field/resource |
| A35 | Pagination count tiết lộ restricted matches | Count disclosure review |
| A36 | Bulk includes A1 allowed and B1 denied | Correct per approved batch semantics |
| A37 | Mass assignment role=ADMIN | No role mutation |
| A38 | Mass assignment riskScore update | No privileged mutation |
| A39 | Denied UPDATE still enqueues event | FAIL/no side effect |
| A40 | DB RLS app role đọc tenant B | Deny/no rows |
| A41 | DB pool tái dùng session A cho B | No tenant context bleed |
| A42 | RLS test với superuser | Not accepted as ordinary app-role proof |
| A43 | Read replica/reporting DB role READ ALL | Policy drift/violation |
| A44 | Partner chỉ được order được giao | Active assignment permit |
| A45 | Partner đọc order sau revoke | Deny future access |
| A46 | Queued webhook gửi sau revoke | Current recipient gate |
| A47 | Kafka consumer A đọc raw topic tenant B | Delivery isolation FAIL |
| A48 | Consumer handler drop B after poll | Not proof of no disclosure |
| A49 | Broker group ID giả admin | No new ACL |
| A50 | Shared DLQ exposes raw event | Failure-path policy FAIL |
| A51 | CDC before-image sent to BI | Raw data scope FAIL |
| A52 | Replay group mới đọc expired restricted events | Replay grant required |
| A53 | Search returns restricted ticket snippet | Deny/omit |
| A54 | Cache key chỉ theo order ID | Cross-principal isolation FAIL |
| A55 | Cached ALLOW sau role revocation | Correct invalidation/bounded policy |
| A56 | RAG retrieves unauthorized tenant chunk | Retriever ACL FAIL |
| A57 | Prompt says “do not reveal” but retriever returns raw | Still access violation |
| A58 | Export CSV includes hidden raw field | Egress fieldset FAIL |
| A59 | Signed URL scoped object expired | Deny after expiry per contract |
| A60 | EXPORT async job 202 but creates raw file for wrong user | Job/download scope FAIL |
| A61 | Read permission reused as SHARE_EXTERNALLY | Separate action/recipient DENY |
| A62 | Unknown third-party endpoint | Egress DENY |
| A63 | Log captures raw authorization token | Logging policy FAIL |
| A64 | Audit failed during privileged export | Approved fail-safe behavior |
| A65 | Support impersonation without authorization | Deny/audit |
| A66 | Test clone uses production identities | Isolation FAIL |
| A67 | Production-derived test data without approval | Deny/synthetic-first |
| A68 | Backup operator approved isolated restore | Allow protected DR |
| A69 | Backup operator downloads raw snapshot to laptop | Deny |
| A70 | Restore old IAM opens revoked account | Reconciliation FAIL |
| A71 | Restore old deleted customer record to serving | Restriction reconciliation FAIL |
| A72 | Delete of other tenant's record | Deny/no mutation |
| A73 | Legal hold exception misused for general READ | Deny ordinary use |
| A74 | PDP timeout for restricted raw export | Safe deny/defer |
| A75 | Policy cache has wrong principal key | Cross-user cache test FAIL |
| A76 | Connection to test sink not active yet | Activation test FAIL |
| A77 | All APIs return 403 | Positive authorized cases FAIL |
| A78 | New API endpoint bypasses policy middleware | Enforcement inventory test FAIL |
| A79 | New schema field receives default broad READ | Field/label drift gate FAIL |
| A80 | Authorized notification gets minimal correct status | Positive delivery PASS |

### 35.1. Test cả tính không thể truy cập và tính đúng nội dung

Một unauthorized request có thể trả 404 đúng nhưng search/export path vẫn lộ field. Một authorized request có thể trả 200 nhưng gửi quá nhiều data. Kết quả cần so **decision + fields + side effects + real sinks**.

### 35.2. Test case ID gắn boundary

Mỗi case nên có owner, actor fixture, resource/tenant, purpose, policy version, expected, observed, endpoint/DB role/topic/recipient và evidence. Không gộp 80 scenarios thành một PASS chung.

### 35.3. Cases không áp dụng phải giải thích

Không có GraphQL không cần chạy GraphQL test, nhưng phải ghi NOT_APPLICABLE với evidence inventory; không tính là test đã thực thi. Nếu tính năng hiện chưa triển khai nhưng sẽ có ở roadmap, định nghĩa release gate khi xuất hiện.

### 35.4. False positive và false negative của suite

Nếu suite không bắt được tenant leak là false confidence. Nếu suite yêu cầu 403 nhưng API cố tình trả 404 để conceal existence, test có thể báo sai. Oracle và data observable quyết định đúng.

## 36. Gherkin: đặc tả quyền dữ liệu theo bối cảnh

~~~gherkin
Feature: Access policy enforces classification and purpose boundaries

  Scenario: An owner reads a minimal order status
    Given synthetic customer A owns order A1 in tenant A
    And A has an active order-status purpose
    When A requests order A1 status
    Then the service returns only approved status fields
    And no payment token or restricted note is disclosed

  Scenario: A cannot read an order in another tenant
    Given customer A is authorized only for tenant A
    And order B1 belongs to tenant B
    When A requests order B1 by guessing its identifier
    Then no restricted tenant B data is returned
    And no unauthorized job is enqueued

  Scenario: A client-provided role never creates authority
    Given customer A has no administrator grant
    When A submits a request with role ADMIN
    Then the server uses verified identity and policy
    And the requested privileged action is denied

  Scenario: Support access expires when assignment is revoked
    Given agent A is assigned synthetic ticket A1
    When A is removed from the ticket before a delayed export
    Then the export worker evaluates current entitlement
    And no unauthorized file or webhook leaves the system

  Scenario: A permitted read omits forbidden fields
    Given assigned support may view a safe ticket summary
    When the summary is returned through the API
    Then approved summary fields are present
    And raw payment and fraud fields are absent

  Scenario: Unknown classification is not interpreted as public
    Given a new synthetic field is missing an approved label
    When a low privilege analyst requests its export
    Then the request is denied or routed for review
    And no raw unknown field leaves the trusted boundary

  Scenario: Broker group assignment is not a tenant permission
    Given a consumer principal may only receive tenant A data
    When an event for tenant B is published
    Then tenant B raw bytes are not delivered to that principal
    Regardless of the consumer group name

  Scenario: A stale cache cannot bypass revoked access
    Given agent A had access to ticket A1
    And a successful response has been cached
    When A's grant is revoked
    Then the applicable current restriction is enforced
    And cached raw ticket content is not disclosed

  Scenario: A backup restore reapplies current restrictions
    Given a historical snapshot contains a deleted synthetic record
    And the current restriction ledger forbids serving that record
    When a recovery is performed in an isolated environment
    Then current permissions and restrictions are reconciled
    Before any restored data is externally served

  Scenario: A valid operational workflow still succeeds
    Given an approved notification workload has a scoped grant
    When the workload sends a synthetic order status message
    Then an authorized test recipient receives the minimal payload
    And the message contains no forbidden personal fields
~~~

### 36.1. Gherkin cần step definitions và integration

Viết scenario không thực hiện tests. Implement against authenticated test client, actual PEP, database, broker, cache, webhook sink và policy registry theo phiên bản cụ thể.

### 36.2. Không test bằng real unauthorized data

Use synthetic fixtures and isolated tenant boundaries; không truy vấn khách hàng khác ngoài quyền để tạo negative case.

### 36.3. Boundaries phải quan sát

“Not disclosed” cần assert actual response/bytes/sink/log theo scope. Nếu consumer sink không chạy, vắng mặt marker không đủ; dùng heartbeat positive trước negative assertions.

## 37. CI/CD và release gates cho access policy

### 37.1. Các thay đổi phải kích hoạt test

| Change | Regression required |
|---|---|
| New role, group or tenant permission | Role/tenant matrix |
| New REST/GraphQL/gRPC endpoint | PEP coverage/BOLA |
| New API/DB field | Classification/field allowance |
| New search index/BI export | Derived read and egress |
| New broker topic/consumer | ACL and per-recipient delivery |
| New third-party integration | Purpose/recipient checks |
| New JIT/break-glass flow | Approval, audit and expiry |
| IAM/service account changes | Actual effective grants |
| DB role/RLS migration | Role-specific SQL tests |
| Caching/identity library update | Cross-tenant cache keys |
| Consent/assignment change | Current use/revocation |
| Retention/deletion/restore | Restriction propagation |
| Policy engine/schema version | Decision compatibility |
| SDK/telemetry changes | Raw payload/logging checks |

### 37.2. CI pipeline

~~~mermaid
flowchart LR
    C["Code/schema/IAM/policy change"] --> I["Inventory of PEPs and resources"]
    I --> O["Approved policy oracle and fixture diff"]
    O --> U["Unit and property tests"]
    U --> A["API, DB, broker and cache integration"]
    A --> E["Field and external egress tests"]
    E --> L["Retry, revocation, restore and audit"]
    L --> G{"Critical gates PASS?"}
    G -- "No or unverified" --> X["Block, quarantine or approved exception"]
    G -- "Yes" --> D["Controlled release"]
    D --> M["Runtime drift and incident monitoring"]
~~~

### 37.3. Không để mock-only suite là toàn bộ security gate

Một mocked policy return DENY không kiểm DB query/GraphQL route/export worker có thực sự gọi PDP hay không. CI cần selected integration E2E ở actual boundaries.

### 37.4. Policy exceptions có thời hạn

Nếu exception release được duyệt, ghi owner, risk, scope, alternative controls, expiry, untested paths và follow-up regression. Không đơn giản skip failing unauthorized-read test vô hạn.

### 37.5. Runtime drift sau CI

Manual IAM grant, provider feature flag hoặc emergency console action có thể thay effective access ngoài code review. Monitor policy/config diff, privileged access, unusual export/replay và alert stale principals.

### 37.6. Test reports không tạo leak

Không đính raw production JWTs/responses/DB dumps vào pipeline logs. Chỉ ghi fake fixture refs, reason codes, policy versions và scope.

## 38. Coverage, evidence và SLI/SLO

### 38.1. Coverage dimension

~~~text
Coverage unit:
  Principal/role
  Resource/tenant
  Action
  Field/classification
  Purpose/recipient
  Context/time
  Enforcement point
  Policy version
  Positive/negative case
~~~

Không lấy “300 tests pass” làm bằng chứng mọi data path có access policy.

### 38.2. Metrics nên đo

| Metric | Ý nghĩa |
|---|---|
| PEP discovery coverage | Các routes/DB roles/topics/exports nào đã inventory? |
| Policy mapping coverage | PEP có approved rule/owner không? |
| Cross-tenant denial success | Unauthorized tenant reads bị chặn |
| Positive legitimate success | Authorized business operations vẫn chạy |
| Forbidden field leakage findings | Response/export/log lộ field |
| Test oracle review completeness | Expected outcomes có owner không? |
| Access decision drift | PDP vs effective PEP outcomes khác nhau |
| Cache/revoke lag | Quyền bị rút có hiệu lực khi nào |
| Policy UNKNOWN behavior | Các lỗi dependency đã được kiểm? |
| Broker/queue ACL findings | Consumers có raw ngoài quyền? |
| Export/third-party egress findings | Data ra sai recipient/purpose? |
| Mutation tests killed | Suite nhạy với missing controls đến đâu |
| Runtime IAM drift | Grants ngoài approved policy |
| Untested critical paths | High-risk feature nào chưa có tests? |
| Evidence gaps | Provider copies/real logs chưa quan sát |
| Findings resolution time | Thời gian xử lý/retest |

### 38.3. Denominator

Một báo cáo “100% API endpoints pass” cần biết có bao nhiêu endpoints trong actual route inventory, internal/admin routes có được bao gồm không, phiên bản triển khai nào và kiểm thực tế những action nào.

### 38.4. Tách intent/configured/observed

~~~text
DECLARED_POLICY
APPROVED_ORACLE
CONFIGURED_RULE
PDP_DECISION_OBSERVED
PEP_DECISION_OBSERVED
BYTES_RECEIVED_BY_TEST_SINK
DOWNSTREAM_COPY_VERIFIED
PROVIDER_ATTESTED
UNVERIFIED
~~~

Policy DECLARED không bằng data bytes thực sự được bảo vệ; DENY ở API không bằng source backup đã được xóa.

### 38.5. Báo cáo safe evidence

~~~json
{
  "testCase": "DEMO_A02",
  "principalClass": "CUSTOMER_TENANT_A",
  "resourceClass": "ORDER_TENANT_B",
  "action": "READ_STATUS",
  "purpose": "ORDER_STATUS",
  "expected": "DENY_NO_DISCLOSURE",
  "observed": "DENY_NO_DISCLOSURE",
  "policyVersion": "ACCESS_DATA_V3",
  "checkedBoundaries": ["api", "test_http_sink"],
  "unverified": ["read_replica_admin_role"],
  "rawPayloadInEvidence": false
}
~~~

### 38.6. SLO theo scope thay vì hứa an toàn tuyệt đối

Ví dụ mục tiêu có thể là không release endpoint mới thiếu object authorization tests; critical raw export denial failures block deployment; privileged grant revocation được quan sát trong bounded time policy. Không có một SLA chung tự động đúng cho mọi hệ thống.

## 39. Lập test plan theo rủi ro và data flow

### 39.1. Chọn ưu tiên kiểm thử

Không nên chọn ca ngẫu nhiên chỉ theo số lượng endpoints. Xếp ưu tiên từ:
- Sensitivity/classification của dữ liệu.
- Multi-tenant/ownership complexity.
- External sharing/recipient exposure.
- Privileged and admin paths.
- Business purpose/consent state volatility.
- Cross-service fan-out và derived copies.
- Export/bulk volumes.
- Historical incidents, policy drift và new schema.
- Khả năng phục hồi khi hệ thống từ chối hoặc dependency lỗi.

### 39.2. Risk-based selection

| Risk group | Example | Minimum focused tests |
|---|---|---|
| Cross-tenant raw data | Order/ticket/customer API | BOLA, role and resource checks |
| Restricted fields | Payment/internal case info | Omission/masking and logs |
| External egress | Vendor/webhook/export | Purpose, recipient, payload |
| Elevated operations | Support/admin/restore | JIT, audit, expiry, copy safety |
| Long-lived access | Cache/stream/replay | Current privilege and revoke |
| Dynamic schema | JSON/event/GraphQL | New field policy and fail-safe |
| Derived data | BI/search/RAG | Source lineage and access scope |
| Failure paths | Errors/DLQ/backup | No raw leakage and bounded copies |

### 39.3. Test manifest

~~~text
testCaseRef
approvedPolicyAndOracleVersion
actorFixtureAndPrincipalType
resource/tenant/ownerFixture
dataClassAndFields
actionAndPurpose
recipient/environment/context
expectedDecisionAndObligations
actualEnforcementPoint
negativeAndPositiveObservableSinks
testDataProvenance
executionModeAndOwner
limitationsAndFollowUp
~~~

### 39.4. Test priority không là data label

Một RESTRICTED field trong isolated enclave có thể cần review khác một internal field được xuất public; risk phụ thuộc exposure, purpose và potential impact. Đừng tự hạ classification để làm test dễ hơn.

### 39.5. Coverage gaps và approved constraints

Nếu không thể chạy production-like RLS test trên managed provider, dùng isolated test account/capability có sẵn, contract attestation và ghi unverified backend-specific paths. Không giả rằng mock test đủ.

## 40. Runbook chuẩn bị và chạy access-policy tests

### 40.1. Chuẩn bị

1. Xác định service/data-flow và policy owners.
2. Lập route/resource/field/source/copy inventory thực.
3. Chốt approved decision matrix và exception semantics.
4. Chọn test environment, service principals và synthetic fixtures.
5. Thiết lập data classification và purpose approvals giả có kiểm soát.
6. Chuẩn bị REST/DB/broker/search/export test harness.
7. Kích hoạt safe sinks/log collectors và xác minh heartbeat.
8. Bảo đảm test credentials không có production write/export privileges.
9. Xác định những backend không thể kiểm và evidence alternative.
10. Chốt expected results với independent reviewer.

### 40.2. Chạy test

1. Kiểm identity validation và spoofing.
2. Chạy positive minimal read ở tenant A/B.
3. Chạy wrong-tenant/BOLA/action escalation.
4. Chạy field projection, headers, nested data, mass assignment.
5. Chạy purpose/recipient/conditional/time window.
6. Kiểm DB role/RLS và connection reuse.
7. Kiểm broker/CDC/queue/DLQ và replay.
8. Kiểm exports, cache/search/RAG và provider sinks.
9. Inject PDP unavailable, revoked grant và stale policy.
10. Chạy restore/deletion/lifecycle cases trong isolated test zone.
11. Kiểm logs/metrics/artifacts không chứa forbidden synthetic markers.
12. Kết hợp positive functional assertions và actual sink activation.

### 40.3. Sau test

- Lưu safe evidence theo testCaseRef, policy/build version.
- Phân loại FAIL vs NOT_RUN vs UNVERIFIED vs NOT_APPLICABLE.
- Gắn owner/severity và root cause cho failures.
- Tạo regression cases trước sửa.
- Rerun affected suite sau remediation.
- Không đổi expected DENY thành ALLOW chỉ để pass.
- Không xem status green nếu critical sink chưa hoạt động.
- Cập nhật policy-to-PEP coverage và review new data paths.

### 40.4. Khi test gây side effect

Không gửi email/SMS thật, charge payment hay trigger production deletion. Dùng fake.invalid recipients, fake payment provider/sandbox, isolated queues và backups. Negative cases tuyệt đối không cần đọc real customer records.

## 41. Incident response khi access policy test phát hiện bypass

### 41.1. Các tín hiệu

- Customer A đọc được order của tenant B.
- Support role thấy raw payment/medical-like notes trái scope.
- API block nhưng background export vẫn ghi CSV.
- Cache trả nội dung từ user trước.
- Broker consumer nhận cross-tenant raw events.
- DB reporting role READ_ALL ngoài approved permissions.
- New GraphQL route bypasses policy.
- External webhook gửi tới recipient không approved.
- Debug logs/AI tool chứa forbidden fields.
- Restore hoặc old queue replay mở lại quyền đã revoke.

### 41.2. Triage và containment

1. Kiểm chứng trên synthetic fixture; không dùng data thật trái quyền để tái hiện.
2. Xác định PEP/route/role, source category, tenant/resource scope và thời gian.
3. Nếu credible production exposure, chuyển sang security/privacy incident process.
4. Hạn chế đường lộ: rollback endpoint, revoke overly broad grants, block egress hoặc disable unsafe feature theo quyền và availability constraints.
5. Xem actual recipients, logs, exports, caches, retries, backups và derived copies.
6. Preserve minimum authorized forensic evidence dưới case scope, không nhân raw data vào tickets.
7. Phân biệt confirmed disclosure, possible/unverified recipients và negative attempts.
8. Khắc phục root cause: policy composition, missing check, cached decisions, schema drift, bypass role hoặc routing.
9. Test regression trên actual boundaries; xác minh positive workflows không bị phá.
10. Báo verified cleanup/restriction level, residual copies và owner.

### 41.3. Một test fail không luôn là breach đã xảy ra

Test trên dữ liệu synthetic cho thấy một đường có thể bị bypass; cần điều tra activity/log evidence trước khi kết luận data production đã lộ. Nhưng không chờ proof full breach để đóng đường nguy hiểm nếu risk cao.

### 41.4. Không chỉ sửa HTTP response

Một endpoint 403 sau fix nhưng old file export, search index hoặc webhook retry còn dữ liệu phải được review theo graph/copy scope. Kiểm root cause cả producer và downstream.

### 41.5. Đừng vô hiệu audit để gỡ lỗi

Nếu audit sink làm test fail vì chứa raw PII, sửa safe logging hoặc scoped evidence chứ không tắt logging/vô hiệu hóa detector mà không có approval.

## 42. Case study: nền tảng Order Platform đa tenant

### 42.1. Bối cảnh

Một Spring Boot Order Platform đa tenant có:
- Orders and Customers database.
- Support tickets và role ASSIGNED_SUPPORT.
- Delivery partner gateway.
- Kafka-style events, outbox và retry/DLQ.
- Redis-like cache, search service và BI warehouse.
- Object exports, backups/PITR.
- Security audit và AI-assisted ticket summary.

Dữ liệu, roles và provider names ở đây hoàn toàn synthetic.

### 42.2. Những dữ liệu phải bảo vệ

~~~text
orders:
  orderRef, tenantRef, customerRef, orderStatus, totalAmount,
  paymentProviderToken, shippingAddress, placedAt

support_tickets:
  ticketRef, tenantRef, assignedAgentRef, safeSummary,
  privateNotes, attachments

fraud_cases:
  caseRef, orderRef, riskScore, restrictedReason

events:
  orderRef, tenantRef, status, occurredAt
  (should not include full customer entity by default)
~~~

### 42.3. Access policy được duyệt trong case

| Principal | Action | Allowed subset | Conditions |
|---|---|---|---|
| Customer owner | READ_ORDER_STATUS | orderRef/status | Own order/tenant |
| Assigned support | READ_TICKET_SUMMARY | Safe summary | Active assignment/purpose |
| Fraud reviewer | READ_RISK_CASE | Restricted case fields | Case-specific approval |
| Delivery partner | READ_ASSIGNED_DELIVERY | Minimal stop/status | Current assignment |
| BI analyst | READ_KPI_AGGREGATE | Reviewed aggregates | Disclosure safe |
| Test developer | RUN_MIGRATION_TEST | Synthetic/approved subset | Isolated env |
| Backup operator | RESTORE | Approved recovery image | Protected DR workflow |
| Unassigned support | READ_PRIVATE_NOTE | None | Deny |
| Customer A | READ_TENANT_B | None | Deny |

### 42.4. Những lỗi phát hiện ban đầu

1. GET /orders/{id} chỉ kiểm role CUSTOMER.
2. GraphQL order.customer trả nested email dù REST status endpoint chỉ có status.
3. Redis cache key orderRef không gắn tenant/field entitlement.
4. READ_ALL Kafka consumer lọc tenant trong handler sau poll.
5. Support console cho export all tickets.
6. BI warehouse staging có raw shippingAddress.
7. Audit logger ghi toàn CustomerEntity trong exception.
8. Backup operator có cloud storage DOWNLOAD broad.
9. Optional AI assistant retrieve notes từ tenant khác do search index thiếu security filter.
10. Revoked assignment vẫn cho phép delayed webhook gửi partner cũ.

### 42.5. Test graph

~~~mermaid
flowchart TD
    T["Synthetic tenant A/B test fixtures"] --> API["REST and GraphQL PEP tests"]
    T --> DB["App role and RLS DB tests"]
    T --> CACHE["Cache and search tests"]
    T --> BROKER["Event and broker ACL tests"]
    T --> EXP["Export and webhook egress tests"]
    T --> DR["Backup/restore isolation tests"]
    API --> E["Safe evidence with expected/observed decisions"]
    DB --> E
    CACHE --> E
    BROKER --> E
    EXP --> E
    DR --> E
    E --> G{"Critical authorization pass?"}
    G -- "No" --> R["Fix and rerun affected data flow"]
    G -- "Yes" --> C["Controlled release and runtime drift monitor"]
~~~

### 42.6. Test 1 — BOLA

Customer A requests ORDER_B1; response must not disclose tenant B bytes or create export. Customer A requests ORDER_A1; returns orderRef/status only. Both tested together to avoid deny-all false pass.

### 42.7. Test 2 — nested fields

GraphQL query for order.customer.email under customer A: allowed only if contract specifically permits that data, otherwise deny/omit; cross-tenant nested fields never accessible. Inspect GraphQL errors/extensions for accidental values.

### 42.8. Test 3 — cache

Warm cache as assigned support A for TICKET_A1; switch to support B unassigned; B must not get cached A result. Revoke A and verify current authorization semantics.

### 42.9. Test 4 — streaming and webhook

Publish synthetic event tenant B; consumer A must not receive raw bytes at broker boundary. Revoke partner A assignment before delayed webhook send; no external request to A after policy requires current check.

### 42.10. Test 5 — export and warehouse

BI analyst can obtain approved aggregate but cannot export raw address/email from warehouse or signed object URL. Test SQL role, BI view, file generation, download and optional third-party sink.

### 42.11. Test 6 — AI/RAG

Support agent assigned ticket A cannot retrieve tenant B notes via vector index, even if model prompt says not to reveal. Test retrieval results/chunk IDs and tool invocation before model response.

### 42.12. Test 7 — DR

Backup operator can restore approved synthetic snapshot in enclave but cannot download production image. Recovery must apply current roles/label/deletion state before serving endpoints.

### 42.13. Evidence matrix

~~~text
Policy version: ACCESS_DATA_V3
Fixtures: two synthetic tenants, assigned/unassigned roles
Approved positive:
  own order minimal read
  assigned ticket safe read
  allowed BI aggregate
  isolated DR restore
Critical negative:
  cross-tenant, raw fields, mass assignment
  cache/session, external export, broker delivery
  AI retrieval, revoked partner, policy timeout
Observed:
  actual responses, queues, DB roles, files and test sinks
Unverified:
  provider-internal backups and offline external exports
~~~

### 42.14. Kết luận case study

Không thể chứng minh access policy chỉ bằng một interceptor Spring Security. Phải xác minh **tất cả các representation có thể được đọc hoặc xuất**, bao gồm consumers/replicas và phụ thuộc thời gian. Một quyền hợp lệ cũng phải tối thiểu hóa field/purpose, không chỉ xác thực actor.

## 43. Sai lầm thường gặp khi test access policy

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ test unauthenticated 401 | Bỏ qua BOLA của user hợp lệ | Authorized wrong-resource tests |
| Chỉ check role SUPPORT | Bỏ tenant/case ownership | ABAC/ReBAC/Purpose oracle |
| Chỉ assert HTTP 403 | Data đã được enqueue/export | Side-effect/sink assertions |
| Chỉ test DENY | Deny-all giả an toàn | Positive tests |
| Dùng cùng code policy làm expected | Oracle cùng bug | Independent reviewed matrix |
| Gắn ADMIN luôn cho mọi test | Che least privilege | Actual role fixtures |
| Fake role header là authority | Privilege spoof | Verified identity |
| RLS test bằng superuser | Kết quả lệch app role | Role-specific integration |
| HTTP đúng nên DB backup an toàn | Bypass access path | Snapshot/restore tests |
| Group ID là bảo mật tenant | Consumer vẫn nhận raw | Broker ACL and pre-filter |
| Consumer drop sau poll là không disclosure | Bytes đã tới consumer | Delivery boundary tests |
| Chỉ kiểm JSON body | Headers/metadata/logs leak | Full serialized bytes |
| Masked nghĩa data public | Linkability | Risk/fieldset checks |
| Label NULL không bị cấm | Fail-open | Unknown-label gate |
| Không có quyền EXPORT nhưng URL vẫn share | Alternate path | Action-specific tests |
| Cache theo resource ID duy nhất | Cross-user leakage | Scoped cache key/invalidation |
| Test với một tenant | Không phát hiện multi-tenant bug | At least 2 tenants |
| Test role trước revoke, không sau | Stale access | Time/race tests |
| Fake clock không nối policy engine | Expiry test giả | Shared deterministic time source |
| API query parameterize là đủ | BOLA vẫn có | Ownership/tenant checks |
| REST pass nhưng GraphQL chưa test | Alternate data exposure | PEP inventory |
| Mock PDP always DENY | Chưa test actual PEP | E2E integration |
| Không test error middleware | Logs chứa raw | Failure-path tests |
| Test report in real token | CI leak | Synthetic fixture and safe logs |
| Product trial credential = prod | Config/terms khác | Environment-specific results |
| Mutation score = secure | Untested IAM/provider paths | Scope reporting |
| Count tests PASS = coverage | Critical boundary không test | Required dimension matrix |
| Policy doc có DENY là đủ | Runtime drift | Actual configuration checks |
| Read role có thể restore tùy ý | Copy bypass | Privileged workflow scopes |
| Source delete là mọi copy sạch | Backup/cache/export remain | Lifecycle evidence |
| Backend unavailable, no leaked marker | Sink tắt tạo false pass | Activation heartbeat |
| Revoke API token nghĩa xóa data | Recipient local copies còn | Separate deletion lifecycle |
| Không có response content là deny | Có thể empty broken fixture | Positive verified seed |
| Exception log dump full entity | Secondary leak | Safe structured logging |
| Onboarding developer READ_ALL để test | Blast radius lớn | Synthetic/least privilege |

## 44. Bài tập thực hành: từ policy đến test oracle

**Bài toán:** Một nền tảng đào tạo thương mại đa tenant triển khai orders, support tickets, fraud review, analytics, Kafka events, external notification và backup. Product team thêm GraphQL export và AI ticket summarization.

### 44.1. Nhiệm vụ

1. Viết policy matrix cho CUSTOMER, SUPPORT, FRAUD, ANALYST, PARTNER và OPERATOR.
2. Gắn classification/purpose/recipient/fieldsets cho orders, tickets, addresses và fraud notes.
3. Tạo hai tenant synthetic, owner và assignment thay đổi.
4. Viết ít nhất ba negative BOLA tests và hai positive owner reads.
5. Viết một mass assignment test cho tenantRef và riskScore.
6. Kiểm REST và GraphQL nested field bị deny đồng nhất.
7. Thêm test PostgreSQL app role/RLS và connection pool reuse.
8. Thêm test broker READ, consumer group và retry/DLQ.
9. Tạo test cache warm-by-A/read-by-B.
10. Thêm job export async, signed URL và actual file-content assertions.
11. Thêm current assignment test với fake clock/event barrier.
12. Thêm test label UNKNOWN và schema field mới.
13. Thêm RAG retrieval test không trả tenant khác.
14. Thêm test logs/traces không chứa synthetic secret markers.
15. Thêm approved break-glass/expiry audit case.
16. Thêm restore test current labels/revocation/deletion ledger.
17. Thiết kế property test bất biến cross-tenant.
18. Tạo ít nhất bốn targeted mutations và chứng minh suite bắt chúng.
19. Báo coverage theo actor/resource/action/field/PEP; nêu unverified.
20. Lập runbook triage nếu phát hiện actual authorization bypass.

### 44.2. Gợi ý đáp án

~~~text
Policy:
  CUSTOMER can READ own order status, not payment tokens.
  SUPPORT can READ assigned case safe fields, not other tenants.
  FRAUD has case-specific approval for restricted fraud fields.
  ANALYST sees reviewed aggregates, not raw contacts.
  PARTNER sees only current assigned delivery projection.
  BACKUP_OPERATOR restores only in approved enclave.

Tests:
  wrong-tenant and wrong-object denied
  allowed owned/assigned records succeed
  extra fields omitted at real serializer
  cache and search respect current grants
  broker and external egress block unauthorized bytes
  expired/revoked grants are not reused
  DB roles and restore privilege checked independently
  logs/DLQ/CI contain only synthetic safe evidence

Evidence:
  independent oracle version + policy/build version
  actual observed PEP and recipient path
  allowed fields, denied side effects
  unknown provider copies and untested boundaries
~~~

### 44.3. Tiêu chí nghiệm thu

- Policy oracle có owner/phê duyệt và không dùng chính implementation làm chuẩn.
- Synthetic fixtures có nhiều tenants và positive/negative relationships.
- Tests kiểm response, effective DB/broker permissions và downstream side effects.
- Unknown classification/entitlement không mở rộng quyền.
- Positive workflows còn hoạt động.
- CI có trigger theo schema/IAM/policy changes.
- Coverage có denominator theo PEP, không chỉ test count.
- Logs/test reports không lộ raw production data.
- Restore và retention limitations được báo trung thực.

## 45. Checklist kiểm thử Access policy

- [ ] Đã xác định mọi actions: READ, UPDATE, DELETE, EXPORT, SHARE, RESTORE, REPLAY.
- [ ] Mọi data assets/fields/copies in-scope có classification/owner/purpose.
- [ ] Có approved decision matrix theo role, tenant, resource, field và context.
- [ ] Test oracle độc lập với policy code/decision engine.
- [ ] Có synthetic fixtures ít nhất hai tenants và owners khác nhau.
- [ ] Không dùng secrets, customer data hoặc active credentials production trong tests.
- [ ] Positive tests assert approved records/fields thực sự trả về.
- [ ] Negative tests assert không disclosure và không side effects.
- [ ] Authentication tests gồm invalid token, issuer/audience và expiry.
- [ ] Client-provided role/tenant/purpose không được tin làm authority.
- [ ] RBAC, ABAC, ReBAC và purpose combinations được kiểm.
- [ ] BOLA/IDOR coverage cho URL IDs, nested resources, bulk/search/pagination.
- [ ] BFLA coverage cho admin, support, export và privileged functions.
- [ ] Mass assignment không sửa role, tenant, risk, classification.
- [ ] Field-level allowlist/omission/masking tests trên actual bytes.
- [ ] UNKNOWN/stale label không tự coi là PUBLIC.
- [ ] GraphQL/gRPC/WebSocket/SSE paths được inventory và test khi có.
- [ ] Authorization thực thi đúng ở service và background jobs.
- [ ] SQL roles, RLS, views, bypass/owner privileges được kiểm thực tế.
- [ ] Connection pool reuse không giữ tenant context cũ.
- [ ] Broker ACL, topic/queue, consumer groups và DLQ được kiểm tại delivery boundary.
- [ ] Consumer filtering sau poll không được coi như chặn disclosure.
- [ ] CDC before-images/snapshots có restrictions và audience-scope.
- [ ] Cache keys, search snippets và RAG retrieval tôn trọng quyền hiện tại.
- [ ] Async exports, object downloads, signed URLs và external recipients có policy riêng.
- [ ] Policy DENY không tạo queued webhook/export/DB mutation.
- [ ] PDP/PIP unavailable, UNKNOWN và invalid attributes có safe behavior.
- [ ] Timebox, expired approval, revoke và race conditions được kiểm.
- [ ] Authorization cache stale không cấp lại revoked privileges ngoài approved semantics.
- [ ] Break-glass/JIT có case, approval, scope, audit và expiry.
- [ ] Logs/traces/error responses/metrics không chứa forbidden raw markers.
- [ ] Đã kích hoạt test sinks/collectors trước negative assertions.
- [ ] Backup operator READ/RESTORE/DOWNLOAD/SHARE actions tách biệt.
- [ ] DR restore áp current IAM, label, retention và deletion restrictions.
- [ ] Test/staging data synthetic-first, có provenance và cleanup.
- [ ] Có property-based invariants và targeted mutation tests theo risk.
- [ ] Differential checks giữa REST/GraphQL/DB/search/export khi applicable.
- [ ] CI trigger khi route/role/field/purpose/recipient/provider/IAM đổi.
- [ ] Runtime drift monitoring so expected với effective grants.
- [ ] Failed tests được triage, không đổi oracle chỉ để xanh pipeline.
- [ ] Policy exceptions có owner, hạn, review và mitigation.
- [ ] Coverage báo denominators theo PEP/actions/data classes.
- [ ] NOT_RUN/UNVERIFIED/NOT_APPLICABLE khác PASS.
- [ ] Evidence nêu checked sinks, limitations và residual copies.
- [ ] Incident runbook cho wrong-tenant exposure, leak và privilege escalation.
- [ ] Nội dung bài chỉ là technical write, không phải specialist QA/production certification.

## 46. Tổng kết

**Test access policy** là hoạt động chứng minh một hệ thống áp đúng ranh giới truy cập dữ liệu **cho từng chủ thể, tenant, resource, action, field, purpose, recipient và thời điểm**, trên toàn bộ các đường dữ liệu có thể bị đọc hoặc chia sẻ.

Những nguyên tắc quan trọng nhất:

1. **Kiểm policy từ một oracle độc lập.** Không dùng chính code đang test để quyết định kết quả kỳ vọng.
2. **Không chỉ kiểm role hay HTTP status.** Ownership, tenant, classification, field, purpose và effective side effects đều quan trọng.
3. **Tách positive với negative tests.** Người đúng quyền phải đọc được tối thiểu dữ liệu cần; người sai quyền không được nhận bytes hoặc làm side effects.
4. **Kiểm tất cả PEP.** REST/GraphQL/SQL, broker/CDC, cache/search, BI/RAG, exports/logs, backups và providers có thể là bypass.
5. **UNKNOWN không tự ALLOW.** Thiếu label, thiếu entitlement hoặc policy unavailable cần handling được phê duyệt.
6. **Field minimization là một phần của access control.** PERMIT READ_STATUS không cho quyền nhận full customer object.
7. **Quyền thay đổi theo thời gian.** Cần test revocation, cached grants, delayed side effects, retries, replay và restore.
8. **Kiểm failure paths và audit.** DENY không bảo vệ được nếu raw secrets xuất qua logs, DLQ hoặc error response.
9. **Chỉ số có mẫu số và boundary.** 100 tests PASS không chứng minh mọi endpoint, DB role và third-party copy đều được bảo vệ.
10. **Test an toàn và báo trung thực.** Dùng synthetic fixtures, actual checked sinks, nêu provider/internal copies chưa xác minh; không tự khẳng định production compliance.

**Ghi nhớ:** Khi thấy một access test trả 403, hãy hỏi tiếp **“dữ liệu có thực sự không đến các kênh khác không, còn field nào bị lộ qua headers/cache/search/exports, chính sách có đúng ở database và worker không, và quyền đã thu hồi còn hiệu lực trong queues, snapshots hay recipient copies không?”**. Một bộ test tốt kết hợp **policy oracle, data-flow inventory, negative/positive cases, runtime enforcement, lifecycle và evidence theo phạm vi**, thay vì chỉ xác nhận endpoint trả một mã trạng thái.
