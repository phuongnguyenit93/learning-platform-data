# Regulatory evidence: bằng chứng tuân thủ cho hệ thống phân quyền

Một hệ thống có thể có RBAC, ABAC, policy engine và audit log, nhưng khi người kiểm toán hỏi **“Chứng minh một nhân viên đã bị thu hồi quyền đúng lúc, chính sách gán role đã được phê duyệt, và dữ liệu tenant B không thể được xem bởi tenant A trong kỳ đánh giá”**, nhóm vận hành vẫn có thể không trả lời được. Nguyên nhân thường không phải thiếu hoàn toàn cơ chế bảo mật mà là thiếu **bằng chứng kiểm chứng được**, có phạm vi, thời gian, nguồn gốc và cách liên hệ tới yêu cầu kiểm soát.

**Regulatory evidence** trong authorization là tập các hồ sơ, dấu vết hệ thống và kết quả kiểm tra dùng để chứng minh một yêu cầu liên quan đến phân quyền đã **được thiết kế và vận hành** theo mục tiêu kiểm soát. “Có log” chưa đồng nghĩa “đã chứng minh kiểm soát”. Bằng chứng cần trả lời **ai, được phép làm gì, trên tài nguyên nào, theo chính sách nào, tại thời điểm nào, với sự phê duyệt nào, và kết quả thực tế là gì**.

Bài thuộc chương **Governance** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, gắn với mô hình **subject – action – resource – context**, phân biệt authentication/authorization, quyền RBAC/ABAC, quyền cấp đối tượng và tenant, thực thi tại server, quản lý policy, kiểm toán và kiểm thử BOLA/IDOR. Bài tập trung vào xây dựng bằng chứng cho các yêu cầu pháp lý, hợp đồng, tiêu chuẩn và kiểm toán nội bộ; **không thay thế ý kiến pháp lý hoặc diễn giải của đơn vị đánh giá**.

Ví dụ xuyên suốt: nền tảng SaaS quản lý tài liệu cho tenant A/B. Người dùng `editor-A` chỉ sửa tài liệu A do mình sở hữu và chưa khóa; `tenant_admin-A` được quản lý membership trong tenant A nhưng không tự có quyền trên tenant B. Tổ chức cần chứng minh các quyền này được thiết kế, triển khai, giám sát, kiểm tra và thu hồi theo quy trình.

## 1. Mục tiêu học tập và phạm vi bằng chứng

Sau bài học, người học có thể:

- Chuyển một yêu cầu quản trị quyền thành **control objective**, các tiêu chí đo được và bằng chứng cần thu thập.
- Phân biệt **bằng chứng thiết kế** (*design effectiveness*) với **bằng chứng vận hành** (*operating effectiveness*).
- Xây dựng chuỗi liên kết `request → subject → policy revision → decision → enforcement → action outcome` mà không suy diễn rằng `Permit` đồng nghĩa nghiệp vụ đã commit.
- Thu thập bằng chứng vòng đời quyền: phê duyệt, cấp role, thay đổi, kiểm tra định kỳ, thu hồi, ngoại lệ và quyền khẩn cấp.
- Chứng minh ranh giới tenant, object-level authorization và ABAC bằng test và nhật ký từ server.
- Bảo vệ integrity, provenance, confidentiality, retention và khả năng tái kiểm chứng của hồ sơ.
- Tránh các cách báo cáo sai: chỉ trình ảnh chụp UI, dùng số HTTP 403 làm bằng chứng tuyệt đối, hoặc chọn mẫu mà không biết tổng thể.

Một **evidence package** tốt không phải càng nhiều file càng tốt. Nó là tập hồ sơ **đủ để một bên độc lập hiểu yêu cầu, tái kiểm tra phép suy luận và xác định giới hạn của kết luận**.

## 2. Bằng chứng, kiểm soát và yêu cầu khác nhau thế nào?

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Requirement** | Nghĩa vụ hoặc kỳ vọng đến từ luật, hợp đồng, policy nội bộ, tiêu chuẩn | “Chỉ người có thẩm quyền được quản lý quyền truy cập” |
| **Control objective** | Kết quả bảo mật mong muốn | Mọi role cấp thêm có yêu cầu hợp lệ và phê duyệt đúng thẩm quyền |
| **Control design** | Cơ chế được thiết kế để đạt mục tiêu | Workflow phê duyệt, separation of duties, PDP/PEP, audit |
| **Control operation** | Cơ chế thực sự vận hành trong khoảng thời gian đánh giá | 100 yêu cầu cấp role được xử lý qua quy trình phê duyệt |
| **Evidence** | Hồ sơ cho phép kiểm chứng thiết kế và vận hành | PR policy đã duyệt, ticket, log role-assigned, mẫu đối chiếu |
| **Finding/exception** | Trường hợp không đạt hoặc chưa đủ chứng minh | Cấp role mà thiếu phê duyệt, log bị thiếu 2 ngày |
| **Remediation** | Hành động sửa và xác nhận lại | Thu hồi role sai, sửa workflow, bổ sung regression test |

Ví dụ: ảnh chụp màn hình biểu mẫu có nút “Approve” chứng minh **UI có nút**. Nó không chứng minh tất cả lần cấp quyền đều phải đi qua sự phê duyệt, người phê duyệt có thẩm quyền, hoặc một API phụ không thể bỏ qua workflow. Để chứng minh vận hành, cần liên kết **population của những lần thay đổi role** với **request, approval và outcome** trong khoảng thời gian đã định nghĩa.

### 2.1. Design effectiveness và operating effectiveness

- **Design effectiveness:** Cơ chế có khả năng ngăn/nghiên cứu rủi ro nếu hoạt động như mô tả không? Chứng cứ: sơ đồ kiến trúc, chính sách phê duyệt, PEP ở server, mô hình role, câu lệnh policy, test design.
- **Operating effectiveness:** Trong kỳ đánh giá, cơ chế có hoạt động ổn định và đúng như thiết kế không? Chứng cứ: sự kiện gán/thu hồi role, logs, review sign-off, mẫu request, audit trail, kết quả tự động hóa theo từng lần chạy.

Có một policy file đúng **không** chứng minh phiên bản đó đã triển khai đến toàn bộ instance. Một log `deny` **không** chứng minh những đường không tạo log đã được bảo vệ. Cần bằng chứng bao phủ các đường đi và nguồn dữ liệu chính.

## 3. Ánh xạ framework mà không nhầm lẫn phạm vi

Tên framework không phải một “bảng tick” có thể áp dụng vô điều kiện. Hãy xác nhận hệ thống và kỳ đánh giá thuộc nghĩa vụ nào, rồi ánh xạ yêu cầu cụ thể theo bản kiểm soát đã thống nhất với đội compliance/pháp chế/khách hàng.

| Nguồn yêu cầu có thể gặp | Chủ đề thường liên quan đến authorization | Nhóm bằng chứng có ích |
| --- | --- | --- |
| Chính sách an ninh nội bộ | Least privilege, role owner, quy trình cấp/thu hồi | Role catalog, ticket phê duyệt, access review |
| SOC 2 theo phạm vi đánh giá | Logical access, thay đổi, monitoring, trách nhiệm vận hành | Control narrative, policy revision, evidence hoạt động trong kỳ |
| ISO/IEC 27001 và bộ kiểm soát liên quan | Identity, access rights, privileged access, logging, change management | Control mapping, review, risk treatment, log và biên bản |
| PCI DSS nếu hệ thống thuộc phạm vi dữ liệu thanh toán | Hạn chế quyền, tài khoản và truy vết truy cập | Phạm vi dữ liệu, kiểm soát truy cập và log theo yêu cầu áp dụng |
| Quy định bảo vệ dữ liệu cá nhân nếu áp dụng | Phân quyền, bảo mật, tối thiểu hóa dữ liệu và trách nhiệm xử lý | Data access register, policy, incident evidence, retention |
| Hợp đồng khách hàng/đòi hỏi tenant isolation | Cách ly dữ liệu khách hàng | Architecture, BOLA tests, policy, bằng chứng thử cross-tenant |

Những liên hệ trên là **định hướng**, không phải khẳng định một chứng từ đơn lẻ đã đáp ứng một điều khoản cụ thể. Số hiệu điều khoản, thời gian lưu bằng chứng, điều kiện sampling, phạm vi hệ thống và tiêu chuẩn kiểm toán cần được xác nhận theo **phiên bản và cam kết thực tế**. Không tạo “giấy chứng nhận tuân thủ” chỉ từ một bài test passing.

## 4. Lập control inventory và chuỗi truy vết

Một **control inventory** là danh mục các kiểm soát, có owner và liên kết tới bằng chứng. Các trường tối thiểu:

- `controlId`, mục tiêu, rủi ro được giảm và framework/requirement tương ứng.
- Phạm vi: application, environment, tenant hoặc nhóm tài nguyên.
- Owner vận hành và người chịu trách nhiệm phê duyệt.
- Loại kiểm soát: preventive, detective, corrective; manual hoặc automated.
- Tần suất: theo request, theo sự kiện, định kỳ hoặc khi thay đổi.
- Evidence source, schema/version, thời gian, nơi lưu, retention, quyền đọc.
- Phép kiểm chứng, mẫu kiểm tra, mức độ bao phủ và quy trình xử lý exception.

Ví dụ:

| Control ID | Mục tiêu | Bằng chứng thiết kế | Bằng chứng vận hành |
| --- | --- | --- | --- |
| `AUTH-C01` | Chỉ cấp role có phê duyệt | Quy trình JML, SoD policy | Ticket + approval + role assignment event |
| `AUTH-C02` | Thu hồi role trong thời hạn yêu cầu | Revocation policy, cache freshness | Revoke event, post-revoke deny test, timestamp |
| `AUTH-C03` | Tenant/object isolation tại server | PEP/PDP design, RLS/DB scope | Cross-tenant test + runtime decision log |
| `AUTH-C04` | Thay policy có review và rollback | Policy repository process | PR, CI checks, approver, revision deployed |
| `AUTH-C05` | Quản lý quyền cao và break-glass | Privileged access runbook | Approval, TTL, session audit, post-use review |
| `AUTH-C06` | Theo dõi hành động nhạy cảm | Event contract, audit retention | Decision event + committed action event |
| `AUTH-C07` | CI/CD workload có quyền tối thiểu | OIDC trust/permission policy | Assume-role events, deploy target, revision |
| `AUTH-C08` | Định kỳ rà soát quyền còn cần thiết | Review procedure | Population snapshot, reviewer decisions, remediation |

**Quy tắc cốt lõi:** mỗi control phải có **câu hỏi có thể bác bỏ**. Ví dụ `AUTH-C02`: “Trong kỳ đánh giá, có trường hợp membership đã bị revoked nhưng tài khoản vẫn thực hiện `document:update` sau ngưỡng được phép hay không?” Nếu không có cách kiểm thử hoặc đối chiếu dữ liệu, control objective còn mơ hồ.

## 5. Xây chuỗi bằng chứng end-to-end

Mỗi bằng chứng cần được đặt vào đúng giai đoạn của vòng đời quyết định:

```mermaid
flowchart TD
    R[Requirement + control objective] --> P[Approved policy revision]
    P --> G[Role / grant and tenant membership]
    G --> Q[Authenticated request + resource facts]
    Q --> D[PDP decision and PEP enforcement]
    D -->|Deny| N[Rejected request and decision audit]
    D -->|Permit| A[Guarded action / transaction]
    A --> O[Commit outcome + business audit]
    P --> C[Change review + deployment evidence]
    G --> J[JML / role review evidence]
    N --> E[Evidence collection pipeline]
    O --> E
    C --> E
    J --> E
    E --> V[Integrity, provenance, completeness checks]
    V --> S[Access-controlled evidence store]
    S --> I[Reviewer / auditor and findings]
```

Cần ít nhất hai góc nhìn:

1. **Control-plane evidence:** ai thay đổi chính sách, role mapping, quyền cloud, quyền DB, credential và cấu hình PEP.
2. **Data-plane evidence:** request thực sự được xác thực, authorization engine trả gì, service đã chặn hay thực thi, tài nguyên thực thay đổi thế nào.

Ví dụ `role.assign` được phê duyệt trong ticket không chứng minh user được gán role **đúng**; phải có event áp dụng thành công và trạng thái quyền sau thay đổi. Ngược lại, thấy role xuất hiện trong DB không tự chứng minh đã có phê duyệt.

## 6. Một quyết định quyền cần ghi những dữ kiện gì?

Sự kiện authorization cần đủ để giải thích quyết định tại thời điểm phát sinh, nhưng không nên chứa toàn bộ token, dữ liệu cá nhân hoặc bí mật chính sách.

| Trường | Vai trò trong bằng chứng | Lưu ý |
| --- | --- | --- |
| `eventId`, `requestId` | Định danh và tương quan | Không dùng như bằng chứng tự thân về tính toàn vẹn |
| `timestamp`, nguồn thời gian | Xác định trình tự và thời điểm | Đồng bộ đồng hồ, có thể có sai lệch |
| `subjectId` hoặc pseudonym | Chủ thể được xét quyền | Tránh công bố định danh rộng hơn cần |
| `tenantId` | Phạm vi quyền | Lấy từ context tin cậy, không chỉ từ request body |
| `action` | Quyền được kiểm tra | `document:read` khác `document:export` |
| `resourceType`, `resourceId` | Đối tượng cụ thể | Đúng resource đã truy xuất tại server |
| `resourceVersion`, attributes reference | Chứng minh ngữ cảnh ABAC | Không ghi dữ liệu nhạy cảm thô |
| `policyRevision`, `grantsVersion` | Phiên bản rule/grant được dùng | Cần tra được snapshot tương ứng |
| `decision`, `reasonCode` | Permit, Deny, NotApplicable, Indeterminate | Có ý nghĩa khác HTTP status |
| `enforcementPoint` | Nơi quyết định được áp dụng | Cần bao phủ endpoint, bulk, worker |
| `traceId`, `serviceVersion` | Tương quan giữa các service | Giúp phát hiện đường không gọi PEP |

**Cảnh báo quan trọng:** `decision=Permit` không chứng minh transaction đã commit. Phải có **action outcome** riêng: `committed`, `rolled_back`, `failed`, `queued` hoặc kết quả bất đồng bộ thực tế. Với HTTP `202 Accepted`, việc tạo job chưa chứng minh file export đã được tạo đúng phạm vi.

Ngược lại, `Deny` và `Indeterminate` có thể đều không thực hiện hành động nhưng nguyên nhân khác nhau. Nếu audit ghi chung “user thiếu quyền” cho cả PDP timeout, báo cáo compliance sẽ che giấu sự cố vận hành.

## 7. Evidence cho quyền theo role, đối tượng và tenant

Một hệ thống RBAC đa tenant có thể lưu:

```text
principal: user-17
membership tenant-A: editor, active
membership tenant-B: viewer, active
action: document:update
resource: document-A-42
resource.tenantId: tenant-A
resource.ownerId: user-17
resource.locked: false
policyRevision: authz-21
decision: Permit
```

Đây là quyết định được phép **theo ví dụ chính sách**, không có nghĩa user luôn được sửa mọi tài liệu tenant A. Để chứng minh thực thi đúng cần kết hợp:

- Bản định nghĩa role/action được phê duyệt và phiên bản triển khai.
- Bản ghi membership/grant đúng tenant và trạng thái tại thời điểm request.
- Resource facts đáng tin cậy: `tenantId`, `ownerId`, `locked`, object grants, classification.
- Decision log có `action/resource` cụ thể và event phản ánh việc PEP đã thi hành.
- Kết quả server/DB hoặc event nghiệp vụ sau transaction.
- Negative tests chứng minh editor ở A không sửa được tài liệu người khác, tài liệu khóa hoặc tài liệu B.

**Một bảng role matrix không đủ để chứng minh object-level authorization**, vì role có thể hợp lệ nhưng tài nguyên nằm ngoài quyền. Với BOLA/IDOR, cần chứng cứ từ service/database scope và test đánh đổi ID giữa các tenant.

## 8. Evidence vòng đời nhân sự: Joiner–Mover–Leaver

Quyền thay đổi theo việc vào tổ chức, chuyển bộ phận, tham gia dự án, nghỉ việc, thay tenant hoặc vai trò. Đây là **JML** (*Joiner–Mover–Leaver*).

| Sự kiện | Dấu vết cần thu | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Joiner | Identity record, yêu cầu, phê duyệt, role granted, ngày hiệu lực | Role có phù hợp chức năng và đúng người phê duyệt? |
| Mover | Role trước/sau, owner mới, lý do đổi, thời điểm | Role cũ có được loại bỏ khi không còn cần? |
| Leaver | Termination signal, session/grant revoke, thời điểm | Mọi quyền tương ứng được thu hồi trong mục tiêu thời gian? |
| Tenant membership added | Tenant được phê duyệt, scope role, expiry | Có vô tình cấp quyền chéo tenant? |
| Temporary grant | Start/end, ticket, người cấp, quyền hẹp | Grant có tự hết hạn và được kiểm tra lại? |
| Privileged change | Role cấp cao, approval ngoài người yêu cầu, audit | Có separation of duties và phát hiện self-approval? |

Một **chuỗi bằng chứng đầy đủ** cho cấp quyền có thể gồm:

```text
requestId = AR-1042
  -> requester / business justification
  -> approverId / approvalTimestamp / decision
  -> identity + tenant + role + effective period
  -> provisioning task/run ID
  -> role.assign event / DB authoritative state
  -> independent check or reconciliation result
```

Nếu nguồn HR và IAM không đồng bộ, phải có cách phát hiện và xử lý sai lệch. Việc một ticket đã “Closed” không đủ chứng minh role đã được thu hồi; cần kiểm tra trạng thái tại nguồn quyền có hiệu lực và cửa sổ revocation.

## 9. Access review và recertification

Access review định kỳ cần người sở hữu ứng dụng/tài nguyên đánh giá liệu quyền đang cấp còn phù hợp hay không. Bằng chứng gồm **tổng thể được xem xét**, người review, kết quả và các remediation sau review.

Một review package nên có:

- Thời điểm chốt snapshot và hệ thống nguồn; nêu những tenant, group, service account và privileged role nằm trong phạm vi.
- Danh sách toàn bộ entitlement/membership/grant trong kỳ, không chỉ các trường hợp “reviewed”.
- Chính sách loại trừ, service accounts, quyền tạm thời, ngoại lệ và lý do.
- Người review được chỉ định và tiêu chuẩn độc lập khi cần.
- Từng quyết định `retain/revoke/modify`, dấu thời gian và minh chứng approval.
- Yêu cầu remediation và bằng chứng áp dụng; đánh dấu việc chưa khép kín.
- Đối chiếu **population count** ban đầu, số item đã review, số item chưa review và số đã sửa.

Ví dụ số liệu minh họa:

```text
Scope: production, tenant-A/B, privileged and business roles
Snapshot time: 2026-10-01T00:00:00Z
Total grants: 820
Reviewed: 812
Not reviewed: 8
Revoke requested: 27
Revocations executed: 25
Open remediations: 2
```

Không được ghi “100% reviewed” khi còn 8 grant chưa được review, hoặc “all revoked” khi còn 2 remediation đang mở. Một report tốt **nêu ngoại lệ minh bạch** và thời hạn xử lý, thay vì làm đẹp số liệu.

## 10. Privileged access, separation of duties và break-glass

Quyền cao như `tenant_admin`, `policy:edit`, `role:assign`, `audit:read`, cloud IAM admin, DB migration owner hoặc CI/CD deployer cần bằng chứng riêng vì hậu quả lớn.

| Kiểm soát | Bằng chứng cần có | Câu hỏi khó cần trả lời |
| --- | --- | --- |
| Privileged role assignment | Request, approval, principal, scope, TTL | Người yêu cầu có tự phê duyệt không? |
| Separation of duties (SoD) | Ma trận các chức năng xung đột, deny/prevention event | Người tạo policy có tự deploy mà không review? |
| Just-in-time access | Ticket/capability, thời gian bắt đầu/kết thúc | Quyền có hết hạn và bị thu hồi đúng không? |
| Break-glass access | Incident, người phê duyệt, MFA, scope/TTL, hành động đã làm | Có hậu kiểm độc lập và revoke không? |
| Database/cloud admin | IAM policy, SQL grant, access audit, role session | Có đường export snapshot vượt application policy? |
| CI/CD runner identity | OIDC trust, workflow/ref, cloud assumed role, artifact digest | Job PR chưa tin cậy có thể nhận quyền production không? |

Break-glass không có nghĩa `allow all` vô thời hạn. Chính sách khẩn cấp cần **được thiết kế trước**, có phạm vi, thời gian ngắn, chứng cứ lý do, thông báo và hậu kiểm. Trường hợp bất khả kháng không thể duyệt trước phải có cơ chế thay thế và phê duyệt sau được quy định rõ, không tự bịa ngoại lệ.

Nếu không có evidence việc thu hồi break-glass, kết luận “tài khoản quyền cao chỉ hoạt động tạm thời” chưa được chứng minh.

## 11. Bằng chứng thay đổi chính sách và triển khai

Một policy repository có thể dùng Git hoặc hệ thống versioned khác. Bằng chứng cho một thay đổi `document:update` nên liên kết:

1. **Change request:** yêu cầu nghiệp vụ, phân tích rủi ro, tác động tenant/role/action/resource.
2. **Policy diff:** rule nào được thêm/sửa/xóa, explicit deny hay combining algorithm có đổi không.
3. **Approval:** reviewer đúng thẩm quyền, phân tách với author khi quy trình yêu cầu.
4. **CI checks:** schema lint, policy unit tests, negative matrix tests, scan rule quá rộng, định dạng policy.
5. **Deployment artifact:** hash/revision, environment, actor/runner identity, run ID, rollout time.
6. **Runtime attestation:** instance/region/tenant áp dụng revision nào; phát hiện instance còn bản cũ.
7. **Monitoring và rollback:** deny/allow shifts, error rate, rollback hoặc follow-up nếu bất thường.

Ví dụ khi sửa policy cho phép `editor` sửa tài liệu được chia sẻ, không nên chỉ lưu “PR merged”. Cần test rằng `editor` **không** vì thế mà sửa tài liệu ngoài tenant hoặc tài liệu khóa. Một thay đổi `deny → permit` cần được đánh giá rủi ro nhiều hơn thay đổi chỉ cải tiến log.

Với policy dùng cache, cần chứng minh revision và grant epoch có hiệu lực trong **độ trễ tối đa đã công bố**; một số instance vẫn dùng phiên bản cũ sau hạn là ngoại lệ cần ghi nhận.

## 12. Bằng chứng kiểm thử BOLA/IDOR, ABAC và tenant isolation

Đối với hệ thống nhiều tenant, kiểm soát quan trọng là **mọi đường tới tài nguyên đều kiểm tra object/tenant tại server**. Bằng chứng nên kết hợp design review và negative testing qua các đường truy cập thực tế.

| Test ID | Subject | Action | Resource/context | Kỳ vọng | Evidence outcome |
| --- | --- | --- | --- | --- | --- |
| `AUTH-T01` | Editor A | `document:update` | Doc A, owner, unlocked | Permit | DB chỉ đổi doc A đó |
| `AUTH-T02` | Editor A | `document:update` | Doc A, non-owner | Deny | 403, DB không đổi |
| `AUTH-T03` | Admin A | `document:update` | Doc A, locked | Deny | DB không đổi |
| `AUTH-T04` | Editor A | `document:read` | Doc B, ngoài tenant | Deny/che giấu | Không rò nội dung/metadata B |
| `AUTH-T05` | Admin A | `document:delete` | Doc B | Deny/che giấu | Không có delete/event B |
| `AUTH-T06` | Viewer A, editor B | `document:update` | Doc A | Deny | Không dùng role B |
| `AUTH-T07` | Editor vừa revoke | `document:update` | Doc A, token còn hạn | Deny theo SLO revoke | Không đổi DB |
| `AUTH-T08` | User bất kỳ | `document:export` | Dataset có Doc B | Deny/filter theo policy | File không chứa Doc B |
| `AUTH-T09` | Editor A | Bulk update | Một doc allow + một doc deny | Atomic/partial theo contract | Item deny không bị đổi |
| `AUTH-T10` | User bất kỳ | Update khi PDP timeout | Không có Permit hợp lệ | Fail closed | Không đổi DB, có lỗi dependency |

Khi lưu kết quả test, cần ghi **môi trường, thời điểm, policy revision, test code revision, fixture, endpoint/transport, request ID, kết quả thực tế và hậu điều kiện DB/file/job**. Chỉ ghi “10/10 passed” thiếu chi tiết không đủ để một bên độc lập hiểu kiểm soát đã thử gì.

Không đưa tài liệu khách hàng thật vào fixture. Dùng ID và marker giả để chứng minh test chéo tenant mà không tự tạo rủi ro rò rỉ trong hồ sơ compliance.

## 13. Audit log không tự động là evidence đáng tin cậy

Một audit log cần trải qua **kiểm tra nguồn gốc, tính đầy đủ, tính toàn vẹn, thời gian và khả năng liên kết**.

| Thuộc tính chất lượng | Câu hỏi kiểm tra | Kiểm soát minh họa |
| --- | --- | --- |
| **Provenance** | Event đến từ service/PEP thật hay script tùy ý? | Authenticated producer, signed agent/channel |
| **Integrity** | Event có bị sửa/xóa sau khi ghi? | Write-once/immutable storage theo cấu hình, hash/signature, restricted admin |
| **Completeness** | Có request/sự kiện nào không được ghi? | Sequence/gap checks, outbox/queue lag, reconciliation |
| **Accuracy** | Actor/action/resource được gắn đúng không? | Schema validation, trusted request context |
| **Time** | Timestamp có lệch hoặc bị ghi trễ? | Đồng bộ đồng hồ, event time và ingest time |
| **Traceability** | Có nối được approval → grant → decision → outcome? | Correlation IDs, reference IDs, policy revision |
| **Availability** | Có thể truy xuất hồ sơ đúng kỳ kiểm toán? | Retention, backup, indexing và access control |
| **Confidentiality** | Evidence có lộ PII/token/secrets? | Data minimization, redaction, encryption, reviewer access |

**Hash không tự tạo tính xác thực.** Một SHA-256 của file chứng minh file so với hash đã lưu **không khác**, nhưng nếu người tấn công sửa cả file và hash, vẫn không phát hiện. Cần một nơi lưu hash/manifest đáng tin cậy, chữ ký số hợp lệ, khả năng chống sửa/xóa hoặc cơ chế đối chiếu độc lập tùy mức bảo đảm.

Tương tự, một “immutable bucket” cần được kiểm tra chính sách thực tế: quyền admin, retention lock, khả năng xóa, khóa mã hóa và các đường bypass có thể làm suy yếu giả định. Không kết luận bất biến chỉ từ tên cấu hình.

## 14. Thiết kế evidence record và package manifest

Bằng chứng thường được chuẩn hóa thành **metadata record** và **artifact gốc**. Một metadata record minh họa:

```json
{
  "evidenceId": "ev-auth-c02-2026-10-12-0042",
  "controlId": "AUTH-C02",
  "environment": "production",
  "scope": {
    "tenantId": "tenant-A",
    "application": "docs-service"
  },
  "period": {
    "start": "2026-10-01T00:00:00Z",
    "end": "2026-10-31T23:59:59Z"
  },
  "source": {
    "system": "identity-grants",
    "eventId": "grant-revoked-789",
    "requestId": "req-241",
    "schemaVersion": "1.0"
  },
  "claim": "Revocation was applied within the documented time objective",
  "collectedAt": "2026-11-01T03:00:00Z",
  "collectorVersion": "evidence-collector-v3",
  "artifact": {
    "path": "controls/AUTH-C02/revoke-sample.json",
    "sha256": "EXAMPLE_SHA256_REPLACE_WITH_REAL_DIGEST"
  },
  "review": {
    "result": "pending_independent_verification"
  }
}
```

Giá trị `sha256` ở trên là **placeholder, không phải digest hợp lệ**. Trước khi sử dụng, pipeline phải tính từ **đúng bytes của artifact** và lưu manifest ở nơi bảo vệ tính toàn vẹn.

Một evidence package có thể tổ chức như sau:

```text
audit-2026-q4/
  manifest.json
  controls/
    AUTH-C01/
      control-description.md
      population.csv
      sample-approvals.json
      reconciliation-result.json
    AUTH-C02/
      revocation-slo.md
      population.csv
      revoke-sample.json
      post-revoke-test-result.json
    AUTH-C03/
      policy-revision.json
      tenant-test-results.json
      architecture-diagram.svg
    AUTH-C04/
      approved-change-list.json
      deployment-revisions.json
      policy-diff.json
  exceptions/
    open-findings.csv
    remediations.json
  attestations/
    reviewer-signoffs.json
```

Cấu trúc là minh họa; **không tạo các file này trong bài học**. Package phải ghi rõ nguồn hệ thống, cách thu thập, thời gian và phạm vi lọc. Một ảnh chụp màn hình có thể là artifact bổ trợ, nhưng không thay thế dữ liệu có thể đối chiếu với nguồn thẩm quyền.

## 15. Bảo vệ evidence: lưu giữ, phân quyền và quyền riêng tư

Hồ sơ compliance có thể chứa danh sách user, role đặc quyền, tài nguyên, request patterns, thông tin khách hàng và lịch sử hoạt động. Vì vậy **bằng chứng cũng là dữ liệu nhạy cảm**.

Nguyên tắc bảo vệ:

- **Data minimization:** chỉ thu trường cần chứng minh control objective; dùng pseudonym/mã tham chiếu khi không cần tên người dùng thật.
- **Phân quyền người xem:** auditor chỉ xem evidence package trong phạm vi được giao; người vận hành không mặc nhiên được sửa bằng chứng sau khi kiểm tra.
- **Encryption:** mã hóa khi truyền và lưu; quản lý KMS/secret, tránh đưa key/token vào package.
- **Retention theo nghĩa vụ:** thời gian lưu tùy yêu cầu pháp lý, hợp đồng, policy và lịch audit áp dụng; không tự chọn một mốc cố định cho mọi tổ chức.
- **Legal hold và deletion:** phải có cơ chế lưu khi có yêu cầu hợp lệ, xóa/anonymize khi hết nghĩa vụ và không còn căn cứ giữ.
- **Chain of custody:** ai xuất, chuyển, mở, sửa hoặc phê duyệt package; phiên bản nào được gửi cho auditor.
- **Segregation:** dữ liệu tenant A không tự xuất hiện trong gói được phép chia sẻ cho tenant B.
- **Redaction có kiểm chứng:** che PII/secrets trên bản gửi bên ngoài, giữ mapping hoặc hồ sơ gốc ở kho kiểm soát nếu cần truy nguyên hợp lệ.
- **Secure transfer:** không gửi artifact qua kênh không bảo vệ hoặc cấp URL công khai không giới hạn thời gian.

Nếu có xung đột giữa một yêu cầu lưu hồ sơ và yêu cầu quyền riêng tư/xóa dữ liệu, phải đưa vào quy trình pháp chế và governance; không mặc định “audit cần” có nghĩa được giữ vô thời hạn.

## 16. Evidence-as-code: tự động hóa nhưng phải kiểm tra tính đúng đắn

**Evidence-as-code** là cách định nghĩa một số phép thu thập, kiểm tra và đóng gói bằng mã được quản lý phiên bản. Ví dụ trong pipeline hàng ngày/tuần:

```mermaid
flowchart LR
    A[Control inventory + approved scope] --> B[Scheduled collector]
    B --> C[Retrieve authoritative source events]
    C --> D[Normalize + redact + validate schema]
    D --> E[Reconcile source population and gaps]
    E --> F[Compute artifact digests + manifest]
    F --> G[Immutable / access-controlled store]
    G --> H[Independent review + sign-off]
    E -->|Exceptions| I[Finding / remediation workflow]
```

Phép thu thập có thể tự động hóa: export quyền hiện hành, lấy lịch sử role assignments, policy revisions, CI job attestations, audit event counts và test outcomes. Nhưng **không được để một script vừa tự sửa policy, vừa tuyên bố policy đúng, vừa tự ký xác nhận không có ngoại lệ**, khi chính sách yêu cầu review độc lập.

### 16.1. Ví dụ TypeScript: kiểm tra record và tạo manifest digest

Đây là ví dụ **kiểm tra metadata và tính toàn vẹn bytes ở mức đơn giản**. Không phải chứng nhận compliance, không thay thế xác minh producer, quyền, sự đầy đủ hoặc chữ ký bên ngoài.

```ts
import { createHash } from "node:crypto";

type DecisionEffect =
  | "Permit"
  | "Deny"
  | "NotApplicable"
  | "Indeterminate";

type DecisionEvidence = Readonly<{
  eventId: string;
  requestId: string;
  timestamp: string;
  subjectRef: string;
  tenantId: string;
  action: string;
  resourceRef: string;
  policyRevision: string;
  decision: DecisionEffect;
  enforcementPoint: string;
}>;

type EvidenceManifestEntry = Readonly<{
  controlId: string;
  artifactName: string;
  sha256: string;
  sizeBytes: number;
  generatedAt: string;
}>;

function validateDecisionEvent(input: DecisionEvidence): void {
  const required: string[] = [
    input.eventId,
    input.requestId,
    input.subjectRef,
    input.tenantId,
    input.action,
    input.resourceRef,
    input.policyRevision,
    input.enforcementPoint
  ];

  if (required.some(v => !v || v.trim().length === 0)) {
    throw new Error("MISSING_EVIDENCE_FIELD");
  }

  if (!Number.isFinite(Date.parse(input.timestamp))) {
    throw new Error("INVALID_TIMESTAMP");
  }

  const allowed: readonly DecisionEffect[] = [
    "Permit", "Deny", "NotApplicable", "Indeterminate"
  ];
  if (!allowed.includes(input.decision)) {
    throw new Error("INVALID_DECISION");
  }
}

export function makeEvidenceManifestEntry(input: {
  controlId: string;
  artifactName: string;
  artifactBytes: Uint8Array;
  generatedAt: string;
}): EvidenceManifestEntry {
  if (!input.controlId || !input.artifactName) {
    throw new Error("INVALID_MANIFEST_INPUT");
  }
  if (!Number.isFinite(Date.parse(input.generatedAt))) {
    throw new Error("INVALID_COLLECTION_TIME");
  }

  return {
    controlId: input.controlId,
    artifactName: input.artifactName,
    sha256: createHash("sha256")
      .update(input.artifactBytes)
      .digest("hex"),
    sizeBytes: input.artifactBytes.byteLength,
    generatedAt: input.generatedAt
  };
}

// Ví dụ sử dụng:
// 1. Lấy events từ nguồn thẩm quyền, kiểm provenance.
// 2. validateDecisionEvent(event) với từng record.
// 3. Đóng gói bytes đã redact/serialize ổn định.
// 4. Tạo manifest entry dựa trên ĐÚNG bytes đã lưu.
// 5. Lưu artifact và manifest vào kho có kiểm soát toàn vẹn.
// 6. Reviewer độc lập xác minh nguồn, phạm vi và exception.
```

**Giới hạn của mã ví dụ:**

1. `validateDecisionEvent` chỉ kiểm trường bắt buộc và định dạng cơ bản; không kiểm nguồn event, policy hiệu lực, scope và việc action bị chặn thật hay chưa.
2. Hàm tạo SHA-256 từ `artifactBytes`; digest chỉ có giá trị khi manifest/nguồn so sánh được bảo vệ độc lập, không tự xác nhận authenticity.
3. Nếu artifact chứa PII, phải redaction/anonymization **trước** bước đóng gói cung cấp cho auditor, theo một quy trình có thể truy nguyên và phê duyệt.
4. Bằng chứng được thu thập muộn có thể thiếu event do retention hoặc queue lag; pipeline phải báo **incomplete**, không ghi PASS chỉ vì những record tìm được đều hợp lệ.
5. `timestamp` parse được không chứng minh đồng hồ nguồn đáng tin; cần theo dõi event time, ingestion time và sai lệch.
6. Collector nên chạy bằng workload identity chỉ có quyền đọc tối thiểu, không phải cloud/database admin hoặc principal có quyền sửa nguồn.

## 17. Kiểm chứng tính đầy đủ: population, sampling và reconciliation

Một số lỗi governance xuất phát từ việc chỉ kiểm những gì đã được log: nếu endpoint bị thiếu audit hoàn toàn, mọi event trong log vẫn có thể “đúng” mà phạm vi bao phủ sai.

**Population** là tổng thể sự kiện/đối tượng thuộc phạm vi và kỳ đánh giá. Ví dụ tất cả role assignment xảy ra từ ngày bắt đầu đến cuối kỳ, không chỉ những ticket đã đóng.

Các bước:

1. **Xác định nguồn thẩm quyền:** bảng grant history, identity provider event, application audit, deployment ledger, HR event hoặc sự kiện từ queue.
2. **Chốt phạm vi và thời điểm:** production/staging, các tenant nào, policy revision nào, timezone và cut-off.
3. **Lấy population độc lập:** ví dụ mọi thay đổi role từ database/identity audit, sau đó tìm ticket/approval tương ứng.
4. **Reconcile:** tổng số record, ID trùng, thiếu, event đến muộn, retry, pending và các trường hợp không có matching approval.
5. **Chọn mẫu có lý do:** risk-based, theo tần suất, loại role, môi trường, đặc quyền hoặc yêu cầu auditor.
6. **Lưu phương pháp chọn mẫu:** seed/điều kiện chọn, list ID, tổng số và tiêu chí loại trừ để có thể tái tạo.
7. **Không tổng quát hóa quá mức:** sample sạch không chứng minh tuyệt đối tất cả action đúng; trình bày giới hạn và kết quả.

Ví dụ báo cáo đối chiếu:

| Chỉ số | Kết quả ví dụ |
| --- | ---: |
| Role changes ở nguồn thẩm quyền | 1.240 |
| Có ticket liên kết | 1.236 |
| Thiếu ticket link | 4 |
| Trong số có ticket, approval hợp lệ | 1.231 |
| Approval không hợp lệ/chưa rõ | 5 |
| Các ngoại lệ cần điều tra | 9 |

**Không được kết luận control PASS tuyệt đối khi còn 9 ngoại lệ chưa giải quyết.** Kết quả có thể là “đã thu bằng chứng; có các ngoại lệ mở” và kế hoạch xử lý theo mức độ rủi ro. Cần tránh double count khi một sự kiện nằm trong nhiều hạng mục; báo cáo rõ population và tiêu chí đếm.

## 18. Thực hành audit review với dữ liệu nhiều tenant

Khi một auditor yêu cầu bằng chứng “tenant A không thể truy cập dữ liệu B” trong giai đoạn nhất định, không đủ chỉ gửi ảnh chụp một request trả `403`.

Một evidence package cân bằng nên có:

| Thành phần | Vai trò |
| --- | --- |
| Threat model và mô tả boundary | Nêu tài sản, actor, tenant, API, queue, DB và đường phụ |
| Role/ABAC/object policy + revision | Nêu chính sách dự kiến và các rule cấm |
| Source code/review của PEP và repository scope | Chứng minh kiểm ở server, không chỉ UI |
| CI integration test với fixture A/B | Chứng minh negative path qua detail/bulk/search/export |
| Kết quả test và hậu điều kiện | DB/file/queue không đổi, không rò data |
| Runtime policy version và deployment ledger | Chứng minh bản được test trùng bản đang chạy |
| Access decision audit và monitoring | Bằng chứng thực thi và phát hiện sai lệch trong kỳ |
| Incident/exception review | Nêu sự cố, outage, bypass và cách xử lý nếu có |

Để đánh giá thời kỳ dài, cần chứng minh **kiểm soát tồn tại và vận hành trong suốt khoảng thời gian liên quan**, không chỉ tại một lần thử. Nếu có deployment thay policy giữa kỳ, mẫu test và logs cần bao phủ các phiên bản có hiệu lực.

Tránh đưa ID và nội dung thật của tenant B vào package được chia sẻ cho tenant A; dùng test marker giả hoặc reference được quản lý.

## 19. Xử lý finding, thiếu evidence và ngoại lệ

Không thể chứng minh một kiểm soát **không** có nghĩa chắc chắn kiểm soát đã thất bại. Ngược lại, việc kiểm soát được mô tả đẹp **không** có nghĩa nó đã vận hành đúng. Cần phân loại trung thực:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Verified effective** | Có bằng chứng hợp lệ trong phạm vi kiểm tra | Lưu và phê duyệt kết luận theo quy trình |
| **Control failed** | Bằng chứng cho thấy vi phạm rõ | Khoanh vùng, khắc phục, xem xét tác động và retest |
| **Insufficient evidence** | Không chứng minh được do thiếu/gãy dấu vết | Thu nguồn bổ sung; ghi giới hạn và risk |
| **Exception approved** | Lệch chính sách có chấp thuận hợp lệ | Scope, owner, lý do, expiration, compensating controls |
| **Remediation pending** | Đã ghi nhận, chưa sửa xong | Theo dõi SLA, owner, evidence sau sửa |
| **Not applicable** | Control không thuộc phạm vi đã chứng minh | Ghi rõ tiêu chí exclusion được duyệt |

Ví dụ khi audit exporter mất log 6 giờ, đừng tạo event giả hoặc suy ra “mọi hoạt động đều bị chặn”. Cần xác định hệ thống nguồn còn dữ liệu nào để khôi phục bằng chứng, quan sát queue/outbox, đối chiếu DB và ghi rõ khoảng thời gian thiếu log. Bất kỳ kết luận vận hành nào trong khoảng trống phải nêu **độ tin cậy và giới hạn**.

### 19.1. Root cause, owner và retest

Mỗi finding nên có:

- Mã, control ID, severity, hệ thống và tenant chịu ảnh hưởng.
- Thời điểm phát hiện, phạm vi và tác động đã chứng minh.
- Nguyên nhân gốc: policy sai, endpoint thiếu PEP, role scope sai, log pipeline mất dữ liệu…
- Owner, hành động khắc phục và thời hạn thực tế.
- Biện pháp giảm rủi ro tạm thời nếu cần.
- Bằng chứng kết quả sửa và retest độc lập.
- Phê duyệt đóng finding theo quy trình, không chỉ developer tự đánh dấu.

## 20. Bài tập: chuẩn bị evidence package cho kỳ đánh giá

Hệ thống giả lập `DocsGovernance` phục vụ tenant A/B. Chính sách:

- `viewer` được đọc tài liệu trong phạm vi được cấp, không được sửa.
- `editor` được sửa tài liệu mình sở hữu, trong tenant có membership active và khi `locked=false`.
- `tenant_admin` có thể quản lý membership tenant của mình, không được tự gán role global hoặc truy cập tenant khác.
- Thao tác `report:export` yêu cầu grant riêng và recent MFA nếu policy chỉ định.
- Mỗi thay đổi role phải có ticket và approver được ủy quyền.
- Quyền tạm thời cần có expiry và bằng chứng thu hồi.

Trong một kỳ đánh giá có 480 role changes, 12 role revocations, ba policy revisions và một sự cố audit collector 2 giờ. Một nhân viên đã được chuyển từ editor A sang viewer A. Có thêm một CI job được cấp quyền deploy production bằng OIDC.

**Yêu cầu thực hành:**

1. Lập control inventory gồm ít nhất **6 control IDs**, mỗi control có objective, owner, frequency, evidence source, phép kiểm chứng và cách xử lý exception.
2. Viết ma trận evidence cho role assignment, membership revocation, object/tenant authorization, policy changes, production deploy và break-glass.
3. Mô tả cách lấy **population 480 role changes** độc lập, đối chiếu ticket/phê duyệt và tạo mẫu kiểm tra có thể tái lập.
4. Thiết kế một record cho `document:update` với `subject/action/resource/context`, revision, decision và action outcome. Không đưa token hoặc dữ liệu khách hàng thật.
5. Nêu bốn negative tests: editor A sửa tài liệu B, viewer A cập nhật tài liệu, admin A truy cập tenant B và export khi MFA không đạt. Với mỗi test, ghi hậu điều kiện.
6. Thiết kế evidence manifest có digest, nguồn, thời điểm, phạm vi, schema/version và reviewer; giải thích vì sao một hash tự tạo không chứng minh nguồn đáng tin.
7. Lập báo cáo **audit collector gap 2 giờ**: có/không có nguồn thay thế, population nào bị ảnh hưởng, mức độ chắc chắn của kết luận và remediation.
8. Chọn cách tách evidence cho auditor ngoài tổ chức: ai được xem, field nào redact, retention, chain of custody và cách xử lý hồ sơ tenant khác.
9. Mô tả điều kiện đóng finding nếu một trong 12 role revocations không đạt mục tiêu thời gian.

**Tiêu chí đánh giá:** Bài làm phải phân biệt design vs operating evidence; ghi đúng tổng thể và khoảng thời gian; không biến thiếu evidence thành PASS; tách `Permit` khỏi commit; có owner/reviewer và bảo vệ chính evidence.

## 21. Checklist regulatory evidence cho authorization

Trước khi xác nhận một gói bằng chứng sẵn sàng được kiểm tra, xác minh:

1. Có requirement/control objective rõ, framework và phiên bản/phạm vi được xác nhận bởi bên có thẩm quyền.
2. Có control inventory với owner, tần suất, source và tiêu chí chứng minh cụ thể.
3. Phân biệt bằng chứng **thiết kế** với bằng chứng **vận hành trong kỳ**, không dùng một screenshot thay cả hai.
4. Có bản đồ **subject – action – resource – context**, RBAC/ABAC, object grants và tenant isolation.
5. Có bằng chứng JML, role assignment/revocation, access review, approval, SoD và ngoại lệ quyền cao.
6. Có policy revision, PR approval, test/deploy ledger, runtime version và dữ liệu sau rollback nếu xảy ra.
7. Audit lưu decision/PEP riêng với **action outcome sau commit**, xử lý lỗi PDP và Deny đúng ý nghĩa.
8. Có test BOLA/IDOR, field/tenant isolation, role stale, export/bulk, policy timeout và hậu điều kiện dữ liệu.
9. Có cách lấy population độc lập, kiểm tra completeness, duplicate/gap, sampling và reconciliation.
10. Có provenance, digest/manifest được bảo vệ, access control và quy trình chain of custody.
11. Có data minimization, redaction, encryption, retention và quyền truy cập reviewer theo phạm vi.
12. Có bằng chứng cloud IAM/database/CI workload khi chúng có thể truy cập dữ liệu hoặc thay policy.
13. Không dùng một chỉ số “tests pass” hoặc “0 incidents” làm bằng chứng tuyệt đối cho mọi request.
14. Có danh sách finding, exception, owner, hạn xử lý, biện pháp bù trừ và retest/closure evidence.
15. Mọi kết luận nêu rõ **thời gian, môi trường, tenant, hệ thống, nguồn dữ liệu và giới hạn**.

**Điểm cốt lõi:** Regulatory evidence không phải hành động thu thập log để “điền vào checklist”. Đó là khả năng **truy nguyên, đối chiếu và kiểm chứng độc lập** rằng một quyền đã được yêu cầu, phê duyệt, áp dụng, sử dụng, kiểm tra và thu hồi theo chính sách; rằng PEP/PDP thực thi quyền trên đúng đối tượng/tenant; và rằng những ngoại lệ được phát hiện, xử lý và báo cáo trung thực.
